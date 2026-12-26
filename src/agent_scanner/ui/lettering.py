"""Process-private typefaces and cassette label."""
import os

from PIL import Image,ImageFont

from agent_scanner.paths import ASSETS
from agent_scanner.ui import theme

FONT_DIR=ASSETS/'fonts'

def register():
    if os.name!='nt':return
    import ctypes
    for path in FONT_DIR.glob('*.ttf'):
        ctypes.windll.gdi32.AddFontResourceExW(str(path),0x10,None)

def sticker(width):
    scale=2
    label=Image.new('RGBA',(320*scale,166*scale))
    pen=theme.Ink(label)
    face=ImageFont.truetype(str(FONT_DIR/'BarlowCondensed_700Bold_Italic.ttf'),88*scale)
    for y,text,ink,base in [(0,'AGENT','#fff1ce','#101012'),(82,'SCANNER','#101012','#ffac49')]:
        pen.rounded_rectangle((0,y*scale,320*scale,(y+84)*scale),radius=6*scale,fill=base)
        pen.text((12*scale,(y+10)*scale),text,fill=ink,font=face,anchor='lt')
    label=label.rotate(4,expand=True,resample=Image.Resampling.BICUBIC)
    return label.resize((width,round(width*label.height/label.width)),Image.Resampling.LANCZOS)
