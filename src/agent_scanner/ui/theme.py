"""Dashboard styles and their palettes, and the colors of the custom style in use."""
import re
from contextlib import contextmanager
from functools import lru_cache

from PIL import Image, ImageDraw, ImageOps

from agent_scanner.ui import screens, styles

# Artwork name, heading font, dark and light palettes.
DESIGNS={
    'Cover Story':('soldier',('Impact',18),
        ('#201e1e','#302c2c','#fff6e6','#d3c3b8','#493c3b','#ff8478'),
        ('#efece1','#fffcf3','#181719','#594e49','#dbd2c5','#b51c2b')),
    'Random Play':('pop',('Arial Black',15,'italic'),
        ('#211f22','#302e33','#fff1ce','#dbcaba','#4a4048','#ffac49'),
        ('#fff0d2','#fffbf2','#211f22','#624935','#ebd1ac','#933c00')),
    'Night Signal':('night',('Consolas',17,'bold'),
        ('#091418','#102329','#edfffd','#a6c4ca','#25464e','#70f8eb'),
        ('#e3f2f2','#f8ffff','#112830','#375b64','#bdd9db','#00665e')),
    'Olive Drab':('list',('Tahoma',15),
        ('#4c5844','#3e4637','#f4f7ef','#c3cbb8','#62705a','#dccb5c'),
        ('#c9d1bf','#e2e8da','#1f251a','#465040','#a9b59c','#5f5300'))
}

DEFAULT='Cover Story'

def every():
    """Every style to choose from, as (key, name)."""
    return [(name,name) for name in DESIGNS]+[(style.id,style.name) for style in styles.library.values()]

# Olive Drab's raised boxes, as lit and shaded edges, for dark mode on and off.
EDGES={True:('#8b957f','#282e22'),False:('#f6f8f2','#78846c')}

# The custom style in use, or None. The drawing code keeps its usual colors, and tint() swaps them on the way out.
active=None
# Goes up with every change, so pictures drawn in the old colors are not reused.
version=0
_shades={}

class Fixed(str):
    """A color that is already final. The user may pick one that a style also uses for something else."""

def use(style):
    global active,version
    active=style
    version+=1
    _shades.clear()
    if style:
        for key,_,usual,others in styles.OWN[style.base]:
            new=style.colors['both'].get(key,usual)
            if new!=usual:_shades.update({c:Fixed(styles.follow(c,usual,new)) for c in (usual,*others.split())})
    wall.cache_clear()

@contextmanager
def using(style):
    """Draw something in another style, such as its picture in Settings."""
    global active,_shades
    before=active,_shades,version
    _shades={}
    use(style)
    try:yield
    finally:_restore(*before)

def _restore(style,shades,number):
    global active,_shades,version
    active,_shades,version=style,shades,number
    wall.cache_clear()

def tint(color):
    """What the style in use shows for one of the built-in colors."""
    return color if not _shades or type(color) is not str else _shades.get(color,color)

def palette(design,dark):
    """Background, panels, text, quiet text, lines and accent."""
    colors=DESIGNS[design][2 if dark else 3]
    if not active:return colors
    own=active.colors['dark' if dark else 'light']
    return tuple(Fixed(own.get(key,color)) for (key,_),color in zip(styles.PALETTE,colors))

def edges(dark):
    """The lit and shaded edges of a raised box in Olive Drab."""
    pair=EDGES[bool(dark)]
    if not active:return pair
    usual=DESIGNS['Olive Drab'][2 if dark else 3][0]
    return tuple(Fixed(styles.follow(c,usual,active.colors['dark' if dark else 'light'].get('bg',usual))) for c in pair)

def readable(color,back):
    """The color, or black or white when it could not be read on top of back. Built-in styles are left alone."""
    if not active or not re.fullmatch('#[0-9a-fA-F]{6}',color or '') or not re.fullmatch('#[0-9a-fA-F]{6}',back or ''):return color
    if styles.contrast(color,back)>=2.6:return color
    return Fixed(max(('#ffffff','#101012'),key=lambda c:styles.contrast(c,back)))

def ink_for(colors,dark):
    """Text on top of the accent."""
    return readable(colors[0] if dark else '#ffffff',colors[5])

