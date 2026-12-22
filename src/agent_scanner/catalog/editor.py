"""Local editor for one catalog record at a time."""
import shutil
import tkinter as tk
from copy import deepcopy
from datetime import datetime
from tkinter import ttk, messagebox, simpledialog

from agent_scanner.catalog import builder as c, scaling
from agent_scanner.catalog.prydwen import expand

LEVELS='12345'
FIELDS=('Rank','Specialty','Base Stat','Advanced Stat','Icon path')

def build(old,fields,raw,rows,protect):
    record=deepcopy(old)
    rank,spec,base,advanced,icon=fields
    if rank not in ('S','A','B') or not spec:
        raise ValueError('Choose a rank and specialty.')
    record.update(rank=rank,specialty=spec)
    if bool(base)!=bool(advanced):
        raise ValueError('Fill in both level 60 stats or leave both blank.')
    for key,value in zip(FIELDS[2:4],(base,advanced)):
        if value:
            record.setdefault('stats_lv60',{})[key]=value
            record.setdefault('stats',{})['Level 60 '+key]=value
        else:
            record.get('stats_lv60',{}).pop(key,None)
            record.get('stats',{}).pop('Level 60 '+key,None)
    if icon and icon!=old.get('icon') and not c.valid(icon,'icon'):
        raise ValueError('Choose a readable icon inside the catalog folder.')
    if icon:record['icon']=icon
    else:record.pop('icon',None)
    if raw:record['effect_raw']=raw
    else:record.pop('effect_raw',None)
    levels={}
    for level,(effect,values) in zip(LEVELS,rows):
        if not effect and not values:continue
        if not effect:raise ValueError('Missing effect for level '+level)
        info=deepcopy(old.get('overclock',{}).get(level,{}))
        info.update(effect=effect,values=[v.strip() for v in values.split(',') if v.strip()])
        levels[level]=info
    if levels and len(levels)!=5:raise ValueError('Complete all five levels or leave all five blank.')
    if levels:record['overclock']=levels
    else:record.pop('overclock',None)
    if protect:record['manual_lock']=True
    else:record.pop('manual_lock',None)
    return record

def commit(db,flags,name,record,resolve):
    path=c.ROOT/'directory_review.json'
    if c.load(c.DB)!=db or c.load(path)!=flags:
        raise ValueError('Files changed outside this window. Reopen the editor before saving.')
    if resolve and not (record.get('stats_lv60') and len(record.get('overclock',{}))==5 and c.valid(record.get('icon'),'icon')):
        raise ValueError('Resolving requires both stats, five effects and a valid icon. Uncheck Resolve to save partial corrections.')
    folder=c.ROOT/'backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    folder.mkdir(parents=True)
    for f in (c.DB,path):
        if f.exists():shutil.copy2(f,folder/f.name)
    c.save(c.DB,{**db,name:record})
    db[name]=record
    if resolve:
        updated={k:v for k,v in flags.items() if k!=name}
        c.save(path,updated)
        flags.pop(name,None)

