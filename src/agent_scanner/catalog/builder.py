"""Local W-Engine catalog builder. All Playwright operations stay on one thread."""
import json, os, re, time, hashlib, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit,unquote,quote

from PIL import Image,ImageOps,ImageStat

from agent_scanner.catalog import fandom, prydwen
from agent_scanner.paths import ROOT, TESS as bundled_tess
from agent_scanner.scanning.persistent_ocr import Pool

DB=ROOT/'w_engine_lookup.json'
FLAGS=ROOT/'catalog_review.json'
LIST='https://zenless-zone-zero.fandom.com/wiki/W-Engine/List'
TESS=str(bundled_tess) if bundled_tess.is_file() else shutil.which('tesseract') or str(Path(os.getenv('ProgramFiles','C:/Program Files'))/'Tesseract-OCR/tesseract.exe')
def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    tmp.replace(path)
def key(s):return ''.join(c for c in s.casefold() if c.isalnum())
def clean(s):return ' '.join(s.split())
def digest(s):return hashlib.md5(s.encode(),usedforsecurity=False).hexdigest()
def media_url(filename):
    h=digest(filename)
    return f'https://static.wikia.nocookie.net/zenless-zone-zero/images/{h[0]}/{h[:2]}/'+quote(filename,safe="()_-'")
def ocr(raw,pool=None):
    im=Image.open(BytesIO(raw)).convert('L')
    if ImageStat.Stat(im).median[0]<128:im=ImageOps.invert(im)
    im=ImageOps.expand(ImageOps.autocontrast(im).resize((im.width*2,im.height*2),Image.Resampling.LANCZOS),18,255)
    text=pool.recognize(im,6,False) if pool else None
    if text is None:
        buf=BytesIO()
        im.save(buf,'PNG')
        text=subprocess.run([TESS,'stdin','stdout','--psm','6'],input=buf.getvalue(),capture_output=True,timeout=15,check=True).stdout.decode('utf8')
    return text.strip()

TABLE=r"""() => {
 const out = new Map(), txt=e=>e?.innerText?.trim().replace(/\s+/g,' ')||'';
 for(const table of document.querySelectorAll('table')){
  const rows=[...table.rows], header=rows.find(r=>[...r.cells].some(c=>/^Title$/i.test(txt(c))));
  if(!header)continue;
  const h=[...header.cells].map(c=>txt(c).toLowerCase());
  for(const r of rows){
   const col=n=>r.cells[h.indexOf(n)], a=col('title')?.querySelector('a[href*="/wiki/"]');
   if(!a||a.origin!==location.origin||!txt(a))continue;
   const info=n=>[txt(col(n)),...[...(col(n)?.querySelectorAll('img,a')||[])].map(x=>[x.alt,x.title,x.dataset.src,x.src].join(' '))].join(' ');
   const rank=info('rank').match(/(?:^|[^a-z])([SAB])(?=$|[^a-z])/i);
   out.set(a.href,{name:txt(a),source:a.href,rank:rank?.[1].toUpperCase()||'',specialty:txt(col('specialty'))||info('specialty').match(/Anomaly|Attack|Defense|Stun|Support|Rupture/i)?.[0]||'',
   stats:{'Base Stat':txt(col('base stat')),'Advanced Stat':txt(col('advanced stat'))}});
  }
 }
 return [...out.values()];
}"""
CARD=r"""() => {
 const visible=e=>e.getClientRects().length&&e.getBoundingClientRect().height>0;
 const txt=e=>e.innerText?.trim()||'';
 const heading=[...document.querySelectorAll('body *')].find(e=>e.children.length<4&&visible(e)&&/^W.Engine Overclock$/i.test(txt(e)));
 if(!heading)return false;
 let card=heading;
 while(card&&card!==document.body){
  const all=[...card.querySelectorAll('*')].filter(visible);
  const tabs=[1,2,3,4,5].map(i=>all.filter(e=>txt(e)===String(i)).pop());
  if(tabs.every(Boolean)&&/Advanced\s+Stat/i.test(txt(card))){
    card.setAttribute('data-catalog-card','yes');
    tabs.forEach((e,i)=>e.setAttribute('data-catalog-tab',i+1));
    return true;
  }
  card=card.parentElement;
 }
 return false;
}"""
PANEL=r"""card=>{
 const tab=card.querySelector('[data-catalog-tab="5"]'), top=tab.getBoundingClientRect().bottom;
 const items=[...card.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().height&&e.getBoundingClientRect().top>=top-1);
 const end=items.find(e=>e.innerText?.trim()==='Effects')?.getBoundingClientRect().top||card.getBoundingClientRect().bottom;
 const panel=items.filter(e=>e.getBoundingClientRect().bottom<=end+2&&e.innerText?.trim().length>15)
 .sort((a,b)=>b.innerText.length-a.innerText.length)[0];
 const rect=card.getBoundingClientRect();
 return {text:panel?.innerText?.trim()||'',top:top-rect.top,bottom:end-rect.top,height:rect.height};
}"""
def discover(page,check,send):
    navigate(page,LIST,check,send)
    deadline=time.monotonic()+45
    while not page.locator('table').count():
        if gate(page,check,send):deadline=time.monotonic()+45
        if time.monotonic()>deadline:raise ValueError('No directory table loaded')
        page.wait_for_timeout(450)
    last=-1
    for _ in range(60):
        check()
        gate(page,check,send)
        y=page.evaluate('()=>{window.scrollBy(0,900);return window.scrollY}')
        page.wait_for_timeout(160)
        if y==last:break
        last=y
    rows=page.evaluate(TABLE)
    if not rows:raise ValueError('Title column unavailable. Check the browser for a consent screen.')
    return rows

