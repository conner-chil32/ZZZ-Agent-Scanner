"""Agent keys used in exports, and their display names."""

from agent_scanner.paths import ASSETS

# Each agent has a folder of artwork, named with its key. Adding the folder adds the agent.
KNOWN = {folder.name for folder in (ASSETS/'agents').glob('*') if folder.is_dir()}
ALIASES = {'jane':'jane_doe','ben':'ben_bigger'}
DISPLAY = {'jane_doe':'Jane','ben_bigger':'Ben'}

def key(name):
    slug='_'.join(name.strip().casefold().replace('_',' ').split())
    return ALIASES.get(slug,slug)

def display(name):
    return DISPLAY.get(key(name),key(name).replace('_',' ').title())

def convert(data):
    result={}
    for old,record in data['characters'].items():
        new=key(old)
        if not new or new in result:
            raise ValueError('Empty or duplicate character key: '+new)
        if new not in KNOWN:print('Unrecognized reference key:',new)
        result[new]=record
    return dict(data,characters=result)
