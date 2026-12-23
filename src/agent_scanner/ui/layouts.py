"""Presentation only. Scanner state and callbacks stay in desktop.App."""
import time
import tkinter as tk
from tkinter import font

from PIL import Image, ImageTk, ImageOps

from agent_scanner import VERSION
from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import ASSETS, USER_DATA
from agent_scanner.scanning.scan_time import last_full
from agent_scanner.ui import build_view, lettering, playback, portraits, screens, theme
from agent_scanner.ui.formatting import SLOTS, describe

BLACK='#101012'
WHITE='#fffaf1'
ORANGE='#ffac49'
PINK='#ffadca'
RED='#c51c33'
CREAM='#fff1ce'
BROWN='#624935'
MONO='DM Mono'
SANS='Montserrat'
MODES=('New scan','Retry flagged','Update by name','Manual review')
# Height of the scan bar along the bottom.
BAR=76

class Layout:
    def __init__(self,app):
        self.a=app
        self.c=c=tk.Canvas(app.root,highlightthickness=0,bd=0)
        self.active=None
        self.peek=None
        self.peek_job=None
        self.path=None
        self.page=0
        self.focus=None
        self.frames={}
        self.zoom={}
        self.only_flagged=False
        self.keys=[]
        self.step=''
        # Drive Disc being read, from 0. All six are done at 6, none yet at -1.
        self.disc=-1
        self.past=None
        self.dated=(None,None,'')
        self.sticker=None
        self.pages=1
        self.images={}
        self.buttons={}
        self.commands={}
        self.fonts={}
        self.areas=[]
        self.job=None
        self.visible=False
        self.search=tk.StringVar()
        self.entry=tk.Entry(c,textvariable=self.search,relief='flat',font=(SANS,-14))
        self.search.trace_add('write',self.filter)
        self.entry.bind('<Escape>',lambda e:self.search.set(''))
        self.hint=tk.Label(self.entry,text='Find agent',bd=0,font=(SANS,-14),cursor='xterm')
        self.hint.bind('<Button-1>',lambda e:self.entry.focus_set())
        self.search_focus=False
        def searching(on):
            self.search_focus=on
            self.refresh()
        self.entry.bind('<FocusIn>',lambda e:searching(True))
        self.entry.bind('<FocusOut>',lambda e:searching(False))
        # In self.buttons, so draw() hides it whenever a style does not place it.
        self.buttons['limit']=self.limit_box=tk.Frame(c)
        self.limit=tk.Entry(self.limit_box,textvariable=app.option,relief='flat',bd=0,highlightthickness=0,justify='center',font=(SANS,-14))
        self.limit.pack(fill='both',expand=True,padx=2,pady=2)
        self.limit_all=tk.Label(self.limit_box,text='All',bd=0,font=(SANS,-14),cursor='xterm')
        self.limit_all.bind('<Button-1>',lambda e:self.limit.focus_set())
        self.limit.bind('<Escape>',lambda e:app.option.set(''))
        self.limit.bind('<Return>',lambda e:c.focus_set())
        self.limit_focus=False
        def focus(on):
            self.limit_focus=on
            self.refresh()
        self.limit.bind('<FocusIn>',lambda e:focus(True))
        self.limit.bind('<FocusOut>',lambda e:focus(False))
        c.bind('<Configure>',lambda e:self.refresh(75))
        c.bind('<Button-1>',self.click)
        c.bind('<Motion>',self.hover)
        c.bind('<Leave>',lambda e:self.preview(None))
        c.bind('<MouseWheel>',lambda e:self.flip(-1 if e.delta>0 else 1))
        for v in (app.status,app.meta,app.elapsed,app.remaining,app.mode,app.option):
            v.trace_add('write',self.refresh)
        self.resize=None
        self.modes=tk.Menu(c,tearoff=0,font=(SANS,-14))
        for i,title in enumerate(MODES):
            self.modes.add_radiobutton(label=title,variable=app.mode,value=i)
        self.scans=tk.Menu(c,tearoff=0,font=(SANS,-14))
        self.scans.add_command(label='Open scan…',command=app.open_scan)
        self.scans.add_command(label='Import JSON as a new scan…',command=app.import_scan)
        self.scans.add_separator()
        self.scans.add_command(label='Open scan folder',command=app.open_scan_folder)
        self.player=playback.Player(self)

    def reset(self):
        self.page=0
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
        self.page=0
        self.refresh()

    def toggle_flagged(self):
        self.only_flagged=not self.only_flagged
        self.filter()

    def flip(self,n):
        self.preview(None)
        self.page=max(0,min(self.pages-1,self.page+n))
        self.refresh()

    def hit(self,e):
        return next((n for x,y,w,h,n in self.areas if x<=e.x<x+w and y<=e.y<y+h),None)

    def hover(self,e):
        n=self.hit(e)
        self.c.configure(cursor='hand2' if n else '')
        if not self.a.running and self.a.design=='Cover Story':self.preview(n[1] if isinstance(n,tuple) else n)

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
        if isinstance(n,tuple):self.a.toggle_agent(n[1])
        elif n:
            # The first click picks an agent. Clicking the picked one opens their build.
            again=self.a.running or n==self.active
            self.preview(None)
            self.active=self.active if self.a.running else n
            self.refresh()
            if again and self.a.records.cache.get(('characters',n)):build_view.open_build(self,n)

    def show(self):
        a=self.a
        if a.page:a.page.close(False)
        a.banner.pack_forget()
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

    def box(self,x,y,w,h,color,edge='',r=0):
        if r:
            self.c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=color,outline=edge,smooth=True)
        else:self.c.create_rectangle(x,y,x+w,y+h,fill=color,outline=edge)

    def font(self,size,italic=False,face=SANS):
        key=(face,-size,'normal' if face==MONO else 'bold italic' if italic else 'bold')
        if key not in self.fonts:self.fonts[key]=font.Font(root=self.c,font=key)
        return self.fonts[key]

    def measure(self,value,size,italic=False,face=SANS):
        return self.font(size,italic,face).measure(value)

    def text(self,x,y,value,size=15,color=None,face=SANS,width=None,italic=False,anchor="w",angle=0):
        f=self.font(size,italic,face)
        value=str(value).replace('\n',' ')
        if width and f.measure(value)>width:
            low,high=0,len(value)
            while low<high:
                mid=(low+high+1)//2
                if f.measure(value[:mid]+'…')<=width:low=mid
                else:high=mid-1
            value=value[:low]+'…'
        self.c.create_text(x,y,anchor=anchor,text=value,font=f,fill=color or self.fg,angle=angle)

    def button(self,key,x,y,w,h,text,fn,bg=None,fg=None,enabled=True,size=None):
        if key not in self.buttons:
            self.buttons[key]=tk.Button(self.c,command=lambda:self.commands[key](),relief='flat',borderwidth=0,highlightthickness=1,padx=0,pady=0)
        b=self.buttons[key]
        color=bg or self.line
        self.commands[key]=fn
        b.configure(text=text,bg=color,fg=fg or self.fg,
                    disabledforeground=self.muted,highlightbackground=color,highlightcolor=self.fg,
                    activebackground=self.accent,activeforeground=self.bg,
                    font=(SANS,-size if size else -14 if w>=100 else -13,'bold italic' if self.a.design=='Random Play' else 'bold'),cursor='hand2' if enabled else '',
                    state='normal' if enabled else 'disabled')
        b.place(x=x,y=y,width=w,height=h)
        self.used.add(key)

    def image(self,key,im,x,y,w,h,fit=True,center=(.5,.5)):
        size=(int(w),int(h))
        if min(size)<2:return
        cached=self.images.get(key)
        if not cached or cached[0]!=size or cached[1] is not im:
            pic=ImageOps.fit(im,size,method=Image.Resampling.LANCZOS,centering=center) if fit else ImageOps.contain(im,size)
            cached=(size,im,ImageTk.PhotoImage(pic,master=self.c))
            self.images[key]=cached
        self.c.create_image(x+w/2,y+h/2,image=cached[2])

    def art(self,n,x,y,w,h,center=(.5,.5)):
        if not self.a.artwork:return
        if n not in self.frames:
            try:
                with Image.open(ASSETS/(n+'.jpg')) as im:self.frames[n]=im.copy()
            except OSError:return
        self.image(n,self.frames[n],x,y,w,h,True,center)

    def capture(self,x,y,w,h):
        self.box(x,y,w,h,'#1d1e1e',self.line)
        im=self.a.last_frame
        if im is not None:self.image('capture',im,x+3,y+3,w-6,h-6,False)
        else:self.text(x+18,y+h/2,'Waiting for a capture',15,'#c0c6c6',width=w-28)

    def choose_mode(self):
        self.modes.configure(selectcolor=self.fg)
        self.drop(self.modes,'mode',True)

    def choose_scan(self):
        for i in range(2):self.scans.entryconfigure(i,state='disabled' if self.a.running else 'normal')
        self.drop(self.scans,'scans')

    def drop(self,menu,key,above=False):
        """Open a menu under or above one of the buttons."""
        b=self.buttons[key]
        menu.configure(bg=self.card,fg=self.fg,activebackground=self.accent,activeforeground=self.bg,disabledforeground=self.muted)
        try:menu.tk_popup(b.winfo_rootx(),b.winfo_rooty()+(-menu.winfo_reqheight() if above else b.winfo_height()))
        finally:menu.grab_release()

    def checkbox(self,n,x,y):
        on=self.a.checks[n].get()
        self.box(x,y,22,22,self.accent if on else self.bg,self.accent if on else self.fg)
        if on:self.c.create_line(x+5,y+11,x+9,y+16,x+17,y+6,fill=self.bg,width=3)

    def nav(self,y):
        """Page links, right aligned. Returns the left edge."""
        a=self.a
        pop=a.design=='Random Play'
        night=a.design=='Night Signal'
        locked=a.running and not a.paused
        # Review needs the scan paused, so during a scan this button asks for that first.
        ready=not locked or (self.flags>0 and a.can_pause)
        title='Pause to review' if locked and ready else 'Review'
        if self.flags:title+=f' ({self.flags})'
        items=[('home','Dashboard',lambda:self.c.focus_set(),True),('activity','Activity',a.show_activity,True),
               ('review',title,a.toggle_pause if locked else a.review_selected,ready),
               ('settings','Settings',a.settings,True),('scans','Scans ▾',self.choose_scan,True)]
        widths=[self.measure(t,13,pop)+(24 if self.w>=1000 else 18) for _,t,_,_ in items]
        gap=6 if pop else 2
        x=left=self.w-20-sum(widths)-gap*(len(items)-1)
        for (key,text,fn,enabled),width in zip(items,widths):
            here=key=='home'
            bg=(ORANGE if here else BLACK) if pop else self.fg if here and not night else self.bg
            fg=(BLACK if here else WHITE) if pop else self.accent if here and night else self.bg if here else self.fg
            if key=='review' and self.flags and enabled:fg=PINK if pop else self.warn
            self.button(key,x,y,width,34,text,fn,bg,fg,enabled,13)
            if here and night:self.box(x,y+35,width,2,self.accent)
            x+=width+gap
        return left

    def meter(self,x,y,w,bg=None,fill=None):
        self.box(x,y,w,13,bg or self.line)
        filled=int(w*self.fraction)
        self.box(x,y,filled,13,fill or self.accent)
        if self.a.design!='Cover Story':
            for i in range(4,filled-5,11):
                self.c.create_line(x+i,y+12,x+i+5,y+1,fill='#bd6923' if fill else self.line,width=2)

    def scan_bar(self,color,ink,muted,accent,face):
        """Everything needed to start a scan, or to follow and stop one."""
        a=self.a
        w,y=self.w,self.h-BAR
        right=w-20-235
        if color:self.box(0,y,w,BAR,color)
        if a.running:
            x=20
            if not a.signing_in:
                for title,value,width in (('Elapsed',a.elapsed.get(),82),('Left',a.remaining.get(),122)):
                    self.text(x,y+22,title,12,muted)
                    self.text(x,y+46,value,14,ink,MONO,width)
                    x+=width+10
            share='' if a.signing_in or not self.count else self.count+'   '+self.percent
            taken=self.measure(share,14)+14 if share else 0
            if share:self.text(right-16,y+22,share,14,ink,anchor='e')
            working=self.live and not a.paused and self.step and '•' in self.status
            self.text(x,y+22,f'{self.agent}: {self.step}' if working else self.status,14,ink,width=right-16-taken-x)
            self.meter(x,y+40,right-16-x,fill=accent if a.design!='Night Signal' else None)
            self.button('run',right,y+16,112,44,'Resume' if a.paused else 'Pause',a.toggle_pause,accent if a.can_pause else self.line,face,a.can_pause)
            self.button('stop',right+120,y+16,115,44,'Stop safely',a.cancel_run)
            return
        self.text(20,y+15,'Mode',12,muted)
        self.button('mode',20,y+27,152,32,self.mode+' ▾',self.choose_mode,size=13)
        x=188
        if self.limited:
            self.agent_limit(x,y+9,muted)
            x+=92
        past=self.last_scan() if a.mode.get()==0 else ''
        self.text(x,y+(27 if past else 38),self.status,14,ink,width=right-14-x)
        if past:self.text(x,y+49,past,13,muted,width=right-14-x)
        ready=self.checked>0 if a.mode.get()==2 else a.mode.get()!=0 or a.limit_valid()
        if self.needs_scan:ready=False
        self.button('run',right,y+16,235,44,('Start scan','Retry flags',f'Update ({self.checked})','Review')[a.mode.get()],a.begin,
                    accent if ready else self.line,face,ready)

    def last_scan(self):
        """How long the last full scan took. Read again after each scan."""
        if self.past is None or self.past[0] is not self.a.clock:
            self.past=self.a.clock,last_full(USER_DATA)
        seconds=self.past[1]
        if not seconds:return ''
        minutes,seconds=divmod(round(seconds),60)
        return f'Last full scan took {minutes} min {seconds} s' if minutes else f'Last full scan took {seconds} s'

    def agent_limit(self,x,y,color):
        """How many agents a new scan covers."""
        a=self.a
        edge=self.muted if a.limit_valid() else RED
        self.text(x,y+6,'Agent limit',12,color)
        self.limit_box.configure(bg=self.fg if self.limit_focus and edge!=RED else edge)
        self.limit.configure(bg=self.bg,fg=self.fg,insertbackground=self.fg)
        self.limit_all.configure(bg=self.bg,fg=self.muted)
        if a.option.get() or self.limit_focus:self.limit_all.place_forget()
        else:self.limit_all.place(relx=.5,rely=.5,anchor='center')
        self.limit_box.place(x=x,y=y+18,width=76,height=32)
        self.used.add('limit')

    def tools(self,x,y,w):
        """Filters, search and paging above the agents. Returns the height used."""
        a=self.a
        query=self.search.get().casefold().strip()
        flagged=[n for n in self.names if self.flag(n)]
        self.keys=[n for n in (flagged if self.only_flagged else self.names) if query in ck.display(n).casefold() or query in n.casefold()]
        choices=[n for n in self.keys if n in a.checks] if a.mode.get()==2 and not a.running else []
        if not self.names:return 0
        xx=x
        on=self.only_flagged
        if flagged or on:
            for key,title,active in (('all',f'All ({len(self.names)})',not on),('flagged',f'Flagged ({len(flagged)})',on)):
                width=self.measure(title,13)+22
                self.button(key,xx,y,width,30,title,self.c.focus_set if key=='all' and active else self.toggle_flagged,
                            self.fg if active else self.line,self.bg if active else self.fg,size=13)
                xx+=width+8
        if choices:
            clear=all(a.checks[n].get() for n in choices)
            self.button('check',xx,y,112,30,('Clear ' if clear else 'Select ')+('shown' if query or on else 'all'),lambda:a.select_all(not clear,choices),size=13)
            xx+=120
        # A narrow list puts the search on its own row.
        split=x+w-xx<218
        if split:xx,y=x,y+38
        left=max(xx,x+w-300) if not split else x
        self.entry.configure(bg=self.line,fg=self.fg,insertbackground=self.fg)
        self.entry.place(x=left,y=y,width=x+w-left-106,height=30)
        self.used_entry=True
        self.hint.configure(bg=self.line,fg=self.muted)
        if self.search.get() or self.search_focus:self.hint.place_forget()
        else:self.hint.place(x=6,rely=.5,anchor='w')
        self.pager=(x+w,y)
        return 76 if split else 38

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
        self.text(x,y+46,'Start a scan, or use one you have.',14,self.muted,width=w)
        self.button('open',x,y+68,118,38,'Open scan…',self.a.open_scan)
        self.button('import',x+126,y+68,124,38,'Import JSON…',self.a.import_scan)

    def flag(self,n):
        return self.a.records.cache.get(('characters',n),({},(),False))[2]

    def state(self,n):
        """Status key, its word and its color."""
        a=self.a
        record,_,warn=a.records.cache.get(('characters',n),({},(),False))
        state=a.records.states.get(n,'complete' if record else 'pending')
        if warn and state not in ('pending','scanning'):state='review'
        if not a.running and state=='scanning':state='pending'
        color={'complete':'#72d5a9' if a.dark.get() else '#126443','pending':self.muted,'review':self.warn,'failed':self.warn}.get(state,self.accent)
        word={'scanning':'Live','pending':'Waiting','complete':'Saved','review':'Review','failed':'Failed'}.get(state,state.title())
        return state,word,color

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

    def open_button(self,x,y,w,h,bg=None,fg=None):
        n=self.shown
        self.button('build',x,y,w,h,'Open build',lambda:build_view.open_build(self,n),bg,fg,bool(self.a.records.cache.get(('characters',n))),13)

    def follow(self):
        """What the scanner is doing with this agent, from its progress messages."""
        a=self.a
        parts=[p.strip() for p in a.status.get().split('•')]
        if len(parts)>1 and parts[0][:1].isdigit():
            detail=parts[2] if len(parts)>2 else parts[1]
            slot=detail.replace(' ','_')
            retry=detail.startswith('Retry ')
            if retry:slot=slot[6:]
            name=f'Drive Disc {SLOTS.index(slot)+1}' if slot in SLOTS else 'W-Engine' if slot=='engine' else ''
            if name:detail='Reading '+name+' again' if retry else name+(' of 6' if slot in SLOTS else '')
            elif detail.startswith('Checked OCR'):detail='Checking the readings'
            elif 'card_' in detail:detail='Opening the next agent'
            self.step=detail
            if slot in SLOTS and not retry:self.disc=SLOTS.index(slot)
            elif name or detail=='Checking the readings':self.disc=6 if retry or not name else self.disc
            else:self.disc=-1
        self.part=max(0,min(1,(a.progress or 0)/100*a.clock.total-a.clock.done)) if a.clock and a.clock.total else 0
        found=sum(self.state(n)[0] in ('review','failed') for n in a.records.states)
        self.found='No flags so far' if not found else f"{found} agent{'' if found==1 else 's'} flagged so far"
        return 'Paused' if a.paused else self.step or 'Getting ready'

    def queue(self):
        """Agents beside the current one. A new scan cannot know who comes next."""
        states=self.a.records.states
        pending=[n for n,s in states.items() if s=='pending']
        if pending:return 'Up next',pending
        return 'Just saved',[n for n in reversed(states) if states[n] not in ('pending','scanning')]

    def headline(self):
        """Agent count, and when this scan last changed."""
        path=self.a.records.path
        if path!=self.dated[0] or self.a.records.queue is not self.dated[1]:
            try:
                t=time.localtime(path.stat().st_mtime)
                now=time.localtime()
                day='today' if t[:3]==now[:3] else time.strftime('%d %b',t).lstrip('0')+('' if t[0]==now[0] else f' {t[0]}')
                text=f"Saved {day} at {time.strftime('%H:%M',t)}"
            except (OSError,AttributeError):text=''
            self.dated=path,self.a.records.queue,text
        return self.dated[2]

    def review_text(self):
        n=sum(self.flag(n) for n in self.names)
        return f"{n} need{'s' if n==1 else ''} review" if n else 'Nothing to review'

    # Night Signal

    def night(self):
        w,h=self.w,self.h
        for x in range(0,w,42):self.c.create_line(x,0,x,h,fill=self.card)
        for y in range(0,h,42):self.c.create_line(0,y,w,y,fill=self.card)
        left=self.nav(17)
        self.text(20,36,'///',28,self.accent,MONO)
        self.text(80,36,'AGENT SCANNER',30 if left>300 else 24,self.fg,'Barlow Condensed',left-88)
        if left>390:self.text(272,38,'V'+VERSION,13,self.muted,MONO)
        self.box(0,70,w,1,self.line)
        top,height=84,h-BAR-96
        (self.night_scan if self.live else self.night_idle)(top,height)
        self.box(0,h-BAR,w,1,self.line)
        self.scan_bar(self.card,self.fg,self.muted,self.accent,self.bg)

    def panel(self,x,y,w,h,title=''):
        self.box(x,y,w,h,self.card,self.line)
        if title:self.text(x+14,y+21,title,15,self.accent,MONO,w-28)

    def night_idle(self,y,h):
        w=self.w
        side=max(236,min(400,int(w*.3)))
        lw=w-side-52
        self.panel(20,y,lw,h)
        used=self.tools(32,y+12,lw-24)
        yy=y+12+used+(4 if used else 0)
        room=y+h-10-yy
        cols=max(2,(lw-16)//196);rows=max(1,room//68)
        cw=(lw-16)//cols;rh=min(92,room//rows)
        shown=self.paging(cols*rows)
        if not shown:self.nothing(34,yy,lw-28)
        for i,n in enumerate(shown):
            x0,y0=32+i%cols*cw,yy+i//cols*rh
            ww,hh=cw-8,rh-8
            state,word,color=self.state(n)
            self.box(x0,y0,ww,hh,self.bg,self.accent if n==self.shown else self.warn if state in ('review','failed') else self.line)
            photo=self.a.records.assets.source(n)
            pw=min(84,int(ww*.4))
            if photo:self.image(('agent',n),photo,x0+5,y0+5,pw,hh-10,center=portraits.center(photo))
            self.text(x0+pw+14,y0+hh/2-9,ck.display(n),14,self.fg,width=ww-pw-20)
            self.text(x0+pw+14,y0+hh/2+11,word,12,color,MONO,ww-pw-20)
            self.target(n,x0,y0,ww,hh)
        x=w-side-20
        self.panel(x,y,side,h)
        n=self.shown
        if not n:
            self.text(x+16,y+30,'No agent selected',16,self.muted,width=side-32)
            return
        rec=self.a.records.cache.get(('characters',n),({},))[0]
        eq=rec.get('equipment',{})
        engine=eq.get('engine') or {}
        rows=[('W-Engine',('Missing' if engine.get('status')=='missing' else 'Saved') if engine else '—'),
              ('Drive Discs',str(sum(bool(eq.get(k)) and eq[k].get('status')!='missing' for k in SLOTS))+' / 6' if eq else '—')]
        rows+=[(title,describe(k,rec.get(k))) for k,title in (('mindscapes','Mindscape'),('potential_vision','Potential'),('skins','Skins'))]
        base=y+h-56-len(rows)*27
        im=self.a.records.assets.figure(n) if self.a.artwork else None
        if im is not None:self.image('featured',im,x+8,y+76,side-16,base-y-82,False)
        self.text(x+14,y+34,ck.display(n).upper(),40,self.fg,'Barlow Condensed',side-28)
        level=rec.get('level')
        self.text(x+15,y+64,f'Level {level}' if level else 'Not saved yet',13,self.muted,MONO,side-30)
        self.box(x+1,base-4,side-1,y+h-base+4,self.bg)
        for i,(k,v) in enumerate(rows):
            self.text(x+14,base+13+i*27,k,13,self.muted)
            self.text(x+side-14,base+13+i*27,v,13,self.fg,width=side/2-14,anchor='e')
            self.box(x+14,base+26+i*27,side-28,1,self.line)
        self.open_button(x+14,y+h-44,side-28,32)

    def night_scan(self,y,h):
        w=self.w
        step=self.follow()
        left=max(196,min(300,int(w*.22)));right=max(196,min(330,int(w*.24)))
        states=self.a.records.states
        total=max(self.a.clock.total if self.a.clock else 0,len(states))
        self.panel(20,y,left,h,'Scan map')
        # The largest squares that fit the whole roster.
        room=h-154
        cols=next((c for c in range(6,40) if (total+c-1)//c*((left-24)/c)<=room),40)
        cell=(left-24)/cols
        names=list(states)
        for i in range(total):
            n=names[i] if i<len(names) else None
            state,_,color=self.state(n) if n else ('','','')
            xx,yy=32+i%cols*cell,y+42+i//cols*cell
            fill={'scanning':self.accent,'complete':'#2f7d78' if self.a.dark.get() else '#5fb3a8','review':self.warn,'failed':self.warn}.get(state,self.bg)
            self.box(xx,yy,cell-4,cell-4,fill,self.line)
            if state not in ('','pending','scanning'):self.areas.append((xx,yy,cell-4,cell-4,n))
        kinds=[self.state(n)[0] for n in names]
        flagged=kinds.count('review')+kinds.count('failed')
        for i,(count,word,color) in enumerate(((kinds.count('complete'),'saved','#2f7d78' if self.a.dark.get() else '#5fb3a8'),(flagged,'flagged',self.warn),
                (kinds.count('scanning'),'reading now',self.accent),(max(0,total-len(names)+kinds.count('pending')),'waiting',self.bg))):
            yy=y+h-92+i*22
            self.box(32,yy-5,10,10,color,self.line)
            self.text(50,yy,f'{count} {word}',13,self.fg,MONO,left-44)
        x=left+32;mid=w-right-32-x
        self.panel(x,y,mid,h)
        self.text(x+14,y+32,self.agent.upper(),38,self.fg,'Barlow Condensed',mid-28)
        self.text(x+14,y+62,step,14,self.accent,MONO,mid-28)
        stages=(('Details',0,.05),('Stats',.05,.14),('Equipment',.14,.6),('Checks',.6,1))
        sw=(mid-28+6)/4
        for i,(title,a,b) in enumerate(stages):
            xx=x+14+i*sw
            self.box(xx,y+80,sw-6,5,self.line)
            done=max(0,min(1,(self.part-a)/(b-a)))
            if done:self.box(xx,y+80,(sw-6)*done,5,self.accent)
            self.text(xx,y+97,title,12,self.fg if a<=self.part<b else self.muted,width=sw-6)
        self.capture(x+14,y+112,mid-28,h-126)
        x=w-right-20
        self.panel(x,y,right,h,'Event log')
        lines=max(1,(h-48)//23)
        for i,v in enumerate(self.a.log.get(f'end-{lines+1}l','end-1c').splitlines()[-lines:]):
            # The panel is narrow, so leave out the agent count and, if need be, the time.
            stamp,_,message=v.partition('  ')
            if '•' in message and message.lstrip()[:1].isdigit():message=message.partition('•')[2]
            message=' '.join(message.split()) if message else stamp
            self.text(x+14,y+50+i*23,message if right<260 or message==stamp else stamp+' '+message,12,self.fg,MONO,right-26)

    # Cover Story

    def cover(self):
        w,h=self.w,self.h
        self.box(0,0,w,8,RED)
        left=self.nav(20)
        self.text(20,39,'AGENT SCANNER',min(50,int((left-34)/5.6)),self.fg,'Barlow Condensed',left-30,True)
        self.box(20,66,w-40,4,self.fg)
        y,room=84,h-BAR-96
        poster=min(int(w*.29),int(room*.66))
        name=self.active if self.live else self.shown
        self.poster(20,y,poster,room,name)
        x=poster+42;fw=w-x-20
        if self.live:self.cover_scan(x,y,fw,room)
        else:self.cover_idle(x,y,fw,room)
        self.box(20,h-BAR,w-40,4,self.fg)
        self.scan_bar('',self.fg,self.muted,RED,WHITE)

    def poster(self,x,y,w,h,name):
        foot=66 if self.live else 108
        im=self.a.records.assets.figure(name) if name and self.a.artwork else None
        self.box(x,y,w,h,'#19181c')
        if im is None and self.a.artwork:self.art('soldier',x,y,w,h-foot)
        elif im is not None:
            c=self.c
            c.create_polygon(x,y,x+w,y,x+w,y+h*.33,x,y+h*.72,fill='#e7dfcf')
            c.create_polygon(x,y+h*.76,x+w,y+h*.36,x+w,y+h*.50,x,y+h*.92,fill=RED)
            self.image('featured',im,x+3,y+12,w-6,h-foot-14,False)
        self.box(x,y+h-foot,w,foot,BLACK)
        if self.live:
            self.text(x+12,y+h-49,'Now reading' if self.active else 'New issue',13,'#d3c3b8')
            self.text(x+12,y+h-23,self.agent.upper(),34,WHITE,'Barlow Condensed',w-22,True)
        elif name:
            self.text(x+12,y+h-86,ck.display(name).upper(),36,WHITE,'Barlow Condensed',w-22,True)
            self.text(x+12,y+h-57,self.facts(name),13,'#d3c3b8',width=w-22)
            self.open_button(x+12,y+h-41,w-24,30,'#493c3b',WHITE)
        else:self.text(x+12,y+h-54,'NO SCAN YET',34,WHITE,'Barlow Condensed',w-22,True)

    def cover_idle(self,x,y,w,h):
        if not self.names:
            self.tools(x,y,w)
            self.nothing(x,y+4,w)
            return
        count=str(len(self.names))
        self.text(x,y+32,count,76,self.fg,'Barlow Condensed',italic=True)
        xx=x+self.measure(count,76,True,'Barlow Condensed')+16
        self.text(xx,y+20,'AGENT ON FILE' if count=='1' else 'AGENTS ON FILE',30,self.fg,'Barlow Condensed',x+w-xx,True)
        self.text(xx,y+48,'.  '.join(t for t in (self.headline(),self.review_text()) if t),14,self.muted,width=x+w-xx)
        yy=y+78
        yy+=self.tools(x,yy,w)+6
        room=y+h-yy
        cols=3 if w>=900 else 2
        rows=max(1,room//46);rh=min(66,room//rows);cw=(w+16)//cols
        shown=self.paging(cols*rows)
        if not shown:self.nothing(x,yy,w)
        for i,n in enumerate(shown):
            x0,y0=x+i%cols*cw,yy+i//cols*rh
            ww=cw-16
            state,word,color=self.state(n)
            picked=n==self.shown
            self.box(x0,y0,ww,3 if picked else 1,RED if picked else self.line)
            if not self.checkable(n):self.text(x0,y0+rh/2+1,self.page*cols*rows+i+1,18,self.muted,'Barlow Condensed',26,True)
            ph=rh-10;pw=min(int(ph*1.7),int(ww*.32))
            photo=self.a.records.assets.source(n)
            if photo:self.image(('agent',n),photo,x0+30,y0+6,pw,ph,center=portraits.center(photo))
            end=self.measure(word,13) if state!='complete' else 0
            self.text(x0+pw+40,y0+rh/2+1,ck.display(n).upper(),min(27,int(rh*.46)),self.fg,'Barlow Condensed',ww-pw-48-end)
            if end:self.text(x0+ww,y0+rh/2+1,word,13,color,anchor='e')
            self.target(n,x0,y0,ww,rh,True)

    def cover_scan(self,x,y,w,h):
        step=self.follow()
        if self.count:self.text(x,y+32,self.count,70,self.fg,'Barlow Condensed',italic=True)
        xx=x+(self.measure(self.count,70,True,'Barlow Condensed')+18 if self.count else 0)
        self.text(xx,y+20,step.upper(),27,self.fg,'Barlow Condensed',x+w-xx,True)
        self.text(xx,y+47,self.found,14,self.muted,width=x+w-xx)
        self.capture(x,y+78,w,h-78-92)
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

    # Random Play

    def pop(self):
        w,h=self.w,self.h
        height=max(92,min(int(h*.24),h-506))
        for y in range(height,h,9):
            self.c.create_line(0,y,w,y,fill=self.card,dash=(1,8))
        self.player.banner(w,height)
        left=self.nav(14)
        sw=min(330,int((height-9)*1.65),left-34)
        if not self.sticker or self.sticker.width()!=sw:
            self.sticker=ImageTk.PhotoImage(lettering.sticker(sw),master=self.c)
        self.c.create_image(22,7,image=self.sticker,anchor='nw')
        (self.pop_scan if self.live else self.pop_idle)(height,h-BAR-10)
        self.scan_bar(BLACK,CREAM,'#dbcaba',ORANGE,BLACK)
        # Checked here so the reels stay in place, still or turning, through every redraw.
        self.player.rotate()
        self.player.run()

    def reels(self,x,y,w):
        """The cassette window. Tape moves from one reel to the other as the scan goes on."""
        self.box(x,y,w,72,BLACK,r=36)
        for cx in (x+38,x+w-38):self.player.reel(cx,y+36)
        if w>190:self.meter(x+76,y+30,w-152,'#514948',ORANGE)

    def pop_idle(self,y,end):
        w=self.w
        n=self.shown
        self.box(18,y,w-36,128,BLACK,'#494249',20)
        self.box(30,y+12,w-60,104,CREAM,r=13)
        stripe=int(w*.45)
        art=min(180,int(w*.17))
        im=self.a.records.assets.figure(n) if n and self.a.artwork else None
        if im is not None:self.image('featured',im,stripe-art-8,y+13,art,102,center=(.5,0))
        room=stripe-(art+18 if im is not None else 10)-46
        self.text(46,y+31,'Loaded' if n else 'Tape deck',13,BROWN)
        self.text(46,y+64,ck.display(n).upper() if n else 'EMPTY',46,BLACK,'Barlow Condensed',room,True)
        self.text(46,y+97,self.facts(n) if n else 'No scan yet',13,BLACK,width=room)
        for j,color in enumerate((PINK,ORANGE)):self.box(stripe+j*9,y+12,6,104,color)
        tape=min(320,int(w*.26))
        x=stripe+30;room=w-46-tape-x-12
        if n:
            self.text(x,y+32,f"{len(self.names)} agent{'' if len(self.names)==1 else 's'}",16,BLACK,width=room)
            flagged=any(map(self.flag,self.names))
            self.text(x,y+55,self.review_text(),13,'#a3125a' if flagged else BROWN,width=room)
            self.open_button(x,y+74,min(118,room),30,BLACK,CREAM)
        self.reels(w-46-tape,y+28,tape)
        yy=y+140
        yy+=self.tools(22,yy,w-44)+2
        self.shelves(22,yy,w-44,end-yy)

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
        self.box(x,y,w,h-9,'#19171a' if self.a.dark.get() else '#ebd1ac')
        for i,n in enumerate(names):
            x0=x+4+i*spine
            drop=(0,3,1,2)[i%4]
            y0,ww,hh=y+drop,spine-3,h-9-drop
            if n==self.shown and not self.live:
                # This tape is in the deck, so its place on the shelf is empty.
                self.c.create_rectangle(x0,y0,x0+ww,y0+hh,outline=self.muted,dash=(3,3))
            else:
                flagged=self.state(n)[0] in ('review','failed')
                self.box(x0,y0,ww,hh,PINK if flagged else CREAM)
                ph=min(int(ww*.9),int(hh*.34))
                photo=self.a.records.assets.source(n)
                if photo:self.image(('spine',n),photo,x0,y0,ww,ph,center=portraits.center(photo))
                else:ph=0
                self.text(x0+ww/2,y0+ph+5,ck.display(n),max(11,min(15,spine//3+1)),BLACK,width=hh-ph-9,italic=True,angle=270)
            self.target(n,x0,y0,ww,hh)
        self.box(x,y+h-9,w,9,'#8a5a2b')
        self.box(x,y+h-9,w,2,'#c98a3c')

    def pop_scan(self,y,end):
        w=self.w
        step=self.follow()
        title,names=self.queue()
        rack=min(150,max(104,int((end-y)*.27)))
        h=end-y-rack-34
        self.box(18,y,w-36,h,BLACK,'#494249',20)
        shot=max(230,int(w*.36))
        lw=w-shot-72
        x=30
        self.box(x,y+12,lw,h-24,CREAM,r=13)
        im=self.a.records.assets.figure(self.active) if self.active and self.a.artwork else None
        art=int(lw*.4)
        if im is not None:self.image('featured',im,x+lw-art-8,y+14,art,h-28,center=(.5,0))
        room=lw-32-(art+4 if im is not None else 0)
        number=min(self.a.clock.done+1,self.a.clock.total) if self.a.clock and self.a.clock.total else 0
        self.text(x+16,y+34,('Paused' if self.a.paused else 'Now playing' if self.active else 'Loading the tape')+(f', track {number}' if number else ''),14,BROWN,width=room)
        self.text(x+16,y+70,self.agent.upper(),52,BLACK,'Barlow Condensed',room,True)
        self.text(x+16,y+106,step,14,BLACK,width=room)
        self.text(x+16,y+128,self.found,13,BROWN,width=room)
        cell=min(34,(room+5)//6)
        for i in range(6):self.box(x+16+i*cell,y+146,cell-5,9,BLACK if i<self.disc else ORANGE if i==self.disc else '#cbbfa3')
        self.reels(x+12,y+h-96,min(320,room+4))
        self.capture(x+lw+12,y+12,shot,h-24)
        self.text(22,end-rack-15,title,16,self.fg,italic=True)
        if names:self.shelf(22,end-rack,w-44,rack,names[:(w-52)//46],46)
        else:self.text(22,end-rack+24,'Agents appear here once they are saved.',14,self.muted)

    def draw(self):
        self.job=None
        if not self.visible:return
        a=self.a
        self.w,self.h=self.c.winfo_width(),self.c.winfo_height()
        if self.w<740 or self.h<540:return
        _,_,night,day=theme.DESIGNS[a.design]
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=night if a.dark.get() else day
        self.warn='#ff9090' if a.dark.get() else RED
        self.c.configure(bg=self.bg)
        if a.design!='Random Play':self.player.stop()
        self.c.delete('all')
        self.used=set()
        self.used_entry=False
        self.areas=[]
        if self.path!=a.records.path:
            self.path=a.records.path
            if not a.running:self.active=None
            self.page=0
            self.only_flagged=False
        self.mode=MODES[a.mode.get()]
        self.status=a.status.get()
        self.checked=sum(v.get() for v in a.checks.values())
        if a.mode.get()==2 and a.checks and not self.checked and not a.running:self.status='Check the agents you want to update'
        self.needs_scan=a.mode.get()>0 and not a.records.path
        if self.needs_scan and not a.running:self.status='Open a saved scan first'
        # Only a new scan has a limit, and it cannot change once the scan starts.
        self.limited=a.mode.get()==0 and not a.running
        if self.limited and not a.limit_valid():self.status='Enter a whole number above 0, or leave the limit blank'
        self.names=list(dict.fromkeys([*a.records.states,*a.records.names]))
        self.flags=len(a.records.queue)
        # Signing in leaves the last scan on screen.
        self.live=a.running and not a.signing_in
        self.shown=next((n for n in (self.peek,self.active,*self.names) if n in self.names),None)
        self.agent=ck.display(self.active) if self.active else 'Starting'
        self.count=f'{a.clock.done} / {a.clock.total}' if a.clock and a.clock.total else ''
        self.fraction=max(0,min(1,(a.progress or 0)/100))
        self.percent=f'{self.fraction*100:.1f}'.removesuffix('.0')+'%'
        {'Night Signal':self.night,'Random Play':self.pop,'Cover Story':self.cover}[a.design]()
        for k,b in self.buttons.items():
            if k not in self.used:b.place_forget()
        if not self.used_entry:self.entry.place_forget()
