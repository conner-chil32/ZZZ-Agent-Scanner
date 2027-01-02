"""Dashboard pieces that put one agent on stage: wanted posters, a row of slots, and photos on threads."""
import random
import zlib

from PIL import Image, ImageDraw, ImageFilter

from agent_scanner.gamedata import agent_catalog, character_keys as ck
from agent_scanner.ui import lettering, portraits, scenery, theme
from agent_scanner.ui.formatting import SLOTS

# Lists that stand around the portrait, and portraits drawn over the list.
AROUND=('wings','slats','photos')
ON_STAGE=('wanted','stage','hung')

def steady(name,low,high):
    """A number that looks random, but is always the same for a name."""
    return random.Random(zlib.crc32(name.encode())).uniform(low,high)

def seen(color):return str(theme.solid(color))

class Showcase:
    """Part of Layout. Everything here is sized for a window of 1310 by 820, and scaled from there."""

    def sheet_of(self,part,*states):
        """A part's look, the color of its words, and its font for pictures."""
        look=theme.look(part,*states)
        return look,seen(look.color),lettering.face_of(look)

    def star(self):
        """Who is on stage."""
        return self.active if self.live and self.active else self.shown

    def behind(self,places):
        """What goes behind the list."""
        kind=theme.look('.poster').get('--layout')
        if 'poster' not in places:return
        if kind=='stage':self.stage_back(*places['poster'],self.below(places))
        elif kind=='hung':self.mural(places)

    def in_front(self,places):
        {'wanted':self.wanted,'stage':self.stage,'hung':self.hung}[theme.look('.poster').get('--layout')](places)

    def below(self,places):
        """The row of slots under a portrait, or None."""
        if theme.look('.roster').get('--layout')!='slats' or 'poster' not in places:return None
        x,y,w,h=places['poster']
        a,b,u,v=places['roster']
        return (a,b,u,v) if b>=y+h-1 and a<x+w and a+u>x else None

    def whole(self,name):
        """(figure, place of its head), or None."""
        im=self.figure(name)
        return (im,portraits.spot(self.a.records.assets,name,im)) if im is not None else None

    def figure_piece(self,name,x,y,w,h,body,head,over=0,bare=0,soft=None,**more):
        """An agent with their head at a place in this space. Ears and hats may reach over the top of it."""
        found=self.whole(name)
        if not found or min(w,h)<20:return
        im,spot=found
        # Wings may not fit, and should not end in a straight line.
        if 'side' not in more and portraits.winged(im):more.update(side=round(w*.1),far=round(w*.1))
        over=int(max(0,min(over,y)))
        more.update(bare=round(bare*h/(h+over),3),soft=soft and tuple(v+over for v in soft))
        head=head[0],head[1]+over
        y,h=y-over,h+over
        size=int(w),int(h)
        key='figure',id(im),size,round(body),tuple(map(round,head)),repr(more)
        self.piece(key,lambda:scenery.figure(im,spot,body,size,head,**more),int(x),int(y))

    def record_of(self,name):return self.a.records.cache.get(('characters',name),({},))[0] or {}

    def saved_parts(self,name):
        """A few lines about a build, as (title, value)."""
        rec=self.record_of(name)
        gear=rec.get('equipment') or {}
        engine=gear.get('engine') or {}
        discs=sum(bool(gear.get(k)) and gear[k].get('status')!='missing' for k in SLOTS)
        mind=rec.get('mindscapes')
        return [('W-Engine',('Missing' if engine.get('status')=='missing' else 'Saved') if engine else '–'),('Drive Discs',f'{discs} / 6' if rec else '–'),
                ('Mindscape',f'{mind} / 6' if isinstance(mind,int) else '–')]

    def table_of(self,rows,x,y,w,step=27):
        look=theme.look('.poster .info')
        for i,(title,value) in enumerate(rows):
            self.say('.poster p',x,y+i*step+step*.45,title,width=w*.6)
            self.say('.poster p',x+w,y+i*step+step*.45,value,width=w*.45,anchor='e',color=theme.solid(look.color))
            self.box(x,y+(i+1)*step-2,w,1,self.line)

    def standing_text(self):
        """How many agents there are, and how it is going."""
        if self.live:return self.count or 'Starting','Paused' if self.a.paused else f'Scanning {self.agent}' if self.active else 'Getting ready'
        n=len(self.names)
        return f"{n} agent{'' if n==1 else 's'}",self.review_text()

    def turn(self,total,count,hold=None):
        """Which page of a list is on screen, with its buttons. hold is where the agent to show is."""
        self.pages=max(1,-(-total//max(1,count)))
        if hold is not None and self.focus:
            self.page=hold//max(1,count)
            self.focus=None
        self.page=max(0,min(self.page,self.pages-1))
        x,y=self.pager
        self.button('back',x-97,y,26,30,'‹',lambda:self.flip(-1),enabled=self.page>0)
        self.text(x-48.5,y+15,f'{self.page+1}/{self.pages}',12,self.fg,width=43,anchor='center')
        self.button('next',x-26,y,26,30,'›',lambda:self.flip(1),enabled=self.page+1<self.pages)
        return self.page*count

    def waiting(self,name):
        """The color that an agent fades into until they are scanned."""
        return ('#121214' if theme.mode else '#f2f0f2') if self.live and self.state(name)[0]=='pending' else False

    def flag_mark(self,name,x,y,w):
        """A line on an agent who needs review."""
        if self.state(name)[0] in ('review','failed'):self.box(x,y,w,4,self.warn)

    def big_name(self,name,x,y,w,size,tilt,part,outline=False,front=False):
        """An agent's name in 3D, with its first line starting at a place. Returns its size."""
        look=theme.look(part)
        if look.display is False:return
        face=lettering.face_of(look)
        lit,side=theme.token('--lit'),theme.token('--depth')
        words=self.case(look,ck.display(name)).upper()
        args=words,face,round(size),round(w),lit,side,'#ffffff',tilt
        im,(a,b),_=scenery.deep(*args,outline=outline)
        self.piece(('deep',theme.version,args,outline,round(x),round(y)),lambda:im,round(x-a),round(y-b))
        if not outline:self.mark(part,x,y-size*.8,min(w,im.width-2*a),size)

    # Wanted

    def wings(self,x,y,w,h):
        """Wanted posters in two blocks, with the portrait between them."""
        sides=self.sides or [(x,w)]
        left,right=sides[0],sides[-1]
        used=self.tools(right[0],y+2,right[1])
        if not self.names:
            self.nothing(left[0],y+44,left[1])
            return
        if len(sides)>1:
            count,_=self.standing_text()
            total=sum(agent_catalog.bounty(n,self.record_of(n)) or 0 for n in self.names)
            count+=' found. Bounty ' if self.live else '. Total bounty '
            value=f'{total:,}'
            if self.size_of('.headline p',count+value)>left[1]:count=count.partition('.')[0]+'. '
            if self.size_of('.headline p',count+value)>left[1]:value=agent_catalog.short(total)
            self.say('.headline p',left[0],y+17,count,width=left[1])
            first=self.size_of('.headline p',count)
            self.say('.headline p',left[0]+first,y+17,value,width=left[1]-first,color=theme.solid(theme.look('.bounty').color))
        y,h=y+used+4,h-used-4
        down,across=theme.look('.roster').gap or (7,7)
        cols=theme.look('.roster').get('--columns') or max(1,round((left[1]+across)/101))
        cols=max(1,min(cols,int((left[1]+across)//72)))
        rows=max(1,round((h+down)/101))
        ww,hh=int((left[1]+across)//cols-across),int((h+down)/rows-down)
        block=cols*rows
        whole=block*len(sides)
        at=self.turn(len(self.keys),whole,self.keys.index(self.focus) if self.focus in self.keys else None)
        shown=self.keys[at:at+whole]
        if not shown:self.nothing(left[0],y,left[1])
        for i,n in enumerate(shown):
            side=sides[i//block]
            self.wanted_card(n,side[0]+i%cols*(ww+across),y+i%block//cols*(hh+down),ww,hh)

    def wanted_card(self,n,x,y,w,h):
        state=self.state(n)[0]
        states=self.look_state(n,state)
        here=n==self.star()
        if here:
            glow=18
            def shine():
                mask=Image.new('L',(w+2*glow,h+2*glow))
                ImageDraw.Draw(mask).rectangle((glow-3,glow-3,w+glow+3,h+glow+3),255)
                return scenery.solid(mask.filter(ImageFilter.GaussianBlur(7)),str(self.accent),.8)
            self.piece(('shine',theme.version,w,h),shine,x-glow,y-glow)
        a,b,u,v=self.part('.agent',x,y,w,h,*states)
        tall=v-34
        photo=self.a.records.assets.source(n)
        dim=self.waiting(n)
        def draw():
            im=scenery.faded(scenery.face(photo,(u-6,tall),portraits.center(photo) if photo else (.5,.5)),dim)
            return im if here or dim else Image.blend(im.convert('L').convert('RGB'),im,.4)
        self.piece(('card',id(photo),u,tall,here,dim),draw,a+3,b+3)
        quiet=self.muted if dim else None
        self.say('.agent .name',a+u/2,b+tall+12,ck.display(n),*states,width=u-4,anchor='center',color=quiet)
        value=agent_catalog.short(agent_catalog.bounty(n,self.record_of(n)))
        word={'review':'Review','failed':'Failed'}.get(state)
        self.say('.agent .status',a+u/2,b+tall+26,word or value,*states,width=u-4,anchor='center',color=self.warn if word else quiet)
        self.target(n,x,y,w,h)

    def wanted(self,places):
        """The agent on a poster of their own: WANTED, their name, and what they are worth."""
        x,y,w,h=self.part('.poster',*places['poster'])
        n=self.star()
        k=min(w/462,h/640)
        look,ink,face=self.sheet_of('.bounty')
        serif=face
        word=scenery.mix(str(self.muted),str(self.bg),.72)
        def sign():
            size=round(150*k*scenery.Z)
            f=serif(size)
            wide=round(f.getlength('WANTED'))
            mask=Image.new('L',(wide+20,round(size*1.1)))
            ImageDraw.Draw(mask).text((10,round(size*.95)),'WANTED',255,f,anchor='ls')
            return scenery.solid(mask.resize((w,round(size*1.1/scenery.Z)),Image.Resampling.LANCZOS),word)
        top=y+24*k
        self.piece(('sign',theme.version,w,round(k,3)),sign,x,round(top))
        if not n:
            self.say('.poster p',x+w/2,y+h*.5,'Nobody yet',width=w,anchor='center')
            return
        # From the bottom up, so that nothing runs into something else in a small window.
        number=round((look.font_size or 42)*k)
        room=w/5
        cells=y+h-72
        worth=cells-16-number*.62
        foot=worth-y-number*.5-max(16,14*k)
        letters=(theme.look('.poster h2').font_size or 88)*k
        self.figure_piece(n,x-10,y-8,w+20,round(foot+8),min(530*k,(foot+30)*1.12),(w/2+10,102*k),over=3,rim=str(self.accent),soft=(foot-letters*1.5,foot-letters*.35))
        title,color,face=self.sheet_of('.poster h2')
        name=scenery.neon(self.case(title,ck.display(n)).upper(),face,round(letters),round(w*.9),str(self.bg),color,color)
        self.piece(('neon',theme.version,n,name.size),lambda:name,round(x+w/2-name.width/2),round(y+foot-letters*.62-name.height/2))
        self.mark('.poster h2',x+w*.1,y+foot-letters,w*.8,letters)
        rec=self.record_of(n)
        value=agent_catalog.bounty(n,rec)
        self.say('.bounty',x+w/2,y+foot+8*k,'BOUNTY',size=max(11,round(13*k)),anchor='center')
        self.say('.bounty',x+w/2,worth,f'{value:,}' if value else '?',size=number,width=w,anchor='center',shrink=True)
        done=agent_catalog.parts(rec) if rec else {}
        gear=rec.get('equipment') or {}
        discs=sum(bool(gear.get(s)) and gear[s].get('status')!='missing' for s in SLOTS)
        mind=rec.get('mindscapes')
        mind=mind if isinstance(mind,int) else 0
        level,worn=f"Level {rec.get('level') or '?'}",f"{discs} disc{'' if discs==1 else 's'}"
        if room>=76:
            titles={'Level':level,'Discs':worn}
            for i,(t,v) in enumerate([(titles.get(t,t),f'{done[t]*share:.0f}%' if done else '?') for t,share in agent_catalog.SHARES]+[(f'Mindscape {mind}',f'+{mind*10}%')]):
                self.say('.poster p',x+room*(i+.5),cells,t,size=12,width=room-3,anchor='center')
                self.say('.poster p',x+room*(i+.5),cells+16,v,size=12,width=room-3,anchor='center',color=self.fg)
        else:
            self.say('.poster p',x+w/2,cells+2,f'{level}, {worn}',size=12,width=w,anchor='center')
            self.say('.poster p',x+w/2,cells+18,f'Mindscape {mind}',size=12,width=w,anchor='center')
        self.open_button(x+w/2-100,y+h-34,200,32)

    # Step Out

    def stage_sizes(self,x,y,w,h,row):
        """(height with the row, scale of the figure, its middle)."""
        whole=(row[1]+row[3] if row else y+h)-y
        k=min(whole/638,w/1310*1.3)
        return whole,k,x+min(w*.672,w-228-max(110,150*k))

    def stage_back(self,x,y,w,h,row):
        """The name in 3D, and the light from the agent's slot."""
        n=self.star()
        self.part('.poster',x,y,w,h)
        whole,k,cx=self.stage_sizes(x,y,w,h,row)
        if not n:
            self.say('.headline h3',x+28,y+60,'No agents yet')
            return
        room=cx-x-100*k
        size=min((theme.look('.poster h2').font_size or 210)*min(k,w/1310*1.15),whole*.3)
        self.big_name(n,x+40*k,y+250*k,room,size,-5,'.poster h2')
        if not row:return
        high=int(whole)
        wide=int(560*k)
        lit=theme.token('--lit')
        dark=theme.token('--agent-dark')
        half=92*k
        def beam():
            z=scenery.Z
            im=Image.new('RGBA',(wide*z,high*z))
            def at(*points):return [v*z for p in points for v in p]
            mid=wide/2
            light=Image.new('L',im.size)
            ImageDraw.Draw(light).polygon(at((mid-half,high),(mid-half-150*k,0),(mid+half+205*k,0),(mid+half-16*k,high)),255)
            fade=Image.linear_gradient('L').resize(im.size).point(lambda v:round(v*.6))
            im.alpha_composite(scenery.solid(Image.composite(fade,Image.new('L',im.size),light),lit))
            slot=(mid-half,high-1),(mid-half+28*k,high-200*k),(mid+half+14*k,high-200*k),(mid+half-12*k,high-1)
            ImageDraw.Draw(im).polygon(at(*slot),scenery.mix(lit,dark,.45))
            ImageDraw.Draw(im).line(at(*slot,slot[0]),'#ffffff',3*z,joint='curve')
            return im.reduce(z)
        self.piece(('beam',theme.version,wide,high),beam,round(cx-wide/2),round(y))

    def slats(self,x,y,w,h):
        """Everyone in a row, with a gap where the agent on stage came from."""
        places=self.placed
        stage=theme.look('.poster').get('--layout')=='stage' and self.below(places) is not None
        star=self.star()
        used=self.tools(x+24,y+2,min(300,round(w*.34)) if stage else min(300,w-48))
        if not self.names:
            self.nothing(x+28,y+40,min(420,w-56))
            return
        if stage:whole,k,cx=self.stage_sizes(*places['poster'],places['roster'])
        else:k,cx=min(1,h/268),x+w/2
        pitch=max(46,70*k)
        gap=92*k if stage else pitch/2
        mates=[n for n in self.keys if n!=star and agent_catalog.faction(n) and agent_catalog.faction(n)==agent_catalog.faction(star or '')]
        rest=[n for n in self.keys if n!=star and n not in mates] if stage else [n for n in self.keys if n not in mates]
        if not stage:mates=[]
        # The last one may run off the edge of the window a little.
        before,after=int((cx-gap-x-20)//pitch),int((x+w-cx-gap)/pitch+.3)
        near=min(len(mates),max(2,before+after-2))
        mates=mates[:near]
        room=max(1,before+after-near)
        at=self.turn(len(rest),room)
        page=rest[at:at+room]
        close=-(-near//2)
        left=page[:before-close]
        line=[*left,*mates[:close]],[*mates[close:],*page[before-close:]]
        if not line[0]+line[1] and not stage:self.nothing(x+28,y+40,w-56)
        font=lettering.face_of(theme.look('.agent .name'))
        tint,edge=theme.token('--agent-mid'),str(self.accent)
        plate=theme.token('--agent-dark')
        end=y+h-2
        for side,names in ((-1,line[0][::-1]),(1,line[1])):
            for i,n in enumerate(names):
                tall=int(max(.5,1-(i+1)*.075)*196*k)
                if side<0 and i>len(names)-5:tall=min(tall,int(h-used-14))
                wide=int(pitch-6)
                x0=round(cx+gap+i*pitch if side>0 else cx-gap-(i+1)*pitch)
                y0=round(end-tall)
                states=self.look_state(n,self.state(n)[0])
                photo=self.a.records.assets.source(n)
                dim=self.waiting(n)
                mate=n in mates
                args=wide,tall,portraits.center(photo) if photo else (.5,.5),ck.display(n),font,tint,edge,plate,'#ffffff',mate,dim
                extra=int(tall*.0703)+3
                self.piece(('slat',id(photo),args),lambda p=photo,a=args:scenery.slat(p,*a)[0],x0-extra,y0)
                self.mark('.agent',x0,y0,wide,tall)
                self.flag_mark(n,x0,end-4,wide)
                self.target(n,x0,y0,wide,tall)

    def stage(self,places):
        """The agent, in front of their slot, with what is saved about them."""
        x,y,w,h=places['poster']
        row=self.below(places)
        whole,k,cx=self.stage_sizes(x,y,w,h,row)
        n=self.star()
        if not n:return
        wide,high=int(min(w,760*k)),int(whole)
        # While scanning, the figure comes into view from the top as their build is read.
        bare=max(.02,.86*(1-self.reading)) if self.live and self.state(n)[0]=='scanning' else 0
        rim=theme.token('--lit')
        left=cx-wide/2
        self.figure_piece(n,left,y,wide,high,(725 if row else 560)*k,(wide/2,78*k),over=y,rim=rim,drop=(-16,12),bare=round(bare,2))
        size=min((theme.look('.poster h2').font_size or 210)*min(k,w/1310*1.15),whole*.3)
        self.big_name(n,x+40*k,y+250*k,cx-x-100*k,size,-5,'.poster h2',True)
        title,note=self.standing_text()
        self.say('.headline h3',x+28,y+h-46,title,width=w*.3,shrink=True)
        self.say('.headline p',x+28,y+h-20,note,width=w*.3)
        if row:
            half=92*k
            def plate():
                im=Image.new('RGBA',(round(half*1.64)*2+20,2*26))
                ImageDraw.Draw(im).rectangle((20,0,im.width-20,51),'#ffffff')
                f=lettering.face_of(theme.look('.agent .name'))(26)
                ImageDraw.Draw(im).text((im.width/2,26),scenery.cut(ck.display(n),f,im.width-50),theme.token('--agent-dark'),f,anchor='mm')
                return scenery.lean(im,8).reduce(2)
            self.piece(('plate',theme.version,n,round(half)),plate,round(cx-half*.84-5),round(y+whole-28))
            self.target(n,cx-half,y+whole-190*k,2*half,190*k)
        rows=self.saved_parts(n)
        high=158+27*(len(rows)-3)
        u=min(216,w*.34)
        a,b=x+w-u-12,y+whole-(184*k if row else 12)-high-6
        self.part('.poster .info',a,b,u,high+10)
        level=self.record_of(n).get('level')
        ink=theme.solid(theme.look('.poster .info').color)
        self.say('.poster p',a+12,b+17,f'Level {level}' if level else 'Not saved yet',size=14,width=u-24,color=ink)
        self.say('.poster p',a+12,b+35,agent_catalog.faction(n),size=11,width=u-24)
        self.table_of(rows,a+12,b+46,u-24)
        self.open_button(a+12,b+high-26,u-24,30)

    # The Lineup

    def mural(self,places):
        """Faint Mindscape art behind the photos."""
        self.late_name=None
        n=self.star()
        art=portraits.mindscape(n) if n and self.a.artwork else None
        if art is None:return
        x=min(p[0] for p in places.values())
        y=min(p[1] for p in places.values())
        w,h=int(self.w*.94),int(max(p[1]+p[3] for p in places.values())-y)
        def draw():
            im=scenery.ImageOps.fit(art.convert('RGBA'),(w,h),Image.Resampling.BILINEAR,centering=(.5,.3))
            gray=Image.blend(im.convert('L').convert('RGB'),im.convert('RGB'),.5)
            across=Image.linear_gradient('L').rotate(90).resize((w,h)).point(lambda v:min(255,int((255-v)*1.9)))
            down=Image.linear_gradient('L').resize((w,h)).point(lambda v:min(255,int((255-v)*2.6),int(v*7)))
            mask=scenery.ImageChops.multiply(scenery.ImageChops.multiply(across,down),im.getchannel('A')).point(lambda v:round(v*(.24 if theme.mode else .16)))
            gray.putalpha(mask)
            return gray
        self.piece(('mural',theme.version,n,w,h),draw,x-20,y)

    def name_banner(self,x,y,w,h):
        """The agent's name in 3D, in place of the summary."""
        x,y,w,h=self.part('.headline',x,y,w,h)
        n=self.star()
        if not n:return
        look=theme.look('.headline h3')
        size=min(look.font_size or 136,h*.86)
        lines,fit=scenery.lines_of(self.case(look,ck.display(n)).upper(),lettering.face_of(look),round(size),round(w*.92))
        # A second line would reach the photos, so both move up.
        up=(len(lines)-1)*fit*.6
        def draw():self.big_name(n,x+28,y+h*.8-up,w*.92,size,-3,'.headline h3')
        # It goes over the agent's art, so it waits for that.
        if theme.look('.poster').get('--layout')=='hung' and 'poster' in self.placed:self.late_name=draw
        else:draw()

    def photos(self,x,y,w,h):
        """Photos pegged to threads that sag toward whoever is on stage."""
        if not self.names:
            self.nothing(x+28,y+40,w-56)
            return
        star=self.star()
        bottom=y+h-40
        wide=min(300,w-48)
        used=self.tools(x+24,bottom-(38 if self.any_filters() else 0),wide)
        room=h-48-max(0,used-38)
        k=max(.78,min(1.1,min(w/891,room/430)))
        rows=max(1,int((room+14)//(140*k)))
        pitch=room/rows
        pw,ph=round(74*k),round(102*k)
        cols=max(2,int((w-20)//(82*k)))
        count=rows*cols
        names=list(self.keys)
        at=self.turn(len(names),count,names.index(self.focus) if self.focus in names else None)
        shown=names[at:at+count]
        if not shown:self.nothing(x+28,y+40,w-56)
        title,note=self.standing_text()
        words=f'{title} scanned' if self.live else f'{title}. {note}.'
        if w>620:self.say('.headline p',x+342,bottom+15,words,width=w-360)
        hung=theme.look('.poster').get('--layout')=='hung' and 'poster' in self.placed
        over=int(70*k) if hung else 0
        lines=[]
        for j in range(rows):
            y0=6+j*pitch+22*k
            lines.append(((-20,y0),(w*.45,y0+62*k),(w+over,y0-(14+6*j)*k)))
        def curve(line,t):
            a,b,c=line
            return tuple((1-t)**2*p+2*t*(1-t)*q+t*t*r for p,q,r in zip(a,b,c))
        color=theme.token('--lit')
        def draw():
            return scenery.threads((int(w+over),int(room+40)),[p for line in lines for p in ((line,2,1),((line[0],(line[1][0],line[1][1]+12),line[2]),.8,.6))],color)
        self.piece(('lines',theme.version,w,h,rows,round(room)),draw,x,y)
        def spot_of(i):
            j,c=divmod(i,cols)
            a,b=curve(lines[j],((c+.5)*(w-20)/cols+32)/(w+over+20))
            return round(x+a-pw/2),round(y+b-2)
        if hung and star in shown:
            # A dotted thread from the empty place to the agent, behind the other photos.
            a,b=spot_of(shown.index(star))
            reach=x+w+over*.6-a-pw/2
            for i in range(int(reach//9)):
                t=i*9/reach
                self.box(a+pw/2+i*9,b+ph*.5+pitch*.3*t*(2-t),4,2,'#ffffff')
        font=lettering.face_of(theme.look('.agent .name'))
        paper,peg,dark=theme.token('--photo'),theme.token('--depth'),theme.token('--agent-dark')
        self.pegged=[]
        for i,n in enumerate(shown):
            a,b=spot_of(i)
            photo=self.a.records.assets.source(n)
            gone=n==star and hung
            args=pw,ph,portraits.center(photo) if photo else (.5,.5),ck.display(n),font,paper,peg,round(steady(n,-7,7),1),self.waiting(n),dark if gone else None
            def show(n=n,a=a,b=b,p=photo,z=args):
                self.piece(('photo',id(p),z),lambda:scenery.polaroid(p,*z)[0],a-16,b-16)
                self.flag_mark(n,a+6,b+ph-6,pw-12)
            show()
            if not gone:self.pegged.append((a,b,pw,ph,show))
            self.mark('.agent',a,b,pw,ph)
            self.target(n,a,b,pw,ph)

    # How much of a photo an agent may cover before it goes in front of them.
    COVER=.2

    def lift(self,name,x,y,body,wide,end):
        """Put photos that an agent would hide in front of them. x and y are where their head is, and end is where they fade out."""
        found=self.whole(name)
        if not found:return
        im,spot=found
        left,top,w,h=scenery.figure_place(im,spot,body,wide,(x,y))
        # A small outline is enough.
        q=6
        key=id(im),round(w),round(h)
        if getattr(self,'outline',(None,))[0]!=key:self.outline=key,im.getchannel('A').resize((max(1,round(w/q)),max(1,round(h/q))),Image.Resampling.BOX).point(lambda v:255*(v>110)) if 'A' in im.getbands() else None
        shape=self.outline[1]
        if shape is None:return
        for a,b,u,v,show in self.pegged:
            box=[round(c/q) for c in (a-left,b-top,a+u-left,min(b+v,end)-top)]
            if box[3]<=box[1]:continue
            seen=shape.crop(box)
            hidden=seen.histogram()[255]*q*q/(u*v)
            if hidden>self.COVER:show()

    def any_filters(self):
        return self.only_flagged or any(map(self.flag,self.names)) or self.a.mode.get()==2 and bool(self.a.checks) and not self.a.running

    def hung(self,places):
        """The agent at the end of the threads, over what is saved about them."""
        x,y,w,h=self.part('.poster',*places['poster'])
        n=self.star()
        if not n:return
        k=min(h/638,w/419*1.2)
        spill=min(x,int(190*k))
        rows=[('Level',str(self.record_of(n).get('level') or '–')),*self.saved_parts(n)]
        foot=27*len(rows)+46
        self.figure_piece(n,x-spill,y,w+spill,h,800*k,(spill+w*.44,84*k),over=y,rim=theme.token('--lit'),drop=(-14,10),soft=(h-foot-90*k,h-foot+26),side=round(90*k))
        if self.late_name:self.late_name()
        self.lift(n,x+w*.44,y+84*k,800*k,w+spill,y+h-foot)
        u=min(300,w-24)
        self.table_of(rows,x+4,y+h-foot,u)
        self.open_button(x+4,y+h-38,u,30)
