"""Read MongoDB explain JSON locally. Never evaluate shell expressions."""
import json
from dataclasses import dataclass, field


@dataclass
class Plan:
    nodes: list = field(default_factory=list)
    docs: int | None = None
    keys: int | None = None
    returned: int | None = None
    ms: int | None = None

    def summary(self):
        if not self.nodes:
            return "비교 계획 없음"
        def fmt(value):
            return "통계 없음" if value is None else f"{value:,}"
        return (f"검사 문서 수  {fmt(self.docs)}\n검사 키 수  {fmt(self.keys)}\n"
                f"반환 문서 수  {fmt(self.returned)}\n실행 시간(ms)  {fmt(self.ms)}")


def parse(text):
    if not text.strip():
        return Plan()
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError("MongoDB explain 결과를 큰따옴표가 포함된 JSON으로 입력하세요.") from None
    if not isinstance(data, dict):
        raise ValueError("MongoDB explain JSON 객체가 필요합니다.")
    if 'stages' in data and isinstance(data['stages'], list):
        if len(data['stages']) != 1:
            raise ValueError("여러 단계의 집계는 지원하지 않습니다. $cursor 내부의 계획만 입력하세요.")
        stage = data['stages'][0]
        if isinstance(stage, dict):
            data = stage.get('$cursor')
    if not isinstance(data, dict):
        raise ValueError("지원하지 않는 MongoDB 집계 형식입니다.")
    planner = data.get('queryPlanner', data)
    stats = data.get('executionStats', {})
    if not isinstance(planner, dict) or not isinstance(stats, dict):
        raise ValueError("queryPlanner와 executionStats 형식을 확인하세요.")
    if stats.get('executionSuccess') is False:
        raise ValueError("실행에 실패한 계획입니다.")
    root = planner.get('winningPlan') or stats.get('executionStages')
    plan = Plan()
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        if not isinstance(node, dict) or depth > 100 or len(plan.nodes) >= 1000:
            raise ValueError("실행계획 단계의 형식 또는 크기를 확인하세요.")
        node = node.get('winningPlan', node)
        if isinstance(node, dict):
            node = node.get('queryPlan', node)
        op = node.get('stage') if isinstance(node, dict) else None
        if not isinstance(op, str) or not op.strip():
            raise ValueError("queryPlanner.winningPlan 또는 executionStats.executionStages가 필요합니다.")
        index = node.get('indexName', '')
        if not isinstance(index, str) or not op.isprintable() or (index and not index.isprintable()):
            raise ValueError('stage와 indexName을 확인하세요.')
        plan.nodes.append((len(plan.nodes), depth, op, str(index)))
        children = [node[k] for k in ('inputStage','outerStage','innerStage','thenStage','elseStage') if k in node]
        for key in ('inputStages', 'shards'):
            group = node.get(key, [])
            if not isinstance(group, list):
                raise ValueError(f"{key} 배열을 확인하세요.")
            children.extend(group)
        stack.extend((child, depth + 1) for child in reversed(children))

    def count(key):
        value = stats.get(key)
        if isinstance(value, dict):
            raw = value.get('$numberLong', value.get('$numberInt'))
            value = int(raw) if isinstance(raw, str) and raw.isdecimal() and len(raw) <= 19 else -1
        if value is not None and (type(value) is not int or not 0 <= value < 2**63):
            raise ValueError(f"{key} 값은 음수가 아닌 정수여야 합니다.")
        return value
    plan.docs = count('totalDocsExamined')
    plan.keys = count('totalKeysExamined')
    plan.returned = count('nReturned')
    plan.ms = count('executionTimeMillis')
    return plan


def compare(before, after):
    if not before.strip():
        raise ValueError("AS-IS에 MongoDB explain JSON을 입력하세요.")
    plans = []
    notes = []
    lines = ['MongoDB 실행계획 비교']
    for side, text in [('AS-IS', before), ('TO-BE', after)]:
        try:
            plan = parse(text)
        except ValueError as error:
            raise ValueError(f'{side} · {error}') from error
        plans.append(plan)
        if not text.strip():
            continue
        lines.extend(['', side, plan.summary()])
        lines.extend('  ' * depth + f'{op} {index}'.rstrip() for _, depth, op, index in plan.nodes)
        ops = {node[2] for node in plan.nodes}
        if 'COLLSCAN' in ops:
            notes.append(f'{side} · COLLSCAN 전체 스캔입니다. 필터의 선택도와 인덱스를 확인하세요.')
        if 'SORT' in ops:
            notes.append(f'{side} · SORT 단계가 있습니다. 인덱스 순서와 정렬 조건을 확인하세요.')
        if plan.docs is None:
            notes.append(f'{side} · 검사 문서 수를 보려면 executionStats 결과를 입력하세요.')
    a, b = plans
    if a.returned is not None and b.returned is not None and a.returned != b.returned:
        notes.append('반환 문서 수가 다릅니다. 비교 전에 조회 조건과 결과를 확인하세요.')
    if not notes:
        notes.append('인덱스 이름과 검사 문서 수를 반환 문서 수와 함께 확인하세요.')
    lines.extend(['', '인덱스 분석', *notes])
    return a, b, notes, '\n'.join(lines)
