"""A reference for the CSS that styles can use. Written from the same lists that the app reads stylesheets with."""
import tkinter as tk

from agent_scanner.ui import css
from agent_scanner.ui.editor_kit import BG, BLUE, CODE, FACE, FIELD, INK, PANEL, QUIET, Code, bar, book, entry, frame, text

START=(
    ('A style is a stylesheet','Each rule names a part of the app and says how it looks. Anything you leave out keeps its usual look.',
     '.start {\n  background: var(--accent);\n  border-radius: 8px;\n}'),
    ('Colors by name','Names in :root can be used everywhere with var(). Change --accent once and everything that uses it follows.',
     ':root {\n  --accent: #4c9dff;\n  --mine: #ffd166;\n}\n.count {\n  color: var(--mine);\n}'),
    ('Light mode','Start a selector with .light to change something in light mode only.',
     '.light {\n  --accent: #0b5cad;\n}\n.light .start {\n  color: white;\n}'),
    ('States','Some parts look different at times. Add the state to the part. Parts inside an agent can use the agent’s state.',
     '.agent.picked {\n  border-color: var(--accent);\n}\n.agent.review .name {\n  color: var(--warn);\n}\n.button:hover {\n  background: var(--accent);\n}'),
    ('Which rule wins','A rule for a state beats one without. After that, the later rule wins. There is no !important.',
     '.count, .headline h3 {\n  font-style: italic;\n}'),
)
LEFT_OUT=(
    ('Selectors','Only the parts listed here. There are no ids, *, >, :nth-child() or ::before.'),
    ('Layout','No flex, float, position, width or z-index. The dashboard is arranged with grid-template, and the rest with the layout settings.'),
    ('Effects','No box-shadow, filter, animation or transition. The app’s own moving pieces come with their layout.'),
    ('Rules with @','No @media, @import, @font-face or @keyframes. Fonts are added to the style as files.'),
    ('The internet','Pictures and fonts are files in the style. Web addresses never load.'),
)

def sections():
    """Everything in the reference, as [(title, note, [(name, value, note, example)])]."""
    found=[('How it works','Anything that isn’t in this reference is skipped, and Checks says so.',[(t,'',note,example) for t,note,example in START])]
    parts=[]
    cards=[]
    pages=[]
    for p in css.PARTS:
        # Saved pictures have the parts of a build, so only what they have besides is listed.
        if css.area(p.selector)=='.share' and css.twin(p.selector) and ' ' in p.selector:continue
        states=' '.join(css.selector(p.selector,(s,)) for s in p.states.split())
        (cards if css.area(p.selector) in ('.build','.share','.detail','.picker') else pages if css.area(p.selector) else parts).append((p.selector,p.name,' '.join(w for w in (p.note,'Inside '+p.parent+'.' if p.parent not in ('','.window') else '') if w),states.replace(' .agent','\n.agent') if states else ''))
    found.append(('Parts','What a selector can be. Color, font, bold, italic and upper case pass down to the parts inside.',parts))
    found.append(('Builds and saved pictures','Write .share in place of .build to change only the saved pictures. They follow the build in everything else. .detail is for Stats + Skills, W-Engines and Drive Discs, and .picker for choosing art. Their font, color, section titles and stats follow the build too. Places and sizes stay as they are, but color, font, background, border, border-radius, opacity and display all work.',cards))
    found.append(('Activity, Import, Settings, Review','The pages that open in place of the dashboard. Which page layouts they use comes from --pages. Places stay as they are, but color, font, background, border, border-radius and opacity work. Titles, notes, boxes and lines can be hidden. Everything on Settings and Review, and the log on Activity, has plain colors and square corners.',pages))
    found.append(('States','',[('.'+s if s!='hover' else ':hover',note[0].upper()+note[1:],'Works on '+', '.join(p.selector for p in css.PARTS if s in p.states.split())+'.','') for s,note in css.STATES.items()]))
    for group,note in (('Text',''),('Box','For parts that have a box. Words on their own, such as .count, have none.'),('Space',''),('Size',''),('Layout','')):
        found.append((group,note,[(p.name,p.value,p.note,p.example) for p in css.PROPERTIES if p.group==group]))
    layouts=[]
    for s in css.SETTINGS:
        if isinstance(s.choices,dict):
            value=' | '.join(s.choices)
            note=s.note+('\n' if s.note else '')+'\n'.join(f'{k}: {words}' for k,words in s.choices.items())
            example=f'{s.parts} {{\n  {s.name}: {list(s.choices)[-1]};\n}}'
        else:
            value,note=s.choices,s.note
            example=f"{s.parts} {{\n  {s.name}: {'3' if s.name=='--columns' else '40%'};\n}}"
        layouts.append((f'{s.name}  on  {s.parts}',value,note,example))
    found.append(('Layout settings','Made for this app. They choose which pieces are drawn.',layouts))
    found.append(('Color names','Set these in :root, and in .light for light mode. The app uses them for everything that has no part of its own, such as menus.',
                  [(t.name,t.title,t.note,'') for t in css.TOKENS]))
    found.append(('Values','',[(name,'','',example) for name,example in css.VALUES]))
    found.append(('Not supported','',[(name,'',note,'') for name,note in LEFT_OUT]))
    return found

