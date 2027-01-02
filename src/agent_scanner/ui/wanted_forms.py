"""Wanted's Settings and Review: a contents list on a torn poster, and flags as small posters beside a sheet of values."""
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageOps, ImageTk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import controls, css, lettering, portraits, poster, scenery, theme
from agent_scanner.ui.pages import BORDERS
from agent_scanner.ui.painter import SANS
from agent_scanner.ui.wanted_pages import CINZEL, on_wall, ruled, stamped

CARD=66

def paper_tone():
    """The colors of things on paper."""
    paper=theme.token('--poster')
    ink,quiet=poster.inks(paper)
    red=theme.token('--ink')
    return controls.Tone(*map(theme.Fixed,(paper,ink,quiet,scenery.mix(ink,paper,.3),scenery.mix('#ffffff',paper,.55),red,theme.readable('#ffffff',red))))

class Hung:
    """The wall and the paper on it, behind widgets. Those cannot be see-through, so each gets its own piece of the picture."""

    def __init__(self,page,win,area,bg):
        self.page,self.win,self.area,self.bg=page,win,area,bg
        self.sheets,self.frames,self.words,self.stamps,self.after=[],[],[],[],[]
        self.scene=self.whole=self.seen=self.job=None
        # A color of its own takes the place of the wall.
        self.bare=bool(theme.look(page.page_area).fill)
        self.follow(area)

    def follow(self,widget):widget.bind('<Configure>',self.later,add='+')

    def later(self,event=None):
        if self.job is None:self.job=self.win.after_idle(self.paint)

    def sheet(self,frame,sides,seed,grain=.24,part=None):
        """Torn paper behind a frame, unless the stylesheet colors that part."""
        if not (part and theme.look(self.page.named(part)).fill):self.sheets.append((frame,sides,seed,grain))

    def hang(self,frame):
        label=tk.Label(frame,bd=0,highlightthickness=0,padx=0,pady=0,bg=frame.cget('bg'))
        label.place(x=0,y=0)
        label.lower()
        self.frames.append((frame,label))
        self.follow(frame)
        return label

    def write(self,widget,draw=None):
        """Words on the picture. draw adds something behind them."""
        widget.configure(compound='center',bd=0,highlightthickness=0,padx=0,pady=0)
        self.words.append((widget,draw))
        self.follow(widget)
        return widget

    def at(self,widget):
        """Where a widget is in the picture."""
        x,y=widget.winfo_rootx()-self.area.winfo_rootx(),widget.winfo_rooty()-self.area.winfo_rooty()
        if self.area.winfo_class()=='Canvas':x,y=x+int(self.area.canvasx(0)),y+int(self.area.canvasy(0))
        return x,y

    def crop(self,widget,w,h):
        x,y=self.at(widget)
        return self.scene.crop((x,y,x+w,y+h))

    def taller(self,im,h):
        """A picture that goes on for longer, as its own reflection."""
        while im.height<h:
            more=Image.new('RGB',(im.width,im.height*2))
            more.paste(im,(0,0))
            more.paste(ImageOps.flip(im),(0,im.height))
            im=more
        return im

    def lay(self,scene):
        """Put the sheets on the picture."""
        for frame,sides,seed,grain in self.sheets:
            x,y=self.at(frame)
            art,pad=on_wall(frame.winfo_width(),frame.winfo_height(),theme.token('--poster'),sides,seed,grain)
            scene.paste(art,(x-pad,y-pad),art)

    def behind(self,canvas):
        """The picture also goes on a canvas that is wider than its page."""
        back=canvas.create_image(0,0,anchor='nw')
        canvas.tag_lower(back)
        def show():
            self.back_photo=ImageTk.PhotoImage(self.scene,master=canvas)
            canvas.itemconfigure(back,image=self.back_photo)
        self.after.append(show)

    def paint(self):
        self.job=None
        if not self.win.winfo_exists() or not self.area.winfo_exists():return
        widgets=[f for f,_ in self.frames]+[w for w,_ in self.words]+[f for f,*_ in self.sheets]
        if not all(w.winfo_exists() for w in widgets):return
        wide,tall=self.area.winfo_width(),self.area.winfo_height()
        if min(wide,tall)<20:return
        if self.area.winfo_class()=='Canvas':tall=max(tall,self.page.page.winfo_reqheight())
        seen=wide,tall,theme.version,tuple((*self.at(w),w.winfo_width(),w.winfo_height()) for w in widgets)
        if seen==self.seen:return
        self.seen=seen
        root=self.page.app.root
        size=root.winfo_width(),root.winfo_height()
        whole=None if self.bare else theme.wall(size,self.bg,True)
        left=self.area.winfo_rootx()-self.win.winfo_rootx()
        over=max(0,size[1]-self.win.winfo_height())
        top=over+self.area.winfo_rooty()-self.win.winfo_rooty()
        scene=self.taller(whole,top+tall).crop((left,top,left+wide,top+tall)) if whole else Image.new('RGB',(wide,tall),str(self.bg))
        self.whole=whole
        self.lay(scene)
        self.scene=scene
        for frame,label in self.frames:
            w,h=frame.winfo_width(),frame.winfo_height()
            self.show(label,self.crop(frame,w,h))
            label.place(bordermode='outside',x=0,y=0,width=w,height=h)
        for widget,draw in self.words:self.letter(widget,draw)
        for stamp in self.stamps:stamp.draw()
        for fn in self.after:fn()

    def show(self,widget,im):
        widget.photo=ImageTk.PhotoImage(im,master=widget)
        widget.configure(image=widget.photo)

    def letter(self,widget,draw=None):
        part=getattr(widget,'part',None)
        if part and ruled(part,'background'):
            widget.configure(image='')
            return
        im=self.crop(widget,max(1,widget.winfo_width()),max(1,widget.winfo_height()))
        self.show(widget,draw(im) or im if draw else im)

