"""Single-page directory reader. The five numeric alternatives share a level index."""
from io import BytesIO
import re
from urllib.parse import urlsplit,parse_qs
from PIL import Image

URL='https://www.prydwen.gg/zenless/w-engines'
HEAD=re.compile(r'Rarity\s*:\s*([SAB])\s*\|?\s*Type\s*:\s*(Anomaly|Attack|Defen[cs]e|Stun|Support|Rupture|Armorer)',re.I)
STATS=re.compile(r'(Base\s+(?:ATK|DEF|HP))\s*\(Lv\.?\s*60\)\s*:\s*([\d.]+%?)\s*(.+?)\s*\(Lv\.?\s*60\)\s*:\s*([\d.]+%?)',re.I)
SERIES=re.compile(r'(?<![\d.])(?:\d+(?:\.\d+)*|\?)%?(?:\s*/\s*(?:\d+(?:\.\d+)*|\?)%?)+')
def expand(effect):
    groups=list(SERIES.finditer(effect))
    if not groups:raise ValueError('No five-level progression supplied')
    values=[]
    for match in groups:
        parts=re.split(r'\s*/\s*',match.group())
        if len(parts)!=5 or not all(re.fullmatch(r'(?:\d+(?:\.\d+)?|\?)%?',v) for v in parts):
            raise ValueError('Check progression '+match.group())
        units=[v.endswith('%') for v in parts]
        if any(units) and units!=[False]*4+[True] and not all(units):
            raise ValueError('Inconsistent units '+match.group())
        values.append([v.rstrip('%')+('%' if units[-1] else '') for v in parts])
    levels={}
    for i in range(5):
        chosen=[group[i] for group in values]
        it=iter(chosen)
        levels[str(i+1)]={'effect':SERIES.sub(lambda _:next(it),effect),'values':chosen}
    return levels

def parse(text):
    text=' '.join(text.split())
    header=HEAD.search(text)
    if not header:raise ValueError('Missing rank or specialty')
    row=dict(rank=header[1].upper(),specialty=header[2].title().replace('Defence','Defense'))
    stats=STATS.search(text,header.end())
    issues=[]
    if stats:
        row['stats_lv60']={'Base Stat':stats[1]+' '+stats[2],'Advanced Stat':stats[3]+' '+stats[4]}
        row['effect_raw']=text[header.end():stats.start()].strip()
        try:row['overclock']=expand(row['effect_raw'])
        except ValueError as err:issues.append(str(err))
    else:issues.append('Level 60 stats or effect unavailable')
    return row,issues

READ=r"""() => {
 const list=[];
 for(const h of document.querySelectorAll('h5')){
  const name=h.innerText.trim();
  if(!name||!h.getClientRects().length)continue;
  let node=h.parentElement;
  while(node&&node.querySelectorAll('h5').length===1){
    const text=node.innerText;
    if(/Rarity\s*:/i.test(text)&&/Type\s*:/i.test(text)&&
      ((text.match(/Lv\.?\s*60/gi)||[]).length>=2||/available yet/i.test(text))){
      let owner=node;
      while(owner.parentElement&&owner.parentElement.querySelectorAll('h5').length===1&&
            ![...owner.querySelectorAll('img')].some(im=>im.alt.trim()===name))owner=owner.parentElement;
      const img=[...owner.querySelectorAll('img')].find(im=>im.alt.trim()===name)||
          [...owner.querySelectorAll('img')].find(im=>/w-engines/i.test(im.currentSrc||im.src));
      list.push({name,text,src:img?.currentSrc||img?.src||'',index:[...document.images].indexOf(img)});
      break;
    }
    node=node.parentElement;
  }
 }
 const el=document.scrollingElement;
 return {list,y:el.scrollTop,bottom:el.scrollTop+innerHeight>=el.scrollHeight-5};
}"""

def icon_name(name):
    stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip().rstrip('. ')
    if not stem or re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]',stem.split('.')[0],re.I):
        stem='_'+stem
    return stem+'.png'

