import json
import csv
import io
import re
import difflib
import mysql_plan
import sqlglot
from sqlglot import exp


def extract_sql(text):
    """Extract the first SQL statement from a pasted C# snippet."""
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text).strip()
    match = re.search(r"\b(?:SELECT|WITH)\b", text, re.IGNORECASE)
    if not match:
        raise ValueError("SELECT 또는 WITH SQL 구문을 찾을 수 없습니다.")
    sql = text[match.start():]
    # C# verbatim string closing quote, on its own line or after SQL.
    sql = re.split(r'"\s*;', sql, maxsplit=1)[0]
    return sql.strip().rstrip(';').strip()


def tables(sql, dbms="Oracle"):
    if not sql.strip():
        return []
    sql = extract_sql(sql)
    tree = sqlglot.parse_one(sql, read=dialect(dbms))
    if dbms in mysql_plan.ENGINES:
        aliases = {c.alias_or_name for c in tree.find_all(exp.CTE)}
        return sorted({t.name for t in tree.find_all(exp.Table) if t.db or t.name not in aliases})
    ctes = {c.alias_or_name.upper() for c in tree.find_all(exp.CTE)}
    return sorted({t.name.upper() for t in tree.find_all(exp.Table) if t.name.upper() not in ctes})

def script(owner, names, dbms="Oracle"):
    if not names:
        raise ValueError("테이블명을 입력하세요.")
    if dbms in mysql_plan.ENGINES:
        def literal(value):
            return "CONVERT(X'" + value.strip().encode("utf8").hex() + "' USING utf8mb4)"
        schema = literal(owner) if owner.strip() else "DATABASE()"
        return f"""SELECT t.TABLE_SCHEMA AS OWNER, t.TABLE_NAME, t.TABLE_ROWS AS NUM_ROWS,
 s.INDEX_NAME, s.INDEX_TYPE, 'UNKNOWN' AS STATUS, s.COLUMN_NAME,
 s.SEQ_IN_INDEX AS COLUMN_POSITION
FROM information_schema.TABLES t
LEFT JOIN information_schema.STATISTICS s
 ON t.TABLE_SCHEMA=s.TABLE_SCHEMA AND t.TABLE_NAME=s.TABLE_NAME
WHERE t.TABLE_SCHEMA={schema} AND t.TABLE_NAME IN ({', '.join(literal(n) for n in names)})
ORDER BY t.TABLE_NAME, s.INDEX_NAME, s.SEQ_IN_INDEX;"""
    if dialect(dbms) == "postgres":
        return pg_script(owner, names)
    q = lambda s: "'" + s.strip().upper().replace("'", "''") + "'"
    return f"SELECT T.OWNER, T.TABLE_NAME, T.NUM_ROWS, T.LAST_ANALYZED,\n I.INDEX_NAME, I.INDEX_TYPE, I.UNIQUENESS, I.STATUS,\n C.COLUMN_NAME, C.COLUMN_POSITION, C.DESCEND\nFROM ALL_TABLES T\nLEFT JOIN ALL_INDEXES I ON I.TABLE_OWNER=T.OWNER AND I.TABLE_NAME=T.TABLE_NAME\nLEFT JOIN ALL_IND_COLUMNS C ON C.INDEX_OWNER=I.OWNER AND C.INDEX_NAME=I.INDEX_NAME\nWHERE T.OWNER={q(owner)} AND T.TABLE_NAME IN ({', '.join((q(n) for n in names))})\nORDER BY T.TABLE_NAME,I.INDEX_NAME,C.COLUMN_POSITION;"

