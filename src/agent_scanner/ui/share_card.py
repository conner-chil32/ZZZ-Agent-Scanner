"""Draw a build as a picture to share, in two layouts that every style fills in its own way."""
from PIL import Image, ImageChops, ImageDraw, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import theme
from agent_scanner.ui.agent_sheet import attributes
from agent_scanner.ui.cassette_label import paste_label
from agent_scanner.ui.equipment_view import Item
from agent_scanner.ui.formatting import SLOTS, describe
from agent_scanner.ui.olive_build import Pen
from agent_scanner.ui.typography import font, B, M, F

SCALE=2
WHITE='#fffaf4'
BLACK='#101013'
# Where each disc sits beside the W-Engine, as (side, row).
PLACES=[(0,0),(0,1),(0,2),(1,2),(1,1),(1,0)]

def miyabi(build):
    """Her face sits lower in her Mindscape art than everyone else's."""
    return build.banner is not None and ck.key(build.name) in ('miyabi','hoshimi_miyabi')

class Gear:
    """What both kinds of picture read from the record."""

    def read(self,build):
        self.build=build
        self.rec=build.record
        self.gear=self.rec.get('equipment') or {}
        self.name=ck.display(build.name).upper()
        # The card writes its numbers without commas.
        self.stats=[(k,v.replace(',','')) for k,v in attributes(self.rec)]
        self.items=build.items if build.olive else {k:Item(build,k) for k in ('engine',)+SLOTS}
        counts={}
        for k in SLOTS:
            if (self.gear.get(k) or {}).get('name'):counts[self.items[k].name]=counts.get(self.items[k].name,0)+1
        self.sets='   '.join(f'{n}× {k}' for k,n in counts.items())

    def pairs(self,key,field):
        return [(s.get('name') or 'Stat',describe('',s)) for s in (self.gear.get(key) or {}).get(field) or [] if isinstance(s,dict)]

    def main(self,key):return '   '.join(' '.join(p) for p in self.pairs(key,'base_stats'))

    def engine_stats(self):
        """Stats from the catalog are left out, as they are not from this build."""
        item=self.items['engine']
        return [] if item.reference else [' '.join(p) for p in item.metrics[:2]]

