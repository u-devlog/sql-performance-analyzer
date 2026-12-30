import customtkinter as ctk
from tkinter import messagebox, filedialog
import analyzer
import mongo_plan
import mysql_plan
import difflib
import json
import random
import re
import tkinter as tk
from tkinter import ttk
from excel_report import build_report, export_filename
import sqlite3
from contextlib import closing
from pathlib import Path
import webbrowser
from urllib.error import URLError
from urllib.request import urlopen
from local_launch import DESKTOP_TITLE, WEB_URL, launch
ctk.set_appearance_mode('System')
BG = ('#F4F6FA', '#11151D')
PANEL = ('#FFFFFF', '#1B212D')
INK = ('#18233B', '#EDF2FF')
MUTED = ('#58667E', '#A6B4CA')
LINE = ('#DEE4EF', '#303A4D')
TINT = ('#E8EDFF', '#28365B')
ACCENT = ('#394FD0', '#A5B7FF')
FONT = 'Malgun Gothic'

app = ctk.CTk(fg_color=BG)
app.title(DESKTOP_TITLE)
app.geometry('1200x800')
app.minsize(940, 580)


def row(parent, **options):
    return ctk.CTkFrame(parent, fg_color='transparent', **options)


def button(parent, text, command, primary=False):
    return ctk.CTkButton(parent, text=text, command=command, width=146 if primary else 108,
                         height=42 if primary else 36, corner_radius=9,
                         font=(FONT, 14 if primary else 13, 'bold'),
                         fg_color='#445AE0' if primary else PANEL,
                         hover_color='#3549BF' if primary else TINT,
                         text_color='white' if primary else INK,
                         border_width=0 if primary else 1, border_color=LINE)


bar = ctk.CTkFrame(app, fg_color=PANEL, corner_radius=0)
bar.pack(fill='x')
logo = ctk.CTkFrame(bar, width=36, height=36, fg_color='#445AE0', corner_radius=10)
logo.pack(side='left', padx=(28, 10), pady=16)
for i, height in enumerate((9, 15, 21)):
    ctk.CTkFrame(logo, width=4, height=height, corner_radius=2,
                 fg_color='white').place(x=9 + i * 7, y=28 - height)
ctk.CTkLabel(bar, text='SQL Performance Analyzer', text_color=INK,
             font=('Segoe UI', 21, 'bold')).pack(side='left')
dbms = ctk.StringVar(value='Oracle')


def menu(title, values, **options):
    ctk.CTkOptionMenu(bar, values=values, width=128, height=34, corner_radius=8,
                      fg_color=BG, button_color=BG, button_hover_color=TINT,
                      text_color=INK, font=('Segoe UI', 14), **options).pack(side='right', padx=(8, 26))
    ctk.CTkLabel(bar, text=title, text_color=MUTED, font=(FONT, 12)).pack(side='right')


menu('DBMS', ['Oracle', 'PostgreSQL', *mysql_plan.ENGINES, 'MongoDB'], variable=dbms)
menu('테마', ['System', 'Light', 'Dark'], command=ctk.set_appearance_mode)


def open_web():
    web_button.configure(state='disabled')

    def check(attempt=0):
        try:
            with urlopen(WEB_URL + 'health', timeout=0.2) as response:
                ready = response.read() == b'sql-performance-analyzer'
        except (URLError, TimeoutError):
            ready = False
        if ready:
            web_button.configure(state='normal')
            if not webbrowser.open(WEB_URL):
                messagebox.showinfo('웹 실행', WEB_URL)
            return
        if attempt == 0:
            try:
                launch('web.py')
            except OSError as error:
                web_button.configure(state='normal')
                messagebox.showerror('웹 실행', str(error))
                return
        if attempt < 24:
            app.after(200, check, attempt + 1)
        else:
            web_button.configure(state='normal')
            messagebox.showerror('웹 실행', '로컬 웹 서버를 시작하지 못했습니다.')

    check()


web_button = button(bar, '웹 실행하기', open_web)
web_button.pack(side='right', padx=(12, 18))


