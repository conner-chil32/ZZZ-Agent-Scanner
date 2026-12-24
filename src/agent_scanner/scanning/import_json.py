"""Turn a scanner JSON from anywhere into a scan folder of its own."""
import json
import shutil
import tempfile
import time
from pathlib import Path

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import EXPORT
from agent_scanner.scanning import agent_workflow as w
from agent_scanner.scanning.export_json import compact, pack, unpack

NOT_SCAN='This file does not contain agents in the Agent Scanner format.'

def is_agent(record):
    return isinstance(record,dict) and any(isinstance(record.get(k),dict) for k in ('stats','skills','equipment'))

def convert(data):
    """Return current-format data from a current, older or bare agent list export."""
    data=unpack(data)
    if isinstance(data,dict) and 'characters' not in data and data and all(map(is_agent,data.values())):
        data={'characters':data}
    if not isinstance(data,dict) or not isinstance(data.get('characters'),dict):raise ValueError(NOT_SCAN)
    if not data['characters'] or not all(map(is_agent,data['characters'].values())):raise ValueError(NOT_SCAN)
    if 'disc_sets' not in data and not any(isinstance(item,dict) and 'effect' in item for record in data['characters'].values()
            for slot,item in (record.get('equipment') or {}).items() if slot!='engine'):
        # Current agents without the list of sets. The app knows the usual set effects.
        data=dict(data,disc_sets={})
    # Exports from before v2.8 keep set effects on each disc instead of in one list.
    data=ck.convert(compact(data))
    if not isinstance(data['disc_sets'],dict) or not all(isinstance(v,dict) for v in data['disc_sets'].values()):raise ValueError(NOT_SCAN)
    for record in data['characters'].values():
        # Anything absent shows up as a flag to review.
        for key,value in w.blank().items():
            if key!='status' and not isinstance(record.get(key),type(value)):
                if key=='level' and isinstance(record.get(key),int):continue
                record[key]=value
                if key in ('level','stats','skills'):record['status']='review'
        items=record['equipment']
        for slot in w.SLOTS:
            if not isinstance(items.get(slot),dict):items[slot]={'status':'review'}
        if not record['set_effects']:w.recalc(record)
    return data

def create(source,folder):
    """Copy a JSON into a new scan folder and return its path. The source is not changed."""
    source=Path(source)
    try:data=convert(json.loads(source.read_text(encoding='utf-8-sig')))
    except (UnicodeDecodeError,json.JSONDecodeError):raise ValueError('This file is not valid JSON.') from None
    json.dumps(data,allow_nan=False)
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    path=Path(tempfile.mkdtemp(prefix=time.strftime('import-%Y%m%d-%H%M%S-'),dir=folder))/EXPORT
    w.atomic(path,pack(data))
    # Flags still waiting for review are kept beside an export.
    notes=source.with_name(source.name+'.review.json')
    if notes.is_file():shutil.copyfile(notes,path.with_name(path.name+'.review.json'))
    return path
