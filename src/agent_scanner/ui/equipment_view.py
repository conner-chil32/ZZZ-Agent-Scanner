"""Equipment sheets share a read-only model and use the dashboard's bundled type."""
import re
import tkinter as tk
from functools import lru_cache

from PIL import Image, ImageDraw, ImageTk, ImageOps

from agent_scanner.gamedata import disc_catalog, engine_catalog
from agent_scanner.paths import ROOT
from agent_scanner.ui import css, portraits, theme
from agent_scanner.ui.formatting import SLOTS, describe
from agent_scanner.ui.sections import BOX, Sections, rgba
from agent_scanner.ui.typography import font, B, M, F

W=580
S=2

def normalized(text):
    return re.sub(r'[^a-z0-9.%?]+','',str(text).casefold())

@lru_cache(24)
def picture(path):
    """The picture of an item. The same few are on many builds, so they are kept."""
    return portraits.load(path)

class Item:
    def __init__(self,build,key):
        gear=build.record.get('equipment') or {}
        item=gear.get(key) or {}
        self.disc=key in SLOTS
        self.slot=SLOTS.index(key)+1 if self.disc else 0
        self.pop,self.night,self.wanted,self.starry,self.pegged=build.pop,build.night,build.wanted,build.starry,build.pegged
        self.ac=build.ac if self.pop or self.wanted or self.starry or self.pegged else theme.tint('#68eeff' if self.night else '#ff5263')
        name=item.get('name') or ''
        self.name,ref=(disc_catalog if self.disc else engine_catalog).find(name)
        ref=ref or {}
        self.name=self.name or ('Empty slot' if item.get('status')=='missing' else 'No saved item')
        self.rank=item.get('rank') or ref.get('rank')
        self.spec=ref.get('specialty') or item.get('specialty')
        self.lv=item.get('level')
        self.icon=None
        path=disc_catalog.icon(name) if self.disc else ROOT/ref['icon'] if ref.get('icon') else None
        if path:self.icon=picture(path)
        if self.icon is None:
            fallback=build.icons.get(portraits.slug(name))
            if fallback:self.icon=picture(fallback)
        self.metrics=[]
        for field in ('base_stats','random_stats' if self.disc else 'advanced_stats'):
            for stat in item.get(field) or []:
                if isinstance(stat,dict):
                    title=stat.get('name') or 'Stat'
                    if self.disc and field=='base_stats':title='Main • '+title
                    self.metrics.append((title,describe('',stat)))
        self.reference=False
        if not self.metrics and not self.disc and ref.get('stats_lv60'):
            self.reference=True
            for val in ref['stats_lv60'].values():
                title,_,num=str(val).rpartition(' ')
                self.metrics.append((title or 'Stat',num))
        self.saved=item.get('effect') or ''
        self.levels={str(i):v['effect'] for i,v in (ref.get('overclock') or {}).items()
                     if str(i) in '12345' and isinstance(v,dict) and v.get('effect')}
        self.equipped=None
        for field in ('stars','overclock_level','refinement','overclock'):
            star=str(item.get(field))
            if star in self.levels:self.equipped=star;break
        matches=[i for i,t in self.levels.items() if normalized(t)==normalized(self.saved) and '?' not in t]
        if not self.equipped and not self.disc:
            level=engine_catalog.overclock(item)
            if level:self.equipped=str(level)
        self.options=list(sorted(self.levels))
        if self.saved and not matches:self.options.insert(0,'Saved')
        self.selected='Saved' if 'Saved' in self.options else self.equipped or next(iter(self.options),None)
        if self.disc:
            self.count=sum(bool(name) and disc_catalog.normalize((gear.get(k) or {}).get('name'))==disc_catalog.normalize(name) for k in SLOTS)
            saved=build.records.cache.get(('disc_sets',name),({},(),False))[0] or {}
            self.bonuses=[(i,saved.get(f'{i}_piece') or ref.get(f'{i}_piece')) for i in (2,4)]

