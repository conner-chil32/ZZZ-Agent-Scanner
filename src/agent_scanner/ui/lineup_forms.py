"""The Lineup's Settings and Review: cards and tags pegged to threads, with the wall behind them."""
import tkinter as tk
from tkinter import font as fonts

from PIL import Image, ImageDraw, ImageTk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import boxes, controls, css, lettering, pegs, portraits, scenery, theme
from agent_scanner.ui.lineup_pages import DARK, ZEN, plain, strand, zen
from agent_scanner.ui.pages import BORDERS, around
from agent_scanner.ui.painter import SANS
from agent_scanner.ui.wanted_forms import Hung, Stamp
from agent_scanner.ui.wanted_pages import ruled

# A flag in the list, how wide it is, and the photo on it. The second ones are for a small window.
FLAG=118,74
FLAG_WIDTH=200,146
FACE=82,46

def paper_tone():
    """The colors of things on white paper."""
    paper,deep=theme.token('--photo'),theme.token('--depth')
    ink=pegs.INK if scenery.light(paper) else '#ffffff'
    color=theme.readable(deep,paper)
    return controls.Tone(*map(theme.Fixed,(paper,ink,pegs.quiet(paper),scenery.mix(ink,paper,.18),'#ffffff' if scenery.light(paper) else scenery.mix(ink,paper,.1),color,theme.readable('#ffffff',color))))

def parabola(spots):
    """A thread that goes through three places, as a function."""
    (a,p),(b,q),(c,r)=spots
    return lambda x:p*(x-b)*(x-c)/((a-b)*(a-c))+q*(x-a)*(x-c)/((b-a)*(b-c))+r*(x-a)*(x-b)/((c-a)*(c-b))

class Strung(Hung):
    """The wall with threads on it, and cards that hang from those."""

    def __init__(self,page,win,area,bg):
        super().__init__(page,win,area,bg)
        # Titles in letters with depth, and what else to draw before and after the cards.
        self.titles,self.under,self.over=[],[],[]

    def card(self,frame,tone,bright=True,edge=None):
        """Something on a card. A bright one is white paper. The others are dark and have white pegs."""
        self.sheets.append((frame,tone,bright,edge))
        self.hang(frame)

    def title(self,label,size):
        """A label whose words are part of the picture."""
        said=label.cget('text')
        label.configure(text='')
        self.titles.append((label,said,size))
        self.write(label)

    def line(self,scene,*lines):
        im,x,y=pegs.strings(lines,strand(),1,True if theme.mode else .35)
        scene.paste(im,(x,y),im)

    def taller(self,im,h):
        """The wall is as tall as the window. Below it, its last line goes on."""
        if im.height>=h:return im
        more=Image.new('RGB',(im.width,h))
        more.paste(im.crop((0,im.height-1,im.width,im.height)).resize((im.width,h)),(0,0))
        more.paste(im,(0,0))
        return more

    def lay(self,scene):
        for fn in self.under:fn(scene)
        for label,said,size in self.titles:
            if not label.winfo_ismapped():continue
            x,y=self.at(label)
            part=label.part
            own=ruled(part,'font-family')
            face=lettering.face_of(theme.look(part)) if own else zen()
            if ruled(part,'font-size'):size=abs(int(label.tk.splitlist(label.cget('font'))[1]))
            im,(a,b),used=scenery.deep(said,face,size,label.winfo_width()-20,str(label.cget('fg')),theme.token('--depth'),'#ffffff',-3)
            scene.paste(im,(round(x-a),round(y+label.winfo_height()*.76-b)),im)
        for frame,tone,bright,edge in self.sheets:
            if not frame.winfo_ismapped():continue
            self.sheet_art(scene,frame,tone,bright,edge)
        for fn in self.over:fn(scene)

    def sheet_art(self,scene,frame,tone,bright,edge):
        x,y=self.at(frame)
        w,h=frame.winfo_width(),frame.winfo_height()
        if min(w,h)<8:return
        part=getattr(frame,'part',None)
        look=theme.look(part) if part else css.Look()
        full=css.Look({'fill':css.color(str(tone.bg)),**around(css.Edge(1,'solid',css.color(str(edge))) if edge else None),**{b:look[b] for b in BORDERS if b in look}})
        im=Image.new('RGBA',(w+40,h+40))
        im.paste(boxes.paint(full,w,h,theme.edges(theme.mode),theme.style.picture),(20,20))
        im=scenery.shadow(im,3,5,5,.45)
        scene.paste(im,(x-20,y-20),im)
        peg='#ffffff' if not bright and theme.mode else theme.token('--depth')
        for a in (min(60,w*.18),w-min(60,w*.18)):self.peg(scene,x+a,y,peg)

    def peg(self,scene,x,y,color):
        mask=Image.new('L',(44,60))
        ImageDraw.Draw(mask).rounded_rectangle((0,0,43,59),8,255)
        mask=mask.resize((11,15),Image.Resampling.LANCZOS)
        scene.paste(scenery.rgb(color),(round(x-5.5),round(y-7)),mask)