class Navigation:
    def __init__(self, parent, titles):
        nav = row(parent)
        nav.pack(fill='x', padx=28, pady=(13, 0))
        ctk.CTkFrame(parent, height=1, fg_color=LINE).pack(fill='x', padx=28)
        content = row(parent)
        content.pack(fill='both', expand=True, padx=22, pady=(14, 20))
        self.pages = {}
        self.buttons = {}
        for title in titles:
            item = row(nav)
            item.pack(side='left', padx=(0, 12))
            btn = ctk.CTkButton(item, text=title, width=104, height=38,
                                fg_color='transparent', hover_color=TINT,
                                font=(FONT, 14, 'bold'), command=lambda t=title: self.set(t))
            btn.pack()
            marker = ctk.CTkFrame(item, height=3, width=104)
            marker.pack(pady=(4, 0))
            self.buttons[title] = btn, marker
            self.pages[title] = row(content)
        self.set(titles[0])

    def tab(self, title):
        return self.pages[title]

    def set(self, title):
        for name, page in self.pages.items():
            btn, marker = self.buttons[name]
            btn.configure(text_color=ACCENT if name == title else MUTED)
            marker.configure(fg_color=ACCENT if name == title else BG)
            page.pack_forget()
        self.pages[title].pack(fill='both', expand=True)


tabs = Navigation(app, ['SQL 비교', '메타데이터', '실행계획', '분석 결과', '분석 이력'])


def textbox(parent, label, badge=None):
    f = ctk.CTkFrame(parent, fg_color=PANEL, border_width=1, border_color=LINE, corner_radius=14)
    f.pack(side='left', fill='both', expand=True, padx=6, pady=6)
    header = row(f)
    header.pack(fill='x', padx=18, pady=14)
    ctk.CTkLabel(header, text=label, text_color=INK, font=(FONT, 15, 'bold')).pack(side='left')
    if badge:
        required = badge == '필수'
        ctk.CTkLabel(header, text=badge, width=44, height=24, corner_radius=7,
                     fg_color=TINT if required else BG, text_color=ACCENT if required else MUTED,
                     font=(FONT, 12, 'bold')).pack(side='right')
    ctk.CTkFrame(f, height=1, fg_color=LINE).pack(fill='x', padx=1)
    t = ctk.CTkTextbox(f, font=('Consolas', 16), wrap='none', fg_color=PANEL,
                       text_color=INK, width=100, height=100, undo=True)
    t.pack(fill='both', expand=True, padx=12, pady=12)
    return t

def get(t):
    return t.get('1.0', 'end-1c')

def put(t, s):
    t.delete('1.0', 'end')
    t.insert('1.0', s)

def guard(fn):

    def run():
        try:
            fn()
        except Exception as e:
            messagebox.showerror('오류', str(e))
    return run
sql_tab = tabs.tab('SQL 비교')
sql_actions = row(sql_tab)
sql_actions.pack(side='bottom', fill='x', padx=6, pady=(12, 0))
default_hint = 'TO-BE SQL을 비워 두면 개선안을 자동으로 제안합니다.'
sql_hint = ctk.CTkLabel(sql_actions, text=default_hint, wraplength=510, justify='left',
                        text_color=MUTED, font=(FONT, 13))
sql_hint.pack(side='left')
sql_body = row(sql_tab)
sql_body.pack(fill='both', expand=True)
before = textbox(sql_body, 'AS-IS SQL', '필수')
after = textbox(sql_body, 'TO-BE SQL', '선택')
m = tabs.tab('메타데이터')
controls = row(m)
controls.pack(fill='x')
owner = ctk.CTkEntry(controls, height=36, border_width=1, border_color=LINE, fg_color=PANEL, placeholder_text='OWNER')
owner.insert(0, 'BAMS')
owner.pack(side='left', padx=6)
names = ctk.CTkEntry(controls, height=36, border_width=1, border_color=LINE, fg_color=PANEL, placeholder_text='테이블명 (쉼표 구분)', width=220)
names.pack(side='left', padx=6)

