"""Small pictures of the layouts that a stylesheet can choose from, for the Style Editor."""
from PIL import Image, ImageDraw

from agent_scanner.ui import css

W,H=118,58
BACK,LOW,MID,HIGH='#141517','#33363d','#6a707b','#c9ced6'

def picture(part,name,choice,accent='#4c9dff'):
    """One choice, as a picture in gray with the style's accent."""
    n=4
    im=Image.new('RGB',(W*n,H*n),BACK)
    pen=ImageDraw.Draw(im)
    def box(x,y,w,h,color=LOW,r=0):pen.rounded_rectangle((x*n,y*n,(x+w)*n-1,(y+h)*n-1),r*n,color)
    def line(*xy,color=MID,w=1):pen.line([v*n for v in xy],color,round(w*n))
    def ring(x,y,r,color=HIGH,w=2):pen.ellipse(((x-r)*n,(y-r)*n,(x+r)*n,(y+r)*n),None,color,w*n)
    def person(x,y,s,color=MID):
        pen.ellipse(((x-s*.22)*n,y*n,(x+s*.22)*n,(y+s*.44)*n),color)
        pen.polygon([v*n for v in (x-s*.3,y+s*1.5,x-s*.22,y+s*.5,x+s*.22,y+s*.5,x+s*.3,y+s*1.5)],color)
    DRAW[part,name][choice](box,line,ring,person,accent)
    return im.resize((W,H),Image.Resampling.LANCZOS)

def page(box,line,title=True):
    if title:box(8,6,34,5,HIGH)
    for i in range(3):box(74+i*13,6,10,4,MID)
    line(8,15,110,15)

