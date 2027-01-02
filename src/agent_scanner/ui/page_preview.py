"""Activity, Import, Settings, Review and the small windows in miniature, for the Style Editor. Like the dashboard's preview, these run the real pages on made-up data."""
import tkinter as tk
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from PIL import ImageTk

from agent_scanner.scanning import performance as perf
from agent_scanner.scanning.scanner import REGIONS
from agent_scanner.paths import ASSETS
from agent_scanner.ui import account_dialog, activity_view, clear_data, css, dialogs, header, import_view, playback, portraits, problem_report, review_editor, settings_view, styles_view, theme, timing, update_dialog
from agent_scanner.ui.controls import cover
from agent_scanner.ui.formatting import SLOTS
from agent_scanner.ui.painter import Painter
from agent_scanner.ui.preview import BAR, HEIGHT, WIDTH, Drawn, Sample, Stage, Value, nothing, record

def report(names):
    """Timing for a scan that never happened."""
    kinds=('Navigation waits','Screenshot capture',perf.OCR,'Other work')
    phases=[dict(name='Roster detection',elapsed=3.1,seconds={kinds[0]:2.2,kinds[1]:.9},retried={},calls={})]
    for i,name in enumerate(names):
        parts=dict(zip(kinds,(2.1+i*7%5*.4,1.2+i*3%4*.3,1.6+i*5%7*.35,.3)))
        again={kinds[1]:.8} if i%5==2 else {}
        phases.append(dict(name=name,elapsed=sum(parts.values()),seconds=parts,retried=again,calls={'Retry':1} if again else {}))
    seconds={k:sum(p['seconds'].get(k,0) for p in phases) for k in kinds}
    return dict(elapsed=sum(seconds.values()),phases=phases,calls={},seconds=seconds,overlap={})

class Bar:
    """A scrollbar that is drawn once it knows where it is and what it shows."""
    def __init__(self,page):self.page=page
    def place(self,x,y,width,height):self.at=x,y,width,height
    def set(self,first,last):self.page.scrollbar(*self.at,float(first),float(last))
    def place_forget(self):pass

class Above(Drawn,header.Header):
    """The app name and page links."""
    def __init__(self,app,stage,here):
        self.screen=stage
        self.marks,self.written=[],{}
        Painter.__init__(self,app,stage)
        self.sticker=None
        self.here=here

class Board(Drawn):
    """What the previews of Activity, Import and Styles have in common."""
    def __init__(self,app,stage):
        self.screen=stage
        self.marks,self.written=[],{}
        self.known={}
        self.job=None
        self.open=True
        self.over=None
        self.areas=[]
        self.first=0
        self.fits=1
        # Skips the constructors that make widgets.
        real=next(k for k in (activity_view.Board,import_view.Board,styles_view.Board) if isinstance(self,k))
        super(real,self).__init__(app,stage)

    def finish(self):pass

    def place_button(self,key,*more):
        super().place_button(key,*more)
        self.buttons[key]=SimpleNamespace(configure=nothing)