def extract():
    names.delete(0, 'end')
    names.insert(0, ', '.join(sorted(set(analyzer.tables(get(before), dbms.get()) + analyzer.tables(get(after), dbms.get())))))

def generate():
    put(query, analyzer.script(owner.get(), [x for x in names.get().split(',') if x.strip()], dbms.get()))
button(controls, text='테이블 추출', command=guard(extract)).pack(side='left', padx=4)
button(controls, text='스크립트 생성', command=guard(generate)).pack(side='left', padx=4)
body = row(m)
body.pack(fill='both', expand=True)
query = textbox(body, '조회 SQL')
raw = textbox(body, '조회 결과 (헤더 포함 TSV)')
preview = textbox(body, '등록 정보')

def copy():
    app.clipboard_clear()
    app.clipboard_append(get(query))
button(controls, text='SQL 복사', command=copy).pack(side='left', padx=4)

def register():
    data = analyzer.metadata(get(raw), dbms.get())
    put(preview, '\n\n'.join((f"{o}.{t} | NUM_ROWS: {v['rows']}\n" + '\n'.join((n + ' : ' + ', '.join((c for _, c in sorted(i['columns']))) for n, i in v['indexes'].items())) for (o, t), v in data.items())))
button(controls, text='등록', command=guard(register)).pack(side='left', padx=4)
plan_tab = tabs.tab('실행계획')
guide_bar = row(plan_tab)
guide_bar.pack(fill='x', padx=6, pady=4)
guide_panel = ctk.CTkFrame(plan_tab, fg_color=PANEL, border_color=LINE, border_width=1, corner_radius=14)


def render_guide():
    engine = dbms.get()
    guide = guide_data[engine]
    guide_tools.configure(text=f"{engine}   ·   {guide['tools']}")
    guide_query.configure(text=guide['query'])
    guide_reference.configure(text='' if engine == 'MongoDB' else guide_data['reference'])
    guide_note.configure(text=guide['note'])


def toggle_guide():
    if guide_panel.winfo_manager():
        guide_panel.pack_forget()
        guide_button.configure(text='▸  실행계획 확인 방법')
    else:
        render_guide()
        guide_panel.pack(before=plan_area, fill='x', padx=6, pady=4)
        guide_button.configure(text='▾  실행계획 확인 방법')


guide_button = button(guide_bar, '▸  실행계획 확인 방법', toggle_guide)
guide_button.configure(width=178, height=32, corner_radius=16, fg_color=TINT, text_color=ACCENT)
guide_button.pack(side='left')
guide_tools = ctk.CTkLabel(guide_panel, text='', text_color=ACCENT, font=(FONT, 14, 'bold'))
guide_tools.pack(anchor='w', padx=18, pady=(8, 2))
guide_query = ctk.CTkLabel(guide_panel, text='', font=('Consolas', 14), fg_color=BG, text_color=INK,
                           anchor='w', justify='left', padx=12, pady=6, corner_radius=7)
guide_query.pack(fill='x', padx=16)
guide_note = ctk.CTkLabel(guide_panel, text='', text_color=INK, font=(FONT, 13), wraplength=800, justify='left')
guide_note.pack(anchor='w', padx=18)
guide_reference = ctk.CTkLabel(guide_panel, text='', text_color=MUTED, font=(FONT, 12))
guide_reference.pack(anchor='w', padx=18, pady=(0, 6))
plan_area = row(plan_tab)
plan_area.pack(fill='both', expand=True)
mongo_boxes = row(plan_area)
mongo_before = textbox(mongo_boxes, 'AS-IS · explain JSON', '필수')
mongo_after = textbox(mongo_boxes, 'TO-BE · explain JSON', '선택')
plan_boxes = row(plan_area)
plan_boxes.pack(fill='both', expand=True)
pb = textbox(plan_boxes, 'AS-IS 실행계획')
pa = textbox(plan_boxes, 'TO-BE 실행계획')
r = tabs.tab('분석 결과')
actions = row(r)
actions.pack(fill='x')
views = ctk.CTkTabview(r, fg_color=BG, segmented_button_fg_color=LINE,
                       segmented_button_selected_color=TINT, segmented_button_unselected_color=LINE,
                       segmented_button_selected_hover_color=TINT, segmented_button_unselected_hover_color=TINT,
                       text_color=INK)
