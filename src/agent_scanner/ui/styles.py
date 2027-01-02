"""Styles: a stylesheet with the pictures and fonts it uses. The built-in ones are made the same way as anyone's own."""
import base64
import colorsys
import io
import json
import re
import secrets
import shutil
import zipfile
from io import BytesIO
from pathlib import PurePosixPath

from PIL import Image, ImageFont, ImageOps

from agent_scanner.paths import ASSETS, USER_DATA
from agent_scanner.ui import css

# Each style has its own folder in here, named by its id.
FOLDER=USER_DATA/'Styles'
SOURCE=ASSETS/'styles'
# A style in one file, to share. It is a zip of the folder. Before 1.0.1 it was JSON.
SUFFIX='.agentstyle'
FORMAT=2
LONGEST=24
LARGEST=40_000_000
SHEET=400_000
FILES=60
PIXELS=60_000_000
PICTURES=('.png','.jpg','.jpeg','.webp')
FONTS=('.ttf','.otf')

# The built-in styles, and what --pages calls the pages each one came with.
PAGES={'cover-story':'Cover Story','random-play':'Random Play','night-signal':'Night Signal','olive-drab':'Olive Drab',
       'wanted':'Wanted','step-out':'Step Out','lineup':'The Lineup','the-stage':'The Stage'}
# Colors that pages and builds draw with in many shades: name, usual color, and the shades that follow it.
OWN={
    'Cover Story':(
        ('--cover','#c51c33','#d71a39 #da1b36 #dc1936 #ed2242 #ff364b #ff5263'),
        ('--block','#19181c','#101012 #101013 #111113 #151516 #19191d #27272a #2c2d32 #0c0c0f #0e0e11 #19191c #493c3b #4a3d3c #48484b #494950'),
        ('--paper','#e7dfcf','#eee8dc #f4eee2 #fffaf4 #fffaf1 #fff6e6')),
    'Random Play':(
        ('--deck','#101012','#101013 #211e25 #242024 #393338 #38323b #39333c #19171b #19171a #19151a #2b272c #241d23 #494249 #514948 #4a4048 #302e33 #211f22 #655863 #625660'),
        ('--label','#fff1ce','#fff0cd #fff0ce #fff1cf #fff2d2 #fff3d8 #e9daba #e2d3ac #cbbfa3 #cdb98a #cbb78d #f7e6ba #bfa877'),
        ('--first','#ffac49','#fbc25e #fd784e #a8641c #bd6923'),
        ('--second','#ffadca','#d95f92'),
        ('--shelf','#8a5a2b','#c98a3c')),
    'Night Signal':(
        ('--glow','#68ceff','#68eeff'),
        ('--screen','#12365c','#245477 #061624 #0b243c #133655 #2b5878 #071423 #102539 #071a2b #254b69 #102d45 #051421 #123149 #0b2337 #295174 #061423 #102e44 #16364b')),
    'Olive Drab':(),
    'Wanted':(('--poster','#d9c9a3',''),('--ink','#b3124f',''),('--gold','#e9cf97','')),
    'Step Out':(('--lit','#ff3dac',''),('--depth','#6d0d4c','')),
    'The Lineup':(('--lit','#ff3dac',''),('--depth','#6d0d4c',''),('--photo','#f5eef0','')),
    'The Stage':(),
}
# What the colors of a 1.0.0 style are called now.
OLD_NAMES={'bg':'--bg','card':'--panel','fg':'--text','muted':'--quiet','line':'--line','accent':'--accent','main':'--cover','dark':'--block','paper':'--paper',
           'deck':'--deck','label':'--label','first':'--first','second':'--second','shelf':'--shelf','glow':'--glow','screen':'--screen'}

def source(name):
    return (SOURCE/(name+'.css')).read_text(encoding='utf8')

_base=None
def base_sheet():
    """The rules under every style."""
    global _base
    if _base is None:_base=css.Sheet(source('base'))
    return _base

