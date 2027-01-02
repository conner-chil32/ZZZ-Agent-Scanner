"""The parts of the small windows: Updates, Report a problem, HoYoLAB account, and Sign out and clear data.

They are made of ttk widgets, which share the app's ttk styles. Only when a stylesheet says something about these
windows do they get ttk styles of their own, so they look as they always did until then.
"""
from tkinter import ttk

from agent_scanner.ui import css, pages, screens, theme
from agent_scanner.ui.sections import rgba

AREA='.dialog'
BODY=('Segoe UI',-13)

def looks(design,dark):
    """How each kind of widget usually looks: its part, background, text color and font, as theme.paint() sets them."""
    colors=theme.palette(design,dark)
    bg,card,fg,muted,line,accent=colors
    title,_,normal,main,small=screens.fonts(design)
    return {'TFrame':('',bg,fg,BODY),'TLabel':('.name',None,fg,BODY),'Title.TLabel':('h2',None,accent,title),'Small.TLabel':('.note',None,muted,small),
            'TCheckbutton':('.check',None,fg,BODY),'TButton':('.button',line,fg,normal),'Primary.TButton':('.main',accent,theme.ink_for(colors,dark),main),
            'TEntry':('.field',card,fg,('Segoe UI',-12)),'TCombobox':('.field',card,fg,('Segoe UI',-12)),'Text':('.field',card,fg,('Consolas',-13)),
            'Horizontal.TProgressbar':('.meter',line,accent,None)}

def say(widget,words):
    """Change what a widget says, in the letters its part has."""
    widget.words=words
    widget.configure(text=getattr(widget,'case',str)(words))

def kind_of(widget):
    kind=widget.winfo_class()
    if kind=='TProgressbar':return 'Horizontal.TProgressbar'
    if not kind.startswith('T') or kind in ('Text','Toplevel'):return kind
    if not hasattr(widget,'base'):widget.base=str(widget.cget('style')) or kind
    return widget.base

