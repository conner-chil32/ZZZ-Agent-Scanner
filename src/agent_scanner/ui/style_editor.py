"""Change a custom style while the app shows it. Changes are saved as they are made."""
import re
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import Image

from agent_scanner.ui import styles, theme
from agent_scanner.ui.widgets import btn, label

FILES=[('Agent Scanner style','*'+styles.SUFFIX),('All files','*.*')]
# Text and what it is drawn on, to warn about colors that are hard to read.
PAIRS=(('fg','bg'),('fg','card'),('muted','bg'),('muted','card'),('fg','line'),('accent','bg'))

def customize(app):
    """Edit the style in use. A built-in one is copied first, so it can always be gone back to."""
    if not app.custom:
        try:style=styles.add(styles.copy(app.design))
        except OSError as exc:
            messagebox.showerror('Custom style','The style could not be saved.\n\n'+str(exc),parent=app.root)
            return
        app.choose_style(style.id)
        app.save_settings()
    open_editor(app)

def open_editor(app):
    editor=app.style_editor
    if editor and editor.style.id==app.custom:
        editor.win.lift()
        editor.win.focus_set()
        return
    if editor:editor.close()
    app.style_editor=StyleEditor(app,styles.library[app.custom])

def bring_in(app):
    """Add a style from a file someone shared, and use it."""
    path=filedialog.askopenfilename(parent=app.root,title='Import a style',filetypes=FILES)
    if not path:return
    try:style=styles.add(styles.read(Path(path)))
    except (OSError,ValueError) as exc:
        messagebox.showerror('Import a style','This style could not be imported.\n\n'+str(exc),parent=app.root)
        return
    app.choose_style(style.id)
    app.save_settings()