class Style:
    def __init__(self,base,name,text=None,files=None,author='',id='',note=''):
        # Empty for a built-in style.
        self.id=id
        # The built-in style this one started from.
        self.base=base
        self.name=name
        self.author=author
        # {'images/paper.png': bytes, 'fonts/Mine.ttf': bytes}
        self.files=dict(files or {})
        self.opened={}
        self.css=text if text is not None else BUILT_IN[base].css

    @property
    def css(self):return self.text

    @css.setter
    def css(self,text):
        self.text=text
        self.sheet=css.Sheet(text,base_sheet())

    @property
    def design(self):
        """The built-in style whose pages this one uses."""
        try:pages=self.sheet.fill_in(self.sheet.raw('--pages',True) or '',True).strip().lower()
        except css.Bad:pages=''
        return PAGES.get(pages,self.base)

    def picture(self,file):
        """One of the style's pictures, or None."""
        if file not in self.opened:
            self.opened[file]=None
            raw=self.files.get(file)
            if raw:
                try:
                    with Image.open(BytesIO(raw)) as im:
                        if im.width*im.height<=PIXELS:self.opened[file]=im.convert('RGBA')
                except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):pass
        return self.opened[file]

    def add(self,file,raw):
        """Add or replace a picture or font. Returns the name it got."""
        file=place(file)
        self.files[file]=clean(file,raw)
        self.opened.pop(file,None)
        return file

    def remove(self,file):
        self.files.pop(file,None)
        self.opened.pop(file,None)

    def twin(self):
        """The same style, to change or draw without touching this one."""
        new=Style.__new__(Style)
        new.__dict__.update(self.__dict__,files=dict(self.files),opened=dict(self.opened))
        return new

    def state(self):
        return self.name,self.author,self.base,self.css,dict(self.files)

    def restore(self,state):
        """Go back to what state() returned earlier."""
        self.name,self.author,self.base,text,files=state
        self.files=dict(files)
        self.opened={}
        self.css=text

    def info(self):
        return dict(format=FORMAT,name=self.name,base=self.base,author=self.author)

BUILT_IN={}
BUILT_IN.update({name:Style(name,name,source(slug)) for slug,name in PAGES.items()})
# The user's own, by id.
library={}

def find(key):
    """A style by id, or a built-in one by name."""
    return library.get(key) or BUILT_IN.get(key)

# Names and files

def tidy(name,longest=LONGEST):
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in str(name)).split())[:longest].strip()

def free_name(name,skip=''):
    """The name, with a number after it if another style already has it."""
    taken={s.name.casefold() for s in library.values() if s.id!=skip}|{b.casefold() for b in BUILT_IN}
    name=tidy(name) or 'My style'
    new,n=name,2
    while new.casefold() in taken:
        end=f' {n}'
        new,n=name[:LONGEST-len(end)].rstrip()+end,n+1
    return new

def place(file):
    """A safe name for a picture or font inside a style, such as images/paper.png."""
    path=PurePosixPath(str(file).replace('\\','/'))
    suffix=path.suffix.lower()
    folder='images' if suffix in PICTURES else 'fonts' if suffix in FONTS else ''
    if not folder:raise ValueError('Use a PNG, JPG or WebP picture, or a TTF or OTF font.')
    stem=re.sub(r'[^A-Za-z0-9 _-]+','-',path.stem).strip(' -_')[:50] or ('picture' if folder=='images' else 'font')
    return f'{folder}/{stem}{suffix}'

def clean(file,raw):
    """Check a file and keep only what is needed. It may come from anyone."""
    if file.startswith('fonts/'):
        if len(raw)>10_000_000:raise ValueError('This font is too large.')
        try:ImageFont.truetype(BytesIO(raw),20).getlength('Agent')
        except (OSError,ValueError):raise ValueError('This font could not be read.') from None
        return raw
    with Image.open(BytesIO(raw)) as im:
        if im.format not in ('PNG','JPEG','WEBP'):raise ValueError('Use a PNG, JPG or WebP picture.')
        if im.width*im.height>PIXELS:raise ValueError('This picture is too large.')
        im.draft('RGB',(2560,2560))
        im=ImageOps.exif_transpose(im).convert('RGBA')
    im.thumbnail((2560,2560),Image.Resampling.LANCZOS)
    # A new image, so nothing but the pixels is kept: no location or other hidden details.
    new=Image.new('RGBA',im.size)
    new.paste(im)
    out=BytesIO()
    if file.endswith('.png'):new.save(out,'PNG')
    elif file.endswith('.webp'):new.save(out,'WEBP',quality=90)
    else:
        flat=Image.new('RGB',new.size)
        flat.paste(new,(0,0),new)
        flat.save(out,'JPEG',quality=88)
    return out.getvalue()