def render(m,tall=0):
    """Draw a sheet. Returns the picture, what can be clicked, and the Sections that drew it."""
    if m.wanted:
        from agent_scanner.ui import wanted_build
        return wanted_build.item(m,tall)
    if m.starry:
        from agent_scanner.ui import planet_build
        return planet_build.item(m,tall)
    if m.pegged:
        from agent_scanner.ui import lineup_build
        return lineup_build.item(m,tall)
    # Render at twice logical size, then downsample once at the window scale.
    pop,night,ac=m.pop,m.night,m.ac
    cover=not (pop or night)
    bg,fg,muted,rule=map(theme.tint,('#211e25','#fff3d8','#d5c5bd','#625660') if pop else ('#071a2b','#e0f5ff','#a0c5dc','#295174') if night else ('#19191d','#fffaf4','#cac6c3','#48484b'))
    left=38 if cover else 0
    x=left+22;right=W-22
    im=Image.new('RGB',(W*S,(tall or 1200)*S),bg)
    d=theme.Ink(im)
    parts=Sections('.detail',im,S,theme.edges(True))
    parts.back('',0,0,W,tall or 1200,fill=bg)
    def rect(x,y,w,h,c,r=0,edge=None):
        d.rounded_rectangle((x*S,y*S,(x+w)*S-1,(y+h)*S-1),r*S,c,edge,S)
    def text(x,y,t,size=14,c=fg,face=M,anchor='lm',limit=550,part=None,case='none',states=(),mark=None):
        if part:
            found=parts.words(part,t,size,c,face,case,states)
            if not found:return
            t,size,c,face=found
        while size>9 and font(face,size*S).getlength(str(t))>limit*S:size-=1
        d.text((x*S,y*S),str(t),fill=c,font=font(face,size*S),anchor=anchor)
        if part or mark:parts.wrote(part or mark,x,y,str(t),font(face,size*S),anchor)
    def inset(name):return 9*parts.own(name,BOX)
    def wrap(t,face,size,width):
        lines=[];line=''
        f=font(face,size*S)
        for word in str(t).split():
            if line and f.getlength(line+' '+word)>width*S:lines.append(line);line=''
            while f.getlength(word)>width*S:
                cut=max(1,int(len(word)*width*S/f.getlength(word))-1)
                lines.append(word[:cut]);word=word[cut:]
            line=(line+' '+word).strip()
        if line:lines.append(line)
        return lines or ['—']
    shade='#061423' if night else '#0e0e11'
    parts.box('.bar',left,0,W-left,43,lambda:rect(left,0,W-left,43,shade),shade)
    tag=('SIDE' if pop else 'CH.' if night else 'ISSUE')+' '+(('B' if m.disc else 'A') if pop else ('02' if m.disc else '01'))
    text(x,22,tag,14,ac,part='.bar')
    text((left+W)//2,22,f'DRIVE DISC   /   {m.slot:02}' if m.disc else 'W-ENGINE',15,fg,M,'mm',part='.bar')
    cross=parts.look('.bar').color
    for dy in (-6,6):d.line(((W-31)*S,(22-dy)*S,(W-19)*S,(22+dy)*S),theme.solid(cross) if cross else fg,2*S)
    ink='#19171b' if not night else fg
    if pop:
        def tape():
            rect(12,44,W-24,180,ac,15)
            for i in range(3):rect(15,205+i*6,W-30,3,'#241d23',2)
        parts.box('.banner',12,44,W-24,180,tape,ac,15)
        cx=W-109
        shown=parts.box('.icon',cx-84,50,168,168,lambda:d.ellipse(((cx-84)*S,50*S,(cx+84)*S,218*S),'#fff0cd',ink,6*S),'#fff0cd',84,css.Edge(3,'solid',rgba(ink)))
        tx=30;tw=333
    else:
        cx=left+98;tx=left+194;tw=right-tx
        def strip():
            rect(left,43,W-left,182,plain)
            if night:
                for y in range(45,225,5):rect(0,y,W,1,'#16364b')
            else:d.polygon([(left*S,43*S),(146*S,43*S),(236*S,225*S),(left*S,225*S)],'#ed2242')
        def corners():
            for u in (-1,1):
                for v in (-1,1):
                    a=cx+u*79;b=134+v*78
                    d.line(((a-18*u)*S,b*S,a*S,b*S,a*S,(b-18*v)*S),ac,2*S)
        plain='#102e44' if night else '#eee8dc'
        parts.box('.banner',left,43,W-left,182,strip,plain)
        shown=parts.box('.icon',cx-79,56,158,156,corners if night else None)
    if m.icon and shown:
        tile=ImageOps.contain(m.icon,(144*S,144*S),Image.Resampling.LANCZOS)
        im.paste(tile,(cx*S-tile.width//2,134*S-tile.height//2),tile)
    elif shown:text(cx,134,'—',38,ink,F,'mm')
    meta='  /  '.join(t for t in (str(m.rank)+' RANK' if m.rank else '',str(m.spec or '').upper()) if t)
    if not meta:meta='SET' if m.disc else 'EQUIPMENT'
    parts.box('.facts',tx-8,58,tw+8,24)
    text(tx,70,meta,14,ac if night else ink,M,limit=tw,part='.facts')
    face=M if night else F+'_Italic' if pop else B+'_Italic'
    found=parts.words('h2',m.name,29 if night else 35 if pop else 48,ink,face,'uppercase')
    if found:
        name,size,color,face=found
        while True:
            lines=wrap(name,face,size,tw)
            # Only as much as fits between the facts and the level.
            if size<=13 or len(lines)<=2 and len(lines)*size<=96 and max(font(face,size*S).getlength(w) for w in name.split())<=tw*S:break
            size-=1
        for i,line in enumerate(lines):text(tx,125+(i-(len(lines)-1)/2)*size,line,size,color,face,limit=tw,mark='h2')
    lv='LV '+str(m.lv) if m.lv is not None else 'LV —'
    parts.box('.level',tx,176,88,26,lambda:rect(tx,176,88,26,None,2,ink),None,2,css.Edge(1,'solid',rgba(ink)))
    text(tx+44,189,lv,14,ink,M,'mm',limit=80,part='.level')
    y=241
    if m.reference:text(x,y+6,'REFERENCE  /  LEVEL 60',13,muted,part='.note');y+=25
    metrics=m.metrics
    if not metrics:text(x,y+13,'No saved stats',14,muted,part='.note');y+=39
    while metrics:
        count=min(len(metrics),3 if len(metrics)!=4 else 2)
        width=(right-x+10)//count
        for j,(title,val) in enumerate(metrics[:count]):
            xx=x+j*width
            def plate():
                if pop:rect(xx,y,width-9,66,'#39333c',10)
                if night:rect(xx,y+4,2,54,ac)
            parts.box('.stat',xx,y,width-9,66,plate,'#39333c' if pop else None,10 if pop else 0,left=(2,ac) if night else None)
            pad=12 if night or pop or parts.own('.stat',BOX) else 0
            text(xx+pad,y+16,title,13,muted,M,limit=width-pad-14,part='.stat .name',case='uppercase')
            text(xx+pad,y+44,val,24 if night else 29,fg,M if night else B,limit=width-pad-14,part='.stat .value')
        metrics=metrics[count:];y+=74
    parts.rule(x,y,right-x,1,rule)
    targets=[]
    def paragraph(value,y):
        found=parts.words('.text',value,15,fg,F)
        if not found:return y
        value,size,color,face=found
        size=min(size,40)
        lit=parts.tone('.mark',ac) or color
        lines=wrap(value,face,size,right-x)
        step=23*size/15
        # A larger size needs more room above the first line.
        y+=round((step-23)/2)
        parts.box('.text',x-9,y-step/2-5,right-x+18,len(lines)*step+10)
        f=font(face,size*S)
        for line in lines:
            px=x*S
            for part in re.split(r'(\d+(?:\.\d+)?%|\?%?)',line):
                marked=part.endswith('%') or '?' in part
                d.text((px,y*S),part,lit if marked else color,font=f,anchor='lm')
                if marked and part:parts.mark('.mark',px/S,y-step/2,f.getlength(part)/S,step)
                px+=f.getlength(part)
            y+=step
        return round(y)
    def heading(y,title,size,width,h=26):
        parts.box('h3',x,y-h/2,width,h)
        text(x+inset('h3'),y,title,size,ac,limit=width-12,part='h3')
    if m.disc:
        for i,value in m.bonuses:
            if not value:continue
            heading(y+24,f'{i} PIECES',15,right-x)
            text(right-inset('h3'),y+24,'ACTIVE' if m.count>=i else f'{i-m.count} MORE NEEDED',14,ac if m.count>=i else muted,M,'rm',part='.note')
            y=paragraph(value,y+53)
        if not any(v for _,v in m.bonuses):y=paragraph(m.saved or 'No set information available.',y+32)
        footer=f'SET   /   {m.count} EQUIPPED'
    else:
        xx=right
        wide={'Saved':72}
        heading(y+29,'OVERCLOCK' if m.levels else 'EFFECT',16,right-x-sum(wide.get(o,40)+6 for o in m.options),34)
        for option in reversed(m.options):
            width=wide.get(option,40)
            xx-=width
            chosen=option==m.selected
            states=('on',) if chosen else ()
            r=17 if pop else 4
            parts.box('.choice',xx,y+12,width,34,lambda:rect(xx,y+12,width,34,ac if chosen else bg,r,None if chosen else rule),ac if chosen else bg,r,
                      None if chosen else css.Edge(1,'solid',rgba(rule)),states=states)
            text(xx+width/2,y+29,option,15,bg if chosen else fg,M,'mm',limit=width-6,part='.choice',states=states)
            targets.append((xx,y+12,width,34,option));xx-=6
        value=m.levels.get(m.selected) or m.saved or 'No effect available.'
        y=paragraph(value,y+71)
        if '?' in value:text(x,y+11,'?  /  UNKNOWN SCALING VALUE',13,muted,part='.note');y+=28
        footer='EQUIPPED   /   '+('STAR '+m.equipped if m.equipped else 'OVERCLOCK UNKNOWN')
    y+=10
    h=y+46
    # What is behind everything has to end where the sheet does.
    if h!=tall and parts.own('',BOX):return render(m,h)
    parts.rule(x,y,right-x,1,rule)
    text(x,y+23,footer,13,muted,part='.note')
    parts.box('.button',right-146,y+9,146,28)
    text(right-inset('.button'),y+23,'‹ BACK TO BUILD',14,ac,M,'rm',limit=150,part='.button')
    if cover:
        parts.spine(left,h,'NEW ERIDU    /    EQUIPMENT    •    VOL. 04',14)
    parts.front('',0,0,W,h)
    parts.size=W,h
    if pop:
        mask=Image.new('L',(W*S,h*S))
        ImageDraw.Draw(mask).rounded_rectangle((0,0,W*S-1,h*S-1),22*S,255)
        im=im.crop((0,0,W*S,h*S));im.putalpha(mask)
    return im.crop((0,0,W*S,h*S)),targets,parts

class ScrollSheet(tk.Canvas):
    def __init__(self,build,width,accent):
        super().__init__(build.c,highlightthickness=0,bg='#101013')
        self.owner=build
        self.logical_width=width
        self.accent=accent
        self.offset=0
        self.bind('<Button-1>',self.click)
        self.bind('<Escape>',lambda e:build.dismiss())
        self.bind('<Motion>',lambda e:self.configure(cursor='hand2' if self.hit(e) else ''))
        self.bind('<MouseWheel>',lambda e:self.scroll(-48 if e.delta>0 else 48))
        for keyname,delta in [('Up',-48),('Down',48),('Prior',-250),('Next',250)]:
            self.bind('<'+keyname+'>',lambda e,v=delta:self.scroll(v))
    def fit(self):
        W=self.logical_width
        w,h=self.owner.c.winfo_width(),self.owner.c.winfo_height()
        height=self.art.height/S
        self.scale=min(1.25,(w-30)/W,max(.88,min(1.12,(h-32)/height)))
        self.height=min(height,(h-30)/self.scale)
        self.place(relx=.5,rely=.5,anchor='center',width=round(W*self.scale),height=round(self.height*self.scale))
        self.photo=ImageTk.PhotoImage(self.art.resize((round(W*self.scale),round(height*self.scale)),Image.Resampling.LANCZOS),master=self)
        self.scroll(0)
    def scroll(self,delta):
        W=self.logical_width
        total=self.art.height/S
        self.offset=max(0,min(total-self.height,self.offset+delta))
        self.delete('all')
        self.create_image(0,-round(self.offset*self.scale),image=self.photo,anchor='nw')
        if total>self.height:
            y=self.offset*self.height/total
            self.create_rectangle((W-5)*self.scale,y*self.scale,(W-1)*self.scale,(y+self.height**2/total)*self.scale,fill=self.accent,outline='')

class Sheet(ScrollSheet):
    def __init__(self,build,key):
        self.item=Item(build,key)
        super().__init__(build,W,self.item.ac)
        for k in '12345':self.bind(k,lambda e,v=k:self.select(v))
        self.bind('<Left>',lambda e:self.step(-1))
        self.bind('<Right>',lambda e:self.step(1))
        self.paint()
        self.focus_set()
    def paint(self):
        self.art,self.targets,_=render(self.item)
        self.fit()
    def hit(self,e):
        x=e.x/self.scale;y=e.y/self.scale+self.offset
        if (x>W-52 and y<43) or y>self.art.height/S-46:return 'close'
        for a,b,w,h,key in self.targets:
            if a<=x<a+w and b<=y<b+h:return key
    def click(self,e):
        key=self.hit(e)
        if key=='close':self.owner.dismiss()
        elif key:self.select(key)
    def step(self,direction):
        options=self.item.options
        if options and not self.item.disc:self.select(options[(options.index(self.item.selected)+direction)%len(options)])
    def select(self,key):
        if not self.item.disc and key in self.item.options and key!=self.item.selected:
            self.item.selected=key
            self.paint()
