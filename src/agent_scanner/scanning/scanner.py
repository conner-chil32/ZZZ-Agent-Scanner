"""Read HoYoLAB pages: navigation, screenshots, OCR and per-agent parsing.

agent_workflow and desktop replace `shot`, `ocr`, `run_tesseract`, `print` and
`input` on this module for the length of a scan. Keep code that calls them in
this file and refer to them as module globals, or those hooks stop applying.
"""
import io, os, re, json, time, subprocess, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, ImageChops, ImageStat
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout, Error as BrowserError

from agent_scanner.gamedata import character_keys as ck, disc_catalog, engine_catalog
from agent_scanner.paths import BROWSER_PROFILE, ROOT, TESS as bundled_tess
from agent_scanner.scanning import performance as perf, statpanel
from agent_scanner.scanning.cleanup import Captures
from agent_scanner.scanning.export_json import compact
from agent_scanner.scanning.fields import issues, sections, relabel
from agent_scanner.scanning.vision import cards, layout, popup, vacant_slots

WORKERS=max(1,min(4,(os.cpu_count() or 2)-1))
CONFIG = ROOT/'tesseract-path.txt'

def find_tess():
    candidates = [bundled_tess, os.getenv('TESSERACT_CMD'), shutil.which('tesseract')]
    if CONFIG.is_file():
        candidates.append(CONFIG.read_text(encoding='utf8').strip())
    for key in ('ProgramFiles','ProgramW6432','ProgramFiles(x86)','LOCALAPPDATA'):
        root = os.getenv(key)
        if root:
            for sub in ('', 'Programs'):
                candidates.append(Path(root)/sub/'Tesseract-OCR'/'tesseract.exe')
    return next((str(p) for p in candidates if p and Path(p).is_file()), None)

run_tesseract = subprocess.run

def setup_tess():
    exe = find_tess()
    if not exe and os.name=='nt' and shutil.which('winget'):
        if input('Tesseract OCR was not found. Install UB Mannheim Tesseract via Windows Package Manager? [y/N] ').lower().strip()=='y':
            try:
                subprocess.run(['winget','install','--exact','--id','UB-Mannheim.TesseractOCR','--source','winget'])
            except OSError as err:
                print(err)
            exe = find_tess()
    while True:
        if exe:
            try:
                result=run_tesseract([exe,'--list-langs'],capture_output=True,timeout=15,check=True)
                if b'eng' in result.stdout.split():
                    print('English OCR ready:',exe)
                    return exe
                print('English data missing. Install eng.traineddata with Tesseract.')
            except (OSError,subprocess.SubprocessError) as err:
                print('Unable to run Tesseract:',err)
        print('Install Tesseract OCR with English, or locate your existing tesseract.exe.')
        value=input('Paste the full executable path, or press Enter to exit: ').strip().strip('"')
        if not value:
            raise SystemExit('Run Start.bat again after installing Tesseract.')
        path=Path(value)
        if path.is_dir():
            path=path/'tesseract.exe'
        if path.is_file() and (os.name!='nt' or path.name.lower()=='tesseract.exe'):
            exe=str(path.resolve())
            CONFIG.write_text(exe,encoding='utf8')
        else:
            print('File not found. Select tesseract.exe.')

TESS = find_tess()
OCR_POOL = None
slots = dict(engine=(1226,1147), upper_left=(1104,968), left=(1020,1147),
             lower_left=(1104,1326), lower_right=(1346,1326), right=(1430,1147), upper_right=(1346,968))
stats = ['hp','atk','def','impact','crit_rate','crit_dmg','anomaly_mastery',
         'anomaly_proficiency','pen_ratio','energy_regen']
skills = ['basic_attack','dodge','assist','special_attack','chain_attack','core_skill']

@perf.timed(perf.OCR)
def ocr(im, mode=6, digits=False):
    if OCR_POOL is not None:
        value=OCR_POOL.recognize(im,mode,digits)
        if value is not None:return value
    buf=io.BytesIO()
    im.save(buf,'PNG',compress_level=1)
    args=[TESS,'stdin','stdout','-l','eng','--psm',str(mode)]
    if digits:
        args+=['-c','tessedit_char_whitelist=0123456789.%']
    return run_tesseract(args,env=dict(os.environ,OMP_THREAD_LIMIT='1'),input=buf.getvalue(),capture_output=True,check=True,timeout=12).stdout.decode().strip()

