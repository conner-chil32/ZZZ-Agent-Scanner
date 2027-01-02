"""Wanted's Activity and Import: torn posters on a wall, with stamps for buttons."""
import math
from functools import lru_cache
from tkinter import ttk

from PIL import Image, ImageDraw, ImageOps

from agent_scanner.scanning import scan_library
from agent_scanner.ui import css, lettering, portraits, poster, problem_report, scenery, theme, timing
from agent_scanner.ui.formatting import when
from agent_scanner.ui.scan_bar import BAR
from agent_scanner.ui.typography import font, F


CINZEL='Cinzel'
TORN=78
GAP=10

def stamped():
    """The font of stamps."""
    return lettering.face_of(css.Look({'font-family':(CINZEL,),'font-weight':True}))

def ruled(part,*names):
    """Whether the stylesheet has a rule for just this part that sets one of these. Stamps do not follow other buttons."""
    return any(item.name.startswith(names) for where,rule in theme.style.sheet.entries
        if where.part==part and not where.states and not (where.mode and theme.mode) for item in rule.items)

@lru_cache(40)
def on_wall(w,h,color,sides,seed,grain=.24):
    """A torn sheet with its shadow, and how much room that takes."""
    return poster.dropped(poster.paper(w,h,color,sides,1,seed,grain),1,.5)

