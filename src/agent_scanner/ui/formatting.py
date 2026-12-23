"""Labels and display text for saved record fields."""
import time

SLOTS = ('upper_left','left','lower_left','lower_right','right','upper_right')
LABELS = {'engine':'W-Engine','stats':'Stats','skills':'Skills','equipment':'Equipment',
          'set_effects':'Set effects','base_stats':'Main stat','random_stats':'Substats',
          'advanced_stats':'Advanced stats','2_piece':'2-piece','4_piece':'4-piece'}
LABELS.update({key:f'Disc {i}' for i,key in enumerate(SLOTS,1)})


def label(key):
    if key in LABELS:
        return LABELS[key]
    if '_' not in key and not key.islower():
        return key
    return ' '.join(w.upper() if w in ('atk','hp','def','crit','pen','dmg') else w.capitalize()
                    for w in key.split('_'))


def describe(key, value):
    if key in ('potential_vision','mindscapes') and isinstance(value,int):return f'{value} / 6'
    if key=='skins' and isinstance(value,dict):
        return f"{list(value.values()).count('owned')} / {len(value)} owned" if value else 'No menu'
    if isinstance(value, dict):
        if 'value' in value and 'percent' in value:
            return str(value['value']) + ('%' if value['percent'] else '')
        if value.get('status') == 'missing':
            return 'Missing'
        if 'level' in value:
            return 'Lv. ' + str(value['level'] if value['level'] is not None else '—')
        if key == 'equipment':
            return f'{len(value)} / 7'
        if 'pieces' in value:
            return f"{value['pieces']} pieces"
        return ''
    if isinstance(value, list):
        return ', '.join(map(str,value)) if all(isinstance(v,int) for v in value) else ''
    return '—' if value is None else str(value)


PERCENT={'crit_rate','crit_dmg','pen_ratio','energy_regen_percent'}

def display(k,v):
    return describe(k,v)+('%' if isinstance(v,(int,float)) and (k in PERCENT or k.endswith('_dmg_bonus')) else '')

def when(stamp):
    """A past time in words, such as 'today at 14:05' or '3 Dec at 09:12'."""
    t,now=time.localtime(stamp),time.localtime()
    day='today' if t[:3]==now[:3] else f'{t.tm_mday} '+time.strftime('%b',t)+('' if t[0]==now[0] else f' {t[0]}')
    return day+time.strftime(' at %H:%M',t)
