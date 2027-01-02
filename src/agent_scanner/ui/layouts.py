"""The dashboard: a few pieces that the stylesheet picks and arranges. Scanner state and callbacks stay in desktop.App."""
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import ASSETS
from agent_scanner.ui import boxes, build_view, lettering, playback, portraits, theme
from agent_scanner.ui.agent_table import Table
from agent_scanner.ui.formatting import SLOTS, describe, when
from agent_scanner.ui.planet import Planet
from agent_scanner.ui.painter import MONO, SANS, TABS, blend
from agent_scanner.ui.scan_bar import BAR, ScanBar
from agent_scanner.ui.showcase import AROUND, ON_STAGE, Showcase
from agent_scanner.ui.steady import steady

# How tall a piece is when its row is auto.
SUMMARY=78
DECK=128

def check_mark(color,size=23):
    """A smooth check mark in the middle of a box. A canvas would draw it with rough edges."""
    z=8
    im=Image.new('L',(size*z,size*z))
    pen=ImageDraw.Draw(im)
    points=[(size/2*z+x*z,size/2*z+y*z) for x,y in ((-5.4,.4),(-1.8,4),(5.4,-4))]
    pen.line(points,255,round(2.6*z),joint='curve')
    for x,y in points:pen.ellipse((x-1.3*z,y-1.3*z,x+1.3*z,y+1.3*z),255)
    mark=Image.new('RGBA',(size,size),color)
    mark.putalpha(im.resize((size,size),Image.Resampling.LANCZOS))
    return mark

