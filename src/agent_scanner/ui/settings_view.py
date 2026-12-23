"""Settings, shown inside the main window. Every change applies and saves straight away."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from PIL import ImageTk

from agent_scanner import VERSION
from agent_scanner.paths import SCANS
from agent_scanner.scanning.scanner import REGIONS, roster_url
from agent_scanner.ui import clear_data, controls, portraits, problem_report, theme
from agent_scanner.ui.formatting import when
from agent_scanner.ui.page import Page
from agent_scanner.ui.painter import BLACK, BROWN, CREAM, MONO, ORANGE, RED, SANS
from agent_scanner.ui.widgets import label

WIDTH=1120
THREADS=tuple(map(str,range(1,17)))
SECTIONS=('Appearance','Scanning','Account','Folders','Help and data')

class SettingsView(Page):
    title='Settings'
    key='settings'

    def build(self):
        self.syncing=True
        self.section=SECTIONS[0]
        self.design=tk.StringVar()
        self.dark=tk.BooleanVar()
        self.art=tk.BooleanVar()
        self.hidden=tk.BooleanVar()
        self.folder=tk.StringVar()
        self.output=tk.StringVar()
        self.threads=tk.StringVar()
        self.uid=tk.StringVar()
        self.region=tk.StringVar()
        self.threads.trace_add('write',self.apply_scanner)
        for var in (self.uid,self.region):var.trace_add('write',self.apply_account)
        self.lock_note=label(self.footer,'','Small.TLabel')
        self.lock_note.pack(side='left')
        label(self.footer,'Version '+VERSION,'Small.TLabel').pack(side='right')
        self.canvas=c=tk.Canvas(self.win,highlightthickness=0,bd=0)
        self.scroll=ttk.Scrollbar(self.win,command=c.yview)
        c.configure(yscrollcommand=self.scrolled)
        c.pack(fill='both',expand=True)
        self.page=None
        self.width=0
        c.bind('<Configure>',self.resize)
        c.bind('<MouseWheel>',self.wheel)
        self.sync()

    # Layout. Each style arranges the same groups of settings in its own way.

    def rebuild(self):
        """Draw the settings again in the current style and colors."""
        app=self.app
        focus=self.win.focus_get()
        kept=next((k for k,w in self.focusable.items() if w is focus),None) if self.page else None
        if self.page:self.page.destroy()
        bg,card,fg,muted,line,accent=app.palette
        ink=bg if app.dark.get() else '#ffffff'
        if app.design=='Cover Story':accent,ink=RED,'#ffffff'
        self.pop=app.design=='Random Play'
        self.night=app.design=='Night Signal'
        self.base=controls.Tone(bg,fg,muted,line,card,accent,ink)
        self.raised=controls.Tone(card,fg,muted,line,bg,accent,ink)
        self.scanner_controls=[]
        self.focusable={}
        self.short={}
        self.canvas.configure(bg=bg)
        self.canvas.delete('all')
        self.page=self.frame(self.canvas,self.base,padx=20,pady=7)
        self.item=self.canvas.create_window(self.canvas.winfo_width()//2,0,window=self.page,anchor='n',width=self.width or 740)
        self.page.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=(0,0,1,self.page.winfo_reqheight())))
        {'Cover Story':self.contents,'Random Play':self.shop,'Night Signal':self.console}[app.design]()
        self.bind_wheel(self.page)
        self.notes()
        self.lock()
        if kept in self.focusable:self.focusable[kept].focus_set()

    def contents(self):
        """Cover Story: a contents page, one section at a time."""
        self.page.columnconfigure(1,weight=1)
        side=self.frame(self.page,self.base)
        side.grid(row=0,column=0,sticky='n',padx=(0,34))
        tk.Label(side,text='CONTENTS',bg=self.base.bg,fg=self.base.fg,font=('Barlow Condensed',-52,'bold italic')).pack(anchor='w',pady=(0,8))
        self.links={}
        for i,name in enumerate(SECTIONS,1):
            self.rule(side)
            row=self.frame(side,self.base)
            row.pack(fill='x')
            number=tk.Label(row,text=str(i),width=2,anchor='w',bg=self.base.bg,font=('Barlow Condensed',-28,'bold italic'),cursor='hand2')
            number.pack(side='left')
            number.bind('<Button-1>',lambda e,n=name:self.turn_to(n))
            link=self.focusable[name]=tk.Button(row,text=name,command=lambda n=name:self.turn_to(n),anchor='w',relief='flat',bd=0,highlightthickness=2,
                highlightbackground=self.base.bg,highlightcolor=self.base.fg,bg=self.base.bg,activebackground=self.base.bg,activeforeground=self.base.fg,
                font=(SANS,-15,'bold'),pady=8,width=17,cursor='hand2')
            link.pack(side='left',fill='x',expand=True)
            self.links[name]=number,link
        self.rule(side)
        self.sheets={}
        for name,groups in zip(SECTIONS,((self.styles,self.look),(self.scanner,),(self.account,),(self.portraits,self.scans),(self.tools,))):
            sheet=self.sheets[name]=self.frame(self.page,self.base)
            tk.Label(sheet,text=name.upper(),bg=self.base.bg,fg=self.base.fg,font=('Barlow Condensed',-34,'bold italic')).pack(anchor='w',pady=(4,10))
            for group in groups:group(sheet)
        self.turn_to(self.section)

    def turn_to(self,name):
        self.section=name
        for key,sheet in self.sheets.items():
            if key==name:sheet.grid(row=0,column=1,sticky='new')
            else:sheet.grid_forget()
            color=self.warm() if key==name else self.base.fg
            for widget in self.links[key]:widget.configure(fg=color)
        self.canvas.yview_moveto(0)

    def warm(self):
        """Cover Story's accent, light enough to read as text."""
        return self.app.palette[5]

    def shop(self):
        """Random Play: a membership card, and the styles on a shelf."""
        self.page.columnconfigure(1,weight=1)
        side=self.frame(self.page,self.base)
        side.grid(row=0,column=0,sticky='n',padx=(0,24))
        card=controls.Tone(CREAM,BLACK,BROWN,'#cbb78d','#ffffff','#933c00','#ffffff')
        member=self.frame(side,card,highlightthickness=1,highlightbackground=card.line)
        member.pack(fill='x')
        tk.Label(member,text='Membership card',bg=ORANGE,fg=BLACK,font=(SANS,-16,'bold italic'),anchor='w',padx=16,pady=9).pack(fill='x')
        body=self.frame(member,card,padx=16,pady=8)
        body.pack(fill='x')
        self.account(body)
        desk=self.frame(side,self.raised,padx=16,pady=10)
        desk.pack(fill='x',pady=(10,0))
        self.heading(desk,'Front desk')
        self.tools(desk)
        main=self.frame(self.page,self.base)
        main.grid(row=0,column=1,sticky='new')
        self.styles(main)
        for title,group in (('Look',(self.look,self.portraits)),('Scanner',(self.scanner,self.scans))):
            self.heading(main,title)
            for part in group:part(main)

    def console(self):
        """Night Signal: everything as plain rows on two panels."""
        self.page.columnconfigure(0,weight=1)
        left,right=(self.frame(self.page,self.raised,padx=18,pady=12,highlightthickness=1,highlightbackground=self.base.line) for _ in range(2))
        left.grid(row=0,column=0,sticky='nsew',padx=(0,14))
        right.grid(row=0,column=1,sticky='nsew')
        for parent,title,group in ((left,'Display',(self.styles,self.look,self.portraits)),(left,'Scanner',(self.scanner,self.scans)),
                                   (right,'Account',(self.account,)),(right,'Tools',(self.tools,))):
            self.heading(parent,title)
            for part in group:part(parent)

    # Pieces

    def frame(self,parent,tone,**options):
        frame=tk.Frame(parent,bg=tone.bg,**options)
        frame.tone=tone
        return frame

    def rule(self,parent):
        tk.Frame(parent,bg=parent.tone.line,height=1).pack(fill='x')

    def heading(self,parent,text):
        font=(MONO,-15) if self.night else (SANS,-16,'bold italic')
        first=not parent.winfo_children()
        tk.Label(parent,text=text,bg=parent.tone.bg,fg=parent.tone.accent,font=font).pack(anchor='w',pady=(0 if first else 8,0))

    def text(self,parent,text='',small=False,**options):
        return tk.Label(parent,text=text,bg=parent.tone.bg,fg=parent.tone.muted if small else parent.tone.fg,justify='left',anchor='w',
                        font=(SANS,-12 if small else -14,'bold'),**options)

    def push(self,parent,key,text,command):
        t=parent.tone
        b=self.focusable[key]=tk.Button(parent,text=text,command=command,relief='flat',bd=0,padx=12,pady=4,cursor='hand2',bg=t.line,fg=t.fg,
            activebackground=t.accent,activeforeground=t.ink,disabledforeground=t.muted,highlightthickness=2,highlightbackground=t.bg,highlightcolor=t.fg,
            font=(SANS,-13,'bold italic' if self.pop else 'bold'))
        return b

    def row(self,parent,title,note='',last=False):
        """A setting's name on the left. Returns its line, for the control on the right, and its title."""
        line=self.frame(parent,parent.tone)
        line.pack(fill='x',pady=3)
        words=self.frame(line,parent.tone)
        words.grid(row=0,column=0,sticky='ew')
        line.columnconfigure(0,weight=1)
        name=self.text(words,title)
        name.pack(anchor='w')
        if note:
            small=self.text(words,note,True) if isinstance(note,str) else self.text(words,'',True,textvariable=note)
            small.pack(anchor='w',fill='x')
            words.bind('<Configure>',lambda e:small.configure(wraplength=max(80,e.width-6)))
        if not last:self.rule(parent)
        return line,name

    def toggle(self,parent,key,title,variable,command,note='',last=False):
        line,name=self.row(parent,title,note,last)
        switch=self.focusable[key]=controls.Toggle(line,variable,command,parent.tone,self.app.design)
        switch.grid(row=0,column=1,padx=(12,0))
        name.configure(cursor='hand2')
        name.bind('<Button-1>',switch.flip)
        return switch

    def styles(self,parent):
        t=parent.tone
        if self.night:
            line,_=self.row(parent,'Style')
            box=self.frame(line,t)
            box.grid(row=0,column=1)
        else:
            box=self.frame(parent,t)
            box.pack(fill='x')
        self.photos={}
        for i,name in enumerate(theme.DESIGNS):
            on=name==self.app.design
            # The frame around each style marks the one in use. Tk draws no border on this kind of button.
            edge=tk.Frame(box,bg=t.bg,bd=0)
            card=self.focusable[name]=tk.Radiobutton(edge,text=name,value=name,variable=self.design,command=self.apply,indicatoron=False,relief='flat',offrelief='flat',
                bd=0,cursor='hand2',bg=t.bg,fg=t.fg,selectcolor=t.bg,activebackground=t.bg,activeforeground=t.fg,font=(SANS,-14,'bold'))
            if self.night:
                edge.configure(bg=t.accent if on else t.line)
                card.configure(text=name.split()[0],padx=10,pady=3,fg=t.accent if on else t.fg,font=(SANS,-13,'bold'))
                card.pack(padx=1,pady=1)
                edge.pack(side='left',padx=(6,0))
                self.outline(card,edge,t)
                continue
            mark=(CREAM if self.app.dark.get() else BLACK) if self.pop else t.accent
            edge.configure(bg=mark if on else t.bg)
            card.configure(width=1,pady=0)
            if self.pop:card.configure(text='')
            else:card.configure(compound='top',pady=3,fg=self.warm() if on else t.fg)
            card.pack(fill='x',padx=3,pady=3)
            self.outline(card,edge,t)
            box.columnconfigure(i,weight=1,uniform='style')
            edge.grid(row=0,column=i,sticky='sew',padx=(0 if i==0 else 5,0 if i==2 else 5))
            def fit(event,name=name,card=card,on=on):
                width=event.width-4
                if width<30 or self.photos.get(name,(0,))[0]==width:return
                height=(80 if on else 70) if self.pop else 92
                photo=ImageTk.PhotoImage(controls.cover(name,width,height,self.pop),master=card)
                self.photos[name]=width,photo
                card.configure(image=photo)
            card.bind('<Configure>',fit)
        if self.pop:
            tk.Frame(parent,bg='#c98a3c',height=2).pack(fill='x')
            tk.Frame(parent,bg='#8a5a2b',height=6).pack(fill='x')
        elif not self.night:self.frame(parent,t,height=12).pack()

    def outline(self,widget,edge,tone):
        """Show keyboard focus on the frame around a widget that cannot show its own."""
        rest=edge.cget('bg')
        widget.bind('<FocusIn>',lambda e:edge.configure(bg=tone.fg),add='+')
        widget.bind('<FocusOut>',lambda e:edge.configure(bg=rest),add='+')

    def look(self,parent):
        self.toggle(parent,'dark','Dark mode',self.dark,self.apply)
        self.toggle(parent,'art','Dashboard artwork',self.art,self.apply)

    def scanner(self,parent):
        self.scanner_controls.append(self.toggle(parent,'hidden','Background browser',self.hidden,self.apply_scanner,
            'One still opens if you need to sign in.'))
        line,_=self.row(parent,'OCR threads',self.thread_text())
        t=parent.tone
        box=self.frame(line,t)
        box.grid(row=0,column=1,padx=(12,0))
        less=self.push(box,'less','−',lambda:self.step(-1))
        entry=self.focusable['threads']=tk.Entry(box,textvariable=self.threads,width=3,justify='center',**self.field(t))
        more=self.push(box,'more','+',lambda:self.step(1))
        for widget in (less,entry,more):widget.pack(side='left',padx=2,ipady=3 if widget is entry else 0)
        self.scanner_controls+=[less,entry,more]

    def thread_text(self):
        """Holds the thread count's note, which outlives a redraw."""
        if not hasattr(self,'thread_note'):self.thread_note=Note(self.win)
        return self.thread_note.text

    def field(self,t):
        return dict(relief='flat',bd=0,bg=t.field,fg=t.fg,insertbackground=t.fg,disabledbackground=t.bg,disabledforeground=t.muted,
                    highlightthickness=1,highlightbackground=t.line,highlightcolor=t.accent,font=(MONO,-15))

    def step(self,by):
        value=self.threads.get().strip()
        self.threads.set(str(max(1,min(16,(int(value) if value.isdecimal() else int(self.app.threads.get()))+by))))

    def portraits(self,parent):
        self.folder_row(parent,'portraits','Portrait folder',self.folder,portraits.DEFAULT,self.set_folder)

    def scans(self,parent):
        self.folder_row(parent,'output','Save new scans in',self.output,SCANS,self.set_output)

    def folder_row(self,parent,key,title,var,default,save):
        short=tk.StringVar(self.win)
        line,_=self.row(parent,title,short,last=True)
        box=self.frame(line,parent.tone)
        box.grid(row=0,column=1,padx=(12,0))
        reset=self.push(box,key+' reset','Reset',lambda:save(default))
        reset.pack(side='right',padx=(4,0))
        self.push(box,key,'Choose…',lambda:self.choose(title,var,save)).pack(side='right')
        self.short[key]=short,var,default,reset
        self.paths()

    def choose(self,title,var,save):
        new=filedialog.askdirectory(parent=self.app.root,initialdir=var.get(),title=title)
        if new:save(new)

    def paths(self):
        """Show where each folder is, keeping the end of a long path."""
        for key,(short,var,default,reset) in self.short.items():
            path=Path(var.get())
            standard=path==default
            text='Built-in portraits' if standard and key=='portraits' else str(path) if len(path.parts)<4 else '…\\'+'\\'.join(path.parts[-2:])
            short.set(text)
            reset.configure(state='disabled' if standard else 'normal')

    def account(self,parent):
        t=parent.tone
        def titled(title):self.text(parent,title,True).pack(anchor='w',pady=(4,2))
        titled('UID')
        cover=self.app.design=='Cover Story'
        edge=tk.Frame(parent,bg=t.line)
        edge.pack(anchor='w',fill='none' if cover else 'x')
        inside=tk.Frame(edge,bg=t.field)
        inside.pack(fill='x',padx=1,pady=1)
        entry=self.focusable['uid']=tk.Entry(inside,textvariable=self.uid,width=25,**self.field(t))
        entry.configure(highlightthickness=0,disabledbackground=t.field)
        entry.pack(fill='x',padx=9,ipady=5)
        self.outline(entry,edge,t)
        titled('Region')
        choice=self.focusable['region']=tk.Menubutton(parent,relief='flat',bd=0,anchor='w',padx=8,pady=6,cursor='hand2',bg=t.field,fg=t.fg,activebackground=t.line,
            activeforeground=t.fg,disabledforeground=t.muted,highlightthickness=1,highlightbackground=t.line,highlightcolor=t.accent,takefocus=1,
            font=(SANS,-14,'bold'),width=22)
        choice.pack(anchor='w',fill='none' if cover else 'x')
        menu=tk.Menu(choice,tearoff=0,font=(SANS,-14),bg=t.field,fg=t.fg,activebackground=t.accent,activeforeground=t.ink,selectcolor=t.fg)
        for name in REGIONS:menu.add_radiobutton(label=name,value=name,variable=self.region)
        choice.configure(menu=menu)
        self.region_button=choice
        if self.pop:
            strip=tk.Label(parent,bg=t.bg,bd=0)
            strip.photo=ImageTk.PhotoImage(controls.barcode(264,24,t.bg),master=strip)
            strip.configure(image=strip.photo)
            strip.pack(anchor='w',pady=(12,2))
        if not hasattr(self,'account_note'):self.account_note=Note(self.win)
        self.text(parent,'',True,textvariable=self.account_note.text,wraplength=264).pack(anchor='w',pady=(6,6))
        row=self.frame(parent,t)
        row.pack(anchor='w')
        self.sign_in=self.push(row,'sign in','Sign in',self.app.sign_in)
        self.sign_out=self.push(row,'sign out','Sign out…',lambda:clear_data.show(self.app))
        for button in (self.sign_in,self.sign_out):button.pack(side='left',padx=(0,6))
        self.scanner_controls+=[entry,choice,self.sign_out]

    def tools(self,parent):
        app=self.app
        for last,key,title,note,text,command in (
                (False,'catalog','W-Engine catalog','','Open',app.open_catalog),
                (True,'report','Report a problem','','Open',lambda:problem_report.show(app))):
            line,_=self.row(parent,title,note,last)
            self.push(line,key,text,command).grid(row=0,column=1,padx=(12,0))

    # State

    def sync(self):
        """Show the app's current settings, colors and scan lock."""
        app=self.app
        self.syncing=True
        self.design.set(app.design)
        self.dark.set(app.dark.get())
        self.art.set(app.artwork)
        self.folder.set(str(app.records.assets.folder))
        self.output.set(app.output)
        self.hidden.set(app.hidden.get())
        self.threads.set(app.threads.get())
        self.uid.set(app.prefs.get('uid') or '')
        self.region.set(app.prefs.get('region') or '')
        self.syncing=False
        self.rebuild()

    def notes(self):
        self.region_button.configure(text=(self.region.get() or 'Choose your region')+' ▾')
        self.check_threads()
        self.check_account()

    def check_threads(self):
        valid=self.threads.get().strip() in THREADS
        self.thread_note.configure(text='1 to 16' if valid else 'Not saved. Enter 1 to 16.')
        return valid

    def check_account(self):
        """Describe the account as it is saved, or say why it is not."""
        try:roster_url(self.uid.get(),self.region.get())
        except ValueError as exc:
            self.account_note.configure(text='Not saved yet. '+str(exc) if self.uid.get().strip() else 'Not set. You need these to scan.')
            return False
        checked=self.app.prefs.get('login_checked')
        try:worked='\nLogin last worked '+when(checked)+'.' if checked else ''
        except (TypeError,ValueError,OSError,OverflowError):worked=''
        self.account_note.configure(text='Saved on this PC only.'+worked)
        return True

    def lock(self):
        running=self.app.running
        for widget in self.scanner_controls:
            if isinstance(widget,controls.Toggle):widget.enable(not running)
            else:widget.configure(state='disabled' if running else 'normal')
        self.sign_in.configure(state='normal' if self.account_valid() and not running else 'disabled')
        self.lock_note.configure(text='Scanner and account options unlock after the scan.' if running else 'Changes are saved automatically.')

    def resize(self,event):
        width=min(event.width,WIDTH)
        self.canvas.coords(self.item,event.width//2,0)
        if width!=self.width:
            self.width=width
            self.canvas.itemconfigure(self.item,width=width)

    def scrolled(self,first,last):
        """Move the scrollbar, or hide it when everything fits."""
        self.scroll.set(first,last)
        if float(first)<=0 and float(last)>=1:self.scroll.pack_forget()
        elif not self.scroll.winfo_manager():self.scroll.pack(before=self.canvas,side='right',fill='y')

    def bind_wheel(self,widget):
        widget.bind('<MouseWheel>',self.wheel)
        for child in widget.winfo_children():self.bind_wheel(child)

    def wheel(self,event):
        if self.canvas.yview()!=(0.0,1.0):self.canvas.yview_scroll(-1 if event.delta>0 else 1,'units')

    def apply(self):
        app=self.app
        app.design=self.design.get()
        app.dark.set(self.dark.get())
        app.artwork=self.art.get()
        theme.apply(app)
        self.rebuild()
        app.save_settings()

    def set_output(self,folder):
        self.app.set_output(folder)
        self.output.set(self.app.output)
        self.paths()

    def set_folder(self,folder):
        app=self.app
        if Path(folder)==app.records.assets.folder:return
        app.records.assets.refresh(folder)
        app.layout.zoom.clear()
        self.folder.set(str(app.records.assets.folder))
        self.paths()
        app.save_settings()

    def apply_scanner(self,*args):
        if self.syncing or self.app.running:return
        if self.check_threads():self.app.threads.set(self.threads.get().strip())
        self.app.hidden.set(self.hidden.get())
        self.app.save_settings()

    def account_valid(self):
        try:return bool(roster_url(self.uid.get(),self.region.get()))
        except ValueError:return False

    def apply_account(self,*args):
        if self.syncing or self.app.running:return
        prefs=self.app.prefs
        uid,region=self.uid.get().strip(),self.region.get()
        if self.account_valid():
            # A login that worked says nothing about a different account.
            if (uid,region)!=(prefs.get('uid'),prefs.get('region')):prefs['login_checked']=0
            prefs.update(uid=uid,region=region)
            self.app.save_settings()
        self.lock()
        self.region_button.configure(text=(region or 'Choose your region')+' ▾')
        self.check_account()

class Note:
    """A line of text that stays the same when its labels are drawn again."""
    def __init__(self,master):
        self.text=tk.StringVar(master)
    def configure(self,text):
        self.text.set(text)
    def __getitem__(self,key):
        return self.text.get()
