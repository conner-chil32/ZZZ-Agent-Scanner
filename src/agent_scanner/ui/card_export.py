"""Save a build card as a picture to share."""
import re
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import share_card, theme
from agent_scanner.ui.share_card import SCALE
from agent_scanner.ui.typography import font, M

FOOTER=30
CREDIT='AGENT SCANNER  •  UNOFFICIAL FAN PROJECT  •  © miHoYo / HoYoverse'
TYPES=[('PNG image','*.png'),('JPEG image','*.jpg *.jpeg')]

def picture(build,layout='landscape'):
    """The build at twice its logical size, above a credit line."""
    card=share_card.LAYOUTS[layout](build)
    w,h=card.size
    parts=build.drawn
    out=Image.new('RGB',(w,h+FOOTER*SCALE),build.bg)
    out.paste(card)
    d=theme.Ink(out)
    # The credit goes below the card, so the same parts carry on there.
    parts.im,parts.z,parts.size=out,SCALE,(w/SCALE,h/SCALE+FOOTER)
    window=parts.look('').fill
    back=theme.edges(True)[1] if build.olive else theme.solid(window,build.bg) if window else build.bg
    x,y,wide,tall=0,h/SCALE,w/SCALE,FOOTER
    parts.box('.credit',x,y,wide,tall,lambda:d.rectangle((0,h,w,h+FOOTER*SCALE),back),back)
    _,size,color,face=parts.words('.credit',CREDIT,13,build.ac,M)
    # It has to fit, whatever font it is in.
    while size>8 and font(face,size*SCALE).getlength(CREDIT)>w-20:size-=1
    d.text((w//2,h+FOOTER*SCALE//2),CREDIT,color,font(face,size*SCALE),anchor='mm')
    return out

def filename(name,layout='landscape'):
    # The two layouts of one build should not replace each other.
    return (re.sub(r'[<>:"/\\|?*\x00-\x1f]+',' ',ck.display(name)).strip(' .') or 'agent')+(' build portrait.png' if layout=='portrait' else ' build.png')

def write(image,path):
    path=Path(path)
    if path.suffix.lower() in ('.jpg','.jpeg'):image.save(path,'JPEG',quality=93,subsampling=0)
    elif path.suffix.lower()=='.png':image.save(path,'PNG',optimize=True)
    else:raise ValueError('Use a name ending in .png or .jpg.')

def save(build,layout='landscape'):
    """Ask where to save, then return the path, or None if nothing was saved."""
    app=build.layout.a
    # Paint first: a running scan can replace the record while the dialog is open.
    image=picture(build,layout)
    pictures=Path.home()/'Pictures'
    folder=getattr(app,'card_folder',None) or (pictures if pictures.is_dir() else Path.home())
    path=filedialog.asksaveasfilename(parent=app.root,title='Save build card',initialdir=str(folder),
        initialfile=filename(build.name,layout),defaultextension='.png',filetypes=TYPES)
    if not path:return None
    try:write(image,path)
    except (OSError,ValueError) as e:
        messagebox.showerror('Save build card',f'The picture could not be saved.\n\n{e}',parent=app.root)
        return None
    app.card_folder=Path(path).parent
    return Path(path)
