"""Shared Excel export for the desktop and local web application."""
import re
from datetime import datetime
from threading import Lock
from time import time_ns
from itertools import zip_longest
from openpyxl.chart.series import SeriesLabel
from openpyxl.chart.label import DataLabelList
from math import ceil, isfinite
from unicodedata import east_asian_width

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import analyzer
import mongo_plan
import mysql_plan

EXPORT_LOCK = Lock()
_last_export_ms = 0


def export_filename(dbms, title):
    global _last_export_ms
    # Serialize timestamps within this process, including simultaneous requests.
    with EXPORT_LOCK:
        stamp = _last_export_ms = max(time_ns() // 1_000_000, _last_export_ms + 1)
    seconds, millis = divmod(stamp, 1000)
    date = datetime.fromtimestamp(seconds).strftime("%Y%m%d_%H%M%S")
    engine = dbms if dbms in ("Oracle", "PostgreSQL", "MongoDB", *mysql_plan.ENGINES) else "SQL"
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", title)[:60].strip(" ._") or "직접입력"
    return f"{engine}_{name}_{date}_{millis:03d}.xlsx"


NAVY, BLUE, TEAL, RED = "162E49", "4165C4", "087660", "B83D35"
INK, PALE, WHITE = "223952", "F1F5FA", "FFFFFF"


def write(sheet, row, col, value, bg=WHITE, fg=INK, size=11, bold=False, align="left"):
    cell = sheet.cell(row, col, value)
    if isinstance(value, str):
        cell.data_type = "s"  # SQL and pasted lines must never become Excel formulas.
    cell.font = Font(name="Malgun Gothic", size=size, bold=bold, color=fg)
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=True, indent=1)
    return cell


def banner(sheet, row, text, bg=NAVY, fg=WHITE, size=12, height=30):
    sheet.merge_cells(start_row=row, end_row=row, start_column=1, end_column=6)
    write(sheet, row, 1, text, bg, fg, size, True)
    sheet.row_dimensions[row].height = height


def setup(sheet, color, freeze):
    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.sheet_properties.tabColor = color
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.freeze_panes = freeze
    for i in range(1, 7):
        sheet.column_dimensions[get_column_letter(i)].width = 20


def chart(sheet, row, col, title, after_color, top, bottom):
    plot = BarChart()
    plot.type = "bar"
    plot.title = title
    plot.legend.position = "b"
    plot.y_axis.scaling.min = 0
    # Leave space beyond both bars, including when one value is zero.
    maximum = max(sheet.cell(row, col_idx).value for col_idx in (2, 3))
    plot.y_axis.scaling.max = maximum * 1.45 if maximum else 1
    plot.dLbls = DataLabelList(dLblPos="outEnd", showVal=True, showLegendKey=False,
                              showSerName=False, showCatName=False)
    plot.x_axis.delete = True
    plot.y_axis.majorGridlines = None
    plot.legend.overlay = False
    plot.title.overlay = False
    plot.gapWidth = 120
    plot.overlap = -25
    plot.varyColors = False
    plot.add_data(Reference(sheet, min_row=row, max_row=row, min_col=2, max_col=3))
    for series, name, color in zip(plot.series, ("AS-IS", "TO-BE"), (BLUE, after_color)):
        series.tx = SeriesLabel(v=name)
        series.graphicalProperties = GraphicalProperties(solidFill=color)
        series.graphicalProperties.line.noFill = True
    plot.anchor = TwoCellAnchor(
        _from=AnchorMarker(col=col, row=top - 1, colOff=40000),
        to=AnchorMarker(col=col + 3, row=bottom, colOff=-40000))
    sheet.add_chart(plot)


def metric(sheet, row, title, before, after, fmt, col, top=10, bottom=22, check_count=False):
    valid = before is not None and after is not None
    delta = after - before if valid else None
    rate = delta / before if valid and before else None
    status = "비교 불가" if not valid else "감소" if delta < 0 else "증가" if delta > 0 else "동일"
    fg, bg = {"감소": (TEAL, "DDF5EC"), "증가": (RED, "FDE9E7")}.get(status, (INK, PALE))
    if check_count and valid and delta != 0:
        status, fg, bg = "건수 확인", "995400", "FFF1CF"
    sheet.row_dimensions[row].height = 36
    write(sheet, row, 1, title, PALE, bold=True)
    for i, value in enumerate((before, after, delta, rate), 2):
        fill, color = ("EAF0FF", BLUE) if i == 2 else (bg, fg)
        text = "미입력" if i <= 3 else "비교 불가"
        cell = write(sheet, row, i, text if value is None else value, fill, color, 12, True, "right")
        cell.number_format = fmt if i < 5 else '+0.00%;-0.00%;0.00%'
    write(sheet, row, 6, status, bg, fg, bold=True, align="center")
    if valid:
        chart(sheet, row, col, title, fg, top, bottom)
    else:
        sheet.merge_cells(start_row=top, end_row=bottom, start_column=col + 1, end_column=col + 3)
        write(sheet, top, col + 1, title + "\n양쪽 값이 있어야 그래프가 표시됩니다.", PALE, align="center")


def lines(text):
    for line in text.splitlines():
        for start in range(0, max(len(line), 1), 800):
            yield line[start:start + 800]


def height(text, width):
    length = sum(2 if east_asian_width(c) in "WF" else 1 for c in text.expandtabs())
    return min(405, max(1, ceil(length / width)) * 18 + 8)


