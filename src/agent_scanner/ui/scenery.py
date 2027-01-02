"""Pictures that a canvas cannot draw: scenes, letters with depth, torn paper, stamps, slots and photos. Nothing here knows about the app."""
import json
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from agent_scanner.paths import ASSETS
from agent_scanner.ui import portraits

FOLDER=ASSETS/'scenes'
# Everything is drawn at twice its size, then reduced.
Z=2
LANCZOS=Image.Resampling.LANCZOS
BICUBIC=Image.Resampling.BICUBIC

@lru_cache(1)
def _colors():
    try:return json.loads((FOLDER/'scenes.json').read_text(encoding='utf8'))
    except (OSError,ValueError):return {}

def colors(name):
    """A scene's colors, by the names that stylesheets use."""
    found=_colors().get(name) or _colors().get('new-eridu') or ['#ffd3ec','#ff3dac','#6d0d4c','#22061f']
    return dict(zip(('--agent-light','--agent','--agent-mid','--agent-dark'),found))

@lru_cache(3)
def _scene(name):
    try:
        with Image.open(FOLDER/(name+'.webp')) as im:return im.convert('RGB')
    except OSError:return Image.new('RGB',(1310,820),colors(name)['--agent-dark'])

def scene(name,size):
    """A scene that fills a space. Tall spaces show its right side, where the moons and towers are."""
    return ImageOps.fit(_scene(name),size,LANCZOS,centering=(.6,.45))

# Pieces

def rgb(color):
    color=str(color).lstrip('#')
    return tuple(int(color[i:i+2],16) for i in (0,2,4))

def mix(a,b,share):
    """A color between two others."""
    return '#%02x%02x%02x'%tuple(round(x*share+y*(1-share)) for x,y in zip(rgb(a),rgb(b)))

def light(color):
    """Whether dark words show better on a color."""
    r,g,b=rgb(color)
    return r*.299+g*.587+b*.114>140

def solid(mask,color,share=1):
    """A flat color in the shape of a mask."""
    im=Image.new('RGBA',mask.size,rgb(color)+(0,))
    im.putalpha(mask if share>=1 else mask.point(lambda v:round(v*share)))
    return im

def shadow(im,dx,dy,blur,share=.5,color='#000000'):
    """A picture with its shadow behind it, in the same size."""
    mask=Image.new('L',im.size)
    mask.paste(im.getchannel('A'),(round(dx),round(dy)))
    return Image.alpha_composite(solid(mask.filter(ImageFilter.GaussianBlur(blur)),color,share),im)

def ramp(size,top,bottom):
    return Image.composite(Image.new('RGB',size,rgb(bottom)),Image.new('RGB',size,rgb(top)),Image.linear_gradient('L').resize(size))

def lean(im,degrees):
    """Push the top of a picture sideways. It keeps its size, so leave room around it."""
    t=math.tan(math.radians(degrees))
    return im.transform(im.size,Image.Transform.AFFINE,(1,t,-t*im.height/2,0,1,0),Image.Resampling.BILINEAR)

def cut(value,font,width):
    """The text, shortened to fit a width."""
    value=str(value)
    if font.getlength(value)<=width:return value
    while value and font.getlength(value+'…')>width:value=value[:-1]
    return value+'…'

# Letters

def lines_of(name,font,size,width):
    """A name on one line, or on two if that lets it be much larger. Returns the lines and their size."""
    def fits(lines):return min(size,size*width/max(font(size).getlength(line) for line in lines))
    one=[name]
    words=name.split()
    if len(words)<2:return one,fits(one)
    splits=[[' '.join(words[:i]),' '.join(words[i:])] for i in range(1,len(words))]
    two=min(splits,key=lambda s:max(font(size).getlength(line) for line in s))
    return (two,min(fits(two),size*.62)) if fits(one)<size*.5 else (one,fits(one))