class Card(Gear):
    """Cover Story, Random Play and Night Signal. Drawn larger, then reduced for smooth edges."""
    z=3

    def __init__(self,build,w,h):
        self.read(build)
        self.w,self.h=w,h
        self.pop,self.night,self.ac=build.pop,build.night,build.ac
        self.muted='#d5c5bd' if self.pop else '#a0c5dc' if self.night else '#cac6c3'
        self.im=Image.new('RGB',self.at(w,h),build.bg)
        wall=theme.wall(self.im.size,build.bg)
        if wall:self.im.paste(wall)
        self.d=theme.Ink(self.im)

    def at(self,*values):return tuple(round(v*self.z) for v in values)

    def box(self,x,y,w,h,color,r=0,edge=None):
        self.d.rounded_rectangle(self.at(x,y,x+w)[:2]+(round((x+w)*self.z)-1,round((y+h)*self.z)-1),r*self.z,color,edge,2*self.z)

    def circle(self,x,y,r,color,edge=None):self.d.ellipse(self.at(x-r,y-r,x+r,y+r),color,edge,2*self.z)

    def measure(self,value,size,face):return font(face,size*self.z).getlength(str(value))/self.z

    def text(self,x,y,value,size=14,color=WHITE,face=F,width=880,anchor='lm',stroke=0):
        value=str(value)
        while size>9 and self.measure(value,size,face)>width:size-=1
        if self.measure(value,size,face)>width:
            while value and self.measure(value+'…',size,face)>width:value=value[:-1]
            value+='…'
        self.d.text(self.at(x,y),value,color,font(face,size*self.z),anchor=anchor,stroke_width=stroke*self.z,stroke_fill=BLACK)

    def art(self,image,x,y,w,h,center,fade=0):
        tile=ImageOps.fit(image.convert('RGBA'),self.at(w,h),Image.Resampling.LANCZOS,centering=center)
        if fade:
            # Full-color art has a flat left side, so soften it.
            mask=Image.new('L',tile.size,255)
            mask.paste(Image.linear_gradient('L').rotate(90).resize((fade*self.z,tile.height)),(0,0))
            tile.putalpha(ImageChops.multiply(tile.getchannel('A'),mask))
        self.im.paste(tile,self.at(x,y),tile)

    def icon(self,image,x,y,r,note):
        self.circle(x,y,r+3,BLACK,self.ac)
        if image is None:
            self.text(x,y,note,18,self.ac,F,2*r,'mm')
            return
        tile=ImageOps.contain(image.convert('RGBA'),self.at(2*r,2*r),Image.Resampling.LANCZOS)
        mask=Image.new('L',tile.size)
        ImageDraw.Draw(mask).ellipse((0,0,tile.width-1,tile.height-1),255)
        self.im.paste(tile,(round(x*self.z-tile.width/2),round(y*self.z-tile.height/2)),ImageChops.multiply(tile.getchannel('A'),mask))

    def banner(self):
        w,ac=self.w,self.ac
        art=self.build.banner or self.build.figure
        low=miyabi(self.build)
        self.box(0,0,w,164,ac if self.pop else '#12365c' if self.night else BLACK)
        wide=w>1000
        if self.pop:
            reels=(450,1230) if wide else (802,)
            for x in reels:
                for r,color in ((54,BLACK),(47,'#fff1cf'),(34,BLACK),(21,'#fff1cf')):self.circle(x,82,r,color)
                for dx,dy in ((0,17),(0,-17),(17,0),(-17,0)):self.circle(x+dx,82+dy,6,BLACK)
            if art:
                rect=(562,0,556,164) if wide else (316,0,418,164)
                if low:rect=(rect[0],7,rect[2],150)
                paste_label(self.im,art,rect,self.z,compact=low)
            self.box(16,20,300,124,'#fff1ce',18)
            self.text(34,50,'STEREO • A',14,BLACK,M)
            self.text(34,99,self.name,70,BLACK,B+'_Italic',262)
            return
        # Any wider and the strip is too thin to hold a face.
        left=w-(820 if wide else 700)
        if self.night:
            for x in range(0,w,32):self.d.line(self.at(x,0,x,164),'#245477',self.z)
            for y in range(0,164,32):self.d.line(self.at(0,y,w,y),'#245477',self.z)
            keep=self.im.crop(self.at(0,164,w,self.h))
            for r in (74,95,118):self.circle((left+w)/2,82,r,None,ac)
            self.im.paste(keep,self.at(0,164))
        else:self.d.polygon(self.at(0,0,339,0,210,164,0,164),ac)
        if art:self.art(art,left,0,w-left,164,(.5,.48 if low else .23),90)
        style=self.build.layout.a.style_name.upper()
        if self.night:
            self.box(14,12,180,36,'#061624',4,ac)
            self.text(104,30,'// '+style,16,WHITE,M,164,'mm')
        else:self.text(19,26,style,24,WHITE,B+'_Italic',250,stroke=2)
        self.text(19,112,self.name,84,WHITE,B+'_Italic',240,stroke=3)

    def portrait(self,y,w,h):
        self.box(0,y,w,h,BLACK if self.pop else '#0b243c' if self.night else '#da1b36')
        if self.pop or self.night:
            for r in range(106,160,9) if self.pop else (109,128,141):self.circle(w/2,y+h*.42,r,None,self.ac)
        if self.build.figure:self.art(self.build.figure,0,y,w,h,self.build.pick_center((.62,.22)))
        level,mind=(describe(k,self.rec.get(k)) for k in ('level','mindscapes'))
        strength=describe('potential_vision',self.rec['potential_vision']) if 'potential_vision' in self.rec else None
        if self.pop:
            facts=['LV '+level,'MIND '+mind]+(['STR '+strength] if strength else [])
            self.box(0,y+h-46,w,46,BLACK)
            self.box(0,y+h-46,w,3,self.ac)
            step=(w-12)/len(facts)
            for i,fact in enumerate(facts):
                if i:self.box(6+i*step,y+h-33,2,23,self.build.panel)
                self.text(14+i*step,y+h-21,fact,14,WHITE,M,step-14)
            return
        self.box(12,y+h-72,w-24,60,BLACK,10)
        self.text(24,y+h-54,'Lv. '+level,17,WHITE,F,150)
        self.text(24,y+h-29,'MINDSCAPE  '+mind,13,WHITE,M,w-146)
        if strength:self.text(w-22,y+h-29,'STR '+strength,13,WHITE,M,90,'rm')

    def heading(self,x,y,w,number,title,info=''):
        lined=self.pop or self.night
        if lined:self.box(x,y,w,1,self.ac)
        else:self.box(x,y,w,29,WHITE)
        title=('TRACK ' if self.pop else '')+f'{number:02} / '+title
        self.text(x+7,y+15,title,16,self.ac if lined else BLACK,B)
        if info:self.text(x+w-9,y+15,info,13,WHITE if lined else BLACK,M,w-40-self.measure(title,16,B),'rm')

    def panel(self,x,y,w,h):
        if self.pop:self.box(x,y,w,h,self.build.panel,14,self.ac)
        else:
            self.box(x,y,w,h,self.build.panel)
            self.box(x,y,4,h,self.ac)

    def stat(self,x,y,w,h,name,value,stacked):
        self.box(x,y,w,h,self.build.panel,10 if self.pop else 0)
        face=M if self.night else F
        if stacked:
            self.text(x+10,y+15,name,13,self.muted,F,w-20)
            self.text(x+10,y+35,value,19,WHITE,face,w-20)
        else:
            self.text(x+10,y+h/2,name,14,self.muted,F,w-105)
            self.text(x+w-10,y+h/2,value,18,WHITE,face,85,'rm')

    def disc(self,i,x,y,w,h):
        key=SLOTS[i]
        item=self.items[key]
        self.panel(x,y,w,h)
        # Icon and names on top, then two rows of substats.
        top=64
        mid=y+34
        self.icon(item.icon,x+38,mid,21,i+1)
        level=f'LV {item.lv}' if item.lv is not None else ''
        self.text(x+70,mid-10,f'{i+1:02}  {item.name}',14,WHITE,F,w-(140 if level else 84))
        if level:self.text(x+w-14,mid-10,level,12,self.muted,M,50,'rm')
        main=self.main(key)
        self.text(x+70,mid+12,main,18,self.ac,B,w-85)
        subs=self.pairs(key,'random_stats')[:4]
        if not subs:self.text(x+14,y+top+20,'No saved substats' if main else 'No saved stats',13,self.muted,M,w-28)
        wide=(w-28)/2
        row=(h-top-8)/2
        for j,(name,value) in enumerate(subs):
            a,b=x+12+j%2*(wide+4),y+top+j//2*row
            self.box(a,b,wide,row-4,self.build.bg,6 if self.pop else 0)
            # A long name can use the space a short value leaves.
            self.text(a+7,b+row/2-2,name,13,self.muted,F,wide-22-self.measure(value,14,M))
            self.text(a+wide-7,b+row/2-2,value,14,WHITE,M,60,'rm')

    def engine(self,x,y,w,h):
        item=self.items['engine']
        self.panel(x,y,w,h)
        self.icon(item.icon,x+h/2+6,y+h/2,h/2-12,'W')
        left=x+h+16
        self.text(left,y+h/2-16,item.name,18,WHITE,F,w-h-100)
        if item.lv is not None:self.text(x+w-14,y+h/2-16,f'LV {item.lv}',13,self.muted,M,60,'rm')
        self.text(left,y+h/2+16,'    '.join(self.engine_stats()),18,self.ac,B,w-h-30)

    def hub(self,x,y,r,ends):
        for a,b in ends:self.d.line(self.at(a,b,x,y),self.ac,2*self.z)
        item=self.items['engine']
        self.icon(item.icon,x,y,r,'W')
        lines=[(item.name,17,WHITE,F,200),('W-ENGINE'+(f'  LV {item.lv}' if item.lv is not None else ''),13,self.muted,M,230)]
        lines+=[(s,18,self.ac,B,260) for s in self.engine_stats()]
        for i,(value,size,color,face,width) in enumerate(lines):self.text(x,y+r+30+i*24,value,size,color,face,width,'mm')

    def finish(self):
        self.d.rectangle((0,0,self.im.width-1,self.im.height-1),outline=self.ac,width=2*self.z)
        return self.im.resize((self.w*SCALE,self.h*SCALE),Image.Resampling.LANCZOS)

