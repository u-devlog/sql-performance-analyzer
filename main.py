import customtkinter as ctk
from tkinter import messagebox, filedialog
import analyzer
import difflib
import re
import tkinter as tk
from tkinter import ttk
from openpyxl import Workbook
import sqlite3
from pathlib import Path
ctk.set_appearance_mode('System')
app = ctk.CTk()
app.title('SQL Performance Analyzer')
app.geometry('1200x800')
bar = ctk.CTkFrame(app)
bar.pack(fill='x', padx=16, pady=12)
ctk.CTkLabel(bar, text='SQL Performance Analyzer', font=('Arial', 24, 'bold')).pack(side='left', padx=12)
dbms = ctk.StringVar(value='Oracle')
ctk.CTkOptionMenu(bar, variable=dbms, values=['Oracle', 'PostgreSQL']).pack(side='right', padx=8)
ctk.CTkOptionMenu(bar, values=['System', 'Light', 'Dark'], command=ctk.set_appearance_mode).pack(side='right', padx=8)
tabs = ctk.CTkTabview(app)
tabs.pack(fill='both', expand=True, padx=16, pady=(0, 16))
for n in ['SQL 비교', '메타데이터', '실행계획', '분석 결과', '분석 이력']:
    tabs.add(n)

def textbox(parent, label):
    f = ctk.CTkFrame(parent)
    f.pack(side='left', fill='both', expand=True, padx=6, pady=6)
    ctk.CTkLabel(f, text=label).pack(anchor='w', padx=10, pady=6)
    t = ctk.CTkTextbox(f, font=('Consolas', 14), wrap='none')
    t.pack(fill='both', expand=True, padx=8, pady=8)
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
sql_actions = ctk.CTkFrame(sql_tab)
sql_actions.pack(side='bottom', fill='x', pady=8)
sql_body = ctk.CTkFrame(sql_tab)
sql_body.pack(fill='both', expand=True)
before = textbox(sql_body, 'AS-IS SQL (필수)')
after = textbox(sql_body, 'TO-BE SQL (선택)')
m = tabs.tab('메타데이터')
controls = ctk.CTkFrame(m)
controls.pack(fill='x')
owner = ctk.CTkEntry(controls, placeholder_text='OWNER')
owner.insert(0, 'BAMS')
owner.pack(side='left', padx=6)
names = ctk.CTkEntry(controls, placeholder_text='테이블명 (쉼표 구분)', width=350)
names.pack(side='left', padx=6)

def extract():
    names.delete(0, 'end')
    names.insert(0, ', '.join(sorted(set(analyzer.tables(get(before), dbms.get()) + analyzer.tables(get(after), dbms.get())))))

def generate():
    put(query, analyzer.script(owner.get(), [x for x in names.get().split(',') if x.strip()], dbms.get()))
ctk.CTkButton(controls, text='테이블 추출', command=guard(extract)).pack(side='left', padx=4)
ctk.CTkButton(controls, text='스크립트 생성', command=guard(generate)).pack(side='left', padx=4)
body = ctk.CTkFrame(m)
body.pack(fill='both', expand=True)
query = textbox(body, '조회 SQL')
raw = textbox(body, '조회 결과 (헤더 포함 TSV)')
preview = textbox(body, '등록 정보')

def copy():
    app.clipboard_clear()
    app.clipboard_append(get(query))
ctk.CTkButton(controls, text='SQL 복사', command=copy).pack(side='left', padx=4)

def register():
    data = analyzer.metadata(get(raw), dbms.get())
    put(preview, '\n\n'.join((f"{o}.{t} | NUM_ROWS: {v['rows']}\n" + '\n'.join((n + ' : ' + ', '.join((c for _, c in sorted(i['columns']))) for n, i in v['indexes'].items())) for (o, t), v in data.items())))
ctk.CTkButton(controls, text='등록', command=guard(register)).pack(side='left', padx=4)
pb = textbox(tabs.tab('실행계획'), 'AS-IS 실행계획')
pa = textbox(tabs.tab('실행계획'), 'TO-BE 실행계획')
r = tabs.tab('분석 결과')
actions = ctk.CTkFrame(r)
actions.pack(fill='x')
views = ctk.CTkTabview(r)
views.pack(fill='both', expand=True)
for name in ['종합 분석', 'SQL 비교', '실행계획', '인덱스 추천', '상세 로그']:
    views.add(name)
result = textbox(views.tab('상세 로그'), '분석 리포트')

def clear(parent):
    for child in parent.winfo_children():
        child.destroy()

def label(parent, text, size=15, bold=False):
    ctk.CTkLabel(parent, text=text, font=('Arial', size, 'bold' if bold else 'normal'), wraplength=900, justify='left').pack(anchor='w', padx=12, pady=6)

