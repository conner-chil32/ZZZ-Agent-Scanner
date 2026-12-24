"""Targeted repair for compact scanner exports."""
import json, os, tempfile, time
from collections import Counter,defaultdict
from pathlib import Path

from agent_scanner.gamedata import character_keys as ck, engine_catalog
from agent_scanner.scanning import performance as perf
from agent_scanner.scanning.cleanup import Captures
from agent_scanner.scanning.export_json import compact, pack, unpack
from agent_scanner.scanning.fields import issues

def flagged(item):
    return item.get('status') in ('review','unconfirmed') or bool(item.get('unread_fields'))

def plan(data):
    conflicts={k for k,v in data['disc_sets'].items() if flagged(v)}
    jobs={}
    for name,c in data['characters'].items():
        keys=[k for k,e in c['equipment'].items() if e.get('status')!='missing' and
              (flagged(e) or (k!='engine' and e.get('name') in conflicts))]
        if keys or flagged(c):jobs[name]=keys
    return jobs

class File:
    def __init__(self,path):
        self.path=Path(path).resolve(strict=True)
        self.raw=self.path.read_bytes()
        data=unpack(json.loads(self.raw.decode('utf-8-sig')))
        if not isinstance(data,dict) or not isinstance(data.get('disc_sets'),dict) or not isinstance(data.get('characters'),dict):
            raise ValueError('Select a compact scanner export from v2.8 or later.')
        self.data=ck.convert(data)
        # Exports from earlier versions have the effect text but no Overclock level.
        for c in self.data['characters'].values():
            engine=(c.get('equipment') or {}).get('engine')
            if isinstance(engine,dict) and 'overclock' not in engine:engine_catalog.save_overclock(engine)
        self.backup=None

    @perf.timed('Save JSON')
    def save(self):
        # A file in the older layout is only rewritten once there is something to save.
        if unpack(json.loads(self.raw.decode('utf-8-sig')))==self.data:return
        b=json.dumps(pack(self.data),indent=2,ensure_ascii=False,allow_nan=False).encode()
        if self.path.read_bytes()!=self.raw:
            raise RuntimeError('File changed outside the scanner. Stopping without overwriting external edits.')
        if self.backup is None:
            self.backup=self.path.with_name(self.path.name+'.'+str(time.time_ns())+'.bak')
            with self.backup.open('xb') as f:f.write(self.raw)
            print('Original saved to',self.backup)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as tmp:
            tmp.write(b)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name,self.path)
        self.raw=b

def normalize(name):
    return ck.key(name)

def select_names(data):
    import difflib
    choices=list(data['characters'])
    lookup=defaultdict(list)
    for name in choices:lookup[normalize(name)].append(name)
    print('Available characters:',', '.join(choices))
    while True:
        line=input('Names separated by commas (Enter to cancel): ')
        if not line.strip():raise SystemExit('Cancelled. No changes made.')
        selected=[]
        for part in line.split(','):
            key=normalize(part)
            if not key:continue
            matches=lookup.get(key,[])
            if len(matches)!=1:
                near=difflib.get_close_matches(key,lookup,n=3)
                print('Unknown or ambiguous name:',part.strip(), 'Possible matches:', ', '.join(lookup[n][0] for n in near))
                break
            if matches[0] not in selected:selected.append(matches[0])
        else:
            if selected:return selected
        print('Re-enter the full list.')

def commit_build(file,name,fresh,warnings,s):
    eq=fresh['equipment']
    if warnings or s.detail_errors(fresh) or set(eq)!=set(s.slots):
        return False
    for j,k in enumerate(s.slots):
        item=eq[k]
        if item.get('status')!='missing' and (flagged(item) or issues(item,j)):
            return False
    packed=compact({'characters':{name:fresh}})
    char=packed['characters'][name]
    if any(flagged(item) for item in char['equipment'].values()):return False
    data=file.data
    old=data['characters'][name]
    # Keep user-added metadata and replace the scanner-owned fields together.
    record={k:v for k,v in old.items() if k not in ('status','unread_fields','card','stats_text')}
    if 'mindscapes' in char:record.pop('potential_vision',None)
    record.update(char)
    data['characters'][name]=record
    for label,desc in packed['disc_sets'].items():
        if label not in data['disc_sets']:
            data['disc_sets'][label]=desc
    file.save()
    return True