@perf.timed('Image analysis')
def clean(im):
    g=im.convert('L')
    if ImageStat.Stat(g).median[0]<128:
        g=ImageOps.invert(g)
    return ImageOps.expand(ImageOps.autocontrast(g.resize((g.width*2,g.height*2))),16,255)

def number(im):
    s=ocr(clean(im),7,True).strip('%') or ocr(clean(im),8,True).strip('%')
    if not s: s=ocr(clean(im),7).strip('%')
    if re.fullmatch(r'\d+(?:\.\d+)?',s):
        return float(s) if '.' in s else int(s)

@perf.timed(perf.OCR,False)
def details(im):
    im=im.resize((1576,1846))
    boxes=[]
    for i,key in enumerate(stats):
        y=277+i*63
        box=im.crop((1424 if i<2 else 1438 if i<4 else 1340,y-19,1498,y+19))
        if i==0:
            # Scrollbar shifts the right-aligned total left.
            line=im.crop((1390,259,1500,295))
            cols=np.where((np.asarray(line.convert('L'))>175).sum(0)>1)[0]
            if len(cols):
                gaps=np.where(np.diff(cols)>7)[0]
                start=cols[gaps[-1]+1] if len(gaps) else cols[0]
                box=line.crop((max(0,int(start)-3),0,int(cols[-1])+4,line.height))
        boxes.append(box)
    boxes.extend(im.crop((x-19,1702,x+19,1727)) for x in [140,381,623,865,1107,1348])
    boxes.append(im.crop((126,851,164,885)))
    with ThreadPoolExecutor(max_workers=WORKERS,thread_name_prefix='stats') as pool:
        text_job=pool.submit(ocr,clean(im.crop((1025,246,1499,866))))
        nums=list(pool.map(number,boxes))
        stats_text=text_job.result()
    values=dict(zip(stats,nums))
    levels=dict(zip(skills,nums[len(stats):]))
    for k,x in zip(skills,[140,381,623,865,1107,1348]):
        if levels[k] is None or levels[k]>20:
            levels[k]=number(im.crop((x-19,1702,x+19,1727)).convert('L').point(lambda v:255 if v>190 else 0))
    return dict(level=nums[-1],stats=values,skills=levels,stats_text=stats_text)

def shot(page,box=None):
    # Viewport CSS pixels and image pixels match at the scanner's scale of 1.
    options={}
    if box is not None:
        l,t,r,b=map(int,box)
        size=page.viewport_size
        if size and 0<=l<r<=size['width'] and 0<=t<b<=size['height']:
            options['clip']=dict(x=l,y=t,width=r-l,height=b-t)
    try:
        with perf.span('Screenshot capture'):
            raw=page.screenshot(animations='disabled',**options)
    except BrowserError:
        if not options or page.is_closed():raise
        return shot(page).crop(box)
    with perf.span('Image decoding'):
        with Image.open(io.BytesIO(raw)) as src:
            im=src.convert('RGB')
    if box is None:return im
    if not options:return im.crop(box)
    if im.size!=(r-l,b-t):return shot(page).crop(box)
    return im

def popup_frame(page,reference=None):
    # Only coordinates survive across clicks. Each check uses fresh pixels.
    hint=getattr(page,'_scanner_popup_region',None)
    if isinstance(hint,tuple):
        l,t,r,b=hint
        region=shot(page,hint)
        if reference is not None and diff(region,reference.crop(hint))<4:
            return None,None
        local=popup(region)
        if local:
            x,y,u,v=local
            if 0<x<u<region.width and 0<y<v<region.height:
                return region,(x+l,y+t,u+l,v+t)
    frame=shot(page)
    panel=popup(frame)
    if panel:
        l,t,r,b=panel
        page._scanner_popup_region=(max(0,l-32),max(0,t-32),
                                    min(frame.width,r+32),min(frame.height,b+32))
    return frame,panel

@perf.timed('Image analysis')
def diff(a,b):
    return ImageStat.Stat(ImageChops.difference(a,b).convert('L')) .mean[0]

