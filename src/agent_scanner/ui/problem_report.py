"""Collect details for a bug report. Nothing is sent: the user reads it, then shares it."""
import platform
import re
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from agent_scanner import VERSION
from agent_scanner.paths import FROZEN, STARTUP_LOG
from agent_scanner.ui import dialogs, styles
from agent_scanner.ui.scan_bar import MODES
from agent_scanner.ui.widgets import btn, label

ISSUES='https://github.com/conner-chil32/ZZZ-Agent-Scanner/issues/new'
LOG_LINES=250

def redact(text,uid=''):
    """Remove the account and the Windows or Linux user name."""
    # Tracebacks may double the backslashes, so accept any run of separators.
    home=r'[\\/]+'.join(re.escape(part) for part in re.split(r'[\\/]+',str(Path.home())))
    text=re.sub(home+r'(?![\w-])','~',text,flags=re.I)
    text=re.sub(r'([\\/]+(?:Users|home)[\\/]+)[^\\/\s"\':<>|]+',r'\1<user>',text,flags=re.I)
    text=re.sub(r'(https?://[^\s"\'<>?#]+)[?#][^\s"\'<>]*',r'\1?<removed>',text)
    text=re.sub(r'[\w.+-]+@[\w-]+\.[\w.-]+','<email>',text)
    if uid:text=text.replace(str(uid),'<uid>')
    # Game and HoYoLAB account numbers. Dates and times are shorter.
    return re.sub(r'(?<![\d.])\d{9,}(?!\d)','<number>',text)

def build(app):
    """The report as text, with private details already removed."""
    lines=['WHAT HAPPENED','(Describe what you were doing and what went wrong.)','','DETAILS']
    def add(name,value):lines.append(f'{name}: {value}')
    add('Agent Scanner',f"{VERSION} ({'packaged' if FROZEN else 'source'})")
    add('System',platform.platform())
    add('Python',platform.python_version()+' / Tk '+str(app.root.tk.call('info','patchlevel')))
    add('Screen',f'{app.root.winfo_screenwidth()}x{app.root.winfo_screenheight()}, scaling {float(app.root.tk.call("tk","scaling")):.2f}')
    add('Style',('Custom, based on '+styles.library[app.custom].base if app.custom in styles.library else app.style_name)+(', dark' if app.dark.get() else ', light'))
    add('Region',app.prefs.get('region') or 'not set')
    add('Mode',MODES[app.mode.get()])
    add('Background browser','on' if app.hidden.get() else 'off')
    ocr=getattr(app.meter,'ocr_config',None) or {}
    add('OCR threads',app.threads.get()+(f", fast OCR started on {ocr['persistent_started']}" if 'persistent_started' in ocr else ''))
    add('Status',app.status.get())
    if app.clock:add('Progress',f'{app.clock.done} of {app.clock.total}, {app.elapsed.get()} elapsed')
    queue=app.records.queue
    add('Flagged items',len(queue))
    lines+=[f'  {name} / {key}' for name,key in queue[:40]]
    if len(queue)>40:lines.append(f'  and {len(queue)-40} more')
    log=app.log.get('1.0','end-1c').splitlines()
    lines+=['',f'LOG (last {LOG_LINES} lines)',*(log[-LOG_LINES:] or ['Empty'])]
    try:
        stamp=time.strftime('%Y-%m-%d %H:%M',time.localtime(STARTUP_LOG.stat().st_mtime))
        lines+=['',f'LAST FAILED LAUNCH ({stamp})',STARTUP_LOG.read_text('utf8',errors='replace')[-6000:]]
    except OSError:pass
    return redact('\n'.join(lines),app.prefs.get('uid'))+'\n'

def contents(win,words,copy,save,issue):
    """Fill the window. Returns the text and the note beside the buttons."""
    panel=ttk.Frame(win,padding=18)
    panel.pack(fill='both',expand=True)
    label(panel,'Report a problem','Title.TLabel').pack(anchor='w')
    label(panel,'Nothing has been sent. Describe the problem at the top, check the text, then copy or save it. You can delete '
          'anything you do not want to share. Your UID, login and user name are left out, and so are screenshots and builds.',
          'Small.TLabel',wraplength=740).pack(anchor='w',pady=(4,10))
    actions=ttk.Frame(panel)
    actions.pack(side='bottom',fill='x',pady=(12,0))
    area=ttk.Frame(panel)
    area.pack(fill='both',expand=True)
    scroll=ttk.Scrollbar(area)
    scroll.pack(side='right',fill='y')
    text=tk.Text(area,wrap='word',undo=True,relief='flat',padx=12,pady=10,font=('Consolas',10),yscrollcommand=scroll.set)
    text.pack(fill='both',expand=True)
    scroll.configure(command=text.yview)
    text.insert('1.0',words)
    text.edit_reset()
    note=ttk.Label(actions,style='Small.TLabel')
    btn(actions,'Copy',copy,True).pack(side='right')
    btn(actions,'Save…',save).pack(side='right',padx=8)
    btn(actions,'Open GitHub…',issue).pack(side='right')
    btn(actions,'Close',win.destroy).pack(side='left')
    note.pack(side='left',padx=12)
    return text,note

def show(app,parent=None):
    """Open the report, or go back to the one already open, which may have been written in."""
    win=getattr(app,'report',None)
    if win is not None and win.winfo_exists():
        win.deiconify()
        win.lift()
        win.focus_set()
        return win
    win=app.report=tk.Toplevel(parent or app.root)
    win.title('Report a problem')
    win.geometry('820x640')
    win.minsize(600,420)
    def content():return text.get('1.0','end-1c')
    def copy():
        win.clipboard_clear()
        win.clipboard_append(content())
        dialogs.say(note,'Copied')
    def save():
        path=filedialog.asksaveasfilename(parent=win,title='Save problem report',defaultextension='.txt',
            initialfile=time.strftime('AgentScanner-report-%Y%m%d-%H%M.txt'),filetypes=[('Text file','*.txt')])
        if not path:return
        try:Path(path).write_text(content(),encoding='utf8')
        except OSError as exc:messagebox.showerror('Save problem report',str(exc),parent=win)
        else:dialogs.say(note,'Saved')
    def issue():
        copy()
        if messagebox.askokcancel('Open GitHub','The report is copied. GitHub will open in your browser, where you can paste it.\n\n'
                                  'Issues are public, and you need a GitHub account.',parent=win):webbrowser.open(ISSUES)
    text,note=contents(win,build(app),copy,save,issue)
    dialogs.dress(app,win)
    win.bind('<Escape>',lambda e:win.destroy())
    # Select the placeholder so typing replaces it.
    text.tag_add('sel','2.0','2.end')
    text.mark_set('insert','2.end')
    text.focus_set()
    win.lift()
    return win
