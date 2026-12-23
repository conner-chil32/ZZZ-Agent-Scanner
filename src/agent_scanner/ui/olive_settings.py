"""Olive Drab's settings: grouped form fields, like the dialogs of an old game client."""
import tkinter as tk

from PIL import Image, ImageTk

from agent_scanner.paths import SCANS
from agent_scanner.ui import clear_data, controls, portraits, problem_report, theme
from agent_scanner.ui.painter import PLAIN

# Width of the names on the left of each form.
NAMES=100

class OliveSettings:
    """Layout for SettingsView. Uses its variables and commands."""

    def dialog(self):
        page=self.page
        page.configure(padx=28,pady=12)
        page.columnconfigure(0,weight=1)
        self.outlines()
        left,right=(self.frame(page,self.base) for _ in range(2))
        left.grid(row=0,column=0,sticky='new',padx=(0,18))
        right.grid(row=0,column=1,sticky='new')
        self.form(left,'Display',self.style_list,self.checks,self.portrait_field)
        self.form(left,'Scanner',self.scan_fields)
        self.form(right,'Account',self.account_fields)
        self.form(right,'Tools',self.tool_menu)

    def outlines(self):
        """The sides of the page under the open tab. The header draws its top."""
        light,dark=theme.EDGES[bool(self.app.dark.get())]
        self.win.update_idletasks()
        foot=self.footer.winfo_reqheight()
        for color,place in ((light,dict(x=12,y=0,width=1,relheight=1,height=-foot)),(dark,dict(relx=1,x=-13,y=0,width=1,relheight=1,height=-foot)),
                            (dark,dict(x=12,rely=1,y=-foot,relwidth=1,width=-24,height=1))):
            edge=tk.Frame(self.win,bg=color)
            edge.place(**place)
            self.edges.append(edge)

    def form(self,parent,title,*parts):
        t=self.base
        box=tk.LabelFrame(parent,text=title,bg=t.bg,fg=t.accent,font=(PLAIN,-13,'bold'),relief='groove',bd=2,padx=14,pady=6)
        box.tone=t
        box.pack(fill='x',pady=(0,10))
        box.columnconfigure(1,weight=1)
        for part in parts:part(box)

    # Form rows

    def name(self,form,text):
        """A field's name on the next row. Returns that row's number."""
        row=form.grid_size()[1]
        form.columnconfigure(0,minsize=NAMES if form.master.grid_info()['column']==0 else 56)
        tk.Label(form,text=text,bg=form.tone.bg,fg=form.tone.muted,font=(PLAIN,-13)).grid(row=row,column=0,sticky='e',padx=(0,10),pady=4)
        return row

    def well(self,parent):
        well=tk.Frame(parent,bg=parent.tone.field,padx=1,pady=1)
        self.edge(well,parent.tone,False)
        return well

    def check(self,form,key,title,variable,command,note=''):
        """A checkbox, with its words in yellow while it is on."""
        t=form.tone
        line=self.frame(form,t)
        line.grid(row=form.grid_size()[1],column=1,columnspan=2,sticky='w',pady=2)
        box=self.focusable[key]=controls.Toggle(line,variable,command,t,self.app.design)
        box.pack(side='left')
        words=tk.Label(line,text=title,bg=t.bg,font=(PLAIN,-13),cursor='hand2',padx=5)
        words.pack(side='left')
        words.bind('<Button-1>',box.flip)
        if note:tk.Label(form,text=note,bg=t.bg,fg=t.muted,font=(PLAIN,-12)).grid(row=form.grid_size()[1],column=1,columnspan=2,sticky='w',padx=(20,0),pady=(0,2))
        box.words=words
        box.draw()
        return box

    def style_list(self,form):
        t=form.tone
        row=self.name(form,'Style')
        box=self.well(form)
        box.grid(row=row,column=1,columnspan=2,sticky='ew',pady=4)
        self.photos={}
        picked=theme.EDGES[True][1] if self.app.dark.get() else t.line
        for name in theme.DESIGNS:
            on=name==self.app.design
            back=picked if on else t.field
            photo=self.photos[name]=ImageTk.PhotoImage(controls.cover(name,92,46,False).resize((40,20),Image.Resampling.LANCZOS),master=box)
            line=self.focusable[name]=tk.Radiobutton(box,text='  '+name,image=photo,compound='left',value=name,variable=self.design,command=self.apply,indicatoron=False,
                anchor='w',padx=6,pady=1,relief='flat',offrelief='flat',bd=0,cursor='hand2',bg=back,fg=t.accent if on else t.fg,selectcolor=picked,
                activebackground=t.line,activeforeground=t.fg,highlightthickness=1,highlightbackground=back,highlightcolor=t.accent,font=(PLAIN,-13))
            line.pack(fill='x')

    def checks(self,form):
        self.check(form,'dark','Dark mode',self.dark,self.apply)
        self.check(form,'art','Dashboard artwork',self.art,self.apply)

    def portrait_field(self,form):
        self.path_field(form,'portraits','Portraits',self.folder,portraits.DEFAULT,self.set_folder,'Portrait folder')

    def path_field(self,form,key,title,var,default,save,prompt):
        t=form.tone
        row=self.name(form,title)
        short=tk.StringVar(self.win)
        box=self.well(form)
        box.grid(row=row,column=1,sticky='ew',pady=4)
        # A label asks for the room its words need, which would push the buttons off a narrow page.
        tk.Label(box,textvariable=short,width=1,anchor='w',bg=t.field,fg=t.fg,font=(PLAIN,-13),padx=6,pady=3).pack(fill='x')
        buttons=self.frame(form,t)
        buttons.grid(row=row,column=2,padx=(8,0))
        self.push(buttons,key,'Choose…',lambda:self.choose(prompt,var,save)).pack(side='left')
        reset=self.push(buttons,key+' reset','Reset',lambda:save(default))
        reset.pack(side='left',padx=(6,0))
        self.short[key]=short,var,default,reset
        self.paths()

    def scan_fields(self,form):
        t=form.tone
        self.scanner_controls.append(self.check(form,'hidden','Background browser',self.hidden,self.apply_scanner,'One still opens if you need to sign in.'))
        row=self.name(form,'OCR threads')
        box=self.frame(form,t)
        box.grid(row=row,column=1,columnspan=2,sticky='w',pady=4)
        self.scanner_controls+=self.thread_field(box)
        note=self.thread_text()
        tk.Label(box,textvariable=note,bg=t.bg,fg=t.muted,font=(PLAIN,-12)).pack(side='left',padx=(8,0))
        self.path_field(form,'output','Save scans in',self.output,SCANS,self.set_output,'Save new scans in')

    def account_fields(self,form):
        t=form.tone
        row=self.name(form,'UID')
        box=tk.Frame(form,bg=t.field,padx=7,pady=4)
        box.grid(row=row,column=1,columnspan=2,sticky='ew',pady=4)
        entry=self.focusable['uid']=tk.Entry(box,textvariable=self.uid,width=24,**self.field(t))
        entry.configure(highlightthickness=0,disabledbackground=t.field)
        entry.pack(fill='x')
        self.edge(box,t,False,entry)
        row=self.name(form,'Region')
        choice=self.region_choice(form,font=(PLAIN,-13),pady=5)
        self.edge(choice,t,False)
        choice.grid(row=row,column=1,columnspan=2,sticky='ew',pady=4)
        tk.Label(form,textvariable=self.account_text(),bg=t.bg,fg=t.muted,font=(PLAIN,-12),justify='left',anchor='w',wraplength=210).grid(
            row=form.grid_size()[1],column=1,columnspan=2,sticky='w',pady=(2,6))
        buttons=self.frame(form,t)
        buttons.grid(row=form.grid_size()[1],column=1,columnspan=2,sticky='ew',pady=(0,4))
        self.sign_in=self.push(buttons,'sign in','Sign in',self.app.sign_in)
        self.sign_out=self.push(buttons,'sign out','Sign out…',lambda:clear_data.show(self.app))
        for i,button in enumerate((self.sign_in,self.sign_out)):
            buttons.columnconfigure(i,weight=1,uniform='account')
            button.grid(row=0,column=i,sticky='ew',padx=(0,4) if not i else (4,0))
        self.scanner_controls+=[entry,choice,self.sign_out]

    def tool_menu(self,form):
        """Buttons with what they do beside them, like the client's main menu."""
        t=form.tone
        for i,(key,title,note,command) in enumerate((('catalog','W-Engines','Update or edit the W-Engine catalog',self.app.open_catalog),
                ('report','Report','Gather details about a problem',lambda:problem_report.show(self.app)))):
            self.push(form,key,title,command).grid(row=i,column=0,sticky='ew',pady=4)
            tk.Label(form,text=note,bg=t.bg,fg=t.muted,font=(PLAIN,-12),justify='left',anchor='w',wraplength=190).grid(row=i,column=1,sticky='w',padx=(12,0))
