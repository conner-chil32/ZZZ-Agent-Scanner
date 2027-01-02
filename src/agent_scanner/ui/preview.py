"""The app in miniature, for the Style Editor. It runs the real drawing code on sample agents, so it is always right."""
from tkinter import font
from types import SimpleNamespace

from PIL import Image, ImageTk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import agent_sheet, card_export, equipment_view, playback, portraits, theme, windowbar
from agent_scanner.ui.build_view import Build
from agent_scanner.ui.formatting import SLOTS
from agent_scanner.ui.layouts import Layout

# The size the app opens at, without its title bar.
WIDTH,HEIGHT=1310,786
BAR=windowbar.HEIGHT
STATES=('idle','scanning','flagged')
SHOWN=('jane_doe','ellen','miyabi','nicole','anby','billy','corin','lycaon','grace','koleda','rina','zhu_yuan','qingyi','seth','caesar','burnice','yanagi','lighter',
       'harumasa','astra_yao','evelyn','soukaku','piper','lucy','ben_bigger','anton','nekomata','soldier_11')

def nothing(*args,**more):pass

class Value:
    """Stands in for a Tk variable."""
    def __init__(self,value):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value
    def trace_add(self,*args):pass

class Empty:
    """Does nothing, whatever is asked of it."""
    def __getattr__(self,name):return nothing

def stat(name,value,percent=False):return dict(name=name,value=value,percent=percent)

def record(i):
    """A made-up build."""
    main=(('HP',2200,0),('ATK',316,0),('DEF',184,0),('CRIT Rate',24,1),('PEN Ratio',24,1),('ATK',30,1))
    more=[stat('CRIT DMG',9.6,True),stat('ATK',6,True),stat('PEN',18),stat('CRIT Rate',4.8,True)]
    sets=('Woodpecker Electro',)*4+('Puffer Electro',)*2
    equipment={slot:dict(level=15,slot=n+1,name=sets[n],base_stats=[stat(*main[n][:2],bool(main[n][2]))],random_stats=more) for n,slot in enumerate(SLOTS)}
    equipment['engine']=dict(level=60,name='Steel Cushion',overclock=1+i%5,base_stats=[stat('Base ATK',684)],advanced_stats=[stat('CRIT Rate',24,True)],effect='Increases Physical DMG by 20%.')
    return dict(level=60-i%3*10,mindscapes=i%7,skins={},equipment=equipment,
        stats=dict(hp=9314,atk=2681,impact=93,crit_rate=62.6,crit_dmg=141.2,anomaly_mastery=92,anomaly_proficiency=90,pen_ratio=24.0,energy_regen=1.2,**{'def':742}),
        skills=dict(basic_attack=11,dodge=9,assist=10,special_attack=11,chain_attack=11,core_skill=6),
        set_effects={'Woodpecker Electro':dict(pieces=4,active=[2,4]),'Puffer Electro':dict(pieces=2,active=[2])})

class Log:
    LINES=['Signed in','Found 28 agents']+[f'{i}/28  •  Agent {i}  •  complete' for i in range(1,9)]
    def get(self,*args):return '\n'.join(f'12:0{i//6}:{i*7%60:02}  '+line for i,line in enumerate(self.LINES))

class Sample:
    """An app with invented agents. state is idle, scanning or flagged."""
    def __init__(self,app,state):
        self.state=state
        self.dark=Value(True)
        self.design=theme.DEFAULT
        self.root=SimpleNamespace(winfo_width=lambda:WIDTH,winfo_height=lambda:HEIGHT+BAR,winfo_rootx=lambda:0,winfo_rooty=lambda:0,focus_get=nothing)
        self.artwork=self.voices=True
        live=self.running=self.can_pause=state=='scanning'
        self.paused=self.signing_in=self.closing=False
        self.editor=self.page=None
        self.checks={}
        names=[n for n in SHOWN if n in ck.KNOWN] or sorted(ck.KNOWN)[:28]
        flagged=(2,7,12) if state=='flagged' else ()
        cache={('characters',n):(record(i),(),i in flagged) for i,n in enumerate(names) if not live or i<9}
        states={n:'complete' if i<8 else 'scanning' if i==8 else 'pending' for i,n in enumerate(names)} if live else {}
        self.records=SimpleNamespace(path=None,cache=cache,states=states,names=names,queue=[(names[i],'level') for i in flagged],assets=app.records.assets)
        self.current=names[8] if live else names[0]
        self.clock=SimpleNamespace(done=8,total=len(names),end=None) if live else None
        self.progress=100*8.4/len(names) if live else 0
        self.last_frame=playback.slide(0) if live else None
        self.status=Value(f'9/{len(names)} • {ck.display(self.current)} • lower_left' if live else 'Ready')
        self.elapsed,self.remaining=Value('00:01:12'),Value('3 min')
        self.meta,self.mode,self.option=Value(''),Value(0),Value('')
        self.log=Log()
        self.updates=SimpleNamespace(release=None,show=nothing)

    def limit_valid(self):return True

    def __getattr__(self,name):
        # Commands of the real app, which buttons here never run.
        if name.startswith('_'):raise AttributeError(name)
        return nothing

