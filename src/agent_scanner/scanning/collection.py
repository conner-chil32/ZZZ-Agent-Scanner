"""Character unlocks and the scrollable Outfit Display."""
import re
from functools import lru_cache

import numpy as np
from PIL import Image
from playwright.sync_api import Error
from scipy import ndimage

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import ASSETS
from agent_scanner.scanning import performance as perf, scanner as s

FIELDS=('mindscapes','potential_vision','skins')

@lru_cache(None)
def template(key):
    with Image.open(ASSETS/(key+'.png')) as im:
        a=np.asarray(im.convert('L'),dtype=float)
    a-=a.mean()
    return a/np.linalg.norm(a)

def locate(im,key,x,y,pad=7):
    a=template(key)
    h,w=a.shape
    patch=np.asarray(im.crop((x-pad,y-pad,x+w+pad,y+h+pad)).convert('L'),dtype=float)
    blocks=np.lib.stride_tricks.sliding_window_view(patch,(h,w))
    # Summed-area tables avoid a large temporary per template search.
    def sums(values):
        table=np.pad(values,((1,0),(1,0))).cumsum(0).cumsum(1)
        return table[h:,w:]-table[:-h,w:]-table[h:,:-w]+table[:-h,:-w]
    norm=np.sqrt(np.maximum(sums(patch*patch)-sums(patch)**2/(w*h),1))
    scores=np.einsum('ijkl,kl->ij',blocks,a)/norm
    dy,dx=np.unravel_index(scores.argmax(),scores.shape)
    return float(scores[dy,dx]),int(dx-pad),int(dy-pad)

def score(*args):
    return locate(*args)[0]

# This layout has the indicator area but no Potential Vision counter.
NO_POTENTIAL_VISION={'ye_shunguang'}

def counters(im,runs,name=''):
    result={}
    errors=[]
    a=np.asarray(im.crop((0,0,480,890)).convert('RGB'))
    states=[]
    for x in range(232,458,45):
        r,g,b=a[850:886,x-18:x+18].astype(int).transpose(2,0,1)
        yellow=(r>145)&(g>135)&(b<110)
        gray=(r>55)&(abs(r-b)<22)&(abs(g-b)<22)
        states.append(1 if yellow.sum()>90 else 0 if gray.sum()>95 else -1)
    n=states.count(1)
    if states==[1]*n+[0]*(6-n):result['mindscapes']=n
    else:errors.append('mindscapes')
    if ck.key(name) in NO_POTENTIAL_VISION:return result,errors
    value,uncertain=potential(im,runs)
    if value is not None:result['potential_vision']=value
    elif uncertain:errors.append('potential_vision')
    return result,errors

def fraction(text):
    match=re.search(r'(?<!\d)([0-6])\s*[/／⁄]\s*6(?!\d)',text)
    return int(match[1]) if match else None

def potential(im,runs):
    line=''.join(t for x,y,t in sorted(runs) if 502<x<703 and 837<y<899)
    value=fraction(line)
    if value is not None:return value,False
    badge,dx,dy=locate(im,'str',531,855,24)
    if badge<=.32 and not re.search(r'\bSTR',line,re.I):return None,False
    # Read the entire fraction, including the slash, before isolating one digit.
    patch=im.crop((578+dx,846+dy,686+dx,893+dy))
    full=fraction(s.ocr(s.clean(patch),7))
    if full is not None and badge>.52:return full,False
    votes=[]
    for mode,left,right in [(7,584,612),(8,582,614),(10,584,612)]:
        digit=s.ocr(s.clean(im.crop((left+dx,851+dy,right+dx,886+dy))),mode,True).strip()
        if re.fullmatch('[0-6]',digit):votes.append(int(digit))
    if full is not None and votes and set(votes)=={full}:return full,False
    if badge>.52 and len(votes)>=2 and len(set(votes))==1 and full is None:return votes[0],False
    return None,True

