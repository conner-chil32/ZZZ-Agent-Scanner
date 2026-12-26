"""Custom styles: one of the built-in styles with colors and a background picture of the user's own."""
import base64
import colorsys
import json
import re
import secrets
from io import BytesIO

from PIL import Image, ImageOps

from agent_scanner.paths import USER_DATA

FOLDER=USER_DATA/'Styles'
# The same file is used to keep a style and to share it.
SUFFIX='.agentstyle'
FORMAT=1
LONGEST=24
LARGEST=16_000_000
PIXELS=60_000_000
HEX=re.compile('#[0-9a-f]{6}')

# Colors that differ between dark and light mode, in the order of a palette in theme.DESIGNS.
PALETTE=(('bg','Background'),('card','Panels'),('fg','Text'),('muted','Quiet text'),('line','Lines and buttons'),('accent','Accent'))

# A style's own colors, the same in both modes: key, name, usual color, and the shades that follow it.
OWN={
    'Cover Story':(
        ('main','Cover color','#c51c33','#d71a39 #da1b36 #dc1936 #ed2242 #ff364b #ff5263'),
        ('dark','Dark blocks and builds','#19181c','#101012 #101013 #111113 #151516 #19191d #27272a #2c2d32 #0c0c0f #0e0e11 #19191c #493c3b #4a3d3c #48484b #494950'),
        ('paper','Paper','#e7dfcf','#eee8dc #f4eee2 #fffaf4 #fffaf1 #fff6e6')),
    'Random Play':(
        ('deck','Tape deck and builds','#101012','#101013 #211e25 #242024 #393338 #38323b #39333c #19171b #19171a #19151a #2b272c #241d23 #494249 #514948 #4a4048 #302e33 #211f22 #655863 #625660'),
        ('label','Tape labels','#fff1ce','#fff0cd #fff0ce #fff1cf #fff2d2 #fff3d8 #e9daba #e2d3ac #cbbfa3 #cdb98a #cbb78d #f7e6ba #bfa877'),
        ('first','First stripe','#ffac49','#fbc25e #fd784e #a8641c #bd6923'),
        ('second','Second stripe','#ffadca','#d95f92'),
        ('shelf','Shelf','#8a5a2b','#c98a3c')),
    'Night Signal':(
        ('glow','Glow on builds','#68ceff','#68eeff'),
        ('screen','Builds','#12365c','#245477 #061624 #0b243c #133655 #2b5878 #071423 #102539 #071a2b #254b69 #102d45 #051421 #123149 #0b2337 #295174 #061423 #102e44 #16364b')),
    'Olive Drab':(),
}

class Style:
    def __init__(self,base,name,colors=None,picture=None,strength=40,id=''):
        self.id=id or secrets.token_hex(6)
        self.base=base
        self.name=name
        # {'dark': {key: color}, 'light': {…}, 'both': {…}}. Only colors that were changed.
        self.colors={part:dict((colors or {}).get(part,{})) for part in ('dark','light','both')}
        # JPEG bytes, or None. Strength is how much of the picture shows, from 5 to 100.
        self.picture=picture
        self.strength=strength
        self.opened=None

    def image(self):
        if self.opened is None and self.picture:
            with Image.open(BytesIO(self.picture)) as im:self.opened=im.convert('RGB')
        return self.opened

    def set_picture(self,raw):
        """Use a picture file's bytes, or None for no picture."""
        self.picture=shrink(raw) if raw else None
        self.opened=None

    def data(self):
        return dict(format=FORMAT,name=self.name,base=self.base,colors=self.colors,strength=self.strength,
                    picture=base64.b64encode(self.picture).decode('ascii') if self.picture else None)

    def restore(self,data):
        """Go back to what data() returned earlier."""
        self.name=data['name']
        self.colors={part:dict(values) for part,values in data['colors'].items()}
        self.strength=data['strength']
        self.picture=base64.b64decode(data['picture']) if data['picture'] else None
        self.opened=None

library={}

