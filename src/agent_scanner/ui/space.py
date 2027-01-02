"""The sky, the planet and the floor that The Stage is drawn on. Only pictures: nothing here knows about the app or its window.

A figure's shadow and reflection take a moment to work out. They are made once for a window of WIDE by TALL,
kept on disk, and resized for the window there is.
"""
import hashlib
import math
from collections import namedtuple

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, maximum_filter, minimum_filter

from agent_scanner.paths import USER_DATA
from agent_scanner.ui import portraits

CACHE=USER_DATA/'Stage'
# Goes up when shadows are drawn differently, so old ones are not used.
VERSION=1
WIDE,TALL=1310,820
# Where the figure stands, and where the floor ends behind it.
MIDDLE,FLOOR,HORIZON=652,694,566
# The same behind every other page, where most of the planet is out of sight.
LOW=728
# The part of the page that shadows and reflections can be on.
TOP=HORIZON-46
# The planet, as half its width and height.
PLANET=1720,930
# The tallest and widest a figure can be.
LARGEST=640,620
# The widest one with wings can be, which go past what is beside it.
WINGSPAN=780
# The colors that a sky is made of.
COLORS=('--sky','--dusk','--nebula','--haze','--planet','--ground','--shade','--rim')

Place=namedtuple('Place','x y w h')
Floor=namedtuple('Floor','shadow reflection')

def fit(w,h):
    """How much larger than usual everything is in a window, and how far the floor is raised to clear the scan bar."""
    k=max(.62,min(w/WIDE,h/TALL))
    return k,max(0,1-k)*70

def level(h,k,lift,y):
    """A height in the usual window, in this one. Everything is measured from the bottom."""
    return h-lift-(TALL-y)*k

def mix(at,stops):
    """A gradient, as an array of colors. stops are (place, color)."""
    places=[p for p,_ in stops]
    return np.stack([np.interp(at,places,[c[i] for _,c in stops]) for i in range(3)],-1)

def over(page,color,solid):
    """Put a color over an array, as much as solid says."""
    page+=(np.array(color[:3],np.float32)-page)*solid[...,None]

def sky(size,colors,dark,low=None,place=None):
    """Stars, two clouds of light and the edge of a planet. colors are the ones in COLORS, as (red, green, blue).

    With low, the color of the page, it is made for a page full of panels: the planet is lower, and fades away at the bottom.
    place is for cards: how large the planet is, where it begins, and how large a star is.
    """
    w,h=size
    top,dusk,nebula,haze,planet,ground,shade,rim=colors
    k,lift=fit(w,h)
    star=k
    many=330*w*h/WIDE/TALL
    if place:
        k,_,star=place
        many/=star*star
    y,x=np.ogrid[0:h,0:w]
    x,y=x.astype(np.float32)+.5,y.astype(np.float32)+.5
    page=np.broadcast_to(mix(y/h,((0,top),(.75,dusk))),(h,w,3)).astype(np.float32)
    for color,cx,cy,reach in ((haze,.32,.40,.46),(nebula,.687,.22,.48)):
        # As far as the farthest corner, the way CSS has it.
        far=math.sqrt(2)
        rx,ry=max(cx,1-cx)*w*far,max(cy,1-cy)*h*far
        over(page,color,np.clip(1-np.sqrt(((x-cx*w)/rx)**2+((y-cy*h)/ry)**2)/reach,0,1))
    edge=place[1] if place else level(h,k,lift,LOW if low else HORIZON)
    # The same stars either way, as the title bar always shows the usual ones.
    stars(page,round(many),(edge if place else level(h,k,lift,HORIZON))+PLANET[1]*k*.12,(255,255,255) if dark else (96,114,196),star)
    rx,ry=PLANET[0]*k,PLANET[1]*k
    dx,dy=(x-w/2)/rx,(y-edge-ry)/ry
    # Its light reaches a little way above the highest point. Nothing changes over that.
    start=max(0,min(h-1,int(edge-60*max(1,k))))
    dy,ground_page=dy[start:],page[start:]
    far=dx*dx+dy*dy
    away=(far-1)/(2*np.sqrt((dx/rx)**2+(dy/ry)**2))
    glow=np.abs(away)<56*k
    lit=np.zeros(away.shape,np.float32)
    lit[glow]=.55*soft(away[glow]/k,7,9)
    over(ground_page,rim,lit)
    inside=away<.5
    at=np.sqrt((dx/2)**2+((dy+1)/2)**2)/.55
    solid=np.clip(.5-away[inside],0,1)[...,None]
    now=ground_page[inside]
    ground_page[inside]=now+(mix(at[inside],((0,planet),(.5,ground),(1,shade)))-now)*solid
    over(ground_page,rim,np.clip(.5+.75*max(1,k)-np.abs(away),0,1))
    if low:
        deep=min(h,130)
        over(page[h-deep:],low,np.repeat(.84*eased(deep)[:,None],w,1))
    # A little noise hides the steps between shades.
    page+=np.random.default_rng(3).random((h,w,1),np.float32)-.5
    return Image.fromarray(np.clip(page+.5,0,255).astype(np.uint8),'RGB')