views.pack(fill='both', expand=True)
for name in ['종합 분석', '상세 비교', '실행계획', '인덱스 추천', '상세 로그']:
    views.add(name)
result = textbox(views.tab('상세 로그'), '분석 리포트')

def clear(parent):
    for child in parent.winfo_children():
        child.destroy()

def label(parent, text, size=15, bold=False):
    ctk.CTkLabel(parent, text=text, text_color=INK, font=(FONT, size, 'bold' if bold else 'normal'), wraplength=900, justify='left').pack(anchor='w', padx=12, pady=6)

def format_ms(value):
    return f'{value:.3f} ms' if value is not None else '미입력'


def render_dashboard(original, proposed, report, notes, timing, plans=None):
    summary_tab = views.tab('종합 분석')
    clear(summary_tab)
    summary = ctk.CTkScrollableFrame(summary_tab, fg_color=BG)
    summary.pack(fill='both', expand=True)
    if plans:
        a, b = (plan.docs for plan in plans)
        metric = '검사 문서 수'
        nodes = [plan.nodes for plan in plans]
    elif dbms.get() in mysql_plan.ENGINES:
        sql_plans = [mysql_plan.parse(get(box), dbms.get()) for box in (pb, pa)]
        a, b = (plan.value for plan in sql_plans)
        nodes = [plan.nodes for plan in sql_plans]
        metric = mysql_plan.METRIC
    else:
        a, b = analyzer.cost(get(pb)), analyzer.cost(get(pa))
        metric = 'Cost'
        nodes = [analyzer.plan_nodes(get(box)) for box in (pb, pa)]
    cards = ctk.CTkFrame(summary, fg_color='transparent')
    cards.pack(fill='x', pady=10)
    rate = (a - b) / a * 100 if a and b is not None else None
    change_label = '변화율' if rate is None else '증가율' if rate < 0 else '감소율'
    values = [(f'AS-IS {metric}', a), (f'TO-BE {metric}', b),
              (f'{metric} {change_label}', f'{abs(rate):.2f}%' if rate is not None else '비교 불가')]
    for i, (title, value) in enumerate(values):
        cards.grid_columnconfigure(i, weight=1)
        card = ctk.CTkFrame(cards, fg_color=PANEL, corner_radius=12)
        card.grid(row=0, column=i, sticky='ew', padx=5)
        label(card, title, 14)
        label(card, f'{value:,.2f}' if isinstance(value, float) else f'{value:,}' if isinstance(value, int) else value or '미입력', 30, True)
    label(summary, f'{metric} 비교' if metric != 'Cost' else 'Optimizer Cost 비교', 18, True)
    maximum = max(a or 0, b or 0, 1)
    for title, value, color in [('AS-IS', a, '#64748b'), ('TO-BE', b, '#16a34a')]:
        label(summary, f"{title}: {(value if value is not None else '미입력')}")
        bar = ctk.CTkProgressBar(summary, height=10, progress_color=color)
        bar.pack(fill='x', padx=12, pady=5)
        bar.set((value or 0) / maximum)
    if timing:
        heading, times, change = timing
        label(summary, f'{heading}    {change}', 18, True)
        maximum = max(value or 0 for _, value in times) or 1
        for (side, elapsed), color in zip(times, ('#64748b', '#16a34a')):
            label(summary, f'{side}  {format_ms(elapsed)}')
            bar = ctk.CTkProgressBar(summary, height=10, progress_color=color)
            bar.pack(fill='x', padx=12, pady=5)
            bar.set((elapsed or 0) / maximum)
    if plans:
        label(summary, '실행 통계', 18, True)
        for side, item in zip(('AS-IS', 'TO-BE'), plans):
            if item.nodes:
                label(summary, side + '    ' + '   ·   '.join(item.summary().splitlines()[1:3]))
    label(summary, '분석 안내' if plans else '주요 변경사항', 18, True)
    for note in notes:
        label(summary, note)
    if re.search('TO_CHAR\\s*\\(', original, re.I) and (not re.search('TO_CHAR\\s*\\(', proposed, re.I)):
        label(summary, 'TO_CHAR 함수 제거: 인덱스 활용 가능성 검토')
    if dbms.get() in mysql_plan.ENGINES:
        label(summary, mysql_plan.NOTE)
    elif not plans:
        label(summary, 'Cost는 실제 실행 시간이 아닙니다. 결과 동일성 및 실행 통계 검증 필요.')
    diff = views.tab('상세 비교')
    clear(diff)
    left = textbox(diff, 'AS-IS')
    right = textbox(diff, 'TO-BE' if plans else 'TO-BE / 개선 후보')
    for widget, color in [(left, '#fca5a5'), (right, '#86efac')]:
        widget.tag_config('changed', foreground=color, background='#374151')
    old, new = (original.splitlines(), proposed.splitlines())
    for tag, i, j, k, l in difflib.SequenceMatcher(None, old, new).get_opcodes():
        for widget, lines in [(left, old[i:j]), (right, new[k:l])]:
            for line in lines:
                widget.insert('end', line + '\n', ('changed',) if tag != 'equal' else ())
    for widget in (left, right):
        widget.configure(state='disabled')
    plan = views.tab('실행계획')
    clear(plan)
    for title, steps in zip(('AS-IS', 'TO-BE'), nodes):
        frame = ctk.CTkFrame(plan)
        frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        label(frame, title, 18, True)
        tree = ttk.Treeview(frame, columns=('object',), show='tree headings')
        tree.heading('#0', text='Operation')
        tree.heading('object', text='Index' if plans else 'Object')
        tree.column('#0', width=260)
        tree.column('object', width=140)
        tree.pack(fill='both', expand=True, padx=6, pady=6)
        stack = []
        for ident, depth, op, obj in steps:
            while stack and stack[-1][0] >= depth:
                stack.pop()
            item = tree.insert(stack[-1][1] if stack else '', 'end', text=f'{ident} {op}', values=(obj,), open=True)
            stack.append((depth, item))
        if not tree.get_children():
            tree.insert('', 'end', text='실행계획 미입력 또는 형식 미지원')
    index = views.tab('인덱스 추천')
    clear(index)
    section = report.split('인덱스 분석', 1)[-1].split('실행계획 비교', 1)[0].strip()
    for line in section.splitlines():
        card = ctk.CTkFrame(index)
        card.pack(fill='x', padx=10, pady=5)
        label(card, line)
        if line.startswith('CREATE INDEX'):
            button(card, text='DDL 복사', command=lambda v=line: (app.clipboard_clear(), app.clipboard_append(v))).pack(anchor='e', padx=10, pady=5)
    if not plans:
        button(summary, text='개선 SQL 복사', command=lambda: (app.clipboard_clear(), app.clipboard_append(proposed))).pack(anchor='w', padx=12, pady=8)
    views.set('종합 분석')