@lru_cache(8)
def deep(name,font,size,width,lit,side,edge,tilt=-5,thick=.105,outline=False):
    """A name in letters with depth. Returns the picture, and where the first line starts inside it.

    font gives a typeface for a size. outline leaves only the edges, to go in front of a figure."""
    lines,size=lines_of(name,font,size,width)
    f=font(round(size*Z))
    deepest=max(3,round(size*thick*Z))
    step=round(size*1.02*Z)
    pad=round(size*.28*Z)+deepest+8
    wide=round(max(f.getlength(line) for line in lines))
    high=round(size*.8*Z)
    rise=math.ceil(wide*abs(math.tan(math.radians(tilt))))
    w,h=wide+2*pad,high+step*(len(lines)-1)+2*pad+rise
    face,around=Image.new('L',(w,h)),Image.new('L',(w,h))
    line=max(2,round(size*.032*Z))
    for i,text in enumerate(lines):
        at=pad,pad+high+i*step+(rise if tilt<0 else 0)
        ImageDraw.Draw(face).text(at,text,255,f,anchor='ls')
        ImageDraw.Draw(around).text(at,text,255,f,anchor='ls',stroke_width=line)
    ring=ImageChops.subtract(around,face)
    if outline:im=solid(ring,edge,.85)
    else:
        body=around.copy()
        # Doubling the shift each time reaches the full depth in a few steps.
        done=1
        while done<deepest:
            more=min(done,deepest-done)
            moved=Image.new('L',(w,h))
            moved.paste(body,(round(more*.9),more))
            body=ImageChops.lighter(body,moved)
            done+=more
        im=shadow(solid(body,side),size*.05*Z,size*.08*Z,size*.07*Z,.6)
        im.alpha_composite(solid(around,edge))
        paint=Image.new('RGB',(w,h))
        for i in range(len(lines)):
            top=pad+i*step+(rise if tilt<0 else 0)
            half=round(high*.53)
            # Lit from above, with a bright edge halfway down, like metal.
            paint.paste(ramp((w,half),mix(edge,lit,.75),lit),(0,top))
            paint.paste(ramp((w,high-half+round(size*.2*Z)),mix(edge,lit,.95),mix(edge,lit,.45)),(0,top+half))
        paint=paint.convert('RGBA')
        paint.putalpha(face)
        im.alpha_composite(paint)
    t=math.tan(math.radians(tilt))
    im=im.transform((w,h),Image.Transform.AFFINE,(1,0,0,-t,1,t*pad),Image.Resampling.BILINEAR)
    return im.reduce(Z),(pad/Z,(pad+high+(rise if tilt<0 else 0))/Z),size

@lru_cache(8)
def neon(name,font,size,width,inside,color,shine):
    """Hollow letters that glow, with threads pulled across them. The middle of the picture is the middle of the name."""
    lines,size=lines_of(name,font,size,width)
    f=font(round(size*Z))
    wide=round(max(f.getlength(line) for line in lines))
    pad=round(size*.5*Z)
    step=round(size*Z)
    w,h=wide+2*pad,step*len(lines)+2*pad
    face,around=Image.new('L',(w,h)),Image.new('L',(w,h))
    for i,line in enumerate(lines):
        at=w/2,pad+step*(i+.5)
        ImageDraw.Draw(face).text(at,line,255,f,anchor='mm')
        ImageDraw.Draw(around).text(at,line,255,f,anchor='mm',stroke_width=round(1.7*Z))
    edge=ImageChops.subtract(around,face)
    pen=ImageDraw.Draw(edge)
    for a,b in ((.72,.2),(.28,.74)):pen.line((pad*.3,h*a,w-pad*.3,h*b),255,round(1.2*Z))
    im=solid(edge.filter(ImageFilter.GaussianBlur(5*Z)),shine,.9)
    im.alpha_composite(solid(face,inside))
    im.alpha_composite(solid(edge,color))
    return im.reduce(Z)

# Figures

# The size of a figure with wings, next to others.
WINGED=.78

def figure_place(im,spot,body,room,head):
    """Where a figure is drawn, as (left, top, width, height). One with wings is smaller, and a little lower to stay near the floor."""
    x,y=head
    if portraits.winged(im):y,body=y+body*(1-WINGED)*.5,body*WINGED
    tall=body/(1-spot[1])
    wide=tall*im.width/im.height
    if wide>room*2.2:wide,tall=room*2.2,tall*room*2.2/wide
    return x-spot[0]*wide,y-spot[1]*tall,wide,tall