CHALLENGE=r"""() => {
 const t=(document.title+' '+(document.body?.innerText||'').slice(0,4500)).toLowerCase();
 return /verify (that )?you('re| are) (a )?human|confirm (that )?you are (a )?human|just a moment\.\.\.|checking your browser|are you a robot|please complete the security check|human verification|verify you are not a bot|security verification|performing security verification|checking if the site connection is secure|ai check/.test(t)
 || [...document.querySelectorAll('iframe[src*="challenges.cloudflare.com"],iframe[src*="captcha"],#challenge-running,#challenge-form')].some(e=>e.offsetWidth>40&&e.offsetHeight>32)
}"""

def gate(page,check,send):
    check()
    paused=False
    while page.evaluate(CHALLENGE) is True:
        paused=True
        page.bring_to_front()
        send('verify',urlsplit(page.url).hostname)
        check()
        page.wait_for_timeout(900)
    return paused

def navigate(page,url,check,send):
    check()
    response=page.goto(url,wait_until='domcontentloaded',timeout=45000)
    page.wait_for_timeout(650)
    if gate(page,check,send):return None
    if response is not None and response.ok is False:
        raise ValueError(f'HTTP {response.status} on {url}')
    return response

def logmedia(send,msg):
    send('log',msg)
    with (ROOT/'media_download.log').open('a',encoding='utf8') as log:
        log.write(time.strftime('%Y-%m-%d %H:%M:%S ')+msg+'\n')

def decode(raw,kind):
    with Image.open(BytesIO(raw)) as im:
        if min(im.size)<64 or im.width*im.height>20000000:raise ValueError(f'Unexpected dimensions {im.size}')
        if kind=='gif':
            if im.format!='GIF' or not im.is_animated:raise ValueError(f'Expected animated GIF, received {im.format}')
            im.seek(1)
            im.load()
            return raw
        im.load()
        if im.format=='PNG':return raw
        out=BytesIO()
        im.convert('RGBA').save(out,'PNG')
        return out.getvalue()

def valid(path,kind):
    if not path:return False
    try:
        p=(ROOT/path).resolve()
        if ROOT.resolve() not in p.parents or not p.is_file():return False
        decode(p.read_bytes(),kind)
        return True
    except Exception:return False

def artwork(page,row,stem,kind,check,send):
    gif=kind=='gif'
    target=ROOT/'w_engines'/(stem+('.gif' if gif else '.png'))
    target.parent.mkdir(exist_ok=True)
    path=target.relative_to(ROOT).as_posix()
    if valid(row.get(kind),kind):return row[kind]
    if valid(path,kind):return path
    slug=unquote(urlsplit(row['source']).path.split('/wiki/')[-1])
    filename=slug+'_Animation.gif' if gif else 'W-Engine_'+slug+'.png'
    gate(page,check,send)
    urls=page.evaluate("""()=>[...document.querySelectorAll('img,a,source')].flatMap(e=>[e.dataset.src,e.src,e.href,e.currentSrc]).filter(Boolean)""")
    candidates=[]
    for u in urls:
        p=urlsplit(u)
        if p.scheme!='https' or p.hostname!='static.wikia.nocookie.net':continue
        base=u.split('/revision/')[0].split('?')[0]
        name=unquote(base.split('/')[-1])
        if key(name)==key(filename) and '/images/' in base:
            candidates.extend([base,base+'/revision/latest'])
            if not gif or '/scale-' not in u:candidates.append(u)
    direct=media_url(filename)
    candidates.extend([direct,direct+'/revision/latest'])
    tab=page.context.new_page()
    try:
        for u in dict.fromkeys(candidates):
            check()
            try:
                response=navigate(tab,u,check,send)
                if response is None:response=navigate(tab,u,check,send)
                if response is None:raise ValueError('No image response')
                raw=decode(response.body(),kind)
                tmp=target.with_suffix('.part')
                tmp.write_bytes(raw)
                tmp.replace(target)
                logmedia(send,f'{filename} saved {len(raw)} bytes • {path}')
                return path
            except Stop:raise
            except Exception as exc:
                logmedia(send,f'{kind} • {u.split("?")[0]} • {str(exc)[:280]}')
                if tab.is_closed():break
    finally:
        if not tab.is_closed():tab.close()
    return ''

