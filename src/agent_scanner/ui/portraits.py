"""Portraits, the art chosen for each agent, and cached high resolution crops."""
import hashlib
from functools import lru_cache
from pathlib import Path

from PIL import Image,ImageOps

from agent_scanner.gamedata import agent_catalog, character_keys as ck, skin_catalog
from agent_scanner.paths import ASSETS, USER_DATA

BUNDLED=ASSETS/'agents'
# The look that stands for a picture of the user's own. No skin has this name.
OWN='*own'
DEFAULT=ASSETS/'portraits'
def slug(name):
    return ''.join(ch for ch in name.casefold() if ch.isalnum())

def catalog(folder):
    icons,figures={},{}
    try:
        for p in sorted(folder.rglob('*'),key=lambda p:(len(p.stem),str(p))):
            if p.suffix.lower() not in ('.jpg','.jpeg','.webp','.png','.bmp'):continue
            stem=p.stem.casefold()
            if stem.startswith(('mindscape_', 'signal_search_', 'skin_')):continue
            if stem.startswith('agent_') and stem.endswith(('_icon','_portrait')):
                # The parent uses the scanner key, even for agents with longer official names.
                key=slug(ck.key(p.parent.name))
                (figures if stem.endswith('_portrait') else icons).setdefault(key,p)
                continue
            name=p.parent.name if stem in ('avatar','portrait','icon','head') else p.stem
            icons.setdefault(slug(ck.key(name)),p)
    except OSError:pass
    return icons,figures

ICONS,FIGURES=catalog(BUNDLED)

# Vertical centering for the wide dashboard strips, keyed to the supplied icons.
FOCUS={name:ratio for ratio,names in (
    (.28,'anton burnice cissia dialyn evelyn harumasa hugo lycaon manato nangong_yu pan_yinhu remielle severian ye_shunguang'),
    (.34,'astra_yao billy claret ellen jane_doe ju_fufu kafka koleda lucia orphie_&_magus phoenix piper pyrois rina roxy seed soldier_0_-_anby starlight_-_billy sunbringer sunna yidhari zhu_yuan'),
    (.46,'anby corin promeia sigrid soldier_11'),
    (.54,'banyue ben_bigger soukaku trigger zhao')
) for name in names.split()}
FOCUS.update({'ben_bigger':.32,'banyue':.35,'trigger':.32,'sigrid':.36,'lighter':.32,'promeia':.53,'lucy':.33,'pulchra':.34,'zhao':.64})
ICON_CENTER={path:FOCUS.get(k,.405) for k in ck.KNOWN if (path:=ICONS.get(slug(k)))}

# How large pictures are kept. Figures may fill the whole window.
SMALL,LARGE=800,1600

def load(path, *, original=False, limit=SMALL):
    try:
        with Image.open(path) as im:
            if im.width*im.height>40000000:return
            if not original:im.thumbnail((limit,limit),Image.Resampling.LANCZOS)
            im=ImageOps.exif_transpose(im).convert('RGBA')
            if not im.getbbox():return None
            im=im.crop(im.getbbox())
            if path in ICON_CENTER:im.info['agent_focus']=ICON_CENTER[path]
            return im
    except (OSError,ValueError,Image.DecompressionBombError):return

@lru_cache(4)
def mindscape(name,full=False):
    """An agent's Mindscape art. The full art is for all six unlocked, and falls back to the partial art."""
    path=FIGURES.get(slug(ck.key(name)))
    for part in ('Full','Partial')[0 if full else 1:]:
        art=load(path.parent/f'Mindscape_{part}.webp',original=True) if path else None
        if art is not None:return art

@lru_cache(32)
def skin(path):return load(path)

def own_path(name):
    """The copy of the user's own picture for an agent. Kept so that moving the original does not lose it."""
    return USER_DATA/'Art'/(hashlib.sha256(ck.key(name).encode()).hexdigest()+'.png')

def save_own(name,source):
    with Image.open(source) as im:
        if im.width*im.height>80000000:raise ValueError('Picture too large')
        im=ImageOps.exif_transpose(im).convert('RGBA')
    if not im.getbbox():raise ValueError('Empty picture')
    im.thumbnail((1600,1600),Image.Resampling.LANCZOS)
    path=own_path(name)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.part')
    im.save(tmp,'PNG',compress_level=4)
    tmp.replace(path)