def figure(im,spot,body,size,head,bare=0,rim='#ffffff',drop=(-14,11),soft=None,side=0,far=0):
    """A figure with its head at a place inside a space of this size. body is how tall it is from the head down.

    bare is how much of it is still only a shape while an agent is being scanned, from the bottom up. soft fades it out
    from one height to another, and side is how far in from the left it takes to show fully. far is the same from the right."""
    left,top,wide,tall=figure_place(im,spot,body,size[0],head)
    shown=im.resize((max(1,round(wide)),max(1,round(tall))),LANCZOS)
    out=Image.new('RGBA',size)
    at=round(left),round(top)
    out.paste(shown,at,shown)
    if bare>0:
        line=round(size[1]*(1-bare))
        mask=out.getchannel('A')
        shape=solid(mask.filter(ImageFilter.GaussianBlur(5)),rim,.9)
        shape.alpha_composite(solid(mask,'#08050a'))
        shape.paste(out.crop((0,0,size[0],line)),(0,0))
        out=shape
        # Light where the scan has got to.
        glow=Image.new('L',size)
        ImageDraw.Draw(glow).rectangle((size[0]*.2,line-3,size[0]*.8,line+3),255)
        out.alpha_composite(solid(glow.filter(ImageFilter.GaussianBlur(7)),rim))
        ImageDraw.Draw(out).rectangle((size[0]*.2,line-1,size[0]*.8,line),'#ffffff')
    else:out=shadow(out,*drop,10,.5)
    if soft:
        y=np.clip((soft[1]-np.arange(size[1]))/max(1,soft[1]-soft[0]),0,1)*255
        fade=Image.fromarray(np.repeat(y.astype(np.uint8)[:,None],size[0],1))
        out.putalpha(ImageChops.multiply(out.getchannel('A'),fade))
    if side>=1 or far>=1:
        x=np.arange(size[0])
        x=np.clip(np.minimum(x/max(1,side),x[::-1]/max(1,far)),0,1)*255
        fade=Image.fromarray(np.repeat(x.astype(np.uint8)[None],size[1],0))
        out.putalpha(ImageChops.multiply(out.getchannel('A'),fade))
    return out

def faded(im,dim):
    """An agent who is not scanned yet: gray, and almost the color given."""
    if not dim:return im
    gray=ImageOps.grayscale(im.convert('RGB')).convert('RGB')
    return Image.blend(gray,Image.new('RGB',im.size,dim),.62)

def face(photo,size,center):
    """A crop of an agent's small picture, on gray if it has none."""
    if photo is None:return Image.new('RGB',size,'#55505a')
    im=ImageOps.fit(photo.convert('RGBA'),size,LANCZOS,centering=center)
    back=Image.new('RGB',size,'#4a464f')
    back.paste(im,(0,0),im)
    return back

def slat(photo,w,h,center,name,font,tint,edge,plate,ink,mate=False,dim=False,angle=8):
    """One slanted slot with a face and a name. The picture is wider than w, by the same on both sides."""
    extra=math.ceil(h*math.tan(math.radians(angle))/2)+2
    W,H=(w+2*extra)*Z,h*Z
    im=Image.new('RGBA',(W,H))
    inside=face(photo,(w*Z,H),center) if photo is None else face(photo,(round(w*Z*1.5),H),center).crop((round(w*Z*.25),0,round(w*Z*.25)+w*Z,H))
    inside=Image.blend(faded(inside,dim),Image.new('RGB',(w*Z,H),tint),.14 if dim else .26)
    pen=ImageDraw.Draw(inside)
    pen.rectangle((0,H-24*Z,w*Z,H),plate)
    f=font(10.5*Z)
    pen.text((w*Z/2,H-14*Z),cut(name,f,(w-5)*Z),mix(ink,plate,.55) if dim else ink,f,anchor='mm')
    pen.rectangle((0,H-4*Z,w*Z,H),'#ffffff' if mate else edge)
    im.paste(inside,(extra*Z,0))
    return lean(im,angle).reduce(Z),extra

