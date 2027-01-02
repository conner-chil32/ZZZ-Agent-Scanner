"""App name and page links, shown above every page except the dashboard."""
import tkinter as tk

from PIL import ImageTk

from agent_scanner.ui import lettering, theme
from agent_scanner.ui.painter import TABS, Painter

class Header(Painter):
    low=True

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

    def head_height(self):
        """The same height as on the dashboard, which a tall canvas would otherwise be measured against."""
        unit,value=theme.look('.top').height or ('px',72)
        return max(56,min(160,round(value))) if unit=='px' else 72

    def hide(self):
        self.visible=False
        self.c.pack_forget()

    def refresh(self,*args):
        if self.visible and self.job is None:self.job=self.c.after(30,self.draw)

    def draw(self):
        self.job=None
        if not self.visible or self.c.winfo_width()<100:return
        self.start()
        height=self.tall()
        if int(self.c['height'])!=height:self.c.configure(height=height)
        self.links_and_name()
        self.finish()

    def tall(self):
        kind=theme.look('.top').get('--layout')
        return TABS if kind=='tabs' else 72 if kind=='banner' else self.head_height() if kind=='icons' else max(72,self.head_height())

    def links_and_name(self):
        kind=theme.look('.top').get('--layout')
        if kind=='banner':
            self.part('.top',0,0,self.w,72)
            if not self.sticker or self.version!=theme.version:
                self.version=theme.version
                self.sticker=ImageTk.PhotoImage(lettering.sticker(112),master=self.c)
            self.c.create_image(20,3,image=self.sticker,anchor='nw')
            self.nav(34)
        else:self.masthead(self.head_height())
