"""Pictures for Wanted's pages: torn paper, stamps, pasted photos, pins and tally marks. Nothing here knows about the app."""
import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from agent_scanner.ui import scenery
from agent_scanner.ui.scenery import BICUBIC, mix, rgb, shadow, solid

# The ink on light paper, and on a dark one.
INKS=('#2b1d10','#6b4e2b'),('#f6ead0','#cdb98f')

def inks(paper):
    """The colors of words and of quiet words on this paper."""
    return INKS[0 if scenery.light(paper) else 1]

def rough(size,torn,up,step,seed):
    """The outline of a sheet with some of its sides torn. torn is made of the letters t, r, b and l."""
    w,h=size
    rng=random.Random(seed)
    def side(length):
        at=0
        while at<length:
            yield at,rng.uniform(.1,1)*up
            at+=rng.uniform(.5,1.5)*step
    top=[(x,d) for x,d in side(w)] if 't' in torn else [(0,0)]
    right=[(w-d,y) for y,d in side(h)] if 'r' in torn else [(w,0)]
    bottom=[(w-x,h-d) for x,d in side(w)] if 'b' in torn else [(w,h)]
    left=[(d,h-y) for y,d in side(h)] if 'l' in torn else [(0,h)]
    return top+right+bottom+left

@lru_cache(24)
def paper(w,h,color,torn='',k=1,seed=5,grain=.24,up=9):
    """A sheet of old paper as RGBA. k is how many pixels one unit is."""
    # Fibers and stains need no more detail than the screen has.
    small=max(2,round(w/k)),max(2,round(h/k))
    fibers=scenery.grain(*small,seed)
    rng=np.random.default_rng(seed)
    stains=np.asarray(Image.fromarray((rng.random((max(3,small[1]//90+2),max(3,small[0]//90+2)))*255).astype(np.uint8)).resize(small,BICUBIC),dtype=np.float32)/255
    shade=1-(fibers-.35).clip(0,1)*grain-(stains-.5).clip(0,1)*grain*.5
    base=np.array(rgb(color),dtype=np.float32)
    im=Image.fromarray((base*shade[...,None]).clip(0,255).astype(np.uint8))
    if im.size!=(w,h):im=im.resize((w,h),BICUBIC)
    im=im.convert('RGBA')
    if not torn:return im
    shape=Image.new('L',(w*2,h*2))
    ImageDraw.Draw(shape).polygon([v*2 for p in rough((w,h),torn,up*k,13*k,seed) for v in p],255)
    shape=shape.reduce(2)
    im.putalpha(shape)
    # The torn edge shows the lighter inside of the paper.
    inner=shape
    for dx,dy in [d for s,d in (('t',(0,2)),('r',(-2,0)),('b',(0,-2)),('l',(2,0))) if s in torn]:
        moved=Image.new('L',shape.size);moved.paste(shape,(round(dx*k),round(dy*k)));inner=ImageChops.darker(inner,moved)
    im.alpha_composite(solid(ImageChops.subtract(shape,inner),mix('#ffffff',color,.55)))
    return im

def dropped(im,k=1,share=.5,room=10):
    """A picture with a shadow, and room for it on every side."""
    pad=round(room*k)
    big=Image.new('RGBA',(im.width+2*pad,im.height+2*pad))
    big.paste(im,(pad,pad))
    return shadow(big,2*k,4*k,4*k,share),pad

def press(mask,seed,k=1,least=.12):
    """Ink never covers all of the paper."""
    w,h=max(2,round(mask.width/k)),max(2,round(mask.height/k))
    worn=np.clip(1.9-scenery.grain(w,h,seed,(2,2))*1.9+least,0,1)
    return ImageChops.multiply(mask,Image.fromarray((worn*255).astype(np.uint8)).resize(mask.size,BICUBIC))

def fitted(text,font,size,width,least=6):
    """A font for some text, small enough for a width."""
    f=font(size)
    while size>least and f.getlength(text)>width:
        size-=max(1,size*.04)
        f=font(size)
    return f

@lru_cache(80)
def stamp(text,w,h,font,color,angle=-3,size=20,k=1,hot=False):
    """Words in a double frame, stamped by hand. w and h are in pixels."""
    mask=Image.new('L',(w*2,h*2))
    pen=ImageDraw.Draw(mask)
    z=2*k
    inset=4*z+abs(math.tan(math.radians(angle)))*w*.5
    pen.rounded_rectangle((4*z,inset,w*2-4*z,h*2-inset),3*z,None,255,round(2.6*z))
    if h>40*k:pen.rectangle((9*z,inset+5*z,w*2-9*z,h*2-inset-5*z),None,255,round(1.1*z))
    pen.text((w,h),text,255,fitted(text,font,size*z,w*2-26*z),anchor='mm')
    mask=press(mask.rotate(-angle,BICUBIC).reduce(2),len(text)*7+w,k)
    im=solid(mask,color)
    if hot:
        fill=Image.new('L',(w*2,h*2))
        ImageDraw.Draw(fill).rounded_rectangle((4*z,inset,w*2-4*z,h*2-inset),3*z,255)
        back=solid(fill.rotate(-angle,BICUBIC).reduce(2),color,.18)
        back.alpha_composite(im)
        im=back
    return im

def printed(photo,size,center,dark,paper):
    """A picture as it looks in a newspaper, in one ink."""
    gray=ImageOps.autocontrast(scenery.face(photo,size,center).convert('L'),1)
    return ImageOps.colorize(gray,dark,mix('#ffffff',paper,.45),mix(dark,paper,.42))

@lru_cache(8)
def pin(color,k=1):
    """A round pin, seen from above. Its middle is the middle of the picture."""
    size=round(20*k)
    z=3
    im=Image.new('RGBA',(size*z,size*z))
    pen=ImageDraw.Draw(im)
    c,r=size*z/2,5*k*z
    pen.ellipse((c-r,c-r,c+r,c+r),color)
    pen.ellipse((c-r*.55,c-r*.65,c+r*.1,c),mix('#ffffff',color,.65))
    return shadow(im,2*k*z,3*k*z,1.5*k*z,.6).reduce(z)

def wire(size,lines,color,k=1,width=1.6):
    """Threads from pin to pin, with the shadow they throw."""
    mask=Image.new('L',size)
    pen=ImageDraw.Draw(mask)
    for a,b in lines:pen.line((*a,*b),255,max(1,round(width*k)))
    return shadow(solid(mask,color),1*k,3*k,1.5*k,.45)

def pasted(w,h,back,k=1):
    """An empty photo with a light edge, to put a picture and words on."""
    im=Image.new('RGBA',(w,h),back)
    ImageDraw.Draw(im).rectangle((0,0,w-1,h-1),None,mix('#000000',back,.18),max(1,round(.7*k)))
    return im

def tilted(im,angle,k=1,share=.45):
    """A photo at an angle, with its shadow. Its middle stays the middle."""
    pad=round(10*k+abs(math.sin(math.radians(angle)))*max(im.size)/2)
    big=Image.new('RGBA',(im.width+2*pad,im.height+2*pad))
    big.paste(im,(pad,pad))
    if angle:big=big.rotate(-angle,BICUBIC)
    return shadow(big,2*k,4*k,4*k,share)

def tally(pen,x,y,h,count,color,k=1,room=None):
    """Count with strokes, in fives. Returns how wide they are."""
    step=h*.3
    five=step*5.4
    groups=-(-count//5)
    if room and groups:
        need=five*groups-step*1.4
        if need>room:step*=room/need;five*=room/need
    rng=random.Random(count)
    end=x
    for i in range(count):
        g,j=divmod(i,5)
        left=x+g*five
        line=max(1,round(1.9*k))
        if j<4:
            a=left+j*step
            pen.line((a+rng.uniform(-1,1)*k,y+rng.uniform(-1,1)*k,a+rng.uniform(-1,1)*k,y+h+rng.uniform(-1,1)*k),color,line)
            end=a
        else:
            pen.line((left-step*.6,y+h*.78,left+step*3.6,y+h*.2),color,line)
            end=left+step*3.6
    return end-x

def sign(name,font,size,width,inside,color,k=1,lines=None):
    """A name in hollow letters that glow, with threads across them. Like scenery.neon(), at any scale."""
    return _sign(name,font,round(size),round(width),str(inside),str(color),k)

@lru_cache(12)
def _sign(name,font,size,width,inside,color,k):
    rows,size=scenery.lines_of(name,font,size,width)
    z=2
    f=font(size*z)
    wide=round(max(f.getlength(r) for r in rows))
    pad=round(size*.4*z)
    step=round(size*z)
    w,h=wide+2*pad,step*len(rows)+2*pad
    face,around=Image.new('L',(w,h)),Image.new('L',(w,h))
    for i,row in enumerate(rows):
        at=w/2,pad+step*(i+.5)
        ImageDraw.Draw(face).text(at,row,255,f,anchor='mm')
        ImageDraw.Draw(around).text(at,row,255,f,anchor='mm',stroke_width=round(1.6*k*z))
    edge=ImageChops.subtract(around,face)
    pen=ImageDraw.Draw(edge)
    for a,b in ((.7,.24),(.3,.72)):pen.line((pad*.3,h*a,w-pad*.3,h*b),255,round(1.1*k*z))
    im=solid(edge.filter(ImageFilter.GaussianBlur(5*k*z)),color,.9)
    im.alpha_composite(solid(face,inside))
    im.alpha_composite(solid(edge,color))
    return im.reduce(z)
