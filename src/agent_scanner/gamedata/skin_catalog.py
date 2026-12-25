"""Skins with artwork, matched to the names a scan saves."""
import json

from agent_scanner.paths import ASSETS

def normalize(name):
    # HoYoLAB puts the agent's name first, as in "Astra Yao: Chandelier".
    return ''.join(c for c in name.rsplit(':',1)[-1].casefold() if c.isalnum())

def load():
    try:
        return {key:{str(name):ASSETS/path for name,path in skins.items()}
                for key,skins in json.loads((ASSETS/'skin_lookup.json').read_text(encoding='utf8')).items()}
    except (ValueError,OSError,AttributeError,TypeError):
        return {}

INDEX=load()

def icon(path):
    """The face picture kept beside a skin's portrait. Skins added by hand may not have one."""
    return path.with_name(path.stem+'_Icon.webp')

def outfits(key,saved):
    """[(name, state, picture)] for an agent, with the default outfit first.

    `saved` is the scan's {name: 'owned' or 'locked'}. State is None for a skin the scan does not list.
    Picture is a path, 'default' for the agent's usual artwork, or None when there is none.
    """
    art={normalize(name):(name,path) for name,path in INDEX.get(key,{}).items()}
    rows=[]
    default=None
    # HoYoLAB lists the default outfit last, and it is always owned.
    for full,state in reversed(list((saved if isinstance(saved,dict) else {}).items())):
        name,path=art.pop(normalize(full),(full.rsplit(':',1)[-1].strip(),None))
        if default is None and path is None and state=='owned':default=(name,state,'default')
        else:rows.append((name,state,path))
    rows+=[(name,None,path) for name,path in art.values()]
    # Keep a second look, such as "Moonlight Whispers (Veil)", right after its first.
    order=[name for name,_,_ in rows]
    first=lambda name:name.partition(' (')[0]
    rows.sort(key=lambda row:(next(i for i,name in enumerate(order) if first(name)==first(row[0])),len(row[0])))
    return [default or ('Default outfit','owned','default')]+rows
