"""Locate roster cards, page layout, popups and empty slots in screenshots."""
import numpy as np
from scipy import ndimage as ndi

from agent_scanner.scanning import performance as perf

def boxes(mask):
    labels,n=ndi.label(mask)
    for y,x in ndi.find_objects(labels):
        w,h=x.stop-x.start,y.stop-y.start
        if w>=30 and h>=20:
            yield x.start,y.start,w,h

def gray(im):
    return np.asarray(im.convert('L'))

@perf.timed('Image analysis')
def cards(im):
    g=gray(im)
    options=[]
    for cut in (6,15):
        candidates=[(x,y,w,h) for x,y,w,h in boxes(g>cut)
                    if 44<=w<=260 and .735<w/h<.86 and
                    (g[y+int(.81*h):y+int(.96*h),x:x+w]>130).mean()>.015]
        for _,_,size,_ in candidates:
            group=[b for b in candidates if abs(b[2]-size)<size*.07]
            if len(group)>len(options): options=group
    rows=[]
    for x,y,w,h in sorted(options,key=lambda b:b[1]):
        if not rows or y-rows[-1][0][1]>.25*h: rows.append([])
        rows[-1].append((x,y,w,h))
    return [(x+w//2,y+int(h*.42)) for row in rows for x,y,w,h in sorted(row)]

@perf.timed('Image analysis')
def layout(im):
    g=gray(im)
    for mask,offset,top,width in [((g>=25)&(g<=35),62,1603,227),(g<16,112,1643,108)]:
        tiles=[b for b in boxes(mask) if .83<b[2]/b[3]<1.36 and b[2]>=40]
        for x,y,w,h in tiles:
            row=sorted(b for b in tiles if abs(b[1]-y)<w*.08 and abs(b[2]-w)<w*.1)
            if len(row)!=6: continue
            scale=float(np.median([(row[i+1][0]-row[i][0])/242 for i in range(5)])) if w>200 else (row[-1][0]-row[0][0])/1210
            if abs(w-width*scale)>w*.09 or any(abs(a-row[0][0]-242*i*scale)>5 for i,(a,*_) in enumerate(row)): continue
            left=row[0][0]-offset*scale
            upper=min(b[1] for b in row)-top*scale
            if upper+scale*40<0: continue
            return tuple(round(v) for v in (left,upper,left+1576*scale,upper+1846*scale))

@perf.timed('Image analysis')
def popup(im):
    g=gray(im)
    for x,y,w,h in boxes(g<16):
        if w<230 or not 9<w/h<11: continue
        bottom=y+round(w*784/714)
        if bottom>im.height+3: continue
        body=g[y+h:bottom,x:x+w]
        if ((body>=25)&(body<=36)).mean()>.55 and (g[y:y+h,x:x+w]>150).mean()>.01:
            edge=round(w/357)
            return (x-edge,y-edge,x+w+edge,bottom)

@perf.timed('Image analysis')
def vacant_slots(agent,positions):
    """Look for the empty socket artwork, independent of OCR and item level."""
    im=agent.convert('RGB').resize((1576,1846))
    empty=set()
    for key,(x,y) in positions.items():
        engine=key=='engine'
        r=91 if engine else 68
        patch=np.asarray(im.crop((x-r-12,y-r-12,x+r+13,y+r+13)))
        yy,xx=np.ogrid[-r-12:r+13,-r-12:r+13]
        distance=np.hypot(xx,yy)
        inner=patch[distance<r*.77]
        rim=patch[(distance>r+2)&(distance<r+10)]
        # A loaded item has artwork, a colored disc rim or a bright level tag.
        if inner.std()>5 or np.percentile(rim,25)>35:continue
        if np.percentile(inner,99)>70 or np.percentile(inner,1)<42:continue
        if engine:
            if 46<=inner.mean()<=52 and inner.std()<2:
                empty.add(key)
        else:
            # The unoccupied disc has a faint X across the grey center.
            cross=patch[(distance<43)&(abs(abs(xx)-abs(yy))<5)]
            bg=patch[(distance<48)&(abs(abs(xx)-abs(yy))>16)]
            if 51<=inner.mean()<=60 and cross.mean()>bg.mean()+1:
                empty.add(key)
    return empty
