"""Read new agents, W-Engines and Drive Discs from the public Zenless Zone Zero wiki."""
import html
import json
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

API = 'https://zenless-zone-zero.fandom.com/api.php'
MEDIA = 'static.wikia.nocookie.net'
CATEGORIES = {
    'agent': ('Playable Agents', 'Upcoming Agents'),
    'engine': ('W-Engines',),
    'disc': ('Drive Discs',),
}
INFOBOX = {'agent': 'Agent Infobox', 'engine': 'W-Engine Infobox', 'disc': 'Drive Disc Infobox', 'skin': 'Outfit Infobox'}
LIMIT = 20_000_000

def fetch(url):
    if urlsplit(url).scheme != 'https':
        raise ValueError('Unexpected address ' + url)
    # A generic name. Nothing about this PC or the project is sent.
    with urlopen(Request(url, headers={'User-Agent': 'game-data-tool/1.0'}), timeout=25) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('File too large: ' + url)
    return raw

def api(follow=True, **query):
    """One query. Follows the wiki's continuation markers until it is complete, unless told not to."""
    query = dict(query, action='query', format='json', formatversion=2)
    pages, extra = [], {}
    for _ in range(20):
        data = json.loads(fetch(API + '?' + urlencode({**query, **extra})))
        if 'error' in data:
            raise ValueError('Wiki: ' + data['error'].get('info', 'unknown error'))
        result = data.get('query', {})
        pages += result.get('categorymembers') or result.get('pages') or []
        extra = data.get('continue')
        if not extra or not follow:
            return pages
    raise ValueError('The wiki sent too many pages.')

def titles(kind):
    """Every page title in the wiki's lists for this kind."""
    found = []
    for category in CATEGORIES[kind]:
        found += [p['title'] for p in api(list='categorymembers', cmtitle='Category:' + category, cmlimit=500, cmnamespace=0)]
    return list(dict.fromkeys(found))

def pages(names):
    """Page text and categories, by title."""
    result = {}
    for start in range(0, len(names), 50):
        for page in api(prop='revisions|categories', rvprop='content', rvslots='main', cllimit='max',
                        redirects=1, titles='|'.join(names[start:start + 50])):
            if page.get('missing') or page.get('invalid'):
                continue
            # A continued query repeats the page with the parts that did not fit the first time.
            text, tags = result.get(page['title'], ('', set()))
            if page.get('revisions'):
                text = page['revisions'][0]['slots']['main']['content']
            tags = tags | {c['title'].split(':', 1)[1] for c in page.get('categories', ())}
            result[page['title']] = (text, tags)
    return result

def plain(text):
    """Wiki markup to the plain text the lookups use."""
    text = re.sub(r'<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>', '', text, flags=re.S)
    text = re.sub(r'<br\s*/?>', ' ', text)
    def template(match):
        name, *args = match[1].split('|')
        args = [a for a in args if not re.match(r'\s*\w+\s*=', a)]
        if not args:
            return ''
        return args[-1] if name.strip().casefold() in ('color', 'w', 'lang') else args[0]
    while (new := re.sub(r'\{\{([^{}]*)\}\}', template, text)) != text:
        text = new
    text = re.sub(r'\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]', r'\1', text)
    text = re.sub(r"'''?|<[^>]+>", '', text)
    # Long names can hold invisible hyphenation marks.
    return ' '.join(re.sub('[\u00ad\u200b\u2060]', '', html.unescape(text)).split())

def infobox(text, kind):
    """The infobox's fields, still in wiki markup. Empty when the page has none."""
    start = text.find('{{' + INFOBOX[kind])
    if start < 0:
        return {}
    depth = 0
    for mark in re.finditer(r'\{\{|\}\}', text[start:]):
        depth += 1 if mark[0] == '{{' else -1
        if not depth:
            text = text[start:start + mark.start()]
            break
    return {m[1]: m[2].strip() for m in re.finditer(r'^\|[ \t]*([\w-]+)[ \t]*=(.*?)(?=^\|[ \t]*[\w-]+[ \t]*=|\Z)', text, re.M | re.S)}

def one(tags, pattern):
    """The value shared by every category matching the pattern, or blank if they disagree."""
    found = {m[1] for tag in tags if (m := re.fullmatch(pattern, tag))}
    return found.pop() if len(found) == 1 else ''