def clean_max(item):
    level=item.get('overclock',{}).get('5',{})
    if level.get('effect'):level['effect']=re.sub(r'\s+MAX\s*$','',level['effect'])

def repair(page,data,flags,check,send):
    tasks={}
    for name in sorted(data.keys()|flags.keys()):
        candidate=flags.get(name,{}).get('candidate',{})
        row=candidate if candidate.get('source') else data.get(name,{})
        if not row.get('source','').startswith('https://zenless-zone-zero.fandom.com/wiki/'):continue
        clean_max(row)
        if name in data:clean_max(data[name])
        if any(not valid(row.get(k),k) for k in ('icon','gif')) or name in flags:
            tasks[name]=row
    save(DB,data)
    if not tasks:raise ValueError("No missing artwork with a saved URL. Run Alpha test to scan Alpha again.")
    for i,(name,row) in enumerate(tasks.items()):
        check()
        send('progress',(i,len(tasks),name))
        send('stage','Opening '+name+' for artwork…')
        other=[v for v in flags.get(name,{}).get('issues',[]) if v not in ('icon','gif')]
        try:
            navigate(page,row['source'],check,send)
            for kind in ('icon','gif'):
                send('stage','Downloading '+kind+' for '+name+'…')
                row[kind]=artwork(page,row,digest(key(name))[:16],kind,check,send)
                if name in data and row[kind]:
                    data[name][kind]=row[kind]
                    save(DB,data)
        except Stop:raise
        except Exception as exc:logmedia(send,name+' • '+str(exc)[:240])
        issues=list(dict.fromkeys(other+missing(row)))
        if issues:flags[name]=dict(candidate=row,issues=issues)
        else:
            if name not in data:commit(data,name,row)
            flags.pop(name,None)
        save(FLAGS,flags)
        send('progress',(i+1,len(tasks),name))
    send('log',f'Artwork pass complete. {len(flags)} entries need review.')

def capture(page,row,check,send,pool,jobs):
    navigate(page,row['source'],check,send)
    page.wait_for_function(CARD,timeout=12000)
    heading=page.locator('h1').first.inner_text()
    if key(heading)!=key(row['name']):raise ValueError('Unexpected page title '+heading)
    card=page.locator('[data-catalog-card=yes]').first
    stem=digest(key(row['name']))[:16]
    folder=ROOT/'captures'/stem
    folder.mkdir(parents=True,exist_ok=True)
    result=dict(row,overclock={})
    pending=[]
    for i in range(1,6):
        check()
        if gate(page,check,send):page.wait_for_function(CARD,timeout=12000)
        tab=card.locator(f'[data-catalog-tab="{i}"]')
        tab.click(timeout=5000)
        page.wait_for_timeout(400)
        pos=card.evaluate(PANEL)
        raw=card.screenshot(timeout=6500,animations='disabled')
        path=folder/f'{i}.png'
        path.write_bytes(raw)
        send('image',str(path))
        im=Image.open(BytesIO(raw))
        scale=im.height/pos['height']
        crop=im.crop((0,int(pos['top']*scale),im.width,int(pos['bottom']*scale)))
        buf=BytesIO()
        crop.save(buf,'PNG')
        pending.append((str(i),pos['text'],jobs.submit(ocr,buf.getvalue(),pool)))
    issues=[]
    for i,text,f in pending:
        try:read=f.result()
        except Exception as e:read='';issues.append(f'OCR {i} failed: {e}')
        (folder/f'{i}.txt').write_text(read,encoding='utf8')
        if not text or len(text.splitlines())<2:
            text=read
            issues.append('Check OCR level '+i)
        elif re.findall(r'\d+(?:\.\d+)?',text)!=re.findall(r'\d+(?:\.\d+)?',read):
            issues.append('Check numbers at level '+i)
        title,_,effect=text.partition('\n')
        result['overclock'][i]={'name':clean(title),'effect':clean(effect)}
    clean_max(result)
    for kind in ("icon","gif"):
        check()
        result[kind]=artwork(page,row,stem,kind,check,send)
    return result,issues

def missing(item):
    errors=[]
    if item.get('rank') not in ('A','B','S'):errors.append('rank')
    if not item.get('specialty'):errors.append('specialty')
    for k in ('Base Stat','Advanced Stat'):
        if not (item.get('stats') or {}).get(k):errors.append(k)
    effects=set()
    for i in '12345':
        level=(item.get('overclock') or {}).get(i,{})
        if not level.get('name') or not level.get('effect'):errors.append('level '+i)
        effects.add(clean(level.get('effect','')))
    if len(effects)<5:errors.append('Repeated or unchanged levels')
    for kind in ('icon','gif'):
        if not valid(item.get(kind),kind):errors.append(kind)
    return errors

