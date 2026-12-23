"""Drawing shared by the dashboard and the header above every other page."""
import tkinter as tk
from tkinter import font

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
        self.scans=tk.Menu(c,tearoff=0,font=(SANS,-14))
        self.scans.add_command(label='Open scan…',command=app.open_scan)
        self.scans.add_command(label='Import JSON as a new scan…',command=app.import_scan)
        self.scans.add_separator()
        self.scans.add_command(label='Open scan folder',command=app.open_scan_folder)

    def start(self):
        """Clear the canvas and take the current size and colors."""
        a=self.a
        self.w,self.h=self.c.winfo_width(),self.c.winfo_height()
        _,_,night,day=theme.DESIGNS[a.design]
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=night if a.dark.get() else day
        self.warn='#ff9090' if a.dark.get() else RED
        self.c.configure(bg=self.bg)
        self.c.delete('all')
        self.used=set()

    def finish(self):
        """Hide the buttons this drawing did not use."""
        for k,b in self.buttons.items():
            if k not in self.used:b.place_forget()

    def box(self,x,y,w,h,color,edge='',r=0):
        if r:
            self.c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=color,outline=edge,smooth=True)
        else:self.c.create_rectangle(x,y,x+w,y+h,fill=color,outline=edge)

    def font(self,size,italic=False,face=SANS):
        key=(face,-size,'normal' if face==MONO else 'bold italic' if italic else 'bold')
        if key not in self.fonts:self.fonts[key]=font.Font(root=self.c,font=key)
        return self.fonts[key]

    def measure(self,value,size,italic=False,face=SANS):
        return self.font(size,italic,face).measure(value)

    def text(self,x,y,value,size=15,color=None,face=SANS,width=None,italic=False,anchor="w",angle=0):
        f=self.font(size,italic,face)
        value=str(value).replace('\n',' ')
        if width and f.measure(value)>width:
            low,high=0,len(value)
            while low<high:
                mid=(low+high+1)//2
                if f.measure(value[:mid]+'…')<=width:low=mid
                else:high=mid-1
            value=value[:low]+'…'
        self.c.create_text(x,y,anchor=anchor,text=value,font=f,fill=color or self.fg,angle=angle)

    def button(self,key,x,y,w,h,text,fn,bg=None,fg=None,enabled=True,size=None):
        if key not in self.buttons:
            self.buttons[key]=tk.Button(self.c,command=lambda:self.commands[key](),relief='flat',borderwidth=0,highlightthickness=1,padx=0,pady=0)
        b=self.buttons[key]
        color=bg or self.line
        self.commands[key]=fn
        b.configure(text=text,bg=color,fg=fg or self.fg,
                    disabledforeground=self.muted,highlightbackground=color,highlightcolor=self.fg,
                    activebackground=self.accent,activeforeground=self.bg,
                    font=(SANS,-size if size else -14 if w>=100 else -13,'bold italic' if self.a.design=='Random Play' else 'bold'),cursor='hand2' if enabled else '',
                    state='normal' if enabled else 'disabled')
        b.place(x=x,y=y,width=w,height=h)
        self.used.add(key)

    def choose_scan(self):
        for i in range(2):self.scans.entryconfigure(i,state='disabled' if self.a.running else 'normal')
        self.drop(self.scans,'scans')

    def drop(self,menu,key,above=False):
        """Open a menu under or above one of the buttons."""
        b=self.buttons[key]
        menu.configure(bg=self.card,fg=self.fg,activebackground=self.accent,activeforeground=self.bg,disabledforeground=self.muted)
        try:menu.tk_popup(b.winfo_rootx(),b.winfo_rooty()+(-menu.winfo_reqheight() if above else b.winfo_height()))
        finally:menu.grab_release()

    def nav(self,y):
        """Page links, right aligned. Returns the left edge."""
        a=self.a
        pop=a.design=='Random Play'
        night=a.design=='Night Signal'
        flags=len(a.records.queue)
        # Manual review can hold unsaved edits, so it is left with its own buttons.
        free=a.editor is None
        locked=a.running and not a.paused
        # Review needs the scan paused, so during a scan this button asks for that first.
        ready=not locked or (flags>0 and a.can_pause)
        title='Pause to review' if locked and ready else 'Review'
        if flags:title+=f' ({flags})'
        items=[('home','Dashboard',a.layout.show if self.here!='home' else self.c.focus_set,free),('activity','Activity',a.show_activity,free),
               ('review',title,a.toggle_pause if locked else a.review_selected,ready and free),
               ('settings','Settings',a.settings,free),('scans','Scans ▾',self.choose_scan,free)]
        widths=[self.measure(t,13,pop)+(24 if self.w>=1000 else 18) for _,t,_,_ in items]
        gap=6 if pop else 2
        x=left=self.w-20-sum(widths)-gap*(len(items)-1)
        for (key,text,fn,enabled),width in zip(items,widths):
            here=key==self.here
            bg=(ORANGE if here else BLACK) if pop else self.fg if here and not night else self.bg
            fg=(BLACK if here else WHITE) if pop else self.accent if here and night else self.bg if here else self.fg
            if key=='review' and flags and enabled and not here:fg=PINK if pop else self.warn
            self.button(key,x,y,width,34,text,fn,bg,fg,enabled,13)
            if pop and not enabled:self.buttons[key].configure(disabledforeground='#a89c8c')
            if here and not enabled:self.buttons[key].configure(disabledforeground=fg)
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
        else:
            left=self.nav(17)
            self.text(20,36,'///',28,self.accent,MONO)
            self.text(80,36,'AGENT SCANNER',30 if left>300 else 24,self.fg,'Barlow Condensed',left-88)
            if left>390:self.text(272,38,'V'+VERSION,13,self.muted,MONO)
            self.box(0,70,w,1,self.line)
