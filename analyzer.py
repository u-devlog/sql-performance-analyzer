import csv, io, re, difflib
import sqlglot
from sqlglot import exp

def tables(sql):
    tree=sqlglot.parse_one(sql, read='oracle')
    ctes={c.alias_or_name.upper() for c in tree.find_all(exp.CTE)}
    return sorted({t.name.upper() for t in tree.find_all(exp.Table) if t.name.upper() not in ctes})

def script(owner,names):
    q=lambda s: "'"+s.strip().upper().replace("'","''")+"'"
    return f'''SELECT T.OWNER, T.TABLE_NAME, T.NUM_ROWS, T.LAST_ANALYZED,
 I.INDEX_NAME, I.INDEX_TYPE, I.UNIQUENESS, I.STATUS,
 C.COLUMN_NAME, C.COLUMN_POSITION, C.DESCEND
FROM ALL_TABLES T
LEFT JOIN ALL_INDEXES I ON I.TABLE_OWNER=T.OWNER AND I.TABLE_NAME=T.TABLE_NAME
LEFT JOIN ALL_IND_COLUMNS C ON C.INDEX_OWNER=I.OWNER AND C.INDEX_NAME=I.INDEX_NAME
WHERE T.OWNER={q(owner)} AND T.TABLE_NAME IN ({', '.join(q(n) for n in names)})
ORDER BY T.TABLE_NAME,I.INDEX_NAME,C.COLUMN_POSITION;'''

def metadata(raw):
    if not raw.strip(): return {}
    reader=csv.DictReader(io.StringIO(raw.strip('\r\n')), delimiter='\t')
    required={'OWNER','TABLE_NAME','INDEX_NAME','COLUMN_NAME','COLUMN_POSITION','STATUS'}
    if not required.issubset(set(reader.fieldnames or [])): raise ValueError('헤더 포함 TSV 형식이 필요합니다.')
    out={}
    for r in reader:
        if None in r or any(v is None for v in r.values()): raise ValueError('TSV 컬럼 개수를 확인하세요.')
        key=(r['OWNER'].upper(),r['TABLE_NAME'].upper()); t=out.setdefault(key,{'rows':r.get('NUM_ROWS',''),'indexes':{}})
        name=r['INDEX_NAME'].strip()
        if name.upper() not in ('','NULL','(NULL)'):
            idx=t['indexes'].setdefault(name,{'status':r['STATUS'],'type':r.get('INDEX_TYPE',''),'columns':[]})
            if r['COLUMN_NAME'].strip(): idx['columns'].append((int(r['COLUMN_POSITION']),r['COLUMN_NAME'].upper()))
    return out

def analyze(before,after,raw,pb,pa):
    tree=sqlglot.parse_one(after,read='oracle'); meta=metadata(raw)
    lines=['SQL 변경사항','\n'.join(difflib.unified_diff(before.splitlines(),after.splitlines(),fromfile='AS-IS',tofile='TO-BE',lineterm='')) or '변경 없음','\n인덱스 분석']
    refs=list(tree.find_all(exp.Table)); where=tree.args.get('where')
    # Conservative: only simple single-table SELECT with AND predicates.
    if isinstance(tree,exp.Select) and len(refs)==1 and where and not list(where.find_all(exp.Or)) and not list(tree.find_all(exp.Subquery)):
        t=refs[0]; name=t.name.upper(); matches=[(k,v) for k,v in meta.items() if k[1]==name and (not t.db or k[0]==t.db.upper())]
        eq=[]; rng=[]
        for p in where.walk():
            if isinstance(p,(exp.EQ,exp.GT,exp.GTE,exp.LT,exp.LTE)) and isinstance(p.this,exp.Column) and isinstance(p.expression,(exp.Literal,exp.Placeholder)):
                target=eq if isinstance(p,exp.EQ) else rng; col=p.this.name.upper()
                if col not in target: target.append(col)
        cols=eq+[c for c in rng if c not in eq][:1]
        if len(matches)==1 and cols:
            k,m=matches[0]; covered=[]
            for n,i in m['indexes'].items():
                existing=[c for _,c in sorted(i['columns'])]
                if i['status'].upper()=='VALID' and existing[:len(cols)]==cols: covered.append(n)
            if covered: lines.append('기존 인덱스 후보: '+', '.join(covered))
            else:
                lines.append('신규 인덱스 검토 후보 (선택도 및 기존 유사 인덱스 추가 검증 필요): '+', '.join(cols))
                if all(re.fullmatch(r'[A-Z][A-Z0-9_$#]*',x) for x in [*k,*cols]): lines.append(f'CREATE INDEX {k[0]}.IDX_{name[:18]}_CAND ON {k[0]}.{name} ({", ".join(cols)});')
        else: lines.append('메타데이터 부족 또는 단순 비교 조건 없음: 추천 보류')
    else: lines.append('복잡한 SQL: 자동 인덱스 추천 보류 (수동 검토 필요)')
    lines.append('\n실행계획 비교\n'+'\n'.join(difflib.unified_diff(pb.splitlines(),pa.splitlines(),fromfile='AS-IS',tofile='TO-BE',lineterm='')))
    def cost(p):
        for line in p.splitlines():
            m=re.search(r'\bCost\s*:\s*([\d,]+)',line,re.I)
            if m:return int(m[1].replace(',',''))
        for line in p.splitlines():
            if '|' in line:
                cells=[c.strip() for c in line.strip().strip('|').split('|')]
                if 'Cost' in line and 'Rows' in line: header=cells; break
        else:return None
        ci=next((i for i,c in enumerate(header) if c.startswith('Cost')),None)
        if ci is not None:
            for line in p.splitlines():
                c=[x.strip() for x in line.strip().strip('|').split('|')]
                if len(c)>ci and c[0]=='0':
                    m=re.match(r'([\d,]+)',c[ci]); return int(m[1].replace(',','')) if m else None
    a,b=cost(pb),cost(pa)
    if a is not None and b is not None and a>0: lines.append(f'Optimizer Cost: {a:,} → {b:,} / 감소율 {(a-b)/a*100:.2f}%')
    else: lines.append('Cost 비교 불가: 실행계획 형식 또는 값 확인')
    lines.append('Cost는 실제 실행 시간이 아닙니다. 실제 통계, 결과 동일성, DML 부하를 검증하세요. 메타데이터는 통계 수집 시점 기준입니다.')
    return '\n'.join(lines)
