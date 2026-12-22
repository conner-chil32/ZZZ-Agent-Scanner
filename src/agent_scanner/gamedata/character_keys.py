"""Agent keys used in exports, and their display names."""

KNOWN = {
    'alice', 'anby', 'anton', 'aria', 'astra_yao', 'banyue', 'ben_bigger', 'billy', 'burnice',
    'caesar', 'cissia', 'claret', 'corin', 'dialyn', 'ellen', 'evelyn', 'grace', 'harumasa',
    'hugo', 'jane_doe', 'ju_fufu', 'kafka', 'koleda', 'lighter', 'lucia', 'lucy', 'lycaon',
    'manato', 'miyabi', 'nangong_yu', 'nekomata', 'nicole', 'norma', 'orphie_&_magus',
    'pan_yinhu', 'phoenix', 'piper', 'promeia', 'pulchra', 'pyrois', 'qingyi', 'remielle',
    'rina', 'robin', 'roxy', 'seed', 'seth', 'severian', 'sigrid', 'soldier_0_-_anby',
    'soldier_11', 'soukaku', 'starlight_-_billy', 'sunbringer', 'sunna', 'trigger', 'velina',
    'vivian', 'yanagi', 'ye_shunguang', 'yidhari', 'yixuan', 'yuzuha', 'zhao', 'zhu_yuan',
}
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