class Editor:
    def __init__(self,app,only=False):
        self.app=app
        self.db=c.load(c.DB)
        self.flags=c.load(c.ROOT/'directory_review.json')
        if not self.db:
            messagebox.showinfo('Edit catalog','Run a scan or place w_engine_lookup.json beside Start Catalog.bat.')
            return
        self.name=None
        w=self.w=tk.Toplevel(app.r)
        w.title('W-Engine  /  Edit catalog')
        w.geometry('980x650')
        w.minsize(780,520)
        w.transient(app.r)
        w.configure(bg='#10191c')
        w.protocol('WM_DELETE_WINDOW',self.close)
        left=tk.Frame(w,bg='#10191c')
        left.pack(side='left',fill='y',padx=12,pady=12)
        self.q=tk.StringVar()
        self.only=tk.BooleanVar(value=only)
        tk.Label(left,text='SEARCH W-ENGINES',fg='#78ffdf',bg='#10191c').pack(anchor='w')
        ttk.Entry(left,textvariable=self.q).pack(fill='x',pady=6)
        ttk.Checkbutton(left,text='Flagged only',variable=self.only,command=self.filter).pack(fill='x')
        self.list=tk.Listbox(left,width=30,bg='#15272c',fg='white',selectbackground='#27665e',exportselection=False,bd=0)
        self.list.pack(fill='both',expand=True,pady=8)
        self.list.bind('<<ListboxSelect>>',self.pick)
        self.q.trace_add('write',self.filter)
        right=tk.Frame(w,bg='#10191c')
        right.pack(fill='both',expand=True,padx=10,pady=12)
        self.title=tk.Label(right,bg='#10191c',fg='#78ffdf',font=('Segoe UI',15,'bold'))
        self.title.pack(anchor='w')
        self.msg=tk.Label(right,bg='#10191c',fg='#ffc677',wraplength=505,justify='left')
        self.msg.pack(anchor='w',pady=5)
        foot=tk.Frame(right,bg='#10191c')
        foot.pack(side='bottom',fill='x',pady=8)
        self.lock=tk.BooleanVar()
        self.resolve=tk.BooleanVar()
        ttk.Checkbutton(foot,text='Protect from scans',variable=self.lock).pack(side='left')
        self.mark=ttk.Checkbutton(foot,text='Resolve flag',variable=self.resolve)
        self.mark.pack(side='left',padx=6)
        tk.Button(foot,text='Save changes',bg='#78ffdf',command=self.save,padx=12).pack(side='right')
        ttk.Button(foot,text='Revert',command=self.revert).pack(side='right',padx=6)
        self.tabs=ttk.Notebook(right)
        self.tabs.pack(fill='both',expand=True)
        form=ttk.Frame(self.tabs,padding=10)
        self.tabs.add(form,text=' Details ')
        form.columnconfigure(1,weight=1)
        self.fields=[]
        for i,key in enumerate(FIELDS):
            v=tk.StringVar()
            self.fields.append(v)
            ttk.Label(form,text=('Lv. 60 ' if i in (2,3) else '')+key).grid(row=i,column=0,sticky='w',padx=4)
            control=ttk.Combobox(form,textvariable=v,values=['S','A','B'] if not i else 'Anomaly Attack Defense Stun Support Rupture Armorer'.split()) if i<2 else ttk.Entry(form,textvariable=v)
            control.grid(row=i,column=1,sticky='ew',pady=3)
        ttk.Label(form,text='Effect description   /   Reuse {1}, {2} and other markers anywhere').grid(row=5,columnspan=2,sticky='w',pady=5)
        self.raw=self.text(form)
        self.raw.grid(row=6,columnspan=2,sticky='nsew')
        form.rowconfigure(6,weight=1)
        self.raw.configure(exportselection=False)
        bar=ttk.Frame(form)
        bar.grid(row=7,columnspan=2,sticky='ew',pady=4)
        self.choice=tk.StringVar()
        self.combo=ttk.Combobox(bar,textvariable=self.choice,state='readonly',width=5)
        self.combo.pack(side='left')
        self.combo.bind('<<ComboboxSelected>>',self.show_range)
        for label,fn in [('+ Range',self.range_dialog),('Insert',self.insert_range),('Edit range',lambda:self.range_dialog(True)),('Generate 5 levels',self.generate)]:
            ttk.Button(bar,text=label,command=fn,width=len(label)+2).pack(side='left',padx=2)
        self.summary=ttk.Label(form)
        self.summary.grid(row=8,columnspan=2,sticky='w')
        self.rows=[]
        for level in LEVELS:
            tab=ttk.Frame(self.tabs,padding=10)
            self.tabs.add(tab,text=' ★ '+level+' ')
            ttk.Label(tab,text='Overclock '+level+'  /  Effect').pack(anchor='w')
            box=self.text(tab)
            box.pack(fill='both',expand=True,pady=8)
            ttk.Label(tab,text='Scaling values in order, separated by commas').pack(anchor='w')
            v=tk.StringVar()
            ttk.Entry(tab,textvariable=v).pack(fill='x')
            self.rows.append((box,v))
        self.filter()
        self.load((self.keys or list(self.db))[0])
        w.bind('<Control-s>',lambda e:self.save())
        w.grab_set()

    def text(self,parent):
        return tk.Text(parent,width=10,height=3,wrap='word',undo=True,bg='#15272c',fg='white',insertbackground='white',padx=8,pady=8)
    def filter(self,*args):
        self.keys=sorted(n for n in self.db if c.key(self.q.get()) in c.key(n) and (not self.only.get() or n in self.flags))
        self.list.delete(0,'end')
        for n in self.keys:self.list.insert('end',('!  ' if n in self.flags else '   ')+n)
        if self.name in self.keys:
            i=self.keys.index(self.name)
            self.list.selection_set(i)
            self.list.see(i)
    def state(self):
        return ([v.get().strip() for v in self.fields],self.raw.get('1.0','end-1c').strip(),
                [(b.get('1.0','end-1c').strip(),v.get().strip()) for b,v in self.rows],self.lock.get(),self.resolve.get(),dict(self.ranges))
    def put(self,box,text):
        box.delete('1.0','end')
        box.insert('1.0',text)
        box.edit_reset()
    def fill(self,levels):
        for k,(b,v) in zip(LEVELS,self.rows):
            item=levels.get(k,{})
            self.put(b,item.get('effect',''))
            v.set(', '.join(map(str,item.get('values',[]))))
    def load(self,name):
        self.name=name
        d=self.db[name]
        self.title.config(text=name)
        self.msg.config(text=' • '.join(self.flags.get(name,[])) or 'No review flags')
        stats=d.get('stats_lv60',{})
        for v,s in zip(self.fields,[d.get('rank'),d.get('specialty'),stats.get('Base Stat'),stats.get('Advanced Stat'),d.get('icon')]):v.set(s or '')
        source,self.ranges=scaling.restore(d)
        self.put(self.raw,source)
        self.refresh_ranges()
        self.generated=None
        self.fill(d.get('overclock',{}))
        self.lock.set(d.get('manual_lock',True))
        self.resolve.set(False)
        self.mark.config(state='normal' if name in self.flags else 'disabled')
        self.tabs.select(0)
        self.initial=self.state()
        self.filter()
    def discard(self):
        return self.state()==self.initial or messagebox.askyesno('Unsaved edits','Discard changes to '+self.name+'?',parent=self.w)
    def pick(self,event):
        sel=self.list.curselection()
        if not sel:return
        name=self.keys[sel[0]]
        if name!=self.name:
            if self.discard():self.load(name)
            else:self.filter()
    def revert(self):
        if self.discard():self.load(self.name)
    def close(self):
        if self.discard():self.w.destroy()
    def refresh_ranges(self,key=None):
        keys=['{'+k+'}' for k in self.ranges]
        self.combo.configure(values=keys)
        self.choice.set('{'+key+'}' if key else (keys[0] if keys else ''))
        self.show_range()
    def show_range(self,*_):
        self.summary.config(text=self.ranges.get(self.choice.get().strip('{}'),'Select a number or place the cursor, then click + Range.'))
    def insert_range(self):
        if not self.choice.get():return self.range_dialog()
        if self.raw.tag_ranges('sel'):
            self.raw.mark_set('insert','sel.first')
            self.raw.delete('sel.first','sel.last')
        self.raw.insert('insert',self.choice.get())
        self.raw.see('insert')
        self.raw.focus_set()
    def range_dialog(self,edit=False):
        key=self.choice.get().strip('{}') if edit else ''
        if edit and not key:return
        if not key:
            key=str(max(map(int,self.ranges),default=0)+1)
        selected=self.raw.get('sel.first','sel.last').strip() if self.raw.tag_ranges('sel') else ''
        while True:
            answer=simpledialog.askstring('Scaling range {'+key+'}',
                'Enter stars 1 through 5 in order. Use ? for unknown values.\nExample   10 / 12.5 / 15 / 17.5 / 20%\n\n'+
                ('Updates every use of this marker.' if edit else 'Inserts the marker at the cursor or replaces selected text.'),
                initialvalue=self.ranges.get(key,selected),parent=self.w)
            if answer is None:return
            try:value=scaling.normalize(answer)
            except ValueError as err:
                messagebox.showerror('Check range',str(err),parent=self.w)
                continue
            self.ranges[key]=value
            self.refresh_ranges(key)
            if not edit:self.insert_range()
            return
    def generate(self):
        try:levels=expand(scaling.render(self.state()[1],self.ranges))
        except ValueError as err:return messagebox.showerror('Check effect',str(err),parent=self.w)
        if any(a or b for a,b in self.state()[2]) and not messagebox.askyesno('Generate','Replace all five level tabs from the raw effect?',parent=self.w):return
        self.generated=(self.state()[1],dict(self.ranges))
        self.fill(levels)
        self.tabs.select(1)
    def save(self):
        try:
            fields,text,rows,lock,resolve,ranges=self.state()
            raw=scaling.render(text,ranges)
            old=self.db[self.name]
            if scaling.MARK.search(text) and (text,ranges)!=self.generated and (self.generated is not None or (text,ranges)!=(self.initial[1],self.initial[5])):
                levels=expand(raw)
                if any(a or b for a,b in rows) and not messagebox.askyesno('Generate levels','Apply the markers and replace all five level tabs before saving?',parent=self.w):return
                self.fill(levels)
                self.generated=(text,ranges)
                rows=self.state()[2]
            elif not scaling.MARK.search(text) and raw!=self.initial[1] and rows==self.initial[2] and not messagebox.askyesno('Levels unchanged','Save the edited source effect without regenerating levels?',parent=self.w):return
            record=build(old,fields,raw,rows,lock)
            scaling.apply(record,text,ranges)
            commit(self.db,self.flags,self.name,record,resolve)
        except (OSError,ValueError) as err:return messagebox.showerror('Check catalog',str(err),parent=self.w)
        self.app.note('Saved '+self.name+' • Backup in backups/')
        self.load(self.name)
        self.msg.config(text='Saved  •  '+self.msg.cget('text'))