class Stamp(tk.Button):
    """A button that was stamped on paper. Its words are in its picture."""

    def __init__(self,parent,text,command,color,angle,size,hung):
        self.said,self.angle,self.hung,self.hot=text,angle,hung,False
        back=parent.cget('bg')
        super().__init__(parent,command=command,relief='flat',bd=0,highlightthickness=0,padx=0,pady=0,cursor='hand2',bg=back,activebackground=back,
            fg=color,activeforeground=color,font=(CINZEL,-size,'bold'))
        hung.stamps.append(self)
        for event,hot in (('<Enter>',True),('<FocusIn>',True),('<Leave>',False),('<FocusOut>',False)):self.bind(event,lambda e,h=hot:self.warm(h),add='+')
        self.bind('<Configure>',lambda e:self.draw(),add='+')

    def configure(self,cnf=None,**options):
        if cnf is None and not options:return super().configure()
        options={**(cnf or {}),**options}
        text=options.pop('text',None)
        if options:super().configure(**options)
        if text:
            self.said=text
            self.draw()

    def warm(self,hot):
        self.hot=hot or self.focus_get() is self
        self.draw()

    def draw(self):
        if not self.winfo_exists():return
        part=getattr(self,'part','')
        words=self.case(self.said) if hasattr(self,'case') else self.said.upper()
        if part and ruled(part,'background','border'):
            super().configure(image='',text=words,padx=14,pady=6)
            return
        size=abs(int(self.tk.splitlist(self.cget('font'))[1]))
        face=lettering.face_of(theme.look(part)) if part and ruled(part,'font-family') else stamped()
        w,h=round(face(size).getlength(words))+44,46
        x,y=self.hung.at(self)
        now=words,size,str(self.cget('fg')),self.hot,w,x,y,id(self.hung.scene)
        if now==getattr(self,'now',None):return
        self.now=now
        back=(self.hung.crop(self,w,h) if self.hung.scene else Image.new('RGB',(w,h),str(self.cget('bg')))).convert('RGBA')
        back.alpha_composite(poster.stamp(words,w,h,face,now[2],self.angle,size,1,self.hot))
        self.hung.show(self,back.convert('RGB'))

