"""Directory summaries. No detail-page or media requests."""
import re
from urllib.parse import unquote,urlsplit,parse_qs
SEARCH='https://zenless-zone-zero.fandom.com/wiki/Special:Search?scope=internal&query=W-Engine&ns%5B0%5D=6&filter='
READ=r"""async search=>{
 const txt=e=>e?.innerText?.replace(/\s+/g,' ').trim()||'';
 const names=[];
 let next='';
 if(search){
  for(const a of document.querySelectorAll('a[href]')){
   if(a.origin!==location.origin)continue;
   if(/\/wiki\/File:/i.test(a.pathname))names.push(a.pathname.split('/wiki/')[1]);
   if(a.pathname===location.pathname&&(/next/i.test(a.rel+' '+a.title+' '+a.getAttribute('aria-label'))||txt(a)==='Next'))next=a.href;
  }
 }else{
  for(const table of document.querySelectorAll('table')){
   const header=[...table.rows].find(r=>[...r.cells].some(c=>/^title$/i.test(txt(c))));
   if(!header)continue;
   const i=[...header.cells].findIndex(c=>/^title$/i.test(txt(c)));
   const cols=[...header.cells].map(c=>((txt(c)||c.textContent||'').trim().toLowerCase()));
   const ri=cols.indexOf('rank'),si=cols.indexOf('specialty');
   if(ri<0||si<0)continue;
   const bi=cols.findIndex(h=>/^base\s*stats?$/i.test(h));
   const ai=cols.findIndex(h=>/^advanced\s*stats?$/i.test(h));
   // Move the table's own scroll container, keeping the page at the same row.
   if(bi>=0&&ai>=0){
    let moved=false;
    for(let box=table;box;box=box.parentElement){
     if(box.scrollWidth<=box.clientWidth+1)continue;
     if(box!==document.scrollingElement&&!/auto|scroll|hidden/.test(getComputedStyle(box).overflowX))continue;
     const b=box.getBoundingClientRect();
     const left=box===document.scrollingElement?0:b.left+box.clientLeft;
     const right=left+box.clientWidth;
     const first=header.cells[bi].getBoundingClientRect();
     const last=header.cells[ai].getBoundingClientRect();
     const delta=last.right>right-10?last.right-right+12:first.left<left?first.left-left:0;
     if(delta){
      const before=box.scrollLeft;
      box.scrollLeft+=delta;
      moved ||= before!==box.scrollLeft;
     }
    }
    if(moved)await new Promise(resolve=>setTimeout(resolve,220));
   }
   const cues=cell=>{
    if(!cell)return [];
    const values=[txt(cell),cell.getAttribute('data-sort-value')];
    for(const e of cell.querySelectorAll('img,a,span,[aria-label]')){
     for(const attr of ['alt','title','aria-label','data-image-name','data-src','src','href']){
      let val=e.getAttribute(attr);
      if(!val)continue;
      try{val=decodeURIComponent(val)}catch{}
      values.push(val.split('/revision/')[0].split('?')[0].split('/').pop());
     }
    }
    return values.filter(Boolean).map(v=>v.replace(/\.(png|webp|svg|jpg)$/i,'').replace(/[_:-]+/g,' ').trim());
   };
   for(const row of table.rows){
    const cell=row.cells[i];
    if(row===header||!cell)continue;
    const link=cell.querySelector('a[href*="/wiki/"]');
    if(!link||link.origin!==location.origin||!txt(link))continue;
    names.push({name:txt(link),rank:cues(row.cells[ri]),specialty:cues(row.cells[si]),base:txt(row.cells[bi]),advanced:txt(row.cells[ai])});
   }
  }
 }
 const el=document.scrollingElement;
 return {names,next,y:el.scrollTop,bottom:el.scrollTop+innerHeight>=el.scrollHeight-5};
}"""

def title(raw,search):
    if search:
        m=re.fullmatch(r'File:W[- ]Engine (.+)\.(?:png|webp)',unquote(raw).replace('_',' '),re.I)
        if not m:return ''
        raw=m[1]
        if re.search(r' (?:Animation|Icon|Render|Model|Awakened|Template|Material|Background)$',raw,re.I):return ''
    return ' '.join(raw.split())

STAT_FIELDS=('Base Stat','Advanced Stat')
FIELDS=('rank','specialty')+STAT_FIELDS

