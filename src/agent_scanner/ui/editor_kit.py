"""Controls for the Style Editor and the CSS reference. They look the same in every style, so a broken one can still be fixed."""
import os
import re
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

from agent_scanner.ui.lettering import FONT_DIR

BG,PANEL,FIELD,LINE='#141517','#1c1d20','#26282c','#363940'
INK,QUIET,BLUE,BAD='#f0f1f3','#a3a8b2','#4c9dff','#ff8f8f'
FACE='Segoe UI'
# Plainer letters than DM Mono, for reading a lot of code.
CODE='Consolas' if os.name=='nt' else 'DM Mono'

def text(parent,words='',quiet=False,size=13,bold=False,**more):
    return tk.Label(parent,text=words,**{'bg':parent['bg'],'fg':QUIET if quiet else INK,'font':(FACE,-size,'bold' if bold else 'normal'),'anchor':'w','justify':'left',**more})

def frame(parent,bg=None,**more):return tk.Frame(parent,bg=bg or parent['bg'],**more)

def push(parent,words,command,main=False,**more):
    """A button. main is the one that matters most."""
    bg,fg=(BLUE,'#08111d') if main else (FIELD,INK)
    b=tk.Button(parent,text=words,command=command,relief='flat',bd=0,padx=12,pady=5,cursor='hand2',bg=bg,fg=fg,activebackground='#7ab6ff' if main else LINE,activeforeground=fg,
                disabledforeground='#6b7079',highlightthickness=1,highlightbackground=parent['bg'],highlightcolor=INK,font=(FACE,-13,'bold' if main else 'normal'))
    b.configure(**more)
    return b

def entry(parent,variable,width=10,mono=False):
    return tk.Entry(parent,textvariable=variable,width=width,relief='flat',bd=0,bg=FIELD,fg=INK,insertbackground=INK,disabledbackground=PANEL,disabledforeground=QUIET,
                    selectbackground=BLUE,selectforeground='#08111d',highlightthickness=1,highlightbackground=LINE,highlightcolor=BLUE,font=(CODE if mono else FACE,-13))

def menu(parent):
    return tk.Menu(parent,tearoff=0,bg=FIELD,fg=INK,activebackground=BLUE,activeforeground='#08111d',disabledforeground=QUIET,selectcolor=INK,bd=0,font=(FACE,-13))

def drop(m,widget):
    """Open a menu under a widget."""
    try:m.tk_popup(widget.winfo_rootx(),widget.winfo_rooty()+widget.winfo_height())
    finally:m.grab_release()

class Choice(tk.Frame):
    """A row of buttons where one is on."""
    def __init__(self,parent,options,command):
        super().__init__(parent,bg=LINE,padx=1,pady=1)
        self.buttons={}
        for i,(key,words) in enumerate(options):
            b=self.buttons[key]=push(self,words,lambda k=key:command(k),padx=9,pady=3,highlightbackground=LINE)
            b.grid(row=0,column=i,padx=(0 if i==0 else 1,0))

    def show(self,key):
        for k,b in self.buttons.items():
            on=k==key
            b.configure(bg=BLUE if on else FIELD,fg='#08111d' if on else INK,activebackground='#7ab6ff' if on else LINE,activeforeground='#08111d' if on else INK)

class Tip:
    """A few words that show while the mouse rests on a widget."""
    def __init__(self,widget,words):
        self.widget,self.words,self.win,self.job=widget,words,None,None
        widget.bind('<Enter>',lambda e:self.wait(),add='+')
        for name in ('<Leave>','<ButtonPress>','<Destroy>'):widget.bind(name,lambda e:self.hide(),add='+')

    def wait(self):
        self.hide()
        self.job=self.widget.after(450,self.show)

    def show(self):
        self.job=None
        words=self.words() if callable(self.words) else self.words
        if not words or not self.widget.winfo_exists():return
        self.win=win=tk.Toplevel(self.widget)
        win.overrideredirect(True)
        win.configure(bg=LINE)
        tk.Label(win,text=words,bg=FIELD,fg=INK,font=(FACE,-12),padx=8,pady=4,wraplength=300,justify='left').pack(padx=1,pady=1)
        win.update_idletasks()
        x=min(self.widget.winfo_rootx(),win.winfo_screenwidth()-win.winfo_reqwidth()-8)
        win.geometry(f'+{max(0,x)}+{self.widget.winfo_rooty()+self.widget.winfo_height()+5}')

    def hide(self):
        if self.job and self.widget.winfo_exists():self.widget.after_cancel(self.job)
        self.job=None
        if self.win:self.win.destroy()
        self.win=None

