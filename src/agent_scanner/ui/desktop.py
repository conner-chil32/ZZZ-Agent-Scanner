"""Main window: the scan state, its settings and the worker thread that runs a scan."""
import json, sys, time, traceback
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from queue import Queue, Empty
from threading import Thread, Event, Lock
from tkinter import ttk, messagebox, filedialog, simpledialog

from agent_scanner import VERSION, updates
from agent_scanner.paths import BROWSER_PROFILE, EXPORT, SCANS, USER_DATA, latest_scan
from agent_scanner.scanning import agent_workflow as w, import_json, lifecycle, performance as perf, persistent_ocr, review, scan_library, scanner as s
from agent_scanner.scanning.browser_session import open_page
from agent_scanner.scanning.export_json import pack, unpack
from agent_scanner.scanning.scan_time import ScanTime
from agent_scanner.ui import account_dialog, layouts, lettering, portraits, preferences, problem_report, styles, theme, voice_lines, voice_view, windowbar
from agent_scanner.ui.activity_view import ActivityView
from agent_scanner.ui.import_view import ImportView
from agent_scanner.ui.header import Header
from agent_scanner.ui.records import Records
from agent_scanner.ui.review_editor import Editor
from agent_scanner.ui.settings_view import SettingsView
from agent_scanner.ui.steady import steady
from agent_scanner.ui.styles_view import StylesView
from agent_scanner.ui.update_dialog import Updates
from agent_scanner.ui.widgets import open_path, set_icon

BG='#eff3f7'
INK='#17293a'
TEAL='#00695e'

