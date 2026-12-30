# SQL Performance Analyzer

[![GitHub Actions 테스트 상태](https://github.com/u-devlog/sql-performance-analyzer/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/u-devlog/sql-performance-analyzer/actions/workflows/tests.yml)

Oracle, PostgreSQL, MySQL, MariaDB의 SQL과 실행계획, MongoDB의 explain JSON을 웹과 Windows 데스크톱에서 분석합니다.

## 실행 방법

Windows PowerShell에서 의존성을 설치합니다.

```powershell
py -m pip install -r requirements.txt
```

- **데스크톱** — `py main.py`를 실행합니다.
- **웹** — `py web.py`를 실행한 뒤 [로컬 웹 화면](http://127.0.0.1:8765/)을 엽니다.

DB별 입력 형식, 랜덤 예시, Excel 보고서와 테스트 방법은 [사용 가이드](docs/usage.md)를 참고하세요.

[프로젝트 구조](docs/architecture.md) · [작업일지](docs/work-log.md)

## 대표 화면

학습용 Oracle 실행계획의 AS-IS와 TO-BE를 비교한 웹 화면입니다.

![웹 버전 Oracle 분석 결과](screenshots/web-results.png)