class Tag(Stamp):
    """A button that hangs from a thread. Its words are in its picture."""

    def __init__(self,parent,text,command,hung,angle,size=14,main=False):
        self.main=main
        super().__init__(parent,text,command,'#ffffff' if main else str(paper_tone().fg),angle,size,hung)
        super().configure(font=(ZEN,-size) if main else (SANS,-size,'bold'))

    def draw(self):
        if not self.winfo_exists():return
        part=getattr(self,'part','')
        words=self.case(self.said) if hasattr(self,'case') else self.said.upper() if self.main else self.said
        if part and ruled(part,'background','border'):
            # Not its own configure(), which would draw it again.
            tk.Button.configure(self,image='',text=words,padx=14,pady=6)
            return
        size=abs(int(self.tk.splitlist(self.cget('font'))[1]))
        face=lettering.face_of(theme.look(part)) if part and ruled(part,'font-family') else zen() if self.main else plain()
        w,h=round(face(size).getlength(words))+(40 if self.main else 48),50
        x,y=self.hung.at(self)
        now=words,size,str(self.cget('fg')),self.hot,w,x,y,id(self.hung.scene)
        if now==getattr(self,'now',None):return
        self.now=now
        paper,lit,deep=(theme.token(n) for n in ('--photo','--lit','--depth'))
        light=lambda c:scenery.mix('#ffffff',c,.25) if self.hot else c
        tile=pegs.hot(w*2,h*2,paper,light(pegs.warm(lit,deep)),light(deep),6) if self.main else Image.new('RGBA',(w*2,h*2),scenery.rgb(scenery.mix(lit,paper,.3) if self.hot else paper)+(255,))
        ImageDraw.Draw(tile).text((w,h+2),words,now[2],face(size*2),anchor='mm')
        art,pad=pegs.pinned(tile,self.angle,deep,2)
        pad//=2
        art=art.reduce(2).crop((pad-8,pad-12,pad+w+8,pad+h+12))
        back=(self.hung.crop(self,*art.size) if self.hung.scene else Image.new('RGB',art.size,str(self.cget('bg')))).convert('RGBA')
        back.alpha_composite(art)
        self.hung.show(self,back.convert('RGB'))

class LineupKit:
    """Goes before Kit, and changes nothing in other styles."""

    def push(self,parent,key,text,command,part='.button',**more):
        if self.app.design!='The Lineup':return super().push(parent,key,text,command,part,**more)
        t=parent.tone
        edge=css.Edge(1,'solid',css.color(str(t.accent)))
        self.usually(part,{b:edge for b in BORDERS})
        paper=str(t.bg)==theme.token('--photo')
        b=super().push(parent,key,text,command,part,**{**dict(bg=t.field if paper else t.bg,fg=t.accent if paper else t.fg,activebackground=t.line,activeforeground=t.fg,
            highlightthickness=1,highlightbackground=t.accent,highlightcolor=t.fg),**more})
        if not any(s in theme.look(self.named(part)) for s in BORDERS):self.thin(b,t._replace(line=t.accent,accent=t.fg))
        return b

    def heading(self,parent,text):
        if self.app.design!='The Lineup':return super().heading(parent,text)
        t=parent.tone
        label=tk.Label(parent,text=text,bg=t.bg,fg=t.accent,font=(ZEN,-18))
        label.pack(anchor='w')
        self.wear(label,'h3')
        line=tk.Frame(parent,bg=theme.token('--lit'),height=3)
        line.pack(fill='x',pady=(6,0))
        self.wear_line(line,False)
        return label

