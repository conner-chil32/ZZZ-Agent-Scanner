"""Local portrait overrides and cached high resolution crops."""
import hashlib
from functools import lru_cache
from pathlib import Path

from PIL import Image,ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import ASSETS, USER_DATA

BUNDLED=ASSETS/'agents'
DEFAULT=ASSETS/'portraits'
def slug(name):
    return ''.join(ch for ch in name.casefold() if ch.isalnum())

def catalog(folder):
    icons,figures={},{}
    try:
        for p in sorted(folder.rglob('*'),key=lambda p:(len(p.stem),str(p))):
            if p.suffix.lower() not in ('.jpg','.jpeg','.webp','.png','.bmp'):continue
            stem=p.stem.casefold()
            if stem.startswith(('mindscape_', 'signal_search_')):continue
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

def load(path, *, original=False):
    try:
        with Image.open(path) as im:
            if im.width*im.height>40000000:return
            if not original:im.thumbnail((800,800),Image.Resampling.LANCZOS)
            im=ImageOps.exif_transpose(im).convert('RGBA')
            if not im.getbbox():return None
            im=im.crop(im.getbbox())
            if path in ICON_CENTER:im.info['agent_focus']=ICON_CENTER[path]
            return im
    except (OSError,ValueError,Image.DecompressionBombError):return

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
    def __init__(self,tree):
        self.tree=tree
        self.folder=DEFAULT
        self.files={}
        self.figures={}
        self.sources={}
        self.custom=set()

    def refresh(self,folder):
        self.folder=Path(folder)
        self.files,self.figures=catalog(self.folder)
        self.figure.cache_clear()
        self.sources.clear()
        self.custom.clear()
        self.tree.photos.clear()
        for group,name in self.tree.cache:
            if group=='characters':self.tree.decorate(name)

    @lru_cache(maxsize=4)
    def figure(self,name):
        key=slug(ck.key(name))
        for path in (self.figures.get(key),FIGURES.get(key)):
            if path:
                im=load(path)
                if im is not None:return im

    def source(self,name,scan=None):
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