class StyleEditor:
    def __init__(self,app,style):
        self.app=app
        self.style=style
        self.before=style.data()
        self.save_job=self.draw_job=None
        self.syncing=self.closing=False
        self.rows={}
        self.win=win=tk.Toplevel(app.root)
        win.title('Edit style')
        win.transient(app.root)
        win.resizable(False,False)
        panel=ttk.Frame(win,padding=18)
        panel.pack(fill='both',expand=True)
        head=ttk.Frame(panel)
        head.pack(fill='x')
        label(head,'Name').pack(side='left')
        self.name=tk.StringVar(win,value=style.name)
        self.entry=ttk.Entry(head,textvariable=self.name,width=28)
        self.entry.pack(side='left',padx=10,ipady=3)
        self.entry.bind('<Return>',lambda e:self.rename())
        self.entry.bind('<FocusOut>',lambda e:self.rename())
        label(head,'Layout: '+style.base,'Small.TLabel').pack(side='left')
        body=ttk.Frame(panel)
        body.pack(fill='x',pady=(12,0))
        left,right=ttk.Frame(body),ttk.Frame(body)
        left.pack(side='left',anchor='n')
        right.pack(side='left',anchor='n',padx=(26,0))
        modes=ttk.Frame(left)
        modes.pack(anchor='w',pady=(0,6))
        for text,value in (('Dark mode',True),('Light mode',False)):
            ttk.Radiobutton(modes,text=text,variable=app.dark,value=value,command=self.turn).pack(side='left',padx=(0,14))
        self.table(left,'mode',styles.PALETTE)
        own=[(key,name) for key,name,_,_ in styles.OWN[style.base]]
        if own:
            label(right,'In both modes').pack(anchor='w',pady=(0,6))
            self.table(right,'both',own)
        label(right,'Background picture').pack(anchor='w',pady=(12 if own else 0,6))
        line=ttk.Frame(right)
        line.pack(anchor='w')
        btn(line,'Choose…',self.choose_picture).pack(side='left')
        self.remove=btn(line,'Remove',lambda:self.picture(None))
        self.remove.pack(side='left',padx=6)
        line=ttk.Frame(right)
        line.pack(anchor='w',fill='x',pady=(8,0))
        label(line,'Faint','Small.TLabel').pack(side='left')
        self.strength=tk.DoubleVar(win,value=style.strength)
        self.slider=ttk.Scale(line,from_=5,to=100,variable=self.strength,command=self.slide,length=170)
        self.slider.pack(side='left',padx=8)
        label(line,'Strong','Small.TLabel').pack(side='left')
        self.note=label(panel,'','Small.TLabel',wraplength=560)
        self.note.pack(anchor='w',pady=(12,0))
        foot=ttk.Frame(panel)
        foot.pack(fill='x',pady=(14,0))
        btn(foot,'Done',self.close,True).pack(side='right')
        self.undo=btn(foot,'Undo changes',self.undo_all)
        self.undo.pack(side='right',padx=8)
        btn(foot,'Delete…',self.delete).pack(side='left')
        btn(foot,'Export…',self.export).pack(side='left',padx=8)
        win.protocol('WM_DELETE_WINDOW',self.close)
        win.bind('<Escape>',lambda e:self.close())
        self.sync()
        win.update_idletasks()
        root=app.root
        x=root.winfo_rootx()+root.winfo_width()-win.winfo_reqwidth()-30
        y=root.winfo_rooty()+root.winfo_height()-win.winfo_reqheight()-60
        win.geometry(f'+{max(0,x)}+{max(0,y)}')
        win.focus_set()

    # Colors

    def table(self,parent,part,colors):
        grid=ttk.Frame(parent)
        grid.pack(anchor='w')
        for i,(key,name) in enumerate(colors):
            # A frame, since Windows buttons only show their color well when they are flat.
            edge=tk.Frame(grid,bd=0)
            edge.grid(row=i,column=0,pady=3)
            chip=tk.Button(edge,width=5,relief='flat',bd=0,cursor='hand2',highlightthickness=0,command=lambda k=(part,key),n=name:self.pick(k,n))
            chip.pack(padx=1,pady=1)
            label(grid,name).grid(row=i,column=1,sticky='w',padx=10)
            value=tk.StringVar(self.win)
            entry=ttk.Entry(grid,textvariable=value,width=9)
            entry.grid(row=i,column=2,ipady=2)
            value.trace_add('write',lambda *a,k=(part,key):self.typed(k))
            entry.bind('<FocusOut>',lambda e:self.sync())
            reset=btn(grid,'Reset',lambda k=(part,key):self.set(k,None))
            reset.configure(style='Small.TButton')
            reset.grid(row=i,column=3,padx=(8,0),pady=2)
            self.rows[part,key]=edge,chip,value,reset

    def part(self,part):return part if part=='both' else 'dark' if self.app.dark.get() else 'light'

    def usual(self,part,key):
        """The color the layout comes with."""
        if part=='both':return next(o[2] for o in styles.OWN[self.style.base] if o[0]==key)
        return theme.DESIGNS[self.style.base][2 if self.app.dark.get() else 3][[k for k,_ in styles.PALETTE].index(key)]

    def color(self,part,key):
        return self.style.colors[self.part(part)].get(key) or self.usual(part,key)

    def pick(self,where,name):
        chosen=colorchooser.askcolor(self.color(*where),parent=self.win,title=name)[1]
        if chosen:self.set(where,chosen)

    def typed(self,where):
        value=self.rows[where][2].get().strip().lower()
        if not self.syncing and re.fullmatch('#?[0-9a-f]{6}',value):self.set(where,'#'+value.lstrip('#'))

    def set(self,where,color):
        """Change a color, or use the usual one again."""
        part,key=where
        colors=self.style.colors[self.part(part)]
        if color is None or color==self.usual(part,key):colors.pop(key,None)
        elif colors.get(key)==color:return
        else:colors[key]=color.lower()
        self.changed()

    def turn(self):
        """Show the other mode's colors, in the app too."""
        self.app.restyle()
        self.app.save_settings()

    # The rest of the style

    def rename(self):
        name=styles.free_name(self.name.get(),self.style) if styles.tidy(self.name.get()) else self.style.name
        self.name.set(name)
        if name!=self.style.name:
            self.style.name=name
            self.changed()

    def choose_picture(self):
        path=filedialog.askopenfilename(parent=self.win,title='Choose a background picture',
            filetypes=[('Pictures','*.png *.webp *.jpg *.jpeg *.bmp'),('All files','*.*')])
        if not path:return
        try:self.picture(Path(path).read_bytes())
        except (OSError,ValueError,Image.DecompressionBombError):
            messagebox.showerror('Choose a picture','This picture could not be used. Try a PNG, WebP or JPG file.',parent=self.win)

    def picture(self,raw):
        self.style.set_picture(raw)
        self.changed()

    def slide(self,value):
        value=round(float(value))
        if self.syncing or value==self.style.strength:return
        self.style.strength=value
        # Wait for the slider to rest for a moment, since the whole page is drawn again.
        if self.draw_job:self.win.after_cancel(self.draw_job)
        self.draw_job=self.win.after(90,self.changed)

    # Showing and saving

    def changed(self):
        if self.draw_job:self.win.after_cancel(self.draw_job)
        self.draw_job=None
        self.app.restyle()
        if self.save_job:self.win.after_cancel(self.save_job)
        self.save_job=self.win.after(400,self.save)

    def save(self):
        if self.save_job:self.win.after_cancel(self.save_job)
        self.save_job=None
        try:styles.write(styles.location(self.style),self.style)
        except OSError as exc:
            self.note.configure(text='Not saved: '+str(exc.strerror or exc))
            return False
        return True

    def sync(self):
        """Show the style as it is now."""
        self.syncing=True
        self.win.configure(bg=self.app.bg)
        for (part,key),(edge,chip,value,reset) in self.rows.items():
            color=self.color(part,key)
            edge.configure(bg=self.app.palette[3])
            chip.configure(bg=color,activebackground=color)
            if value.get().strip().lower()!=color:value.set(color)
            reset.configure(state='normal' if key in self.style.colors[self.part(part)] else 'disabled')
        self.strength.set(self.style.strength)
        on='normal' if self.style.picture else 'disabled'
        self.remove.configure(state=on)
        self.slider.state(['!disabled' if self.style.picture else 'disabled'])
        self.undo.configure(state='normal' if self.style.data()!=self.before else 'disabled')
        names=dict(styles.PALETTE)
        hard=next(((a,b) for a,b in PAIRS if styles.contrast(self.color('mode',a),self.color('mode',b))<2.5),None)
        self.note.configure(text=f'{names[hard[0]]} is hard to read on {names[hard[1]].lower()}. Try colors that are further apart.' if hard else 'Changes show in the app right away. Open the dashboard or a build to see them there.')
        self.syncing=False

    def undo_all(self):
        """Go back to how the style was when this window opened."""
        self.style.restore(self.before)
        self.name.set(self.style.name)
        self.changed()

    def export(self):
        self.rename()
        name=re.sub(r'[<>:"/\\|?*]+',' ',self.style.name).strip(' .') or 'style'
        path=filedialog.asksaveasfilename(parent=self.win,title='Export style',initialfile=name+styles.SUFFIX,defaultextension=styles.SUFFIX,filetypes=FILES)
        if not path:return
        try:styles.write(Path(path),self.style)
        except OSError as exc:
            messagebox.showerror('Export style','The file could not be saved.\n\n'+str(exc),parent=self.win)
            return
        self.note.configure(text=f'Exported to {Path(path).name}. Anyone can add it with Import style in Settings.')

    def delete(self):
        if not messagebox.askyesno('Delete style',f'Delete “{self.style.name}”? This cannot be undone.',parent=self.win):return
        try:styles.delete(self.style)
        except OSError as exc:
            messagebox.showerror('Delete style','The style could not be deleted.\n\n'+str(exc),parent=self.win)
            return
        self.close(False)
        self.app.choose_style(self.style.base)
        self.app.save_settings()

    def close(self,save=True):
        app=self.app
        # Showing a new name can ask an editor of another style to close, which this one is doing already.
        if self.closing or app.style_editor is not self:return
        self.closing=True
        if save:
            self.rename()
            if not self.save() and not messagebox.askyesno('Edit style','The last changes could not be saved. Close anyway?',parent=self.win):
                self.closing=False
                return
        app.style_editor=None
        for job in (self.save_job,self.draw_job):
            if job:self.win.after_cancel(job)
        self.win.destroy()
