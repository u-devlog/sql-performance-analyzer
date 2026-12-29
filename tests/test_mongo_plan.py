import json
import unittest
from unittest.mock import Mock
from io import BytesIO

from openpyxl import load_workbook

import mongo_plan
from web import AnalyzerHandler


class MongoPlans(unittest.TestCase):
    def test_winning_plan_only(self):
        plan = mongo_plan.parse(json.dumps({"queryPlanner": {
            "winningPlan": {"queryPlan": {"stage": "FETCH", "inputStage": {
                "stage": "IXSCAN", "indexName": "status_1"}}},
            "rejectedPlans": [{"stage": "COLLSCAN"}]}}))
        self.assertEqual(plan.nodes, [(0, 0, "FETCH", ""), (1, 1, "IXSCAN", "status_1")])
        self.assertIsNone(plan.docs)
        self.assertIsNone(plan.ms)

    def test_invalid_input(self):
        for value in ("", "not JSON", "[]", "{}", '{"queryPlanner":null}',
                      '{"winningPlan":{"stage":"IXSCAN"},"executionStats":{"totalDocsExamined":-1}}'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                mongo_plan.compare(value, "")

    def test_zero_and_different_results(self):
        raw = '{"executionStats":{"executionStages":{"stage":"COLLSCAN"},"executionTimeMillis":0,"totalDocsExamined":0,"nReturned":0}}'
        handler = Mock()
        AnalyzerHandler.analyze(handler, dict(dbms="MongoDB", beforePlan=raw,
                                              afterPlan=raw.replace('"nReturned":0', '"nReturned":1')))
        result = handler.send_json.call_args.args[1]
        self.assertIsNone(result["reduction"])
        self.assertEqual(result["beforeTime"], 0)
        self.assertIn("반환 문서 수가 다릅니다", result["report"])

    def test_web_single(self):
        handler = Mock()
        AnalyzerHandler.analyze(handler, dict(dbms="MongoDB", beforePlan='{"winningPlan":{"stage":"COLLSCAN"}}'))
        result = handler.send_json.call_args.args[1]
        self.assertEqual(result["afterNodes"], [])
        self.assertIsNone(result["beforeDocs"])
        self.assertIn("executionStats", result["report"])

    def test_excel(self):
        handler = Mock()
        raw = '{"winningPlan":{"stage":"IXSCAN"},"executionStats":{"totalDocsExamined":9,"executionTimeMillis":3}}'
        AnalyzerHandler.export(handler, dict(dbms="MongoDB", beforePlan=raw, afterPlan=raw, report="분석 결과"))
        self.assertTrue(handler.respond.call_args.kwargs["filename"].startswith("MongoDB_직접입력_"))
        book = load_workbook(BytesIO(handler.respond.call_args.args[2]))
        self.assertEqual(book.active["B6"].value, 9)
        self.assertEqual(book.active["C7"].value, 3)
        self.assertIn("실행 통계", book.sheetnames)
        book.close()