class LineupSettings(LineupKit):
    """Layout for SettingsView."""

    def pegged(self):
        """A card for each kind of setting, on two threads."""
        page=self.page
        page.configure(padx=28,pady=0)
        self.hung=hung=Strung(self,self.win,self.canvas,self.base.bg)
        hung.hang(page)
        self.skirting(hung)
        hung.behind(self.canvas)
        title=tk.Label(page,text='SETTINGS',bg=self.base.bg,fg=theme.token('--lit'),font=(ZEN,-46),height=1)
        self.wear(title,'h2')
        hung.title(title,46)
        self.top_line=title
        t=paper=paper_tone()
        t=self.surface('.panel',t)
        if str(t.bg)!=str(paper.bg):
            t=t._replace(accent=theme.readable(str(t.accent),str(t.bg)),field=theme.Fixed(scenery.mix(str(t.fg),str(t.bg),.1)),line=theme.Fixed(scenery.mix(str(t.fg),str(t.bg),.2)))
            t=t._replace(ink=theme.readable('#ffffff',str(t.accent)))
        self.cards=[]
        for name,groups in (('Appearance',(self.styles,self.look)),('Scanning',(self.scanner,)),('Account',(self.account,)),('Folders',(self.portraits,self.scans)),('Help and data',(self.tools,))):
            card=self.frame(page,t,padx=20,pady=16)
            card.part=self.named('.panel')
            hung.card(card,t)
            self.cards.append(card)
            self.heading(card,name)
            for group in groups:group(card)
            # Nothing follows the last row.
            last=card.winfo_children()[-1]
            if last.winfo_class()=='Frame' and int(last.cget('height'))==1:last.pack_forget()
        # Edges that are easy to see on white.
        if not ruled(self.named('.field'),'border'):
            self.focusable['uid'].master.master.configure(bg=t.accent)
            self.outline(self.focusable['uid'],self.focusable['uid'].master.master,t)
            for key in ('region','threads'):self.focusable[key].configure(highlightbackground=t.accent)
        if not ruled(self.named('.field'),'font-family','font-size'):
            for key in ('uid','threads'):self.focusable[key].configure(font=(SANS,-14,'bold'))
        hung.under.append(self.mural)
        hung.under.append(self.ropes)
        self.columns=0
        self.place_cards(self.width or self.canvas.winfo_width())
        page.bind('<Configure>',lambda e:self.place_cards(e.width),add='+')

    def place_cards(self,width):
        """Three cards beside each other, or two in a small window. None are at quite the same height."""
        count=3 if width>=1180 else 2
        if count==self.columns or width<50:return
        self.columns=count
        page=self.page
        self.top_line.grid(row=0,column=0,columnspan=3,sticky='ew')
        page.rowconfigure(0,minsize=104 if count==3 else 92)
        for i in range(3):page.columnconfigure(i,weight=int(i<count),uniform='card' if i<count else '')
        order=self.cards if count==3 else [self.cards[i] for i in (0,2,1,3,4)]
        self.drops=(15,18,3) if count==3 else (4,12)
        self.rows=[]
        half=14 if count==3 else 9
        for i,card in enumerate(order):
            row,column=divmod(i,count)
            card.configure(padx=20 if count==3 else 13)
            if not column:self.rows.append([])
            self.rows[-1].append(card)
            # Set from the left, so the gaps between all of them are as wide.
            card.grid(row=row+1,column=column,sticky='new',pady=(self.drops[column]+(18 if row else 0),18),padx=(0 if not column else half,half if column<count-1 else 0))

    def ropes(self,scene):
        """The threads that the cards hang from."""
        for row in self.rows:
            spots=[(x+c.winfo_width()/2,y) for c in row for x,y in (self.hung.at(c),)]
            # Cards are all in one corner until the page has its size.
            if spots[0][0]<60 or any(b[0]<=a[0] for a,b in zip(spots,spots[1:])):continue
            wide=spots[0][0]*2
            while len(spots)<3:
                x,y=spots[-1]
                spots.append((x+wide,y-16) if len(row)>1 and self.columns==3 else (x+wide,y-9))
            at=parabola(spots)
            points=[(x,at(x)) for x in range(-12,scene.width+40,26)]
            self.hung.line(scene,(points,2,1),([(x,y+6*max(0,1-abs(2*x/max(1,scene.width)-1)**2)) for x,y in points],.8,.6))

    def mural(self,scene):
        """Whose place it is, faint behind the cards."""
        app=self.app
        name=getattr(app.layout,'active',None)
        art=app.records.assets.figure(name) if name and app.artwork and not self.hung.bare else None
        if art is None:return
        size=min(scene.width,1000),min(scene.height,720)
        im=pegs.misty(art,size,.2)
        scene.paste(im,((scene.width-size[0])//2,max(0,(min(scene.height,760)-size[1])//2)),im)

class LineupReview(LineupKit):
    """Layout for Editor. Uses its queue, sheets and commands."""

    def tag_bar(self):
        """The buttons, on a thread along the bottom."""
        self.hung=hung=Strung(self,self.win,self.win,self.base.bg)
        hung.hang(self.win)
        foot=self.foot=self.frame(self.win,self.base,height=78)
        foot.pack(side='bottom',fill='x')
        foot.pack_propagate(False)
        hung.hang(foot)
        row=self.frame(foot,self.base)
        row.place(x=16,y=0,relwidth=1,width=-32,relheight=1)
        hung.hang(row)
        def tag(key,text,command,part='.button',angle=1.2,**more):
            b=self.focusable[key]=Tag(row,text,command,hung,angle,**more)
            return self.wear(b,part)
        self.missing=tag('missing','Slot is empty',self.mark_missing,angle=.8)
        self.discard=tag('discard','Keep old build',self.discard_build,angle=-1)
        self.skipper=tag('skip','Skip',self.skip,angle=1.4)
        self.count=hung.write(self.text(row,'',True,font=(SANS,-14,'bold')))
        self.count.configure(fg=self.base.fg)
        tag('save','Save and next',self.submit,'.main',-1,size=19,main=True).pack(side='right')
        tag('finish','Finish later',self.close,angle=-1.2).pack(side='right')
        def strip(scene):
            x,y=hung.at(foot)
            back=Image.new('RGB',(scene.width,foot.winfo_height()),str(self.raised.bg))
            scene.paste(back,(0,y),Image.new('L',back.size,205))
            points=[(a,y+4+3*(1-(2*a/max(1,scene.width)-1)**2)) for a in range(-12,scene.width+40,26)]
            hung.line(scene,(points,2,1),([(a,b+4) for a,b in points],.8,.6))
        hung.under.append(strip)

    def strung(self):
        """Flags on a thread, the screenshot above what is wrong with it, and the other values."""
        hung=self.hung
        hung.hang(self.body)
        self.body.pack_configure(padx=(14,28),pady=(0,14))
        self.small=self.app.root.winfo_width()<1000
        # Its columns change along with the window, which Tk only keeps up with when they do not change its size.
        self.body.grid_propagate(False)
        self.row=FLAG[self.small]
        left=self.flags=self.column(0,self.base,0,(0,16))
        hung.hang(left)
        self.count_title=hung.write(self.wear(tk.Label(left,bg=self.base.bg,fg=self.base.fg,font=(ZEN,-22)),'h2'))
        self.count_title.pack(anchor='w',padx=(12,0),pady=(14,6))
        self.flag_list(left)
        self.list.configure(yscrollincrement=self.row//2,highlightthickness=0)
        for event in ('<FocusIn>','<FocusOut>'):self.list.bind(event,lambda e:self.draw_list(),add='+')
        for child in left.winfo_children():
            if child.winfo_class()=='Frame':hung.hang(child)
        hung.after.append(self.draw_list)
        # The wall stays where it is while the flags go by.
        moved=self.list.cget('yscrollcommand')
        def scrolled(*spot):
            self.list.tk.call(moved,*spot)
            self.list.coords('wall',0,self.list.canvasy(0))
        self.list.configure(yscrollcommand=scrolled)
        middle=self.column(1,self.base,9,(0,24))
        hung.hang(middle)
        right=self.column(2,self.base,5)
        hung.hang(right)
        paper=paper_tone()
        photo=self.frame(middle,paper,padx=12,pady=12)
        hung.card(photo,paper)
        t=self.surface('.panel',self.raised)
        problem,values=(self.frame(parent,t,padx=22,pady=18) for parent in (middle,right))
        for panel in (problem,values):
            panel.part=self.named('.panel')
            self.usually('.panel',around(css.Edge(1,'solid',css.color(str(t.accent)))))
            hung.card(panel,t,False,t.accent)
            panel.pack_propagate(False)
        photo.pack_propagate(False)
        self.panels=problem,values
        self.screenshot(photo)
        self.image.configure(bg=DARK)
        self.image.tone=paper._replace(fg=theme.Fixed('#ffffff'))
        self.wear(self.image,'.picture')
        words=tk.Label(self.choice.master,text='Screenshot',bg=paper.bg,fg=paper.fg,font=(SANS,-14,'bold'))
        self.wear(words,'h3')
        words.place(relx=.5,rely=.5,anchor='center')
        def share(event):
            """The screenshot is as tall as it is wide enough for. What is wrong gets the rest."""
            w,h=event.width,event.height
            if min(w,h)<80:return
            least=200 if self.small else 184
            tall=max(150,min(h-32-least-30,round((w-24)*9/16)+68))
            photo.place(x=0,y=32,width=w,height=tall)
            problem.place(x=0,y=32+tall+30,width=w,height=min(230,h-tall-62))
        middle.bind('<Configure>',share,add='+')
        values.place(x=0,y=32,relwidth=1,relheight=1,height=-32)
        self.values(values)
        self.wear(self.who,'.who',fg=t.fg,font=(ZEN,-15))
        self.hold.pack_configure(pady=(8,0))
        for old in (self.top,self.why):old.destroy()
        self.top=tk.Label(problem,bg=t.bg,fg=t.fg,anchor='w',justify='left',font=(ZEN,-20))
        self.top.pack(anchor='w',fill='x')
        self.wear(self.top,'.problem')
        self.why=self.text(problem,'',True,font=(SANS,-13,'bold'))
        self.why.pack(anchor='w',fill='x',pady=(4,8))
        for label in (self.top,self.why):label.bind('<Configure>',lambda e,x=label:self.fit(x,max(80,e.width-4)))
        self.fix=self.frame(problem,t)
        self.fix.pack(fill='x')
        def drops(scene):
            """Everything hangs from somewhere."""
            lines=[]
            for card,share in ((photo,.12),(values,.18),(problem,.2)):
                x,y=hung.at(card)
                w=card.winfo_width()
                top=hung.at(middle)[1]-12 if card is not problem else hung.at(photo)[1]+photo.winfo_height()-4
                lines+=[([(a,top),(a,y)],2,1) for a in (x+min(60,w*.18),x+w-min(60,w*.18))]
            hung.line(scene,*lines)
        hung.under.append(drops)
        self.room()
        self.body.bind('<Configure>',lambda e:self.win.after(1,self.resized),add='+')

    def resized(self):
        # Not while Tk is still moving things, as filling in the values makes it finish first.
        if not self.win.winfo_exists() or self.body.winfo_width()<50:return
        small=self.body.winfo_width()<960
        if small==self.small:return
        self.small=small
        self.row=FLAG[small]
        self.thumbs={}
        self.list.configure(yscrollincrement=self.row//2)
        self.room()
        self.draw_list()
        self.fill()

    def room(self):
        """In a small window, the flags are smaller and the values get as much space as the screenshot."""
        small=self.small
        self.flags.configure(width=184 if small else 250)
        for column,weight in ((1,1 if small else 9),(2,1 if small else 5)):self.body.columnconfigure(column,weight=weight)
        for panel in self.panels:panel.configure(padx=14 if small else 22,pady=13 if small else 18)
        if not ruled(self.named('.problem'),'font-size','font-family'):self.top.configure(font=(ZEN,-16 if small else -20))

    def lead(self):
        """The value that is put right under the screenshot."""
        sheet=self.sheet
        if self.key=='build' or sheet.json is not None:return None
        return next((x for x in sheet.flagged if not x.long and x.group!='skins'),None)

    def put_right(self,line):
        """What was scanned, crossed out, and what it should be."""
        fix=self.fix
        for child in fix.winfo_children():child.destroy()
        if line is None:return
        t,bad=self.tone,self.bad
        # A narrow one has the new value on a line of its own.
        small=self.small
        size=-17 if small else -24
        for column in range(3):fix.columnconfigure(column,weight=int(column==(1 if small else 2)))
        def titled(column,words):
            if not small:self.text(fix,words,True).grid(row=0,column=column,sticky='w',padx=(0,18),pady=(0,4))
        rename=line.group=='rename'
        if not rename:
            titled(0,'Stat' if line.choices else 'Value')
            name=self.name_part(fix,line)
            name.grid(row=1,column=0,sticky='w',padx=(0,18))
            if isinstance(name,tk.Label):name.configure(wraplength=110)
            elif not ruled(self.named('.button'),'background','border'):
                name.configure(bg=t.bg,padx=12,pady=6)
                self.thin(name,t._replace(line=t.accent,accent=t.fg))
            titled(1,'Scanned')
            old=tk.Label(fix,text=line.scanned if line.scanned and not line.added else '—',bg=t.bg,fg=bad,font=(ZEN,size,*(['overstrike'] if line.scanned and not line.added else [])))
            self.wear(old,'.old',('flagged',))
            old.grid(row=1,column=1,sticky='w',padx=(0,18))
            # A long one is easier to read beside the other values.
            if len(line.scanned)>12:old.configure(font=(SANS,-13,'bold','overstrike'),wraplength=120,justify='left')
        titled(2,'Name' if rename else 'Correct to')
        paper=paper_tone()
        try:
            # White, so it is clear where to type.
            self.tone,self.bad=t._replace(field=paper.field,fg=paper.fg),t.accent
            entry,edge=self.box(fix,line,'value',4,size if len(line.value)<13 else -14,ZEN)
        finally:self.tone,self.bad=t,bad
        edge.grid(row=2 if small else 1,column=0 if small else 2,columnspan=3 if small else 1,sticky='ew',pady=(8,0) if small else 0)
        entry.bind('<FocusIn>',lambda e:edge.configure(bg=self.tone.accent),add='+')
        self.inputs.append((line,entry))

    def underline(self):
        """A thin line below a value."""
        line=tk.Frame(self.form,bg=self.tone.line,height=1)
        line.grid(row=self.at,column=0,columnspan=3,sticky='ew',pady=2)
        self.wear_line(line)
        self.at+=1

    def flag_photo(self,name,here):
        """A flag without its words: white paper for the open one, and a dark box for the others."""
        key=name,here
        if key not in self.thumbs:
            raw=self.app.records.assets.source(name) if name else None
            w,h=self.flag_size(here)
            k=2
            wide=FACE[self.small]
            back=self.list_look[here]
            tile=Image.new('RGBA',(w*k,h*k),scenery.rgb(back)+(255,))
            if not here:ImageDraw.Draw(tile).rectangle((0,0,w*k-1,h*k-1),None,str(self.list.tone.accent),k)
            if raw is not None:
                art=portraits.fit(raw,(wide*k,(h-16)*k)).convert('RGBA')
                tile.paste(DARK,(8*k,8*k,(8+wide)*k,(h-8)*k))
                tile.alpha_composite(art,(8*k+(wide*k-art.width)//2,8*k+((h-16)*k-art.height)//2))
            peg=theme.token('--depth') if here or not theme.mode else '#ffffff'
            art,pad=pegs.pinned(tile,-1 if here else 0,peg,k,(.15,))
            self.thumbs[key]=ImageTk.PhotoImage(art.reduce(k),master=self.list),pad//k
        return self.thumbs[key]

    def flag_size(self,here):
        return FLAG_WIDTH[self.small]+(14 if here else 0),FLAG[self.small]-(6 if here else 12)

    def flag_face(self,name):
        """Only the photo, for flags with a look from the stylesheet."""
        raw=self.app.records.assets.source(name) if name else None
        if raw is None:return None
        if ('face',name) not in self.thumbs:self.thumbs['face',name]=ImageTk.PhotoImage(portraits.fit(raw,(FACE[self.small],self.row-28)),master=self.list)
        return self.thumbs['face',name]

    def draw_pegged(self):
        c=self.list
        c.delete('all')
        c.spots=[]
        width=c.winfo_width()
        if width<60:return
        row=self.row
        tall=max(len(self.jobs)*row+10,c.winfo_height())
        c.configure(scrollregion=(0,0,width,tall))
        hung=self.hung
        if hung.scene:
            wall=hung.crop(c,width,c.winfo_height())
            hung.line(wall,([(38,-12),(38,wall.height+12)],2,1))
            c.wall=ImageTk.PhotoImage(wall,master=c)
            c.create_image(0,c.canvasy(0),image=c.wall,anchor='nw',tags='wall')
        paper,dark=paper_tone(),self.raised
        self.list_look={True:str(paper.bg),False:str(dark.bg)}
        for i,(n,k) in enumerate(self.jobs):
            here=i==self.index
            t=paper if here else dark
            x,y=6 if here else 8+i%2*(4 if self.small else 10),i*row+9
            w,h=self.flag_size(here)
            who='' if k=='disc_set' else n
            def sheet():
                photo,pad=self.flag_photo(who,here)
                c.create_image(x-pad,y-pad,image=photo,anchor='nw')
            plain_box=ruled(self.named('.flag'),'background','border') or theme.look(self.named('.flag'),'on' if here else '').fill
            if not plain_box:sheet()
            own=self.flag_box(c,x,y,w,h,here,'' if not plain_box else t.bg,None if here else css.Edge(1,'solid',css.color(str(t.accent))),lambda:None)
            face=self.flag_face(who) if plain_box else None
            if face:c.create_image(x+8+FACE[self.small]//2,y+h//2,image=face)
            left=x+(FACE[self.small]+(16 if self.small else 20) if self.app.records.assets.source(who) is not None else 18)
            edited=(n,k) in self.sheets and self.sheets[n,k].dirty
            name=n if k=='disc_set' else ck.display(n)
            for part,text,dy,ink,font in (('.name',name,h*(.36 if self.small else .4),t.fg,(ZEN,-15)),('.note',self.field_title(k)+(' •' if edited else ''),h*(.36 if self.small else .4)+(18 if self.small else 25),t.accent if here else t.muted,(SANS,-12,'bold'))):
                # Long names get smaller before they are cut off.
                self.flag_words(c,left,y+dy,part,text,ink,self.fitted(text,font,x+w-10-left),here,x+w-8,own)
            if here and c.focus_get() is c:c.create_line(left,y+h*.84,x+w-16,y+h*.84,fill=t.accent,width=2)
        c.tag_raise('border')

    def fitted(self,text,font,room):
        family,size,*style=font
        while size<-10 and fonts.Font(root=self.list,font=(family,size,*style)).measure(text)>room:size+=1
        return family,size,*style
