"""Custom title strip for the scanner's main window."""
import sys
import tkinter as tk

from PIL import Image, ImageFont, ImageTk

from agent_scanner.ui import boxes, lettering, problem_report, theme

HEIGHT = 34
# Width of the button for reporting a bug.
REPORT = 112

class Art:
    """The title bar as pictures, in the style in use. The Style Editor shows the same ones."""

    def __init__(self,size=(1,1)):
        look=self.look=theme.look('.titlebar')
        # The art along the bar, and the shape of its buttons.
        self.kind=look.get('--layout')
        dark=theme.mode
        self.bg,_,_,_,self.line,self.accent=theme.palette(theme.style.design,dark)
        if look.fill:self.bg=theme.solid(look.fill,self.bg)
        self.fg=theme.readable(theme.solid(look.color),self.bg)
        self.accent=theme.readable(self.accent,self.bg)
        self.cover,self.label,self.first,self.second=(theme.Fixed(theme.token(n)) for n in ('--cover','--label','--first','--second'))
        self.edges=theme.edges(dark)
        # Where the app's name goes, and its color.
        self.words=(38,17,self.fg) if self.kind=='plain' else (28,23,self.accent) if self.kind=='pills' else None
        # The pills are on whatever is behind the page.
        self.size=size
        self.wall=theme.wall(size,theme.palette(theme.style.design,dark)[0]) if self.kind=='pills' else None

    def pill(self,end,w,left,hot):
        """A round button on the sky, as (picture, pen). end is how far it is from the right, and left where the pill starts."""
        n=3
        x=self.size[0]-end
        back=self.wall.crop((x,0,x+w,HEIGHT)) if self.wall else Image.new('RGB',(w,HEIGHT),self.bg)
        im=back.resize((w*n,HEIGHT*n),Image.Resampling.BICUBIC)
        pen=theme.Ink(im)
        look=theme.look('.button','hover') if hot else theme.look('.button')
        fill=theme.solid(look.fill,self.bg) if look.fill else self.line
        pen.rounded_rectangle((left*n,4*n,(w-4)*n,32*n),14*n,fill,self.accent if hot else self.line,n)
        return im,pen,theme.readable(theme.solid(look.color,fill),fill)

    def icon(self,index,hot):
        if self.kind=='pills':
            im,pen,ink=self.pill(48*(index+1),48,4,hot)
            if index:pen.line((66,54,78,54),ink,5)
            else:
                for y in (-1,1):pen.line((60,54-12*y,84,54+12*y),ink,5)
            return im.resize((48,34),Image.Resampling.LANCZOS)
        im=Image.new('RGB',(144,102),self.bg)
        pen=theme.Ink(im)
        fill=self.line
        ink=self.fg
        if hot:
            fill,ink=(self.accent,self.bg) if index else (theme.shade('--cover','#c51c33','#d71a39'),'white')
        if self.kind=='slashes':
            if not hot:fill,ink=(self.fg,self.bg) if index else (self.cover,'white')
            ink=theme.readable(ink if index else '#ffffff',theme.tint(fill))
            pen.polygon([(21,15),(143,15),(122,87),(0,87)],fill)
        elif self.kind=='tape':
            if not hot:fill,ink=(self.label if index else self.first,theme.shade('--deck','#101012','#19151a'))
            pen.rounded_rectangle((10,14,133,88),36,fill)
        elif self.kind in ('thread','slats','pegs'):
            if not hot:fill=self.bg
            if self.kind=='slats':pen.polygon([(24,12),(140,12),(122,90),(6,90)],fill,None if hot else self.line)
            elif self.kind=='pegs':
                pen.rectangle((16,20,128,90),fill,None if hot else self.line,3)
                pen.rectangle((64,6,80,32),self.accent)
            else:pen.rectangle((14,15,130,87),fill,None if hot else self.line,3)
        elif self.kind=='plain':
            if not hot:fill=self.bg
            pen.rectangle((39,18,107,86),fill,self.edges[1],3)
            pen.line((39,86,39,18,107,18),self.edges[0],3)
        else:
            if not hot:fill,ink=self.bg,self.accent
            pen.line([(14,38),(14,17),(36,17),(36,20)],ink,4)
            pen.line([(130,64),(130,85),(108,85)],ink,4)
            if hot:pen.rectangle((8,11,136,91),fill)
        if index:pen.line((53,59,91,59),ink,7)
        else:
            for y in (35,67):pen.line((56,y,88,102-y),ink,7)
        if self.kind=='plain':return im.crop((36,0,111,102)).resize((25,34),Image.Resampling.LANCZOS)
        return im.resize((48,34),Image.Resampling.LANCZOS)

    def report_icon(self,hot):
        """A bug and the words beside it, in the shape of the other buttons."""
        if self.kind=='pills':
            im,pen,ink=self.pill(96+REPORT,REPORT,8,hot)
            pen.text((173,54),'Report bug',ink,ImageFont.truetype(str(lettering.FONT_DIR/'Saira_600SemiBold.ttf'),39),anchor='mm')
            return im.resize((REPORT,34),Image.Resampling.LANCZOS)
        w=REPORT*3
        im=Image.new('RGB',(w,102),self.bg)
        pen=theme.Ink(im)
        fill,ink=(self.accent,self.bg) if hot else (self.line,self.fg)
        face='Montserrat_700Bold.ttf'
        if self.kind=='slashes':
            pen.polygon([(21,15),(w-1,15),(w-22,87),(0,87)],fill)
        elif self.kind=='tape':
            face='Montserrat_700Bold_Italic.ttf'
            pen.rounded_rectangle((4,14,w-5,88),36,fill)
        elif self.kind in ('thread','slats','pegs'):
            if not hot:fill=self.bg
            if self.kind=='slats':pen.polygon([(21,12),(w-4,12),(w-22,90),(3,90)],fill,None if hot else self.line)
            elif self.kind=='pegs':
                pen.rectangle((4,20,w-10,90),fill,None if hot else self.line,3)
                pen.rectangle((w//2-8,6,w//2+8,32),self.accent)
            else:
                face='Cinzel_700Bold.ttf'
                pen.rectangle((4,15,w-10,87),fill,None if hot else self.line,3)
        elif self.kind=='plain':
            if not hot:fill=self.bg
            pen.rectangle((4,18,w-10,86),fill,self.edges[1],3)
            pen.line((4,86,4,18,w-10,18),self.edges[0],3)
        else:
            if not hot:fill,ink=self.bg,self.accent
            pen.rectangle((4,15,w-10,87),fill,None if hot else self.line,3)
        # Legs first, so the body covers where they meet.
        x,y=50,53
        for side in (-1,1):
            pen.line((x+side*5,y-14,x+side*12,y-25),ink,4)
            for reach,start,end in ((21,-6,-14),(23,4,4),(21,13,21)):pen.line((x,y+start,x+side*reach,y+end),ink,4)
        pen.ellipse((x-9,y-20,x+9,y-4),ink)
        pen.ellipse((x-14,y-12,x+14,y+24),ink)
        pen.line((x,y-7,x,y+22),fill,3)
        try:font=ImageFont.truetype('tahoma.ttf',39) if self.kind=='plain' else None
        except OSError:font=None
        pen.text((84,51),'Report bug',ink,font or ImageFont.truetype(str(lettering.FONT_DIR/face),35),anchor='lm')
        return im.resize((REPORT,34),Image.Resampling.LANCZOS)

    def strip(self,w):
        """The art along the bar."""
        if self.wall:return self.wall.crop((0,0,w,HEIGHT))
        im=Image.new('RGB',(4*w,4*HEIGHT),self.bg)
        look=self.look
        if look.layers:im=Image.alpha_composite(im.convert('RGBA'),boxes.layers(look,w,HEIGHT,theme.style.picture).resize(im.size,Image.Resampling.BICUBIC)).convert('RGB')
        pen=theme.Ink(im)
        def coords(*values):return tuple(round(v*4) for v in values)
        def rect(x,y,u,v,color):
            pen.rectangle(coords(x,y,u-.25,v-.25),fill=color)
        def line(*points,fill,width):
            pen.line(coords(*points),fill,round(width*4))
        if self.kind=='slashes':
            red=self.cover
            for x,size,color in [(0,67,red),(73,12,self.fg),(91,6,self.fg)]:
                pen.polygon(coords(x,5,x+size,5,x+size-7,29,x-7,29),fill=color)
            rect(111,16,w-121,18,self.fg)
            for k in range(3):
                rect(118+k*9,12,122+k*9,22,self.bg)
            x=w-107
            for i in (2,1,4,1,2,3,1,1,2,4,1,3,1,2,2,4,1,1,3,1,2,1):
                rect(x,8,x+i,26,self.fg)
                x+=i+2
        elif self.kind=='tape':
            cream,orange,pink=self.label,self.first,self.second
            pen.rounded_rectangle(coords(12,6,78,28),44,cream)
            for x in (24,66):
                pen.ellipse(coords(x-8,9,x+8,25),theme.shade('--deck','#101012','#211f22'))
                rect(x-2,15,x+2,19,cream)
            for k,color in enumerate((pink,orange,cream)):
                y=11+k*5
                line(86,y,w-116,y,w-106,y-4,w-90,y-4,fill=color,width=3)
            for k in range(9):
                x=w-82+k*8
                rect(x,12,x+4,23,(cream,orange,pink)[k//3])
        elif self.kind=='thread':
            # Loose threads, tied where they cross.
            line(0,8,w*.34,27,w*.7,12,w,24,fill=self.accent,width=1)
            line(0,26,w*.2,7,w*.52,26,w,9,fill=self.line,width=1)
            for x,y in ((w*.1,16.9),(w*.27,11.2)):pen.ellipse(coords(x-3,y-3,x+3,y+3),self.accent)
        elif self.kind=='slats':
            for i in range((w-30)//22):
                x=14+i*22
                tall=20-min(12,abs(i-4)*2)
                pen.polygon(coords(x+4,28-tall,x+20,28-tall,x+20-tall*.14-2,28,x+2-tall*.14,28),self.accent if i==4 else self.line)
            line(0,31,w,31,fill=self.accent,width=1)
        elif self.kind=='pegs':
            line(0,9,w*.5,15,w,9,fill=self.accent,width=1.5)
            for i in range(int((w-20)//34)):
                x=16+i*34
                y=9+6*(1-abs(x/w-.5)*2)
                down=(13,10,15,11,14)[i%5]
                rect(x,y+1,x+12,y+1+down,self.accent if i==2 else self.line)
                rect(x+4.5,y-2.5,x+7.5,y+3.5,self.fg)
        elif self.kind=='plain':
            # A lens beside the name, the way old clients put a logo there.
            pen.ellipse(coords(14,9,30,25),outline=self.fg,width=8)
            pen.ellipse(coords(19,14,25,20),fill=self.accent)
        else:
            a=self.accent
            for x in (17,24,31,38,45):
                h=(4,9,6,11,3)[(x-17)//7]
                rect(x,17-h,x+3,17+h,a)
            rect(59,17,w-73,18,self.line)
            for k,x in enumerate(range(65,w-78,12)):
                h=5 if k%5==0 else 2
                rect(x,17-h,x+1,18+h,self.line)
            mid=w//2
            line(mid-45,17,mid-13,17,mid-7,11,mid,24,mid+6,8,mid+12,17,mid+45,17,fill=a,width=2)
            for k in range(5):
                rect(w-61+k*9,22-k*3,w-56+k*9,25,a if k<4 else self.line)
        return im.resize((w,HEIGHT),Image.Resampling.LANCZOS)

class WindowBar:
    def __init__(self, app):
        self.app = app
        self.root = root = app.root
        self.native = None
        self.late = None
        self.drag = None
        self.bar = tk.Frame(root, height=HEIGHT, bd=0)
        self.bar.pack(fill='x')
        self.bar.pack_propagate(False)
        self.title = tk.Canvas(self.bar, height=HEIGHT, width=1, highlightthickness=0, bd=0)
        self.title.bind('<Configure>',self.paint)
        self.title.pack(side='left', fill='both', expand=True)
        self.title.bind('<ButtonPress-1>', self.begin)
        self.controls = []
        for glyph, action in [('×', app.close), ('−', self.minimize)]:
            button = tk.Button(self.bar, text=glyph, command=action, relief='flat',
                               bd=0, highlightthickness=0, font=('Segoe UI',-24,'bold'),
                               width=48, height=34, padx=0, cursor='hand2', pady=0)
            button.pack(side='right', fill='y')
            self.controls.append(button)
        self.report = tk.Button(self.bar, text='Report bug', command=lambda:problem_report.show(app), relief='flat',
                                bd=0, highlightthickness=0, width=REPORT, height=34, padx=0, cursor='hand2', pady=0)
        self.report.pack(side='right', fill='y')
        root.bind('<Alt-F4>', self.quit, add='+')
        root.bind('<B1-Motion>', self.move, add='+')
        root.bind('<ButtonRelease-1>', self.end, add='+')
        self.hover=None
        root.bind('<Motion>',self.pointer,add='+')
        root.bind('<ButtonPress-1>',self.edge_press,add='+')
        root.bind('<Leave>',self.clear_pointer,add='+')
        if sys.platform=='win32':
            # Keep Tk's real top-level wrapper, owner and taskbar identity.
            root.bind('<Map>',self.strip_frame,add='+')
            root.after_idle(self.strip_frame)
        else:
            root.overrideredirect(True)
            root.bind('<Map>',self.restore,add='+')

    def strip_frame(self,event=None):
        if event and event.widget is not self.root:return
        import ctypes as c
        from ctypes import wintypes as wt
        user = c.WinDLL('user32',use_last_error=True)
        user.GetAncestor.argtypes=[wt.HWND,wt.UINT]
        user.GetAncestor.restype=wt.HWND
        user.GetWindowLongW.argtypes=[wt.HWND,c.c_int]
        user.SetWindowLongW.argtypes=[wt.HWND,c.c_int,wt.LONG]
        user.SetWindowPos.argtypes=[wt.HWND,wt.HWND,c.c_int,c.c_int,c.c_int,c.c_int,wt.UINT]
        hwnd=user.GetAncestor(self.root.winfo_id(),2)
        if not hwnd:return
        style=user.GetWindowLongW(hwnd,-16)
        # WS_CAPTION | WS_THICKFRAME. Retain WS_SYSMENU and WS_MINIMIZEBOX.
        mask=0x00C40000
        if style & mask:
            if not user.SetWindowLongW(hwnd,-16,style & ~mask):return
            user.SetWindowPos(hwnd,None,0,0,0,0,0x37)
        self.native=(user,hwnd)

    def edge(self,e):
        r=self.root
        # A click can close what it landed on. Tk then gives only the widget's name.
        if isinstance(e.widget,str) or e.widget.winfo_toplevel()!=r:return ''
        x=e.x_root-r.winfo_rootx()
        y=e.y_root-r.winfo_rooty()
        return ('n' if y<4 else 's' if y>=r.winfo_height()-4 else '')+(
            'w' if x<4 else 'e' if x>=r.winfo_width()-4 else '')

    def edge_press(self,e):
        k=self.edge(e)
        if k:self.begin(e,k)

    def clear_pointer(self,e):
        if self.hover:
            widget,old=self.hover
            self.hover=None
            if widget.winfo_exists():widget.configure(cursor=old)

    def pointer(self,e):
        if self.drag:return
        k=self.edge(e)
        if not k:
            self.clear_pointer(e)
            return
        if not self.hover:self.hover=(e.widget,e.widget['cursor'])
        cursor='sb_v_double_arrow' if k in ('n','s') else 'sb_h_double_arrow'
        if len(k)==2:
            cursor={'nw':'top_left','ne':'top_right','sw':'bottom_left','se':'bottom_right'}[k]+'_corner'
        e.widget.configure(cursor=cursor)

    def theme(self):
        self.late=None
        art=self.art=Art((self.root.winfo_width(),self.root.winfo_height()))
        self.bg=art.bg
        self.bar.config(bg=self.bg)
        self.title.config(bg=self.bg)
        self.paint()
        self.icons={}
        plain=art.kind=='plain'
        # Old title bars keep their buttons together, in line with the window below.
        self.controls[0].pack_configure(padx=(0,10 if plain else 0))
        for i,b in enumerate(self.controls):
            for hot in (False,True):
                self.icons[i,hot]=ImageTk.PhotoImage(art.icon(i,hot),master=self.root)
            b.config(bg=self.bg,activebackground=self.bg,image=self.icons[i,False],width=25 if plain else 48)
            b.bind('<Enter>',lambda e,j=i:self.highlight(j,True))
            b.bind('<Leave>',lambda e,j=i:self.highlight(j,False))
            b.bind('<FocusIn>',lambda e,j=i:self.highlight(j,True))
            b.bind('<FocusOut>',lambda e,j=i:self.highlight(j,False))

        plain,hot=(ImageTk.PhotoImage(art.report_icon(v),master=self.root) for v in (False,True))
        self.icons['report']=plain,hot
        self.report.config(bg=self.bg,activebackground=self.bg,image=plain)
        for event,image in (('<Enter>',hot),('<Leave>',plain),('<FocusIn>',hot),('<FocusOut>',plain)):
            self.report.bind(event,lambda e,im=image:self.report.config(image=im))

    def highlight(self,index,hot):
        self.controls[index].config(image=self.icons[index,hot])

    def paint(self,event=None):
        if not hasattr(self,'art'):return
        c=self.title
        c.delete('all')
        w=c.winfo_width()
        if w<200:return
        if self.art.kind=='pills' and self.art.size!=(self.root.winfo_width(),self.root.winfo_height()) and not self.late:
            # The sky is drawn for the size of the window, which is still changing.
            self.late=self.root.after(80,self.theme)
        self.strip=ImageTk.PhotoImage(self.art.strip(w),master=c)
        c.create_image(0,0,image=self.strip,anchor='nw')
        words=self.art.words
        if words:c.create_text(words[0],words[1],text='Agent Scanner',anchor='w',fill=words[2],font=self.app.header.font_of(self.art.look,13))

    def quit(self,event):
        if event.widget.winfo_toplevel()==self.root:
            self.app.close()
            return 'break'

    def minimize(self):
        if self.root.overrideredirect():self.root.overrideredirect(False)
        self.root.iconify()

    def restore(self,event):
        if event.widget is self.root and not self.root.overrideredirect():
            self.root.after_idle(self.remap)

    def remap(self):
        if self.root.state()=='normal':self.root.overrideredirect(True)

    def begin(self,e,edge=''):
        r=self.root
        self.drag=(edge,e.x_root,e.y_root,r.winfo_rootx(),r.winfo_rooty(),r.winfo_width(),r.winfo_height())

    def end(self,e):
        self.drag=None

    def move(self,e):
        if not self.drag:return
        edge,mx,my,x,y,w,h=self.drag
        dx,dy=e.x_root-mx,e.y_root-my
        mw,mh=self.root.minsize()
        if not edge:
            x+=dx
            y+=dy
        if 'w' in edge:
            shift=min(dx,w-mw)
            x+=shift
            w-=shift
        if 'n' in edge:
            shift=min(dy,h-mh)
            y+=shift
            h-=shift
        if 'e' in edge:w=max(mw,w+dx)
        if 's' in edge:h=max(mh,h+dy)
        if self.native:
            user,hwnd=self.native
            user.SetWindowPos(hwnd,None,x,y,w,h,0x14)
        else:
            self.root.geometry(f'{w}x{h}+{max(0,x)}+{max(0,y)}')
