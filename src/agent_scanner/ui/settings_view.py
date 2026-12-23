"""Settings, shown inside the main window. Every change applies and saves straight away."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from PIL import Image, ImageOps, ImageTk

from agent_scanner.paths import ASSETS, SCANS
from agent_scanner.scanning.scanner import REGIONS, roster_url
from agent_scanner.ui import clear_data, portraits, problem_report, screens, theme
from agent_scanner.ui.widgets import btn, label

WIDTH=1080
THUMB=112
THREADS=tuple(map(str,range(1,17)))
# Part of each picture to keep in its wide, short thumbnail.
CROP={'soldier':(.5,.22),'pop':(.5,.42),'night':(.5,.3)}

class SettingsView:
    def __init__(self,app):
        self.app=app
        app.settings_view=self
        self.from_dashboard=app.layout.visible
        app.layout.hide()
        app.split.pack_forget()
        app.banner.pack(fill='x')
        for button in (app.settings_button,app.tree_button):button.pack_forget()
        self.syncing=True
        self.headings=[]
        self.scanner_controls=[]
        self.win=ttk.Frame(app.root)
        self.win.pack(fill='both',expand=True)
        footer=ttk.Frame(self.win,padding=(18,10))
        footer.pack(side='bottom',fill='x')
        self.back=btn(footer,'Back to dashboard' if self.from_dashboard else 'Back to scan setup',self.close,True)
        self.back.pack(side='right')
        label(footer,'Changes are saved automatically.','Small.TLabel').pack(side='left')
        self.canvas=c=tk.Canvas(self.win,highlightthickness=0,bd=0)
        self.scroll=ttk.Scrollbar(self.win,command=c.yview)
        c.configure(yscrollcommand=self.scrolled)
        c.pack(fill='both',expand=True)
        self.page=ttk.Frame(c,padding=(18,14))
        self.item=c.create_window(0,0,window=self.page,anchor='n')
        c.bind('<Configure>',self.resize)
        self.page.bind('<Configure>',lambda e:c.configure(scrollregion=(0,0,1,self.page.winfo_reqheight())))
        for i in range(2):self.page.columnconfigure(i,weight=1,uniform='half')
        self.style_section(self.section(0,0,'Dashboard style',2))
        self.display_section(self.section(1,0,'Display'))
        self.scanner_section(self.section(1,1,'Scanner'))
        self.account_section(self.section(2,0,'HoYoLAB account'))
        self.tools_section(self.section(2,1,'Help and data'))
        self.bind_wheel(self.page)
        c.bind('<MouseWheel>',self.wheel)
        self.escape=app.root.bind('<Escape>',lambda e:self.close(),add='+')
        self.sync()
        screens.banner(app)
        self.win.focus_set()

    def section(self,row,column,title,span=1):
        frame=ttk.Frame(self.page)
        gap=0 if span==2 else (0,9) if column==0 else (9,0)
        frame.grid(row=row,column=column,columnspan=span,sticky='nsew',padx=gap,pady=(0,16))
        heading=label(frame,'','Band.TLabel')
        heading.pack(fill='x',pady=(0,8))
        self.headings.append((heading,title))
        return frame

    def style_section(self,frame):
        self.design=tk.StringVar()
        self.cards={}
        self.sources={}
        row=ttk.Frame(frame)
        row.pack(fill='x')
        for i,(name,(asset,*_)) in enumerate(theme.DESIGNS.items()):
            row.columnconfigure(i,weight=1,uniform='style')
            # The outer frame is the selection border.
            edge=tk.Frame(row,padx=3,pady=3)
            edge.grid(row=0,column=i,sticky='ew',padx=(0 if i==0 else 5,0 if i==2 else 5))
            card=tk.Radiobutton(edge,text=name,value=name,variable=self.design,command=self.apply,indicatoron=False,
                                compound='top',relief='flat',offrelief='flat',bd=0,highlightthickness=2,
                                padx=0,pady=7,width=1,cursor='hand2')
            card.pack(fill='x')
            self.cards[name]=(edge,card)
            try:
                with Image.open(ASSETS/(asset+'.jpg')) as im:self.sources[name]=(im.convert('RGB'),CROP[asset])
            except OSError:pass
        self.thumb_width=0

    def check(self,parent,text,command):
        var=tk.BooleanVar()
        box=ttk.Checkbutton(parent,text=text,variable=var,command=command)
        box.pack(anchor='w',pady=3)
        return var,box

    def display_section(self,frame):
        self.dark,_=self.check(frame,'Dark mode',self.apply)
        self.art,_=self.check(frame,'Dashboard artwork',self.apply)
        self.tree,_=self.check(frame,'Work tree in scan setup',self.apply_tree)
        self.folder=self.folder_row(frame,'Portrait folder',portraits.DEFAULT,self.set_folder)

    def folder_row(self,frame,title,default,save):
        var=tk.StringVar()
        def choose():
            new=filedialog.askdirectory(parent=self.app.root,initialdir=var.get(),title=title)
            if new:save(new)
        label(frame,title).pack(anchor='w',pady=(8,3))
        row=ttk.Frame(frame)
        row.pack(fill='x')
        btn(row,'Reset',lambda:save(default)).pack(side='right')
        btn(row,'Choose…',choose).pack(side='right',padx=6)
        ttk.Entry(row,textvariable=var,state='readonly',width=10).pack(side='left',fill='x',expand=True,ipady=4)
        return var

    def scanner_section(self,frame):
        self.hidden,box=self.check(frame,'Background browser',self.apply_scanner)
        label(frame,'Scan without a visible window. It still opens one if you need to sign in.','Small.TLabel',wraplength=330).pack(anchor='w',padx=(24,0))
        row=ttk.Frame(frame)
        row.pack(fill='x',pady=(10,3))
        self.threads=tk.StringVar()
        self.threads.trace_add('write',self.apply_scanner)
        label(row,'OCR threads').pack(side='left')
        spin=ttk.Spinbox(row,from_=1,to=16,width=5,textvariable=self.threads)
        spin.pack(side='left',padx=10,ipady=3)
        self.thread_note=label(row,'','Small.TLabel')
        self.thread_note.pack(side='left')
        self.output=self.folder_row(frame,'Save new scans in',SCANS,self.set_output)
        self.lock_note=label(frame,'','Small.TLabel',wraplength=360)
        self.lock_note.pack(anchor='w',pady=(6,0))
        self.scanner_controls+=[(box,'normal'),(spin,'normal')]

    def account_section(self,frame):
        app=self.app
        self.uid=tk.StringVar()
        self.region=tk.StringVar()
        form=ttk.Frame(frame)
        form.pack(fill='x')
        form.columnconfigure(1,weight=1)
        entry=ttk.Entry(form,textvariable=self.uid,width=10)
        choice=ttk.Combobox(form,textvariable=self.region,values=list(REGIONS),state='readonly',width=10)
        for i,(title,widget) in enumerate((('UID',entry),('Region',choice))):
            label(form,title).grid(row=i,column=0,sticky='w',padx=(0,14),pady=4)
            widget.grid(row=i,column=1,sticky='ew',ipady=4,pady=4)
        self.sign_in=btn(frame,'Sign in',app.sign_in)
        self.sign_in.pack(anchor='w',pady=(6,0))
        self.account_note=label(frame,'','Small.TLabel',wraplength=360)
        self.account_note.pack(anchor='w',pady=(4,0))
        for var in (self.uid,self.region):var.trace_add('write',self.apply_account)
        self.scanner_controls+=[(entry,'normal'),(choice,'readonly')]

    def tools_section(self,frame):
        app=self.app
        grid=ttk.Frame(frame)
        grid.pack(fill='x')
        for i in range(2):grid.columnconfigure(i,weight=1,uniform='tool')
        sign_out=btn(grid,'Sign out…',lambda:clear_data.show(app))
        for i,button in enumerate((btn(grid,'W-Engine Catalog',app.open_catalog),
                                   btn(grid,'Report a problem…',lambda:problem_report.show(app)),sign_out)):
            button.grid(row=i//2,column=i%2,sticky='ew',padx=(0,6) if i%2==0 else 0,pady=(0,6))
        label(frame,'Sign out also lets you clear your UID, settings and cached files.','Small.TLabel',wraplength=360).pack(anchor='w')
        self.scanner_controls.append((sign_out,'normal'))

    def sync(self):
        """Show the app's current settings, colors and scan lock."""
        app=self.app
        self.syncing=True
        self.design.set(app.design)
        self.dark.set(app.dark.get())
        self.art.set(app.artwork)
        self.tree.set(app.tree_visible)
        self.folder.set(str(app.worktree.assets.folder))
        self.output.set(app.output)
        self.hidden.set(app.hidden.get())
        self.threads.set(app.threads.get())
        self.uid.set(app.prefs.get('uid') or '')
        self.region.set(app.prefs.get('region') or '')
        self.syncing=False
        self.thread_note.configure(text='')
        self.account_note.configure(text='Saved on this PC only.' if self.uid.get() else 'Not set. You need these to scan.')
        self.lock()
        self.paint()

    def lock(self):
        running=self.app.running
        for widget,state in self.scanner_controls:widget.configure(state='disabled' if running else state)
        self.sign_in.configure(state='normal' if self.account_valid() and not running else 'disabled')
        self.lock_note.configure(text='Scanner and account options unlock after the scan.' if running else '')

    def paint(self):
        app=self.app
        bg,card,fg,muted,line,accent=app.palette
        self.canvas.configure(bg=bg)
        for i,(heading,title) in enumerate(self.headings,1):heading.configure(text=screens.heading(app,i,title))
        for name,(edge,button) in self.cards.items():
            on=name==app.design
            edge.configure(bg=accent if on else line)
            button.configure(bg=card,fg=accent if on else fg,selectcolor=card,activebackground=card,activeforeground=accent,
                             highlightbackground=card,highlightcolor=fg,font=('Montserrat',-14,'bold'))

    def resize(self,event):
        width=min(event.width,WIDTH)
        self.canvas.itemconfigure(self.item,width=width)
        self.canvas.coords(self.item,event.width//2,0)
        # Page padding, gaps between cards, then each card's own borders.
        size=(width-36-20)//3-10
        if size==self.thumb_width or size<20:return
        self.thumb_width=size
        for name,(im,center) in self.sources.items():
            button=self.cards[name][1]
            button.photo=ImageTk.PhotoImage(ImageOps.fit(im,(size,THUMB),Image.Resampling.LANCZOS,centering=center),master=button)
            button.configure(image=button.photo)

    def scrolled(self,first,last):
        """Move the scrollbar, or hide it when everything fits."""
        self.scroll.set(first,last)
        if float(first)<=0 and float(last)>=1:self.scroll.pack_forget()
        elif not self.scroll.winfo_manager():self.scroll.pack(before=self.canvas,side='right',fill='y')

    def bind_wheel(self,widget):
        # Number and list fields keep the wheel for changing their own value.
        if not isinstance(widget,(ttk.Spinbox,ttk.Combobox)):widget.bind('<MouseWheel>',self.wheel)
        for child in widget.winfo_children():self.bind_wheel(child)

    def wheel(self,event):
        if self.canvas.yview()!=(0.0,1.0):self.canvas.yview_scroll(-1 if event.delta>0 else 1,'units')

    def apply(self):
        app=self.app
        app.design=self.design.get()
        app.dark.set(self.dark.get())
        app.artwork=self.art.get()
        theme.apply(app)
        self.paint()
        app.save_settings()

    def apply_tree(self):
        if self.tree.get()!=self.app.tree_visible:self.app.toggle_tree()
        self.app.root.update_idletasks()
        self.app.save_settings()

    def set_output(self,folder):
        self.app.set_output(folder)
        self.output.set(self.app.output)

    def set_folder(self,folder):
        app=self.app
        if Path(folder)==app.worktree.assets.folder:return
        app.worktree.assets.refresh(folder)
        app.layout.zoom.clear()
        for b in app.buttons:screens.icon(app,b.character_key,b)
        self.folder.set(str(app.worktree.assets.folder))
        app.save_settings()

    def apply_scanner(self,*args):
        if self.syncing or self.app.running:return
        value=self.threads.get().strip()
        valid=value in THREADS
        self.thread_note.configure(text='' if valid else 'Not saved. Enter 1 to 16.')
        if valid:self.app.threads.set(value)
        self.app.hidden.set(self.hidden.get())
        self.app.save_settings()

    def account_valid(self):
        try:return bool(roster_url(self.uid.get(),self.region.get()))
        except ValueError:return False

    def apply_account(self,*args):
        if self.syncing or self.app.running:return
        self.lock()
        uid,region=self.uid.get().strip(),self.region.get()
        try:roster_url(uid,region)
        except ValueError as exc:
            self.account_note.configure(text='Not saved yet. '+str(exc))
            return
        self.app.prefs.update(uid=uid,region=region)
        self.app.save_settings()
        self.account_note.configure(text='Saved on this PC only.')

    def close(self,restore=True):
        """Leave settings. With restore, go back to the view it was opened from."""
        app=self.app
        app.root.unbind('<Escape>',self.escape)
        app.settings_view=None
        self.win.destroy()
        app.settings_button.pack(before=app.home_button,side='right',padx=12,pady=6)
        app.tree_button.pack(after=app.home_button,side='right')
        screens.banner(app)
        if not restore:return
        if self.from_dashboard:app.layout.show()
        else:
            app.split.pack(fill='both',expand=True)
            app.root.after_idle(app.render_frame)
