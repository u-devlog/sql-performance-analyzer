"""Local browser interface for SQL Performance Analyzer."""

import json
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlsplit
from threading import Lock

from excel_report import build_report, export_filename
from sqlglot.errors import SqlglotError

import analyzer
import mongo_plan
import mysql_plan
from local_launch import WEB_PORT, open_desktop_window


HISTORY_PATH = Path(__file__).with_name("history.db")
DESKTOP_LOCK = Lock()


def history_db():
    connection = sqlite3.connect(HISTORY_PATH)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS history("
            "id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT)"
        )
    except sqlite3.Error:
        connection.close()
        raise
    return connection


def text_fields(data, *fields):
    if any(not isinstance(data.get(key), str) for key in fields):
        raise ValueError("입력 형식을 확인하세요.")
    return (data[key] for key in fields)


class AnalyzerHandler(BaseHTTPRequestHandler):
    def local_request(self):
        hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        return self.headers.get("Host") in hosts and self.headers.get("Origin") in (
            None, f"http://{self.headers.get('Host')}")

    def respond(self, status, content_type, body, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(filename, safe='')}")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, value):
        self.respond(status, "application/json; charset=utf-8",
                     json.dumps(value, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        if not self.local_request():
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if path == "/":
            self.respond(200, "text/html; charset=utf-8", Path(__file__).with_name("web.html").read_bytes())
        elif path == "/health":
            self.respond(200, "text/plain; charset=utf-8", b"sql-performance-analyzer")
        elif path == "/history":
            try:
                with closing(history_db()) as connection:
                    rows = connection.execute("SELECT id, created, report FROM history ORDER BY id DESC")
                    entries = [{"id": ident, "created": created, "report": report} for ident, created, report in rows]
                self.send_json(200, {"entries": entries})
            except sqlite3.Error:
                self.send_json(500, {"error": "분석 이력을 읽지 못했습니다."})
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.local_request():
            self.send_error(403)
            return
        routes = {
            "/analyze": self.analyze, "/tables": self.extract_tables,
            "/metadata/script": self.metadata_script, "/metadata/preview": self.metadata_preview,
            "/history": self.save_history, "/export": self.export,
            "/desktop": self.open_desktop,
        }
        handler = routes.get(self.path)
        if handler is None:
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "JSON 요청이 필요합니다."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2_000_000:
                raise ValueError("입력 데이터의 크기를 확인하세요.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("입력 형식을 확인하세요.")
            engines = ("Oracle", "PostgreSQL", *mysql_plan.ENGINES)
            if self.path == "/analyze":
                engines += ("MongoDB",)
            if self.path not in ("/history", "/export", "/desktop") and data.get("dbms") not in engines:
                raise ValueError("이 작업에 지원되는 DBMS를 선택하세요.")
            handler(data)
        except (ValueError, SqlglotError) as error:
            self.send_json(400, {"error": str(error)})
        except sqlite3.Error:
            self.send_json(500, {"error": "분석 이력을 저장하지 못했습니다."})

    def open_desktop(self, data):
        if self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            self.send_json(403, {"error": "로컬 웹 화면에서 실행하세요."})
            return
        with DESKTOP_LOCK:
            try:
                message = open_desktop_window()
            except OSError as error:
                self.send_json(500, {"error": str(error)})
                return
        self.send_json(200, {"message": message})

    def extract_tables(self, data):
        before, after = text_fields(data, "before", "after")
        dbms = data["dbms"]
        names = sorted(set(analyzer.tables(before, dbms) + analyzer.tables(after, dbms)))
        self.send_json(200, {"names": names})

    def metadata_script(self, data):
        owner, names = text_fields(data, "owner", "names")
        tables = [name.strip() for name in names.split(",") if name.strip()]
        self.send_json(200, {"sql": analyzer.script(owner, tables, data["dbms"])})

    def metadata_preview(self, data):
        raw, = text_fields(data, "metadata")
        tables = analyzer.metadata(raw, data["dbms"])
        preview = []
        for (owner, table), value in tables.items():
            indexes = [
                name + " : " + ", ".join(column for _, column in sorted(index["columns"]))
                for name, index in value["indexes"].items()
            ]
            preview.append("\n".join([f"{owner}.{table} | NUM_ROWS: {value['rows']}", *indexes]))
        self.send_json(200, {"preview": "\n\n".join(preview)})

    def save_history(self, data):
        report, = text_fields(data, "report")
        if not report.strip():
            raise ValueError("분석을 먼저 실행하세요.")
        with closing(history_db()) as connection, connection:
            cursor = connection.execute("INSERT INTO history(report) VALUES (?)", (report,))
        self.send_json(201, {"id": cursor.lastrowid})

    def export(self, data):
        report, = text_fields(data, "report")
        if not report.strip():
            raise ValueError("분석을 먼저 실행하세요.")
        keys = ("dbms", "before", "after", "beforePlan", "afterPlan", "title", "tip")
        details = {key: data.get(key, "") for key in keys}
        if not all(isinstance(value, str) for value in details.values()):
            raise ValueError("보고서 입력 형식을 확인하세요.")
        workbook = build_report(report, **details)
        with BytesIO() as buffer:
            workbook.save(buffer)
            self.respond(200, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         buffer.getvalue(), filename=export_filename(details["dbms"], details["title"]))

    def analyze(self, data):
        if data.get("dbms") == "MongoDB":
            before, after = text_fields({"afterPlan": "", **data}, "beforePlan", "afterPlan")
            a, b, notes, report = mongo_plan.compare(before, after)
            reduction = (a.docs - b.docs) / a.docs * 100 if a.docs and b.docs is not None else None
            self.send_json(200, {
                "before": a.summary(), "after": b.summary(), "notes": notes, "report": report,
                "beforeDocs": a.docs, "afterDocs": b.docs, "reduction": reduction,
                "beforeTime": a.ms, "afterTime": b.ms,
                "beforeNodes": a.nodes, "afterNodes": b.nodes,
            })
            return
        before, after, metadata, before_plan, after_plan = text_fields(
            data, "before", "after", "metadata", "beforePlan", "afterPlan")
        dbms = data["dbms"]
        if not before.strip():
            raise ValueError("AS-IS SQL을 입력하세요.")
        before = analyzer.extract_sql(before)
        notes = analyzer.review_notes(before, dbms)
        if after.strip():
            after = analyzer.extract_sql(after)
        else:
            after, rewrite_notes = analyzer.recommend_sql(before, dbms)
            notes.extend(rewrite_notes)
        report = analyzer.analyze(before, after, metadata, before_plan, after_plan, dbms)
        if notes:
            report = "자동 개선 후보\n" + "\n".join(notes) + "\n\n" + report
        extra = {}
        if dbms in mysql_plan.ENGINES:
            a, b = (mysql_plan.parse(plan, dbms) for plan in (before_plan, after_plan))
            before_cost, after_cost = a.value, b.value
            before_nodes, after_nodes = a.nodes, b.nodes
            extra = dict(metric=mysql_plan.METRIC, metricNote=mysql_plan.NOTE,
                         beforeTime=a.ms, afterTime=b.ms, simulated=a.simulated or b.simulated)
        else:
            before_cost, after_cost = (analyzer.cost(plan) for plan in (before_plan, after_plan))
            before_nodes, after_nodes = (analyzer.plan_nodes(plan) for plan in (before_plan, after_plan))
        reduction = None
        if before_cost is not None and before_cost > 0 and after_cost is not None:
            reduction = (before_cost - after_cost) / before_cost * 100
        self.send_json(200, {
            "before": before, "after": after, "notes": notes, "report": report,
            "beforeCost": before_cost, "afterCost": after_cost, "reduction": reduction,
            "beforeNodes": before_nodes, "afterNodes": after_nodes, **extra,
        })


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", WEB_PORT), AnalyzerHandler) as server:
        print(f"http://127.0.0.1:{WEB_PORT}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
