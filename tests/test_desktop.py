import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook
import main as ui


def tearDownModule():
    ui.app.destroy()


class Desktop(unittest.TestCase):
    def setUp(self):
        for box in (ui.before, ui.after, ui.pb, ui.pa, ui.raw, ui.result, ui.history):
            ui.put(box, "")
        ui.dbms.set("Oracle")
        ui.tabs.set("SQL 비교")
        ui.app.update()

    def test_mongo_example(self):
        self.addCleanup(ui.dbms.set, "Oracle")
        ui.put(ui.before, "SELECT 1")
        ui.dbms.set("MongoDB")
        self.addCleanup(ui.last_examples.clear)
        ui.last_examples.clear()
        with patch.object(ui.random, "choice", side_effect=lambda items: items[0]):
            ui.load_example()
        ui.run()
        self.assertIn("IXSCAN status_1", ui.get(ui.result))
        self.assertIn("12,500", ui.get(ui.result))
        self.assertEqual(ui.export_snapshot["dbms"], "MongoDB")
        self.assertEqual(ui.get(ui.before), "SELECT 1")
        ui.put(ui.mongo_after, "")
        ui.run()
        self.assertEqual(ui.export_snapshot["title"], "")
        self.assertNotIn("IXSCAN", ui.get(ui.result))

    def test_mongo_random_examples(self):
        self.addCleanup(ui.dbms.set, "Oracle")
        self.addCleanup(ui.last_examples.clear)
        ui.last_examples.clear()
        cases = ui.read_examples()["MongoDB"]
        self.assertEqual(len(cases), 10)
        self.assertEqual(len({c["title"] for c in cases}), 10)
        self.assertEqual(len({c["beforePlan"] for c in cases}), 10)
        ui.dbms.set("MongoDB")
        for i, case in enumerate(cases):
            with self.subTest(title=case["title"]):
                with patch.object(ui.random, "choice", return_value=case) as pick:
                    ui.load_example()
                choices = pick.call_args.args[0]
                self.assertEqual(len(choices), 9 if i else 10)
                if i:
                    self.assertNotIn(cases[i-1], choices)
                self.assertIn(case, choices)
                a, b, _, _ = ui.mongo_plan.compare(ui.get(ui.mongo_before), ui.get(ui.mongo_after))
                self.assertEqual(a.returned, b.returned)
                self.assertLess(b.docs, a.docs)
                self.assertLess(b.ms, a.ms)
        ui.run()
        self.assertEqual(ui.export_snapshot["title"], cases[-1]["title"])
        ui.dbms.set("Oracle")
        ui.load_example()
        ui.dbms.set("MongoDB")
        with patch.object(ui.random, "choice", side_effect=lambda items: items[0]) as pick:
            ui.load_example()
        self.assertNotIn(cases[-1], pick.call_args.args[0])

    def test_plan_guide(self):
        ui.tabs.set("실행계획")
        self.assertFalse(ui.guide_panel.winfo_manager())
        ui.guide_button.invoke()
        try:
            ui.app.update()
            self.assertTrue(ui.guide_panel.winfo_ismapped())
            self.assertIn("DBMS_XPLAN.DISPLAY", ui.guide_query.cget("text"))
            ui.dbms.set("PostgreSQL")
            self.assertIn("pgAdmin", ui.guide_tools.cget("text"))
            self.assertIn("EXPLAIN SELECT", ui.guide_query.cget("text"))
            self.assertIn("실제로", ui.guide_note.cget("text"))
        finally:
            ui.guide_button.invoke()
        self.assertFalse(ui.guide_panel.winfo_manager())

    def test_example_catalog(self):
        catalog = ui.read_examples()
        self.assertEqual(set(catalog), {"Oracle", "PostgreSQL", "MySQL", "MariaDB", "MongoDB"})
        catalog.pop("MongoDB")
        for engine, cases in catalog.items():
            self.assertEqual(len(cases), 10)
            self.assertEqual(len({c["before"] for c in cases}), 10)
            for case in cases:
                with self.subTest(title=case["title"]):
                    self.assertEqual(case["dbms"], engine)
                    report = ui.analyzer.analyze(case["before"], case["after"], case["metadata"],
                                                 case["beforePlan"], case["afterPlan"], engine)
                    if engine in ui.mysql_plan.ENGINES:
                        self.assertIn("최대 예상 행 수", report)
                        a, b = [ui.mysql_plan.parse(case[key], engine) for key in ("beforePlan", "afterPlan")]
                        self.assertGreater(a.value, b.value)
                        self.assertGreater(a.ms, b.ms)
                        self.assertTrue(ui.analyzer.metadata(case["metadata"], engine))
                        continue
                    self.assertIn("Optimizer Cost:", report)
                    title, times, change = ui.analyzer.timing_summary(case["beforePlan"], case["afterPlan"])
                    self.assertIn("가상", title)
                    self.assertGreater(times[0][1], times[1][1])
                    self.assertGreater(times[1][1], 0)
                    self.assertIn("감소율", change)
                    self.assertTrue(ui.analyzer.metadata(case["metadata"], engine))

    def test_random_examples(self):
        self.addCleanup(ui.last_examples.clear)
        ui.last_examples.clear()
        previous = {}
        with patch.object(ui.random, "choice", side_effect=lambda choices: choices[0]):
            for engine in ("Oracle", "PostgreSQL", "MySQL", "MariaDB") * 2:
                original = ui.get(ui.before)
                ui.dbms.set(engine)
                self.assertEqual(ui.get(ui.before), original)
                self.assertEqual(ui.example_button.cget("text"), engine + " 랜덤 예시")
                ui.load_example()
                case = ui.current_example()
                self.assertEqual(case["dbms"], engine)
                self.assertNotEqual(case, previous.get(engine))
                previous[engine] = case
                self.assertEqual(ui.names.get(), case["table"])
                self.assertIn(case["table"].upper(), ui.get(ui.preview))
                self.assertFalse(ui.get(ui.result))
                ui.run()
                self.assertIn(case["tip"], ui.get(ui.result))
                self.assertIn("실행 시간 비교 · 가상 예시", ui.get(ui.result))
                for key in ("beforePlan", "afterPlan"):
                    ms = (ui.mysql_plan.parse(case[key], engine).ms if engine in ui.mysql_plan.ENGINES
                          else ui.analyzer.execution_time(case[key]))
                    self.assertIn(ui.format_ms(ms), ui.get(ui.result))
                ui.app.update()
        ui.put(ui.before, "SELECT 1")
        self.assertIsNone(ui.current_example())

    def test_oracle_partial_timing(self):
        ui.put(ui.before, "SELECT id FROM orders")
        ui.put(ui.pb, "Cost: 810")
        ui.put(ui.pa, "Cost: 32")
        ui.run()
        self.assertNotIn("실행 시간 비교", ui.get(ui.result))
        ui.put(ui.pb, "Cost: 810\nExecution Time: 84.620 ms")
        ui.run()
        self.assertIn("84.620 ms", ui.get(ui.result))
        self.assertIn("비교 불가", ui.get(ui.result))

    def test_tabs_and_theme(self):
        for theme in ("Light", "Dark"):
            ui.ctk.set_appearance_mode(theme)
            for title, page in ui.tabs.pages.items():
                ui.tabs.set(title)
                ui.app.update()
                self.assertTrue(page.winfo_ismapped())

    def test_oracle_auto(self):
        ui.put(ui.before, "SELECT id FROM orders")
        ui.run()
        ui.app.update()
        self.assertTrue(ui.tabs.tab("분석 결과").winfo_ismapped())
        self.assertIn("인덱스 분석", ui.get(ui.result))

    def test_pg_compare(self):
        ui.dbms.set("PostgreSQL")
        ui.put(ui.before, "SELECT * FROM orders")
        ui.put(ui.after, "SELECT id FROM orders")
        ui.put(ui.pb, "Seq Scan on orders (cost=0.00..80.00 rows=10 width=8)")
        ui.put(ui.pa, "Index Scan using idx on orders (cost=0.00..40.00 rows=10 width=4)")
        ui.run()
        self.assertIn("50.00%", ui.get(ui.result))
        self.assertIn("+SELECT id", ui.get(ui.result))

    def test_metadata(self):
        ui.put(ui.before, "SELECT id FROM orders")
        ui.extract()
        ui.generate()
        self.assertIn("ORDERS", ui.get(ui.query))
        ui.put(ui.raw, "OWNER\tTABLE_NAME\tINDEX_NAME\tCOLUMN_NAME\tCOLUMN_POSITION\tSTATUS\nAPP\tORDERS\tIX_ID\tID\t1\tVALID")
        ui.register()
        self.assertIn("IX_ID : ID", ui.get(ui.preview))

    def test_excel_filenames(self):
        with tempfile.TemporaryDirectory() as tmp:
            def choose_path(**options):
                return str(Path(tmp) / options["initialfile"])

            for engine in ("Oracle", "PostgreSQL", "MySQL", "MariaDB"):
                ui.dbms.set(engine)
                ui.load_example()
                title = ui.current_example()["title"]
                ui.run()
                ui.dbms.set("Oracle" if engine == "PostgreSQL" else "PostgreSQL")
                with patch.object(ui.filedialog, "asksaveasfilename", side_effect=choose_path):
                    ui.export()
                    ui.export()
                paths = list(Path(tmp).glob(engine + "_*.xlsx"))
                self.assertEqual(len(paths), 2)
                for path in paths:
                    self.assertTrue(path.name.startswith(f"{engine}_{title}_"))
                    self.assertRegex(path.name, r"_\d{8}_\d{6}_\d{3}\.xlsx$")

    def test_excel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.xlsx"
            lines = ["분석 결과", "=1+2", "SELECT id FROM orders"]
            ui.put(ui.result, "\n".join(lines))
            with patch.object(ui.filedialog, "asksaveasfilename", return_value=str(path)) as dialog:
                ui.export()
            self.assertTrue(dialog.call_args.kwargs["initialfile"].startswith("Oracle_직접입력_"))
            workbook = load_workbook(path)
            try:
                cells = [cell for cell in workbook["Analysis"]["A"][1:] if cell.value is not None]
                self.assertEqual([cell.value for cell in cells], lines)
                self.assertEqual(cells[1].data_type, "s")
            finally:
                workbook.close()

    def test_history(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(ui, "__file__", str(Path(tmp) / "main.py")):
            for report in ("첫 보고서", "둘째 보고서"):
                ui.put(ui.result, report)
                ui.save()
            ui.put(ui.history, "")
            ui.refresh()
            text = ui.get(ui.history)
            self.assertLess(text.index("둘째 보고서"), text.index("첫 보고서"))

    def test_empty_report(self):
        with self.assertRaises(ValueError):
            ui.save()
