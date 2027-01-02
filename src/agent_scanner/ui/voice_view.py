"""What is on screen while Kafka speaks: the window blurs, Kafka steps in front, and a thread moves with the voice."""
import math
import time
import tkinter as tk

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageTk

from agent_scanner.ui import lettering, portraits, poster, scenery, theme, voice_lines, windowbar
from agent_scanner.ui.steady import snapshot

# The size this was drawn for. Everything follows the window from there.
WIDE,HIGH=1326,820
# Seconds from the start of the sound. The window blurs and the thread is pulled tight while the sound rises. Kafka steps in, and the
# name follows. Everything is in place when the voice starts.
BLUR,PULL,HIT,NAME,START=.9,(.1,1),1.05,1.4,voice_lines.LEAD
LEAVE=.35
BODY=1176
FILTER=Image.Resampling.BICUBIC

def ease(v):return 1-(1-max(0,min(1,v)))**3

def thinned(im,share):
    return im if share>=1 else Image.merge('RGBA',(*im.split()[:3],im.getchannel('A').point(lambda v:int(v*max(0,share)))))

class Scene:
    """The pictures for one window size."""

    def __init__(self,base,art,spot,size,voice):
        self.voice=voice
        self.w,self.h=w,h=size
        bg,_,fg,_,_,accent=map(str,theme.palette(voice_lines.STYLE,theme.mode))
        self.accent=accent
        self.s=s=min(w/WIDE,h/HIGH)
        self.middle,self.line=w*900/WIDE,h*568/HIGH
        self.base=base.resize(size,FILTER) if base else Image.new('RGB',size,bg)
        self.back=self.backdrop(bg)
        self.figure,self.at=self.stand(art,spot) if art is not None else (None,(0,0))
        name=lambda size:ImageFont.truetype(str(lettering.FONT_DIR/'CinzelDecorative_900Black.ttf'),max(6,round(size)))
        small=lambda file,size:ImageFont.truetype(str(lettering.FONT_DIR/file),max(11,round(size)))
        # Words that come in after Kafka.
        self.words=words=Image.new('RGBA',size)
        sign=poster.sign('KAFKA',name,128*s,520*s,bg,accent,s)
        words.paste(sign,(round(self.middle-sign.width/2),round(h*360/HIGH-sign.height/2)))
        pen=ImageDraw.Draw(words)
        pen.text((self.middle,h*360/HIGH+92*s),'Scanned',str(theme.token('--gold')) if theme.mode else fg,small('Cinzel_700Bold.ttf',24*s),anchor='mm')
        pen.text((w-22,h-26),'Click to skip',fg,small('Montserrat_700Bold.ttf',13),anchor='rm')
        # Only this strip changes while the voice plays.
        reach=round(100*s)+14
        self.top,self.bottom=max(0,round(self.line)-reach),min(h,round(self.line)+reach)
        strip=0,self.top,w,self.bottom
        self.under=self.back.crop(strip).convert('RGBA')
        over=Image.new('RGBA',size)
        self.add(over,1,1)
        self.over=over.crop(strip)

    def backdrop(self,bg):
        """The window, blurred, and darker toward its edges. A glow stands behind Kafka."""
        w,h=self.w,self.h
        small=max(1,w//2),max(1,h//2)
        im=self.base.resize(small,Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(max(2,4.5*self.s)))
        im=Image.blend(im,Image.new('RGB',small,bg),.22)
        y,x=np.mgrid[-.5:.5:small[1]*1j,-.5:.5:small[0]*1j]
        edge=np.clip(1.25-np.hypot(x*1.25,y*1.15),.42,1)
        im=Image.composite(im,Image.new('RGB',small,bg),Image.fromarray((edge*255).astype(np.uint8)))
        glow=Image.new('L',(64,40))
        ImageDraw.Draw(glow).ellipse((3,3,39,44),90)
        im.paste(Image.new('RGB',small,scenery.mix(self.accent,bg,.5)),(0,0),glow.filter(ImageFilter.GaussianBlur(6)).resize(small,FILTER))
        return im.resize((w,h),FILTER)

    def stand(self,art,spot):
        """Kafka, large and cut off by the bottom of the window. Returns the picture and where it goes."""
        w,h,s=self.w,self.h,self.s
        art=art.convert('RGBA')
        if not portraits.standing(art):
            # Someone's own picture with a background. It fades out toward the name.
            im=ImageOps.fit(art,(max(1,round(w*.52)),h),Image.Resampling.LANCZOS,centering=spot)
            fade=np.clip((1-np.arange(im.width)/im.width)/.45,0,1)*255
            im.putalpha(Image.fromarray(np.tile(fade.astype(np.uint8),(h,1))))
            return im,(0,0)
        head=w*341/WIDE,187*s
        body=max(BODY*s,(h-head[1])*1.03)
        k=body/((1-spot[1])*art.height)
        pad=round(40*s)
        left,top=round(head[0]-spot[0]*art.width*k)-pad,round(head[1]-spot[1]*art.height*k)-pad
        # What is below the window is never drawn.
        tall=min(art.height,(h-top-pad)/k+2)
        im=art.resize((round(art.width*k),round(tall*k)),Image.Resampling.LANCZOS,box=(0,0,art.width,tall))
        big=Image.new('RGBA',(im.width+2*pad,im.height+pad))
        big.paste(im,(pad,pad))
        im=scenery.shadow(big,-16*s,14*s,16*s,.6)
        # The threads in the art must not end suddenly.
        x=np.arange(im.width)
        fade=np.clip((np.minimum(x,im.width-1-x)-pad*.5)/max(1,110*s),0,1)
        im.putalpha(Image.fromarray((np.asarray(im.getchannel('A'))*fade).astype(np.uint8)))
        return im,(left,top)

    def add(self,im,figure,words):
        """Put Kafka and the words on a picture, as far as they have come in."""
        if self.figure is not None and figure>0:
            place=Image.new('RGBA',im.size)
            place.paste(self.figure,(self.at[0]-round((1-figure)*130*self.s),self.at[1]))
            im.alpha_composite(thinned(place,figure))
        if words>0:im.alpha_composite(thinned(self.words,words))

    def thread(self,t,grown=1):
        """The thread in its strip, at a time in the voice line. The newest sound is in its middle and runs outward."""
        w,s=self.w,self.s
        tall=self.bottom-self.top
        mask=Image.new('L',(w*2,tall*2))
        points=[]
        for i in range(241):
            x=-20+(w+40)*grown*i/240
            far=abs(x-self.middle)/s
            loud=self.voice.loud(t-far/900)*math.exp(-(far/230)**2)
            u=x/s
            y=self.line-self.top+s*((math.sin(u*.085+t*34)*64+math.sin(u*.19-t*51)*22)*loud-(x-w/2)/s*.035)
            points.append((x*2,y*2))
        ImageDraw.Draw(mask).line(points,255,max(3,round(5*s)),joint='curve')
        mask=mask.reduce(2)
        im=scenery.solid(mask.filter(ImageFilter.GaussianBlur(7*s)).point(lambda v:min(255,v*3)),self.accent,.35+.5*self.voice.loud(t))
        im.alpha_composite(scenery.solid(mask,scenery.mix('#ffffff',self.accent,.6) if theme.mode else self.accent))
        return im

    def strip(self,t):
        """The strip while the voice plays."""
        im=self.under.copy()
        im.alpha_composite(self.thread(t))
        im.alpha_composite(self.over)
        return im.convert('RGB')

    def coming(self,t):
        """The whole picture, a number of seconds after the view opened."""
        im=Image.blend(self.base,self.back,ease(t/BLUR)).convert('RGBA')
        grown=max(0,min(1,(t-PULL[0])/PULL[1]))**1.6
        if grown>0:im.alpha_composite(self.thread(t,grown),(0,self.top))
        self.add(im,ease((t-HIT)/.4),ease((t-NAME)/.4))
        return im.convert('RGB')

class VoiceView:
    """Covers the window below its title bar. Plays the line with its build-up, then goes away and calls done."""

    def __init__(self,app,path,done):
        self.app,self.done=app,done
        self.quiet=self.job=self.focus=self.left=self.begun=None
        self.voice=voice_lines.Voice(path)
        root=app.root
        root.update_idletasks()
        shot=snapshot(root)
        self.shot=shot and shot.crop((0,windowbar.HEIGHT,*shot.size))
        store=app.records.assets
        self.art=store.figure(voice_lines.AGENT)
        self.spot=portraits.spot(store,voice_lines.AGENT,self.art) if self.art is not None else None
        self.c=c=tk.Canvas(root,highlightthickness=0,bd=0,cursor='hand2',takefocus=1,bg=str(theme.palette(voice_lines.STYLE,theme.mode)[0]))
        try:
            self.size=self.room()
            self.build()
            c.place(x=0,y=windowbar.HEIGHT,relwidth=1,relheight=1,height=-windowbar.HEIGHT)
            tk.Misc.tkraise(c)
            self.focus=root.focus_get()
            c.focus_set()
        except Exception:
            c.destroy()
            self.voice.remove()
            raise
        c.bind('<Button-1>',self.skip)
        for key in ('Escape','space','Return'):c.bind(f'<{key}>',self.skip)
        self.tick()

    def room(self):
        root=self.app.root
        return max(2,root.winfo_width()),max(2,root.winfo_height()-windowbar.HEIGHT)

    def build(self):
        """Also when the window gets another size."""
        self.scene=Scene(self.shot,self.art,self.spot,self.size,self.voice)
        self.whole=ImageTk.PhotoImage(self.scene.base,master=self.c)
        self.band=None
        self.c.delete('all')
        self.c.create_image(0,0,image=self.whole,anchor='nw')

    def skip(self,event=None):
        self.leave()
        # Escape would also close the page underneath.
        return 'break'

    def leave(self):
        if self.left is not None or self.begun is None:return
        self.left=time.monotonic()
        self.hush()
        self.last=self.scene.coming(self.left-self.begun)
        self.c.delete('all')
        self.band=None
        self.c.create_image(0,0,image=self.whole,anchor='nw')

    def hush(self):
        if self.quiet:
            try:self.quiet()
            except (OSError,RuntimeError):pass
            self.quiet=None

    def tick(self):
        """One moment of it. Everything goes by the clock, so a slow PC only shows fewer of them."""
        begun=time.monotonic()
        try:
            over=self.step()
        except Exception:
            self.close()
            raise
        if over:self.close()
        else:self.job=self.c.after(max(2,round(16-(time.monotonic()-begun)*1000)),self.tick)

    def step(self):
        """Returns whether it is over."""
        now=time.monotonic()
        if self.app.stop.is_set() or self.app.closing:return True
        if self.left is not None:
            gone=ease((now-self.left)/LEAVE)
            if gone>=1:return True
            base=self.scene.base
            self.whole.paste(Image.blend(self.last,base,gone) if base.size==self.last.size else base)
            return False
        if self.room()!=self.size:
            self.size=self.room()
            self.build()
        if self.begun is None:
            try:self.quiet=voice_lines.start(self.voice.path)
            # There is no sound on this PC.
            except (OSError,RuntimeError):return True
            self.begun=now=time.monotonic()
        t=now-self.begun
        if t>self.voice.length+.25:
            self.leave()
            return False
        if t<START:
            self.whole.paste(self.scene.coming(t))
            return False
        im=self.scene.strip(t)
        if self.band is None:
            self.whole.paste(self.scene.coming(t))
            self.band=ImageTk.PhotoImage(im,master=self.c)
            self.c.create_image(0,self.scene.top,image=self.band,anchor='nw')
        else:self.band.paste(im)
        return False

    def close(self):
        if self.done is None:return
        done,self.done=self.done,None
        self.hush()
        if self.job:self.c.after_cancel(self.job)
        try:
            if self.focus is not None and self.focus.winfo_exists():self.focus.focus_set()
        except tk.TclError:pass
        self.c.destroy()
        self.voice.remove()
        done()
