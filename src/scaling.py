"""Reusable numbered scaling values for the catalog editor."""
import re
from prydwen import expand

MARK=re.compile(r'\{([1-9]\d*)\}')

def normalize(text):
    parts=re.split(r'\s*[/,;]\s*|\s+',text.strip())
    if len(parts)!=5 or not all(re.fullmatch(r'(?:\d+(?:\.\d+)?|\?)%?',v) for v in parts):
        raise ValueError('Enter five numbers or ? placeholders in star order, e.g. 10/12.5/15/17.5/20%.')
    units=[p.endswith('%') for p in parts]
    if any(units) and not (all(units) or units==[False]*4+[True]):
        raise ValueError('Put % on the last value or on every value.')
    return '/'.join(p.rstrip('%') for p in parts)+('%' if units[-1] else '')

def render(text,ranges):
    if re.search('[{}]',MARK.sub('',text)):
        raise ValueError('Use numbered markers such as {1} and {2}.')
    def substitute(m):
        key=m[1]
        if key not in ranges:raise ValueError('Define a range for '+m[0]+' first.')
        value=normalize(ranges[key])
        if value.endswith('%') and text[m.end():].startswith('%'):value=value[:-1]
        if text[m.start()-1:m.start()].isdigit() or text[m.end():m.end()+1].isdigit():
            raise ValueError('Separate markers from adjacent numbers.')
        return value
    return MARK.sub(substitute,text)

def apply(record,text,ranges):
    raw=render(text,ranges)
    if ranges or MARK.search(text):
        record['scaling_template']={'text':text,'ranges':dict(ranges)}
    else:record.pop('scaling_template',None)
    return raw

def restore(record):
    saved=record.get('scaling_template',{})
    raw=record.get('effect_raw','')
    if saved and render(saved['text'],saved['ranges'])==raw:
        return saved['text'],dict(saved['ranges'])
    return raw,{}
