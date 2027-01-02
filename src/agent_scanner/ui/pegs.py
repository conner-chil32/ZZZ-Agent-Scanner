"""Threads and what hangs from them, for The Lineup. Nothing here knows about the app."""
import math
import random
import zlib
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from agent_scanner.ui.scenery import BICUBIC, LANCZOS, light, mix, ramp, rgb, shadow, solid

INK='#1d1118'

def tilt(name,most):
    """How crooked something hangs. It is always the same for a name."""
    return round(random.Random(zlib.crc32(str(name).encode())).uniform(-most,most),1)

def quiet(paper):
    """Small words on paper."""
    return mix(INK,paper,.62 if light(paper) else .5)

class Thread:
    """A thread between two places that sags in the middle."""

    def __init__(self,x0,y0,x1,y1,sag=8):
        self.a,self.b,self.c=(x0,y0),((x0+x1)/2,(y0+y1)/2+2*sag),(x1,y1)

    def y(self,x):
        t=(x-self.a[0])/(self.c[0]-self.a[0])
        return (1-t)**2*self.a[1]+2*t*(1-t)*self.b[1]+t*t*self.c[1]

    def points(self,down=0):
        x0,x1=self.a[0],self.c[0]
        return [(x0+(x1-x0)*i/40,self.y(x0+(x1-x0)*i/40)+down*(1-(i/20-1)**2)) for i in range(41)]

    def both(self):
        """It is drawn with a thinner one below it."""
        return [(self.points(),2,1),(self.points(7),.8,.6)]

@lru_cache(60)
def _strings(lines,color,k,glow):
    pad=math.ceil(12*k)
    xs=[x for points,_,_ in lines for x,_ in points]
    ys=[y for points,_,_ in lines for _,y in points]
    left,top=math.floor(min(xs)*k)-pad,math.floor(min(ys)*k)-pad
    size=math.ceil(max(xs)*k)+pad-left,math.ceil(max(ys)*k)+pad-top
    mask=Image.new('L',(size[0]*2,size[1]*2))
    pen=ImageDraw.Draw(mask)
    for points,width,share in sorted(lines,key=lambda l:l[2]):
        pen.line([v for x,y in points for v in ((x*k-left)*2,(y*k-top)*2)],round(255*share),max(1,round(width*k*2)),joint='curve')
    mask=mask.reduce(2)
    im=solid(mask,color)
    if glow:im=Image.alpha_composite(solid(mask.filter(ImageFilter.GaussianBlur(4*k)).point(lambda v:min(255,v*2)),color,.8 if glow is True else glow),im)
    return im,left,top

def strings(lines,color,k=1,glow=True):
    """Threads as (points, width, strength). Returns the picture, and where its corner goes in pixels."""
    return _strings(tuple((tuple(map(tuple,p)),w,s) for p,w,s in lines),str(color),k,glow)

def room(size,angle,k=1):
    """How much space a picture of this size needs around it, to hang crooked and have a shadow."""
    w,h=size
    return 2*math.ceil((14*k+abs(math.sin(math.radians(angle)))*max(w/2,h))/2)

def pinned(tile,angle,peg,k=1,at=(.5,),share=.45):
    """A picture that hangs by its pegs. Returns it with room around it, and how much room that is."""
    w,h=tile.size
    pad=room(tile.size,angle,k)
    im=Image.new('RGBA',(w+2*pad,h+2*pad))
    im.paste(tile,(pad,pad))
    if peg:
        big=Image.new('L',(w*2,round(36*k)))
        for x in at:ImageDraw.Draw(big).rounded_rectangle((x*w*2-11*k,2*k,x*w*2+11*k,31*k),4*k,255)
        big=big.reduce(2)
        im.paste(Image.new('RGB',big.size,rgb(peg)),(pad,pad-round(8*k)),big)
    if angle:im=im.rotate(-angle,BICUBIC,center=(pad+w/2,pad))
    return shadow(im,3*k,5*k,4*k,share),pad

def hot(w,h,paper,top,bottom,edge):
    """A colored tag with a paper edge."""
    im=Image.new('RGBA',(w,h),rgb(paper)+(255,))
    e=round(edge)
    if min(w,h)>2*e+1:im.paste(ramp((w-2*e,h-2*e),top,bottom),(e,e))
    return im

@lru_cache(40)
def raised(text,font,size,top,bottom,side,angle=-2):
    """A line of small letters with depth. Returns the picture, and where its baseline starts inside it."""
    f=font(size*2)
    deep=max(2,round(size*.11*2))
    pad=round(size*.5)*2
    wide,high=round(f.getlength(text)),round(size*.8*2)
    rise=math.ceil(wide*abs(math.tan(math.radians(angle))))
    w,h=(wide+2*pad)//2*2,(high+2*pad+rise)//2*2
    face=Image.new('L',(w,h))
    base=pad+high+(rise if angle<0 else 0)
    ImageDraw.Draw(face).text((pad,base),text,255,f,anchor='ls')
    body=face.copy()
    for i in range(1,deep+1):
        moved=Image.new('L',(w,h));moved.paste(face,(i,i))
        body=ImageChops.lighter(body,moved)
    im=shadow(solid(body,side),size*.1,size*.16,size*.14,.6)
    paint=Image.new('RGB',(w,h),rgb(bottom))
    paint.paste(ramp((w,high),top,bottom),(0,base-high))
    paint=paint.convert('RGBA')
    paint.putalpha(face)
    im.alpha_composite(paint)
    t=math.tan(math.radians(angle))
    im=im.transform((w,h),Image.Transform.AFFINE,(1,0,0,-t,1,t*pad),Image.Resampling.BILINEAR)
    return im.reduce(2),(pad/2,base/2)

def misty(art,size,share,down=.25):
    """Faint art that fades out on every side."""
    from PIL import ImageOps
    art=ImageOps.fit(art.convert('RGBA'),size,LANCZOS,centering=(.5,down))
    out=Image.blend(art.convert('L').convert('RGB'),art.convert('RGB'),.5).convert('RGBA')
    fade=Image.radial_gradient('L').resize(size).point(lambda v:round(min(255,max(0,179-v)*2.1)*share))
    out.putalpha(ImageChops.multiply(fade,art.getchannel('A')))
    return out

def warm(lit,deep):
    """The top of a colored tag, dark enough for white words."""
    return mix(lit,deep,.6) if light(lit) else str(lit)
