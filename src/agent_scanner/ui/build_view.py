"""Agent build overlay. Only consumes records already saved."""
import colorsys
import tkinter as tk

from PIL import Image, ImageDraw, ImageOps, ImageTk, ImageFilter

from agent_scanner.gamedata import character_keys as ck, disc_catalog, engine_catalog
from agent_scanner.paths import ASSETS, ROOT
from agent_scanner.ui import card_export, lineup_build, planet_build, portraits, theme, wanted_build
from agent_scanner.ui.agent_sheet import AgentSheet
from agent_scanner.ui.art_picker import ArtPicker
from agent_scanner.ui.cassette_label import paste_label
from agent_scanner.ui.equipment_view import Sheet
from agent_scanner.ui.formatting import SLOTS, label, describe, display
from agent_scanner.ui.olive_build import OliveBuild, headline
from agent_scanner.ui.pages import worn
from agent_scanner.ui.painter import PLAIN
from agent_scanner.ui.sections import Sections
from agent_scanner.ui.typography import font, B, M, F

WHITE='#fffaf4'
BLACK='#101013'

def accent(image):
    # Weight saturated colors above skin tones, neutral hair and near-black outlines.
    bins=[0.0]*24
    if image:
        for r,g,b,a in image.resize((48,48)).convert('RGBA').getdata():
            h,s,v=colorsys.rgb_to_hsv(r/255,g/255,b/255)
            if a>160 and s>.19 and v>.23:
                bins[round(h*24)%24]+=s*s*v*(.14 if .03<h<.13 and s<.55 else 1)
    if max(bins)<2:return '#ffac49'
    h=bins.index(max(bins))/24
    return '#%02x%02x%02x'%tuple(round(255*x) for x in colorsys.hsv_to_rgb(h,.48 if h>.51 else .67,1))

