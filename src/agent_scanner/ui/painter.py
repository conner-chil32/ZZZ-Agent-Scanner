"""Drawing shared by the dashboard and the header above every other page."""
import math
import tkinter as tk
from tkinter import font

from PIL import Image, ImageDraw, ImageTk

from agent_scanner import VERSION
from agent_scanner.ui import boxes, css, lettering, theme

BLACK='#101012'
WHITE='#fffaf1'
ORANGE='#ffac49'
PINK='#ffadca'
RED='#c51c33'
CREAM='#fff1ce'
BROWN='#624935'
MONO='DM Mono'
SANS='Montserrat'
# The system font of Olive Drab. Only it has a regular weight here.
PLAIN='Tahoma'
# Height of Olive Drab's row of tabs.
TABS=36

# How tall the strips of a see-through picture are.
STRIP=32

class Painter:
    # The page link to highlight.
    here='home'
    # Whether the background picture is the one for pages other than the dashboard.
    low=False

    def __init__(self,app,canvas):
        self.a=app
        self.c=c=canvas
        self.buttons={}
        self.commands={}
        self.fonts={}
        self.used=set()
        # Boxes drawn so far, to check that text on them can be read.
        self.plates=[]
        # Those that let some of the background picture through, and how much of them covers it.
        self.glass={}
        # The part of the background picture behind this canvas, and the pieces of it on screen.
        self.view=None
        # Changes with whatever a dashboard puts behind its buttons.
        self.scene=None
        self.panes={}
        self.shown_panes=set()
        self.usual=SANS
        self.usual_bold=True

    def start(self):
        """Clear the canvas and take the current size and colors."""
        a=self.a
        self.w,self.h=self.c.winfo_width(),self.c.winfo_height()
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=theme.palette(a.design,a.dark.get())
        self.warn=theme.Fixed(theme.token('--warn'))
        self.plain=a.design=='Olive Drab'
        # The font of everything that has none of its own.
        window=theme.look('.window')
        self.usual=self.face(window)
        self.usual_bold=window.font_weight
        # The lit and shaded edges of a raised box.
        self.edges=theme.edges(a.dark.get())
        self.c.configure(bg=self.bg)
        self.c.delete('all')
        self.used=set()
        self.plates=[]
        self.glass={}
        self.shown_panes=set()
        self.scene=None
        self.background()

    def photo(self,im):
        """A picture the canvas can show."""
        return ImageTk.PhotoImage(im,master=self.c)

    def background(self):
        """Put the style's picture behind the page. It lines up between the header and the page under it."""
        root=self.a.root
        view=theme.wall((root.winfo_width(),root.winfo_height()),self.bg,self.low) if self.w>1 and self.h>1 else None
        if view is None:
            self.view=None
            return
        x,y=self.c.winfo_rootx()-root.winfo_rootx(),self.c.winfo_rooty()-root.winfo_rooty()
        self.view=view.crop((x,y,x+self.w,y+self.h))
        self.pane(0,0,self.w,self.h)

    def pane(self,x,y,w,h,color=None,solid=0):
        """Part of the background picture, with a color over it."""
        x,y,w,h=map(int,(x,y,w,h))
        def draw():
            piece=self.view.crop((x,y,x+w,y+h))
            return Image.blend(piece,Image.new('RGB',piece.size,color),solid) if color else piece
        self.piece((theme.version,self.w,self.h,x,y,w,h,color,solid),draw,x,y)

    def piece(self,key,draw,x,y):
        """A picture that is kept until the page is drawn without it."""
        if key not in self.panes:self.panes[key]=self.sliced(draw())
        self.shown_panes.add(key)
        self.stack(self.panes[key],x,y)

    def sliced(self,im):
        """A picture as strips of (photo, how far down). Tk takes very long to find the outline of a tall one that is partly see-through, such as an agent."""
        if im.mode!='RGBA' or im.height<=STRIP*2:return [(self.photo(im),0)]
        return [(self.photo(im.crop((0,y,im.width,min(im.height,y+STRIP)))),y) for y in range(0,im.height,STRIP)]

    def stack(self,strips,x,y):
        for photo,down in strips:self.c.create_image(x,y+down,image=photo,anchor='nw')

    def fill(self,x,y,w,h,color,outline=''):
        """A plain box. Large ones let some of the background picture through."""
        color=theme.tint(color)
        if color:self.plates.append((x,y,x+w,y+h,color))
        if self.view is not None and color in (self.bg,self.card) and w>=150 and h>=90:
            solid=self.glass[len(self.plates)-1]=.35 if color==self.bg else .8
            self.pane(x,y,w,h,color,solid)
            color=''
        self.c.create_rectangle(x,y,x+w,y+h,fill=color,outline=theme.tint(outline))

    def under(self,x,y):
        """The color at a spot, or None on a picture."""
        return next((c for l,t,r,b,c in reversed(self.plates) if l<=x<=r and t<=y<=b),self.bg)

    def backing(self,x,y,w,h):
        """What can be seen behind a button that is on the background picture."""
        back=self.view.crop((x,y,x+w,y+h))
        at=next((i for i in range(len(self.plates)-1,-1,-1) if self.plates[i][0]<=x+w/2<=self.plates[i][2] and self.plates[i][1]<=y+h/2<=self.plates[i][3]),None)
        return Image.blend(back,Image.new('RGB',back.size,self.plates[at][4]),self.glass[at]) if at in self.glass else back

    def readable(self,color,x,y):
        """A text color that can be read on whatever is drawn at this spot."""
        color=theme.tint(color)
        if not theme.active:return color
        return theme.readable(color,self.under(x,y) or '')

    def finish(self):
        """Hide the buttons this drawing did not use."""
        for k,b in self.buttons.items():
            if k not in self.used:b.place_forget()
        self.panes={k:v for k,v in self.panes.items() if k in self.shown_panes}

    def box(self,x,y,w,h,color,edge='',r=0):
        if r:
            color,edge=theme.tint(color),theme.tint(edge)
            if color:self.plates.append((x,y,x+w,y+h,color))
            self.round_box(x,y,w,h,color,edge,r)
        else:self.fill(x,y,w,h,color,edge)

    def round_box(self,x,y,w,h,color,edge,r):
        self.c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=color,outline=edge,smooth=True)

    def bevel(self,x,y,w,h,up=True,color=None):
        """A raised box, or a sunken one, with one pixel edges. An empty color leaves what is behind it."""
        x,y,w,h=map(int,(x,y,w,h))
        light,dark=self.edges if up else self.edges[::-1]
        self.fill(x,y,w,h,color if color is not None else self.bg if up else self.card)
        self.c.create_line(x,y+h-1,x,y,x+w,y,fill=light)
        self.c.create_line(x,y+h-1,x+w-1,y+h-1,x+w-1,y-1,fill=dark)

    # Parts, drawn the way the stylesheet says

    def mark(self,part,x,y,w,h):
        """Called with where each part was drawn. The Style Editor uses it to find what was clicked."""

    def part(self,part,x,y,w,h,*states):
        """A part's background and border. Returns the room inside them, as (x, y, width, height)."""
        look=theme.look(part,*states)
        x,y,w,h=map(round,(x,y,w,h))
        self.mark(part,x,y,w,h)
        if look.display is not False and w>0 and h>0:self.dress(look,(part,states),x,y,w,h)
        top,right,bottom,left=boxes.sides(look)
        pad=[look.get('padding-'+s,0) for s in css.AROUND]
        return tuple(map(round,(x+left.width+pad[3],y+top.width+pad[0],w-left.width-right.width-pad[1]-pad[3],h-top.width-bottom.width-pad[0]-pad[2])))

    def dress(self,look,key,x,y,w,h):
        fill=look.fill
        if not boxes.simple(look):
            # Text on a picture is left to the style, since any color could be under it.
            self.piece((theme.version,key,w,h),lambda:boxes.paint(look,w,h,self.edges,theme.style.picture),x,y)
            self.plates.append((x,y,x+w,y+h,theme.solid(fill,self.under(x+w/2,y+h/2)) if fill and not look.layers else None))
            return
        if fill and fill[3]:self.fill(x,y,w-1,h-1,theme.Fixed(css.hexa(fill)))
        for (a,b,u,v),color in boxes.border(look,w,h,self.edges):
            if u>a and v>b:self.c.create_rectangle(x+a,y+b,x+u-1,y+v-1,fill=css.hexa(color),outline='',width=0) if u-a>1 and v-b>1 else self.c.create_line(x+a,y+b,x+u-(u-a==1),y+v-(v-b==1),fill=css.hexa(color))

    def face(self,look):
        """The first of a part's fonts that this PC has."""
        have=installed(self.c)
        return next((name for name in look.font_family or () if name.casefold() in have),SANS)

    def font_of(self,look,size=None):
        size=size or look.font_size or 14
        face=self.face(look)
        # The bundled DM Mono only comes in one weight.
        return self.font_named(face,size,look.font_weight and face!=MONO,bool(look.font_style))

    def font_named(self,face,size,bold,italic):
        key=(face,-size,('bold' if bold else 'normal')+(' italic' if italic else ''))
        if key not in self.fonts:self.fonts[key]=font.Font(root=self.c,font=key)
        return self.fonts[key]

    def font(self,size,italic=False,face=None,bold=False):
        face=face or self.usual
        return self.font_named(face,size,face!=MONO and (bold or face!=self.usual or self.usual_bold),italic)

    def case(self,look,value):
        value=str(value).replace('\n',' ')
        return value.upper() if look.text_transform=='uppercase' else value.lower() if look.text_transform=='lowercase' else value

    def size_of(self,part,value,*states):
        """The width of some text in a part's font."""
        look=theme.look(part,*states)
        return 0 if look.display is False else self.font_of(look).measure(self.case(look,value))

    def say(self,part,x,y,value,*states,width=None,anchor='w',angle=0,size=None,color=None,shrink=False):
        """Text in the look of a part. Returns its width."""
        look=theme.look(part,*states)
        if look.display is False:return 0
        value=self.case(look,value)
        size=size or look.font_size or 14
        f=self.font_of(look,size)
        if shrink and width and f.measure(value)>width:
            size=max(12,int(size*width/f.measure(value)))
            f=self.font_of(look,size)
        value=self.cut(value,f,width)
        x+=look.get('padding-left',0)-look.get('padding-right',0)
        y+=(look.get('padding-top',0)-look.get('padding-bottom',0))/2
        wide=f.measure(value)
        left={'w':x,'e':x-wide}.get(anchor,x-wide/2)
        if angle:self.mark(part,x-size*.7,y,size*1.4,wide)
        else:self.mark(part,left,y-size*.65,wide,size*1.3)
        self.write(x,y,value,f,color or theme.solid(look.color),anchor,angle)
        return wide

    def cut(self,value,f,width):
        """The text, shortened to fit a width."""
        if not width or f.measure(value)<=width:return value
        low,high=0,len(value)
        while low<high:
            mid=(low+high+1)//2
            if f.measure(value[:mid]+'…')<=width:low=mid
            else:high=mid-1
        return value[:low]+'…'

    def write(self,x,y,value,f,color,anchor,angle=0):
        near=0 if angle or anchor=='center' else -4 if anchor=='e' else 4
        self.c.create_text(x,y,anchor=anchor,text=value,font=f,fill=self.readable(color,x+near,y),angle=angle)

    def text(self,x,y,value,size=15,color=None,face=None,width=None,italic=False,anchor="w",angle=0,bold=False):
        f=self.font(size,italic,face,bold)
        self.write(x,y,self.cut(str(value).replace('\n',' '),f,width),f,color or self.fg,anchor,angle)

    def measure(self,value,size,italic=False,face=None,bold=False):
        return self.font(size,italic,face,bold).measure(value)

    # Controls

    def segments(self,x,y,w,h,part):
        """A progress bar made of blocks."""
        look=theme.look('.meter')
        self.part('.meter',x,y,w,h)
        gap=2 if h<18 else 3
        for i in range(int((w-2*gap)*part/10+.5)):self.box(x+gap+1+i*10,y+gap,6,h-2*gap-1,theme.solid(look.color))

    def tick(self,x,y,on):
        self.bevel(x,y,14,14,False)
        if on:self.c.create_line(x+3,y+6,x+6,y+10,x+11,y+3,fill=self.accent,width=2)

    def button(self,key,x,y,w,h,text,fn,bg=None,fg=None,enabled=True,size=None,part='.button',states=(),icon=None,kept=False):
        look,hot=theme.look(part,*states),theme.look(part,*states,'hover')
        # Some pages would be of no use without theirs.
        if look.display is False and not kept:return
        x,y,w,h=map(round,(x,y,w,h))
        self.mark(part,x,y,w,h)
        text=self.case(look,text)
        if bg and self.view is not None and look.border_radius:
            # A color of its own keeps the shape.
            own={'fill':css.color(str(theme.tint(bg))),'layers':()}
            look,hot,bg=css.Look({**look,**own}),css.Look({**hot,**own,'color':css.color(str(theme.tint(fg) if fg else theme.solid(look.color)))}),None
        # The words go under the icon.
        if icon:text='\n'+text
        behind=self.under(x+w/2,y+h/2) or self.bg
        skins=None
        inset=[0,0,0,0]
        if bg is None and (icon or not boxes.simple(look) or self.view is not None and not look.fill):
            # Drawn as a picture of the whole button, one at rest and one under the mouse.
            def skin(one):
                back=Image.new('RGBA',(w,h),str(behind))
                if self.view is not None:back.paste(self.backing(x,y,w,h))
                im=Image.alpha_composite(back,boxes.paint(one,w,h,self.edges,theme.style.picture))
                if icon:draw_icon(im,icon,css.color(str(theme.solid(one.color) if enabled else blend(self.muted,self.bg,.5))))
                return im.convert('RGB')
            skins=[]
            for name,one in (('rest',look),('hot',hot)):
                at=theme.version,part,states,name,w,h,str(behind),(x,y,self.w,self.h,self.scene) if self.view is not None else None,icon,enabled,look.fill
                if at not in self.panes:self.panes[at]=self.photo(skin(one))
                self.shown_panes.add(at)
                skins.append(self.panes[at])
            color=theme.solid(look.fill,behind) if look.fill else behind
        else:
            color=theme.tint(bg) if bg else theme.solid(look.fill,behind) if look.fill else behind
            around=boxes.sides(look)
            if any(s.width for s in around):
                inset=[s.width for s in around]
                self.dress(css.Look({**look,'layers':(),'fill':css.color(str(color)),'border-radius':0,'opacity':None}),(part,states,'edge',str(color)),x,y,w,h)
        fg=theme.readable(theme.tint(fg) if fg else theme.solid(look.color,color),color)
        face=self.font_of(look,look.font_size or size or (14 if w>=100 else 13))
        # Words start on the left only when there is room to tell.
        left=look.text_align=='left' and not skins and w>=face.measure(text)+34
        warm=theme.solid(hot.fill,color) if hot.fill else color
        self.commands[key]=fn
        self.place_button(key,x+inset[3],y+inset[0],w-inset[1]-inset[3],h-inset[0]-inset[2],dict(
            text=text,font=face,bg=color,fg=fg,activebackground=warm,activeforeground=theme.readable(theme.solid(hot.color,warm),warm),
            disabledforeground=self.muted,highlightbackground=color,highlightcolor=self.accent if left else self.fg,
            anchor='w' if left else 'center',padx=8 if left else 0,cursor='hand2' if enabled else '',state='normal' if enabled else 'disabled'),skins)
        self.used.add(key)

    def place_button(self,key,x,y,w,h,options,skins):
        b=self.buttons.get(key)
        if b is None:
            b=self.buttons[key]=tk.Button(self.c,command=lambda:None if b.off else self.commands[key](),relief='flat',borderwidth=0,pady=0)
            b.skins=None
            def turn(hot):
                if b.skins and not b.off and str(b['state'])!='disabled':b.configure(image=b.skins[hot])
            b.bind('<Enter>',lambda e:turn(1))
            b.bind('<Leave>',lambda e:turn(0))
        # Tk covers the picture of a disabled button with dots, so that kind only looks disabled.
        b.off=bool(skins) and options['state']=='disabled'
        if b.off:options.update(state='normal',fg=options['disabledforeground'],activeforeground=options['disabledforeground'],takefocus=0)
        elif skins:options['takefocus']=''
        b.skins=skins
        b.configure(image=skins[0] if skins else '',compound='center' if skins else 'none',highlightthickness=0 if skins else 1,**options)
        b.place(x=x,y=y,width=w,height=h)

    def check_button(self,key,x,y,w,text,on,fn):
        """A checkbox and its words, as one button."""
        self.button(key,x+16,y,w-16,28,text,fn,fg=self.accent if on else self.fg)
        # Only the words and the box show, so cover the raised edge.
        self.c.create_rectangle(x,y,x+w,y+28,fill=self.bg,outline='')
        self.tick(x,y+7,on)
        self.areas.append((x,y,16,28,('press',key)))

    def drop(self,menu,key,above=False):
        """Open a menu under or above one of the buttons."""
        b=self.buttons[key]
        menu.configure(bg=self.card,fg=self.fg,activebackground=self.accent,activeforeground=self.bg,disabledforeground=self.muted)
        try:menu.tk_popup(b.winfo_rootx(),b.winfo_rooty()+(-menu.winfo_reqheight() if above else b.winfo_height()))
        finally:menu.grab_release()

    def links(self):
        """The page links, as (key, title, command, enabled)."""
        a=self.a
        flags=len(a.records.queue)
        # Manual review can hold unsaved edits, so it is left with its own buttons.
        free=a.editor is None
        locked=a.running and not a.paused
        # Review needs the scan paused, so during a scan this button asks for that first.
        ready=not locked or (flags>0 and a.can_pause)
        title='Pause to review' if locked and ready else 'Review'
        if flags:title+=f' ({flags})'
        links=[('home','Dashboard',a.layout.show if self.here!='home' else self.c.focus_set,free),('activity','Activity',a.show_activity,free)]
        # Only there while something needs review, or while reviewing the last of it.
        if flags or self.here=='review':links.append(('review',title,a.toggle_pause if locked else a.review_selected,ready and free))
        links+=[('settings','Settings',a.settings,free),('import','Import',a.show_import,free),
               ('export','Export',a.export_scan,free and not a.running and bool(a.records.path))]
        # Only there once a new version has been found.
        if a.updates.release:links.append(('new_version','Update app' if theme.look('.top').get('--layout')=='tabs' else 'Update',a.updates.show,free))
        return links

    # The header

    def top_height(self):
        """How much room the header takes."""
        look=theme.look('.top')
        kind=look.get('--layout')
        if kind=='tabs':return TABS
        unit,value=look.height or ('px',72)
        tall=round(value if unit=='px' else value*self.h)
        # Leave enough of a small window for everything else.
        if kind=='banner':return max(92,min(tall,self.h-506))
        return max(56,min(tall if unit=='px' else 72,160,self.h-470))

    def tabs(self):
        """Page links as a row of tabs. The open one joins the page below it."""
        x=14
        self.part('.top',0,0,self.w,TABS)
        self.box(12,TABS-1,self.w-24,0,'',self.edges[0])
        for key,text,fn,enabled in self.links():
            here=key==self.here
            states=self.link_state(key,enabled)
            width=self.size_of('.nav a',text,*states)+24
            y=5 if here else 8
            self.button(key,x,y,width,TABS-y-(0 if here else 1),text,fn,None,self.accent if key=='new_version' else None,enabled,part='.nav a',states=states)
            if here:self.open_tab(key,x,y,width)
            x+=width+(theme.look('.nav a').gap or (1,1))[1]

    def open_tab(self,key,x,y,w):
        """Covers the line under the open tab."""
        b=self.buttons[key]
        b.configure(disabledforeground=b['fg'],activeforeground=b['fg'])
        b.place(height=TABS-y)

    def link_state(self,key,enabled):
        if key==self.here:return ('on',)
        return ('flagged',) if key=='review' and self.a.records.queue and enabled else ()

    def nav(self,middle):
        """Page links, right aligned or in the middle. Returns the left edge."""
        items=[(*item,self.link_state(item[0],item[3])) for item in self.links()]
        widths=[self.size_of('.nav a',t,*s)+(24 if self.w>=1000 else 18) for _,t,_,_,s in items]
        gap=(theme.look('.nav a').gap or (2,2))[1]
        x=left=self.w-20-sum(widths)-gap*(len(items)-1)
        if theme.look('.top').get('--layout')=='center':
            look=theme.look('.title')
            # Never over the app name.
            name=self.font_of(look).measure(self.case(look,look.content or ''))+40
            x=left=min(left,max((left+20)//2,name))
        y=round(middle-17)
        for (key,text,fn,enabled,states),width in zip(items,widths):
            look=theme.look('.nav a',*states)
            fg=None
            if key=='new_version':fg=theme.token('--first' if theme.look('.top').get('--layout')=='banner' else '--accent')
            self.button(key,x,y,width,34,text,fn,None,theme.Fixed(fg) if fg else None,enabled,part='.nav a',states=states)
            if not enabled:
                # Quiet text is made for the page, and may not show on a link with a color of its own.
                own=look.fill and css.hexa(look.fill)!=self.bg
                color=theme.solid(look.color)
                self.dim(key,color if key==self.here else blend(color,theme.solid(look.fill),.62) if own else self.muted)
            x+=width+gap
        return left

    def dim(self,key,color):
        """The text color of a button that cannot be pressed."""
        b=self.buttons[key]
        b.configure(disabledforeground=color)
        if b.off:b.configure(fg=color,activeforeground=color)

    def masthead(self,height):
        """App name and page links."""
        w=self.w
        look=theme.look('.top')
        if look.get('--layout')=='tabs':
            self.tabs()
            return
        if look.get('--layout')=='icons':
            self.icon_bar(height)
            return
        over=theme.look('.window').border_top
        over=over.width if over else 0
        self.part('.top',look.get('margin-left',0),0,w-look.get('margin-left',0)-look.get('margin-right',0),height)
        if over:self.box(0,0,w,over,theme.solid(theme.look('.window').border_top.color or look.color))
        under=look.border_bottom.width if look.border_bottom else 0
        middle=(over+height-under)/2
        self.app_name(20,middle,self.nav(middle))

    def icon_bar(self,height):
        """The name of the page, and links with icons in the middle of the window."""
        self.part('.top',0,0,self.w,height)
        names=dict(home='Dashboard',review='Review',settings='Settings',activity='Activity')
        names['import']='Import'
        wide=self.say('.title',28,height/2-6,names.get(self.here,'Agent Scanner'))
        items=[(*item,self.link_state(item[0],item[3])) for item in self.links()]
        widths=[max(88,self.size_of('.nav a',t,*s)+14) for _,t,_,_,s in items]
        left=28+wide+16
        room=self.w-20-left
        if sum(widths)>room:widths=[v*room/sum(widths) for v in widths]
        gap=min(18,(room-sum(widths))/max(1,len(items)-1))
        total=sum(widths)+gap*(len(items)-1)
        x=max(left,(self.w-total)/2)
        for (key,text,fn,enabled,states),width in zip(items,widths):
            self.button(key,x,height/2-26,width,51,text,fn,enabled=enabled,part='.nav a',states=states,icon=key)
            if not enabled:self.dim(key,blend(self.muted,self.bg,.5))
            x+=width+gap

    def app_name(self,x,y,end):
        """The name on the left, with whatever the style puts in front of it and after it."""
        look=theme.look('.title')
        words=look.content if 'content' in look else 'AGENT SCANNER'
        if look.display is False or not words:return
        mark=theme.look('.title .mark').content
        if mark:x+=self.say('.title .mark',x,y,mark)+12
        room=end-x-14
        boxed=bool(look.fill or look.layers or any(s.width for s in boxes.sides(look)))
        size=look.font_size
        wide=self.font_of(look).measure(self.case(look,words))
        if wide>room:
            size=max(16,int(size*room/wide))
            wide=self.font_of(look,size).measure(self.case(look,words))
        if look.text_align=='center':x=max(x,(self.w-wide)/2 if (self.w+wide)/2<end else x+(room-wide)/2)
        elif look.text_align=='right':x+=max(0,room-wide)
        angle=look.transform or 0
        pad=[look.get('padding-'+s,0) for s in css.AROUND]
        f=self.font_of(look,size)
        if boxed or angle:
            tall=size+6+pad[0]+pad[2]
            self.turned(look,x,y-tall/2,wide+pad[1]+pad[3],tall,angle,self.case(look,words),f,pad)
        else:self.say('.title',x,y,words,size=size,width=room)
        if theme.look('.version').display and x+wide+90<end:self.say('.version',x+wide+14,y+2,'V'+VERSION)

    def turned(self,look,x,y,w,h,angle,words,f,pad):
        """The app name on its own box, at an angle."""
        self.mark('.title',x,y,w,h)
        turn=math.radians(angle)
        mx,my=x+w/2,y+h/2
        def at(a,b):return mx+(a-mx)*math.cos(turn)-(b-my)*math.sin(turn),my+(a-mx)*math.sin(turn)+(b-my)*math.cos(turn)
        if boxes.simple(look) and not any(s.width for s in boxes.sides(look)):
            if look.fill:self.c.create_polygon(*at(x,y),*at(x+w,y),*at(x+w,y+h),*at(x,y+h),fill=css.hexa(look.fill),outline='')
        else:
            def draw():return boxes.paint(look,w*2,h*2,self.edges,theme.style.picture).rotate(-angle,Image.Resampling.BICUBIC,expand=True).reduce(2) if angle else boxes.paint(look,w,h,self.edges,theme.style.picture)
            key=theme.version,'title',round(w),round(h)
            if key not in self.panes:self.panes[key]=self.photo(draw())
            self.shown_panes.add(key)
            self.c.create_image(mx,my,image=self.panes[key])
        back=css.hexa(look.fill) if look.fill and not look.layers else ''
        self.c.create_text(*at(x+pad[3]+(w-pad[1]-pad[3])/2,y+pad[0]+(h-pad[0]-pad[2])/2),text=words,font=f,angle=-angle,anchor='center',fill=theme.readable(theme.solid(look.color),back))

def blend(a,b,share):
    """A color between two others."""
    return theme.Fixed(css.hexa([round(x*share+y*(1-share)) for x,y in zip(css.color(str(a)),css.color(str(b)))]))

def draw_icon(im,name,color):
    """A page link's icon, near the top of its button."""
    n=4
    mask=Image.new('L',(24*n,24*n))
    pen=ImageDraw.Draw(mask)
    def line(*xy,w=2.2):
        xy=[v*n for v in xy]
        pen.line(xy,255,round(w*n),'curve')
    def ring(r,w):pen.ellipse(((12-r)*n,(12-r)*n,(12+r)*n,(12+r)*n),None,255,round(w*n))
    if name=='home':
        for x in (4,13):
            for y in (4,13):pen.rectangle((x*n,y*n,(x+7)*n-1,(y+7)*n-1),255)
    elif name=='activity':line(3,13,7,13,10,5,14,19,17,13,21,13)
    elif name=='settings':
        ring(7.5,3)
        for i in range(8):
            a=math.pi*i/4
            line(12+7*math.cos(a),12+7*math.sin(a),12+10*math.cos(a),12+10*math.sin(a),w=2.6)
    elif name=='import':line(12,3,12,15);line(7,10,12,15,17,10);line(4,20,20,20)
    elif name=='export':line(12,15,12,3);line(7,8,12,3,17,8);line(4,20,20,20)
    elif name=='review':line(6,21,6,3);pen.polygon([v*n for v in (6,3,19,7.5,6,12)],255)
    else:ring(9,2.2);line(12,16,12,8);line(8.5,11.5,12,8,15.5,11.5)
    mask=mask.resize((20,20),Image.Resampling.LANCZOS)
    im.paste(Image.new('RGBA',mask.size,tuple(color[:3])+(255,)),((im.width-20)//2,3),mask)

_installed=None
def installed(widget):
    """The fonts on this PC, in lower case. Asked for again after a style brings its own."""
    global _installed
    if _installed is None or _installed[0]!=lettering.added:
        # Names that start with @ are for vertical text.
        _installed=lettering.added,{name.casefold() for name in font.families(widget)}
    return _installed[1]
