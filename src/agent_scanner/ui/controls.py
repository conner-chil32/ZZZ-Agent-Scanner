"""Form controls drawn to match the dashboard styles."""
import tkinter as tk
from collections import namedtuple

from PIL import Image, ImageDraw, ImageFont, ImageTk

from agent_scanner.ui import boxes, css, layouts, styles, theme
from agent_scanner.ui.lettering import FONT_DIR
from agent_scanner.ui.painter import BLACK, CREAM, MONO, ORANGE, PINK, PLAIN, RED, SANS

# Colors of the surface a control sits on. field is behind text you can edit.
Tone=namedtuple('Tone','bg fg muted line field accent ink')

def tone(bg,fg,muted,line,field,accent,ink):
    """A Tone from a style's fixed colors, in the colors of the style in use."""
    bg,fg,muted,line,field,accent,ink=map(theme.tint,(bg,fg,muted,line,field,accent,ink))
    return Tone(bg,theme.readable(fg,bg),theme.readable(muted,bg),line,field,accent,theme.readable(ink,accent))

class Kit:
    """Shared pieces for pages built from widgets. Needs self.focusable, self.pop, self.night and self.wheel."""
    # Olive Drab: raised buttons and sunken fields, in its own font.
    plain=False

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
        if self.plain:
            b.configure(highlightthickness=1,bg=t.bg,activebackground=t.line,activeforeground=t.fg,anchor='w',padx=9,pady=4,font=(PLAIN,-13))
            self.edge(b,t)
        return b

    def edge(self,widget,t,up=True,focus=None):
        """One pixel edges for a raised or sunken widget. They turn yellow with keyboard focus. Tk's own are black on Windows."""
        light,dark=theme.edges(self.app.dark.get())[::1 if up else -1]
        # Beside the widget, not in it: Windows paints a button over its children.
        sides=[(tk.Frame(widget.master,bg=color),color) for color in (light,light,dark,dark)]
        for (side,_),place in zip(sides,(dict(relwidth=1,height=1),dict(relheight=1,width=1),dict(rely=1,y=-1,relwidth=1,height=1),dict(relx=1,x=-1,relheight=1,width=1))):
            side.place(in_=widget,bordermode='outside',**place)
        def color(on):
            for side,rest in sides:side.configure(bg=t.accent if on else rest)
        focus=focus or widget
        focus.bind('<FocusIn>',lambda e:color(True),add='+')
        focus.bind('<FocusOut>',lambda e:color(False),add='+')

    def page_sides(self,foot):
        """The sides of Olive Drab's page under the open tab, down to the last line of the window. The header draws its top."""
        light,dark=theme.edges(self.app.dark.get())
        sides=[]
        for color,place in ((light,dict(x=12,y=0,width=1,relheight=1,height=-foot)),(dark,dict(relx=1,x=-13,y=0,width=1,relheight=1,height=-foot)),
                            (dark,dict(x=12,rely=1,y=-foot,relwidth=1,width=-24,height=1))):
            sides.append(tk.Frame(self.win,bg=color))
            sides[-1].place(**place)
        return sides

    def outline(self,widget,edge,tone):
        """Show keyboard focus on the frame around a widget that cannot show its own."""
        rest=edge.cget('bg')
        widget.bind('<FocusIn>',lambda e:edge.configure(bg=tone.fg),add='+')
        widget.bind('<FocusOut>',lambda e:edge.configure(bg=rest),add='+')

    def field(self,t):
        return dict(relief='flat',bd=0,bg=t.field,fg=t.fg,insertbackground=t.fg,disabledbackground=t.bg,disabledforeground=t.muted,
                    highlightthickness=1,highlightbackground=t.field if self.plain else t.line,highlightcolor=t.accent,font=(PLAIN,-13) if self.plain else (MONO,-15))

    def bind_wheel(self,widget):
        widget.bind('<MouseWheel>',self.wheel)
        for child in widget.winfo_children():self.bind_wheel(child)

