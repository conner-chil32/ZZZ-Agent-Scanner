"""Add agents, W-Engines and Drive Discs to the files under src/."""
import json
import re
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

from agent_scanner.gamedata import character_keys as ck, skin_catalog

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / 'src'
ENGINES = SRC / 'w_engine_lookup.json'
DISCS = SRC / 'disc_drive_lookup.json'
AGENTS = SRC / 'agents'
SKINS = SRC / 'skin_lookup.json'  # {agent key: {skin: portrait}}
RANKS = ('S', 'A', 'B')
# Values for each Overclock level, separated by slashes. ? is an unknown value.
SERIES = re.compile(r'(?<![\d.])(?:\d+(?:\.\d+)*|\?)%?(?:\s*/\s*(?:\d+(?:\.\d+)*|\?)%?)+')
SPECIALTIES = ('Anomaly', 'Attack', 'Defense', 'Stun', 'Support', 'Rupture', 'Armorer')

# Label, field and whether it is needed, in the order the window shows them.
FIELDS = {
    'agent': (('Name on HoYoLAB', 'name', True), ('Full name', 'full', True)),
    'engine': (('Name', 'name', True), ('Rank', 'rank', True), ('Specialty', 'specialty', True),
               ('Level 60 base stat', 'base', True), ('Level 60 advanced stat', 'advanced', True), ('Effect', 'effect', True)),
    'disc': (('Name', 'name', True), ('2-piece effect', '2_piece', True), ('4-piece effect', '4_piece', True)),
}
# Label, picture, whether it is needed, and the largest size to keep.
PICTURES = {
    'agent': (('Icon', 'icon', True, (283, 307)), ('Portrait', 'portrait', True, (1000, 2000)),
              ('Mindscape art', 'mindscape', False, (1000, 1000)),
              ('Full Mindscape art', 'mindscape_full', False, (1000, 1000))),
    'engine': (('Icon', 'icon', True, (256, 256)),),
    'disc': (('Icon', 'icon', True, (512, 512)), ('S rank', 'S', False, (256, 256)),
             ('A rank', 'A', False, (256, 256)), ('B rank', 'B', False, (256, 256))),
}