class Stage:
    """A canvas that takes the app's own sizes and shows them smaller or larger."""

    def __init__(self,canvas,down=BAR,height=HEIGHT):
        self.canvas=canvas
        # Where this canvas starts in the window, and its size.
        self.down=down
        self.height=height
        # Whether something else clears the real canvas.
        self.shared=False
        self.tk=canvas.tk
        self.scale=1
        self.left=self.top=0
        self.faces={}
        # What each font was asked for with. Tk only tells its size in points, which depends on the screen.
        self.asked={}
        self.back='#000000'

    def at(self,values):
        """Canvas places for the app's, as a flat list."""
        flat=[v for value in values for v in (value if isinstance(value,(tuple,list)) else (value,))]
        return [v*self.scale+(self.top+self.down*self.scale if i%2 else self.left) for i,v in enumerate(flat)]

    def face(self,f):
        name=str(f)
        if name not in self.faces:
            face,size,bold,italic=self.asked[name]
            self.faces[name]=font.Font(root=self.canvas,family=face,size=-max(1,round(size*self.scale)),weight='bold' if bold else 'normal',slant='italic' if italic else 'roman')
        return self.faces[name]

    def create_rectangle(self,*xy,**more):return self.canvas.create_rectangle(self.at(xy),**self.thin(more))
    def create_line(self,*xy,**more):return self.canvas.create_line(self.at(xy),**self.thin(more))
    def create_polygon(self,*xy,**more):return self.canvas.create_polygon(self.at(xy),**self.thin(more))
    def create_image(self,*xy,**more):return self.canvas.create_image([round(v) for v in self.at(xy)],**more)
    def create_text(self,*xy,**more):return self.canvas.create_text(self.at(xy),**{**more,'font':self.face(more['font'])})

    def thin(self,more):
        if more.get('width',1)>1:more['width']=max(1,more['width']*self.scale)
        return more

    def configure(self,**more):
        if 'bg' in more:self.back=more['bg']

    def delete(self,what):
        if self.shared:return
        self.canvas.delete(what)
        if what=='all':self.canvas.create_rectangle(self.left,self.top,self.left+WIDTH*self.scale,self.top+(HEIGHT+BAR)*self.scale,fill=self.back,outline='')

    def coords(self,item,*xy):self.canvas.coords(item,*[round(v) for v in self.at(xy)])
    def itemconfigure(self,item,**more):self.canvas.itemconfigure(item,**more)
    def winfo_width(self):return WIDTH
    def winfo_height(self):return self.height
    def winfo_rootx(self):return 0
    def winfo_rooty(self):return self.down
    def bind(self,*args,**more):pass
    def after(self,*args):pass
    def after_cancel(self,*args):pass
    def focus_set(self):pass

class Still(Build):
    """A build that is only drawn, never opened."""
    def __init__(self,layout,name):
        self.gather(layout,name)
        self.c=Empty()
        self.scale=1.5
        self.record,self.notes,self.warn=self.records.cache['characters',name]
        self.can_update,self.can_review=True,False
        self.banner=portraits.mindscape(name)
        self.outfits_changed()
        if self.olive:
            self.prepare()
            self.renew()

    def picture(self):return self.window() if self.olive else self.paint()

    def open(self,page):
        """One of the things a build opens, and the Sections that drew it."""
        if self.olive:self.tab={'disc':'discs','picker':'art'}.get(page,page)
        elif page=='stats':return agent_sheet.card(self)
        elif page!='picker':
            picture,_,parts=equipment_view.render(equipment_view.Item(self,'engine' if page=='engine' else SLOTS[0]))
            return picture,parts
        self.picking=page=='picker'
        return self.picture(),self.opened

