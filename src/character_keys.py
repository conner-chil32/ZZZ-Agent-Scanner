KNOWN = {'lucy', 'starlight_-_billy', 'severian', 'nicole', 'dialyn', 'grace', 'jane_doe', 'soldier_0_-_anby', 'corin', 'banyue', 'sigrid', 'yanagi', 'soldier_11', 'pan_yinhu', 'ju_fufu', 'robin', 'manato', 'rina', 'sunbringer', 'miyabi', 'lycaon', 'anby', 'pulchra', 'phoenix', 'burnice', 'remielle', 'cissia', 'alice', 'yidhari', 'roxy', 'yuzuha', 'harumasa', 'yixuan', 'velina', 'kafka', 'aria', 'lighter', 'vivian', 'ellen', 'koleda', 'claret', 'piper', 'lucia', 'billy', 'sunna', 'orphie_&_magus', 'ben_bigger', 'ye_shunguang', 'soukaku', 'norma', 'trigger', 'promeia', 'zhao', 'nangong_yu', 'zhu_yuan', 'qingyi', 'hugo', 'pyrois', 'evelyn', 'anton', 'seth', 'astra_yao', 'nekomata', 'caesar', 'seed'}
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