def choose(named=False):
    path=input('Paste or drag in your existing JSON path (Enter for file picker): ').strip().strip('"')
    if not path:
        from tkinter import Tk,filedialog
        root=Tk()
        root.withdraw()
        path=filedialog.askopenfilename(title='Select the JSON to update',filetypes=[('Scanner JSON','*.json')])
        root.destroy()
    if not path:raise SystemExit('Cancelled.')
    file=File(path)
    if named:return file
    jobs=plan(file.data)
    if not jobs:raise SystemExit('No review flags. File unchanged.')
    for name,keys in jobs.items():
        print(name, 'stats' if flagged(file.data['characters'][name]) else '', ', '.join(keys))
    print(len(jobs),'characters;',sum(map(len,jobs.values())),'equipment slots')
    return file

def merge_stats(old,fresh,warnings):
    fields=old.get('unread_fields',[])
    whole=not fields and flagged(old)
    if 'sheer_force' in fresh['stats'] and (whole or 'pen_ratio' in fields or 'stats_row_9' in fields or 'stats' in fields):
        old['stats'].pop('pen_ratio',None)
        old['stats']['sheer_force']=fresh['stats']['sheer_force']
        fields=[k for k in fields if k!='pen_ratio']
    pending=[]
    for group in ('skills','stats'):
        for key,value in fresh[group].items():
            if value is not None and (whole or key in fields or group+'.'+key in fields or group in fields or
                (group=='stats' and key not in old[group] and any(k.startswith('stats_') for k in fields))):
                old[group][key]=value
    if fresh['level'] is not None and (whole or 'level' in fields):old['level']=fresh['level']
    for k in fields:
        if k in ('mindscapes','potential_vision','skins'):
            if k in warnings:pending.append(k)
            elif k in fresh:old[k]=fresh[k]
            elif k=='potential_vision':old.pop(k,None)
            else:pending.append(k)
        elif k.startswith('stats_'):
            if k in warnings or any(w.startswith('stats_panel') for w in warnings) or (k.startswith('stats_panel') and warnings):pending.append(k)
        elif k in ('stats','skills'):
            if None in fresh[k].values():pending.append(k)
        elif k=='level':
            if fresh[k] is None:pending.append(k)
        elif all(fresh[g].get(k.split('.')[-1]) is None for g in ('stats','skills')):pending.append(k)
    if whole:
        pending.extend(k for g in ('stats','skills') for k,v in fresh[g].items() if v is None)
        if fresh['level'] is None:pending.append('level')
        pending.extend(warnings)
    if pending:old['unread_fields']=pending
    else:
        old.pop('unread_fields',None)
        old.pop('status',None)

def merge_slot(data,name,key,j,result,votes):
    char=data['characters'][name]
    eq=char['equipment']
    old=eq[key]
    if result.get('status')=='missing':
        if old.get('name'):return False  # A previously identified item may have been unequipped.
        eq[key]={'status':'missing'}
    else:
        if issues(result,j):return False
        single=compact({'characters':{name:{'equipment':{key:result}}}})
        new=single['characters'][name]['equipment'][key]
        if flagged(new):return False
        if j:
            label=new['name']
            desc=single['disc_sets'][label]
            catalog=data['disc_sets']
            if label not in catalog:catalog[label]=desc
            elif flagged(catalog[label]):votes[label].append(desc)
        if flagged(old):
            bad=old.get('unread_fields',[])
            if bad and old.get('name') and 'name' not in bad:
                if old['name']!=new['name'] or ('level' not in bad and old.get('level')!=new['level']):return False
                merged=dict(old)
                for field in bad:
                    if field in new:merged[field]=new[field]
                    elif not (j and field=='effect'):return False
                if not j and 'effect' in bad:
                    merged.pop('overclock',None)
                    engine_catalog.save_overclock(merged)
                merged.pop('unread_fields',None)
                merged.pop('status',None)
                eq[key]=merged
            else:eq[key]=new
    if j and flagged(old):
        counts=Counter(v['name'] for k,v in eq.items() if k!='engine' and v.get('name') and v.get('slot') in range(1,7) and 'slot' not in v.get('unread_fields',[]))
        char['set_effects']={k:{'pieces':v,'active':[n for n in (2,4) if n<=v]} for k,v in counts.items() if v>=2}
    return True

