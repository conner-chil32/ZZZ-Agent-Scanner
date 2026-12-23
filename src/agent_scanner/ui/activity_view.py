"""Activity log, latest capture and live breakdown of where scan time goes."""
import tkinter as tk
from tkinter import ttk

from PIL import ImageTk

from agent_scanner.scanning import performance as perf
from agent_scanner.ui.page import Page
from agent_scanner.ui.widgets import btn, label

class LogView(tk.Text):
    """Second view of a Text widget. Both always hold the same lines."""
    def __init__(self,source,master,**options):
        tk.BaseWidget._setup(self,master,{})
        self.tk.call(source._w,'peer','create',self._w)
        self.configure(**options)

class ActivityView(Page):
    title='Activity'

    def build(self):
        app=self.app
        self.job=self.fit_job=None
        self.follow=True
        top=ttk.Frame(self.win,padding=(18,12,18,4))
        top.pack(fill='x')
        state=ttk.Frame(top)
        state.pack(fill='x')
        ttk.Label(state,textvariable=app.meta).pack(side='right')
        ttk.Label(state,textvariable=app.status,wraplength=560).pack(side='left')
        self.bar=ttk.Progressbar(top,maximum=100)
        self.bar.pack(fill='x',pady=8)
        times=ttk.Frame(top)
        times.pack(fill='x')
        for title,var in (('Elapsed',app.elapsed),('Est. remaining',app.remaining)):
            label(times,title,'Small.TLabel').pack(side='left',padx=(0,6))
            ttk.Label(times,textvariable=var,style='Clock.TLabel').pack(side='left',padx=(0,15))
        ttk.Label(times,textvariable=app.speed,style='Small.TLabel',wraplength=360).pack(side='right')
        self.tabs=ttk.Notebook(self.win)
        self.tabs.pack(fill='both',expand=True,padx=18,pady=(6,0))
        self.log_tab()
        self.summary=tk.StringVar(value='Timing appears here once a scan is running.')
        self.note=tk.StringVar()
        self.totals=self.table('Time by activity',[('Activity',270),('Seconds',95),('Share',90),('Calls',85),('ms / call',100)])
        self.people=self.table('Characters and phases',[('Phase',154),('Total',74),('Waits',75),('Capture',80),('Decode',76),('OCR',70),('Retries*',78),('Other',70)])
        self.stop=btn(self.footer,'Stop safely',app.cancel_run)
        self.pause=btn(self.footer,'Pause',app.toggle_pause)
        self.refresh()

    def log_tab(self):
        app=self.app
        bg,card,fg,muted,line,accent=app.palette
        tab=ttk.Frame(self.tabs,padding=(0,10,0,0))
        self.tabs.add(tab,text='Log')
        tab.columnconfigure(0,weight=3,uniform='log')
        tab.columnconfigure(1,weight=2,uniform='log')
        tab.rowconfigure(0,weight=1)
        left=ttk.Frame(tab)
        left.grid(row=0,column=0,sticky='nsew')
        scroll=ttk.Scrollbar(left)
        scroll.pack(side='right',fill='y')
        def scrolled(first,last):
            scroll.set(first,last)
            self.follow=float(last)>=1
        self.log=LogView(app.log,left,state='disabled',relief='flat',wrap='word',width=10,height=5,padx=12,pady=10,
                         yscrollcommand=scrolled,**{k:app.log.cget(k) for k in ('bg','fg','font','selectbackground','selectforeground')})
        self.log.pack(fill='both',expand=True)
        # A disabled Text does not take focus by itself, and copying needs it.
        self.log.bind('<Button-1>',lambda e:self.log.focus_set())
        scroll.configure(command=self.log.yview)
        self.log.see('end')
        right=ttk.Frame(tab)
        right.grid(row=0,column=1,sticky='nsew',padx=(12,0))
        self.caption=label(right,'','Detail.TLabel',wraplength=280)
        self.caption.pack(anchor='w',pady=(0,6))
        self.live=tk.Label(right,text='Waiting for a capture',bg=card,fg=muted,width=1,height=1)
        self.live.pack(fill='both',expand=True)
        self.live.bind('<Configure>',self.defer_capture)
        self.captured()

    def table(self,title,cols):
        tab=ttk.Frame(self.tabs,padding=(0,10,0,0))
        self.tabs.add(tab,text=title)
        ttk.Label(tab,textvariable=self.summary,style='Detail.TLabel').pack(anchor='w',pady=(0,8))
        ttk.Label(tab,textvariable=self.note,style='Small.TLabel',wraplength=720).pack(side='bottom',anchor='w',pady=(8,0))
        tree=ttk.Treeview(tab,columns=[c[0] for c in cols],show='headings',selectmode='browse',height=5)
        bar=ttk.Scrollbar(tab,command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        for i,(key,width) in enumerate(cols):
            tree.heading(key,text=key)
            tree.column(key,width=width,minwidth=60,anchor='e' if i else 'w')
        bar.pack(side='right',fill='y')
        tree.pack(fill='both',expand=True)
        tree.tag_configure('top',background='#166453',foreground='white')
        return tree

    def logged(self):
        # Stay put if the user has scrolled up to read.
        if self.follow:self.log.see('end')

    def defer_capture(self,event):
        if self.fit_job is not None:self.win.after_cancel(self.fit_job)
        self.fit_job=self.win.after(90,self.captured)

    def captured(self):
        if self.fit_job is not None:self.win.after_cancel(self.fit_job)
        self.fit_job=None
        app=self.app
        self.caption.configure(text=app.frame_title.cget('text'))
        if app.last_frame is None:return
        im=app.last_frame.copy()
        im.thumbnail((max(1,self.live.winfo_width()-6),max(1,self.live.winfo_height()-6)))
        self.photo=ImageTk.PhotoImage(im,master=self.live)
        self.live.configure(image=self.photo,text='')

    def lock(self):
        for button in (self.stop,self.pause):button.pack_forget()
        if not self.app.running:return
        self.stop.pack(side='left')
        self.pause.pack(side='left',padx=8)

    def refresh(self):
        app=self.app
        waiting=str(app.bar.cget('mode'))=='indeterminate'
        self.bar.configure(value=0 if waiting else app.bar['value'])
        if app.running!=bool(self.stop.winfo_manager()):self.lock()
        self.stop.configure(state=str(app.cancel.cget('state')))
        self.pause.configure(text=app.pausebtn.cget('text'),state=str(app.pausebtn.cget('state')))
        if app.meter:self.timing(app.meter.report())
        self.job=self.win.after(500,self.refresh)

    def timing(self,d):
        if not d['seconds']:return
        largest=max(d['seconds'],key=d['seconds'].get)
        self.summary.set(f"{d['elapsed']:.1f} s   •   Largest share: {largest} ({d['percent'][largest]:.1f}%)")
        rows=[]
        for k,val in sorted(d['seconds'].items(),key=lambda x:-x[1]):
            calls=d['calls'].get(k,0)
            avg=f'{1000*val/calls:.1f}' if calls and k!=perf.OCR else '—'
            rows.append((k,f'{val:.2f}',f"{d['percent'][k]:.1f}%",calls or '—',avg))
        self.fill(self.totals,rows)
        rows=[]
        for phase in sorted(d['phases'],key=lambda x:-x['elapsed']):
            a=phase['seconds']
            wait=sum(v for k,v in a.items() if k.endswith(('pauses','waits')) or k=='Page navigation')
            capture=a.get('Screenshot capture',0)
            decode=a.get('Image decoding',0)
            ocr=a.get(perf.OCR,0)+a.get(perf.JOIN,0)
            rest=max(0,phase['elapsed']-wait-capture-decode-ocr)
            rows.append((phase['name'],*(f'{v:.2f}' for v in (phase['elapsed'],wait,capture,decode,ocr,phase['overlap'].get('retry_seconds',0),rest))))
        self.fill(self.people,rows)
        x=d['overlap']
        self.note.set(f"OCR active {x.get('ocr_active_seconds',0):.1f} s   •   Overlapped other work {x.get('ocr_concurrent_with_other_work_seconds',0):.1f} s   •   Equipment retry passes {d['calls'].get('Retry',0)}\n* Retry time is already included. Pauses include programmed delays. All phase times are in seconds.")

    def fill(self,tree,rows):
        for i,row in enumerate(rows):
            iid=str(i)
            if tree.exists(iid):tree.item(iid,values=row)
            else:tree.insert('','end',iid=iid,values=row,tags=('top',) if i==0 else ())
        for iid in tree.get_children()[len(rows):]:tree.delete(iid)

    def close(self,restore=True):
        for job in (self.job,self.fit_job):
            if job is not None:self.win.after_cancel(job)
        super().close(restore)
