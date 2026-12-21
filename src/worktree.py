import portraits
"""Read-only, incremental view of saved scanner records."""
import json
import dashboard
from PIL import Image,ImageTk
import tkinter as tk
from tkinter import ttk
import character_keys as ck
from review import flagged

SLOTS = ('upper_left','left','lower_left','lower_right','right','upper_right')
LABELS = {'engine':'W-Engine','stats':'Stats','skills':'Skills','equipment':'Equipment',
          'set_effects':'Set effects','base_stats':'Main stat','random_stats':'Substats',
          'advanced_stats':'Advanced stats','2_piece':'2-piece','4_piece':'4-piece'}
LABELS.update({key:f'Disc {i}' for i,key in enumerate(SLOTS,1)})


def label(key):
    if key in LABELS:
        return LABELS[key]
    if '_' not in key and not key.islower():
        return key
    return ' '.join(w.upper() if w in ('atk','hp','def','crit','pen','dmg') else w.capitalize()
                    for w in key.split('_'))


def describe(key, value):
    if key in ('potential_vision','mindscapes') and isinstance(value,int):return f'{value} / 6'
    if key=='skins' and isinstance(value,dict):
        return f"{list(value.values()).count('owned')} / {len(value)} owned" if value else 'No menu'
    if isinstance(value, dict):
        if 'value' in value and 'percent' in value:
            return str(value['value']) + ('%' if value['percent'] else '')
        if value.get('status') == 'missing':
            return 'Missing'
        if 'level' in value:
            return 'Lv. ' + str(value['level'] if value['level'] is not None else '—')
        if key == 'equipment':
            return f'{len(value)} / 7'
        if 'pieces' in value:
            return f"{value['pieces']} pieces"
        return ''
    if isinstance(value, list):
        return ', '.join(map(str,value)) if all(isinstance(v,int) for v in value) else ''
    return '—' if value is None else str(value)


def rows(path, data, notes):
    key=path[-1]
    obj=data if isinstance(data,dict) else {}
    review=flagged(obj) or (len(path)==2 and bool(notes)) or (len(path)==3 and key in ('stats','skills','level','mindscapes','potential_vision','skins') and 'details' in notes) or (len(path)==4 and key in notes)
    title=key if len(path)==4 and path[2]=='skins' else label(key)
    if len(path)==2:
        title=ck.display(key) if path[0]=='characters' else key
    elif 'name' in obj:
        title=(title+' · ' if key in SLOTS or key=='engine' else '')+str(obj['name'])
    text=describe(key,data)
    if review:
        text='Review' + (' · '+text if text else '')
    tag='review' if review else ('missing' if text=='Missing' else ('group' if len(path)==2 else ''))
    yield path,title,text,tag
    if isinstance(data,dict):
        if 'percent' in data and 'value' in data:return
        for field,child in data.items():
            if field in ('name','slot') and (key in SLOTS or key=='engine'):continue
            yield from rows(path+(field,),child,notes)
    elif isinstance(data,list) and not all(isinstance(v,int) for v in data):
        for i,child in enumerate(data):
            yield from rows(path+(str(i+1),),child,notes)


