"""The Lineup's builds, what they open, and their saved pictures: stats, gear and photos pegged to threads, beside the agent."""
import re
from functools import lru_cache

from PIL import Image, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import css, pegs, portraits, scenery, theme
from agent_scanner.ui.agent_sheet import SKILLS, attributes
from agent_scanner.ui.formatting import SLOTS, describe, display, label
from agent_scanner.ui.olive_build import headline
from agent_scanner.ui.pegs import Thread, tilt
from agent_scanner.ui.sections import BOX, Sections, rgba
from agent_scanner.ui.typography import F, Z, font
from agent_scanner.ui.wanted_build import Press, maker, sets_of, wrapped

LANCZOS=Image.Resampling.LANCZOS
# Behind a picture on a photo.
DARK='#171017'

def facts(rec):
    """Level, Mindscape and strength, as (title, value)."""
    pairs=[('Level',describe('level',rec.get('level'))),('Mindscape',describe('mindscapes',rec.get('mindscapes')).replace(' ',''))]
    return pairs+([('Strength',describe('potential_vision',rec['potential_vision']).replace(' ',''))] if 'potential_vision' in rec else [])

@lru_cache(4)
def backdrop(version,size,bg,wash):
    """The place behind a card. wash is how much of it is covered at the top and at the bottom, so that words can be read."""
    im=theme.wall(size,bg) or Image.new('RGB',size,str(bg))
    if wash:
        over=Image.linear_gradient('L').resize(size).point(lambda v:round(255*(wash[0]+(wash[1]-wash[0])*min(1,v/80))))
        im=Image.composite(Image.new('RGB',size,str(bg)),im,over)
    return im

