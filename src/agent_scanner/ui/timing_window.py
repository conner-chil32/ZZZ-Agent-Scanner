"""Live breakdown of where scan time goes."""
import tkinter as tk
from tkinter import ttk

from agent_scanner.scanning import performance as perf
from agent_scanner.ui.widgets import label

class Breakdown:
    def __init__(self,app):
        self.app=app
        self.win=tk.Toplevel(app.root)
        self.win.title('Scan timing')
        self.win.geometry('840x620')
        self.win.minsize(660,460)
        self.win.configure(bg=app.bg)
        self.title=label(self.win,'Timing begins after login','Title.TLabel',wraplength=690)
        self.title.pack(anchor='w',padx=16,pady=10)
        self.note=label(self.win,'',wraplength=645)
        self.note.pack(side='bottom',anchor='w',padx=16,pady=10)
        tabs=ttk.Notebook(self.win)
        tabs.pack(fill='both',expand=True,padx=16)
        def table(title,cols):
            f=ttk.Frame(tabs)
            tabs.add(f,text=title)
            tree=ttk.Treeview(f,columns=[c[0] for c in cols],show='headings',selectmode='browse')
            bar=ttk.Scrollbar(f,command=tree.yview)
            tree.configure(yscrollcommand=bar.set)
            for i,(key,width) in enumerate(cols):
                tree.heading(key,text=key)
                tree.column(key,width=width,minwidth=60,anchor='e' if i else 'w')
            bar.pack(side='right',fill='y')
            tree.pack(fill='both',expand=True)
            tree.tag_configure('top',background='#166453',foreground='white')
            return tree
        self.totals=table('Time by activity',[('Activity',270),('Seconds',95),('Share',90),('Calls',85),('ms / call',100)])
        self.people=table('Characters and phases',[('Phase',154),('Total',74),('Waits',75),('Capture',80),('Decode',76),('OCR',70),('Retries*',78),('Other',70)])
        self.refresh()

    def render(self,tree,rows):
        for i,row in enumerate(rows):
            iid=str(i)
            if tree.exists(iid):tree.item(iid,values=row)
            else:tree.insert('','end',iid=iid,values=row,tags=('top',) if i==0 else ())
        for iid in tree.get_children()[len(rows):]:tree.delete(iid)

    def refresh(self):
        if not self.win.winfo_exists():return
        m=self.app.meter
        if m:
            d=m.report()
            largest=max(d['seconds'],key=d['seconds'].get)
            self.title.configure(text=f"{d['elapsed']:.1f} s   •   Largest share: {largest} ({d['percent'][largest]:.1f}%)")
            rows=[]
            for k,val in sorted(d['seconds'].items(),key=lambda x:-x[1]):
                calls=d['calls'].get(k,0)
                avg=f'{1000*val/calls:.1f}' if calls and k!=perf.OCR else '—'
                rows.append((k,f'{val:.2f}',f"{d['percent'][k]:.1f}%",calls or '—',avg))
            self.render(self.totals,rows)
            rows=[]
            for phase in sorted(d['phases'],key=lambda x:-x['elapsed']):
                a=phase['seconds']
                wait=sum(v for k,v in a.items() if k.endswith(('pauses','waits')) or k=='Page navigation')
                capture=a.get('Screenshot capture',0)
                decode=a.get('Image decoding',0)
                ocr=a.get(perf.OCR,0)+a.get(perf.JOIN,0)
                rest=max(0,phase['elapsed']-wait-capture-decode-ocr)
                rows.append((phase['name'],*(f'{v:.2f}' for v in (phase['elapsed'],wait,capture,decode,ocr,phase['overlap'].get('retry_seconds',0),rest))))
            self.render(self.people,rows)
            x=d['overlap']
            self.note.configure(text=f"OCR active {x.get('ocr_active_seconds',0):.1f} s   •   Overlapped other work {x.get('ocr_concurrent_with_other_work_seconds',0):.1f} s   •   Equipment retry passes {d['calls'].get('Retry',0)}\n* Retry time is already included. Pauses include programmed delays. All phase times are in seconds.")
        self.win.after(500,self.refresh)
