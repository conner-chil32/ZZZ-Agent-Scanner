"""Styles: every style as a small dashboard. Clicking one uses it straight away."""
import tkinter as tk
from tkinter import ttk

from PIL import ImageTk

from agent_scanner.ui import controls, style_editor, styles, theme
from agent_scanner.ui.page import Page
from agent_scanner.ui.pages import BORDERS, Canvas
from agent_scanner.ui.painter import MONO, PLAIN, Painter
from agent_scanner.ui.planet_pages import PlanetCanvas
from agent_scanner.ui.preview import BAR, HEIGHT, WIDTH, Preview

# The room between styles, around a picture, and for the name under it.
GAP,EDGE,NAME=16,8,40
# The font of the title, where it is not the usual one.
TITLES={'Cover Story':'Barlow Condensed','Random Play':'Barlow Condensed','Night Signal':MONO,'Olive Drab':PLAIN,'Wanted':'Cinzel','The Lineup':'Zen Dots'}

class StylesView(Page):
    title='Styles'
    # It belongs to Settings, and goes back there.
    key='settings'

    def build(self):
        self.footer.destroy()
        app=self.app
        app.root.unbind('<Escape>',self.escape)
        self.escape=app.root.bind('<Escape>',lambda e:app.settings(),add='+')
        canvas=tk.Canvas(self.win,highlightthickness=0,bd=0)
        canvas.pack(fill='both',expand=True)
        self.board=Board(app,canvas)

    def sync(self):self.board.refresh()

    def close(self,restore=True):
        self.board.stop()
        super().close(restore)

class Small:
    """One style's dashboard, drawn by the app's own code on made-up agents."""

    def __init__(self,board,key):
        self.board,self.key=board,key
        # What it shows, and the last thing that was asked for.
        self.made=self.asked=None
        self.c=c=tk.Canvas(board.c,highlightthickness=0,bd=0,cursor='hand2',takefocus=1)
        for event in ('<Button-1>','<Return>','<space>'):c.bind(event,lambda e:board.choose(key))
        c.bind('<MouseWheel>',board.wheel)
        for event in ('<FocusIn>','<FocusOut>'):c.bind(event,board.refresh)

    def place(self,x,y,w,h):
        self.c.place(x=x,y=y,width=w,height=h)
        style=styles.find(self.key)
        asked=styles.stamp(style) if style.id else None,bool(self.board.a.dark.get()),w,h
        if asked==self.asked:return
        self.asked=asked
        # Something to look at until the real one is drawn.
        self.photo=ImageTk.PhotoImage(controls.cover(self.key,w,h),master=self.c)
        self.c.delete('all')
        self.c.create_image(0,0,image=self.photo,anchor='nw')

    def draw(self):
        self.made=self.asked
        _,dark,w,h=self.asked
        try:
            self.view=Preview(self.board.a,self.c)
            self.view.fit_to(0,0,w,h)
            self.view.render(styles.find(self.key),dark)
        except Exception:
            # Whatever is in a style, it must still be possible to choose another.
            self.c.delete('all')
            self.c.create_image(0,0,image=self.photo,anchor='nw')

