"""App name and page links, shown above every page except the dashboard."""
import tkinter as tk

from PIL import ImageTk

from agent_scanner.ui import lettering, theme
from agent_scanner.ui.painter import BLACK, ORANGE, TABS, Painter

class Header(Painter):
    def __init__(self,app):
        super().__init__(app,tk.Canvas(app.root,highlightthickness=0,bd=0,height=72))
        self.sticker=None
        self.job=None
        self.version=0
        self.visible=False
        self.c.bind('<Configure>',self.refresh)
        # Status changes when a scan pauses, ends or finds something to review.
        for v in (app.status,app.meta):v.trace_add('write',self.refresh)

    def show(self,here):
        self.here=here
        self.visible=True
        self.c.pack(fill='x')
        self.refresh()

    def hide(self):
        self.visible=False
        self.c.pack_forget()

    def refresh(self,*args):
        if self.visible and self.job is None:self.job=self.c.after(30,self.draw)

    def draw(self):
        self.job=None
        if not self.visible or self.c.winfo_width()<100:return
        self.start()
        height=TABS if self.plain else 72
        if int(self.c['height'])!=height:self.c.configure(height=height)
        if self.a.design=='Random Play':
            self.box(0,0,self.w,self.h,BLACK)
            if not self.sticker or self.version!=theme.version:
                self.version=theme.version
                self.sticker=ImageTk.PhotoImage(lettering.sticker(112),master=self.c)
            self.c.create_image(20,3,image=self.sticker,anchor='nw')
            self.nav(17)
            self.box(0,69,self.w,3,ORANGE)
        else:self.masthead()
        self.finish()
