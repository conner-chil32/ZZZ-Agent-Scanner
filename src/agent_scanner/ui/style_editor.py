"""The Style Editor: make a style by pointing at parts of the app, or by writing its stylesheet."""
import re
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageTk

from agent_scanner.ui import css, css_reference, lettering, styles, theme
from agent_scanner.ui.editor_kit import BAD, BG, BLUE, CODE, FACE, FIELD, INK, LINE, PANEL, Choice, Code, Scrolled, Tip, book, drop, entry, frame, menu, push, text
from agent_scanner.ui.inspector import Inspector
from agent_scanner.ui.painter import installed
from agent_scanner.ui.preview import HEIGHT, STATES, WIDTH, Preview
from agent_scanner.ui.preview import BAR as TITLE
from agent_scanner.ui.widgets import open_path

KINDS=[('Agent Scanner style','*'+styles.SUFFIX),('All files','*.*')]
ADDABLE=[('Pictures and fonts','*.png *.jpg *.jpeg *.webp *.ttf *.otf')]
WORDS={'idle':'Before a scan','scanning':'While scanning','flagged':'Agents to review'}
PAGES=(('dashboard','Dashboard'),('activity','Activity'),('import','Import'),('settings','Settings'),('styles','Styles'),('review','Review'),('build','Build'),('stats','Stats + Skills'),('engine','W-Engine'),('disc','Drive Disc'),('picker','Choose art'),('share','Saved picture'),('phone','Phone picture'),
       ('updates','Updates'),('report','Report a problem'),('account','HoYoLAB account'),('signout','Sign out'))
# These are windows, which have the same parts.
WINDOWS=('updates','report','account','signout')
# The part that holds all the others on a page. Both saved pictures have the same ones.
ROOTS={'dashboard':'','activity':'.activity','import':'.import','settings':'.settings','styles':'.styles','review':'.review','build':'.build','stats':'.detail','engine':'.detail','disc':'.detail','picker':'.picker','share':'.share','phone':'.share',**dict.fromkeys(WINDOWS,'.dialog')}

def open_editor(app):
    """Edit the style in use. A built-in one is copied, so it can always be gone back to."""
    old=app.style_editor
    if old:
        old.win.deiconify()
        old.win.lift()
        old.win.focus_set()
        return
    app.style_editor=StyleEditor(app,styles.library[app.custom].twin() if app.custom in styles.library else styles.copy(app.style_key))

def bring_in(app):
    """Add a style from a file someone shared, and use it."""
    path=filedialog.askopenfilename(parent=app.root,title='Import a style',filetypes=KINDS)
    if not path:return
    try:style=styles.save(styles.read(Path(path)))
    except (OSError,ValueError) as exc:
        messagebox.showerror('Import a style','This style could not be imported.\n\n'+str(exc),parent=app.root)
        return
    app.choose_style(style.id)
    app.save_settings()

