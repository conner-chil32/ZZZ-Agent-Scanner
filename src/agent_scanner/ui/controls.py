"""Form controls drawn to match the dashboard styles."""
import tkinter as tk
from collections import namedtuple

from PIL import Image, ImageDraw, ImageFont, ImageTk

from agent_scanner.ui.lettering import FONT_DIR
from agent_scanner.ui.painter import BLACK, CREAM, MONO, ORANGE, PINK, RED, SANS

# Colors of the surface a control sits on. field is behind text you can edit.
Tone=namedtuple('Tone','bg fg muted line field accent ink')

class Kit:
    """Shared pieces for pages built from widgets. Needs self.focusable, self.pop, self.night and self.wheel."""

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
        return b

    def outline(self,widget,edge,tone):
        """Show keyboard focus on the frame around a widget that cannot show its own."""
        rest=edge.cget('bg')
        widget.bind('<FocusIn>',lambda e:edge.configure(bg=tone.fg),add='+')
        widget.bind('<FocusOut>',lambda e:edge.configure(bg=rest),add='+')

    def field(self,t):
        return dict(relief='flat',bd=0,bg=t.field,fg=t.fg,insertbackground=t.fg,disabledbackground=t.bg,disabledforeground=t.muted,
                    highlightthickness=1,highlightbackground=t.line,highlightcolor=t.accent,font=(MONO,-15))

    def bind_wheel(self,widget):
        widget.bind('<MouseWheel>',self.wheel)
        for child in widget.winfo_children():self.bind_wheel(child)

class Toggle(tk.Canvas):
    """An on/off switch for a BooleanVar. Click it, or press Space or Enter."""
    W,H=44,24

    def __init__(self,parent,variable,command,tone,design):
        super().__init__(parent,width=self.W,height=self.H,bg=tone.bg,highlightthickness=2,highlightbackground=tone.bg,
                         highlightcolor=tone.fg,bd=0,takefocus=1,cursor='hand2')
        self.variable=variable
        self.command=command
        self.tone=tone
        self.round=design=='Random Play'
        self.hollow=design in ('Night Signal','Olive Drab')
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

def lettering(size):
    return ImageFont.truetype(str(FONT_DIR/'BarlowCondensed_700Bold_Italic.ttf'),size)

def cover(name,w,h,tape):
    """A small picture of a dashboard style. As a tape, it carries the style's name."""
    n=2
    w,h=w*n,h*n
    colors={'Cover Story':(RED,'#ffffff'),'Random Play':(ORANGE,BLACK),'Night Signal':('#70f8eb','#091418'),'Olive Drab':('#4c5844','#ffffff')}
    if tape:
        im=Image.new('RGB',(w,h),colors[name][0])
        pen=ImageDraw.Draw(im)
        pen.rectangle((0,0,10*n,h),fill=BLACK)
        pen.multiline_text((20*n,8*n),name.upper().replace(' ','\n'),fill=colors[name][1],font=lettering(28*n),spacing=0)
    elif name=='Cover Story':
        im=Image.new('RGB',(w,h),'#e7dfcf')
        pen=ImageDraw.Draw(im)
        pen.polygon((0,h*.72,w,h*.1,w,h,0,h),fill='#19181c')
        pen.polygon((0,h*.72,w,h*.1,w,h*.42,0,h*1.04),fill=RED)
    elif name=='Random Play':
        im=Image.new('RGB',(w,h),CREAM)
        pen=ImageDraw.Draw(im)
        pen.rectangle((0,0,w,h//3),fill=PINK)
        pen.rectangle((0,h//3,w,2*h//3),fill=ORANGE)
    elif name=='Olive Drab':
        im=Image.new('RGB',(w,h),'#4c5844')
        pen=ImageDraw.Draw(im)
        pen.rectangle((8*n,16*n,w-8*n,h),fill='#3e4637',outline='#8b957f',width=n)
        for i,y in enumerate(range(24*n,h,11*n)):
            if i==1:pen.rectangle((9*n,y-3*n,w-9*n,y+6*n),fill='#282e22')
            pen.rectangle((14*n,y,14*n+w*(.3,.42,.26,.36)[i%4],y+3*n),fill='#dccb5c' if i%5==0 else '#c3cbb8')
    else:
        im=Image.new('RGB',(w,h),'#102329')
        pen=ImageDraw.Draw(im)
        for x in range(0,w,16*n):pen.line((x,0,x,h),'#25464e',n)
        for y in range(0,h,16*n):pen.line((0,y,w,y),'#25464e',n)
        pen.line((0,h*.6,w*.4,h*.6,w*.47,h*.25,w*.55,h*.8,w*.61,h*.6,w,h*.6),'#70f8eb',2*n)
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
