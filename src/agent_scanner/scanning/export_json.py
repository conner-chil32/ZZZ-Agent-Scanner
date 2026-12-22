"""Produce a compact character export from a scanner checkpoint."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from agent_scanner.gamedata import engine_catalog

def split_effect(value):
    value=(value or '').replace('’',chr(39))
    text=' '.join((value or '').split())
    match=re.fullmatch(r'2[ -]*Piece Set\s*:\s*(.+?)\s+4[ -]*Piece Set\s*:\s*(.+)',text,re.I)
    return match.groups() if match else None

def compact(data):
    if 'disc_sets' in data:
        return data
    chars={}
    effects=defaultdict(Counter)
    for name,src in data['characters'].items():
        char={k:v for k,v in src.items() if k not in ('stats_text','set_effects','card','equipment')}
        equipment={}
        counts=Counter()
        for position,item in src.get('equipment',{}).items():
            if isinstance(item,dict) and item.get('status')=='missing':
                equipment[position]={'status':'missing'}
                continue
            if not isinstance(item,dict):
                equipment[position]={'status':'review'}
                continue
            result={k:v for k,v in item.items() if k!='text' and not (k=='status' and v=='read')}
            if position=='engine':
                engine_catalog.save_overclock(result)
            else:
                pair=split_effect(result.pop('effect',''))
                label=item.get('name')
                if label and pair:
                    effects[label][pair]+=1
                if label and item.get('slot') in range(1,7) and 'slot' not in item.get('unread_fields',[]):
                    counts[label]+=1
                if not pair:
                    result['status']='review'
                    result['unread_fields']=sorted(set(result.get('unread_fields',[]))|{'effect'})
            equipment[position]=result
        char['set_effects']={label:{'pieces':count,'active':[n for n in (2,4) if count>=n]}
                             for label,count in counts.items() if count>=2}
        char['equipment']=equipment
        chars[name]=char
    catalog={}
    for label,choices in effects.items():
        two,four=choices.most_common(1)[0][0]
        catalog[label]={'2_piece':two,'4_piece':four}
        if len(choices)>1:catalog[label]['status']='review'
    return {'characters':chars,'disc_sets':catalog}

if __name__=='__main__':
    import sys
    from agent_scanner.gamedata import character_keys
    src=Path(sys.argv[1])
    dest=src.with_name(src.stem+'-clean.json')
    with dest.open('x',encoding='utf8') as out:
        json.dump(character_keys.convert(compact(json.loads(src.read_text(encoding='utf-8-sig')))),out,indent=2,ensure_ascii=False)
    print(dest)