class Window(Gear):
    """Olive Drab, drawn with the pen of its build window. Always in dark mode."""

    def __init__(self,build,w,h):
        self.read(build)
        self.w=w
        self.pen=Pen((w,h),SCALE,True)

    def banner(self):self.build.banner_strip(self.pen,14,self.w-28)

    def portrait(self,y,w,h):
        pen=self.pen
        pen.stage(14,y+4,w-14,h-4)
        if self.build.figure:pen.paste(self.build.figure,15,y+5,w-16,h-6,self.build.pick_center((.6,.2)))

    def heading(self,x,y,w,number,title,info=''):self.pen.heading(x,y,w,title,info)

    def stat(self,x,y,w,h,name,value,stacked):
        pen=self.pen
        pen.bevel(x,y,w,h,False)
        if stacked:
            pen.text(x+10,y+15,name,13,pen.muted,width=w-20)
            pen.text(x+10,y+34,value,18,face=M,width=w-20)
        else:
            pen.text(x+10,y+h/2,name,14,pen.muted,width=w-95)
            pen.text(x+w-10,y+h/2,value,16,face=M,width=75,anchor='rm')

    def disc(self,i,x,y,w,h):
        pen=self.pen
        key=SLOTS[i]
        item=self.items[key]
        pen.bevel(x,y,w,h)
        pen.icon(item.icon,x+12,y+10,48,'-')
        pen.text(x+70,y+23,i+1,14,face=M)
        right=x+w-12
        if item.lv is not None:right-=pen.text(right,y+23,f'Level {item.lv}',13,pen.muted,anchor='rm')+8
        pen.text(x+89,y+23,item.name,14,width=right-x-89)
        main=self.main(key)
        pen.text(x+70,y+46,main,16,pen.accent,width=w-82)
        subs=self.pairs(key,'random_stats')[:4]
        if not subs:pen.text(x+12,y+84,'No saved substats' if main else 'No saved stats',13,pen.muted)
        wide=(w-28)/2
        row=(h-72)/2
        for j,(name,value) in enumerate(subs):
            a,b=x+12+j%2*(wide+4),y+64+j//2*row
            pen.bevel(a,b,wide,row-4,False)
            used=pen.text(a+wide-8,b+row/2-2,value,14,face=M,anchor='rm')
            pen.text(a+8,b+row/2-2,name,13,pen.muted,width=wide-used-24)

    def engine(self,x,y,w,h):
        pen=self.pen
        item=self.items['engine']
        pen.bevel(x,y,w,h)
        pen.icon(item.icon,x+10,y+8,h-16,'-')
        left=x+h+8
        right=x+w-12
        if item.lv is not None:right-=pen.text(right,y+h/2-14,f'Level {item.lv}',13,pen.muted,anchor='rm')+8
        pen.text(left,y+h/2-14,item.name,17,width=right-left)
        pen.text(left,y+h/2+14,'    '.join(self.engine_stats()),16,pen.accent,width=x+w-12-left)

    def hub(self,x,y,r,ends):
        pen=self.pen
        for end in ends:pen.stroke([end,(x,y)],pen.mark)
        pen.ring(x,y,r+10,pen.bg)
        pen.ring(x,y,r+6,pen.mark,1)
        pen.ring(x,y,r,pen.card)
        pen.ring(x,y,r,pen.accent,1.3)
        item=self.items['engine']
        pen.icon(item.icon,x-r*.74,y-r*.74,r*1.48,'-')
        lines=[(item.name,16,None,200),('W-Engine'+(f', level {item.lv}' if item.lv is not None else ''),13,pen.muted,230)]
        lines+=[(s,16,pen.accent,260) for s in self.engine_stats()]
        for i,(value,size,color,width) in enumerate(lines):pen.text(x,y+r+30+i*24,value,size,color,width=width,anchor='mm')

    def finish(self):return self.pen.im

