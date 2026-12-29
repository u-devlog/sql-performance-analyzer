import unittest

import analyzer as a


SQL = "SELECT id FROM orders WHERE status = 'PAID' AND amount > 10"
HEADER = "OWNER\tTABLE_NAME\tINDEX_NAME\tCOLUMN_NAME\tCOLUMN_POSITION\tSTATUS\n"
META = HEADER + "APP\tORDERS\tIX_ID\tID\t1\tVALID"
PG = "PostgreSQL"


class Inputs(unittest.TestCase):
    def test_empty_sql(self):
        with self.assertRaises(ValueError):
            a.analyze("", "", "", "", "")

    def test_invalid_sql(self):
        self.assertIn("파싱 실패", a.analyze("SELECT * FROM", "", "", "", ""))

    def test_cte_join(self):
        sql = "WITH x AS (SELECT id FROM orders) SELECT * FROM x JOIN items i ON i.id=x.id"
        self.assertEqual(a.tables(sql), ["ITEMS", "ORDERS"])

    def test_missing_headers(self):
        with self.assertRaises(ValueError):
            a.metadata("TABLE_NAME\nORDERS")

    def test_truncated_row(self):
        with self.assertRaises(ValueError):
            a.metadata(HEADER + "APP\tORDERS")

    def test_scripts(self):
        self.assertIn("ALL_TABLES", a.script("app", ["orders"]))
        self.assertIn("pg_class", a.script("public", ["orders"], PG))


class Recommendations(unittest.TestCase):
    def test_new_index(self):
        self.assertIn("ON APP.ORDERS (STATUS, AMOUNT)", a.analyze(SQL, "", META, "", ""))

    def test_existing_index(self):
        meta = HEADER + "APP\tORDERS\tIX\tAMOUNT\t2\tVALID\nAPP\tORDERS\tIX\tSTATUS\t1\tVALID"
        report = a.analyze(SQL, "", meta, "", "")
        self.assertIn("기존 인덱스 후보: IX", report)
        self.assertNotIn("CREATE INDEX", report)

    def test_or_no_ddl(self):
        self.assertNotIn("CREATE INDEX", a.analyze(SQL.replace(" AND ", " OR "), "", META, "", ""))

    def test_pg_no_ddl(self):
        self.assertNotIn("CREATE INDEX", a.analyze(SQL, "", META, "", "", PG))

    def test_leap_day(self):
        sql = "SELECT id FROM orders WHERE TO_CHAR(dt,'YYYYMMDD')='20240229'"
        result = a.recommend_sql(sql)[0]
        self.assertIn("2024-02-29", result)
        self.assertIn("2024-03-01", result)

    def test_december(self):
        sql = "SELECT id FROM orders WHERE TO_CHAR(dt,'YYYYMM')='202512'"
        self.assertIn("2026-01-01", a.recommend_sql(sql)[0])

    def test_invalid_date(self):
        sql = "SELECT id FROM orders WHERE TO_CHAR(dt,'YYYYMMDD')='20250229'"
        self.assertEqual(a.recommend_sql(sql)[0], sql)

    def test_count_star(self):
        notes = a.review_notes("SELECT COUNT(*) FROM orders")
        self.assertNotIn("별표 조회", " ".join(notes))

    def test_select_star(self):
        self.assertIn("별표 조회", " ".join(a.review_notes("SELECT * FROM orders")))


class Plans(unittest.TestCase):
    def test_oracle(self):
        plan = "| Id | Operation | Name | Rows | Cost (%CPU) |\n| 0 | SELECT STATEMENT | | 5 | 1,200 (1) |\n|* 1 |  TABLE ACCESS FULL | ORDERS | 5 | 1200 |"
        self.assertEqual(a.cost(plan), 1200)
        self.assertEqual(a.plan_nodes(plan)[1][3], "ORDERS")

    def test_pg_text(self):
        plan = "Seq Scan on orders  (cost=0.00..12.50 rows=10 width=8)\nExecution Time: 0.52 ms"
        self.assertEqual(a.cost(plan), 12.5)
        self.assertEqual(a.execution_time(plan), 0.52)
        self.assertEqual(len(a.plan_nodes(plan)), 1)

    def test_pg_json(self):
        plan = '[{"Plan":{"Node Type":"Sort","Total Cost":42,"Plans":[{"Node Type":"Seq Scan","Relation Name":"orders"}]},"Execution Time":3.2}]'
        self.assertEqual(a.cost(plan), 42)
        self.assertEqual(a.execution_time(plan), 3.2)
        self.assertEqual(a.plan_nodes(plan)[1], (1, 1, "Seq Scan", "orders"))

    def test_cost_reduction(self):
        self.assertIn("75.00%", a.analyze(SQL, "", "", "Cost: 100", "Cost: 25"))

    def test_timing_summary(self):
        before = '[{"Plan": {}, "Execution Time": 10.0}]'
        self.assertEqual(a.timing_summary(before, "Execution Time: 12.5 ms")[2], "실행 시간 증가율 25.00%")
        self.assertIn("100.00%", a.timing_summary(before, "Execution Time: 0 ms")[2])
        for first, second in [(before, ""), ("Execution Time: 0 ms", before)]:
            self.assertIn("비교 불가", a.timing_summary(first, second)[2])

    def test_zero_cost(self):
        self.assertIn("비교 불가", a.analyze(SQL, "", "", "Cost: 0", "Cost: 25"))