def grid(text):
    """A grid-template, as the pieces it places."""
    def draw(box,line,ring,person,accent):
        from agent_scanner.ui.layouts import share
        g=css.grid(text)
        rows=share(g.rows,46,3,[12 if 'headline' in [k for k,a in g.areas.items() if a[0]==i and a[2]==1] else 16 if r=='auto' else 0 for i,r in enumerate(g.rows)])
        columns=share([('%',.3) if s[0]=='clamp' else s for s in g.columns],106,3,[0]*len(g.columns))
        for name,(r,c,deep,wide) in g.areas.items():
            x,y=6+sum(columns[:c])+3*c,6+sum(rows[:r])+3*r
            w,h=sum(columns[c:c+wide])+3*(wide-1),sum(rows[r:r+deep])+3*(deep-1)
            box(x,y,w,h,accent if name=='poster' else LOW)
            if name=='headline':box(x+3,y+h/2-2,min(24,w-6),4,HIGH)
            if name=='roster':
                for i in range(int((h-4)//6)):box(x+4,y+4+i*6,w-8,2.5,MID)
    return draw

def title_bar(kind):
    def draw(box,line,ring,person,accent):
        box(0,16,W,26,LOW)
        if kind=='slashes':
            for x,w in ((6,26),(36,5),(44,3)):line(x+w/2,22,x+w/2-4,36,color=accent if w==26 else HIGH,w=w*.7)
            for i,w in enumerate((1,2,1,3,1,2,1)):box(86+i*4,22,w,14,HIGH)
        elif kind=='tape':
            box(8,21,26,16,HIGH,8);ring(15,29,4,BACK);ring(27,29,4,BACK)
            for i in range(3):line(40,24+i*5,110,24+i*5,color=accent if i==1 else HIGH,w=2)
        elif kind=='pulse':line(8,29,46,29,51,22,57,37,62,25,66,29,110,29,color=accent,w=1.5)
        else:
            ring(14,29,5,HIGH,2);box(24,26,40,5,HIGH)
    return draw

def top(kind):
    def draw(box,line,ring,person,accent):
        if kind=='bar':
            box(8,18,40,9,HIGH)
            for i in range(3):box(70+i*14,19,11,6,accent if not i else MID)
            line(8,33,110,33)
            box(8,39,102,19)
        elif kind=='banner':
            box(0,0,W,38,LOW)
            for i in range(5):line(50+i*16,38,70+i*16,0,color=MID,w=4)
            box(8,8,34,11,HIGH);box(8,19,40,11,accent)
            box(8,42,102,16)
        else:
            for i in range(4):box(8+i*23,16 if i else 13,21,11,MID if i else accent,1)
            line(0,26,W,26,color=HIGH)
            box(8,32,102,26)
    return draw

def poster(kind):
    def draw(box,line,ring,person,accent):
        if kind=='deck':
            box(6,15,106,28,LOW,6);box(11,19,96,20,HIGH,3);box(16,25,26,5,BACK);box(52,19,3,20,accent)
            box(70,22,32,14,BACK,7);ring(77,29,3.5);ring(95,29,3.5)
            return
        box(37,3,44,52,LOW)
        if kind=='cutout':
            line(39,40,79,16,color=accent,w=8);person(59,6,22,HIGH);box(37,42,44,13,BACK);box(41,45,24,4,HIGH);box(41,51,16,2,MID)
        elif kind=='facts':
            box(41,7,26,5,HIGH);person(59,14,13,MID)
            for i in range(3):box(41,37+i*5,16,2,MID);box(69,37+i*5,8,2,accent)
        else:
            box(39,5,40,26,BACK);person(59,7,14,MID);box(41,34,24,4,HIGH)
            for i in range(3):box(41,41+i*5,16,2,MID);box(69,41+i*5,8,2,accent)
    return draw

def roster(kind):
    def draw(box,line,ring,person,accent):
        if kind=='list':
            for i in range(8):
                x,y=8+i%2*52,6+i//2*13
                line(x,y,x+48,y,color=accent if not i else MID);box(x+2,y+3,12,7);box(x+18,y+4,22,4,HIGH)
        elif kind=='cards':
            for i in range(9):
                x,y=7+i%3*35,5+i//3*17
                box(x,y,32,14,accent if not i else LOW);box(x+1,y+1,30,12,BACK);box(x+3,y+3,9,8,MID);box(x+15,y+4,13,3,HIGH);box(x+15,y+9,8,2,MID)
        elif kind=='shelf':
            for i in range(12):box(8+i*8.5,8+i%3,7,37-i%3,HIGH if i!=3 else accent);box(8+i*8.5,8+i%3,7,10,MID)
            box(5,45,108,4,MID)
        else:
            box(6,5,106,8,MID)
            for i in range(6):
                y=16+i*7
                if i==1:box(6,y-1,106,7)
                box(9,y+1,22,3,accent if i==1 else HIGH);box(40,y+1,28,3,MID);box(78,y+1,12,3,MID);box(96,y+1,12,3,MID)
    return draw

def scanning(kind):
    def draw(box,line,ring,person,accent):
        if kind=='preview':box(7,6,28,46,accent);box(40,6,71,34);box(40,44,71,8,MID)
        elif kind=='map':
            box(7,6,28,46)
            for i in range(12):box(10+i%3*8,9+i//3*8,6,6,accent if i<5 else MID)
            box(38,6,44,46);box(41,16,38,30,MID);box(85,6,26,46)
            for i in range(6):box(88,10+i*6,18,2,MID)
        elif kind=='tape':
            box(7,6,104,31,LOW,4);box(11,10,52,23,HIGH,2);ring(22,25,4,BACK);ring(40,25,4,BACK);box(68,10,39,23,MID)
            for i in range(10):box(9+i*10,41,8,12,accent if not i else HIGH)
        else:
            box(7,6,70,46);box(81,6,30,46,MID)
            for i in range(6):box(11,10+i*7,46,3,accent if not i else MID)
    return draw

def scan(kind):
    def draw(box,line,ring,person,accent):
        if kind=='bar':
            box(0,16,W,28);box(7,24,26,12,MID);box(40,28,24,4,HIGH);box(80,22,31,16,accent)
        else:
            box(7,18,18,4,MID);box(28,15,26,10,LOW);line(28,15,54,15,color=MID);box(84,15,27,10,accent);line(7,33,111,33);box(7,39,44,3,MID)
    return draw

def meter(kind):
    def draw(box,line,ring,person,accent):
        box(9,24,100,11)
        if kind=='blocks':
            for i in range(8):box(11+i*7,26,5,7,accent)
            return
        box(9,24,58,11,accent)
        if kind=='stripes':
            for i in range(9):line(12+i*6,34,15+i*6,25,color=BACK,w=1.2)
    return draw

def pattern(kind):
    def draw(box,line,ring,person,accent):
        box(6,6,106,46)
        if kind=='grid':
            for x in range(6,113,13):line(x,6,x,52)
            for y in range(6,53,13):line(6,y,112,y)
        elif kind=='dots':
            for y in range(10,50,6):
                for x in range(10,110,6):box(x,y,1.4,1.4,MID)
    return draw

def pages(kind):
    def draw(box,line,ring,person,accent):
        if kind=='cover-story':
            box(0,0,W,4,accent);box(8,9,40,10,HIGH);line(8,23,110,23,color=HIGH);box(8,28,32,26,accent)
            for i in range(3):line(46,30+i*9,110,30+i*9)
        elif kind=='random-play':
            box(0,0,W,16,BACK);box(6,4,24,9,accent);box(10,22,98,18,HIGH,5);box(50,22,3,18,accent)
            for i in range(11):box(10+i*9,44,7,14,MID)
        elif kind=='night-signal':
            for x in range(0,W,12):line(x,0,x,H,color=LOW,w=.6)
            line(8,12,40,12,color=accent)
            for x,w in ((8,34),(45,28),(76,34)):box(x,18,w,34,MID);box(x+1,19,w-2,32,BACK)
        else:
            for i in range(3):box(8+i*20,8,18,8,MID if i else HIGH)
            box(8,16,102,36);line(8,16,110,16,color=HIGH)
            for i in range(4):box(14,22+i*7,30,2,MID);box(60,21+i*7,42,4,BACK)
    return draw

def contrast(kind):
    def draw(box,line,ring,person,accent):
        box(8,12,48,34,HIGH);box(62,12,48,34)
        box(18,26,28,6,BACK if kind=='auto' else '#b9bec7');box(72,26,28,6,HIGH if kind=='auto' else '#3f434b')
    return draw

# Ready-made arrangements of the dashboard.
GRIDS=(
    ('Portrait on the left','"poster headline" auto "poster roster" 1fr / 30% 1fr'),
    ('Portrait on the right','"headline poster" auto "roster poster" 1fr / 1fr 30%'),
    ('No summary','"roster poster" 1fr / 1fr 30%'),
    ('Portrait on top','"poster" auto "roster" 1fr / 1fr'),
    ('No portrait','"headline" auto "roster" 1fr / 1fr'),
    ('Summary on top','"headline headline" auto "poster roster" 1fr / 30% 1fr'),
)
DRAW={('.dashboard','grid-template'):{t:grid(t) for _,t in GRIDS}}
for where,draw in (((':root','--pages'),pages),((':root','--contrast'),contrast),(('.titlebar','--layout'),title_bar),(('.top','--layout'),top),(('.poster','--layout'),poster),(('.roster','--layout'),roster),
                   (('.dashboard','--scanning'),scanning),(('.scan','--layout'),scan),(('.meter','--layout'),meter),(('.window','--pattern'),pattern)):
    DRAW[where]={choice:draw(choice) for choice in css.setting(where[1],where[0]).choices}
