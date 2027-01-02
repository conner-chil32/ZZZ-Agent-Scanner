"""Scan bars that are pictures: a torn poster with ink stamps, a row of slots, and tags pegged to a thread."""
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from agent_scanner.ui import css, lettering, portraits, scenery, theme

PICTURED=('torn','slots','tags')
# How far the tear reaches above the bar.
TEAR=9
DARK='#1d1118'

class StageBar:
    """Part of ScanBar."""

    def pictured_bar(self,kind,y,tall):
        """The bar, its buttons, and how far the scan is."""
        a=self.a
        w=self.w
        self.kind=kind
        self.bar_top=y
        self.bar_back=self.bar_picture(kind,w,y,tall)
        look=theme.look('.scan')
        self.bar_ink=theme.solid(look.color)
        small=w<1000
        left,right=24,w-24
        if a.running:
            stop=self.bar_button('stop',right,y,150 if small else 168,'Stop safely',a.cancel_run,True)
            end=self.bar_button('run',stop-12,y,94 if small else 106,'Resume' if a.paused else 'Pause',a.toggle_pause,False,a.can_pause)-18
            working=self.live and '•' in self.status
            title=self.agent if working else 'Signing in' if a.signing_in else self.status
            note=('Paused' if a.paused else self.step or 'Getting ready') if working else self.status if a.signing_in else ''
            if a.signing_in or not self.count:
                self.bar_words(left,y,title,note,end-left)
                return
            self.bar_words(left,y,title,note,140)
            left+=150 if kind=='torn' else 168
            getattr(self,kind+'_progress')(left,y,end-left)
            return
        self.bar_field(left,y,126,'Mode',self.mode,self.choose_mode)
        x=left+(114 if kind=='torn' else 142)
        if self.limited:
            self.bar_field(x,y,100 if kind!='slots' else 126,'Agent limit')
            x+=114 if kind=='torn' else 124 if kind=='tags' else 142
        title,ready=self.action()
        end=self.bar_button('run',right,y,232,title,a.begin,True,ready)-16
        n=len(a.records.names)
        past=self.last_scan() if a.mode.get()==0 else ''
        self.bar_words(x+6,y,self.status,past or (f"{n} agent{'' if n==1 else 's'} saved" if n else ''),end-x-6)

    def bar_picture(self,kind,w,y,tall):
        """What is behind the buttons, as a picture of the whole bar."""
        look=theme.look('.scan')
        fill=theme.solid(look.fill,self.bg) if look.fill else self.bg
        view=self.view.crop((0,y,w,y+tall)) if self.view is not None else Image.new('RGB',(w,tall),str(self.bg))
        if kind=='torn':
            paper=theme.token('--poster')
            strip=scenery.torn(w,tall+TEAR,paper,TEAR+4)
            self.mark('.scan',0,y,w,tall)
            self.piece(('torn',paper,w),lambda:strip,0,y-TEAR)
            self.plates.append((0,y,w,y+tall,paper))
            self.bar_color=theme.Fixed(paper)
            view=view.convert('RGBA')
            view.alpha_composite(strip.crop((0,TEAR,w,tall+TEAR)))
            return view.convert('RGB')
        if kind=='slots':
            self.part('.scan',0,y,w,tall+1)
            self.bar_color=fill
            return Image.new('RGB',(w,tall),str(fill))
        key='tags',theme.version,w,y,tall
        if getattr(self,'bar_kept',(None,))[0]!=key:
            shade=Image.new('L',(1,tall))
            shade.putdata([min(236,round(i*13)) for i in range(tall)])
            lines=scenery.threads((w,tall+8),[(((-10,8),(w*.5,20),(w+10,8)),2,1)],theme.token('--lit'))
            art=view.convert('RGBA')
            art.alpha_composite(scenery.solid(shade.resize((w,tall)),str(fill)))
            art.alpha_composite(lines.crop((0,8,w,tall+8)))
            self.bar_kept=key,art.convert('RGB')
        art=self.bar_kept[1]
        self.mark('.scan',0,y,w,tall)
        self.piece(key,lambda:art,0,y)
        self.plates.append((0,y,w,y+tall,fill))
        self.bar_color=fill
        return art

    # Words

    def bar_words(self,x,y,title,note,width):
        look=theme.look('.start')
        size=17
        f=self.font_of(look,size)
        while size>12 and f.measure(title)>width:
            size-=1
            f=self.font_of(look,size)
        # Long messages are easier to read in the usual font.
        if f.measure(title)>width:f=self.font(13)
        top=y+(33 if note else 42)
        self.write(x,top,self.cut(title,f,width),f,self.bar_ink,'w')
        if note:self.text(x,y+53,note,12,theme.solid(theme.look('.scan p').color),width=width)

    def bar_time(self,x,y,title,value,anchor='w'):
        self.say('.scan p',x,y+31,title,anchor=anchor,size=12)
        self.text(x,y+50,value,13,self.bar_ink,anchor=anchor)

    # Buttons and fields

    def art_button(self,key,x,y,draw,fn,enabled,*about):
        """A button that is a picture on top of the bar. draw gives it at rest or under the mouse."""
        skins=[]
        for hot in (False,True):
            at='art',theme.version,key,about,enabled,hot,self.w,self.h,x,y
            if at not in self.panes:
                art=draw(hot)
                box=x,y-self.bar_top,x+art.width,y-self.bar_top+art.height
                back=Image.new('RGBA',art.size,str(self.bar_color))
                back.paste(self.bar_back.crop(box))
                if not enabled:art.putalpha(art.getchannel('A').point(lambda v:v*2//5))
                back.alpha_composite(art)
                self.panes[at]=self.photo(back.convert('RGB'))
                self.art_sizes={**getattr(self,'art_sizes',{}),at:art.size}
            self.shown_panes.add(at)
            skins.append(self.panes[at])
        w,h=self.art_sizes[at]
        self.commands[key]=fn
        color=str(self.bar_color)
        self.place_button(key,x,y,w,h,dict(text='',font=self.font(13),bg=color,fg=color,activebackground=color,activeforeground=color,disabledforeground=color,
            highlightbackground=color,highlightcolor=color,anchor='center',padx=0,cursor='hand2' if enabled else '',state='normal' if enabled else 'disabled'),skins)
        self.used.add(key)

    def bar_button(self,key,right,y,w,text,fn,main,enabled=True):
        """A button that ends at a place. Returns where it starts."""
        look=theme.look('.start' if main else '.button')
        text=self.case(look,text).upper() if 'text-transform' not in look else self.case(look,text)
        face=lettering.face_of(theme.look('.start'))
        color=css.hexa(theme.look('.start').color)
        fill=theme.look('.start').fill
        fill=css.hexa(fill) if fill else theme.token('--lit')
        side=theme.token('--depth')
        size=22 if w>200 else 15
        part='.start' if main else '.button'
        if self.kind=='torn':
            ink=color if main else str(self.bar_ink)
            h=64 if w>200 else 54
            x,top=right-w,y+(76-h)//2
            self.mark(part,x,top,w,h)
            self.art_button(key,x,top,lambda hot:scenery.stamp(text,w,h,face,ink,-2.6 if main else 2.2,size+2,hot),fn,enabled,text,ink)
            return x
        if self.kind=='slots':
            h=44
            x,top=right-w-14,y+13
            back=fill if main else str(self.bar_color)
            ink=color if main else str(self.fg)
            shine=scenery.mix('#ffffff',back,.5) if main else back
            self.mark(part,x,top,w,h)
            self.art_button(key,x,top,lambda hot:scenery.slab(text,w,h,face,size,*((scenery.mix('#ffffff',c,.3) for c in (shine,back)) if hot else (shine,back)),side,ink),fn,enabled,text,back,ink)
            return x
        h=49
        x,top=right-w-12,y+2
        paper=theme.token('--photo')
        self.mark(part,x+12,top+12,w,h)
        if main:
            middle=scenery.mix(fill,side,.5)
            ink=DARK if scenery.light(middle) else '#ffffff'
            art=lambda hot:scenery.tag(w,h,paper,side,1.6,text,face,size,ink,*(scenery.mix('#ffffff',c,.25) if hot else c for c in (fill,side)))
        else:
            ink=DARK
            art=lambda hot:scenery.tag(w,h,scenery.mix(fill,paper,.3) if hot else paper,side,-1.6,text,face,size-1,ink)
        self.art_button(key,x,top,art,fn,enabled,text,fill,side,paper)
        return x+12

    def bar_field(self,x,y,w,title,value=None,fn=None):
        """Something to choose, or the limit when there is no value."""
        kind=self.kind
        label=lettering.face_of(theme.look('.scan p'))
        words=lettering.face_of(theme.look('.window'))
        quiet=theme.solid(theme.look('.scan p').color)
        depth,lit=theme.token('--depth'),theme.token('--lit')
        paper=theme.token('--photo')
        def choice(pen,x,y,room,ink):
            if not value:return
            z=scenery.Z
            shown=scenery.cut(value,words(14*z),(room-14)*z)
            pen.text((x*z,y*z),shown,ink,words(14*z),anchor='lm')
            x=x*z+words(14*z).getlength(shown)+6*z
            pen.polygon((x,(y-2)*z,x+8*z,(y-2)*z,x+4*z,(y+3)*z),ink)
        if kind=='torn':
            size=(w-22,50)
            def draw(hot):
                z=scenery.Z
                im=Image.new('RGBA',(size[0]*z,size[1]*z))
                pen=ImageDraw.Draw(im)
                if hot:pen.rectangle((0,16*z,size[0]*z,45*z),scenery.rgb(quiet)+(46,))
                pen.text((0,8*z),self.case(theme.look('.scan p'),title),quiet,label(11*z),anchor='lm')
                choice(pen,0,31,size[0],str(self.bar_ink))
                for i in range(0,size[0]*z,4*z):pen.ellipse((i,45*z,i+2*z,47*z),quiet)
                return im.reduce(z)
            at,entry=(x,y+17),(x,y+40,w-24,21)
        elif kind=='slots':
            size=(w+6,54)
            back=scenery.mix(depth,str(self.bar_color),.85 if not scenery.light(self.bar_color) else .1)
            def draw(hot):
                z=scenery.Z
                im=Image.new('RGBA',(size[0]*z,size[1]*z))
                pen=ImageDraw.Draw(im)
                one=scenery.mix(lit,back,.3) if hot else back
                pen.rectangle((4*z,0,(size[0]-4)*z,47*z),one)
                pen.rectangle((4*z,45*z,(size[0]-4)*z,48*z),lit)
                im=scenery.lean(im,8)
                pen=ImageDraw.Draw(im)
                pen.text((22*z,13*z),title,quiet,label(11*z),anchor='lm')
                choice(pen,20,31,size[0]-30,str(self.bar_ink))
                return im.reduce(z)
            at,entry=(x-4,y+14),(x+14,y+35,w-40,20)
        else:
            size=(w,49)
            tilt=-1.5 if value else 1.5
            def draw(hot):
                im=scenery.tag(w,49,scenery.mix(lit,paper,.25) if hot else paper,depth,-tilt).copy()
                z=scenery.Z
                text=Image.new('RGBA',(im.width*z,im.height*z))
                pen=ImageDraw.Draw(text)
                pen.text((28*z,27*z),title,scenery.mix(DARK,paper,.62),label(11*z),anchor='lm')
                choice(pen,28,45,w-28,DARK)
                im.alpha_composite(text.reduce(z))
                return im
            at,entry=(x-12,y+2),(x+14,y+37,w-30,20)
        self.mark('.scan p',x,y+16,w,46)
        if value:
            self.art_button('mode',*at,draw,fn,True,title,value,w)
            return
        key='field',theme.version,kind,w,self.w
        self.piece(key,lambda:draw(False),*at)
        a=self.a
        back=self.bar_color if kind=='torn' else back if kind=='slots' else paper
        if kind=='torn':back='#%02x%02x%02x'%self.bar_back.crop((x,40,x+w-24,61)).resize((1,1),Image.Resampling.BOX).getpixel((0,0))
        ink=DARK if kind=='tags' else str(self.bar_ink)
        bad=not a.limit_valid()
        edge=theme.token('--warn') if bad else lit if self.limit_focus and kind!='torn' else ink if self.limit_focus else back
        ex,ey,ew,eh=entry
        self.place_limit(ex,ey,ew,eh,1,edge,back,ink,ink,self.font(14),True)
        self.used.add('limit')

    # How far the scan is

    def torn_progress(self,x,y,w):
        """Agents on small posters, crossed out once they are saved."""
        a=self.a
        end=x+w
        columns=[('Left',a.remaining.get()),('Elapsed',a.elapsed.get()),('Found',f'{a.clock.done} of {a.clock.total}')]
        for title,value in columns:
            size=max(self.size_of('.scan p',title)+4,self.measure(value,13))
            if end-size<x:break
            end-=size
            self.bar_time(end,y,title,value)
            end-=18
        fits=int((end-x-6)//33)
        if fits<4:return
        fits=min(fits,18)
        states=a.records.states
        done=[n for n,s in states.items() if s not in ('pending','scanning') and n!=self.active]
        later=[n for n,s in states.items() if s=='pending' and n!=self.active]
        before=min(len(done),max(fits*3//4,fits-1-max(0,a.clock.total-len(done)-1)))
        row=[(n,'done') for n in done[-before:]] if before else []
        row+=[(self.active,'now')]
        ahead=min(fits-len(row),max(0,a.clock.total-len(done)-1))
        row+=[(n,'next') for n in (later+[None]*ahead)[:ahead]]
        face=lettering.face_of(theme.look('.start'))
        ink,paper,dark=theme.token('--ink'),str(self.bar_color),str(self.bar_ink)
        photos=[a.records.assets.source(n) if n else None for n,_ in row]
        def draw():
            z=scenery.Z
            im=Image.new('RGBA',((len(row)*33+6)*z,46*z))
            pen=ImageDraw.Draw(im)
            for i,((n,state),photo) in enumerate(zip(row,photos)):
                l,t,r,b=(3+i*33)*z,4*z,(3+i*33+28)*z,42*z
                if photo is not None:
                    gray=ImageOps.autocontrast(scenery.face(photo,(25*z,35*z),portraits.center(photo)).convert('L'))
                    small=ImageOps.colorize(gray,dark,scenery.mix('#ffffff',paper,.45))
                    if state=='next':small=Image.blend(small,Image.new('RGB',small.size,paper),.55)
                else:small=Image.new('RGB',(25*z,35*z),scenery.mix(dark,paper,.12))
                pen.rectangle((l,t,r,b),None,scenery.mix(dark,paper,.75 if state!='next' else .4),z)
                im.paste(small,(l+round(1.5*z),t+round(1.5*z)))
                if state=='done':
                    for line in ((l+4*z,t+6*z,r-4*z,b-7*z),(r-4*z,t+5*z,l+4*z,b-6*z)):pen.line(line,ink,round(2.2*z))
                elif state=='now':pen.rectangle((l-2*z,t-2*z,r+2*z,b+2*z),None,ink,round(2.5*z))
                elif n is None:pen.text(((l+r)/2,(t+b)/2),'?',scenery.mix(dark,paper,.5),face(16*z),anchor='mm')
            return im.reduce(z)
        self.piece(('mugs',theme.version,tuple(row)),draw,x,y+20)

    def slots_progress(self,x,y,w):
        """A slot for every agent, which fills as they are saved."""
        a=self.a
        if w<60:return
        total,done=a.clock.total,a.clock.done
        self.write(x,y+27,self.count,self.font_of(theme.look('.start'),15),self.bar_ink,'w')
        left=f'{a.elapsed.get()}   {a.remaining.get()} left' if a.remaining.get() else a.elapsed.get()
        if w>self.measure(left,12)+110:self.say('.scan p',x+w,y+27,left,anchor='e')
        per=max(1,-(-total*5//int(w)))
        cells=-(-total//per)
        part=round(self.reading*10)/10
        lit,empty=str(self.accent),scenery.mix(str(self.bar_ink),str(self.bar_color),.16)
        def draw():
            z=scenery.Z
            im=Image.new('RGBA',((round(w)+16)*z,46*z))
            pitch=w/cells
            glow=None
            for i in range(cells):
                l,r=(8+i*pitch)*z,(8+(i+1)*pitch-max(1,pitch*.16))*z
                def cell(pen,l,r,t,b,color):
                    lean=.14*(38-12)*z
                    def at(v):return lean*(38*z-v)/(26*z)
                    pen.polygon((l+at(t),t,r+at(t),t,r+at(b),b,l+at(b),b),color)
                pen=ImageDraw.Draw(im)
                if (i+1)*per<=done:cell(pen,l,r,14*z,36*z,lit)
                elif i*per<=done<(i+1)*per:
                    top=6*z
                    shine=Image.new('L',im.size)
                    cell(ImageDraw.Draw(shine),l,r,top,36*z,255)
                    im.alpha_composite(scenery.solid(shine.filter(ImageFilter.GaussianBlur(4*z)).point(lambda v:min(255,v*2)),lit))
                    cell(pen,l,r,top,36*z,scenery.mix(empty,lit,.6))
                    cell(pen,l,r,36*z-(36*z-top)*max(.08,part),36*z,'#ffffff')
                else:cell(pen,l,r,14*z,36*z,empty)
            return im.reduce(z)
        self.piece(('cells',theme.version,round(w),total,done,part),draw,round(x-8),y+24)

    def tags_progress(self,x,y,w):
        """A thread with a peg for every agent. The one being read slides along it."""
        a=self.a
        if w<60:return
        total,done=a.clock.total,a.clock.done
        lit,empty=str(self.accent),scenery.mix(str(self.bar_ink),str(self.bar_color),.35)
        reach=x+w*min(1,(done+self.reading)/total)
        per=max(1,-(-total*6//int(w)))
        cells=-(-total//per)
        def draw():
            z=scenery.Z
            im=Image.new('RGBA',((round(w)+8)*z,14*z))
            pen=ImageDraw.Draw(im)
            at=(4+reach-x)*z
            pen.rectangle((4*z,6*z,(w+4)*z,8*z),empty)
            pen.rectangle((4*z,5*z,at,9*z),lit)
            for i in range(cells+1):
                px=(4+w*i/cells)*z
                pen.rounded_rectangle((px-2*z,1*z,px+2*z,13*z),z,lit if px<=at else empty)
            return im.reduce(z)
        self.piece(('pegs',theme.version,round(w),total,round(reach)),draw,round(x-4),y+22)
        photo=a.records.assets.source(self.active) if self.active else None
        face=lettering.face_of(theme.look('.agent .name'))
        here=round(max(x+24,min(x+w-24,reach)))
        words=self.count
        f=self.font_of(theme.look('.start'),15)
        self.write(x,y+54,words,f,self.bar_ink,'w')
        left=f'{a.elapsed.get()}   {a.remaining.get()} left' if a.remaining.get() else a.elapsed.get()
        size=self.measure(left,12)
        if w>f.measure(words)+size+90:
            # Out of the way of the photo.
            self.say('.scan p',x+w,y+54,left,anchor='e')
        if self.active and w>150:
            args=44,60,portraits.center(photo) if photo else (.5,.5),self.agent,face,theme.token('--photo'),theme.token('--depth'),-4
            self.piece(('sliding',id(photo),args),lambda:scenery.polaroid(photo,*args)[0],here-22-16,y+10-16)
