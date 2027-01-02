"""The right side of the Style Editor: fields for whatever part is chosen."""
import tkinter as tk
from tkinter import colorchooser

from PIL import ImageTk

from agent_scanner.ui import css, layout_pictures, sections, styles
from agent_scanner.ui.editor_kit import BAD, BLUE, CODE, FACE, FIELD, INK, LINE, PANEL, QUIET, Choice, Scrolled, Tip, drop, entry, frame, menu, push, swatch, text

# Parts that are only words. They have no box to fill.
WORDS=('.count','.headline h3','.headline p','.poster h2','.poster p','.agent .name','.agent .number','.agent .status','.version','.title .mark','.scan p')
# The same for the parts of builds and saved pictures, which are named without .build, .share, .detail or .picker here.
CARD_WORDS=('h2','.tag','.note','.stat .name','.stat .value','.engine .name','.engine .note','.engine .main','.disc .name','.disc .note','.disc .main','.skill .name','.skill .value','.card .name','.card .note')
# These hold words with a size of their own, so only their color and font pass down.
CARD_GROUPS=('','.title','.stat','.engine','.disc','.skill','.card')
CARD_ART=('.banner','.portrait','.icon','.panel','.card .caption')
CARD_COLORS=('.lines','.line','.steps','.mark')
# The last word of parts on Activity, Import, Settings and Review that are only words, only a color, or only a box.
PAGE_WORDS=('h2','h3','.time','.fact','.note','.name','.flags','.link','.who','.problem','.old','.check')
PAGE_COLORS=('.line','.switch')
BUNDLED=('Montserrat','Barlow Condensed','DM Mono')
LINES=(('none','None'),('solid','Solid'),('dashed','Dashed'),('outset','Raised'),('inset','Sunken'))

# What applies when a stylesheet says nothing.
UNSET={'background':'none','font-size':'14px','border-radius':'0px','opacity':'100%','--picture-strength':'100%','--columns':'auto','height':'auto','gap':'auto','transform':'none'}

def number(value):return f'{value:g}'

def words_for(name,look):
    """What a part's property is now, written as CSS. Empty when it has none."""
    if name in ('padding','margin'):
        sides=[number(look.get(f'{name}-{s}',0))+'px' for s in css.AROUND]
        if sides[3]==sides[1]:sides.pop()
        if len(sides)==3 and sides[2]==sides[0]:sides.pop()
        if len(sides)==2 and sides[1]==sides[0]:sides.pop()
        return ' '.join(sides)
    value=look.get(name)
    if name=='background':
        if look.layers:return 'gradient or picture'
        value=look.fill
    if value is None:return UNSET.get(name,'')
    if name in ('color','background'):return css.hexa(value) if value[3]==255 else f'rgb({value[0]} {value[1]} {value[2]} / {round(value[3]/2.55)}%)' if value[3] else 'none'
    if name=='font-family':return ', '.join(value)
    if name=='font-weight':return 'bold' if value else 'normal'
    if name=='font-style':return 'italic' if value else 'normal'
    if name in ('font-size','border-radius'):return f'{number(value)}px'
    if name=='height':return f'{number(value[1])}px' if value[0]=='px' else f'{number(value[1]*100)}%'
    if name=='gap':return f'{number(value[0])}px {number(value[1])}px'
    if name in ('opacity','--picture-strength'):return f'{round(value*100)}%'
    if name=='transform':return f'rotate({number(value)}deg)'
    if name=='content':return f'"{value}"'
    return str(value)

