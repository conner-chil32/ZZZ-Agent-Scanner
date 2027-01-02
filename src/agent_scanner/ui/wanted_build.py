"""Wanted's builds, what they open, and their saved pictures: a poster of the agent, and their gear pinned to a sheet of paper."""
import re

from PIL import Image, ImageChops, ImageDraw, ImageOps

from agent_scanner.gamedata import agent_catalog, character_keys as ck
from agent_scanner.ui import css, lettering, portraits, poster, scenery, theme
from agent_scanner.ui.agent_sheet import SKILLS, attributes
from agent_scanner.ui.formatting import SLOTS, describe, display, label
from agent_scanner.ui.olive_build import headline
from agent_scanner.ui.sections import BOX, Sections, rgba
from agent_scanner.ui.typography import font, C, D, F

LANCZOS=Image.Resampling.LANCZOS
# How far each photo is turned.
TILTS=(-3,2.5,-2,2,-2.5,3)

def maker(face):
    """A function that gives a font at any size."""
    return face if callable(face) else lettering.typeface(str(lettering.FONT_DIR/(face+'.ttf')))

class Press:
    """Draws the cards, in their own units."""

    def __init__(self,root,w,h,z,sheet=False):
        self.root,self.w,self.h,self.z=root,w,h,z
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=theme.palette('Wanted',theme.mode)
        self.paper,self.red,self.gold=(theme.Fixed(theme.token(n)) for n in ('--poster','--ink','--gold'))
        self.white=theme.Fixed(scenery.mix('#ffffff',self.paper,.62))
        self.ink,self.quiet=map(theme.Fixed,poster.inks(self.paper))
        self.rules=theme.Fixed(scenery.mix(self.ink,self.paper,.35))
        size=self.at(w,h)
        self.im=poster.paper(*size,self.paper,k=z).convert('RGB') if sheet else theme.wall(size,self.bg) or Image.new('RGB',size,self.bg)
        if not sheet:self.im=self.im.copy()
        self.d=theme.Ink(self.im)
        self.parts=Sections(root,self.im,z,theme.edges(True))
        self.parts.back('',0,0,w,h,fill=self.paper if sheet else self.bg,edge=self.line)

    def at(self,*values):return tuple(round(v*self.z) for v in values)

    def paste(self,im,x,y,pad=0):
        """Put a picture at a place, which may run off the edge."""
        a,b=self.at(x,y)
        self.im.paste(im,(a-pad,b-pad),im)

    def box(self,x,y,w,h,color,edge=None,line=1):
        a,b,u,v=self.at(x,y,x+w,y+h)
        self.d.rectangle((a,b,u-1,v-1),color,edge,max(1,round(line*self.z)))

    def sheet(self,x,y,w,h,torn,seed=5):
        """A torn sheet of paper on the wall."""
        im,pad=poster.dropped(poster.paper(*self.at(w,h),self.paper,torn,self.z,seed),self.z,.6)
        self.paste(im,x,y,pad)

    def measure(self,value,size,face):return font(face,size*self.z).getlength(str(value))/self.z

    def text(self,x,y,value,size=14,color=None,face=F,width=None,anchor='lm',part=None,case='none',states=(),on=None,mark=None):
        """Write a line, which shrinks to fit and then gets cut short. on is a photo's own Sections and pen. Returns its width."""
        parts,pen=on or (self.parts,self.d)
        value,color=str(value),color or self.ink
        if part:
            found=parts.words(part,value,size,color,face,case,states)
            if not found:return 0
            value,size,color,face=found
        if width:
            while size>9 and self.measure(value,size,face)>width:size-=.5
            if self.measure(value,size,face)>width:
                while value and self.measure(value+'…',size,face)>width:value=value[:-1]
                value+='…'
        pen.text(self.at(x,y),value,color,font(face,size*self.z),anchor=anchor)
        if part or mark:parts.wrote(part or mark,x,y,value,font(face,size*self.z),anchor)
        return self.measure(value,size,face)

    def tone(self,name,color):
        """The color of lines. None if they are hidden. Not every card has a part for them."""
        return self.parts.tone(name,color) if self.parts.part(name) in css.PART else color

    def rule(self,x,y,w,h=1,color=None):
        color=color or self.rules
        if self.parts.part('.line') in css.PART:self.parts.rule(x,y,w,h,color)
        else:self.box(x,y,w,h,color)

    def leader(self,x,y,end):
        """Dots between a name and its value."""
        color=self.tone('.line',self.rules)
        if not color:return
        while x<end:
            self.d.ellipse(self.at(x,y,x+1.3,y+1.3),color)
            x+=5

    def heading(self,x,y,w,title,note='',size=18):
        """A section title over two lines."""
        self.parts.box('h3',x,y,w,29,lambda:(self.box(x,y+25,w,1.6,self.ink),self.box(x,y+28,w,.8,self.ink)),bottom=(1,self.ink))
        dx=8*self.parts.own('h3',BOX)
        used=self.text(x+dx,y+13,title,size,self.ink,C,w*.7,part='h3')
        if note:self.text(x+w-dx,y+14,note,13,self.quiet,F,w-used-24,'rm',part='.note')

    def stat(self,x,y,w,h,name,value,size=19):
        """A name, dots, and a number."""
        self.parts.box('.stat',x,y,w,h)
        dx=8*self.parts.own('.stat',BOX)
        value_look=self.parts.look('.stat .value')
        room=self.measure(value,value_look.font_size or size,C)
        used=self.text(x+dx,y+h/2,name,14,self.quiet,F,w-room-18-2*dx,part='.stat .name')
        self.text(x+w-dx,y+h/2,value,size,self.ink,C,w*.6,'rm',part='.stat .value')
        self.leader(x+dx+used+6,y+h/2+4,x+w-dx-room-8)

    def stamp(self,part,x,y,w,h,title,color=None,angle=-2,size=18):
        """A button that looks like it was stamped on."""
        color=color or self.ink
        found=self.parts.words(part,title,size,color,C,'uppercase')
        if not found:return
        words,size,ink,face=found
        def draw():self.paste(poster.stamp(words,*self.at(w,h),maker(face),str(ink),angle,size,self.z),x,y)
        self.parts.box(part,x,y,w,h,draw,edge=css.Edge(2,'solid',rgba(color)))
        if self.parts.own(part,BOX):self.text(x+w/2,y+h/2,words,size,ink,face,w-16,'mm')
        self.parts.wrote(part,x+w/2,y+h/2,words,font(face,size*self.z),'mm')

    def photo(self,part,x,y,w,h,tilt,icon,room,lines=(),number=None,empty='?'):
        """A pasted photo with its middle at a place. room is where the picture goes on it, as (x, y, w, h). Returns whether it is shown.

        lines are (x, y, text, size, color, font, width, anchor, part).
        """
        parts=self.parts
        left,top=x-w/2,y-h/2
        if not parts.box(part,left,top,w,h,lambda:None,self.white):return False
        if parts.own(part,BOX):
            tilt=0
            a,b=self.at(left,top)
            tile=self.im.crop((a,b,a+round(w*self.z),b+round(h*self.z))).convert('RGBA')
        else:tile=poster.pasted(*self.at(w,h),self.white,self.z)
        inner=Sections(self.root,tile,self.z,parts.edges,parts.dark)
        inner.usual,inner.spare=parts.usual,parts.spare
        pen=theme.Ink(tile)
        a,b,u,v=room
        dark='#1d1512'
        if inner.box('.icon',a,b,u,v,lambda:pen.rectangle(self.at(a,b,a+u,b+v),dark),dark):
            if icon is not None:
                art=ImageOps.contain(icon.convert('RGBA'),self.at(u-6,v-6),LANCZOS)
                place=self.at(a+u/2,b+v/2)
                tile.paste(art,(place[0]-art.width//2,place[1]-art.height//2),art)
            else:self.text(a+u/2,b+v/2,empty,26,'#a8957a',C,u,'mm',on=(inner,pen))
        for lx,ly,value,size,color,face,width,anchor,name in lines:self.text(lx,ly,value,size,color,face,width,anchor,name,on=(inner,pen))
        if number:
            box=a-3,b-3,24,22
            pen.rectangle(self.at(box[0],box[1],box[0]+24,box[1]+22),self.red)
            self.text(box[0]+12,box[1]+11,number,14,'#ffffff',C,22,'mm','.disc .number' if self.root=='.build' else None,on=(inner,pen))
        parts.marks+=[(name,left+l,top+t,r,g) for name,l,t,r,g in inner.marks]
        if parts.own(part,BOX):self.im.paste(tile,self.at(left,top),tile)
        else:
            big=poster.tilted(tile,tilt,self.z)
            cx,cy=self.at(x,y)
            self.im.paste(big,(cx-big.width//2,cy-big.height//2),big)
        return True

    def wires(self,middle,ends):
        """Threads from the middle to every photo."""
        color=self.tone('.lines',self.accent)
        if not color:return
        xs,ys=zip(*ends,middle)
        x,y=min(xs)-10,min(ys)-10
        w,h=max(xs)-x+10,max(ys)-y+10
        self.parts.mark('.lines',x,y,w,h)
        def spot(p):return (p[0]-x)*self.z,(p[1]-y)*self.z
        self.paste(poster.wire(self.at(w,h),[(spot(middle),spot(e)) for e in ends],str(color),self.z),x,y)

    def pins(self,places):
        color=self.tone('.lines',self.accent)
        if not color:return
        dot=poster.pin(str(color),self.z)
        for x,y in places:
            a,b=self.at(x,y)
            self.im.paste(dot,(a-dot.width//2,b-dot.height//2),dot)

    def word(self,x,y,w,part='.label'):
        """WANTED, in letters as wide as the room for it, behind the agent."""
        color=theme.Fixed(scenery.mix(str(self.muted),str(self.bg),.72))
        size=100
        found=self.parts.words(part,'WANTED',size,color,C)
        if not found:return
        value,own,color,face=found
        if own==size:own=size*w/self.measure(value,size,face)
        self.text(x,y,value,own,color,face,w+2,'ls',mark=part)

    def figure(self,build,x,y,w,h,head,body,soft):
        """The agent in front of everything, with their head at a place in this space. They fade out between two heights."""
        im=build.figure
        if im is None:return
        k=self.z
        # Some art has threads around it, which must not end in the middle of the wall.
        room=w+240
        if portraits.standing(im):
            spot=portraits.spot(build.records.assets,build.name,im)
            art=scenery.figure(im,spot,body*k,self.at(room,h),self.at(*head),rim=str(self.accent),drop=self.at(-9,8),soft=self.at(*soft))
            self.paste(art,x,y)
            return
        # A picture with a background is a photo of its own.
        a,b,u,v=x+16,y+150,w-32,soft[1]-150
        art=ImageOps.fit(im.convert('RGBA'),self.at(u,v),LANCZOS,centering=build.pick_center((.5,.25)))
        self.box(a-5,b-5,u+10,v+10,self.white)
        self.paste(art,a,b)

    def name(self,build,x,y,w,size):
        """The agent's name in hollow letters, around a middle."""
        found=self.parts.words('h2',ck.display(build.name),size,self.accent,D,'uppercase')
        if not found:return
        value,size,color,face=found
        im=poster.sign(value,maker(face),size*self.z,w*self.z,self.bg,color,self.z)
        a,b=self.at(x,y)
        self.im.paste(im,(a-im.width//2,b-im.height//2),im)
        wide=min(w,im.width/self.z)
        self.parts.mark('h2',x-wide/2,y-size*.55,wide,size*1.1)

    def backdrop(self,build,x,y,w,h,share,left=.45,down=.3):
        """The agent's Mindscape art, faint on the wall. It fades out at the left, and at the bottom."""
        if not self.parts.back('.banner',0,y,x+w,h) or not build.banner:return
        low=ck.key(build.name) in ('miyabi','hoshimi_miyabi')
        art=ImageOps.fit(build.banner.convert('RGBA'),self.at(w,h),LANCZOS,centering=(.5,.48 if low else .23))
        gray=ImageOps.colorize(art.convert('L'),str(self.bg),scenery.mix('#ffffff',self.accent,.8))
        fade=Image.linear_gradient('L').rotate(90).resize(art.size).point(lambda v:min(255,round(v/max(.01,left))))
        under=Image.linear_gradient('L').rotate(180).resize(art.size).point(lambda v:min(255,round(v/max(.01,down))))
        mask=ImageChops.multiply(ImageChops.multiply(fade,under),art.getchannel('A')).point(lambda v:round(v*share))
        self.im.paste(gray,self.at(x,y),mask)
        self.parts.front('.banner',0,y,x+w,h)

    def cells(self,x,y,w,pairs,on_paper=False):
        """Facts side by side: a small name over its value."""
        wide=w/len(pairs)
        for i,(title,value) in enumerate(pairs):
            if i:self.rule(x+i*wide,y+6,1,38,self.line if not on_paper else self.rules)
            self.text(x+(i+.5)*wide,y+13,title,12,self.quiet if on_paper else self.muted,F,wide-8,'mm',part='.facts')
            self.text(x+(i+.5)*wide,y+36,value,20,self.ink if on_paper else self.fg,C,wide-8,'mm',part='.facts')

def facts(rec):
    pairs=[('Level',describe('level',rec.get('level'))),('Mindscape',describe('mindscapes',rec.get('mindscapes')).replace(' ',''))]
    return pairs+([('Strength',describe('potential_vision',rec['potential_vision']).replace(' ',''))] if 'potential_vision' in rec else [])

def worth(build):
    """An agent's bounty in words."""
    value=agent_catalog.bounty(build.name,build.record)
    return f'{value:,}' if value else '?'

def sets_of(gear):
    sets={}
    for k in SLOTS:
        name=(gear.get(k) or {}).get('name')
        if name:sets[name]=sets.get(name,0)+1
    return '   '.join(f'{v}× {k}' for k,v in sets.items())

# The build

def paint(build):
    """The card. Its click areas are where every other style has them."""
    page=Press('.build',880,840,build.dense)
    parts=build.parts=page.parts
    split=build.split=352
    x=split+20
    w=860-x
    rec=build.record
    # Choose art needs more of the paper.
    top=166 if build.picking else 244
    page.backdrop(build,300,0,580,top+24,.62)
    page.word(18,140,430)
    parts.back('.portrait',0,164,split,676)
    page.figure(build,-14,0,split+28,690,(split/2+14,118),590,(540,655))
    page.sheet(split+4,top,880-split+8,856-top,'tl')
    page.sheet(-12,777,split+22,80,'tr',9)
    page.name(build,split/2,596,310,72)
    parts.front('.portrait',0,164,split,676)
    # Close
    page.d.ellipse(page.at(831,10,869,48),page.bg,page.fg,round(1.5*page.z))
    for dy in (-5,5):page.d.line(page.at(845,29-dy,855,29+dy),page.fg,2*page.z)
    # What the portrait shows, and the button that changes it.
    name,state=build.caption()
    plate=dict(fill=page.card,edge=css.Edge(1,'solid',rgba(page.line)))
    parts.box('.caption',12,646,split-24,48,lambda:page.box(12,646,split-24,48,page.card,page.line),**plate)
    page.text(24,662,name,15,page.fg,C,split-154,part='.caption')
    page.text(24,681,state,12,page.muted,F,split-154,part='.caption')
    page.stamp('.button',split-110,652,91,36,'Done' if build.picking else 'Change',page.accent if build.picking else page.fg,2,14)
    parts.box('.facts',12,700,split-24,70,lambda:page.box(12,700,split-24,70,page.card,page.line),**plate)
    page.cells(16,709,split-32-(116 if build.can_review else 0),facts(rec))
    actions=[('save','Save image',188)]+([('update','Update',140)] if build.can_update else [])
    build.actions=[(12,700,split-24,76,'review')] if build.can_review else []
    if build.can_review:page.stamp('.button',split-126,708,108,54,'Review',theme.Fixed(theme.token('--warn')),-4,19)
    a=10
    for i,(key,title,wide) in enumerate(actions):
        page.stamp('.button',a,787,wide,48,title,page.ink if i else page.red,2 if i else -2,20)
        build.actions.append((a,787,wide,48,key))
        a+=wide+4
    build.actions.append((12,646,split-24,48,('art','close' if build.picking else 'open')))
    def outline():parts.front('',0,0,880,840,lambda:page.d.rectangle((0,0,page.im.width-1,page.im.height-1),outline=page.line,width=page.z))
    build.targets=[]
    if build.picking:
        build.opened=picker=Sections('.picker',page.im,page.z,theme.edges(True))
        picker.back('',split,164,880-split,676,fill=page.paper)
        picker.front('',split,164,880-split,676)
        page.parts=picker
        page.heading(x,184,w,'Choose art','Shown in the app and saved images',22)
        build.actions+=build.draw_cards(page.im,page.z,x,228,w,598,picker,dict(back=page.white,strip=page.white,fg=page.ink,muted=page.quiet,edge=page.red,on='#ffffff',line=page.rules,radius=0,name=C,note=F))
        outline()
        return page.im

    page.heading(x,272,w,'Stats','Stats + Skills  ›')
    stats=rec.get('stats') or {}
    for j,k in enumerate(headline(stats)):page.stat(x+j%2*(w/2+10),309+j//2*46,w/2-10,40,label(k),display(k,stats.get(k)))
    gear=rec.get('equipment') or {}
    page.heading(x,452,w,'Drive Discs',sets_of(gear) or 'Gear  ›')
    cx,cy=x+w/2,655
    spots=[(cx+col*w//3,cy+row*110) for col,row in ((-1,-1),(-1,0),(-1,1),(1,1),(1,0),(1,-1))]
    build.targets=[(cx,cy,'engine'),*((a,b,k) for (a,b),k in zip(spots,SLOTS))]
    page.wires((cx,cy-78),[(a,b-44) for a,b in spots])
    from agent_scanner.ui.equipment_view import Item
    pinned=[]
    for i,(k,(a,b)) in enumerate(zip(SLOTS,spots)):
        item=gear.get(k) or {}
        stat=next(iter(item.get('base_stats') or []),{}) or {}
        value=(str(stat.get('name',''))+' '+describe('',stat)).strip() or ('Empty' if item.get('status')=='missing' else '—')
        if page.photo('.disc',a,b,116,94,TILTS[i],Item(build,k).icon,(6,6,104,62),[(58,80,value,13,page.ink,F,108,'mm','.disc .main')],str(i+1)):pinned.append((a,b-44))
    engine=Item(build,'engine')
    level=f'Level {engine.lv}' if engine.lv is not None else 'W-Engine'
    if page.photo('.engine',cx,cy,142,166,-1.5,engine.icon,(7,7,128,110),[(71,131,engine.name,15,page.ink,C,130,'mm','.engine .name'),(71,150,level,12,page.quiet,F,130,'mm','.engine .note')]):pinned.append((cx,cy-78))
    page.pins(pinned)
    outline()
    return page.im

# What a build opens

def frame(page):
    """Two printed lines around a sheet."""
    page.box(7,7,page.w-14,page.h-14,None,page.rules,2)
    page.box(12,12,page.w-24,page.h-24,None,page.rules,.8)

def bar(page,title,note=''):
    """The top of a sheet, with the button that closes it."""
    parts=page.parts
    parts.box('.bar',0,0,page.w,44)
    page.text(26,28,title,17,page.red,C,page.w*.5,part='.bar')
    if note:page.text(page.w-52,28,note,14,page.quiet,C,page.w*.35,'rm',part='.bar')
    cross=parts.look('.bar').color
    for dy in (-5,5):page.d.line(page.at(page.w-31,27-dy,page.w-21,27+dy),theme.solid(cross) if cross else page.ink,2*page.z)

def stats(build):
    """Stats and skills, like the back of a mug shot. Returns the picture and the Sections that drew it."""
    rec=build.record
    values=attributes(rec)
    raw=rec.get('skills') or {}
    skills=[(label(k),describe(k,raw.get(k))) for k in SKILLS]
    shift=max(0,len(values)-12)*38
    w,h=640,784+shift
    page=Press('.detail',w,h,2,True)
    parts=page.parts
    if not parts.own(''):frame(page)
    bar(page,'Stats + Skills')
    parts.box('.banner',24,46,w-48,176)
    photo=build.records.assets.source(build.name) or build.figure
    size=132,128
    back=Image.new('RGB',page.at(*size),str(page.card))
    pen=ImageDraw.Draw(back)
    # The lines that tell how tall somebody is.
    for i in range(1,8):pen.line(page.at(0,i*16,size[0],i*16),str(page.line),page.z)
    if photo is not None:
        face=ImageOps.fit(photo.convert('RGBA'),back.size,LANCZOS,centering=portraits.center(photo))
        back.paste(face,(0,0),face)
    shown=page.photo('.icon',108,138,148,168,-4,back,(5,5,138,134),[(74,154,'Level '+describe('level',rec.get('level')),15,page.ink,C,130,'mm','.level')])
    if shown:page.pins([(104,60)])
    left=206
    parts.box('.facts',left-6,154,414,32)
    page.text(left,118,ck.display(build.name),50,page.red,D,404,part='h2',case='uppercase')
    page.text(left,170,'   '.join(f'{t} {v}' for t,v in facts(rec)[1:]),16,page.quiet,F,400,part='.facts')
    page.heading(26,232,342,'Stats')
    for i,(k,v) in enumerate(values):page.stat(26,268+i*38,342,36,k,v)
    page.heading(394,232,220,'Skills')
    for i,(k,v) in enumerate(skills):
        y=268+i*76
        parts.box('.skill',394,y,220,70)
        dx=8*parts.own('.skill',BOX)
        page.text(394+dx,y+18,k,14,page.quiet,F,165-dx,part='.skill .name')
        page.text(614-dx,y+18,v,22,page.ink,C,44,'rm',part='.skill .value')
        count=min(24,int(v)) if v.isdecimal() else 0
        color=parts.tone('.steps',page.red) if count else None
        if color:
            wide=poster.tally(page.d,*page.at(397+dx,y+36,22),count,color,page.z,(210-dx)*page.z)
            parts.mark('.steps',394+dx,y+34,wide/page.z+6,26)
    page.rule(26,h-46,w-52)
    parts.box('.button',20,h-41,110,28)
    page.text(28,h-27,'Details  ›',14,page.red,C,100,part='.button')
    parts.box('.button',472,h-41,148,28)
    page.text(w-28,h-27,'‹  Back to build',14,page.red,C,150,'rm',part='.button')
    parts.front('',0,0,w,h)
    return page.im,parts

def wrapped(page,value,face,size,width):
    """Words in lines no wider than this. Very long words are cut."""
    lines=['']
    for word in str(value).split():
        line=(lines[-1]+' '+word).strip()
        if lines[-1] and page.measure(line,size,face)>width:lines.append(word)
        else:lines[-1]=line
        while page.measure(lines[-1],size,face)>width and len(lines[-1])>1:
            cut=next(n for n in range(len(lines[-1])-1,0,-1) if n==1 or page.measure(lines[-1][:n],size,face)<=width)
            lines[-1:]=[lines[-1][:cut],lines[-1][cut:]]
    return lines if lines[0] else ['—']

def item(m,tall=0):
    """A W-Engine or Drive Disc. Returns the picture, what can be clicked, and the Sections that drew it."""
    w=580
    # Drawn once to find out how long it is.
    if not tall:return item(m,sized(m))
    page=Press('.detail',w,tall,2,True)
    if not page.parts.own(''):frame(page)
    end,targets=written(page,m)
    page.parts.front('',0,0,w,tall)
    return page.im,targets,page.parts

def sized(m):
    page=Press('.detail',580,40,1,True)
    return written(page,m)[0]

def written(page,m):
    """Everything on an item's sheet. Returns how tall it is, and what can be clicked."""
    parts=page.parts
    w=page.w
    x,right=26,w-26
    bar(page,'Drive Disc' if m.disc else 'W-Engine',f'Slot {m.slot}' if m.disc else '')
    parts.box('.banner',20,46,w-40,178)
    if page.photo('.icon',110,138,160,164,-3.5,m.icon,(7,7,146,150),empty='—'):page.pins([(106,62)])
    left=212
    room=right-left
    meta='   '.join(t for t in (f'{m.rank}-Rank' if m.rank else '',str(m.spec or '')) if t) or ('Set' if m.disc else 'Equipment')
    parts.box('.facts',left-6,56,room+6,24)
    page.text(left,68,meta,14,page.quiet,F,room,part='.facts')
    found=parts.words('h2',m.name,34,page.red,C)
    if found:
        name,size,color,face=found
        while True:
            lines=wrapped(page,name,face,size,room)
            if size<=13 or len(lines)<=3 and len(lines)*size*1.05<=92:break
            size-=1
        for i,line in enumerate(lines):page.text(left,126+(i-(len(lines)-1)/2)*size*1.05,line,size,color,face,room,mark='h2')
    lv=f'Level {m.lv}' if m.lv is not None else 'Level —'
    found=parts.words('.level',lv,15,page.ink,C)
    if found:
        words,size,color,face=found
        parts.box('.level',left-4,178,104,36,lambda:page.paste(poster.stamp(words,*page.at(104,36),maker(face),str(color),-2,size,page.z),left-4,178),edge=css.Edge(2,'solid',rgba(page.ink)))
        if parts.own('.level',BOX):page.text(left+48,196,words,size,color,face,96,'mm')
        parts.wrote('.level',left+48,196,words,font(face,size*page.z),'mm')
    y=236
    page.rule(x,y,right-x,2)
    page.rule(x,y+4,right-x)
    y+=14
    if m.reference:
        page.text(x,y+9,'At level 60. This scan has no stats for it.',13,page.quiet,part='.note',width=right-x)
        y+=24
    if not m.metrics:
        page.text(x,y+12,'No saved stats',14,page.quiet,part='.note')
        y+=32
    for i,(title,value) in enumerate(m.metrics):
        # The main stat has a line of its own.
        main=not i
        wide=right-x if main or i%2 and i==len(m.metrics)-1 else (right-x-24)/2
        a=x if main or i%2 else x+wide+24
        b=y if main else y+38+(i-1)//2*32
        page.stat(a,b,wide,36 if main else 30,title.replace('Main • ',''),value,24 if main else 17)
    if m.metrics:y+=40+len(m.metrics)//2*32
    def paragraph(value,y):
        found=parts.words('.text',value,15,page.ink,F)
        if not found:return y
        value,size,color,face=found
        size=min(size,40)
        lit=parts.tone('.mark',page.red) or color
        lines=wrapped(page,value,face,size,right-x)
        step=23*size/15
        y+=(step-23)/2
        parts.box('.text',x-6,y-step/2-5,right-x+12,len(lines)*step+10)
        for line in lines:
            at=x
            for part in re.split(r'(\d+(?:\.\d+)?%|\?%?)',line):
                if not part:continue
                marked=part.endswith('%') or '?' in part
                wide=page.measure(part,size,face)
                page.text(at,y,part,size,lit if marked else color,face)
                if marked:parts.mark('.mark',at,y-step/2,wide,step)
                at+=wide
            y+=step
        return y
    targets=[]
    if m.disc:
        for i,value in m.bonuses:
            if not value:continue
            on=m.count>=i
            page.heading(x,y+6,right-x,f'{i} pieces','Active' if on else f'{i-m.count} more needed',16)
            y=paragraph(value,y+54)
        if not any(v for _,v in m.bonuses):y=paragraph(m.saved or 'No set information available.',y+28)
        foot=f'{m.count} equipped'
    else:
        sizes={'Saved':72}
        chosen=sum(sizes.get(o,40)+6 for o in m.options)
        page.heading(x,y+12,right-x-chosen-4,'Overclock' if m.levels else 'Effect',size=17)
        xx=right
        for option in reversed(m.options):
            wide=sizes.get(option,40)
            xx-=wide
            on=option==m.selected
            states=('on',) if on else ()
            parts.box('.choice',xx,y+9,wide,34,lambda:page.box(xx,y+9,wide,34,page.red if on else None,page.red if on else page.ink,1.5),page.red if on else None,0,css.Edge(2,'solid',rgba(page.red if on else page.ink)),states=states)
            page.text(xx+wide/2,y+26,option,17 if wide<50 else 15,'#ffffff' if on else page.ink,C,wide-6,'mm',part='.choice',states=states)
            targets.append((xx,y+9,wide,34,option))
            xx-=6
        value=m.levels.get(m.selected) or m.saved or 'No effect available.'
        y=paragraph(value,y+66)
        if '?' in value:
            page.text(x,y+6,'? is a number that is not known',13,page.quiet,part='.note')
            y+=22
        foot='Star '+m.equipped+' equipped' if m.equipped else 'Overclock unknown'
    y=round(y+6)
    page.rule(x,y,right-x)
    page.text(x,y+21,foot,13,page.quiet,part='.note')
    parts.box('.button',right-148,y+7,148,28)
    page.text(right-8*parts.own('.button',BOX),y+21,'‹  Back to build',14,page.red,C,148,'rm',part='.button')
    return y+46,targets

# Saved pictures

class Shared(Press):
    """What both kinds of saved picture have in common."""

    def __init__(self,build,w,h):
        from agent_scanner.ui.share_card import Gear
        super().__init__('.share',w,h,3)
        self.build=build
        self.gear=Gear()
        self.gear.read(build)
        build.drawn=self.parts

    def bounty(self,x,y,w):
        self.text(x,y,'Bounty',17,self.gold,C,w,'mm',part='.tag')
        self.text(x,y+36,worth(self.build),46,self.gold,C,w,'mm',part='.number')

    def facts(self,x,y,w):
        self.parts.box('.facts',x,y-8,w,62)
        self.cells(x,y,w,facts(self.build.record))

    def disc(self,i,x,y,w,h,tilt):
        key=SLOTS[i]
        one,gear=self.gear.items[key],self.gear
        main=gear.main(key)
        lines=[(80,20,one.name,14,self.ink,C,w-(150 if one.lv is not None else 90),'lm','.disc .name'),(80,48,main,19,self.red,C,w-92,'lm','.disc .main')]
        if one.lv is not None:lines.append((w-10,20,f'Level {one.lv}',12,self.quiet,F,58,'rm','.disc .note'))
        subs=gear.pairs(key,'random_stats')[:4]
        if not subs:lines.append((12,h/2+36,'No saved substats' if main else 'No saved stats',13,self.quiet,F,w-24,'lm','.disc .sub'))
        row=(h-84)/4
        for j,(name,value) in enumerate(subs):
            b=78+row*(j+.5)
            size=self.measure(value,15,F)
            lines+=[(12,b,name,13,self.quiet,F,w-36-size,'lm','.disc .sub'),(w-12,b,value,15,self.ink,F,70,'rm','.disc .sub')]
        return self.photo('.disc',x+w/2,y+h/2,w,h,tilt,one.icon,(8,8,62,62),lines,str(i+1))

    def finish(self):
        from agent_scanner.ui.share_card import SCALE
        self.parts.front('',0,0,self.w,self.h)
        return self.im.resize((self.w*SCALE,self.h*SCALE),LANCZOS)

def landscape(build):
    """The agent on the wall, and their gear pinned around the W-Engine."""
    count=len(attributes(build.record))
    rows=max(4,-(-count//3))
    down=(rows-4)*34
    page=Shared(build,1320,840+down)
    parts,gear=page.parts,page.gear
    page.backdrop(build,0,0,620,page.h,.34,.3,.5)
    page.word(22,126,400)
    parts.back('.portrait',0,0,440,page.h)
    page.figure(build,-20,0,480,660+down,(240,118),620+down*.5,(520+down,645+down))
    parts.front('.portrait',0,0,440,page.h)
    page.name(build,216,586+down,390,88)
    page.bounty(216,660+down,390)
    page.facts(40,764+down,352)
    page.sheet(444,-20,900,page.h+40,'l')
    x,w=476,820
    page.heading(x,18,w,'Stats',size=20)
    wide=(w-48)/3
    for i,(name,value) in enumerate(gear.stats):page.stat(x+i%3*(wide+24),56+i//3*34,wide,32,name,value,18)
    page.heading(x,206+down,w,'W-Engine and Drive Discs',gear.sets,20)
    top=254+down
    discs=[(x+side*(w-302),top+row*193) for side,row in ((0,0),(0,1),(0,2),(1,2),(1,1),(1,0))]
    cx,cy=x+w/2,top+282
    hub=cx,cy-122
    page.wires(hub,[(a+151,b+5) for a,b in discs])
    pinned=[]
    for i,(a,b) in enumerate(discs):
        if page.disc(i,a,b,302,180,TILTS[i]*.4):pinned.append((a+151,b+5))
    one=gear.items['engine']
    lines=[(95,196,one.name,16,page.ink,C,176,'mm','.engine .name'),(95,217,f'Level {one.lv}' if one.lv is not None else 'W-Engine',12,page.quiet,F,176,'mm','.engine .note')]
    lines+=[(95,240+i*21,s,16,page.red,C,176,'mm','.engine .main') for i,s in enumerate(gear.engine_stats())]
    if page.photo('.engine',cx,cy,190,274,1.2,one.icon,(9,9,172,172),lines):pinned.append((cx,cy-130))
    page.pins(pinned)
    return page.finish()

def portrait(build):
    """A tall picture for a phone: the agent beside their stats, and their gear below."""
    count=len(attributes(build.record))
    down=max(0,count-10)*30
    page=Shared(build,880,1172+down)
    parts,gear=page.parts,page.gear
    page.backdrop(build,0,0,880,640+down,.3,.3,.5)
    page.word(24,192,832)
    parts.back('.portrait',0,0,460,620+down)
    page.figure(build,-20,0,500,610+down,(246,136),620+down*.6,(410+down,545+down))
    parts.front('.portrait',0,0,460,620+down)
    page.name(build,226,482+down,400,88)
    page.bounty(226,556+down,410)
    page.sheet(474,218,420,440+down,'tl',7)
    parts.box('.facts',500,232,356,58)
    page.cells(500,236,356,facts(build.record),True)
    page.heading(500,294,356,'Stats',size=20)
    for i,(name,value) in enumerate(gear.stats):page.stat(500,330+i*30,356,28,name,value,17)
    top=640+down

    page.sheet(-12,top,904,page.h-top+20,'t',11)
    page.heading(24,top+20,832,'W-Engine and Drive Discs',gear.sets,20)
    one=gear.items['engine']
    lines=[(104,32,one.name,21,page.ink,C,560,'lm','.engine .name'),(104,62,'    '.join(gear.engine_stats()),18,page.red,C,700,'lm','.engine .main')]
    if one.lv is not None:lines.append((816,32,f'Level {one.lv}',13,page.quiet,F,110,'rm','.engine .note'))
    page.photo('.engine',440,top+108,832,92,-.4,one.icon,(8,8,76,76),lines)
    for i in range(6):page.disc(i,24+i%3*280,top+166+i//3*180,272,172,TILTS[i]*.35)
    return page.finish()

LAYOUTS={'landscape':landscape,'portrait':portrait}
