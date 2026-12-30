# SQL Performance Analyzer

[![GitHub Actions 테스트 상태](https://github.com/u-devlog/sql-performance-analyzer/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/u-devlog/sql-performance-analyzer/actions/workflows/tests.yml)

웹과 Windows 데스크톱에서 Oracle·PostgreSQL·MySQL·MariaDB의 SQL과 실행계획, MongoDB의 explain JSON을 분석합니다. Oracle과 PostgreSQL은 원본 SQL만 입력해도 개선 후보를 확인할 수 있습니다.

## 실행 방법

Windows PowerShell에서 다음 명령을 실행합니다.

```powershell
py -m pip install -r requirements.txt
py main.py
```

## 데스크톱에서 랜덤 예시 사용하기

MongoDB는 **실행계획** 또는 **분석 결과** 탭에서 **MongoDB 랜덤 예시**를 누른 뒤 **분석 시작**을 누르세요. [MongoDB 실행계획 분석](#mongodb-실행계획-분석)에서 예시와 입력 형식을 확인할 수 있습니다.

SQL 기반 DBMS는 다음 순서로 사용합니다.

1. 상단 **DBMS**에서 Oracle, PostgreSQL, MySQL, MariaDB 중 하나를 선택합니다. DBMS만 바꾸면 현재 입력은 유지됩니다.
2. **SQL 비교** 또는 **분석 결과** 탭에서 선택한 DBMS의 **랜덤 예시**를 누릅니다. 현재 SQL과 실행계획, 메타데이터가 예시로 교체되고 이전 분석 결과가 초기화됩니다. 보관할 결과가 있다면 먼저 이력에 저장하세요.
3. **SQL 비교**에서 원본과 개선안, 튜닝 설명을 확인하고 **분석 시작**을 누릅니다. 보고서에는 예시의 가상 실행계획과 DBMS별 비교 지표가 표시됩니다.

![데스크톱 PostgreSQL 랜덤 예시](screenshots/desktop-random.png)

웹과 같은 예시 50개(Oracle, PostgreSQL, MySQL, MariaDB, MongoDB 각 10개)를 사용합니다. 앱이 열려 있는 동안 DBMS별로 직전 예시를 제외합니다. 웹 서버나 DB 연결 없이 사용할 수 있으며, 예시가 담긴 `web.html`을 `main.py`와 같은 폴더에 두세요.

## 웹 버전

PowerShell에서 `py web.py`를 실행하고 [로컬 웹 화면](http://127.0.0.1:8765/)을 엽니다. 브라우저에서도 데스크톱과 같은 분석 엔진을 사용합니다.

- **메타데이터**에서 **테이블 추출**을 누른 뒤 OWNER 또는 스키마를 확인하고 **스크립트 생성**을 누릅니다. 조회 SQL을 DB 도구에서 실행한 뒤 열 이름을 포함한 TSV 결과를 붙여넣고 **등록**을 누릅니다.
- **분석 결과**에서 **Excel 저장**을 누르면 보고서를 다운로드합니다. **이력 저장**을 누르면 데스크톱 앱과 같은 로컬 `history.db`에 보고서를 저장합니다. **분석 이력** 탭에서 저장한 보고서를 열 수 있습니다.

### 랜덤 예시로 분석해 보기

MongoDB는 [MongoDB 실행계획 분석](#mongodb-실행계획-분석)을 참고하세요.

1. **DBMS**에서 Oracle, PostgreSQL, MySQL, MariaDB 중 하나를 선택합니다. 선택만 바꾸면 입력한 내용은 유지됩니다.
2. 선택한 DBMS의 **랜덤 예시**를 누릅니다. 현재 입력한 SQL, 실행계획과 메타데이터가 예시로 교체됩니다.
3. **분석 시작**을 눌러 튜닝 설명, SQL 변경점과 Cost 또는 최대 예상 행 수 변화율을 확인합니다.

| DBMS | 예시 수 | 주요 튜닝 사례 | 로컬 서버에서 바로 분석 |
| --- | ---: | --- | --- |
| Oracle | 10 | 날짜 함수 제거, 접두어 검색, 복합 인덱스 활용 | [Oracle 예시 열기](http://127.0.0.1:8765/?example=oracle) |
| PostgreSQL | 10 | UUID 형변환, 배열 비교, 날짜 범위 검색 | [PostgreSQL 예시 열기](http://127.0.0.1:8765/?example=postgresql) |
| MySQL | 10 | 날짜 범위, 접두어 검색, 복합 인덱스 | [MySQL 예시 열기](http://127.0.0.1:8765/?example=mysql) |
| MariaDB | 10 | 날짜 범위, 접두어 검색, 복합 인덱스 | [MariaDB 예시 열기](http://127.0.0.1:8765/?example=mariadb) |

같은 페이지에서 다시 누르면 해당 DBMS의 직전 예시를 제외하고 선택합니다. 다른 DBMS로 전환했다가 돌아와도 적용되며, 새로고침하면 선택 기록이 초기화됩니다.

실행계획과 Cost는 학습용 가상 데이터입니다. 아래 화면은 Oracle 일별 주문 예시로, 가상 Cost가 1,200에서 30으로 줄어든 경우입니다.

![웹 버전 Oracle 분석 결과](screenshots/web-results.png)

같은 PC에서 데스크톱의 **웹 실행하기**는 로컬 웹 서버를 시작하고 기본 브라우저를 엽니다. 웹의 **앱 실행하기**는 같은 Windows 사용자 세션에서 이미 열린 데스크톱 창을 앞으로 가져오거나, 열려 있는 창이 없으면 앱을 시작합니다.

## SQL 비교

1. 오른쪽 상단에서 **DBMS**를 선택합니다. **테마**는 시스템 설정(System), 밝게(Light), 어둡게(Dark) 중 선택할 수 있습니다.
2. 왼쪽 **AS-IS SQL**에 원본을 붙여넣습니다. 직접 작성한 개선안이 있다면 오른쪽 **TO-BE SQL**에 입력합니다. 비워 두면 앱이 개선 후보를 제안합니다.
3. 오른쪽 아래 **분석 시작**을 누릅니다. **분석 결과**에서 종합 분석, SQL 변경점, 실행계획, 인덱스 추천, 상세 로그를 확인합니다.

## 메타데이터와 실행계획 추가

- **메타데이터** 탭에서 **테이블 추출**을 누르고 OWNER와 테이블명을 확인합니다. **스크립트 생성** 후 SQL을 복사해 DB 도구에서 직접 실행합니다. 열 이름을 포함한 조회 결과를 탭으로 구분해 붙여넣고 **등록**을 누릅니다.
- **실행계획** 탭에 원본과 개선안의 실행계획을 각각 붙여넣습니다. **분석 결과**에서 **분석 실행**을 누르면 입력한 자료로 다시 분석합니다.
- **Excel 저장**으로 보고서를 내보내거나 **이력 저장**으로 로컬에 보관합니다. **분석 이력**에서 **새로고침**을 누르면 저장된 보고서가 표시됩니다.

### DB별 실행계획 확인 방법

웹에서는 **분석 입력** 화면 상단에서, 데스크톱에서는 **실행계획** 탭에서 **실행계획 확인 방법**을 누르세요. 버튼을 다시 누르면 도움말이 접힙니다.

도움말을 펼친 채 **DBMS**를 바꾸면 추천 도구와 조회 명령도 바뀝니다. DB 도구에서 원본 SQL과 개선 SQL의 실행계획을 각각 조회한 뒤 **AS-IS**와 **TO-BE** 실행계획 칸에 붙여넣으세요.

| DBMS | 대표 도구 | 조회 계획 확인 |
|---|---|---|
| Oracle | Toad for Oracle, SQL Developer | `EXPLAIN PLAN FOR SELECT * FROM orders;` 실행 후 같은 세션에서 [`SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY());`](https://docs.oracle.com/en/database/oracle/oracle-database/19/arpls/DBMS_XPLAN.html) 실행 |
| PostgreSQL | pgAdmin, DBeaver | [`EXPLAIN SELECT * FROM orders;`](https://www.postgresql.org/docs/current/sql-explain.html) 실행 |
| MySQL | MySQL Workbench, DBeaver | [`EXPLAIN FORMAT=JSON SELECT * FROM orders;`](https://dev.mysql.com/doc/refman/8.4/en/explain.html) |
| MariaDB | HeidiSQL, DBeaver | `EXPLAIN FORMAT=JSON SELECT * FROM orders;` |
| MongoDB | MongoDB Compass, mongosh | [Compass](https://www.mongodb.com/docs/compass/query-plan/)에서 컬렉션 선택 → 필터 입력 → **Explain** 또는 [mongosh](https://www.mongodb.com/docs/manual/reference/method/cursor.explain/)에서 `db.orders.find({status: "PAID"}).explain("queryPlanner")` 실행 |

`orders`와 조회 조건은 실제 환경에 맞게 바꾸세요. PostgreSQL의 `EXPLAIN ANALYZE`와 MongoDB의 `explain("executionStats")`는 실제로 조회를 실행해 통계를 수집합니다. 앱은 DB에 연결하지 않고 입력한 결과만 분석합니다.

### MySQL과 MariaDB 실행계획 분석

원본 SQL을 입력하고 **실행계획** 칸에 `query_block`이 포함된 JSON 또는 헤더가 있는 EXPLAIN 표(탭이나 세로줄 구분)를 붙여넣으세요. 원본만 분석할 수 있고, 변경 후 계획도 입력하면 두 결과를 비교합니다. 메타데이터 조회 시 OWNER에는 데이터베이스 이름을 입력합니다. 비우면 `DATABASE()`를 사용합니다.

- 접근 방식(`ALL`, `range`, `ref` 등), 선택 인덱스, 예상 행 수와 별도 정렬 여부를 확인합니다. MySQL의 `query_cost`가 있으면 상세 로그에 표시합니다. 인덱스 DDL은 자동 생성하지 않습니다.
- **최대 예상 행 수**는 개별 접근 단계의 예상 행 수 중 가장 큰 값입니다. MySQL JSON의 `rows_examined_per_scan`, MariaDB JSON과 표의 `rows`를 사용합니다. 조인의 반복 횟수를 반영한 총 검사량이 아니므로 이 수치만으로 성능 개선을 판단하지 마세요.
- 일반 EXPLAIN에는 실행 시간이 없습니다. [MySQL EXPLAIN ANALYZE](https://dev.mysql.com/doc/refman/8.4/en/explain.html)의 트리는 최상위 단계가 1회 실행된 경우 마지막 행까지의 시간을 읽습니다. 트리에서 접근 단계의 예상 출력 행 수는 JSON의 예상 검사 행 수와 다를 수 있으므로 같은 형식끼리 비교하세요. [MariaDB ANALYZE FORMAT=JSON](https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/analyze-and-explain-statements/analyze-format-json)은 최상위 `query_block.r_total_time_ms`를 읽습니다. **두 명령 모두 실제 쿼리를 실행합니다.**
- 두 DBMS의 예시는 같은 10가지 상황을 서로 다른 JSON 형식으로 구성했습니다. `demo_time_ms`는 학습용 가상 시간입니다. MariaDB 전용 SQL 문법 일부는 공통 MySQL 파서에서 인식되지 않을 수 있습니다.

### MongoDB 실행계획 분석

1. 웹이나 데스크톱에서 **MongoDB**를 선택합니다. 데스크톱은 **실행계획** 탭으로 이동합니다.
2. **AS-IS**에 원본 explain JSON을 붙여넣습니다. 비교할 계획이 있다면 **TO-BE**에도 입력합니다. **MongoDB 랜덤 예시**를 누르면 주문 조회, 복합 인덱스, 정렬 최적화 등 가상 예시 10개 중 하나가 두 칸에 채워집니다. 같은 웹 페이지나 데스크톱 앱에서 DBMS를 전환해도 직전 MongoDB 예시는 제외됩니다. [웹 예시 열기](http://127.0.0.1:8765/?example=mongodb)
3. **분석 시작**을 눌러 선택된 계획의 단계와 인덱스 이름을 확인합니다. `COLLSCAN`은 컬렉션 전체 스캔, `IXSCAN`은 인덱스 스캔입니다.

mongosh에서는 다음처럼 조회 결과를 JSON으로 출력할 수 있습니다. 실제 조회가 실행되므로 컬렉션과 조건을 먼저 확인하세요.

```javascript
print(EJSON.stringify(db.orders.find({status: "PAID"}).explain("executionStats"), null, 2))
```

`queryPlanner.winningPlan` 또는 `executionStats.executionStages`가 있는 JSON 객체를 사용하세요. 통계가 있으면 검사 문서 수, 검사 키 수, 반환 문서 수, 실행 시간을 표시합니다. 비교 기준은 검사 문서 수이며 통계가 없는 값은 0으로 처리하지 않습니다. 반환 문서 수가 달라졌다면 조회 조건과 결과를 먼저 확인하세요. 여러 단계로 구성된 집계 파이프라인 전체와 셸 명령문은 지원하지 않습니다. MongoDB Excel 보고서에는 SQL 비교 대신 실행 통계 시트가 포함됩니다.

## Excel 보고서

분석을 실행한 뒤 **분석 결과 → Excel 저장**을 누릅니다. 웹에서는 보고서를 바로 다운로드하고, 데스크톱에서는 저장 창에 기본 파일명이 표시됩니다. 저장 위치와 이름은 원하는 대로 바꿀 수 있습니다.

두 앱 모두 분석한 DBMS와 예시 이름에 저장 날짜와 시각을 붙입니다. 같은 결과를 연속으로 저장해도 구분할 수 있도록 밀리초까지 포함합니다.

- 랜덤 예시를 그대로 분석한 경우 `Oracle_회원명 검색_20261229_151218_858.xlsx`
- 직접 입력하거나 예시를 수정해 다시 분석한 경우 `PostgreSQL_직접입력_20261229_151219_123.xlsx`

입력을 수정했다면 다시 분석한 뒤 저장하세요.

웹과 데스크톱에서 저장한 Excel 보고서의 **성능 요약** 시트에는 AS-IS와 TO-BE 값이 막대 끝에 표시됩니다. 막대가 짧거나 값이 0이어도 숫자를 읽을 수 있습니다. Cost는 소수점 두 자리, 실행 시간은 밀리초 단위로 소수점 세 자리까지 표시합니다. MongoDB의 문서 수와 인덱스 키 수는 천 단위로 쉼표를 넣은 정수로 표시합니다.

[PostgreSQL 연간 입사자 예시 보고서 열기 (.xlsx)](examples/postgresql-employees.xlsx)

| 시트 | 내용 |
| --- | --- |
| 성능 요약 | Oracle·PostgreSQL은 Optimizer Cost와 실행 시간, MySQL·MariaDB는 최대 예상 행 수와 실행 시간, MongoDB는 아래 네 지표를 표와 막대그래프로 비교 |
| SQL 비교 또는 실행 통계 | SQL 기반 DBMS는 SQL과 실행계획, MongoDB는 실행 통계와 실행계획 JSON을 좌우로 비교 |
| Analysis | 인덱스 검토 의견과 실행계획 등 상세 분석 로그 |

### MongoDB 성능 요약

웹과 데스크톱에서 저장한 보고서 모두 비교 표 아래에 그래프 4개를 2×2로 배치합니다. 다음은 **지역별 매장 검색** 가상 예시입니다.

| 지표 | AS-IS | TO-BE | 차이 | 변화율 | 판정 | 그래프 위치 |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 검사 문서 수 | 8,200 | 63 | -8,137 | -99.23% | 감소 | 왼쪽 위 |
| 실행 시간 (ms) | 33.000 | 2.000 | -31.000 | -93.94% | 감소 | 오른쪽 위 |
| 검사 인덱스 키 수 | 8,200 | 63 | -8,137 | -99.23% | 감소 | 왼쪽 아래 |
| 반환 문서 수 | 63 | 63 | 0 | 0.00% | 동일 | 오른쪽 아래 |

반환 문서 수가 달라지면 증가·감소 방향과 관계없이 주황색으로 **건수 확인**을 표시합니다. 조회 조건과 결과가 같은지 먼저 확인하세요. 한쪽 통계가 없으면 해당 그래프 자리에 안내가 표시됩니다. AS-IS가 0이면 변화율은 **비교 불가**로 표시합니다.

### PostgreSQL 성능 요약 미리보기

아래 표는 학습용 가상 데이터로 만든 연간 입사자 보고서의 예시입니다.

| 지표 | AS-IS | TO-BE | 차이 | 변화율 | 판정 |
| --- | ---: | ---: | ---: | ---: | --- |
| Optimizer Cost | 22,500.00 | 1,320.00 | -21,180.00 | -94.13% | 감소 |
| 실행 시간 (ms) | 201.804 | 27.349 | -174.455 | -86.45% | 감소 |

변화율은 AS-IS를 기준으로 계산합니다. Excel에서는 원본을 파란색으로, 감소는 녹색, 증가는 빨간색으로 표시합니다. 한쪽 값이 없으면 해당 그래프를 생략하고, 원본이 0이면 변화율에 **비교 불가**를 표시합니다.

## Oracle과 PostgreSQL 실행 시간 비교

웹과 데스크톱에서 **DBMS**를 선택한 뒤 **랜덤 예시** → **분석 시작**을 누릅니다. 분석 결과에서 개선 전후 실행 시간(ms)을 막대그래프로 비교하고 증가율 또는 감소율을 확인할 수 있습니다. 이력과 Excel 보고서에도 비교 결과가 포함됩니다.

Oracle 10개와 PostgreSQL 10개 예시의 실행 시간과 Cost는 모두 **학습용 가상 수치**입니다.

### Oracle · 상품 가격 조회

`price - 5000 >= 495000`을 `price >= 500000`으로 바꿔 가격 열에 적용하던 연산을 제거합니다.

| 지표 | AS-IS | TO-BE | 감소율 |
| --- | ---: | ---: | ---: |
| Optimizer Cost | 810 | 32 | 96.05% |
| 실행 시간 | 84.620 ms | 4.231 ms | 95.00% |

![Oracle 상품 가격 예시의 실행 시간 비교](screenshots/oracle-timing.png)

### PostgreSQL · 만료된 세션 조회

| 지표 | AS-IS | TO-BE | 감소율 |
| --- | ---: | ---: | ---: |
| Optimizer Cost | 19,810 | 145 | 99.27% |
| 실행 시간 | 163.482 ms | 4.275 ms | 97.39% |

![PostgreSQL 만료 세션 예시의 실행 시간 비교](screenshots/postgresql-timing.png)

### 직접 입력한 실행계획 비교

- **Oracle**은 AS-IS와 TO-BE 실행계획 아래에 각각 측정한 시간을 `Execution Time: 84.620 ms` 형식으로 한 줄씩 추가하세요. 양쪽 모두 시간이 없으면 실행 시간 비교 영역은 숨겨집니다.
- **PostgreSQL**은 `Execution Time`이 포함된 텍스트 또는 JSON 실행계획을 붙여넣으세요.
- 한쪽 시간이 누락되거나 AS-IS 시간이 0이면 변화율은 **비교 불가**로 표시됩니다.

## 분석 시 유의사항

- Optimizer Cost는 실제 실행 시간이 아닙니다. 개선안을 적용하기 전에 결과가 동일한지 확인하고 실제 실행 통계를 비교하세요.
- Oracle 인덱스 후보는 단일 테이블의 단순 AND 조건을 중심으로 제안합니다. 복잡한 JOIN, CTE, 함수 기반 인덱스, 바인드 선택도는 별도로 검토하세요. PostgreSQL은 인덱스 DDL을 자동 생성하지 않습니다.
- 생성된 DDL은 검토용이며 앱이 실행하지 않습니다. 이력은 로컬 `history.db`에 저장됩니다. 민감한 SQL이 포함된 보고서의 저장과 공유에 주의하세요.

## 자동 테스트 결과

Windows와 Python 3.13에서 아래 50건을 검증했습니다. [GitHub Actions 실행 기록](https://github.com/u-devlog/sql-performance-analyzer/actions/workflows/tests.yml)에서 실행별 결과를 확인할 수 있습니다. 상단 배지는 `main` 브랜치의 최신 상태를 표시합니다.

| 테스트 영역 | 확인한 내용 | 통과 / 전체 |
| --- | --- | ---: |
| 입력 및 메타데이터 | 빈 SQL, 구문 오류, CTE·JOIN 테이블 추출, TSV 검증, 조회 스크립트 생성 | 6 / 6 |
| 인덱스 추천 | 신규 후보, 기존 인덱스 중복 방지, OR 조건과 PostgreSQL의 자동 DDL 보류 | 4 / 4 |
| SQL 변환 및 경고 | 윤일, 연말, 잘못된 날짜, `COUNT(*)`와 `SELECT *` 경고 구분 | 5 / 5 |
| 실행계획 | Oracle 표 형식, PostgreSQL 텍스트·JSON, Cost 및 실행 시간 변화율, 누락·0 처리 | 6 / 6 |
| 데스크톱 화면 | 탭과 테마 전환, Oracle 자동 분석, PostgreSQL 비교, 메타데이터 등록, Oracle 실행 시간 누락 처리, DBMS별 실행계획 도움말 전환 | 6 / 6 |
| 데스크톱 랜덤 예시 | SQL 예시 40개 분석 및 메타데이터 확인, DBMS 전환과 직전 예시 중복 방지 | 2 / 2 |
| Excel 보고서 | 웹 내보내기, 데스크톱 기본 파일명과 연속 저장 시 중복 방지, 그래프 데이터 레이블과 색상, 누락·증가·기준값 0 처리 | 4 / 4 |
| 파일 및 이력 | Excel 내용 검증, SQLite 이력 저장·조회, 빈 보고서 저장 방지 | 3 / 3 |
| MongoDB | 선택된 계획, 오류 입력, 0과 반환 건수 차이, 웹 단일 분석, 랜덤 예시 10개와 연속 중복 방지, Excel 비교 표와 그래프 4개의 데이터 참조 | 7 / 7 |
| MySQL·MariaDB | 중첩 조인, 실행 시간, 트리, 표, 오류 입력, 메타데이터, 웹·Excel 연동 | 7 / 7 |
| **합계** | | **50 / 50** |

샘플 SQL과 실행계획을 사용했습니다. 실제 DB에서의 성능 개선과 쿼리 결과 동일성, 웹 화면은 검증 범위에 포함되지 않습니다.

로컬에서 같은 테스트를 실행하려면 프로젝트 폴더에서 다음 명령을 실행하세요.

```powershell
py -m unittest discover -s tests -v
```

## 실행 화면

PostgreSQL 주문 테이블 100만 건을 가정한 예시입니다. 실행계획과 시간은 설명을 위한 가상 수치입니다.

### 1. SQL 비교

주문일을 문자열로 변환하는 원본과 날짜 범위로 조회하는 개선안을 비교합니다.

![SQL 비교](screenshots/ui-1.png)

### 2. 메타데이터

주문 테이블의 행 수와 주문일 인덱스를 확인합니다.

![메타데이터](screenshots/ui-2.png)

### 3. 실행계획

전체 테이블 스캔과 인덱스 스캔의 실행계획을 나란히 확인합니다.

![실행계획](screenshots/ui-3.png)

### 4. 분석 결과

두 실행계획의 예상 비용과 실행 시간을 비교합니다.

![분석 결과](screenshots/ui-4.png)

### 5. 분석 이력

저장한 보고서에서 SQL과 분석 내용을 다시 확인합니다.

![분석 이력](screenshots/ui-5.png)