class Inspector:
    def __init__(self,editor):
        self.editor=editor
        self.box=Scrolled(editor.body,326)
        self.fields=[]
        self.photos={}
        self.part=None
        self.side='all'

    # What the style says now

    @property
    def draft(self):return self.editor.draft

    def raw(self,name):return css.get(self.draft.css,self.editor.selector(name),name)

    def look(self):
        e=self.editor
        if e.part==':root':return css.Look()
        # Builds have a usual look of their own, which is not in any stylesheet.
        return css.Look({**e.usual.get(e.part,{}),**e.shown.sheet.look(e.part,e.states,e.dark)})

    def now(self,name):
        """The value to show in a field: as it was written, or else as it turns out."""
        found=self.raw(name)
        if found:return found,True
        if self.editor.part==':root':return self.editor.shown.sheet.raw(name,self.editor.dark) or '',False
        return words_for(name,self.look()),False

    def usual(self,name):
        """What the style this one started from has written in the same place."""
        return css.get(styles.BUILT_IN[self.draft.base].css,self.editor.selector(name),name)

    def wrong(self,name,value):
        """Why a value cannot be used, or ''."""
        if not value:return ''
        where=css.target(self.editor.selector(name))
        return self.editor.shown.sheet.wrong(where,css.Item(name,value,0))

    # Building the fields

    def build(self):
        """Make the fields for the chosen part."""
        inside=self.box.inside
        for child in inside.winfo_children():child.destroy()
        self.fields=[]
        self.photos={}
        e=self.editor
        part=e.part
        self.side='all'
        head=frame(inside)
        head.pack(fill='x',padx=14,pady=(12,2))
        title='Colors and pages' if part==':root' else css.PART[part].name
        text(head,title,size=17,bold=True).pack(side='left')
        text(head,part,quiet=True,size=12,font=(CODE,-12)).pack(side='right',pady=(4,0))
        note='Colors the whole app uses, and the pages that go with the style.' if part==':root' else css.PART[part].note
        if note:text(inside,note,quiet=True,size=12,wraplength=290).pack(fill='x',padx=14,pady=(0,4))
        if e.missing(part):text(inside,'It isn’t on this page in this style.',quiet=True,size=12,wraplength=290).pack(fill='x',padx=14)
        if part!=':root' and css.PART[part].states:
            row=frame(inside)
            row.pack(fill='x',padx=14,pady=(4,4))
            options=[('','Normal')]+[(s,s.title() if s!='on' else 'Open' if part.endswith((' a','.link')) else 'On') for s in css.PART[part].states.split()]
            choice=Choice(row,options,lambda s:e.choose(part,(s,) if s else ()))
            for b in choice.buttons.values():b.configure(padx=5,font=(FACE,-12))
            choice.pack(side='left')
            choice.show(e.states[0] if e.states else '')
            if e.states:text(inside,'Only for '+css.STATES[e.states[0]]+'.',quiet=True,size=12).pack(fill='x',padx=14)
        if part==':root':self.root_fields()
        elif css.area(part) in ('.build','.share','.detail','.picker'):self.card_fields(part.partition(' ')[2])
        elif css.area(part):self.page_fields(part)
        else:self.part_fields(part)
        frame(inside,height=14).pack()
        self.box.canvas.yview_moveto(0)
        self.sync()

    def heading(self,words):
        text(self.box.inside,words,bold=True).pack(fill='x',padx=14,pady=(14,4))

    def root_fields(self):
        sheet=self.editor.shown.sheet
        self.heading('Page colors, '+('dark' if self.editor.dark else 'light')+' mode')
        names={t.name:t for t in css.TOKENS}
        for name in (*css.PALETTE,'--good','--warn'):self.color(name,names[name].title,names[name].note)
        own=[name for name,_,_ in styles.OWN[self.draft.design]]
        # Pieces borrowed from another style bring their colors along.
        uses=dict(tape=('--label','--first','--second'),deck=('--deck','--label','--first','--second'),shelf=('--deck','--shelf'),banner=('--deck','--label','--first'),slashes=('--cover',))
        for part in ('.titlebar','.top','.poster','.roster'):own+=uses.get(sheet.look(part,(),True).get('--layout'),())
        if sheet.look('.meter',(),True).get('--layout')=='stripes':own.append('--stripe')
        if own:
            self.heading('Its own colors')
            for name in dict.fromkeys(own):self.color(name,names[name].title,names[name].note)
        self.heading('Activity chart')
        for name in names:
            if name.startswith('--chart-'):self.color(name,names[name].title)
        self.choices('--pages','Settings, builds and other pages')
        self.choices('--contrast','Text that is hard to read')
        self.heading('Your own names')
        mine=sorted({name for (_,name) in self.draft.sheet.names if name not in css.TOKEN and not css.setting(name,':root')})
        for name in mine:self.color(name,name,'')
        row=frame(self.box.inside)
        row.pack(fill='x',padx=14,pady=2)
        new=tk.StringVar(row)
        entry(row,new,16,True).pack(side='left',ipady=3)
        def add():
            name='--'+''.join(c if c.isalnum() else '-' for c in new.get().strip().lower()).strip('-')
            if len(name)<3:return
            if not self.editor.draft.sheet.raw(name,True):self.editor.write(css.put(self.draft.css,':root',name,'var(--accent)'),'name '+name)
            self.build()
        push(row,'Add color',add,pady=3).pack(side='left',padx=6)

    def part_fields(self,part):
        rooms={s.name:s for s in css.SETTINGS if s.parts==part}
        if part=='.dashboard':self.grids()
        for name,s in rooms.items():
            if isinstance(s.choices,dict):self.choices(name,{'--layout':'Layout','--scanning':'While scanning','--pattern':'Pattern'}[name])
        if '--columns' in rooms:self.number('--columns','Columns',1,8,'')
        words=part in WORDS
        if part not in ('.dashboard','.headline','.roster','.poster .art'):
            self.heading('Text')
            self.color('color','Color')
            if part in ('.title','.title .mark'):self.plain('content','Words')
            self.font()
            self.number('font-size','Size',8,160)
            self.toggles()
            if part.endswith('button') or part in ('.title','.start'):self.pick('text-align','Align',(('left','Left'),('center','Center'),('right','Right')))
        if not words:
            self.heading('Box')
            self.background()
            if part=='.window':self.number('--picture-strength','Picture strength',5,100,'%',5)
            if part not in ('.dashboard','.window','.titlebar'):
                self.border()
                self.number('border-radius','Round corners',0,200)
                self.number('opacity','Opacity',0,100,'%',5)
            if part=='.window':self.border(('top',))
        if part not in ('.window','.titlebar','.dashboard','.roster','.top','.scan','.agent'):
            self.pick('display','Show',(('block','Yes'),('none','No')))
        space=[]
        if part in ('.dashboard','.poster','.headline','.roster','.agent','.title','.capture'):space.append(('padding','Space inside'))
        if part in ('.top','.scan'):space.append(('margin','Space outside'))
        if part in ('.dashboard','.roster','.nav a'):space.append(('gap','Gap'))
        if part in ('.top','.agent'):space.append(('height','Height'))
        if part=='.title':space.append(('transform','Turn'))
        if space:
            self.heading('Space')
            for name,title in space:self.plain(name,title)

    def card_fields(self,name):
        """Fields for a part of a build, of what it opens or of a saved picture."""
        if name in CARD_COLORS:
            self.color('color','Color')
            self.pick('display','Show',(('block','Yes'),('none','No')))
            return
        if name not in CARD_ART:
            self.heading('Text')
            self.color('color','Color')
            if name in sections.WRITTEN:self.plain('content','Words')
            self.font()
            if name not in CARD_GROUPS:self.number('font-size','Size',8,160)
            self.toggles()
        if name not in CARD_WORDS:
            self.heading('Box')
            self.background()
            self.border()
            # The art fills these to their edges.
            if name not in ('','.banner','.portrait'):
                self.number('border-radius','Round corners',0,200)
                self.number('opacity','Opacity',0,100,'%',5)
        if name and name not in sections.KEPT:self.pick('display','Show',(('block','Yes'),('none','No')))

    def page_fields(self,part):
        """Fields for a part of Activity, Import, Settings, Review or the small windows."""
        last=part.split()[-1]
        root=part==css.area(part)
        words=last in PAGE_WORDS or last=='.value' and not part.startswith('.review')
        flat=part in css.FLAT
        if last in PAGE_COLORS or last=='.meter':self.color('color','Color')
        elif last!='.panel':
            self.heading('Text')
            self.color('color','Color')
            # The arrow is all there is on this one.
            if last!='.well':
                self.font()
                if not root and last not in ('.row','.flag'):self.number('font-size','Size',8,160)
                self.toggles(last not in ('.log','.field'))
            if css.PART[part].parent=='.button':self.pick('text-align','Align',(('left','Left'),('center','Center'),('right','Right')))
        if last not in PAGE_COLORS and not words:
            self.heading('Box')
            self.background(not flat)
            if not root:self.border()
            if not root and not flat:
                self.number('border-radius','Round corners',0,200)
                self.number('opacity','Opacity',0,100,'%',5)
        if part in css.HIDES:self.pick('display','Show',(('block','Yes'),('none','No')))

    def row(self,title,note=''):
        """A line with a name on the left. Returns the room beside it."""
        line=frame(self.box.inside)
        line.pack(fill='x',padx=14,pady=2)
        name=text(line,title,size=13,width=15)
        name.configure(fg='#cdd1d8')
        name.pack(side='left',anchor='n',pady=(4,0))
        if note:Tip(name,note)
        room=frame(line)
        room.pack(side='left',fill='x',expand=True)
        return room

    def reset(self,parent,name,names=None):
        """A button that puts back what the built-in style has."""
        names=names or (name,)
        b=push(parent,'↺',None,padx=4,pady=0,font=(FACE,-13),bg=PANEL,fg=QUIET)
        def back():
            words=self.draft.css
            for n in names:words=css.put(words,self.editor.selector(n),n,self.usual(n))
            self.editor.write(words,'reset '+name)
        b.configure(command=back)
        Tip(b,lambda:'Back to '+self.draft.base)
        def sync():
            on=any(self.raw(n)!=self.usual(n) for n in names)
            b.configure(state='normal' if on else 'disabled',fg=BLUE if on else PANEL,disabledforeground=PANEL,cursor='hand2' if on else '')
        self.fields.append(sync)
        return b

    def typed(self,parent,name,width=14,after=None,unit=''):
        """A box that takes CSS for one property."""
        var=tk.StringVar(parent)
        box=entry(parent,var,width,True)
        quiet=[False]
        job=[None]
        problem=text(self.box.inside if after is None else after,'',size=12,wraplength=290)
        problem.configure(fg=BAD)
        def value():
            words=var.get().strip().rstrip(';')
            # A bare number gets the unit that goes with it.
            if unit and words.replace('.','',1).replace('-','',1).isdigit():words+=unit
            return words
        def use():
            job[0]=None
            words=value()
            if words==self.raw(name) or not words and not self.raw(name):return
            if not self.raw(name) and words==self.now(name)[0]:return
            why=self.wrong(name,words)
            box.configure(highlightbackground=BAD if why else LINE,highlightcolor=BAD if why else BLUE)
            problem.configure(text=why)
            if why:problem.pack(fill='x',padx=(0 if after is not None else 14),after=None if after is not None else parent.master)
            else:
                problem.pack_forget()
                self.editor.put(name,words)
        def changed(*args):
            if quiet[0]:return
            if job[0]:box.after_cancel(job[0])
            job[0]=box.after(350,use)
        var.trace_add('write',changed)
        def done(event=None):
            if job[0]:
                box.after_cancel(job[0])
                use()
            if event and event.keysym=='Return':return 'break'
            sync(True)
        box.bind('<Return>',done)
        box.bind('<FocusOut>',done)
        def sync(force=False):
            # Leave the field alone while someone is typing in it.
            if not force and box.focus_get() is box and job[0] is None and value()==self.raw(name):return
            if not force and job[0]:return
            words,mine=self.now(name)
            quiet[0]=True
            if var.get()!=words:var.set(words)
            quiet[0]=False
            problem.pack_forget()
            box.configure(fg=INK if mine else QUIET,highlightbackground=LINE,highlightcolor=BLUE)
        self.fields.append(sync)
        return box,var

    def plain(self,name,title):
        room=self.row(title,css.PROPERTY[name].note)
        self.reset(room,name).pack(side='right')
        self.typed(room,name)[0].pack(side='left',fill='x',expand=True,ipady=3)

    def number(self,name,title,low,high,unit='px',step=1):
        """A box for a number, with buttons to make it smaller or larger."""
        s=css.PROPERTY.get(name) or css.setting(name,self.editor.part)
        room=self.row(title,s.note)
        self.reset(room,name).pack(side='right')
        box,var=self.typed(room,name,7,unit=unit)
        def move(by,event=None):
            digits=''.join(c for c in self.now(name)[0] if c in '0123456789.-')
            try:value=float(digits)
            except ValueError:value=low if name!='--columns' else 2
            self.editor.put(name,number(max(low,min(high,value+by)))+unit)
            quick()
            return 'break'
        quick=self.fields[-1]
        quick_=quick
        def quick():quick_(True)
        push(room,'−',lambda:move(-step),padx=7,pady=1).pack(side='left')
        box.pack(side='left',ipady=3,padx=3)
        push(room,'+',lambda:move(step),padx=6,pady=1).pack(side='left')
        for key,by in (('<Up>',step),('<Down>',-step)):box.bind(key,lambda e,b=by:move(b))

    def color(self,name,title,note=''):
        room=self.row(title,note)
        self.reset(room,name).pack(side='right')
        b=push(room,'',lambda:self.color_menu(b,name),padx=3,pady=3)
        b.pack(side='left')
        Tip(b,'Choose a color')
        self.typed(room,name)[0].pack(side='left',fill='x',expand=True,padx=(4,0),ipady=3)
        def sync():
            b.photo=swatch(b,self.shown_color(name))
            b.configure(image=b.photo)
        self.fields.append(sync)

    def shown_color(self,name):
        """The color a field stands for, or None."""
        sheet,dark=self.editor.shown.sheet,self.editor.dark
        if name=='color':return self.look().color
        if name=='background':return self.look().fill if not self.look().layers else None
        if name=='--stripe' and not sheet.raw(name,dark):return None
        found=sheet.token(name,dark)
        if found:return css.color(found)
        # The bevel's colors follow the page unless they are set.
        return None

    def color_menu(self,button,name):
        """Choose one of the style's own colors, or any other."""
        m=menu(button)
        m.photos=[]
        sheet,dark=self.editor.shown.sheet,self.editor.dark
        if self.editor.part!=':root':
            mine=sorted({n for _,n in self.draft.sheet.names if n not in css.TOKEN and not css.setting(n,':root')})
            for token in [*css.PALETTE,'--good','--warn',*mine]:
                shade=sheet.token(token,dark)
                if not shade:continue
                m.photos.append(swatch(button,css.color(shade)))
                title=next((t.title for t in css.TOKENS if t.name==token),token)
                m.add_command(label='  '+title,image=m.photos[-1],compound='left',command=lambda t=token:self.editor.put(name,f'var({t})'))
            m.add_separator()
        m.add_command(label='Another color…',command=lambda:self.ask(name))
        if name!='color' and self.editor.part!=':root':m.add_command(label='None',command=lambda:self.editor.put(name,'none'))
        self.open_menu=m
        drop(m,button)

    def ask(self,name):
        now=self.shown_color(name)
        found=colorchooser.askcolor(css.hexa(now) if now else None,parent=self.editor.win,title='Choose a color')[1]
        if found:self.editor.put(name,found.lower())

    def font(self):
        room=self.row('Font',css.PROPERTY['font-family'].note)
        self.reset(room,'font-family').pack(side='right')
        b=push(room,'▾',lambda:self.font_menu(b),padx=6,pady=2)
        self.typed(room,'font-family')[0].pack(side='left',fill='x',expand=True,ipady=3)
        b.pack(side='left',padx=(3,0))

    def font_menu(self,button):
        from tkinter import font
        m=menu(button)
        def add(into,name):into.add_command(label=name,font=(name,-14),command=lambda:self.editor.put('font-family',name))
        mine=[n for n in (styles.font_name(raw) for f,raw in self.draft.files.items() if f.startswith('fonts/')) if n]
        for name in dict.fromkeys([*mine,*BUNDLED]):add(m,name)
        m.add_separator()
        every=sorted({n for n in font.families(button) if not n.startswith('@')},key=str.casefold)
        groups={}
        for name in every:groups.setdefault(name[0].upper() if name[0].isalpha() else '#',[]).append(name)
        other=menu(m)
        for letter,names in groups.items():
            sub=menu(other)
            # Names only: showing every font would take a while to open.
            for i,name in enumerate(names):sub.add_command(label=name,command=lambda n=name:self.editor.put('font-family',n),columnbreak=i>0 and i%28==0)
            other.add_cascade(label=letter,menu=sub)
        m.add_cascade(label='Other fonts on this PC',menu=other)
        m.add_command(label='Add a font file…',command=self.add_font)
        self.open_menu=m
        drop(m,button)

    def add_font(self):
        added=self.editor.add_files('fonts')
        name=styles.font_name(self.draft.files[added[0]]) if added else ''
        if name:self.editor.put('font-family',name)

    def toggles(self,case=True):
        room=self.row('Letters')
        names=('font-weight','font-style','text-transform')[:3 if case else 2]
        self.reset(room,'letters',names).pack(side='right')
        for name,words,on,off,face in (('font-weight','B','bold','normal','bold'),('font-style','I','italic','normal','italic'),('text-transform','AA','uppercase','none','normal')):
            if name not in names:continue
            b=push(room,words,None,padx=9,pady=2,font=(FACE,-13,face))
            b.pack(side='left',padx=(0,3))
            Tip(b,{'B':'Bold','I':'Italic','AA':'Upper case'}[words])
            def is_on(name=name,on=on):
                value=self.look().get(name)
                return value==on if name=='text-transform' else bool(value)
            b.configure(command=lambda n=name,on=on,off=off,test=is_on:self.editor.put(n,off if test() else on))
            def sync(b=b,test=is_on):b.configure(bg=BLUE if test() else FIELD,fg='#08111d' if test() else INK)
            self.fields.append(sync)

    def pick(self,name,title,options):
        room=self.row(title,css.PROPERTY[name].note)
        self.reset(room,name).pack(side='right')
        choice=Choice(room,options,lambda v:self.editor.put(name,v))
        choice.pack(side='left')
        def sync():
            value=self.look().get(name)
            if name=='display':value='none' if value is False else 'block'
            choice.show(value)
        self.fields.append(sync)

    def background(self,pictures=True):
        self.color('background','Background',css.PROPERTY['background' if pictures else 'background-color'].note)
        if not pictures:return
        room=self.row('')
        push(room,'Picture…',self.add_picture,pady=2,padx=8).pack(side='left')
        push(room,'Gradient',lambda:self.editor.put('background','linear-gradient(150deg, var(--accent) 50%, var(--bg) 50%)'),pady=2,padx=8).pack(side='left',padx=4)

    def add_picture(self):
        """Put a picture behind a part, over the color it has now."""
        m=menu(self.box)
        def use(file):
            fill=self.look().fill
            under=', '+('var(--bg)' if self.editor.part=='.window' else css.hexa(fill)) if fill and fill[3] else ''
            self.editor.put('background',f'url({file}) center / cover{under}')
        have=[f for f in self.draft.files if f.startswith('images/')]
        if not have:
            added=self.editor.add_files('images')
            if added:use(added[0])
            return
        for file in have:m.add_command(label=file[7:],command=lambda f=file:use(f))
        m.add_separator()
        def another():
            added=self.editor.add_files('images')
            if added:use(added[0])
        m.add_command(label='Add a picture…',command=another)
        self.open_menu=m
        try:m.tk_popup(self.box.winfo_pointerx(),self.box.winfo_pointery())
        finally:m.grab_release()

    def border(self,sides=css.AROUND):
        names=['border'+('' if s=='all' else '-'+s) for s in ('all',*css.AROUND)]
        if len(sides)==1:self.side=sides[0]
        room=self.row('Border',css.PROPERTY['border'].note)
        self.reset(room,'border',(*names,'border-color','border-width')).pack(side='right')
        if len(sides)>1:
            choice=Choice(room,(('all','All'),('top','▔'),('right','▕'),('bottom','▁'),('left','▏')),lambda s:turn(s))
            for b in choice.buttons.values():b.configure(padx=6,pady=2)
            choice.pack(side='left')
            def turn(s):
                self.side=s
                choice.show(s)
                sync()
            around=[self.look().get('border-'+s) or css.NONE for s in css.AROUND]
            if len(set(around))>1:self.side=next(s for s,now in zip(css.AROUND,around) if now.width)
            choice.show(self.side)
            room=self.row('')
        style=push(room,'None ▾',lambda:kinds(),pady=2,padx=6)
        style.pack(side='left')
        less=push(room,'−',lambda:put(width=-1),padx=6,pady=1)
        less.pack(side='left',padx=(4,0))
        size=text(room,'0',width=3,anchor='center')
        size.pack(side='left')
        push(room,'+',lambda:put(width=1),padx=5,pady=1).pack(side='left')
        color=push(room,'',lambda:shades(),padx=3,pady=3)
        color.pack(side='left',padx=(4,0))
        def edge():
            look=self.look()
            return look.get('border-'+(self.side if self.side!='all' else 'top')) or css.NONE
        def put(width=0,kind=None,shade=None):
            now=edge()
            if kind=='none':words='none'
            else:
                w=max(0,min(40,now.width+width)) or (1 if kind or shade else 0)
                kind=kind or (now.style if now.style!='none' else 'solid')
                keep=shade or (self.color_of_border() or 'var(--line)')
                words=f'{w}px {kind}'+('' if kind in ('outset','inset') else ' '+keep) if w else 'none'
            self.editor.put('border' if self.side=='all' else 'border-'+self.side,words)
        def kinds():
            m=menu(style)
            for key,title in LINES:m.add_command(label=title,command=lambda k=key:put(kind=k))
            self.open_menu=m
            drop(m,style)
        def shades():
            m=menu(color)
            m.photos=[]
            for token in css.PALETTE:
                m.photos.append(swatch(color,css.color(self.editor.shown.sheet.token(token,self.editor.dark))))
                m.add_command(label='  '+next(t.title for t in css.TOKENS if t.name==token),image=m.photos[-1],compound='left',command=lambda t=token:put(shade=f'var({t})'))
            m.add_separator()
            def other():
                now=edge().color
                found=colorchooser.askcolor(css.hexa(now) if now else None,parent=self.editor.win,title='Choose a color')[1]
                if found:put(shade=found.lower())
            m.add_command(label='Another color…',command=other)
            self.open_menu=m
            drop(m,color)
        def sync():
            now=edge()
            style.configure(text=dict(LINES).get(now.style,'None')+' ▾')
            size.configure(text=now.width)
            color.photo=swatch(color,now.color if now.width else None)
            color.configure(image=color.photo)
        self.fields.append(sync)

    def color_of_border(self):
        """How the color of the chosen border was written, so a name such as var(--line) is kept."""
        edge=self.look().get('border-'+(self.side if self.side!='all' else 'top')) or css.NONE
        for name in ('border' if self.side=='all' else 'border-'+self.side,'border-top','border'):
            for word in css.split(self.raw(name),' '):
                try:
                    css.color(self.editor.shown.sheet.fill_in(word,self.editor.dark))
                    return word
                except css.Bad:continue
        return css.hexa(edge.color) if edge.color else ''

    # Layouts, as pictures

    def cards(self,title,options,chosen,use,part,name):
        """Two columns of pictures to choose from."""
        self.heading(title)
        grid=frame(self.box.inside)
        grid.pack(fill='x',padx=14)
        buttons={}
        for i,(key,words) in enumerate(options):
            edge=frame(grid,LINE,padx=2,pady=2)
            edge.grid(row=i//2,column=i%2,padx=(0 if i%2==0 else 6,0),pady=(0,6),sticky='nsew')
            b=push(edge,words,lambda k=key:use(k),compound='top',padx=2,pady=3,wraplength=124,font=(FACE,-12),highlightthickness=0,width=134,height=96 if any(len(w)>19 for _,w in options) else 82)
            b.pack(fill='both',expand=True)
            buttons[key]=edge,b
        def sync():
            accent=self.editor.shown.sheet.token('--accent',self.editor.dark)
            now=chosen()
            for key,(edge,b) in buttons.items():
                at=part,name,key,accent
                if at not in self.photos:self.photos[at]=ImageTk.PhotoImage(layout_pictures.picture(part,name,key,accent),master=b)
                b.configure(image=self.photos[at])
                edge.configure(bg=BLUE if key==now else LINE)
        self.fields.append(sync)

    def choices(self,name,title):
        e=self.editor
        s=css.setting(name,e.part)
        def chosen():return e.shown.sheet.setting(e.part,name,e.dark)
        def use(key):
            # Choosing what the app would do anyway still writes it, so the stylesheet shows it.
            e.write(css.put(self.draft.css,':root' if e.part==':root' else css.selector(e.part),name,key),'layout '+name)
            if e.part==':root':self.build()
        self.cards(title,list(s.choices.items()),chosen,use,e.part,name)

    def grids(self):
        e=self.editor
        def places(text_):
            try:return css.grid(text_).areas
            except css.Bad:return None
        def chosen():
            now=e.shown.sheet.look('.dashboard',(),e.dark).grid_template
            return next((t for _,t in layout_pictures.GRIDS if now and places(t)==now.areas),None)
        def use(key):
            e.put('grid-template',key)
        self.cards('Arrangement',[(t,title) for title,t in layout_pictures.GRIDS],chosen,use,'.dashboard','grid-template')

    def sync(self):
        """Show the current values in every field."""
        for field in self.fields:field()