def metadata(raw, dbms="Oracle"):
    if not raw.strip():
        return {}
    reader = csv.DictReader(io.StringIO(raw.strip('\r\n')), delimiter='\t')
    required = {'OWNER', 'TABLE_NAME', 'INDEX_NAME', 'COLUMN_NAME', 'COLUMN_POSITION', 'STATUS'}
    if not required.issubset(set(reader.fieldnames or [])):
        raise ValueError('헤더 포함 TSV 형식이 필요합니다.')
    out = {}
    for r in reader:
        if None in r or any((v is None for v in r.values())):
            raise ValueError('TSV 컬럼 개수를 확인하세요.')
        key = (r['OWNER'].upper(), r['TABLE_NAME'].upper())
        t = out.setdefault(key, {'rows': r.get('NUM_ROWS', ''), 'indexes': {}})
        name = r['INDEX_NAME'].strip()
        if name.upper() not in ('', 'NULL', '(NULL)'):
            idx = t['indexes'].setdefault(name, {'status': r['STATUS'], 'type': r.get('INDEX_TYPE', ''), 'columns': []})
            if r['COLUMN_NAME'].strip().upper() not in ('', 'NULL', '(NULL)') and r['COLUMN_POSITION'].strip().isdigit():
                idx['columns'].append((int(r['COLUMN_POSITION']), r['COLUMN_NAME'].upper()))
    return out

def analyze(before, after, raw, pb, pa, dbms="Oracle"):
    if not before.strip():
        raise ValueError('AS-IS SQL을 입력하세요.')
    before = extract_sql(before)
    after = extract_sql(after) if after.strip() else recommend_sql(before, dbms)[0]
    try:
        tree = sqlglot.parse_one(after, read=dialect(dbms))
    except sqlglot.errors.ParseError as exc:
        return 'SQL 파싱 실패: 자동 인덱스 및 재작성 분석 보류\n' + str(exc)
    meta = metadata(raw, dbms)
    lines = ['SQL 변경사항', '\n'.join(difflib.unified_diff(before.splitlines(), after.splitlines(), fromfile='AS-IS', tofile='TO-BE', lineterm='')) or '변경 없음', '\n인덱스 분석']
    refs = list(tree.find_all(exp.Table))
    where = tree.args.get('where')
    if dbms in mysql_plan.ENGINES:
        plans = [mysql_plan.parse(text, dbms) for text in (pb, pa)]
        if any(plan.simulated for plan in plans):
            lines.append("학습용 가상 실행계획이 포함되어 있습니다.")
        for side, plan in zip(("AS-IS", "TO-BE"), plans):
            for _, _, op, obj in plan.nodes:
                lines.append(f"{side} · {op} {obj}".rstrip())
                if op.startswith(("ALL ·", "Table scan")) or op == "ALL":
                    lines.append("전체 스캔입니다. 필터 선택도와 인덱스 선두 열을 검토하세요.")
                if op.startswith(("filesort", "Sort:")):
                    lines.append("별도 정렬이 필요합니다. ORDER BY와 인덱스 순서를 확인하세요.")
            if plan.cost is not None:
                lines.append(f"{side} · query_cost {plan.cost:,}")
        for (_, table), details in meta.items():
            for index, info in details["indexes"].items():
                cols = ", ".join(col for _, col in sorted(info["columns"]))
                lines.append(f"{table} · {index} ({cols})")
        lines.append("자동 인덱스 DDL은 생성하지 않습니다.")
    elif dialect(dbms) == "postgres":
        lines.append("PostgreSQL 인덱스는 메타데이터와 조건을 수동 검토하세요. 부분/표현식 인덱스 등을 고려하여 자동 DDL은 보류합니다.")
    elif isinstance(tree, exp.Select) and len(refs) == 1 and where and (not list(where.find_all(exp.Or))) and (not list(tree.find_all(exp.Subquery))):
        t = refs[0]
        name = t.name.upper()
        matches = [(k, v) for k, v in meta.items() if k[1] == name and (not t.db or k[0] == t.db.upper())]
        eq = []
        rng = []
        for p in where.walk():
            if isinstance(p, (exp.EQ, exp.GT, exp.GTE, exp.LT, exp.LTE)) and isinstance(p.this, exp.Column) and isinstance(p.expression, (exp.Literal, exp.Placeholder, exp.Cast)):
                target = eq if isinstance(p, exp.EQ) else rng
                col = p.this.name.upper()
                if col not in target:
                    target.append(col)
        cols = eq + [c for c in rng if c not in eq][:1]
        if len(matches) == 1 and cols:
            k, m = matches[0]
            covered = []
            for n, i in m['indexes'].items():
                existing = [c for _, c in sorted(i['columns'])]
                if i['status'].upper() == 'VALID' and existing[:len(cols)] == cols:
                    covered.append(n)
            if covered:
                lines.append('기존 인덱스 후보: ' + ', '.join(covered))
            else:
                lines.append('신규 인덱스 검토 후보 (선택도 및 기존 유사 인덱스 추가 검증 필요): ' + ', '.join(cols))
                if all((re.fullmatch('[A-Z][A-Z0-9_$#]*', x) for x in [*k, *cols])):
                    lines.append(f"CREATE INDEX {k[0]}.IDX_{name[:18]}_CAND ON {k[0]}.{name} ({', '.join(cols)});")
        else:
            lines.append('메타데이터 부족 또는 단순 비교 조건 없음: 추천 보류')
    else:
        lines.append('복잡한 SQL: 자동 인덱스 추천 보류 (수동 검토 필요)')
    lines.append('\n실행계획 비교\n' + '\n'.join(difflib.unified_diff(pb.splitlines(), pa.splitlines(), fromfile='AS-IS', tofile='TO-BE', lineterm='')))
    if dbms in mysql_plan.ENGINES:
        a, b = (plan.value for plan in plans)
        if a is not None and b is not None:
            lines.append(f"{mysql_plan.METRIC}: {a:,} → {b:,}")
            if a > 0:
                lines.append(f"변화율 {(b - a) / a:+.2%}")
        lines.append(mysql_plan.NOTE)
        return "\n".join(lines)
    a, b = (cost(pb), cost(pa))
    if a is not None and b is not None and (a > 0):
        lines.append(f'Optimizer Cost: {a:,} → {b:,} / 감소율 {(a - b) / a * 100:.2f}%')
    else:
        lines.append('Cost 비교 불가: 실행계획 형식 또는 값 확인')
    lines.append('Cost는 실제 실행 시간이 아닙니다. 실제 통계, 결과 동일성, DML 부하를 검증하세요. 메타데이터는 통계 수집 시점 기준입니다.')
    return '\n'.join(lines)