def bar(parent,command,across=False):
    """A scrollbar in the editor's colors."""
    s=ttk.Style(parent)
    for way in ('Vertical','Horizontal'):
        # No arrows, so nothing is left to see when everything fits.
        s.layout(f'Editor.{way}.TScrollbar',[(f'{way}.Scrollbar.trough',dict(sticky='ns' if way=='Vertical' else 'we',children=[(f'{way}.Scrollbar.thumb',dict(expand='1',sticky='nswe'))]))])
        s.configure(f'Editor.{way}.TScrollbar',gripcount=0,arrowsize=11,background=LINE,troughcolor=PANEL,bordercolor=PANEL,lightcolor=LINE,darkcolor=LINE,arrowcolor=QUIET)
        s.map(f'Editor.{way}.TScrollbar',background=[('disabled',PANEL),('active','#4a4e57')],bordercolor=[('disabled',PANEL)],lightcolor=[('disabled',PANEL)],darkcolor=[('disabled',PANEL)])
    return ttk.Scrollbar(parent,command=command,orient='horizontal' if across else 'vertical',style='Editor.Horizontal.TScrollbar' if across else 'Editor.Vertical.TScrollbar')

class Scrolled(tk.Frame):
    """A frame that scrolls. Put things in .inside."""
    def __init__(self,parent,width):
        super().__init__(parent,bg=PANEL)
        self.canvas=c=tk.Canvas(self,bg=PANEL,highlightthickness=0,bd=0,width=width)
        self.scroll=bar(self,c.yview)
        self.scroll.pack(side='right',fill='y')
        c.pack(side='left',fill='both',expand=True)
        c.configure(yscrollcommand=self.scroll.set)
        self.inside=tk.Frame(c,bg=PANEL)
        item=c.create_window(0,0,window=self.inside,anchor='nw')
        self.inside.bind('<Configure>',lambda e:c.configure(scrollregion=(0,0,1,max(e.height,1))))
        c.bind('<Configure>',lambda e:c.itemconfigure(item,width=e.width))
        self.bind('<Enter>',lambda e:self.bind_all('<MouseWheel>',self.wheel))
        self.bind('<Leave>',lambda e:self.unbind_all('<MouseWheel>'))
        self.bind('<Destroy>',lambda e:self.unbind_all('<MouseWheel>') if e.widget is self else None)

    def wheel(self,e):
        if self.canvas.yview()!=(0.0,1.0):self.canvas.yview_scroll(-1 if e.delta>0 else 1,'units')

def swatch(parent,color,size=16,radius=3):
    """A small square of a color, or a crossed out one for none."""
    n=4
    im=Image.new('RGB',(size*n,size*n),parent['bg'])
    pen=ImageDraw.Draw(im)
    pen.rounded_rectangle((0,0,size*n-1,size*n-1),radius*n,color[:3] if color and color[3] else FIELD,'#70757f',n)
    if not color or not color[3]:pen.line((n*3,size*n-n*3,size*n-n*3,n*3),'#70757f',n)
    elif color[3]<255:pen.polygon((n,size*n-n-1,size*n-n-1,size*n-n-1,size*n-n-1,n),'#70757f')
    return ImageTk.PhotoImage(im.resize((size,size),Image.Resampling.LANCZOS),master=parent)

def book(parent,size=20,color=INK):
    """A small dictionary: a closed book with an A and a Z on its cover."""
    n=8
    im=Image.new('RGBA',(size*n,size*n))
    pen=ImageDraw.Draw(im)
    def at(*v):return tuple(round(x*size*n/20) for x in v)
    w=at(1.5)[0]
    # The cover, the edge of the pages under it, and the spine.
    pen.rounded_rectangle(at(3,1.5,17,18.5),at(2)[0],None,color,w)
    pen.line(at(3.6,15,17,15),color,w)
    pen.line(at(6.4,2,6.4,15),color,round(w*.8))
    face=ImageFont.truetype(str(FONT_DIR/'BarlowCondensed_700Bold.ttf'),at(7.6)[0])
    pen.text(at(11.7,8.4),'AZ',color,font=face,anchor='mm')
    return ImageTk.PhotoImage(im.resize((size,size),Image.Resampling.LANCZOS),master=parent)

