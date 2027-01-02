"""Sign out of HoYoLAB and remove the private data the app keeps on this PC."""
import re
import shutil
import tkinter as tk
import uuid
from tkinter import messagebox, ttk

from agent_scanner import updates
from agent_scanner.paths import BROWSER_PROFILE, STARTUP_LOG, USER_DATA
from agent_scanner.ui import dialogs, lettering, space, styles
from agent_scanner.ui.widgets import btn, label

# On Linux, USER_DATA is ~/AgentScanner, where someone may also have extracted the
# app with its scans. Only ever remove items by name, never the folder itself.

def remove_login():
    """Delete the browser profile. Raises OSError if any of it could not be removed."""
    if BROWSER_PROFILE.exists():
        # Windows refuses to rename a folder in use, so a busy profile is left whole.
        # The new name is shorter, to keep deep browser files within the path limit.
        BROWSER_PROFILE.rename(USER_DATA/('signout-'+uuid.uuid4().hex[:4]))
    # Includes anything an earlier attempt could not finish.
    for folder in USER_DATA.glob('signout-*'):
        if re.fullmatch('signout-[0-9a-f]{4}',folder.name):shutil.rmtree(folder)

def remove_cache():
    """Delete cached portraits and shadows, pictures added for agents, custom styles, scan times, downloaded installers and the last startup error."""
    folders=[USER_DATA/'Portraits',USER_DATA/'Art',styles.FOLDER,lettering.CACHE,space.CACHE]
    files=[p for folder in folders for p in folder.glob('*.png') if re.fullmatch('[0-9a-f]{64}',p.stem)]
    styles.delete_all()
    files+=[p for p in USER_DATA.glob('last-full-*.seconds') if re.fullmatch(r'last-full-\d+',p.stem)]
    for path in files+[STARTUP_LOG]:path.unlink(missing_ok=True)
    updates.tidy(True)
    # Copies of the fonts in styles. Windows holds on to the ones in use until the app closes.
    for path in lettering.CACHE.glob('*'):
        try:path.unlink()
        except OSError:continue
    for folder in folders:
        if folder.is_dir() and not any(folder.iterdir()):folder.rmdir()

def contents(win,clear,cancel):
    """Fill the window. Returns what each option is set to."""
    panel=ttk.Frame(win,padding=20)
    panel.pack(fill='both',expand=True)
    label(panel,'Sign out and clear data','Title.TLabel').pack(anchor='w')
    label(panel,'Choose what to remove from this PC. Your scans are never removed.',
          'Small.TLabel',wraplength=430).pack(anchor='w',pady=(4,8))
    options=[]
    for title,detail,on in (
        ('HoYoLAB login','Signs out the browser this app uses. Your other browsers and devices stay signed in.',True),
        ('UID and region','The app asks for them again before your next scan.',True),
        ('Settings and cached files','Resets the app settings and removes your custom styles, the art you chose for agents, cached portraits, scan times, downloaded updates and the last startup error.',False)):
        var=tk.BooleanVar(win,value=on)
        ttk.Checkbutton(panel,text=title,variable=var).pack(anchor='w',pady=(8,0))
        label(panel,detail,'Small.TLabel',wraplength=400).pack(anchor='w',padx=(24,0))
        options.append(var)
    actions=ttk.Frame(panel)
    actions.pack(fill='x',pady=(18,0))
    go=btn(actions,'Clear selected',clear,True)
    go.pack(side='right')
    btn(actions,'Cancel',cancel).pack(side='right',padx=8)
    def check(*args):go.configure(state='normal' if any(v.get() for v in options) else 'disabled')
    for var in options:var.trace_add('write',check)
    return options

def show(app):
    win=tk.Toplevel(app.root)
    win.title('Sign out and clear data')
    win.transient(app.root)
    win.resizable(False,False)
    def clear():
        if app.running:
            messagebox.showinfo('Sign out','Stop the scan first.',parent=win)
            return
        done=[];failed=[]
        def attempt(name,action):
            try:action()
            except OSError as exc:failed.append(f'{name}: {exc.strerror or exc}')
            else:done.append(name)
        win.configure(cursor='watch')
        win.update_idletasks()
        if login.get():
            attempt('HoYoLAB login',remove_login)
            app.prefs['login_checked']=0
        if account.get():
            app.prefs.update(uid='',region='')
            done.append('UID and region')
        if settings.get():
            # The style being edited goes too.
            if app.style_editor:app.style_editor.shut()
            app.reset_settings()
            attempt('Settings and cached files',remove_cache)
        # Also overwrites the saved UID and region.
        app.save_settings()
        if app.page:app.page.sync()
        win.destroy()
        app.line('Cleared: '+(', '.join(done) or 'nothing'))
        if failed:
            messagebox.showerror('Some data was not removed','\n'.join(failed)+
                '\n\nClose any other Agent Scanner or browser window it opened, then try again.',parent=app.root)
        else:messagebox.showinfo('Data cleared','Removed: '+', '.join(done)+'.',parent=app.root)
    login,account,settings=contents(win,clear,win.destroy)
    dialogs.dress(app,win)
    win.bind('<Escape>',lambda e:win.destroy())
    win.update_idletasks()
    x=app.root.winfo_rootx()+(app.root.winfo_width()-win.winfo_reqwidth())//2
    y=app.root.winfo_rooty()+(app.root.winfo_height()-win.winfo_reqheight())//2
    win.geometry(f'+{max(0,x)}+{max(0,y)}')
    win.grab_set()
    win.focus_set()
    return win
