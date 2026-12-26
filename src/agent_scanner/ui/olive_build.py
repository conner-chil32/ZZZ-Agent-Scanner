"""Olive Drab's build: one window with tabs, like the properties of a game in an old client."""
import re
import tkinter as tk
from functools import lru_cache
from tkinter import ttk

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from agent_scanner.gamedata import character_keys as ck, disc_catalog, engine_catalog
from agent_scanner.ui import portraits, theme
from agent_scanner.ui.agent_sheet import SKILLS, attributes
from agent_scanner.ui.equipment_view import Item
from agent_scanner.ui.formatting import SLOTS, describe, display, label
from agent_scanner.ui.painter import PLAIN
from agent_scanner.ui.typography import font, B, M, F

TABS=[('build','Build'),('stats','Stats + Skills'),('engine','W-Engine'),('discs','Drive Discs'),('art','Art')]
# Width of the portrait, the W-Engine's picture and the list of discs.
SIDE=266

@lru_cache(100)
def plain(size,bold=False):
    """Tahoma comes with Windows. Elsewhere, use the closest font there is."""
    for name in ('tahomabd.ttf','DejaVuSans-Bold.ttf') if bold else ('tahoma.ttf','DejaVuSans.ttf'):
        try:return ImageFont.truetype(name,size)
        except OSError:continue
    return font(F,size)

def headline(stats):
    """The six stats on the front of a card."""
    keys=['hp','atk' if 'atk' in stats else 'def','impact','crit_rate','crit_dmg','sheer_force' if 'sheer_force' in stats else 'pen_ratio']
    return ([k for k in dict.fromkeys(keys+list(stats)) if k in stats]+[k for k in keys if k not in stats])[:6]

