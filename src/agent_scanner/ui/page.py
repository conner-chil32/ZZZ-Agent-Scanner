"""A view that takes the place of the dashboard until it is closed."""
from tkinter import ttk

from agent_scanner.ui.steady import steady

class Page:
    title=''
    # Its link in the header.
    key=''

    def __init__(self,app):
        self.app=app
        app.page=self
        app.layout.hide()
        app.header.show(self.key)
        self.win=ttk.Frame(app.root)
        self.win.pack(fill='both',expand=True)
        self.footer=ttk.Frame(self.win,padding=(18,10))
        self.footer.pack(side='bottom',fill='x')
        self.escape=app.root.bind('<Escape>',lambda e:self.close(),add='+')
        self.build()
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
        with steady(app):
            app.page=None
            self.win.destroy()
            if restore:app.layout.show()