def stat(text):
    # Preserve units and decimal precision. Never fill a missing endpoint by guessing.
    text=' '.join(text.split()).replace('％','%')
    match=re.fullmatch(r'([^\d:]+?)\s*:?\s*(\d+(?:\.\d+)?)\s*(%?)\s*[-‐‑‒–—−~～]\s*(\d+(?:\.\d+)?)\s*(%?)',text)
    if not match:return
    label,low,p,high,q=match.groups()
    if not label.strip() or float(low)>float(high) or (p and not q):return
    return f'{label.strip()} {low}{p}-{high}{q}'

def metadata(row):
    ranks=set()
    for cue in row['rank']:
        ranks.update(re.findall(r'\b[SAB]\b',cue.upper()))
    specs=set()
    for cue in row['specialty']:
        specs.update(v.title() for v in re.findall(r'\b(?:Anomaly|Attack|Defense|Stun|Support|Rupture|Armorer)\b',cue,re.I))
    visible=row['specialty'][0] if row['specialty'] else ''
    if not specs and re.fullmatch('[A-Za-z]{3,24}',visible) and visible.lower() not in ('icon','specialty','unknown','image','none'):
        specs.add(visible.title())
    return {'Base Stat':stat(row.get('base','')),'Advanced Stat':stat(row.get('advanced','')),**dict(rank=next(iter(ranks)) if len(ranks)==1 else None,
                specialty=next(iter(specs)) if len(specs)==1 else None)}

def run(c,page,data,search,check,send):
    known={c.key(n):n for n in data}
    seen={}
    observed={}
    review=c.ROOT/'directory_review.json'
    url=SEARCH if search else c.LIST
    pages=set()
    while url and url not in pages:
        pages.add(url)
        send('stage',f'Reading names • page {len(pages)}' if search else 'Reading directory and scrolling to the stat columns…')
        c.navigate(page,url,check,send)
        idle=0
        previous=None
        for step in range(250):
            check()
            if c.gate(page,check,send):idle=0
            info=page.evaluate(READ,search)
            batch=[]
            for raw in info['names']:
                name=title(raw if search else raw['name'],search)
                k=c.key(name)
                if not k:continue
                if k not in seen:
                    name=known.get(k,name)
                    seen[k]=name
                    data.setdefault(name,{'name':name})
                    observed[name]={}
                    batch.append(name)
                if not search:
                    name=seen[k]
                    for field,value in metadata(raw).items():
                        if value and observed[name].get(field)!=value:
                            observed[name][field]=value
                            if data[name].get('manual_lock'):continue
                            if field in STAT_FIELDS:
                                data[name].setdefault('stats',{})[field]=value
                            else:data[name][field]=value
                            batch.append(name)
            if batch:
                c.save(c.DB,data)
                c.save(c.ROOT/'w_engine_names.json',list(seen.values()))
                if search:send('names',list(seen.values()))
                else:
                    issues={n:[f for f in FIELDS if not fields.get(f)] for n,fields in observed.items() if len(fields)<len(FIELDS)}
                    c.save(review,issues)
                    send('stats',sum(all(v.get(f) for f in STAT_FIELDS) for v in observed.values()))
                    send('names',[f"{v.get('rank','?')}  •  {v.get('specialty','?')}  •  {n}" for n,v in observed.items()])
            state=(info['y'],len(seen))
            idle=idle+1 if previous==state else 0
            previous=state
            if info['bottom'] and idle>=(3 if seen else 15):break
            if idle>18:raise ValueError('Scrolling stopped. Check the page and any consent prompt.')
            page.evaluate('()=>window.scrollBy(0,Math.floor(innerHeight*.8))')
            page.wait_for_timeout(450)
        else:raise ValueError('Scroll limit reached. Partial names saved.')
        url=info['next'] if search else ''
        if url:
            p=urlsplit(url)
            if p.hostname!='zenless-zone-zero.fandom.com' or p.scheme!='https' or p.path!='/wiki/Special:Search' or parse_qs(p.query).get('query')!=['W-Engine']:break
    if not seen:raise ValueError('No names found. Check the browser page. Existing lookup unchanged.')
    if not search:
        for k,n in known.items():
            if k not in seen:issues[n]=['Not found in this pass']
        c.save(review,issues)
        send('log',f'{len(issues)} entries need review. See directory_review.json.')
    send('log',f'{len(seen)} unique names saved. '+('Count differs from the 106 in your screenshot.' if len(seen)!=106 else 'Count matches the supplied list.'))
