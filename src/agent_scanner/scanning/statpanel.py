"""Read the independently scrolling attribute pane without moving the document."""
import re

from playwright.sync_api import Error

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.scanning import performance as perf

FIND = """([x,y,w,h])=>{
 for (const el of document.elementsFromPoint(x,y)){
  for(let n=el;n && n!==document.body;n=n.parentElement){
   const b=n.getBoundingClientRect();
   if(b.width<w*.70 || b.width>w*1.22 || b.height<h*.70 || b.height>h*1.2)continue;
   if(n.scrollHeight>n.clientHeight+2 && /auto|scroll|overlay|hidden/.test(getComputedStyle(n).overflowY))return n;
  }
 }
 return null
}"""
READ = """el=>{
 const b=el.getBoundingClientRect(), nodes=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);
 let n,spans=[];
 while(n=nodes.nextNode()){
   if(!n.textContent.trim())continue;
   const r=document.createRange();r.selectNodeContents(n);
   const q=r.getBoundingClientRect(),y=q.top+q.height/2-b.top;
   if(!q.width||!q.height||y<0||y>b.height||q.right<b.left||q.left>b.right)continue;
   if(getComputedStyle(n.parentElement).visibility==='hidden')continue;
   spans.push([q.left-b.left,q.right-b.left,y,n.textContent.trim()]);
 }
 return {top:el.scrollTop,end:el.scrollHeight-el.clientHeight,w:b.width,h:b.height,
         step:b.height/el.clientHeight,x:b.left,y:b.top,spans};
}"""

@perf.timed('Stats panel processing')
def locate(page,area):
    l,t,r,b=area
    w=(r-l)/1576
    h=(b-t)/1846
    for frame in page.frames:
        try:
            offset={'x':0,'y':0} if frame==page.main_frame else frame.frame_element().bounding_box()
            if not offset:continue
            handle=frame.evaluate_handle(FIND,[l+1200*w-offset['x'],t+545*h-offset['y'],525*w,623*h])
            if handle.as_element():
                move(page,handle,0)
                return handle,offset
            handle.dispose()
        except Error:continue
    return None

@perf.timed('Browser interaction')
def move(page,handle,pos):
    handle.evaluate("(el,y)=>el.scrollTo({top:y,behavior:'instant'})",pos)
    perf.pause(page,350,'Scrolling pauses')

def parse(label,value):
    key=re.sub('[^a-z0-9]+','_',label.lower()).strip('_')
    value=value.replace(',','').replace(' ','').rstrip('%')
    if not key or not key[0].isalpha() or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',value):return None
    return key,float(value) if '.' in value else int(value)

def rows(state,pitch):
    # Match labels to the rightmost total on their line, ignoring stacked bonuses.
    w=state['w']
    for x,right,y,txt in state['spans']:
        if x>w*.33 or not re.search('[a-zA-Z]',txt):continue
        line=sorted((a,z,s) for a,z,v,s in state['spans'] if abs(v-y)<pitch*.13)
        if not line or line[-1][1]<w*.82:continue
        label=' '.join(s for a,z,s in line if a<w*.78 and re.search('[a-zA-Z]',s))
        value=line[-1][2]
        if value=='%' and len(line)>1:value=line[-2][2]
        if len(line)==1:
            m=re.fullmatch(r'(.+?)\s+([+-]?[\d.,]+%?)',txt)
            if not m:continue
            label,value=m.groups()
        pair=parse(label,value)
        if pair:yield y,pair

# Resolve the displayed rows before committing any positional OCR guesses.
BASE=('hp','atk','def','impact','crit_rate','crit_dmg','anomaly_mastery',
      'anomaly_proficiency','pen_ratio','energy_regen')
SPECIAL={'sheer_force','laceration_dmg','automatic_sharpness_accumulation','pen'}
def recognized(key):
    return key in BASE or key in SPECIAL or key.endswith('_dmg_bonus')

def assign(values,i,key,val):
    if i<10:
        if not recognized(key):return False
        old=BASE[i]
        if key!=old:
            # Never remove a different stat on the strength of a shifted label alone.
            if (old,key) not in {('atk','laceration_dmg'),('energy_regen','automatic_sharpness_accumulation'),
                                  ('pen_ratio','sheer_force'),('pen_ratio','pen')}:
                return False
            values.pop(old,None)
        elif i==8:
            if val>100 and 'sheer_force' in values:return False
            values.pop('sheer_force',None)
        elif i==1:values.pop('laceration_dmg',None)
        elif i==9:values.pop('automatic_sharpness_accumulation',None)
    elif key in values:return False
    values[key]=val
    return True

