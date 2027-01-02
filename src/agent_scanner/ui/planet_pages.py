"""The Stage's Activity and Import: see-through panels under the stars."""
from tkinter import ttk

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from agent_scanner.scanning import scan_library
from agent_scanner.ui import boxes, css, portraits, problem_report, theme, timing
from agent_scanner.ui.formatting import when
from agent_scanner.ui.scan_bar import BAR

# A scan in the list, and the room under it.
CARD,GAP=84,10
SLIM='Slim.Vertical.TScrollbar'

def slim(widget,back,thumb):
    """A thin scrollbar without arrows. Returns the name of its look."""
    style=ttk.Style(widget)
    style.layout(SLIM,[('Vertical.Scrollbar.trough',{'sticky':'ns','children':[('Vertical.Scrollbar.thumb',{'expand':'1','sticky':'nswe'})]})])
    style.configure(SLIM,background=thumb,troughcolor=back,bordercolor=back,lightcolor=thumb,darkcolor=thumb,arrowsize=6,gripcount=0,borderwidth=0,relief='flat')
    style.map(SLIM,background=[('disabled',back),('active',theme.token('--accent'))])
    return SLIM

def round_face(photo,size,line,back,color):
    """A portrait in a circle with a thin line around it."""
    s=3
    full=size*s
    im=Image.new('RGBA',(full,full))
    def disc(edge,what):
        mask=Image.new('L',im.size)
        ImageDraw.Draw(mask).ellipse((edge*s,edge*s,full-1-edge*s,full-1-edge*s),fill=255)
        im.paste(what,(0,0),mask)
    disc(0,Image.new('RGBA',im.size,color))
    face=Image.new('RGBA',im.size,back)
    side=round(full-2*line*s)
    art=portraits.fit(photo,(side,side)).convert('RGBA')
    face.alpha_composite(art,(round(line*s),round(line*s)))
    disc(line,face)
    return im.resize((size,size),Image.Resampling.BOX)

class PlanetCanvas:
    """What both pages have in common. Panels are see-through, so buttons on them need a copy of what is behind."""

    def on_sky(self):
        """Comes before anything is drawn."""
        # Only what is still on the page is kept.
        self.glazed,self.old_glass={},getattr(self,'glazed',{})
        self.scene=()
        if self.view is not None:self.view=self.view.copy()
        thumb,back=(theme.solid((*css.color(str(color))[:3],solid),self.bg) for color,solid in ((self.muted,190),(self.line,120)))
        self.bar_colors=back,thumb
        bar=getattr(self,'row_scroll',None) or getattr(self,'bar',None)
        if isinstance(bar,ttk.Scrollbar):
            name=slim(bar,back,thumb)
            for one in (bar,getattr(self,'log_scroll',None)):
                if one is not None and str(one.cget('style'))!=name:one.configure(style=name)

    def dress(self,look,key,x,y,w,h):
        super().dress(look,key,x,y,w,h)
        if self.view is None or boxes.simple(look) or w<150 or h<40:return
        at=theme.version,key,w,h
        sheet=self.old_glass.get(at) or boxes.paint(look,w,h,self.edges,theme.style.picture)
        self.glazed[at]=sheet
        self.view.paste(sheet,(x,y),sheet)
        self.scene+=(at,x,y),

    def panel(self,x,y,w,h):self.put('.panel',*map(round,(x,y,w,h)),self.card,self.line,18)

    def round_photo(self,photo,x,y,size,on=False):
        color=self.accent if on else self.line
        self.piece((theme.version,'round',id(photo),size,on),lambda:round_face(photo,size,1.5,css.color(theme.token('--face') or str(self.card)),css.color(str(color))),round(x),round(y))

