"""The parts of Activity, Import and Settings. Like the parts of a build, they look as they always did until the stylesheet says otherwise."""
import tkinter as tk

from agent_scanner.ui import css, painter, theme
from agent_scanner.ui.sections import BOX, rgba

TEXT=('font-family','font-size','font-weight','font-style')
BORDERS=tuple('border-'+s for s in css.AROUND)

def around(edge):
    """The same border on every side. edge is its color, or a whole css.Edge."""
    side=edge if isinstance(edge,css.Edge) else css.Edge(1,'solid',rgba(edge)) if edge else css.NONE
    return {b:side for b in BORDERS}

class Parts:
    """What pages have in common."""
    # The selector that all the parts of this page start with. Empty for a page that has none.
    page_area=''
    # How each part looks on its own. Only the Style Editor's previews keep this.
    known=None

    def named(self,part):return f'{self.page_area} {part}' if part else self.page_area

    def usually(self,part,look,states=()):
        """Remember how a part usually looks. The first one counts, where a part is drawn more than once."""
        if self.known is None:return
        one=self.known.setdefault(self.named(part),css.Look())
        if not look:return
        if states:
            # Better than nothing, until the part is drawn without a state.
            if one:return
            one.spare=True
        elif one.spare:
            one.clear()
            one.spare=False
        for key,value in look.items():one.setdefault(key,value)

    def is_hidden(self,part):
        name=self.named(part)
        # Known to the Style Editor even while it is hidden.
        self.usually(part,{})
        return name in css.HIDES and theme.look(name).display is False

class Canvas(Parts):
    """For pages drawn by a Painter."""
    low=True

    def behind(self,h):
        """Everything behind the page, down to h. Comes right after start()."""
        self.mark(self.page_area,0,0,self.w,h)
        self.usually('',{'fill':rgba(self.bg)})
        look=theme.look(self.page_area)
        if not any(k in look for k in BOX):return
        self.dress(look,(self.page_area,),0,0,self.w,h)
        # Whatever has the color of the page follows it.
        if look.fill:self.bg=theme.solid(look.fill,self.bg)

    def sheet(self,x,y,w,h):
        """Olive Drab's page under the open tab. A picture behind the page shows through it."""
        self.bevel(x,y,w,h,color='' if theme.look(self.page_area).layers else None)

    def put(self,part,x,y,w,h,color='',edge='',r=0,states=(),draw=None):
        """A box. draw paints the usual one, if that is not a plain box. Returns whether the part is shown."""
        if self.is_hidden(part):return False
        name=self.named(part)
        self.mark(name,x,y,w,h)
        usual=css.Look({'fill':rgba(color) if color else None,'border-radius':r,**around(edge)})
        if not states:self.usually(part,usual)
        own=theme.look(name,*states)
        if not any(k in own for k in BOX):
            if draw:draw()
            elif color or edge:self.box(x,y,w,h,color,edge,r)
        else:
            # A plain box is a pixel larger than its size, because of its outline.
            x,y,w,h=map(round,(x,y,w+1,h+1))
            if w>0 and h>0:self.dress(css.Look({**usual,**own}),(name,states,str(color),str(edge),r),x,y,w,h)
        return True

    def raised(self,part,x,y,w,h,up=True):
        """A box with beveled edges."""
        color=self.bg if up else self.card
        return self.put(part,x,y,w-1,h-1,color,css.Edge(1,'outset' if up else 'inset',None),draw=lambda:self.bevel(x,y,w,h,up))

    def rule(self,x,y,w,h=1,color=None,draw=None):
        """A line between things. draw is called with its color, if it is not a plain box."""
        if self.is_hidden('.line'):return
        color=color or self.line
        self.mark(self.named('.line'),x-2,y-2,w+4,h+4)
        self.usually('.line',{'color':rgba(color)})
        own=theme.look(self.named('.line')).color
        color=theme.solid(own,self.bg) if own else color
        if draw:draw(color)
        else:self.box(x,y,w,h,color)

    def lettered(self,look,size,face=None,italic=False,bold=False):
        """The usual look of some text, and the font and size that a part's look makes of it."""
        family=face or self.usual
        heavy=family!=painter.MONO and bool(bold or family!=self.usual or self.usual_bold)
        usual=css.Look({'font-size':size,'font-family':(family,),'font-weight':heavy,'font-style':italic,'text-transform':'none'})
        if not any(k in look for k in TEXT):return usual,self.font(size,italic,face,bold),size
        full=css.Look({**usual,**look})
        if look.font_family:family=self.face(look)
        return usual,self.font_named(family,full.font_size,full.font_weight and family!=painter.MONO,bool(full.font_style)),full.font_size

    def wide(self,part,value,size):
        """How much room words() needs."""
        look=theme.look(self.named(part))
        return self.lettered(look,size)[1].measure(self.case(look,value))

    def words(self,part,x,y,value,size=15,color=None,face=None,width=None,italic=False,anchor='w',bold=False,states=()):
        """Text, which usually looks the way text() writes it."""
        if self.is_hidden(part):return
        name=self.named(part)
        look=theme.look(name,*states)
        usual,f,size=self.lettered(look,size,face,italic,bold)
        if not states:self.usually(part,{'color':rgba(color or self.fg),**usual})
        value=self.case(look,value)
        if look.color:color=theme.solid(look.color,self.bg)
        value=self.cut(value,f,width)
        if not value:return
        wide=f.measure(value)
        self.mark(name,{'w':x,'e':x-wide}.get(anchor,x-wide/2)-2,y-size*.5,wide+4,size)
        self.write(x,y,value,f,color or self.fg,anchor)

    def push(self,part,key,x,y,w,h,text,fn,bg=None,fg=None,enabled=True,size=None,states=()):
        """A button. The colors given here are its usual ones, so those in the stylesheet come first."""
        name=self.named(part)
        if not states:self.usually(part,{**({'fill':rgba(bg)} if bg else {}),**({'color':rgba(fg)} if fg else {}),**({'font-size':size} if size else {})})
        def own(*names):
            # One that is on keeps its colors until there is a rule for just that, or it would look like the rest.
            return any(item.name in names for where,rule in theme.style.sheet.entries if where.part==name and where.states==frozenset(states) and not (where.mode and theme.mode) for item in rule.items)
        if own('background','background-color','background-image'):bg=None
        if own('color'):fg=None
        self.button(key,x,y,w,h,text,fn,bg,fg,enabled,size,name,states,kept=True)

