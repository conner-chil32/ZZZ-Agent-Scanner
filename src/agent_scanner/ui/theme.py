"""The style in use: what its stylesheet says about each part, and its colors for the code that draws pages and builds."""
import itertools
import re
from contextlib import contextmanager
from functools import lru_cache

from PIL import Image, ImageDraw

from agent_scanner.gamedata import agent_catalog
from agent_scanner.ui import boxes, css, scenery, space, styles

# The built-in styles. Each also names the pages that come with it.
DESIGNS=tuple(styles.BUILT_IN)
DEFAULT='Cover Story'

def every():
    """Every style to choose from, as (key, name)."""
    return [(name,name) for name in DESIGNS]+[(style.id,style.name) for style in styles.library.values()]

# Olive Drab's raised boxes, as lit and shaded edges, for dark mode on and off.
EDGES={True:('#8b957f','#282e22'),False:('#f6f8f2','#78846c')}

# The style in use.
style=styles.BUILT_IN[DEFAULT]
# The same, or None for a built-in one. Those are drawn exactly as they were made, without second thoughts about contrast.
active=None
# Whether the style wants its text colors left alone, however hard they are to read.
exact=False
mode=True
# Different after every change, so pictures drawn in the old colors are not reused.
_count=itertools.count(1)
version=0
# The scene that goes with the agent on screen.
place='unknown-realm'
# The drawing code for pages and builds keeps its usual colors, and tint() swaps them on the way out.
_shades={}

class Fixed(str):
    """A color that is already final. The user may pick one that a style also uses for something else."""

def use(chosen,dark=True):
    global style,active,exact,mode,version,_shades
    style=chosen or styles.BUILT_IN[DEFAULT]
    active=None if styles.BUILT_IN.get(style.name) is style else style
    mode=bool(dark)
    version=next(_count)
    exact=style.sheet.setting(':root','--contrast',mode)=='exact'
    _shades={}
    for name,usual,others in styles.OWN[style.design]:
        new=token(name) or usual
        if new!=usual:_shades.update({c:Fixed(styles.follow(c,usual,new)) for c in (usual,*others.split())})

@contextmanager
def using(chosen,dark=True):
    """Draw something in another style, such as its picture in Settings."""
    global style,active,exact,mode,version,_shades,place
    before=style,active,exact,mode,version,_shades,place,css.agent
    use(chosen,dark)
    try:yield
    finally:style,active,exact,mode,version,_shades,place,css.agent=before

def follow(name):
    """Take the colors of an agent, for a style that uses them. Returns whether anything changed."""
    global place
    if not name or 'var(--agent' not in style.css and look('.window').get('--pattern')!='scene':return False
    there=agent_catalog.scene(name)
    if there==place:return False
    place=there
    css.agent=scenery.colors(there)
    use(style,mode)
    return True

def look(part,*states):
    """What the stylesheet says about a part."""
    return style.sheet.look(part,states,mode)

def own(part,name,*states):
    """Whether the style itself sets a property of a part, and not one of the parts around it."""
    return any(item.name==name for item in style.sheet.steps(part,frozenset(states),mode))

def special(part,state):
    """Whether the style has anything to say about a state of a part."""
    return any(where.part==part and state in where.states for where,_ in style.sheet.entries)

def shade(name,usual,color):
    """A shade that goes with one of the style's colors. usual is that color in the built-in style it came from."""
    return Fixed(styles.follow(color,usual,token(name) or usual))

def token(name,dark=None):
    return style.sheet.token(name,mode if dark is None else bool(dark))

def clear(name):
    """A color by name as (red, green, blue, solid), for one that may be see-through. None if there is none."""
    try:return css.color(style.sheet.fill_in(f'var({name})',mode))
    except css.Bad:return None

def solid(rgba,back=None):
    """A color as Tk takes it. A see-through one is mixed into what is behind it."""
    if rgba[3]==255:return Fixed(css.hexa(rgba))
    back=css.color(str(back or token('--bg')))
    return Fixed(css.hexa([round(a*rgba[3]/255+b*(1-rgba[3]/255)) for a,b in zip(rgba,back)]))

def tint(color):
    """What the style in use shows for one of the built-in colors."""
    return color if not _shades or type(color) is not str else _shades.get(color,color)

def palette(design,dark):
    """Background, panels, text, quiet text, lines and accent."""
    page=style.sheet.look('.window',(),bool(dark)).get('fill')
    return (solid(page,token('--bg',dark)) if page else Fixed(token('--bg',dark)),)+tuple(Fixed(token(name,dark)) for name in css.PALETTE[1:])

def edges(dark):
    """The lit and shaded edges of a raised box."""
    usual=styles.BUILT_IN['Olive Drab'].sheet.token('--bg',bool(dark))
    back=token('--bg',dark)
    return tuple(Fixed(token(name,dark) or styles.follow(c,usual,back)) for name,c in zip(('--edge-light','--edge-dark'),EDGES[bool(dark)]))