def wait(page,box,reference,closing=False):
    start=time.monotonic()
    prev=None
    stable=0
    while time.monotonic()-start<45:
        perf.pause(page,500,'Page and layout pauses')
        im=shot(page)
        part=im.crop(box)
        delta=diff(part,reference.crop(box))
        if (delta<4 if closing else delta>5) and prev is not None and diff(part,prev)<1.5:
            stable+=1
            if stable>=3: return im
        else: stable=0
        prev=part
    raise RuntimeError('Timed out waiting for screen change. Check the selected areas and page position.')

# Region names shown to the user, and HoYoLAB's server codes.
REGIONS={'America':'prod_gf_us','Europe':'prod_gf_eu','Asia':'prod_gf_jp','TW / HK / MO':'prod_gf_sg'}
# Roster address for this scan. Set from the user's saved account before login().
URL=None

def roster_url(uid,region):
    uid=str(uid or '').strip()
    if not (uid.isascii() and uid.isdecimal() and 8<=len(uid)<=12):
        raise ValueError('Enter your UID using numbers only. It is shown in the game and on your HoYoLAB profile.')
    if region not in REGIONS:raise ValueError('Choose your region.')
    return ('https://act.hoyolab.com/app/zzz-game-record/index.html?hyl_presentation_style=fullscreen'
            f'#/zzz/roles/all?role_id={uid}&server={REGIONS[region]}')

def login(page, check=lambda: None, background=False):
    check()
    page.goto(URL,wait_until='commit',timeout=20000)
    while True:
        try:
            deadline=time.monotonic()+45
            while True:
                check()
                try:
                    state=page.wait_for_function(r"""() => {
                const t=document.body?.innerText || '';
                if (/Specialty/i.test(t) && /Lv\.?\s*\d+/i.test(t)) return 'roster';
                if (/^\s*(log\s*in|sign\s*in)\s*$/im.test(t)) return 'login';
                return false;
            }""",timeout=750).json_value()
                    break
                except PlaywrightTimeout:
                    if time.monotonic()>=deadline:raise
            check()
            if state=='roster':
                print('Roster detected. Continuing automatically.')
                perf.pause(page,1500,'Page and layout pauses')
                return True
            perf.pause(page,2000,'Page and layout pauses')
            if not page.get_by_text(re.compile(r'^\s*(log\s*in|sign\s*in)\s*$',re.I)).first.is_visible():
                continue
            if background:return False
            print('Log in directly on HoYoLAB using the yellow Log In button.')
            input('Once logged in, press Enter here to proceed. ')
            perf.pause(page,2000,'Page and layout pauses')
        except PlaywrightTimeout:
            if background:return False
            answer=input('Page still loading or unrecognized. If it stays empty, check that your UID and region are correct. Enter to wait, R to reopen, or V if the roster is visible: ').lower()
            if answer=='v':return True
            if answer=='r': page.goto(URL,wait_until='commit',timeout=20000)

@perf.timed(perf.OCR,False)
def read_panel(im,engine):
    im=im.resize((720,786))
    x,y=(167,163) if engine else (107,143)
    title=ocr(clean(im.crop((x-3,y-47,680,y-10))),7)
    lv=ocr(clean(im.crop((x-3,y-12,x+65,y+12))),7)
    level=re.search(r'\d{1,2}',lv)
    match=None if engine else re.search(r'(.+?)\s*\[\s*([1-6])\s*\]',title)
    known=match and disc_catalog.find(match[1])[1]
    parsed={}
    if known:
        # Stop above the long description. Retry the original panel if stats are incomplete.
        raw=ocr(clean(im.crop((0,0,720,398))))
        parsed=sections(raw+' Set Effect ',False)
        if (len(parsed.get('base_stats',[]))!=1 or not parsed.get('random_stats')
                or level and int(level[0])==15 and len(parsed['random_stats'])!=4):
            parsed={}
    if not parsed:
        raw=ocr(clean(im))
        parsed=sections(raw,engine)
    result=dict(text=raw,level=int(level[0]) if level else None)
    result.update(base_stats=[],effect='')
    result['advanced_stats' if engine else 'random_stats']=[]
    result.update(parsed)
    if engine:
        result['name']=re.sub(r'\s+[©®@$€§S]$','',title).strip()
    else:
        result.update(name=match[1].strip() if match else title,slot=int(match[2]) if match else None)
        disc_catalog.apply(result)
    result['status']='read' if all(v is not None and v!='' and v!=[] for v in result.values()) else 'review'
    return result

