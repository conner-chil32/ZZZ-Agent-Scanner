"""Read the local set index once per process. Unknown sets still use OCR."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def normalize(name):
    return ''.join(c for c in (name or '').casefold() if c.isalnum())

def load():
    try:
        entries=json.loads((ROOT/'disc_drive_lookup.json').read_text(encoding='utf8'))
        return {normalize(name):(name,item) for name,item in entries.items()
                if isinstance(item,dict) and all(isinstance(item.get(k),str) and item[k].strip()
                                               for k in ('2_piece','4_piece'))}
    except (ValueError,OSError,AttributeError):
        return {}

INDEX=load()

def find(name):
    return INDEX.get(normalize(name),(name,None))

def effects(item):
    return {key:item[key] for key in ('2_piece','4_piece')}

def apply(record):
    name,item=find(record.get('name'))
    if item:
        record['name']=name
        record['effect']='2-Piece Set: '+item['2_piece']+' 4-Piece Set: '+item['4_piece']

def icon(name,rank=None):
    _,item=find(name)
    if not item:return None
    path=item.get('ranks',{}).get(str(rank).upper()) or item.get('icon')
    return ROOT/path if path else None
