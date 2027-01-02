"""Draws the background, border and round corners of a part as a picture, for whatever a canvas cannot do itself."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from agent_scanner.ui import css

SS=3

@lru_cache(12)
def ramp(gradient,w,h):
    """A gradient as an RGBA picture."""
    a=math.radians(gradient.angle) if gradient.kind=='linear' else 0
    # Radial ones reach the corners, as CSS gradients do.
    span=(abs(w*math.sin(a))+abs(h*math.cos(a)) if gradient.kind=='linear' else math.hypot(w/2,h/2)) or 1
    places=[None if s is None else s[1] if s[0]=='%' else s[1]/span for _,s in gradient.stops]
    if places[0] is None:places[0]=0
    if places[-1] is None:places[-1]=1
    # Colors without a place share out the room between the ones around them.
    i=0
    while i<len(places):
        if places[i] is None:
            j=next(k for k in range(i,len(places)) if places[k] is not None)
            for n in range(i,j):places[n]=places[i-1]+(places[j]-places[i-1])*(n-i+1)/(j-i+1)
        i+=1
    for i in range(1,len(places)):places[i]=max(places[i],places[i-1])
    # Hard edges are drawn larger and reduced, so they come out smooth. Large soft ones do not need that.
    long=span if gradient.kind=='linear' else min(w,h)/math.sqrt(2)
    hard=gradient.repeating or any((b-a)*long<8 for a,b in zip(places,places[1:]))
    k=2 if w*h<1_500_000 and (hard or w*h<100_000) else 1
    w2,h2=w*k,h*k
    # All four quarters of a round one are the same.
    round_=gradient.kind!='linear'
    y,x=np.mgrid[0:(h2+1)//2 if round_ else h2,0:(w2+1)//2 if round_ else w2].astype(np.float32)
    x=(x+.5)/k-w/2
    y=(y+.5)/k-h/2
    if gradient.kind=='linear':at=(x*math.sin(a)-y*math.cos(a))/span+.5
    else:at=np.sqrt((x*math.sqrt(2)/max(1,w))**2+(y*math.sqrt(2)/max(1,h))**2)
    if gradient.repeating and places[-1]>places[0]:at=places[0]+np.mod(at-places[0],places[-1]-places[0])
    # interp() needs places that go up, so equal ones are nudged apart.
    steps=np.array(places,dtype=np.float64)+np.arange(len(places))*1e-7
    colors=np.array([c for c,_ in gradient.stops],dtype=np.float32)
    # Mix with transparency taken into account, so edges do not turn gray.
    solid=np.interp(at,steps,colors[:,3])
    out=np.empty((*at.shape,4),dtype=np.uint8)
    for n in range(3):out[...,n]=np.clip(np.interp(at,steps,colors[:,n]*colors[:,3])/np.maximum(solid,1e-3),0,255)
    out[...,3]=solid
    if round_:
        out=np.concatenate((out,out[:h2//2][::-1]))
        out=np.concatenate((out,out[:,:w2//2][:,::-1]),1)
    im=Image.fromarray(out,'RGBA')
    return im.resize((w,h),Image.Resampling.BOX) if k>1 else im

def paper(layer,im,w,h):
    """A picture laid out the way its CSS says."""
    size=layer.size
    if size in ('cover','contain'):scale=(max if size=='cover' else min)(w/im.width,h/im.height)
    elif size=='auto':scale=1
    else:scale=(size[1]*w if size[0]=='%' else size[1])/im.width
    tile=im.resize((max(1,min(6000,round(im.width*scale))),max(1,min(6000,round(im.height*scale)))),Image.Resampling.LANCZOS) if scale!=1 else im
    out=Image.new('RGBA',(w,h))
    x,y=round((w-tile.width)*layer.x),round((h-tile.height)*layer.y)
    if layer.repeat:
        # Tiny tiles are joined first, so a speck does not take forever.
        while tile.width*tile.height<4096 and tile.width<w and tile.height<h:
            big=Image.new('RGBA',(tile.width*2,tile.height*2))
            for a in (0,1):
                for b in (0,1):big.paste(tile,(a*tile.width,b*tile.height))
            tile=big
        for a in range(x%tile.width-tile.width,w,tile.width):
            for b in range(y%tile.height-tile.height,h,tile.height):out.paste(tile,(a,b))
    else:out.paste(tile,(x,y))
    return out

def layers(look,w,h,files):
    """The gradients and pictures of a part, on nothing. files finds a picture by name."""
    out=Image.new('RGBA',(w,h))
    for layer in reversed(look.get('layers') or ()):
        if isinstance(layer,css.Gradient):out=Image.alpha_composite(out,ramp(layer,w,h))
        else:
            im=files(layer.file)
            if im:out=Image.alpha_composite(out,paper(layer,im,w,h))
    return out

def mask(w,h,r):
    n=math.ceil(r)+1
    if min(w,h)<2*n or max(w,h)<2*n+2:return _mask(w,h,r)
    # Only the corners differ from a plain box.
    size=2*n+1
    small=_mask(size,size,r)
    out=Image.new('L',(w,h),255)
    for x,a in ((0,0),(w-n,size-n)):
        for y,b in ((0,0),(h-n,size-n)):out.paste(small.crop((a,b,a+n,b+n)),(x,y))
    return out

@lru_cache(64)
def _mask(w,h,r):
    big=Image.new('L',(w*SS,h*SS))
    ImageDraw.Draw(big).rounded_rectangle((0,0,w*SS-1,h*SS-1),r*SS,255)
    return big.resize((w,h),Image.Resampling.BOX)

def sides(look):
    return [look.get('border-'+s) or css.NONE for s in css.AROUND]

def paint(look,w,h,edges,files):
    """A whole box as an RGBA picture. edges are the light and dark sides of a raised box."""
    w,h=max(1,int(w)),max(1,int(h))
    im=Image.new('RGBA',(w,h),look.get('fill') or (0,0,0,0))
    if look.get('layers'):im=Image.alpha_composite(im,layers(look,w,h,files))
    r=min(look.get('border-radius') or 0,w//2,h//2)
    around=sides(look)
    if r:
        shape=mask(w,h,r)
        side=max(around,key=lambda s:s.width)
        if side.width:
            # Round corners have one border all the way around.
            inner=Image.new('L',(w,h))
            b=side.width
            if w>2*b and h>2*b:inner.paste(mask(w-2*b,h-2*b,max(0,r-b)),(b,b))
            im=Image.composite(im,Image.new('RGBA',(w,h),line(side,look,edges,0)),inner)
        im.putalpha(ImageChops.multiply(im.getchannel('A'),shape))
    else:
        pen=ImageDraw.Draw(im)
        for (x,y,u,v),color in border(look,w,h,edges):pen.rectangle((x,y,u-1,v-1),color)
    if look.get('opacity') is not None and look['opacity']<1:im.putalpha(im.getchannel('A').point(lambda a:round(a*look['opacity'])))
    return im

def line(side,look,edges,at):
    """The color of one side of a border. at counts from the top, clockwise."""
    if side.style in ('outset','inset'):
        light,dark=edges if side.style=='outset' else edges[::-1]
        return css.color(str(light if at in (0,3) else dark))
    return side.color or look.get('color') or (0,0,0,255)

def border(look,w,h,edges):
    """The lines of a square border, as (rectangle, color)."""
    top,right,bottom,left=around=sides(look)
    found=[]
    for at,(side,rect) in enumerate(zip(around,((0,0,w,top.width),(w-right.width,0,w,h),(0,h-bottom.width,w,h),(0,0,left.width,h)))):
        if not side.width:continue
        color=line(side,look,edges,at)
        if side.style!='dashed':
            found.append((rect,color))
            continue
        x,y,u,v=rect
        dash=max(3,side.width*3)
        if at%2:found+=[((x,a,u,min(v,a+dash)),color) for a in range(y,v,dash*2)]
        else:found+=[((a,y,min(u,a+dash),v),color) for a in range(x,u,dash*2)]
    return found

def simple(look):
    """Whether a canvas can draw this box with plain rectangles."""
    fill=look.get('fill')
    return not look.get('layers') and not look.get('border-radius') and (fill is None or fill[3] in (0,255)) and look.get('opacity') in (None,1,1.0) \
        and all(not s.color or s.color[3]==255 for s in sides(look))
