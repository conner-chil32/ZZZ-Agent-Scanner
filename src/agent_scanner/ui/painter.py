"""Drawing shared by the dashboard and the header above every other page."""
import tkinter as tk
from tkinter import font

from PIL import Image, ImageTk

from agent_scanner import VERSION
from agent_scanner.ui import theme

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

class Painter:
    # The page link to highlight.
    here='home'

    def __init__(self,app,canvas):
        self.a=app
        self.c=c=canvas
        self.buttons={}
        self.commands={}
        self.fonts={}
        self.used=set()
        # Boxes drawn so far, to check that text on them can be read.
        self.plates=[]
        # The part of the background picture behind this canvas, and the pieces of it on screen.
        self.view=None
        self.panes={}
        self.shown_panes=set()

    def start(self):
        """Clear the canvas and take the current size and colors."""
        a=self.a
        self.w,self.h=self.c.winfo_width(),self.c.winfo_height()
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=theme.palette(a.design,a.dark.get())
        self.warn='#ff9090' if a.dark.get() else RED
        self.plain=a.design=='Olive Drab'
        if self.plain:self.warn='#ffb98c' if a.dark.get() else '#96121f'
        # The lit and shaded edges of a raised box.
        self.edges=theme.edges(a.dark.get())
        self.c.configure(bg=self.bg)
        self.c.delete('all')
        self.used=set()
        self.plates=[]
        self.shown_panes=set()
        self.background()

    def background(self):
        """Put a custom style's picture behind the page. It lines up between the header and the page under it."""
        root=self.a.root
        view=theme.wall((root.winfo_width(),root.winfo_height()),self.bg) if self.w>1 and self.h>1 else None
        if view is None:
            self.view=None
            return
        x,y=self.c.winfo_rootx()-root.winfo_rootx(),self.c.winfo_rooty()-root.winfo_rooty()
        self.view=view.crop((x,y,x+self.w,y+self.h))
        self.pane(0,0,self.w,self.h)

    def pane(self,x,y,w,h,color=None,solid=0):
        """Part of the background picture, with a color over it."""
        x,y,w,h=map(int,(x,y,w,h))
        key=theme.version,self.w,self.h,x,y,w,h,color,solid
        if key not in self.panes:
            piece=self.view.crop((x,y,x+w,y+h))
            if color:piece=Image.blend(piece,Image.new('RGB',piece.size,color),solid)
            self.panes[key]=ImageTk.PhotoImage(piece,master=self.c)
        self.shown_panes.add(key)
        self.c.create_image(x,y,image=self.panes[key],anchor='nw')

    def fill(self,x,y,w,h,color,outline=''):
        """A plain box. Large ones let some of the background picture through."""
        color=theme.tint(color)
        if theme.active and color:self.plates.append((x,y,x+w,y+h,color))
        if self.view is not None and color in (self.bg,self.card) and w>=150 and h>=90:
            self.pane(x,y,w,h,color,.35 if color==self.bg else .8)
            color=''
        self.c.create_rectangle(x,y,x+w,y+h,fill=color,outline=theme.tint(outline))

    def readable(self,color,x,y):
        """A text color that can be read on whatever is drawn at this spot."""
        color=theme.tint(color)
        if not theme.active:return color
        return theme.readable(color,next((c for l,t,r,b,c in reversed(self.plates) if l<=x<=r and t<=y<=b),self.bg))

    def finish(self):
        """Hide the buttons this drawing did not use."""
        for k,b in self.buttons.items():
            if k not in self.used:b.place_forget()
        self.panes={k:v for k,v in self.panes.items() if k in self.shown_panes}

    def box(self,x,y,w,h,color,edge='',r=0):
        if r:
            color,edge=theme.tint(color),theme.tint(edge)
            if theme.active and color:self.plates.append((x,y,x+w,y+h,color))
            self.c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=color,outline=edge,smooth=True)
        else:self.fill(x,y,w,h,color,edge)

    def bevel(self,x,y,w,h,up=True,color=None):
        """A raised box, or a sunken one, with one pixel edges."""
        x,y,w,h=map(int,(x,y,w,h))
        light,dark=self.edges if up else self.edges[::-1]
        self.fill(x,y,w,h,color or (self.bg if up else self.card))
        self.c.create_line(x,y+h-1,x,y,x+w,y,fill=light)
        self.c.create_line(x,y+h-1,x+w-1,y+h-1,x+w-1,y-1,fill=dark)

    def segments(self,x,y,w,h,part):
        """A progress bar made of blocks."""
        self.bevel(x,y,w,h,False)
        gap=2 if h<18 else 3
        for i in range(int((w-2*gap)*part/10+.5)):self.box(x+gap+1+i*10,y+gap,6,h-2*gap-1,self.accent)

    def tick(self,x,y,on):
        self.bevel(x,y,14,14,False)
        if on:self.c.create_line(x+3,y+6,x+6,y+10,x+11,y+3,fill=self.accent,width=2)

    def font(self,size,italic=False,face=None,bold=False):
        face=face or (PLAIN if self.plain else SANS)
        key=(face,-size,'normal' if face==MONO or face==PLAIN and not bold else 'bold italic' if italic else 'bold')
        if key not in self.fonts:self.fonts[key]=font.Font(root=self.c,font=key)
        return self.fonts[key]

    def measure(self,value,size,italic=False,face=None,bold=False):
        return self.font(size,italic,face,bold).measure(value)

    def text(self,x,y,value,size=15,color=None,face=None,width=None,italic=False,anchor="w",angle=0,bold=False):
        f=self.font(size,italic,face,bold)
        value=str(value).replace('\n',' ')
        if width and f.measure(value)>width:
            low,high=0,len(value)
            while low<high:
                mid=(low+high+1)//2
                if f.measure(value[:mid]+'…')<=width:low=mid
                else:high=mid-1
            value=value[:low]+'…'
        near=0 if angle or anchor=='center' else -4 if anchor=='e' else 4
        self.c.create_text(x,y,anchor=anchor,text=value,font=f,fill=self.readable(color or self.fg,x+near,y),angle=angle)

    def button(self,key,x,y,w,h,text,fn,bg=None,fg=None,enabled=True,size=None):
        if key not in self.buttons:
            self.buttons[key]=tk.Button(self.c,command=lambda:self.commands[key](),relief='flat',borderwidth=0,highlightthickness=1,padx=0,pady=0)
        b=self.buttons[key]
        color=theme.tint(bg or self.line)
        fg=theme.readable(theme.tint(fg or self.fg),color)
        self.commands[key]=fn
        if self.plain:
            self.plain_button(b,x,y,w,h,text,bg,fg,enabled,size or 13)
            self.used.add(key)
            return
        b.configure(anchor='center',padx=0,text=text,bg=color,fg=fg or self.fg,
                    disabledforeground=self.muted,highlightbackground=color,highlightcolor=self.fg,
                    activebackground=self.accent,activeforeground=self.bg,
                    font=(SANS,-size if size else -14 if w>=100 else -13,'bold italic' if self.a.design=='Random Play' else 'bold'),cursor='hand2' if enabled else '',
                    state='normal' if enabled else 'disabled')
        b.place(x=x,y=y,width=w,height=h)
        self.used.add(key)

    def plain_button(self,b,x,y,w,h,text,bg,fg,enabled,size):
        """Olive Drab's buttons: raised, with the words on the left when there is room."""
        color=bg or self.bg
        self.bevel(x,y,w,h,color=color)
        wide=w>=self.measure(text,size)+34
        b.configure(anchor='w' if wide else 'center',padx=8 if wide else 0,text=text,bg=color,fg=fg or self.fg,disabledforeground=self.muted,
                    highlightbackground=color,highlightcolor=self.accent,activebackground=self.line,activeforeground=self.fg,
                    font=self.font(size),cursor='hand2' if enabled else '',state='normal' if enabled else 'disabled')
        b.place(x=x+1,y=y+1,width=w-2,height=h-2)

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
        if a.updates.release:links.append(('new_version','Update app' if self.plain else 'Update',a.updates.show,free))
        return links

    def tabs(self):
        """Page links as a row of tabs. The open one joins the page below it."""
        x=14
        self.box(12,TABS-1,self.w-24,0,'',self.edges[0])
        for key,text,fn,enabled in self.links():
            here=key==self.here
            width=self.measure(text,13)+24
            flags=key=='review' and self.a.records.queue and enabled
            y=5 if here else 8
            self.button(key,x,y,width,TABS-y-(0 if here else 1),text,fn,None,self.accent if here or key=='new_version' else self.warn if flags else self.fg,enabled,13)
            if here:
                # Covers the line under it.
                self.buttons[key].configure(disabledforeground=self.accent,activeforeground=self.accent)
                self.buttons[key].place(height=TABS-y+1)
            x+=width+1

    def nav(self,y):
        """Page links, right aligned. Returns the left edge."""
        a=self.a
        pop=a.design=='Random Play'
        night=a.design=='Night Signal'
        flags=len(a.records.queue)
        items=self.links()
        widths=[self.measure(t,13,pop)+(24 if self.w>=1000 else 18) for _,t,_,_ in items]
        gap=6 if pop else 2
        x=left=self.w-20-sum(widths)-gap*(len(items)-1)
        for (key,text,fn,enabled),width in zip(items,widths):
            here=key==self.here
            bg=(ORANGE if here else BLACK) if pop else self.fg if here and not night else self.bg
            fg=(BLACK if here else WHITE) if pop else self.accent if here and night else self.bg if here else self.fg
            if key=='review' and flags and enabled and not here:fg=PINK if pop else self.warn
            if key=='new_version':fg=ORANGE if pop else self.accent
            self.button(key,x,y,width,34,text,fn,bg,fg,enabled,13)
            if pop and not enabled:self.buttons[key].configure(disabledforeground='#a89c8c')
            if here and not enabled:self.buttons[key].configure(disabledforeground=self.buttons[key]['fg'])
            if here and night:self.box(x,y+35,width,2,self.accent)
            x+=width+gap
        return left

    def masthead(self):
        """App name, page links and a rule, for the styles where the dashboard and pages share them."""
        w=self.w
        if self.a.design=='Cover Story':
            self.box(0,0,w,8,RED)
            left=self.nav(20)
            self.text(20,39,'AGENT SCANNER',min(50,int((left-34)/5.6)),self.fg,'Barlow Condensed',left-30,True)
            self.box(20,66,w-40,4,self.fg)
        elif self.plain:self.tabs()
        else:
            left=self.nav(17)
            self.text(20,36,'///',28,self.accent,MONO)
            self.text(80,36,'AGENT SCANNER',30 if left>300 else 24,self.fg,'Barlow Condensed',left-88)
            if left>390:self.text(272,38,'V'+VERSION,13,self.muted,MONO)
            self.box(0,70,w,1,self.line)