class App:
    def __init__(self,root):
        self.root=root
        self.editor=None
        self.page=None
        self.signing_in=False
        self.prefs=preferences.load()
        self.output=self.prefs.get('output') or str(SCANS)
        self.dark=tk.BooleanVar(value=self.prefs.get('dark',True))
        self.hidden=tk.BooleanVar(value=self.prefs.get('background',True))
        self.last_frame=None
        self.last_error=None
        self.meter=None
        set_icon(root)
        root.title(f'Agent Scanner  /  {VERSION}')
        root.geometry('1270x750');root.minsize(790,610+windowbar.HEIGHT)
        root.configure(bg=BG)
        self.style=style=ttk.Style(root);style.theme_use('clam')
        style.configure('.',font=('Segoe UI',10),background=BG,foreground=INK)
        style.configure('Title.TLabel',font=('Segoe UI',17,'bold'))
        style.configure('Small.TLabel',foreground='#486078')
        style.configure('TButton',padding=(10,8))
        style.configure('Small.TButton',padding=(6,3),width=0)
        style.configure('Primary.TButton',background=TEAL,foreground='white')
        style.map('Primary.TButton',background=[('active','#00564e'),('disabled','#738990')])
        style.configure('Horizontal.TProgressbar',background=TEAL,troughcolor='#d5e0e7')
        self.design=self.prefs.get('design')
        if self.design not in tuple(theme.DESIGNS):self.design=theme.DEFAULT
        # The custom style in use, a built-in one that borrows its pages, or ''. The pages come from self.design, which theme.apply() sets.
        styles.load()
        self.style_editor=None
        # Set when a style is saved during Review, which keeps the colors it opened with.
        self.restyle_later=False
        self.custom=self.prefs.get('style') or ''
        if not styles.find(self.custom):self.custom=''
        self.artwork=self.prefs.get('artwork',True)
        # Whether Kafka may speak, and the line to play at the next safe moment.
        self.voices=bool(self.prefs.get('voices',True))
        self.voice=None
        self.windowbar=windowbar.WindowBar(self)
        self.records=Records()
        folder=Path(self.prefs.get('portrait_folder') or portraits.DEFAULT)
        self.records.assets.refresh(folder if folder.is_dir() else portraits.DEFAULT)
        self.records.assets.set_looks(self.prefs.get('looks'))
        width=min(root.winfo_screenwidth()-24,self.prefs.get('width',1310))
        height=min(root.winfo_screenheight()-80,self.prefs.get('height',820))
        root.geometry(f'{width}x{height}')
        self.mode=tk.IntVar(value=self.prefs.get('mode',0))
        self.option=tk.StringVar()
        self.status=tk.StringVar(value='Ready')
        self.meta=tk.StringVar(value='0%')
        self.clock=None
        self.elapsed=tk.StringVar(value='00:00:00')
        self.remaining=tk.StringVar(value='—')
        self.speed=tk.StringVar(value='')
        self.gate=lifecycle.ScanGate();self.paused=False
        self.worker=None;self.closing=False;self.children=None
        self.events=Queue();self.stop=Event();self.running=False;self.session=None
        self.threads=tk.StringVar(value=str(self.prefs.get('threads',s.WORKERS)))
        # Percent done, or None while there is nothing to measure yet.
        self.progress=0
        self.can_pause=False
        self.capture_title='Latest capture'
        self.json_path=self.prefs.get('json','')
        # Agents to refresh in Update by name.
        self.checks={}
        self.checks_path=None
        # Never shown itself. The dashboard and the Activity page read from it.
        self.log=tk.Text(root,state='disabled')
        self.updates=Updates(self)
        # A downloaded installer to open once the app has closed.
        self.installer=None
        self.header=Header(self)
        theme.apply(self)
        self.layout=layouts.Layout(self)
        self.records.changed=self.records_changed
        self.layout.show()
        self.load_last_scan()
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.after(100,self.poll)

    def settings(self):
        self.open_page(SettingsView)

    def show_styles(self):
        self.open_page(StylesView)

    def open_page(self,kind):
        """Switch to a page. Returns it, or None while Manual review is open."""
        if self.editor:return
        if isinstance(self.page,kind):return self.page
        with steady(self):
            if self.page:self.page.close(False)
            return kind(self)

    @property
    def style_key(self):
        """What identifies the style in use: the name of a built-in one, or a custom style's id."""
        return self.custom or self.design

    @property
    def style_name(self):
        return styles.find(self.style_key).name

    def choose_style(self,key):
        style=styles.find(key) or styles.BUILT_IN[theme.DEFAULT]
        self.custom=style.id or (style.name if style.name!=style.design else '')
        self.design=style.design
        self.restyle()

    def restyle(self):
        """Show the current style everywhere, after another was chosen or this one changed."""
        with steady(self):
            theme.apply(self)
            build=getattr(self.layout,'build',None)
            if build:build.restyle()
            self.layout.refresh()
            if self.page:self.page.sync()

    def recolor(self):
        """The dashboard shows another agent, in a style that takes its colors from them."""
        theme.paint(self)

    def reset_settings(self):
        """Return every saved preference except the account to its default."""
        self.design=theme.DEFAULT
        self.custom=''
        self.artwork=True
        self.dark.set(True)
        self.hidden.set(True)
        self.threads.set(str(s.WORKERS))
        self.output=str(SCANS)
        self.records.assets.refresh(portraits.DEFAULT)
        self.records.assets.set_looks({})
        self.layout.zoom.clear()
        self.mode.set(0)
        self.json_path=''
        self.prefs['updates']=True
        theme.apply(self)
        self.layout.refresh()

    def save_settings(self):
        if not hasattr(self,'prefs'):return
        try:
            USER_DATA.mkdir(parents=True,exist_ok=True)
            threads=self.threads.get()
            w.atomic(preferences.PATH,dict(width=self.root.winfo_width(),height=self.root.winfo_height(),
                design=self.design,style=self.custom,artwork=self.artwork,voices=self.voices,mode=self.mode.get(),dark=self.dark.get(),background=self.hidden.get(),
                threads=int(threads) if threads in map(str,range(1,17)) else s.WORKERS,
                portrait_folder=str(self.records.assets.folder) if self.records.assets.folder!=portraits.DEFAULT else "",json=self.json_path,
                looks=self.records.assets.looks,
                updates=bool(self.prefs.get('updates',True)),
                output=self.output if self.output!=str(SCANS) else '',
                uid=self.prefs.get('uid',''),region=self.prefs.get('region',''),login_checked=self.prefs.get('login_checked',0)))
        except (OSError,ValueError,tk.TclError) as exc:self.line('Settings unavailable '+str(exc))

    def limit_valid(self):
        raw=self.option.get().strip()
        return not raw or (raw.isdecimal() and len(raw)<9 and int(raw)>0)

    def records_changed(self):
        """Keep one checkbox per saved agent. A different file starts with none checked."""
        old=self.checks if self.records.path==self.checks_path else {}
        self.checks_path=self.records.path
        self.checks={name:old.get(name) or tk.BooleanVar(self.root) for name in self.records.names}
        self.layout.refresh()

    def toggle_agent(self,name):
        self.checks[name].set(not self.checks[name].get())
        self.layout.refresh()

    def update_agent(self,name):
        """Rescan one agent in the export that is on screen."""
        if self.running or self.closing or name not in self.checks:return
        self.mode.set(2)
        for key,value in self.checks.items():value.set(key==name)
        self.begin()

    def select_all(self,state,names):
        for name in names:self.checks[name].set(state)
        self.layout.refresh()

    def export_path(self):
        """Export to work on: the last one used, or else the newest scan."""
        if self.json_path and Path(self.json_path).is_file():return self.json_path
        return str((self.session.path if self.session else latest_scan(self.output)) or '')
    def set_output(self,folder):
        """Choose where new scans are saved."""
        self.output=str(Path(folder))
        self.save_settings()

    def show_scan(self,path,verb):
        """Put a saved scan on the dashboard and remember it."""
        session=self.bind_session(path)
        self.json_path=str(session.path)
        # Timing and the comparison belong to the scan that was open before.
        self.meter=None
        self.speed.set('')
        count=len(session.data['characters'])
        self.status.set(f"{verb} {scan_library.title(session.path)}: {count} agent{'' if count==1 else 's'}")
        self.meta.set(f'{len(session.queue())} items for review')
        self.save_settings()
        if self.page:self.layout.show()
    def open_scan(self,path):
        """Show one of the saved scans on the dashboard."""
        if self.running or self.closing:return
        try:self.show_scan(path,'Opened')
        except Exception as exc:
            messagebox.showerror('Open scan','This scan could not be opened.\n\n'+str(exc),parent=self.root)
    def import_file(self):
        """Pick a JSON from anywhere. One of the app's own scans is opened, and anything else is copied into a new one."""
        if self.running or self.closing:return
        folder=getattr(self,'import_folder',None) or Path.home()/'Downloads'
        source=filedialog.askopenfilename(parent=self.root,title='Import a scan',initialdir=str(folder if folder.is_dir() else Path.home()),filetypes=[('JSON','*.json')])
        if not source:return
        self.import_folder=Path(source).parent
        try:
            if scan_library.is_saved(source,self.output):self.show_scan(source,'Opened')
            else:self.show_scan(import_json.create(source,self.output),'Imported')
        except Exception as exc:
            messagebox.showerror('Import','This file could not be imported.\n\n'+str(exc),parent=self.root)
    def export_scan(self):
        """Save a copy of the scan on screen wherever the user likes."""
        if self.running or self.closing or not self.records.path:return
        source=self.records.path
        documents=Path.home()/'Documents'
        folder=getattr(self,'export_folder',None) or (documents if documents.is_dir() else Path.home())
        try:data=review.File(source).data
        except Exception as exc:
            messagebox.showerror('Export','This scan could not be read.\n\n'+str(exc),parent=self.root)
            return
        path=filedialog.asksaveasfilename(parent=self.root,title='Export scan',initialdir=str(folder),initialfile=EXPORT,
            defaultextension='.json',filetypes=[('JSON','*.json')])
        if not path:return
        path=Path(path)
        try:
            if path.exists() and path.samefile(source):raise ValueError('That is the scan itself. Choose another folder or name.')
            w.atomic(path,pack(data))
        except (OSError,ValueError) as exc:
            messagebox.showerror('Export','The file could not be saved.\n\n'+str(exc),parent=self.root)
            return
        self.export_folder=path.parent
        count,flags=len(data['characters']),len(self.records.queue)
        note=f" {flags} item{' still needs' if flags==1 else 's still need'} review." if flags else ''
        self.status.set(f"Exported {count} agent{'' if count==1 else 's'} to {path.name}.{note}")
        self.line(f'Exported to {path}')
    def load_last_scan(self):
        """Show the last scan at startup."""
        path=self.export_path()
        if not path:return
        try:self.bind_session(path)
        except Exception as exc:self.line(f'Last scan could not be opened: {exc}')
    def open_scan_folder(self):
        """Show the current scan's files, or the folder new scans go in."""
        path=self.records.path
        folder=path.parent if path else Path(self.output)
        if folder.is_dir():open_path(folder)
        else:messagebox.showinfo('Scan folder',f'This folder does not exist yet:\n{folder}',parent=self.root)
    def show_activity(self):
        self.open_page(ActivityView)
    def show_import(self):
        self.open_page(ImportView)
    def pause_status(self):
        count=len(self.session.queue())
        self.status.set('Paused • Review flags or resume scanning')
        self.meta.set(f'{count} items for review')
    def toggle_pause(self):
        if not self.running or self.stop.is_set():return
        self.can_pause=False
        self.layout.refresh()
        if self.paused:
            self.paused=False
            self.status.set('Resuming…')
            self.gate.release.set()
        else:
            self.gate.request.set()
            self.status.set('Pausing after the current character is saved…')
    def bind_session(self,path):
        if not Path(path).is_file():raise ValueError(f'This scan was moved or deleted:\n{path}\n\nOpen another one from Import.')
        session=w.Session(path)
        self.records.update(session.path,deepcopy(session.data),{n:tuple(d) for n,d in session.notes.items()})
        events=self.events
        session.display_lock=Lock()
        session.pending_display=None
        def publish(raw,notes):
            # Only replace a queued display snapshot. Every checkpoint is
            # already committed independently before this callback.
            with session.display_lock:
                pending=session.pending_display is not None
                session.pending_display=(raw,notes)
                if not pending:events.put(('saved',session))
        session.on_saved=publish
        self.session=session
        return session

    def review_selected(self,name=None):
        """Review the scan on screen, starting at one agent if named."""
        if not self.running and self.records.path:
            try:self.bind_session(self.records.path)
            except Exception as exc:
                messagebox.showerror('Could not open review',str(exc),parent=self.root)
                return
        self.review(name)

    def review(self,name=None):
        """Open Manual review, at one agent's first flag if named."""
        if self.running and not self.paused:return
        if self.session and self.session.queue():
            if self.page:self.page.close()
            Editor(self,name)
        else:messagebox.showinfo('Review','Nothing in this scan is flagged for review.',parent=self.root)

    def line(self,msg):
        self.log.configure(state='normal')
        self.log.insert('end',time.strftime('%H:%M:%S  ')+msg+'\n')
        if int(float(self.log.index('end-1c'))) > 600:self.log.delete('1.0','101.0')
        if hasattr(self,"layout"):self.layout.refresh()
        self.log.see('end');self.log.configure(state='disabled')
        if self.page:self.page.logged()
    def callback_error(self,kind,value,trace):
        """Keep interface errors in the log. A packaged build has no console to show them."""
        text=''.join(traceback.format_exception(kind,value,trace))
        # A failing redraw repeats many times a second. Log it once.
        if text==self.last_error:return
        self.last_error=text
        if sys.stderr:print(text,file=sys.stderr)
        self.line(text.rstrip())
    def busy(self,on):
        self.running=on
        self.paused=self.can_pause=False
        self.layout.refresh()
        self.header.refresh()
        if self.page:self.page.lock()

    def begin(self):
        if self.closing or self.running:return
        m=self.mode.get()
        if m!=3:
            s.URL=account_dialog.saved_url(self.prefs)
            # A new account signs in as its own step. The user starts the scan after that.
            if not s.URL:
                self.sign_in()
                return
        try:
            if m!=3:
                choice=self.threads.get().strip()
                if choice not in [str(i) for i in range(1,17)]:
                    raise ValueError('Choose between 1 and 16 OCR threads.')
                self.thread_count=int(choice)
            path=Path(self.output) if m==0 else self.records.path
            if path is None:raise ValueError('Open a saved scan first.')
            selected=[];limit=0
            if m==0:
                if path==SCANS:path.mkdir(exist_ok=True)
                if not path.is_dir():raise ValueError(f'The folder for new scans was not found:\n{path}\n\nChoose another one in Settings.')
                limit=int(self.option.get().strip() or 0)
                if self.option.get().strip() and limit<=0:raise ValueError('Enter a positive agent limit or leave it blank.')
                out=scan_library.new_folder(path)
                path=out/EXPORT
                w.atomic(path,pack(dict(characters={},disc_sets={})))
            session=self.bind_session(path)
            events=self.events
            if m==0:
                self.session.file.backup=False
                self.json_path=str(path)
            if m==3:self.review();return
            if m==1 and not review.plan(self.session.data):
                self.review();return
            if m==2:
                selected=[n for n,v in self.checks.items() if v.get()]
                if not selected:raise ValueError('Check at least one agent to update.')
            if any('build' in d for d in self.session.notes.values()):
                messagebox.showinfo('Pending edits','Review the pending build first.');self.review();return
        except Exception as exc:
            messagebox.showerror('Could not start',str(exc),parent=self.root);return
        self.use_background=self.hidden.get()
        self.records.states.clear()
        self.layout.reset()
        self.layout.show()
        self.last_frame=None
        self.capture_title='Latest capture'
        session.captures.preview=lambda title,im:events.put(('frame',title,im))
        self.voice=None
        def update_dashboard(kind,*args):
            if kind=='state' and self.voices:self.voice=voice_lines.pick(self.design,*args)
            if kind=='identified':
                name,agent,position=args
                im=portraits.portrait(agent,position)
                events.put(('portrait',name,im))
                try:
                    target=portraits.portrait_path(name)
                    target.parent.mkdir(parents=True,exist_ok=True)
                    im.save(target,compress_level=1)
                except OSError:pass
            else:events.put((kind,*args))
        session.dashboard=update_dashboard
        self.clock=self.meter=None
        self.elapsed.set('00:00:00');self.remaining.set('—');self.speed.set('')
        self.gate=lifecycle.ScanGate()
        self.busy(True);self.stop.clear()
        self.status.set('Preparing browser and OCR…');self.meta.set('Starting')
        self.progress=None
        self.line(str(self.session.path))
        self.children=lifecycle.OCRProcesses(self.check_stop)
        self.worker=Thread(target=self.work,args=(m,selected,limit),name='scan')
        self.worker.start()
    def sign_in(self):
        """Open the agent list in a visible browser, wait for login if needed, then close it."""
        if self.closing or self.running:return
        if not account_dialog.saved_url(self.prefs) and not account_dialog.ask(self):return
        s.URL=account_dialog.saved_url(self.prefs)
        self.layout.show()
        self.signing_in=True
        self.stop.clear()
        self.busy(True)
        self.status.set('Opening your agent list…');self.meta.set('Signing in')
        self.progress=None
        self.worker=Thread(target=self.sign_in_work,name='sign-in')
        self.worker.start()
    def sign_in_work(self):
        def log(*args):self.events.put(('log',' '.join(map(str,args))))
        previous=(getattr(s,'print',print),getattr(s,'input',input))
        s.print=log;s.input=self.ask
        result,detail='failed',''
        try:
            self.check_stop()
            with lifecycle.browser(s.sync_playwright,log) as p:
                BROWSER_PROFILE.mkdir(parents=True,exist_ok=True)
                with open_page(p,BROWSER_PROFILE,False,self.check_stop,log):pass
            result='ready'
        except w.Stop:result='stopped'
        except (Exception,SystemExit) as exc:
            log(traceback.format_exc())
            detail=str(exc)
        finally:
            s.print,s.input=previous
            # The browser has closed by now, so the message is not hidden behind it.
            self.events.put(('signed_in',result,detail))
    def login_worked(self):
        self.prefs['login_checked']=int(time.time())
        self.save_settings()
    def signed_in(self,result,detail):
        self.signing_in=False
        if result=='ready':self.login_worked()
        self.progress=0
        self.busy(False)
        self.meta.set('0%')
        text={'ready':'Logged in. Ready to scan.','stopped':'Sign-in stopped.','failed':'Sign-in was not finished.'}[result]
        self.status.set(text);self.line(text)
        if result=='stopped':return
        self.root.lift()
        if result=='ready':
            messagebox.showinfo('Logged in','Logged in successfully. Ready to scan!',parent=self.root)
        else:
            reason='The browser was closed.' if 'has been closed' in detail else 'HoYoLAB could not be reached. Check your internet connection.' if 'net::' in detail else (detail.splitlines() or ['Unknown error.'])[0]
            messagebox.showerror('Sign in',reason+'\n\nTo try again, open Settings and click Sign in.',parent=self.root)
    def check_stop(self):
        if self.stop.is_set():raise w.Stop()
    def ask(self,prompt):
        answer=Queue()
        self.events.put(('ask',prompt,answer))
        while True:
            if self.stop.is_set():raise w.Stop()
            try:
                value=answer.get(timeout=.25)
                self.check_stop()
                return value
            except Empty:pass
    def speak(self,line,done):
        """Show Kafka while a voice line plays. The scan waits for done."""
        def over():
            done.set()
            if self.running and not self.stop.is_set() and not self.gate.request.is_set():self.status.set('Scanning…')
        def show():
            if self.stop.is_set():return over()
            try:voice_view.VoiceView(self,line,over)
            except Exception as exc:
                # Nothing here is worth losing a scan for.
                self.line('Voice line unavailable: '+str(exc))
                over()
        self.status.set('Kafka speaks…')
        # The dashboard first shows that Kafka is done, as the view blurs what is there.
        self.root.after(200,show)
    def checkpoint(self):
        """Called by the scan when an agent is saved and nothing is being read."""
        line,self.voice=self.voice,None
        if line and not self.stop.is_set() and voice_lines.in_front(self.root):
            done=Event()
            self.events.put(('voice',line,done))
            with self.gate.waiting():voice_lines.hold(done,self.stop)
        self.gate.checkpoint(self.stop,self.events)
    def work(self,m,selected,limit):
        def log(*args):self.events.put(('log',' '.join(map(str,args))))
        def notify(*a):self.events.put(('progress',self.gate.clock(),*a))
        previous=(s.run_tesseract,getattr(s,'print',print),getattr(s,'input',input))
        s.run_tesseract=self.children.run
        s.print=log;s.input=self.ask
        end='Scan complete'
        try:
            self.check_stop()
            s.TESS=s.setup_tess()
            self.check_stop()
            with lifecycle.browser(s.sync_playwright,log) as p:
                self.check_stop()
                BROWSER_PROFILE.mkdir(parents=True,exist_ok=True)
                with open_page(p,BROWSER_PROFILE,getattr(self,'use_background',False),self.check_stop,log) as page:
                    page.set_viewport_size({'width':1600,'height':2100});page.wait_for_timeout(1800)
                    self.check_stop()
                    meter=perf.Meter(('New scan','Retry flagged','Update by name')[m],clock=self.gate.clock)
                    perf.active=meter
                    self.events.put(('meter',meter))
                    self.events.put(('start_clock',meter.start,m==0 and not limit))
                    try:
                        count=self.thread_count
                        with persistent_ocr.Pool(s.TESS,count,self.check_stop,log) as pool:
                            previous_workers=s.WORKERS
                            s.WORKERS=count
                            s.OCR_POOL=pool
                            meter.ocr_config=dict(threads=count,persistent_started=pool.started)
                            try:
                                w.run(page,self.session,m,selected,limit,notify,self.stop,self.checkpoint)
                            finally:
                                meter.ocr_config['persistent_remaining']=len(pool.live)
                                s.OCR_POOL=None
                                s.WORKERS=previous_workers
                    finally:
                        meter.finish()
                        meter.paused_seconds=self.gate.excluded
                        perf.active=None
                        self.events.put(('stop_clock',meter.end))
                        status='stopped' if self.stop.is_set() else ('interrupted' if sys.exc_info()[0] else 'complete')
                        try:
                            dest=meter.write(self.session.path,status)
                            log('Timing report saved to',dest)
                            d=meter.report()
                            for k,secs in sorted(d['seconds'].items(),key=lambda t:-t[1])[:3]:
                                log(f"{k}   {secs:.2f} s   ({d['percent'][k]:.1f}%)")
                        except OSError as exc:log('Timing report unavailable:',exc)
        except w.Stop:end='Stopped. Saved progress retained.'
        except (Exception,SystemExit) as exc:
            end='Scan interrupted'
            log(traceback.format_exc())
            self.events.put(('error',str(exc)))
        finally:
            s.run_tesseract,s.print,s.input=previous
            self.events.put(('done',end))
    def request_stop(self):
        self.stop.set()
        if self.children:self.children.cancel()
    def cancel_run(self):
        self.paused=False
        self.can_pause=False
        self.request_stop()
        self.status.set('Stopping after this operation…')
    def close(self):
        if self.closing:return
        if self.style_editor and not self.style_editor.close():return
        self.closing=True
        self.save_settings()
        self.request_stop()
        self.status.set('Closing… waiting for scanner resources to finish')
        self.finish_close()
    def finish_close(self):
        if self.worker and self.worker.is_alive():
            self.root.after(100,self.finish_close)
            return
        self.updates.stop.set()
        if self.installer:
            try:updates.install(self.installer)
            except OSError as exc:
                messagebox.showerror('Install update',f'Setup could not be opened.\n\n{exc}\n\nThe file is here:\n{self.installer}',parent=self.root)
        self.root.destroy()
    def tick(self):
        if self.clock is None:return
        elapsed,remaining=self.clock.display(self.gate.clock())
        if self.elapsed.get()!=elapsed:self.elapsed.set(elapsed)
        if self.remaining.get()!=remaining:self.remaining.set(remaining)
    def poll(self):
        if self.closing:return
        try:
            deadline=time.perf_counter()+.009
            while True:
                if self.closing or time.perf_counter()>=deadline:break
                typ,*a=self.events.get_nowait()
                self.layout.refresh()
                if self.stop.is_set() and typ in ('ask','error','progress','paused','resumed','voice'):continue
                if typ=='log':self.line(a[0])
                elif typ=='frame':
                    self.last_frame=a[1]
                    self.capture_title='Latest capture · '+a[0].replace('_',' ').title()
                    if self.page:self.page.captured()
                elif typ=='plan':
                    for name in a[0]:self.records.states[name]='pending'
                elif typ=='state':
                    self.records.states[a[0]]=a[1]
                    if a[1]=='scanning':
                        self.layout.active=self.layout.focus=a[0]
                
                elif typ=='portrait':
                    name,im=a
                    self.layout.active=self.layout.focus=name
                    for key in list(self.records.states):
                        if key.startswith('card_') and key!=name:self.records.states.pop(key)
                    self.records.states[name]='scanning'
                    self.records.assets.source(name,im)

                elif typ=='saved':
                    session=a[0]
                    with session.display_lock:
                        raw,notes=session.pending_display
                        session.pending_display=None
                    if self.session is session:
                        self.records.update(session.path,unpack(json.loads(raw)),notes)
                elif typ=='error':
                    if messagebox.askyesno('Scanner',a[0]+'\n\nDo you want to create a problem report? You can check it before sharing it.',
                                           icon='error',default='no'):problem_report.show(self)
                elif typ=='ask':
                    prompt,response=a
                    if 'winget' in prompt or 'Windows Package Manager' in prompt:
                        ans='y' if messagebox.askyesno('Install OCR',prompt) else 'n'
                    elif 'executable' in prompt:ans=filedialog.askopenfilename(title='Select tesseract.exe')
                    elif 'logged in' in prompt:
                        if not messagebox.askokcancel('Sign in','Complete login in HoYoLAB, then click OK to continue.'):self.cancel_run()
                        ans=''
                    else:
                        ans=simpledialog.askstring('Browser',prompt,initialvalue='')
                        if ans is None:self.cancel_run();ans=''
                    response.put(ans)
                elif typ=='paused':
                    self.paused=True
                    self.can_pause=True
                    self.pause_status()
                elif typ=='resumed':
                    self.can_pause=True
                    self.status.set('Scanning…')
                elif typ=='voice':
                    self.speak(*a)
                elif typ=='meter':self.meter=a[0]
                elif typ=='start_clock':
                    self.clock=ScanTime(*a)
                    self.login_worked()
                    self.can_pause=not self.stop.is_set()
                    self.status.set('Finding character cards…')
                elif typ=='stop_clock':
                    self.clock.end=a[0]
                    self.tick()
                elif typ=='progress':
                    stamp,frac,msg,n,done,total=a
                    self.clock.update(stamp,done,total)
                    self.progress=100*frac
                    if not self.gate.request.is_set():self.status.set(msg)
                    self.line(msg);self.meta.set(f'{frac:.0%}   ·   {n} flags')
                elif typ=='update':self.updates.receive(*a)
                elif typ=='signed_in':self.signed_in(*a)
                elif typ=='done':
                    for name,state in list(self.records.states.items()):
                        if state in ('pending','scanning'):self.records.states[name]='complete'
                    self.progress=self.progress or 0
                    if a[0]=='Scan complete':
                        self.progress=100
                        if self.clock and self.clock.end is not None:
                            summary=self.clock.summary(USER_DATA)
                            self.speed.set(summary)
                            self.line(f'{self.clock.done} characters   •   {self.elapsed.get()} elapsed   •   {summary}')
                    else:self.remaining.set('—')
                    self.busy(False);self.status.set(a[0]);self.line(a[0])
                    n=len(self.session.queue())
                    self.meta.set(f'{n} items for review')
                    if self.session.file.backup is False:self.session.file.backup=None
                    if n:self.review()
        except Empty:pass
        finally:
            if self.clock and self.clock.end is None:self.tick()
            if not self.closing:self.root.after(12 if not self.events.empty() else 80,self.poll)

def main():
    lettering.register()
    root=tk.Tk()
    app=App(root)
    root.report_callback_exception=app.callback_error
    if not account_dialog.saved_url(app.prefs):root.after(400,app.sign_in)
    # Not part of App, so the self-test stays offline.
    root.after(1200,app.updates.start)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        app.request_stop()
        if app.worker and app.worker.is_alive():app.worker.join()