class Dresser(pages.Widgets):
    """Gives a window the look the stylesheet wants. With a prefix it sets everything, for the Style Editor's previews."""
    page_area=AREA

    def __init__(self,app,win,prefix='',known=None):
        self.app=app
        self.win=win
        self.prefix=prefix
        self.known=known
        self.ttk=ttk.Style(win)
        self.usual=looks(app.design,app.dark.get())
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=theme.palette(app.design,app.dark.get())
        self.own=any(theme.look(p,*s) for p in css.PART if css.area(p)==AREA for s in ((),('hover',)))
        root=theme.look(AREA)
        self.back=theme.solid(root.fill,self.bg) if root.fill else self.bg
        self.done={}

    def dress(self):
        """May be done again when the style changes."""
        for widget in list(self.every(self.win)):
            kind=kind_of(widget)
            if kind not in self.usual:continue
            part=self.usual[kind][0]
            # The frames are only there to hold things.
            if part:widget.part=self.named(part)
            look,back=self.style(kind,widget)
            if kind=='Text':self.write_in(widget,look,back)
            else:widget.configure(style=self.name(kind) if self.own or self.prefix else kind)
            if kind in ('TEntry','TCombobox'):widget.configure(font=self.font(kind,widget) or 'TkTextFont')
            if kind=='TCombobox' and not self.prefix:self.listed(widget,look,back)
            if kind in ('TLabel','Title.TLabel','Small.TLabel','TCheckbutton','TButton','Primary.TButton'):
                widget.case={'uppercase':str.upper,'lowercase':str.lower}.get(look.text_transform,str)
                say(widget,getattr(widget,'words',None) or str(widget.cget('text')))
            self.trim(widget,look,back,widget if kind in ('TEntry','TCombobox') else None)
        self.win.configure(bg=self.back)

    def every(self,widget):
        for child in widget.winfo_children():
            # Not the list that a choice opens, or the borders that trim() made, which are the only plain frames.
            if child.winfo_class() in ('Toplevel','ComboboxPopdown','Frame'):continue
            yield child
            yield from self.every(child)

    def name(self,kind):return f'{self.prefix}Dialog.{kind}'

    def font(self,kind,widget):
        """The font of a kind of widget, or None for the one it has."""
        part,_,_,font=self.usual[kind]
        look=theme.look(self.named(part))
        if not any(k in look for k in pages.TEXT):return font if self.prefix else None
        return self.lettering(widget,look,self.letters_of(font))

    def letters_of(self,font):
        family,size,*style=font
        return css.Look({'font-family':(family,),'font-size':-size,'font-weight':'bold' in ' '.join(style),'font-style':'italic' in ' '.join(style),'text-transform':'none'})

    def style(self,kind,widget):
        """Set up the ttk style of a kind of widget. Returns the look of its part and its background."""
        if kind in self.done:return self.done[kind]
        part,back,ink,font=self.usual[kind]
        name=self.named(part)
        look=theme.look(name)
        self.usually(part,{**({'fill':rgba(back)} if back else {}),'color':rgba(ink),**(self.letters_of(font) if font else {}),**(pages.around(self.line) if part=='.field' else {})})
        meter=part=='.meter'
        # Only text that is on another color than usual may need to change.
        moved=bool(look.fill or look.color or (back is None and self.back!=self.bg))
        if look.fill:back=theme.solid(look.fill,self.back)
        elif back is None or not part:back=self.back
        if look.color:ink=theme.solid(look.color,back)
        if moved and not meter:ink=theme.readable(str(ink),str(back))
        self.done[kind]=look,back
        if (self.own or self.prefix) and kind!='Text':
            new=dict(background=back,foreground=ink)
            states={}
            if meter:new=dict(background=ink,troughcolor=back)
            elif part in ('.button','.main'):self.button(kind,look,back,ink,new,states)
            elif part=='.field':self.field(look,back,ink,new,states)
            elif part=='.check':self.check(name,look,back,ink,new,states)
            bordered=any(b in look for b in pages.BORDERS)
            if bordered or look.fill and part!='.field':new.update(bordercolor=back,lightcolor=back,darkcolor=back)
            if bordered and part in ('.button','.main','.field'):
                # The border that the theme draws would show beside the one in the stylesheet.
                for key in ('bordercolor','lightcolor','darkcolor'):states[key]=[('disabled',new['background'] if part!='.field' else back),('active',states['background'][1][1] if part!='.field' else back),('!disabled',back)]
                wide=[max((look.get(b) or css.NONE).width for b in pages.BORDERS[i::2]) for i in (1,0)]
                room=self.room(kind)
                new['padding']=tuple(p+max(0,w-2) for p,w in zip(room,wide))
            elif self.prefix and part in ('.button','.main'):new['padding']=self.room(kind)
            face=self.font(kind,widget) if font else None
            if face:new['font']=face
            self.ttk.configure(self.name(kind),**new)
            self.ttk.map(self.name(kind),**states)
        return self.done[kind]

    def room(self,kind):return {'TButton':(7,7),'Primary.TButton':(15,10)}.get(kind,(1,1))

    def button(self,kind,look,back,ink,new,states):
        main=kind=='Primary.TButton'
        hot=theme.look(self.named(self.usual[kind][0]),'hover')
        warm=theme.solid(hot.fill,self.back) if hot.fill and hot.fill!=look.fill else back if look.fill else self.fg if main else self.card
        words=theme.solid(hot.color,warm) if hot.color and hot.color!=look.color else ink if main or look.color else self.accent
        if look or hot:words=theme.readable(str(words),str(warm))
        # A button that cannot be pressed keeps its usual look, unless it has a background of its own.
        off=back if look.fill else self.line
        faint=theme.readable(str(self.muted),str(off)) if look.fill else self.muted
        states.update(background=[('disabled',off),('active',warm)],foreground=[('disabled',faint),('active',words),('!disabled',ink)])

    def field(self,look,back,ink,new,states):
        new.update(fieldbackground=back,insertcolor=ink,arrowcolor=ink,background=back if look.fill else self.back)
        states.update(fieldbackground=[('disabled',self.back),('!disabled',back)],foreground=[('disabled',self.muted),('!disabled',ink)],
                      background=[('active',back),('!active',new['background'])])

    def check(self,name,look,back,ink,new,states):
        warm=back if look.fill or self.back!=self.bg else self.card
        tick=theme.look(self.named('.switch')).color
        self.usually('.switch',{'color':rgba(self.accent)})
        tick=theme.solid(tick,back) if tick else self.accent
        mark=theme.readable(str(self.usual['Primary.TButton'][2]),str(tick)) if tick!=self.accent else self.usual['Primary.TButton'][2]
        states.update(background=[('active',warm),('selected',warm)],foreground=[('disabled',self.muted),('active',ink if look.color else theme.readable(str(self.accent),str(warm)) if warm!=self.card else self.accent)],
                      indicatorbackground=[('selected',tick),('!selected',self.card)],indicatorforeground=[('selected',mark)])

    def write_in(self,box,look,back):
        """The text of a report. Its colors are its own, not those of a ttk style."""
        if not hasattr(box,'first'):
            box.first={k:box.cget(k) for k in ('font','padx','pady','highlightbackground')}
            # It has the keyboard from the start, so its border does not change with that.
            box.focused=None
        _,_,ink,_=self.usual['Text']
        if look.color:ink=theme.solid(look.color,back)
        if look.color or look.fill:ink=theme.readable(str(ink),str(back))
        box.configure(**box.first)
        box.configure(bg=back,fg=ink,insertbackground=ink,font=self.font('Text',box) or box.first['font'])

    def listed(self,box,look,back):
        """The list that a choice opens is a window of its own."""
        opened=box.tk.call('ttk::combobox::PopdownWindow',box)
        ink=self.ttk.lookup(self.name('TCombobox') if self.own else 'TCombobox','foreground')
        box.tk.call(f'{opened}.f.l','configure','-background',back,'-foreground',ink)

def dress(app,win):
    """Dress a window whose contents are complete, and keep it that way when the style changes."""
    app.dressed=[w for w in getattr(app,'dressed',()) if w.winfo_exists() and w is not win]+[win]
    Dresser(app,win).dress()

def refresh(app):
    """Windows that were open while the style changed."""
    app.dressed=[w for w in getattr(app,'dressed',()) if w.winfo_exists()]
    for win in app.dressed:Dresser(app,win).dress()