class Board(PlanetCanvas,Canvas,Painter):
    page_area='.styles'

    def __init__(self,app,canvas):
        super().__init__(app,canvas)
        self.job=self.next=None
        self.open=True
        # The first row on the page, or None to start at the style in use, and how many fit.
        self.first=None
        self.fits=self.rows=1
        self.areas=[]
        self.small={}
        self.bar=self.buttons['scroll']=ttk.Scrollbar(canvas,command=self.scroll)
        canvas.bind('<Configure>',self.refresh)
        canvas.bind('<MouseWheel>',self.wheel)
        canvas.bind('<Button-1>',lambda e:self.at(e) and self.choose(self.at(e)))
        canvas.bind('<Motion>',lambda e:canvas.configure(cursor='hand2' if self.at(e) else ''))
        self.refresh()

    def stop(self):
        self.open=False
        for job in (self.job,self.next):
            if job is not None:self.c.after_cancel(job)

    def refresh(self,*args):
        if self.open and self.job is None:self.job=self.c.after(30,self.draw)

    def choose(self,key):
        app=self.a
        if key==app.style_key:return
        # Draws this page again too.
        app.choose_style(key)
        app.save_settings()

    def draw(self):
        self.job=None
        if self.c.winfo_width()<400 or self.c.winfo_height()<300:return
        self.start()
        self.areas=[]
        self.behind(self.h)
        design=self.a.design
        olive=design=='Olive Drab'
        if design=='The Stage':self.on_sky()
        # The Style Editor has no real scrollbars.
        elif isinstance(self.bar,ttk.Scrollbar):self.bar.configure(style='Vertical.TScrollbar')
        if olive:self.sheet(12,-1,self.w-24,self.h-11)
        side=28 if design=='The Stage' else 24
        end=self.h-(24 if olive else 16)
        y=14
        self.push('.button','back',side,y,112,34,'‹  Settings',self.a.settings,size=13)
        right=self.w-side
        for key,text,fn in (('import style','Import style…',lambda:style_editor.bring_in(self.a)),('customize','Style Editor…',lambda:style_editor.open_editor(self.a))):
            right-=126
            self.push('.button',key,right,y,126,34,text,fn,size=13)
            right-=8
        size=18 if olive else 24 if design in ('The Stage','Night Signal','Wanted','The Lineup') else 34
        face=TITLES.get(design)
        x=side+130
        slant=design in ('Cover Story','Random Play')
        self.words('h2',x,y+17,'Styles',size,self.fg,face,right-x,italic=slant,bold=True)
        look=theme.look(self.named('h2'))
        x+=self.lettered(look,size,face,slant,True)[1].measure(self.case(look,'Styles'))+20
        if right-x>150:self.words('.note',x,y+19,'Click one to use it.',13,self.muted,width=right-x)
        self.shelves(side,66,self.w-2*side,end-66)
        self.finish()

    def shelves(self,x,y,width,room):
        """The styles in rows, as many as fit."""
        every=theme.every()
        across=max(2,min(5,round(width/290)))
        self.rows=-(-len(every)//across)
        def sizes(width):
            wide=(width-GAP*(across-1))//across
            return wide,round((wide-2*EDGE)*(HEIGHT+BAR)/WIDTH)
        wide,tall=sizes(width)
        self.fits=max(1,(room+GAP)//(tall+EDGE+NAME+GAP))
        if self.rows>self.fits:
            wide,tall=sizes(width-22)
            self.fits=max(1,(room+GAP)//(tall+EDGE+NAME+GAP))
            self.bar.place(x=x+width-16,y=y,width=6 if self.a.design=='The Stage' else 16,height=room)
            self.used.add('scroll')
        if self.first is None:self.first=next((i//across for i,(key,_) in enumerate(every) if key==self.a.style_key),0)-self.fits+1
        self.first=max(0,min(self.first,self.rows-self.fits))
        if self.rows>self.fits:self.bar.set(self.first/self.rows,(self.first+self.fits)/self.rows)
        high=tall+EDGE+NAME
        shown=[]
        for i,(key,name) in enumerate(every):
            row=i//across-self.first
            if not 0<=row<self.fits:continue
            shown.append(key)
            self.card_of(key,name,x+i%across*(wide+GAP),y+row*(high+GAP),wide,high,tall)
        self.tidy(shown)

    def card_of(self,key,name,x,y,w,h,tall):
        on=key==self.a.style_key
        states=('on',) if on else ()
        self.put('.choice',x,y,w,h,self.card,self.line,states=states)
        color=self.accent if on else self.fg
        if on and not any(b in theme.look(self.named('.choice'),'on') for b in BORDERS) or self.is_focused(key):
            self.c.create_rectangle(x,y,x+w,y+h,outline=theme.tint(color),width=3)
        middle=y+EDGE+tall+NAME/2-1
        note='In use' if on else 'Yours' if key not in theme.DESIGNS else ''
        room=w-2*EDGE-4-(self.wide('.choice .note',note,13)+10 if note else 0)
        self.words('.choice .name',x+EDGE+2,middle,name,16,color,width=room,bold=True,states=states)
        if note:self.words('.choice .note',x+w-EDGE-2,middle,note,13,self.accent if on else self.muted,anchor='e',states=states)
        self.areas.append((x,y,w,h,key))
        self.picture(key,x+EDGE,y+EDGE,w-2*EDGE,tall)

    # The pictures. These are canvases of their own, so they stay when the page is drawn again.

    def is_focused(self,key):return key in self.small and self.c.focus_get() is self.small[key].c

    def picture(self,key,x,y,w,h):
        if key not in self.small:self.small[key]=Small(self,key)
        self.small[key].place(x,y,w,h)

    def tidy(self,shown):
        for key in list(self.small):
            if key not in shown:self.small[key].c.place_forget()
            if not styles.find(key):self.small.pop(key).c.destroy()
        if self.next is not None:self.c.after_cancel(self.next)
        self.waiting=[self.small[key] for key in shown if self.small[key].made!=self.small[key].asked]
        self.next=self.c.after(60,self.draw_next) if self.waiting else None

    def draw_next(self):
        """One at a time, so the page can be used in between."""
        self.next=None
        self.waiting.pop(0).draw()
        if self.waiting:self.next=self.c.after(10,self.draw_next)

    # Mouse and scrolling

    def at(self,event):
        return next((key for x,y,w,h,key in self.areas if x<=event.x<x+w and y<=event.y<y+h),None)

    def wheel(self,event):self.go(self.first+(-1 if event.delta>0 else 1))

    def go(self,first):
        first=max(0,min(first,self.rows-self.fits))
        if first!=self.first:
            self.first=first
            self.refresh()

    def scroll(self,kind,amount,what=''):
        self.go(round(float(amount)*self.rows) if kind=='moveto' else self.first+int(amount)*(self.fits if what=='pages' else 1))