def polaroid(photo,w,h,center,name,font,paper,peg,angle,dim=False,gone=None):
    """A photo pegged to a thread, tilted a little. gone is the color of the empty outline of whoever is on stage."""
    pad=16
    W,H=(w+2*pad)*Z,(h+2*pad)*Z
    im=Image.new('RGBA',(W,H))
    pen=ImageDraw.Draw(im)
    x,y=pad*Z,pad*Z
    f=font(h*.1*Z)
    if gone:
        pen.rectangle((x,y,x+w*Z,y+h*Z),rgb(gone)+(150,))
        dash=6*Z
        for a in range(0,(w-3)*Z,dash*2):
            for b in (0,(h-2)*Z):pen.rectangle((x+a,y+b,x+min(a+dash,w*Z),y+b+2*Z),'#ffffff')
        for b in range(0,(h-3)*Z,dash*2):
            for a in (0,(w-2)*Z):pen.rectangle((x+a,y+b,x+a+2*Z,y+min(b+dash,h*Z)),'#ffffff')
        pen.text((x+w*Z/2,y+h*.87*Z),cut(name,f,(w-8)*Z),'#ffffff',f,anchor='mm')
    else:
        side=max(3,round(w*.07))
        back=mix(paper,dim,.42) if dim else paper
        pen.rectangle((x,y,x+w*Z,y+h*Z),back)
        inside=(w-2*side)*Z,round(h*.72)*Z
        im.paste(faded(face(photo,inside,center),dim),(x+side*Z,y+side*Z))
        pen.text((x+w*Z/2,y+h*.885*Z),cut(name,f,(w-6)*Z),mix('#1d1118',back,.9 if not dim else .8),f,anchor='mm')
    pen.rounded_rectangle((x+(w/2-w*.08)*Z,y-h*.06*Z,x+(w/2+w*.08)*Z,y+h*.07*Z),2*Z,peg)
    im=im.rotate(-angle,BICUBIC,center=(W/2,y))
    return shadow(im,3*Z,6*Z,4*Z,.5).reduce(Z),pad

def threads(size,paths,color,glow=True):
    """Curved threads as (points, width, strength). Three points make a curve that hangs."""
    mask=Image.new('L',(size[0]*Z,size[1]*Z))
    pen=ImageDraw.Draw(mask)
    # The strongest go last, so they are never covered by weaker ones.
    for points,width,share in sorted(paths,key=lambda p:p[2]):
        if len(points)==3:
            a,b,c=points
            points=[tuple((1-t)**2*p+2*t*(1-t)*q+t*t*r for p,q,r in zip(a,b,c)) for t in (i/40 for i in range(41))]
        pen.line([v*Z for p in points for v in p],round(255*share),max(1,round(width*Z)),joint='curve')
    mask=mask.reduce(Z)
    im=solid(mask,color)
    if glow:im=Image.alpha_composite(solid(mask.filter(ImageFilter.GaussianBlur(4)).point(lambda v:min(255,v*2)),color,.8),im)
    return im

def loose_threads(size,color):
    """Threads pulled across a whole page."""
    w,h=size
    rng=np.random.default_rng(7)
    return threads(size,[(((rng.uniform(-.15,1.15)*w,-20),(rng.uniform(-.15,1.15)*w,h+20)),rng.uniform(.6,2),rng.uniform(.25,.6)) for _ in range(8)],color)

# Paper and ink

