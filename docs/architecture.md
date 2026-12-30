# 프로젝트 구조

웹과 Windows 데스크톱은 같은 Python 분석 모듈과 Excel 보고서 생성기를 사용합니다. 실행 방법과 DB별 입력 형식은 [사용 가이드](usage.md)에 있습니다.

| 경로 | 역할 |
| --- | --- |
| [`main.py`](../main.py) | Windows 데스크톱 화면과 분석·이력·Excel 작업 |
| [`web.py`](../web.py), [`web.html`](../web.html) | 로컬 HTTP 서버와 브라우저 화면. 실행계획 도움말과 예시 데이터는 `web.html`에 있으며 데스크톱에서도 읽습니다. |
| [`analyzer.py`](../analyzer.py) | SQL 추출·비교, 메타데이터 처리, 개선 후보 및 인덱스 검토 |
| [`mysql_plan.py`](../mysql_plan.py), [`mongo_plan.py`](../mongo_plan.py) | MySQL·MariaDB 및 MongoDB 실행계획 해석 |
| [`excel_report.py`](../excel_report.py) | 웹과 데스크톱에서 공통으로 사용하는 Excel 보고서 및 차트 생성 |
| [`local_launch.py`](../local_launch.py) | 웹 서버와 데스크톱 앱 실행, Windows의 기존 데스크톱 창 검색·표시 |
| [`tests/`](../tests/), [`.github/workflows/tests.yml`](../.github/workflows/tests.yml) | 분석, 화면, 보고서 테스트와 Windows CI |
| [`examples/`](../examples/), [`screenshots/`](../screenshots/) | 샘플 Excel 보고서와 문서용 화면 캡처 |

## 데이터 흐름

1. 화면에서 SQL과 실행계획 또는 MongoDB explain JSON을 받습니다. 웹은 브라우저에서 로컬 서버로 입력을 보내고, 데스크톱은 분석 함수를 직접 호출합니다.
2. DBMS에 맞는 모듈이 입력과 실행계획을 분석합니다. 앱은 사용자가 붙여넣은 데이터를 처리하며 실행계획 수집은 DB 도구에서 합니다.
3. 결과는 화면에 표시됩니다. **이력 저장**은 웹과 데스크톱이 공유하는 로컬 `history.db`에 보고서를 기록하고, **Excel 저장**은 공통 생성기로 `.xlsx` 파일을 만듭니다.