def shrink(raw):
    """A picture as a JPEG of a sensible size, without its location or other hidden details."""
    with Image.open(BytesIO(raw)) as im:
        if im.width*im.height>PIXELS:raise ValueError('This picture is too large.')
        im.draft('RGB',(2560,2560))
        im=ImageOps.exif_transpose(im).convert('RGBA')
    im.thumbnail((2560,2560),Image.Resampling.LANCZOS)
    # A new image, so nothing but the pixels is kept.
    flat=Image.new('RGB',im.size)
    flat.paste(im,(0,0),im)
    out=BytesIO()
    flat.save(out,'JPEG',quality=88)
    return out.getvalue()

def tidy(name):
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in str(name)).split())[:LONGEST].strip()

def free_name(name,skip=None):
    """The name, with a number after it if another style already has it."""
    taken={s.name.casefold() for s in library.values() if s is not skip}|{b.casefold() for b in OWN}
    name=tidy(name) or 'My style'
    new,n=name,2
    while new.casefold() in taken:
        end=f' {n}'
        new,n=name[:LONGEST-len(end)].rstrip()+end,n+1
    return new

def parse(raw,id=''):
    """Read a style file. It may come from anyone, so nothing in it is taken as it is."""
    if len(raw)>LARGEST:raise ValueError('This file is too large to be a style.')
    try:data=json.loads(raw.decode('utf-8-sig'))
    except (ValueError,RecursionError):raise ValueError('This file is not an Agent Scanner style.') from None
    if not isinstance(data,dict) or not isinstance(data.get('base'),str) or not isinstance(data.get('colors'),dict):
        raise ValueError('This file is not an Agent Scanner style.')
    if not isinstance(data.get('format'),int) or data['format']>FORMAT or data['base'] not in OWN:
        raise ValueError('This style was made with a newer version of Agent Scanner.')
    base=data['base']
    colors={}
    for part,keys in (('dark',[k for k,_ in PALETTE]),('light',[k for k,_ in PALETTE]),('both',[o[0] for o in OWN[base]])):
        given=data['colors'].get(part)
        given=given if isinstance(given,dict) else {}
        colors[part]={k:given[k].lower() for k in keys if isinstance(given.get(k),str) and HEX.fullmatch(given[k].lower())}
    strength=data.get('strength')
    style=Style(base,tidy(data.get('name') or '') or 'My style',colors,None,max(5,min(100,strength)) if type(strength) is int else 40,id)
    if data.get('picture'):
        try:
            picture=base64.b64decode(data['picture'],validate=True)
            # Our own files were already checked when they were saved.
            if id:style.picture=picture;style.image()
            else:style.set_picture(picture)
        except (ValueError,TypeError,OSError,SyntaxError,Image.DecompressionBombError):
            if not id:raise ValueError('The picture in this style could not be read.') from None
            style.picture=None
    return style

def write(path,style):
    path.parent.mkdir(parents=True,exist_ok=True)
    part=path.with_name(path.name+'.part')
    part.write_text(json.dumps(style.data(),ensure_ascii=False),encoding='utf8')
    part.replace(path)

def location(style):return FOLDER/(style.id+SUFFIX)

def files():
    return [p for p in FOLDER.glob('*'+SUFFIX) if re.fullmatch('[0-9a-f]{12}',p.stem)]

def load():
    """Read the saved styles. One that cannot be read is left out, and its file is left alone."""
    library.clear()
    found=[]
    for path in files():
        try:found.append(parse(path.read_bytes(),path.stem))
        except (OSError,ValueError):continue
    for style in sorted(found,key=lambda s:(s.name.casefold(),s.id)):library[style.id]=style

def add(style):
    style.name=free_name(style.name,style)
    write(location(style),style)
    library[style.id]=style
    return style

def copy(key):
    """A new style that starts out looking like another one. Not saved yet."""
    old=library.get(key)
    if not old:return Style(key,free_name('My '+key))
    return Style(old.base,free_name(old.name),old.colors,old.picture,old.strength)

def delete(style):
    location(style).unlink(missing_ok=True)
    library.pop(style.id,None)

def read(path):
    """A style from a file someone shared. Not saved yet."""
    if path.stat().st_size>LARGEST:raise ValueError('This file is too large to be a style.')
    return parse(path.read_bytes())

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
