# SQL Performance Analyzer
Oracle SQL 정적 분석 및 실행계획 비교 MVP.

Windows PowerShell:

```powershell
py -m pip install -r requirements.txt
py main.py
```

SQL 비교 → 메타데이터 탭에서 테이블 추출, OWNER 확인, 스크립트 생성 → DB 도구에서 직접 조회 후 헤더 포함 TSV 붙여넣기 → 등록 → 실행계획 입력 → 분석 결과 탭에서 분석 실행.

Oracle만 지원. 단일 테이블의 단순 AND 조건에 대한 보수적인 인덱스 후보 생성. 함수 기반 인덱스, 복잡한 JOIN, CTE, 바인드 선택도, 실제 실행 통계 자동 분석, 영어 UI는 미지원. Cost는 실제 성능이 아님. 생성 DDL은 검토용이며 자동 실행하지 않음. 이력은 로컬 history.db에 저장되므로 민감한 SQL을 저장하거나 공유하지 않도록 주의.

## 실행 화면

### 1. SQL 비교
AS-IS 및 TO-BE SQL 입력과 DBMS 선택

![SQL 비교](screenshots/img_261209_01.webp)

### 2. 메타데이터
테이블 자동 추출, 메타데이터 조회 스크립트 생성 및 등록

![메타데이터](screenshots/img_261209_02.webp)

### 3. 실행계획
AS-IS 및 TO-BE 실행계획 입력

![실행계획](screenshots/img_261209_03.PNG)

### 4. 분석 결과
Optimizer Cost, 실행 시간, SQL 변경사항 및 개선 방향 분석

![분석 결과](screenshots/img_261209_04.webp)

### 5. 분석 이력
분석 결과 저장 및 이력 조회

![분석 이력](screenshots/img_261209_05.webp)

※ 실행 화면은 음식 주문 100만 건을 가정한 테스트 데이터이며,
실제 운영 환경에서 측정한 성능 수치는 아닙니다.