class StyleEditor:
    def __init__(self,app,draft):
        self.app=app
        # What is being edited. The app keeps its own copy until Save Style.
        self.draft=draft
        # What the preview shows. It stays behind while a bracket is missing.
        self.shown=draft
        self.saved=draft.state() if draft.id else None
        self.stamp=styles.stamp(draft) if draft.id else None
        self.past,self.future=[],[]
        self.last=('',0)
        self.part='.agent'
        self.states=()
        self.page='dashboard'
        # Where the parts of any other page are on the canvas, and how they look on their own.
        self.marks=[]
        self.usual={}
        self.state='idle'
        self.full=False
        self.dark=bool(app.dark.get())
        self.draw_job=self.small_job=None
        self.busy=False
        self.win=win=tk.Toplevel(app.root,bg=BG)
        win.title('Style Editor')
        wide,tall=min(1480,win.winfo_screenwidth()-60),min(900,win.winfo_screenheight()-110)
        win.geometry(f'{wide}x{tall}+{max(0,(win.winfo_screenwidth()-wide)//2)}+{max(0,(win.winfo_screenheight()-tall)//2-20)}')
        win.minsize(min(1080,wide),min(640,tall))
        win.protocol('WM_DELETE_WINDOW',self.close)
        self.top_bar()
        self.body=body=frame(win)
        body.pack(fill='both',expand=True,padx=8,pady=(0,8))
        self.parts_list()
        self.canvas=tk.Canvas(body,bg=BG,highlightthickness=0,bd=0,width=300,height=200)
        self.canvas.bind('<Configure>',lambda e:self.redraw())
        self.canvas.bind('<Button-1>',self.click)
        self.canvas.bind('<Motion>',self.hover)
        self.canvas.bind('<Leave>',lambda e:self.point(None))
        self.views={}
        self.strip=self.state_strip()
        self.rule_box=self.rule_editor()
        self.inspector=Inspector(self)
        self.code=Code(body,self.typed,height=10)
        self.code.box.bind('<ButtonRelease-1>',lambda e:self.follow_cursor(),add='+')
        self.side=self.side_panel()
        for key,fn in (('<Control-s>',self.save),('<Control-z>',self.undo),('<Control-y>',self.redo),('<Control-Z>',self.redo)):
            win.bind(key,lambda e,f=fn:f() or 'break')
        lettering.register_style(draft)
        self.arrange()
        self.choose('.agent')
        self.sync()
        self.watch()

    # The top of the window

    def top_bar(self):
        top=frame(self.win)
        top.pack(fill='x',padx=8,pady=8)
        self.name=tk.StringVar(self.win,value=self.draft.name)
        box=entry(top,self.name,24)
        box.configure(font=(FACE,-15,'bold'))
        box.pack(side='left',ipady=4)
        box.bind('<Return>',lambda e:self.canvas.focus_set())
        box.bind('<FocusOut>',lambda e:self.rename())
        Tip(box,'The name of the style')
        self.undo_button=push(top,'Undo',self.undo)
        self.undo_button.pack(side='left',padx=(8,0))
        self.redo_button=push(top,'Redo',self.redo)
        self.redo_button.pack(side='left',padx=(4,12))
        self.page_choice=PageMenu(top,self.turn)
        self.page_choice.button.pack(side='left',padx=(0,8))
        self.mode_choice=Choice(top,((True,'Dark'),(False,'Light')),self.light)
        self.mode_choice.pack(side='left')
        self.save_button=push(top,'Save Style',self.save,True)
        self.save_button.pack(side='right')
        Tip(self.save_button,'Keep the style and use it in the app (Ctrl+S)')
        push(top,'Share…',self.share).pack(side='right',padx=(0,6))
        more=push(top,'More ▾',lambda:self.more(more))
        more.pack(side='right',padx=(0,6))
        self.book=book(top)
        reference=push(top,'',lambda:css_reference.show(self.win),image=self.book,padx=6,pady=4)
        reference.pack(side='right',padx=(0,6))
        Tip(reference,'CSS reference: everything a stylesheet can use')
        self.note=text(top,'',quiet=True,size=12)
        self.note.pack(side='right',padx=10)

    def more(self,button):
        m=menu(self.win)
        m.add_command(label='Save as a new style',command=self.save_copy)
        m.add_command(label='Start again from…',state='disabled')
        for name in theme.DESIGNS:m.add_command(label='      '+name,command=lambda n=name:self.start_from(n))
        m.add_separator()
        m.add_command(label='Open folder',command=self.open_folder,state='normal' if self.draft.id else 'disabled')
        m.add_command(label='Delete style…',command=self.delete,state='normal' if self.draft.id else 'disabled')
        drop(m,button)

    def say(self,words):
        """A short note beside the buttons."""
        self.note.configure(text=words)
        if words!=self.standing():
            self.win.after(4000,lambda:self.win.winfo_exists() and self.note.configure(text=self.standing()))

    def standing(self):
        return 'Not saved yet' if self.saved is None else 'Unsaved changes' if self.changed() else 'Saved'

    def changed(self):return self.saved!=self.draft.state()

    # The parts on the left

    def parts_list(self):
        side=self.left=frame(self.body,PANEL,width=196)
        side.pack_propagate(False)
        self.full_button=push(side,'Open full stylesheet',self.toggle_full)
        self.full_button.pack(side='bottom',fill='x',padx=8,pady=8)
        text(side,'Parts',quiet=True,size=12).pack(fill='x',padx=12,pady=(8,2))
        # Long lists scroll on a small screen.
        c=self.tree=tk.Canvas(side,bg=PANEL,highlightthickness=1,highlightbackground=PANEL,highlightcolor=BLUE,bd=0,takefocus=1,cursor='hand2')
        c.pack(fill='both',expand=True)
        self.list_rows()
        c.bind('<Button-1>',lambda e:(c.focus_set(),self.pick_row(int(c.canvasy(e.y)//self.tall))))
        c.bind('<Configure>',lambda e:self.paint_tree())
        c.bind('<MouseWheel>',lambda e:c.yview_scroll(-1 if e.delta>0 else 1,'units'))
        for key,step in (('<Up>',-1),('<Down>',1)):c.bind(key,lambda e,s=step:self.pick_row(next(i for i,r in enumerate(self.rows) if r[0]==self.part)+s))
    tall=23

    def list_rows(self):
        """List the parts that are on this page."""
        self.rows=[(':root','Colors and pages',0)]
        def add(parent,depth):
            for p in css.PARTS:
                if css.within(p.selector)==parent and css.area(p.selector)==ROOTS[self.page]:
                    self.rows.append((p.selector,p.name,depth))
                    add(p.selector,depth+1)
        add('',0)

    def pick_row(self,i):
        if 0<=i<len(self.rows):self.choose(self.rows[i][0])

    def paint_tree(self):
        c=self.tree
        c.delete('all')
        w=c.winfo_width()
        edited=self.edited()
        for i,(part,name,depth) in enumerate(self.rows):
            y=i*self.tall
            on=part==self.part
            if on:c.create_rectangle(4,y+1,w-5,y+self.tall-1,fill='#25405f',outline='')
            c.create_text(12+depth*12,y+self.tall/2,anchor='w',text=name,fill='#747b86' if self.missing(part) else INK if on or depth<2 else '#cdd1d8',font=(FACE,-13))
            if part in edited:c.create_oval(w-18,y+9,w-13,y+14,fill=BLUE,outline='')
        c.configure(scrollregion=(0,0,1,len(self.rows)*self.tall+4))
        at=next(i for i,r in enumerate(self.rows) if r[0]==self.part)*self.tall
        top=c.canvasy(0)
        if at<top or at+self.tall>top+c.winfo_height():c.yview_moveto(max(0,at-60)/(len(self.rows)*self.tall+4))

    def missing(self,part):
        """Whether the pages of this style have no such part."""
        return bool(css.area(part) and self.usual and part not in self.usual)

    def edited(self):
        """The parts that are not as they were in the style this one started from."""
        def rules(sheet):
            found={}
            for where,rule in sheet.entries:
                for item in rule.items:found.setdefault(where.part,{})[where.mode,where.states,item.name]=item.value
            return found
        mine,usual=rules(self.shown.sheet),rules(styles.BUILT_IN[self.draft.base].sheet)
        return {p for p in {*mine,*usual} if mine.get(p)!=usual.get(p)}

    # Under the preview

    def state_strip(self):
        strip=frame(self.body)
        self.small={}
        for i,state in enumerate(STATES):
            box=frame(strip,LINE,padx=1,pady=1,cursor='hand2')
            box.grid(row=0,column=i,padx=(0 if i==0 else 8,0))
            c=tk.Canvas(box,width=168,height=105,bg=BG,highlightthickness=0,bd=0)
            c.pack()
            words=text(box,WORDS[state],size=12,bg=PANEL,anchor='center')
            words.pack(fill='x')
            for widget in (box,c,words):widget.bind('<Button-1>',lambda e,s=state:self.show_state(s))
            self.small[state]=box,c
        return strip

    def rule_editor(self):
        box=frame(self.body,PANEL)
        head=frame(box)
        head.pack(fill='x',padx=10,pady=(6,4))
        self.rule_title=text(head,'',size=12,quiet=True)
        self.rule_title.pack(side='left')
        self.rule_note=text(head,'',size=12)
        self.rule_note.configure(fg=BAD)
        self.rule_note.pack(side='right')
        self.rule=Code(box,self.typed_rule,numbers=False,height=7,size=13)
        self.rule.pack(fill='both',expand=True,padx=8,pady=(0,8))
        return box

    def side_panel(self):
        """Checks and files, beside the full stylesheet."""
        side=frame(self.body,PANEL)
        self.checks=Scrolled(side,300)
        self.checks.pack(fill='both',expand=True)
        return side

    # Arranging the window

    def arrange(self):
        body=self.body
        for w in (self.left,self.canvas,self.strip,self.rule_box,self.inspector.box,self.code,self.side):w.grid_forget()
        for i in (1,2):body.columnconfigure(i,weight=0,minsize=0)
        for i in (0,1,2):body.rowconfigure(i,weight=0,minsize=0)
        self.left.grid(row=0,column=0,rowspan=3,sticky='ns',padx=(0,8))
        if self.full:
            body.columnconfigure(1,weight=1)
            body.columnconfigure(2,minsize=440)
            body.rowconfigure(2,weight=1)
            self.canvas.configure(width=440,height=round(440*(HEIGHT+TITLE)/WIDTH))
            self.code.grid(row=0,column=1,rowspan=3,sticky='nsew',padx=(0,8))
            self.canvas.grid(row=0,column=2,sticky='ew')
            self.side.grid(row=2,column=2,sticky='nsew',pady=(8,0))
        else:
            body.columnconfigure(1,weight=1)
            body.columnconfigure(2,minsize=340)
            body.rowconfigure(0,weight=1)
            self.canvas.configure(width=300,height=200)
            self.canvas.grid(row=0,column=1,sticky='nsew',padx=(0,8))
            self.strip.grid(row=1,column=1,pady=8)
            self.rule_box.grid(row=2,column=1,sticky='ew',padx=(0,8))
            self.inspector.box.grid(row=0,column=2,rowspan=3,sticky='nsew')
        self.full_button.configure(text='Back to point and edit' if self.full else 'Open full stylesheet')

    def toggle_full(self):
        if self.full and css.broken(self.draft.css):
            self.list_checks()
            messagebox.showinfo('Style Editor','A bracket is missing somewhere. Checks shows the line.',parent=self.win)
            return
        self.full=not self.full
        self.arrange()
        self.sync()
        if self.full:self.reveal()

    # The preview

    def view(self,state):
        if state not in self.views:self.views[state]=Preview(self.app,self.canvas,state)
        return self.views[state]

    def page_view(self):
        if self.page not in self.views:
            # Settings opens this editor, so it cannot be imported before the editor is.
            from agent_scanner.ui.page_preview import PagePreview, WindowPreview
            self.views[self.page]=(WindowPreview if self.page in WINDOWS else PagePreview)(self.app,self.canvas,self.page)
        return self.views[self.page]

    def redraw(self,*args):
        """Draw the preview again soon. The small ones wait until nothing has changed for a moment."""
        if self.draw_job is None:self.draw_job=self.win.after(40,self.draw)
        if self.small_job:self.win.after_cancel(self.small_job)
        self.small_job=self.win.after(350,self.draw_small)

    def draw(self):
        self.draw_job=None
        c=self.canvas
        w,h=c.winfo_width(),c.winfo_height()
        if w<60 or h<60:return
        view=self.view(self.state)
        try:
            if self.page in ('activity','import','settings','styles','review',*WINDOWS):
                page=self.page_view()
                page.render(self.shown,self.dark,w,h)
                self.took(page.marks,page.usual)
                return
            if self.page=='dashboard':
                view.fit_to(0,0,w,h)
                view.render(self.shown,self.dark)
                self.outline()
                return
            picture,parts=view.build_picture(self.shown,self.dark,self.page)
        except Exception as exc:
            # Whatever a stylesheet does, it must still be possible to change it back.
            self.say('The preview could not be drawn: '+str(exc)[:60])
            return
        k=min((w-4)/picture.width,(h-4)/picture.height)
        self.picture=ImageTk.PhotoImage(picture.resize((max(1,round(picture.width*k)),max(1,round(picture.height*k))),Image.Resampling.LANCZOS),master=c)
        c.delete('all')
        wide,tall=self.picture.width(),self.picture.height()
        left,top=(w-wide)//2,(h-tall)//2
        c.create_image(left,top,image=self.picture,anchor='nw')
        k=wide/parts.size[0]
        self.took([(part,left+x*k,top+y*k,u*k,v*k) for part,x,y,u,v in parts.marks],parts.known())

    def took(self,marks,usual):
        """Keep where everything went on a page that was just drawn, and how it looks on its own."""
        self.marks=marks
        before,self.usual=self.usual,usual
        if before!=usual:
            # The fields show these where the stylesheet says nothing.
            if before.get(self.part) is None:self.inspector.build()
            else:self.inspector.sync()
            self.paint_tree()
        self.outline()

    def draw_small(self):
        self.small_job=None
        for state,(box,c) in self.small.items():
            box.configure(bg=BLUE if state==self.state else LINE)
            if self.full:continue
            name='small '+state
            if name not in self.views:
                self.views[name]=Preview(self.app,c,state)
                self.views[name].fit_to(0,0,168,105)
            try:self.views[name].render(self.shown,self.dark)
            except Exception:c.delete('all')

    def outline(self,part=None,color=BLUE,tag='picked'):
        """Draw a line around every place a part is."""
        part=part or self.part
        c=self.canvas
        c.delete(tag)
        if part in (':root','.window'):return
        marks=[m for m in self.places() if m[0]==part]
        for _,x,y,w,h in marks[:80]:c.create_rectangle(x-1,y-1,x+w,y+h,outline=color,width=2 if tag=='picked' and len(marks)<5 else 1,tags=tag)
        if marks and tag=='hover':
            _,x,y,w,h=marks[0]
            words=c.create_text(max(4,x)+5,max(11,y-9),anchor='w',text=css.PART[part].name,fill='#08111d',font=(FACE,-12,'bold'),tags=tag)
            a,b,u,v=c.bbox(words)
            c.tag_raise(words,c.create_rectangle(a-4,b-1,u+4,v+1,fill=color,outline='',tags=tag))

    def places(self):
        """Where every part on the page was drawn."""
        return self.view(self.state).marks if self.page=='dashboard' else self.marks

    def found(self,x,y):
        """The parts at a place on the canvas. What was drawn last is in front."""
        return list(dict.fromkeys(p for p,a,b,w,h in reversed(self.places()) if a<=x<a+w and b<=y<b+h))

    def hover(self,e):
        found=self.found(e.x,e.y)
        self.point(found[0] if found else None)

    def point(self,part):
        if part==getattr(self,'pointed',None):return
        self.pointed=part
        self.canvas.delete('hover')
        self.canvas.configure(cursor='hand2' if part else '')
        if part:self.outline(part,'#ffcf70','hover')

    def click(self,e):
        self.canvas.focus_set()
        found=self.found(e.x,e.y)
        if not found:return
        # Clicking the same place again goes to the part behind it.
        at=found.index(self.part)+1 if self.part in found and getattr(self,'clicked',None)==(e.x//6,e.y//6) else 0
        self.clicked=e.x//6,e.y//6
        self.choose(found[at%len(found)])

    def turn(self,page):
        self.show_page(page)
        if self.part!=':root' and css.area(self.part)!=ROOTS[page]:self.choose(ROOTS[page] or '.agent')
        else:self.paint_tree()
        self.redraw()

    def show_page(self,page):
        if page!=self.page:
            self.page=page
            self.marks,self.usual=[],{}
            self.pointed=None
            self.list_rows()
        self.page_choice.show(page)

    def follow(self,part):
        """Turn to the page that has a part."""
        if part==':root' or css.area(part)==ROOTS[self.page]:return
        # Most of these are only on the sheet of a W-Engine.
        page='engine' if part in ('.detail .choice','.detail .text','.detail .mark','.detail .column') else 'account' if part=='.dialog .field' else 'signout' if part in ('.dialog .check','.dialog .switch') else next(p for p,root in ROOTS.items() if root==css.area(part))
        self.show_page(page)
        self.redraw()

    def light(self,dark):
        self.dark=dark
        if self.part==':root':self.inspector.build()
        self.sync()

    def show_state(self,state):
        self.state=state
        self.turn('dashboard')

    # Choosing a part

    def choose(self,part,states=()):
        self.follow(part)
        self.part,self.states=part,tuple(states)
        self.inspector.build()
        self.paint_tree()
        self.show_rule()
        if self.full:self.reveal()
        elif self.canvas.find_all():self.outline()

    def selector(self,name=''):
        """The rule that an edit belongs in."""
        if self.part==':root':
            # Page colors differ between dark and light mode. The rest are shared, unless the style says otherwise.
            light=not self.dark and (not name or name in css.PALETTE or name in ('--good','--warn') or bool(name and css.get(self.draft.css,'.light',name)))
            return '.light' if light else ':root'
        plain=css.selector(self.part,self.states)
        light=css.selector(self.part,self.states,True)
        return light if not self.dark and css.find(self.draft.css,light) and (not name or css.get(self.draft.css,light,name)) else plain

    def reveal(self):
        """Go to the rule of this part in the full stylesheet."""
        rule=css.find(self.draft.css,self.selector())
        if not rule:
            # It may share a rule with other parts.
            rule=next((r for where,r in self.draft.sheet.entries if where.part==self.part and (not self.states or set(self.states)==where.states)),None)
        if rule:self.code.go(rule.line,self.draft.css.count('\n',0,rule.end)+1)
        else:self.say(css.selector(self.part,self.states)+' has no rule yet' if self.part!=':root' else '')

    def follow_cursor(self):
        """Select the part whose rule was clicked in the full stylesheet."""
        line=int(self.code.box.index('insert').split('.')[0])
        text_=self.draft.css
        for where,rule in self.draft.sheet.entries:
            if rule.line<=line<=text_.count('\n',0,rule.end)+1:
                if (where.part,set(where.states))!=(self.part,set(self.states)):
                    self.follow(where.part)
                    self.part,self.states=where.part,tuple(where.states)
                    self.inspector.build()
                    self.paint_tree()
                    self.outline()
                return

    # Changing the style

    def remember(self,source):
        """Keep the style as it is now, for Undo. Quick changes of the same thing count as one."""
        now=time.monotonic()
        if self.last[0]!=source or now-self.last[1]>1.5 or not self.past:
            self.past.append(self.draft.state())
            del self.past[:-200]
        self.last=source,now
        self.future.clear()

    def write(self,words,source):
        """Use new CSS. source is what it was typed into, which is left alone."""
        if words==self.draft.css:return
        if len(words)>styles.SHEET:
            self.say('The stylesheet is too long')
            return
        self.remember(source)
        self.draft.css=words
        self.sync(source)

    def put(self,name,value):
        """Set a property of the chosen part."""
        self.write(css.put(self.draft.css,self.selector(name),name,value),'field '+name)

    def typed(self,words):self.write(words,'code')

    def typed_rule(self,words):
        """Take the rule in the box under the preview, once it is whole."""
        rules,problems=css.scan(words)
        wanted=self.rule_of
        if len(rules)!=1 or problems or [' '.join(s.split()) for s in rules[0].selectors]!=[wanted]:
            self.rule_note.configure(text=f'Keep one rule here, for {wanted}' if not css.broken(words) else 'Something is missing. The last working version is shown')
            return
        self.rule_note.configure(text='')
        if not rules[0].items and not css.find(self.draft.css,wanted):return
        self.write(css.replace_rule(self.draft.css,wanted,words),'rule')
        self.note_rule()

    def show_rule(self):
        self.rule_of=self.selector()
        self.rule_title.configure(text='CSS for '+self.rule_of)
        self.rule.put(css.rule_text(self.draft.css,self.rule_of))
        self.note_rule()

    def note_rule(self):
        """Show what is wrong in the rule under the preview."""
        rule=css.find(self.draft.css,self.rule_of)
        last=self.draft.css.count('\n',0,rule.end)+1 if rule else 0
        wrong={p.line-rule.line+1:p.text for p in self.draft.sheet.problems if rule.line<=p.line<=last} if rule else {}
        self.rule.problems(wrong)
        self.rule_note.configure(text=next(iter(wrong.values()),''))

    def sync(self,source=''):
        """Show the draft everywhere, except where the change came from."""
        draft=self.draft
        if not css.broken(draft.css):self.shown=draft.twin()
        if source!='code' and self.full:self.code.put(draft.css)
        if source!='rule' and not self.full:self.show_rule()
        self.inspector.sync()
        self.mode_choice.show(self.dark)
        self.page_choice.show(self.page)
        for b,on in ((self.undo_button,self.past),(self.redo_button,self.future)):b.configure(state='normal' if on else 'disabled')
        self.note.configure(text=self.standing())
        self.paint_tree()
        if self.full:self.list_checks()
        self.redraw()

    def step(self,one,other):
        if not one:return
        other.append(self.draft.state())
        pages=self.draft.design
        self.draft.restore(one.pop())
        self.last=('',0)
        self.name.set(self.draft.name)
        lettering.register_style(self.draft)
        if pages!=self.draft.design or self.part==':root':self.inspector.build()
        self.sync()

    def undo(self):
        self.rename()
        self.step(self.past,self.future)

    def redo(self):self.step(self.future,self.past)

    def rename(self):
        name=styles.tidy(self.name.get())
        if name and name!=self.draft.name:
            self.remember('name')
            self.draft.name=name
            self.sync('name')
        self.name.set(self.draft.name)

    def start_from(self,name):
        if not messagebox.askokcancel('Start again',f'Replace the whole stylesheet with the one from {name}?\n\nYou can undo this.',parent=self.win):return
        self.remember('start')
        self.draft.base=name
        self.draft.css=styles.BUILT_IN[name].css
        self.inspector.build()
        self.sync()

    # Pictures and fonts

    def add_files(self,only=''):
        """Ask for files and add them to the style. Returns their new names."""
        kinds=ADDABLE if not only else [('Pictures','*.png *.jpg *.jpeg *.webp')] if only=='images' else [('Fonts','*.ttf *.otf')]
        paths=filedialog.askopenfilenames(parent=self.win,title='Add to the style',filetypes=kinds)
        added=[]
        for path in paths:
            try:
                raw=Path(path).read_bytes()
                if len(raw)>styles.LARGEST:raise ValueError('This file is too large.')
                if len(self.draft.files)>=styles.FILES:raise ValueError(f'A style can hold {styles.FILES} files.')
                if sum(map(len,self.draft.files.values()))+len(raw)>styles.LARGEST:raise ValueError('The style would be too large to share.')
                self.remember('files')
                added.append(self.draft.add(path,raw))
            except (OSError,ValueError,SyntaxError,Image.DecompressionBombError) as exc:
                messagebox.showerror('Add to the style',f'{Path(path).name} could not be added.\n\n{exc}',parent=self.win)
        if added:
            lettering.register_style(self.draft)
            self.sync()
        return added

    def remove_file(self,file):
        self.remember('files')
        self.draft.remove(file)
        self.sync()

    # Checks and files, beside the full stylesheet

    def list_checks(self):
        inside=self.checks.inside
        for child in inside.winfo_children():child.destroy()
        found=styles.checks(self.draft,installed(self.win))
        self.code.problems({line:words for line,words in found if line})
        head=frame(inside)
        head.pack(fill='x',padx=12,pady=(10,4))
        text(head,'Checks',bold=True).pack(side='left')
        text(head,str(len(found)) if found else 'All good',quiet=True,size=12).pack(side='left',padx=8)
        for line,words in found[:40]:
            b=tk.Button(inside,text=(f'Line {line}   ' if line else '')+words,command=lambda n=line:n and self.code.go(n),anchor='w',justify='left',wraplength=385,relief='flat',bd=0,padx=12,pady=3,cursor='hand2' if line else '',
                        bg=PANEL,fg='#ffc9c9',activebackground=FIELD,activeforeground=INK,highlightthickness=1,highlightbackground=PANEL,highlightcolor=BLUE,font=(FACE,-12))
            b.pack(fill='x')
        head=frame(inside)
        head.pack(fill='x',padx=12,pady=(14,4))
        text(head,'Files',bold=True).pack(side='left')
        push(head,'Add…',self.add_files,padx=8,pady=2).pack(side='right')
        if not self.draft.files:text(inside,'Pictures and fonts for this style.',quiet=True,size=12).pack(fill='x',padx=12)
        for file,raw in self.draft.files.items():
            row=frame(inside)
            row.pack(fill='x',padx=12,pady=1)
            use=f'url({file}) center / cover' if file.startswith('images/') else f'font-family: {styles.font_name(raw)};'
            name=tk.Button(row,text=file,command=lambda u=use:self.copy(u),anchor='w',relief='flat',bd=0,bg=PANEL,fg=INK,activebackground=FIELD,activeforeground=INK,cursor='hand2',
                           highlightthickness=1,highlightbackground=PANEL,highlightcolor=BLUE,font=(CODE,-12))
            name.pack(side='left',fill='x',expand=True)
            Tip(name,'Click to copy: '+use)
            push(row,'Remove',lambda f=file:self.remove_file(f),padx=6,pady=1,font=(FACE,-12)).pack(side='right')
            text(row,f'{max(1,len(raw)//1024):,} KB',quiet=True,size=12).pack(side='right',padx=6)
        row=frame(inside)
        row.pack(fill='x',padx=12,pady=(12,12))
        b=push(row,'Open folder',self.open_folder,padx=8,pady=2)
        b.pack(side='left')
        if not self.draft.id:b.configure(state='disabled')
        text(row,'Edit it in any program.' if self.draft.id else 'Save the style first.',quiet=True,size=12).pack(side='left',padx=8)

    def copy(self,words):
        self.win.clipboard_clear()
        self.win.clipboard_append(words)
        self.say('Copied')

    # Keeping it

    def save(self):
        """Keep the style and use it in the app."""
        self.rename()
        if css.broken(self.draft.css) and not messagebox.askyesno('Save Style','A bracket is missing, so some of this style is left out.\n\nSave it anyway?',parent=self.win):return False
        app=self.app
        try:
            styles.save(self.draft)
            # The app gets its own copy, so more edits do not show in it yet.
            styles.library[self.draft.id]=self.draft.twin()
        except OSError as exc:
            messagebox.showerror('Save Style','The style could not be saved.\n\n'+str(exc),parent=self.win)
            return False
        self.name.set(self.draft.name)
        self.saved=self.draft.state()
        self.stamp=styles.stamp(self.draft)
        if app.editor:
            # Review keeps the colors it opened with.
            app.custom=self.draft.id
            app.restyle_later=True
            words='Saved. It shows when you leave Review'
        else:
            app.choose_style(self.draft.id)
            words='Saved and in use'
        app.save_settings()
        self.sync()
        self.say(words)
        return True

    def save_copy(self):
        self.rename()
        self.draft.id=''
        self.draft.name=styles.free_name(self.draft.name)
        self.name.set(self.draft.name)
        self.saved=None
        self.save()

    def share(self):Share(self)

    def open_folder(self):
        try:open_path(styles.location(self.draft))
        except OSError as exc:messagebox.showerror('Open folder',str(exc),parent=self.win)

    def watch(self):
        """Notice when another program changes the style's folder."""
        if not self.win.winfo_exists():return
        if self.draft.id and not self.busy:
            now=styles.stamp(self.draft)
            # An empty stylesheet is a program that is still writing it.
            if now!=self.stamp and now and all(size for _,_,size in now):
                self.stamp=now
                self.busy=True
                try:self.reload()
                finally:self.busy=False
        self.win.after(900,self.watch)

    def reload(self):
        try:new=styles.open_folder(styles.location(self.draft))
        except (OSError,ValueError):return
        if new.css==self.draft.css and new.files==self.draft.files:return
        if self.changed() and not messagebox.askyesno('Style Editor','Another program changed this style.\n\nLoad that version? You can undo this.',parent=self.win):return
        self.remember('folder')
        self.draft.files=new.files
        self.draft.opened={}
        self.draft.css=new.css
        lettering.register_style(self.draft)
        self.inspector.build()
        self.sync()
        self.say('Loaded from the folder')

    def delete(self):
        name=self.draft.name
        if not messagebox.askokcancel('Delete style',f'Delete {name}?\n\nYou cannot undo this.',icon='warning',parent=self.win):return
        try:styles.delete(self.draft)
        except OSError as exc:
            messagebox.showerror('Delete style','The style could not be deleted.\n\n'+str(exc),parent=self.win)
            return
        app=self.app
        in_use=app.custom==self.draft.id
        self.shut()
        if in_use:
            app.choose_style(self.draft.base)
            app.save_settings()
        else:app.restyle()

    def close(self):
        """Close the window, after asking about changes. Returns whether it closed."""
        self.rename()
        if self.saved is None and not self.past:unsaved=False
        else:unsaved=self.changed()
        if unsaved:
            self.win.lift()
            answer=messagebox.askyesnocancel('Style Editor',f'Save your changes to {self.draft.name}?',parent=self.win)
            if answer is None or answer and not self.save():return False
        self.shut()
        return True

    def shut(self):
        """Close without asking."""
        for job in (self.draw_job,self.small_job):
            if job:self.win.after_cancel(job)
        self.app.style_editor=None
        self.win.destroy()

class PageMenu:
    """A button that says which page the preview shows, with a menu of the others."""
    def __init__(self,parent,command):
        self.command=command
        self.button=push(parent,'',self.open,width=16,anchor='w')
        Tip(self.button,'The page to change')

    def open(self):
        m=self.menu=menu(self.button)
        for key,name in PAGES:
            if key in ('build','share','updates'):m.add_separator()
            m.add_command(label=('✓  ' if key==self.page else '     ')+name,command=lambda k=key:self.command(k))
        drop(m,self.button)

    def show(self,page):
        self.page=page
        self.button.configure(text=dict(PAGES)[page]+'  ▾')

class Share:
    """Saves the style to one file, and says what is in it."""
    def __init__(self,editor):
        self.editor=editor
        self.win=win=tk.Toplevel(editor.win,bg=PANEL,padx=22,pady=18)
        win.title('Share style')
        win.transient(editor.win)
        win.resizable(False,False)
        draft=editor.draft
        text(win,'Share '+draft.name,size=18,bold=True).pack(anchor='w')
        text(win,'Saves everything to one file. Anyone can open it with Import style, under Change Style in Settings.',quiet=True,wraplength=400).pack(anchor='w',pady=(4,12))
        pictures=sum(f.startswith('images/') for f in draft.files)
        fonts=len(draft.files)-pictures
        held=['The stylesheet']+([f"{pictures} picture{'' if pictures==1 else 's'}"] if pictures else [])+([f"{fonts} font{'' if fonts==1 else 's'}"] if fonts else [])
        for words in (', '.join(held),'Nothing about your account, UID or scans','It cannot run code or go online'):text(win,'✓  '+words).pack(anchor='w',pady=1)
        if draft.files:text(win,'Only share pictures and fonts that you are allowed to pass on.',quiet=True,size=12,wraplength=400).pack(anchor='w',pady=(8,0))
        wrong=len(styles.checks(draft,installed(win)))
        if wrong:text(win,f"Checks found {wrong} thing{'' if wrong==1 else 's'} to look at. See the full stylesheet.",size=12,fg='#ffc9c9').pack(anchor='w',pady=(8,0))
        row=frame(win)
        row.pack(fill='x',pady=(14,0))
        text(row,'Made by').pack(side='left')
        self.author=tk.StringVar(win,value=draft.author)
        entry(row,self.author,24).pack(side='left',padx=8,ipady=3)
        text(row,'Optional',quiet=True,size=12).pack(side='left')
        row=frame(win)
        row.pack(fill='x',pady=(18,0))
        push(row,'Save file…',self.save,True).pack(side='right')
        push(row,'Cancel',win.destroy).pack(side='right',padx=6)
        win.bind('<Escape>',lambda e:win.destroy())
        win.update_idletasks()
        win.geometry(f'+{editor.win.winfo_rootx()+(editor.win.winfo_width()-win.winfo_reqwidth())//2}+{editor.win.winfo_rooty()+120}')
        win.grab_set()

    def save(self):
        draft=self.editor.draft
        author=styles.tidy(self.author.get(),40)
        if author!=draft.author:
            self.editor.remember('author')
            draft.author=author
        name=re.sub(r'[<>:"/\\|?*]+',' ',draft.name).strip(' .') or 'style'
        path=filedialog.asksaveasfilename(parent=self.win,title='Share style',initialfile=name+styles.SUFFIX,defaultextension=styles.SUFFIX,filetypes=KINDS)
        if not path:return
        try:styles.export(Path(path),draft)
        except OSError as exc:
            messagebox.showerror('Share style','The file could not be saved.\n\n'+str(exc),parent=self.win)
            return
        self.win.destroy()
        self.editor.sync()
        self.editor.say('Saved '+Path(path).name)
