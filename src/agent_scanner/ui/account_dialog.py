"""Ask which HoYoLAB game account to scan."""
import tkinter as tk
from tkinter import ttk, messagebox

from agent_scanner.scanning.scanner import REGIONS, roster_url
from agent_scanner.ui import dialogs
from agent_scanner.ui.widgets import btn, label

def saved_url(prefs):
    """Roster address for the saved account, or None if it still needs entering."""
    try:return roster_url(prefs.get('uid'),prefs.get('region'))
    except ValueError:return None

def contents(win,uid,region,save,cancel):
    """Fill the window. Returns the field for the UID."""
    panel=ttk.Frame(win,padding=20)
    panel.pack(fill='both',expand=True)
    label(panel,'Your account','Title.TLabel').pack(anchor='w')
    label(panel,'Enter your Zenless Zone Zero UID and region. They are saved on this PC only.\nNext, a browser opens so you can sign in to HoYoLAB yourself.','Small.TLabel').pack(anchor='w',pady=(4,12))
    form=ttk.Frame(panel)
    form.pack(fill='x')
    form.columnconfigure(1,weight=1)
    entry=ttk.Entry(form,textvariable=uid)
    choice=ttk.Combobox(form,textvariable=region,values=list(REGIONS),state='readonly')
    for i,(title,widget) in enumerate((('UID',entry),('Region',choice))):
        label(form,title).grid(row=i,column=0,sticky='w',padx=(0,14),pady=5)
        widget.grid(row=i,column=1,sticky='ew',ipady=4,pady=5)
    actions=ttk.Frame(panel)
    actions.pack(fill='x',pady=(16,0))
    btn(actions,'Save and sign in',save,True).pack(side='right')
    btn(actions,'Not now',cancel).pack(side='right',padx=8)
    return entry

def ask(app,parent=None):
    """Show the dialog and save the answer. Returns False if it was cancelled."""
    parent=parent or app.root
    win=tk.Toplevel(parent)
    win.title('HoYoLAB account')
    win.transient(parent)
    win.resizable(False,False)
    uid=tk.StringVar(value=app.prefs.get('uid') or '')
    region=tk.StringVar(value=app.prefs.get('region') or '')
    done=[]
    def save(event=None):
        try:roster_url(uid.get(),region.get())
        except ValueError as exc:
            messagebox.showerror('Check account',str(exc),parent=win)
            return
        app.prefs.update(uid=uid.get().strip(),region=region.get())
        app.save_settings()
        done.append(True)
        win.destroy()
    entry=contents(win,uid,region,save,win.destroy)
    dialogs.dress(app,win)
    win.bind('<Return>',save)
    win.bind('<Escape>',lambda e:win.destroy())
    win.update_idletasks()
    x=app.root.winfo_rootx()+(app.root.winfo_width()-win.winfo_reqwidth())//2
    y=app.root.winfo_rooty()+(app.root.winfo_height()-win.winfo_reqheight())//2
    win.geometry(f'+{max(0,x)}+{max(0,y)}')
    win.grab_set()
    entry.focus_set()
    app.root.wait_window(win)
    return bool(done)