def head(image):
    """Head and shoulders of a standing figure, or the whole picture if it is not one."""
    alpha=image.getchannel('A')
    if image.height<image.width*1.25 or alpha.resize((16,16)).getextrema()[0]>200:return image
    # The body fills the upper half around one column more than anything else.
    weights=list(alpha.crop((0,0,image.width,max(1,image.height//2))).resize((48,1),Image.Resampling.BOX).getdata())
    middle=sum((i+.5)*v**3 for i,v in enumerate(weights))/max(1,sum(v**3 for v in weights))/48*image.width
    tall=round(image.height*.36)
    wide=min(image.width,round(tall*.92))
    left=round(max(0,min(image.width-wide,middle-wide/2)))
    return image.crop((left,0,left+wide,tall))

def center(im):
    return (.5,im.info.get('agent_focus',.25 if im.width<=im.height else .42))

def fit(im,size):
    return ImageOps.fit(im,size,method=Image.Resampling.LANCZOS,centering=center(im))

def portrait_path(name):
    return USER_DATA/'Portraits'/(hashlib.sha256(name.encode()).hexdigest()+'.png')

def portrait(image,position):
    # Use the large portrait from the existing agent capture at native resolution.
    return image.crop(tuple(round(v*scale) for v,scale in zip(
        (78,245,941,729),(image.width/1576,image.height/1846)*2))).convert('RGB')

class Store:
    def __init__(self):
        self.folder=DEFAULT
        self.files={}
        self.figures={}
        self.sources={}
        self.custom=set()
        # {agent key: skin name or OWN}. Saved with the app's settings.
        self.looks={}
        self.arts={}

    def set_looks(self,looks):
        self.looks={k:v for k,v in looks.items() if isinstance(k,str) and isinstance(v,str)} if isinstance(looks,dict) else {}
        self.arts.clear()

    def set_look(self,name,look):
        key=ck.key(name)
        if look:self.looks[key]=look
        else:self.looks.pop(key,None)
        self.arts.pop(key,None)

    def look(self,name):
        """The skin chosen for an agent, OWN, or None for the usual art. Ignores one whose picture is gone."""
        return self.looks.get(ck.key(name)) if self.art(name) else None

    def art(self,name):
        """(figure, face) of the chosen look, or None."""
        key=ck.key(name)
        look=self.looks.get(key)
        if not look:return None
        if key not in self.arts:
            path=own_path(name) if look==OWN else skin_catalog.INDEX.get(key,{}).get(look)
            figure=load(path,limit=LARGE) if path else None
            face=load(skin_catalog.icon(path)) if figure is not None and look!=OWN else None
            if face is not None:face.info['agent_focus']=.45
            self.arts[key]=(figure,face or head(figure)) if figure is not None else None
        return self.arts[key]

    def refresh(self,folder):
        self.folder=Path(folder)
        self.files,self.figures=catalog(self.folder)
        self.usual_figure.cache_clear()
        self.opened.cache_clear()
        self.sources.clear()
        self.custom.clear()

    def figure(self,name):
        """The full picture to show for an agent."""
        art=self.art(name)
        return art[0] if art else self.usual_figure(name)

    @lru_cache(maxsize=2)
    def opened(self,path):return load(path,original=True)

    def large(self,name):
        """The same picture at its full size, and the name of its file without the folders above the agent's."""
        key=ck.key(name)
        if self.art(name):
            look=self.looks[key]
            if look==OWN:return self.opened(own_path(name)),''
            path=skin_catalog.INDEX[key][look]
            return self.opened(path),f'{key}/{path.stem}'
        for path in (self.figures.get(slug(key)),FIGURES.get(slug(key))):
            im=self.opened(path) if path else None
            # Only the app's own art is known well enough to have a name.
            if im is not None:return im,key if path==FIGURES.get(slug(key)) else ''
        return None,''

    def source(self,name,scan=None):
        """The small picture to show for an agent. A scan can hand over the one it just captured."""
        usual=self.usual_source(name,scan)
        art=self.art(name)
        return art[1] if art else usual

    @lru_cache(maxsize=4)
    def usual_figure(self,name):
        key=slug(ck.key(name))
        for path in (self.figures.get(key),FIGURES.get(key)):
            if path:
                im=load(path,limit=LARGE)
                if im is not None:return im

    def usual_source(self,name,scan=None):
        if name not in self.sources:
            path=self.files.get(slug(ck.key(name)))
            source=load(path) if path else None
            if source is None:
                key=slug(ck.key(name))
                if key in ICONS:source=load(ICONS[key])
            if source is not None:self.custom.add(name)
            self.sources[name]=source if source is not None else load(portrait_path(name))
        if scan is not None and name not in self.custom:self.sources[name]=scan
        return self.sources[name]

def standing(image):
    """Whether a picture is a figure on nothing, and not one with a background."""
    return image.getchannel('A').resize((16,16)).getextrema()[0]<=200

# Art this much wider than it is tall has wings. Fitting those in would leave the agent tiny.
WINGS=1.2
def winged(image):return image.width>image.height*WINGS

def _spot(image):
    small=image.getchannel('A').resize((96,max(12,round(96*image.height/image.width))))
    wide,tall=small.size
    rows=[list(small.crop((0,y,wide,y+1)).getdata()) for y in range(tall)]
    weights=[(sum(rows[y][x] for y in range(tall//2))/tall)**3 for x in range(wide)]
    middle=sum((x+.5)*v for x,v in enumerate(weights))/max(1,sum(weights))
    near=range(max(0,int(middle)-7),min(wide,int(middle)+8))
    # The head starts where the middle of the figure does.
    top=next((y for y in range(tall-4) if min(sum(rows[y+i][x] for x in near)/len(near) for i in range(4))>140),0)
    return middle/wide,min(.4,(top+9)/tall)

def spot(store,name,image):
    """The middle of an agent's head, as shares of a picture's width and height."""
    if not standing(image):return .5,.3
    key=ck.key(name)
    # Known for the app's own portraits and a few skins, and worked out for the rest and anyone's own pictures.
    look=store.look(name)
    if look:key+='/'+look
    if key in agent_catalog.HEADS and (look or slug(key) not in store.figures):return agent_catalog.HEADS[key]
    if 'head' not in image.info:image.info['head']=_spot(image)
    return image.info['head']
