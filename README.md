# SQL Performance Analyzer
Oracle SQL 정적 분석 및 실행계획 비교 MVP.

Windows PowerShell:

```powershell
py -m pip install -r requirements.txt
py main.py
```

SQL 비교 → 메타데이터 탭에서 테이블 추출, OWNER 확인, 스크립트 생성 → DB 도구에서 직접 조회 후 헤더 포함 TSV 붙여넣기 → 등록 → 실행계획 입력 → 분석 결과 탭에서 분석 실행.

Oracle만 지원. 단일 테이블의 단순 AND 조건에 대한 보수적인 인덱스 후보 생성. 함수 기반 인덱스, 복잡한 JOIN, CTE, 바인드 선택도, 실제 실행 통계 자동 분석, 영어 UI는 미지원. Cost는 실제 성능이 아님. 생성 DDL은 검토용이며 자동 실행하지 않음. 이력은 로컬 history.db에 저장되므로 민감한 SQL을 저장하거나 공유하지 않도록 주의.