def landscape(build):
    """The W-Engine with the discs around it, and the stats above them."""
    count=len(attributes(build.record))
    columns=6 if count<=12 else 7
    rows=max(2,-(-count//columns))
    down=(rows-2)*56
    page=(Window if build.olive else Card)(build,1320,840+down)
    page.banner()
    page.portrait(164,320,662+down if build.olive else 676+down)
    x,w=336,970
    page.heading(x,178,w,1,'STATS')
    step=(w+6)/columns
    for i,(name,value) in enumerate(page.stats):page.stat(x+i%columns*step,215+i//columns*56,step-6,50,name,value,True)
    page.heading(x,337+down,w,2,'W-ENGINE AND DRIVE DISCS' if build.olive else 'W-ENGINE + DRIVE DISCS',page.sets)
    wide,tall,top=345,146,374+down
    spots=[(x+side*(w-wide),top+row*152) for side,row in PLACES]
    page.hub(x+w/2,top+225,88,[(a+(0 if side else wide),b+tall/2) for (a,b),(side,_) in zip(spots,PLACES)])
    for i,(a,b) in enumerate(spots):page.disc(i,a,b,wide,tall)
    return page.finish()

def portrait(build):
    """A tall picture that fills a phone's screen, with the discs in a grid."""
    count=len(attributes(build.record))
    rows=max(6,-(-count//2))
    down=(rows-6)*45
    page=(Window if build.olive else Card)(build,880,1092+down)
    page.banner()
    page.portrait(164,352,474+down)
    x,w=366,500
    page.heading(x,178,w,1,'STATS')
    for i,(name,value) in enumerate(page.stats):page.stat(x+i%2*253,215+i//2*45,247,39,name,value,False)
    page.heading(x,493+down,w,2,'W-ENGINE')
    page.engine(x,530+down,w,108)
    page.heading(14,652+down,852,3,'DRIVE DISCS',page.sets)
    for i in range(6):page.disc(i,14+i%2*429,689+down+i//2*131,423,125)
    return page.finish()

LAYOUTS={'landscape':landscape,'portrait':portrait}