class Stop(Exception):pass

def commit(data,name,result):
    alias=next((n for n in data if key(n)==key(name)),name)
    old=data.pop(alias,{})
    # Never substitute an arbitrary star level for the account's equipped effect.
    old.pop('effect',None)
    data[name]={**old,**result}
    save(DB,data)

def run(mode,check,send):
    send('stage','Checking saved records…')
    data=load(DB)
    flags={} if mode in ("Directory","File Search","Prydwen") else load(FLAGS)
    if mode=='Artwork Only':
        # Recover downloaded copies without replacing any pre-existing entries.
        if not any(x.get('source') for x in data.values()) and not flags:
            copies=sorted(ROOT.glob('w_engine_lookup*.json'),key=lambda x:x.stat().st_mtime,reverse=True)
            for path in copies+[ROOT/'alpha_recovery.json']:
                if not path.exists() or path==DB:continue
                if path.name!='alpha_recovery.json' and not re.fullmatch(r'w_engine_lookup ?\(\d+\)\.json',path.name):continue
                for n,v in load(path).items():
                    if isinstance(v,dict) and v.get('source','').startswith('https://zenless-zone-zero.fandom.com/wiki/'):
                        data.setdefault(n,v)
                if any(x.get('source') for x in data.values()):
                    send('log','Recovered saved URLs from '+path.name)
                    break
        if not flags and not any(x.get('source') and any(not valid(x.get(k),k) for k in ('icon','gif')) for x in data.values()):
            raise ValueError('No missing artwork with a saved URL. Select Alpha test to rescan Alpha.')
    send('stage','Starting Playwright…')
    from playwright.sync_api import sync_playwright
    if DB.exists():shutil.copyfile(DB,ROOT/'w_engine_lookup.backup.json')
    with sync_playwright() as pw:
        check()
        send('stage','Launching Chromium…')
        try:browser=pw.chromium.launch(headless=False,timeout=18000)
        except Exception as exc:
            if os.name!='nt':raise
            send('log','Chromium launch failed. Trying installed Microsoft Edge. '+str(exc))
            check()
            browser=pw.chromium.launch(channel='msedge',headless=False,timeout=18000)
        try:
            context=browser.new_context(viewport={'width':1550,'height':1040},device_scale_factor=1.5)
            page=context.new_page()
            page.set_default_timeout(8000)
            if mode=='Prydwen':
                return prydwen.run(sys.modules[__name__],page,data,check,send)
            if mode in ('Directory','File Search'):
                return fandom.run(sys.modules[__name__],page,data,mode=='File Search',check,send)
            if mode=='Artwork Only':return repair(page,data,flags,check,send)
            send('stage','Loading the W-Engine directory…')
            rows=discover(page,check,send)
            send('log',f'Found {len(rows)} titles. Expected 106 in the supplied list.')
            if mode=='Alpha test':rows=[r for r in rows if key(r['name'])=='magneticstormalpha']
            if mode=='Alpha test' and not rows:raise ValueError('Alpha missing from Title column')
            if mode=='Resume':rows=[r for r in rows if r['name'] in flags or any(x not in ('icon','gif') for x in missing(data.get(r['name'],{})))]
            if mode=='Retry flags':rows=[r for r in rows if r['name'] in flags]
            if not rows:
                send('log','No entries to process for '+mode+'.')
                return
            send('stage',f'Preparing OCR for {len(rows)} entries…')
            with Pool(TESS,2,check,lambda *args:send('log',' '.join(map(str,args)))) as pool,ThreadPoolExecutor(2) as jobs:
                for index,row in enumerate(rows):
                    check()
                    name=row['name']
                    send('progress',(index,len(rows),name))
                    result={}
                    for attempt in range(2):
                        try:
                            result,issues=capture(page,row,check,send,pool,jobs)
                            issues+=missing(result)
                            break
                        except Stop:raise
                        except Exception as exc:
                            issues=[str(exc)[:300]]
                            if page.is_closed():raise
                            gate(page,check,send)
                            check()
                    if issues and result and set(issues)<={'gif','icon'}:
                        commit(data,name,result)
                    if issues:
                        flags[name]=dict(issues=issues,candidate=result or row)
                        send('log',name+' • '+', '.join(issues))
                    else:
                        commit(data,name,result)
                        flags.pop(name,None)
                    save(FLAGS,flags)
                    send('progress',(index+1,len(rows),name))
                    page.wait_for_timeout(850)
            send('log',f'Finished. {len(flags)} entries need review.')
        finally:browser.close()