def build_report(report, dbms="", before="", after="", beforePlan="", afterPlan="", title="", tip=""):
    if not report.strip():
        raise ValueError("분석을 먼저 실행하세요.")
    book = Workbook()
    summary = book.active
    summary.title = "성능 요약"
    setup(summary, NAVY, "A6")
    summary.page_setup.fitToHeight = 1
    summary.sheet_view.zoomScale = 85
    mongo = dbms == "MongoDB"
    banner(summary, 1, "MongoDB 실행계획 보고서" if mongo else "SQL 성능 분석 보고서", size=19, height=44)
    simulated = title or "실행 시간 비교 · 가상 예시" in report or "가상 실행계획" in report or "ms (가상)" in beforePlan + afterPlan
    banner(summary, 2, "   /   ".join(filter(None, (dbms, title, "학습용 가상 데이터" if simulated else "입력 실행계획 기준"))), BLUE)
    banner(summary, 4, "01    성능 지표", PALE, NAVY)
    for i, name in enumerate(("지표", "AS-IS", "TO-BE", "차이", "변화율", "판정"), 1):
        write(summary, 5, i, name, NAVY, WHITE, bold=True, align="center")
    summary.row_dimensions[5].height = 26
    if mongo:
        plans = [mongo_plan.parse(plan) for plan in (beforePlan, afterPlan)]
        summary.column_dimensions["A"].width = 24
        metric(summary, 6, "검사 문서 수", *(p.docs for p in plans), "#,##0", 0, 12, 22)
        metric(summary, 7, "실행 시간 (ms)", *(p.ms for p in plans), "#,##0.000", 3, 12, 22)
        metric(summary, 8, "검사 인덱스 키 수", *(p.keys for p in plans), "#,##0", 0, 24, 34)
        metric(summary, 9, "반환 문서 수", *(p.returned for p in plans), "#,##0", 3, 24, 34, check_count=True)
        banner(summary, 10, "차이 = TO-BE − AS-IS     /     반환 문서 수가 다르면 조회 조건과 결과를 확인하세요.", WHITE, INK, 10)
        footer = 36
    elif dbms in mysql_plan.ENGINES:
        a, b = (mysql_plan.parse(plan, dbms) for plan in (beforePlan, afterPlan))
        metric(summary, 6, mysql_plan.METRIC, a.value, b.value, "#,##0.00", 0)
        metric(summary, 7, "실행 시간 (ms)", a.ms, b.ms, "#,##0.000", 3)
        banner(summary, 8, mysql_plan.NOTE, WHITE, INK, 10)
        footer = 24
    else:
        for row, name, parser, fmt, col in (
            (6, "Optimizer Cost", analyzer.cost, "#,##0.00", 0),
            (7, "실행 시간 (ms)", analyzer.execution_time, "#,##0.000", 3),
        ):
            values = [parser(plan) for plan in (beforePlan, afterPlan)]
            metric(summary, row, name, *(v if v is not None and isfinite(v) else None for v in values), fmt, col)
        banner(summary, 8, "차이 = TO-BE − AS-IS     /     음수는 감소, 양수는 증가를 뜻합니다. Cost는 추정 비용입니다.", WHITE, INK, 10)
        footer = 24
    banner(summary, footer, "02    튜닝 포인트", PALE, NAVY)
    sheet_name = "실행 통계" if mongo else "SQL 비교"
    banner(summary, footer + 1, tip or f"{sheet_name} 시트에서 변경 전후 실행계획을 확인하세요.", WHITE, INK, 11, 38)
    banner(summary, footer + 2, f"{sheet_name}   /   원본과 개선안, 실행계획     •     Analysis   /   상세 분석 로그", NAVY, WHITE, 10)

    compare = book.create_sheet(sheet_name)
    setup(compare, BLUE, "A3")
    banner(compare, 1, "실행 통계 및 실행계획 비교" if mongo else "SQL 및 실행계획 비교", size=16, height=38)
    for col, name, color in ((1, "AS-IS", BLUE), (4, "TO-BE", TEAL)):
        compare.merge_cells(start_row=2, end_row=2, start_column=col, end_column=col + 2)
        write(compare, 2, col, name, color, WHITE, bold=True)
    compare.row_dimensions[2].height = 26
    row = 3
    for heading, left, right in (("01    실행 통계" if mongo else "01    SQL", before, after), ("02    실행계획", beforePlan, afterPlan)):
        banner(compare, row, heading, PALE, NAVY)
        row += 1
        for pair in zip_longest(lines(left or "미입력"), lines(right or "미입력"), fillvalue=""):
            compare.row_dimensions[row].height = max(height(v, 47) for v in pair)
            for col, value, tint in zip((1, 4), pair, ("EDF2FF", "E6F7F2")):
                compare.merge_cells(start_row=row, end_row=row, start_column=col, end_column=col + 2)
                write(compare, row, col, value, tint if pair[0] != pair[1] else WHITE, size=10)
            row += 1

    log = book.create_sheet("Analysis")
    setup(log, TEAL, "A2")
    log.column_dimensions["A"].width = 120
    write(log, 1, 1, "상세 분석 로그", NAVY, WHITE, 14, True)
    log.row_dimensions[1].height = 34
    for row, line in enumerate(lines(report), 2):
        write(log, row, 1, line, PALE if row % 2 == 0 else WHITE, size=10)
        log.row_dimensions[row].height = height(line, 96)
    return book
