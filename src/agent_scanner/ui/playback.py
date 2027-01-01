"""The banner and the cassette reels. Moves existing canvas items without rebuilding the dashboard."""
import math
import time
from functools import lru_cache

from PIL import Image, ImageOps

from agent_scanner.paths import ASSETS
from agent_scanner.ui import theme

@lru_cache(maxsize=3)
def slide(i):
    with Image.open(ASSETS/'slides'/f'{i+1:02}.webp') as im:
        return im.convert('RGB')

class Player:
    def __init__(self,layout):
        self.ui=layout
        self.canvas=c=layout.c
        self.index=0
        self.transition=None
        self.angle=0
        self.tick=None
        self.drag=None
        self.auto=None
        self.photos={}
        self.size=None
        self.frames={}
        self.spokes=[]
        # Whether the dashboard has a banner or a deck.
        self.wanted=False
        c.bind('<ButtonPress-1>',self.press,add='+')
        c.bind('<ButtonRelease-1>',self.release,add='+')

    def showing(self):
        return self.ui.visible and self.wanted and not self.ui.a.closing

    def spinning(self):
        """The reels turn from the start of a scan until it ends, except while it is paused."""
        a=self.ui.a
        return self.showing() and a.running and not a.signing_in and not a.paused

    def press(self,e):
        self.drag=e.x if self.showing() and self.ui.a.artwork and self.size and e.y<self.size[1]-35 else None

    def release(self,e):
        start,self.drag=self.drag,None
        if start is not None and abs(e.x-start)>38:self.swipe(1 if e.x<start else -1)

    def stop(self):
        for job in (self.tick,self.auto):
            if job is not None:self.canvas.after_cancel(job)
        self.tick=self.auto=self.drag=self.transition=None
        self.spokes=[]

    def schedule(self):
        if self.auto is not None:self.canvas.after_cancel(self.auto)
        self.auto=self.canvas.after(15000,self.advance)

    def advance(self):
        self.auto=None
        self.swipe(1)

    def photo(self,i):
        if i not in self.photos:
            im=ImageOps.fit(slide(i),self.size,method=Image.Resampling.LANCZOS,centering=(.5,(.46,.43,.33)[i]))
            self.photos[i]=self.ui.photo(im)
        return self.photos[i]

    def banner(self,w,h,under=35):
        """The key art. under is how far it goes on behind the deck."""
        if not self.ui.a.artwork:
            self.stop()
            return
        if self.size!=(w,h+under):
            self.size=(w,h+under)
            self.photos.clear()
        self.canvas.create_image(0,0,image=self.photo(self.index),anchor='nw',tags='outgoing')
        if self.transition:
            direction,start=self.transition
            self.incoming(direction)
            self.move(time.monotonic())
        if self.auto is None:self.schedule()
        ui=self.ui
        dark,light=theme.Fixed(theme.token('--deck')),theme.Fixed(theme.token('--label'))
        ui.button('previousArt',w-153,h-48,34,30,'◀',lambda:self.swipe(-1),dark,light)
        ui.button('nextArt',w-59,h-48,34,30,'▶',lambda:self.swipe(1),dark,light)
        ui.box(w-118,h-48,58,30,dark)
        ui.text(w-109,h-33,f'{self.index+1} / 3',13,light,'DM Mono')

    def incoming(self,direction):
        c=self.canvas
        c.create_image(self.size[0]*direction,0,image=self.photo((self.index+direction)%3),anchor='nw',tags='incoming')
        c.tag_lower('incoming','outgoing')

    def swipe(self,direction):
        if not self.showing() or not self.ui.a.artwork or self.transition or not self.size:return
        self.incoming(direction)
        self.transition=(direction,time.monotonic())
        self.schedule()
        self.run()

    def move(self,now):
        direction,start=self.transition
        t=min(1,(now-start)/.47)
        dx=round(self.size[0]*direction*t*t*(3-2*t))
        self.canvas.coords('outgoing',-dx,0)
        self.canvas.coords('incoming',self.size[0]*direction-dx,0)
        if t>=1:
            self.index=(self.index+direction)%3
            self.transition=None
            self.canvas.delete('outgoing')
            self.canvas.addtag_withtag('outgoing','incoming')
            self.canvas.dtag('incoming','incoming')
            self.ui.refresh()

    def reel(self,x,y):
        self.spokes.append(self.canvas.create_image(x,y))

    def rotate(self):
        if self.spokes:
            frame=self.turned(round(self.angle*90/math.tau)%90)
            for item in self.spokes:self.canvas.itemconfigure(item,image=frame)

    def turned(self,index):
        """The reel at one of its 90 angles."""
        if index not in self.frames:
            dark,light,first=(theme.Fixed(theme.token(n)) for n in ('--deck','--label','--first'))
            im=Image.new('RGB',(224,224),dark)
            pen=theme.Ink(im)
            pen.ellipse((4,4,219,219),light)
            pen.ellipse((44,44,179,179),dark)
            for i in range(6):
                a=index*math.tau/90+i*math.pi/3
                s,c=math.sin(a),math.cos(a)
                pen.polygon([(112+4*(c*r-s*u),112+4*(s*r+c*u)) for u,r in
                             ((-3,10),(3,10),(4,19),(-4,19))],first if not i else light)
            self.frames[index]=self.ui.photo(im.resize((56,56),Image.Resampling.LANCZOS))
        return self.frames[index]

    def run(self):
        if self.tick is not None:return
        self.last=time.monotonic()
        self.frame()

    def frame(self):
        self.tick=None
        if not self.showing():return
        now=time.monotonic()
        if self.transition:self.move(now)
        if self.spinning():
            self.angle=(self.angle+min(.1,now-self.last)*2.2)%math.tau
            self.rotate()
        self.last=now
        # Keep checking through a pause, so the reels turn again when the scan resumes.
        if self.transition or self.ui.a.running:self.tick=self.canvas.after(30,self.frame)
