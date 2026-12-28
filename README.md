# SQL Performance Analyzer

[![GitHub Actions 테스트 상태](https://github.com/u-devlog/sql-performance-analyzer/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/u-devlog/sql-performance-analyzer/actions/workflows/tests.yml)

Oracle과 PostgreSQL의 SQL 및 실행계획을 비교하는 Windows 데스크톱 앱입니다. 원본 SQL만 입력해도 개선 후보를 확인할 수 있습니다.

## 실행 방법

Windows PowerShell에서 다음 명령을 실행합니다.

```powershell
py -m pip install -r requirements.txt
py main.py
```

## 웹 버전

같은 분석 엔진을 브라우저에서 사용하려면 PowerShell에서 `py web.py`를 실행하고 [로컬 웹 화면](http://127.0.0.1:8765/)을 엽니다. **Oracle 예시 불러오기**를 누르면 AS-IS와 TO-BE의 SQL 및 실행계획이 채워집니다. **분석 시작**을 눌러 Cost, 감소율, SQL 변경점과 상세 분석을 확인할 수 있습니다.

- **메타데이터**에서 **테이블 추출**을 누른 뒤 OWNER 또는 스키마를 확인하고 **스크립트 생성**을 누릅니다. 조회 SQL을 DB 도구에서 실행한 뒤 열 이름을 포함한 TSV 결과를 붙여넣고 **등록**을 누릅니다.
- **분석 결과**에서 **Excel 저장**을 누르면 보고서를 다운로드합니다. **이력 저장**을 누르면 데스크톱 앱과 같은 로컬 `history.db`에 보고서를 저장합니다. **분석 이력** 탭에서 저장한 보고서를 열 수 있습니다.

[Oracle 예시 결과 바로 열기](http://127.0.0.1:8765/?example=oracle)

가상 Oracle 실행계획의 Cost가 1,200에서 30으로 줄어드는 예시입니다.

![웹 버전 Oracle 분석 결과](screenshots/web-results.png)

같은 PC에서 데스크톱의 **웹 실행하기**는 로컬 웹 서버를 시작하고 기본 브라우저를 엽니다. 웹의 **앱 실행하기**는 로컬 웹 서버를 실행 중인 Windows 사용자 세션에서 데스크톱 앱을 시작합니다.

## SQL 비교

1. 오른쪽 상단에서 **DBMS**를 선택합니다. **테마**는 시스템 설정(System), 밝게(Light), 어둡게(Dark) 중 선택할 수 있습니다.
2. 왼쪽 **AS-IS SQL**에 원본을 붙여넣습니다. 직접 작성한 개선안이 있다면 오른쪽 **TO-BE SQL**에 입력합니다. 비워 두면 앱이 개선 후보를 제안합니다.
3. 오른쪽 아래 **분석 시작**을 누릅니다. **분석 결과**에서 종합 분석, SQL 변경점, 실행계획, 인덱스 추천, 상세 로그를 확인합니다.

## 메타데이터와 실행계획 추가

- **메타데이터** 탭에서 **테이블 추출**을 누르고 OWNER와 테이블명을 확인합니다. **스크립트 생성** 후 SQL을 복사해 DB 도구에서 직접 실행합니다. 열 이름을 포함한 조회 결과를 탭으로 구분해 붙여넣고 **등록**을 누릅니다.
- **실행계획** 탭에 원본과 개선안의 실행계획을 각각 붙여넣습니다. **분석 결과**에서 **분석 실행**을 누르면 입력한 자료로 다시 분석합니다.
- **Excel 저장**으로 보고서를 내보내거나 **이력 저장**으로 로컬에 보관합니다. **분석 이력**에서 **새로고침**을 누르면 저장된 보고서가 표시됩니다.

## 분석 시 유의사항

- Optimizer Cost는 실제 실행 시간이 아닙니다. 개선안을 적용하기 전에 결과가 동일한지 확인하고 실제 실행 통계를 비교하세요.
- Oracle 인덱스 후보는 단일 테이블의 단순 AND 조건을 중심으로 제안합니다. 복잡한 JOIN, CTE, 함수 기반 인덱스, 바인드 선택도는 별도로 검토하세요. PostgreSQL은 인덱스 DDL을 자동 생성하지 않습니다.
- 생성된 DDL은 검토용이며 앱이 실행하지 않습니다. 이력은 로컬 `history.db`에 저장됩니다. 민감한 SQL이 포함된 보고서의 저장과 공유에 주의하세요.

## 자동 테스트 결과

[GitHub Actions 실행 #5](https://github.com/u-devlog/sql-performance-analyzer/actions/runs/52209464547)에서 Windows와 Python 3.13으로 테스트 27건을 실행해 모두 통과했습니다. 상단 배지는 `main` 브랜치의 최신 상태를 표시합니다.

| 테스트 영역 | 확인한 내용 | 통과 / 전체 |
| --- | --- | ---: |
| 입력 및 메타데이터 | 빈 SQL, 구문 오류, CTE·JOIN 테이블 추출, TSV 검증, 조회 스크립트 생성 | 6 / 6 |
| 인덱스 추천 | 신규 후보, 기존 인덱스 중복 방지, OR 조건과 PostgreSQL의 자동 DDL 보류 | 4 / 4 |
| SQL 변환 및 경고 | 윤일, 연말, 잘못된 날짜, `COUNT(*)`와 `SELECT *` 경고 구분 | 5 / 5 |
| 실행계획 | Oracle 표 형식, PostgreSQL 텍스트·JSON, Cost 감소율과 0 처리 | 5 / 5 |
| 데스크톱 화면 | 탭과 테마 전환, Oracle 자동 분석, PostgreSQL 비교, 메타데이터 등록 | 4 / 4 |
| 파일 및 이력 | Excel 내용 검증, SQLite 이력 저장·조회, 빈 보고서 저장 방지 | 3 / 3 |
| **합계** | | **27 / 27** |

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