def locate_popup(page,engine):
    label='W-Engine Details' if engine else 'Drive Disc Details'
    try:
        heading=page.get_by_text(label,exact=True).first
        with perf.span('Popup locator waits'):heading.wait_for(state='visible',timeout=6000)
        return heading.evaluate("""el=>{
          for(let n=el;n;n=n.parentElement){
            const {x,y,width:w,height:h}=n.getBoundingClientRect();
            if(w>240 && w<innerWidth*.85 && Math.abs(w/h-.916)<.035 &&
               x>=0 && y>=0 && y+h<=innerHeight)
              return [x,y,x+w,y+h].map(Math.round)
          }
        }""")
    except PlaywrightTimeout:
        return None

def detect(page,find,seconds=45):
    deadline=time.monotonic()+seconds
    previous=None
    while time.monotonic()<deadline:
        if find is popup:
            im,result=popup_frame(page)
        else:
            im=shot(page)
            result=find(im)
        if result and result==previous:
            return im,result
        previous=result
        perf.pause(page,550,('Popup open pauses' if find is popup else 'Page and layout pauses'))
    return im,None

@perf.timed('Read page text')
def visible(page,area):
    # Text runs in the rendered page, mapped to the reference screenshot.
    try:
        return page.evaluate("""([l,t,r,b])=>{
          let walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),n,out=[];
          while(n=walker.nextNode()){
            if(!n.textContent.trim() || !n.parentElement.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;
            let range=document.createRange();range.selectNodeContents(n);
            let q=range.getBoundingClientRect();
            if(q.width&&q.height)out.push([(q.x+q.width/2-l)*1576/(r-l),(q.y+q.height/2-t)*1846/(b-t),n.textContent.trim()]);
          }return out
        }""",list(area))
    except Exception:
        return []

@perf.timed(perf.OCR,False)
def read_name(im,runs):
    labels=[(x,s) for x,y,s in runs if 125<x<750 and 774<y<833 and any(c.isalpha() for c in s)]
    if labels: return min(labels)[1]
    p=im.resize((1576,1846)).crop((122,772,780,835))
    a=np.asarray(p).astype(int)
    color=np.where(((a.max(2)-a.min(2)>65).sum(0)>5))[0]
    color=color[:-2][color[2:]-color[:-2]==2] if len(color)>2 else []
    if len(color): p=p.crop((0,0,max(1,int(color[0])-16),63))
    return (ocr(clean(p),8) or ocr(clean(p),7)).strip(' .-:|©')

def read_details(im,runs):
    result=details(im)
    for x,y,s in runs:
        m=re.fullmatch(r'(?:Lv\.?\s*)?([0-9,]+(?:\.\d+)?)%?',s,re.I)
        if not m: continue
        raw=m[1].replace(',','')
        if not raw: continue
        val=float(raw) if '.' in raw else int(raw)
        if 80<x<170 and 849<y<889: result['level']=val
        for i,key in enumerate(stats):
            if x>1410 and x<1504 and abs(y-277-i*63)<13:
                result['stats'][key]=val
        for i,key in enumerate(skills):
            if abs(x-140-i*241.6)<28 and abs(y-1714)<17:
                result['skills'][key]=val
    return result

def thumb(im,i):
    x=round(178+i*172.3)
    return im.crop((x-54,152,x+54,192))

def selected(im):
    scores=[]
    for i in range(8):
        x=round(178+i*172.3)
        p=np.asarray(im.crop((x-63,139,x+63,205)))
        scores.append(((p[:,:,0]>175)&(p[:,:,1]>155)&(p[:,:,2]<115))[[*range(10),*range(56,66)]].sum())
    return int(np.argmax(scores)) if max(scores)>110 else None

