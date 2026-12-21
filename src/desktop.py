import portable_runtime as portable
import windowbar
import screens
import lettering
import portraits
import layouts
import performance as perf
from scan_time import ScanTime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path
from PIL import Image, ImageTk
from threading import Thread, Event
from worktree import WorkTree
import lifecycle
import dashboard
import persistent_ocr
from queue import Queue, Empty
import json, os, sys, time, traceback, subprocess, tempfile
import agent_workflow as w
import scanner as s
import character_keys as ck

BG='#eff3f7'
INK='#17293a'
TEAL='#00695e'

def btn(parent,label,action,accent=False):
    return ttk.Button(parent,text=label,command=action,style='Primary.TButton' if accent else 'TButton')

def label(parent,text,style='TLabel',**kw):
    return ttk.Label(parent,text=text,style=style,**kw)

def open_path(p):
    if os.name=='nt':os.startfile(str(p))
    else:subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(p)])

def number(x):
    v=float(x)
    if not 0<=v<=10000000:raise ValueError('Check the numeric values.')
    return int(v) if v.is_integer() else v

class Editor:
    def __init__(self,app):
        self.app=app
        self.session=app.session
        app.editor=self
        screens.banner(app)
        self.from_dashboard=app.layout.visible
        app.layout.hide()
        if self.from_dashboard:app.banner.pack(fill='x')
        app.home_button.configure(state='disabled')
        app.split.pack_forget()
        app.tree_button.configure(state='disabled')
        app.settings_button.configure(state='disabled')
        self.win=ttk.Frame(app.root)
        self.win.pack(fill='both',expand=True)
        self.top=label(self.win,'','Title.TLabel')
        self.top.pack(anchor='w',padx=18,pady=(8,3))
        self.reason=label(self.win,'','Small.TLabel',wraplength=740)
        self.reason.pack(anchor='w',padx=18)
        footer=ttk.Frame(self.win,padding=12)
        footer.pack(side='bottom',fill='x')
        btn(footer,'Finish later',self.close).pack(side='left')
        btn(footer,'Save & next',self.submit,True).pack(side='right')
        btn(footer,'Keep flagged',self.skip).pack(side='right',padx=6)
        self.discard=btn(footer,'Keep old build',self.discard_build)
        self.discard.pack(side='right',padx=4)
        self.missing=btn(footer,'Mark missing',self.mark_missing)
        self.missing.pack(side='right')
        pane=ttk.Panedwindow(self.win,orient='horizontal')
        pane.pack(fill='both',expand=True,padx=14,pady=8)
        left=ttk.Frame(pane,width=190);pane.add(left,weight=0)
        bg,card,fg,muted,line,accent=app.palette
        label(left,screens.heading(app,1,'Flags'),'Band.TLabel').pack(fill='x',pady=(0,6))
        self.list=tk.Listbox(left,exportselection=False,width=29,relief='flat',highlightthickness=0,font=('Segoe UI',-14),selectbackground=accent,selectforeground=bg if app.dark.get() else '#ffffff')
        bar=ttk.Scrollbar(left,command=self.list.yview)
        bar.pack(side='right',fill='y')
        self.list.configure(yscrollcommand=bar.set)
        self.list.pack(fill='both',expand=True)
        self.list.bind('<<ListboxSelect>>',self.pick)
        self.middle=ttk.Frame(pane,width=450);pane.add(self.middle,weight=3)
        side=ttk.Frame(pane,width=300);pane.add(side,weight=2)
        label(side,screens.heading(app,3,'Capture'),'Band.TLabel').pack(fill='x',pady=(0,6))
        self.choice=ttk.Combobox(side,state='readonly')
        self.choice.pack(fill='x')
        self.choice.bind('<<ComboboxSelected>>',self.preview)
        self.image=tk.Label(side,bg=card,fg=muted,text='No screenshot available',width=1,height=1)
        self.image.pack(fill='both',expand=True,pady=6)
        self.preview_job=None
        self.source=None
        self.image.bind('<Configure>',self.defer_preview)
        self.image.bind('<Double-1>',lambda e:self.open_image())
        btn(side,'Open full image',self.open_image).pack()
        self.paths=[]
        self.reload()

    def close(self):
        self.app.status.set(f'{len(self.session.queue())} items still flagged. Changes saved.')
        if self.preview_job is not None:self.win.after_cancel(self.preview_job)
        self.win.destroy()
        self.app.editor=None
        screens.banner(self.app)
        self.app.home_button.configure(state='normal')
        if self.from_dashboard:self.app.layout.show()
        else:self.app.split.pack(fill='both',expand=True)
        self.app.tree_button.configure(state='normal')
        self.app.settings_button.configure(state='normal')
        self.app.meta.set(f'{len(self.session.queue())} items for review')
        if self.app.paused:self.app.pause_status()
    def reload(self):
        self.jobs=self.session.queue()
        if not self.jobs:
            self.close()
            messagebox.showinfo('Review','All flags resolved. JSON saved.')
            return
        self.list.delete(0,'end')
        for n,k in self.jobs:self.list.insert('end',self.job_title(n,k))
        self.show(min(getattr(self,'index',0),len(self.jobs)-1))
    def job_title(self,n,k):
        title=n if k=='disc_set' else ck.display(n)
        field='Disc '+str(w.SLOTS.index(k)) if k in w.SLOTS and k!='engine' else 'W-Engine' if k=='engine' else k.replace('_',' ').title()
        return f'{title}  /  {field}'
    def pick(self,event):
        if self.list.curselection():self.show(self.list.curselection()[0])
    def skip(self):
        if self.index+1==len(self.jobs):self.close()
        else:self.show(self.index+1)
    def defer_preview(self,event):
        if self.preview_job is not None:self.win.after_cancel(self.preview_job)
        self.preview_job=self.win.after(100,self.preview)

    def preview(self,*args):
        if self.preview_job is not None:
            self.win.after_cancel(self.preview_job)
            self.preview_job=None
        if not self.paths:return
        path=self.paths[max(0,self.choice.current())]
        if path!=self.source:
            with Image.open(path) as src:
                self.original=src.convert('RGB')
            self.source=path
        im=self.original.copy()
        im.thumbnail((max(20,self.image.winfo_width()-6),max(20,self.image.winfo_height()-6)))
        self.pic=ImageTk.PhotoImage(im)
        self.image.configure(image=self.pic,text='')
    def open_image(self):
        if self.paths:open_path(self.paths[max(0,self.choice.current())])
    def show(self,i):
        self.index=i
        self.list.selection_clear(0,'end');self.list.selection_set(i);self.list.see(i)
        n,k=self.jobs[i]; self.name=n; self.key=k
        self.top.configure(text=f'   {i+1:02} / {len(self.jobs):02}    {self.job_title(n,k)}')
        screens.icon(self.app,n,self.top)
        self.paths=self.session.images(n,k)
        self.choice.configure(values=[p.name for p in self.paths])
        if self.paths:self.choice.current(0);self.preview()
        else:self.choice.set('');self.image.configure(image='',text='No screenshot available')
        self.discard.configure(state='normal' if 'build' in self.session.notes.get(n,{}) else 'disabled')
        self.missing.configure(state='normal' if k in w.SLOTS else 'disabled')
        for child in self.middle.winfo_children():child.destroy()
        label(self.middle,screens.heading(self.app,2,"Correction"),"Band.TLabel").pack(fill="x",padx=4,pady=(0,6))
        value=self.session.get(n,k)
        note=self.session.notes.get(n,{}).get(k,{})
        reason=note.get('reason') or ', '.join(value.get('unread_fields',[])) or 'Check the values against your build.'
        self.reason.configure(text=reason)
        self.rename=None
        if n.startswith('card_') and k=='details':
            label(self.middle,'Character name').pack(anchor='w')
            self.rename=ttk.Entry(self.middle);self.rename.pack(fill='x')
        tabs=self.tabs=ttk.Notebook(self.middle);tabs.pack(fill='both',expand=True)
        self.fields={}
        if k!='build':
            tab=ttk.Frame(tabs);tabs.add(tab,text='Edit fields')
            cv=tk.Canvas(tab,highlightthickness=0,bg=self.app.bg,width=320)
            scroll=ttk.Scrollbar(tab,command=cv.yview)
            scroll.pack(side='right',fill='y');cv.pack(fill='both',expand=True)
            cv.configure(yscrollcommand=scroll.set)
            form=ttk.Frame(cv,padding=10)
            window=cv.create_window(0,0,window=form,anchor='nw')
            cv.bind('<Configure>',lambda e:cv.itemconfigure(window,width=e.width))
            form.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
            self.form(form,value)
        raw=ttk.Frame(tabs);tabs.add(raw,text='Build preview' if k=='build' else 'Paste / edit JSON')
        self.raw=tk.Text(raw,width=40,height=12,wrap='word',font=('Consolas',10),undo=True)
        self.raw.pack(fill='both',expand=True)
        self.raw.insert('1.0',json.dumps(value,indent=2,ensure_ascii=False))
        if k=='build':self.raw.configure(state='disabled')
    def form(self,f,v):
        def field(key,title,val,lines=1):
            label(f,title,'Detail.TLabel').pack(anchor='w',pady=(5,2))
            t=tk.Text(f,height=lines,width=22,wrap='word',font=('Segoe UI',10),relief='solid',borderwidth=1,padx=4,pady=3)
            t.pack(fill='x');t.insert('1.0','' if val is None else str(val))
            self.fields[key]=t
        if self.key=='disc_set':
            field('2_piece','Two-piece effect',v.get('2_piece'),3)
            field('4_piece','Four-piece effect',v.get('4_piece'),7)
        elif self.key=='details':
            field('level','Level',v.get('level'))
            if any(k in v for k in w.collection.FIELDS) or any(k in self.reason.cget('text') for k in w.collection.FIELDS):
                field('mindscapes','Mindscapes (0–6)',v.get('mindscapes'))
                field('potential_vision','Potential Vision (0–6, blank if absent)',v.get('potential_vision'))
                field('skins','Skins · one name = owned or locked per line','\n'.join(f'{n} = {state}' for n,state in v.get('skins',{}).items()),5)
            for g in ('stats','skills'):
                label(f,g.title()+'   •   one name = value per line').pack(anchor='w',pady=(8,0))
                field(g,'Add any missing rows here','\n'.join(f"{k} = {x if x is not None else ''}" for k,x in v[g].items()),max(6,len(v[g])+1))
        else:
            engine=self.key=='engine'
            field('name','W-Engine' if engine else 'Disc set',v.get('name'))
            field('level','Level',v.get('level'))
            label(f,'One stat per line, e.g. DEF = 30 or CRIT Rate = 4.9%',wraplength=330).pack(anchor='w',pady=7)
            for key in ['base_stats','advanced_stats' if engine else 'random_stats']:
                field(key,key.replace('_',' ').title(),'\n'.join(f"{x['name']} = {x['value']}{'%' if x['percent'] else ''}" for x in v.get(key,[]) or []),4 if key=='random_stats' else 1)
            if engine:field('effect','Engine effect',v.get('effect'),5)
    def read(self):
        if self.key=='build' or self.tabs.index('current')==1:return json.loads(self.raw.get('1.0','end'))
        result={}
        for k,t in self.fields.items():
            text=t.get('1.0','end').strip()
            if k in ('level','mindscapes','potential_vision'):
                if k!='potential_vision' or text:result[k]=int(text)
            elif k=='skins':
                result[k]={}
                for line in text.splitlines():
                    if not line.strip():continue
                    title,sep,state=line.rpartition('=')
                    w.collection.add_skin(result[k],title,state.strip().lower())
            elif k in ('skills','stats','base_stats','random_stats','advanced_stats'):
                values=[]
                for line in text.splitlines():
                    if not line.strip():continue
                    name,eq,v=line.partition('=')
                    if not eq or not name.strip():raise ValueError('Use name = value, one per line.')
                    values.append(dict(name=name.strip(),value=number(v.strip().rstrip('%')),percent=v.strip().endswith('%')))
                result[k]={ck.key(x['name']):x['value'] for x in values} if k in ('stats','skills') else values
            else:result[k]=text
        return result
    def discard_build(self):
        if messagebox.askyesno('Keep old build','Discard the pending build and keep the previous character record?',parent=self.win):
            self.session.notes.pop(self.name,None)
            self.session.save()
            self.reload()
    def mark_missing(self):
        if messagebox.askyesno('Confirm','Mark this equipment slot as empty?',parent=self.win):self.submit(True)
    def submit(self,missing=False):
        try:
            val={'status':'missing'} if missing else self.read()
            self.session.apply(self.name,self.key,val,self.rename.get() if self.rename else None)
        except Exception as exc:
            messagebox.showerror('Could not save',str(exc),parent=self.win);return
        self.reload()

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

