"""The values of one flagged item: which need checking, why, and how they are saved."""
import re
from collections import Counter

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.scanning import collection
from agent_scanner.scanning.fields import LABELS
from agent_scanner.scanning.statpanel import BASE, SPECIAL
from agent_scanner.ui.formatting import SLOTS, display, label

ELEMENTS=[x for x in LABELS if x.endswith(' DMG Bonus')]
MAIN=[x for x in LABELS if x.startswith('Base ')]
OTHER=[x for x in LABELS if x not in MAIN]
AGENT=[*BASE,*sorted(SPECIAL),*(ck.key(x) for x in ELEMENTS)]
# These are always percentages on equipment, so a missing % sign is only a slip.
PERCENT={'CRIT Rate','CRIT DMG','PEN Ratio','Energy Regen',*ELEMENTS}
PANEL={'stats_panel_not_detected','stats_panel_geometry','stats_panel_incomplete'}
UNLOCKS={'mindscapes':'Mindscapes','potential_vision':'Potential Vision'}

class Line:
    """One value. Its name is fixed, or a stat or skin the user can choose."""
    def __init__(self,group,name,value,title='',choices=(),long=False):
        self.group=group
        self.name=name
        self.value='' if value is None else str(value)
        self.scanned=self.value
        self.began=name
        self.fixed=title
        self.choices=choices
        self.long=long
        self.flagged=False
        self.open=False
        self.added=False
        self.old=None

    @property
    def title(self):
        return self.fixed or label(self.name)

    @property
    def dirty(self):
        return (self.name,self.value)!=(self.began,self.scanned)

def number(line):
    text=line.value.strip()
    try:v=float(text.rstrip('%').strip())
    except ValueError:raise ValueError(f'Enter a number for {line.title or "the unnamed stat"}.' if text else f'Enter a value for {line.title}.') from None
    if not 0<=v<=10000000:raise ValueError(f'Check the value for {line.title}.')
    return int(v) if v.is_integer() else v

def whole(line):
    text=line.value.strip()
    if not text.isdecimal():raise ValueError(f'{line.title} must be a whole number.')
    return int(text)

def summary(item):
    """A piece of equipment in a few words."""
    if not item:return '—'
    if item.get('status')=='missing':return 'Empty'
    return f"{item.get('name') or 'Unknown'}, Lv. {item.get('level') if item.get('level') is not None else '—'}"

