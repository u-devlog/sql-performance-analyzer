import customtkinter as ctk
from tkinter import messagebox,filedialog
import analyzer
from openpyxl import Workbook
import sqlite3
from pathlib import Path
ctk.set_appearance_mode('System')
app=ctk.CTk(); app.title('SQL Performance Analyzer'); app.geometry('1200x800')
bar=ctk.CTkFrame(app);bar.pack(fill='x',padx=16,pady=12)
ctk.CTkLabel(bar,text='SQL Performance Analyzer',font=('Arial',24,'bold')).pack(side='left',padx=12)
ctk.CTkOptionMenu(bar,values=['Oracle']).pack(side='right',padx=8)
ctk.CTkOptionMenu(bar,values=['System','Light','Dark'],command=ctk.set_appearance_mode).pack(side='right',padx=8)
tabs=ctk.CTkTabview(app);tabs.pack(fill='both',expand=True,padx=16,pady=(0,16))
for n in ['SQL 비교','메타데이터','실행계획','분석 결과','분석 이력']:tabs.add(n)
def textbox(parent,label):
    f=ctk.CTkFrame(parent);f.pack(side='left',fill='both',expand=True,padx=6,pady=6)
    ctk.CTkLabel(f,text=label).pack(anchor='w',padx=10,pady=6)
    t=ctk.CTkTextbox(f,font=('Consolas',14),wrap='none');t.pack(fill='both',expand=True,padx=8,pady=8);return t
def get(t):return t.get('1.0','end-1c')
def put(t,s):t.delete('1.0','end');t.insert('1.0',s)
def guard(fn):
    def run():
        try:fn()
        except Exception as e:messagebox.showerror('오류',str(e))
    return run
before=textbox(tabs.tab('SQL 비교'),'AS-IS SQL');after=textbox(tabs.tab('SQL 비교'),'TO-BE SQL')
m=tabs.tab('메타데이터'); controls=ctk.CTkFrame(m);controls.pack(fill='x')
owner=ctk.CTkEntry(controls,placeholder_text='OWNER');owner.insert(0,'APP');owner.pack(side='left',padx=6)
names=ctk.CTkEntry(controls,placeholder_text='테이블명 (쉼표 구분)',width=350);names.pack(side='left',padx=6)
def extract():names.delete(0,'end');names.insert(0,', '.join(sorted(set(analyzer.tables(get(before))+analyzer.tables(get(after))))))
def generate():put(query,analyzer.script(owner.get(),[x for x in names.get().split(',') if x.strip()]))
ctk.CTkButton(controls,text='테이블 추출',command=guard(extract)).pack(side='left',padx=4)
ctk.CTkButton(controls,text='스크립트 생성',command=guard(generate)).pack(side='left',padx=4)
body=ctk.CTkFrame(m);body.pack(fill='both',expand=True)
query=textbox(body,'조회 SQL');raw=textbox(body,'조회 결과 (헤더 포함 TSV)');preview=textbox(body,'등록 정보')
def copy():app.clipboard_clear();app.clipboard_append(get(query))
ctk.CTkButton(controls,text='SQL 복사',command=copy).pack(side='left',padx=4)
def register():
    data=analyzer.metadata(get(raw));put(preview,'\n\n'.join(f'{o}.{t} | NUM_ROWS: {v["rows"]}\n'+'\n'.join(n+' : '+', '.join(c for _,c in sorted(i['columns'])) for n,i in v['indexes'].items()) for (o,t),v in data.items()))
ctk.CTkButton(controls,text='등록',command=guard(register)).pack(side='left',padx=4)
pb=textbox(tabs.tab('실행계획'),'AS-IS 실행계획');pa=textbox(tabs.tab('실행계획'),'TO-BE 실행계획')
r=tabs.tab('분석 결과');actions=ctk.CTkFrame(r);actions.pack(fill='x');result=textbox(r,'분석 리포트')
def run():put(result,analyzer.analyze(get(before),get(after),get(raw),get(pb),get(pa)))
def export():
    path=filedialog.asksaveasfilename(defaultextension='.xlsx',filetypes=[('Excel','*.xlsx')]);
    if not path:return
    w=Workbook();s=w.active;s.title='Analysis';s.column_dimensions['A'].width=110
    for line in get(result).splitlines():
        cell=s.cell(s.max_row+1,1,line);cell.data_type='s'
    w.save(path)
ctk.CTkButton(actions,text='분석 실행',command=guard(run)).pack(side='left',padx=6)
ctk.CTkButton(actions,text='Excel 저장',command=guard(export)).pack(side='left',padx=6)
h=tabs.tab('분석 이력');hc=ctk.CTkFrame(h);hc.pack(fill='x');history=textbox(h,'저장된 분석 결과')
def db():
    c=sqlite3.connect(Path(__file__).with_name('history.db'));c.execute('CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT)');return c
def refresh():
    with db() as c:put(history,'\n\n'.join(f'#{i} {d}\n{s}' for i,d,s in c.execute('SELECT id,created,report FROM history ORDER BY id DESC')))
def save():
    if not get(result).strip():raise ValueError('분석을 먼저 실행하세요.')
    with db() as c:c.execute('INSERT INTO history(report) VALUES (?)',(get(result),))
    refresh()
ctk.CTkButton(actions,text='이력 저장',command=guard(save)).pack(side='left',padx=6)
ctk.CTkButton(hc,text='새로고침',command=guard(refresh)).pack(side='left',padx=6)
app.mainloop()
