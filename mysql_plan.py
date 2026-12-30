"""Local EXPLAIN readers for MySQL and MariaDB."""
import json
import math
import re
from dataclasses import dataclass, field

ENGINES = ("MySQL", "MariaDB")
METRIC = "최대 예상 행 수"
NOTE = "접근 단계별 예상 행 수의 최댓값입니다. 실제 검사 행 수나 전체 비용과 다를 수 있습니다."


def number(value):
    if value is None or str(value).upper() in ("NULL", "", "N/A"):
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("실행계획의 숫자 형식을 확인하세요.")
    try:
        n = float(value)
    except (ValueError, OverflowError):
        raise ValueError("실행계획의 숫자 형식을 확인하세요.") from None
    if not math.isfinite(n) or not 0 <= n < 1e100:
        raise ValueError("실행계획의 값 범위를 확인하세요.")
    return n


@dataclass
class Plan:
    nodes: list = field(default_factory=list)
    value: float | None = None
    ms: float | None = None
    cost: float | None = None
    simulated: bool = False

    def add(self, depth, op, obj="", rows=None):
        estimate = number(rows)
        if estimate is not None:
            self.value = max(self.value or 0, estimate)
            op += f" · 예상 {int(estimate) if estimate.is_integer() else estimate:,}행"
        self.nodes.append((len(self.nodes), depth, op, obj))

    def table(self, item, depth):
        access = item.get("access_type")
        if not isinstance(access, str) or not access.strip() or access.upper() == "NULL":
            return
        key = item.get("key")
        name = str(item.get("table_name", ""))
        if key and str(key).upper() != "NULL":
            name += f" · {key}"
        self.add(depth, access, name, item.get("rows_examined_per_scan", item.get("rows")))
        extra = str(item.get("extra", "")).lower()
        if item.get("using_filesort") or "using filesort" in extra:
            self.add(depth + 1, "filesort")
        if item.get("using_temporary_table") or "using temporary" in extra:
            self.add(depth + 1, "temporary")

    def walk(self, node, depth=0):
        if depth > 100:
            raise ValueError("실행계획 중첩이 너무 깊습니다.")
        if isinstance(node, list):
            for child in node:
                self.walk(child, depth + 1)
        elif isinstance(node, dict):
            if "access_type" in node:
                self.table(node, depth)
            elif node.get("filesort") or node.get("using_filesort"):
                self.add(depth, "filesort")
            if "temporary_table" in node or ("access_type" not in node and node.get("using_temporary_table")):
                self.add(depth, "temporary")
            for child in node.values():
                if isinstance(child, (list, dict)):
                    self.walk(child, depth + 1)

    def read_json(self, text, engine):
        try:
            obj = json.loads(text)
        except (ValueError, RecursionError):
            raise ValueError("EXPLAIN JSON 형식을 확인하세요.") from None
        block = obj.get("query_block") if isinstance(obj, dict) else None
        if not isinstance(block, dict):
            raise ValueError("query_block이 포함된 EXPLAIN FORMAT=JSON 결과가 필요합니다.")
        info = block.get("cost_info")
        if isinstance(info, dict):
            self.cost = number(info.get("query_cost"))
        if engine == "MariaDB":
            self.ms = number(block.get("r_total_time_ms"))
        if "demo_time_ms" in obj:
            self.simulated = True
            self.ms = number(obj["demo_time_ms"])
        self.walk(block)
        if not self.nodes and isinstance(block.get("message"), str):
            self.add(0, block["message"])

    def read_table(self, text):
        lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("+")]
        header = None
        for line in lines:
            if re.match(r"^\d+ rows? in set", line):
                break
            if "|" in line:
                cells = [v.strip() for v in line.strip("|").split("|")]
            elif "\t" in line:
                cells = [v.strip() for v in line.split("\t")]
            else:
                cells = line.split()
            if header is None:
                fields = [v.lower() for v in cells]
                if {"table", "type", "rows"} <= set(fields):
                    header = fields
                continue
            if len(cells) < len(header) - int(header[-1] == "extra"):
                raise ValueError("EXPLAIN 표의 열 개수를 확인하세요.")
            row = dict(zip(header, cells))
            if header[-1] == "extra":
                row["extra"] = " ".join(cells[len(header)-1:])
            self.table(dict(row, table_name=row["table"], access_type=row["type"]), 0)

    def read_tree(self, text):
        for part in re.split(r"(?m)^(?=[ \t]*->)", text):
            if not part.lstrip().startswith("->"):
                continue
            op = part.split("->", 1)[1].split("(cost=")[0].split("(actual time=")[0].strip()
            timing = re.search(r"actual time=[\d.eE+-]+\.\.([\d.eE+-]+)\s+rows=\S+\s+loops=1\)", part)
            if not self.nodes and timing:
                self.ms = number(timing[1])
            estimate = re.search(r"\(cost=[^)]*?rows=([\d.eE+-]+)", part)
            access = re.search(r"\b(scan|lookup|access)\b", op, re.I)
            self.add(part.index("->"), op, rows=estimate[1] if estimate and access else None)


def parse(text, engine):
    plan = Plan()
    text = text.strip()
    if not text:
        return plan
    if text.startswith(("{", "[")):
        plan.read_json(text, engine)
    elif engine == "MySQL" and re.search(r"(?m)^\s*->", text):
        plan.read_tree(text)
    else:
        plan.read_table(text)
    if not plan.nodes:
        raise ValueError(f"{engine} 실행계획을 확인하세요. query_block JSON 또는 헤더가 있는 EXPLAIN 표를 입력하세요.")
    return plan
