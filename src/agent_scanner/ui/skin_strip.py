"""The column of outfits over the portrait on a build."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from agent_scanner.gamedata import character_keys as ck, skin_catalog
from agent_scanner.ui import portraits

GAP=7
TALL=64
WORDS={'owned':'OWNED','locked':'LOCKED',None:'NOT IN THIS SCAN'}

@lru_cache(32)
def art(path):return portraits.load(path)

def crop(image,size):
    """Head and shoulders, where outfits differ most, centered on the body instead of on wings or a weapon."""
    image=image.convert('RGBA')
    # Only for skins without a face picture.
    tall=image.height*.36
    # The body fills the upper half around one column more than anything else.
    top=image.getchannel('A').crop((0,0,image.width,max(1,image.height//2)))
    weights=list(top.resize((48,1),Image.Resampling.BOX).getdata())
    middle=sum((i+.5)*v**3 for i,v in enumerate(weights))/max(1,sum(v**3 for v in weights))/48
    wide=min(image.width,tall*size[0]/size[1])
    left=max(0,min(image.width-wide,middle*image.width-wide/2))
    return ImageOps.fit(image.crop((round(left),0,round(left+wide),round(tall))),size,Image.Resampling.LANCZOS,centering=(.5,0))

def tile(image,state,picked,size,edge,back,radius=0,face=None):
    """One outfit at its final size. Skins that are not owned are dimmed, and locked ones have a padlock."""
    w,h=size
    im=Image.new('RGBA',size,back)
    if face is not None:
        im.alpha_composite(ImageOps.fit(face.convert('RGBA'),size,Image.Resampling.LANCZOS,centering=(.5,0)))
    elif image is not None:
        im.alpha_composite(crop(image,size))
    if state!='owned':
        im=ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(.25)).enhance(.45)
    d=ImageDraw.Draw(im)
    if state=='locked':
        u=w/14
        x,y=w/2,h/2
        d.arc((x-1.7*u,y-3.6*u,x+1.7*u,y+.4*u),180,360,'#fffaf4',max(1,round(.8*u)))
        d.rounded_rectangle((x-2.5*u,y-1.5*u,x+2.5*u,y+2.3*u),.5*u,'#fffaf4')
    line=max(1,round(w*(.055 if picked else .02)))
    d.rounded_rectangle((0,0,w-1,h-1),radius,None,edge if picked else '#8b8b90',line)
    if radius:
        mask=Image.new('L',size)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),radius,255)
        im.putalpha(mask)
    return im

class SkinStrip:
    """Outfits for Build. The one picked replaces the portrait until the build closes."""

    def outfits_changed(self):
        """Match the record's skins to their artwork. Keeps the picked skin if it is still there."""
        self.outfits=skin_catalog.outfits(ck.key(self.name),self.record.get('skins'))
        if not any(name==self.skin for name,_,_ in self.outfits):self.skin=self.outfits[0][0]
        self.figure=self.outfit_art(self.skin)

    def outfit_art(self,wanted):
        path=next(path for name,_,path in self.outfits if name==wanted)
        # Without artwork of its own, a skin keeps the usual portrait.
        return (art(path) if path not in ('default',None) else None) or self.portrait

    def wear(self,index):
        self.skin=self.outfits[index][0]
        self.figure=self.outfit_art(self.skin)
        if not self.olive:self.card=self.paint()
        self.resize()

    def skin_caption(self):
        """The picked outfit's name, and whether it is owned."""
        name,state,path=next(o for o in self.outfits if o[0]==self.skin)
        return name,WORDS[state]+('' if path else '  •  NO PICTURE')

    def skin_tiles(self,x,y,room):
        """[(index, x, y, width, height)] that fit in the room. Empty when there is only the default."""
        count=len(self.outfits)
        if count<2:return []
        tall=min(TALL,(room+GAP)/count-GAP)
        wide=tall*.94
        return [(i,x,y+i*(tall+GAP),wide,tall) for i in range(count)]

    def draw_tiles(self,im,scale,x,y,room,edge,back,radius=0):
        """Paint the tiles on a card. Returns the spots that can be clicked."""
        spots=[]
        for i,a,b,w,h in self.skin_tiles(x,y,room):
            name,state,path=self.outfits[i]
            image=self.portrait if path=='default' else art(path) if path else None
            face=self.records.assets.source(self.name) if path=='default' else art(skin_catalog.icon(path)) if path else None
            piece=tile(image,state,name==self.skin,(round(w*scale),round(h*scale)),edge,back,round(radius*scale),face)
            im.paste(piece,(round(a*scale),round(b*scale)),piece)
            spots.append((a,b,w,h,('skin',i)))
        return spots
