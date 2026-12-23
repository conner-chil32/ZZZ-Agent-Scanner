"""Save a build card as a picture to share."""
import re
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui.typography import font, M

SCALE=2
FOOTER=30
CREDIT='AGENT SCANNER  •  UNOFFICIAL FAN PROJECT  •  © miHoYo / HoYoverse'
TYPES=[('PNG image','*.png'),('JPEG image','*.jpg *.jpeg')]

def picture(card,background,accent):
    """The card at twice its logical size, with a credit line underneath."""
    w,h=880*SCALE,840*SCALE
    out=Image.new('RGB',(w,h+FOOTER*SCALE),background)
    out.paste(card.resize((w,h),Image.Resampling.LANCZOS))
    ImageDraw.Draw(out).text((w//2,h+FOOTER*SCALE//2),CREDIT,accent,font(M,13*SCALE),anchor='mm')
    return out

def filename(name):
    return (re.sub(r'[<>:"/\\|?*\x00-\x1f]+',' ',ck.display(name)).strip(' .') or 'agent')+' build.png'

def write(image,path):
    path=Path(path)
    if path.suffix.lower() in ('.jpg','.jpeg'):image.save(path,'JPEG',quality=93,subsampling=0)
    elif path.suffix.lower()=='.png':image.save(path,'PNG',optimize=True)
    else:raise ValueError('Use a name ending in .png or .jpg.')

def save(build):
    """Ask where to save, then return the path, or None if nothing was saved."""
    app=build.layout.a
    # Paint first: a running scan can replace the record while the dialog is open.
    image=picture(build.paint(share=True),build.bg,build.ac)
    pictures=Path.home()/'Pictures'
    folder=getattr(app,'card_folder',None) or (pictures if pictures.is_dir() else Path.home())
    path=filedialog.asksaveasfilename(parent=app.root,title='Save build card',initialdir=str(folder),
        initialfile=filename(build.name),defaultextension='.png',filetypes=TYPES)
    if not path:return None
    try:write(image,path)
    except (OSError,ValueError) as e:
        messagebox.showerror('Save build card',f'The picture could not be saved.\n\n{e}',parent=app.root)
        return None
    app.card_folder=Path(path).parent
    return Path(path)
