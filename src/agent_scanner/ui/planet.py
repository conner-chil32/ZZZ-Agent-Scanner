"""The Stage: the agent stands on the edge of a planet, with everyone else in round portraits beside them."""
import math
import threading

from PIL import Image, ImageDraw, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import boxes, css, portraits, space, theme
from agent_scanner.ui.formatting import SLOTS, describe

# A round portrait, and the room that each one takes with its name.
FACE=62
CELL=72,96
# Seconds for the line to go up and down once, and how often it moves.
SWEEP=5.2
BEAT=33

class Planet:
    """Mixed into the dashboard."""
    # Whether to wait for a shadow. The Style Editor does, since it is not drawn again by itself.
    at_once=False

    def __init__(self,*args):
        # The figure on stage, and the shadows made so far by name.
        self.cast=None
        self.floors={}
        self.maker=None
        self.sets={}
        self.beam=None
        self.sweep=None
        self.swept=0
        super().__init__(*args)

    def on_planet(self):
        """Whether the agent stands on the planet in this drawing."""
        if theme.look('.poster').get('--layout')!='planet' or 'poster' not in theme.look('.dashboard').grid_template.areas:return False
        return not (self.live and theme.look('.dashboard').get('--scanning') in ('map','tape'))

    # The figure

    def cast_of(self,name):
        """The Figure for an agent, or None."""
        if not name or not self.a.artwork:return None
        assets=self.a.records.assets
        usual=assets.figure(name)
        if usual is None:return None
        if not self.cast or self.cast[0] is not usual:
            im,key=assets.large(name)
            try:figure=space.Figure(im or usual,key)
            except (ValueError,ZeroDivisionError):figure=None
            self.cast=usual,figure
        return self.cast[1]

    def floor_of(self,figure):
        """The figure's shadow and reflection, or None while they are being made."""
        dark=theme.mode
        name=space.name_of(figure,dark)
        if name in self.floors:return self.floors[name]
        found=space.saved(name)
        if found is None and self.at_once:found=make(name,figure,dark)
        if found is not None:
            self.remember(name,found)
            return found
        if self.maker is None:
            # One at a time. Whoever is picked by then is asked for again in the next drawing.
            box={}
            def work():box['floor']=make(name,figure,dark)
            self.maker=threading.Thread(target=work,daemon=True)
            self.maker.start()
            def look():
                if self.maker.is_alive():
                    self.c.after(40,look)
                    return
                self.maker=None
                self.remember(name,box.get('floor'))
                self.refresh()
            self.c.after(40,look)
        return None

    def remember(self,name,floor):
        self.floors[name]=floor
        while len(self.floors)>6:self.floors.pop(next(iter(self.floors)))

    def kept(self,slot,key,draw):
        """A picture that is only drawn again when its key changes."""
        old=self.sets.get(slot)
        if not old or old[0]!=key:
            im=draw()
            old=self.sets[slot]=key,im,self.photo(im) if im is not None else None
        return old

    # The set

    def set_stage(self,x,y,w,h):
        """Everything behind the page's own pieces, in the room the portrait has."""
        root=self.a.root
        # The sky goes on behind the title bar, so places are worked out for the whole window.
        wide,tall=root.winfo_width(),root.winfo_height()
        bar=self.c.winfo_rooty()-root.winfo_rooty()
        k,lift=space.fit(wide,tall)
        cx=round(x+w/2)
        def down(at):return space.level(tall,k,lift,at)-bar
        page=theme.version,self.w,self.h,wide,tall,cx
        rim=css.color(str(theme.token('--rim')))
        gold=css.color(str(self.accent))
        figure=self.cast_of(self.shown if not self.live else self.active)
        floor=self.floor_of(figure) if figure else None
        percent=round(self.fraction*100) if self.live else None
        def empty():
            im=(self.view.copy() if self.view is not None else Image.new('RGB',(self.w,self.h),str(self.bg)))
            u,v=round(500*k),round(640*k)
            glow=space.light(u,v,rim if theme.mode else (255,255,255),.26 if theme.mode else .8)
            im.paste(glow,(cx-u//2,round(down(380)-v/2)),glow)
            for which in range(3):
                inner=which==2
                put(im,space.ring(im.size,cx,down(690),k,which,rim,.3 if inner and self.live else None,3 if inner and self.live else None,glow=0 if inner and self.live or not inner else 8))
            return im
        # The room itself does not change while a scan goes on.
        room=self.kept('room',(page,self.live),empty)[1]
        def filled():
            im=room.copy()
            if percent:put(im,space.ring(im.size,cx,down(690),k,2,gold,1,4,min(1,percent/100),7))
            if floor:
                size=round(space.WIDE*k),round((space.TALL-space.TOP)*k)
                dark=(4,6,30) if theme.mode else (48,56,128)
                shade=space.tinted(dark,space.np.asarray(floor.shadow.resize(size,Image.Resampling.BILINEAR),space.np.float32))
                im.paste(shade,(round(cx-space.MIDDLE*k),round(down(space.TOP))),shade)
            low=space.fade(self.w,min(170,self.h),css.color(str(self.bg)))
            im.paste(low,(0,self.h-low.height),low)
            return im
        who=id(self.cast) if figure else None
        _,back,photo=self.kept('back',(page,self.live,percent,who,bool(floor)),filled)
        self.c.create_image(0,0,image=photo,anchor='nw')
        # Buttons show this through their round corners.
        self.view=back
        self.scene=page,self.live,who,bool(floor)
        self.beam=None
        if self.live:self.shine(cx,down,k,(page,who))
        if not figure:return
        if floor:
            def mirror():
                size=round(space.WIDE*k),round((space.TALL-space.TOP)*k)
                return floor.reflection.resize(size,Image.Resampling.BILINEAR) if size!=floor.reflection.size else floor.reflection
            _,_,photo=self.kept('mirror',(page,who,True),mirror)
            self.c.create_image(round(cx-space.MIDDLE*k),round(down(space.TOP)),image=photo,anchor='nw')
        place=figure.place
        # Only ever made smaller or larger. Nothing is drawn over the art.
        _,_,photo=self.kept('art',(page,who),lambda:figure.im.resize((max(1,round(place.w*k)),max(1,round(place.h*k))),Image.Resampling.LANCZOS))
        self.c.create_image(round(cx+(place.x-space.MIDDLE)*k),round(down(place.y)),image=photo,anchor='nw')

    def shine(self,cx,down,k,page):
        """The line that reads the agent, from behind them."""
        w,h=round(464*k),round(76*k)
        _,_,photo=self.kept('beam',page,lambda:space.beam(w,h,css.color(str(self.accent)),css.color(str(blend(self.accent,'#ffffff',.45 if theme.mode else 1)))))
        item=self.c.create_image(cx-w//2,0,image=photo,anchor='nw')
        self.beam=item,cx-w//2,down(130),down(600)-h
        self.place_beam()
        if self.sweep is None and not self.at_once:self.sweep=self.c.after(BEAT,self.step_beam)

    def place_beam(self):
        item,x,top,low=self.beam
        self.c.coords(item,x,round(top+(low-top)*(.5-.5*math.cos(self.swept*2*math.pi+2.1))))

    def step_beam(self):
        self.sweep=None
        if not self.beam or not self.visible or not self.a.running:return
        if not self.a.paused:
            self.swept=(self.swept+BEAT/1000/SWEEP)%1
            self.place_beam()
        self.sweep=self.c.after(BEAT if not self.a.paused else 300,self.step_beam)

    def on_stage(self,x,y,w,h):
        """The words that go with the figure, when no other piece has them."""
        self.mark('.poster',x,y,w,h)
        if theme.look('.headline').get('--layout')=='details' and 'headline' in theme.look('.dashboard').grid_template.areas:return
        name=self.active if self.live else self.shown
        self.say('.poster h2',x,y+30,ck.display(name) if name else 'Starting' if self.live else 'No scan yet',width=w,shrink=True)
        if name:
            self.say('.poster p',x,y+64,self.step or 'Getting ready' if self.live else self.facts(name),width=w)
            self.open_button(x,y+82,min(w,160),38)

    # The facts

    def details(self,x,y,w,h):
        """The agent's name and everything saved about them."""
        x,y,w,h=self.part('.headline',x,y,w,h)
        name=self.active if self.live else self.shown
        rec=self.a.records.cache.get(('characters',name),({},))[0] if name else {}
        gear=rec.get('equipment') or {}
        engine=gear.get('engine') or {}
        discs=sum(bool(gear.get(k)) and gear[k].get('status')!='missing' for k in SLOTS) if gear else None
        if self.live and name and self.disc>=0:discs=min(6,self.disc+(self.disc<6))
        weapon='—' if not engine else 'Missing' if engine.get('status')=='missing' else f"Level {engine['level']}" if engine.get('level') else 'Saved'
        rows=[('W-Engine',weapon),('Drive Discs',discs),('Mindscape',rec.get('mindscapes'))]
        if isinstance(rec.get('potential_vision'),int):rows.append(('Potential',rec['potential_vision']))
        rows.append(('Skins',describe('skins',rec.get('skins'))))
        if not name:rows=[]
        step=42 if h>=390+42*(len(rows)-4) else 34
        tall=200+len(rows)*step
        y+=max(0,int((h-tall)*.28))
        title=ck.display(name) if name else 'Starting' if self.live else 'No scan yet'
        self.say('.poster h2',x,y+25,title,width=w,shrink=True)
        level=rec.get('level')
        words=('Paused' if self.a.paused else self.step or 'Getting ready') if self.live else f'Level {level}' if level else 'Not saved yet' if name else ''
        self.say('.poster p',x,y+66,words,width=w,size=16,color=self.accent)
        y+=96
        ink=theme.solid(theme.look('.poster .info').color)
        for i,(key,value) in enumerate(rows):
            yy=y+i*step
            wide=self.say('.poster p',x,yy+step/2,key)
            if type(value) is int:self.pips(x+w,yy+step/2,value,18 if w>=230 else 15)
            else:self.say('.poster p',x+w,yy+step/2,value if value is not None else '—',width=w-wide-12,anchor='e',color=ink)
            self.c.create_line(x,yy+step-1,x+w,yy+step-1,fill=self.line,dash=(1,2))
        y+=len(rows)*step+24
        if name:
            self.open_button(x,y,w,46)
            y+=68
        self.say('.headline p',x+w/2,y+5,self.tally(),width=w,anchor='center')

    def tally(self):
        if self.live:
            clock=self.a.clock
            return f'{clock.done} of {clock.total} saved' if clock and clock.total else ''
        count=len(self.names)
        return f"{count} agent{'' if count==1 else 's'}. {self.review_text()}." if count else ''

    def pips(self,right,y,count,step):
        """Six diamonds, filled up to a count."""
        count=max(0,min(6,count))
        gold=str(self.accent)
        def draw():
            n=4
            im=Image.new('RGBA',((step*5+20)*n,20*n),gold+'00')
            pen=ImageDraw.Draw(im)
            for i in range(6):
                x,r=(10+i*step)*n,step*n/2
                pen.polygon((x-r,10*n,x,10*n-r,x+r,10*n,x,10*n+r),gold)
                if i>=count:
                    r-=2*n
                    pen.polygon((x-r,10*n,x,10*n-r,x+r,10*n,x,10*n+r),gold+'00')
            return im.resize((step*5+20,20),Image.Resampling.BOX)
        self.piece((theme.version,'pips',count,step,gold),draw,round(right-step*5-19),round(y-10))

    # The others

    def faces(self,x,y,w,h):
        """Everyone as a round portrait over their name."""
        used=self.tools(x,y,w)+10
        if not self.names:
            self.nothing(x,y+4,w)
            return
        y+=used
        h-=used
        across,down=CELL
        cols=max(1,int((w+4)//across))
        rows=max(1,int((h+9)//down))
        shown=self.paging(cols*rows)
        if not shown:self.nothing(x,y,w)
        cell=(w+4)/cols
        for i,n in enumerate(shown):
            left,top=x+i%cols*cell,y+i//cols*down
            states=self.look_state(n,self.state(n)[0])
            self.mark('.agent',left,top,cell-4,down-9)
            self.face_of(n,states,round(left+(cell-4)/2),round(top+FACE/2))
            self.say('.agent .name',left+(cell-4)/2,top+FACE+11,ck.display(n),*states,width=cell-1,anchor='center',shrink=True)
            if self.checkable(n):
                # Listed first, so it wins the click.
                self.areas.append((left+cell/2+8,top-4,34,34,('check',n)))
                self.badge(round(left+(cell-4)/2+FACE/2-7),round(top+9),self.a.checks[n].get())
            self.areas.append((left,top,cell-4,down-9,n))

    def badge(self,cx,cy,on):
        """A round checkbox."""
        def draw():
            s=4
            im=Image.new('RGBA',(24*s,24*s))
            pen=ImageDraw.Draw(im)
            pen.ellipse((s,s,23*s,23*s),str(self.accent if on else self.bg),str(self.accent if on else self.fg),2*s)
            if on:pen.line([v*s for v in (7,12.5,10.5,16,17,8)],str(self.bg),round(2.6*s),'curve')
            return im.resize((24,24),Image.Resampling.BOX)
        self.piece((theme.version,'badge',on),draw,cx-12,cy-12)

    def face_of(self,n,states,cx,cy):
        look=theme.look('.agent',*states)
        photo=self.a.records.assets.source(n)
        room=FACE+28
        def draw():
            s=3
            im=Image.new('RGBA',(room*s,room*s))
            middle=room*s/2
            def disc(r,color):
                pen=Image.new('L',im.size)
                ImageDraw.Draw(pen).ellipse((middle-r*s,middle-r*s,middle+r*s,middle+r*s),fill=255)
                im.paste(color if isinstance(color,Image.Image) else Image.new('RGBA',im.size,color),(0,0),pen)
            edge=boxes.sides(look)[0]
            line=edge.color or css.color(str(self.line))
            r=FACE/2
            if 'picked' in states:
                glow=space.light(im.width,im.height,line,.75 if theme.mode else .6)
                im.alpha_composite(glow)
                disc(r+4,line)
                disc(r+3,css.color(str(self.bg)))
            disc(r,line)
            width=edge.width
            back=Image.new('RGBA',im.size,look.fill or css.color(str(self.card)))
            if photo is not None:
                side=round((r-width)*2*s)
                art=portraits.fit(photo,(side,side)).convert('RGBA')
                if 'waiting' in states:
                    alpha=art.getchannel('A')
                    gray=ImageOps.grayscale(art)
                    art=Image.merge('RGBA',(*[gray.point(lambda v:v*.5 if theme.mode else 255-(255-v)*.45)]*3,alpha))
                    back=Image.new('RGBA',im.size,css.color(str(self.card)))
                back.alpha_composite(art,(round(middle-side/2),round(middle-side/2)))
            disc(r-width,back)
            return im.resize((room,room),Image.Resampling.BOX)
        self.piece((theme.version,'face',n,id(photo),states),draw,cx-room//2,cy-room//2)
        if photo is None:self.say('.agent .name',cx,cy,ck.display(n)[:1],*states,anchor='center',size=24)

def put(im,piece):
    """Paste a (picture, x, y) onto a page."""
    if piece:im.paste(piece[0],piece[1:],piece[0])

def make(name,figure,dark):
    try:floor=figure.floor(dark)
    except (ValueError,IndexError,MemoryError):return None
    space.keep(name,floor)
    return floor

def blend(a,b,share):
    return theme.Fixed(css.hexa([round(x*share+y*(1-share)) for x,y in zip(css.color(str(a)),css.color(str(b)))]))