class Rack(Press):
    """Draws the cards, in their own units."""

    def __init__(self,root,w,h,z,wash=None):
        self.root,self.w,self.h,self.z=root,w,h,z
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=theme.palette('The Lineup',theme.mode)
        self.paper,self.lit,self.deep=(theme.Fixed(theme.token(n)) for n in ('--photo','--lit','--depth'))
        self.ink,self.quiet=theme.Fixed(pegs.INK if scenery.light(self.paper) else '#ffffff'),theme.Fixed(pegs.quiet(self.paper))
        self.rules=theme.Fixed(scenery.mix(self.ink,self.paper,.14))
        self.thread=theme.Fixed(self.lit if theme.mode else scenery.mix(self.lit,self.deep,.7))
        self.im=backdrop(theme.version,self.at(w,h),self.bg,wash if theme.mode else None).copy()
        self.d=theme.Ink(self.im)
        self.parts=Sections(root,self.im,z,theme.edges(True))
        self.parts.back('',0,0,w,h,fill=self.bg,edge=self.accent)

    def outline(self):
        self.parts.front('',0,0,self.w,self.h,lambda:self.d.rectangle((0,0,self.im.width-1,self.im.height-1),outline=self.accent,width=self.z))

    def threads(self,*lines,part='.lines'):
        """Draw some threads. Loose ends are given as (points, width, strength)."""
        color=self.tone(part,self.thread)
        if not color:return
        found=[l for line in lines for l in (line.both() if isinstance(line,Thread) else [line])]
        if self.parts.part(part) in css.PART:
            for points,width,_ in found:
                if width<1:continue
                xs,ys=zip(*points)
                self.parts.mark(part,min(xs),min(ys)-3,max(xs)-min(xs),max(ys)-min(ys)+6)
        im,a,b=pegs.strings(found,color,self.z,True if theme.mode else .35)
        self.im.paste(im,(a,b),im)

    def hang(self,part,x,y,w,h,angle,draw,fill=None,bright=False,at=(.5,),states=(),share=.45):
        """Paper that hangs from its top edge, with its middle at x. draw(inner, pen) fills it in, from its own corner.

        Returns whether it is shown. One with a look of its own hangs straight."""
        parts=self.parts
        left,fill=x-w/2,fill or self.paper
        if part and not parts.box(part,left,y,w,h,lambda:None,self.deep if bright else fill,edge=css.Edge(3,'solid',rgba(fill)) if bright else None,states=states):return False
        own=part and parts.own(part,BOX,states)
        size=self.at(w,h)
        a,b=self.at(left,y)
        if own:tile=self.im.crop((a,b,a+size[0],b+size[1])).convert('RGBA')
        elif bright:tile=pegs.hot(*size,fill,pegs.warm(self.lit,self.deep),self.deep,3*self.z)
        else:tile=Image.new('RGBA',size,scenery.rgb(fill)+(255,))
        inner=Sections(self.root,tile,self.z,parts.edges,parts.dark)
        inner.usual,inner.spare=parts.usual,parts.spare
        draw(inner,theme.Ink(tile))
        parts.marks+=[(name,left+l,y+t,r,g) for name,l,t,r,g in inner.marks]
        if own:self.im.paste(tile,(a,b),tile)
        else:
            im,pad=pegs.pinned(tile,angle,self.deep,self.z,at,share)
            self.im.paste(im,(a-pad,b-pad),im)
        return True

    def write(self,on,x,y,value,size,color=None,face=F,width=None,anchor='lm',part=None,states=()):
        return self.text(x,y,value,size,color,face,width,anchor,part,states=states,on=on)

    def picture(self,on,icon,x,y,w,h,empty='?',whole=True):
        """A picture on paper, on a dark square."""
        inner,pen=on
        if not inner.box('.icon',x,y,w,h,lambda:pen.rectangle(tuple(v-(i>1) for i,v in enumerate(self.at(x,y,x+w,y+h))),DARK),DARK):return
        if icon is None:
            self.write(on,x+w/2,y+h/2,empty,min(30,h*.4),'#9a8a94',Z,w-6,'mm')
            return
        size=self.at(w-4,h-4) if whole else self.at(w,h)
        art=ImageOps.contain(icon.convert('RGBA'),size,LANCZOS) if whole else ImageOps.fit(icon.convert('RGBA'),size,LANCZOS,centering=portraits.center(icon))
        a,b=self.at(x+w/2,y+h/2)
        inner.im.paste(art,(a-art.width//2,b-art.height//2),art)

    def photo(self,part,x,y,w,h,angle,icon,title,number=None,note='',whole=True,names=('.name','.note'),size=None):
        """A photo with a line below it, and a smaller one under that. number is a slot's, in the corner."""
        edge=w*.065
        foot=h*(.28 if note else .2)
        size=size or h*.088
        def draw(*on):
            self.picture(on,icon,edge,edge,w-2*edge,h-foot-edge,whole=whole)
            self.write(on,w/2,h-foot+(h*.095 if note else foot/2),title,size,self.ink,F,w-8,'mm',part+names[0] if names[0] else part)
            if note:self.write(on,w/2,h-h*.068,note,size*.85,self.quiet,F,w-8,'mm',part+names[1])
            if number:
                u=max(19,w*.21)
                on[1].rectangle(self.at(0,0,u,u),self.deep)
                self.write(on,u/2,u/2,number,u*.6,'#ffffff',F,u,'mm','.disc .number' if self.root=='.build' else None)
        return self.hang(part,x,y,w,h,angle,draw)

    def stat(self,x,y,w,h,name,value,size,angle=None,bright=False,small=11.5):
        """A stat on a tag."""
        def draw(*on):
            quiet,ink=('#ffffff','#ffffff') if bright else (self.quiet,self.ink)
            found=on[0].words('.stat .name',name,small,quiet,F)
            pad=w*.085
            if found:
                words,tall,color,face=found
                # A long name takes two lines, if there is room.
                lines=wrapped(self,words,face,tall,w-2*pad) if h>62 else [words]
                if len(lines)>2:lines=[words]
                for i,line in enumerate(lines):
                    self.write(on,pad,h*.27+(i-(len(lines)-1)*.35)*tall*1.1,line,tall,color,face,w-2*pad)
                    on[0].wrote('.stat .name',pad,h*.27+i*tall,line,font(face,tall*self.z),'lm')
            self.write(on,pad,h*.69,value,size,ink,Z,w-2*pad,part='.stat .value')
        return self.hang('.stat',x,y,w,h,tilt(name,2.2) if angle is None else angle,draw,bright=bright)

    def big(self,value,x,y,w,size,part='h2',angle=-3):
        """A name in large letters with depth. y is where the first line stands."""
        found=self.parts.words(part,value,size,self.lit,Z,'uppercase')
        if not found:return
        value,size,color,face=found
        count=len(scenery.lines_of(value,maker(face),size,w)[0])
        if count>1:
            # Lines that fit in the height of one, or all of it on one line if that is larger.
            top=y-size*.8
            size=min(size,max((size*.8+20)/(.8+1.02*(count-1)),w/maker(face)(100).getlength(value)*99))
            y=top+size*.8
        im,(a,b),used=scenery.deep(value,maker(face),round(size*self.z),round(w*self.z),str(color),str(self.deep),'#ffffff',angle)
        left,top=self.at(x,y)
        self.im.paste(im,(round(left-a),round(top-b)),im)
        self.parts.mark(part,x,y-used/self.z*.8,min(w,(im.width-2*a)/self.z),im.height/self.z-used/self.z*.7)

    def small(self,value,x,y,w,size,lines=3,part='h2'):
        """A long name in smaller letters with depth, on a few lines. Returns where it ends."""
        found=self.parts.words(part,value,size,self.lit,Z,'uppercase')
        if not found:return y
        value,size,color,face=found
        while True:
            rows=wrapped(self,value,face,size,w)
            if size<=12 or len(rows)<=lines and max(self.measure(word,size,face) for word in str(value).split() or [''])<=w:break
            size-=1
        for row in rows:
            y+=size*.8
            # White to the agent's color on a dark place, and the other way around on a light one.
            top,bottom=('#ffffff',scenery.mix(color,'#ffffff',.5)) if theme.mode else (color,self.deep)
            im,(a,b)=pegs.raised(row,maker(face),round(size*self.z),str(top),str(bottom),str(self.deep) if theme.mode else '#ffffff',-2)
            left,top=self.at(x,y)
            self.im.paste(im,(round(left-a),round(top-b)),im)
            self.parts.mark(part,x,y-size*.9,self.measure(row,size,face),size*1.1)
            y+=size*.5
        return y

    def figure(self,build,x,y,w,h,head,body,soft,photo=None):
        """The agent, with their head at a place in this space. They fade out between two heights. photo is where a picture with a background hangs."""
        im=build.figure
        if im is None:return
        if portraits.standing(im):
            k=self.z
            art=scenery.figure(im,portraits.spot(build.records.assets,build.name,im),body*k,self.at(w,h),self.at(*head),rim=str(self.lit),drop=self.at(-10,8),soft=self.at(*soft))
            self.paste(art,x,y)
            return
        a,b,u,v=photo
        center=build.pick_center((.5,.25))
        self.threads(Thread(a-u/2-60,b-16,a+u/2+60,b-20,8))
        def draw(inner,pen):
            e=round(8*self.z)
            art=ImageOps.fit(im.convert('RGBA'),(inner.im.width-2*e,inner.im.height-2*e),LANCZOS,centering=center)
            pen.rectangle((e,e,e+art.width-1,e+art.height-1),DARK)
            inner.im.paste(art,(e,e),art)
        self.hang(None,a,b,u,v,1.5,draw,at=(.2,.8))

    def mural(self,build,x,y,w,h,share,part='.banner'):
        """The agent's Mindscape art, faint behind everything."""
        if not self.parts.back(part,max(0,x),max(0,y),min(self.w,x+w)-max(0,x),h+min(0,y)) or not build.banner:return
        im=pegs.misty(build.banner,self.at(w,h),share if theme.mode else share*.7)
        self.paste(im,x,y)
        self.parts.front(part,max(0,x),max(0,y),min(self.w,x+w)-max(0,x),h+min(0,y))

    def table(self,x,y,w,rows,step,size=15):
        """Facts under each other."""
        self.parts.box('.facts',x-8,y,w+16,step*len(rows))
        for i,(title,value) in enumerate(rows):
            b=y+i*step
            self.text(x,b+step/2,title,size,self.muted,F,w*.6,part='.facts')
            self.text(x+w,b+step/2,value,size,self.fg,F,w*.4,'rm',part='.facts')
            self.box(x,b+step-1,w,1,self.line)

    def button(self,x,y,w,h,title,size=14,part='.button',on=None):
        """A small framed button. on is for one on paper."""
        parts,pen=on or (self.parts,self.d)
        back,edge,ink=('#ffffff',self.deep,self.deep) if on else (self.card,self.accent,self.fg)
        def draw():
            a,b,u,v=self.at(x,y,x+w,y+h)
            pen.rectangle((a,b,u-1,v-1),back,edge,self.z)
        parts.box(part,x,y,w,h,draw,back,0,css.Edge(1,'solid',rgba(edge)))
        self.text(x+w/2,y+h/2,title,size,ink,F,w-8,'mm',part,on=on)

    def cross(self,x,y,s=32):
        """The button that closes a card."""
        self.box(x,y,s,s,self.card,self.accent)
        a,b,r=x+s/2,y+s/2,s*.15
        cross=self.parts.look('.bar').color if self.root=='.detail' else None
        for v in (-r,r):self.d.line(self.at(a-r,b-v,a+r,b+v),theme.solid(cross) if cross else self.fg,round(1.8*self.z))

    def heading(self,x,y,w,title,note='',size=18,on=None):
        """A title over a bright line, on paper."""
        parts,pen=on
        def draw():pen.rectangle(self.at(x,y+26,x+w,y+28.5),self.lit)
        parts.box('h3',x,y,w,29,draw,bottom=(2,self.lit))
        dx=8*parts.own('h3',BOX)
        used=self.write(on,x+dx,y+12,title,size,self.deep,Z,w*.66,part='h3')
        if note:self.write(on,x+w-dx,y+13,note,13,self.quiet,F,w-used-24,'rm',part='.note')

# The build

def paint(build):
    """The card. Everything that can be clicked goes in build.actions."""
    page=Rack('.build',880,840,build.dense)
    parts=build.parts=page.parts
    rec=build.record
    gear=rec.get('equipment') or {}
    build.split=0
    page.mural(build,-44,-66,700,570,.3)
    parts.back('.portrait',590,0,290,640)
    page.figure(build,330,0,550,680,(357,118),828,(520,655),(740,90,240,500))
    parts.front('.portrait',590,0,290,640)
    page.big(ck.display(build.name),30,132,500 if len(ck.display(build.name))<9 else 560,104)
    page.cross(830,15)
    build.actions=actions=[]
    build.targets=[]
    def bottom():
        e=Thread(-12,760,892,755,5)
        page.threads(e)
        name,state=build.caption()
        def outfit(*on):
            page.write(on,14,19,name,14,page.ink,F,126,part='.caption')
            page.write(on,14,38,state,12,page.quiet,F,126,part='.caption')
            page.button(150,12,72,31,'Done' if build.picking else 'Change',13,on=on)
        page.hang('.caption',142,e.y(142),234,56,-.8,outfit)
        actions.append((25,755,234,62,('art','close' if build.picking else 'open')))
        def tag(key,x,w,h,title,size,angle,face=F,bright=False,color=None):
            page.hang('.button',x,e.y(x),w,h,angle,lambda *on:page.write(on,w/2,h/2+1,title,size,'#ffffff' if bright else color or page.ink,face,w-18,'mm','.button'),bright=bright)
            actions.append((x-w/2,e.y(x)-4,w,h+8,key))
        if build.can_review:tag('review',346,112,53,'Review',16,1.5,Z,color=page.deep)
        if build.can_update:tag('update',500,122,53,'Update',16,-1.2)
        tag('save',734,242,57,'SAVE IMAGE',21,-1.5,Z,True)
    if build.picking:
        build.opened=picker=Sections('.picker',page.im,page.z,theme.edges(True))
        picker.back('',0,176,580,572,fill=page.bg)
        picker.front('',0,176,580,572)
        page.parts=picker
        page.text(28,202,'Choose art',23,page.fg,Z,240,part='h3')
        if not picker.hidden('.note'):
            # On paper, as anything can be behind it.
            note='Shown in the app and saved images'
            wide=page.measure(note,13,F)
            page.d.rectangle(page.at(566-wide-20,191,566,217),str(page.paper))
            page.text(556,204,note,13,page.ink,F,270,'rm',part='.note')
        x,y,w,h=28,240,538,500
        spots=build.draw_cards(page.im,page.z,x,y,w,h,picker,dict(back=theme.Fixed(scenery.mix(page.lit,page.paper,.2)),strip=page.paper,fg=page.ink,muted=page.quiet,edge=page.deep,on='#ffffff',line=page.paper,radius=0,name=F,note=F))
        rows={}
        for a,b,u,v,key in spots:
            if v>100:rows.setdefault(round(b),[]).append(a+u/2)
        for b,middles in rows.items():
            # A taut thread in front of the cards, and a peg on each.
            page.threads(([(0,b-4),(x+w+14,b-7)],2,1),part='-')
            for a in middles:page.box(a-5,b-12,11,15,page.deep)
        actions+=spots
        page.parts=parts
        bottom()
        page.outline()
        page.parts=picker
        return page.im
    page.table(613,646,241,facts(rec),33)
    a,b=Thread(-12,199,569,186,9),Thread(-12,283,547,272,9)
    c,d=Thread(-12,379,613,385,11),Thread(-12,554,613,547,11)
    loose=lambda *points:([tuple(p) for p in points],1.4,.8)
    page.threads(a,b,c,d,loose((361,421),(430,440),(480,452)),loose((361,591),(420,520),(480,464)))
    stats=rec.get('stats') or {}
    for i,k in enumerate(headline(stats)):
        x=94+i%3*155
        page.stat(x,(a,b)[i//3].y(x),142,59,label(k),display(k,stats.get(k)),19)
    actions.append((20,190,480,160,'stats'))
    page.button(497,296,124,34,'Stats + Skills  ›',13)
    actions.append((497,290,124,46,'stats'))
    from agent_scanner.ui.equipment_view import Item
    for i,k in enumerate(SLOTS):
        item=gear.get(k) or {}
        stat=next(iter(item.get('base_stats') or []),{}) or {}
        value=(str(stat.get('name',''))+' '+describe('',stat)).strip() or ('Empty' if item.get('status')=='missing' else '—')
        x=79+i%3*123
        y=(c,d)[i//3].y(x)
        page.photo('.disc',x,y,103,134,tilt(k+build.name,4),Item(build,k).icon,value,str(i+1),names=(' .main',''),size=12)
        actions.append((x-56,y-4,112,148,k))
    engine=Item(build,'engine')
    page.photo('.engine',471,c.y(471)+37,150,194,4,engine.icon,engine.name,note=f'Level {engine.lv}' if engine.lv is not None else 'W-Engine',names=(' .name',' .note'),size=14)
    actions.append((392,c.y(471)+30,158,206,'engine'))
    page.text(28,726,sets_of(gear) or 'Gear  ›',13.5,page.muted,F,540,part='.note')
    actions.append((20,710,560,32,'equipment'))
    bottom()
    page.outline()
    return page.im

# What a build opens

WASH=.5,.76

def links(page,w,h,note,details=False):
    """The bottom of a sheet."""
    if details:page.parts.box('.button',16,h-39,104,30)
    page.text(26,h-24,note,14,page.fg,F,240,part='.button' if details else '.note')
    page.button(w-26-144,h-41,144,33,'‹  Back to build',13.5)

def stats(build):
    """Stats and skills. Returns the picture and the Sections that drew it."""
    rec=build.record
    values=attributes(rec)
    raw=rec.get('skills') or {}
    skills=[(label(k),describe(k,raw.get(k))) for k in SKILLS]
    rows=max(2,-(-len(values)//5))
    step=108 if rows<3 else 98
    w,h=640,784+max(0,rows*step-216)
    page=Rack('.detail',w,h,2,WASH)
    parts=page.parts
    page.mural(build,192,-42,490,430,.28)
    top=Thread(-12,45,652,36,8)
    page.threads(top,part='-')
    photo=build.records.assets.source(build.name) or build.figure
    def face(*on):
        on[1].rectangle(page.at(10,10,142,160),DARK)
        if photo is not None:
            art=ImageOps.fit(photo.convert('RGBA'),page.at(132,150),LANCZOS,centering=portraits.center(photo))
            on[0].im.paste(art,page.at(10,10),art)
        page.write(on,76,179,'Level '+describe('level',rec.get('level')),16,page.ink,F,138,'mm','.level')
    page.hang('.icon',111,top.y(111),152,198,-4,face)
    page.cross(594,10,30)
    name=ck.display(build.name)
    page.big(name,222,146,350,76)
    parts.box('.facts',218,184,370,30)
    page.text(226,199,'     '.join(f'{t} {v}' for t,v in facts(rec)[1:]),15,page.fg,F,360,part='.facts')
    def title(y,words):
        parts.box('h3',20,y-16,w-40,32)
        page.text(28,y,words,19,page.fg,Z,300,part='h3')
    title(284,'Stats')
    lines=[Thread(-12,318+i*step,652,310+i*step,8) for i in range(rows)]
    page.threads(*lines,part='-')
    for i,(k,v) in enumerate(values):
        x=70+i%5*125
        page.stat(x,lines[i//5].y(x),116,76,k,v,18)
    y=318+rows*step
    title(y+8,'Skills')
    line=Thread(-12,y+48,652,y+40,8)
    page.threads(line,part='-')
    for i,(k,v) in enumerate(skills):
        x=62+i*103.2
        def skill(*on):
            page.write(on,46,35,v,33,page.ink,Z,80,'mm','.skill .value')
            found=on[0].words('.skill .name',k,11.5,page.quiet,F)
            if not found:return
            words,size,color,face=found
            rows=wrapped(page,words,face,size,82)[:2]
            for j,row in enumerate(rows):
                page.write(on,46,76+(j-(len(rows)-1)/2)*size*1.2,row,size,color,face,86,'mm')
                on[0].wrote('.skill .name',46,76+(j-(len(rows)-1)/2)*size*1.2,row,font(face,size*page.z),'mm')
        page.hang('.skill',x,line.y(x),92,104,tilt(k,3),skill)
    links(page,w,h,'Details  ›',True)
    page.outline()
    return page.im,parts

def item(m,tall=0):
    """A W-Engine or Drive Disc. Returns the picture, what can be clicked, and the Sections that drew it."""
    # Drawn once to find out how long it is.
    if not tall:tall=written(Rack('.detail',580,40,1),m)[0]
    page=Rack('.detail',580,tall,2,WASH)
    _,targets=written(page,m)
    page.outline()
    return page.im,targets,page.parts

def written(page,m):
    """Everything on an item's sheet. Returns how tall it is, and what can be clicked."""
    parts=page.parts
    w=page.w
    top=Thread(-12,45,592,35,8)
    page.threads(top,part='-')
    def photo(*on):
        page.picture(on,m.icon,12,12,168,184,'—')
        page.write(on,96,217,f'Level {m.lv}' if m.lv is not None else 'Level —',16,page.ink,F,170,'mm','.level')
    page.hang('.icon',128,top.y(128),192,238,-4,photo)
    page.cross(540,9,31)
    left,room=262,w-262-22
    parts.box('.facts',left-8,76,room,26)
    page.text(left,89,f'Drive Disc, slot {m.slot}' if m.disc else 'W-Engine',14,page.muted,F,room,part='.facts')
    y=page.small(m.name,left,118,room-6,32)
    meta='   '.join(t for t in (f'{m.rank}-Rank' if m.rank else '',str(m.spec or '')) if t)
    if meta:page.text(left,y+20,meta,14,page.fg,F,room,part='.facts')
    line=Thread(-12,320,592,312,8)
    page.threads(line,part='-')
    others=m.metrics[1:]
    targets=[]
    if m.metrics:
        name,value=m.metrics[0]
        wide=124 if len(others)>2 else 170
        page.stat(28+wide/2,line.y(28+wide/2),wide,86,name.replace('Main • ',''),value,30,-3,True,13)
        start=28+wide+14
        room=w-24-start
        size=min(160,room/max(1,len(others))-9) if others else 0
        for i,(name,value) in enumerate(others):
            x=start+size/2+i*(size+9)
            page.stat(x,line.y(x),size,66 if size<130 else 76,name,value,18 if size<130 else 23)
    else:page.text(28,line.y(28)+34,'No saved stats',14,page.muted,part='.note')
    y=430
    if m.reference:
        page.text(28,y-2,'At level 60. This scan has no stats for it.',13,page.muted,part='.note',width=w-56)
        y+=22
    line=Thread(-12,y+8,592,y,7)
    page.threads(line,part='-')
    # The words on the paper first, as they say how long it is.
    wide=w-48
    found=parts.words('.text','x',15,page.ink,F)
    size,face=(min(40,found[1]),found[3]) if found else (15,F)
    step=23*size/15
    def rows(value):return wrapped(page,str(value),face,size,wide-44) if found else []
    blocks=[]
    if m.disc:
        blocks=[(f'{i} pieces','Active' if m.count>=i else f'{i-m.count} more needed',rows(v)) for i,v in m.bonuses if v] or [('Set bonuses','',rows(m.saved or 'No set information available.'))]
        foot=f'{m.count} equipped'
    else:
        value=m.levels.get(m.selected) or m.saved or 'No effect available.'
        blocks=[('Overclock' if m.levels else 'Effect','',rows(value))]
        if '?' in value:blocks.append((None,'? is a number that is not known',[]))
        foot='Star '+m.equipped+' equipped' if m.equipped else 'Overclock unknown'
    high=26+sum((46 if t and m.disc else 54 if t else 18)+len(r)*step+8 for t,_,r in blocks)
    paper_top=line.y(w/2)
    def sheet(*on):
        b=20
        for title,note,lines in blocks:
            if title is None:
                page.write(on,22,b+4,note,13,page.quiet,F,wide-44,part='.note')
                continue
            page.heading(22,b,wide-44,title,note,17,on)
            b+=46
            if not m.disc:
                b+=8
                choices(on,b-54)
            if lines:on[0].box('.text',16,b-step/2-3,wide-32,len(lines)*step+6)
            for row in lines:
                effect(on,22,b,row)
                b+=step
            b+=8
    def effect(on,x,y,row):
        words=on[0].words('.text',row,15,page.ink,F)
        if not words:return
        row,_,color,_=words
        lit=on[0].tone('.mark',page.deep) or color
        for part in re.split(r'(\d+(?:\.\d+)?%|\?%?)',row):
            if not part:continue
            marked=part.endswith('%') or '?' in part
            used=page.measure(part,size,face)
            page.write(on,x,y,part,size,lit if marked else color,face)
            if marked:on[0].mark('.mark',x,y-step/2,used,step)
            x+=used
    def choices(on,y):
        x=wide-22
        for option in reversed(m.options):
            u=72 if option=='Saved' else 36
            x-=u
            picked=option==m.selected
            states=('on',) if picked else ()
            def plate():
                a,b,c,d=page.at(x,y-10,x+u,y+22)
                on[1].rectangle((a,b,c-1,d-1),page.deep if picked else '#ffffff',page.deep,page.z)
            on[0].box('.choice',x,y-10,u,32,plate,page.deep if picked else '#ffffff',0,css.Edge(1,'solid',rgba(page.deep)),states=states)
            page.write(on,x+u/2,y+6,option,15,'#ffffff' if picked else page.deep,Z if u<50 else F,u-6,'mm','.choice',states)
            targets.append((24+x,paper_top+y-10,u,32,option))
            x-=6
    page.hang('.panel',w/2,paper_top,wide,high,0,sheet,at=(.12,.88))
    tall=round(paper_top+high+62)
    links(page,w,tall,foot)
    return tall,targets

# Saved pictures

class Shared(Rack):
    """What both kinds of saved picture have in common."""

    def __init__(self,build,w,h):
        from agent_scanner.ui.share_card import Gear
        super().__init__('.share',w,h,3)
        self.build=build
        self.gear=Gear()
        self.gear.read(build)
        build.drawn=self.parts

    def disc(self,i,x,y,w,h):
        key=SLOTS[i]
        one,gear=self.gear.items[key],self.gear
        def draw(*on):
            self.picture(on,one.icon,12,12,60,60,str(i+1))
            self.write(on,83,20,one.name,11.5,self.quiet,F,w-95,part='.disc .name')
            main=gear.main(key)
            self.write(on,83,42,main or '—',18,self.deep,Z,w-95,part='.disc .main')
            self.write(on,83,63,f'Disc {i+1}'+(f', level {one.lv}' if one.lv is not None else ''),11.5,self.quiet,F,w-95,part='.disc .note')
            subs=gear.pairs(key,'random_stats')[:4]
            if not subs:self.write(on,13,h/2+34,'No saved substats' if main else 'No saved stats',13,self.quiet,F,w-26,part='.disc .sub')
            row=(h-88)/4
            for j,(name,value) in enumerate(subs):
                b=80+row*(j+.5)
                used=self.write(on,w-13,b,value,14,self.ink,F,80,'rm','.disc .sub')
                self.write(on,13,b,name,13.5,self.quiet,F,w-40-used,part='.disc .sub')
                if j<3:on[1].rectangle(self.at(13,b+row/2-.5,w-13,b+row/2+.5),self.rules)
        self.hang('.disc',x,y,w,h,tilt(f'gear {i}',1.5),draw)

    def stats(self,lines,columns,start,pitch,w,h,size):
        for i,(name,value) in enumerate(self.gear.stats):
            x=start+i%columns*pitch
            self.stat(x,lines[i//columns].y(x),w,h,name,value,size,small=12)

    def finish(self):
        from agent_scanner.ui.share_card import SCALE
        self.parts.front('',0,0,self.w,self.h)
        return self.im.resize((self.w*SCALE,self.h*SCALE),LANCZOS)

def landscape(build):
    """The agent on the right, and everything they have on threads that end at them."""
    rows=max(2,-(-len(attributes(build.record))//5))
    down=(rows-2)*76
    page=Shared(build,1320,840+down)
    parts,gear=page.parts,page.gear
    page.mural(build,0,-80,900,700,.28)
    parts.back('.portrait',900,0,420,page.h)
    page.figure(build,700,0,620,page.h,(390,128),870+down,(600+down,770+down),(1096,90,360,470+down))
    parts.front('.portrait',900,0,420,page.h)
    page.big(ck.display(build.name),38,142,760,128)
    lines=[Thread(-12,206+i*77,930,186+i*77,10) for i in range(rows)]
    c,d=Thread(-12,378+down,930,358+down,10),Thread(-12,612+down,930,592+down,10)
    e=Thread(880,596+down,1340,580+down,6)
    page.threads(*lines,c,d,e)
    page.stats(lines,5,102,163,151,58,20)
    for i in range(6):
        x=158+i%3*272
        page.disc(i,x,(c,d)[i//3].y(x),259,202)
    one=gear.items['engine']
    def engine(*on):
        page.picture(on,one.icon,12,12,88,88)
        page.write(on,114,25,one.name,17,page.ink,Z,204,part='.engine .name')
        page.write(on,114,46,f'Level {one.lv}' if one.lv is not None else 'W-Engine',12.5,page.quiet,F,204,part='.engine .note')
        for i,s in enumerate(gear.engine_stats()[:2]):page.write(on,114,70+i*21,s,14.5,page.deep,F,204,part='.engine .main')
    page.hang('.engine',1096,e.y(1096),332,112,-1.5,engine)
    rows=facts(build.record)
    page.table(932,821+down-29*len(rows),330,rows,29)
    return page.finish()

def portrait(build):
    """A tall picture for a phone: the agent beside their stats, and their gear below."""
    rows=max(5,-(-len(attributes(build.record))//2))
    down=(rows-5)*70
    page=Shared(build,880,1092+down)
    parts,gear=page.parts,page.gear
    page.mural(build,-60,-60,760,640,.28)
    parts.back('.portrait',470,0,410,550+down)
    page.figure(build,300,0,580,620+down,(350,130),826+down*.8,(450+down,590+down),(684,90,320,330+down))
    parts.front('.portrait',470,0,410,550+down)
    page.big(ck.display(build.name),30,122,540,104)
    lines=[Thread(-12,176+i*70,500,166+i*70,7) for i in range(rows)]
    c,d=Thread(-12,572+down,892,558+down,9),Thread(-12,802+down,892,788+down,9)
    page.threads(*lines,c,d)
    page.stats(lines,2,112,186,170,54,19)
    table=facts(build.record)
    high=27*len(table)+14
    page.parts.box('.facts',520,538+down-high,336,high,lambda:page.box(520,538+down-high,336,high,page.card,page.accent),page.card,0,css.Edge(1,'solid',rgba(page.accent)))
    for i,(title,value) in enumerate(table):
        b=545+down-high+i*27
        page.text(534,b+13.5,title,14.5,page.muted,F,180,part='.facts')
        page.text(842,b+13.5,value,14.5,page.fg,F,120,'rm',part='.facts')
        if i<len(table)-1:page.box(534,b+26.5,308,1,page.line)
    for i in range(6):
        x=154+i%3*286
        page.disc(i,x,(c,d)[i//3].y(x),269,198)
    one=gear.items['engine']
    y=1020+down
    if parts.box('.engine',24,y,832,58,lambda:page.box(24,y,832,58,page.paper),page.paper):
        on=parts,page.d
        page.picture(on,one.icon,40,y+4,50,50)
        right=836
        for s in reversed(gear.engine_stats()[:2]):right-=page.write(on,right,y+29,s,15,page.deep,F,200,'rm','.engine .main')+30
        if one.lv is not None:right-=page.write(on,right,y+29,f'Level {one.lv}',13,page.quiet,F,90,'rm','.engine .note')+24
        page.write(on,106,y+29,one.name,18,page.ink,Z,right-106,part='.engine .name')
    return page.finish()