# The embedded JSON keeps both clients on the same offline example catalog.
def read_web_data(data_id):
    html = Path(__file__).with_name('web.html').read_text(encoding='utf8')
    match = re.search(rf'<script[^>]*id="{data_id}"[^>]*>(.*?)</script>', html, re.S)
    if not match:
        raise ValueError(f'{data_id} 데이터를 찾을 수 없습니다.')
    return json.loads(match[1])


def read_examples():
    return read_web_data('exampleData')


guide_data = read_web_data('planGuideData')
guide_reference.configure(text=guide_data['reference'])
last_examples = {}
example_boxes = {'before': before, 'after': after, 'metadata': raw, 'beforePlan': pb, 'afterPlan': pa}


def current_example():
    case = last_examples.get(dbms.get())
    if case and all(get(box) == case[key] for key, box in example_boxes.items()):
        return case
    return None


def load_example():
    engine = dbms.get()
    cases = read_examples()[engine]
    case = random.choice([item for item in cases if item != last_examples.get(engine)])
    if engine == 'MongoDB':
        put(mongo_before, case['beforePlan'])
        put(mongo_after, case['afterPlan'])
        mongo_hint.configure(text=f"{case['title']} · 가상 실행계획")
    else:
        for key, box in example_boxes.items():
            put(box, case[key])
        for entry, value in [(owner, {'Oracle': 'DEMO', 'PostgreSQL': 'public'}.get(engine, 'demo')), (names, case['table'])]:
            entry.delete(0, 'end')
            entry.insert(0, value)
        put(query, '')
        register()
    last_examples[engine] = case
    put(result, '')
    for title in ('종합 분석', '상세 비교', '실행계획', '인덱스 추천'):
        clear(views.tab(title))
    views.set('종합 분석')
    if engine == 'MongoDB':
        tabs.set('실행계획')
        return
    tabs.set('SQL 비교')
    sql_hint.configure(text=f"{case['title']} · 가상 실행계획 — {case['tip']}")


