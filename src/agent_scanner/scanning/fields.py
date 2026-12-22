"""Parse and validate equipment text."""
import re

LABELS=['Base ATK','Base DEF','Base HP','ATK','DEF','HP','Impact','CRIT Rate','CRIT DMG',
        'Anomaly Mastery','Anomaly Proficiency','PEN Ratio','PEN','Energy Regen',
        'Laceration DMG','Automatic Sharpness Accumulation']+[x+' DMG Bonus' for x in ('Fire','Ether','Electric','Physical','Ice','Wind')]
NAMES={k.lower().replace(' ',''):k for k in LABELS}
PAT=re.compile(r'(?<!\w)('+'|'.join(k.replace(' ',r'\s*') for k in LABELS)+r')\s*[:+]?\s*(\d+(?:\.\d+)?)\s*(%?)(?![\w.])',re.I)

def parse_stats(text):
    text=re.sub(r"\bAnomaly Proficency\b","Anomaly Proficiency",text,flags=re.I)
    out=[]
    for m in PAT.finditer(text):
        k,v,p=m.groups()
        out.append(dict(name=NAMES[''.join(k.lower().split())],value=float(v) if '.' in v else int(v),percent=bool(p)))
    return out

def sections(text,engine):
    extra='Advanced' if engine else 'Random'
    effect=r'W[ -]?Engi[nm]e' if engine else 'Set'
    pattern=r'Base\s*Stats\s*(.*?)\s*'+extra+r'\s*Stats\s*(.*?)\s*'+effect+r'\s*Effect\s*(.*)'
    match=re.search(pattern,text,re.I|re.S)
    if not match:return {}
    base,sub,desc=match.groups()
    return {'base_stats':parse_stats(base),'advanced_stats' if engine else 'random_stats':parse_stats(sub),'effect':' '.join(desc.split())}

def relabel(r,labels=''):
    text=(labels+' '+r.get('stats_text','')).lower()
    for old,new in [('atk','laceration_dmg'),('energy_regen','automatic_sharpness_accumulation')]:
        if new.replace('_',' ') in text and old in r['stats']:
            r['stats'][new]=r['stats'].pop(old)
    return r

def issues(r,j):
    bad=[k for k in ['name','effect','level'] if r.get(k) in (None,'',[])]
    if not 0<=(r.get('level') or 0)<=(15 if j else 60):bad.append('level')
    if j and r.get('slot')!=j:bad.append('slot')
    base=r.get('base_stats') or []
    if len(base)!=1 or base[0]['name'] not in LABELS or (0<j<=3 and base[0]['name']!=['','HP','ATK','DEF'][j]):bad.append('base_stats')
    key='random_stats' if j else 'advanced_stats'
    sub=r.get(key) or []
    if not (1<=len(sub)<= (4 if j else 1)) or any(s['name'] not in LABELS for s in sub):bad.append(key)
    if j and r.get('level')==15 and len(sub)<4 and key not in bad:bad.append(key)
    return bad