def draft(kind, title, text, tags):
    """(fields, {picture: wiki file name}), or None if this is not an item in the game."""
    box = infobox(text, kind)
    # "Removed" marks items cut from the game's test versions.
    if not box or 'Removed' in tags:
        return None
    name = plain(box.get('name') or box.get('title') or '') or title
    if kind == 'agent':
        fields = {'name': plain(box.get('brief_name', '')) or name, 'full': name}
        files = {'icon': f'Agent {name} Icon.png', 'portrait': f'Agent {name} Portrait.png',
                 'mindscape': f'Mindscape {name} Partial.png', 'mindscape_full': f'Mindscape {name} Full.png'}
    elif kind == 'disc':
        fields = {'name': name, '2_piece': plain(box.get('2pcBonus', '')), '4_piece': plain(box.get('4pcBonus', ''))}
        files = {'icon': f'Drive Disc {name} Icon.png', **{r: f'Drive Disc {name} {r}.png' for r in 'SAB'}}
    else:
        # Written as "48-713". A lone number is only the level 1 value, so leave it out.
        last = lambda key: plain(box.get(key, '')).partition('-')[2].strip()
        stat = plain(box.get('base_stat_name', '')) or 'ATK'
        stat = stat if stat.casefold().startswith('base') else 'Base ' + stat
        extra = plain(box.get('adv_stat_name', ''))
        fields = {
            'name': name,
            'rank': one(tags, r'([SAB])-Rank W-Engines'),
            'specialty': one(tags, r'(\w+) Specialty W-Engines'),
            'base': f'{stat} {last("base_stat")}' if last('base_stat') else '',
            'advanced': f'{extra} {last("adv_stat")}' if extra and last('adv_stat') else '',
            'effect': effect(box),
        }
        files = {'icon': plain(box.get('image', '')) or f'W-Engine {name}.png'}
    return fields, files

def effect(box):
    """The effect with each scaling value written as its five star levels, such as 10/12/14/16/18%."""
    def series(match):
        values = [plain(box.get(f'eff_var{match[1]}_u{star}', '')).rstrip('%').replace(',', '.') or '?' for star in range(1, 6)]
        return '/'.join(values)
    return re.sub(r'\(var(\d+)\)', series, plain(box.get('effect', '')))

def media(files):
    """Addresses of the wiki files that exist, by the names asked for."""
    if not files:
        return {}
    key = lambda name: name.replace('_', ' ').casefold()
    found = {}
    for start in range(0, len(files), 50):
        # The first answer has the newest version of each file. For a lone file, the rest is its history.
        for page in api(follow=False, prop='imageinfo', iiprop='url', titles='|'.join('File:' + f for f in files[start:start + 50])):
            info = page.get('imageinfo')
            if info and urlsplit(info[0]['url']).hostname == MEDIA:
                found[key(page['title'].split(':', 1)[1])] = info[0]['url']
    return {name: found[key(name)] for name in files if key(name) in found}

def new_items(kind, known, slug):
    """[(fields, files, upcoming)] for wiki items whose names are not in `known`."""
    listed = titles(kind)
    result = []
    for title, (text, tags) in pages([t for t in listed if slug(t) not in known]).items():
        found = draft(kind, title, text, tags)
        if found and not {slug(found[0]['name']), slug(found[0].get('full'))} & known:
            result.append((*found, 'Upcoming Content' in tags))
    return sorted(result, key=lambda item: item[0]['name'].casefold())

def look_up(kind, name):
    """One item by its name on the wiki."""
    for title, (text, tags) in pages([name]).items():
        found = draft(kind, title, text, tags)
        if found:
            return found
    raise ValueError(f'The wiki has no page of this kind for “{name}”.')

def skins():
    """[(agent's full name, skin, wiki file name)] for every skin. Default outfits are left out."""
    names = [p['title'] for p in api(list='categorymembers', cmtitle='Category:Outfits', cmlimit=500, cmnamespace=0)]
    result = []
    for title, (text, tags) in pages(names).items():
        box = infobox(text, 'skin')
        agent, name = plain(box.get('agent', '')), plain(box.get('title', '')) or title
        if not agent or 'Removed' in tags or 'Default Outfits' in tags or plain(box.get('type', '')) == 'Default':
            continue
        shown = re.search(r'^\s*(?:File:)?(Agent [^|\n]*Portrait\.\w+)', box.get('image', ''), re.M)
        result.append((agent, name, shown[1] if shown else f'Agent {agent} {name} Portrait.png'))
        # Some skins have a second look with its own name in the game, such as "Moonlight Whispers (Veil)".
        looks = rf'^\s*(Agent {re.escape(agent)} ({re.escape(name)} \([^)|\n]+\)) Portrait\.\w+)'
        result += [(agent, look, file) for file, look in dict.fromkeys(re.findall(looks, text, re.M))]
    return sorted(result)

def face(file):
    """The wiki's face picture that goes with a skin's portrait."""
    return re.sub(r' Portrait\.', ' Circle Icon.', file)

def pictures(files):
    """{picture: raw bytes} for the wiki files that exist."""
    links = media(list(files.values()))
    return {key: fetch(links[name]) for key, name in files.items() if name in links}