export_snapshot = {}


def run_mongo():
    left, right = get(mongo_before), get(mongo_after)
    a, b, notes, report = mongo_plan.compare(left, right)
    sample = last_examples.get('MongoDB')
    demo = sample is not None and (left, right) == (sample['beforePlan'], sample['afterPlan'])
    if demo:
        report = sample['title'] + ' · 가상 실행계획\n\n' + report
        notes.insert(0, sample['title'] + ' · 가상 실행계획')
    timing = None
    if a.ms is not None or b.ms is not None:
        timing = analyzer.timing_values(a.ms, b.ms, demo)
    export_snapshot.update(report=report, dbms='MongoDB', before=a.summary(), after=b.summary(),
                           beforePlan=left, afterPlan=right,
                           title=sample['title'] if demo else '', tip=sample['tip'] if demo else '')
    put(result, report)
    render_dashboard(a.summary(), b.summary(), report, notes, timing, (a, b))
    tabs.set('분석 결과')


def run():
    if dbms.get() == 'MongoDB':
        return run_mongo()
    original = get(before)
    if not original.strip():
        raise ValueError('AS-IS SQL을 입력하세요.')
    original = analyzer.extract_sql(original)
    proposed = get(after).strip()
    if proposed:
        proposed = analyzer.extract_sql(proposed)
    notes = analyzer.review_notes(original, dbms.get())
    if not proposed:
        proposed, rewrite_notes = analyzer.recommend_sql(original, dbms.get())
        notes.extend(rewrite_notes)
    report = analyzer.analyze(original, proposed, get(raw), get(pb), get(pa), dbms.get())
    if notes:
        report = '자동 개선 후보\n' + '\n'.join(notes) + '\n\n' + report
    if dbms.get() in mysql_plan.ENGINES:
        a, b = (mysql_plan.parse(get(box), dbms.get()) for box in (pb, pa))
        timing = analyzer.timing_values(a.ms, b.ms, a.simulated or b.simulated)
    else:
        timing = analyzer.timing_summary(get(pb), get(pa))
    heading, times, change = timing
    if dbms.get() != 'PostgreSQL' and all(value is None for _, value in times):
        timing = None
    if timing:
        comparison = ' → '.join(f'{side} {format_ms(value)}' for side, value in times)
        report = f'{heading}\n{comparison} · {change}\n\n{report}'
    case = current_example()
    if case:
        tip = f"{case['title']} · {case['dbms']} 가상 실행계획 — {case['tip']}"
        notes.insert(0, tip)
        report = tip + '\n\n' + report
    export_snapshot.update(report=report, dbms=dbms.get(), before=original, after=proposed,
                           beforePlan=get(pb), afterPlan=get(pa),
                           title=case['title'] if case else '', tip=case['tip'] if case else '')
    put(result, report)
    render_dashboard(original, proposed, report, notes, timing)
    tabs.set('분석 결과')