def font_name(raw):
    """What a font file calls itself, which is what font-family needs."""
    try:return ImageFont.truetype(BytesIO(raw),20).getname()[0] or ''
    except (OSError,ValueError):return ''

# Saving and loading

def location(style):return FOLDER/style.id

def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    part=path.with_name(path.name+'.part')
    part.write_bytes(raw)
    part.replace(path)

def save(style):
    """Keep a style in its own folder. A new one gets an id and a name nobody else has."""
    if not style.id:style.id=secrets.token_hex(6)
    style.name=free_name(style.name,style.id)
    folder=location(style)
    for file,raw in style.files.items():
        path=folder/file
        if not path.is_file() or path.read_bytes()!=raw:write(path,raw)
    write(folder/'style.css',style.css.encode('utf8'))
    write(folder/'style.json',json.dumps(style.info(),ensure_ascii=False,indent=2).encode('utf8'))
    for path in added(folder):
        if path.relative_to(folder).as_posix() not in style.files:path.unlink()
    library[style.id]=style
    return style

def added(folder):
    """The pictures and fonts in a style's folder."""
    return [p for name,kinds in (('images',PICTURES),('fonts',FONTS)) for p in sorted((folder/name).glob('*')) if p.is_file() and p.suffix.lower() in kinds]

def open_folder(folder):
    """Read a style from its folder. Whoever owns the folder may have changed it in another program."""
    info=json.loads((folder/'style.json').read_text(encoding='utf-8-sig'))
    if not isinstance(info,dict):raise ValueError(folder)
    if (folder/'style.css').stat().st_size>SHEET:raise ValueError('The stylesheet is too large.')
    files={p.relative_to(folder).as_posix():p.read_bytes() for p in added(folder)[:FILES] if p.stat().st_size<=LARGEST}
    return Style(info.get('base') if info.get('base') in BUILT_IN else 'Cover Story',tidy(info.get('name') or '') or 'My style',
                 (folder/'style.css').read_text(encoding='utf-8-sig').replace('\r\n','\n'),files,tidy(info.get('author') or '',40),folder.name)

def stamp(style):
    """Changes whenever something in a style's folder does."""
    folder=location(style)
    found=[]
    for path in [folder/'style.css']+added(folder):
        try:found.append((path.name,path.stat().st_mtime_ns,path.stat().st_size))
        except OSError:continue
    return tuple(found)

def folders():
    return [p for p in FOLDER.glob('*') if p.is_dir() and re.fullmatch('[0-9a-f]{12}',p.name)]

def old_files():
    """Styles saved by 1.0.0. They are left where they are, in case someone goes back to it."""
    return [p for p in FOLDER.glob('*'+SUFFIX) if re.fullmatch('[0-9a-f]{12}',p.stem)]

def load():
    """Read the saved styles. One that cannot be read is left out, and its files are left alone."""
    library.clear()
    found=[]
    for folder in folders():
        try:found.append(open_folder(folder))
        except (OSError,ValueError,RecursionError):continue
    for path in old_files():
        if (FOLDER/path.stem).is_dir():continue
        try:
            style=from_old(path.read_bytes())
            style.id=path.stem
            save(style)
            found.append(style)
        except (OSError,ValueError):continue
    library.clear()
    for style in sorted(found,key=lambda s:(s.name.casefold(),s.id)):library[style.id]=style

def copy(key):
    """A new style that starts out looking like another one. Not saved yet."""
    old=find(key) or BUILT_IN['Cover Story']
    return Style(old.base,free_name(old.name if old.id else 'My '+old.name.removeprefix('The ')),old.css,old.files,old.author)

def delete(style):
    folder=location(style)
    if re.fullmatch('[0-9a-f]{12}',style.id) and folder.is_dir():shutil.rmtree(folder)
    (FOLDER/(style.id+SUFFIX)).unlink(missing_ok=True)
    library.pop(style.id,None)

def delete_all():
    for folder in folders():shutil.rmtree(folder)
    for path in old_files():path.unlink(missing_ok=True)
    library.clear()

# Sharing

def export(path,style):
    """Write a style to one file."""
    out=BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('style.json',json.dumps(style.info(),ensure_ascii=False,indent=2))
        z.writestr('style.css',style.css)
        for file,raw in style.files.items():z.writestr(file,raw)
    write(path,out.getvalue())

