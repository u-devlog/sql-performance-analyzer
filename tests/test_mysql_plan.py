import json
import unittest
from unittest.mock import Mock
from io import BytesIO

from openpyxl import load_workbook

import analyzer
import mysql_plan
from web import AnalyzerHandler


class MySQLFamily(unittest.TestCase):
    def test_mysql_join(self):
        raw = json.dumps({"query_block": {"cost_info": {"query_cost": "14.25"},
            "ordering_operation": {"using_filesort": True, "nested_loop": [
                {"table": {"table_name": "a", "access_type": "ALL", "rows_examined_per_scan": 95}},
                {"table": {"table_name": "b", "access_type": "ref", "key": "idx_a",
                           "rows_examined_per_scan": 3, "rows_produced_per_join": 285}}]}}})
        plan = mysql_plan.parse(raw, "MySQL")
        self.assertEqual((plan.value, plan.cost, plan.ms), (95, 14.25, None))
        self.assertIn("idx_a", plan.nodes[-1][3])
        self.assertEqual(plan.nodes[0][2], "filesort")

    def test_maria_time(self):
        raw = json.dumps({"query_block": {"r_total_time_ms": 8.46, "nested_loop": [
            {"table": {"table_name": "t", "access_type": "range", "rows": 35,
                       "r_rows": 29, "r_total_time_ms": 7.9}}]}})
        plan = mysql_plan.parse(raw, "MariaDB")
        self.assertEqual((plan.value, plan.ms), (35, 8.46))

    def test_tree(self):
        raw = """-> Filter: (t.x > 0)  (cost=90 rows=9)
    (actual time=0.035..1.24 rows=8 loops=1)
    -> Table scan on t  (cost=73 rows=120) (actual time=0.02..1.1 rows=120 loops=1)"""
        plan = mysql_plan.parse(raw, "MySQL")
        self.assertEqual((plan.ms, plan.value), (1.24, 120))
        self.assertEqual(len(plan.nodes), 2)

    def test_table_forms(self):
        for engine in mysql_plan.ENGINES:
            plan = mysql_plan.parse("id\ttable\ttype\tkey\trows\tExtra\n1\tT\tALL\tNULL\t0\tUsing filesort", engine)
            self.assertEqual(plan.value, 0)
            self.assertIsNone(plan.ms)
            self.assertEqual(plan.nodes[-1][2], "filesort")
            plan = mysql_plan.parse("| table | type | key | rows |\n+-----+\n| t | ref | idx | 9 |", engine)
            self.assertEqual(plan.value, 9)
            self.assertIn("idx", plan.nodes[0][3])

    def test_invalid(self):
        for text in ("{", "not a plan", "{}", "table type rows\nt ALL -1"):
            with self.assertRaises(ValueError):
                mysql_plan.parse(text, "MySQL")

    def test_metadata(self):
        for engine in mysql_plan.ENGINES:
            self.assertEqual(analyzer.tables("SELECT * FROM `LineItems` LIMIT 3", engine), ["LineItems"])
            sql = analyzer.script("", ["LineItems"], engine)
            self.assertIn("information_schema.STATISTICS", sql)
            self.assertIn("DATABASE()", sql)
            self.assertNotIn("ALL_INDEXES", sql)

    def test_web_and_excel(self):
        for dbms in mysql_plan.ENGINES:
            data = dict(dbms=dbms, before="SELECT id FROM t", after="", metadata="",
                        beforePlan="table type rows\nt ALL 120", afterPlan="table type rows\nt ref 6")
            handler = Mock()
            AnalyzerHandler.analyze(handler, data)
            result = handler.send_json.call_args.args[1]
            self.assertEqual(result["reduction"], 95)
            self.assertIn("전체 스캔", result["report"])
            self.assertNotIn("CREATE INDEX", result["report"])
            AnalyzerHandler.export(handler, {**data, **result})
            self.assertTrue(handler.respond.call_args.kwargs["filename"].startswith(dbms + "_"))
            book = load_workbook(BytesIO(handler.respond.call_args.args[2]))
            self.assertEqual(book.active["A6"].value, mysql_plan.METRIC)
            self.assertEqual(book.active["C6"].value, 6)
            self.assertEqual(len(book.active._charts), 1)
            book.close()