def icon(c,page,card,check,send):
    filename=icon_name(card.get('lookup_name',card['name']))
    path=c.ROOT/'w_engines'/filename
    path.parent.mkdir(exist_ok=True)
    if path.exists() and c.valid(path,'icon'):return 'w_engines/'+filename
    old=path.with_name(c.digest(c.key(card['name']))[:16]+'-prydwen.png')
    if old.exists() and c.valid(old,'icon'):
        tmp=path.with_suffix('.part')
        tmp.write_bytes(old.read_bytes())
        tmp.replace(path)
        return 'w_engines/'+filename
    src=card['src']
    urls=[src]
    original=parse_qs(urlsplit(src).query).get('url',[''])[0]
    if original.startswith('https://cdn.prydwen.gg/'):urls.insert(0,original)
    errors=[]
    for url in dict.fromkeys(urls):
        p=urlsplit(url)
        if p.scheme!='https' or p.hostname not in ('cdn.prydwen.gg','www.prydwen.gg','prydwen.gg'):continue
        check()
        res=None
        try:
            res=page.request.get(url,timeout=12000)
            if res.status in (403,429):
                raise PermissionError(f'Media HTTP {res.status}. Scan stopped with progress saved.')
            if not res.ok:raise ValueError('HTTP '+str(res.status))
            buf=BytesIO(res.body())
            with Image.open(buf) as im:
                if min(im.size)<32 or im.width*im.height>16000000:raise ValueError('Unexpected dimensions')
                tmp=path.with_suffix('.part')
                im.convert('RGBA').save(tmp,format='PNG')
                tmp.replace(path)
            return 'w_engines/'+filename
        except PermissionError:raise
        except Exception as exc:errors.append(str(exc))
        finally:
            if res is not None:res.dispose()
    raise ValueError('Icon unavailable '+', '.join(errors)[:140])

def run(c,page,data,check,send):
    known={c.key(n):n for n in data}
    review=c.ROOT/'directory_review.json'
    previous=c.load(review)
    seen={}
    issues={}
    send('stage','Opening Prydwen W-Engines…')
    c.navigate(page,URL,check,send)
    last=None
    idle=0
    def persist():
        c.save(c.DB,data)
        c.save(c.ROOT/'w_engine_names.json',list(seen.values()))
        c.save(review,issues)
    for step in range(300):
        check()
        c.gate(page,check,send)
        frame=page.evaluate(READ)
        for card in frame['list']:
            k=c.key(card['name'])
            if not k or k in seen:continue
            check()
            c.gate(page,check,send)
            if card['index']>=0 and (not card['src'] or card['src'].startswith('data:')):
                img=page.locator('img').nth(card['index'])
                try:
                    if c.key(img.get_attribute('alt',timeout=1200) or '')==k:
                        img.scroll_into_view_if_needed(timeout=2500)
                        page.wait_for_timeout(400)
                        card['src']=img.evaluate('e=>e.currentSrc||e.src')
                except Exception:pass
            n=known.get(k,card['name'])
            card['lookup_name']=n
            seen[k]=n
            entry=data.setdefault(n,{'name':n})
            send('stage',f'{len(seen)} • {n}')
            if entry.get('manual_lock'):
                if n in previous:issues[n]=previous[n]
                persist()
                send('names',list(seen.values()))
                continue
            try:
                part,problems=parse(card['text'])
                if 'overclock' in part:
                    for level,info in part['overclock'].items():
                        title=entry.get('overclock',{}).get(level,{}).get('name')
                        if title:info['name']=title
                entry.update(part)
                entry['prydwen_source']=URL
                if 'stats_lv60' in part:entry.setdefault('stats',{'Level 60 '+a:b for a,b in part['stats_lv60'].items()})
            except ValueError as err:problems=[str(err)]
            if problems:issues[n]=problems
            try:entry['icon']=icon(c,page,card,check,send)
            except PermissionError as err:
                issues.setdefault(n,[]).append(str(err))
                persist()
                raise
            except ValueError as err:issues.setdefault(n,[]).append(str(err))
            persist()
            send('names',[('!  ' if x in issues else '✓  ')+x for x in seen.values()])
        state=(frame['y'],len(seen))
        idle=idle+1 if last==state else 0
        last=state
        if seen and frame['bottom'] and idle>=3:break
        if idle>30:raise ValueError('No further cards detected. Check the browser for a consent prompt.')
        page.evaluate('()=>window.scrollBy(0,Math.floor(innerHeight*.8))')
        page.wait_for_timeout(500)
    if not seen:raise ValueError('No Prydwen cards detected.')
    for k,n in known.items():
        if k not in seen:issues[n]=['Missing from Prydwen pass']
    persist()
    send('log',f'{len(seen)} engines • {len(issues)} need review in directory_review.json')