def read(path):
    """A style from a file someone shared. Not saved yet."""
    if path.stat().st_size>LARGEST:raise ValueError('This file is too large to be a style.')
    return parse(path.read_bytes())

def parse(raw):
    """Read a shared style. It may come from anyone, so nothing in it is taken as it is."""
    if not raw.startswith(b'PK'):return from_old(raw)
    wrong=ValueError('This file is not an Agent Scanner style.')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            inside=[i for i in z.infolist() if not i.is_dir()]
            if len(inside)>FILES+2 or sum(i.file_size for i in inside)>2*LARGEST:raise ValueError('This file is too large to be a style.')
            entries={}
            for i in inside:
                # Read no more than the size it was listed with, whatever is really in there.
                with z.open(i) as f:entries[i.filename]=f.read(i.file_size+1)[:i.file_size]
    except (zipfile.BadZipFile,EOFError,OSError,RuntimeError,NotImplementedError):raise wrong from None
    try:
        info=json.loads(entries['style.json'].decode('utf-8-sig'))
        text=entries['style.css'].decode('utf-8-sig').replace('\r\n','\n')
    except (KeyError,ValueError,RecursionError):raise wrong from None
    if not isinstance(info,dict):raise wrong
    if not isinstance(info.get('format'),int) or info['format']>FORMAT:raise ValueError('This style was made with a newer version of Agent Scanner.')
    if len(text)>SHEET:raise ValueError('The stylesheet in this style is too large.')
    style=Style(info['base'] if info.get('base') in BUILT_IN else 'Cover Story',tidy(info.get('name') or '') or 'My style',text,author=tidy(info.get('author') or '',40))
    for file,data in entries.items():
        if file in ('style.json','style.css'):continue
        try:
            if place(file)!=file:continue
        except ValueError:continue
        try:style.add(file,data)
        except (ValueError,OSError,SyntaxError,Image.DecompressionBombError):
            raise ValueError(f'{PurePosixPath(file).name[:40]} in this style could not be read.') from None
    return style

def from_old(raw):
    """A style from 1.0.0, which had only colors and a background picture."""
    if len(raw)>LARGEST:raise ValueError('This file is too large to be a style.')
    try:data=json.loads(raw.decode('utf-8-sig'))
    except (ValueError,RecursionError):raise ValueError('This file is not an Agent Scanner style.') from None
    if not isinstance(data,dict) or not isinstance(data.get('base'),str) or not isinstance(data.get('colors'),dict):
        raise ValueError('This file is not an Agent Scanner style.')
    if not isinstance(data.get('format'),int) or data['format']>1 or data['base'] not in BUILT_IN:
        raise ValueError('This style was made with a newer version of Agent Scanner.')
    text=BUILT_IN[data['base']].css
    for part,where in (('dark',':root'),('light','.light'),('both',':root')):
        given=data['colors'].get(part)
        for key,value in (given if isinstance(given,dict) else {}).items():
            if key in OLD_NAMES and isinstance(value,str) and re.fullmatch('#[0-9a-f]{6}',value.lower()):text=css.put(text,where,OLD_NAMES[key],value.lower())
    style=Style(data['base'],tidy(data.get('name') or '') or 'My style',text)
    if data.get('picture'):
        try:style.add('images/background.jpg',base64.b64decode(data['picture'],validate=True))
        except (ValueError,TypeError,OSError,SyntaxError,Image.DecompressionBombError):raise ValueError('The picture in this style could not be read.') from None
        strength=data.get('strength')
        text=css.put(text,'.window','background','url(images/background.jpg) center / cover, var(--bg)')
        style.css=css.put(text,'.window','--picture-strength',f'{max(5,min(100,strength)) if type(strength) is int else 40}%')
    return style

# Colors

def rgb(color):return tuple(int(color[i:i+2],16) for i in (1,3,5))

def follow(shade,usual,new):
    """Move a shade the way its main color was moved from usual to new."""
    if new==usual:return shade
    h,l,s=colorsys.rgb_to_hls(*(v/255 for v in rgb(shade)))
    h0,l0,s0=colorsys.rgb_to_hls(*(v/255 for v in rgb(usual)))
    h1,l1,s1=colorsys.rgb_to_hls(*(v/255 for v in rgb(new)))
    gap=l-l0
    # On the other side of gray, lighter shades become darker ones, so they still stand out.
    if (l0<.5)!=(l1<.5):gap=-gap
    # So do shades with hardly any room left on their own side.
    if (1-l1 if gap>0 else l1)<abs(gap)/2:gap=-gap
    gray=min(s,s0)<.15
    hue=h1 if gray else (h1+h-h0)%1
    strong=s1 if gray else min(1,s1*min(1.3,s/s0))
    return '#%02x%02x%02x'%tuple(round(255*v) for v in colorsys.hls_to_rgb(hue,max(0,min(1,l1+gap)),strong))

