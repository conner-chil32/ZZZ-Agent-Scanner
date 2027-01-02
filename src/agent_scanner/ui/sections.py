"""The parts of a build, of what it opens and of its saved pictures. Each is drawn as it always was, until the stylesheet says something about it."""
from PIL import Image

from agent_scanner.ui import boxes, css, lettering, theme
from agent_scanner.ui.typography import font, B, C, D, M, F, S, T, Z

# What a part's box is made of. Anything else in a look is about its text.
BACK=('fill','layers')
BOX=(*BACK,'border-radius','opacity',*('border-'+s for s in css.AROUND))
# The fonts that cards are drawn with, as (family, bold, italic). Olive Drab writes in Tahoma.
FACES={F:('Montserrat',True,False),F+'_Italic':('Montserrat',True,True),B:('Barlow Condensed',True,False),B+'_Italic':('Barlow Condensed',True,True),
       M:('DM Mono',False,False),C:('Cinzel',True,False),D:('Cinzel Decorative Black',False,False),
       S:('Saira SemiBold',False,False),T:('Saira Medium',False,False),Z:('Zen Dots',False,False),
       None:('Tahoma',False,False),'bold':('Tahoma',True,False)}
# A build always needs its buttons and choices, and a saved picture its credit line.
KEPT=('.button','.credit','.choice','.card')
# The parts whose words a style can write itself. The rest come from the scan.
WRITTEN=('.label','.number','.tag')
# Above this many pixels, a box is painted at half the size.
LARGE=3_000_000

def rgba(color):return css.color(str(theme.tint(color)))

def raised(up=True):
    """The edges of a raised box, or a sunken one."""
    return css.Edge(1,'outset' if up else 'inset',None)

def enlarge(look,k):
    """A look with every length multiplied, for a picture drawn larger than it is shown."""
    new=css.Look(look)
    for s in css.AROUND:
        side=look.get('border-'+s)
        if side and side.width:new['border-'+s]=side._replace(width=max(1,round(side.width*k)))
    if look.get('border-radius'):new['border-radius']=round(look['border-radius']*k)
    layers=[]
    for layer in look.get('layers') or ():
        if isinstance(layer,css.Gradient):
            layer=layer._replace(stops=tuple((c,(s[0],s[1]*k) if s and s[0]=='px' else s) for c,s in layer.stops))
        elif layer.size=='auto':
            im=theme.style.picture(layer.file)
            if im:layer=layer._replace(size=('px',im.width*k))
        elif layer.size[0]=='px':layer=layer._replace(size=('px',layer.size[1]*k))
        layers.append(layer)
    if layers:new['layers']=tuple(layers)
    return new

