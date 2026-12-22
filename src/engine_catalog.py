"""Reload the shared catalog on the next lookup after an editor save."""
import json
import re
from pathlib import Path
from threading import Lock

from portable_runtime import ROOT, TESS as bundled_tess
DB=ROOT/'w_engine_lookup.json'
_lock=Lock()
_stamp=None
index={}

def key(name):
    return ''.join(c for c in (name or '').casefold() if c.isalnum())

def find(name):
    global _stamp,index
    try:
        with _lock:
            info=DB.stat()
            stamp=(info.st_mtime_ns,info.st_size,info.st_ino)
            if stamp!=_stamp:
                records=json.loads(DB.read_text(encoding='utf-8-sig'))
                index={key(n):(n,v) for n,v in records.items() if isinstance(v,dict)}
                _stamp=stamp
    except (ValueError,AttributeError,OSError):
        pass  # Keep the last readable snapshot during an external update.
    match=index.get(key(name))
    if not match and name and name.rstrip().endswith(' 0'):
        match=index.get(key(name.rstrip()[:-2]))
    if not match and key(name)=='dreamilithearth':match=index.get('dreamlithearth')
    return match or (name,{})

def overclock(item):
    """Overclock level 1-5 whose catalog effect matches the saved text, or None if unclear."""
    saved=item.get('effect') or ''
    levels={}
    for level,info in (find(item.get('name'))[1].get('overclock') or {}).items():
        effect=info.get('effect') if isinstance(info,dict) else None
        if str(level) in ('1','2','3','4','5') and effect and '?' not in effect:
            levels[int(level)]=effect
    # Only the numbers change between levels. Fall back to them if OCR or wording differs.
    text=lambda t:re.sub(r'[^a-z0-9.%]+','',t.casefold())
    numbers=lambda t:re.findall(r'\d+(?:\.\d+)?%?',t)
    for view in (text,numbers):
        matches=[level for level,effect in levels.items() if view(effect)==view(saved)]
        if len(matches)==1:return matches[0]
    return None

def save_overclock(item):
    level=overclock(item)
    if level:item['overclock']=level

def apply(item):
    name,entry=find(item.get('name'))
    if entry:
        item['name']=name
        # A level-60 reference or arbitrary star level could misrepresent this build.
        if not item.get('effect') and entry.get('effect'):
            item['effect']=entry['effect']
