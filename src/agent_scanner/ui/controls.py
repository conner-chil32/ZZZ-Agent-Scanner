"""Form controls drawn to match the dashboard styles."""
import tkinter as tk
from collections import namedtuple
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageTk

from agent_scanner.ui import boxes, css, layouts, pegs, portraits, scenery, styles, theme
from agent_scanner.ui.lettering import FONT_DIR
from agent_scanner.ui.pages import Widgets
from agent_scanner.ui.painter import BLACK, CREAM, MONO, ORANGE, PINK, PLAIN, RED, SANS

# Colors of the surface a control sits on. field is behind text you can edit.
Tone=namedtuple('Tone','bg fg muted line field accent ink')

def tone(bg,fg,muted,line,field,accent,ink):
    """A Tone from a style's fixed colors, in the colors of the style in use."""
    bg,fg,muted,line,field,accent,ink=map(theme.tint,(bg,fg,muted,line,field,accent,ink))
    return Tone(bg,theme.readable(fg,bg),theme.readable(muted,bg),line,field,accent,theme.readable(ink,accent))

class Kit(Widgets):
    """Shared pieces for pages built from widgets. Needs self.focusable, self.pop, self.night and self.wheel."""
    # Olive Drab: raised buttons and sunken fields, in its own font.
    plain=False

    def frame(self,parent,tone,**options):
        frame=tk.Frame(parent,bg=tone.bg,**options)
        frame.tone=tone
        return frame

    def rule(self,parent):
        line=tk.Frame(parent,bg=parent.tone.line,height=1)
        line.pack(fill='x')
        self.wear_line(line)

    def wear_line(self,line,usual=True):
        """Give a line its look. usual is False for one that is not the color the others are."""
        if not self.page_area:return
        line.part=self.named('.line')
        color=line.cget('bg')
        if usual:self.usually('.line',{'color':css.color(str(color))})
        own=theme.look(line.part).color
        if own:line.configure(bg=theme.solid(own,line.master.cget('bg')))
        if self.is_hidden('.line'):self.unseen.append(line)

    def heading(self,parent,text):
        font=(MONO,-15) if self.night else (SANS,-16,'bold italic')
        first=not parent.winfo_children()
        label=tk.Label(parent,text=text,bg=parent.tone.bg,fg=parent.tone.accent,font=font)
        label.pack(anchor='w',pady=(0 if first else 8,0))
        self.wear(label,'h3')

    def text(self,parent,text='',small=False,part='',**options):
        label=tk.Label(parent,text=text,bg=parent.tone.bg,fg=parent.tone.muted if small else parent.tone.fg,justify='left',anchor='w',
                       **{'font':(SANS,-12 if small else -14,'bold'),**options})
        return self.wear(label,part or ('.note' if small else '.name'),source=options.get('textvariable'))

    def push(self,parent,key,text,command,part='.button',**more):
        """A button. more is for the ones that differ from the rest."""
        t=parent.tone
        b=self.focusable[key]=tk.Button(parent,text=text,command=command,relief='flat',bd=0,padx=12,pady=4,cursor='hand2',bg=t.line,fg=t.fg,
            activebackground=t.accent,activeforeground=t.ink,disabledforeground=t.muted,highlightthickness=2,highlightbackground=t.bg,highlightcolor=t.fg,
            font=(SANS,-13,'bold italic' if self.pop else 'bold'))
        if self.plain:
            b.configure(highlightthickness=1,bg=t.bg,activebackground=t.line,activeforeground=t.fg,anchor='w',padx=9,pady=4,font=(PLAIN,-13))
            self.edge(b,t)
        b.configure(**more)
        return self.wear(b,part,edge=css.Edge(1,'outset',None) if self.plain else None)

    def edge(self,widget,t,up=True,focus=None):
        """One pixel edges for a raised or sunken widget. They turn yellow with keyboard focus. Tk's own are black on Windows."""
        light,dark=theme.edges(self.app.dark.get())[::1 if up else -1]
        # Beside the widget, not in it: Windows paints a button over its children.
        sides=[(tk.Frame(widget.master,bg=color),color) for color in (light,light,dark,dark)]
        widget.rims=[side for side,_ in sides]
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

    def switch_tone(self,t):
        """The Tone for a Toggle, with the color it has while it is on."""
        if not self.page_area:return t
        self.usually('.switch',{'color':css.color(str(t.accent))})
        own=theme.look(self.named('.switch')).color
        if not own:return t
        color=theme.solid(own,t.bg)
        return t._replace(accent=color,ink=theme.readable(t.ink,color))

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
        if design=='The Stage':self.W,self.H=46,26
        self.pegged=design=='The Lineup'
        if self.pegged:self.W,self.H=68,50
        self.words=None
        super().__init__(parent,width=self.W,height=self.H,bg=tone.bg,highlightthickness=2,highlightbackground=tone.bg,
                         highlightcolor=tone.fg,bd=0,takefocus=1,cursor='hand2')
        self.variable=variable
        self.command=command
        self.tone=tone
        self.round=design=='Random Play'
        self.hollow=design=='Night Signal'
        self.thread=design=='Wanted'
        self.starry=design=='The Stage'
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
        if self.pegged:
            self.tag(t,on)
            return
        n=4
        w,h=self.W*n,self.H*n
        im=Image.new('RGB',(w,h),t.bg)
        pen=ImageDraw.Draw(im)
        color=(t.accent if on else t.muted) if self.enabled else t.line
        r=h//2 if self.round else 0
        if self.thread:
            # A pin at one end of a thread.
            x,y,r=(w-9*n if on else 9*n),h//2,7*n
            pen.line((3*n,y,w-3*n,y),color,2*n)
            for a in (4*n,w-4*n):pen.ellipse((a-2*n,y-2*n,a+2*n,y+2*n),color)
            pen.ellipse((x-r,y-r,x+r,y+r),color)
            pen.ellipse((x-r*.55,y-r*.6,x,y-r*.05),scenery.mix('#ffffff',str(color),.6))
            self.place_photo(im)
            return
        if self.starry:
            # A moon that goes across.
            pen.rounded_rectangle((n//2,n//2,w-n//2-1,h-n//2-1),h//2,color if on else t.field,color,round(1.5*n))
            x=w-13*n if on else 13*n
            r=10*n if on else 9*n
            pen.ellipse((x-r,h/2-r,x+r,h/2+r),t.ink if on and self.enabled else color if not on else t.muted)
            self.place_photo(im)
            return
        if self.hollow:pen.rectangle((n,n,w-n-1,h-n-1),outline=color,width=n)
        else:pen.rounded_rectangle((0,0,w-1,h-1),r,fill=color if on or not self.enabled else t.line)
        gap=5*n
        size=h-2*gap
        x=w-gap-size if on else gap
        knob=color if self.hollow else (t.ink if on and self.enabled else t.muted)
        pen.rounded_rectangle((x,gap,x+size-1,h-gap-1),size//2 if self.round else 0,fill=knob)
        self.place_photo(im)

    def tag(self,t,on):
        """A small tag on a peg that says what it is."""
        n=4
        lit,deep,paper=(theme.token(x) for x in ('--lit','--depth','--photo'))
        # A color from the stylesheet takes the place of the agent's.
        top,bottom=(pegs.warm(lit,deep),deep) if str(t.accent)==str(theme.readable(deep,paper)) else (t.accent,t.accent)
        size=52*n,30*n
        tile=pegs.hot(*size,'#ffffff',str(top),str(bottom),2*n) if on else Image.new('RGBA',size,scenery.rgb(t.line)+(255,))
        ink=theme.readable('#ffffff',str(bottom)) if on else str(t.muted)
        ImageDraw.Draw(tile).text((size[0]/2,size[1]/2+n),'On' if on else 'Off',str(ink),ImageFont.truetype(str(FONT_DIR/'Montserrat_700Bold.ttf'),13*n),anchor='mm')
        art,pad=pegs.pinned(tile,-3 if on else 2,deep,n,share=.3)
        if not self.enabled:art.putalpha(art.getchannel('A').point(lambda v:v*2//5))
        im=Image.new('RGBA',(self.W*n,self.H*n),scenery.rgb(t.bg)+(255,))
        # Its shadow may end at the edge.
        x,y=5*n-pad,9*n-pad
        layer=Image.new('RGBA',im.size)
        layer.paste(art,(x,y))
        im.alpha_composite(layer)
        self.place_photo(im.convert('RGB'))

    def place_photo(self,im):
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

def cover(key,w,h):
    """A small picture of a dashboard style."""
    style=styles.find(key) or styles.BUILT_IN[theme.DEFAULT]
    with theme.using(style):return sketch(style,w,h) if (style.id or style.name!=style.design) else draw_cover(style.design,w,h)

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

def draw_cover(name,w,h):
    n=2
    w,h=w*n,h*n
    bg,card,_,muted,line,accent=theme.palette(name,True)
    if name in ('Wanted','Step Out','The Lineup'):
        im=theme.wall((w,h),bg).convert('RGBA')
        pen=ImageDraw.Draw(im)
        lit,photo=(theme.token(n) for n in ('--lit','--photo'))
        if name=='Wanted':
            for i in range(-1,int(w//(24*n))+1):
                x=(8+i*24)*n
                pen.rectangle((x,10*n,x+19*n,10*n+h*.42),str(card),accent if i==1 else line,n)
            strip=scenery.torn(w//n,round(h/n*.36),theme.token('--poster')).resize((w,round(h*.36)))
            im.alpha_composite(strip,(0,h-strip.height))
        elif name=='Step Out':
            middle=w*.62
            for i in range(-9,8):
                if i in (0,1):continue
                tall=h*max(.28,.62-.05*abs(i-.5))
                x=middle+(i-.5)*13*n
                push=tall*.16
                pen.polygon((x+push,h-tall,x+push+10*n,h-tall,x+10*n,h,x,h),theme.token('--depth'))
                pen.rectangle((x,h-3*n,x+10*n,h),lit)
            x=middle-9*n
            pen.polygon((x+h*.12,h*.25,x+h*.12+24*n,h*.25,x+24*n,h,x,h),lit,photo)
        else:
            for j in range(2):
                top=h*(.14+.44*j)
                spots=[(w*(i/20),top+h*.1*(1-(i/10-1)**2)) for i in range(21)]
                pen.line(spots,lit,n)
                for i in range(1+j,20,3):
                    x,y=spots[i]
                    pen.rectangle((x-6*n,y,x+6*n,y+h*.3),photo)
                    pen.rectangle((x-5*n,y+n,x+5*n,y+h*.2),theme.token('--depth'))
        im=im.convert('RGB')
    elif name=='The Stage':im=starry_cover(w,h,bg,line,accent)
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

@lru_cache(2)
def stand_in(tall):
    """Someone to stand on the small picture of The Stage."""
    im=portraits.load(portraits.FIGURES['kafka'])
    im=im.crop(im.getbbox())
    return im.resize((round(im.width*tall/im.height),round(tall)),Image.Resampling.LANCZOS)

def starry_cover(w,h,bg,line,accent):
    im=theme.wall((w,h),bg).convert('RGBA')
    pen=ImageDraw.Draw(im)
    k=w/1310
    face=css.color(theme.token('--face') or str(line))
    for i in range(20):
        x,y=(60+i%4*72)*k,(190+i//4*100)*k
        if y+30*k<h:pen.ellipse((x-27*k,y-27*k,x+27*k,y+27*k),face,css.color(str(accent if i==5 else line)),max(1,round(3*k)))
    cx,cy=w/2,h-130*k
    for rx,ry in ((280,46),(420,68)):pen.ellipse((cx-rx*k,cy-ry*k,cx+rx*k,cy+ry*k),None,css.color(theme.token('--rim')),max(1,round((5 if rx<300 else 2)*k)))
    who=stand_in(h*.74)
    im.alpha_composite(who,(round(cx-who.width/2),max(0,round(cy+8*k-who.height))))
    pen.rounded_rectangle((w-290*k,h*.26,w-90*k,h*.26+34*k),8*k,css.color(theme.token('--text')))
    for i in range(4):pen.rectangle((w-290*k,h*(.4+i*.07),w-(40+i%2*50)*k,h*(.4+i*.07)+5*k),css.color(str(line)))
    pen.rounded_rectangle((w-290*k,h*.72,w-30*k,h*.72+56*k),28*k,css.color(theme.token('--go') or str(accent)))
    return im.convert('RGB')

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