def soft(away,half,blur):
    """A line, blurred. half is half its width."""
    from scipy.special import erf
    s=blur*math.sqrt(2)
    return (erf((away+half)/s)-erf((away-half)/s))/2

def stars(page,count,low,color,k):
    h,w=page.shape[:2]
    find=np.random.default_rng(99)
    color=np.array(color,np.float32)
    for x,y,size,bright in find.random((count,4)):
        x,y,r=x*w,y*low,(size**2*1.3+.3)*max(1,k)
        reach=math.ceil(r)+1
        a,b,c,d=max(0,int(x)-reach),min(w,int(x)+reach+1),max(0,int(y)-reach),min(h,int(y)+reach+1)
        if a>=b or c>=d:continue
        yy,xx=np.mgrid[c:d,a:b]
        solid=np.clip(r+.5-np.hypot(xx+.5-x,yy+.5-y),0,1)*min(1,r*r*3.2)*(bright*.8+.1)
        page[c:d,a:b]+=(color-page[c:d,a:b])*solid[...,None]

# The floor

# Each ring around the figure: half its width and height, line, how solid, and its dashes as lengths along it.
RINGS=((560,92,1,.35,(180,40)),(420,68,2,.5,(300,24,60,24)),(280,46,2,.95,()))

def ring(size,cx,cy,k,which,color,solid=None,line=None,share=1,glow=0):
    """One ring on the floor as (picture, x, y). share is how much of it is drawn, from the left and clockwise."""
    rx,ry,width,usual,dashes=RINGS[which]
    rx,ry=rx*k,ry*k
    width=(line or width)*max(1,k)
    edge=math.ceil(width+glow*3*k)+2
    left,top=max(0,int(cx-rx)-edge),max(0,int(cy-ry)-edge)
    right,low=min(size[0],int(cx+rx)+edge),min(size[1],int(cy+ry)+edge)
    if right<=left or low<=top:return None
    y,x=np.ogrid[top:low,left:right]
    dx,dy=(x+.5-cx)/rx,(y+.5-cy)/ry
    away=(dx*dx+dy*dy-1)/np.maximum(2*np.sqrt((dx/rx)**2+(dy/ry)**2),1e-6)
    alpha=np.clip(.5+width/2-np.abs(away),0,1)
    if glow:alpha=np.maximum(alpha,.32*np.exp(-(away/(glow*k))**2))
    if share<1 or dashes:
        turn=np.arctan2(dy,dx)/(2*math.pi)
        if share<1:alpha=alpha*(np.mod(turn+.5,1)<=share)
        if dashes:
            # Lengths along an ellipse are not even, so find them once around.
            around=np.linspace(0,2*math.pi,721)
            steps=np.hypot(np.diff(rx*np.cos(around)),np.diff(ry*np.sin(around)))
            along=np.interp(np.mod(turn,1)*2*math.pi,around,np.concatenate(([0],np.cumsum(steps))))/k
            at=np.mod(along,sum(dashes))
            on=np.zeros(at.shape,bool)
            start=0
            for i,length in enumerate(dashes):
                if not i%2:on|=(at>=start)&(at<start+length)
                start+=length
            alpha=alpha*on
    im=Image.new('RGBA',(right-left,low-top),tuple(color[:3])+(0,))
    im.putalpha(Image.fromarray((alpha*255*(usual if solid is None else solid)).astype(np.uint8),'L'))
    return im,left,top

