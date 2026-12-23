"""A view that takes the place of the dashboard until it is closed."""
from tkinter import ttk

from agent_scanner.ui import screens
from agent_scanner.ui.widgets import btn

class Page:
    title=''

    def __init__(self,app):
        self.app=app
        app.page=self
        self.from_dashboard=app.layout.visible
        app.layout.hide()
        app.split.pack_forget()
        app.banner.pack(fill='x')
        for button in (app.settings_button,app.tree_button):button.pack_forget()
        self.win=ttk.Frame(app.root)
        self.win.pack(fill='both',expand=True)
        self.footer=ttk.Frame(self.win,padding=(18,10))
        self.footer.pack(side='bottom',fill='x')
        btn(self.footer,'Back to dashboard' if self.from_dashboard else 'Back to scan setup',self.close,True).pack(side='right')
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
        """Leave the page. With restore, go back to the view it was opened from."""
        app=self.app
        app.root.unbind('<Escape>',self.escape)
        app.page=None
        self.win.destroy()
        app.settings_button.pack(before=app.home_button,side='right',padx=12,pady=6)
        app.tree_button.pack(after=app.home_button,side='right')
        screens.banner(app)
        if not restore:return
        if self.from_dashboard:app.layout.show()
        else:
            app.split.pack(fill='both',expand=True)
            app.root.after_idle(app.render_frame)