class Activity(Board,activity_view.Board):
    def __init__(self,app,stage):
        super().__init__(app,stage)
        self.by='agent'
        self.follow_rows=self.follow_log=True
        self.sort=(None,False)
        self.traces=[]
        self.data=timing.Timing(report(app.records.names[:16]))
        self.row_scroll=Bar(self)
        # Point at a row, so its look under the mouse shows too.
        self.over=3

    def read_timing(self):pass

    def show_log(self,x,y,w,h,bg,fg):
        bg,fg,face,size,bold,italic=self.log_look(x,y,w,h,bg,fg)
        self.box(x,y,w-20,h,bg)
        f=self.font_named(face,size,bold,italic)
        for i,line in enumerate(self.a.log.get().split('\n')[:int(h//(size*1.35))]):
            self.write(x+2,y+size*.7+i*size*1.35,self.cut(line,f,w-26),f,fg,'w')

class Import(Board,import_view.Board):
    def __init__(self,app,stage):
        super().__init__(app,stage)
        self.bar=Bar(self)
        names=app.records.names
        self.scans=[(1_798_000_000-i*400_000,Path(f'C:/Scans/scan_2026-12-{23-i*4}_15-{59-i*7}/data.json')) for i in range(5)]
        self.inside={path:(names[i*3:i*3+14],(0,3,0,1,0)[i]) for i,(_,path) in enumerate(self.scans)}
        app.records.path=self.scans[0][1].resolve()
        self.picked=app.records.path if app.design!='Olive Drab' else self.scans[1][1].resolve()

    def contents(self,path,stamp):return self.inside[path]

class Styles(Board,styles_view.Board):
    covers={}

    def __init__(self,app,stage):
        super().__init__(app,stage)
        self.bar=Bar(self)

    def is_focused(self,key):return False

    def tidy(self,shown):pass

    def picture(self,key,x,y,w,h):
        # These only change with the styles on this PC, so making them once is enough.
        at=key,w,h
        if at not in self.covers:
            if len(self.covers)>200:self.covers.clear()
            self.covers[at]=cover(*at)
        self.screen.create_image(x,y,image=self.keep(self.covers[at]),anchor='nw')

    def keep(self,im):
        """A picture that lasts as long as this does."""
        self.shown=getattr(self,'shown',[])+[self.photo(im)]
        return self.shown[-1]

class Copied:
    """Real widgets, made where nobody sees them. paint() then copies them to a Stage."""

    def hide(self,parent,width,height,bg):
        win=tk.Frame(parent,bg=bg)
        win.place(x=-2*width,y=0,width=width,height=height)
        return win

    def needs(self):
        """How tall everything is together, if the page scrolls."""
        return 0

    def seen(self,w):
        """How much of a widget's height shows, as some have scrolled out of sight."""
        return w.winfo_height()

    def settle(self):
        """Let every widget know its size now, as no events are handled here."""
        for _ in range(3):
            self.win.update_idletasks()
            for w in self.every(self.win):
                if w.bind('<Configure>'):w.event_generate('<Configure>',width=w.winfo_width(),height=w.winfo_height())
        self.win.update_idletasks()

    def every(self,widget):
        for child in widget.winfo_children():
            yield child
            yield from self.every(child)

    def paint(self,page):
        """Draw a copy of every widget. page is a Painter with a Stage."""
        left,top=self.win.winfo_rootx(),self.win.winfo_rooty()
        self.photos_shown=[]
        for w in (self.win,*self.every(self.win)):
            if w is not self.win and not w.winfo_ismapped():continue
            height=self.seen(w)
            if height<1:continue
            x,y=w.winfo_rootx()-left,w.winfo_rooty()-top
            self.copy(page,w,x,y,w.winfo_width(),height)

    def copy(self,page,w,x,y,width,height):
        c=page.screen
        kind=w.winfo_class()
        if kind in ('Menu','TScrollbar','Scrollbar'):return
        part=getattr(w,'part',None)
        # A thin line needs some room around it to be clicked.
        room=3 if height<5 else 0
        if part:page.mark(part,x,y-room,width,height+2*room)
        if kind=='TLabel':
            size=12 if self.plain else 13
            page.write(x,y+height/2,w.cget('text'),page.font_named('Tahoma' if self.plain else 'Segoe UI',size,False,False),self.base.muted,'w')
            return
        def get(name):return str(w.cget(name))
        off=kind in ('Button','Entry','Menubutton') and get('state')=='disabled'
        back=get('disabledbackground' if kind=='Entry' and off else 'bg')
        c.create_rectangle(x,y,x+width,y+height,fill=back,outline='')
        line=int(w.cget('highlightthickness'))
        if line and get('highlightbackground')!=back:
            edge=get('highlightbackground')
            for a,b,u,v in ((0,0,width,line),(0,height-line,width,height),(0,0,line,height),(width-line,0,width,height)):c.create_rectangle(x+a,y+b,x+u,y+v,fill=edge,outline='')
        if kind=='Canvas':
            for name,a,b,u,v in getattr(w,'spots',()):page.mark(name,x+a,y+b,u,v)
            for item in w.find_all():
                what=w.type(item)
                at=[v+(y if i%2 else x) for i,v in enumerate(w.coords(item))]
                if what=='image':self.show_photo(page,w.itemcget(item,'image'),at[0],at[1],'nw')
                elif what=='rectangle':c.create_rectangle(*at,fill=w.itemcget(item,'fill'),outline=w.itemcget(item,'outline') if float(w.itemcget(item,'width')) else '')
                elif what=='text':
                    family,size,*style=w.tk.splitlist(w.itemcget(item,'font'))
                    c.create_text(*at,text=w.itemcget(item,'text'),anchor=w.itemcget(item,'anchor'),font=page.font_named(family,abs(int(size)),'bold' in ' '.join(style),'italic' in ' '.join(style)),fill=w.itemcget(item,'fill'))
                elif what=='line':c.create_line(*at,fill=w.itemcget(item,'fill'),width=float(w.itemcget(item,'width')))
            return
        if kind=='Frame':return
        # A label with only a picture keeps Tk's own font, which is a single name.
        family,size,*style=(*w.tk.splitlist(w.cget('font')),13)[:2] if len(w.tk.splitlist(w.cget('font')))<2 else w.tk.splitlist(w.cget('font'))
        style=' '.join(style)
        f=page.font_named(family,abs(int(size)),'bold' in style,'italic' in style)
        ink=get('disabledforeground') if off else get('fg')
        if kind=='Labelframe':
            light,dark=page.edges
            for color,shift in ((dark,0),(light,1)):
                a,b,u,v=x+shift,y+8+shift,x+width-2+shift,y+height-2+shift
                c.create_line(a,b,u,b,u,v,a,v,a,b,fill=color)
            words=get('text')
            if not words:return
            page.mark(w.title_part,x+10,y,f.measure(words)+6,17)
            c.create_rectangle(x+10,y,x+16+f.measure(words),y+17,fill=back,outline='')
            c.create_text(x+12,y+8,text=words,anchor='w',font=f,fill=ink)
            return
        if kind=='Entry':
            centre=get('justify')=='center'
            c.create_text(x+width/2 if centre else x+2,y+height/2,text=w.get(),anchor='center' if centre else 'w',font=f,fill=ink)
            return
        words,image=get('text'),get('image')
        pad=int(str(w.cget('padx')))+line+int(str(w.cget('bd')))
        if image:
            wide,tall=int(w.tk.call('image','width',image)),int(w.tk.call('image','height',image))
            if get('compound')=='left':
                self.show_photo(page,image,x+pad,y+(height-tall)/2,'nw')
                c.create_text(x+pad+wide,y+height/2,text=words,anchor='w',font=f,fill=ink)
                return
            if get('compound')=='center':
                self.show_photo(page,image,x+(width-wide)/2,y+(height-tall)/2,'nw')
                if words:c.create_text(x+width/2,y+height/2,text=words,anchor='center',font=f,fill=ink)
                return
            below=f.metrics('linespace') if words else 0
            self.show_photo(page,image,x+(width-wide)/2,y+(height-tall-below)/2,'nw')
            if words:c.create_text(x+width/2,y+(height+tall)/2,text=words,anchor='center',font=f,fill=ink)
            return
        if get('anchor')=='w':
            wrap=int(str(w.cget('wraplength'))) if kind=='Label' else 0
            more=dict(width=wrap*c.scale+4) if wrap else {}
            c.create_text(x+pad,y+height/2,text=words,anchor='w',font=f,fill=ink,**more)
        else:c.create_text(x+width/2,y+height/2,text=words,anchor='center',justify='center',font=f,fill=ink)

    def show_photo(self,page,name,x,y,anchor):
        plain=tk.PhotoImage(master=self.win)
        plain.tk.call(str(plain),'copy',name)
        self.photos_shown.append(page.photo(ImageTk.getimage(plain)))
        page.screen.create_image(x,y,image=self.photos_shown[-1],anchor=anchor)

class Settings(Copied,settings_view.SettingsView):
    def __init__(self,app,parent,width,height):
        self.app=app
        self.win=self.hide(parent,width,height,theme.token('--bg'))
        self.footer=tk.Frame(self.win,bg=theme.token('--bg'),padx=18,pady=10)
        self.footer.pack(side='bottom',fill='x')
        self.known={}
        self.build()
        if self.page.grid_slaves() and hasattr(self,'sheets'):
            # Every section at once, so each part is somewhere to click.
            for i,(name,sheet) in enumerate(self.sheets.items()):sheet.grid(row=i,column=1,sticky='new',pady=(0,18))
            self.page.grid_slaves(column=0)[0].grid(rowspan=len(self.sheets))
        self.settle()

    def needs(self):return self.page.winfo_reqheight()+self.footer.winfo_reqheight()

class Flags:
    """Things to review that no scan ever flagged. Stands in for a Session."""
    def __init__(self,names):
        self.data=dict(characters={n:record(i) for i,n in enumerate(names)})
        self.jobs={(names[2],SLOTS[0]):'base_stats',(names[7],'details'):'level, stats',(names[12],'engine'):'advanced_stats',(names[5],SLOTS[3]):'random_stats'}
        self.notes={n:{k:dict(reason=why)} for (n,k),why in self.jobs.items()}

    def queue(self):return list(self.jobs)
    def images(self,name,key):return [ASSETS/'slides'/f'0{i}.webp' for i in (1,2)]

    def get(self,name,key):
        agent=self.data['characters'][name]
        return deepcopy(agent if key=='details' else agent['equipment'][key])

class Review(Copied,review_editor.Editor):
    def __init__(self,app,parent,width,height):
        self.known={}
        self.place=parent,width,height
        super().__init__(app)
        self.settle()
        self.preview()
        self.draw_list()

    def window(self,bg):return self.hide(*self.place,bg)

    def make_sheet(self,n,k):
        sheet=super().make_sheet(n,k)
        # Cover Story folds away the values that are fine.
        sheet.unfolded=True
        return sheet

    def look_at(self,i):
        super().look_at(i)
        self.choice.configure(text='Agent page ▾')

    # Nothing here may take the keyboard from the editor, or happen after the widgets are gone.
    def see(self,widget):pass
    def defer_preview(self,event):pass

    def seen(self,w):
        height=w.winfo_height()
        if not self.area or not str(w).startswith(str(self.area)+'.'):return height
        left=self.area.winfo_rooty()+self.area.winfo_height()-w.winfo_rooty()
        return min(height,left) if w is self.form else height if height<=left else 0

REPORT="""WHAT HAPPENED
(Describe what you were doing and what went wrong.)

DETAILS
Agent Scanner: 1.0 (packaged)
System: Windows 11
Screen: 2560x1440, scaling 1.33
Mode: Full scan
Status: Ready
Flagged items: 2

LOG (last 250 lines)
Full scan: 28 agents
Roster found in 3.1 s
Checked every agent
Done. 2 items need review."""

class Download(update_dialog.Dialog):
    """An update that never was, half way."""
    def __init__(self,app,win):
        self.app=app
        release=SimpleNamespace(version='2.0.0',name='Setup.exe',size=92_000_000,setup=True,page='')
        self.updates=SimpleNamespace(state='downloading',release=release,part=.45,check=nothing,stop=SimpleNamespace(set=nothing))
        self.contents(win)
        self.refresh()

class Small(Copied):
    """The contents of one of the small windows."""
    TITLES={'updates':'Updates','report':'Report a problem','account':'HoYoLAB account','signout':'Sign out and clear data'}
    # The others are as large as what is in them.
    SIZES={'report':(820,640)}

    def __init__(self,app,parent,page):
        self.known={}
        self.win=win=tk.Frame(parent)
        self.kept=()
        if page=='updates':self.kept=Download(app,win)
        elif page=='report':problem_report.contents(win,REPORT,nothing,nothing,nothing)
        elif page=='account':
            self.kept=tk.StringVar(win,app.prefs['uid']),tk.StringVar(win,app.prefs['region'])
            account_dialog.contents(win,*self.kept,nothing,nothing)
        else:self.kept=clear_data.contents(win,nothing,nothing)
        dresser=dialogs.Dresser(app,win,'Sample.',self.known)
        dresser.dress()
        self.ttk=dresser.ttk
        size=self.SIZES.get(page)
        win.place(x=-5000,y=0,**(dict(width=size[0],height=size[1]) if size else {}))
        for _ in range(3):win.update_idletasks()
        self.size=size or (win.winfo_reqwidth(),win.winfo_reqheight())

    def copy(self,page,w,x,y,width,height):
        """Draw a ttk widget the way the theme does."""
        kind=w.winfo_class()
        if kind=='Frame':return super().copy(page,w,x,y,width,height)
        part=getattr(w,'part',None)
        if part:page.mark(part,x,y,width,height)
        c=page.screen
        if kind=='Text':
            back,ink,f=str(w.cget('bg')),str(w.cget('fg')),self.font(page,w.cget('font'))
            c.create_rectangle(x,y,x+width,y+height,fill=back,outline='')
            tall=f.metrics('linespace')
            left,top=int(str(w.cget('padx'))),int(str(w.cget('pady')))
            for i,line in enumerate(w.get('1.0','end-1c').split('\n')):
                if (i+1)*tall+top>height:break
                c.create_text(x+left,y+top+i*tall,text=page.cut(line,f,width-2*left),anchor='nw',font=f,fill=ink)
            return
        if kind=='TScrollbar':
            # These look the same in every style.
            c.create_rectangle(x+1,y+1,x+width-2,y+height-2,fill='#dcdad5',outline='')
            return
        if kind not in ('TLabel','TButton','TCheckbutton','TEntry','TCombobox','TProgressbar'):return
        style=str(w.cget('style'))
        state=[s for s in ('disabled','readonly','selected') if w.instate([s])]
        def get(name,*more):return str(self.ttk.lookup(style,name,state+list(more)))
        back=get('background')
        if kind=='TProgressbar':
            c.create_rectangle(x,y,x+width,y+height,fill=get('troughcolor'),outline=get('bordercolor'))
            c.create_rectangle(x+3,y+3,x+3+(width-6)*float(w.cget('value')),y+height-3,fill=back,outline='')
            return
        field=kind in ('TEntry','TCombobox')
        f=self.font(page,w.cget('font') if field else get('font'))
        ink=get('foreground')
        boxed=field or kind=='TButton'
        c.create_rectangle(x,y,x+width-boxed,y+height-boxed,fill=get('fieldbackground') if field else back,outline=get('bordercolor') if boxed else '')
        if field:
            room=max([int(str(v)) for v in self.ttk.lookup(style,'padding') or (1,)])+3
            c.create_text(x+room,y+height/2,text=w.get(),anchor='w',font=f,fill=ink)
            if kind=='TCombobox':
                a,b,arrow=x+width-11,y+height/2,get('arrowcolor')
                c.create_rectangle(x+width-20,y+1,x+width-2,y+height-2,fill=back,outline=get('bordercolor'))
                c.create_polygon(a-4,b-2,a+4,b-2,a,b+3,fill=arrow)
            return
        words=str(w.cget('text'))
        if kind=='TButton':c.create_text(x+width/2,y+height/2,text=words,anchor='center',font=f,fill=ink)
        elif kind=='TLabel':
            wrap=int(str(w.cget('wraplength') or 0))
            c.create_text(x+1,y+height/2,text=words,anchor='w',font=f,fill=ink,**(dict(width=wrap*c.scale) if wrap else {}))
        else:
            on=w.instate(['selected'])
            a,b=x+3,round(y+height/2-6)
            page.mark('.dialog .switch',a,b,12,12)
            c.create_rectangle(a,b,a+11,b+11,fill=get('indicatorbackground'),outline='#b8b3ab')
            if on:
                tick=get('indicatorforeground')
                c.create_line(a+3,b+3,a+9,b+9,fill=tick,width=2)
                c.create_line(a+3,b+9,a+9,b+3,fill=tick,width=2)
            c.create_text(x+18,y+height/2,text=words,anchor='w',font=f,fill=ink)

    def font(self,page,name):
        """A font as a page's Painter has it. name is what Tk was told, or one of its own names."""
        family,size,*style=(*self.win.tk.splitlist(name),-12)[:4]
        if isinstance(size,str) and not size.lstrip('-').isdigit():size,style=-12,()
        style=' '.join(map(str,style))
        return page.font_named('Segoe UI' if str(family).startswith('Tk') else family,abs(int(size)),'bold' in style,'italic' in style)

class WindowPreview:
    """One of the small windows, on a canvas."""
    HEAD=32

    def __init__(self,app,canvas,page):
        self.canvas=canvas
        self.page=page
        self.a=Sample(app,'idle')
        # Settings that are nobody's.
        self.a.prefs=dict(uid='1300000000',region=next(iter(REGIONS)))
        self.marks=[]
        self.usual={}

    def render(self,style,dark,width,height):
        a,c=self.a,self.canvas
        with theme.using(style,dark):
            a.dark.set(dark)
            a.design=style.design
            a.style_key=style.base
            a.palette=theme.palette(style.design,dark)
            c.delete('all')
            real=Small(a,c,self.page)
            try:
                wide,tall=real.size
                # Small ones are not made so large that they look blurred or clumsy.
                scale=max(.05,min((width-20)/wide,(height-20)/(tall+self.HEAD),1.5))
                left,top=round((width-wide*scale)/2),round((height-(tall+self.HEAD)*scale)/2)
                stage=Stage(c,self.HEAD,tall)
                stage.scale,stage.left,stage.top=scale,left,top
                stage.shared=True
                board=Above(a,stage,None)
                # The picture behind the pages is not behind these windows.
                board.view=None
                board.background=nothing
                board.start()
                # The bar that Windows puts on top, which no style can change.
                stage.create_rectangle(0,-self.HEAD,wide,0,fill='#e9ebef',outline='')
                f=board.font_named('Segoe UI',12,False,False)
                stage.create_text(12,-self.HEAD/2,text=real.TITLES[self.page],anchor='w',font=f,fill='#20242b')
                stage.create_text(wide-18,-self.HEAD/2,text='✕',anchor='center',font=f,fill='#20242b')
                stage.create_rectangle(0,0,wide,tall,fill=str(real.win.cget('bg')),outline='')
                board.mark('.dialog',0,0,wide,tall)
                real.paint(board)
            finally:real.win.destroy()
            self.marks=board.marks
            self.usual=real.known
            # Tk forgets fonts that nothing holds on to.
            self.kept=board,real

class PagePreview:
    """One of the pages, under the title bar and the header, on a canvas."""
    DRAWN={'activity':Activity,'import':Import,'styles':Styles}
    # Made of widgets.
    BUILT={'settings':Settings,'review':Review}

    def __init__(self,app,canvas,page):
        self.canvas=canvas
        self.page=page
        self.a=a=Sample(app,'flagged' if page=='review' else 'idle')
        a.last_frame=playback.slide(0)
        a.capture_title='Latest capture'
        a.speed=Value('')
        a.layout=SimpleNamespace(active=None,show=nothing,hide=nothing)
        a.header=SimpleNamespace(show=nothing)
        if page=='review':
            a.session=Flags(a.records.names)
            a.records.queue=a.session.queue()
        # Settings that are nobody's.
        a.prefs=dict(uid='1300000000',region=next(iter(REGIONS)))
        a.hidden,a.threads=Value(True),Value('6')
        a.output=str(settings_view.SCANS)
        real=app.records.assets
        a.records.assets=SimpleNamespace(folder=portraits.DEFAULT,source=real.source,figure=real.figure,art=real.art,figures=real.figures)
        self.marks=[]
        self.usual={}

    def render(self,style,dark,width,height):
        """Draw a style in the middle of a space."""
        a,c=self.a,self.canvas
        with theme.using(style,dark):
            a.dark.set(dark)
            a.design=style.design
            a.style_key,a.style_name=style.base,style.name
            a.palette=theme.palette(style.design,dark)
            c.delete('all')
            above=Above(a,Stage(c),'settings' if self.page=='styles' else self.page)
            head=above.tall()
            inside=Stage(c,BAR+head,HEIGHT-head)
            board=real=None
            try:
                if self.page in self.BUILT:
                    real=self.BUILT[self.page](a,c,WIDTH,HEIGHT-head)
                    if real.needs()>HEIGHT-head:
                        # Show all of it at once, as a preview does not scroll.
                        inside.height=real.needs()
                        real.win.place(height=inside.height)
                        real.settle()
                    board=Above(a,inside,self.page)
                else:board=self.DRAWN[self.page](a,inside)
                full=BAR+head+inside.height
                scale=max(.05,min(width/WIDTH,height/full))
                left,top=round((width-WIDTH*scale)/2),round((height-full*scale)/2)
                for stage in (above.screen,inside):
                    stage.scale,stage.left,stage.top=scale,left,top
                    stage.shared=True
                c.create_rectangle(left,top,left+WIDTH*scale,top+full*scale,fill=a.palette[0],outline='')
                # The picture behind a page is as tall as the whole window.
                a.root.winfo_height=lambda:full
                above.screen.height=head
                above.start()
                above.links_and_name()
                above.title_bar()
                if real:
                    board.start()
                    real.paint(board)
                else:board.draw()
            finally:
                if real:real.win.destroy()
            self.marks=[m for m in board.marks if css.PART[m[0]] and m[0].startswith('.'+self.page)]
            self.usual=(real or board).known
            # Tk forgets pictures that nothing holds on to.
            self.kept=above,board,real