def advance(page,area,old,position):
    a,d,u,v=area
    before=old.resize((1576,1846))
    def click(x):
        with perf.span('Browser interaction'):page.mouse.click(round(a+x*(u-a)/1576),round(d+172*(v-d)/1846))
        with perf.span('Browser interaction'):page.mouse.move(1,1)
        perf.pause(page,750,'Page and layout pauses')
    def changed(now):
        return diff(now.crop((125,775,550,830)),before.crop((125,775,550,830)))>6
    active=selected(before)
    pos=position if active is None else active
    if pos==7:
        click(1503)
        for step in range(30):
            if step in (10,20):click(1503)
            now=shot(page,area).resize(before.size)
            if diff(now.crop((100,148,1460,197)),before.crop((100,148,1460,197)))>8: break
            perf.pause(page,400,'Page and layout pauses')
        else: raise RuntimeError('Portrait strip did not move. Progress saved.')
        perf.pause(page,700,'Page and layout pauses')
        now=shot(page,area).resize(before.size)
        distances=[diff(thumb(before,7),thumb(now,k)) for k in range(8)]
        target=int(np.argmin(distances))+1 if min(distances)<15 else 0
        if target>=8: raise RuntimeError('No next portrait visible. Progress saved.')
        if not changed(now) or selected(now)!=target: click(178+172.3*target)
    else:
        target=pos+1
        click(178+172.3*target)
    for step in range(60):
        if step in (20,40) and not changed(shot(page,area).resize(before.size)):
            print("Retrying portrait selection")
            click(178+172.3*target)
        frame=shot(page)
        now=frame.crop(area).resize(before.size)
        if changed(now) and layout(frame): return target
        perf.pause(page,500,'Page and layout pauses')
    raise RuntimeError('Character did not change. Progress saved.')


ATTEMPTS=3

@perf.timed('Read page text')
def popup_text(page,panel,engine):
    # Restrict text to the ancestor that fits the visible modal, excluding the page below.
    title='W-Engine Details' if engine else 'Drive Disc Details'
    try:
        return page.get_by_text(title,exact=True).first.evaluate("""(el,[l,t,r,b])=>{
          for(let n=el;n;n=n.parentElement){
            const q=n.getBoundingClientRect();
            if(Math.abs(q.left-l)<12 && Math.abs(q.right-r)<12 &&
               Math.abs(q.top-t)<12 && Math.abs(q.bottom-b)<12) return n.innerText;
          } return '';
        }""",list(panel),timeout=1000)
    except PlaywrightTimeout:return ''

def detail_errors(record):
    missing=[k for k,v in dict(level=record['level'],**record['skills'],**record['stats']).items() if v is None]
    if not 0<=(record['stats'].get('pen_ratio') or 0)<=100:missing.append('pen_ratio')
    return missing

def read_agent(page,area,folder,seen,captures,initial=None):
    record=None
    name=''
    for attempt in range(ATTEMPTS):
        if attempt:
            print('Retrying character details',attempt+1)
            perf.pause(page,1000*attempt,'Retry pauses')
        full=initial if not attempt and initial is not None else shot(page)
        if layout(full)!=area:continue
        agent=full.crop(area)
        captures.save(agent,folder/'details.png')
        runs=visible(page,area)
        try: candidate=read_name(agent,runs)
        except (subprocess.TimeoutExpired,subprocess.CalledProcessError):continue
        if not candidate or not any(c.isalpha() for c in candidate) or candidate.casefold() in seen:continue
        if name and name!=candidate:continue
        name=candidate
        sample=agent if not attempt else ImageOps.autocontrast(agent,cutoff=attempt)
        try:
            new=read_details(sample,runs)
        except (subprocess.TimeoutExpired,subprocess.CalledProcessError):continue
        if record is None:record=new
        else:
            for group in ['stats','skills']:
                for k,v in new[group].items():
                    if record[group].get(k) is None:record[group][k]=v
            if record['level'] is None:record['level']=new['level']
        if not detail_errors(record):break
    if not record:raise RuntimeError('Could not confirm agent after three attempts. Previous records saved.')
    labels=' '.join(s for x,y,s in runs if 980<x<1390 and 240<y<870)
    record=relabel(record,labels)
    # A visible ninth-row label also works when the scroll container cannot be found.
    ninth=' '.join(t for x,y,t in runs if 970<x<1390 and abs(y-781)<18)
    if re.search(r'\bsheer\s+force\b',ninth,re.I):
        record['stats']['sheer_force']=record['stats'].pop('pen_ratio',None)
    elif (record['stats'].get('pen_ratio') or 0)>100:
        # Require label evidence before moving the value to another attribute.
        if re.search(r'\bsheer\s+force\b',record.get('stats_text',''),re.I):
            record['stats']['sheer_force']=record['stats'].pop('pen_ratio')
    return full,agent,name,record