def add_skin(skins,name,state):
    name=' '.join(name.split())
    if not name or state not in ('owned','locked'):raise ValueError('Check skin name and ownership.')
    key=next((k for k in skins if k.casefold()==name.casefold()),name)
    if skins.get(key)!='owned':skins[key]=state

def cards(panel,runs,agent):
    # Locate full cards by the continuous bright rails on either edge.
    im=panel.resize((720,round(panel.height*720/panel.width)))
    a=np.asarray(im.convert('L'))
    rail=(a[:,39:44].mean(1)>40)|(a[:,676:681].mean(1)>40)
    rail[:78]=False
    groups=ndimage.find_objects(ndimage.label(ndimage.binary_closing(rail,iterations=3))[0])
    for (span,) in groups:
        if not 333<=span.stop-span.start<=395:continue
        cy=(span.start+span.stop)//2
        y=cy+159
        if y+16>im.height or cy-171<78:continue
        pieces=sorted((x,t) for x,ty,t in runs if 32<x<690 and abs(ty-y)<19)
        name=' '.join(t for _,t in pieces).strip()
        if not name:
            crop=im.crop((48,y-20,620,y+20)).convert('L').point(lambda v:255 if v>135 else 0)
            name=s.ocr(s.clean(crop),7).strip()
            if ':' in name:
                from difflib import SequenceMatcher
                prefix,rest=name.split(':',1)
                if SequenceMatcher(None,prefix.casefold(),agent.casefold()).ratio()>.78:
                    name=agent+': '+rest.strip()
        if not name or not any(c.isalpha() for c in name):raise ValueError('Unreadable outfit title')
        lock=score(im,'lock',630,cy-162,10)
        if .42<lock<.63:raise ValueError('Uncertain outfit lock')
        yield cy,name,'locked' if lock>=.63 else 'owned'

# The heading is fixed. Find the scroll container within its modal, including
# non-overflowing menus, and map displayed text into the 720px reference frame.
MENU="""(heading, target)=>{
 let modal=heading;
 for(; modal; modal=modal.parentElement){
   let r=modal.getBoundingClientRect();
   if(r.width>220 && r.height>r.width*.65 && r.height<r.width*1.65 &&
      r.width<innerWidth*.92 && r.top>=-1 && r.bottom<=innerHeight+1)break;
 }
 if(!modal)return null;
 const b=modal.getBoundingClientRect(), scale=720/b.width;
 const choices=[modal,...modal.querySelectorAll('*')].filter(el=>{
   const r=el.getBoundingClientRect();
   return r.width>b.width*.73 && r.height>b.width*.43 && el.scrollHeight>el.clientHeight+2 &&
     /scroll|auto|hidden/.test(getComputedStyle(el).overflowY);
 }).sort((a,b)=>(b.scrollHeight-b.clientHeight)-(a.scrollHeight-a.clientHeight));
 const el=choices[0]||modal, ratio=el.getBoundingClientRect().height/el.offsetHeight*scale;
 if(target!==null)el.scrollTo({top:target/ratio,behavior:'instant'});
 const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT),runs=[];
 while(walker.nextNode()){
   const n=walker.currentNode,t=n.textContent.trim();
   if(!t)continue;
   const range=document.createRange();range.selectNodeContents(n);
   const r=range.getBoundingClientRect();
   if(r.width && r.height)runs.push([(r.left+r.width/2-b.left)*scale,(r.top+r.height/2-b.top)*scale,t]);
 }
 return {box:[b.left,b.top,b.right,b.bottom].map(Math.round),runs,
         pos:el.scrollTop*ratio,end:(el.scrollHeight-el.clientHeight)*ratio};
}"""

