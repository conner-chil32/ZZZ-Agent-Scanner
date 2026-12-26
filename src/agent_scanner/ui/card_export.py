"""Save a build card as a picture to share."""
import re
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import Image, ImageChops, ImageDraw, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import theme
from agent_scanner.ui.equipment_view import Item
from agent_scanner.ui.formatting import SLOTS, describe
from agent_scanner.ui.typography import font, B, M, F

SCALE=2
PANEL=424
WHITE='#fffaf4'
BLACK='#101013'
FOOTER=30
CREDIT='AGENT SCANNER  •  UNOFFICIAL FAN PROJECT  •  © miHoYo / HoYoverse'
TYPES=[('PNG image','*.png'),('JPEG image','*.jpg *.jpeg')]

def disc_panel(build,wall=None):
    """Every Drive Disc with its main stat and substats, in the card's style."""
    pop,night,ac=build.pop,build.night,build.ac
    muted='#d5c5bd' if pop else '#a0c5dc' if night else '#cac6c3'
    im=Image.new('RGB',(PANEL*SCALE,840*SCALE),build.bg)
    if wall:im.paste(wall.crop((896*SCALE,0,(896+PANEL)*SCALE,840*SCALE)))
    d=theme.Ink(im)
    def box(x,y,w,h,color,r=0,edge=None):
        d.rounded_rectangle((x*SCALE,y*SCALE,(x+w)*SCALE-1,(y+h)*SCALE-1),r*SCALE,color,edge,2*SCALE)
    def text(x,y,value,size,color,face,width,anchor='lm'):
        value=str(value)
        while size>9 and font(face,size*SCALE).getlength(value)>width*SCALE:size-=1
        d.text((x*SCALE,y*SCALE),value,color,font(face,size*SCALE),anchor=anchor)
    right=PANEL-16
    if pop or night:box(0,14,right,1,ac)
    else:box(0,14,right,29,WHITE)
    text(6,29,('TRACK ' if pop else '')+'03 / SUBSTATS',16,ac if pop or night else BLACK,B,right-12)
    for i,key in enumerate(SLOTS):
        disc=Item(build,key)
        saved=(build.record.get('equipment') or {}).get(key) or {}
        y=51+i*130
        box(0,y,right,123,build.panel,14 if pop else 0,ac if pop else None)
        if not pop:box(0,y,4,123,ac)
        cx,cy=43,y+29
        d.ellipse([v*SCALE for v in (cx-23,cy-23,cx+23,cy+23)],BLACK,ac,2*SCALE)
        if disc.icon:
            tile=ImageOps.contain(disc.icon.convert('RGBA'),(42*SCALE,42*SCALE),Image.Resampling.LANCZOS)
            mask=Image.new('L',tile.size)
            ImageDraw.Draw(mask).ellipse((0,0,tile.width-1,tile.height-1),255)
            im.paste(tile,(cx*SCALE-tile.width//2,cy*SCALE-tile.height//2),ImageChops.multiply(tile.getchannel('A'),mask))
        else:text(cx,cy,i+1,18,ac,F,30,'mm')
        text(76,y+18,f'{i+1:02}  {disc.name}',15,WHITE,F,right-76-66)
        if disc.lv is not None:text(right-14,y+18,f'LV {disc.lv}',13,muted,M,50,'rm')
        main=[(s.get('name') or 'Stat',describe('',s)) for s in saved.get('base_stats') or [] if isinstance(s,dict)]
        text(76,y+41,'   '.join(' '.join(s) for s in main),18,ac,B,right-90)
        subs=[(s.get('name') or 'Stat',describe('',s)) for s in saved.get('random_stats') or [] if isinstance(s,dict)]
        width=(right-28)//2
        for j,(name,value) in enumerate(subs[:4]):
            x=14+j%2*(width+4);line=y+73+j//2*30
            box(x,line-13,width-4,26,build.bg,6 if pop else 0)
            text(x+8,line,name,13,muted,F,width-76)
            text(x+width-12,line,value,15,WHITE,M,54,'rm')
        if not subs:text(14,y+88,'No saved substats' if main else 'No saved stats',13,muted,M,right-28)
    return im

def picture(build):
    """The card and disc details at twice their logical size, above a credit line."""
    left=880*SCALE;h=840*SCALE;w=left+(PANEL+16)*SCALE
    out=Image.new('RGB',(w,h+FOOTER*SCALE),build.bg)
    # A custom style's picture runs behind the card and the discs beside it.
    wall=theme.wall((w,h),build.bg)
    if wall:out.paste(wall)
    out.paste(build.paint(share=True).resize((left,h),Image.Resampling.LANCZOS))
    d=theme.Ink(out)
    if build.olive:
        # The strip is part of the same window, so there is no frame around it.
        out.paste(build.disc_strip(PANEL+16),(left,0))
        d.rectangle((0,h,w,h+FOOTER*SCALE),theme.edges(True)[1])
    else:
        out.paste(disc_panel(build,wall),(left+16*SCALE,0))
        d.rectangle((0,0,w-1,h-1),outline=build.ac,width=2*SCALE)
    d.text((w//2,h+FOOTER*SCALE//2),CREDIT,build.ac,font(M,13*SCALE),anchor='mm')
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
    image=picture(build)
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