def grain(w,h,seed,coarse=(1,46)):
    """Fibers in paper, from 0 to 1."""
    rng=np.random.default_rng(seed)
    noise=Image.fromarray((rng.random((max(2,h//coarse[0]),max(2,w//coarse[1])))*255).astype(np.uint8)).resize((w,h),BICUBIC)
    fine=rng.random((h,w))*255
    return (np.asarray(noise,dtype=np.float32)*.6+fine*.4)/255

@lru_cache(6)
def torn(w,h,color,up=10,seed=5):
    """A strip of paper with its top edge torn off. up is how much room the tear has."""
    rng=np.random.default_rng(seed)
    points=[(x+rng.uniform(0,8),rng.uniform(1,up)) for x in range(0,w+20,14)]
    shape=Image.new('L',(w*Z,h*Z))
    ImageDraw.Draw(shape).polygon([v*Z for p in [(-2,up*.9),*points,(w+4,h+2),(-4,h+2)] for v in p],255)
    shape=shape.reduce(Z)
    base=np.array(rgb(color),dtype=np.float32)
    shade=(1-(grain(w,h,seed)-.35).clip(0,1)*.26)[...,None]
    im=Image.fromarray((base*shade).clip(0,255).astype(np.uint8)).convert('RGBA')
    im.putalpha(shape)
    # The torn edge shows the lighter inside of the paper.
    lower=Image.new('L',shape.size);lower.paste(shape,(0,2))
    im.alpha_composite(solid(ImageChops.subtract(shape,lower),mix('#ffffff',color,.55)))
    behind=Image.new('L',shape.size);behind.paste(shape,(0,-3))
    return Image.alpha_composite(solid(behind.filter(ImageFilter.GaussianBlur(4)),'#000000',.55),im)

@lru_cache(40)
def stamp(text,w,h,font,color,angle=-3,size=22,hot=False):
    """Words in a double frame, stamped by hand."""
    W,H=w*Z,h*Z
    mask=Image.new('L',(W,H))
    pen=ImageDraw.Draw(mask)
    pen.rounded_rectangle((5*Z,6*Z,W-5*Z,H-6*Z),3*Z,None,255,round(3.2*Z))
    pen.rectangle((11*Z,12*Z,W-11*Z,H-12*Z),None,255,round(1.2*Z))
    f=font(size*Z)
    while size>8 and f.getlength(text)>W-32*Z:
        size-=1
        f=font(size*Z)
    pen.text((W/2,H/2),text,255,f,anchor='mm')
    mask=mask.rotate(-angle,BICUBIC).reduce(Z)
    # Ink never covers all of the paper.
    worn=np.clip(1.9-grain(w,h,len(text)*7+w,(2,2))*1.9,.0,1)
    mask=Image.fromarray((np.asarray(mask)*np.clip(worn+.12,0,1)).astype(np.uint8))
    if not hot:return solid(mask,color)
    inside=Image.new('L',(W,H))
    ImageDraw.Draw(inside).rounded_rectangle((5*Z,6*Z,W-5*Z,H-6*Z),3*Z,255)
    im=solid(inside.rotate(-angle,BICUBIC).reduce(Z),color,.16)
    im.alpha_composite(solid(mask,color))
    return im

@lru_cache(40)
def slab(text,w,h,font,size,top,bottom,side,ink,angle=8):
    """A slanted button with depth. The picture has room for its sides and shadow."""
    deep=7
    W,H=(w+deep+14)*Z,(h+deep+10)*Z
    mask=Image.new('L',(W,H))
    x=8*Z
    ImageDraw.Draw(mask).rectangle((x,2*Z,x+(w-10)*Z,(h-1)*Z),255)
    mask=lean(mask,angle)
    im=Image.new('RGBA',(W,H))
    for i in range(deep*Z,0,-1):
        moved=Image.new('L',(W,H));moved.paste(mask,(i,i))
        im.alpha_composite(solid(moved,side))
    im=shadow(im,5*Z,6*Z,4*Z,.5)
    im.alpha_composite(solid(mask,'#ffffff'))
    inner=Image.new('L',(W,H))
    line=round(1.5*Z)
    ImageDraw.Draw(inner).rectangle((x+line,2*Z+line,x+(w-10)*Z-line,(h-1)*Z-line),255)
    fill=Image.new('RGB',(W,H),rgb(bottom))
    fill.paste(ramp((W,round(h*Z*.6)),top,bottom),(0,0))
    fill=fill.convert('RGBA');fill.putalpha(lean(inner,angle))
    im.alpha_composite(fill)
    f=font(size*Z)
    while size>8 and f.getlength(text)>(w-34)*Z:
        size-=1
        f=font(size*Z)
    words=Image.new('L',(W,H))
    ImageDraw.Draw(words).text((x+(w-10)*Z/2,(h/2+1)*Z),text,255,f,anchor='mm')
    im.alpha_composite(solid(lean(words,angle),ink))
    return im.reduce(Z)

@lru_cache(40)
def tag(w,h,paper,peg,angle=0,text='',font=None,size=18,ink='#1d1118',top=None,bottom=None):
    """A paper tag pegged to the thread above it, with words or a color of its own."""
    pad=12
    W,H=(w+2*pad)*Z,(h+2*pad)*Z
    im=Image.new('RGBA',(W,H))
    pen=ImageDraw.Draw(im)
    x,y=pad*Z,pad*Z
    pen.rectangle((x,y,x+w*Z,y+h*Z),paper)
    if top:im.paste(ramp(((w-6)*Z,(h-6)*Z),top,bottom),(x+3*Z,y+3*Z))
    if text:
        f=font(size*Z)
        while size>8 and f.getlength(text)>(w-18)*Z:
            size-=1
            f=font(size*Z)
        pen.text((x+w*Z/2,y+(h/2+1)*Z),text,ink,f,anchor='mm')
    pen.rounded_rectangle((x+(w/2-5)*Z,y-8*Z,x+(w/2+6)*Z,y+7*Z),2*Z,peg)
    im=im.rotate(-angle,BICUBIC,center=(W/2,y))
    return shadow(im,3*Z,5*Z,4*Z,.45).reduce(Z)