class Drawn:
    """Stands in for everything the app's own pages leave to widgets. Goes before a Painter, and draws on a Stage."""

    def widgets(self):
        self.search=Value('')

    def refresh(self,*args):pass

    def fit_to(self,left,top,width,height):
        """Fit the app into a space, in the middle of it."""
        stage=self.screen
        scale=max(.05,min(width/WIDTH,height/(HEIGHT+BAR)))
        if abs(scale-stage.scale)>1e-6:
            stage.scale=scale
            stage.faces={}
            self.images.clear()
            self.sticker=None
            self.player.photos.clear()
            self.player.frames.clear()
        stage.left=round(left+(width-WIDTH*scale)/2)
        stage.top=round(top+(height-(HEIGHT+BAR)*scale)/2)

    def forget(self):
        """Start again, as fonts were measured for the last style."""
        self.marks=[]
        self.written={}
        self.fonts={}
        self.screen.faces,self.screen.asked={},{}
        self.version=0

    def font_named(self,face,size,bold,italic):
        f=super().font_named(face,size,bold,italic)
        self.screen.asked[str(f)]=face,size,bold,italic
        return f

    def title_bar(self):
        art=windowbar.Art((WIDTH,HEIGHT+BAR))
        stage=self.screen
        self.mark('.titlebar',0,-BAR,WIDTH,BAR)
        stage.create_rectangle(0,-BAR,WIDTH,0,fill=art.bg,outline='')
        end=WIDTH-(10 if art.kind=='plain' else 0)
        pictures=[]
        for index in (0,1):
            im=art.icon(index,False)
            end-=im.width
            pictures.append((im,end))
        im=art.report_icon(False)
        end-=im.width
        pictures+=[(im,end),(art.strip(end),0)]
        self.bar_pictures=[]
        for im,x in pictures:
            self.bar_pictures.append(self.photo(im))
            stage.create_image(x,-BAR,image=self.bar_pictures[-1],anchor='nw')
        if art.words:stage.create_text(art.words[0],art.words[1]-BAR,text='Agent Scanner',anchor='w',fill=art.words[2],font=self.font_of(art.look,13))

    def photo(self,im):
        size=max(1,round(im.width*self.screen.scale)),max(1,round(im.height*self.screen.scale))
        return ImageTk.PhotoImage(im.resize(size,Image.Resampling.LANCZOS) if size!=im.size else im,master=self.screen.canvas)

    def sliced(self,im):
        # Strips would show seams at another size.
        return [(self.photo(im),0)]

    def mark(self,part,x,y,w,h):
        (left,top),scale=self.screen.at((x,y)),self.screen.scale
        self.marks.append((part,left,top,w*scale,h*scale))

    def found(self,x,y):
        """The parts at a place on the canvas. What was drawn last is in front."""
        return list(dict.fromkeys(p for p,a,b,w,h in reversed(self.marks) if a<=x<a+w and b<=y<b+h))

    # What the real dashboard leaves to widgets

    def place_button(self,key,x,y,w,h,options,skins):
        c=self.screen
        if skins:c.create_image(x,y,image=skins[0],anchor='nw')
        else:c.create_rectangle(x,y,x+w,y+h,fill=options['bg'],outline='')
        left=options['anchor']=='w'
        self.written[key]=c.create_text(x+options['padx']+1 if left else x+w/2,y+h/2,text=options['text'],font=options['font'],anchor='w' if left else 'center',
                                        fill=options['fg'] if options['state']=='normal' else options['disabledforeground'])

    def dim(self,key,color):self.screen.itemconfigure(self.written[key],fill=color)

    def open_tab(self,key,x,y,w):
        self.screen.create_rectangle(x+1,y+30,x+w-1,36,fill=theme.solid(theme.look('.nav a','on').fill or (0,0,0,0),self.bg),outline='')

    def check_button(self,key,x,y,w,text,on,fn):
        self.tick(x,y+7,on)
        self.text(x+24,y+14,text,13)

    def search_field(self,x,y,w,h,hint=True):
        if hint:self.text(x+6,y+h/2,'Find agent',14,self.muted)

    def hide_search(self):pass

    def scrollbar(self,x,y,w,h,first,last):
        back,line=getattr(self,'bar_colors',(self.bg,self.line))
        self.box(x,y,w,h,back)
        self.box(x+2,y+first*h,w-4,(last-first)*h,line)

    def place_limit(self,x,y,w,h,line,edge,back,ink,quiet,face,left=False):
        self.box(x,y,w-1,h-1,edge)
        self.box(x+line,y+line,w-1-2*line,h-1-2*line,back)
        self.text(x+line if left else x+w/2,y+h/2,'All',14,quiet,anchor='w' if left else 'center')

class Preview(Drawn,Layout):
    """The dashboard of a style that is being edited, on part of a canvas."""
    at_once=True

    def __init__(self,app,canvas,state='idle'):
        self.screen=Stage(canvas)
        # Where each part was drawn last, as (part, x, y, width, height) on the real canvas.
        self.marks=[]
        self.written={}
        super().__init__(Sample(app,state),self.screen)
        self.visible=True
        self.active=self.a.current if self.a.running else None

    def render(self,style,dark):
        """Draw a style. Must not be called from inside another drawing."""
        with theme.using(style,dark):
            self.a.dark.set(dark)
            self.a.design=style.design
            self.forget()
            self.draw()
            self.title_bar()

    # Other pages

    def build_picture(self,style,dark,page='build'):
        """A build, something it opens, or one of the pictures that Save image makes of it. Returns it with the Sections that drew it."""
        with theme.using(style,dark):
            self.a.dark.set(dark)
            self.a.design=style.design
            self.a.style_name=style.name
            still=Still(self,self.a.records.names[1])
            if page=='build':return still.picture(),still.parts
            if page in ('stats','engine','disc','picker'):return still.open(page)
            return card_export.picture(still,'portrait' if page=='phone' else 'landscape'),still.drawn