class WantedKit:
    """Goes before Kit, and changes nothing in other styles."""

    def push(self,parent,key,text,command,part='.button',**more):
        if self.app.design!='Wanted':return super().push(parent,key,text,command,part,**more)
        t=parent.tone
        edge=css.Edge(1,'solid',css.color(str(t.line)))
        self.usually(part,{b:edge for b in BORDERS})
        b=super().push(parent,key,text,command,part,**{**dict(bg=t.bg,activebackground=t.line,activeforeground=t.fg,highlightthickness=1,highlightcolor=t.accent),**more})
        if not any(s in theme.look(self.named(part)) for s in BORDERS):self.thin(b,t)
        return b

    def thin(self,widget,t):
        """A thin border, as Windows draws none around a button. It changes color with the keyboard focus."""
        widget.rims=[tk.Frame(widget.master,bg=t.line) for _ in range(4)]
        for rim,place in zip(widget.rims,(dict(relwidth=1,height=1),dict(relheight=1,width=1),dict(rely=1,y=-1,relwidth=1,height=1),dict(relx=1,x=-1,relheight=1,width=1))):
            rim.place(in_=widget,bordermode='outside',**place)
        def color(now):
            for rim in widget.rims:rim.configure(bg=now)
        widget.bind('<FocusIn>',lambda e:color(t.accent),add='+')
        widget.bind('<FocusOut>',lambda e:color(t.line),add='+')

class WantedSettings(WantedKit):
    """Layout for SettingsView."""

    def posters(self,sections):
        page=self.page
        page.columnconfigure(1,weight=1)
        self.hung=hung=Hung(self,self.win,self.canvas,self.base.bg)
        hung.hang(page)
        self.skirting(hung)
        hung.behind(self.canvas)
        t=paper_tone()
        side=self.frame(page,t,width=226,height=78+46*len(sections)+20)
        side.grid(row=0,column=0,sticky='n',padx=(4,20),pady=(4,16))
        side.grid_propagate(False)
        hung.sheet(side,'trbl',11)
        hung.hang(side)
        title=tk.Label(side,text='Contents',bg=t.bg,fg=t.accent,font=(CINZEL,-25,'bold'))
        self.wear(title,'h2')
        hung.write(title).place(relx=.5,y=24,anchor='n')
        self.links={}
        for i,(name,_) in enumerate(sections):
            link=self.links[name]=self.focusable[name]=tk.Button(side,text=name,command=lambda n=name:self.turn_page(n),relief='flat',bd=0,cursor='hand2',bg=t.bg,
                activebackground=t.bg,activeforeground=t.accent,font=(CINZEL,-17,'bold'))
            hung.write(link,lambda im,n=name:self.link_art(im,n)).place(x=16,y=72+46*i,width=194,height=44)
            for event in ('<FocusIn>','<FocusOut>'):link.bind(event,lambda e,n=name:self.link_again(n),add='+')
        card=self.surface('.panel',self.raised)
        self.sheets={}
        for name,groups in sections:
            sheet=self.sheets[name]=self.frame(page,card,padx=18,pady=16,highlightthickness=1,highlightbackground=card.line)
            self.wear(sheet,'.panel',edge=card.line)
            head=tk.Label(sheet,text=name,bg=card.bg,fg=card.fg,font=(CINZEL,-26,'bold'))
            head.pack(anchor='w',pady=(0,10))
            self.wear(head,'h3')
            for group in groups:group(sheet)
        self.turn_page(self.section)

    def turn_page(self,name):
        self.section=name
        t=paper_tone()
        for key,sheet in self.sheets.items():
            if key==name:sheet.grid(row=0,column=1,sticky='new',pady=(4,16))
            else:sheet.grid_forget()
            self.wear(self.links[key],'.link',('on',) if key==name else (),fg=t.accent if key==name else t.fg)
            self.link_again(key)
        self.canvas.yview_moveto(0)

    def link_again(self,name):
        if self.hung.scene:self.hung.letter(self.links[name],lambda im:self.link_art(im,name))

    def link_art(self,im,name):
        """The open section is stamped. A thin line shows the keyboard focus."""
        link=self.links[name]
        if name==self.section:
            im=im.convert('RGBA')
            im.alpha_composite(poster.stamp(' ',im.width,im.height,stamped(),str(link.cget('fg')),-1.5,17,1))
            im=im.convert('RGB')
        if self.app.root.focus_get() is link:ImageDraw.Draw(im).line((34,im.height-9,im.width-34,im.height-9),str(link.cget('fg')),2)
        return im

    def skirting(self,hung):
        """The wall goes on behind the last line of the window."""
        foot=self.footer
        label=tk.Label(foot,bd=0,highlightthickness=0,bg=self.base.bg)
        label.place(x=0,y=0)
        label.lower()
        self.edges.append(label)
        def draw():
            if not hung.whole or not label.winfo_exists():return
            w,h=foot.winfo_width(),foot.winfo_height()
            if min(w,h)<2:return
            strip=hung.whole.crop((0,hung.whole.height-h,w,hung.whole.height))
            hung.show(label,strip)
            label.place(bordermode='outside',x=0,y=0,width=w,height=h)
            if foot.winfo_class()=='Frame':return
            color='#%02x%02x%02x'%strip.resize((1,1),Image.Resampling.BOX).getpixel((0,0))
            ttk.Style(self.win).configure('Settings.Small.TLabel',background=color,foreground=theme.readable(str(self.base.muted),color))
            for words in foot.winfo_children():
                if words.winfo_class()=='TLabel':words.configure(style='Settings.Small.TLabel')
        hung.after.append(draw)