def oracle_cost(p):
    for line in p.splitlines():
        m = re.search('\\bCost\\s*:\\s*([\\d,]+)', line, re.I)
        if m:
            return int(m[1].replace(',', ''))
    for line in p.splitlines():
        if '|' in line:
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if 'Cost' in line and 'Rows' in line:
                header = cells
                break
    else:
        return None
    ci = next((i for i, c in enumerate(header) if c.startswith('Cost')), None)
    if ci is not None:
        for line in p.splitlines():
            c = [x.strip() for x in line.strip().strip('|').split('|')]
            if len(c) > ci and c[0] == '0':
                m = re.match('([\\d,]+)', c[ci])
                return int(m[1].replace(',', '')) if m else None

def recommend_sql(sql, dbms="Oracle"):
    from datetime import datetime, date, timedelta
    sql = extract_sql(sql)
    try:
        tree = sqlglot.parse_one(sql, read=dialect(dbms))
    except sqlglot.errors.ParseError as exc:
        return (sql, ['SQL 파싱 실패: 자동 변환 보류'])
    notes = []
    if not isinstance(tree, exp.Select):
        return (sql, ['SELECT만 자동 변환 지원'])
    pattern = "\\bTO_CHAR\\s*\\(\\s*([A-Za-z][\\w$#]*(?:\\.[A-Za-z][\\w$#]*)?)\\s*,\\s*'(YYYYMMDD|YYYYMM)'\\s*\\)\\s*=\\s*'(\\d{6,8})'"

    def rewrite(m):
        col, fmt, val = m.groups()
        fmt = fmt.upper()
        if len(val) != (8 if fmt == 'YYYYMMDD' else 6):
            return m[0]
        try:
            d = datetime.strptime(val, '%Y%m%d' if fmt == 'YYYYMMDD' else '%Y%m').date()
            e = d + timedelta(days=1) if fmt == 'YYYYMMDD' else date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        except ValueError:
            return m[0]
        notes.append(f'{col}: 날짜 범위 조건 후보 (DATE 타입 및 달력 설정 검증 필요)')
        return f"({col} >= DATE '{d}' AND {col} < DATE '{e}')"
    for eq in list(tree.find_all(exp.EQ)):
        if not isinstance(eq.parent, (exp.Where, exp.And, exp.Or, exp.Paren)):
            continue
        candidate = eq.sql(dialect=dialect(dbms))
        replaced = re.fullmatch(pattern, candidate, re.I)
        if replaced:
            new = rewrite(replaced)
            if new != candidate:
                eq.replace(sqlglot.parse_one(new, read=dialect(dbms)))
    return (tree.sql(dialect=dialect(dbms), pretty=True) if notes else sql, notes or ['자동 변환 가능한 패턴 없음: 수동 검토 필요'])