class Pen:
    """Draws in the card's own 880 x 840 units, straight at the size it is shown so thin edges stay sharp."""

    def __init__(self,size,scale,dark,left=None):
        self.z=scale
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=theme.palette('Olive Drab',dark)
        self.warn='#ffb98c' if dark else '#96121f'
        self.edges=theme.edges(dark)
        # Selected rows are dark in dark mode and a deeper green in light mode.
        self.picked=self.edges[1] if dark else self.line
        # Circles and thin lines need the edge that shows against the page.
        self.mark=self.edges[0] if dark else self.edges[1]
        self.px=max(1,round(scale*.8))
        self.im=Image.new('RGB',tuple(round(v*scale) for v in size),self.bg)
        # A shared picture is this window and the strip beside it, 1320 wide, so left says where this part starts.
        self.wall=theme.wall(self.at(size[0] if left is None else 1320,size[1]),self.bg)
        if self.wall:
            self.wall=self.wall.crop((x:=round((left or 0)*scale),0,x+self.im.width,self.im.height))
            self.im.paste(self.wall)
        self.d=theme.Ink(self.im)

    def at(self,*values):return tuple(round(v*self.z) for v in values)

    def box(self,x,y,w,h,color):
        a,b,u,v=self.at(x,y,x+w,y+h)
        self.d.rectangle((a,b,max(a,u-1),max(b,v-1)),color)

    def rule(self,x,y,w,color=None):
        a,b,u=self.at(x,y,x+w)
        self.d.rectangle((a,b,u-1,b+self.px-1),color or self.line)

    def bevel(self,x,y,w,h,up=True,color=None):
        """A raised box, or a sunken one."""
        a,b,u,v=self.at(x,y,x+w,y+h)
        p=self.px
        light,dark=self.edges if up else self.edges[::-1]
        if self.wall and not color and up and w>400 and h>300:self.im.paste(Image.blend(self.wall.crop((a,b,u,v)),Image.new('RGB',(u-a,v-b),self.bg),.35),(a,b))
        else:self.d.rectangle((a,b,u-1,v-1),color or (self.bg if up else self.card))
        self.d.rectangle((a,b,u-1,b+p-1),light)
        self.d.rectangle((a,b,a+p-1,v-1),light)
        self.d.rectangle((a,v-p,u-1,v-1),dark)
        self.d.rectangle((u-p,b,u-1,v-1),dark)

    def smooth(self,x,y,w,h,color,draw):
        """Paint a shape with soft edges. draw gets a mask four times the size, and its scale."""
        a,b,u,v=self.at(x,y,x+w,y+h)
        mask=Image.new('L',((u-a)*4,(v-b)*4))
        draw(ImageDraw.Draw(mask),self.z*4)
        self.im.paste(color,(a,b,u,v),mask.resize((u-a,v-b),Image.Resampling.BOX))

    def ring(self,x,y,r,color,width=None):
        """A disc, or a circle when it has a width."""
        r+=1
        self.smooth(x-r,y-r,2*r,2*r,color,lambda d,k:d.ellipse((k,k,(2*r-1)*k,(2*r-1)*k),None if width else 255,255 if width else None,round((width or 1)*k)))

    def stroke(self,points,color,width=1):
        """A line through some points."""
        xs,ys=zip(*points)
        a,b=min(xs)-2,min(ys)-2
        self.smooth(a,b,max(xs)-a+2,max(ys)-b+2,color,lambda d,k:d.line([((x-a)*k,(y-b)*k) for x,y in points],255,round(max(width*k,4)),joint='curve'))

    def segments(self,x,y,w,h,count):
        """A row of yellow blocks in a sunken bar, one for each step."""
        self.bevel(x,y,w,h,False)
        step=min(10,(w-7)/max(1,count))
        for i in range(count):self.box(x+4+i*step,y+4,step-3,h-8,self.accent)

    # Text

    def face(self,size,face=None):
        size=round(size*self.z,1)
        return plain(size,face=='bold') if face in (None,'bold') else font(face,size)

    def measure(self,value,size=14,face=None):return self.face(size,face).getlength(str(value))/self.z

    def text(self,x,y,value,size=14,color=None,face=None,width=None,anchor='lm',least=11):
        """Write a line. It shrinks to fit the width, then gets cut short."""
        value=str(value).replace('\n',' ')
        if width:
            while size>least and self.measure(value,size,face)>width:size-=.5
            if self.measure(value,size,face)>width:
                while value and self.measure(value+'…',size,face)>width:value=value[:-1]
                value+='…'
        # DM Mono sits a little higher than Tahoma.
        if face==M:y+=size*.07
        self.d.text(self.at(x,y),value,color or self.fg,self.face(size,face),anchor=anchor)
        return self.measure(value,size,face)

    def facts(self,x,y,pairs,gap=18):
        """Names in gray with their values after them."""
        for title,value in pairs:
            x+=self.text(x,y,title,14,self.muted)+8
            x+=self.text(x,y,value,15,face=M)+gap

    def wrap(self,value,width,size,face=None):
        lines=['']
        for word in re.split(r'[ \t\r\n]+',str(value).strip()):
            line=(lines[-1]+' '+word).strip()
            if lines[-1] and self.measure(line,size,face)>width:lines.append(word)
            else:lines[-1]=line
        return lines

    def paragraph(self,x,y,lines,size,color=None):
        """Write wrapped lines with their percentages and unknown values in yellow. Returns the next line's place."""
        for line in lines:
            left=x
            for part in re.split(r'(\d+(?:\.\d+)?%|\?%?)',line):
                if part:left+=self.text(left,y+size*.75,part,size,self.accent if part[-1] in '%?' else color)
            y+=size*1.5
        return y

    def fitted(self,value,width,height,size=15,least=10):
        """Wrap text at the largest size that fits. Returns its lines and that size."""
        while True:
            lines=self.wrap(value,width,size)
            if len(lines)*size*1.5<=height or size<=least:break
            size-=.5
        room=max(1,int(height/(size*1.5)))
        if len(lines)>room:lines=lines[:room-1]+[lines[room-1]+'…']
        return lines,size

    def title(self,x,y,value,size,width,rows=2):
        """A name in large letters, on up to two lines. Returns their height."""
        value=str(value).upper()
        while size>18:
            lines=self.wrap(value,width,size,B)
            if len(lines)<=rows and all(self.measure(line,size,B)<=width for line in lines):break
            size-=1
        for i,line in enumerate(lines[:rows]):self.text(x,y+size*(i+.5),line,size,face=B,width=width)
        return size*len(lines[:rows])

    def heading(self,x,y,w,title,note=''):
        """A group's name in yellow, with a rule after it."""
        left=x+self.text(x,y+14,title,13,self.accent,'bold')+10
        right=x+w
        if note:right-=self.text(x+w,y+14,note,13,self.muted,anchor='rm')+10
        self.rule(left,y+14,right-left)

    def fields(self,x,y,w,pairs,columns=2,row=30,gap=7,size=15,least=76,color=None):
        """Names on the right of their column, beside sunken values. Returns the height used."""
        columns=min(columns,max(1,len(pairs)))
        width=(w-14*(columns-1))/columns
        for c in range(columns):
            column=pairs[c::columns]
            names=min(width*.62,max([least]+[self.measure(k) for k,_ in column]))
            left=x+c*(width+14)
            for i,(title,value) in enumerate(column):
                top=y+i*(row+gap)
                self.text(left+names,top+row/2,title,14,self.muted,width=names,anchor='rm')
                self.bevel(left+names+9,top,width-names-9,row,False)
                self.text(left+width-9,top+row/2,value,size,color,M,width-names-26,'rm')
        rows=-(-len(pairs)//columns)
        return rows*(row+gap)-gap

    # Pictures

    def paste(self,image,x,y,w,h,cover=None,fade=0):
        """Fit a picture inside a box, or fill the box around a point of the picture."""
        size=self.at(w,h)
        if cover:tile=ImageOps.fit(image,size,Image.Resampling.LANCZOS,centering=cover)
        else:tile=ImageOps.contain(image,size,Image.Resampling.LANCZOS)
        tile=tile.convert('RGBA')
        if fade:
            # Soften the left side of art that is cut off there.
            ramp=Image.linear_gradient('L').rotate(90).resize((max(1,round(fade*self.z)),tile.height))
            mask=Image.new('L',tile.size,255)
            mask.paste(ramp,(0,0))
            tile.putalpha(ImageChops.multiply(tile.getchannel('A'),mask))
        a,b=self.at(x,y)
        self.im.paste(tile,(a+(size[0]-tile.width)//2,b+(size[1]-tile.height)//2),tile)

    def stage(self,x,y,w,h):
        """A sunken box with a soft light in it."""
        self.bevel(x,y,w,h,False)
        a,b,u,v=self.at(x,y,x+w,y+h)
        p=self.px
        shade=ImageOps.colorize(Image.radial_gradient('L').resize((160,160)),self.line,self.card,mid=self.card,midpoint=150)
        self.im.paste(shade.resize((u-a-2*p,v-b-2*p),Image.Resampling.BICUBIC),(a+p,b+p))

    def icon(self,image,x,y,size,note):
        """An item's picture, or a dash in a circle when there is none."""
        if image is not None:self.paste(image,x,y,size,size)
        else:
            self.ring(x+size/2,y+size/2,size*.42,self.line,1)
            self.text(x+size/2,y+size/2,note,max(13,size*.24),self.muted,M,anchor='mm')

class OliveBuild:
    """The tabs for Build. Uses its record and pictures."""

    def prepare(self):
        self.tab='build'
        self.slot=0
        self.note=''
        self.note_job=None
        self.items={}
        self.actions=[]
        c=self.c
        c.bind('<Control-Tab>',lambda e:self.next_tab(1))
        c.bind('<Control-Shift-Tab>',lambda e:self.next_tab(-1))
        for key,step in (('Left',-1),('Up',-1),('Right',1),('Down',1)):c.bind(f'<{key}>',lambda e,v=step:self.step(v))
        for n in '123456':c.bind(n,lambda e,v=n:self.number(v))
        c.bind('d',lambda e:self.turn('details') if self.tab=='stats' else None)

    def renew(self):
        """Read the equipment again after the record changes."""
        picked=self.items['engine'].selected if self.items else None
        self.items={k:Item(self,k) for k in ('engine',)+SLOTS}
        for k in SLOTS:
            # A disc's own picture shows its rank.
            path=disc_catalog.icon(self.items[k].name,self.items[k].rank)
            self.items[k].icon=(portraits.load(path) if path else None) or self.items[k].icon
        if picked in self.items['engine'].options:self.items['engine'].selected=picked
        if self.tab=='details':self.details()

    # What the keys and clicks do

    def next_tab(self,step):
        keys=[k for k,_ in TABS]
        at=keys.index('stats' if self.tab=='details' else self.tab)
        self.turn(keys[(at+step)%len(keys)])
        return 'break'

    def step(self,step):
        engine=self.items['engine']
        if self.tab=='engine' and engine.options:
            self.turn(('level',engine.options[(engine.options.index(engine.selected)+step)%len(engine.options)]))
        elif self.tab=='discs':self.turn(SLOTS[(self.slot+step)%6])
        elif self.tab=='art':self.step_art(step)

    def number(self,n):
        if self.tab=='engine' and n in self.items['engine'].options:self.turn(('level',n))
        elif self.tab=='discs':self.turn(SLOTS[int(n)-1])

    def turn(self,key):
        """Open a tab, one disc, one Overclock level or the details."""
        if self.tab=='details' and key!='details':
            self.sheet.destroy()
            self.c.focus_set()
        if isinstance(key,tuple):self.items['engine'].selected=key[1]
        elif key in SLOTS:
            self.slot=SLOTS.index(key)
            self.tab='discs'
        elif key!=self.tab:
            self.tab=key
            if key=='details':self.details()
        self.resize()

    def go_back(self):
        if self.tab=='build':self.close()
        else:self.turn('stats' if self.tab=='details' else 'build')

    def say(self,message):
        """Show a message between the buttons for a few seconds."""
        if self.note_job:self.c.after_cancel(self.note_job)
        def clear():
            self.note=''
            self.note_job=None
            self.resize()
        self.note=message
        self.note_job=self.c.after(4000,clear)
        self.resize()

    def details(self):
        """The rest of the record, as text over the page."""
        old=getattr(self,'sheet',None)
        if old is not None:old.destroy()
        pen=Pen((1,1),1,bool(self.layout.a.dark.get()))
        self.sheet=s=tk.Frame(self.c,bg=pen.card)
        scroll=ttk.Scrollbar(s)
        scroll.pack(side='right',fill='y')
        self.words=view=tk.Text(s,wrap='word',bg=pen.card,fg=pen.fg,relief='flat',bd=0,highlightthickness=0,padx=14,pady=8,spacing3=5,yscrollcommand=scroll.set)
        view.pack(fill='both',expand=True)
        scroll.configure(command=view.yview)
        view.tag_configure('head',foreground=pen.accent)
        self.write_details(view)
        view.configure(state='disabled')
        view.bind('<Escape>',lambda e:self.dismiss())
        view.bind('<Tab>',lambda e:'break')
        view.bind('<Control-Tab>',lambda e:self.next_tab(1))
        view.bind('<Control-s>',lambda e:self.save_image())
        view.focus_set()

    def place_details(self,x,y,w,h):
        z=self.scale
        self.words.configure(font=(PLAIN,-round(15*z)))
        self.words.tag_configure('head',font=(PLAIN,-round(15*z),'bold'))
        left,top=self.x-round(880*z)//2,self.y-round(840*z)//2
        self.sheet.place(x=left+round(x*z)+1,y=top+round(y*z)+1,width=round(w*z)-2,height=round(h*z)-2)

    # The window

    def window(self,share=False):
        """Draw the open tab. A shared picture shows the build without its tabs and buttons, always in dark mode."""
        self.sharing=share
        pen=Pen((880,840),2 if share else self.scale,True if share else bool(self.layout.a.dark.get()),0 if share else None)
        if share:
            self.banner_strip(pen,14)
            self.build_tab(pen,[],14,168,852,658)
            return pen.im
        spots=[]
        pen.bevel(0,0,880,840)
        pen.ring(19,18,7,pen.fg,2)
        pen.ring(19,18,3.4,pen.accent)
        pen.text(36,18,ck.display(self.name)+' - Build',14)
        pen.bevel(847,7,24,24)
        for step in (-4,4):pen.stroke([(859-step,15),(859+step,23)],pen.fg,1.3)
        spots.append((840,0,40,36,'close'))
        self.banner_strip(pen,36)
        pen.bevel(14,221,852,567)
        x=16
        for key,title in TABS:
            here=key==('stats' if self.tab=='details' else self.tab)
            w=max(110,pen.measure(title)+30)
            top=188 if here else 192
            pen.bevel(x,top,w,222-top)
            # The open tab joins the page. The page's edge runs under the others.
            if here:pen.box(x+1,220,w-2,4,pen.bg)
            else:pen.rule(x-2,221,w+4,pen.edges[0])
            pen.text(x+11,top+16,title,14,pen.accent if here else pen.fg)
            spots.append((x,186,w,36,key))
            x+=w+2
        draw={'build':self.build_tab,'stats':self.stats_tab,'engine':self.engine_tab,'discs':self.discs_tab,'art':self.art_tab,'details':self.details_tab}[self.tab]
        draw(pen,spots,28,235,824,539)
        self.footer(pen,spots)
        self.actions=spots
        return pen.im

    def footer(self,pen,spots):
        def button(x,w,title,key,color=None,main=False):
            if main:pen.box(x-1,797,w+2,34,'#000000')
            pen.bevel(x,798,w,32)
            pen.text(x+12,814,title,14,color,width=w-20)
            spots.append((x,798,w,32,key))
        x=14
        buttons=[(130,'Save image','save',None)]
        if self.can_update:buttons.append((104,'Update','update',None))
        if self.can_review:buttons.append((134,'! Needs review','review',pen.warn))
        for w,title,key,color in buttons:
            button(x,w,title,key,color)
            x+=w+9
        right=866
        if self.tab=='build':button(right:=right-104,104,'Close','close')
        elif self.tab=='details':button(right:=right-174,174,'Back to Stats + Skills','stats',main=True)
        else:button(right:=right-134,134,'Back to build','build',main=True)
        if self.tab=='stats':button(right:=right-113,104,'Details','details')
        if self.note:pen.text(x+8,814,self.note,14,pen.accent,width=right-x-20)

    def banner_strip(self,pen,y):
        """The agent's name over their Mindscape art, with a radar's grid and rings behind it."""
        rec=self.record
        pen.bevel(14,y,852,140,False)
        for x in range(42,866,28):pen.box(x,y+1,1,138,pen.line)
        for step in range(28,140,28):pen.box(15,y+step,850,1,pen.line)
        cut=Image.new('RGB',pen.im.size)
        cut.paste(pen.im)
        for r in (80,101,122):pen.ring(484,y+69,r,pen.mark if r<122 else pen.accent,1)
        # Rings reach past the strip, so put back what is above and below it.
        for top,bottom in ((0,y+1),(y+139,840)):
            box=(0,pen.at(top)[0],pen.im.width,pen.at(bottom)[0])
            pen.im.paste(cut.crop(box),box)
        art=self.banner or self.figure
        if art:
            miyabi=ck.key(self.name) in ('miyabi','hoshimi_miyabi')
            pen.paste(art,387,y+1,478,138,(.5,.46 if miyabi else .23) if self.banner else (.5,.12),fade=70)
        name=ck.display(self.name).upper()
        size=74
        while size>30 and pen.measure(name,size,B)>335:size-=1
        pen.text(32,y+52,name,size,face=B,width=335)
        facts=[('Level',describe('level',rec.get('level'))),('Mindscape',describe('mindscapes',rec.get('mindscapes')))]
        if 'potential_vision' in rec:facts.append(('Potential',describe('potential_vision',rec['potential_vision'])))
        pen.facts(34,y+115,facts,14)

    # The tabs

    def bonuses(self,pen,width,room):
        """Lines saying what each set does, as (kind, set, count, text), and their height."""
        rows=[]
        seen=[]
        for k in SLOTS:
            item=self.items[k]
            if not (self.gear(k).get('name')) or item.name in seen:continue
            seen.append(item.name)
            if item.count<2:continue
            bonus=dict(item.bonuses)
            two=str(bonus.get(2) or '')
            rows.append(('set',item.name,item.count,two))
            if item.count>=4 and bonus.get(4):rows.append(('text',item.name,item.count,str(bonus[4])))
        single=[n for n in seen if not any(r[1]==n for r in rows)]
        if single:rows.append(('single','',1,',  '.join('1×\u00a0'+n.replace(' ','\u00a0') for n in single)))
        size=13
        while True:
            plan=[]
            height=12
            for kind,name,count,value in rows:
                lines=[value] if kind=='set' else pen.wrap(value,width-54,size) if kind=='text' else pen.wrap(value,width-24,14)
                tall=len(lines)*size*1.5+4 if kind=='text' else len(lines)*21+3
                plan.append((kind,name,count,lines,tall))
                height+=tall
            if height<=room or size<=11:return plan,size,height
            size-=.5

    def gear(self,k):return (self.record.get('equipment') or {}).get(k) or {}

    def portrait_side(self,pen,spots,x,y,h):
        """The agent, with what the portrait shows and the button that changes it."""
        pen.stage(x,y,SIDE,h)
        if self.figure:pen.paste(self.figure,x+1,y+1,SIDE-2,h-2,self.pick_center((.6,.2)))
        if self.sharing:return
        name,state=self.caption()
        top=y+h-54
        pen.bevel(x+10,top,SIDE-20,44)
        pen.text(x+20,top+14,name,14,width=SIDE-128)
        pen.text(x+20,top+32,state,12,pen.muted,width=SIDE-128)
        opened=self.tab=='art'
        pen.bevel(x+SIDE-102,top+7,84,30)
        pen.text(x+SIDE-60,top+22,'Done' if opened else 'Change',14,anchor='mm')
        spots.append((x+10,top,SIDE-20,44,('art','close' if opened else 'open')))

    def art_tab(self,pen,spots,x,y,w,h):
        self.portrait_side(pen,spots,x,y,h)
        x+=SIDE+14
        w-=SIDE+14
        pen.heading(x,y,w,'CHOOSE ART','Shown in the app and in saved images')
        spots+=self.draw_cards(pen.im,pen.z,x,y+34,w,h-34,dict(back=pen.card,strip=pen.bg,fg=pen.fg,muted=pen.muted,edge=pen.accent,on=pen.bg,line=pen.mark,
            radius=0,name=lambda size:plain(round(size,1)),note=lambda size:plain(round(size,1))))

    def build_tab(self,pen,spots,x,y,w,h):
        self.portrait_side(pen,spots,x,y,h)
        x+=SIDE+14
        w-=SIDE+14
        stats=self.record.get('stats') or {}
        pen.heading(x,y,w,'STATS')
        used=pen.fields(x,y+33,w,[(label(k),display(k,stats.get(k))) for k in headline(stats)])
        spots.append((x,y,w,33+used,'stats'))
        top=y+used+45
        plan,size,tall=self.bonuses(pen,w,y+h-top-32-220)
        foot=y+h-(tall+12 if plan else 0)
        pen.heading(x,top,w,'W-ENGINE AND DRIVE DISCS')
        self.wheel(pen,spots,x,top+32,w,foot-top-32)
        if not plan:return
        pen.bevel(x,y+h-tall,w,tall,False)
        yy=y+h-tall+6
        for kind,name,count,lines,step in plan:
            if kind=='set':
                pen.text(x+12,yy+12,f'{count}×',14,pen.accent,M)
                used=pen.text(x+42,yy+12,name,14)
                pen.text(x+w-12,yy+12,lines[0],14,pen.muted,width=w-used-70,anchor='rm')
            elif kind=='text':pen.paragraph(x+42,yy,lines,size,pen.muted)
            else:
                for i,line in enumerate(lines):pen.text(x+12,yy+12+i*21,line,14,pen.muted,width=w-24)
            yy+=step

    def wheel(self,pen,spots,x,y,w,h):
        """The W-Engine, joined to the six discs around it."""
        cx,cy=x+w/2,y+h/2-6
        wide=188
        tall=min(76,(h-16)/3)
        places=[(0,0),(0,1),(0,2),(1,2),(1,1),(1,0)]
        def spot(i):
            side,row=places[i]
            return x+side*(w-wide),y+row*(h-tall)/2
        for i in range(6):
            a,b=spot(i)
            pen.stroke([(a+wide/2,b+tall/2),(cx,cy)],pen.mark)
        for i,k in enumerate(SLOTS):
            a,b=spot(i)
            item=self.items[k]
            stat=next((s for s in self.gear(k).get('base_stats') or [] if isinstance(s,dict)),None)
            pen.bevel(a,b,wide,tall)
            pen.icon(item.icon,a+8,b+tall/2-27,54,'-')
            if stat:
                pen.text(a+71,b+tall/2-10,describe('',stat),18,face=M,width=88)
                pen.text(a+71,b+tall/2+13,stat.get('name') or 'Stat',13,pen.muted,width=wide-79)
            else:pen.text(a+71,b+tall/2,item.name if item.icon is not None else 'Empty' if self.gear(k).get('status')=='missing' else 'Not saved',13,pen.muted,width=wide-90)
            pen.text(a+wide-9,b+13,i+1,13,pen.accent,M,anchor='rm')
            spots.append((a,b,wide,tall,k))
        engine=self.items['engine']
        r=min(68,h/2-26)
        pen.ring(cx,cy,r+10,pen.bg)
        pen.ring(cx,cy,r+6,pen.mark,1)
        pen.ring(cx,cy,r,pen.card)
        pen.ring(cx,cy,r,pen.accent,1.3)
        pen.icon(engine.icon,cx-r*.74,cy-r*.74,r*1.48,'-')
        width=w-2*wide-16
        lines=pen.wrap(engine.name,width,14)[:2]
        # Two lines only fit between the lower discs, so a long name shrinks onto one when it can.
        if len(lines)>1 and cy+r+42>y+h:lines=[engine.name]
        for i,line in enumerate(lines):
            size=min(width,pen.measure(line,14))
            pen.box(cx-size/2-4,cy+r+13+i*18,size+8,19,pen.bg)
            pen.text(cx,cy+r+22+i*18,line,14,width=width,anchor='mm')
        spots.append((cx-r-8,cy-r-8,2*r+16,2*r+40,'engine'))

    def stats_tab(self,pen,spots,x,y,w,h):
        stats=attributes(self.record)
        left=440
        pen.heading(x,y,left,'ATTRIBUTES')
        step=min(43,(h-34)/len(stats))
        row=min(32,step-4)
        pen.fields(x,y+34,left,stats,1,row,(h-34-row)/max(1,len(stats)-1)-row if len(stats)>9 else 11,min(16,row*.6),150)
        x+=left+26
        w-=left+26
        pen.heading(x,y,w,'SKILL LEVELS')
        raw=self.record.get('skills') or {}
        tall=(h-34-5*8)/6
        for i,k in enumerate(SKILLS):
            top=y+34+i*(tall+8)
            level=describe(k,raw.get(k))
            pen.bevel(x,top,w,tall)
            pen.text(x+12,top+24,label(k),15)
            pen.text(x+w-12,top+24,level,22,pen.accent,M,anchor='rm')
            pen.segments(x+12,top+tall-32,w-24,20,min(30,int(level)) if level.isdecimal() else 0)

    def details_tab(self,pen,spots,x,y,w,h):
        pen.heading(x,y,w,'DETAILS')
        pen.bevel(x,y+34,w,h-34,False)
        self.place_details(x,y+34,w,h-34)

    def engine_tab(self,pen,spots,x,y,w,h):
        item=self.items['engine']
        pen.stage(x,y,SIDE,234)
        pen.icon(item.icon,x+38,y+22,190,'-')
        top=y+248+pen.title(x,y+248,item.name,36,SIDE)+12
        facts=[('Rank',item.rank),('Specialty',item.spec),('Level',item.lv),('Overclock',item.equipped or 'Unknown' if item.levels or item.saved else None)]
        for i,(title,value) in enumerate(facts):
            yy=top+i*33
            pen.text(x,yy+16,title,14,pen.muted)
            pen.text(x+SIDE,yy+16,'-' if value is None else value,14,anchor='rm')
            pen.rule(x,yy+32,SIDE)
        x+=SIDE+26
        w-=SIDE+26
        pen.heading(x,y,w,'STATS','Reference, level 60' if item.reference else '')
        if item.metrics:top=y+33+pen.fields(x,y+33,w,item.metrics[:4],2,34,8,17)
        else:
            pen.text(x,y+50,'No saved stats',14,pen.muted)
            top=y+67
        top+=16
        if item.options:
            pen.heading(x,top,w,'OVERCLOCK')
            top+=33
            pen.bevel(x,top,130,26)
            pen.bevel(x+130,top,w-130,26)
            pen.text(x+9,top+13,'Level',13)
            pen.text(x+139,top+13,'Values',13)
            top+=26
            row=33 if len(item.options)<6 else 29
            pen.bevel(x,top,w,len(item.options)*row+4,False)
            reference=engine_catalog.find(self.gear('engine').get('name'))[1].get('overclock') or {}
            for i,option in enumerate(item.options):
                yy=top+2+i*row
                on=option==item.selected
                if on:pen.box(x+1,yy,w-2,row,pen.picked)
                pen.ring(x+17,yy+row/2,7,pen.card)
                pen.ring(x+17,yy+row/2,7,pen.mark,1)
                if on:pen.ring(x+17,yy+row/2,3.5,pen.accent)
                pen.text(x+34,yy+row/2,option,16 if option.isdigit() else 14,pen.accent if on else pen.fg,M if option.isdigit() else None)
                values=(reference.get(option) or {}).get('values') or []
                value='Text read from the build' if option=='Saved' else ' / '.join(map(str,values))
                mark=option==item.equipped
                pen.text(x+139,yy+row/2,value,15 if values else 14,pen.fg if on else pen.muted,M if values else None,w-151-(76 if mark else 0))
                if mark:pen.text(x+w-12,yy+row/2,'Equipped',14,pen.accent,anchor='rm')
                spots.append((x,yy,w,row,('level',option)))
            top+=len(item.options)*row+20
        value=item.levels.get(item.selected) or item.saved or 'No effect available.'
        title='EFFECT' if not (item.selected or '').isdigit() else f'EFFECT AT OVERCLOCK {item.selected}'
        pen.heading(x,top,w,title,'? marks an unknown value' if '?' in value else '')
        top+=33
        pen.bevel(x,top,w,y+h-top,False)
        lines,size=pen.fitted(value,w-28,y+h-top-20)
        pen.paragraph(x+14,top+10,lines,size)

    def discs_tab(self,pen,spots,x,y,w,h):
        pen.bevel(x,y,SIDE,h,False)
        row=(h-8)/6
        for i,k in enumerate(SLOTS):
            item=self.items[k]
            top=y+4+i*row
            on=i==self.slot
            if on:pen.box(x+1,top,SIDE-2,row,pen.picked)
            pen.text(x+10,top+row/2,i+1,14,pen.accent if on else pen.muted,M)
            pen.icon(item.icon,x+33,top+row/2-28,56,'-')
            stat=next((s for s in self.gear(k).get('base_stats') or [] if isinstance(s,dict)),None)
            if stat:pen.text(x+100,top+row/2-11,f"{stat.get('name') or 'Stat'} {describe('',stat)}",15,pen.accent if on else None,width=SIDE-108)
            pen.text(x+100,top+row/2+(12 if stat else 0),item.name,13,pen.muted,width=SIDE-108)
            spots.append((x,top,SIDE,row,k))
        x+=SIDE+26
        w-=SIDE+26
        item=self.items[SLOTS[self.slot]]
        saved=self.gear(SLOTS[self.slot])
        pen.stage(x,y,120,120)
        pen.icon(item.icon,x+8,y+8,104,'-')
        tall=pen.measure(item.name.upper(),38,B)>w-138
        used=pen.title(x+138,y+(12 if tall else 28),item.name,38,w-138)
        facts=[('Slot',self.slot+1)]+[(t,v) for t,v in (('Rank',item.rank),('Level',item.lv)) if v is not None]
        pen.facts(x+138,y+(12 if tall else 28)+used+18,facts)
        def stats(field):return [(s.get('name') or 'Stat',describe('',s)) for s in saved.get(field) or [] if isinstance(s,dict)]
        top=y+128
        for title,pairs,columns,tall,size,color in (('MAIN STAT',stats('base_stats'),1,38,20,pen.accent),('SUBSTATS',stats('random_stats')[:4],2,32,16,None)):
            pen.heading(x,top,w,title)
            if pairs:used=pen.fields(x,top+32,w,pairs,columns,tall,8,size,86,color)
            else:
                pen.text(x,top+44,'Not saved',14,pen.muted)
                used=24
            top+=32+used+9
        pen.heading(x,top,w,'SET BONUSES',f'{item.count} equipped' if item.count else '')
        top+=32
        pen.bevel(x,top,w,y+h-top,False)
        room=y+h-top-18
        bonuses=[(i,str(v)) for i,v in item.bonuses if v]
        if not bonuses:
            lines,size=pen.fitted(item.saved or 'No set information available.',w-28,room)
            pen.paragraph(x+14,top+9,lines,size)
            return
        size=14
        while True:
            plan=[(i,pen.wrap(v,w-28,size)) for i,v in bonuses]
            height=sum(size*1.5*(1+len(lines)) for _,lines in plan)+8*(len(plan)-1)
            if height<=room or size<=10:break
            size-=.5
        yy=top+9
        for i,lines in plan:
            pen.text(x+14,yy+size*.75,f'{i} pieces',size,face='bold')
            if item.count>=i:
                used=pen.text(x+w-14,yy+size*.75,'Active',size,pen.accent,anchor='rm')
                a,b=x+w-14-used-15,yy+size*.75
                pen.stroke([(a,b),(a+3.5,b+4),(a+9,b-5)],pen.accent,1.6)
            else:pen.text(x+w-14,yy+size*.75,f'{i-item.count} more needed',size,pen.muted,anchor='rm')
            yy=pen.paragraph(x+14,yy+size*1.5,lines,size)+8

    # The picture to share

    def disc_strip(self,width):
        """Every disc with its substats, beside the card in a shared picture."""
        pen=Pen((width,840),2,True,880)
        w=width-14
        pen.heading(0,8,w,'SUBSTATS')
        tall=(840-40-14-5*8)/6
        for i,k in enumerate(SLOTS):
            item=self.items[k]
            saved=self.gear(k)
            y=40+i*(tall+8)
            pen.bevel(0,y,w,tall)
            pen.icon(item.icon,10,y+8,46,'-')
            pen.text(67,y+19,i+1,14,face=M)
            right=w-10
            if item.lv is not None:right-=pen.text(right,y+19,f'Level {item.lv}',13,pen.muted,anchor='rm')+8
            pen.text(86,y+19,item.name,14,width=right-86)
            main='   '.join(f"{s.get('name') or 'Stat'} {describe('',s)}" for s in saved.get('base_stats') or [] if isinstance(s,dict))
            pen.text(67,y+42,main,16,pen.accent,width=w-77)
            subs=[(s.get('name') or 'Stat',describe('',s)) for s in saved.get('random_stats') or [] if isinstance(s,dict)][:4]
            if not subs:pen.text(10,y+tall-32,'No saved substats' if main else 'No saved stats',13,pen.muted)
            half=(w-26)/2
            for j,(title,value) in enumerate(subs):
                a,b=10+j%2*(half+6),y+tall-58+j//2*27
                pen.bevel(a,b,half,24,False)
                pen.text(a+8,b+12,title,13,pen.muted,width=half-70)
                pen.text(a+half-8,b+12,value,14,face=M,anchor='rm')
        return pen.im
