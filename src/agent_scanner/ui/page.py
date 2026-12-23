"""A view that takes the place of the dashboard until it is closed."""
from tkinter import ttk

from agent_scanner.ui import screens
from agent_scanner.ui.widgets import btn

class Page:
    title=''

    def __init__(self,app):
        self.app=app
        app.page=self
        app.layout.hide()
        app.banner.pack(fill='x')
        self.win=ttk.Frame(app.root)
        self.win.pack(fill='both',expand=True)
        self.footer=ttk.Frame(self.win,padding=(18,10))
        self.footer.pack(side='bottom',fill='x')
        btn(self.footer,'Back to dashboard',self.close,True).pack(side='right')
        self.escape=app.root.bind('<Escape>',lambda e:self.close(),add='+')
        self.build()
        screens.banner(app)
        self.win.focus_set()

    def build(self):
        """Fill self.win and self.footer."""

    # The app calls these on whichever page is open.
    def lock(self):
        """A scan started or ended."""
    def sync(self):
        """Settings changed somewhere else."""
    def logged(self):
        """A line was added to the activity log."""
    def captured(self):
        """There is a new screenshot."""

    def close(self,restore=True):
        """Leave the page. Without restore, the caller shows something else."""
        app=self.app
        app.root.unbind('<Escape>',self.escape)
        app.page=None
        self.win.destroy()
        screens.banner(app)
        if restore:app.layout.show()