def oracle_nodes(plan):
    nodes = []
    for line in plan.splitlines():
        if not line.strip().startswith('|'):
            continue
        cells = line.strip().strip('|').split('|')
        if len(cells) < 3 or not re.fullmatch('\\s*\\*?\\s*\\d+\\s*', cells[0]):
            continue
        op = cells[1]
        nodes.append((int(re.sub('\\D', '', cells[0])), len(op) - len(op.lstrip()), op.strip(), cells[2].strip()))
    return nodes

def review_notes(sql, dbms="Oracle"):
    sql = extract_sql(sql)
    try:
        tree = sqlglot.parse_one(sql, read=dialect(dbms))
    except sqlglot.errors.ParseError:
        return ['SQL 파싱 실패: 선택 DBMS 문법 및 입력 내용 확인 필요']
    notes = []
    if re.search('/\\*\\+[^*]*\\bFULL\\s*\\(', sql, re.I):
        notes.append('FULL 힌트: 강제 전체 스캔 제거 전후 실행계획 비교 권장')
    if list(tree.find_all(exp.Union)):
        notes.append('UNION: 반복 JOIN 및 분기 조건 검토 (중복과 NULL 의미 유지)')
    if any((s.args.get('order') for s in tree.find_all(exp.Select) if s is not tree)):
        notes.append('내부 ORDER BY: 페이징 및 순서 의존 여부 확인 후 제거 검토')
    if list(tree.find_all(exp.Group)):
        notes.append('GROUP BY: 집계 및 중복 제거 필요성 검토')
    if any((list(w.find_all(exp.Case)) for w in tree.find_all(exp.Where))):
        notes.append('WHERE CASE: 검색 유형별 조건 분리 및 인덱스 활용 검토')
    if re.search('\\bTO_NUMBER\\s*\\(\\s*TO_CHAR\\s*\\(', sql, re.I):
        notes.append('중첩 형변환: 원본 타입으로 정렬 가능한지 검토')
    if re.search('\\bCOUNT\\s*\\(', sql, re.I):
        notes.append('COUNT: 집계 전 불필요한 JOIN 및 연산 검토')
    if any(not isinstance(star.parent, exp.Count) for star in tree.find_all(exp.Star)):
        notes.append('별표 조회: 필요한 컬럼만 조회 가능한지 검토 (COUNT(*) 제외)')
    return notes or ['추가 규칙 기반 경고 없음. 실행계획 검증 권장']


def dialect(dbms):
    if dbms in mysql_plan.ENGINES:
        return 'mysql'
    return 'postgres' if dbms == 'PostgreSQL' else 'oracle'


