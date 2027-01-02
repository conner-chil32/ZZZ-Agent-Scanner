"""What the app knows about agents besides their scans: faction, rank, where their head is in their portrait, and a made-up bounty."""
import zlib

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui.formatting import SLOTS

# Name, its picture in src/scenes, how much trouble it is, and its agents. They are S-Rank unless it says :A, or :I for no rank limit.
FACTIONS=(
    ('Spook Shack','spook',1.1,'alice lucia manato:A yidhari yuzuha'),
    ('Cunning Hares','hares',1.2,'anby:A billy:A nekomata nicole:A starlight_-_billy'),
    ('Belobog Heavy Industries','belobog',1,'anton:A ben_bigger:A grace koleda'),
    ('Angels of Delusion','delusion',0.7,'aria nangong_yu sunna'),
    ('Stars of Lyra','lyra',0.7,'astra_yao evelyn'),
    ('Krampus Compliance Authority','krampus',1,'banyue dialyn phoenix promeia zhao'),
    ('Sons of Calydon','calydon',1.3,'burnice caesar lighter lucy:A piper:A pulchra:A'),
    ('Metropolitan Order Division','order',1,'cissia severian'),
    ('Flint Workshop','flint',1,'claret roxy'),
    ('Victoria Housekeeping Co.','victoria',1,'corin:A ellen lycaon rina'),
    ('Hollow Special Operations Section 6','section-6',0.8,'harumasa miyabi soukaku:A yanagi'),
    ('Mockingbird','mockingbird',1.5,'hugo vivian'),
    ('Criminal Investigation Special Response Team','investigation',0.6,'jane_doe qingyi seth:A zhu_yuan'),
    ('Yunkui Summit','yunkui',1,'ju_fufu pan_yinhu:A ye_shunguang yixuan'),
    ('Unknown Realm','unknown-realm',1.5,'kafka robin'),
    ('External Strategy Department','strategy',1,'norma velina'),
    ('Obol Squad','obol',1,'orphie_&_magus seed soldier_11 trigger'),
    ('Phaethon','phaethon',1,'pyrois:I'),
    ('Covenant of Dayat','dayat',1,'remielle'),
    ('Airspace Patrol Department','airspace',1,'sigrid'),
    ('Defense Force - Silver Squad','silver',1,'soldier_0_-_anby'),
    ('Roscaelifer','rose',1,'sunbringer'))
FACTION={};SCENE={};RANK={};_trouble={}
for _name,_scene,_risk,_agents in FACTIONS:
    for _entry in _agents.split():
        _key,_,_rank=_entry.partition(':')
        FACTION[_key],SCENE[_key],RANK[_key],_trouble[_key]=_name,_scene,_rank or 'S',_risk
# Agents with a place of their own.
SCENE['ellen']='ellen'
# For agents added since.
ANYWHERE='new-eridu'