class Sections:
    """Draws the parts inside .build or .share on a picture. Places are in the card's own units."""

    def __init__(self,root,im,scale,edges,dark=None):
        self.root=root
        self.im=im
        self.z=scale
        self.edges=edges
        self.dark=theme.mode if dark is None else dark
        self.size=im.width/scale,im.height/scale
        # Where each part was drawn, and how it looks when the stylesheet says nothing. Both are for the Style Editor.
        self.marks=[]
        self.usual={}
        # The same for parts that were only drawn in a state.
        self.spare={}

    def part(self,name):return f'{self.root} {name}' if name else self.root

    def look(self,name,states=()):return theme.style.sheet.look(self.part(name),states,self.dark)

    def hidden(self,name):
        if name in KEPT:return False
        part=self.part(name)
        # Known to the Style Editor even while it is hidden.
        self.usual.setdefault(part,css.Look())
        while part and part!=self.root:
            if theme.style.sheet.look(part,(),self.dark).display is False:return True
            part=css.PART[part].parent
        return False

    def mark(self,name,x,y,w,h):self.marks.append((self.part(name),x,y,w,h))

    def note(self,name,states=(),**usual):
        """Remember how a part usually looks. The first one counts, where a part is drawn more than once."""
        part=self.part(name)
        known=self.usual.setdefault(part,css.Look())
        if states:known=self.spare.setdefault(part,css.Look())
        for key,value in usual.items():known.setdefault(key.replace('_','-'),value)

    def known(self):
        """How every part usually looks, from its state where it was not drawn without one."""
        return {part:look or self.spare.get(part,look) for part,look in self.usual.items()}

    def own(self,name,keys=BACK,states=()):
        """Whether the stylesheet sets any of these for a part."""
        look=self.look(name,states)
        return any(k in look for k in keys)

    # Boxes

    def usually(self,name,fill,r,edge,top,states=(),**sides):
        """A box's usual look. edge is the color of its border, or a whole border. top is a border only along the top, and sides are any others."""
        side=edge if isinstance(edge,css.Edge) else css.Edge(2,'solid',rgba(edge)) if edge else css.NONE
        look=css.Look({'fill':rgba(fill) if fill else None,'border-radius':r,**{'border-'+s:side for s in css.AROUND}})
        for s,line in dict(sides,top=top).items():
            if line:look['border-'+s]=css.Edge(line[0],'solid',rgba(line[1]))
        self.note(name,states,**look)
        return look

    def box(self,name,x,y,w,h,draw=None,fill=None,r=0,edge=None,top=None,states=(),**sides):
        """A part's box. draw paints the usual one, and the rest says what that looks like. Returns whether the part is shown."""
        if self.hidden(name):return False
        self.mark(name,x,y,w,h)
        usual=self.usually(name,fill,r,edge,top,states,**sides)
        if self.own(name,BOX,states):self.paint(css.Look({**usual,**self.look(name,states)}),x,y,w,h)
        elif draw:draw()
        return True

    def back(self,name,x,y,w,h,draw=None,fill=None,edge=None):
        """Only what is behind a part, for one with art on it. front() adds the border once the art is there."""
        if self.hidden(name):return False
        self.mark(name,x,y,w,h)
        usual=self.usually(name,fill,0,edge,None)
        if draw and not (self.own(name) and name):draw()
        if self.own(name):
            look=self.look(name)
            self.paint(css.Look(fill=look.get('fill',usual.fill),layers=look.get('layers',())),x,y,w,h)
        return True

    def front(self,name,x,y,w,h,draw=None):
        """The border of a part that back() began."""
        if self.hidden(name):return
        if not self.own(name,BOX[4:]):
            if draw:draw()
            return
        a,b,u,v=self.pixels(x,y,w,h)
        look=enlarge(css.Look({**self.usual[self.part(name)],**self.look(name)}),self.z)
        for (l,t,r,d),color in boxes.border(look,u-a,v-b,self.edges):
            if r>l and d>t:self.im.paste(css.hexa(color),(a+l,b+t,a+r,b+d))

    def pixels(self,x,y,w,h):return tuple(round(v*self.z) for v in (x,y,x+w,y+h))

    def paint(self,look,x,y,w,h):
        a,b,u,v=self.pixels(x,y,w,h)
        w,h=u-a,v-b
        if w<1 or h<1:return
        k=2 if w*h>LARGE else 1
        pic=boxes.paint(enlarge(look,self.z/k),w//k,h//k,self.edges,theme.style.picture)
        if pic.size!=(w,h):pic=pic.resize((w,h))
        self.im.paste(pic,(a,b),pic)

    def tone(self,name,color):
        """The color of something that is neither a box nor text. None if it is hidden."""
        if self.hidden(name):return None
        self.note(name,color=rgba(color))
        look=self.look(name)
        return theme.solid(look.color) if look.color else color

    # Text

    def rule(self,x,y,w,h,color,name='.line'):
        """A line that only has a color."""
        color=self.tone(name,color)
        if color is None:return
        # A thin one needs some room around it to be clicked.
        self.mark(name,x-2*(w<4),y-2*(h<4),w+4*(w<4),h+4*(h<4))
        theme.Ink(self.im).rectangle(tuple(round(v*self.z) for v in (x,y))+tuple(round(v*self.z)-1 for v in (x+w,y+h)),color)

    def spine(self,w,h,value,size):
        """The strip down the left side of a Magazine page, with its words turned."""
        red='#ed2242'
        if not self.box('.spine',0,0,w,h,lambda:theme.Ink(self.im).rectangle((0,0,w*self.z-1,h*self.z-1),red),red):return
        value,size,color,face=self.words('.spine',value,size,'#ffffff',M)
        place=0,0,w*self.z,h*self.z
        tile=self.im.crop(place).transpose(Image.Transpose.ROTATE_270)
        while size>8 and font(face,size*self.z).getlength(value)>h*self.z*.96:size-=1
        theme.Ink(tile).text((tile.width//2,tile.height//2),value,color,font(face,size*self.z),anchor='mm')
        self.im.paste(tile.transpose(Image.Transpose.ROTATE_90),place)

    def words(self,name,value,size,color,face,case='none',states=()):
        """How to write some text: (text, size, color, font). None if it is hidden."""
        if self.hidden(name):return None
        family,bold,italic=FACES[face]
        self.note(name,states,color=rgba(color),font_size=size,font_family=(family,),font_weight=bold,font_style=italic,text_transform=case)
        look=self.look(name,states)
        if name in WRITTEN and 'content' in look:value=look.content
        case=look.get('text-transform',case)
        value=str(value)
        if case!='none':value=value.upper() if case=='uppercase' else value.lower()
        if any(k in look for k in ('font-family','font-weight','font-style')):
            face=lettering.face_of(css.Look({'font-family':(*(look.font_family or ()),family),'font-weight':look.get('font-weight',bold),'font-style':look.get('font-style',italic)}))
        return value,look.font_size or size,theme.solid(look.color) if look.color else color,face

    def wrote(self,name,x,y,value,font,anchor):
        """Mark where text went. font is the one it was drawn with, at the picture's scale."""
        if not value:return
        l,t,r,b=(v/self.z for v in font.getbbox(value,anchor=anchor))
        self.mark(name,x+l-2,y+t-2,r-l+4,b-t+4)
