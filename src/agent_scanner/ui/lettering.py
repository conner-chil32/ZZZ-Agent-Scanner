"""Process-private typefaces and cassette label."""
import hashlib
import os

from PIL import Image,ImageFont

from agent_scanner.paths import ASSETS, USER_DATA
from agent_scanner.ui import theme

FONT_DIR=ASSETS/'fonts'

# Copies of the fonts that styles bring along. Windows keeps a font's file open, so it must not be the style's own.
CACHE=USER_DATA/'Fonts'
# Goes up when a font is added, so the list of fonts is read again.
added=0
_known=set()

def register():
    # Nothing is using last time's copies yet.
    for path in CACHE.glob('*'):
        try:path.unlink()
        except OSError:continue
    for path in FONT_DIR.glob('*.ttf'):install(path)

def install(path):
    """Make a font available to this app only."""
    if os.name!='nt':return
    import ctypes
    ctypes.windll.gdi32.AddFontResourceExW(str(path),0x10,None)

def register_style(style):
    """Make the fonts in a style available. Only Windows lets an app do this while it runs."""
    global added
    for file,raw in style.files.items():
        if not file.startswith('fonts/'):continue
        name=hashlib.sha256(raw).hexdigest()[:24]
        if name in _known:continue
        _known.add(name)
        try:
            CACHE.mkdir(parents=True,exist_ok=True)
            path=CACHE/(name+file[file.rfind('.'):])
            path.write_bytes(raw)
        except OSError:continue
        install(path)
        added+=1

def sticker(width):
    scale=2
    label=Image.new('RGBA',(320*scale,166*scale))
    pen=theme.Ink(label)
    dark,light,first=(theme.Fixed(theme.token(n)) for n in ('--deck','--label','--first'))
    face=ImageFont.truetype(str(FONT_DIR/'BarlowCondensed_700Bold_Italic.ttf'),88*scale)
    for y,text,ink,base in [(0,'AGENT',light,dark),(82,'SCANNER',dark,first)]:
        pen.rounded_rectangle((0,y*scale,320*scale,(y+84)*scale),radius=6*scale,fill=base)
        pen.text((12*scale,(y+10)*scale),text,fill=ink,font=face,anchor='lt')
    label=label.rotate(4,expand=True,resample=Image.Resampling.BICUBIC)
    return label.resize((width,round(width*label.height/label.width)),Image.Resampling.LANCZOS)