class WantedReview(WantedKit):
    """Layout for Editor. Uses its queue, sheets and commands."""

    def torn_bar(self):
        """The buttons, stamped on a strip of paper."""
        self.hung=hung=Hung(self,self.win,self.win,self.base.bg)
        hung.hang(self.win)
        t=paper_tone()
        foot=self.foot=self.frame(self.win,t,height=78)
        foot.pack(side='bottom',fill='x')
        hung.sheet(foot,'t',4)
        hung.hang(foot)
        row=self.frame(foot,t)
        row.place(x=20,y=18,relwidth=1,width=-40,height=52)
        hung.hang(row)
        def stamp(key,text,command,part='.button',color=t.fg,angle=2,size=16):
            b=self.focusable[key]=Stamp(row,text,command,color,angle,size,hung)
            return self.wear(b,part)
        self.missing=stamp('missing','Slot is empty',self.mark_missing)
        self.discard=stamp('discard','Keep old build',self.discard_build)
        self.skipper=stamp('skip','Skip',self.skip,angle=-2)
        self.count=hung.write(self.text(row,'',True,font=(SANS,-14,'bold')))
        stamp('save','Save and next',self.submit,'.main',t.accent,-2,20).pack(side='right')
        stamp('finish','Finish later',self.close).pack(side='right',padx=(0,10))

    def posters(self):
        """Flags as small posters, the values on a sheet of paper, and the screenshot on the wall."""
        hung=self.hung
        hung.hang(self.body)
        self.row=CARD
        left=self.column(0,self.base,0,(0,16))
        left.configure(width=204)
        hung.hang(left)
        self.label(left,'Flags','h2',26,self.base.fg).pack(anchor='w',pady=(0,4))
        self.flag_list(left)
        self.list.configure(yscrollincrement=CARD//2,highlightthickness=0)
        for event in ('<FocusIn>','<FocusOut>'):self.list.bind(event,lambda e:self.draw_list(),add='+')
        hung.after.append(self.draw_list)
        t=self.surface('.panel',paper_tone())
        middle=self.column(1,t,3,(0,18),padx=20,pady=20)
        # Flat, as the boxes on it are.
        hung.sheet(middle,'trbl',9,0,'.panel')
        if not theme.look(self.named('.panel')).fill:hung.hang(middle)
        self.wear(middle,'.panel')
        self.values(middle)
        right=self.column(2,self.base,2)
        hung.hang(right)
        self.label(right,'Screenshot','h3',18,self.base.fg).pack(anchor='w',pady=(4,8))
        self.screenshot(right)
        hung.after.append(self.preview)
        for parent in (left,right):
            for child in parent.winfo_children():
                if child.winfo_class()=='Frame':hung.hang(child)

    def wall_behind(self,c,width,height):
        """The wall around a screenshot that leaves some of its room empty."""
        hung=self.hung
        if not hung.scene or hung.bare or ruled(self.named('.picture'),'background'):return
        c.wall=ImageTk.PhotoImage(hung.crop(c,width,height),master=c)
        c.create_image(0,0,image=c.wall,anchor='nw')

    def label(self,parent,text,part,size,color):
        return self.hung.write(self.wear(tk.Label(parent,text=text,bg=parent.cget('bg'),fg=color,font=(CINZEL,-size,'bold')),part))

    def mug(self,name):
        if name not in self.thumbs:
            raw=self.app.records.assets.source(name)
            self.thumbs[name]=ImageTk.PhotoImage(poster.printed(raw,(42,42),portraits.center(raw),'#2b1d10',theme.token('--poster')),master=self.list) if raw is not None else None
        return self.thumbs[name]

    def draw_cards(self):
        c=self.list
        c.delete('all')
        c.spots=[]
        width=c.winfo_width()-2
        if width<20:return
        tall=max(len(self.jobs)*CARD,c.winfo_height()-2)
        c.configure(scrollregion=(0,0,width,tall))
        hung=self.hung
        if hung.scene and not hung.bare:
            x,y=hung.at(c)
            wall=hung.taller(hung.scene.crop((x+1,y+1,x+1+width,hung.scene.height)),tall).crop((0,0,width,tall))
            c.wall=ImageTk.PhotoImage(wall,master=c)
            c.create_image(0,0,image=c.wall,anchor='nw')
        paper,card=paper_tone(),self.raised
        c.papers=[]
        for i,(n,k) in enumerate(self.jobs):
            y=i*CARD+4
            here=i==self.index
            t=paper if here else card
            def sheet(y=y,i=i):
                if theme.look(self.named('.flag'),'on').fill:return
                art=poster.paper(width-4,CARD-8,str(paper.bg),'trbl',1,i+3,.2,5)
                c.papers.append(ImageTk.PhotoImage(art,master=c))
                c.create_image(2,y,image=c.papers[-1],anchor='nw')
            own=self.flag_box(c,2,y,width-4,CARD-8,here,'' if here else card.bg,None if here else css.Edge(1,'solid',css.color(str(card.line))),
                sheet if here else lambda y=y:c.create_rectangle(2,y,width-3,y+CARD-9,outline=card.line))
            photo=None if k=='disc_set' else self.mug(n)
            if photo:c.create_image(11,y+8,image=photo,anchor='nw')
            left=62 if photo else 14
            edited=(n,k) in self.sheets and self.sheets[n,k].dirty
            name=n if k=='disc_set' else ck.display(n)
            for part,text,dy,ink,font in (('.name',name,20,t.accent if here else t.fg,(CINZEL,-15,'bold')),('.note',self.field_title(k)+(' •' if edited else ''),40,t.muted,(SANS,-12,'bold'))):
                self.flag_words(c,left,y+dy,part,text,ink,font,here,width-12,own)
            # Where the arrow keys go.
            if here and c.focus_get() is c:c.create_rectangle(6,y+4,width-7,y+CARD-13,outline=t.accent)
        c.tag_raise('border')