class Layout(Showcase,Planet,Table,ScanBar):
    def __init__(self,app,canvas=None):
        # The agent under the mouse, shown before it is picked.
        self.peek=None
        self.peek_job=None
        self.path=None
        self.page=0
        self.focus=None
        self.frames={}
        self.zoom={}
        self.only_flagged=False
        self.keys=[]
        self.dated=(None,None,'')
        self.sticker=None
        # The check mark in chosen boxes, and its color.
        self.mark_photo=None,None
        # The colors the sticker and reels were drawn in.
        self.version=0
        self.pages=1
        self.areas=[]
        self.choices=[]
        # The table: lines, the first one on screen, how many fit, sort column and closed groups.
        self.rows=[]
        self.top=0
        self.fits=1
        self.sort=(None,False)
        self.closed=set()
        self.job=None
        self.resize=None
        self.visible=False
        self.search_focus=False
        super().__init__(app,canvas or tk.Canvas(app.root,highlightthickness=0,bd=0))
        self.player=playback.Player(self)

    def widgets(self):
        super().widgets()
        app,c=self.a,self.c
        self.buttons['list_scroll']=self.list_scroll=ttk.Scrollbar(c,command=self.scroll_list)
        self.search=tk.StringVar()
        self.entry=tk.Entry(c,textvariable=self.search,relief='flat',font=(SANS,-14))
        self.search.trace_add('write',self.filter)
        self.entry.bind('<Escape>',lambda e:self.search.set(''))
        self.hint=tk.Label(self.entry,text='Find agent',bd=0,font=(SANS,-14),cursor='xterm')
        self.hint.bind('<Button-1>',lambda e:self.entry.focus_set())
        def searching(on):
            self.search_focus=on
            self.refresh()
        self.entry.bind('<FocusIn>',lambda e:searching(True))
        self.entry.bind('<FocusOut>',lambda e:searching(False))
        c.bind('<Configure>',lambda e:self.refresh(75))
        c.bind('<Button-1>',self.click)
        c.bind('<Motion>',self.hover)
        c.bind('<Leave>',lambda e:self.preview(None))
        c.bind('<MouseWheel>',lambda e:self.flip(-1 if e.delta>0 else 1))
        for v in (app.status,app.meta,app.elapsed,app.remaining,app.mode,app.option):
            v.trace_add('write',self.refresh)

    def reset(self):
        self.page=self.top=0
        self.focus=self.active=None
        self.search.set('')
        self.only_flagged=False
        self.step=''
        self.disc=-1
        self.preview(None)
        self.images.clear()
        self.zoom.clear()
        self.path=self.a.records.path

    def filter(self,*args):
        self.preview(None)
        self.page=self.top=0
        self.refresh()

    def toggle_flagged(self):
        self.only_flagged=not self.only_flagged
        self.filter()

    def flip(self,n):
        if theme.look('.roster').get('--layout')=='table':
            self.scroll_list('scroll',3*n)
            return
        self.preview(None)
        self.page=max(0,min(self.pages-1,self.page+n))
        self.refresh()

    def hit(self,e):
        return next((n for x,y,w,h,n in self.areas if x<=e.x<x+w and y<=e.y<y+h),None)

    def hover(self,e):
        n=self.hit(e)
        self.c.configure(cursor='hand2' if n else '')
        if not self.a.running and theme.look('.roster').get('--layout')=='list':self.preview(n[1] if isinstance(n,tuple) else n)

    def preview(self,n):
        if self.peek_job:
            self.c.after_cancel(self.peek_job)
            self.peek_job=None
        def apply():
            self.peek_job=None
            self.peek=n
            self.refresh()
        if self.peek!=n:
            if n:self.peek_job=self.c.after(160,apply)
            else:apply()

    def click(self,e):
        n=self.hit(e)
        if isinstance(n,tuple):
            if n[0]=='check':self.a.toggle_agent(n[1])
            elif n[0]=='press':self.buttons[n[1]].invoke()
            else:self.browse(*n)
        elif n:
            # The first click picks an agent. Clicking the picked one opens their build.
            again=self.a.running or n==self.active
            self.preview(None)
            self.active=self.active if self.a.running else n
            self.refresh()
            if again and self.a.records.cache.get(('characters',n)):build_view.open_build(self,n)

    def show(self):
        a=self.a
        with steady(a):
            if a.page:a.page.close(False)
            a.header.hide()
            self.visible=True
            self.c.pack(fill='both',expand=True)
            self.refresh()

    def hide(self):
        if getattr(self,"build",None):self.build.close()
        self.player.stop()
        self.preview(None)
        self.visible=False
        self.c.pack_forget()

    def refresh(self,*args):
        if not self.visible:return
        if args==(75,):
            if self.resize:self.c.after_cancel(self.resize)
            self.resize=self.c.after(75,self.resized)
        elif self.job is None:
            self.job=self.c.after(50,self.draw)

    def resized(self):
        self.resize=None
        self.refresh()

    def art(self,n,x,y,w,h,center=(.5,.5)):
        if not self.a.artwork:return
        if n not in self.frames:
            try:
                with Image.open(ASSETS/(n+'.jpg')) as im:self.frames[n]=im.copy()
            except OSError:return
        self.image(n,self.frames[n],x,y,w,h,True,center)

    def checkbox(self,n,x,y):
        on=self.a.checks[n].get()
        self.box(x,y,22,22,self.accent if on else self.bg,self.accent if on else self.fg)
        if not on:return
        key=str(self.bg)
        if self.mark_photo[0]!=key:self.mark_photo=key,self.photo(check_mark(key))
        self.c.create_image(x,y,image=self.mark_photo[1],anchor='nw')

    def match(self):
        """Find the agents to list. Returns the search text and every flagged agent."""
        a=self.a
        query=self.search.get().casefold().strip()
        flagged=[n for n in self.names if self.flag(n)]
        self.keys=[n for n in (flagged if self.only_flagged else self.names) if query in ck.display(n).casefold() or query in n.casefold()]
        self.choices=[n for n in self.keys if n in a.checks] if a.mode.get()==2 and not a.running else []
        return query,flagged

    def tools(self,x,y,w):
        """Filters, search and paging above the agents. Returns the height used."""
        a=self.a
        query,flagged=self.match()
        choices=self.choices
        if not self.names:return 0
        xx=x
        on=self.only_flagged
        if flagged or on:
            for key,title,active in (('all',f'All ({len(self.names)})',not on),('flagged',f'Flagged ({len(flagged)})',on)):
                width=self.measure(title,13)+22
                self.button(key,xx,y,width,30,title,self.c.focus_set if key=='all' and active else self.toggle_flagged,
                            self.fg if active else None,self.bg if active else None,size=13)
                xx+=width+8
        if choices:
            clear=all(a.checks[n].get() for n in choices)
            self.button('check',xx,y,112,30,('Clear ' if clear else 'Select ')+('shown' if query or on else 'all'),lambda:a.select_all(not clear,choices),size=13)
            xx+=120
        # A narrow list puts the search on its own row.
        split=x+w-xx<218
        if split:xx,y=x,y+38
        left=max(xx,x+w-300) if not split else x
        width=x+w-left-106
        xx,_,inside,_=self.part('.search',left,y,width,30)
        # Typing happens in a plain field, so keep it out of round corners.
        corner=(theme.look('.search').border_radius or 0)//3
        edge=max(s.width for s in boxes.sides(theme.look('.search')))
        self.search_field(xx+corner,y+edge,inside-2*corner,30-2*edge)
        self.pager=(x+w,y)
        return 76 if split else 38

    def search_field(self,x,y,w,h,hint=True):
        """The search box itself. hint says what it is for, when nothing beside it does."""
        look=theme.look('.search')
        back=theme.solid(look.fill,self.bg) if look.fill and not look.layers else self.card
        ink=theme.readable(theme.solid(look.color),back)
        face=self.font_of(look,look.font_size or (14 if hint else 13))
        self.entry.configure(bg=back,fg=ink,insertbackground=ink,font=face)
        self.entry.place(x=x,y=y,width=w,height=h)
        self.used_entry=True
        self.hint.configure(bg=back,fg=theme.readable(self.muted,back),font=face)
        if not hint or self.search.get() or self.search_focus:self.hint.place_forget()
        else:self.hint.place(x=6,rely=.5,anchor='w')

    def scrollbar(self,x,y,w,h,first,last):
        self.list_scroll.place(x=x,y=y,width=w,height=h)
        self.list_scroll.set(first,last)
        self.used.add('list_scroll')

    def paging(self,count):
        """Agents on this page, when it has room for count."""
        self.pages=max(1,(len(self.keys)+count-1)//count)
        self.page=min(self.page,self.pages-1)
        if self.focus in self.keys:
            self.page=self.keys.index(self.focus)//count
            self.focus=None
        if self.names:
            x,y=self.pager
            self.button('back',x-97,y,26,30,'‹',lambda:self.flip(-1),enabled=self.page>0)
            self.text(x-48.5,y+15,f'{self.page+1}/{self.pages}',12,self.fg,MONO,width=43,anchor='center')
            self.button('next',x-26,y,26,30,'›',lambda:self.flip(1),enabled=self.page+1<self.pages)
        return self.keys[self.page*count:][:count]

    def nothing(self,x,y,w):
        """What to show when there are no agents to list."""
        if self.names:
            self.text(x,y+18,'No matches' if self.search.get().strip() else 'No flagged agents',17,self.muted)
            return
        self.text(x,y+18,'No agents yet',19,self.fg,width=w)
        self.text(x,y+46,'Start a scan, or import one you have.',14,self.muted,width=w)
        self.button('empty import',x,y+68,118,38,'Import…',self.a.show_import)

    def flag(self,n):
        return self.a.records.cache.get(('characters',n),({},(),False))[2]

    def state(self,n):
        """Status key, its word and its color."""
        a=self.a
        record,_,warn=a.records.cache.get(('characters',n),({},(),False))
        state=a.records.states.get(n,'complete' if record else 'pending')
        if warn and state not in ('pending','scanning'):state='review'
        if not a.running and state=='scanning':state='pending'
        color={'complete':theme.Fixed(theme.token('--good')),'pending':self.muted,'review':self.warn,'failed':self.warn}.get(state,self.accent)
        word={'scanning':'Live','pending':'Waiting','complete':'Saved','review':'Review','failed':'Failed'}.get(state,state.title())
        return state,word,color

    def look_state(self,n,state):
        """What the stylesheet calls the state an agent is in."""
        name={'review':'review','failed':'review','pending':'waiting','scanning':'reading'}.get(state)
        return (('picked',) if n==self.shown else ())+((name,) if name else ())

    def say_status(self,x,y,word,states,color,**more):
        """An agent's status, in its own color unless the style has another one."""
        self.say('.agent .status',x,y,word,*states,color=None if theme.own('.agent .status','color',*states) else color,**more)

    def checkable(self,n):
        return not self.a.running and self.a.mode.get()==2 and n in self.a.checks

    def target(self,n,x,y,w,h,beside=False):
        """Make an agent clickable, with a checkbox in Update by name."""
        # Listed ahead of the agent's own area, so the box wins the click.
        if self.checkable(n):
            self.areas.append((x,y,min(36,w),h if beside else 36,('check',n)))
            self.checkbox(n,x+(0 if beside else min(7,(w-22)/2)),y+(h/2-10 if beside else 7))
        self.areas.append((x,y,w,h,n))

    def facts(self,n):
        rec=self.a.records.cache.get(('characters',n),({},))[0]
        if not rec:return 'Not saved yet'
        eq=rec.get('equipment',{})
        discs=sum(bool(eq.get(k)) and eq[k].get('status')!='missing' for k in SLOTS)
        level=rec.get('level')
        return (f'Lv. {level}, ' if level else '')+f"{discs} disc{'' if discs==1 else 's'} saved"

    def open_button(self,x,y,w,h):
        n=self.shown
        self.button('build',x,y,w,h,'Open build',lambda:build_view.open_build(self,n),enabled=bool(self.a.records.cache.get(('characters',n))),part='.poster .button')

    def follow(self):
        step=super().follow()
        found=sum(self.state(n)[0] in ('review','failed') for n in self.a.records.states)
        self.found='No flags so far' if not found else f"{found} agent{'' if found==1 else 's'} flagged so far"
        return step

    def queue(self):
        """Agents beside the current one. A new scan cannot know who comes next."""
        states=self.a.records.states
        pending=[n for n,s in states.items() if s=='pending']
        if pending:return 'Up next',pending
        return 'Just saved',[n for n in reversed(states) if states[n] not in ('pending','scanning')]

    def saved(self):
        """When this scan last changed."""
        path=self.a.records.path
        if path!=self.dated[0] or self.a.records.queue is not self.dated[1]:
            try:text='Saved '+when(path.stat().st_mtime)
            except (OSError,AttributeError):text=''
            self.dated=path,self.a.records.queue,text
        return self.dated[2]

    def review_text(self):
        n=sum(self.flag(n) for n in self.names)
        return f"{n} need{'s' if n==1 else ''} review" if n else 'Nothing to review'

    # Arranging the pieces

    def dashboard(self):
        """Everything on the page, in the order it is stacked."""
        w,h=self.w,self.h
        head=self.top_height()
        kind=theme.look('.top').get('--layout')
        self.mark('.window',0,0,w,h)
        content=None
        if self.on_planet():
            # The stage fills the window, so it goes under everything else.
            content=self.part('.dashboard',0,head,w,h-BAR-head)
            self.set_stage(*self.places(*content)['poster'])
        self.pattern(head)
        if kind=='banner':self.banner(head)
        else:self.masthead(head)
        bar=theme.look('.scan').get('--layout')
        # The open tab's page runs down to the status line, around the form fields.
        if kind=='tabs':self.bevel(12,TABS-1,w-24,h-TABS-27 if bar=='fields' else h-TABS-BAR-6)
        if self.live:self.follow()
        x,y,w,h=content or self.part('.dashboard',0,head,w,h-BAR-head)
        scanning=theme.look('.dashboard').get('--scanning')
        if self.live and scanning in ('map','tape'):(self.map_scan if scanning=='map' else self.tape_scan)(x,y,w,h)
        else:
            places=self.places(x,y,w,h)
            self.placed=places
            # Someone on stage stands in front of the list, and the rest beside it.
            stage='poster' in places and theme.look('.poster').get('--layout') in ON_STAGE
            if stage:self.behind(places)
            elif 'poster' in places:self.poster(*places['poster'])
            if self.live and scanning=='preview':self.capture_scan(*self.beside(places))
            else:
                if 'headline' in places:self.headline(*places['headline'])
                self.roster(*places['roster'])
            if stage:self.in_front(places)
        self.scan_bar()

    def pattern(self,head):
        kind=theme.look('.window').get('--pattern')
        if kind=='grid':
            for x in range(0,self.w,42):self.c.create_line(x,0,x,self.h,fill=self.card)
            for y in range(0,self.h,42):self.c.create_line(0,y,self.w,y,fill=self.card)
        elif kind=='dots':
            for y in range(head,self.h,9):self.c.create_line(0,y,self.w,y,fill=self.card,dash=(1,8))

    def places(self,x,y,w,h):
        """Where each piece goes, as {name: (x, y, width, height)}."""
        look=theme.look('.dashboard')
        grid=look.grid_template
        down,across=look.gap or (0,0)
        poster=theme.look('.poster').get('--layout')
        auto={'headline':max(SUMMARY,(theme.look('.count').font_size or 0)+2),'poster':DECK if poster=='deck' else 300}
        tall=[max((auto.get(n,0) for n,(r,_,rows,_) in grid.areas.items() if r==i and rows==1),default=0) for i in range(len(grid.rows))]
        rows=share(grid.rows,h,down,tall)
        columns=share(grid.columns,w,across,[0]*len(grid.columns))
        if 'poster' in grid.areas and poster=='cutout':
            # A standing portrait is never wider than its height allows. Whatever is beside it gets the rest.
            r,c,deep,wide=grid.areas['poster']
            most=int((sum(rows[r:r+deep])+down*(deep-1))*.66)
            if wide==1 and len(columns)>1 and columns[c]>most:
                spare=columns[c]-most
                columns[c]=most
                others=[i for i,size in enumerate(grid.columns) if i!=c and size[0]=='fr'] or [1 if c==0 else c-1]
                for i in others:columns[i]+=spare/len(others)
        found={}
        for name,(r,c,deep,wide) in grid.areas.items():
            left,top=round(x+sum(columns[:c])+across*c),round(y+sum(rows[:r])+down*r)
            found[name]=left,top,round(x+sum(columns[:c+wide])+across*(c+wide-1))-left,round(y+sum(rows[:r+deep])+down*(r+deep-1))-top
        self.sides=None
        if theme.look('.roster').get('--layout')=='wings' and 'poster' in found:
            a,b,u,v=found['roster']
            left,top,wide,tall=found['poster']
            if top<b+v and top+tall>b:
                # Half of the list moves to the other side of the portrait.
                start,end=min(a,left),max(a+u,left+wide)
                half=int((end-start-wide)/2-across)
                found['poster']=start+half+across,top,wide,tall
                self.sides=[(start,half),(end-half,half)]
        return found

    def beside(self,places):
        """All the room that is not the portrait's."""
        rest=[places[n] for n in ('headline','roster') if n in places]
        left,top=min(p[0] for p in rest),min(p[1] for p in rest)
        right,bottom=max(p[0]+p[2] for p in rest),max(p[1]+p[3] for p in rest)
        if 'poster' in places:
            x,y,w,h=places['poster']
            if x<right and x+w>left and y<bottom and y+h>top:return places['roster']
        return left,top,right-left,bottom-top

    def banner(self,height):
        """Key art behind the sticker and the page links."""
        self.part('.top',0,0,self.w,height)
        # A style with a background of its own does not get the key art.
        if theme.look('.top').layers:self.player.size=None
        else:
            # Only a deck covers the lower edge. Words would be lost on it.
            deck=theme.look('.dashboard').get('--scanning')=='tape' if self.live and theme.look('.dashboard').get('--scanning')!='same' else \
                theme.look('.poster').get('--layout')=='deck' and theme.look('.dashboard').grid_template.areas.get('poster',(1,))[0]==0
            self.player.banner(self.w,height,35 if deck else 0)
        left=self.nav(31)
        wide=min(330,int((height-9)*1.65),left-34)
        if theme.look('.title').display is False:return
        if not self.sticker or self.sticker[0]!=wide:self.sticker=wide,self.photo(lettering.sticker(wide))
        self.c.create_image(22,7,image=self.sticker[1],anchor='nw')
        self.mark('.title',22,7,wide,wide*.55)

    # The portrait

    def poster(self,x,y,w,h):
        kind=theme.look('.poster').get('--layout')
        {'facts':self.fact_sheet,'sheet':self.sheet,'deck':self.deck,'planet':self.on_stage}.get(kind,self.cutout)(x,y,w,h)

    def figure(self,n):
        return self.a.records.assets.figure(n) if n and self.a.artwork else None

    def cutout(self,x,y,w,h):
        """A figure standing in front of the background, over a caption."""
        name=self.active if self.live else self.shown
        x,y,w,h=self.part('.poster',x,y,w,h)
        foot=66 if self.live else 108
        im=self.figure(name)
        if im is None and self.a.artwork:self.art('soldier',x,y,w,h-foot)
        elif im is not None:self.image('featured',im,x+3,y+12,w-6,h-foot-14,False)
        self.part('.poster .info',x,y+h-foot,w,foot)
        if self.live:
            self.say('.poster p',x+12,y+h-49,'Now reading' if self.active else 'New issue',width=w-22)
            self.say('.poster h2',x+12,y+h-23,self.agent,width=w-22,shrink=True)
        elif name:
            self.say('.poster h2',x+12,y+h-86,ck.display(name),width=w-22,shrink=True)
            self.say('.poster p',x+12,y+h-57,self.facts(name),width=w-22)
            self.open_button(x+12,y+h-41,w-24,30)
        else:self.say('.poster h2',x+12,y+h-54,'No scan yet',width=w-22)

    def fact_sheet(self,x,y,w,h):
        """The name, the figure, then a line for everything saved."""
        x,y,w,h=self.part('.poster',x,y,w,h)
        n=self.active if self.live else self.shown
        if not n:
            self.say('.poster p',x+15,y+29,'Getting ready…' if self.live else 'No agent selected',size=16,width=w-30)
            return
        rec=self.a.records.cache.get(('characters',n),({},))[0]
        eq=rec.get('equipment') or {}
        engine=eq.get('engine') or {}
        rows=[('W-Engine',('Missing' if engine.get('status')=='missing' else 'Saved') if engine else '—'),
              ('Drive Discs',str(sum(bool(eq.get(k)) and eq[k].get('status')!='missing' for k in SLOTS))+' / 6' if eq else '—')]
        rows+=[(title,describe(k,rec.get(k))) for k,title in (('mindscapes','Mindscape'),('potential_vision','Potential'),('skins','Skins'))]
        if self.live:rows=[]
        base=y+h-(55+len(rows)*27 if rows else 0)
        im=self.figure(n)
        if im is not None:self.image('featured',im,x+7,y+75,w-14,base-y-81,False)
        self.say('.poster h2',x+13,y+33,ck.display(n),width=w-26)
        level=rec.get('level')
        if self.live:self.say('.poster p',x+14,y+63,'Paused' if self.a.paused else self.step or 'Getting ready',width=w-28)
        else:self.say('.poster p',x+14,y+63,f'Level {level}' if level else 'Not saved yet',width=w-28)
        if not rows:return
        self.part('.poster .info',x,base-4,w,y+h-base+4)
        ink=theme.solid(theme.look('.poster .info').color)
        for i,(k,v) in enumerate(rows):
            self.say('.poster p',x+13,base+13+i*27,k)
            self.say('.poster p',x+w-13,base+13+i*27,v,width=w/2-13,anchor='e',color=ink)
            self.box(x+13,base+26+i*27,w-26,1,self.line)
        self.open_button(x+13,y+h-43,w-26,32)

    def reels(self,x,y,w):
        """The cassette window. Tape moves from one reel to the other as the scan goes on."""
        deck=theme.Fixed(theme.token('--deck'))
        self.box(x,y,w,72,deck,r=36)
        for cx in (x+38,x+w-38):self.player.reel(cx,y+36)
        if w>190:self.meter(x+76,y+30,w-152,theme.shade('--deck','#101012','#514948'),theme.Fixed(theme.token('--first')))

    def deck(self,x,y,w,h):
        """A wide tape deck with the agent's name on the label."""
        n=self.active if self.live else self.shown
        self.part('.poster',x,y,w,h)
        mid=y+(h-DECK)//2
        self.part('.poster .info',x+12,y+12,w-24,h-24)
        ink=theme.solid(theme.look('.poster .info').color)
        whole=w+36
        stripe=x-18+int(whole*.45)
        art=min(180,int(whole*.17))
        im=self.figure(n)
        if im is not None:self.image('featured',im,stripe-art-8,y+13,art,h-26,center=(.5,0))
        room=stripe-x+18-(art+18 if im is not None else 10)-46
        left=x+28
        self.say('.poster p',left,mid+31,('Now playing' if self.live else 'Loaded') if n else 'Tape deck')
        self.say('.poster h2',left,mid+64,ck.display(n) if n else 'Loading' if self.live else 'Empty',width=room,shrink=True)
        self.say('.poster p',left,mid+97,self.step if self.live else self.facts(n) if n else 'No scan yet',width=room,color=ink)
        for j,name in enumerate(('--second','--first')):self.box(stripe+j*9,y+12,6,h-24,theme.Fixed(theme.token(name)))
        tape=min(320,int(whole*.26))
        left=stripe+30;room=x+w-28-tape-left-12
        if n and not self.live:
            count=len(self.names)
            self.say('.poster p',left,mid+32,f"{count} agent{'' if count==1 else 's'}",width=room,size=16,color=ink)
            flagged=any(map(self.flag,self.names))
            self.say('.poster p',left,mid+55,self.review_text(),width=room,color='#a3125a' if flagged else None)
            self.open_button(left,mid+74,min(118,room),30)
        self.reels(x+w-28-tape,mid+28,tape)

    # The summary and the list

    def headline(self,x,y,w,h):
        """How many agents there are, and when they were saved."""
        if theme.look('.headline').get('--layout')=='name':return self.name_banner(x,y,w,h)
        if theme.look('.headline').get('--layout')=='details':
            self.details(x,y,w,h)
            return
        x,y,w,h=self.part('.headline',x,y,w,h)
        if not self.names:return
        if self.live:count,title,note=self.count,self.step or 'Getting ready',self.found
        else:
            count=str(len(self.names))
            title='Agent on file' if count=='1' else 'Agents on file'
            note='.  '.join(t for t in (self.saved(),self.review_text()) if t)
        self.summary(x,y,w,count,title,note)

    def summary(self,x,y,w,count,title,note,scale=1):
        size=round((theme.look('.count').font_size or 76)*scale)
        shown=self.say('.count',x,y+max(32,size*.42),count,size=size,width=w*.6,shrink=True) if count else 0
        xx=x+shown+(16 if shown else 0)
        self.say('.headline h3',xx,y+20,title,width=x+w-xx)
        self.say('.headline p',xx,y+48,note,width=x+w-xx)

    def roster(self,x,y,w,h):
        kind=theme.look('.roster').get('--layout')
        if kind=='table':
            self.table(x,y,w,h)
            return
        x,y,w,h=self.part('.roster',x,y,w,h)
        if kind in AROUND:
            getattr(self,kind)(x,y,w,h)
            return
        if kind=='faces':
            self.faces(x,y,w,h)
            return
        if kind=='shelf':x,w=x+4,w-8
        used=self.tools(x,y,w)
        if not self.names:
            self.nothing(x,y+4,w)
            return
        used+={'cards':4,'shelf':2}.get(kind,6)
        {'cards':self.cards,'shelf':self.shelves}.get(kind,self.lines_of)(x,y+used,w,h-used)

    def fit(self,w,h,least,most,small,gap,columns):
        """Columns and rows of agents, with their sizes."""
        across,down=gap[1],gap[0]
        look=theme.look('.agent')
        cols=theme.look('.roster').get('--columns') or columns
        # No column may be too narrow for a name.
        cols=max(1,min(cols,int((w+across)//small)))
        if look.height:
            unit,value=look.height
            tall=max(28,min(h,value if unit=='px' else value*h))
            rows=max(1,int((h+down)//(tall+down)))
        else:
            rows=max(1,int((h+down)//(least+down)))
            tall=min(most,(h+down)/rows-down)
        return cols,rows,(w+across)//cols-across,int(tall)

    def lines_of(self,x,y,w,h):
        """Agents in columns, one line each."""
        gap=theme.look('.roster').gap or (0,16)
        cols,rows,ww,rh=self.fit(w,h,46,66,170,gap,3 if w>=900 else 2)
        shown=self.paging(cols*rows)
        if not shown:self.nothing(x,y,w)
        for i,n in enumerate(shown):
            x0,y0=x+i%cols*(ww+gap[1]),y+i//cols*(rh+gap[0])
            state,word,color=self.state(n)
            states=self.look_state(n,state)
            look=theme.look('.agent',*states)
            self.part('.agent',x0,y0,ww,rh,*states)
            left,right=x0+look.get('padding-left',0),x0+ww-look.get('padding-right',0)
            number=theme.look('.agent .number',*states).display is not False
            box=self.checkable(n)
            if not box and number:self.say('.agent .number',left,y0+rh/2+1,str(self.page*cols*rows+i+1),*states,width=26)
            inside=left+30 if number or box else left
            ph=rh-10;pw=min(int(ph*1.7),int(ww*.32))
            photo=self.a.records.assets.source(n)
            if photo:self.image(('agent',n),photo,inside,y0+6,pw,ph,center=portraits.center(photo))
            end=self.size_of('.agent .status',word,*states) if state!='complete' else 0
            size=min(theme.look('.agent .name',*states).font_size or 27,max(11,int(rh*.46)))
            self.say('.agent .name',inside+pw+10,y0+rh/2+1,ck.display(n),*states,size=size,width=right-inside-pw-18-end)
            if end:self.say_status(right,y0+rh/2+1,word,states,color,anchor='e')
            self.target(n,x0,y0,ww,rh,True)

    def cards(self,x,y,w,h):
        gap=theme.look('.roster').gap or (8,8)
        cols,rows,ww,hh=self.fit(w,h,60,84,130,gap,max(2,int((w+8)//196)))
        shown=self.paging(cols*rows)
        if not shown:self.nothing(x+2,y,w-4)
        for i,n in enumerate(shown):
            x0,y0=x+i%cols*(ww+gap[1]),y+i//cols*(hh+gap[0])
            state,word,color=self.state(n)
            states=self.look_state(n,state)
            self.part('.agent',x0,y0,ww,hh,*states)
            photo=self.a.records.assets.source(n)
            pw=min(84,int(ww*.4))
            if photo:self.image(('agent',n),photo,x0+5,y0+5,pw,hh-10,center=portraits.center(photo))
            size=theme.look('.agent .name',*states).font_size or 14
            # Large names push the status down with them.
            step=max(0,(size-14)/4)
            self.say('.agent .name',x0+pw+14,y0+hh/2-9-step,ck.display(n),*states,width=ww-pw-20)
            self.say_status(x0+pw+14,y0+hh/2+11+step,word,states,color,width=ww-pw-20)
            self.target(n,x0,y0,ww,hh)

    def shelves(self,x,y,w,h):
        """Every agent as a tape on a shelf, spine out."""
        room=w-8
        # As few shelves as fit everyone, so the names have the most height.
        most=max(1,h//108)
        rows=next((r for r in range(1,most) if room//40*r>=len(self.keys)),most)
        # Widen the spines to fill the shelves, but never past what the names need.
        spine=max(30,min(62,room*rows//max(1,len(self.keys)+rows-1)))
        cols=room//spine
        shown=self.paging(cols*rows)
        if not shown:
            self.nothing(x+4,y,w)
            return
        rh=min(168,h//rows)
        for r in range(rows):self.shelf(x,y+r*rh,w,rh-9,shown[r*cols:][:cols],spine)

    def shelf(self,x,y,w,h,names,spine):
        self.box(x,y,w,h-9,theme.shade('--deck','#101012','#19171a') if self.a.dark.get() else self.line)
        for i,n in enumerate(names):
            x0=x+4+i*spine
            drop=(0,3,1,2)[i%4]
            y0,ww,hh=y+drop,spine-3,h-9-drop
            if n==self.shown and not self.live and not theme.special('.agent','picked'):
                # This tape is in the deck, so its place on the shelf is empty.
                self.c.create_rectangle(x0,y0,x0+ww,y0+hh,outline=self.muted,dash=(3,3))
            else:
                states=self.look_state(n,self.state(n)[0])
                self.part('.agent',x0,y0,ww+1,hh+1,*states)
                ph=min(int(ww*.9),int(hh*.34))
                photo=self.a.records.assets.source(n)
                if photo:self.image(('spine',n),photo,x0,y0,ww,ph,center=portraits.center(photo))
                else:ph=0
                size=max(11,min(theme.look('.agent .name',*states).font_size or 15,spine//3+1))
                self.say('.agent .name',x0+ww/2,y0+ph+5,ck.display(n),*states,size=size,width=hh-ph-9,angle=270)
            self.target(n,x0,y0,ww,hh)
        self.box(x,y+h-9,w,9,theme.Fixed(theme.token('--shelf')))
        self.box(x,y+h-9,w,2,theme.shade('--shelf','#8a5a2b','#c98a3c'))

    # While a scan runs

    def capture_scan(self,x,y,w,h):
        """The latest capture, with who is next under it."""
        self.part('.headline',x,y,w,SUMMARY)
        self.summary(x,y,w,self.count,self.step or 'Getting ready',self.found,.92)
        self.capture(x,y+78,w+1,h-78-91)
        title,names=self.queue()
        yy=y+h-78
        self.text(x,yy+10,title,14,self.muted)
        if not names:self.text(x,yy+42,'Agents appear here once they are saved.',14,self.muted,width=w)
        size=min(112,(w+8)//max(4,w//112))
        for i,n in enumerate(names[:(w+8)//size]):
            photo=self.a.records.assets.source(n)
            x0=x+i*size
            self.box(x0,yy+24,size-8,54,self.card)
            if photo:self.image(('strip',n),photo,x0,yy+24,size-8,54,center=portraits.center(photo))
            else:self.text(x0+8,yy+51,ck.display(n),12,self.fg,width=size-20)
            if self.state(n)[0] in ('review','failed'):self.box(x0,yy+74,size-8,4,self.warn)
            self.areas.append((x0,yy+24,size-8,54,n))

    def panel(self,part,x,y,w,h,title=''):
        self.part(part,x,y,w,h)
        if title:self.text(x+14,y+21,title,15,self.accent,MONO,w-28)

    def map_scan(self,x0,y,w,h):
        """A square for every agent, the capture, and the log."""
        step='Paused' if self.a.paused else self.step or 'Getting ready'
        whole=w+40
        left=max(196,min(300,int(whole*.22)));right=max(196,min(330,int(whole*.24)))
        states=self.a.records.states
        total=max(self.a.clock.total if self.a.clock else 0,len(states))
        saved=blend(self.accent,self.bg,.45)
        self.panel('.roster',x0,y,left,h,'Scan map')
        # The largest squares that fit the whole roster.
        room=h-154
        cols=next((c for c in range(6,40) if (total+c-1)//c*((left-24)/c)<=room),40)
        cell=(left-24)/cols
        names=list(states)
        for i in range(total):
            n=names[i] if i<len(names) else None
            state=self.state(n)[0] if n else ''
            xx,yy=x0+12+i%cols*cell,y+42+i//cols*cell
            fill={'scanning':self.accent,'complete':saved,'review':self.warn,'failed':self.warn}.get(state,self.bg)
            self.box(xx,yy,cell-4,cell-4,fill,self.line)
            if state not in ('','pending','scanning'):self.areas.append((xx,yy,cell-4,cell-4,n))
        kinds=[self.state(n)[0] for n in names]
        flagged=kinds.count('review')+kinds.count('failed')
        for i,(count,word,color) in enumerate(((kinds.count('complete'),'saved',saved),(flagged,'flagged',self.warn),
                (kinds.count('scanning'),'reading now',self.accent),(max(0,total-len(names)+kinds.count('pending')),'waiting',self.bg))):
            yy=y+h-92+i*22
            self.box(x0+12,yy-5,10,10,color,self.line)
            self.text(x0+30,yy,f'{count} {word}',13,self.fg,MONO,left-44)
        x=x0+left+12;mid=w-left-right-24
        self.panel('.poster',x,y,mid,h)
        self.say('.poster h2',x+14,y+32,self.agent,width=mid-28,size=min(38,theme.look('.poster h2').font_size or 38))
        self.text(x+14,y+62,step,14,self.accent,MONO,mid-28)
        stages=(('Details',0,.05),('Stats',.05,.14),('Equipment',.14,.6),('Checks',.6,1))
        sw=(mid-28+6)/4
        for i,(title,a,b) in enumerate(stages):
            xx=x+14+i*sw
            self.box(xx,y+80,sw-6,5,self.line)
            done=max(0,min(1,(self.reading-a)/(b-a)))
            if done:self.box(xx,y+80,(sw-6)*done,5,self.accent)
            self.text(xx,y+97,title,12,self.fg if a<=self.reading<b else self.muted,width=sw-6)
        self.capture(x+14,y+112,mid-27,h-125)
        x=x0+w-right
        self.panel('.roster',x,y,right,h,'Event log')
        lines=max(1,(h-48)//23)
        for i,v in enumerate(self.a.log.get(f'end-{lines+1}l','end-1c').splitlines()[-lines:]):
            # The panel is narrow, so leave out the agent count and, if need be, the time.
            stamp,_,message=v.partition('  ')
            if '•' in message and message.lstrip()[:1].isdigit():message=message.partition('•')[2]
            message=' '.join(message.split()) if message else stamp
            self.text(x+14,y+50+i*23,message if right<260 or message==stamp else stamp+' '+message,12,self.fg,MONO,right-26)

    def tape_scan(self,x0,y,w,h):
        """The deck with its reels turning, and the last few tapes under it."""
        step='Paused' if self.a.paused else self.step or 'Getting ready'
        title,names=self.queue()
        end=y+h
        rack=min(150,max(104,int(h*.27)))
        h=h-rack-34
        self.part('.poster',x0,y,w,h)
        whole=w+36
        shot=max(230,int(whole*.36))
        lw=whole-shot-72
        x=x0+12
        self.part('.poster .info',x,y+12,lw,h-24)
        ink=theme.solid(theme.look('.poster .info').color)
        im=self.figure(self.active)
        art=int(lw*.4)
        if im is not None:self.image('featured',im,x+lw-art-8,y+14,art,h-28,center=(.5,0))
        room=lw-32-(art+4 if im is not None else 0)
        number=min(self.a.clock.done+1,self.a.clock.total) if self.a.clock and self.a.clock.total else 0
        self.say('.poster p',x+16,y+34,('Paused' if self.a.paused else 'Now playing' if self.active else 'Loading the tape')+(f', track {number}' if number else ''),width=room,size=14)
        self.say('.poster h2',x+16,y+70,self.agent,width=room,shrink=True,size=round((theme.look('.poster h2').font_size or 46)*1.13))
        self.say('.poster p',x+16,y+106,step,width=room,size=14,color=ink)
        self.say('.poster p',x+16,y+128,self.found,width=room)
        cell=min(34,(room+5)//6)
        label=theme.look('.poster .info').fill
        first,empty=theme.Fixed(theme.token('--first')),blend(ink,theme.solid(label) if label else self.bg,.2)
        for i in range(6):self.box(x+16+i*cell,y+146,cell-5,9,ink if i<self.disc else first if i==self.disc else empty)
        self.reels(x+12,y+h-96,min(320,room+4))
        self.capture(x+lw+12,y+12,shot+1,h-23)
        x=x0+4;w-=8
        self.text(x,end-rack-15,title,16,self.fg,italic=bool(theme.look('.button').font_style))
        if names:self.shelf(x,end-rack,w,rack,names[:(w-8)//46],46)
        else:self.text(x,end-rack+24,'Agents appear here once they are saved.',14,self.muted)

    def draw(self):
        self.job=None
        if not self.visible:return
        a=self.a
        if self.c.winfo_width()<740 or self.c.winfo_height()<540:return
        poster=theme.look('.poster').get('--layout')=='deck' and 'poster' in theme.look('.dashboard').grid_template.areas
        banner=theme.look('.top').get('--layout')=='banner'
        self.player.wanted=banner or poster or theme.look('.dashboard').get('--scanning')=='tape'
        if not self.player.wanted:self.player.stop()
        if not banner:self.player.size=None
        self.player.spokes=[]
        self.names=list(dict.fromkeys([*a.records.states,*a.records.names]))
        self.shown=next((n for n in (self.peek,self.active,*self.names) if n in self.names),None)
        # Some styles take their colors from the agent on screen.
        if theme.follow(self.shown):a.recolor()
        self.start()
        if self.version!=theme.version:
            self.version=theme.version
            self.sticker=None
            self.player.frames.clear()
        self.used_entry=False
        self.areas=[]
        if self.path!=a.records.path:
            self.path=a.records.path
            if not a.running:self.active=None
            self.page=self.top=0
            self.only_flagged=False
        self.shown=next((n for n in (self.peek,self.active,*self.names) if n in self.names),None)
        self.read_state()
        self.dashboard()
        # Checked here so the reels stay in place, still or turning, through every redraw.
        if self.player.wanted:
            self.player.rotate()
            self.player.run()
        self.finish()
        if not self.used_entry:self.hide_search()

    def hide_search(self):self.entry.place_forget()

def share(sizes,whole,gap,auto):
    """Split a length between the rows or columns of a grid."""
    room=max(0,whole-gap*(len(sizes)-1))
    def fixed(size):
        unit,value=size
        return value*room if unit=='%' else value
    found=[]
    for size,own in zip(sizes,auto):
        if size=='auto':found.append(own or None)
        elif size[0]=='fr':found.append(None)
        elif size[0]=='clamp':found.append(max(fixed(size[1]),min(fixed(size[2]),fixed(size[3]))))
        else:found.append(fixed(size))
    used=sum(v for v in found if v)
    loose=[i for i,v in enumerate(found) if v is None]
    # Pieces that ask for more than there is are all made smaller.
    limit=room*(.8 if loose else 1)
    if used>limit:
        found=[v and v*limit/used for v in found]
        used=limit
    shares=[sizes[i][1] if sizes[i][0]=='fr' else 1 for i in loose]
    for i,part in zip(loose,shares):found[i]=(room-used)*part/sum(shares)
    return found