class WantedCanvas:
    """Paper and stamps, for pages drawn by a Painter."""

    def colors_of_paper(self):
        """Called first, each time the page is drawn."""
        self.sheets=[]
        self.paper=theme.Fixed(theme.token('--poster'))
        self.ink,self.soft=map(theme.Fixed,poster.inks(str(self.paper)))
        self.red=theme.Fixed(theme.token('--ink'))
        self.gold=theme.Fixed(theme.token('--gold'))

    def torn(self,part,x,y,w,h,sides,seed=5,states=()):
        """A torn sheet of paper. It gets straight edges when the stylesheet says how the part looks. Returns whether it is shown."""
        x,y,w,h=map(round,(x,y,w,h))
        paper=str(self.paper)
        key=theme.version,'sheet',paper,w,h,sides,seed
        def draw():
            art,pad=on_wall(w,h,paper,sides,seed)
            # The Style Editor has room beside the page, where the paper must not show.
            if x-pad+art.width>self.w:art=art.crop((0,0,self.w-x+pad,art.height))
            self.sheets.append((x-pad,y-pad,art))
            self.piece((*key,x,y),lambda:art,x-pad,y-pad)
            self.plates.append((x,y,x+w,y+h,paper))
        return self.put(part,x,y,w,h,self.paper,states=states,draw=draw)

    def behind_art(self,x,y,w,h):
        """What is on the page at a place, as a picture."""
        back=Image.new('RGBA',(w,h),str(self.under(x+w/2,y+h/2) or self.bg))
        if self.view is not None:back.paste(self.view.crop((x,y,x+w,y+h)))
        for a,b,art in self.sheets:
            if a<x+w and b<y+h and a+art.width>x and b+art.height>y:
                layer=Image.new('RGBA',(w,h))
                layer.paste(art,(a-x,b-y))
                back.alpha_composite(layer)
        return back

    def ink_stamp(self,part,key,x,y,w,h,text,fn,color,angle=-2,size=16,enabled=True,on=False):
        """A button that was stamped on paper. Without fn it is only a stamp. One that is on is filled in a little."""
        x,y,w,h=map(round,(x,y,w,h))
        look=theme.look(self.named(part))
        name=self.named(part)
        if fn and ruled(name,'background','border','opacity'):
            self.push(part,key,x,y,w,h,text,fn,fg=color,enabled=enabled,size=size-2,states=('on',) if on else ())
            return
        if not fn and self.is_hidden(part):return
        self.usually(part,{'color':css.color(str(color)),'font-size':size,'font-family':(CINZEL,),'font-weight':True,'font-style':False,'text-transform':'uppercase'})
        if ruled(name,'color'):color=theme.solid(look.color,self.paper)
        face=lettering.face_of(look) if ruled(name,'font-family') else stamped()
        if ruled(name,'font-size'):size=look.font_size
        words=self.case(look,text) if ruled(name,'text-transform') else text.upper()
        # Someone may have made the paper a plain box. The stamp goes on that then.
        middle=x+w/2,y+h/2
        plain=None
        if not any(l<=middle[0]<=l+art.width and t<=middle[1]<=t+art.height for l,t,art in self.sheets):
            under=str(self.under(*middle))
            if under!=str(self.bg):plain=under
        if plain:color=theme.readable(str(color),plain)
        self.mark(name,x,y,w,h)
        skins=[]
        for hot in (False,True) if fn else (False,):
            at=theme.version,'stamp',part,key,words,str(color),size,enabled,hot,on,plain,x,y,w,h,self.w,self.h
            if at not in self.panes:
                art=poster.stamp(words,w,h,face,str(color),angle,size,1,hot or on).copy()
                if not enabled:art.putalpha(art.getchannel('A').point(lambda v:v*2//5))
                if fn:
                    back=Image.new('RGBA',(w,h),plain) if plain else self.behind_art(x,y,w,h)
                    back.alpha_composite(art)
                    art=back.convert('RGB')
                self.panes[at]=self.photo(art)
            self.shown_panes.add(at)
            skins.append(self.panes[at])
        if not fn:
            self.c.create_image(x,y,image=skins[0],anchor='nw')
            return
        back=plain or str(self.paper)
        self.commands[key]=fn
        self.place_button(key,x,y,w,h,dict(text='',font=self.font(13),bg=back,fg=back,activebackground=back,activeforeground=back,disabledforeground=back,
            highlightbackground=back,highlightcolor=back,anchor='center',padx=0,cursor='hand2' if enabled else '',state='normal' if enabled else 'disabled'),skins)
        self.used.add(key)

    def printed(self,key,photo,x,y,w,h):
        """An agent's picture, printed in one ink."""
        x,y,w,h=map(round,(x,y,w,h))
        center=portraits.center(photo)
        self.piece((theme.version,'print',key,id(photo),w,h),lambda:poster.printed(photo,(w,h),center,'#2b1d10',str(self.paper)),x,y)

    def pinned(self,x,y):
        color=str(self.accent)
        self.piece((theme.version,'pin',color),lambda:poster.pin(color),round(x)-10,round(y)-10)

class WantedActivity(WantedCanvas):
    """Drawing for Activity's Board: the slowest agent is the one who is wanted, and the scan is a report pinned beside them."""
    # Whether the log was just copied.
    copied=False
    framed=None
    frames=0

    def wanted(self):
        self.colors_of_paper()
        w,end=self.w,self.h-BAR-20
        side=max(236,min(430,int(w*.325)))
        log=max(100,min(178,int(end*.27)))
        self.paper_bars()
        top=end-log
        self.suspect(0,0,side+16,end)
        self.report(side,8,w-side,top-20)
        self.notes(side+22,top,w-side-46,log)

    def paper_bars(self):
        """Scrollbars in the colors of the paper, for the chart and the log."""
        back=scenery.mix(str(self.ink),str(self.paper),.16)
        thumb=scenery.mix(str(self.ink),str(self.paper),.5)
        self.bar_colors=back,thumb
        # The Style Editor has no real scrollbars.
        if not isinstance(self.row_scroll,ttk.Scrollbar):return
        name='Paper.Vertical.TScrollbar'
        style=ttk.Style(self.row_scroll)
        style.configure(name,background=thumb,troughcolor=back,bordercolor=back,lightcolor=thumb,darkcolor=thumb,arrowcolor=str(self.paper))
        style.map(name,background=[('active',str(self.ink))])
        self.bar_style(name)

    def suspect(self,x,y,w,h):
        """Whoever took the longest, the way the dashboard shows who is worth the most."""
        d=self.data
        row=d.slowest if d else None
        k=min(w/462,h/640)
        word=scenery.mix(str(self.muted),str(self.bg),.72)
        def sign():
            size=300
            f=stamped()(size)
            mask=Image.new('L',(round(f.getlength('WANTED'))+20,round(size*.86)))
            ImageDraw.Draw(mask).text((10,round(size*.8)),'WANTED',255,f,anchor='ls')
            return scenery.solid(mask.resize((w-34,round(mask.height*(w-34)/mask.width)),Image.Resampling.LANCZOS),word)
        self.piece((theme.version,'sign',w),sign,x+14,round(y+20*k))
        name=row.agent if row else self.active
        foot=h-98*k
        art=self.a.records.assets.figure(name) if name else None
        if art is not None and portraits.standing(art):
            self.piece((theme.version,'suspect',name,id(art),w,h),lambda:scenery.figure(art,portraits.spot(self.a.records.assets,name,art),min(570*k,foot*1.12),(w+200,round(h)),
                (w/2+8,112*k),rim=str(self.accent),soft=(foot-150*k,foot-24*k) if row else (h-110*k,h-10*k)),x,y)
        elif art is not None:
            u,v=w-60,round(foot-120*k)
            self.box(x+27,y+100*k-3,u+5,v+5,self.paper)
            self.printed(('suspect',name),art,x+30,y+100*k,u,v)
        if not row:return
        part=self.named('.fact')
        color=str(theme.solid(theme.look(part).color,self.bg)) if ruled(part,'color') else str(self.accent)
        face=lettering.face_of(theme.look(part)) if ruled(part,'font-family') else lettering.typeface(str(lettering.FONT_DIR/'CinzelDecorative_900Black.ttf'))
        letters=78*k
        title=scenery.neon(row.title.upper(),face,round(letters),round(w*.86),str(self.bg),color,color)
        self.piece((theme.version,'neon',row.title,title.size,color),lambda:title,round(x+w/2-title.width/2),round(y+foot-letters*.5-title.height/2))
        self.mark(part,x+w*.08,y+foot-letters,w*.84,letters)
        middle=x+w/2
        self.words('.note',middle,y+foot+14*k,'Slowest agent',max(12,round(15*k)),self.gold,CINZEL,w-40,anchor='center')
        self.words('.fact',middle,y+foot+50*k,f'{row.total:.1f} seconds',max(24,round(40*k)),self.gold,CINZEL,w-40,anchor='center')

    def report(self,x,y,w,h):
        """The scan on a torn sheet: how long it took, and a row for each agent."""
        d=self.data
        self.torn('.panel',x,y,w,h,'tlb',3)
        left,right=x+30,self.w-26
        small=h<370
        high=62 if small else 78
        self.words('.note',left,y+22,'Scan time so far' if self.live else 'Last run' if d and not self.a.meter else 'Scan time',14,self.red,CINZEL,150)
        value=timing.clock(d.total) if d else '0:00'
        size=34 if small else 46
        self.words('.time',left,y+high-size*.42,value,size,self.ink if d else self.soft,CINZEL,190)
        if d:self.cells(max(left+150,left+self.measure(value,size,face=CINZEL,bold=True)+34),y+18,right,high-16)
        yy=y+high+22
        self.words('h2',left,yy,'Where the time goes' if self.live else 'How the time was spent',19,self.ink,CINZEL,right-left-196)
        stamp=right-92
        for key,title,angle in (('step','By step',2),('agent','By agent',-2)):
            on=self.by==key
            self.ink_stamp('.button','by '+key,stamp,yy-20,92,34,title,lambda k=key:self.choose(k),self.red if on else self.soft,angle,13,on=on)
            stamp-=96
        self.rule(left,yy+17,right-left,2,self.ink)
        self.rule(left,yy+21,right-left,1,self.ink)
        # Like ink on old paper, and dark enough to tell apart there.
        self.colors={part:theme.Fixed(scenery.mix('#1d1008',str(color),.24)) for part,color in self.colors.items()}
        line=theme.Fixed(scenery.mix(str(self.ink),str(self.paper),.28))
        self.timeline(left+4,yy+32,right-left-4,y+h-yy-32-14,self.ink,self.soft,line,self.paper,'print')

    def cells(self,x,y,right,h):
        """Facts about the scan, as many as fit."""
        d=self.data
        facts=[('Agents',str(d.agents))]
        if d.average:facts.append(('Each',f'{d.average:.1f} s'))
        if d.top:facts.append(('Most time',f'{d.top} {d.share:.0%}'))
        facts.append(('Read again',f"{d.retries} item{'' if d.retries==1 else 's'}" if d.retries else 'None'))
        sizes=[max(self.measure(title,12),self.measure(value,18,face=CINZEL,bold=True))+34 for title,value in facts]
        while sizes and sum(sizes)>right-x:
            sizes.pop()
            facts.pop()
        gap=min(40,(right-x-sum(sizes))/max(1,len(sizes)))
        for (title,value),size in zip(facts,sizes):
            size+=gap
            self.rule(x,y+2,1,h-6,theme.Fixed(scenery.mix(str(self.ink),str(self.paper),.4)))
            self.words('.note',x+size/2,y+10,title,12,self.soft,anchor='center')
            self.words('.fact',x+size/2,y+h-17,value,18,self.ink,CINZEL,anchor='center')
            x+=size

    def notes(self,x,y,w,h):
        """The log on a slip of paper, tied to the latest screenshot."""
        frame=self.a.last_frame if w>400 else None
        shot=min(round((h-34)*16/9)+16,int(w*.38)) if frame is not None else 0
        room=w-(shot+30 if shot else 0)
        white=theme.Fixed(scenery.mix('#ffffff',str(self.paper),.62))
        x,y,room,h=map(round,(x,y,room,h))
        def slip():
            art,pad=poster.dropped(poster.pasted(room,h,str(white)),1,.5)
            self.sheets.append((x-pad,y-pad,art))
            self.piece((theme.version,'slip',room,h),lambda:art,x-pad,y-pad)
            self.plates.append((x,y,x+room,y+h,str(white)))
        self.put('.panel',x,y,room,h,white,draw=slip)
        self.words('h3',x+16,y+21,'Log',18,self.red,CINZEL)
        narrow=room<330
        report=72 if narrow else 140
        self.ink_stamp('.button','report',x+room-report-10,y+5,report,32,'Report' if narrow else 'Report a problem',lambda:problem_report.show(self.a),self.ink,1.2,12)
        self.ink_stamp('.button','copy',x+room-report-88,y+5,74,32,'Copied' if self.copied else 'Copy',self.copy,self.red if self.copied else self.ink,-2,12)
        self.rule(x+16,y+39,room-32,1,theme.Fixed(scenery.mix(str(self.ink),str(white),.35)))
        self.show_log(x+16,y+46,room-24,h-54,white,self.ink)
        if shot:
            self.pasted_shot(frame,x+room+30,y-4,shot,h+2)
            self.tie((x+room-4,y+3),(x+room+30+shot//2,y+4))
        else:self.pinned(x+room//2,y+2)

    def pasted_shot(self,frame,x,y,w,h):
        """The latest screenshot, as a photo that hangs a little crooked."""
        if frame is not self.framed:
            self.framed=frame
            self.frames+=1
        title=self.a.capture_title
        def draw():
            photo=poster.pasted(w,h,scenery.mix('#ffffff',str(self.paper),.62))
            ImageDraw.Draw(photo).rectangle((7,7,w-8,h-27),'#1d1512')
            art=ImageOps.contain(frame.convert('RGB'),(w-14,h-34),Image.Resampling.LANCZOS)
            photo.paste(art,((w-art.width)//2,7+(h-34-art.height)//2))
            pen=ImageDraw.Draw(photo)
            f=font(F,12)
            words=title
            while words and f.getlength(words)>w-14:words=words[:-1]
            pen.text((w/2,h-14),words,str(self.ink),f,anchor='mm')
            return poster.tilted(photo,2)
        key=theme.version,'shot',self.frames,title,w,h
        self.mark('.capture',x,y,w,h)
        pad=round(10+abs(math.sin(math.radians(2)))*max(w,h)/2)
        self.piece(key,draw,round(x-pad),round(y-pad))

    def tie(self,a,b):
        """A thread between two pins. It hangs down a little."""
        x,y=min(a[0],b[0])-8,min(a[1],b[1])-8
        w,h=abs(a[0]-b[0])+16,40
        color=str(self.accent)
        def draw():
            spots=[(a[0]-x+(b[0]-a[0])*t/12,a[1]-y+(b[1]-a[1])*t/12+18*(1-(t/6-1)**2)) for t in range(13)]
            return poster.wire((w,h),list(zip(spots,spots[1:])),color)
        self.piece((theme.version,'tie',a,b),draw,x,y)
        for spot in (a,b):self.pinned(*spot)

    def mark_copied(self):
        self.copied=True
        self.refresh()
        def back():
            self.copied=False
            self.refresh()
        self.c.after(1200,back)

class WantedImport(WantedCanvas):
    """Drawing for Import's Board."""

    def wanted(self):
        self.colors_of_paper()
        w,end=self.w,self.h-24
        side=max(226,min(330,int(w*.26)))
        width=w-48-side-30
        self.heading(24,30,width,'Your scans',26,self.fg,self.muted,CINZEL)
        self.strips(24,58,width,end-58)
        x=w-24-side
        self.put('.panel',x,14,side,end-14,self.card,self.line)
        self.words('h3',x+20,40,'From a file',20,self.fg,CINZEL,side-40)
        self.source(x+20,68,side-40,end-16,self.fg,self.muted,self.line,self.bg,self.accent,self.bg)

    def strips(self,x,y,w,h):
        """A torn strip of paper for each scan."""
        if not self.scans:
            self.torn('.row',x,y,w,92,'trbl')
            self.words('.row .name',x+24,y+34,'No scans yet',20,self.ink,CINZEL,w-48)
            self.words('.row .note',x+24,y+62,'Run a scan, or choose a file.',13,self.soft,width=w-48)
            return
        if self.window(TORN+GAP,h+GAP,x+w-16,y,h):w-=28
        for i,(stamp,path) in enumerate(self.scans[self.first:self.first+self.fits]):
            yy=y+i*(TORN+GAP)
            here=path.resolve()==self.a.records.path
            on=('on',) if here else ()
            found=self.contents(path,stamp)
            agents,flags=found or ([],0)
            self.torn('.row',x,yy,w,TORN,'trbl',self.first+i+2,on)
            right=x+w-122
            if here:self.ink_stamp('.row .note',f'here {i}',right,yy+16,106,46,'On screen',None,self.red,-4,14)
            else:self.ink_stamp('.button',f'open {i}',right+10,yy+17,90,44,'Open',lambda p=path:self.a.open_scan(p),self.ink,2 if i%2 else -2,17,bool(self.free and found))
            left=x+26
            total=right-12-left
            name=min(310,total) if total<430 else max(220,min(310,int(total*.44)))
            self.words('.row .name',left,yy+29,scan_library.title(path),21,self.ink,CINZEL,name-10,states=on)
            facts=f"{len(agents)} agent{'' if len(agents)==1 else 's'}, saved {when(stamp)}" if found else 'This file cannot be read'
            self.words('.row .note',left,yy+54,facts,13,self.soft if found else self.red,width=name-10,states=on)
            if not found:continue
            words=f'{flags} to review' if flags else ''
            size=self.wide('.row .flags',words,14)+18 if words else 0
            if words and total-name>=size:self.words('.row .flags',right-8,yy+TORN/2,words,14,self.red,anchor='e',states=on)
            photos=[(n,photo) for n in agents[:12] if (photo:=self.a.records.assets.source(n))]
            for j,(n,photo) in enumerate(photos[:max(0,int((total-name-size)//50))]):
                self.printed(('face',n),photo,left+name+j*50,yy+16,46,46)