def readable(color,back):
    """The color, or black or white when it could not be read on top of back. Built-in styles are left alone."""
    if not active or exact or not re.fullmatch('#[0-9a-fA-F]{6}',color or '') or not re.fullmatch('#[0-9a-fA-F]{6}',back or ''):return color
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

def wall(size,back,low=False):
    """What the style puts behind everything, over the page color. None if that is only a color. low is for pages other than the dashboard."""
    window=look('.window')
    if min(size)<1 or not window.get('layers') and window.get('--pattern') not in ('scene','threads','space'):return None
    return _wall(version,tuple(size),str(back),low and window.get('--pattern')=='space')

@lru_cache(8)
def _wall(number,size,back,low):
    window=look('.window')
    small=size
    # Large cards are drawn at three times their size. The picture does not need that.
    while small[0]*small[1]>4_000_000:small=small[0]//2,small[1]//2
    pattern=window.get('--pattern')
    if pattern=='scene':page=scenery.scene(place,small).convert('RGBA')
    elif pattern=='space':
        # A small picture shows all of it, instead of a corner at its usual size.
        k=max(1,812/size[0])
        small=round(small[0]*k),round(small[1]*k)
        page=space.sky(small,[css.color(str(token(name)))[:3] for name in space.COLORS],mode,css.color(back)[:3] if low else None).convert('RGBA')
    else:page=Image.new('RGBA',small,back)
    page=Image.alpha_composite(page,boxes.layers(window,*small,style.picture)).convert('RGB')
    strength=window.get('--picture-strength',1)
    if strength<1:page=Image.blend(Image.new('RGB',small,back),page,strength)
    if window.get('--pattern')=='threads':
        lines=scenery.loose_threads(small,token('--accent'))
        page.paste(lines,(0,0),lines)
    return page if small==size else page.resize(size,Image.Resampling.BILINEAR,reducing_gap=3)

def apply(app):
    from agent_scanner.ui import lettering
    dark=app.dark.get()
    use(styles.find(app.style_key),dark)
    lettering.register_style(style)
    app.design=style.design
    paint(app)

def paint(app):
    """Give the title bar, the pages and every widget the colors of the style in use."""
    from agent_scanner.ui import dialogs, screens
    dark=app.dark.get()
    colors=palette(app.design,dark)
    bg,card,fg,muted,line,accent=colors
    ink=ink_for(colors,dark)
    app.log.configure(bg=card,fg=fg,selectbackground=accent,selectforeground=ink)
    app.root.configure(bg=bg)
    app.windowbar.theme()
    root=app.root
    ttk=app.style
    ttk.configure('Title.TLabel',foreground=accent)
    ttk.configure('.',background=bg,foreground=fg,fieldbackground=card,
                    bordercolor=line,lightcolor=line,darkcolor=line,troughcolor=bg,
                    insertcolor=fg,arrowcolor=fg)
    ttk.configure('Small.TLabel',foreground=muted)
    ttk.configure('Clock.TLabel',foreground=accent)
    ttk.configure('TButton',background=line,foreground=fg)
    for kind in ('TButton','TCheckbutton','TRadiobutton','TNotebook.Tab','TCombobox','TSpinbox','TEntry','Treeview.Heading'):
        ttk.map(kind,background=[('active',card),('selected',card)],
                  foreground=[('disabled',muted),('active',accent)],fieldbackground=[('disabled',bg),('readonly',card)])
    ttk.configure('Primary.TButton',background=accent,foreground=ink)
    ttk.map('Primary.TButton',background=[('disabled',line),('active',fg)],foreground=[('disabled',muted),('!disabled',ink)])
    for kind in ('TCheckbutton','TRadiobutton'):
        ttk.map(kind,indicatorbackground=[('selected',accent),('!selected',card)],indicatorforeground=[('selected',ink)])
    ttk.configure('Horizontal.TProgressbar',background=accent,troughcolor=line)
    ttk.configure('Treeview',fieldbackground=card,background=card,foreground=fg)
    ttk.map('Treeview',background=[('selected',accent)],foreground=[('selected',ink)])
    # Clam gives scrollbars the page color, which hides them on Olive Drab's flat green.
    ttk.configure('TScrollbar',background=line if app.design=='Olive Drab' else bg)
    root.option_add('*Text.background',card)
    root.option_add('*Text.foreground',fg)
    root.option_add('*Text.insertBackground',fg)
    root.option_add('*Listbox.background',card)
    root.option_add('*Listbox.foreground',fg)
    root.option_add('*Canvas.background',bg)
    app.bg=bg
    screens.style(app,colors,ink)
    dialogs.refresh(app)
    app.header.refresh()