# The middle of each head, as shares of the portrait's width and height. Skins are only here if it can't be worked out.
HEADS={
    'alice':(0.439,0.069),'anby':(0.689,0.077),'anton':(0.494,0.079),'aria':(0.627,0.106),'astra_yao':(0.476,0.114),'banyue':(0.43,0.16),
    'ben_bigger':(0.28,0.2),'billy':(0.506,0.091),'burnice':(0.588,0.135),'caesar':(0.606,0.124),'cissia':(0.614,0.136),'claret':(0.654,0.234),
    'corin':(0.625,0.08),'dialyn':(0.485,0.105),'ellen':(0.612,0.088),'evelyn':(0.576,0.073),'grace':(0.521,0.04),'harumasa':(0.552,0.139),
    'hugo':(0.618,0.074),'jane_doe':(0.468,0.056),'ju_fufu':(0.275,0.22),'kafka':(0.51,0.144),'koleda':(0.445,0.125),'lighter':(0.55,0.06),
    'lucia':(0.358,0.119),'lucy':(0.574,0.15),'lycaon':(0.522,0.085),'manato':(0.475,0.091),'miyabi':(0.476,0.278),'nangong_yu':(0.717,0.16),
    'nekomata':(0.578,0.132),'nicole':(0.715,0.1),'norma':(0.373,0.2),'orphie_&_magus':(0.424,0.178),'pan_yinhu':(0.478,0.066),'phoenix':(0.354,0.144),
    'piper':(0.425,0.131),'promeia':(0.508,0.064),'pulchra':(0.482,0.19),'pyrois':(0.552,0.13),'qingyi':(0.55,0.102),'remielle':(0.513,0.075),
    'rina':(0.406,0.096),'robin':(0.545,0.115),'roxy':(0.526,0.058),'seed':(0.591,0.07),'seth':(0.547,0.097),'severian':(0.574,0.119),
    'sigrid':(0.36,0.158),'soldier_0_-_anby':(0.49,0.064),'soldier_11':(0.564,0.062),'soukaku':(0.619,0.117),'starlight_-_billy':(0.523,0.128),'sunbringer':(0.351,0.063),
    'sunna':(0.56,0.093),'trigger':(0.461,0.067),'velina':(0.472,0.125),'vivian':(0.62,0.285),'yanagi':(0.331,0.11),'ye_shunguang':(0.487,0.117),
    'yidhari':(0.37,0.085),'yixuan':(0.566,0.091),'yuzuha':(0.56,0.216),'zhao':(0.344,0.21),'zhu_yuan':(0.446,0.055),
    'remielle/Moonlight Whispers':(0.562,0.08),'remielle/Moonlight Whispers (Veil)':(0.562,0.08)}

def faction(name):return FACTION.get(ck.key(name),'')
def scene(name):return SCENE.get(ck.key(name),ANYWHERE)

# Bounties. Made up for fun, in the spirit of Kafka's: an agent's own amount, times how complete their build is.

# Dennies for a full build without Mindscapes. Kafka's is the one from Honkai: Star Rail.
KNOWN={'kafka':10_899_000_000}
BASE={'S':4200,'A':1500,'I':6000}
SKILLS=('basic_attack','dodge','assist','special_attack','chain_attack','core_skill')
# What each part of a build is worth. Every Mindscape adds another 10%.
SHARES=(('Level',40),('W-Engine',20),('Discs',30),('Skills',10))

def _bases():
    found=dict(KNOWN)
    used={round(v/1e7) for v in found.values()}
    for key in sorted(set(ck.KNOWN)|set(FACTION)):
        if key in found:continue
        value=round(BASE[RANK.get(key,'S')]*_trouble.get(key,1)*(.75+zlib.crc32(key.encode())%1000/1600))
        # No two alike, even when shortened to 4.06B.
        while round(value/10) in used:value+=37
        used.add(round(value/10))
        found[key]=value*1_000_000
    return found
_base=_bases()

def number(value,most):
    return max(0,min(1,value/most)) if isinstance(value,(int,float)) else 0

def parts(record):
    """How complete a build is, as the share of each part, from 0 to 1."""
    gear=record.get('equipment') or {}
    engine=gear.get('engine') or {}
    skills=record.get('skills') or {}
    discs=[gear.get(k) or {} for k in SLOTS]
    levels=[skills.get(k) for k in SKILLS]
    levels=[v.get('level') if isinstance(v,dict) else v for v in levels]
    return dict(zip((n for n,_ in SHARES),(number(record.get('level'),60),
        number(engine.get('level'),60) if engine.get('status')!='missing' else 0,
        sum(number(d.get('level'),15) for d in discs if d.get('status')!='missing')/6,
        sum(number(v,6 if k=='core_skill' else 12) for k,v in zip(SKILLS,levels))/6)))

def bounty(name,record):
    """An agent's bounty in Dennies, or None before they are scanned."""
    if not record:return None
    done=parts(record)
    extra=record.get('mindscapes')
    share=sum(done[n]*worth for n,worth in SHARES)/100*(1+.1*(extra if isinstance(extra,int) else 0))
    return round(_base.get(ck.key(name),4_200_000_000)*share/1000)*1000

def short(value):
    """A bounty that fits on a small poster."""
    return '?' if value is None else f'{value/1e9:.2f}B' if value>=1e9 else f'{value/1e6:.0f}M'
