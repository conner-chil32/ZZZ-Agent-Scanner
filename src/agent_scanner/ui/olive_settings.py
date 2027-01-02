"""Olive Drab's settings: grouped form fields, like the dialogs of an old game client."""
import tkinter as tk

from PIL import Image, ImageTk

from agent_scanner.paths import SCANS
from agent_scanner.ui import clear_data, controls, css, portraits, problem_report, theme
from agent_scanner.ui.pages import around
from agent_scanner.ui.painter import PLAIN

# Width of the names on the left of each form.
NAMES=100

class OliveSettings:
    """Layout for SettingsView. Uses its variables and commands."""

    def dialog(self):
        page=self.page
        page.configure(padx=28,pady=12)
        page.columnconfigure(0,weight=1)
        self.edges+=self.page_sides(self.footer.winfo_reqheight())
        left,right=(self.frame(page,self.base) for _ in range(2))
        left.grid(row=0,column=0,sticky='new',padx=(0,18))
        right.grid(row=0,column=1,sticky='new')
        self.form(left,'Display',self.style_list,self.checks,self.portrait_field)
        self.form(left,'Scanner',self.scan_fields)
        self.form(right,'Account',self.account_fields)
        self.form(right,'Tools',self.tool_menu)

    def form(self,parent,title,*parts):
        t=self.surface('.panel',self.base)
        box=tk.LabelFrame(parent,text=title,bg=t.bg,fg=t.accent,font=(PLAIN,-13,'bold'),relief='groove',bd=2,padx=14,pady=6)
        box.tone=t
        box.pack(fill='x',pady=(0,10))
        self.wear_form(box)
        box.columnconfigure(1,weight=1)
        for part in parts:part(box)

    def wear_form(self,box):
        """A form is a panel and its title in one widget."""
        self.wear(box,'h3',sides=False)
        box.title_part,box.part=box.part,self.named('.panel')
        if self.is_hidden('h3'):
            self.unseen.remove(box)
            box.configure(text='')
        box.configure(bg=box.tone.bg)
        self.usually('.panel',around(css.Edge(2,'inset',None)))
        self.trim(box,theme.look(box.part),box.tone.bg)

    # Form rows

    def name(self,form,text):
        """A field's name on the next row. Returns that row's number."""
        row=form.grid_size()[1]
        form.columnconfigure(0,minsize=NAMES if form.master.grid_info()['column']==0 else 56)
        self.wear(tk.Label(form,text=text,bg=form.tone.bg,fg=form.tone.muted,font=(PLAIN,-13)),'.name').grid(row=row,column=0,sticky='e',padx=(0,10),pady=4)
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
        box=self.focusable[key]=controls.Toggle(line,variable,command,self.switch_tone(t),self.app.design)
        box.part=self.named('.switch')
        box.pack(side='left')
        words=tk.Label(line,text=title,bg=t.bg,font=(PLAIN,-13),cursor='hand2',padx=5)
        words.pack(side='left')
        words.bind('<Button-1>',box.flip)
        if note:self.small(form,text=note).grid(row=form.grid_size()[1],column=1,columnspan=2,sticky='w',padx=(20,0),pady=(0,2))
        box.words=words
        box.draw()
        return box

    def small(self,parent,**options):
        t=parent.tone
        return self.wear(tk.Label(parent,bg=t.bg,fg=t.muted,font=(PLAIN,-12),**options),'.note',source=options.get('textvariable'))

    def style_list(self,form):
        t=form.tone
        row=self.name(form,'Style')
        box=self.well(form)
        box.grid(row=row,column=1,columnspan=2,sticky='ew',pady=4)
        self.photos={}
        picked=theme.edges(True)[1] if self.app.dark.get() else t.line
        for key,name in theme.every():
            on=key==self.app.style_key
            back=picked if on else t.field
            photo=self.photos[key]=ImageTk.PhotoImage(self.cover(key,92,46).resize((40,20),Image.Resampling.LANCZOS),master=box)
            line=self.focusable[key]=tk.Radiobutton(box,text='  '+name,image=photo,compound='left',value=key,variable=self.design,command=self.apply,indicatoron=False,
                anchor='w',padx=6,pady=1,relief='flat',offrelief='flat',bd=0,cursor='hand2',bg=back,fg=t.accent if on else t.fg,selectcolor=picked,
                activebackground=t.line,activeforeground=t.fg,highlightthickness=1,highlightbackground=back,highlightcolor=t.accent,font=(PLAIN,-13))
            line.pack(fill='x')
            self.wear(line,'.choice',('on',) if on else ())
        row=self.frame(form,t)
        row.grid(row=form.grid_size()[1],column=1,columnspan=2,sticky='w',pady=(2,6))
        self.style_buttons(row)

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
        words=tk.Label(box,textvariable=short,width=1,anchor='w',bg=t.field,fg=t.fg,font=(PLAIN,-13),padx=6,pady=3)
        words.pack(fill='x')
        self.wear(words,'.field',sides=False,source=short)
        box.configure(bg=words.cget('bg'))
        self.trim(box,theme.look(words.part),words.cget('bg'))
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
        self.small(box,textvariable=note).pack(side='left',padx=(8,0))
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
        self.wear_field(box,entry,edge=css.Edge(1,'inset',None))
        row=self.name(form,'Region')
        choice=self.region_choice(form,font=(PLAIN,-13),pady=5)
        choice.grid(row=row,column=1,columnspan=2,sticky='ew',pady=4)
        self.small(form,textvariable=self.account_text(),justify='left',anchor='w',wraplength=210).grid(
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
        for i,(key,title,note,command) in enumerate((
                ('updates','Updates','Check for a new version',self.app.updates.show),
                ('report','Report','Gather details about a problem',lambda:problem_report.show(self.app)))):
            self.push(form,key,title,command).grid(row=i,column=0,sticky='ew',pady=4)
            self.small(form,text=note,justify='left',anchor='w',wraplength=190).grid(row=i,column=1,sticky='w',padx=(12,0))
