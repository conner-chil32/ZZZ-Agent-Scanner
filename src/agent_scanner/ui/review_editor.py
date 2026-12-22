"""Manual review of flagged readings, shown inside the main window."""
import json
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageTk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.scanning import agent_workflow as w, collection
from agent_scanner.ui import screens
from agent_scanner.ui.widgets import btn, label, open_path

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
            if any(k in v for k in collection.FIELDS) or any(k in self.reason.cget('text') for k in collection.FIELDS):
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
                    collection.add_skin(result[k],title,state.strip().lower())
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
