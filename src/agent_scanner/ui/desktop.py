"""Main window: scan setup, progress and the worker thread that runs a scan."""
import json, sys, time, traceback, subprocess, tempfile
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from queue import Queue, Empty
from threading import Thread, Event, Lock
from tkinter import ttk, messagebox, filedialog, simpledialog

from PIL import ImageTk

from agent_scanner import VERSION
from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import ASSETS, BROWSER_PROFILE, ROOT, SCANS, USER_DATA, catalog_command, latest_scan
from agent_scanner.scanning import agent_workflow as w, import_json, lifecycle, performance as perf, persistent_ocr, review, scanner as s
from agent_scanner.scanning.browser_session import open_page
from agent_scanner.scanning.scan_time import ScanTime
from agent_scanner.ui import account_dialog, layouts, lettering, portraits, preferences, problem_report, screens, theme, windowbar
from agent_scanner.ui.review_editor import Editor
from agent_scanner.ui.settings_view import SettingsView
from agent_scanner.ui.timing_window import Breakdown
from agent_scanner.ui.widgets import btn, label, open_path, set_icon
from agent_scanner.ui.worktree import WorkTree

BG='#eff3f7'
INK='#17293a'
TEAL='#00695e'

class App:
    def __init__(self,root):
        self.root=root
        self.editor=None
        self.settings_view=None
        self.signing_in=False
        self.cover_index=0
        self.prefs=preferences.load()
        self.output=self.prefs.get('output') or str(SCANS)
        self.dark=tk.BooleanVar(value=self.prefs.get('dark',True))
        self.hidden=tk.BooleanVar(value=self.prefs.get('background',True))
        self.last_frame=None
        self.last_error=None
        self.meter=None
        self.breakdown=None
        set_icon(root)
        root.title(f'Agent Scanner  /  {VERSION}')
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
        if self.design not in tuple(theme.DESIGNS):self.design='Night Signal'
        self.artwork=self.prefs.get('artwork',True)
        self.images={}
        for asset, *_ in theme.DESIGNS.values():
            try:self.images[asset]=tk.PhotoImage(master=root,file=str(ASSETS/(asset+'.png')))
            except tk.TclError:pass
        self.windowbar=windowbar.WindowBar(self)
        self.banner=banner=tk.Frame(root)
        banner.pack(fill='x')
        self.brand=tk.Label(banner,text=f'AGENT SCANNER   /   {VERSION}',padx=16,pady=9)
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
        theme.apply(self)
        self.switch()
        self.layout=layouts.Layout(self)
        self.worktree.changed=self.layout.refresh
        self.layout.show()
        self.load_last_scan()
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.after(100,self.poll)
        root.after(screens.INTERVAL,lambda:screens.cycle(self))
    def show_setup(self,name=None):
        if self.settings_view:self.settings_view.close(False)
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
        current=getattr(self,'catalog_process',None)
        if current is not None and current.poll() is None:
            messagebox.showinfo('W-Engine Catalog','The catalog is already open. Switch to it from the taskbar.')
            return
        try:
            self.catalog_process=subprocess.Popen(catalog_command(),cwd=ROOT)
        except OSError as exc:
            messagebox.showerror('W-Engine Catalog',str(exc))

    def settings(self):
        if self.settings_view or self.editor:return
        SettingsView(self)

    def reset_settings(self):
        """Return every saved preference except the account to its default."""
        self.design='Night Signal'
        self.artwork=True
        self.dark.set(True)
        self.hidden.set(True)
        self.threads.set(str(s.WORKERS))
        self.output=str(SCANS)
        self.worktree.assets.refresh(portraits.DEFAULT)
        self.layout.zoom.clear()
        self.mode.set(0)
        self.switch()
        self.json_path=''
        if not self.tree_visible:self.toggle_tree()
        theme.apply(self)
        self.layout.refresh()

    def save_settings(self):
        if not hasattr(self,'prefs'):return
        try:
            USER_DATA.mkdir(parents=True,exist_ok=True)
            threads=self.threads.get()
            w.atomic(preferences.PATH,dict(width=self.root.winfo_width(),height=self.root.winfo_height(),
                tree=self.tree_visible,tree_width=self.worktree.frame.winfo_width() if self.tree_visible and self.worktree.frame.winfo_width()>1 else self.tree_width,
                design=self.design,artwork=self.artwork,mode=self.mode.get(),dark=self.dark.get(),background=self.hidden.get(),
                threads=int(threads) if threads in map(str,range(1,17)) else s.WORKERS,
                portrait_folder=str(self.worktree.assets.folder) if self.worktree.assets.folder!=portraits.DEFAULT else "",json=self.json_path,
                output=self.output if self.output!=str(SCANS) else '',
                uid=self.prefs.get('uid',''),region=self.prefs.get('region','')))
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
    def limit_valid(self):
        raw=self.option.get().strip()
        return not raw or (raw.isdecimal() and len(raw)<9 and int(raw)>0)
    def describe_limit(self,*args):
        if self.mode.get()!=0:return
        raw=self.option.get().strip()
        valid=self.limit_valid()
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
    def choose_mode(self):
        """Apply a mode picked on the dashboard."""
        self.switch()
        if self.mode.get()==2:self.load_list()
    def toggle_agent(self,name):
        self.checks[name].set(not self.checks[name].get())
        self.update_count()
    def update_agent(self,name):
        """Rescan one agent in the export that is on screen."""
        if self.running or self.closing:return
        self.mode.set(2)
        self.switch()
        self.path.set(str(self.worktree.path or ''))
        self.load_list()
        if name not in self.checks:
            messagebox.showerror('Update agent',f'{ck.display(name)} is not in a saved scan.')
            return
        for key,value in self.checks.items():value.set(key==name)
        self.update_count()
        self.begin()
    def update_count(self):
        count=sum(v.get() for v in self.checks.values())
        self.count_label.configure(text=f'{count} selected  ·  {len(self.shown)} shown')
        if self.mode.get()==2:
            self.startbtn.configure(text=f'Update selected ({count})',state='normal' if count and not self.running else 'disabled')
        if hasattr(self,'layout'):self.layout.refresh()
    def select_all(self,state,names=None):
        for k in self.shown if names is None else names:self.checks[k].set(state)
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
        self.path.set(self.export_path() if m else self.output)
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

    def export_path(self):
        """Export to work on: the last one used, or else the newest scan."""
        if self.json_path and Path(self.json_path).is_file():return self.json_path
        return str((self.session.path if self.session else latest_scan(self.output)) or '')
    def browse(self):
        start=str(SCANS if SCANS.is_dir() else ROOT)
        v=filedialog.askdirectory(initialdir=start) if self.mode.get()==0 else filedialog.askopenfilename(initialdir=start,filetypes=[('JSON','*.json')])
        if v:self.path.set(v)
    def set_output(self,folder):
        """Choose where new scans are saved."""
        self.output=str(Path(folder))
        if self.mode.get()==0:self.path.set(self.output)
        self.save_settings()
    def pick_scan(self,title,types):
        current=self.worktree.path
        start=next((str(p) for p in (current and current.parent.parent,Path(self.output),SCANS) if p and p.is_dir()),str(ROOT))
        return filedialog.askopenfilename(parent=self.root,title=title,initialdir=start,filetypes=types)
    def show_scan(self,path,verb):
        """Put a saved scan on the dashboard and remember it."""
        session=self.bind_session(path)
        self.json_path=str(session.path)
        if self.mode.get():self.path.set(self.json_path)
        count=len(session.data['characters'])
        self.status.set(f"{verb} {session.path.parent.name}: {count} agent{'' if count==1 else 's'}")
        self.meta.set(f'{len(session.queue())} items for review')
        self.save_settings()
    def open_scan(self):
        """Pick a saved scan and show it on the dashboard."""
        if self.running or self.closing:return
        path=self.pick_scan('Open a saved scan',[('Scan file','characters.json'),('JSON','*.json')])
        if not path:return
        try:self.show_scan(path,'Opened')
        except Exception as exc:
            messagebox.showerror('Open scan','This is not a scan file Agent Scanner can open. If it came from an older version, try Import JSON.\n\n'+str(exc),parent=self.root)
    def import_scan(self):
        """Copy a JSON from anywhere into a new scan folder and show it."""
        if self.running or self.closing:return
        source=self.pick_scan('Import a JSON as a new scan',[('JSON','*.json')])
        if not source:return
        try:self.show_scan(import_json.create(source,self.output),'Imported')
        except Exception as exc:
            messagebox.showerror('Import JSON','This file could not be imported.\n\n'+str(exc),parent=self.root)
    def load_last_scan(self):
        """Show the last scan at startup. The other modes load their own file."""
        path=self.export_path()
        if self.mode.get() or not path:return
        try:self.bind_session(path)
        except Exception as exc:self.line(f'Last scan could not be opened: {exc}')
    def open_scan_folder(self):
        """Show the current scan's files, or the folder new scans go in."""
        path=self.worktree.path
        folder=path.parent if path else Path(self.output)
        if folder.is_dir():open_path(folder)
        else:messagebox.showinfo('Scan folder',f'This folder does not exist yet:\n{folder}',parent=self.root)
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
        self.worktree.update(session.path,deepcopy(session.data),{n:tuple(d) for n,d in session.notes.items()})
        events=self.events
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
        # A new scan has no file to choose, so review the one on screen.
        path=self.path.get().strip().strip('"') if self.mode.get() else self.worktree.path
        if not self.running and (self.mode.get() or path):
            try:
                self.bind_session(Path(path).expanduser())
            except Exception as exc:
                messagebox.showerror('Could not open review',str(exc))
                return
        self.review()

    def review(self):
        if self.running and not self.paused:return
        if self.session and self.session.queue():
            if self.settings_view:self.settings_view.close()
            Editor(self)
        else:messagebox.showinfo('Review','No pending flags. Use Manual review to load another JSON file.')
    def line(self,msg):
        self.log.configure(state='normal')
        self.log.insert('end',time.strftime('%H:%M:%S  ')+msg+'\n')
        if int(float(self.log.index('end-1c'))) > 600:self.log.delete('1.0','101.0')
        if hasattr(self,"layout"):self.layout.refresh()
        self.log.see('end');self.log.configure(state='disabled')
    def callback_error(self,kind,value,trace):
        """Keep interface errors in the log. A packaged build has no console to show them."""
        text=''.join(traceback.format_exception(kind,value,trace))
        # A failing redraw repeats many times a second. Log it once.
        if text==self.last_error:return
        self.last_error=text
        if sys.stderr:print(text,file=sys.stderr)
        self.line(text.rstrip())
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
        if self.settings_view:self.settings_view.lock()
    def begin(self):
        if self.closing or self.running:return
        m=self.mode.get()
        if m!=3:
            s.URL=account_dialog.saved_url(self.prefs)
            # A new account signs in as its own step. The user starts the scan after that.
            if not s.URL:
                self.sign_in()
                return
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
                    path=SCANS
                    self.path.set(str(path))
                if path==SCANS:path.mkdir(exist_ok=True)
                if not path.is_dir():raise ValueError(f'The folder for new scans was not found:\n{path}\n\nChoose another one in Settings.')
                limit=int(self.option.get().strip() or 0)
                if self.option.get().strip() and limit<=0:raise ValueError('Enter a positive agent limit or leave it blank.')
                out=Path(tempfile.mkdtemp(prefix=time.strftime('scan-%Y%m%d-%H%M%S-'),dir=path))
                path=out/'characters.json'
                w.atomic(path,dict(characters={},disc_sets={}))
            session=self.bind_session(path)
            events=self.events
            if m==0:
                self.session.file.backup=False
                self.json_path=str(path)
            if m==3:self.review();return
            if m==1 and not review.plan(self.session.data):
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
                im=portraits.portrait(agent,position)
                events.put(('portrait',name,im))
                try:
                    target=portraits.portrait_path(name)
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
    def sign_in(self):
        """Open the agent list in a visible browser, wait for login if needed, then close it."""
        if self.closing or self.running:return
        if not account_dialog.saved_url(self.prefs) and not account_dialog.ask(self):return
        s.URL=account_dialog.saved_url(self.prefs)
        self.layout.show()
        self.signing_in=True
        self.stop.clear()
        self.busy(True)
        self.status.set('Opening your agent list…');self.meta.set('Signing in')
        self.bar.configure(mode='indeterminate');self.bar.start(12)
        self.worker=Thread(target=self.sign_in_work,name='sign-in')
        self.worker.start()
    def sign_in_work(self):
        def log(*args):self.events.put(('log',' '.join(map(str,args))))
        previous=(getattr(s,'print',print),getattr(s,'input',input))
        s.print=log;s.input=self.ask
        result,detail='failed',''
        try:
            self.check_stop()
            with lifecycle.browser(s.sync_playwright,log) as p:
                BROWSER_PROFILE.mkdir(parents=True,exist_ok=True)
                with open_page(p,BROWSER_PROFILE,False,self.check_stop,log):pass
            result='ready'
        except w.Stop:result='stopped'
        except (Exception,SystemExit) as exc:
            log(traceback.format_exc())
            detail=str(exc)
        finally:
            s.print,s.input=previous
            # The browser has closed by now, so the message is not hidden behind it.
            self.events.put(('signed_in',result,detail))
    def signed_in(self,result,detail):
        self.signing_in=False
        self.bar.stop();self.bar.configure(mode='determinate',value=0)
        self.busy(False)
        self.meta.set('0%')
        text={'ready':'Logged in. Ready to scan.','stopped':'Sign-in stopped.','failed':'Sign-in was not finished.'}[result]
        self.status.set(text);self.line(text)
        if result=='stopped':return
        self.root.lift()
        if result=='ready':
            messagebox.showinfo('Logged in','Logged in successfully. Ready to scan!',parent=self.root)
        else:
            reason='The browser was closed.' if 'has been closed' in detail else 'HoYoLAB could not be reached. Check your internet connection.' if 'net::' in detail else (detail.splitlines() or ['Unknown error.'])[0]
            messagebox.showerror('Sign in',reason+'\n\nTo try again, open Settings and click Sign in.',parent=self.root)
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
                BROWSER_PROFILE.mkdir(parents=True,exist_ok=True)
                with open_page(p,BROWSER_PROFILE,getattr(self,'use_background',False),self.check_stop,log) as page:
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
                elif typ=='error':
                    if messagebox.askyesno('Scanner',a[0]+'\n\nDo you want to create a problem report? You can check it before sharing it.',
                                           icon='error',default='no'):problem_report.show(self)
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
                elif typ=='signed_in':self.signed_in(*a)
                elif typ=='done':
                    for name,state in list(self.worktree.states.items()):
                        if state in ('pending','scanning'):self.worktree.state(name,'complete')
                    self.bar.stop();self.bar.configure(mode='determinate')
                    if a[0]=='Scan complete':
                        self.bar['value']=100
                        if self.clock and self.clock.end is not None:
                            summary=self.clock.summary(USER_DATA)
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
    root.report_callback_exception=app.callback_error
    if not account_dialog.saved_url(app.prefs):root.after(400,app.sign_in)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        app.request_stop()
        if app.worker and app.worker.is_alive():app.worker.join()