def run(s,page,file,selected=None):
    data=file.data
    jobs=plan(data) if selected is None else {n:list(s.slots) for n in selected}
    completed=[]
    names=list(data['characters'])
    out=Path(tempfile.mkdtemp(prefix='review-' if selected is None else 'rescan-',dir=file.path.parent))
    captures=Captures()
    votes=defaultdict(list)
    needed=Counter(e.get('name') for c in data['characters'].values() for k,e in c['equipment'].items()
                   if k!='engine' and flagged(data['disc_sets'].get(e.get('name'),{})))
    for index,(name,keys) in enumerate(jobs.items()):
        if index:
            page.goto(s.URL,wait_until='domcontentloaded',timeout=90000)
            perf.pause(page,1000,'Page and layout pauses')
        print('Reviewing',name)
        i=names.index(name)
        _,points=s.detect(page,s.cards,15)
        if not points:raise RuntimeError('Roster unavailable. Previous corrections saved.')
        label=page.get_by_text(ck.display(name),exact=True)
        if label.count()==1 and label.first.is_visible() and (box:=label.first.bounding_box()):
            point=min(points,key=lambda p:abs(p[0]-box['x']-box['width']/2)+abs(p[1]-box['y']+box['height']*5))
        elif i<len(points):point=points[i]
        else:
            print('Card unavailable, skipping',name)
            continue
        with perf.span('Browser interaction'):page.mouse.click(*point)
        with perf.span('Browser interaction'):page.mouse.move(1,1)
        full,area=s.detect(page,s.layout,15)
        if not area:continue
        for _ in range(3):
            perf.pause(page,850,'Page and layout pauses')
            full=s.shot(page)
            agent=full.crop(area)
            if ck.key(s.read_name(agent,s.visible(page,area)))==name:break
        else:
            print('Name mismatch. Skipped',name)
            continue
        folder=out/str(i+1)
        folder.mkdir()
        captures.save(agent,folder/'details.png')
        char=data['characters'][name]
        if selected is not None or flagged(char):
            pane=s.statpanel.locate(page,area)
            full,agent,found,fresh=s.read_agent(page,area,folder,set(),captures)
            if ck.key(found)!=name:continue
            warnings=s.statpanel.collect(page,pane,area,fresh,folder,s.shot,s.clean,s.ocr,captures,agent=name)
            if selected is None:
                merge_stats(char,fresh,warnings)
                file.save()
            else:
                fresh['equipment']={}
        vacant=s.vacant_slots(agent,s.slots)
        if vacant:
            perf.pause(page,400,'Page and layout pauses')
            vacant.intersection_update(s.vacant_slots(s.shot(page).crop(area),s.slots))
        a,d,u,v=area
        for key in keys:
            if key not in s.slots:continue
            j=list(s.slots).index(key)
            if key in vacant:
                item={'status':'missing'}
            else:
                x,y=s.slots[key]
                point=(round(a+x*(u-a)/1576),round(d+y*(v-d)/1846))
                item,panel=s.read_slot(page,area,full,point,j,folder/(key+'.png'),captures)
                s.dismiss(page,panel,area,full)
            if selected is not None:
                fresh['equipment'][key]=item
                continue
            ok=merge_slot(data,name,key,j,item,votes)
            print(' ',key,'checked' if ok else 'still needs review')
            file.save()
        if selected is not None:
            if commit_build(file,name,fresh,warnings,s):
                completed.append(name)
                print('Build refreshed:',name)
            else:
                print('Incomplete scan. Kept original build:',name)
    if selected is not None:
        skipped=[n for n in selected if n not in completed]
        if skipped:
            print('Unchanged:',', '.join(skipped))
            keep={out/str(names.index(n)+1) for n in skipped}
            captures.paths={p for p in captures.paths if p.parent not in keep}
        print('Completed',len(completed),'of',len(selected),'selected characters.')
    for label,items in votes.items():
        if len(items)==needed[label] and all(v==items[0] for v in items):
            data['disc_sets'][label]=items[0]
    file.save()
    captures.finish(out,data,len(names),file.path)
    if not any(out.iterdir()):out.rmdir()
    else:print('Retained screenshots:',out)
    print('Characters still flagged:',len(plan(data)))
    print('JSON:',file.path)