def slug(name):
    return ''.join(c for c in (name or '').casefold() if c.isalnum())

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write(path, data):
    """Replace a file in one step, so a crash cannot leave half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    tmp.write_bytes(data)
    tmp.replace(path)

def save(path, data):
    # Keep the line endings of this checkout, so Git shows only the new lines.
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if b'\r\n' in path.read_bytes():
        text = text.replace('\n', '\r\n')
    write(path, text.encode('utf8'))

def insert(records, name, record):
    """Put a new name in alphabetical order. An existing one keeps its place."""
    if name in records:
        return {**records, name: record}
    items = list(records.items())
    at = next((i for i, (other, _) in enumerate(items) if other.casefold() > name.casefold()), len(items))
    items.insert(at, (name, record))
    return dict(items)

def known(kind):
    """Names already in the app, without case or punctuation."""
    if kind == 'agent':
        # Folders use the HoYoLAB name, and the pictures inside use the full name.
        full = (re.fullmatch(r'Agent_(.+)_(?:Icon|Portrait)', f.stem) for f in AGENTS.glob('*/Agent_*'))
        return {slug(d.name) for d in AGENTS.iterdir()} | {slug(m[1]) for m in full if m}
    return {slug(name) for name in load(ENGINES if kind == 'engine' else DISCS)}

def icon_name(name):
    """The PNG file name for a W-Engine."""
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip().rstrip('. ')
    # Windows reserves these names, whatever the extension.
    if not stem or re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]', stem.split('.')[0], re.I):
        stem = '_' + stem
    return stem + '.png'

def safe(name):
    """A file name that works on both Windows and Linux."""
    return icon_name(name).removesuffix('.png')

def picture(raw, size, kind):
    with Image.open(BytesIO(raw)) as im:
        if min(im.size) < 32 or im.width * im.height > 40_000_000:
            raise ValueError(f'Unexpected picture size {im.width}×{im.height}.')
        im = ImageOps.exif_transpose(im).convert('RGBA')
    im.thumbnail(size, Image.Resampling.LANCZOS)
    out = BytesIO()
    if kind == 'PNG':
        im.save(out, 'PNG', optimize=True)
    else:
        im.save(out, 'WEBP', quality=90, method=6)
    return out.getvalue()

def targets(kind, fields):
    """Where each picture is saved."""
    name = fields['name']
    if kind == 'agent':
        folder, full = AGENTS / ck.key(name), safe(fields['full']).replace(' ', '_')
        return {'icon': folder / f'Agent_{full}_Icon.webp', 'portrait': folder / f'Agent_{full}_Portrait.webp',
                'mindscape': folder / 'Mindscape_Partial.webp', 'mindscape_full': folder / 'Mindscape_Full.webp'}
    if kind == 'engine':
        return {'icon': SRC / 'w_engines' / icon_name(name)}
    stem = safe(name).replace(' ', '_')
    return {key: SRC / 'disc_drives' / f'Drive_Disc_{stem}_{"Icon" if key == "icon" else key}.webp' for key in ('icon', *RANKS)}

def clean(kind, fields):
    fields = {key: ' '.join((fields.get(key) or '').split()) for _, key, _ in FIELDS[kind]}
    missing = [label for label, key, needed in FIELDS[kind] if needed and not fields[key]]
    if missing:
        raise ValueError('Fill in: ' + ', '.join(missing) + '.')
    if not slug(fields['name']):
        raise ValueError('The name needs at least one letter or number.')
    if kind == 'agent' and not re.fullmatch(r"[\w&'.()-]*[\w&')(-]", ck.key(fields['name'])):
        raise ValueError('An agent name can only use letters, numbers, spaces and & \' . ( ) -')
    if kind == 'engine':
        if fields['rank'] not in RANKS:
            raise ValueError('Rank must be S, A or B.')
        if fields['specialty'] not in SPECIALTIES:
            raise ValueError('Choose a specialty: ' + ', '.join(SPECIALTIES) + '.')
        for key in ('base', 'advanced'):
            if not re.fullmatch(r'\D+ \d+(\.\d+)?%?', fields[key]):
                raise ValueError('Write each stat as a name and a value, such as Base ATK 713 or CRIT Rate 24%.')
    return fields

def agent_keys():
    """{full name: key} for agents in the app, without case or punctuation."""
    found = {}
    for file in AGENTS.glob('*/Agent_*_Portrait.webp'):
        found[slug(re.fullmatch(r'Agent_(.+)_Portrait', file.stem)[1])] = file.parent.name
    return found

def skins(key):
    """{skin: portrait file} for one agent."""
    return {name: SRC / path for name, path in load(SKINS).get(key, {}).items()}

def add(kind, fields, pictures, wanted=None):
    """Save one item. Everything is checked before the first file is written.

    `pictures` holds raw image bytes. One left out keeps the picture already saved, if there is one.
    `wanted` lists an agent's skins. Their pictures are under 'skin:' and the name, and
    their optional face pictures under 'face:' and the name. Saved skins not listed are removed.
    Returns the item's name.
    """
    fields = clean(kind, fields)
    name = fields['name']
    paths = targets(kind, fields)
    ready = {}
    for label, key, needed, size in PICTURES[kind]:
        if pictures.get(key):
            try:
                ready[key] = picture(pictures[key], size, 'PNG' if kind == 'engine' else 'WEBP')
            except (OSError, Image.DecompressionBombError) as error:
                raise ValueError(f'{label}: this picture could not be read.') from error
        elif needed and not paths[key].is_file():
            raise ValueError(f'Choose a picture for: {label}.')
    if kind != 'agent':
        path = ENGINES if kind == 'engine' else DISCS
        records = load(path)
        # The same item under another spelling is replaced, not duplicated.
        same = next((n for n in records if slug(n) == slug(name)), name)
        if same != name:
            raise ValueError(f'This is already saved as “{same}”. Use that exact name to replace it.')
        record = engine(fields, records.get(name, {}), paths) if kind == 'engine' else disc(fields, paths, ready)
    else:
        key = ck.key(name)
        before = skins(key)
        chosen = before if wanted is None else {}
        for skin in wanted or ():
            if any(slug(skin) == slug(other) for other in chosen) or not slug(skin):
                raise ValueError(f'Check the skin name “{skin}”. Each one needs its own name.')
            chosen[skin] = paths['skin:' + skin] = before.get(skin) or AGENTS / key / f'Skin_{safe(skin).replace(" ", "_")}.webp'
            raw = pictures.get('skin:' + skin)
            if raw:
                try:
                    ready['skin:' + skin] = picture(raw, (1000, 2000), 'WEBP')
                except (OSError, Image.DecompressionBombError) as error:
                    raise ValueError(f'{skin}: this picture could not be read.') from error
                # A new portrait without a face picture must not keep the old one.
                paths['face:' + skin] = skin_catalog.icon(chosen[skin])
                ready['face:' + skin] = None
                if pictures.get('face:' + skin):
                    try:
                        ready['face:' + skin] = picture(pictures['face:' + skin], (256, 256), 'WEBP')
                    except (OSError, ValueError, Image.DecompressionBombError):
                        pass
            elif skin not in before:
                raise ValueError(f'Choose a picture for the skin {skin}.')
    for part, raw in ready.items():
        if raw is None:
            paths[part].unlink(missing_ok=True)
        else:
            write(paths[part], raw)
    if kind == 'agent' and chosen != before:
        records = load(SKINS)
        records.pop(key, None)
        if chosen:
            records = insert(records, key, {skin: relative(chosen[skin]) for skin in sorted(chosen, key=str.casefold)})
        save(SKINS, records)
        for path in set(before.values()) - set(chosen.values()):
            path.unlink(missing_ok=True)
            skin_catalog.icon(path).unlink(missing_ok=True)
    if kind != 'agent':
        save(path, insert(records, name, record))
    return name

def relative(path):
    return path.relative_to(SRC).as_posix()

def expand(effect):
    """Split an effect with values such as 10/12/14/16/18% into its five Overclock levels."""
    groups = list(SERIES.finditer(effect))
    if not groups:
        raise ValueError('No five-level progression supplied')
    values = []
    for match in groups:
        parts = re.split(r'\s*/\s*', match.group())
        if len(parts) != 5 or not all(re.fullmatch(r'(?:\d+(?:\.\d+)?|\?)%?', v) for v in parts):
            raise ValueError('Check progression ' + match.group())
        units = [v.endswith('%') for v in parts]
        if any(units) and units != [False] * 4 + [True] and not all(units):
            raise ValueError('Inconsistent units ' + match.group())
        values.append([v.rstrip('%') + ('%' if units[-1] else '') for v in parts])
    levels = {}
    for i in range(5):
        chosen = [group[i] for group in values]
        numbers = iter(chosen)
        levels[str(i + 1)] = {'effect': SERIES.sub(lambda _: next(numbers), effect), 'values': chosen}
    return levels

def engine(fields, old, paths):
    try:
        levels = expand(fields['effect'])
    except ValueError as error:
        raise ValueError(f'Effect: {error}. Write each scaling value as five star levels, such as 10/12/14/16/18%.') from error
    stats = {'Base Stat': fields['base'], 'Advanced Stat': fields['advanced']}
    record = {**old, 'name': fields['name'], 'rank': fields['rank'], 'specialty': fields['specialty'], 'stats_lv60': stats,
              'effect_raw': fields['effect'], 'overclock': levels,
              'stats': {**old.get('stats', {}), **{'Level 60 ' + key: value for key, value in stats.items()}},
              'icon': relative(paths['icon'])}
    record.pop('scaling_template', None)  # It describes the text that was just replaced.
    return record

def disc(fields, paths, ready):
    ranks = {r: relative(paths[r]) for r in RANKS if r in ready or paths[r].is_file()}
    return {'2_piece': fields['2_piece'], '4_piece': fields['4_piece'], 'icon': relative(paths['icon']), 'ranks': ranks}

def saved(kind, name):
    """The fields of an item already in the app, to edit. Blank for a new one."""
    if kind == 'agent':
        folder = AGENTS / ck.key(name)
        full = next((m[1].replace('_', ' ') for f in sorted(folder.glob('Agent_*_Portrait.webp'), key=lambda f: len(f.name))
                     if (m := re.fullmatch(r'Agent_(.+)_Portrait', f.stem))), '')
        return {'name': ck.display(name), 'full': full}
    record = load(ENGINES if kind == 'engine' else DISCS)[name]
    if kind == 'disc':
        return {'name': name, '2_piece': record['2_piece'], '4_piece': record['4_piece']}
    stats = record.get('stats_lv60', {})
    return {'name': name, 'rank': record.get('rank', ''), 'specialty': record.get('specialty', ''), 'base': stats.get('Base Stat', ''),
            'advanced': stats.get('Advanced Stat', ''), 'effect': record.get('effect_raw', '')}

def problems():
    """Anything that would break the build or show blank in the app."""
    found = []
    def check(owner, path):
        try:
            with Image.open(path) as im:
                im.verify()
        except (OSError, SyntaxError):
            found.append(f'{owner}: missing or unreadable picture {Path(path).name}')
    for folder in sorted(AGENTS.iterdir()):
        for part in ('Icon', 'Portrait'):
            files = list(folder.glob(f'Agent_*_{part}.webp'))
            if not files:
                found.append(f'{folder.name}: no {part.lower()}')
            for file in files:
                check(folder.name, file)
    for name, record in load(ENGINES).items():
        icon = Path(record.get('icon') or '')
        if icon.parent != Path('w_engines') or icon.suffix != '.png':
            found.append(f'{name}: the icon must be a PNG in w_engines')
        else:
            check(name, SRC / icon)
        if len(record.get('overclock', {})) != 5:
            found.append(f'{name}: needs all five Overclock levels')
    for name, record in load(DISCS).items():
        if not (record.get('2_piece') and record.get('4_piece') and record.get('icon')):
            found.append(f'{name}: needs both set effects and an icon')
            continue
        for path in (record['icon'], *record.get('ranks', {}).values()):
            check(name, SRC / path)
    for key, saved_skins in load(SKINS).items():
        if not (AGENTS / key).is_dir():
            found.append(f'{key}: has skins but no agent')
        for name, path in saved_skins.items():
            check(f'{key}, {name}', SRC / path)
    return found
