"""The Stage's builds, what they open, and their saved pictures: the agent on their planet, beside see-through panels with their gear."""
import re
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import boxes, css, portraits, space, theme
from agent_scanner.ui.agent_sheet import SKILLS, attributes
from agent_scanner.ui.formatting import SLOTS, describe, display, label
from agent_scanner.ui.olive_build import headline
from agent_scanner.ui.planet import make
from agent_scanner.ui.planet_pages import round_face, tinted
from agent_scanner.ui.sections import BOX, Sections
from agent_scanner.ui.typography import S, T
from agent_scanner.ui.wanted_build import Press, sets_of, wrapped

LANCZOS=Image.Resampling.LANCZOS

def rgba(color):return css.color(str(color))

def see_through(name,usual):
    """A color by name that may let some of the sky through, as text."""
    return '#%02x%02x%02x%02x'%(theme.clear(name) or rgba(usual))

@lru_cache(6)
def night(version,size,k,edge,z):
    """The sky behind a card, at half its size. edge is where the planet begins."""
    small=size[0]//2,size[1]//2
    colors=[rgba(theme.token(name))[:3] for name in space.COLORS]
    return space.sky(small,colors,theme.mode,place=(k/2,edge/2,z/2)).resize(size,Image.Resampling.BICUBIC)

def standing(build):
    """The agent as a space.Figure, and their shadow. None for a picture that cannot stand on anything."""
    im,key=build.figure,''
    if im is None or not portraits.standing(im):return None,None
    large=getattr(build.records.assets,'large',None)
    if large:
        full,key=large(build.name)
        im=full or im
    figure=space.figure_of(im,key)
    if figure is None:return None,None
    name=space.name_of(figure,theme.mode)
    # The dashboard has just shown the same one.
    return figure,getattr(build.layout,'floors',{}).get(name) or space.saved(name) or make(name,figure,theme.mode)

