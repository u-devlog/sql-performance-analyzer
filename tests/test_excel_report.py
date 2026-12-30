import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from openpyxl import load_workbook

from excel_report import build_report, export_filename
from web import AnalyzerHandler


class ExcelReport(unittest.TestCase):
    def test_web_export(self):
        handler = Mock()
        AnalyzerHandler.export(handler, dict(
            report="실행계획 비교\n=1+2", dbms="PostgreSQL", title="연간 입사자",
            before="SELECT 1", after="SELECT 2",
            beforePlan="Seq Scan (cost=0.00..22500.00 rows=100)\nExecution Time: 201.804 ms",
            afterPlan="Index Scan (cost=0.42..1320.00 rows=100)\nExecution Time: 27.349 ms"))
        self.assertRegex(handler.respond.call_args.kwargs["filename"],
                         r"^PostgreSQL_연간 입사자_\d{8}_\d{6}_\d{3}\.xlsx$")
        book = load_workbook(BytesIO(handler.respond.call_args.args[2]))
        self.assertEqual(book.sheetnames, ["성능 요약", "SQL 비교", "Analysis"])
        summary = book.active
        self.assertEqual(len(summary._charts), 2)
        for chart in summary._charts:
            self.assertTrue(chart.dLbls.showVal)
            self.assertEqual(chart.dLbls.dLblPos, "outEnd")
        self.assertEqual(summary["B6"].value, 22500)
        self.assertAlmostEqual(summary["E7"].value, (27.349 - 201.804) / 201.804)
        self.assertEqual(summary["F7"].value, "감소")
        self.assertIn("가상", summary["A2"].value)
        self.assertEqual(book["SQL 비교"]["D4"].value, "SELECT 2")
        self.assertEqual(book["Analysis"]["A3"].data_type, "s")
        book.close()

    def test_export_filename(self):
        with patch("excel_report._last_export_ms", 0), patch("excel_report.time_ns", return_value=1700000000123000000):
            first = export_filename("Oracle", "주문/조회")
            second = export_filename("Oracle", "주문/조회")
            self.assertRegex(first, r"^Oracle_주문_조회_\d{8}_\d{6}_123\.xlsx$")
            self.assertEqual(second, first.replace("_123.xlsx", "_124.xlsx"))
            self.assertTrue(export_filename("PostgreSQL", "").startswith("PostgreSQL_직접입력_"))

    def test_missing_and_increased_metrics(self):
        summary = build_report("예시", beforePlan="Cost: 0", afterPlan="Cost: 10").active
        self.assertEqual(len(summary._charts), 1)
        self.assertEqual(summary["E6"].value, "비교 불가")
        self.assertEqual(summary["F6"].value, "증가")
        self.assertEqual(summary["B7"].value, "미입력")
        self.assertEqual(summary["F7"].value, "비교 불가")
        self.assertNotEqual(summary["F6"].fill.fgColor, summary["F7"].fill.fgColor)