def outfits(page,area,agent,folder,caps,check,skins):
    l,t,r,b=area
    heading=page.get_by_text('Outfit Display',exact=True).first
    with perf.span('Browser interaction'):
        page.mouse.click(round(l+908*(r-l)/1576),round(t+715*(b-t)/1846))
        page.mouse.move(1,1)
    box=None
    try:
        heading.wait_for(state='visible',timeout=6000)
        with perf.span('Popup open pauses'):
            previous=None
            for _ in range(12):
                state=heading.evaluate(MENU,None,timeout=1500)
                if state and state['runs']:
                    signature=(state['box'],state['end'],state['runs'])
                    if signature==previous:break
                    previous=signature
                page.wait_for_timeout(100)
        target=0
        seen={}
        for step in range(40):
            check()
            state=heading.evaluate(MENU,target,timeout=2500)
            if not state:raise ValueError('Outfit bounds')
            box=state['box']
            perf.pause(page,350,'Scrolling pauses')
            state=heading.evaluate(MENU,None,timeout=2500)
            if not state or abs(state['pos']-min(target,state['end']))>6:raise ValueError('Outfit scrolling')
            box=state['box']
            panel=s.shot(page,tuple(box))
            caps.save(panel,folder/f'skins-{step}.png')
            found=list(cards(panel,state['runs'],agent))
            if not found:raise ValueError('No complete outfit cards')
            for cy,name,status in found:
                pos=state['pos']+cy
                key=next((k for k in seen if abs(k-pos)<25),pos)
                seen[key]=(name,status)
                add_skin(skins,name,status)
            if state['pos']>=state['end']-2:
                order=sorted(seen)
                if order[0]>410 or any(y-x>455 for x,y in zip(order,order[1:])):
                    raise ValueError('Skipped outfit card')
                if order[-1]-state['pos']<panel.height*720/panel.width-365 and state['end']>2:
                    raise ValueError('Bottom outfit cut off')
                if len(seen)==1 and state['end']>20:raise ValueError('Incomplete outfit list')
                if seen[order[-1]][1]!='owned':raise ValueError('Base outfit not verified')
                return
            target=min(state['end'],state['pos']+405)
        raise ValueError('Outfit scroll limit')
    finally:
        if heading.is_visible():
            if box:
                x,y,u,v=box
                page.mouse.click(round(u-.065*(u-x)),round(y+.057*(u-x)))
            else:
                p=heading.bounding_box()
                if p:page.mouse.click(max(1,p['x']-80),p['y'])
            try:
                with perf.span('Popup close pauses'):
                    heading.wait_for(state='hidden',timeout=3900)
            except Error as exc:raise RuntimeError('Could not close Outfit Display') from exc

def indicator_strip(image):
    # Resample only the rows containing the hanger, STR and numbered circles.
    band=image.resize((960,236),box=(0,680*image.height/1846,
                                    960*image.width/1576,916*image.height/1846))
    canvas=Image.new('RGB',(960,916))
    canvas.paste(band,(0,680))
    return canvas

def collect(page,area,agent,name,folder,caps,check):
    im=indicator_strip(agent)
    result,errors=counters(im,s.visible(page,area),name)
    if errors:
        check()
        perf.pause(page,600,'Retry pauses')
        x,y,u,v=area
        band=(x,round(y+680*(v-y)/1846),round(x+960*(u-x)/1576),round(y+916*(v-y)/1846))
        im=Image.new('RGB',(960,916))
        im.paste(s.shot(page,band).resize((960,236)),(0,680))
        retry,remaining=counters(im,s.visible(page,area),name)
        for key in errors.copy():
            if key in retry:
                result[key]=retry[key]
                errors.remove(key)
    if 'potential_vision' in errors:
        caps.save(im.crop((486,817,720,911)).resize((702,282)),folder/'potential-vision.png')
    badge=score(im,'hanger',890,698)
    skins={}
    if badge>.54:
        for attempt in range(2):
            check()
            skins.clear()
            try:
                outfits(page,area,ck.display(name),folder,caps,check,skins)
                break
            except (Error,ValueError):
                if attempt:errors.append('skins')
                else:perf.pause(page,800,'Retry pauses')
    elif badge>.46:errors.append('skins')
    result['skins']=skins
    return result,errors