class Sheet:
    def __init__(self,name,key,value,note='',old=None):
        self.agent=name
        self.key=key
        self.engine=key=='engine'
        self.sub='advanced_stats' if self.engine else 'random_stats'
        # Set while the item is being edited as JSON.
        self.json=None
        self.began_json=None
        self.unfolded=False
        self.removed=False
        self.reasons=[x for x in re.split(r',\s*',note) if x] if re.fullmatch(r'[\w.]+(,\s*[\w.]+)*',note.strip()) else []
        self.said='' if self.reasons else (note.strip().splitlines() or [''])[0]
        self.reasons=list(dict.fromkeys(self.reasons+list(value.get('unread_fields') or [])))
        self.old=old
        self.lines=[]
        # What the scan read, which stays the same when the values are replaced as JSON.
        self.first={}
        self.build(value)
        self.first={k:x.scanned for k,x in self.places()}

    def places(self):
        """Each line with a key that stays unique when a stat is listed twice."""
        seen=Counter()
        for x in self.lines:
            seen[x.group,x.name]+=1
            yield (x.group,x.name,seen[x.group,x.name]),x

    def replace(self,value):
        """Use a record edited as JSON, or keep the current lines if it does not fit."""
        if not isinstance(value,dict):raise ValueError('Enter a JSON object.')
        kept=self.value,self.lines
        try:self.build(value)
        except (AttributeError,KeyError,TypeError,ValueError):
            self.value,self.lines=kept
            raise ValueError('Keep the same field names and layout as before.') from None
        self.removed=True

    def build(self,value):
        self.value=value
        self.lines=[]
        if self.key=='build':self.compare(value)
        elif self.key=='disc_set':
            for k,title in (('2_piece','2-piece bonus'),('4_piece','4-piece bonus')):self.add(k,k,value.get(k),title,long=True)
        elif self.key=='details':self.details(value)
        else:self.equipment(value)
        for k,x in self.places():x.scanned=self.first.get(k,x.scanned)
        if self.key!='build':self.flag()

    def add(self,*args,**options):
        line=Line(*args,**options)
        self.lines.append(line)
        return line

    def details(self,v):
        if self.agent.startswith('card_'):
            self.add('rename','rename','','Agent name').flagged=True
        self.add('level','level',v.get('level'),'Level')
        self.unlocks=any(k in v or k in self.reasons for k in collection.FIELDS)
        if self.unlocks:
            for k,title in UNLOCKS.items():self.add(k,k,v.get(k),title)
        for group in ('stats','skills'):
            for k,x in (v.get(group) or {}).items():
                self.add(group,k,None if x is None else display(k,x),choices=AGENT if group=='stats' else ())
        if self.unlocks:
            for title,state in (v.get('skins') or {}).items():self.add('skins',title,state,title)

    def equipment(self,v):
        self.add('name','name',v.get('name'),'W-Engine' if self.engine else 'Disc set')
        self.add('level','level',v.get('level'),'Level')
        for group in ('base_stats',self.sub):
            choices=MAIN if self.engine and group=='base_stats' else OTHER
            for x in v.get(group) or []:
                self.add(group,x.get('name') or '',None if x.get('value') is None else f"{x['value']}{'%' if x.get('percent') else ''}",choices=choices)
            if group=='base_stats' and not v.get(group):
                first='Base ATK' if self.engine else ('HP','ATK','DEF','','','')[SLOTS.index(self.key)]
                self.add(group,first,None,choices=choices)
            if group==self.sub:
                full=1 if self.engine else 4 if v.get('level') in (15,None) else 0
                for _ in range(full-len(v.get(group) or [])):self.blank(group)
        if self.engine:self.add('effect','effect',v.get('effect'),'Effect',long=True)

    def compare(self,v):
        """A refreshed build beside the saved one."""
        new=v['characters'][self.agent]
        old=self.old or {}
        def row(group,k,a,b,title=''):
            line=self.add(group,k,b,title)
            line.old=a
            line.flagged=a!=b
        row('level','level',display('level',old.get('level')),display('level',new.get('level')),'Level')
        for k,title in UNLOCKS.items():
            if k in new or k in old:row(k,k,display(k,old.get(k)),display(k,new.get(k)),title)
        for k in ('engine',*SLOTS):
            row('equipment',k,summary((old.get('equipment') or {}).get(k)),summary((new.get('equipment') or {}).get(k)))
        for group in ('stats','skills'):
            a,b=old.get(group) or {},new.get(group) or {}
            for k in dict.fromkeys([*b,*a]):row(group,k,display(k,a.get(k)),display(k,b.get(k)))
        a,b=old.get('skins') or {},new.get('skins') or {}
        for k in dict.fromkeys([*b,*a]):row('skins',k,(a.get(k) or '—').capitalize(),(b.get(k) or '—').capitalize(),k)

    def blank(self,group):
        """An empty line to fill in, after the others in its group."""
        line=Line(group,'',None,choices=OTHER if group==self.sub else AGENT if group=='stats' else ())
        if group=='skins':line.value=line.scanned='owned'
        line.added=line.open=True
        places=[i for i,x in enumerate(self.lines) if x.group==group]
        at=places[-1]+1 if places else next((i for i,x in enumerate(self.lines) if group=='stats' and x.group in ('skills','skins') or x.long),len(self.lines))
        self.lines.insert(at,line)
        return line

    def room(self,group):
        """Whether another line can be added to a group."""
        count=sum(x.group==group for x in self.lines)
        return group in ('stats','skins') or group==self.sub and not self.engine and count<4

    def remove(self,line):
        self.lines.remove(line)
        self.removed=True

    def flag(self):
        """Mark the lines the scan could not read or did not trust."""
        lost=0
        for reason in self.reasons:
            row=re.fullmatch(r'stats_row_(\d+)',reason)
            if row and int(row[1])<=10:reason=BASE[int(row[1])-1]
            elif row or reason=='stats_damage_bonus':
                lost+=1
                continue
            group='stats' if reason in PANEL else reason
            for x in self.lines:
                if group in (x.group,x.name,x.group+'.'+x.name):x.flagged=True
        for x in self.lines:
            if not x.scanned and x.group!='potential_vision':x.flagged=True
        for _ in range(lost):self.blank('stats').flagged=True
        if 'skins' in self.reasons and not any(x.group=='skins' for x in self.lines):self.blank('skins').flagged=True
        for x in self.lines:x.open=x.flagged or not self.flagged

    @property
    def flagged(self):
        return [x for x in self.lines if x.flagged]

    @property
    def dirty_lines(self):
        return self.removed or any(x.dirty for x in self.lines)

    @property
    def dirty(self):
        return self.dirty_lines or self.json!=self.began_json

    def headline(self):
        """The problem in a few words."""
        bad=self.flagged
        if self.key=='build':return 'Replace the saved build?'
        if self.agent.startswith('card_') and self.key=='details':return 'Which agent is this?'
        if self.key=='disc_set' and any(x.scanned for x in self.lines):return 'Check the set bonuses'
        if not bad:return 'Check these values'
        if not any(x.scanned for x in self.lines):return 'Nothing was read'
        if len(bad)>1:return f'{len(bad)} values to check'
        x=bad[0]
        if x.added:return 'Skins were not read' if x.group=='skins' else 'A stat is missing'
        if x.long:return f'Check the {x.title.lower() if x.group=="effect" else x.title}'
        return f'{x.title} was read as {x.scanned}' if x.scanned else f'{x.title} was not read'

    def reason(self):
        """Why the item was flagged, in full sentences."""
        out=[]
        bad=self.flagged
        if self.key=='build':
            if self.said:out.append('The refresh was incomplete.')
            return ' '.join([*out,'Changes are highlighted. Resolve this agent\'s other flags before saving.'])
        if self.key=='disc_set':return 'The scan could not confirm this set\'s bonuses. Compare them with the screenshot.'
        if self.agent.startswith('card_') and self.key=='details':out.append('The scan could not read the agent\'s name.')
        if self.said and self.said!='Check equipment':out.append(self.said)
        if PANEL&set(self.reasons):out.append('The stats panel was not fully read. Check every stat.')
        if 'slot' in self.reasons:out.append(f'The scan could not confirm this is {label(self.key)}. Check that the screenshot shows the right disc.')
        if out==[] and any(not x.scanned and not x.added for x in bad) and set(self.reasons)&{'stats_damage_bonus'}:out.append('Some values were not read.')
        if 'stats_damage_bonus' in self.reasons:out.append('No elemental DMG Bonus was found. Add it if the screenshot shows one.')
        if any(re.fullmatch(r'stats_row_\d\d+',r) and r!='stats_row_10' for r in self.reasons):out.append('Part of the stats list was not read. Fill in the missing rows.')
        if 'base_stats' in self.reasons:out.append('The main stat was unclear.')
        if self.sub in self.reasons:out.append('The advanced stat was unclear.' if self.engine else 'The substats were incomplete or unclear.')
        if not out:
            out.append(f'Fill in the value{"s" if len(bad)>1 else ""} the scan could not read.' if any(not x.scanned for x in bad) else
                       'The scan was not sure about these values.' if len(bad)>1 else 'The scan was not sure about this value.' if bad else 'Compare the values with the screenshot.')
        return ' '.join(out)

    @property
    def newname(self):
        return next((x.value for x in self.lines if x.group=='rename'),None)

    def read(self,strict=True):
        """The edited record. Unless strict, a value that cannot be used becomes None."""
        if self.key=='build':return self.value
        def get(parse,line):
            try:return parse(line)
            except ValueError:
                if strict:raise
        groups={}
        for x in self.lines:groups.setdefault(x.group,[]).append(x)
        result={}
        for group in ('2_piece','4_piece','name','effect'):
            if group in groups:result[group]=groups[group][0].value.strip()
        for group in ('level','mindscapes','potential_vision'):
            # An agent without Potential Vision has no such value at all.
            if group in groups and (group!='potential_vision' or groups[group][0].value.strip()):result[group]=get(whole,groups[group][0])
        if self.key=='details':
            for group in ('stats','skills'):
                result[group]={}
                for x in groups.get(group,[]):
                    if not x.name and not x.value.strip():continue
                    if not x.name:
                        if strict:raise ValueError(f'Choose which stat {x.value.strip()} is.')
                        continue
                    if x.name in result[group] and strict:raise ValueError(f'{x.title} is listed twice.')
                    result[group][x.name]=get(number,x)
            if self.unlocks:
                result['skins']={}
                for x in groups.get('skins',[]):
                    if x.name.strip():collection.add_skin(result['skins'],x.name,x.value)
        elif self.key!='disc_set':
            for group in ('base_stats',self.sub):
                result[group]=[]
                for x in groups.get(group,[]):
                    if not x.name and not x.value.strip():continue
                    if not x.name and strict:raise ValueError(f'Choose which stat {x.value.strip()} is.')
                    result[group].append(dict(name=x.name,value=get(number,x),percent=x.value.strip().endswith('%') or x.name in PERCENT))
        return result

    def merged(self):
        """The record with the edits so far, for editing as JSON."""
        if self.key=='build':return self.value
        kept={k:v for k,v in self.value.items() if k!='potential_vision'}
        return {**kept,**self.read(False)}