class WorkTree:
    def __init__(self,parent):
        self.queue=[]
        self.changed=None
        self.cache={}
        self.states={}
        self.photos={}
        self.assets=portraits.Store(self)
        self.nodes={}
        self.loaded=set()
        self.branches={}
        self.last_preview=None
        self.path=None
        self.visible=None
        self.frame=ttk.Frame(parent,padding=(12,12),width=380)
        frame=self.frame
        top=ttk.Frame(frame);top.pack(fill='x')
        self.heading=ttk.Label(top,text='Work tree',style='Title.TLabel')
        self.heading.pack(side='left')
        ttk.Button(top,text='Collapse all',command=self.collapse).pack(side='right')
        self.caption=ttk.Label(frame,wraplength=215,text='Start a scan or choose a JSON file',style='Small.TLabel')
        self.caption.pack(anchor='w',pady=5)
        line=ttk.Frame(frame);line.pack(fill='x',pady=(0,8))
        ttk.Label(line,text='Find').pack(side='left',padx=(0,6))
        self.search=tk.StringVar(value='')
        entry=ttk.Entry(line,textvariable=self.search,width=6)
        entry.pack(side='left',fill='x',expand=True,ipady=3)
        entry.bind('<Escape>',lambda _:self.search.set(''))
        self.only=tk.BooleanVar(value=False)
        ttk.Checkbutton(line,text='Flagged',variable=self.only,command=self.filter).pack(side='right',padx=4)
        self.search.trace_add('write',self.filter)
        area=ttk.Frame(frame);area.pack(fill='both',expand=True)
        ttk.Style().configure('Work.Treeview',rowheight=35,background='white',fieldbackground='white')
        self.tree=t=ttk.Treeview(area,columns=('value',),style='Work.Treeview',selectmode='browse',height=10)
        t.heading('#0',text='Character / field',anchor='w')
        t.heading('value',text='Value',anchor='w')
        t.column('#0',width=226,minwidth=185)
        t.column('value',width=128,minwidth=105)
        t.tag_configure('group',foreground='#00695e',font=('Segoe UI',10,'bold'))
        t.tag_configure('review',foreground='#92400e',background='#fff0d8')
        t.tag_configure('missing',foreground='#637387')
        y=ttk.Scrollbar(area,command=t.yview)
        x=ttk.Scrollbar(area,orient='horizontal',command=t.xview)
        t.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        y.pack(side='right',fill='y');x.pack(side='bottom',fill='x');t.pack(fill='both',expand=True)
        self.preview=tk.Text(frame,height=4,width=20,wrap='word',relief='flat',padx=8,pady=6,
                             font=('Segoe UI',10),foreground='#17293a',background='#e3ecf1')
        self.preview.pack(fill='x',pady=(6,0))
        t.bind('<<TreeviewSelect>>',self.inspect)
        t.bind('<<TreeviewOpen>>',self.expand)
        for key,title in [('characters','Characters'),('disc_sets','Disc sets')]:
            t.insert('','end',iid=key,text=title,open=key=='characters',tags=('group',))
        self.inspect()

    def picture(self,name,im):
        raw=self.assets.source(name,im)
        self.photos[name]=ImageTk.PhotoImage(portraits.fit(raw,(54,28)),master=self.tree)
        self.decorate(name)

    def decorate(self,name):
        root=('characters',name)
        iid=json.dumps(root)
        if iid not in self.nodes or root not in self.cache:return
        record,notes,warn=self.cache[root]
        state=self.states.get(name,'complete')
        if state not in ('scanning','pending'):
            if warn:state='failed' if state=='failed' else 'review'
            elif len(record.get('equipment',{}))<7:state='pending'
            else:state='complete'
        if name not in self.photos:
            raw=self.assets.source(name)
            self.photos[name]=ImageTk.PhotoImage(portraits.fit(raw,(54,28)),master=self.tree) if raw is not None else ''
        level=record.get('level')
        text=state.title()+(f' · {level}' if level is not None else '')
        self.tree.item(iid,values=(text,),tags=(state,),image=self.photos[name])

    def state(self,name,state):
        self.states[name]=state
        self.decorate(name)

    def reset_states(self):
        names=list(self.states)
        self.states.clear()
        for name in names:self.decorate(name)

    def inspect(self,*args):
        selection=self.tree.selection()
        content='Select a row to see its full value.'
        if selection and selection[0] in self.nodes:
            path,title,value,_=self.nodes[selection[0]]
            content=' / '.join(path[1:])+'\n'+(value or title)
        if content==self.last_preview:return
        self.last_preview=content
        self.preview.configure(state='normal')
        self.preview.delete('1.0','end')
        self.preview.insert('1.0',content)
        self.preview.configure(state='disabled')

    def expand(self,event=None):
        iid=self.tree.focus()
        if iid not in self.nodes:return
        root=self.nodes[iid][0]
        if len(root)!=2 or root in self.loaded:return
        self.tree.delete('lazy'+iid)
        self.loaded.add(root)
        self.populate(root,*self.cache[root])

    def collapse(self):
        for root in self.loaded:
            iid=json.dumps(root)
            # Drop hidden children in a single Tk call per character.
            children=self.tree.get_children(iid)
            if children:self.tree.delete(*children)
            for child in self.branches[root]-{iid}:del self.nodes[child]
            self.branches[root]={iid}
            self.tree.item(iid,open=False)
            self.tree.insert(iid,'end',iid='lazy'+iid)
        self.loaded.clear()
        self.tree.item('disc_sets',open=False)
        self.tree.item('characters',open=True)
        self.tree.yview_moveto(0)

    def filter(self,*args):
        query=self.search.get().strip().casefold().replace('_',' ')
        visible=[]
        for path,(_,_,warn) in self.cache.items():
            key=path[1]
            if self.only.get() and not warn:continue
            if query and query not in (key.replace('_',' ')+' '+ck.display(key)).casefold():continue
            visible.append(path)
        if visible!=self.visible:
            for group in ('characters','disc_sets'):
                ids=[json.dumps(p) for p in visible if p[0]==group]
                self.tree.set_children(group,*ids)
                self.tree.item(group,values=(str(len(ids)),))
            self.visible=visible
        count=sum(warn for _,_,warn in self.cache.values())
        chars=sum(p[0]=='characters' for p in visible)
        summary=f'{chars} characters   ·   {len(visible)-chars} sets   ·   {count} flagged'
        self.caption.configure(text=summary if self.path else 'Start a scan or choose a JSON file')

    def update(self,path,data,notes):
        from agent_workflow import review_queue
        self.queue=review_queue(data,notes) if data else []
        if self.changed:self.changed()
        if path!=self.path:
            for old in self.cache:self.tree.delete(json.dumps(old))
            self.loaded.clear()
            self.states.clear()
            self.cache.clear();self.nodes.clear();self.branches.clear();self.visible=None
            self.path=path
            self.search.set('');self.only.set(False)
            self.tree.item('characters',open=True)
        fresh={}
        changed=[]
        for group in ('characters','disc_sets'):
            for name,record in data.get(group,{}).items():
                root=(group,name)
                flags=notes.get(name,())
                warn=bool(flags) or flagged(record) or any(flagged(v) for v in record.get('equipment',{}).values())
                fresh[root]=(record,flags,warn)
                if fresh[root]==self.cache.get(root):continue
                if group=="characters":changed.append(name)
                self.populate(root,record,flags,warn)
        for removed in self.cache.keys()-fresh.keys():
            self.loaded.discard(removed)
            self.tree.delete(json.dumps(removed))
            for iid in self.branches.pop(removed):del self.nodes[iid]
        self.cache=fresh
        for name in changed:self.decorate(name)
        self.filter()
        self.inspect()

    def populate(self,root,record,flags,warn):
        old=self.branches.get(root,set())
        self.branches[root]=set()
        items=rows(root,record,flags)
        if root not in self.loaded:items=(next(items),)
        for row in items:
            p,title,value,tag=row
            if len(p)==2 and warn and tag!='review':
                row=(p,title,'Review · '+value,'review')
            iid=json.dumps(p)
            self.branches[root].add(iid)
            old.discard(iid)
            if self.nodes.get(iid)==row:continue
            opts=dict(text=title,values=(row[2],),tags=(row[3],))
            if iid in self.nodes:self.tree.item(iid,**opts)
            else:
                parent=root[0] if len(p)==2 else json.dumps(p[:-1])
                self.tree.insert(parent,'end',iid=iid,**opts)
                if len(p)==2:
                    self.visible=None
                    self.tree.insert(iid,'end',iid='lazy'+iid)
            self.nodes[iid]=row
        for iid in sorted(old,key=len,reverse=True):
            self.tree.delete(iid);del self.nodes[iid]