def backdrop(canvas):
    # Reconstruct a low-resolution blur from app widgets only, never grab the desktop.
    im=Image.new('RGB',(max(1,canvas.winfo_width()//4),max(1,canvas.winfo_height()//4)),canvas['bg'])
    pen=ImageDraw.Draw(im)
    for item in canvas.find_all():
        bounds=canvas.bbox(item)
        if not bounds:continue
        x,y,u,v=[int(i/4) for i in bounds]
        try:
            if canvas.type(item)=='image':
                photo=canvas.itemcget(item,'image')
                small=tk.PhotoImage(master=canvas)
                small.tk.call(str(small),'copy',photo,'-subsample',4,4)
                tile=ImageTk.getimage(small)
                im.paste(tile,(x,y),tile)
            else:
                color=canvas.itemcget(item,'fill')
                if color:pen.rectangle((x,y,u,v),color)
        except (ValueError,tk.TclError,TypeError):continue
    return Image.blend(im.filter(ImageFilter.GaussianBlur(2)),Image.new('RGB',im.size,'#06080c'),.56)

def open_build(layout,name):
    if getattr(layout,'build',None):layout.build.close()
    # A style that takes its colors from an agent needs the right ones first.
    if theme.follow(name):layout.a.recolor()
    layout.build=Build(layout,name)

class Build(OliveBuild,ArtPicker):
    def __init__(self,layout,name):
        self.gather(layout,name)
        app=layout.a
        self.back=backdrop(layout.c)
        self.dense=self.density(layout.c.winfo_width(),layout.c.winfo_height())
        self.last=None
        self.job=None
        self.previous=app.root.focus_get()
        self.c=c=tk.Canvas(layout.c,highlightthickness=0,bg=BLACK)
        c.place(x=0,y=0,relwidth=1,relheight=1)
        c.bind('<Configure>',self.resize)
        c.bind('<Escape>',lambda e:self.dismiss())
        c.bind('<Button-1>',self.click)
        c.bind('<Motion>',lambda e:c.configure(cursor='hand2' if self.hit(e) else ''))
        c.bind('<Control-s>',lambda e:self.choose_layout())
        c.focus_set()
        c.bind('<Tab>',lambda e:'break')
        if not self.olive:
            for key,step in (('Left',-1),('Up',-1),('Right',1),('Down',1)):c.bind(f'<{key}>',lambda e,v=step:self.picking and self.step_art(v))
        if self.olive:self.prepare()
        self.poll()

    def gather(self,layout,name):
        """Everything a build is drawn from, before it has a window."""
        self.layout=layout
        self.name=name
        app=layout.a
        self.records=app.records
        self.design=app.design
        self.pop=app.design=='Random Play'
        self.night=app.design=='Night Signal'
        # Olive Drab draws its own window. See olive_build.
        self.olive=app.design=='Olive Drab'
        # Wanted keeps the click areas, but draws its own card. See wanted_build.
        self.wanted=app.design=='Wanted'
        # So does The Stage. See planet_build.
        self.starry=app.design=='The Stage'
        # The Lineup says itself where everything can be clicked. See lineup_build.
        self.pegged=app.design=='The Lineup'
        # The portrait is the usual artwork. The figure is what the build shows, which can be a skin.
        self.figure=self.portrait=self.records.assets.usual_figure(name) or self.records.assets.usual_source(name)
        # Choose art takes over the right side of the card.
        self.picking=False
        self.art_page=0
        self.banner=None
        self.colors()
        self.icons={}
        folder=ASSETS/'equipment'
        if folder.is_dir():
            for file in sorted(folder.iterdir(),key=lambda p:p.suffix.lower() in ('.jpg','.gif')):
                if file.suffix.lower() in ('.png','.webp','.jpg','.gif','.jpeg'):
                    self.icons.setdefault(portraits.slug(file.stem),file)
        self.detail=None

    def colors(self):
        # Words, and words on the accent.
        self.ink,self.on=WHITE,BLACK
        if self.wanted:
            colors=self.bg,self.panel,self.ink,_,_,self.ac=theme.palette('Wanted',theme.mode)
            self.on=theme.ink_for(colors,theme.mode)
        elif self.starry:
            colors=self.bg,self.panel,self.ink,_,_,self.ac=theme.palette('The Stage',theme.mode)
            self.on=theme.ink_for(colors,theme.mode)
        elif self.pegged:
            colors=self.bg,self.panel,self.ink,_,_,self.ac=theme.palette('The Lineup',theme.mode)
            self.on=theme.ink_for(colors,theme.mode)
        elif self.olive:self.bg,self.panel,_,_,_,self.ac=theme.palette('Olive Drab',True)
        else:
            self.ac=accent(self.portrait) if self.pop else theme.tint('#68ceff' if self.night else '#ff364b')
            self.bg=theme.tint('#242024' if self.pop else '#071423' if self.night else '#151516')
            self.panel=theme.tint('#393338' if self.pop else '#102539' if self.night else '#27272a')

    def restyle(self):
        """Draw the build again after its style changed. Another layout needs a new one."""
        if self.layout.a.design!=self.design:
            self.close()
            return
        self.colors()
        if self.detail:self.dismiss()
        self.last=None
        self.c.after_cancel(self.job)
        self.poll()

    def poll(self):
        data=self.records.cache.get(('characters',self.name),({},(),False))
        self.can_update=bool(data[0]) and self.records.path is not None and not self.layout.a.running
        app=self.layout.a
        self.can_review=any(n==self.name for n,_ in self.records.queue) and (app.paused or not app.running)
        signature=repr(data),self.can_update,self.can_review
        if signature!=self.last:
            self.last=signature
            self.record,self.notes,self.warn=data
            self.banner=portraits.mindscape(self.name,data[0].get('mindscapes')==6)
            self.outfits_changed()
            if self.olive:self.renew()
            else:self.card=self.paint()
            self.resize()
            if self.detail:self.show(self.detail)
        if self.c.winfo_exists():self.c.tk.call('raise',str(self.c))
        self.job=self.c.after(500,self.poll)

    def close(self):
        if self.job:self.c.after_cancel(self.job)
        self.c.destroy()
        self.layout.build=None
        # The dashboard may still show the art from before.
        self.layout.refresh()
        if self.previous and self.previous.winfo_exists():self.previous.focus_set()

    def dismiss(self):
        if self.olive:self.go_back()
        elif self.detail:
            self.detail=None
            self.sheet.destroy()
            self.c.focus_set()
        elif self.picking:self.open_art(False)
        else:self.close()
        return 'break'

    # How many times its own size a card is drawn, before it is made to fit the window.
    dense=3

    def density(self,w,h):
        """Cards with large pictures on them take long to draw, so those are only as large as the window needs."""
        return 2 if (self.wanted or self.starry or self.pegged) and min(w/900,h/858)<=1.25 else 3

    def resize(self,event=None):
        w,h=self.c.winfo_width(),self.c.winfo_height()
        if min(w,h)<10:return
        self.scale=min((w-2)/900,(h-2)/858,1.6)
        if self.density(w,h)>self.dense:
            self.dense=3
            self.card=self.paint()
        self.x,self.y=w//2,h//2
        if self.detail and hasattr(self.sheet,'fit'):self.sheet.fit()
        self.c.delete('all')
        self.blur=ImageTk.PhotoImage(self.back.resize((w,h),Image.Resampling.BILINEAR),master=self.c)
        card=self.window() if self.olive else self.card.resize((round(880*self.scale),round(840*self.scale)),Image.Resampling.LANCZOS)
        self.pic=ImageTk.PhotoImage(card,master=self.c)
        for image in (self.blur,self.pic):self.c.create_image(self.x,self.y,image=image)

    def hit(self,e):
        x=(e.x-self.x)/self.scale+440
        y=(e.y-self.y)/self.scale+420
        if not(0<x<880 and 0<y<840) or (not self.olive and x>821 and y<65):return 'close'
        for a,b,w,h,k in self.actions:
            if a<=x<a+w and b<=y<b+h:return k
        if self.olive or self.picking or self.pegged:return
        if x>=self.split and 164<y<451:return 'stats'
        if x>=self.split and 451<=y<490:return 'equipment'
        for a,b,k in self.targets:
            if abs(x-a)<79 and abs(y-b)<52:return k

    def click(self,e):
        k=self.hit(e)
        if k=='close':self.close()
        elif k=='save':self.choose_layout()
        elif k and k[0]=='art':self.art_action(*k[1:])
        elif k=='update':
            self.close()
            self.layout.a.update_agent(self.name)
        elif k=='review':
            self.close()
            self.layout.a.review_selected(self.name)
        elif k:self.show(k)

    def choose_layout(self):
        """Ask which way the picture should go, in a menu over the Save image button."""
        x,y=next((a,b) for a,b,_,_,key in self.actions if key=='save')
        if self.olive:_,bg,fg,_,_,ac=theme.palette('Olive Drab',bool(self.layout.a.dark.get()))
        else:bg,fg,ac=self.panel,theme.readable(theme.tint(self.ink),self.panel),self.ac
        self.menu=menu=tk.Menu(self.c,tearoff=0,font=(PLAIN if self.olive else 'Montserrat',-14),bg=bg,fg=fg,activebackground=ac,activeforeground=theme.readable(self.on,ac))
        for title,layout in (('Landscape','landscape'),('Portrait, for phones','portrait')):
            menu.add_command(label=title,command=lambda v=layout:self.save_image(v))
        try:menu.tk_popup(self.c.winfo_rootx()+round(self.x+(x-440)*self.scale),self.c.winfo_rooty()+round(self.y+(y-420)*self.scale)-menu.winfo_reqheight())
        finally:menu.grab_release()
        return 'break'

    def save_image(self,layout):
        path=card_export.save(self,layout)
        # The dashboard may have closed this build while the dialog was open.
        if path and self.c.winfo_exists():self.toast('Saved '+path.name)

    def toast(self,message):
        if self.olive:
            self.say(message)
            return
        # Centered on the right side, clear of the buttons under the portrait.
        x,y=self.x+self.split/2*self.scale,self.y+(300 if self.pegged else 390)*self.scale
        text=self.c.create_text(x,y,text=message,fill=theme.readable(WHITE,theme.tint(BLACK)),font=('Montserrat',-15,'bold'),tags='toast')
        a,b,u,v=self.c.bbox(text)
        self.c.create_rectangle(a-18,b-10,u+18,v+10,fill=theme.tint(BLACK),outline=self.ac,width=2,tags='toast')
        self.c.tag_raise(text)
        self.c.after(4000,lambda:self.c.delete('toast'))

    def show(self,key):
        if self.olive:
            self.turn(key)
            return
        if self.detail:self.sheet.destroy()
        self.detail=key
        if key=='stats':
            self.sheet=AgentSheet(self)
            return
        if key=='engine' or key in SLOTS:
            self.sheet=Sheet(self,key)
            return
        self.sheet=s=tk.Frame(self.c,highlightbackground=self.ac,highlightthickness=2)
        page=theme.look('.detail')
        back=theme.solid(page.fill,self.bg) if page.fill else self.bg
        s.configure(bg=back)
        text_back,ink,face=worn(s,'.detail .text','Montserrat',15,False,back,theme.readable(theme.tint(self.ink),back))
        button_back,button_ink,button_face=worn(s,'.detail .button','Montserrat',15,True,self.ac,theme.readable(self.on,self.ac))
        s.place(relx=.5,rely=.5,anchor='center',relwidth=.51,relheight=.74)
        leave=(lambda:self.show('stats')) if key=='agent_details' else self.dismiss
        tk.Button(s,text='‹   Stats + Skills' if key=='agent_details' else '‹   Back to build',command=leave,bg=button_back,fg=button_ink,relief='flat',font=button_face).pack(fill='x')
        scroll=tk.Scrollbar(s)
        scroll.pack(side='right',fill='y')
        view=tk.Text(s,wrap='word',bg=text_back,fg=ink,relief='flat',padx=20,pady=15,font=face,spacing3=6,yscrollcommand=scroll.set)
        view.pack(fill='both',expand=True)
        scroll.configure(command=view.yview)
        _,ink,face=worn(s,'.detail h3','Barlow Condensed',24,True,text_back,self.ac)
        view.tag_configure('head',foreground=ink,font=face)
        view.insert('end',ck.display(self.name)+'\n','head')
        if key=='agent_details':self.write_details(view)
        else:self.write(view,key,self.record.get('equipment',{}) if key=='equipment' else (self.record.get('equipment') or {}).get(key) or 'No saved item')
        view.configure(state='disabled')
        for widget in (view,scroll,*s.winfo_children()):widget.bind('<Escape>',lambda e:self.dismiss())
        view.bind('<Tab>',lambda e:'break')
        view.focus_set()

    def write(self,view,k,v):
        """Add part of the record to a text box, with its nested values below it."""
        if isinstance(v,dict) and 'value' in v:
            view.insert('end',str(v.get('name',label(k)))+'   '+describe(k,v)+'\n')
        elif isinstance(v,(dict,list)):
            if k:view.insert('end',label(k)+'\n','head')
            if not v:view.insert('end','—\n')
            for a,b in (v.items() if isinstance(v,dict) else [('',n) for n in v]):self.write(view,a,b)
        else:view.insert('end',label(k)+'   '+display(k,v)+'\n')

    def write_details(self,view):
        for k in ('level','mindscapes','potential_vision','skins','set_effects'):
            if k in self.record:self.write(view,k,self.record[k])

    def buttons(self,d,box,txt,xy):
        """Draw Save image and Update under the portrait. Returns every spot on that side that can be clicked."""
        split=self.split
        ac=self.ac
        parts=self.parts
        keys=[('save','SAVE IMAGE')]+([('update','UPDATE')] if self.can_update else [])
        spots=[(0,706,split,42,'review') if self.pop else (12,700,split-24,78,'review')] if self.can_review else []
        if self.pop:box(0,790,split,50,'#2b272c')
        gap=8
        left=10 if self.pop else 12
        room=split-2*left
        # Save image has the longer name.
        first=round((room-gap)*.56) if len(keys)>1 else room
        x=left
        for i,(key,title) in enumerate(keys):
            w=room-first-gap if i else first
            if self.pop:
                # Two keys of a tape deck: record, and rewind to scan again.
                y,h=796,38
                color,edge=(('#fff1ce','#bfa877'),('#ffac49','#a8641c'))[i]
                def key_():
                    box(x,y,w,h,edge,9)
                    box(x,y,w,h-5,color,9)
                parts.box('.button',x,y,w,h,key_,color,9)
                a,b=x+18,y+17
                if key=='save':d.ellipse(xy(a-6,b-6,a+6,b+6),'#d5223b')
                else:
                    for m in (a-7,a+1):d.polygon(xy(m,b,m+8,b-6,m+8,b+6),BLACK)
                txt(x+32,y+17,title,16,BLACK,F+'_Italic',w-42,part='.button')
            elif self.night:
                # Save image is lit and Update is an outline, like the labels in the banner.
                y,h=788,40
                color='#061624' if i else ac
                parts.box('.button',x,y,w,h,lambda:box(x,y,w,h,color,4,ac),color,4,ac)
                txt(x+w//2,y+h//2,title,15,WHITE if i else '#061624',M,w-20,'mm',part='.button')
            else:
                # Slanted blocks, like the strips across the top of the window.
                y,h=787,42
                s=12
                color=BLACK if i else WHITE
                parts.box('.button',x,y,w,h,lambda:d.polygon(xy(x+s,y,x+w,y,x+w-s,y+h,x,y+h),color),color)
                txt(x+w//2,y+h//2,title,23,WHITE if i else BLACK,B+'_Italic',w-34,'mm',part='.button')
            spots.append((x,y,w,h,key))
            x+=w+gap
        return spots

    def paint(self):
        """Draw the card. See share_card for the picture to share."""
        if self.wanted:return wanted_build.paint(self)
        if self.starry:return planet_build.paint(self)
        if self.pegged:return lineup_build.paint(self)
        scale=3
        def xy(*values):return tuple(round(v*scale) for v in values)
        im=Image.new('RGB',xy(880,840),self.bg)
        wall=theme.wall(im.size,self.bg)
        if wall:im.paste(wall)
        d=theme.Ink(im)
        pop,night,ac=self.pop,self.night,self.ac
        split=self.split=320 if pop else 303 if night else 352
        x=split+20
        w=860-x
        cx=x+w//2
        def box(a,b,u,v,c,r=0,edge=None):
            d.rounded_rectangle(xy(a,b,a+u-1,b+v-1),r*scale,c,edge,2*scale)
        parts=self.parts=Sections('.build',im,scale,theme.edges(True))
        def txt(a,b,value,size=15,color=WHITE,face=F,width=880,anchor='lm',stroke=0,part=None,case='none',on=None):
            value=str(value)
            if part:
                found=(on or parts).words(part,value,size,color,face,case)
                if not found:return
                value,size,color,face=found
            while size>9 and font(face,size).getlength(value)>width:size-=1
            if font(face,size).getlength(value)>width:
                while value and font(face,size).getlength(value+'…')>width:value=value[:-1]
                value+='…'
            d.text(xy(a,b),value,color,font(face,size*scale),anchor=anchor,stroke_width=stroke*scale,stroke_fill=BLACK)
            if part:(on or parts).wrote(part,a,b,value,font(face,size*scale),anchor)
        def circle(a,b,r,c,edge=None):
            d.ellipse(xy(a-r,b-r,a+r,b+r),c,edge,3*scale)
        parts.back('',0,0,880,840,fill=self.bg,edge=ac)
        strip=ac if pop else '#12365c' if night else BLACK
        def pattern():
            box(0,0,880,164,strip)
            if night:
                for a in range(0,880,32):d.line(xy(a,0,a,164),'#245477',scale)
                for b in range(0,164,32):d.line(xy(0,b,880,b),'#245477',scale)
                for r in (74,95,118):circle(440,82,r,None,ac)
            elif pop:
                for a in (104,776):
                    circle(a,82,54,BLACK);circle(a,82,47,'#fff1cf');circle(a,82,34,BLACK);circle(a,82,21,'#fff1cf')
                    for dx,dy in [(0,17),(0,-17),(17,0),(-17,0)]:circle(a+dx,82+dy,6,BLACK)
            else:d.polygon(xy(0,0,299,0,170,164,0,164),ac)
        banner=parts.back('.banner',0,0,880,164,pattern,strip) and (self.banner or self.figure)
        if banner:
            if pop:
                compact=self.banner is not None and ck.key(self.name) in ('miyabi','hoshimi_miyabi')
                paste_label(im,banner,(162,7,556,150) if compact else (162,0,556,164),scale,compact=compact)
            elif self.banner is not None and ck.key(self.name) in ('miyabi','hoshimi_miyabi'):
                # Her face sits below the usual top-aligned crop. Keep the hand and sword in frame.
                art=ImageOps.fit(banner,xy(540,164),method=Image.Resampling.LANCZOS,centering=(.5,.48))
                im.paste(art,xy(180,0),art)
            else:
                art=ImageOps.fit(banner,xy(880,164),method=Image.Resampling.LANCZOS,centering=(.5,.23))
                im.paste(art,(0,0),art)
        parts.front('.banner',0,0,880,164)
        if night:
            for top,title,width,part in [(12,'// '+self.layout.a.style_name.upper(),164,'.label'),(116,'BUILD_02',102,'.number')]:
                parts.box(part,14,top,width,36,lambda:box(14,top,width,36,'#061624',4,ac),'#061624',4,ac)
                txt(14+width//2,top+18,title,16,WHITE,M,width-12,'mm',part=part)
        elif not pop:
            parts.box('.label',12,10,264,34)
            parts.box('.number',12,80,120,80)
            txt(19,26,self.layout.a.style_name.upper(),24,WHITE,B+'_Italic',250,stroke=2,part='.label')
            txt(19,123,'02',78,WHITE,B+'_Italic',260,stroke=3,part='.number')
        circle(850,29,19,BLACK,WHITE)
        for dy in (-5,5):
            d.line(xy(845,29-dy,855,29+dy),WHITE,3*scale)
        floor=BLACK if pop else '#0b243c' if night else '#da1b36'
        def rings():
            box(0,164,split,676,floor)
            if night or pop:
                for r in (range(106,160,9) if pop else (109,128,141)):circle(split//2,444,r,None,ac)
        if parts.back('.portrait',0,164,split,676,rings,floor) and self.figure:
            pic=ImageOps.fit(self.figure,xy(split,676),method=Image.Resampling.LANCZOS,centering=self.pick_center((.62,.22)))
            im.paste(pic,xy(0,164),pic)
        parts.front('.portrait',0,164,split,676)
        rec=self.record
        if pop:
            def deck():
                box(0,748,split,92,BLACK)
                box(0,748,split,3,ac)
            shown=parts.box('.facts',0,748,split,42,deck,BLACK,top=(3,ac))
            for i,(title,key) in enumerate([('LV','level'),('MIND','mindscapes'),('STR','potential_vision')]):
                left=12+i*102
                if i and shown:box(left-6,759,2,23,self.panel)
                txt(left,770,title+' '+describe(key,rec.get(key)),14,WHITE,M,90,part='.facts')
            if self.can_review:
                box(0,706,split,42,ac)
                txt(16,727,'NEEDS REVIEW',18,BLACK,F,190)
                txt(split-16,727,'OPEN  ›',15,BLACK,M,90,'rm')
        else:
            # The buttons take the space below.
            top=700
            parts.box('.facts',12,top,split-24,78,lambda:box(12,top,split-24,78,BLACK,10),BLACK,10)
            txt(24,top+22,'Lv. '+describe('level',rec.get('level')),18,width=106,part='.facts')
            if self.can_review:txt(split-25,top+22,'REVIEW  ›',15,ac,M,140,'rm')
            txt(24,top+54,'MINDSCAPE  '+describe('mindscapes',rec.get('mindscapes')),14,WHITE,M,split-146,part='.facts')
            if 'potential_vision' in rec:txt(split-22,top+54,'STR '+describe('potential_vision',rec['potential_vision']),14,WHITE,M,90,'rm',part='.facts')
        self.actions=self.buttons(d,box,txt,xy)
        top=748 if pop else 700
        if pop and self.can_review:top=706
        # What the portrait shows, and the button that changes it.
        name,state=self.caption()
        r=9 if pop else 4 if night else 0
        lit=ac if pop or night else WHITE
        foot=top
        parts.box('.caption',12,top-54,split-24,48,lambda:box(12,foot-54,split-24,48,BLACK,r),BLACK,r)
        txt(22,top-39,name,15,WHITE,F,split-24-116,part='.caption')
        txt(22,top-20,state,12,'#cbd0d8',M,split-24-116,part='.caption')
        color=BLACK if self.picking else lit
        parts.box('.button',split-110,top-47,91,34,lambda:box(split-110,foot-47,91,34,color,r,lit),color,r,lit)
        txt(split-64.5,top-30,'DONE' if self.picking else 'CHANGE',14,lit if self.picking else BLACK,M,82,'mm',part='.button')
        self.actions.append((12,top-54,split-24,48,('art','close' if self.picking else 'open')))
        def outline():parts.front('',0,0,880,840,lambda:d.rectangle((0,0,im.width-1,im.height-1),outline=ac,width=2*scale))
        if self.picking:
            self.targets=[]
            self.opened=picker=Sections('.picker',im,scale,theme.edges(True))
            picker.back('',split,164,880-split,676,fill=self.bg)
            picker.front('',split,164,880-split,676)
            plate='#fff1ce' if pop else '#133655' if night else WHITE
            picker.box('h3',x,178,w,44,lambda:box(x,178,w,44,plate,14 if pop else 0),plate,14 if pop else 0)
            txt(x+14,200,'CHOOSE ART',29,WHITE if night else BLACK,B+'_Italic',200,part='h3',on=picker)
            txt(846,201,'SHOWN IN THE APP AND SAVED IMAGES',11,WHITE if night else BLACK,M,w-190,'rm',part='.note',on=picker)
            self.actions+=self.draw_cards(im,scale,x,234,w,592,picker,dict(back=self.panel,strip=BLACK if not night else '#061624',fg=WHITE,muted='#cbd0d8',
                edge=ac,on=BLACK,line='#62626a' if not night else '#2b5878',radius=12 if pop else 4 if night else 0,
                name=F,note=M))
            outline()
            return im
        plate,round_=('#fff1ce',18) if pop else ('#133655' if night else '#dc1936',0)
        parts.box('.title',x,178,w,76,lambda:box(x,178,w,76,plate,round_),plate,round_)
        txt(x+14,214,ck.display(self.name),55,BLACK if pop else WHITE,B+'_Italic',w-130,part='h2',case='uppercase')
        txt(846,216,'STEREO • A' if pop else 'CH. 01' if night else 'BUILD',14,BLACK if pop else WHITE,M,102,'rm',part='.tag')
        gear=rec.get('equipment') or {}
        sets={}
        for k in SLOTS:
            name=(gear.get(k) or {}).get('name')
            if name:sets[name]=sets.get(name,0)+1
        for y,title,info in [(273,'STATS','STATS + SKILLS  ›'),(455,'DRIVE DISCS','   '.join(f'{v}× {k}' for k,v in sets.items()) or 'GEAR  +')]:
            lined=pop or night
            parts.box('h3',x,y,w,29,lambda:d.line(xy(x,y,860,y),ac,scale) if lined else box(x,y,w,29,WHITE),None if lined else WHITE,top=(1,ac) if lined else None)
            txt(x+6,y+15,('TRACK ' if pop else '')+('01 / ' if y==273 else '02 / ')+title,16,ac if pop or night else BLACK,B,150,part='h3')
            txt(852,y+15,info,13,WHITE if pop or night else BLACK,M,w-160,'rm',part='.note')
        stats=rec.get('stats') or {}
        cols=3 if pop else 2
        u=(w+6)//cols
        for j,k in enumerate(headline(stats)):
            a=x+j%cols*u;b=311+j//cols*(68 if pop else 45)
            parts.box('.stat',a,b,u-6,62 if pop else 39,lambda:box(a,b,u-6,62 if pop else 39,self.panel,11 if pop else 0),self.panel,11 if pop else 0)
            txt(a+9,b+20,label(k),14,'#cbd0d8',F,u-20 if pop else u*.57,part='.stat .name')
            txt(a+9 if pop else a+u-15,b+43 if pop else b+20,display(k,stats.get(k)),23 if pop else 19,WHITE,M if night else F,u-20 if pop else u*.34,'lm' if pop else 'rm',part='.stat .value')
        joined=parts.tone('.lines',ac)
        if joined:
            parts.mark('.lines',cx-w//3,545,2*(w//3),220)
            for side in (-1,1):
                a=cx+side*w//3
                d.line(xy(a,545,cx,655,a,765),joined,2*scale);d.line(xy(cx,655,a,655),joined,2*scale)
            if not pop:circle(cx,655,132,None,self.panel)
        self.targets=[]
        for j,(k,(col,row)) in enumerate(zip(('engine',)+SLOTS,[(0,0),(-1,-1),(-1,0),(-1,1),(1,1),(1,0),(1,-1)])):
            a,b=cx+col*w//3,655+row*110
            self.targets.append((a,b,k))
            item=gear.get(k) or {}
            name=item.get('name') or ('Empty' if item.get('status')=='missing' else '—')
            stat=next(iter(item.get('base_stats') or []),{}) or {}
            value=(str(stat.get('name',''))+' '+describe('',stat)).strip() or name
            if not j:
                name,_=engine_catalog.find(name)
                shown=parts.box('.engine',a-71,b-71,142,142,lambda:circle(a,b,71,BLACK,ac),BLACK,71,ac)
                txt(a,b+35,name,15,WHITE,F,112,'mm',part='.engine .name')
                txt(a,b+52,'W-ENGINE',11,WHITE,M,85,'mm',part='.engine .note')
                px,py,r=a,b-16,39
            elif pop:
                shown=parts.box('.disc',a-79,b-47,158,94,lambda:box(a-79,b-47,158,94,self.panel,19,ac),self.panel,19,ac)
                txt(a-10,b-14,'D0'+str(j),15,ac,M,part='.disc .number')
                txt(a-10,b+12,value,18,WHITE,B,83,part='.disc .main')
                px,py,r=a-43,b,28
            else:
                px,py,r=a,b-9,35
                shown=parts.box('.disc',a-67,b+24,134,25,lambda:box(a-67,b+24,134,25,BLACK,4),BLACK,4)
                txt(a,b+36,value,14,WHITE,F,128,'mm',part='.disc .main')
            # Hiding an item hides its picture too.
            if not shown or not parts.box('.icon',px-r-3,py-r-3,2*r+6,2*r+6,lambda:circle(px,py,r+3,BLACK,ac),BLACK,r+3,ac):continue
            slug=portraits.slug(name)
            icon=portraits.load(self.icons[slug]) if slug in self.icons else None
            if not j:
                _,engine=engine_catalog.find(name)
                if engine.get('icon'):icon=portraits.load(ROOT/engine['icon']) or icon
            if j and (not icon or self.icons[slug].name in ('thornedrose.jpg','woodpeckerelectro.jpg')):
                asset=disc_catalog.icon(name)
                if asset:icon=portraits.load(asset)
            if icon:
                tile=ImageOps.contain(icon,xy(2*r,2*r),method=Image.Resampling.LANCZOS)
                mask=Image.new('L',tile.size)
                ImageDraw.Draw(mask).ellipse((0,0,tile.width-1,tile.height-1),255)
                im.paste(tile,(px*scale-tile.width//2,py*scale-tile.height//2),Image.composite(tile.getchannel('A'),Image.new('L',tile.size),mask))
            else:
                for radius in (r-4,r-8,r//3):circle(px,py,radius,None,self.panel)
                txt(px,py,'W' if not j else str(j),18,ac,F,30,'mm')
            if j and not pop:
                parts.box('.disc .number',a-55,b-46,32,24,lambda:box(a-55,b-46,32,24,ac,4),ac,4)
                txt(a-39,b-34,f'{j:02}',14,BLACK,M,30,'mm',part='.disc .number')
        outline()
        return im
