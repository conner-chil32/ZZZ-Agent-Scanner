"""Catalog window. Scans run on a worker thread and report through a queue."""
import json,logging,queue,sys,tempfile,threading,time
import tkinter as tk
from tkinter import ttk,messagebox

from PIL import Image,ImageTk

from agent_scanner.catalog import builder as c, editor
from agent_scanner.ui.widgets import set_icon

class App:
    def __init__(self,r):
        self.r=r
        self.report=c.ROOT/'catalog_startup.log'
        try:self.report.touch()
        except OSError:self.report=c.Path(tempfile.gettempdir())/'catalog_startup.log'
        logging.basicConfig(filename=self.report,encoding='utf8',level=logging.INFO,format='%(asctime)s %(message)s')
        logging.info('Catalog 1.11 launched via %s',sys.executable)
        def callback_error(*info):
            logging.error('UI error',exc_info=info)
            messagebox.showerror('Catalog error',str(info[1])+'\n'+str(self.report))
        r.report_callback_exception=callback_error
        set_icon(r)
        r.title('W-Engine  /  Catalog Scanner 1.11')
        r.geometry('1060x765')
        r.minsize(820,610)
        r.configure(bg='#10191c')
        self.events=queue.Queue()
        self.stop=threading.Event()
        self.pause=threading.Event()
        self.worker=None
        self.closing=False
        self.status=tk.StringVar(value='Prydwen reads level 60 stats, five Overclock levels and each card icon.')
        self.clock=tk.StringVar()
        self.mode=tk.StringVar(value='Prydwen')
        top=tk.Frame(r,bg='#10191c')
        top.pack(fill='x',padx=18,pady=14)
        tk.Label(top,text='///   W-ENGINE CATALOG',bg='#10191c',fg='#78ffdf',font=('Segoe UI',15,'bold')).pack(side='left')
        for title,fn in [('Review',self.review),('Stop',self.stop.set),('Pause',self.toggle),('Start',self.start)]:
            b=tk.Button(top,text=title,command=fn,bg='#78ffdf' if title=='Start' else '#26434b',fg='black' if title=='Start' else 'white',bd=0,padx=13,pady=7)
            b.pack(side='right',padx=3)
            if title=='Start':self.launch=b
            if title=='Pause':self.pausebutton=b
        ttk.Combobox(top,textvariable=self.mode,values=['Prydwen','Directory','File Search'],state='readonly',width=13).pack(side='right',padx=8)
        self.bar=ttk.Progressbar(r)
        self.bar.pack(fill='x',padx=20)
        for var in (self.status,self.clock):
            line=tk.Frame(r,bg='#10191c')
            line.pack(fill='x',padx=18)
            if var is self.status:
                tk.Button(line,text='Edit JSON',command=self.edit,bg='#26434b',fg='white',bd=0,padx=10).pack(side='right')
            tk.Label(line,textvariable=var,bg='#10191c',fg='white',font=('Segoe UI',11),anchor='w').pack(fill='x',pady=2)
        self.preview=tk.Label(r,bg='#0a1012',fg='#9abcbc',text='OVER­CLOCK  /  CARD PREVIEW')
        self.preview.place(relx=.02,rely=.20,relwidth=.35,relheight=.77)
        self.names=tk.Listbox(r,bg='#0a1012',fg='#78ffdf',bd=0,font=('Segoe UI',11))
        self.log=tk.Text(r,bg='#15272c',fg='#ddf4f4',bd=0,padx=14,pady=14,wrap='word',font=('Consolas',10))
        self.log.place(relx=.39,rely=.20,relwidth=.59,relheight=.77)
        self.note('Output folder  '+str(c.ROOT)+'\nPrydwen saves PNGs in w_engines. Check directory_review.json for incomplete cards.')
        self.r.protocol('WM_DELETE_WINDOW',self.close)
        self.r.after(100,self.poll)
    def note(self,text):
        self.log.insert('end',text+'\n\n')
        self.log.see('end')
    def active(self):return self.worker and self.worker.is_alive()
    def toggle(self):
        if not self.active():return
        if self.pause.is_set():self.pause.clear()
        else:self.pause.set()
        self.status.set('Paused' if self.pause.is_set() else 'Resuming…')
        self.pausebutton.config(text='Resume' if self.pause.is_set() else 'Pause')
    def check(self):
        while self.pause.is_set() and not self.stop.wait(.1):pass
        if self.stop.is_set():raise c.Stop()
    def start(self):
        if self.active() or self.closing:return
        self.pause.clear()
        self.stop.clear()
        self.starttime=time.monotonic()
        self.bar['value']=0
        self.clock.set('')
        self.failed=False
        self.stat_count=None
        self.launch.config(text='Running',state='disabled')
        self.status.set('Starting…')
        self.note('Starting '+self.mode.get()+'…')
        logging.info('Start %s',self.mode.get())
        mode=self.mode.get()
        if mode in ('Prydwen','Directory','File Search'):
            self.names.delete(0,'end')
            self.names.place(relx=.02,rely=.20,relwidth=.35,relheight=.77)
            self.names.lift()
        else:self.names.place_forget()
        def send(k,v):
            if k!='image':logging.info('%s %s',k,v)
            if k=='verify':self.pause.set()
            self.events.put((k,v))
        def work():
            try:c.run(mode,self.check,send)
            except c.Stop:send('log','Stopped. Completed entries are saved.')
            except Exception as exc:
                logging.exception('Scan failed')
                send('error',str(exc) or type(exc).__name__)
            finally:send('done',None)
        self.worker=threading.Thread(target=work)
        self.worker.start()
    def poll(self):
        while not self.events.empty():
            k,v=self.events.get()
            if k=='verify' and not self.closing and not self.stop.is_set():
                self.pausebutton.config(text='Resume')
                self.status.set('Paused for verification. Complete the check in Chromium, then press Resume.')
                self.note('Verification requested by '+str(v))
                messagebox.showinfo('Catalog paused','Complete the human verification in the open browser on '+str(v)+'. Then click Resume in the scanner. You can also stop the scan.',parent=self.r)
            if k=='stats':self.stat_count=v
            if k=='names':
                self.names.delete(0,'end')
                self.names.insert('end',*v)
                self.names.see('end')
                self.status.set(f'{len(v)} unique names saved')
                self.bar.configure(maximum=max(len(v),106),value=len(v))
                self.clock.set(f'{len(v)} names • {self.stat_count} complete stat pairs • w_engine_lookup.json' if self.stat_count is not None else f'{len(v)} names • w_engine_names.json')
            if k=='stage':
                self.status.set(v)
                self.note(v)
            if k=='error':
                self.failed=True
                self.status.set('Scan stopped • '+v.splitlines()[0][:95])
                self.note(v)
                if not self.closing:messagebox.showerror('Scan stopped',v[:650]+'\n\nDiagnostic log\n'+str(self.report),parent=self.r)
            if k=='image':
                try:self.photo(self.preview,v)
                except Exception:logging.exception('Preview failed')
            if k=='log':self.note(v)
            if k=='progress':
                n,total,name=v
                self.status.set(f'{n} / {total} complete    •    {name}')
                self.bar.configure(maximum=total,value=n)
                elapsed=time.monotonic()-self.starttime
                self.clock.set(f'Elapsed {int(elapsed)}s     Estimated remaining '+(f'{int(elapsed*(total-n)/n)}s' if n else '…'))
            if k=='done':
                self.pausebutton.configure(text='Pause')
                self.launch.config(text='Start',state='normal')
                if not self.failed:self.status.set('Stopped' if self.stop.is_set() else 'Finished • See log for results or select Review.')
        if self.closing and not self.active():self.r.destroy()
        else:self.r.after(100,self.poll)
    def close(self):
        self.closing=True
        self.stop.set()
        self.status.set('Closing browser and OCR workers…')
    def photo(self,label,path):
        if not c.Path(path).exists():
            label.configure(image='',text='No capture')
            return
        with Image.open(path) as im:
            im.thumbnail((max(200,label.winfo_width()-8),max(360,label.winfo_height()-8)),Image.Resampling.LANCZOS)
            label.image=ImageTk.PhotoImage(im)
            label.configure(image=label.image,text='')
    def edit(self,only=False):
        if self.active():return messagebox.showinfo('Edit catalog','Stop or finish the scan before editing.')
        editor.Editor(self,only)
    def review(self):
        if self.mode.get()=='Prydwen':
            return self.edit(bool(c.load(c.ROOT/'directory_review.json')))
        if self.active():return messagebox.showinfo('Review','Stop or finish the scan before editing saved entries.')
        flags=c.load(c.FLAGS)
        if not flags:return messagebox.showinfo('Review','No outstanding flags.')
        win=tk.Toplevel(self.r)
        win.title('Review  /  W-Engines')
        win.geometry('1050x720')
        win.grab_set()
        name=tk.StringVar(value=next(iter(flags)))
        select=ttk.Combobox(win,textvariable=name,values=list(flags),state='readonly')
        select.pack(fill='x')
        reason=tk.Label(win,wraplength=940)
        reason.pack(fill='x')
        pic=tk.Label(win)
        pic.place(relx=0,rely=.14,relwidth=.37,relheight=.85)
        edit=tk.Text(win,wrap='word',undo=True)
        edit.place(relx=.38,rely=.14,relwidth=.61,relheight=.85)
        def show(i):
            self.photo(pic,c.ROOT/'captures'/c.digest(c.key(name.get()))[:16]/f'{i}.png')
        def refresh(*_):
            f=flags[name.get()]
            reason.config(text=' • '.join(f['issues'])[:150])
            edit.delete('1.0','end')
            edit.insert('end',json.dumps(f['candidate'],indent=2,ensure_ascii=False))
            show(1)
        def accept():
            try:
                item=json.loads(edit.get('1.0','end'))
                if item['name']!=name.get():raise ValueError('Keep the original name.')
                errors=[e for e in c.missing(item) if e not in ('gif','icon')]
                if errors:raise ValueError(', '.join(errors))
                c.commit(c.load(c.DB),name.get(),item)
                remaining=c.missing(item)
                if remaining:
                    flags[name.get()]=dict(issues=remaining,candidate=item)
                    c.save(c.FLAGS,flags)
                    messagebox.showinfo('Saved','Text saved. Missing media stays flagged. Run Artwork Only.',parent=win)
                    win.destroy()
                    return
                del flags[name.get()]
                c.save(c.FLAGS,flags)
            except Exception as exc:return messagebox.showerror('Check entry',str(exc),parent=win)
            if not flags:return win.destroy()
            name.set(next(iter(flags)))
            select.configure(values=list(flags))
            refresh()
        for i in range(1,6):ttk.Button(win,text=f'★ {i}',command=lambda j=i:show(j)).pack(side='left',anchor='n')
        ttk.Button(win,text='Save reviewed entry',command=accept).pack(side='right',anchor='n')
        select.bind('<<ComboboxSelected>>',refresh)
        win.after(120,refresh)

def main():
    root=tk.Tk()
    App(root)
    root.mainloop()