def export():
    report = get(result)
    if not report.strip():
        raise ValueError('분석을 먼저 실행하세요.')
    details = export_snapshot if export_snapshot.get('report') == report else {'report': report}
    filename = export_filename(details.get('dbms', dbms.get()), details.get('title', ''))
    path = filedialog.asksaveasfilename(initialfile=filename, defaultextension='.xlsx',
                                        filetypes=[('Excel', '*.xlsx')])
    if path:
        build_report(**details).save(path)

button(sql_actions, '분석 시작', guard(run), primary=True).pack(side='right')
button(actions, text='분석 실행', command=guard(run)).pack(side='left', padx=6)
button(actions, text='Excel 저장', command=guard(export)).pack(side='left', padx=6)
example_button = button(sql_actions, '', guard(load_example))
example_button.configure(width=175, height=42)
example_button.pack(side='right', padx=(0, 10))
result_example_button = button(actions, '', guard(load_example))
result_example_button.configure(width=175)
result_example_button.pack(side='right', padx=6)


mongo_actions = row(guide_bar)
mongo_hint = ctk.CTkLabel(mongo_actions, text_color=MUTED, font=(FONT, 13))
mongo_hint.pack(side='left', padx=8)
mongo_example_button = button(mongo_actions, 'MongoDB 랜덤 예시', guard(load_example))
mongo_example_button.configure(width=160)
mongo_example_button.pack(side='left', padx=8)
button(mongo_actions, '분석 시작', guard(run), primary=True).pack(side='left')


def update_example_buttons(*_):
    mongo = dbms.get() == 'MongoDB'
    if dbms.get() in mysql_plan.ENGINES:
        if owner.get() == 'BAMS':
            owner.delete(0, 'end')
        owner.configure(placeholder_text='DB 이름 (기본값: 현재 DB)')
    elif not mongo:
        owner.configure(placeholder_text='OWNER')
    if mongo != bool(mongo_boxes.winfo_manager()):
        for name in ('SQL 비교', '메타데이터'):
            tabs.buttons[name][0].configure(state='disabled' if mongo else 'normal')
        if mongo:
            plan_boxes.pack_forget()
            mongo_boxes.pack(fill='both', expand=True)
            mongo_actions.pack(side='right')
            previous = last_examples.get('MongoDB')
            mongo_hint.configure(text=f"{previous['title']} · 가상 실행계획" if previous else '원본 JSON만으로도 분석할 수 있습니다.')
            tabs.set('실행계획')
        else:
            mongo_boxes.pack_forget()
            mongo_actions.pack_forget()
            plan_boxes.pack(fill='both', expand=True)
            tabs.set('SQL 비교')
    if guide_panel.winfo_manager():
        render_guide()
    for control in (example_button, result_example_button):
        control.configure(text=f'{dbms.get()} 랜덤 예시')
    sql_hint.configure(text='EXPLAIN JSON이나 표를 실행계획 탭에 붙여넣으세요.'
                       if dbms.get() in mysql_plan.ENGINES else default_hint)


dbms.trace_add('write', update_example_buttons)
update_example_buttons()
h = tabs.tab('분석 이력')
hc = row(h)
hc.pack(fill='x')
history = textbox(h, '저장된 분석 결과')

def db():
    c = sqlite3.connect(Path(__file__).with_name('history.db'))
    c.execute('CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT)')
    return c

def refresh():
    with closing(db()) as c, c:
        put(history, '\n\n'.join((f'#{i} {d}\n{s}' for i, d, s in c.execute('SELECT id,created,report FROM history ORDER BY id DESC'))))

def save():
    if not get(result).strip():
        raise ValueError('분석을 먼저 실행하세요.')
    with closing(db()) as c, c:
        c.execute('INSERT INTO history(report) VALUES (?)', (get(result),))
    refresh()
button(actions, text='이력 저장', command=guard(save)).pack(side='left', padx=6)
button(hc, text='새로고침', command=guard(refresh)).pack(side='left', padx=6)
if __name__ == '__main__':
    app.mainloop()