class PlanetActivity(PlanetCanvas):
    """Drawing for Activity's Board: four readouts on the sky, the timeline, the log and the latest screenshot."""
    framed=None
    frames=0

    def planet(self):
        self.on_sky()
        d=self.data
        left,right=28,self.w-28
        end=self.h-BAR-8
        small=self.h<620
        y=2 if small else 8
        high=58 if small else 74
        cell=(right-left)/4
        for i,(title,value) in enumerate((('Scan time',timing.clock(d.total) if d else '—'),('Per agent',f'{d.average:.1f} s' if d and d.average else '—'),
                ('Slowest',d.slowest.title if d and d.slowest else '—'),('Read again',(f"{d.retries} item{'' if d.retries==1 else 's'}" if d.retries else 'None') if d else '—'))):
            x=left+i*cell
            if i:self.rule(x,y+8,1,high-16)
            x+=26 if i else 4
            self.words('.note',x,y+high*.28,title,13,self.muted,width=cell-34)
            self.words('.time' if not i else '.fact',x,y+high*.66,value,22 if small else 27,self.fg,width=cell-34)
        y+=high+(8 if small else 14)
        side=round(min(460,max(262,(right-left)*.321)))
        width=right-left-side-16
        self.panel(left,y,width,end-y)
        self.words('h2',left+20,y+28,'Timeline',17,self.accent)
        self.choices(left+width-16,y+13)
        self.timeline(left+20,y+54,width-40,end-y-62,self.fg,self.muted,self.line,self.card,'round')
        x=right-side
        frame=self.a.last_frame
        split=end if frame is None else y+round((end-y-16)*.523)
        self.panel(x,y,side,split-y)
        self.words('h3',x+20,y+28,'Event log',17,self.accent)
        narrow=side<350
        edge=x+side-14
        for key,title,size,fn in (('report','Report' if narrow else 'Report a problem',74 if narrow else 142,lambda:problem_report.show(self.a)),('copy','Copy',66,self.copy)):
            self.push('.button',key,edge-size,y+13,size,30,title,fn,size=13)
            edge-=size+6
        self.show_log(x+20,y+54,side-30,split-y-68,self.card,self.fg)
        if frame is not None:self.latest(frame,x,split+16,side,end-split-16)

    def choices(self,right,y):
        for key,title,width in (('step','By step',82),('agent','By agent',92)):
            right-=width
            here=self.by==key
            self.push('.button','by '+key,right,y,width-6,30,title,lambda k=key:self.choose(k),size=13,states=('on',) if here else ())

    def latest(self,frame,x,y,w,h):
        """The latest screenshot, with round corners."""
        self.panel(x,y,w,h)
        self.words('.note',x+20,y+24,self.a.capture_title,13,self.muted,width=w-40)
        if frame is not self.framed:
            self.framed=frame
            self.frames+=1
        room=w-40,max(20,h-56)
        k=min(room[0]/frame.width,room[1]/frame.height)
        size=max(1,round(frame.width*k)),max(1,round(frame.height*k))
        def draw():
            im=ImageOps.fit(frame.convert('RGB'),size,Image.Resampling.LANCZOS).convert('RGBA')
            im.putalpha(boxes.mask(*size,10))
            return im
        left,top=round(x+(w-size[0])/2),round(y+40+(room[1]-size[1])/2)
        self.mark('.capture',left,top,*size)
        self.piece((theme.version,'shot',self.frames,size),draw,left,top)

    def colored(self,x,y,w,pieces):
        """A bar with round ends. pieces are (width, color)."""
        pieces=tuple((round(size,1),str(color)) for size,color in pieces)
        w=max(3,round(w))
        def draw():
            n=4
            im=Image.new('RGBA',(w*n,12*n))
            pen=ImageDraw.Draw(im)
            at=0
            for i,(size,color) in enumerate(pieces):
                gap=1.5 if i<len(pieces)-1 and size>4 else 0
                pen.rectangle((at*n,0,max(at+.6,at+size-gap)*n,12*n),color)
                at+=size
            shape=Image.new('L',im.size)
            ImageDraw.Draw(shape).rounded_rectangle((0,0,w*n-1,12*n-1),min(6,w/2)*n,255)
            im.putalpha(Image.composite(im.getchannel('A'),Image.new('L',im.size),shape))
            return im.resize((w,12),Image.Resampling.BOX)
        self.piece((theme.version,'bar',w,pieces),draw,round(x),round(y-6))

    def dot(self,x,y,color):
        def draw():
            im=Image.new('RGBA',(40,40),str(color)+'00')
            ImageDraw.Draw(im).ellipse((0,0,39,39),str(color))
            return im.resize((10,10),Image.Resampling.BOX)
        self.piece((theme.version,'dot',str(color)),draw,round(x),round(y-5))