class Card(Press):
    """Draws the cards, in their own units. floor is (x, y, size) of where the agent stands, if they do."""

    def __init__(self,root,w,h,z,floor=None):
        self.root,self.w,self.h,self.z,self.floor=root,w,h,z,floor
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=theme.palette('The Stage',theme.mode)
        self.ink,self.quiet,self.rules=self.fg,self.muted,theme.solid(rgba(see_through('--edge',self.line)),self.card)
        self.glass,self.edge,self.well=(see_through(n,c) for n,c in (('--glass',self.card),('--edge',self.line),('--well',self.bg)))
        self.rim=theme.token('--rim')
        size=self.at(w,h)
        window=theme.look('.window')
        # Without an agent there is only sky, so the words along the bottom can be read.
        x,y,s=floor or (w/2,h*1.2+150,1)
        if window.get('--pattern')=='space' and not window.get('layers'):self.im=night(theme.version,size,s*z,(y-(space.FLOOR-space.HORIZON)*s)*z,z).copy()
        else:self.im=(theme.wall(size,self.bg) or Image.new('RGB',size,str(self.bg))).copy()
        self.d=theme.Ink(self.im)
        self.parts=Sections(root,self.im,z,theme.edges(True))
        self.parts.back('',0,0,w,h,fill=self.bg,edge=self.line)

    def text(self,x,y,value,size=14,color=None,face=S,width=None,anchor='lm',part=None,case='none',states=(),on=None,mark=None):
        return super().text(x,y,value,size,color,face,width,anchor,part,case,states,on,mark)

    def round(self,part,x,y,w,h,r=18,fill=None,edge=None,line=1,states=()):
        """A see-through box with round corners. Returns whether the part is shown."""
        fill,edge=fill or self.glass,edge or self.edge
        side=css.Edge(line,'solid',rgba(edge))
        look=css.Look({'fill':rgba(fill),'border-radius':r,**{'border-'+s:side for s in css.AROUND}})
        def draw():self.parts.paint(look,x,y,w,h)
        if not part or self.parts.part(part) not in css.PART:
            draw()
            return True
        return self.parts.box(part,x,y,w,h,draw,fill,r,side,states=states)

    def pill(self,x,y,w,h,title,solid=False,color=None,size=15,part='.button',states=(),on=False):
        """A button with round ends."""
        back=theme.token('--go') if solid else str(self.accent) if on else self.well
        ink=theme.Fixed(theme.token('--on-go')) if solid else self.bg if on else color or self.fg
        self.round(part,x,y,w,h,h/2,back,back if solid or on else '#%02x%02x%02x'%rgba(color)[:3] if color else self.edge,states=states)
        self.text(x+w/2,y+h/2,title,size,ink,S,w-12,'mm',part=part,states=states)

    def heading(self,x,y,w,title,note='',size=18):
        self.parts.box('h3',x,y,w,26)
        dx=8*self.parts.own('h3',BOX)
        used=self.text(x+dx,y+13,title,size,self.accent,S,w*.7,part='h3')
        if note:self.text(x+w-dx,y+14,note,13,self.quiet,T,w-used-24,'rm',part='.note')

    def stat(self,x,y,w,h,name,value,size=17,line=True):
        """A name and a number, over a thin line."""
        self.parts.box('.stat',x,y,w,h)
        dx=8*self.parts.own('.stat',BOX)
        look=self.parts.look('.stat .value')
        room=self.measure(value,look.font_size or size,S)
        self.text(x+dx,y+h/2,name,14,self.quiet,T,w-room-14-2*dx,part='.stat .name')
        self.text(x+w-dx,y+h/2,value,size,self.fg,S,w*.6,'rm',part='.stat .value')
        if line:self.rule(x,y+h-.5,w,.8)

    def cross(self,x,y,part=None):
        """The button that closes a card, around a middle."""
        self.round(None,x-17,y-17,34,34,17,self.well)
        color=self.parts.look(part).color if part else None
        for dy in (-5,5):self.d.line(self.at(x-5,y-dy,x+5,y+dy),theme.solid(color) if color else self.fg,round(1.8*self.z))

    def icon(self,im,x,y,r,part='.icon',empty='—',gold=False):
        """A round picture of an item, around a middle."""
        if not self.round(part,x-r,y-r,2*r,2*r,r,self.well,str(self.accent) if gold else self.edge,1.5 if gold else 1):return
        if im is None:
            self.text(x,y,empty,r*.6,self.quiet,S,r*1.5,'mm')
            return
        art=ImageOps.contain(im.convert('RGBA'),self.at(r*1.62,r*1.62),LANCZOS)
        self.paste(art,x-art.width/2/self.z,y-art.height/2/self.z)

    def pips(self,right,y,count,step=18,part='.facts',total=6):
        """Diamonds filled up to a count."""
        size=self.at(step*total+4,step+4)
        mask=Image.new('L',size)
        pen=ImageDraw.Draw(mask)
        for i in range(total):
            x,y0,r=(2+step*(i+.5))*self.z,size[1]/2,step/2*self.z-1
            def diamond(r,v):pen.polygon((x-r,y0,x,y0-r,x+r,y0,x,y0+r),v)
            diamond(r,255)
            if i>=count:diamond(r-1.6*self.z,0)
        color=self.parts.look(part).color
        self.paste(tinted(rgba(theme.solid(color) if color else self.accent),mask),right-step*total-4,y-step/2-2)

    def facts(self,x,y,w,rec,step=30,size=15):
        """Level, Mindscape and strength, one under the other."""
        self.parts.box('.facts',x-8,y-4,w+16,step*(1+('potential_vision' in rec))+8)
        for i,(title,key) in enumerate((('Mindscape','mindscapes'),('Strength','potential_vision'))):
            if i and key not in rec:continue
            value=rec.get(key)
            self.text(x,y+step*(i+.5),title,size,self.quiet,T,w-120,part='.facts')
            if type(value) is int:self.pips(x+w,y+step*(i+.5),max(0,min(6,value)))
            else:self.text(x+w,y+step*(i+.5),describe(key,value),size,self.fg,S,110,'rm',part='.facts')

    def mindscape(self,build,x,y,w,h,share,right=.12):
        """The agent's Mindscape art in the sky. It fades out on every side but the top."""
        if not self.parts.back('.banner',x,y,w,h) or not build.banner:return
        low=ck.key(build.name) in ('miyabi','hoshimi_miyabi')
        art=ImageOps.fit(build.banner.convert('RGBA'),self.at(w,h),LANCZOS,centering=(.5,.48 if low else .23))
        across=Image.linear_gradient('L').rotate(90).resize(art.size)
        up=Image.linear_gradient('L').rotate(180).resize(art.size)
        def soft(v,part):
            t=min(1,v/255/part)
            return t*t*(3-2*t)
        mask=ImageChops.multiply(across.point(lambda v:round(255*soft(v,.45)*soft(255-v,right))),up.point(lambda v:round(255*soft(v,.7))))
        mask=ImageChops.multiply(mask,art.getchannel('A')).point(lambda v:round(v*share))
        self.im.paste(art.convert('RGB'),self.at(x,y),mask)
        self.parts.front('.banner',x,y,w,h)

    def stand(self,build,limit=430,photo=None):
        """The agent on the planet, with their shadow and reflection. photo is where a picture with a background of its own goes."""
        x,y,s=self.floor
        cx,k=x*self.z,s*self.z
        figure,floor=standing(build)
        # Wings go behind what is beside them.
        if figure and figure.wings:limit=min(700,limit*1.45)
        small=min(1,limit/(figure.place.w*s)) if figure else 1
        glow=space.light(round(540*k),round(660*k),rgba(self.rim) if theme.mode else (255,255,255),.26 if theme.mode else .7)
        self.im.paste(glow,(round(cx-glow.width/2),round((y-314*s)*self.z-glow.height/2)),glow)
        for which in range(3):
            ring=space.ring(self.im.size,cx,(y-4*s)*self.z,k*.62,which,rgba(self.rim),glow=8 if which==2 else 0)
            if ring:self.im.paste(ring[0],ring[1:],ring[0])
        if figure:
            k*=small
            size=round(space.WIDE*k),round((space.TALL-space.TOP)*k)
            left,top=round(cx-space.MIDDLE*k),round(y*self.z+(space.TOP-space.FLOOR)*k)
            if floor:
                shade=space.tinted((4,6,30) if theme.mode else (48,56,128),space.np.asarray(floor.shadow.resize(size,Image.Resampling.BILINEAR),space.np.float32))
                self.im.paste(shade,(left,top),shade)
                mirror=floor.reflection.resize(size,Image.Resampling.BILINEAR)
                self.im.paste(mirror,(left,top),mirror)
            p=figure.place
            art=figure.im.resize((max(1,round(p.w*k)),max(1,round(p.h*k))),LANCZOS)
            self.im.paste(art,(round(cx+(p.x-space.MIDDLE)*k),round(y*self.z+(p.y-space.FLOOR)*k)),art)
        elif build.figure is not None:
            a,b,u,v=photo
            art=ImageOps.fit(build.figure.convert('RGBA'),self.at(u,v),LANCZOS,centering=build.pick_center((.5,.25)))
            art.putalpha(Image.composite(art.getchannel('A'),Image.new('L',art.size),boxes.mask(*art.size,round(18*self.z))))
            self.paste(art,a,b)

    def outline(self):
        """A thin line around the whole card."""
        self.parts.front('',0,0,self.w,self.h,lambda:self.round(None,0,0,self.w,self.h,1,'#00000000',self.edge))

    def dusk(self,h,w=None):
        """Darker along the bottom, so words there can be read."""
        low=space.fade(round((w or self.w)*self.z),round(h*self.z),rgba(self.bg))
        self.im.paste(low,(0,self.im.height-low.height),low)

    def orbits(self,cx,cy,rings):
        """Thin ellipses around the W-Engine, where the discs go around."""
        color=self.tone('.lines',self.rim)
        if not color:return
        rx,ry=(max(v) for v in zip(*rings))
        self.parts.mark('.lines',cx-rx,cy-ry,2*rx,2*ry)
        size=self.at(2*rx+20,2*ry+20)
        mask=Image.new('L',size)
        pen=ImageDraw.Draw(mask)
        for i,(a,b) in enumerate(rings):
            pen.ellipse((size[0]/2-a*self.z,size[1]/2-b*self.z,size[0]/2+a*self.z,size[1]/2+b*self.z),None,(90,150)[i%2],round(1.3*self.z))
        soft=mask.filter(ImageFilter.GaussianBlur(4*self.z))
        for layer in (soft,mask):self.paste(tinted(rgba(color),layer),cx-rx-10,cy-ry-10)

