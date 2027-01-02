"""Check for, download and install a new version. The user starts every download."""
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from agent_scanner import VERSION, updates
from agent_scanner.ui import dialogs
from agent_scanner.ui.widgets import btn, label, open_path

PRIVACY=('This only downloads. The app asks GitHub for its public list of versions, and never sends your account, scans, '
         'settings or version. As with any website, GitHub can see your IP address.')

class Updates:
    """What is known about new versions. Work runs on its own thread and reports through the app's events."""
    def __init__(self,app):
        self.app=app
        # idle, checking, current, available, downloading, ready or failed
        self.state='idle'
        self.release=None
        self.path=None
        self.part=0
        self.problem=''
        self.stop=threading.Event()
        self.dialog=None

    def start(self):
        """Tidy up after the last update, then look for a new one if the user allows it."""
        try:updates.tidy()
        except OSError:pass
        if self.app.prefs.get('updates',True):self.check()

    def run(self,state,work):
        self.state=state
        self.problem=''
        self.stop=stop=threading.Event()
        events=self.app.events
        def job():
            try:result=work(stop)
            except updates.Cancelled:events.put(('update','cancelled',None))
            except updates.UpdateError as error:events.put(('update','failed',str(error)))
            except Exception as error:events.put(('update','failed',f'{type(error).__name__}: {error}'))
            else:events.put(('update',state,result))
        threading.Thread(target=job,name='update',daemon=True).start()
        self.changed()

    def check(self):
        if self.state not in ('checking','downloading','ready'):self.run('checking',lambda stop:updates.check())

    def download(self):
        if self.state in ('checking','downloading') or not self.release or not self.release.name:return
        release=self.release
        self.part=0
        last=[0]
        def progress(part):
            now=time.monotonic()
            if now-last[0]<.2:return
            last[0]=now
            self.app.events.put(('update','progress',part))
        self.run('downloading',lambda stop:updates.download(release,progress,stop.is_set))

    def receive(self,kind,value):
        """Take a report from the thread. Runs on the interface's thread."""
        if kind=='progress':
            if self.state=='downloading':self.part=value
        elif kind=='checking':
            self.release=value
            self.state='available' if value else 'current'
            if value:self.app.line(f'Version {value.version} is available.')
        elif kind=='downloading':
            self.path=value
            self.state='ready'
            self.app.line(f'Update saved to {value}')
        elif kind=='cancelled':self.state='available'
        else:
            self.state='failed'
            self.problem=value
            self.app.line('Update: '+value)
        self.changed()

    def changed(self):
        self.app.layout.refresh()
        self.app.header.refresh()
        if self.dialog:self.dialog.refresh()

    def install(self):
        """Close the app and open the installer."""
        app=self.app
        parent=self.dialog.win if self.dialog else app.root
        if app.running or app.editor:
            messagebox.showinfo('Install update','Finish the scan first.' if app.running else 'Close Manual review first.',parent=parent)
        elif messagebox.askokcancel('Install update','Agent Scanner will close and Setup will open. Your scans and settings are kept.',parent=parent):
            app.installer=self.path
            app.close()

    def show(self):
        if self.dialog:
            self.dialog.win.lift()
            self.dialog.win.focus_set()
            return
        self.dialog=Dialog(self)
        if self.state in ('idle','current','failed') and not self.release:self.check()

class Dialog:
    def __init__(self,updates):
        self.updates=updates
        self.app=app=updates.app
        self.win=win=tk.Toplevel(app.root)
        win.title('Updates')
        win.transient(app.root)
        win.resizable(False,False)
        self.contents(win)
        win.bind('<Escape>',lambda e:self.close())
        win.protocol('WM_DELETE_WINDOW',self.close)
        self.refresh()
        dialogs.dress(app,win)
        win.update_idletasks()
        x=app.root.winfo_rootx()+(app.root.winfo_width()-win.winfo_reqwidth())//2
        y=app.root.winfo_rooty()+(app.root.winfo_height()-win.winfo_reqheight())//2
        win.geometry(f'+{max(0,x)}+{max(0,y)}')
        self.go.focus_set()

    def contents(self,win):
        panel=ttk.Frame(win,padding=20)
        panel.pack(fill='both',expand=True)
        self.title=label(panel,'','Title.TLabel')
        self.title.pack(anchor='w')
        self.detail=label(panel,'',wraplength=470,justify='left')
        self.detail.pack(anchor='w',pady=(4,10))
        self.bar=ttk.Progressbar(panel,maximum=1,length=470)
        self.bar.pack(fill='x')
        self.auto=tk.BooleanVar(win,value=self.app.prefs.get('updates',True))
        ttk.Checkbutton(panel,text='Check when the app opens',variable=self.auto,command=self.remember).pack(anchor='w',pady=(12,4))
        label(panel,PRIVACY,'Small.TLabel',wraplength=470,justify='left').pack(anchor='w')
        actions=ttk.Frame(panel)
        actions.pack(fill='x',pady=(18,0))
        self.go=btn(actions,'',lambda:self.action(),True)
        self.go.pack(side='right')
        self.news=btn(actions,"What's new",lambda:webbrowser.open(self.updates.release.page))
        self.news.pack(side='right',padx=8)
        btn(actions,'Close',self.close).pack(side='left')

    def remember(self):
        self.app.prefs['updates']=self.auto.get()
        self.app.save_settings()

    def refresh(self):
        u=self.updates
        r=u.release
        megabytes=f'{r.size/1e6:.0f} MB' if r else ''
        title,detail,button,action=None,None,'Check again',u.check
        if u.state in ('idle','checking'):title,detail,button='Checking for updates',f'You have version {VERSION}.','Checking…'
        elif u.state=='current':title,detail='You are up to date',f'Version {VERSION} is the newest version.'
        elif u.state=='available' and r.name:
            title,detail=f'Version {r.version} is available',f'You have version {VERSION}. The download is {megabytes}.'
            button,action='Download',u.download
        elif u.state=='available':
            why='No download was found for this PC.' if updates.package() else 'You are running from source, so update your copy of the code.'
            title,detail=f'Version {r.version} is available',f'You have version {VERSION}. {why}'
            button,action='Open download page',lambda:webbrowser.open(r.page)
        elif u.state=='downloading':
            title,detail=f'Downloading version {r.version}',f'{u.part:.0%} of {megabytes}. You can close this window and keep using the app.'
            button,action='Cancel download',u.stop.set
        elif u.state=='ready' and r.setup:
            title,detail=f'Version {r.version} is ready','The download was checked against GitHub. Installing closes the app.'
            button,action='Install…',u.install
        elif u.state=='ready':
            title=f'Version {r.version} is ready'
            detail=f'Saved to {u.path}\n\nExtract it to a new folder, then copy your scans folder across.'
            button,action='Show in folder',lambda:open_path(u.path.parent)
        else:
            title,detail='The update did not work' if r else 'Could not check for updates',u.problem
            if r and r.name:button,action='Try again',u.download
        dialogs.say(self.title,title)
        dialogs.say(self.detail,detail)
        self.action=action
        dialogs.say(self.go,button)
        self.go.configure(state='disabled' if u.state in ('idle','checking') else 'normal')
        self.news.configure(state='normal' if r else 'disabled')
        self.bar.configure(value=1 if u.state=='ready' else u.part if u.state=='downloading' else 0)

    def close(self):
        self.updates.dialog=None
        self.win.destroy()