class Code(tk.Frame):
    """A box for CSS, with colors, line numbers and marks on the lines that have problems."""
    COLORS=dict(note='#7d8590',part='#ffcf70',name='#8ecbff',value='#d6dae1',word='#a7e3a1',number='#f0a6c8',token='#c9b2ff')

    def __init__(self,parent,changed,numbers=True,size=14,height=8):
        super().__init__(parent,bg=LINE,padx=1,pady=1)
        self.changed=changed
        self.numbers=tk.Canvas(self,width=44,bg=PANEL,highlightthickness=0,bd=0) if numbers else None
        if numbers:self.numbers.pack(side='left',fill='y')
        self.scroll=bar(self,self.view)
        self.scroll.pack(side='right',fill='y')
        self.box=t=tk.Text(self,wrap='none',height=height,width=20,relief='flat',bd=0,highlightthickness=0,bg=BG,fg=self.COLORS['value'],insertbackground=INK,selectbackground='#2c5687',
                           selectforeground=INK,inactiveselectbackground='#2c4058',padx=10,pady=8,spacing1=1,spacing3=1,font=(CODE,-size),undo=False,tabs=(size*2,))
        t.pack(side='left',fill='both',expand=True)
        for name,color in self.COLORS.items():t.tag_configure(name,foreground=color)
        t.tag_configure('wrong',background='#4a2226')
        t.tag_configure('here',background='#1f2a38')
        for name in ('wrong','here'):t.tag_lower(name)
        t.configure(yscrollcommand=self.scrolled)
        t.bind('<<Modified>>',self.modified)
        t.bind('<Tab>',self.tab)
        t.bind('<Return>',self.enter)
        t.bind('<Configure>',lambda e:self.after_idle(self.count))
        self.size=size
        self.wrong={}
        self.quiet=False

    def view(self,*args):
        self.box.yview(*args)
        self.count()

    def scrolled(self,a,b):
        self.scroll.set(a,b)
        self.count()

    def get(self):return self.box.get('1.0','end-1c')

    def put(self,words):
        """Show other text without calling changed. The cursor stays where it was."""
        if words==self.get():return
        t=self.box
        at,top=t.index('insert'),t.yview()[0]
        self.quiet=True
        t.delete('1.0','end')
        t.insert('1.0',words)
        t.mark_set('insert',at)
        t.yview_moveto(top)
        t.edit_modified(False)
        self.quiet=False
        self.paint()

    def modified(self,event=None):
        if not self.box.edit_modified():return
        self.box.edit_modified(False)
        if self.quiet:return
        self.paint()
        self.changed(self.get())

    def tab(self,event):
        self.box.insert('insert','  ')
        return 'break'

    def enter(self,event):
        t=self.box
        before=t.get('insert linestart','insert')
        if t.tag_ranges('sel'):t.delete('sel.first','sel.last')
        t.insert('insert','\n'+re.match(r'\s*',before)[0]+('  ' if before.rstrip().endswith('{') else ''))
        t.see('insert')
        return 'break'

    def paint(self):
        """Color the text."""
        t=self.box
        words=self.get()
        for name in self.COLORS:t.tag_remove(name,'1.0','end')
        starts=[0]+[m.end() for m in re.finditer('\n',words)]
        from bisect import bisect_right
        def tag(name,a,b):
            i,j=bisect_right(starts,a)-1,bisect_right(starts,b)-1
            t.tag_add(name,f'{i+1}.{a-starts[i]}',f'{j+1}.{b-starts[j]}')
        plain=words
        for m in re.finditer(r'/\*.*?(\*/|\Z)',words,re.S):
            tag('note',*m.span())
            plain=plain[:m.start()]+re.sub(r'[^\n]',' ',m[0])+plain[m.end():]
        for m in re.finditer(r'[^{}]+(?=\{)',plain):
            # Anything after the last } is the selector.
            lead=len(m[0])-len(m[0].lstrip())
            tag('part',m.start()+lead,m.end())
        for block in re.finditer(r'\{([^{}]*)(\}|\Z)',plain):
            for m in re.finditer(r'(?:^|;)\s*([\w-]+)\s*:([^;]*)',block[1]):
                off=block.start(1)
                tag('name',off+m.start(1),off+m.end(1))
                for v in re.finditer(r'("[^"\n]*"?|\'[^\'\n]*\'?)|(--[\w-]+)|(#[0-9a-fA-F]{3,8}\b|(?<![\w-])-?\d*\.?\d+(?:px|%|fr|deg|turn)?)',m[2]):
                    a=off+m.start(2)
                    tag('word' if v[1] else 'token' if v[2] else 'number',a+v.start(),a+v.end())
        self.count()

    def problems(self,lines):
        """Mark lines. lines is {number: text}."""
        self.wrong=lines
        self.box.tag_remove('wrong','1.0','end')
        for n in lines:self.box.tag_add('wrong',f'{n}.0',f'{n}.0 lineend+1c')
        self.count()

    def count(self):
        """Draw the line numbers that are on screen."""
        c=self.numbers
        if not c or not self.winfo_exists():return
        c.delete('all')
        i=self.box.index('@0,0')
        while True:
            info=self.box.dlineinfo(i)
            if info is None:break
            n=int(i.split('.')[0])
            c.create_text(36,info[1]+info[3]/2,anchor='e',text=n,fill=BAD if n in self.wrong else '#686e79',font=(CODE,-self.size+2))
            after=self.box.index(f'{n+1}.0')
            if after==i:break
            i=after

    def go(self,line,last=None):
        """Show a line, and light up everything to the last one."""
        t=self.box
        t.tag_remove('here','1.0','end')
        if last:t.tag_add('here',f'{line}.0',f'{last}.0 lineend+1c')
        t.mark_set('insert',f'{line}.0 lineend')
        # Near the top, with a little room above it.
        t.yview(max(0,line-4))
        t.see(f'{line}.0')
        t.focus_set()
