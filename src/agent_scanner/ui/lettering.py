"""Process-private typefaces and cassette label."""
import hashlib
import os
from functools import lru_cache, partial
from io import BytesIO

from PIL import Image,ImageFont

from agent_scanner.paths import ASSETS, USER_DATA
from agent_scanner.ui import styles, theme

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

# Fonts for pictures. Tk finds a font by its name, but Pillow needs the file.

BUNDLED={('montserrat',False):'Montserrat_700Bold',('montserrat',True):'Montserrat_700Bold_Italic',('barlow condensed',False):'BarlowCondensed_700Bold',
         ('barlow condensed',True):'BarlowCondensed_700Bold_Italic',('dm mono',False):'DMMono_400Regular',('cinzel',False):'Cinzel_700Bold',
         ('cinzel decorative black',False):'CinzelDecorative_900Black',('zen dots',False):'ZenDots_400Regular',
         ('saira semibold',False):'Saira_600SemiBold',('saira medium',False):'Saira_500Medium'}

@lru_cache(64)
def on_this_pc(name,bold,italic=False):
    """The file of an installed font, or None. Windows keeps the list in the registry."""
    if os.name!='nt':return None
    import winreg
    folder=os.path.join(os.environ.get('WINDIR',r'C:\Windows'),'Fonts')
    wanted=[name+' bold',name] if bold else [name,name+' regular']
    if italic:wanted=[name+' bold italic',name+' italic',*wanted] if bold else [name+' italic',*wanted]
    for root in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root,r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts') as key:
                found={winreg.EnumValue(key,i)[0].partition(' (')[0].casefold():winreg.EnumValue(key,i)[1] for i in range(winreg.QueryInfoKey(key)[1])}
        except OSError:continue
        for title in wanted:
            if title in found:return os.path.join(folder,found[title])
    return None

def file_for(look):
    """Where the font of a part is: a path, or the bytes of one the style brought along."""
    for name in look.font_family or ():
        name=name.casefold()
        mine=next((raw for file,raw in theme.style.files.items() if file.startswith('fonts/') and styles.font_name(raw).casefold()==name),None)
        if mine:return mine
        file=BUNDLED.get((name,bool(look.font_style))) or BUNDLED.get((name,False))
        if file:return str(FONT_DIR/(file+'.ttf'))
        file=on_this_pc(name,bool(look.font_weight),bool(look.font_style))
        if file:return file
    return str(FONT_DIR/'Montserrat_700Bold.ttf')

@lru_cache(64)
def typeface(file):
    """A function that gives the font at a size."""
    return partial(sized,file)

def face_of(look):return typeface(file_for(look))

@lru_cache(200)
def sized(file,size):
    size=max(4,round(size))
    try:return ImageFont.truetype(BytesIO(file) if isinstance(file,bytes) else file,size)
    except OSError:return ImageFont.truetype(str(FONT_DIR/'Montserrat_700Bold.ttf'),size)