def show(parent,topic=''):
    """Open the reference, or bring it to the front. topic is something to look for."""
    old=getattr(parent,'reference',None)
    if old and old.win.winfo_exists():
        old.win.deiconify()
        old.win.lift()
    else:old=parent.reference=Reference(parent)
    if topic:old.look_for(topic)
    return old

class Reference:
    def __init__(self,parent):
        self.win=win=tk.Toplevel(parent,bg=BG)
        win.title('CSS reference')
        win.geometry('900x720')
        win.minsize(640,420)
        self.sections=sections()
        side=frame(win,PANEL,width=190)
        side.pack(side='left',fill='y')
        side.pack_propagate(False)
        head=frame(side)
        head.pack(fill='x',padx=14,pady=(14,10))
        self.icon=book(head,22)
        tk.Label(head,image=self.icon,bg=PANEL).pack(side='left')
        text(head,'CSS reference',size=14,bold=True).pack(side='left',padx=8)
        self.search=tk.StringVar(win)
        box=self.entry=entry(side,self.search)
        box.pack(fill='x',padx=14,ipady=4)
        text(side,'Search, such as border',quiet=True,size=12).pack(fill='x',padx=14,pady=(3,10))
        self.search.trace_add('write',lambda *a:self.fill())
        for title,_,_ in self.sections:
            tk.Button(side,text=title,command=lambda t=title:self.jump(t),anchor='w',relief='flat',bd=0,padx=14,pady=4,cursor='hand2',bg=PANEL,fg=INK,activebackground=FIELD,activeforeground=INK,
                      highlightthickness=1,highlightbackground=PANEL,highlightcolor=BLUE,font=(FACE,-13)).pack(fill='x')
        self.words=t=tk.Text(win,wrap='word',bg=BG,fg=INK,relief='flat',bd=0,highlightthickness=0,padx=26,pady=18,cursor='arrow',font=(FACE,-14),spacing1=2,spacing3=2,
                             selectbackground='#2c5687',selectforeground=INK)
        scroll=bar(win,t.yview)
        scroll.pack(side='right',fill='y')
        t.pack(side='left',fill='both',expand=True)
        t.configure(yscrollcommand=scroll.set)
        t.tag_configure('title',font=(FACE,-22,'bold'),spacing1=18,spacing3=4)
        t.tag_configure('note',foreground=QUIET,spacing3=8)
        t.tag_configure('name',font=(CODE,-15),foreground=Code.COLORS['name'],spacing1=12)
        t.tag_configure('value',font=(CODE,-13),foreground=Code.COLORS['token'])
        t.tag_configure('about',lmargin1=18,lmargin2=18)
        t.tag_configure('code',font=(CODE,-13),foreground=Code.COLORS['word'],background=PANEL,lmargin1=18,lmargin2=18,lmargincolor=BG,spacing1=1,spacing3=1)
        t.tag_configure('copy',font=(FACE,-12),foreground=BLUE,lmargin1=18)
        t.tag_bind('copy','<Enter>',lambda e:t.configure(cursor='hand2'))
        t.tag_bind('copy','<Leave>',lambda e:t.configure(cursor='arrow'))
        win.bind('<Escape>',lambda e:win.destroy())
        win.bind('<Control-f>',lambda e:box.focus_set())
        self.fill()
        box.focus_set()

    def look_for(self,topic):
        self.search.set(topic)
        self.entry.focus_set()
        self.entry.select_range(0,'end')

    def jump(self,title):
        self.search.set('')
        self.words.see('end')
        self.words.see(self.places[title])
        self.words.yview(self.places[title])

    def fill(self):
        """Write out everything that matches the search."""
        t=self.words
        wanted=self.search.get().casefold().split()
        t.configure(state='normal')
        t.delete('1.0','end')
        self.places={}
        for name in t.tag_names():
            if name.startswith('copy-'):t.tag_delete(name)
        n=0
        for title,note,rows in self.sections:
            rows=[r for r in rows if all(w in ' '.join((title,*r)).casefold() for w in wanted)]
            if not rows:continue
            # Names first, when something is being looked for.
            if wanted:rows.sort(key=lambda r:wanted[0] not in r[0].casefold())
            self.places[title]=t.index('end-1c')
            t.insert('end',title+'\n','title')
            if note:t.insert('end',note+'\n','note')
            for name,value,about,example in rows:
                t.insert('end',name,'name')
                t.insert('end',('   '+value if value else '')+'\n','value')
                if about:t.insert('end',about+'\n','about')
                if example:
                    t.insert('end',example+'\n','code')
                    n+=1
                    tag=f'copy-{n}'
                    t.insert('end','Copy\n',('copy',tag))
                    t.tag_bind(tag,'<Button-1>',lambda e,words=example,tag=tag:self.copy(words,tag))
        if not self.places:t.insert('end','Nothing matches. The stylesheet skips anything that isn’t in this reference.\n','note')
        t.configure(state='disabled')
        t.yview('1.0')

    def copy(self,words,tag):
        t=self.words
        self.win.clipboard_clear()
        self.win.clipboard_append(words)
        a,b=t.tag_ranges(tag)
        t.configure(state='normal')
        t.replace(a,b,'Copied\n',('copy',tag))
        t.configure(state='disabled')
        def back():
            if not self.win.winfo_exists() or not t.tag_ranges(tag):return
            a,b=t.tag_ranges(tag)
            t.configure(state='normal')
            t.replace(a,b,'Copy\n',('copy',tag))
            t.configure(state='disabled')
        self.win.after(1500,back)