def ready_panel(page,full,engine):
    """Require matching geometry and settled pixels. Never reuse an earlier item's image."""
    deadline=time.monotonic()+5
    previous=None
    while time.monotonic()<deadline:
        frame,panel=popup_frame(page)
        if panel:
            if frame.size==full.size:
                crop=frame.crop(panel)
            else:
                x,y,_,_=page._scanner_popup_region
                l,t,r,b=panel
                crop=frame.crop((l-x,t-y,r-x,b-y))
            if previous and previous[0]==panel and diff(previous[1],crop)<1.4:
                # Ignore settled shells while the body is still blank.
                w,h=crop.size
                body=crop.crop((w//10,h//6,9*w//10,3*h//4))
                if ImageStat.Stat(body.convert('L')).stddev[0]>12:
                    return panel,crop
            previous=(panel,crop)
        else:previous=None
        perf.pause(page,115 if panel else 155,'Popup open pauses')
    # Text-accessible popups can use a different frame skin.
    panel=locate_popup(page,engine)
    if panel:
        panel=tuple(panel)
        before=shot(page,panel)
        for _ in range(4):
            perf.pause(page,180,'Popup open pauses')
            after=shot(page,panel)
            if diff(before,after)<1.4:return panel,after
            before=after
    return None,None

def capture_slot(page,full,point,j,path,captures,on_image=None):
    # A verified dismissal is valid for exactly one click on this same agent.
    cleared=getattr(page,'_scanner_clear',None) is full
    page._scanner_clear=None
    panel=None if cleared else popup_frame(page,full)[1]
    if not panel:
        with perf.span('Browser interaction'):page.mouse.click(*point)
        with perf.span('Browser interaction'):page.mouse.move(1,1)
        perf.pause(page,140,'Popup open pauses')
    panel,crop=ready_panel(page,full,j==0)
    if not panel or diff(crop,full.crop(panel))<4:return None,None
    if on_image is not None:on_image(crop.copy())
    captures.save(crop,path)
    return (crop,popup_text(page,panel,j==0)),panel

def parse_capture(sample,j,attempt=0):
    crop,text=sample
    image=ImageOps.autocontrast(crop,cutoff=attempt) if attempt else crop
    return combine_panel(read_panel(image,j==0),text,j)

def combine_panel(r,text,j):
    scoped=sections(text,j==0)
    if scoped:
        match=re.search(r'Lv\.?\s*(\d+)',text.partition('Base Stats')[0],re.I)
        if match:r['level']=int(match[1])
        for k,v in scoped.items():
            if v and k not in issues(dict(r,**{k:v}),j):r[k]=v
    if j:disc_catalog.apply(r)
    else:engine_catalog.apply(r)
    return r

def read_slot(page,area,full,point,j,path,captures,initial=None):
    best={'status':'unconfirmed'}
    panel=None
    for attempt in range(ATTEMPTS):
        if attempt:
            print('  Retrying',path.stem,attempt+1)
            perf.pause(page,800*attempt,'Retry pauses')
        if attempt==0 and initial is not None:
            r=initial
            if not r:continue
        else:
            sample,panel=capture_slot(page,full,point,j,path,captures)
            if not sample:continue
            try:r=parse_capture(sample,j,attempt)
            except (subprocess.TimeoutExpired,subprocess.CalledProcessError):continue
        if 'name' not in best:best=r
        else:
            for k in issues(best,j):
                if k not in issues(r,j):best[k]=r[k]
        if not issues(best,j):break
    bad=issues(best,j)
    best['status']='review' if bad else 'read'
    if bad:
        best['unread_fields']=bad
        print('  Check',path.stem,bad)
    return best,panel

def dismiss(page,panel,area,full):
    for attempt in range(ATTEMPTS):
        if panel is None or attempt:
            now,panel=popup_frame(page,full)
            if not panel and (now is None or diff(now.crop(area),full.crop(area))<5):
                page._scanner_clear=full
                return
        if panel:
            l,t,r,b=panel
            with perf.span('Browser interaction'):
                page.mouse.click(round(r-.062*(r-l)),round(t+.048*(b-t)))
                page.mouse.move(1,1)
            reference=full.crop(panel)
            for delay in (115,145,240,400):
                perf.pause(page,delay,'Popup close pauses')
                if diff(shot(page,panel),reference)<4:
                    page._scanner_clear=full
                    return
        else:perf.pause(page,350,'Popup close pauses')
    if diff(shot(page,area),full.crop(area))>=5:
        raise RuntimeError('Overlay still visible after retries. Saved progress.')

def scan(page,out):
    captures=Captures()
    print('Finding character cards...')
    roster,points=detect(page,cards)
    if not points:
        raise RuntimeError('No cards found. Check that the English roster is visible and unobstructed.')
    count=len(points)
    print('Detected',count,'visible characters.')
    limit=int(input('How many to scan? [Enter for all] ') or count)
    if not 1<=limit<=count: raise ValueError('Choose a number between 1 and '+str(count))
    data={'characters':{}}
    def save():
        tmp=out/'temp.json'
        tmp.write_text(json.dumps(compact(data),indent=2,ensure_ascii=False),encoding='utf8')
        tmp.replace(out/'characters.json')
    position=0
    with perf.span('Browser interaction'):page.mouse.click(*points[0])
    for i in range(limit):
        print('Opening card',i+1)

        with perf.span('Browser interaction'):page.mouse.move(1,1)
        for attempt in range(ATTEMPTS):
            full,area=detect(page,layout,15)
            if area:break
            print('Retrying layout detection')
        if not area:
            raise RuntimeError('Could not locate the six skill tiles. Check that the full details page is visible.')
        a,d,u,v=area
        def xy(x,y): return round(a+x*(u-a)/1576),round(d+y*(v-d)/1846)

        perf.pause(page,900,'Page and layout pauses')
        folder=out/str(i+1)
        folder.mkdir()
        pane=statpanel.locate(page,area)
        full,agent,name,record=read_agent(page,area,folder,{k.casefold() for k in data['characters']},captures)
        name=ck.key(name)
        if not name or name in data['characters']:raise RuntimeError('Duplicate character key. Previous results saved.')
        if name not in ck.KNOWN:print('Unrecognized reference key:',name)
        print('Reading',name)
        print('Reading scrollable stats...')
        try:
            warnings=statpanel.collect(page,pane,area,record,folder,shot,clean,ocr,captures,agent=name)
        except (statpanel.Error,subprocess.TimeoutExpired,subprocess.CalledProcessError) as err:
            print('Stats panel interrupted:',err)
            warnings=['stats_panel_incomplete']
        missing=detail_errors(record)+warnings
        if missing:
            print('Check details.png for unread fields:',missing)
            record['unread_fields']=missing
        record.update(card=i+1,equipment={})
        data['characters'][name]=record
        save()
        empty=vacant_slots(agent,slots)
        if empty:
            # Confirm after stats collection to avoid treating loading placeholders as empty.
            perf.pause(page,350,'Page and layout pauses')
            empty.intersection_update(vacant_slots(shot(page,area),slots))
        for j,(key,pos) in enumerate(slots.items()):
            if key in empty:
                print(' ',key,'missing')
                record['equipment'][key]={'status':'missing'}
                save()
                continue
            print(' ',key)
            result,panel=read_slot(page,area,full,xy(*pos),j,folder/(key+'.png'),captures)
            record['equipment'][key]=result
            save()
            dismiss(page,panel,area,full)
        if i+1<limit:
            position=advance(page,area,agent,position)
    captures.finish(out,compact(data),limit)
    print('Saved',out/'characters.json')

if __name__=='__main__':
    import sys
    from agent_scanner.scanning import review
    mode=input('[1] New scan (default)   [2] Review flagged entries   [3] Update builds by name: ').strip()
    if mode not in ('','1','2','3'):raise SystemExit('Select 1, 2 or 3.')
    repair=review.choose(named=mode=='3') if mode in ('2','3') else None
    selected_names=review.select_names(repair.data) if mode=='3' else None
    URL=roster_url(input('Your UID: '),input('Region ('+', '.join(REGIONS)+'): ').strip())
    TESS = setup_tess()
    out=Path(time.strftime('scan-%Y%m%d-%H%M%S'))
    if not repair:out.mkdir()
    with sync_playwright() as p:
        BROWSER_PROFILE.mkdir(parents=True,exist_ok=True)
        with p.chromium.launch_persistent_context(str(BROWSER_PROFILE),headless=False,
                viewport={"width":1120,"height":720},device_scale_factor=1) as browser:
            page=browser.pages[0] if browser.pages else browser.new_page()
            login(page)
            page.set_viewport_size({'width':1600,'height':2100})
            perf.pause(page,1800,'Page and layout pauses')
            if repair:review.run(sys.modules[__name__],page,repair,selected_names)
            else:scan(page,out)