class Ink(ImageDraw.ImageDraw):
    """A Pillow pen that draws in the colors of the style in use."""
    def __init__(self,im):
        super().__init__(im)
        self.page=im

    def line(self,xy,fill=None,*rest,**more):super().line(xy,tint(fill),*rest,**more)
    def polygon(self,xy,fill=None,outline=None,*rest,**more):super().polygon(xy,tint(fill),tint(outline),*rest,**more)
    def rectangle(self,xy,fill=None,outline=None,*rest,**more):super().rectangle(xy,tint(fill),tint(outline),*rest,**more)
    def ellipse(self,xy,fill=None,outline=None,*rest,**more):super().ellipse(xy,tint(fill),tint(outline),*rest,**more)
    def arc(self,xy,start,end,fill=None,*rest,**more):super().arc(xy,start,end,tint(fill),*rest,**more)
    def rounded_rectangle(self,xy,radius=0,fill=None,outline=None,*rest,**more):
        super().rounded_rectangle(xy,radius,tint(fill),tint(outline),*rest,**more)

    def text(self,xy,text,fill=None,font=None,anchor=None,*rest,**more):
        fill=tint(fill)
        if 'stroke_fill' in more:more['stroke_fill']=tint(more['stroke_fill'])
        # An outline keeps text readable by itself.
        if active and text and not more.get('stroke_width') and isinstance(fill,str):fill=readable(fill,self.under(xy,text,font,anchor))
        super().text(xy,text,fill,font,anchor,*rest,**more)

    def under(self,xy,text,font,anchor):
        """The usual color where text is about to go."""
        l,t,r,b=(round(v) for v in self.textbbox(xy,text,font=font,anchor=anchor))
        w,h=self.page.size
        l,t,r,b=max(0,l),max(0,t),min(w,r),min(h,b)
        if r<=l or b<=t:return ''
        return '#%02x%02x%02x'%self.page.crop((l,t,r,b)).convert('RGB').resize((1,1),Image.Resampling.BOX).getpixel((0,0))

# The background picture

@lru_cache(6)
def wall(size,back):
    """The style's picture filling a size, faded into the background color. None if it has no picture."""
    image=active.image() if active else None
    if image is None or min(size)<1:return None
    return Image.blend(Image.new('RGB',size,back),ImageOps.fit(image,size,Image.Resampling.LANCZOS),active.strength/100)

def apply(app):
    dark=app.dark.get()
    use(styles.library.get(app.custom))
    font=DESIGNS[app.design][1]
    colors=palette(app.design,dark)
    bg,card,fg,muted,line,accent=colors
    ink=ink_for(colors,dark)
    app.log.configure(bg=card,fg=fg,selectbackground=accent,selectforeground=ink)
    app.root.configure(bg=bg)
    app.windowbar.theme(app.design,colors)
    root=app.root
    style=app.style
    style.configure('Title.TLabel',font=font,foreground=accent)
    style.configure('.',background=bg,foreground=fg,fieldbackground=card,
                    bordercolor=line,lightcolor=line,darkcolor=line,troughcolor=bg,
                    insertcolor=fg,arrowcolor=fg)
    style.configure('Small.TLabel',foreground=muted)
    style.configure('Clock.TLabel',foreground=accent)
    style.configure('TButton',background=line,foreground=fg)
    for kind in ('TButton','TCheckbutton','TRadiobutton','TNotebook.Tab','TCombobox','TSpinbox','TEntry','Treeview.Heading'):
        style.map(kind,background=[('active',card),('selected',card)],
                  foreground=[('disabled',muted),('active',accent)],fieldbackground=[('disabled',bg),('readonly',card)])
    style.configure('Primary.TButton',background=accent,foreground=ink)
    style.map('Primary.TButton',background=[('disabled',line),('active',fg)],foreground=[('disabled',muted),('!disabled',ink)])
    for kind in ('TCheckbutton','TRadiobutton'):
        style.map(kind,indicatorbackground=[('selected',accent),('!selected',card)],indicatorforeground=[('selected',ink)])
    style.configure('Horizontal.TProgressbar',background=accent,troughcolor=line)
    style.configure('Treeview',fieldbackground=card,background=card,foreground=fg)
    style.map('Treeview',background=[('selected',accent)],foreground=[('selected',ink)])
    # Clam gives scrollbars the page color, which hides them on Olive Drab's flat green.
    style.configure('TScrollbar',background=line if app.design=='Olive Drab' else bg)
    root.option_add('*Text.background',card)
    root.option_add('*Text.foreground',fg)
    root.option_add('*Text.insertBackground',fg)
    root.option_add('*Listbox.background',card)
    root.option_add('*Listbox.foreground',fg)
    root.option_add('*Canvas.background',bg)
    app.bg=bg
    screens.style(app,colors,ink)
    app.header.refresh()