def light(w,h,color,solid):
    """A soft round light."""
    y,x=np.ogrid[0:h,0:w]
    at=np.sqrt(((x+.5-w/2)/(w/2))**2+((y+.5-h/2)/(h/2))**2)
    return tinted(color,np.clip(1-at,0,1)*solid*255)

def eased(h):
    """From 0 to 1, without a visible start or end."""
    steps=(0,.03,.11,.24,.4,.58,.74,.87,.95,.99,1)
    return np.interp(np.linspace(0,1,h),np.linspace(0,1,len(steps)),steps)

def fade(w,h,color):
    """The page color coming up from the bottom."""
    return tinted(color,np.repeat(eased(h)[:,None]*255,w,1))

def beam(w,h,color,bright):
    """The line that passes behind an agent while they are scanned, and the light above it."""
    line=max(2,round(h*.03))
    down=np.arange(h)
    alpha=np.where(down<h-line,.22*(down/max(1,h-line)),1.)
    across=np.linspace(0,1,w)
    sides=np.clip(np.minimum(across,1-across)/.25,0,1)
    im=np.zeros((h,w,4),np.uint8)
    im[...,:3]=color[:3]
    im[h-line:,:,:3]=bright[:3]
    im[...,3]=alpha[:,None]*sides[None]*255
    return Image.fromarray(im,'RGBA')

def tinted(color,alpha):
    im=Image.new('RGBA',alpha.shape[::-1],tuple(color[:3])+(0,))
    # The same noise as in the sky.
    noise=np.random.default_rng(7).random(alpha.shape)
    im.putalpha(Image.fromarray(np.clip(np.where(alpha>1,alpha+noise,alpha),0,255).astype(np.uint8),'L'))
    return im

# Where a figure stands

# The lowest point of these is a sword, a prop or a raised foot, so a second one is not another standing foot.
ONE_FOOT={'caesar','pyrois','seed','ju_fufu','rina','norma','nangong_yu','manato','manato/Skin_White_Heart_Silhouette','nicole/Skin_Cunning_Cutie','velina',
    'velina/Skin_Shade_of_Leisure','remielle/Skin_Moonlight_Whispers','remielle/Skin_Moonlight_Whispers_(Veil)'}

def runs(row):
    """Where a row of a mask is filled, as (start, end)."""
    edges=np.flatnonzero(np.diff(np.concatenate(([0],row.view(np.uint8),[0]))))
    return list(zip(edges[::2],edges[1::2]))

def feet(mask,tall):
    """Where a figure meets the floor as [(x, y)], the nearest first. Follows each low point up and keeps those shaped like a leg."""
    rows=np.flatnonzero(mask.sum(1)>tall*.006)
    if not len(rows):rows=np.flatnonzero(mask.any(1))
    bottom=rows.max()
    live,found=[],[]
    for y in range(bottom,max(-1,int(bottom-tall*.38)),-1):
        now=[]
        for a,b in runs(mask[y]):
            own=[t for t in live if t['a']<b and t['b']>a]
            if own:
                leg=max(own,key=lambda t:t['y'])
                for other in own:
                    if other is not leg:other['end']=y
                leg.update(a=a,b=b)
                now.append(leg)
                if leg['y']-y==int(tall*.03):leg.update(wide=b-a,x=(a+b)/2)
                if leg['y']-y==int(tall*.10):leg['mid']=(a+b)/2
            elif bottom-y<tall*.24:
                leg=dict(a=a,b=b,y=y,x=(a+b)/2,wide=0,mid=None,end=None)
                now.append(leg)
                found.append(leg)
        live=now
    legs=[t for t in found if t['wide']>tall*.022 and (t['end'] is None or t['y']-t['end']>tall*.045) and t['mid'] is not None and abs(t['mid']-t['x'])<tall*.085]
    legs.sort(key=lambda t:-t['y'])
    first=legs[:1]
    rest=[t for t in legs[1:] if abs(t['x']-first[0]['x'])>tall*.05]
    return [(t['x'],t['y']) for t in first+rest[:1]] or [(float(np.flatnonzero(mask[bottom]).mean()),int(bottom))]