def lettering(widget,look,usual,struck=False):
    """The font of a part, as Tk takes it."""
    full=css.Look({**usual,**look})
    have=painter.installed(widget)
    face=next((n for n in full.font_family if n.casefold() in have),usual.font_family[0])
    style=' '.join(w for w,on in (('bold',full.font_weight and face!=painter.MONO),('italic',full.font_style),('overstrike',struck)) if on)
    return (face,-round(full.font_size),*([style] if style else []))

def worn(widget,part,family,size,bold,back,ink):
    """How text on a widget of its own looks: its background, color and font. The rest say how it usually does."""
    look=theme.look(part)
    if look.fill:back=theme.solid(look.fill,back)
    if look.color:ink=theme.solid(look.color,back)
    if look.fill or look.color:ink=theme.readable(str(ink),str(back))
    return back,ink,lettering(widget,look,css.Look({'font-family':(family,),'font-size':size,'font-weight':bold,'font-style':False}))

class Widgets(Parts):
    """For pages made of widgets. Those have plain colors, and borders with square corners."""
    # What the stylesheet hides, until everything has its place.
    unseen=()

    def surface(self,part,tone):
        """A Tone with the background of a part, and text that can be read on it."""
        if not self.page_area:return tone
        self.usually(part,{'fill':css.color(str(tone.bg))})
        fill=theme.look(self.named(part)).fill
        if not fill:return tone
        bg=theme.solid(fill,tone.bg)
        return tone._replace(bg=bg,fg=theme.readable(tone.fg,bg),muted=theme.readable(tone.muted,bg))

    KEEPS=('bg','fg','font','text','padx','pady','activebackground','activeforeground','highlightbackground','disabledbackground','selectcolor','insertbackground')

    def wear(self,widget,part,states=(),edge=None,sides=True,source=None,**rest):
        """Give a widget the look of a part. Returns the widget.

        edge is its usual border, source the variable its words come from, and rest is set first.
        """
        if rest:
            # Back to how it was before the stylesheet had its say.
            if hasattr(widget,'rest'):widget.configure(**widget.rest)
            widget.configure(**rest)
        if not self.page_area:return widget
        name=widget.part=self.named(part)
        kind=widget.winfo_class()
        has=set(widget.keys())
        widget.rest={k:widget.cget(k) for k in self.KEEPS if k in has}
        usual=self.looks(widget,kind)
        self.usually(part,{**usual,**(around(edge) if sides else {})},states)
        if self.is_hidden(part):self.unseen.append(widget)
        look=theme.look(name,*states)
        back=widget.cget('bg')
        hovers='hover' in css.PART[name].states.split()
        new={}
        # A frame with a Tone already has the background that surface() gave it.
        if look.fill and not (widget.winfo_class()=='Frame' and hasattr(widget,'tone')):
            back=theme.solid(look.fill,widget.master.cget('bg'))
            new.update(bg=back,disabledbackground=back,selectcolor=back)
            if not hovers:new['activebackground']=back
            if kind in ('Radiobutton','Canvas'):new['highlightbackground']=back
        if 'font-size' in usual:
            full=css.Look({**usual,**look})
            if any(k in look for k in TEXT):new['font']=self.lettering(widget,look,usual,'overstrike' in str(widget.cget('font')))
            if look.color or look.fill:
                ink=theme.readable(theme.solid(full.color,back),str(back))
                new.update(fg=ink,insertbackground=ink)
                if not hovers:new['activeforeground']=ink
            if look.text_transform in ('uppercase','lowercase'):self.letters(widget,look.text_transform,new,source)
        if hovers:
            hot=theme.look(name,*states,'hover')
            warm=widget.cget('activebackground')
            if hot.fill and hot.fill!=look.fill:warm=new['activebackground']=theme.solid(hot.fill,back)
            ink=theme.solid(hot.color,warm) if hot.color and hot.color!=look.color else widget.cget('activeforeground')
            if hot.color!=look.color or hot.fill!=look.fill:new['activeforeground']=theme.readable(ink,str(warm))
        widget.configure(**{k:v for k,v in new.items() if k in has})
        if sides:self.trim(widget,look,back)
        return widget

    def lettering(self,widget,look,usual,struck=False):return lettering(widget,look,usual,struck)

    def tell(self,widget,words):
        """Change what a widget says, in the letters its part has."""
        widget.configure(text=getattr(widget,'case',str)(words))

    def wear_field(self,box,entry,inside=None,edge=None,states=(),ring=False):
        """Give a text field its look. box is what has its border. With ring, or something inside it, its background is that border."""
        self.wear(entry,'.field',states,sides=False)
        if not self.page_area:return
        self.usually('.field',around(edge),() if not states else states)
        look=theme.look(entry.part,*states)
        back=entry.cget('bg')
        if entry.winfo_class()=='Entry':entry.configure(disabledbackground=back)
        if inside:inside.configure(bg=back)
        if not (inside or ring) or any(b in look for b in BORDERS):box.configure(bg=back)
        self.trim(box,look,back,entry)

    def looks(self,widget,kind):
        """How a widget looks now."""
        look=css.Look({'fill':css.color(str(widget.cget('bg')))})
        font=widget.tk.splitlist(widget.cget('font')) if kind not in ('Frame','Canvas') else ()
        if len(font)<2:return look
        style=' '.join(font[2:])
        look.update({'color':css.color(str(widget.cget('fg'))),'font-family':(font[0],),'font-size':abs(int(font[1])),'font-weight':'bold' in style,'font-style':'italic' in style,'text-transform':'none'})
        return look

    def letters(self,widget,case,new,source):
        """Upper or lower case, also for words that change by themselves."""
        def change(words):return words.upper() if case=='uppercase' else words.lower()
        if not source:
            widget.case=change
            if 'text' in widget.keys():new['text']=change(widget.cget('text'))
            return
        shown=widget.shown=tk.StringVar(widget)
        def follow(*args):shown.set(change(source.get()))
        follow()
        trace=source.trace_add('write',follow)
        widget.bind('<Destroy>',lambda e:source.trace_remove('write',trace),add='+')
        new['textvariable']=shown

    def trim(self,widget,look,back,focus=None):
        """A border of any width, in place of the usual one. Made of frames beside the widget, like Kit.edge().

        They change color with the keyboard focus, which may be on something inside the widget.
        """
        for side in getattr(widget,'trims',()):side.destroy()
        widget.trims=[]
        if not any(b in look for b in BORDERS):return
        for rim in getattr(widget,'rims',()):rim.place_forget()
        kind=widget.winfo_class()
        if kind in ('Frame','Entry','Menubutton','Text','Canvas'):widget.configure(highlightbackground=back)
        elif kind=='Labelframe':widget.configure(relief='flat')
        edges=[look.get(b) or css.NONE for b in BORDERS]
        light,dark=theme.edges(self.app.dark.get())
        for at,edge in enumerate(edges):
            n=edge.width
            if not n:continue
            if edge.style in ('outset','inset'):color=light if (at in (0,3))==(edge.style=='outset') else dark
            else:color=theme.solid(edge.color or look.color or css.color(theme.token('--text')),back)
            side=tk.Frame(widget.master,bg=color)
            side.color=color
            side.place(in_=widget,bordermode='outside',**(dict(relwidth=1,height=n),dict(relx=1,x=-n,width=n,relheight=1),dict(rely=1,y=-n,relwidth=1,height=n),dict(width=n,relheight=1))[at])
            widget.trims.append(side)
        # Wide borders would cover the words.
        for pad,wide in (('pady',max(edges[0].width,edges[2].width)),('padx',max(edges[1].width,edges[3].width))):
            if wide>2 and pad in widget.keys():widget.configure(**{pad:int(str(widget.cget(pad)))+wide-2})
        if (focus or kind in ('Button','Entry','Menubutton','Text')) and not hasattr(widget,'focused'):
            def turn(on):
                for side in widget.trims:side.configure(bg=theme.token('--accent') if on else side.color)
            widget.focused=turn
            (focus or widget).bind('<FocusIn>',lambda e:turn(True),add='+')
            (focus or widget).bind('<FocusOut>',lambda e:turn(False),add='+')

    def sweep(self):
        """Take out what the stylesheet hides, now that everything has its place."""
        for widget in self.unseen:
            for side in getattr(widget,'trims',()):side.destroy()
            if widget.winfo_manager()=='pack':widget.pack_forget()
            elif widget.winfo_manager()=='grid':widget.grid_remove()
        self.unseen=[]