def pg_script(owner, names):
    def q(v):
        return "'" + v.strip().lower().replace("'", "''") + "'"
    return f"""SELECT n.nspname AS "OWNER", t.relname AS "TABLE_NAME",
 t.reltuples::bigint AS "NUM_ROWS", i.relname AS "INDEX_NAME",
 am.amname AS "INDEX_TYPE", CASE WHEN x.indisvalid THEN 'VALID' ELSE 'INVALID' END AS "STATUS",
 pg_get_indexdef(x.indexrelid, k.pos::int, true) AS "COLUMN_NAME",
 k.pos AS "COLUMN_POSITION"
FROM pg_class t JOIN pg_namespace n ON n.oid=t.relnamespace
LEFT JOIN pg_index x ON x.indrelid=t.oid
LEFT JOIN pg_class i ON i.oid=x.indexrelid
LEFT JOIN pg_am am ON am.oid=i.relam
LEFT JOIN LATERAL generate_series(1, x.indnkeyatts) k(pos) ON true
WHERE n.nspname={q(owner)} AND t.relname IN ({', '.join(q(v) for v in names)})
ORDER BY t.relname, i.relname, k.pos;"""


def pg_json(plan):
    try:
        obj = json.loads(plan.strip())
        if isinstance(obj, list):
            obj = obj[0]
        return obj if isinstance(obj, dict) and 'Plan' in obj else None
    except (ValueError, IndexError, TypeError):
        return None


def cost(plan):
    obj = pg_json(plan)
    if obj:
        return obj['Plan'].get('Total Cost')
    m = re.search(r'cost\s*=\s*[\d.]+?\.\.([\d.]+)', plan, re.I)
    return float(m[1]) if m else oracle_cost(plan)


def plan_nodes(plan):
    obj = pg_json(plan)
    if obj:
        nodes = []
        def walk(node, depth):
            nodes.append((len(nodes), depth, node.get('Node Type', ''), node.get('Relation Name', node.get('Index Name', ''))))
            for child in node.get('Plans', []):
                walk(child, depth + 1)
        walk(obj['Plan'], 0)
        return nodes
    if re.search(r'cost\s*=', plan, re.I):
        nodes = []
        for line in plan.splitlines():
            m = re.match(r'^(\s*)(?:->\s*)?(.+?)\s+\(cost=', line)
            if not m:
                m = re.match(r'^(\s*)(?:->\s*)?((?:Seq Scan|Index Scan|Index Only Scan|Bitmap Heap Scan|Bitmap Index Scan|Hash Join|Hash Left Join|Nested Loop|Merge Join|Aggregate|HashAggregate|GroupAggregate|Sort|Hash|Limit|Gather|Append|Materialize|SubPlan)\b.*)$', line)
            if m:
                op = m[2].strip()
                nodes.append((len(nodes), len(m[1]), op, ''))
        return nodes
    return oracle_nodes(plan)


def execution_time(plan):
    obj = pg_json(plan)
    if obj:
        value = obj.get('Execution Time')
        return value if type(value) in (int, float) and value >= 0 else None
    m = re.search(r'^\s*Execution Time:\s*(\d+(?:\.\d+)?)\s*ms\b', plan, re.I | re.M)
    return float(m[1]) if m else None


def timing_summary(before_plan, after_plan):
    before, after = execution_time(before_plan), execution_time(after_plan)
    return timing_values(before, after, any('ms (가상)' in plan for plan in (before_plan, after_plan)))


def timing_values(before, after, simulated=False):
    title = '실행 시간 비교'
    if simulated:
        title += ' · 가상 예시'
    change = '실행 시간 변화율 비교 불가'
    if before and after is not None:
        rate = (before - after) / before * 100
        direction = '증가율' if rate < 0 else '감소율'
        change = f'실행 시간 {direction} {abs(rate):.2f}%'
    times = [('AS-IS', before), ('TO-BE', after)]
    return title, times, change
