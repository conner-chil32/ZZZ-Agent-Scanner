"""The Lineup's Activity and Import: agents and scans pegged to threads."""
from tkinter import ttk

from PIL import Image, ImageDraw, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.scanning import scan_library
from agent_scanner.ui import css, lettering, pegs, portraits, scenery, theme, timing
from agent_scanner.ui.formatting import when
from agent_scanner.ui.pegs import INK, Thread, tilt
from agent_scanner.ui.planet_pages import slim
from agent_scanner.ui.scan_bar import BAR
from agent_scanner.ui.sections import BOX
from agent_scanner.ui.typography import F, font
from agent_scanner.ui.wanted_pages import ruled

ZEN='Zen Dots'
# Paper is drawn at twice its size, so it is smooth when it hangs crooked.
Z=2
DARK='#171017'

def zen():
    """The font of names and numbers."""
    return lettering.face_of(css.Look({'font-family':(ZEN,)}))

def plain():
    """The usual font, as a function that gives it at a size."""
    return lambda size:font(F,size)

def strand():
    """The color of threads. Light places need a darker one."""
    lit,deep=theme.token('--lit'),theme.token('--depth')
    return lit if theme.mode else scenery.mix(lit,deep,.7)

class Slip:
    """A piece of paper to write on, in the looks that a page's parts have."""

    def __init__(self,page,im,x,y,back,states=()):
        self.page,self.im,self.x,self.y,self.back,self.states=page,im,x,y,back,states
        self.pen=ImageDraw.Draw(im)

    def write(self,part,x,y,value,size,color,face=None,width=None,anchor='lm'):
        """A line in a part's look. Returns its width."""
        page=self.page
        look=css.Look()
        if part:
            if page.is_hidden(part):return 0
            usual={'color':css.color(str(color)),'font-size':size,'font-family':(ZEN if face else 'Montserrat',),'font-weight':not face,'font-style':False,'text-transform':'none'}
            page.usually(part,usual,self.states)
            look=theme.look(page.named(part),*self.states)
            if look.color:color=theme.solid(look.color,self.back)
            if any(k in look for k in ('font-family','font-weight','font-style')):face=lettering.face_of(css.Look({**usual,**look}))
            size=look.font_size or size
            value=page.case(look,value)
        face=face or plain()
        value=str(value)
        while width and size>8.5 and face(size*Z).getlength(value)>width*Z:size-=.5
        f=face(size*Z)
        if width:value=scenery.cut(value,f,width*Z)
        self.pen.text((x*Z,y*Z),value,str(theme.readable(str(color),str(self.back))),f,anchor=anchor)
        wide=f.getlength(value)/Z
        if part:page.mark(page.named(part),self.x+x-{'l':0,'m':wide/2,'r':wide}[anchor[0]],self.y+y-size*.6,wide,size*1.2)
        return wide

    def paste(self,photo,x,y,w,h,center=None):
        """A picture on a dark square."""
        box=tuple(round(v*Z) for v in (x,y,x+w,y+h))
        size=box[2]-box[0],box[3]-box[1]
        self.pen.rectangle((box[0],box[1],box[2]-1,box[3]-1),DARK)
        if photo is None:return
        photo=photo.convert('RGBA')
        art=ImageOps.fit(photo,size,Image.Resampling.LANCZOS,centering=center) if center else ImageOps.contain(photo,size,Image.Resampling.LANCZOS)
        self.im.paste(art,(box[0]+(size[0]-art.width)//2,box[1]+(size[1]-art.height)//2),art)

class PeggedCanvas:
    """Threads and paper, for pages drawn by a Painter."""
    kept=None

    def unpack(self):
        """Comes before anything is drawn."""
        # Pictures with something see-through in them, which buttons need a copy of. Only what was on the page is kept.
        before,self.used_art=getattr(self,'used_art',set()),set()
        self.kept={k:v for k,v in (self.kept or {}).items() if k in before}
        self.laid=[]
        # For parts with a look of their own. See PlanetCanvas.
        self.glazed,self.old_glass={},getattr(self,'glazed',{})
        self.scene=()
        if self.view is not None:self.view=self.view.copy()
        self.paper,self.lit,self.deep=(theme.Fixed(theme.token(n)) for n in ('--photo','--lit','--depth'))
        self.ink=theme.Fixed(INK if scenery.light(self.paper) else '#ffffff')
        self.soft=theme.Fixed(pegs.quiet(str(self.paper)))
        self.alarm=theme.Fixed('#a8480a' if scenery.light(self.paper) else theme.token('--warn'))
        thumb,back=(theme.solid((*css.color(str(color))[:3],solid),self.bg) for color,solid in ((self.accent,200),(self.line,120)))
        self.bar_colors=back,thumb
        for bar in (getattr(self,'row_scroll',None),getattr(self,'log_scroll',None),getattr(self,'bar',None)):
            if isinstance(bar,ttk.Scrollbar):
                name=slim(bar,back,thumb)
                if str(bar.cget('style'))!=name:bar.configure(style=name)

    def lay(self,key,draw,x,y):
        """A picture that is kept, and that buttons on top of it can copy."""
        key='laid',theme.version,*key
        # The Style Editor wants to know where every part is, each time.
        if key not in self.kept or self.known is not None:self.kept[key]=draw()
        art=self.kept[key]
        self.used_art.add(key)
        x,y=round(x),round(y)
        # There is room beside the page in the Style Editor.
        if x+art.width>self.w and x<self.w:
            art=art.crop((0,0,self.w-x,art.height))
            key+=self.w,x
        if x<0:
            art=art.crop((-x,0,art.width,art.height))
            key+=x,
            x=0
        self.laid.append((x,y,art))
        self.piece(key,lambda:art,x,y)

    def threads(self,*lines,name=''):
        """Threads, or loose ends as (points, width, strength)."""
        found=[l for line in lines for l in (line.both() if isinstance(line,Thread) else [line])]
        im,x,y=pegs.strings(found,strand(),1,True if theme.mode else .35)
        self.lay(('threads',name,x,y,im.size,repr([p[0] for p,_,_ in found]+[p[-1] for p,_,_ in found])),lambda:im,x,y)

    def under_button(self,x,y,w,h):
        """What is on the page at a place, as a picture."""
        back=Image.new('RGBA',(w,h),str(self.under(x+w/2,y+h/2) or self.bg))
        if self.view is not None:back.paste(self.view.crop((x,y,x+w,y+h)))
        for a,b,art in self.laid:
            if a<x+w and b<y+h and a+art.width>x and b+art.height>y:
                layer=Image.new('RGBA',(w,h))
                layer.paste(art,(a-x,b-y))
                back.alpha_composite(layer)
        return back

    def hang(self,key,part,x,y,w,h,angle,draw,bright=False,at=(.5,),states=(),edge=None):
        """Paper that hangs with the middle of its top edge at a place. draw(slip) writes on it. Returns whether it is shown."""
        if part and self.is_hidden(part):return False
        x,w,h=round(x-w/2),round(w),round(h)
        y=round(y)
        own=False
        if part:
            name=self.named(part)
            self.mark(name,x,y,w,h)
            usual=css.Look({'fill':css.color(str(self.deep if bright else self.paper)),'border-radius':0})
            self.usually(part,usual,states)
            look=theme.look(name,*states)
            own=any(k in look for k in BOX)
            if own:self.dress(css.Look({**usual,**look}),(name,states),x,y,w,h)
        back=self.under(x+w/2,y+h/2) if own else self.deep if bright else self.paper
        def art():
            size=w*Z,h*Z
            tile=Image.new('RGBA',size) if own else pegs.hot(*size,self.paper,pegs.warm(self.lit,self.deep),self.deep,3*Z) if bright else Image.new('RGBA',size,scenery.rgb(edge or self.paper)+(255,))
            if edge and not own:tile.paste(Image.new('RGBA',(size[0]-6*Z,size[1]-6*Z),scenery.rgb(self.paper)+(255,)),(3*Z,3*Z))
            draw(Slip(self,tile,x,y,str(back),states))
            if own:return tile.reduce(Z)
            return pegs.pinned(tile,angle,str(self.deep),Z,at)[0].reduce(Z)
        full=(key,w,h,angle,bright,states,str(edge),own)
        # Where its corner is depends on how much room it needs to be crooked.
        pad=0 if own else pegs.room((w*Z,h*Z),angle,Z)//Z
        self.lay(full,art,x-pad,y-pad)
        return True

    def peg_button(self,part,key,x,y,w,h,text,fn,angle=0,bright=False,size=14,big=False,enabled=True):
        """A tag that can be clicked. One with a look of its own is a plain button."""
        name=self.named(part)
        x,y,w,h=map(round,(x-w/2,y,w,h))
        if ruled(name,'background','border','opacity'):
            self.push(part,key,x,y,w,h,text,fn,enabled=enabled,size=size)
            return
        ink='#ffffff' if bright else str(self.ink)
        self.usually(part,{'fill':css.color(str(self.deep if bright else self.paper)),'color':css.color(ink),'font-size':size,'font-family':(ZEN if big else 'Montserrat',),'font-weight':not big,'font-style':False})
        look=theme.look(name)
        if ruled(name,'color'):ink=str(theme.solid(look.color,self.paper))
        face=lettering.face_of(look) if ruled(name,'font-family') else zen() if big else plain()
        if ruled(name,'font-size'):size=look.font_size
        words=self.case(look,text) if ruled(name,'text-transform') else text
        self.mark(name,x,y,w,h)
        pad=pegs.room((w*Z,h*Z),angle,Z)//Z
        skins=[]
        for hot in (False,True):
            at=theme.version,'pegged',part,key,words,ink,size,enabled,hot,bright,x,y,w,h,self.w,self.h
            if at not in self.panes:
                top,bottom=(scenery.mix('#ffffff',c,.25) if hot else c for c in (pegs.warm(self.lit,self.deep),str(self.deep)))
                tile=pegs.hot(w*Z,h*Z,str(self.paper),top,bottom,3*Z) if bright else Image.new('RGBA',(w*Z,h*Z),scenery.rgb(scenery.mix(str(self.lit),str(self.paper),.3) if hot else str(self.paper))+(255,))
                room=size
                while room>9 and face(room*Z).getlength(words)>(w-16)*Z:room-=.5
                ImageDraw.Draw(tile).text((w*Z/2,(h/2+1)*Z),words,ink,face(room*Z),anchor='mm')
                art=pegs.pinned(tile,angle,str(self.deep),Z)[0].reduce(Z)
                if not enabled:art.putalpha(art.getchannel('A').point(lambda v:v*2//5))
                back=self.under_button(x-pad,y-pad,*art.size)
                back.alpha_composite(art)
                self.panes[at]=self.photo(back.convert('RGB'))
            self.shown_panes.add(at)
            skins.append(self.panes[at])
        color=str(self.paper)
        self.commands[key]=fn
        self.place_button(key,x-pad,y-pad,skins[0].width(),skins[0].height(),dict(text='',font=self.font(13),bg=color,fg=color,activebackground=color,activeforeground=color,disabledforeground=color,
            highlightbackground=color,highlightcolor=color,anchor='center',padx=0,cursor='hand2' if enabled else '',state='normal' if enabled else 'disabled'),skins)
        self.used.add(key)

    def deep_words(self,part,value,x,y,w,size,angle=-3):
        """Large letters with depth. y is where they stand."""
        if self.is_hidden(part):return
        usual={'color':css.color(str(self.lit)),'font-size':size,'font-family':(ZEN,),'font-weight':False,'font-style':False,'text-transform':'uppercase'}
        self.usually(part,usual)
        look=theme.look(self.named(part))
        face=lettering.face_of(css.Look({**usual,**look}))
        color=css.hexa(look.color) if look.color else str(self.lit)
        size=look.font_size or size
        value=self.case(css.Look({**usual,**look}),value)
        im,(a,b),used=scenery.deep(value,face,round(size),round(w),color,str(self.deep),'#ffffff',angle)
        self.lay(('deep',part,value,color,size,w),lambda:im,x-a,y-b)
        self.mark(self.named(part),x,y-used*.85,min(w,im.width-2*a),used)

    def solid(self,part,x,y,w,h):
        """A dark box with a bright edge."""
        x,y,w,h=map(round,(x,y,w,h))
        def draw():
            self.c.create_rectangle(x,y,x+w,y+h,fill=self.card,outline=self.accent)
            self.plates.append((x,y,x+w,y+h,self.card))
        return self.put(part,x,y,w,h,self.card,self.accent,draw=draw)

def steps(longest):
    """How far apart to put lines that say how long something took."""
    return next((s for s in (1,2,5,10,20,30,60,120,300,600,1800) if longest/s<=5),3600)

class LineupActivity(PeggedCanvas):
    """Drawing for Activity's Board: agents hang from a thread, and the longer one took, the lower they are."""
    framed=None
    frames=0

    def pegged(self):
        self.unpack()
        w,end=self.w,self.h-BAR-8
        side=max(206,min(300,int(w*.229)))
        x=w-side-30
        wide=x-28
        log=max(88,min(106,int(end*.17)))
        top=end-log
        self.hanging(wide,top-30)
        self.below(wide,top-18)
        self.pegged_log(24,top,wide-24,log)
        self.numbers(x,side,end)

    def hanging(self,w,bottom):
        """The chart."""
        d=self.data
        rows=(d.rows if self.by=='agent' else d.steps) if d else ()
        wide,high=(58,76) if self.by=='agent' else (94,56)
        pitch=wide+13 if self.by=='agent' else wide+12
        left=48
        self.fits=max(1,int((w-left+6)//pitch))
        last=max(0,len(rows)-self.fits)
        # Keep up with a scan until the user goes back.
        self.first=last if self.live and self.follow_rows and self.by=='agent' else min(self.first,last)
        right=w
        if last:
            page,pages=-(-self.first//self.fits)+1,-(-len(rows)//self.fits)
            self.push('.button','later',right-30,6,30,30,'›',lambda:self.go(self.first+self.fits),enabled=self.first<last)
            self.words('.note',right-54,21,f'{page}/{pages}',13,self.fg,anchor='center')
            self.push('.button','earlier',right-108,6,30,30,'‹',lambda:self.go(self.first-self.fits),enabled=self.first>0)
            right-=128
        self.switch(right,7,self.fg if theme.mode else self.accent,self.bg if theme.mode else '#ffffff',self.card)
        title='Where the time goes' if self.live else 'How the time was spent'
        size=22 if w>800 else 17
        if self.measure(title,size,face=ZEN)>right-205:title='Time by agent' if self.by=='agent' else 'Time by step'
        self.words('h2',26,21,title,size,self.fg,ZEN,right-200)
        line=Thread(-10,58,w+18,47,5)
        self.threads(line)
        if not rows:
            self.no_timing(left,118,w-left-40)
            return
        # The ones shown fill the page, so the numbers beside it can differ from page to page.
        longest=max(r.total if self.by=='agent' else r[1] for r in rows[self.first:self.first+self.fits])
        drop=bottom-60-high-32
        scale=drop/longest
        step=steps(longest)
        faint=theme.Fixed(scenery.mix(str(self.line),str(self.bg),.55))
        for i in range(1,int(longest/step)+1):
            y=round(60+i*step*scale)
            self.rule(left,y,w-left,1,faint)
            self.words('.note',left-8,y,f'{i*step} s' if step<60 else f'{i*step//60} min',12,self.muted,anchor='e')
        self.plot=(left-12,40,w-left+30,bottom-24)
        self.list=(left-12,40,w-left+30,bottom-40)
        for i,row in enumerate(rows[self.first:self.first+self.fits],self.first):
            x=left+wide/2+2+(i-self.first)*pitch
            self.column(row,i,x,line.y(x),scale,wide,high)
            self.bars.append((x-pitch/2,x+pitch/2,i))

    def column(self,row,i,x,y,scale,wide,high):
        """Something that hangs as low as it took long."""
        hot=('hover',) if self.over==i else ()
        agent=self.by=='agent'
        title,total=(row.title,row.total) if agent else row[:2]
        parts=[(row.parts[p]*scale,self.colors[p]) for p in timing.PARTS] if agent else [(total*scale,self.colors[timing.part(title)])]
        down=y
        for length,color in parts:
            if length<.8:continue
            self.box(x-3,down,5,max(1,length-1.5)-1,color)
            down+=length
        foot=round(y+total*scale)
        self.box(x-5,y-7,10,13,self.deep)
        slow=agent and self.data.slowest is row
        edge=self.lit if slow or hot else None
        def photo(slip):
            slip.paste(self.a.records.assets.source(row.agent),4,4,wide-8,high-21,center)
            slip.write('.row .name',wide/2,high-9,title,10.5,self.ink,None,wide-6,'mm')
        def words(slip):
            lines=folded(title,wide-12,11.5)
            for j,part in enumerate(lines):slip.write('.row .name',wide/2,high/2+(j-(len(lines)-1)/2)*14+1,part,11.5,self.ink,None,wide-8,'mm')
        if agent and row.agent:
            source=self.a.records.assets.source(row.agent)
            center=portraits.center(source) if source else (.5,.5)
            self.hang(('agent',row.agent,id(source)),'.row',x,foot,wide,high,tilt(row.agent,4),photo,states=hot,edge=edge)
        else:self.hang(('step',title),'.row',x,foot,wide,high,tilt(title,3),words,states=hot,edge=edge)
        self.words('.row .value',x,foot+high+15,f'{total:.1f} s' if agent or total<100 else timing.clock(total),13,self.fg,anchor='center',states=hot)

    def below(self,w,y):
        """The key, and what there is to know about the one under the mouse."""
        d=self.data
        if not d or not (d.rows if self.by=='agent' else d.steps):return
        x=48
        rows=d.rows if self.by=='agent' else d.steps
        over=self.over is not None and self.over<len(rows)
        for part in timing.PARTS:
            size=self.wide('.note',part,13)
            if x+size+19>w-(330 if over else 0):break
            self.box(x,y-5,10,10,self.colors[part])
            self.words('.note',x+17,y,part,13,self.muted)
            x+=size+35
        if w-x<110:return
        words=self.detail(rows) if over or self.by=='step' else f'{d.slowest.title} took the longest.' if d.slowest and d.agents>1 else ''
        self.words('.note',x+8,y,words,13,self.fg,width=w-x-8)

    def pegged_log(self,x,y,w,h):
        self.solid('.panel',x,y,w,h)
        self.words('h3',x+14,y+19,'Log',15,self.fg,ZEN)
        self.log_buttons(x+w-4,y+6,w<420)
        self.show_log(x+14,y+36,w-18,h-42,self.under(x+w/2,y+h/2) or self.card,self.fg)

    def numbers(self,x,w,end):
        """How long the scan took, facts about it, and the latest screenshot."""
        d=self.data
        k=w/300
        self.words('.note',x,16,'Scan time so far' if self.live else 'Last run' if d and not self.a.meter else 'Scan time',13,self.muted)
        self.deep_words('.time',timing.clock(d.total) if d else '0:00',x,26+84*k,w,84*k)
        y=26+112*k
        if d:
            facts=[('Agents',str(d.agents)),('Per agent',f'{d.average:.1f} s' if d.average else '–'),('Most time',f'{d.top}, {d.share:.0%}' if d.top else '–'),
                ('Longest',f'{d.slowest.title}, {d.slowest.total:.1f} s' if d.slowest else '–'),('Read again',f"{d.retries} item{'' if d.retries==1 else 's'}" if d.retries else 'Nothing')]
            step=33 if end>560 else 25
            for title,value in facts:
                used=self.measure(title,13)
                self.words('.note',x,y+step/2,title,13,self.muted)
                self.words('.fact',x+w,y+step/2,value,13,self.fg,width=w-used-14,anchor='e')
                self.rule(x,y+step-1,w)
                y+=step
        frame=self.a.last_frame
        if frame is None:return
        gap=34 if end>560 else 20
        high=min(end-y-gap-4,(w-20)*9/16+42)
        if high<100:return
        if frame is not self.framed:
            self.framed=frame
            self.frames+=1
        wide=min(w,(high-42)*16/9+20)
        y+=gap
        a=x+w/2
        ends=[a-wide*.33,a+wide*.33]
        self.threads(*[([(v,y-gap+2),(v,y)],2,1) for v in ends],name='photo')
        title=self.a.capture_title
        def photo(slip):
            slip.paste(frame,10,10,wide-20,high-42)
            slip.write(None,wide/2,high-16,title,12.5,self.ink,None,wide-16,'mm')
        self.mark('.capture',a-wide/2,y,wide,high)
        self.hang(('shot',self.frames,title),None,a,y,wide,high,0,photo,at=(.17,.83))

def folded(value,width,size):
    """Words on as many lines as they need."""
    f=font(F,size*Z)
    lines=['']
    for word in str(value).split():
        line=(lines[-1]+' '+word).strip()
        if lines[-1] and f.getlength(line)>width*Z:lines.append(word)
        else:lines[-1]=line
    return lines[:3]

ROWS=121

class LineupImport(PeggedCanvas):
    """Drawing for Import's Board."""

    def pegged(self):
        self.unpack()
        w,h=self.w,self.h
        side=max(226,min(310,int(w*.236)))
        x=w-side-30
        wide=x-28
        self.deep_words('h2','Your scans',28,58,min(480,wide-80),44 if wide>600 else 34)
        if self.scans:self.words('.note',wide,26,f'{len(self.scans)} saved',13,self.muted,anchor='e')
        self.strung(wide,82,h)
        self.from_file(x,side,h)

    def strung(self,w,y,h):
        """A thread for each scan, with a tag and whoever is in it."""
        if not self.scans:
            line=Thread(-10,y,w+18,y-8,10)
            self.threads(line)
            def words(slip):
                slip.write('.row .name',20,30,'No scans yet',18,self.ink,zen(),260)
                slip.write('.row .note',20,58,'Run a scan, or choose a file.',13,self.soft,None,260)
            self.hang(('none',),'.row',182,line.y(182),300,84,-1.5,words)
            return
        room=h-y+6
        size=ROWS if room//ROWS*ROWS>room-60 or room<ROWS*2 else room/max(1,min(len(self.scans),round(room/ROWS)))
        size=min(ROWS+8,size)
        if self.window(size,room,w-6,y-18,h-y+2):w-=18
        for i,(stamp,path) in enumerate(self.scans[self.first:self.first+self.fits]):
            top=y+i*size
            line=Thread(-10,top,w+18,top-9-i*2%5,13)
            self.threads(line,name=f'scan {i}')
            here=path.resolve()==self.a.records.path
            on=('on',) if here else ()
            found=self.contents(path,stamp)
            agents,flags=found or ([],0)
            name=scan_library.title(path)
            wide=238 if w>620 else 196
            # A tag is as tall as what it says.
            high=86 if flags else 70
            facts=f"{len(agents)} agent{'' if len(agents)==1 else 's'}, {'saved ' if wide>200 else ''}{when(stamp)}" if found else 'This file cannot be read'
            def words(slip):
                ink,soft,alarm=('#ffffff',)*3 if here else (self.ink,self.soft,self.alarm)
                slip.write('.row .name',14,27,name,14.5,ink,zen(),wide-28)
                slip.write('.row .note',14,49,facts,12,soft if found else alarm,None,wide-28)
                if flags:slip.write('.row .flags',14,68,f'{flags} to review',12,alarm,None,wide-28)
            a=22+wide/2
            self.hang(('scan',str(path),facts,flags),'.row',a,line.y(a),wide,high,tilt(name,2),words,here,states=on)
            b=w-60
            if here:self.words('.row .note',b,line.y(b)+32,'On screen',14,self.accent,anchor='center',states=on)
            else:self.peg_button('.button',f'open {i}',b,line.y(b),84,40,'Open',lambda p=path:self.a.open_scan(p),tilt(name+'open',3),enabled=bool(self.free and found))
            start=22+wide+22
            count=max(0,int((b-54-start)//70))
            shown=[(n,photo) for n in agents[:14] if (photo:=self.a.records.assets.source(n))][:count]
            for j,(n,photo) in enumerate(shown):
                c=start+30+j*70
                self.hung_photo(n,photo,c,line.y(c),i)

    def hung_photo(self,n,photo,x,y,i):
        def draw(slip):
            slip.paste(photo,4,4,52,58,portraits.center(photo))
            slip.write(None,30,71,ck.display(n),9.5,self.ink,None,54,'mm')
        self.hang(('face',n,id(photo)),None,x,y,60,80,tilt(f'{n} {i}',4),draw)

    def from_file(self,x,w,h):
        """An empty place for a scan from somewhere else."""
        from agent_scanner.ui.import_view import ABOUT, NOTES
        line=Thread(x-58,56,self.w+10,44,8)
        self.threads(line,name='file')
        y=round(line.y(x+w/2))
        high=int(max(190,min(360,h-y-228)))
        bright=theme.Fixed('#ffffff' if theme.mode else str(self.deep))
        part=self.named('.well')
        self.usually('.well',{'color':css.color(str(bright))})
        own=theme.look(part).color
        arrow=theme.solid(own,self.bg) if own else bright
        small=high<300
        def dashed():
            im=Image.new('RGBA',(w+1,high+10))
            back=scenery.rgb(str(self.bg) if theme.mode else '#ffffff')
            pen=ImageDraw.Draw(im)
            pen.rectangle((0,8,w,high+8),back+(176,))
            color=scenery.rgb(bright)+(255,)
            for a in range(0,w,14):
                for b in (8,high+7):pen.rectangle((a,b,min(w,a+8),b+1),color)
            for b in range(8,high+8,14):
                for a in (0,w-1):pen.rectangle((a,b,a+1,min(high+8,b+8)),color)
            pen.rounded_rectangle((w/2-5,0,w/2+5,15),2,str(self.deep))
            return im
        shown=self.put('.well',x,y,w,high,'',draw=lambda:self.lay(('well',w,high,str(bright)),dashed,x,y-8))
        middle=x+w/2
        top=y+(24 if small else 44)
        if shown:
            def picture():
                im=Image.new('RGBA',(110*Z,112*Z))
                pen=ImageDraw.Draw(im)
                def at(*v):return [(a+6)*Z if i%2==0 else (a+4)*Z for i,a in enumerate(v)]
                pen.line(at(8,70,8,97,90,97,90,70),str(self.accent),7*Z,joint='curve')
                pen.line(at(49,2,49,66),str(arrow),7*Z)
                pen.line(at(27,43,49,66,71,43),str(arrow),7*Z,joint='curve')
                im=im.reduce(Z)
                return im.resize((82,84),Image.Resampling.LANCZOS) if small else im
            self.lay(('arrow',str(arrow),small),picture,middle-(41 if small else 55),top)
        b=top+(100 if small else 132)
        self.words('h3',middle,b,'From a file',20 if not small else 17,self.fg,ZEN,w-20,anchor='center')
        for i,text in enumerate(ABOUT):self.words('.note',middle,b+28+i*18,text,13,self.muted,width=w-16,anchor='center')
        if high>=330:self.words('.note',middle,b+80,'Agent Scanner JSON',13,self.muted,anchor='center')
        y+=high+36
        line=Thread(x-58,y+8,self.w+10,y-4,6)
        self.threads(line,name='choose')
        self.peg_button('.file','file',middle,line.y(middle),w-16,58,'Choose file…',self.a.import_file,-1.8,True,20,True,self.free)
        b=y+92
        for i,text in enumerate(NOTES if self.free else ('Wait for the scan to finish first.',)):self.words('.note',x+10,b+i*19,text,13,self.muted,width=w-10)
        self.push('.button','folder',x,min(h-54,b+46),w,36,'Open scan folder',self.a.open_scan_folder,size=13)