class Figure:
    """A picture of an agent, where it goes and where its feet are. All for the usual window."""

    def __init__(self,im,key=''):
        self.im=im
        alpha=im.getchannel('A')
        # Thin things, such as strings and glows, have no shadow.
        k=max(3,round(im.height/1226*9)//2*2+1)
        mask=maximum_filter(minimum_filter((np.asarray(alpha)>215).astype(np.uint8),k),k)>0
        rows=np.flatnonzero(mask.sum(1)>im.width*.012)
        if not len(rows):
            # Nothing but thin things.
            mask=np.asarray(alpha)>0
            rows=np.flatnonzero(mask.any(1))
        top,bottom=int(rows.min()),int(rows.max())
        tall=max(1,bottom-top)
        found=feet(mask,tall)
        if key in ONE_FOOT:found=found[:1]
        self.wings=portraits.winged(im)
        scale=min(LARGEST[0]/tall,(WINGSPAN if self.wings else LARGEST[1])/im.width)
        apart=(found[0][1]-found[-1][1])*scale
        # Two feet go on both sides of the middle of the rings.
        base=min(726,FLOOR+apart/2)
        scale=min(scale,(base-88)/max(1,found[0][1]-top))
        w,h=max(1,round(im.width*scale)),max(1,round(im.height*scale))
        self.mask=np.asarray(Image.fromarray(mask).resize((w,h)))
        self.feet=[(x*scale,y*scale) for x,y in found]
        self.tall=tall*scale
        weight=self.mask.sum(0)
        middle=np.average(np.arange(w),weights=weight) if weight.any() else w/2
        middle=.6*middle+.4*np.mean([x for x,_ in self.feet])
        self.place=Place(round(MIDDLE-middle),round(base-self.feet[0][1]),w,h)

    def floor(self,dark):
        """The shadow and the reflection on the floor, as a Floor."""
        x0,y0,w,h=self.place
        rows=TALL-TOP
        y0-=TOP
        mask=self.mask
        across=sorted(self.feet)
        # How high the floor is under each column. It goes from one foot to the other.
        ground=np.interp(np.arange(w),[x for x,_ in across],[y for _,y in across])
        back=min(y for _,y in self.feet)+y0
        squash=min(.19,max(.06,(back-(HORIZON-TOP)-4)/self.tall))
        near,far=self.feet[0],self.feet[-1]
        slope=(far[1]-near[1])/((far[0]-near[0]) or 1) if len(self.feet)>1 else 0
        # It falls away from the back foot, never along the line between the feet.
        lean=-.285 if slope>.18 and far[0]<near[0] else .285
        def inside(x,y):return (x>=0)&(x<WIDE)&(y>=0)&(y<rows)
        yy,xx=np.nonzero(mask)
        up=ground[xx]-yy
        keep=up>-h*.02
        xx,up=xx[keep],np.maximum(up[keep],0)
        x,y=np.round(xx+x0-up*lean).astype(int),np.round(ground[xx]+y0-up*squash).astype(int)
        keep=inside(x,y)
        x,y,up=x[keep],y[keep],up[keep]/self.tall
        # One outline, blurred more and more. Each spot blends between those by how far up the figure it came from,
        # so the shadow gets softer and lighter without any edge along the way.
        def blur(a,s,reach=4):return gaussian_filter(a,s,mode='constant',truncate=reach)
        outline=np.zeros((rows,WIDE),np.uint8)
        outline[y,x]=255
        outline=np.asarray(Image.fromarray(outline).filter(ImageFilter.MaxFilter(3)),np.float32)/255
        total,count=np.zeros((2,rows,WIDE),np.float32)
        np.add.at(total,(y,x),up)
        np.add.at(count,(y,x),1)
        on=(count>0).astype(np.float32)
        average=total/np.maximum(count,1)
        high=(blur(average*on,16,3)+blur(average*on,50,3)*.02)/(blur(on,16,3)+blur(on,50,3)*.02+1e-6)
        high=np.clip(high,0,1)
        stack=np.stack([blur(outline,s) for s in (1.6,3,5.5,9,14)])
        step=np.clip(high**.8*5.2,0,len(stack)-1.001)
        low=step.astype(int)
        part=step-low
        r,c=np.indices(low.shape)
        shadow=(stack[low,r,c]*(1-part)+stack[low+1,r,c]*part)*(1-.72*high**.75)
        # It is gone before the floor ends.
        edge=HORIZON-TOP+((np.arange(WIDE)-WIDE/2)/PLANET[0])**2*470
        end=np.clip((np.arange(rows)[:,None]-edge)/44,0,1)
        shadow*=end*end*(3-2*end)
        # Darkest right where a foot touches.
        yy,xx=np.nonzero(mask)
        up=ground[xx]-yy
        keep=(up<self.tall*.035)&(up>-h*.03)
        x,y=xx[keep]+x0,np.round(ground[xx[keep]]+y0-up[keep]*.35).astype(int)
        keep=inside(x,y)
        pool=np.zeros((rows,WIDE),np.uint8)
        pool[y[keep],x[keep]]=255
        pool=blur(np.asarray(Image.fromarray(pool).filter(ImageFilter.MaxFilter(5)),np.float32)/255,6)
        shadow=1-(1-shadow*(.76 if dark else .46))*(1-pool*(.6 if dark else .42))
        return Floor(Image.fromarray(np.clip(shadow*255,0,255).astype(np.uint8),'L'),self.mirror(ground,y0,rows,.58 if dark else .46))

    def mirror(self,ground,y0,rows,strength):
        """The figure upside down under itself, weaker and softer further down."""
        x0,_,w,h=self.place
        deep=112
        art=np.asarray(self.im.resize((w,h),Image.Resampling.LANCZOS))
        out=np.zeros((rows,WIDE,4),np.float32)
        for d in range(deep):
            y=np.round(ground-d/.6).astype(int)
            x=np.flatnonzero((y>=0)&(y<h))
            at=np.round(ground[x]+y0+d).astype(int)
            keep=(at>=0)&(at<rows)&(x+x0>=0)&(x+x0<WIDE)
            x,at=x[keep],at[keep]
            color=art[y[x],x].astype(np.float32)
            solid=color[:,3]*self.mask[y[x],x]*strength*(1-d/deep)**1.5
            out[at,x+x0,:3]=color[:,:3]*solid[:,None]/255
            out[at,x+x0,3]=solid
        far=np.clip((np.arange(rows)[:,None]-np.interp(np.arange(WIDE)-x0,np.arange(w),ground)[None]-y0)/deep,0,1)[...,None]
        near,soft=(np.dstack([gaussian_filter(out[...,c],s,mode='constant') for c in range(4)]) for s in (.8,3.2))
        out=near*(1-far)+soft*far
        out[...,:3]=np.clip(out[...,:3]/np.maximum(out[...,3:],1e-3)*255,0,255)
        return Image.fromarray(out.astype(np.uint8),'RGBA')

# Keeping them

_figures=[]
def figure_of(im,key=''):
    """The Figure for a picture, or None. The last few are kept, as the dashboard and a build show the same one."""
    for one,figure in _figures:
        if one is im:return figure
    try:figure=Figure(im,key)
    except (ValueError,ZeroDivisionError):return None
    _figures.insert(0,(im,figure))
    del _figures[3:]
    return figure

def name_of(figure,dark):
    """The same for the same picture, whatever file it came from."""
    im=figure.im
    return hashlib.sha256(f'{VERSION} {im.size} {len(figure.feet)} {bool(dark)}{WINGSPAN if figure.wings else ""}'.encode()+im.resize((64,96),Image.Resampling.BOX).tobytes()).hexdigest()

def saved(name):
    """A Floor from disk, or None."""
    try:
        with Image.open(CACHE/(name+'.png')) as im:
            im.load()
            if im.size!=(WIDE,2*(TALL-TOP)) or im.mode!='RGBA':return None
            half=TALL-TOP
            return Floor(im.crop((0,0,WIDE,half)).getchannel('A'),im.crop((0,half,WIDE,2*half)))
    except (OSError,ValueError,SyntaxError):return None

def keep(name,floor):
    half=TALL-TOP
    im=Image.new('RGBA',(WIDE,2*half))
    im.putalpha(0)
    shadow=Image.new('RGBA',(WIDE,half))
    shadow.putalpha(floor.shadow)
    im.paste(shadow,(0,0))
    im.paste(floor.reflection,(0,half))
    try:
        CACHE.mkdir(parents=True,exist_ok=True)
        part=CACHE/(name+'.part')
        im.save(part,'PNG',compress_level=4)
        part.replace(CACHE/(name+'.png'))
    except OSError:pass