def needs_bonus(values,agent):
    # Remielle's panel ends without an elemental DMG Bonus row.
    return ck.key(agent) not in ('remielle','remielle_dan') and not any(
        k.endswith('_dmg_bonus') for k in values)

def validate(record,warnings,agent=''):
    values=record['stats']
    ratio=values.get('pen_ratio')
    if ratio is not None and not 0<=ratio<=100:
        values['pen_ratio']=None
        warnings.append('stats_row_9')
    if needs_bonus(values,agent):
        warnings.append('stats_damage_bonus')
    return list(dict.fromkeys(warnings))

@perf.timed('Stats panel processing')
def collect(page,found,area,record,folder,shot,clean,ocr,captures,agent=''):
    return validate(record,read_rows(page,found,area,record,folder,shot,clean,ocr,captures,agent),agent)

def read_rows(page,found,area,record,folder,shot,clean,ocr,captures,agent=''):
    if not found:return ['stats_panel_not_detected']
    handle,offset=found
    pitch=(area[3]-area[1])*63/1846
    seen=set()
    expected=10
    prev=target=0
    try:
        for step in range(20):
            for attempt in range(3):
                if attempt:perf.pause(page,600*attempt,'Retry pauses')
                if attempt and step:move(page,handle,target)
                state=handle.evaluate(READ)
                scale=state['step']
                pos=state['top']*scale
                h=state['h']
                expected=round((h+state['end']*scale)/pitch)
                if not 10<=expected<=150:return ['stats_panel_geometry']
                pitch=(h+state['end']*scale)/expected
                visible={i for i in range(expected) if pitch*.29<=(i+.5)*pitch-pos<=h-pitch*.29}
                for y,(key,val) in rows(state,pitch):
                    i=int((pos+y)/pitch)
                    if i not in visible or i in seen:continue
                    if assign(record['stats'],i,key,val):seen.add(i)
                def needs(i):
                    if i in seen:return False
                    if i>=10:return True
                    return i==8 and (record['stats'].get('pen_ratio') or 0)>100
                if any(needs(i) for i in visible):
                    x=offset['x']+state['x']
                    y=offset['y']+state['y']
                    crop=shot(page,tuple(round(v) for v in (x,y,x+state['w'],y+h)))
                    captures.save(crop,folder/f'stats-{step}.png')
                    for i in sorted(visible-seen):
                        if not needs(i):continue
                        cy=(i+.5)*pitch-pos
                        row=crop.crop((round(crop.width*.097),round(cy-.4*pitch),round(crop.width*.985),round(cy+.4*pitch)))
                        text=ocr(clean(row),[7,6,11][attempt])
                        m=re.fullmatch(r'(.+?)\s+([+-]?[\d.,]+%?)',' '.join(text.split()))
                        pair=parse(*m.groups()) if m else None
                        if pair and assign(record['stats'],i,*pair):
                            seen.add(i)
                if not any(needs(i) for i in visible) and (not step or state['top']>prev+.5):break
            if state['top']>=state['end']-1:break
            prev=state['top']
            target=min(state["end"],prev+.70*h/scale)
            move(page,handle,target)
        # Recheck the bottom when the row-count estimate missed a short final line.
        # Only accept named bonus rows, never infer the element from the character.
        if needs_bonus(record['stats'],agent):
            move(page,handle,state['end'])
            state=handle.evaluate(READ)
            for _,(key,val) in rows(state,pitch):
                if key.endswith('_dmg_bonus'):record['stats'][key]=val
            if needs_bonus(record['stats'],agent):
                x=offset['x']+state['x']
                y=offset['y']+state['y']
                bottom=shot(page,tuple(round(v) for v in (x,y+max(0,state['h']-pitch*3),x+state['w'],y+state['h'])))
                captures.save(bottom,folder/'stats-bottom.png')
                for line in ocr(clean(bottom),6).splitlines():
                    match=re.search(r'([A-Za-z]+)\s+DMG\s+Bonus\b.*?([+-]?[\d.,]+)\s*%?\s*$',line,re.I)
                    if match:
                        pair=parse(match[1]+' DMG Bonus',match[2])
                        if pair:record['stats'][pair[0]]=pair[1]
        return [f'stats_row_{i+1}' for i in range(10,expected) if i not in seen]
    finally:
        move(page,handle,0)
        if handle.evaluate('el=>el.scrollTop')>1:raise RuntimeError('Could not reset stats scroll position.')
        handle.dispose()