class Toggle(tk.Canvas):
    """An on/off switch for a BooleanVar. Click it, or press Space or Enter."""
    W,H=44,24

    def __init__(self,parent,variable,command,tone,design):
        # Olive Drab has checkboxes instead.
        self.box=design=='Olive Drab'
        if self.box:self.W=self.H=15
        self.words=None
        super().__init__(parent,width=self.W,height=self.H,bg=tone.bg,highlightthickness=2,highlightbackground=tone.bg,
                         highlightcolor=tone.fg,bd=0,takefocus=1,cursor='hand2')
        self.variable=variable
        self.command=command
        self.tone=tone
        self.round=design=='Random Play'
        self.hollow=design=='Night Signal'
        self.enabled=True
        for key in ('<Button-1>','<space>','<Return>'):self.bind(key,self.flip)
        self.trace=variable.trace_add('write',lambda *a:self.draw())
        self.bind('<Destroy>',lambda e:variable.trace_remove('write',self.trace))
        self.draw()

    def flip(self,event=None):
        if self.enabled:
            self.focus_set()
            self.variable.set(not self.variable.get())
            self.command()
        return 'break'

    def enable(self,on):
        self.enabled=on
        self.configure(cursor='hand2' if on else '')
        self.draw()

    def draw(self):
        t,on=self.tone,self.variable.get()
        if self.box:
            self.tick(t,on)
            return
        n=4
        w,h=self.W*n,self.H*n
        im=Image.new('RGB',(w,h),t.bg)
        pen=ImageDraw.Draw(im)
        color=(t.accent if on else t.muted) if self.enabled else t.line
        r=h//2 if self.round else 0
        if self.hollow:pen.rectangle((n,n,w-n-1,h-n-1),outline=color,width=n)
        else:pen.rounded_rectangle((0,0,w-1,h-1),r,fill=color if on or not self.enabled else t.line)
        gap=5*n
        size=h-2*gap
        x=w-gap-size if on else gap
        knob=color if self.hollow else (t.ink if on and self.enabled else t.muted)
        pen.rounded_rectangle((x,gap,x+size-1,h-gap-1),size//2 if self.round else 0,fill=knob)
        self.photo=ImageTk.PhotoImage(im.resize((self.W,self.H),Image.Resampling.LANCZOS),master=self)
        self.delete('all')
        self.create_image(2,2,image=self.photo,anchor='nw')

    def tick(self,t,on):
        self.delete('all')
        self.create_rectangle(2,2,17,17,fill=t.field,outline='')
        dark=self.enabled and t.muted or t.line
        self.create_line(2,16,2,2,17,2,fill=t.line)
        self.create_line(2,16,16,16,16,1,fill=dark)
        color=t.accent if self.enabled else t.muted
        if on:self.create_line(5,8,8,12,14,5,fill=color,width=2)
        if self.words:self.words.configure(fg=t.muted if not self.enabled else t.accent if on else t.fg)

def lettering(size):
    return ImageFont.truetype(str(FONT_DIR/'BarlowCondensed_700Bold_Italic.ttf'),size)

def cover(key,w,h,tape):
    """A small picture of a dashboard style. As a tape, it carries the style's name."""
    style=styles.find(key) or styles.BUILT_IN[theme.DEFAULT]
    with theme.using(style):return sketch(style,w,h) if style.id and not tape else draw_cover(style.design,style.name,w,h,tape)

def sketch(style,w,h):
    """A custom style's dashboard, as blocks in its own colors."""
    n=2
    w,h=w*n,h*n
    bg,card,fg,_,line,accent=theme.palette(style.design,True)
    im=(theme.wall((w,h),bg) or Image.new('RGB',(w,h),bg)).convert('RGBA')
    def part(name,x,y,u,v,*states):
        look=theme.look(name,*states)
        # Rounded corners and borders shrink with the picture.
        look=css.Look({**look,'border-radius':(look.border_radius or 0)//4,**{'border-'+s:css.NONE for s in css.AROUND}})
        box=boxes.paint(look,max(1,round(u)),max(1,round(v)),theme.edges(True),style.picture)
        im.alpha_composite(box,(max(0,round(x)),max(0,round(y))))
    pen=ImageDraw.Draw(im)
    head=h*.16
    part('.top',0,0,w,head)
    title=theme.look('.title')
    pen.rectangle((8*n,head*.35,w*.34,head*.7),theme.solid(title.color))
    pen.rectangle((w-26*n,head*.4,w-8*n,head*.65),accent)
    grid=theme.look('.dashboard').grid_template
    gap=4*n
    rows=layouts.share(grid.rows,h-head-10*n,gap,[h*.16]*len(grid.rows))
    columns=layouts.share([('%',.3) if s[0]=='clamp' else s for s in grid.columns],w-16*n,gap,[0]*len(grid.columns))
    for name,(r,c,deep,wide) in grid.areas.items():
        x,y=8*n+sum(columns[:c])+gap*c,head+5*n+sum(rows[:r])+gap*r
        u,v=sum(columns[c:c+wide])+gap*(wide-1),sum(rows[r:r+deep])+gap*(deep-1)
        if name=='headline':
            pen.rectangle((x,y+v*.2,x+u*.45,y+v*.7),fg)
            continue
        part('.'+name,x,y,u,v)
        if name=='poster':continue
        for i in range(int(v//(9*n))):
            part('.agent',x+2*n,y+2*n+i*9*n,u-4*n,7*n,*(('picked',) if i==1 else ()))
            pen.rectangle((x+5*n,y+4*n+i*9*n,x+5*n+u*(.4,.55,.34,.48)[i%4],y+6*n+i*9*n),theme.solid(theme.look('.agent .name').color))
    return im.convert('RGB').resize((w//n,h//n),Image.Resampling.LANCZOS)

def draw_cover(name,title,w,h,tape):
    n=2
    w,h=w*n,h*n
    bg,card,_,muted,line,accent=theme.palette(name,True)
    colors={'Cover Story':(theme.tint(RED),'#ffffff'),'Random Play':(theme.tint(ORANGE),BLACK),'Night Signal':(accent,bg),'Olive Drab':(bg,'#ffffff')}
    if tape:
        im=Image.new('RGB',(w,h),colors[name][0])
        pen=theme.Ink(im)
        pen.rectangle((0,0,10*n,h),fill=BLACK)
        words=title.upper().split()
        if len(words)>2:words=[words[0],' '.join(words[1:])]
        # A narrow shelf needs smaller lettering.
        size=next((s for s in range(28,12,-1) if max(lettering(s*n).getlength(word) for word in words)<=w-24*n),12)
        while len(words)>1 and lettering(size*n).getlength(words[-1])>w-24*n:words[-1]=words[-1][:-2].rstrip()+'…'
        pen.multiline_text(((20 if size==28 else 15)*n,(8+28-size)*n),'\n'.join(words),fill=colors[name][1],font=lettering(size*n),spacing=0)
    elif name=='Cover Story':
        im=Image.new('RGB',(w,h),theme.tint('#e7dfcf'))
        pen=theme.Ink(im)
        pen.polygon((0,h*.72,w,h*.1,w,h,0,h),fill='#19181c')
        pen.polygon((0,h*.72,w,h*.1,w,h*.42,0,h*1.04),fill=RED)
    elif name=='Random Play':
        im=Image.new('RGB',(w,h),theme.tint(CREAM))
        pen=theme.Ink(im)
        pen.rectangle((0,0,w,h//3),fill=PINK)
        pen.rectangle((0,h//3,w,2*h//3),fill=ORANGE)
    elif name=='Olive Drab':
        light,dark=theme.edges(True)
        im=Image.new('RGB',(w,h),bg)
        pen=theme.Ink(im)
        pen.rectangle((8*n,16*n,w-8*n,h),fill=card,outline=light,width=n)
        for i,y in enumerate(range(24*n,h,11*n)):
            if i==1:pen.rectangle((9*n,y-3*n,w-9*n,y+6*n),fill=dark)
            pen.rectangle((14*n,y,14*n+w*(.3,.42,.26,.36)[i%4],y+3*n),fill=accent if i%5==0 else muted)
    else:
        im=Image.new('RGB',(w,h),card)
        pen=theme.Ink(im)
        for x in range(0,w,16*n):pen.line((x,0,x,h),line,n)
        for y in range(0,h,16*n):pen.line((0,y,w,y),line,n)
        pen.line((0,h*.6,w*.4,h*.6,w*.47,h*.25,w*.55,h*.8,w*.61,h*.6,w,h*.6),accent,2*n)
    return im.resize((w//n,h//n),Image.Resampling.LANCZOS)

def barcode(w,h,bg):
    """Decoration only. It is the same for everyone and holds no account details."""
    im=Image.new('RGB',(w,h),bg)
    pen=ImageDraw.Draw(im)
    x=i=0
    while x<w:
        bar=(2,1,3,1,4,2,1,2)[i%8]
        pen.rectangle((x,0,min(w,x+bar)-1,h),fill=BLACK)
        x+=bar+(2,3,2,1,3)[i%5]
        i+=1
    return im