def render_dashboard(original, proposed, report, notes):
    summary_tab = views.tab('종합 분석')
    clear(summary_tab)
    summary = ctk.CTkScrollableFrame(summary_tab)
    summary.pack(fill='both', expand=True)
    a, b = (analyzer.cost(get(pb)), analyzer.cost(get(pa)))
    cards = ctk.CTkFrame(summary, fg_color='transparent')
    cards.pack(fill='x', pady=10)
    values = [('AS-IS Cost', a), ('TO-BE Cost', b), ('Cost 감소율', f'{(a - b) / a * 100:.2f}%' if a and b is not None else None)]
    for i, (title, value) in enumerate(values):
        cards.grid_columnconfigure(i, weight=1)
        card = ctk.CTkFrame(cards)
        card.grid(row=0, column=i, sticky='ew', padx=5)
        label(card, title, 14)
        label(card, f'{value:,.2f}' if isinstance(value, float) else f'{value:,}' if isinstance(value, int) else value or '미입력', 30, True)
    label(summary, 'Optimizer Cost 비교', 18, True)
    maximum = max(a or 0, b or 0, 1)
    for title, value, color in [('AS-IS', a, '#64748b'), ('TO-BE', b, '#16a34a')]:
        label(summary, f"{title}: {(value if value is not None else '미입력')}")
        bar = ctk.CTkProgressBar(summary, height=22, progress_color=color)
        bar.pack(fill='x', padx=12, pady=5)
        bar.set((value or 0) / maximum)
    if dbms.get() == 'PostgreSQL':
        for title, plan_text in [('AS-IS', get(pb)), ('TO-BE', get(pa))]:
            elapsed = analyzer.execution_time(plan_text)
            label(summary, f'{title} Execution Time: {elapsed} ms' if elapsed is not None else f'{title} Execution Time: 미입력')
    label(summary, '주요 변경사항', 18, True)
    for note in notes:
        label(summary, note)
    if re.search('TO_CHAR\\s*\\(', original, re.I) and (not re.search('TO_CHAR\\s*\\(', proposed, re.I)):
        label(summary, 'TO_CHAR 함수 제거: 인덱스 활용 가능성 검토')
    label(summary, 'Cost는 실제 실행 시간이 아닙니다. 결과 동일성 및 실행 통계 검증 필요.')
    diff = views.tab('SQL 비교')
    clear(diff)
    left = textbox(diff, 'AS-IS')
    right = textbox(diff, 'TO-BE / 개선 후보')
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
    for title, rawplan in [('AS-IS', get(pb)), ('TO-BE', get(pa))]:
        frame = ctk.CTkFrame(plan)
        frame.pack(side='left', fill='both', expand=True, padx=5, pady=5)
        label(frame, title, 18, True)
        tree = ttk.Treeview(frame, columns=('object',), show='tree headings')
        tree.heading('#0', text='Operation')
        tree.heading('object', text='Object')
        tree.column('#0', width=260)
        tree.column('object', width=140)
        tree.pack(fill='both', expand=True, padx=6, pady=6)
        stack = []
        for ident, depth, op, obj in analyzer.plan_nodes(rawplan):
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
            ctk.CTkButton(card, text='DDL 복사', command=lambda v=line: (app.clipboard_clear(), app.clipboard_append(v))).pack(anchor='e', padx=10, pady=5)
    ctk.CTkButton(summary, text='개선 SQL 복사', command=lambda: (app.clipboard_clear(), app.clipboard_append(proposed))).pack(anchor='w', padx=12, pady=8)
    views.set('종합 분석')

def run():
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
    put(result, report)
    render_dashboard(original, proposed, report, notes)
    tabs.set('분석 결과')

def export():
    path = filedialog.asksaveasfilename(defaultextension='.xlsx', filetypes=[('Excel', '*.xlsx')])
    if not path:
        return
    w = Workbook()
    s = w.active
    s.title = 'Analysis'
    s.column_dimensions['A'].width = 110
    for line in get(result).splitlines():
        cell = s.cell(s.max_row + 1, 1, line)
        cell.data_type = 's'
    w.save(path)
ctk.CTkButton(sql_actions, text='분석 시작', command=guard(run)).pack(side='right', padx=12, pady=8)
ctk.CTkButton(actions, text='분석 실행', command=guard(run)).pack(side='left', padx=6)
ctk.CTkButton(actions, text='Excel 저장', command=guard(export)).pack(side='left', padx=6)
h = tabs.tab('분석 이력')
hc = ctk.CTkFrame(h)
hc.pack(fill='x')
history = textbox(h, '저장된 분석 결과')

def db():
    c = sqlite3.connect(Path(__file__).with_name('history.db'))
    c.execute('CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT)')
    return c

def refresh():
    with db() as c:
        put(history, '\n\n'.join((f'#{i} {d}\n{s}' for i, d, s in c.execute('SELECT id,created,report FROM history ORDER BY id DESC'))))

def save():
    if not get(result).strip():
        raise ValueError('분석을 먼저 실행하세요.')
    with db() as c:
        c.execute('INSERT INTO history(report) VALUES (?)', (get(result),))
    refresh()
ctk.CTkButton(actions, text='이력 저장', command=guard(save)).pack(side='left', padx=6)
ctk.CTkButton(hc, text='새로고침', command=guard(refresh)).pack(side='left', padx=6)
if __name__ == '__main__':
    app.mainloop()