class App:
    def __init__(self,root):
        self.root=root
        self.editor=None
        self.cover_index=0
        self.prefs=dashboard.load()
        self.output=str(portable.ROOT)
        self.dark=tk.BooleanVar(value=self.prefs.get('dark',True))
        self.hidden=tk.BooleanVar(value=self.prefs.get('background',False))
        self.last_frame=None
        self.meter=None
        self.breakdown=None
        root.title('Agent Scanner  /  4.26')
        root.geometry('1270x750');root.minsize(790,610+windowbar.HEIGHT)
        root.configure(bg=BG)
        self.style=style=ttk.Style(root);style.theme_use('clam')
        style.configure('.',font=('Segoe UI',10),background=BG,foreground=INK)
        style.configure('Title.TLabel',font=('Segoe UI',17,'bold'))
        style.configure('Small.TLabel',foreground='#486078')
        style.configure('TButton',padding=(10,8))
        style.configure('Primary.TButton',background=TEAL,foreground='white')
        style.map('Primary.TButton',background=[('active','#00564e'),('disabled','#738990')])
        style.configure('Horizontal.TProgressbar',background=TEAL,troughcolor='#d5e0e7')
        self.design=self.prefs.get('design')
        if self.design not in tuple(dashboard.DESIGNS):self.design='Night Signal'
        self.artwork=self.prefs.get('artwork',True)
        self.images={}
        for asset, *_ in dashboard.DESIGNS.values():
            try:self.images[asset]=tk.PhotoImage(master=root,file=str(Path(__file__).with_name(asset+'.png')))
            except tk.TclError:pass
        self.windowbar=windowbar.WindowBar(self)
        self.banner=banner=tk.Frame(root)
        banner.pack(fill='x')
        self.brand=tk.Label(banner,text='AGENT SCANNER   /   4.26',padx=16,pady=9)
        self.brand.pack(side='left')
        self.settings_button=btn(banner,'Settings',self.settings,True)
        self.settings_button.pack(side='right',padx=12,pady=6)
        self.home_button=btn(banner,'Dashboard',lambda:self.layout.show())
        self.home_button.pack(side='right',padx=6)
        self.tree_button=btn(banner,'Hide tree',self.toggle_tree)
        self.tree_button.pack(side='right')
        self.art=tk.Label(banner,bd=0,padx=0,pady=0)
        self.art.pack(side='left',expand=True)
        self.split=tk.PanedWindow(root,orient='horizontal',sashwidth=6,bg='#cad8e1',bd=0,showhandle=True)
        self.split.pack(fill='both',expand=True)
        self.worktree=WorkTree(self.split)
        folder=Path(self.prefs.get('portrait_folder') or portraits.DEFAULT)
        self.worktree.assets.refresh(folder if folder.is_dir() else portraits.DEFAULT)
        body=self.body=ttk.Frame(self.split,padding=(18,12))
        self.split.add(self.worktree.frame,width=384,minsize=260,stretch='never')
        self.split.add(body,minsize=740,stretch='always')
        self.tree_visible=True
        self.tree_width=self.prefs.get('tree_width',384)
        self.preview_timer=None
        screen=root.winfo_screenwidth()
        if isinstance(screen,int):
            width=min(screen-24,self.prefs.get('width',1310))
            height=min(root.winfo_screenheight()-80,self.prefs.get('height',820))
            root.geometry(f'{width}x{height}')
            self.split.paneconfigure(self.worktree.frame,width=max(260,min(width-750,self.prefs.get('tree_width',410))))
            if screen<1010 or not self.prefs.get('tree',True):
                self.toggle_tree()
                self.tree_width=self.prefs.get('tree_width',410)
            else:root.minsize(1010,610+windowbar.HEIGHT)
        self.mode=tk.IntVar(value=self.prefs.get('mode',0))
        self.path=tk.StringVar()
        self.option=tk.StringVar()
        self.status=tk.StringVar(value='Ready')
        self.meta=tk.StringVar(value='0%')
        self.clock=None
        self.elapsed=tk.StringVar(value='00:00:00')
        self.remaining=tk.StringVar(value='—')
        self.speed=tk.StringVar(value='')
        self.gate=lifecycle.ScanGate();self.paused=False
        self.worker=None;self.closing=False;self.children=None
        self.events=Queue();self.stop=Event();self.running=False;self.session=None
        actions=self.actions=ttk.Frame(body)
        actions.pack(side='bottom',fill='x',pady=(9,0))
        self.startbtn=btn(actions,'Start scan',self.begin,True)
        self.pausebtn=btn(actions,'Pause',self.toggle_pause)
        self.cancel=btn(actions,'Stop safely',self.cancel_run)
        self.showfolder=btn(actions,'Open folder',self.folder)
        self.reopen=btn(actions,'Review flags',self.review_selected)
        self.timingbtn=btn(actions,'Timing',self.show_timing)
        self.detailsbtn=btn(actions,'Activity',self.toggle_activity)
        self.details_open=False
        body=self.form_area=ttk.Frame(body)
        body.pack(fill='both',expand=True)
        header=ttk.Frame(body);header.pack(fill='x')
        self.task_heading=label(header,'Choose a task','Title.TLabel')
        self.task_heading.pack(side='left')
        self.threads=tk.StringVar(value=str(self.prefs.get('threads',s.WORKERS)))
        self.spinner=ttk.Spinbox(header,from_=1,to=16,width=4,textvariable=self.threads)
        self.spinner.pack(side='right')
        label(header,'OCR threads').pack(side='right',padx=8)
        modes=ttk.Frame(body);modes.pack(fill='x',pady=(9,6))
        self.mode_buttons=[]
        self.controls=[]
        for i,title in enumerate(('New scan','Retry flagged','Update by name','Manual review')):
            rb=ttk.Radiobutton(modes,style='Mode.TRadiobutton',text=title,variable=self.mode,value=i,command=self.switch)
            modes.columnconfigure(i,weight=1,uniform='mode')
            rb.grid(row=0,column=i,sticky='nsew',padx=2)
            self.controls.append(rb)
            self.mode_buttons.append(rb)
        self.explain=label(body,'','Guide.TLabel',wraplength=635)
        self.explain.pack(fill='x',pady=(0,13))
        self.pathlabel=label(body,'','Detail.TLabel');self.pathlabel.pack(anchor='w')
        row=ttk.Frame(body);row.pack(fill='x',pady=4)
        self.entry=ttk.Entry(row,textvariable=self.path)
        self.entry.pack(side='left',expand=True,fill='x',ipady=4)
        browse=self.browsebtn=btn(row,'Browse…',self.browse);browse.pack(side='left',padx=(8,0))
        self.controls.extend([self.entry,browse])
        self.optlabel=label(body,'','Detail.TLabel');self.optlabel.pack(anchor='w')
        self.opt=ttk.Entry(body,textvariable=self.option);self.opt.pack(fill='x',ipady=4,pady=4)
        self.controls.append(self.opt)
        self.setup_picker(body)
        self.hint=label(body,'','Small.TLabel',wraplength=690);self.hint.pack(anchor='w',pady=4)
        self.summary=label(body,'','Guide.TLabel',wraplength=635)
        self.option.trace_add('write',self.describe_limit)
        body=self.activity_area=ttk.Frame(self.body)
        state=ttk.Frame(body);state.pack(fill='x')
        ttk.Label(state,textvariable=self.meta).pack(side='right')
        ttk.Label(state,textvariable=self.status,wraplength=515).pack(side='left')
        self.bar=ttk.Progressbar(body,maximum=100);self.bar.pack(fill='x',pady=8)
        times=ttk.Frame(body)
        times.pack(fill='x',pady=(0,7))
        for title,var in [('Elapsed',self.elapsed),('Est. remaining',self.remaining)]:
            label(times,title,'Small.TLabel').pack(side='left',padx=(0,6))
            ttk.Label(times,textvariable=var,font=('Consolas',11,'bold'),style='Clock.TLabel').pack(side='left',padx=(0,15))
        ttk.Label(times,textvariable=self.speed,style='Small.TLabel',wraplength=350).pack(side='right')
        lower=ttk.Frame(body)
        lower.pack(fill='both',expand=True)
        lower.columnconfigure(0,weight=3,uniform='dashboard')
        lower.columnconfigure(1,weight=2,uniform='dashboard')
        lower.rowconfigure(1,weight=1)
        self.activity=label(lower,'Activity','Detail.TLabel')
        self.activity.grid(row=0,column=0,sticky='w',pady=4)
        self.frame_title=label(lower,'Latest capture','Detail.TLabel',wraplength=260)
        self.frame_title.grid(row=0,column=1,sticky='w',padx=8)
        self.live=tk.Label(lower,text='Waiting for a capture',bg='#172532',fg='#a6baca',width=1,height=1)
        self.live.grid(row=1,column=1,sticky='nsew',padx=(8,0))
        self.frame_job=None
        self.live.bind('<Configure>',self.defer_frame)
        self.log=tk.Text(lower,height=5,width=10,bg='#182c3e',fg='#e0f2f1',font=('Consolas',10),state='disabled',relief='flat',padx=12,pady=10,wrap='word')
        self.log.grid(row=1,column=0,sticky='nsew')
        dashboard.theme(self)
        self.switch()
        self.layout=layouts.Layout(self)
        self.worktree.changed=self.layout.refresh
        self.layout.show()
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.after(100,self.poll)
        root.after(screens.INTERVAL,lambda:screens.cycle(self))
    def show_setup(self,name=None):
        self.layout.hide()
        self.details_open=False
        self.setup_actions()
        self.banner.pack(fill='x')
        self.split.pack(fill='both',expand=True)
        self.root.after_idle(self.render_frame)
        if name:
            if not self.tree_visible:self.toggle_tree()
            tree=self.worktree
            tree.only.set(False)
            tree.search.set('')
            tree.filter()
            iid=json.dumps(('characters',name))
            if iid in tree.nodes:
                tree.tree.selection_set(iid)
                tree.tree.focus(iid)
                tree.expand()
                tree.tree.item(iid,open=True)
                tree.tree.see(iid)
            else:tree.caption.configure(text=ck.display(name)+' • Waiting for a saved record')

    def defer_frame(self,event):
        if self.last_frame is None:return
        if self.frame_job is not None:self.root.after_cancel(self.frame_job)
        self.frame_job=self.root.after(90,self.render_frame)

    def render_frame(self,event=None):
        if self.frame_job is not None:
            self.root.after_cancel(self.frame_job)
            self.frame_job=None
        if self.last_frame is None:return
        if hasattr(self,'layout') and self.layout.visible:
            self.layout.refresh()
            return
        im=self.last_frame.copy()
        im.thumbnail((max(1,self.live.winfo_width()-6),max(1,self.live.winfo_height()-6)))
        self.live_photo=ImageTk.PhotoImage(im,master=self.live)
        self.live.configure(image=self.live_photo,text='')

    def open_catalog(self):
        import subprocess,sys
        current=getattr(self,'catalog_process',None)
        if current is not None and current.poll() is None:
            messagebox.showinfo('W-Engine Catalog','The catalog is already open. Switch to it from the taskbar.')
            return
        folder=portable.ROOT
        try:
            self.catalog_process=subprocess.Popen(portable.catalog_command(),cwd=folder)
        except OSError as exc:
            messagebox.showerror('W-Engine Catalog',str(exc))

    def settings(self):
        win=tk.Toplevel(self.root)
        win.title('Settings')
        win.transient(self.root)
        win.resizable(False,False)
        panel=ttk.Frame(win,padding=20)
        panel.pack(fill='both',expand=True)
        choice=tk.StringVar(value=self.design)
        dark=tk.BooleanVar(value=self.dark.get())
        art=tk.BooleanVar(value=self.artwork)
        tree=tk.BooleanVar(value=self.tree_visible)
        hidden=tk.BooleanVar(value=self.hidden.get())
        threads=tk.StringVar(value=self.threads.get())
        label(panel,'Dashboard style','Title.TLabel').pack(anchor='w')
        for name,(asset,_,_,_) in dashboard.DESIGNS.items():
            row=ttk.Frame(panel)
            row.pack(fill='x',pady=3)
            ttk.Radiobutton(row,text=name,value=name,variable=choice).pack(side='left')
            thumb=self.images.get(asset)
            if thumb:
                tile=ttk.Label(row,image=thumb,cursor='hand2')
                tile.pack(side='right',padx=(18,0))
                tile.bind('<Button-1>',lambda e,n=name:choice.set(n))
        options=ttk.Frame(panel)
        options.pack(fill='x',pady=10)
        for j,(name,var) in enumerate([('Dark mode',dark),('Dashboard artwork',art),('Work tree in setup',tree)]):
            ttk.Checkbutton(options,text=name,variable=var).grid(row=j//2,column=j%2,sticky='w',padx=(0,20),pady=3)
        folder=tk.StringVar(value=str(self.worktree.assets.folder))
        files=ttk.Frame(panel)
        files.pack(fill='x',pady=4)
        def choose():
            new=filedialog.askdirectory(parent=win,initialdir=folder.get(),title='Character portrait folder')
            if new:folder.set(new)
        btn(files,'Portrait folder…',choose).pack(side='left')
        btn(files,'Reset',lambda:folder.set(str(portraits.DEFAULT))).pack(side='right')
        ttk.Entry(files,textvariable=folder,state='readonly',width=20).pack(side='left',fill='x',expand=True,padx=6)
        ttk.Separator(panel).pack(fill='x',pady=5)
        label(panel,'Scanner','Title.TLabel').pack(anchor='w')
        line=ttk.Frame(panel)
        line.pack(fill='x',pady=6)
        state='disabled' if self.running else 'normal'
        ttk.Checkbutton(line,text='Background browser',variable=hidden,state=state).pack(side='left')
        ttk.Spinbox(line,from_=1,to=16,width=5,textvariable=threads,state=state).pack(side='right')
        label(line,'OCR threads').pack(side='right',padx=8)
        if self.running:label(panel,'Scanner options unlock after the scan.','Small.TLabel').pack(anchor='w')
        def save():
            if state=='normal':
                value=threads.get().strip()
                if value not in map(str,range(1,17)):
                    messagebox.showerror('OCR threads','Enter a whole number from 1 to 16.',parent=win)
                    return
                self.threads.set(value)
                self.hidden.set(hidden.get())
            if Path(folder.get())!=self.worktree.assets.folder:
                self.worktree.assets.refresh(folder.get())
                self.layout.zoom.clear()
                for b in self.buttons:screens.icon(self,b.character_key,b)
            self.design=choice.get()
            self.dark.set(dark.get())
            self.artwork=art.get()
            if tree.get()!=self.tree_visible:self.toggle_tree()
            win.destroy()
            dashboard.theme(self)
            if self.layout.visible:self.layout.refresh()
            self.root.update_idletasks()
            self.save_settings()
        actions=ttk.Frame(panel)
        actions.pack(fill='x',pady=(14,0))
        btn(actions,'Save settings',save,True).pack(side='right')
        btn(actions,'W-Engine Catalog',self.open_catalog).pack(side='left',padx=(0,8))
        btn(actions,'Cancel',win.destroy).pack(side='right',padx=8)
        win.bind('<Escape>',lambda e:win.destroy())
        win.update_idletasks()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-win.winfo_reqwidth())//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-win.winfo_reqheight())//2
        win.geometry(f'+{max(0,x)}+{max(0,y)}')
        win.grab_set()
        win.focus_set()

    def save_settings(self):
        if not hasattr(self,'prefs'):return
        try:
            dashboard.HOME.mkdir(parents=True,exist_ok=True)
            threads=self.threads.get()
            w.atomic(dashboard.PREFS,dict(width=self.root.winfo_width(),height=self.root.winfo_height(),
                tree=self.tree_visible,tree_width=self.worktree.frame.winfo_width() if self.tree_visible and self.worktree.frame.winfo_width()>1 else self.tree_width,
                design=self.design,artwork=self.artwork,mode=self.mode.get(),dark=self.dark.get(),background=self.hidden.get(),
                threads=int(threads) if threads in map(str,range(1,17)) else s.WORKERS,
                portrait_folder=str(self.worktree.assets.folder) if self.worktree.assets.folder!=portraits.DEFAULT else "",json=self.json_path))
        except (OSError,ValueError,tk.TclError) as exc:self.line('Settings unavailable '+str(exc))

    def setup_picker(self,body):
        self.checks={}
        self.buttons=[]
        self.json_path=self.prefs.get('json','')
        self.loaded=None
        self.timer=None
        self.picker=ttk.Frame(body)
        self.pick_title=label(self.picker,'','Detail.TLabel')
        self.pick_title.pack(anchor='w',pady=(4,3))
        tools=ttk.Frame(self.picker)
        tools.pack(fill='x')
        self.search=tk.StringVar(value='')
        label(tools,'Search').pack(side='left',padx=(0,5))
        search=ttk.Entry(tools,textvariable=self.search,width=13)
        search.pack(side='left',ipady=3)
        search.bind('<Escape>',lambda e:self.search.set(''))
        reset=btn(tools,'Clear search',lambda:self.search.set(''))
        reset.pack(side='left',padx=4)
        self.controls.extend([search,reset])
        self.shown=[]
        self.search.trace_add('write',self.filter_names)
        self.count_label=label(tools,'Choose a JSON file above','Small.TLabel')
        self.count_label.pack(side='left')
        for title,state in [('Clear shown',False),('Select shown',True)]:
            control=btn(tools,title,lambda state=state:self.select_all(state))
            control.pack(side='right',padx=3)
            self.controls.append(control)
        self.canvas=tk.Canvas(self.picker,bg=BG,height=156,highlightthickness=0)
        scroll=ttk.Scrollbar(self.picker,command=self.canvas.yview)
        scroll.pack(side='right',fill='y')
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(fill='both',expand=True)
        self.gridbox=ttk.Frame(self.canvas)
        win=self.canvas.create_window(0,0,window=self.gridbox,anchor='nw')
        self.columns=3
        def resize(e):
            self.canvas.itemconfigure(win,width=e.width)
            columns=max(2,min(5,e.width//215))
            if columns!=self.columns:
                for i in range(5):self.gridbox.columnconfigure(i,weight=int(i<columns),uniform='columns' if i<columns else '')
                self.columns=columns
                self.filter_names()
        self.canvas.bind('<Configure>',resize)
        self.gridbox.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        for i in range(self.columns):self.gridbox.columnconfigure(i,weight=1,uniform='columns')
        for widget in (self.gridbox,self.canvas):widget.bind('<MouseWheel>',self.wheel)
        self.path.trace_add('write',self.path_changed)
    def wheel(self,event):
        self.canvas.yview_scroll(-1 if event.delta>0 else 1,'units')
        return 'break'
    def toggle_tree(self):
        if self.tree_visible:
            if self.worktree.frame.winfo_width()>1:self.tree_width=max(260,self.worktree.frame.winfo_width())
            self.split.forget(self.worktree.frame)
            self.root.minsize(790,610+windowbar.HEIGHT)
        else:
            self.root.minsize(1010,610+windowbar.HEIGHT)
            self.split.add(self.worktree.frame,before=self.body,width=self.tree_width,minsize=260,stretch='never')
        self.tree_visible=not self.tree_visible
        self.tree_button.configure(text='Hide tree' if self.tree_visible else 'Show tree')
    def describe_limit(self,*args):
        if self.mode.get()!=0:return
        raw=self.option.get().strip()
        valid=not raw or (raw.isdecimal() and len(raw)<9 and int(raw)>0)
        if not valid:
            msg='Enter a positive whole number or leave the limit blank.'
        else:
            scope='All visible agents' if not raw else 'First '+raw+(' agent' if raw=='1' else ' agents')
            msg=scope+'    /    New characters.json\nYour previous scans will stay in their own folders.'
        self.summary.configure(text=msg)
        if not self.running:self.startbtn.configure(state='normal' if valid else 'disabled')

    def preview_file(self):
        self.preview_timer=None
        if self.running or not self.mode.get():return
        path=Path(self.path.get().strip().strip('"')).expanduser()
        try:
            if not path.is_file():raise ValueError()
            session=w.Session(path)
            self.worktree.update(session.path,session.data,{n:tuple(d) for n,d in session.notes.items()})
            count=len(session.data['characters'])
            self.summary.configure(text=f'{count} agents    /    {len(session.queue())} flagged items')
        except (ValueError,KeyError,TypeError,OSError,AttributeError):
            self.worktree.update(None,{}, {})
            self.worktree.caption.configure(text='Choose a valid scanner JSON file')
            self.summary.configure(text='Choose a scanner export named characters.json to continue.')
    def path_changed(self,*args):
        if self.preview_timer is not None:self.root.after_cancel(self.preview_timer)
        self.preview_timer=None
        if self.mode.get() in (1,3):self.preview_timer=self.root.after(250,self.preview_file)
        if self.timer is not None:self.root.after_cancel(self.timer)
        self.timer=None
        if self.mode.get():
            self.json_path=self.path.get()
        elif self.path.get():self.output=self.path.get()
        if self.mode.get()==2:
            self.timer=self.root.after(200,self.load_list)
    def load_list(self):
        self.timer=None
        if self.mode.get()!=2:return
        path=Path(self.path.get().strip().strip('"')).expanduser()
        try:
            session=w.Session(path) if path.is_file() else None
            keys=list(session.data['characters']) if session else []
            if session and not self.running:
                self.worktree.update(session.path,session.data,{n:tuple(d) for n,d in session.notes.items()})
            info='No characters in this file' if path.is_file() else 'Choose a JSON file above'
        except Exception:
            keys=[]
            info='Choose a valid scanner JSON file'
        if not keys and not self.running:self.worktree.update(None,{}, {})
        if keys and self.loaded==path and list(self.checks)==keys:
            self.update_count()
            return
        self.loaded=path
        for b in self.buttons:b.destroy()
        self.buttons=[]
        self.checks={}
        self.search.set('')
        self.checks={name:tk.BooleanVar(value=False) for name in keys}
        self.buttons=[]
        for i,key in enumerate(sorted(keys,key=ck.display)):
            b=ttk.Checkbutton(self.gridbox,style='Agent.TCheckbutton',text='  '+ck.display(key),variable=self.checks[key],command=self.update_count)
            b.character_key=key
            screens.icon(self,key,b)
            b.bind('<MouseWheel>',self.wheel)
            self.buttons.append(b)
        self.canvas.yview_moveto(0)
        if keys:self.filter_names()
        else:self.count_label.configure(text=info)
    def filter_names(self,*args):
        query=' '.join(self.search.get().casefold().replace('_',' ').split())
        self.shown=[]
        for b in self.buttons:
            key=b.character_key
            if query in key.replace('_',' ').casefold() or query in ck.display(key).casefold():
                i=len(self.shown)
                b.grid(row=i//self.columns,column=i%self.columns,sticky='ew',pady=3,padx=3)
                self.shown.append(key)
            else:b.grid_remove()
        self.canvas.yview_moveto(0)
        self.update_count()
    def update_count(self):
        count=sum(v.get() for v in self.checks.values())
        self.count_label.configure(text=f'{count} selected  ·  {len(self.shown)} shown')
        if self.mode.get()==2:
            self.startbtn.configure(text=f'Update selected ({count})',state='normal' if count and not self.running else 'disabled')
    def select_all(self,state):
        for k in self.shown:self.checks[k].set(state)
        self.update_count()
    def switch(self):
        m=self.mode.get()
        self.spinner.configure(state='disabled' if m==3 else 'normal')
        self.summary.pack_forget()
        self.summary.configure(text='Choose a scanner export named characters.json to continue.')
        self.startbtn.configure(state='normal')
        self.browsebtn.configure(text='Choose folder…' if m==0 else 'Choose JSON…')
        self.explain.configure(text=[
            'Scan the roster in order. Each run creates a new folder containing characters.json.',
            'Recheck flagged readings in this file. Confirmed empty slots are skipped.',
            'Refresh the selected builds in this file. Other characters stay unchanged.',
            'Correct flagged values using saved screenshots. No browser or OCR is needed.'][m])
        screens.steps(self)
        self.path.set(self.output if not m else (self.json_path or (str(self.session.path) if self.session else '')))
        self.option.set('')
        self.optlabel.pack_forget()
        self.opt.pack_forget()
        self.picker.pack_forget()
        if m==2:
            self.picker.pack(before=self.hint,fill='both',expand=True,pady=3)
        elif m==0:

            self.optlabel.pack(before=self.hint,anchor='w',pady=(14,3))
            self.opt.configure(width=14)
            self.opt.pack(before=self.hint,anchor='w',ipady=5,pady=4)
        self.opt.configure(state='normal' if m in (0,2) else 'disabled')
        self.hint.configure(text=['Leave blank for all visible agents, or enter a limit for a shorter test.',
            'If a reading still needs attention, it will appear in Manual Review.',
            'Filtering keeps checked agents selected. Select shown applies to the current search.',
            'Save each correction before moving to the next item.'][m])
        self.startbtn.configure(text=['Start new scan','Rescan flagged items','Update selected','Open review'][m])
        if m!=2:self.summary.pack(fill='x',pady=(15,0))
        self.update_count()
        self.setup_actions()

    def toggle_activity(self):
        self.details_open=not self.details_open
        self.setup_actions()

    def setup_actions(self):
        for widget in self.actions.winfo_children():widget.pack_forget()
        self.form_area.pack_forget()
        self.activity_area.pack_forget()
        if self.running or self.details_open:
            self.activity_area.pack(fill='both',expand=True)
            self.root.after_idle(self.render_frame)
        else:self.form_area.pack(fill='both',expand=True)
        if self.running:
            self.pausebtn.pack(side='right')
            self.cancel.pack(side='right',padx=6)
            self.reopen.pack(side='left')
        else:
            self.detailsbtn.configure(text='Back to setup' if self.details_open else 'Activity')
            self.detailsbtn.pack(side='left')
            if not self.details_open:self.startbtn.pack(side='right')
            if self.details_open:self.reopen.pack(side='right')
        self.timingbtn.pack(side='left',padx=6)
        if self.session:self.showfolder.pack(side='left')
        self.showfolder.configure(state='normal' if self.session and not self.running else 'disabled')

    def browse(self):
        v=filedialog.askdirectory() if self.mode.get()==0 else filedialog.askopenfilename(filetypes=[('JSON','*.json')])
        if v:self.path.set(v)
    def show_timing(self):
        if self.breakdown and self.breakdown.win.winfo_exists():
            self.breakdown.win.lift()
        else:self.breakdown=Breakdown(self)
    def folder(self):
        if self.session:open_path(self.session.path.parent)
        else:messagebox.showinfo('Output','Start a scan or open an existing file first.')
    def pause_status(self):
        count=len(self.session.queue())
        self.status.set('Paused • Review flags or resume scanning')
        self.meta.set(f'{count} items for review')
        self.reopen.configure(state='normal' if count else 'disabled')
    def toggle_pause(self):
        if not self.running or self.stop.is_set():return
        self.pausebtn.configure(state='disabled')
        self.layout.refresh()
        if self.paused:
            self.paused=False
            self.reopen.configure(state='disabled')
            self.status.set('Resuming…')
            self.gate.release.set()
        else:
            self.gate.request.set()
            self.status.set('Pausing after the current character is saved…')
    def bind_session(self,path):
        session=w.Session(path)
        self.worktree.update(session.path,w.deepcopy(session.data),{n:tuple(d) for n,d in session.notes.items()})
        events=self.events
        from threading import Lock
        session.display_lock=Lock()
        session.pending_display=None
        def publish(raw,notes):
            # Only replace a queued display snapshot. Every checkpoint is
            # already committed independently before this callback.
            with session.display_lock:
                pending=session.pending_display is not None
                session.pending_display=(raw,notes)
                if not pending:events.put(('saved',session))
        session.on_saved=publish
        self.session=session
        return session

    def review_selected(self):
        if not self.running and self.mode.get():
            try:
                path=Path(self.path.get().strip().strip('"')).expanduser()
                self.bind_session(path)
            except Exception as exc:
                messagebox.showerror('Could not open review',str(exc))
                return
        self.review()

    def review(self):
        if self.running and not self.paused:return
        if self.session and self.session.queue():Editor(self)
        else:messagebox.showinfo('Review','No pending flags. Use Manual review to load another JSON file.')
    def line(self,msg):
        self.log.configure(state='normal')
        self.log.insert('end',time.strftime('%H:%M:%S  ')+msg+'\n')
        if int(float(self.log.index('end-1c'))) > 600:self.log.delete('1.0','101.0')
        if hasattr(self,"layout"):self.layout.refresh()
        self.log.see('end');self.log.configure(state='disabled')
    def busy(self,on):
        self.layout.refresh()
        self.running=on
        self.spinner.configure(state="disabled" if on or self.mode.get()==3 else "normal")
        self.paused=False
        self.pausebtn.configure(text="Pause",state="disabled")
        for e in self.controls+self.buttons+[self.startbtn,self.reopen,self.showfolder]:e.configure(state='disabled' if on else 'normal')
        self.cancel.configure(state='normal' if on else 'disabled')
        if not on and self.mode.get() in (1,3):self.opt.configure(state='disabled')
        self.details_open=False
        self.setup_actions()
        if not on:self.update_count()
    def begin(self):
        if self.closing or self.running:return
        m=self.mode.get()
        try:
            if m!=3:
                choice=self.threads.get().strip()
                if choice not in [str(i) for i in range(1,17)]:
                    raise ValueError('Choose between 1 and 16 OCR threads.')
                self.thread_count=int(choice)
            path=Path(self.path.get().strip().strip('"')).expanduser()
            selected=[];limit=0
            if m==0:
                if not self.path.get().strip():
                    path=portable.ROOT
                    self.path.set(str(path))
                limit=int(self.option.get().strip() or 0)
                if (self.option.get().strip() and limit<=0) or not path.is_dir():raise ValueError('Choose an output folder and a positive count or leave it blank.')
                out=Path(tempfile.mkdtemp(prefix=time.strftime('scan-%Y%m%d-%H%M%S-'),dir=path))
                path=out/'characters.json'
                w.atomic(path,dict(characters={},disc_sets={}))
            session=self.bind_session(path)
            events=self.events
            if m==0:
                self.session.file.backup=False
                self.json_path=str(path)
            if m==3:self.review();return
            if m==1 and not w.r.plan(self.session.data):
                self.review();return
            if m==2:
                if self.loaded!=path or list(self.session.data['characters'])!=list(self.checks):
                    self.load_list()
                    raise ValueError('Check the characters to update in the list.')
                selected=[n for n,v in self.checks.items() if v.get()]
                if not selected:raise ValueError('Check at least one character.')
                unknown=[n for n in selected if n not in self.session.data['characters']]
                if unknown:raise ValueError('Unknown character keys: '+', '.join(unknown))
            if any('build' in d for d in self.session.notes.values()):
                messagebox.showinfo('Pending edits','Review the pending build first.');self.review();return
        except Exception as exc:
            self.show_setup()
            messagebox.showerror('Check scan settings',str(exc));return
        self.use_background=self.hidden.get()
        self.worktree.reset_states()
        self.layout.reset()
        self.layout.show()
        self.last_frame=None
        self.live.configure(image='',text='Waiting for a capture')
        self.frame_title.configure(text='Latest capture')
        session.captures.preview=lambda title,im:events.put(('frame',title,im))
        def update_dashboard(kind,*args):
            if kind=='identified':
                name,agent,position=args
                im=dashboard.portrait(agent,position)
                events.put(('portrait',name,im))
                try:
                    target=dashboard.portrait_path(name)
                    target.parent.mkdir(parents=True,exist_ok=True)
                    im.save(target,compress_level=1)
                except OSError:pass
            else:events.put((kind,*args))
        session.dashboard=update_dashboard
        self.clock=None
        self.elapsed.set('00:00:00');self.remaining.set('—');self.speed.set('')
        self.gate=lifecycle.ScanGate()
        self.busy(True);self.stop.clear()
        self.status.set('Preparing browser and OCR…');self.meta.set('Starting')
        self.bar.configure(mode='indeterminate');self.bar.start(12)
        self.line(str(self.session.path))
        self.children=lifecycle.OCRProcesses(self.check_stop)
        self.worker=Thread(target=self.work,args=(m,selected,limit),name='scan')
        self.worker.start()
    def check_stop(self):
        if self.stop.is_set():raise w.Stop()
    def ask(self,prompt):
        answer=Queue()
        self.events.put(('ask',prompt,answer))
        while True:
            if self.stop.is_set():raise w.Stop()
            try:
                value=answer.get(timeout=.25)
                self.check_stop()
                return value
            except Empty:pass
    def work(self,m,selected,limit):
        def log(*args):self.events.put(('log',' '.join(map(str,args))))
        def notify(*a):self.events.put(('progress',self.gate.clock(),*a))
        previous=(s.run_tesseract,getattr(s,'print',print),getattr(s,'input',input))
        s.run_tesseract=self.children.run
        s.print=log;s.input=self.ask
        end='Scan complete'
        try:
            self.check_stop()
            s.TESS=s.setup_tess()
            self.check_stop()
            with lifecycle.browser(s.sync_playwright,log) as p:
                self.check_stop()
                profile=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'AgentScanner'/'BrowserProfile'
                profile.mkdir(parents=True,exist_ok=True)
                with dashboard.open_page(p,profile,getattr(self,'use_background',False),self.check_stop,log) as page:
                    page.set_viewport_size({'width':1600,'height':2100});page.wait_for_timeout(1800)
                    self.check_stop()
                    meter=perf.Meter(('New scan','Retry flagged','Update by name')[m],clock=self.gate.clock)
                    perf.active=meter
                    self.events.put(('meter',meter))
                    self.events.put(('start_clock',meter.start,m==0 and not limit))
                    try:
                        count=self.thread_count
                        with persistent_ocr.Pool(s.TESS,count,self.check_stop,log) as pool:
                            previous_workers=s.WORKERS
                            s.WORKERS=count
                            s.OCR_POOL=pool
                            meter.ocr_config=dict(threads=count,persistent_started=pool.started)
                            try:
                                w.run(page,self.session,m,selected,limit,notify,self.stop,lambda:self.gate.checkpoint(self.stop,self.events))
                            finally:
                                meter.ocr_config['persistent_remaining']=len(pool.live)
                                s.OCR_POOL=None
                                s.WORKERS=previous_workers
                    finally:
                        meter.finish()
                        meter.paused_seconds=self.gate.excluded
                        perf.active=None
                        self.events.put(('stop_clock',meter.end))
                        status='stopped' if self.stop.is_set() else ('interrupted' if sys.exc_info()[0] else 'complete')
                        try:
                            dest=meter.write(self.session.path,status)
                            log('Timing report saved to',dest)
                            d=meter.report()
                            for k,secs in sorted(d['seconds'].items(),key=lambda t:-t[1])[:3]:
                                log(f"{k}   {secs:.2f} s   ({d['percent'][k]:.1f}%)")
                        except OSError as exc:log('Timing report unavailable:',exc)
        except w.Stop:end='Stopped. Saved progress retained.'
        except (Exception,SystemExit) as exc:
            end='Scan interrupted'
            log(traceback.format_exc())
            self.events.put(('error',str(exc)))
        finally:
            s.run_tesseract,s.print,s.input=previous
            self.events.put(('done',end))
    def request_stop(self):
        self.stop.set()
        if self.children:self.children.cancel()
    def cancel_run(self):
        self.paused=False
        self.reopen.configure(state="disabled")
        self.pausebtn.configure(state="disabled")
        self.request_stop()
        self.status.set('Stopping after this operation…')
    def close(self):
        if self.closing:return
        self.closing=True
        self.save_settings()
        self.request_stop()
        self.status.set('Closing… waiting for scanner resources to finish')
        self.finish_close()
    def finish_close(self):
        if self.worker and self.worker.is_alive():
            self.root.after(100,self.finish_close)
            return
        self.root.destroy()
    def tick(self):
        if self.clock is None:return
        elapsed,remaining=self.clock.display(self.gate.clock())
        if self.elapsed.get()!=elapsed:self.elapsed.set(elapsed)
        if self.remaining.get()!=remaining:self.remaining.set(remaining)
    def poll(self):
        if self.closing:return
        try:
            deadline=time.perf_counter()+.009
            while True:
                if self.closing or time.perf_counter()>=deadline:break
                typ,*a=self.events.get_nowait()
                self.layout.refresh()
                if self.stop.is_set() and typ in ('ask','error','progress','paused','resumed'):continue
                if typ=='log':self.line(a[0])
                elif typ=='frame':
                    self.last_frame=a[1]
                    self.frame_title.configure(text='Latest capture · '+a[0].replace('_',' ').title())
                    self.render_frame()
                elif typ=='plan':
                    for name in a[0]:self.worktree.state(name,'pending')
                elif typ=='state':
                    self.worktree.state(*a)
                    if a[1]=='scanning':
                        self.layout.active=self.layout.focus=a[0]
                
                elif typ=='portrait':
                    name,im=a
                    self.layout.active=self.layout.focus=name
                    for key in list(self.worktree.states):
                        if key.startswith('card_') and key!=name:self.worktree.states.pop(key)
                    self.worktree.state(name,'scanning')
                    self.worktree.picture(name,im)

                elif typ=='saved':
                    session=a[0]
                    with session.display_lock:
                        raw,notes=session.pending_display
                        session.pending_display=None
                    if self.session is session:
                        self.worktree.update(session.path,json.loads(raw),notes)
                elif typ=='error':messagebox.showerror('Scanner',a[0])
                elif typ=='ask':
                    prompt,response=a
                    if 'winget' in prompt or 'Windows Package Manager' in prompt:
                        ans='y' if messagebox.askyesno('Install OCR',prompt) else 'n'
                    elif 'executable' in prompt:ans=filedialog.askopenfilename(title='Select tesseract.exe')
                    elif 'logged in' in prompt:
                        if not messagebox.askokcancel('Sign in','Complete login in HoYoLAB, then click OK to continue.'):self.cancel_run()
                        ans=''
                    else:
                        ans=simpledialog.askstring('Browser',prompt,initialvalue='')
                        if ans is None:self.cancel_run();ans=''
                    response.put(ans)
                elif typ=='paused':
                    self.paused=True
                    if str(self.bar.cget('mode'))=='indeterminate':self.bar.stop()
                    self.pausebtn.configure(text='Resume',state='normal')
                    self.pause_status()
                elif typ=='resumed':
                    self.pausebtn.configure(text='Pause',state='normal')
                    self.status.set('Scanning…')
                elif typ=='meter':self.meter=a[0]
                elif typ=='start_clock':
                    self.clock=ScanTime(*a)
                    if not self.stop.is_set():self.pausebtn.configure(state="normal")
                    self.status.set('Finding character cards…')
                elif typ=='stop_clock':
                    self.clock.end=a[0]
                    self.tick()
                elif typ=='progress':
                    stamp,frac,msg,n,done,total=a
                    self.clock.update(stamp,done,total)
                    self.bar.stop();self.bar.configure(mode='determinate',value=100*frac)
                    if not self.gate.request.is_set():self.status.set(msg)
                    self.line(msg);self.meta.set(f'{frac:.0%}   ·   {n} flags')
                elif typ=='done':
                    for name,state in list(self.worktree.states.items()):
                        if state in ('pending','scanning'):self.worktree.state(name,'complete')
                    self.bar.stop();self.bar.configure(mode='determinate')
                    if a[0]=='Scan complete':
                        self.bar['value']=100
                        if self.clock and self.clock.end is not None:
                            folder=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'AgentScanner'
                            summary=self.clock.summary(folder)
                            self.speed.set(summary)
                            self.line(f'{self.clock.done} characters   •   {self.elapsed.get()} elapsed   •   {summary}')
                    else:self.remaining.set('—')
                    self.busy(False);self.status.set(a[0]);self.line(a[0])
                    n=len(self.session.queue())
                    self.meta.set(f'{n} items for review')
                    if self.session.file.backup is False:self.session.file.backup=None
                    if n:self.review()
        except Empty:pass
        finally:
            if self.clock and self.clock.end is None:self.tick()
            if not self.closing:self.root.after(12 if not self.events.empty() else 80,self.poll)

def main():
    lettering.register()
    root=tk.Tk()
    app=App(root)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        app.request_stop()
        if app.worker and app.worker.is_alive():app.worker.join()

if __name__=='__main__':main()