class PlanetImport(PlanetCanvas):
    """Drawing for Import's Board: a landing place for a file, beside a card for each scan."""

    def planet(self):
        self.on_sky()
        left,right,end=28,self.w-28,self.h-24
        side=round(min(420,max(250,self.w*.28)))
        self.panel(left,14,side,end-14)
        self.words('h3',left+24,42,'From a file',17,self.accent,width=side-48)
        self.landing(left+24,66,side-48,end-20)
        x=left+side+16
        wide=right-x
        self.heading(x+8,32,wide-16,'Your scans',17,self.accent,self.muted,None)
        self.cards(x,56,wide,end-56)

    def landing(self,x,y,w,end):
        from agent_scanner.ui.import_view import ABOUT, NOTES
        for i,line in enumerate(ABOUT):self.words('.note',x,y+8+i*20,line,14,self.muted,width=w)
        y+=48
        folder=end-44
        notes=NOTES if self.free else ('Wait for the scan to finish first.',)
        # The picture gives way first when the window is short.
        tall=min(330,folder-y-50-34-18*len(notes))
        if tall>=90:
            own=theme.look(self.named('.well')).color
            arrow=theme.solid(own,self.bg) if own else self.accent
            self.usually('.well',{'color':css.color(str(arrow))})
            words=tall>=170
            def draw():self.piece((theme.version,'land',w,tall,words,str(arrow)),lambda:landing_art(w,tall-(34 if words else 0),css.color(str(arrow)),css.color(theme.token('--rim'))),x,y)
            if self.put('.well',x,y,w,tall,draw=draw) and words:self.words('.note',x+w/2,y+tall-18,'Agent Scanner JSON',14,self.muted,width=w,anchor='center')
            y+=tall+14
        self.push('.file','file',x,y,w,50,'Choose file…',self.a.import_file,enabled=self.free,size=17)
        y+=70
        for i,line in enumerate(notes):
            if y+i*18<folder-10:self.words('.note',x+w/2,y+i*18,line,13,self.muted,width=w,anchor='center')
        self.push('.button','folder',x,folder,w,42,'Open scan folder',self.a.open_scan_folder,size=14)

    def cards(self,x,y,w,h):
        if not self.scans:
            self.panel(x,y,w,CARD)
            self.words('.row .name',x+22,y+32,'No scans yet',19,self.fg,width=w-44)
            self.words('.row .note',x+22,y+57,'Run a scan, or choose a file.',13,self.muted,width=w-44)
            return
        if self.window(CARD+GAP,h+GAP,x+w-6,y,h):w-=20
        for i,(stamp,path) in enumerate(self.scans[self.first:self.first+self.fits]):
            yy=y+i*(CARD+GAP)
            here=path.resolve()==self.a.records.path
            on=('on',) if here else ()
            found=self.contents(path,stamp)
            agents,flags=found or ([],0)
            self.put('.row',x,yy,w,CARD,self.card,self.accent if here else self.line,18,on)
            edge=x+w-20
            if here:
                self.words('.row .note',edge,yy+CARD/2,'On screen',14,self.accent,anchor='e',states=on)
                edge-=self.wide('.row .note','On screen',14)+18
            else:
                self.push('.button',f'open {i}',edge-76,yy+24,76,36,'Open',lambda p=path:self.a.open_scan(p),enabled=bool(self.free and found),size=14)
                edge-=94
            left=x+22
            total=edge-left
            name=min(300,total) if total<440 else max(226,min(290,total*.36))
            self.words('.row .name',left,yy+32,scan_library.title(path),19,self.fg,width=name-12,states=on)
            facts=f"{len(agents)} agent{'' if len(agents)==1 else 's'}, saved {when(stamp)}" if found else 'This file cannot be read'
            self.words('.row .note',left,yy+57,facts,13,self.muted if found else self.warn,width=name-12,states=on)
            if not found:continue
            words=f'{flags} to review' if flags else ''
            size=self.wide('.row .flags',words,13)+20 if words else 0
            if words and total-name>=size:self.words('.row .flags',edge,yy+CARD/2,words,13,self.warn,anchor='e',states=on)
            photos=[photo for n in agents[:14] if (photo:=self.a.records.assets.source(n))]
            for j,photo in enumerate(photos[:max(0,int((total-name-size+6)//50))]):self.round_photo(photo,left+name+j*50,yy+20,44)

def landing_art(w,h,arrow,rim):
    """An arrow coming down onto a ring of light."""
    n=2
    k=min(w/316,h/262)
    im=Image.new('RGBA',(w*n,h*n),tuple(rim[:3])+(0,))
    cx,cy=w*n/2,(h-40*k)*n
    def flat(rx,ry,line,solid,blur=0,dashes=()):
        layer=Image.new('L',im.size)
        pen=ImageDraw.Draw(layer)
        box=(cx-rx*k*n,cy-ry*k*n,cx+rx*k*n,cy+ry*k*n)
        for a,b in dashes or ((0,360),):pen.arc(box,a,b,round(255*solid),max(1,round(line*k*n)))
        if blur:layer=layer.filter(ImageFilter.GaussianBlur(blur*k*n))
        im.alpha_composite(tinted(rim,layer))
    # The light goes up from the ring, and is gone before it gets to the top.
    top=max(0,cy-196*k*n)
    light=Image.new('L',im.size)
    ramp=Image.new('L',(1,256))
    ramp.putdata([round(96*(v/255)**1.4) for v in range(256)])
    shape=Image.new('L',im.size)
    pen=ImageDraw.Draw(shape)
    pen.polygon((cx-82*k*n,top,cx+82*k*n,top,cx+110*k*n,cy,cx-110*k*n,cy),255)
    pen.ellipse((cx-110*k*n,cy-25*k*n,cx+110*k*n,cy+25*k*n),255)
    tall=max(1,round(cy+25*k*n-top))
    light.paste(ramp.resize((im.width,tall)),(0,round(top)))
    light=Image.composite(light,Image.new('L',im.size),shape)
    im.alpha_composite(tinted(arrow,light))
    flat(152,37,1.2,.4,dashes=[(a,a+32) for a in range(8,368,45)])
    flat(110,25,8,.55,7)
    flat(110,25,2.2,1)
    layer=Image.new('L',im.size)
    pen=ImageDraw.Draw(layer)
    low=cy-50*k*n
    def line(*xy):
        xy=[(cx+x*k*n,low+y*k*n) for x,y in xy]
        pen.line(xy,255,round(7*k*n),'curve')
        r=3.5*k*n
        for x,y in xy:pen.ellipse((x-r,y-r,x+r,y+r),255)
    line((0,-98),(0,-3))
    line((-36,-36),(0,0),(36,-36))
    im.alpha_composite(tinted(arrow,layer))
    return im.resize((w,h),Image.Resampling.LANCZOS)

def tinted(color,mask):
    im=Image.new('RGBA',mask.size,tuple(color[:3])+(0,))
    im.putalpha(mask)
    return im
