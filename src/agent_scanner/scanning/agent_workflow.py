"""Desktop scan orchestration and resumable manual review."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from copy import deepcopy
import json, time, tempfile, os, subprocess
from pathlib import Path
from threading import local

from playwright.sync_api import Error

from agent_scanner.gamedata import character_keys as ck, disc_catalog, engine_catalog
from agent_scanner.scanning import collection, performance as perf, review as r, scanner as s
from agent_scanner.scanning.cleanup import Captures
from agent_scanner.scanning.export_json import compact, unpack

SLOTS=list(s.slots)
def atomic(path,obj):
    with tempfile.NamedTemporaryFile('w',dir=path.parent,encoding='utf8',delete=False) as f:
        json.dump(obj,f,indent=2,ensure_ascii=False,allow_nan=False)
    os.replace(f.name,path)

def recalc(c):
    counts=Counter(e['name'] for k,e in c['equipment'].items() if k!='engine' and e.get('name') and e.get('slot') in range(1,7) and e.get('status')!='missing')
    c['set_effects']={k:{'pieces':n,'active':[j for j in (2,4) if j<=n]} for k,n in counts.items() if n>=2}

def blank():
    return dict(level=None,stats=dict.fromkeys(s.stats),skills=dict.fromkeys(s.skills),equipment={},set_effects={},status='review')

def flags(data):
    for name,c in data['characters'].items():
        if r.flagged(c):yield name,'details'
        for key in SLOTS:
            if r.flagged(c['equipment'].get(key,{'status':'review'})):yield name,key
    for label,item in data['disc_sets'].items():
        if r.flagged(item):yield label,'disc_set'

def review_queue(data,notes):
    queue=[(n,k) for n,k in flags(data) if 'build' not in notes.get(n,{})]
    for n,d in notes.items():
        queue.extend((n,k) for k in d if k!='build')
        if 'build' in d:queue.append((n,'build'))
    return list(dict.fromkeys(queue))

class Session:
    def __init__(self,path):
        self.on_saved=None
        self.dashboard=lambda *args:None
        self.file=r.File(path)
        self.path=self.file.path
        self.meta=self.path.with_name(self.path.name+'.review.json')
        self.notes=json.loads(self.meta.read_text(encoding='utf8')) if self.meta.exists() else {}
        self.data=self.file.data
        self.captures=Captures()
        self.dirs={}
        self.votes=defaultdict(list)
        self.edited=set()
        self.reviewed_sets=set()
    @perf.timed('Save JSON',False)
    def save(self):
        self.file.save()
        if self.notes:atomic(self.meta,self.notes)
        elif self.meta.exists():self.meta.unlink()
        if self.on_saved:self.on_saved(self.file.raw,{n:tuple(d) for n,d in self.notes.items()})
    def mark(self,name,key,why,folder=None,draft=None):
        self.notes.setdefault(name,{})[key]=dict(reason=str(why)[:500],folder=str(folder or ''),draft=draft)
    def clear(self,name,key):
        if name in self.notes:
            self.notes[name].pop(key,None)
            if not self.notes[name]:del self.notes[name]
    def queue(self):
        return review_queue(self.data,self.notes)
    def get(self,name,key):
        note=self.notes.get(name,{}).get(key,{})
        if note.get('draft') is not None:return deepcopy(note['draft'])
        if key=='disc_set':return deepcopy(self.data['disc_sets'][name])
        c=self.data['characters'].get(name,blank())
        if key=='details':return {k:deepcopy(c[k]) for k in ('level','stats','skills',*collection.FIELDS) if k in c}
        return deepcopy(c['equipment'].get(key,{}))
    def images(self,name,key):
        if key=='disc_set':
            paths=[]
            for i,(n,c) in enumerate(self.data['characters'].items(),1):
                for k,e in c['equipment'].items():
                    if k in SLOTS and e.get('name')==name:
                        p=self.dirs.get(n,self.path.parent/str(i))/(k+'.png')
                        if p.is_file():paths.append(p)
            return paths
        folder=self.notes.get(name,{}).get(key,{}).get('folder')
        if folder:
            p=Path(folder)
            if not p.resolve().is_relative_to(self.path.parent):return []
        elif name in self.data['characters']:
            p=self.path.parent/str(list(self.data['characters']).index(name)+1)
        else:return []
        candidates=[p/(key+'.png'),p/'details.png',*sorted(p.glob('stats-*.png'))]
        if key in ('details','build'):candidates.insert(0,p/'potential-vision.png')
        if key in ('details','build'):candidates.extend(sorted(p.glob('skins-*.png')))
        return list(dict.fromkeys(f for f in candidates if f.is_file() and f.suffix=='.png'))
    def apply(self,name,key,value,newname=None):
        v=deepcopy(value)
        if not isinstance(v,dict):raise ValueError('Enter a JSON object.')
        for k in ('status','unread_fields','text'):v.pop(k,None)
        if key=='build':
            candidate=v['characters'][name]
            if any(k!='build' for k in self.notes[name]) or any(k!='disc_set' for _,k in flags(v)) or set(candidate['equipment'])!=set(SLOTS) or s.detail_errors(candidate):
                raise ValueError('Resolve the flagged fields in this build first.')
            self.data['characters'][name]=candidate
            for label,desc in v['disc_sets'].items():self.data['disc_sets'].setdefault(label,desc)
        elif key=='disc_set':
            if not all(isinstance(v.get(k),str) and v[k].strip() for k in ('2_piece','4_piece')):raise ValueError('Fill in both effects.')
            self.data['disc_sets'][name]=v
            self.reviewed_sets.add(name)
        else:
            target=ck.key(newname or name)
            if not target or (target.startswith('card_') and key=='details') or (target!=name and target in self.data['characters']):
                raise ValueError('Enter a unique character name.')
            draft=self.notes.get(name,{}).get('build',{}).get('draft')
            dest=draft if draft else self.data
            c=deepcopy(dest['characters'].get(name,blank()))
            if key=='details':
                if not isinstance(v.get('level'),int) or not 1<=v['level']<=60:raise ValueError('Level must be 1–60.')
                for group in ('stats','skills'):
                    if not isinstance(v.get(group),dict) or not v[group] or any(not isinstance(x,(float,int)) for x in v[group].values()):
                        raise ValueError('Fill all numeric '+group+' fields.')
                if not 0<=v['stats'].get('pen_ratio',0)<=100:raise ValueError('Check the stat label. PEN Ratio must be 0–100%.')
                if len(v['stats'])<10:raise ValueError('Provide at least the ten visible character stats.')
                if not set(s.skills)<=set(v['skills']):raise ValueError('Provide all six skills.')
                if 'skins' in v or 'mindscapes' in v or 'potential_vision' in v:
                    if 'mindscapes' not in v:raise ValueError('Enter Mindscapes from 0 to 6.')
                    for field in ('mindscapes','potential_vision'):
                        if field in v and (type(v[field]) is not int or not 0<=v[field]<=6):
                            raise ValueError('Unlock counts must be whole numbers from 0 to 6.')
                    skins={}
                    if not isinstance(v.get('skins'),dict):raise ValueError('Enter a skins object.')
                    for title,state in v['skins'].items():collection.add_skin(skins,title,state)
                    c.update(mindscapes=v['mindscapes'],skins=skins)
                    if 'potential_vision' in v:c['potential_vision']=v['potential_vision']
                    else:c.pop('potential_vision',None)
                c.update({g:v[g] for g in ('level','stats','skills')})
                c.pop('status',None);c.pop('unread_fields',None)
            else:
                if value.get('status')=='missing':v={'status':'missing'}
                else:
                    engine=key=='engine'
                    if not isinstance(v.get('name'),str) or not v['name'].strip():raise ValueError('Enter an equipment name.')
                    if not isinstance(v.get('level'),int) or not 0<=v['level']<=(60 if engine else 15):raise ValueError('Check the level.')
                    if not engine:v['slot']=SLOTS.index(key)
                    sub='advanced_stats' if engine else 'random_stats'
                    if len(v.get('base_stats',[]))!=1 or not isinstance(v.get(sub),list):raise ValueError('Enter one base stat and a stat list.')
                    if engine and not v[sub]:raise ValueError('Enter an advanced stat.')
                    if not engine and v['level']==15 and len(v[sub])!=4:raise ValueError('Enter all four substats.')
                    for stat in v['base_stats']+v[sub]:
                        if not stat.get('name') or not isinstance(stat.get('value'),(int,float)) or type(stat.get('percent'))!=bool:raise ValueError('Check each stat name, value and percentage.')
                    if engine and not v.get('effect'):raise ValueError('Enter the W-Engine effect.')
                    if engine:engine_catalog.save_overclock(v)
                    if not engine:
                        v['name'],item=disc_catalog.find(v['name'])
                        desc=disc_catalog.effects(item) if item else {'status':'review','2_piece':'','4_piece':''}
                        dest['disc_sets'].setdefault(v['name'],desc)
                c['equipment'][key]=v
                recalc(c)
            self.edited.add(name)
            if target!=name:
                self.data['characters'].pop(name,None)
                if name in self.notes:self.notes[target]=self.notes.pop(name)
            dest['characters'][target]=c
            name=target
        self.clear(name,key)
        self.save()
    @perf.timed('Cleanup')
    def clean(self):
        keep=set()
        for n,k in self.queue():
            keep.update(self.images(n,k))
            if k=='disc_set':
                for name,c in self.data['characters'].items():
                    for slot,e in c['equipment'].items():
                        if e.get('name')==n and name in self.dirs:keep.add(self.dirs[name]/(slot+'.png'))
        if unpack(json.loads(self.path.read_text(encoding='utf-8-sig')))!=self.data:return
        for p in self.captures.paths-keep:
            try:p.unlink(missing_ok=True)
            except OSError:pass
        for p in set(self.dirs.values()):
            try:p.rmdir()
            except OSError:pass

class Stop(BaseException):pass
class Deadline(Exception):pass

def run(page,session,mode,selection,limit,notify,stop,checkpoint=lambda:None):
    # Limit the duration of repeated OCR and page polling, in addition to
    # individual Playwright and Tesseract timeouts.
    end=[0]
    worker=local()
    def budget(seconds=0):
        end[0]=time.monotonic()+seconds if seconds else 0
    original_shot,original_ocr=s.shot,s.ocr
    def checked(fn):
        def call(*args,**kw):
            if stop.is_set():raise Stop()
            deadline=getattr(worker,'end',end[0])
            if deadline and time.monotonic()>deadline:raise Deadline('Section timed out.')
            return fn(*args,**kw)
        return call
    s.shot,s.ocr=checked(original_shot),checked(original_ocr)
    def recognize(image,engine):
        # Browser budgets change as each popup opens and closes.
        worker.end=time.monotonic()+40
        return s.read_panel(image,engine)
    try:return _scan(page,session,mode,selection,limit,notify,stop,budget,recognize,checkpoint)
    finally:s.shot,s.ocr=original_shot,original_ocr

def _scan(page,session,mode,selection,limit,notify,stop,budget,recognize,checkpoint):
    data=session.data
    names=list(data['characters'])
    new=mode==0
    out=session.path.parent if new else Path(tempfile.mkdtemp(prefix='review-',dir=session.path.parent))
    caps=session.captures
    def check():
        if stop.is_set():raise Stop()
    def roster(reset):
        check()
        if reset:
            with perf.span("Page navigation"):page.goto(s.URL,wait_until='domcontentloaded',timeout=20000)
        _,pts=s.detect(page,s.cards,15)
        if not pts:raise LookupError('Roster unavailable. Check login and page layout.')
        return pts
    pts=roster(False)
    if new:
        jobs=[(None,SLOTS)]*min(limit or len(pts),len(pts))
    elif mode==1:
        jobs=list(r.plan(data).items())
    else:jobs=[(n,SLOTS) for n in selection]
    count=len(jobs)
    if not count:return
    session.dashboard("plan",[n for n,_ in jobs if n])
    position=0
    recover=False
    checkpoint()
    for i,(target,keys) in enumerate(jobs):
        check()
        def progress(part,msg):
            check()
            notify((i+part)/count,f'{i+1} / {count}   •   {msg}',len(session.queue()),i+int(part==1),count)
        if mode==1:
            pending=r.plan(data)
            if target not in pending:
                progress(1,'Already resolved '+target)
                checkpoint()
                continue
            keys=pending[target]
        if mode==2 and target in session.edited:
            progress(1,'Kept manual edits, skipped refresh for '+target)
            checkpoint()
            continue
        name=target or f'card_{i+1}'
        perf.phase(name)
        folder=out/str(i+1 if new else names.index(name)+1)
        folder.mkdir(exist_ok=True)
        session.dirs[name]=folder
        session.dashboard('state',name,'scanning')
        progress(0,'Opening '+name)
        budget(75)
        stage='details'
        try:
            if not new or i==0 or recover:
                if i:pts=roster(True)
                idx=i if new else names.index(name)
                if target:
                    loc=page.get_by_text(ck.display(target),exact=True)
                    if loc.count()==1 and loc.first.is_visible() and (b:=loc.first.bounding_box()):
                        idx=min(range(len(pts)),key=lambda j:abs(pts[j][0]-b['x']-b['width']/2)+abs(pts[j][1]-b['y']+5*b['height']))
                with perf.span('Browser interaction'):page.mouse.click(*pts[idx])
                position=idx%8
            with perf.span('Browser interaction'):page.mouse.move(1,1)
            full,area=s.detect(page,s.layout,16)
            if not area:raise Deadline('Details did not load.')
            perf.pause(page,800,'Page and layout pauses')
            # Reset the nested scroller before sharing this frame with read_agent.
            stats_needed=mode!=1 or r.flagged(data['characters'][target])
            if stats_needed:pane=s.statpanel.locate(page,area)
            full=s.shot(page);agent=full.crop(area)
            if not stats_needed:caps.save(agent,folder/'details.png')
            actual=ck.key(s.read_name(agent,s.visible(page,area)))
            if not any(c.isalpha() for c in actual) or (target and target!=actual) or (new and actual in data['characters']):
                raise Deadline('Could not verify character name.')
            name=actual
            session.dashboard('identified',name,agent,position)
            perf.phase(name,True)
            session.dirs[name]=folder
            progress(.05,name+' • Stats and skills')
            fresh={'equipment':{}}
            warnings=[]
            if stats_needed:
                full,agent,found,fresh=s.read_agent(page,area,folder,set(),caps,full)
                if ck.key(found)!=name:raise Deadline('Character changed during scan.')
                warnings=list(s.statpanel.collect(page,pane,area,fresh,folder,s.shot,s.clean,s.ocr,caps,agent=name))
                fields=data['characters'].get(name,{}).get('unread_fields',[])
                if mode!=1 or any(k in fields for k in collection.FIELDS):
                    progress(.10,name+' • Mindscapes, Potential Vision and skins')
                    budget(55)
                    extra,problems=collection.collect(page,area,agent,name,folder,caps,check)
                    fresh.update(extra)
                    warnings.extend(problems)
                fresh['equipment']={}
                missing=s.detail_errors(fresh)+warnings
                if missing:fresh['unread_fields']=missing
                if mode==1:r.merge_stats(data['characters'][name],fresh,warnings)
                elif new:
                    data['characters'][name]=compact({'characters':{name:fresh}})['characters'][name]
                record=data['characters'][name] if mode==1 else fresh
                if mode==1:missing=record.get('unread_fields',[])
                if missing:session.mark(name,'details',', '.join(missing),folder,{g:record[g] for g in ('level','stats','skills',*collection.FIELDS) if g in record})
                else:session.clear(name,'details')
                session.save()
            empty=s.vacant_slots(agent,s.slots)
            if empty:
                perf.pause(page,400,'Page and layout pauses')
                empty.intersection_update(s.vacant_slots(s.shot(page,area),s.slots))
            a,d,u,v=area
            points={}
            jobs={}
            texts={}
            results={}
            total=sum(k not in empty for k in keys)
            with ThreadPoolExecutor(max_workers=s.WORKERS,thread_name_prefix='equipment') as pool:
                try:
                    for num,k in enumerate(keys):
                        budget(25)
                        stage=k
                        done=sum(f.done() for f in jobs)
                        progress(.14+.46*num/max(1,len(keys)),f"{name} • {k.replace('_',' ')} • OCR {done}/{total}")
                        if k in empty:continue
                        x,y=s.slots[k]
                        points[k]=(round(a+x*(u-a)/1576),round(d+y*(v-d)/1846))
                        panel=None
                        def enqueue(image,key=k):
                            check()
                            jobs[pool.submit(recognize,image,key=='engine')]=key
                        try:
                            sample,panel=s.capture_slot(page,full,points[k],SLOTS.index(k),folder/(k+'.png'),caps,on_image=enqueue)
                            if sample:texts[k]=sample[1]
                        except (Error,Deadline,RuntimeError):
                            pass
                        budget(12)
                        s.dismiss(page,panel,area,full)
                    # Finish this character's reads before opening any retry popup.
                    budget(0)
                    for n,future in enumerate(perf.pending(jobs),1):
                        check()
                        key=jobs[future]
                        try:
                            results[key]=s.combine_panel(future.result(),texts.get(key,''),SLOTS.index(key))
                        except (Deadline,subprocess.SubprocessError,OSError,ValueError,RuntimeError):
                            results[key]={}
                        progress(.60+.19*n/len(jobs),f'{name} • Checked OCR {n}/{len(jobs)}')
                finally:
                    for future in jobs:future.cancel()
            for num,k in enumerate(keys):
                budget(40)
                stage=k
                j=SLOTS.index(k)
                if k in empty:item={'status':'missing'}
                else:
                    initial=results.get(k,{})
                    retry=not initial or s.issues(initial,j)
                    if retry:progress(.80+.16*num/len(keys),name+' • Retry '+k.replace('_',' '))
                    try:
                        with (perf.span('Retry') if retry else nullcontext()):
                            item,panel=s.read_slot(page,area,full,points[k],j,folder/(k+'.png'),caps,initial=initial)
                    except (Error,Deadline,subprocess.SubprocessError,RuntimeError) as exc:
                        session.mark(name,k,exc,folder)
                        item,panel={'status':'review'},None
                    if retry:
                        budget(12)
                        s.dismiss(page,panel,area,full)
                fresh['equipment'][k]=item
                packed=compact({'characters':{name:fresh}})
                entry=packed['characters'][name]['equipment'][k]
                for label,desc in packed['disc_sets'].items():
                    if mode!=2 and label not in session.reviewed_sets:
                        catalog=data['disc_sets']
                        if label in catalog and catalog[label]!=desc:catalog[label]['status']='review'
                        else:catalog[label]=desc
                if new:data['characters'][name]=packed['characters'][name]
                elif mode==1:
                    if not r.merge_slot(data,name,k,j,item,session.votes):
                        entry=dict(entry,status='review')
                if r.flagged(entry):
                    session.mark(name,k,', '.join(entry.get('unread_fields',[])) or 'Check equipment',folder,entry)
                else:session.clear(name,k)
                session.save()
            if mode==2:
                if any(r.flagged(e) for e in packed['characters'][name]['equipment'].values()) or not r.commit_build(session.file,name,fresh,warnings,s):
                    session.mark(name,'build','Incomplete refresh. Review the entire candidate before replacing the saved build.',folder,packed)
                else:session.clear(name,'build')
            session.save()
            recover=False
        except (Error,Deadline,RuntimeError,IndexError,subprocess.SubprocessError) as exc:
            if page.is_closed():raise
            progress(.95,'Flagged '+name+' • '+str(exc)[:70])
            if new:
                c=data['characters'].setdefault(name,blank())
                for k in SLOTS:c['equipment'].setdefault(k,{'status':'review'})
            if mode==2:
                session.mark(name,'details','Refresh interrupted. Saved build unchanged. '+str(exc),folder)
                for k in SLOTS:session.mark(name,k,'Refresh interrupted. Verify saved slot.',folder)
            else:
                session.mark(name,stage,exc,folder)
                if new:
                    for k in SLOTS:
                        if r.flagged(c['equipment'][k]):session.mark(name,k,'Interrupted before successful capture',folder)
            session.save()
            recover=True
        session.dashboard('state',name,'failed' if recover else 'complete')
        progress(1,'Processed '+name)
        checkpoint()
        check()
        if new and i+1<count and not recover:
            progress(1,'Moving to next portrait')
            budget(35)
            try:position=s.advance(page,area,agent,position)
            except (RuntimeError,Error,Deadline):recover=True
            checkpoint()
    check()
    perf.phase('Final save and cleanup')
    for label,values in session.votes.items():
        if label in session.reviewed_sets:continue
        refs=sum(e.get('name')==label for c in data['characters'].values() for e in c['equipment'].values())
        if len(values)==refs and all(x==values[0] for x in values):data['disc_sets'][label]=values[0]
    session.save()
    session.clean()