def contrast(a,b):
    """How far apart two colors are, from 1 to 21. Text needs about 3 to be easy to read."""
    def light(color):
        return sum(part*(v/12.92 if v<=.03928 else ((v+.055)/1.055)**2.4) for part,v in zip((.2126,.7152,.0722),(v/255 for v in rgb(color))))
    a,b=sorted((light(a),light(b)),reverse=True)
    return (a+.05)/(b+.05)

# Checks

# Text and the part it is on, to find words that are hard to read.
PAIRS=(('.title','.top'),('.nav a','.nav a'),('.poster h2','.poster .info'),('.poster p','.poster .info'),('.count','.window'),('.headline p','.window'),
       ('.agent .name','.agent'),('.button','.button'),('.start','.start'),('.scan','.scan'),('.scan p','.scan'))

def checks(style,fonts=None):
    """What is wrong or easy to miss in a style, as [(line, text)]. Line 0 is the style as a whole. fonts are the ones on this PC."""
    sheet=style.sheet
    found=[(p.line,p.text) for p in sheet.problems]
    for file,line in sheet.pictures().items():
        # An address on the internet already has a problem of its own.
        if re.fullmatch(r'images/[\w .()-]+',file) and file not in style.files:found.append((line,f'{file} isn’t in this style. Add it under Files.'))
    if fonts is not None:
        mine={font_name(raw).casefold() for file,raw in style.files.items() if file.startswith('fonts/')}
        for where,rule in sheet.entries:
            for item in rule.items:
                if item.name!='font-family':continue
                try:names=css.family(sheet.fill_in(item.value,True))
                except css.Bad:continue
                if not any(n.casefold() in fonts or n.casefold() in mine for n in names):found.append((item.line,f'{names[0]} isn’t on this PC, so another font is used.'))
    for dark,mode in ((True,'dark'),(False,'light')):
        for part,back in PAIRS:
            # The banner has a strip of agents where the title would be.
            if part=='.title' and sheet.look('.top',(),dark).get('--layout')=='banner':continue
            fill=behind(sheet,back,dark)
            ink=sheet.look(part,(),dark).color
            if fill and ink and contrast(css.hexa(ink),fill)<2.6:
                found.append((place_of(sheet,part,dark),f'{part} is hard to read in {mode} mode.'))
        # Cards and the other pages bring most of their own colors, so only text and a background that are both from the stylesheet are compared.
        for p in css.PARTS:
            part=p.selector
            if not css.area(part) or not any(where.part==part for where,_ in sheet.entries):continue
            ink,fill=sheet.look(part,(),dark).color,behind_card(sheet,part,dark)
            if fill and ink and contrast(css.hexa(ink),fill)<2.6:found.append((place_of(sheet,part,dark),f'{part} is hard to read in {mode} mode.'))
    # The same words can be wrong for more than one reason, but say each only once.
    return sorted(dict.fromkeys(found),key=lambda f:f[0])

def behind(sheet,part,dark):
    """The color under a part, or None where there is a picture."""
    while part:
        look=sheet.look(part,(),dark)
        if look.layers:return None
        if look.fill and look.fill[3]>200:return css.hexa(look.fill)
        part=css.PART[part].parent
    return sheet.token('--bg',dark)

def behind_card(sheet,part,dark):
    """The color a stylesheet puts under a part of a card or another page, or None if it leaves that alone."""
    while part:
        look=sheet.look(part,(),dark)
        if look.layers:return None
        if 'fill' in look:return css.hexa(look.fill) if look.fill and look.fill[3]>200 else None
        part=css.PART[part].parent
    return None

def place_of(sheet,part,dark):
    """The line that gives a part its color, or 0."""
    rules=[rule for where,rule in sheet.entries if where.part==part and not where.states and not (where.mode and dark)]
    return next((i.line for rule in reversed(rules) for i in rule.items if i.name=='color'),0)