# The build

def paint(build):
    """The card. Its click areas are where every other style has them."""
    split=build.split=352
    page=Card('.build',880,840,build.dense,(178,646,.86))
    parts=build.parts=page.parts
    rec=build.record
    x,w=split+20,488
    page.mindscape(build,470,0,410,250,.8)
    parts.back('.portrait',0,0,split,840)
    page.stand(build,410,(28,60,300,560))
    page.dusk(150)
    parts.front('.portrait',0,0,split,840)
    # Who it is
    parts.box('.title',x-8,14,420,78)
    page.text(x,44,ck.display(build.name),46,page.fg,S,400,part='h2')
    page.text(x,80,'Level '+describe('level',rec.get('level')),17,page.accent,S,200,part='.facts')
    page.facts(x,98,206,rec,26)
    page.cross(850,29)
    build.actions=[]
    if build.can_review:
        page.pill(740,108,120,36,'Review',color=theme.Fixed(theme.token('--warn')))
        build.actions.append((740,108,120,36,'review'))
    # What the portrait shows, and the button that changes it.
    name,state=build.caption()
    parts.box('.caption',16,716,split-40,48)
    page.text(24,730,name,15,page.fg,S,split-160,part='.caption')
    page.text(24,751,state,13,page.muted,T,split-160,part='.caption')
    page.pill(split-118,723,92,34,'Done' if build.picking else 'Change',size=14,on=build.picking)
    build.actions.append((16,716,split-32,48,('art','close' if build.picking else 'open')))
    a=24
    for i,(key,title,wide) in enumerate([('save','Save image',178)]+([('update','Update',112)] if build.can_update else [])):
        page.pill(a,780,wide,42,title,not i,size=16)
        build.actions.append((a,780,wide,42,key))
        a+=wide+12
    build.targets=[]
    top=168
    if build.picking:
        page.round(None,split+4,top,508,660)
        build.opened=picker=Sections('.picker',page.im,page.z,theme.edges(True))
        picker.back('',split+8,top+4,500,652,fill=page.glass)
        picker.front('',split+8,top+4,500,652)
        page.parts=picker
        page.heading(x+4,top+12,w-12,'Choose art','Shown in the app and saved images')
        solid=theme.solid(rgba(page.glass),theme.token('--dusk'))
        build.actions+=build.draw_cards(page.im,page.z,x,top+50,w-12,596,picker,dict(back=solid,strip=theme.solid(rgba(page.well),solid),fg=page.fg,muted=page.muted,edge=page.accent,
            on=page.bg,line=theme.solid(rgba(page.edge),solid),radius=14,name=S,note=T))
        page.parts=parts
        page.outline()
        return page.im
    page.round(None,split+4,top,508,270)
    page.heading(x,top+14,w-16,'Stats','Stats + Skills  ›')
    stats=rec.get('stats') or {}
    wide=(w-16-36)/2
    shown=headline(stats)
    for j,k in enumerate(shown):page.stat(x+j%2*(wide+36),top+54+j//2*66,wide,54,label(k),display(k,stats.get(k)),21,j//2<(len(shown)-1)//2)
    page.round(None,split+4,top+282,508,378)
    gear=rec.get('equipment') or {}
    page.heading(x,top+290,w-16,'Drive Discs',sets_of(gear) or 'Gear  ›')
    cx,cy=x+w/2,655
    spots=[(cx+col*w//3,cy+row*110) for col,row in ((-1,-1),(-1,0),(-1,1),(1,1),(1,0),(1,-1))]
    build.targets=[(cx,cy,'engine'),*((a,b,k) for (a,b),k in zip(spots,SLOTS))]
    page.orbits(cx,cy+2,((230,150),(162,80)))
    from agent_scanner.ui.equipment_view import Item
    for i,(k,(a,b)) in enumerate(zip(SLOTS,spots)):
        item=gear.get(k) or {}
        stat=next(iter(item.get('base_stats') or []),{}) or {}
        value=(str(stat.get('name',''))+' '+describe('',stat)).strip() or ('Empty' if item.get('status')=='missing' else '—')
        b-=10
        if not parts.box('.disc',a-66,b-38,132,92):continue
        page.icon(Item(build,k).icon,a,b,35)
        page.round(None,a-39,b-37,21,21,10.5,str(page.accent),str(page.accent))
        page.text(a-28.5,b-26.5,i+1,12,page.bg,S,18,'mm',part='.disc .number')
        page.text(a,b+47,value,14,page.fg,S,140,'mm',part='.disc .main')
    engine=Item(build,'engine')
    if parts.box('.engine',cx-71,cy-71,142,142):
        glow=space.light(*page.at(230,230),rgba(page.accent),.3)
        page.paste(glow,cx-115,cy-135)
        page.icon(engine.icon,cx,cy-20,56,gold=True)
        page.text(cx,cy+51,engine.name,15,page.fg,S,176,'mm',part='.engine .name')
        page.text(cx,cy+70,f'Level {engine.lv}' if engine.lv is not None else 'W-Engine',13,page.muted,T,130,'mm',part='.engine .note')
    page.outline()
    return page.im

# What a build opens

def stats(build):
    """Stats and skills. Returns the picture and the Sections that drew it."""
    rec=build.record
    values=attributes(rec)
    raw=rec.get('skills') or {}
    skills=[(label(k),describe(k,raw.get(k))) for k in SKILLS]
    shift=max(0,len(values)-12)*38
    w,h=640,784+shift
    page=Card('.detail',w,h,2)
    parts=page.parts
    parts.box('.bar',0,0,w,44)
    page.text(26,26,'Stats + Skills',15,page.quiet,S,300,part='.bar')
    page.cross(w-28,28,'.bar')
    parts.box('.banner',20,46,w-40,148)
    photo=build.records.assets.source(build.name) or build.figure
    if photo is not None and parts.box('.icon',26,54,128,128):
        glow=space.light(*page.at(210,210),rgba(page.accent),.4)
        page.paste(glow,-15,13)
        page.paste(round_face(photo,round(128*page.z),3*page.z,rgba(theme.token('--face') or page.card),rgba(page.accent)),26,54)
    page.text(180,88,ck.display(build.name),46,page.fg,S,430,part='h2')
    page.text(180,125,'Level '+describe('level',rec.get('level')),17,page.accent,S,200,part='.level')
    page.facts(180,138,270,rec,25)
    top,tall=204,h-204-56
    page.round('.panel',20,top,366,tall)
    page.heading(38,top+10,330,'Stats')
    step=min(38,(tall-52)/max(1,len(values)))
    for i,(k,v) in enumerate(values):page.stat(38,top+42+i*step,330,step,k,v,17,i<len(values)-1)
    page.round('.panel',398,top,222,tall)
    page.heading(416,top+10,186,'Skills')
    step=(tall-58)/len(skills)
    for i,(k,v) in enumerate(skills):
        y=top+44+i*step
        parts.box('.skill',410,y,198,step-6)
        page.text(416,y+step/2-12,k,14,page.quiet,T,140,part='.skill .name')
        page.text(602,y+step/2-12,v,21,page.fg,S,40,'rm',part='.skill .value')
        count=min(16,int(v)) if v.isdecimal() else 0
        color=parts.tone('.steps',page.accent)
        if color:
            # A line that fills up, as skills go up to 16.
            parts.mark('.steps',416,y+step/2+6,186,10)
            page.round(None,416,y+step/2+8,186,5,2.5,page.edge,'#00000000',0)
            if count:page.round(None,416,y+step/2+8,186*count/16,5,2.5,str(color),str(color),0)
    page.pill(20,h-44,112,32,'Details  ›',size=14)
    page.pill(w-170,h-44,150,32,'‹  Back to build',size=14)
    page.outline()
    return page.im,parts

def item(m,tall=0):
    """A W-Engine or Drive Disc. Returns the picture, what can be clicked, and the Sections that drew it."""
    # Drawn once to find out how long it is.
    if not tall:tall=written(Card('.detail',580,40,1),m)[0]
    page=Card('.detail',580,tall,2)
    end,targets=written(page,m)
    page.outline()
    return page.im,targets,page.parts

def written(page,m):
    """Everything on an item's sheet. Returns how tall it is, and what can be clicked."""
    parts,w=page.parts,page.w
    x,right=40,w-40
    parts.box('.bar',0,0,w,44)
    page.text(26,26,f'Drive Disc, slot {m.slot}' if m.disc else 'W-Engine',15,page.quiet,S,300,part='.bar')
    page.cross(w-27,26,'.bar')
    parts.box('.banner',20,46,w-40,174)
    # On a ring of light, like the agent.
    if parts.box('.icon',34,54,148,160):
        for rx,ry,solid,line in ((74,17,.4,1),(54,12,1,1.8)):
            layer=Image.new('L',page.at(190,60))
            a,b=layer.width/2,layer.height/2
            ImageDraw.Draw(layer).ellipse((a-rx*page.z,b-ry*page.z,a+rx*page.z,b+ry*page.z),None,round(255*solid),max(1,round(line*page.z)))
            if solid==1:page.paste(tinted(rgba(page.rim),layer.filter(ImageFilter.GaussianBlur(5*page.z))),13,162)
            page.paste(tinted(rgba(page.rim),layer),13,162)
        glow=space.light(*page.at(230,230),rgba(page.accent),.34)
        page.paste(glow,-7,8)
        if m.icon is not None:
            art=ImageOps.contain(m.icon.convert('RGBA'),page.at(132,132),LANCZOS)
            page.paste(art,108-art.width/2/page.z,186-art.height/page.z)
        else:page.text(108,120,'—',40,page.quiet,S,60,'mm')
    left=212
    room=w-26-left
    meta='   '.join(t for t in (f'{m.rank}-Rank' if m.rank else '',str(m.spec or '')) if t) or ('Set' if m.disc else 'Equipment')
    parts.box('.facts',left-6,62,room+6,24)
    page.text(left,74,meta,15,page.accent,S,room,part='.facts')
    found=parts.words('h2',m.name,32,page.fg,S)
    if found:
        name,size,color,face=found
        while True:
            lines=wrapped(page,name,face,size,room)
            if size<=13 or len(lines)<=2 and len(lines)*size*1.15<=84:break
            size-=1
        for i,line in enumerate(lines):page.text(left,124+(i-(len(lines)-1)/2)*size*1.15,line,size,color,face,room,mark='h2')
    page.pill(left,170,100,32,f'Level {m.lv}' if m.lv is not None else 'Level —',size=15,part='.level')
    # Panels are drawn before what is on them, so their heights come first.
    count=len(m.metrics)
    y=232
    high=(26 if m.reference else 0)+(44+(count)//2*36 if count else 34)+18
    page.round('.panel',20,y,w-40,high)
    y+=9
    if m.reference:
        page.text(x,y+12,'At level 60. This scan has no stats for it.',13,page.quiet,T,part='.note',width=right-x)
        y+=26
    if not count:page.text(x,y+17,'No saved stats',14,page.quiet,T,part='.note')
    for i,(title,value) in enumerate(m.metrics):
        # The main stat has a line of its own.
        main=not i
        wide=right-x if main or i%2 and i==count-1 else (right-x-32)/2
        a=x if main or i%2 else x+wide+32
        b=y if main else y+44+(i-1)//2*36
        page.stat(a,b,wide,44 if main else 36,title.replace('Main • ',''),value,23 if main else 16,(i+1)//2<count//2)
    y=232+high+12
    found=parts.words('.text','',15,page.fg,T)
    size,color,face=(min(found[1],40),*found[2:]) if found else (15,page.fg,T)
    lit=parts.tone('.mark',page.accent) or color
    step=23*size/15
    def lines_of(value):return wrapped(page,parts.words('.text',value,15,page.fg,T)[0],face,size,right-x) if found else []
    def paragraph(lines,y):
        y+=(step-23)/2
        if lines:parts.box('.text',x-6,y-step/2-5,right-x+12,len(lines)*step+10)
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
    targets=[]
    if m.disc:
        sections=[(f'{i} pieces','Active' if m.count>=i else f'{i-m.count} more needed',lines_of(v)) for i,v in m.bonuses if v] or [('Set bonuses','',lines_of(m.saved or 'No set information available.'))]
        for title,note,lines in sections:
            high=48+len(lines)*step+12
            page.round('.panel',20,y,w-40,high)
            page.heading(x,y+10,right-x,title,note,17)
            paragraph(lines,y+58)
            y+=high+10
        foot=f'{m.count} equipped'
    else:
        sizes={'Saved':72}
        value=m.levels.get(m.selected) or m.saved or 'No effect available.'
        lines=lines_of(value)
        unknown='?' in value
        high=60+len(lines)*step+12+22*unknown
        page.round('.panel',20,y,w-40,high)
        page.heading(x,y+16,right-x-sum(sizes.get(o,36)+6 for o in m.options)-4,'Overclock' if m.levels else 'Effect',size=17)
        xx=right+4
        for option in reversed(m.options):
            wide=sizes.get(option,36)
            xx-=wide
            on=option==m.selected
            page.pill(xx,y+12,wide,34,option,size=15,part='.choice',states=('on',) if on else (),on=on)
            targets.append((xx,y+12,wide,34,option))
            xx-=6
        paragraph(lines,y+70)
        if unknown:page.text(x,y+high-20,'? is a number that is not known',13,page.quiet,T,part='.note')
        y+=high+10
        foot='Star '+m.equipped+' equipped' if m.equipped else 'Overclock unknown'
    y=round(y)
    page.text(26,y+20,foot,14,page.quiet,T,part='.note')
    page.pill(w-170,y+4,150,32,'‹  Back to build',size=14)
    return y+46,targets

# Saved pictures

class Shared(Card):
    """What both kinds of saved picture have in common."""

    def __init__(self,build,w,h,floor):
        from agent_scanner.ui.share_card import Gear
        super().__init__('.share',w,h,3,floor)
        self.build=build
        self.gear=Gear()
        self.gear.read(build)
        build.drawn=self.parts

    def who(self,x,y,w):
        """The agent's name, with what makes them stronger on the right."""
        rec=self.build.record
        self.parts.box('.title',x-8,y-34,w*.6,80)
        self.text(x,y,ck.display(self.build.name),54,self.fg,S,w*.58,part='h2')
        self.text(x,y+42,'Level '+describe('level',rec.get('level')),19,self.accent,S,200,part='.facts')
        self.facts(x+w-236,y-12,236,rec,32,16)

    def engine(self,x,y,w,h):
        one=self.gear.items['engine']
        if not self.round('.engine',x,y,w,h):return
        self.icon(one.icon,x+h/2+4,y+h/2,h/2-10,gold=True)
        left=x+h+16
        level=f'Level {one.lv}' if one.lv is not None else 'W-Engine'
        self.text(left,y+h*.33,one.name,21,self.fg,S,w-h-130,part='.engine .name')
        self.text(x+w-20,y+h*.33,level,14,self.quiet,T,90,'rm',part='.engine .note')
        self.text(left,y+h*.68,'     '.join(self.gear.engine_stats()),18,self.accent,S,w-h-40,part='.engine .main')

    def disc(self,i,x,y,w,h):
        key=SLOTS[i]
        one,gear=self.gear.items[key],self.gear
        if not self.round('.disc',x,y,w,h):return
        self.icon(one.icon,x+42,y+40,29)
        main=gear.main(key)
        level=f'Level {one.lv}' if one.lv is not None else ''
        self.text(x+82,y+26,one.name,14,self.quiet,S,w-98-(60 if level else 0),part='.disc .name')
        if level:self.text(x+w-16,y+26,level,12,self.quiet,T,58,'rm',part='.disc .note')
        self.text(x+82,y+51,main,19,self.accent,S,w-98,part='.disc .main')
        self.rule(x+16,y+77,w-32,.8)
        subs=gear.pairs(key,'random_stats')[:4]
        if not subs:self.text(x+16,y+h/2+38,'No saved substats' if main else 'No saved stats',14,self.quiet,T,w-32,part='.disc .sub')
        row=(h-90)/4
        for j,(name,value) in enumerate(subs):
            b=y+82+row*(j+.5)
            size=self.measure(value,15,S)
            self.text(x+16,b,name,14,self.quiet,T,w-44-size,part='.disc .sub')
            self.text(x+w-16,b,value,15,self.fg,S,80,'rm',part='.disc .sub')

    def finish(self):
        from agent_scanner.ui.share_card import SCALE
        self.parts.front('',0,0,self.w,self.h)
        return self.im.resize((self.w*SCALE,self.h*SCALE),LANCZOS)

def landscape(build):
    """The agent on their planet, and everything they have beside them."""
    count=len(attributes(build.record))
    rows=max(4,-(-count//3))
    down=(rows-4)*34
    page=Shared(build,1320,840+down,(250,742+down*.6,1.02))
    parts,gear=page.parts,page.gear
    page.mindscape(build,690,0,420,250,.7,.35)
    parts.back('.portrait',0,0,484,page.h)
    page.stand(build,560,(40,60,420,690+down))
    parts.front('.portrait',0,0,484,page.h)
    x,w=496,800
    page.who(x+8,50,w-16)
    y=126
    page.round(None,x,y,w,46+rows*34)
    page.heading(x+20,y+8,w-40,'Stats')
    wide=(w-40-56)/3
    for i,(name,value) in enumerate(gear.stats):page.stat(x+20+i%3*(wide+28),y+36+i//3*34,wide,34,name,value,16,i//3<(len(gear.stats)-1)//3)
    y+=46+rows*34+12
    page.engine(x,y,w,86)
    y+=96
    page.heading(x+12,y,w-24,'Drive Discs',gear.sets)
    y+=32
    tall=(page.h-22-y-12)/2
    wide=(w-24)/3
    for i in range(6):page.disc(i,x+i%3*(wide+12),y+i//3*(tall+12),wide,tall)
    return page.finish()

def portrait(build):
    """A tall picture for a phone: the agent beside their stats, and their gear below."""
    count=len(attributes(build.record))
    down=max(0,count-10)*32
    page=Shared(build,880,1192+down,(226,606+down*.7,.86+down*.0005))
    parts,gear=page.parts,page.gear
    page.mindscape(build,520,0,360,240,.42)
    parts.back('.portrait',0,0,440,660+down)
    page.stand(build,450,(28,40,400,600+down))
    page.dusk(620)
    parts.front('.portrait',0,0,440,660+down)
    x,w=456,400
    rec=build.record
    page.text(x+8,60,ck.display(build.name),54,page.fg,S,w-16,part='h2')
    page.text(x+8,104,'Level '+describe('level',rec.get('level')),19,page.accent,S,200,part='.facts')
    page.facts(x+8,126,w-16,rec,32,16)
    top=206
    page.round(None,x,top,w,56+max(10,count)*36-max(0,count-10)*4)
    page.heading(x+20,top+10,w-40,'Stats')
    step=min(36,(max(10,count)*36-max(0,count-10)*4)/max(1,count))
    for i,(name,value) in enumerate(gear.stats):page.stat(x+20,top+44+i*step,w-40,step,name,value,17,i<len(gear.stats)-1)
    y=page.h-550
    page.engine(24,y,832,88)
    page.heading(36,y+98,808,'Drive Discs',gear.sets)
    y+=130
    wide,tall=(832-24)/3,193
    for i in range(6):page.disc(i,24+i%3*(wide+12),y+i//3*(tall+12),wide,tall)
    return page.finish()

LAYOUTS={'landscape':landscape,'portrait':portrait}
