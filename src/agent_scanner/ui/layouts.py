"""Presentation only. Scanner state and callbacks stay in desktop.App."""
import tkinter as tk
from tkinter import font

from PIL import Image, ImageTk, ImageOps

from agent_scanner import VERSION
from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import ASSETS
from agent_scanner.ui import build_view, lettering, playback, portraits, screens, theme
from agent_scanner.ui.formatting import SLOTS, describe

BLACK='#101012'
WHITE='#fffaf1'
ORANGE='#ffac49'
PINK='#ffadca'
RED='#c51c33'
CREAM='#fff1ce'
MONO='DM Mono'
SANS='Montserrat'
MODES=('New scan','Retry flagged','Update by name','Manual review')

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
            self.modes.add_radiobutton(label=title,variable=app.mode,value=i,command=app.choose_mode)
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
        self.preview(None)
        self.images.clear()
        self.zoom.clear()
        self.path=self.a.worktree.path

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
            self.preview(None)
            build_view.open_build(self,n)

    def show(self):
        a=self.a
        if a.settings_view:a.settings_view.close(False)
        a.split.pack_forget()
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

    def text(self,x,y,value,size=15,color=None,face=SANS,width=None,italic=False,anchor="w"):
        key=(face,-size,'normal' if face==MONO else 'bold italic' if italic else 'bold')
        if key not in self.fonts:self.fonts[key]=font.Font(root=self.c,font=key)
        f=self.fonts[key]
        value=str(value).replace('\n',' ')
        if width and f.measure(value)>width:
            low,high=0,len(value)
            while low<high:
                mid=(low+high+1)//2
                if f.measure(value[:mid]+'…')<=width:low=mid
                else:high=mid-1
            value=value[:low]+'…'
        self.c.create_text(x,y,anchor=anchor,text=value,font=f,fill=color or self.fg)

    def button(self,key,x,y,w,h,text,fn,bg=None,fg=None,enabled=True):
        if key not in self.buttons:
            self.buttons[key]=tk.Button(self.c,command=lambda:self.commands[key](),relief='flat',borderwidth=0,highlightthickness=1,padx=0,pady=0)
        b=self.buttons[key]
        color=bg or self.line
        self.commands[key]=fn
        b.configure(text=text,bg=color,fg=fg or self.fg,
                    disabledforeground=self.muted,highlightbackground=color,highlightcolor=self.fg,
                    activebackground=self.accent,activeforeground=self.bg,
                    font=(SANS,-14 if w>=100 else -13,'bold italic' if self.a.design=='Random Play' else 'bold'),cursor='hand2' if enabled else '',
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

    def feature(self,kind,x,y,w,h):
        if not self.a.artwork:return False
        name=self.active if self.a.running else self.peek or self.active
        im=self.a.worktree.assets.figure(name) if name else None
        if im is None:return False
        c=self.c
        if kind=='cover':
            self.box(x,y,w,h,'#19181c')
            c.create_polygon(x,y,x+w,y,x+w,y+h*.33,x,y+h*.84,fill='#e7dfcf')
            c.create_polygon(x,y+h*.88,x+w,y+h*.36,x+w,y+h*.50,x,y+h,fill=RED)
            self.text(x+12,y+18,'AGENT   /   FILE',13,BLACK,MONO)
            self.image('featured',im,x+3,y+33,w-6,h-89,False)
            self.box(x,y+h-51,w,51,BLACK)
            self.text(x+12,y+h-27,ck.display(name).upper(),32,WHITE,'Barlow Condensed',w-22,True)
        return True

    def capture(self,x,y,w,h):
        self.box(x,y,w,h,'#1d1e1e',self.line)
        im=self.a.last_frame
        if im is not None:self.image('capture',im,x+3,y+3,w-6,h-6,False)
        else:self.text(x+18,y+h/2,'Waiting for a capture',15,'#c0c6c6',width=w-28)

    def choose_mode(self):
        self.modes.configure(selectcolor=self.fg)
        self.drop(self.modes,'mode')

    def choose_scan(self):
        for i in range(2):self.scans.entryconfigure(i,state='disabled' if self.a.running else 'normal')
        self.drop(self.scans,'scans')

    def drop(self,menu,key):
        """Open a menu under one of the buttons."""
        b=self.buttons[key]
        menu.configure(bg=self.card,fg=self.fg,activebackground=self.accent,activeforeground=self.bg,disabledforeground=self.muted)
        try:menu.tk_popup(b.winfo_rootx(),b.winfo_rooty()+b.winfo_height())
        finally:menu.grab_release()

    def checkbox(self,n,x,y):
        on=self.a.checks[n].get()
        self.box(x,y,22,22,self.accent if on else self.bg,self.accent if on else self.fg)
        if on:self.c.create_line(x+5,y+11,x+9,y+16,x+17,y+6,fill=self.bg,width=3)

    def nav(self,y):
        a=self.a
        small=104 if self.w>=1000 else 88
        x=self.w-28-142-3*(small+8)
        for j,(k,title,cmd) in enumerate([
            ('mode','Scan setup' if a.running else self.mode+' ▾',a.show_setup if a.running else self.choose_mode),
            ('scans','Scans ▾',self.choose_scan),('time','Timing',a.show_timing),('settings','Settings',a.settings)]):
            width=small if j else 142
            self.button(k,x,y,width,38,title,cmd,BLACK,WHITE)
            x+=width+8
        self.nav_left=self.w-28-142-3*(small+8)

    def meter(self,x,y,w,bg=None,fill=None):
        self.box(x,y,w,13,bg or self.line)
        filled=int(w*self.fraction)
        self.box(x,y,filled,13,fill or self.accent)
        if self.a.design!='Cover Story':
            for i in range(4,filled-5,11):
                self.c.create_line(x+i,y+12,x+i+5,y+1,fill='#bd6923' if fill else self.line,width=2)

    def transport(self,x,y,pop=False):
        a=self.a
        can_pause=str(a.pausebtn.cget('state'))!='disabled'
        if a.running:
            self.button('run',x,y,112,44,a.pausebtn.cget('text'),a.toggle_pause,
                        (ORANGE if pop else self.accent) if can_pause else self.line,
                        BLACK if pop else self.bg,can_pause)
            self.button('stop',x+120,y,115,44,'Stop safely',a.cancel_run,self.line,self.fg,
                        str(a.cancel.cget('state'))!='disabled')
        else:
            ready=self.checked>0 if a.mode.get()==2 else a.mode.get()!=0 or a.limit_valid()
            self.button('run',x,y,112,44,('Start scan','Retry flags',f'Update ({self.checked})','Review')[a.mode.get()],a.begin,
                        (ORANGE if pop else self.accent) if ready else self.line,BLACK if pop else self.bg,ready)
            self.button('stop',x+120,y,115,44,'Scan setup',a.show_setup)

    def agent_limit(self,x,y,color=None):
        """How many agents a new scan covers. Shares its value with scan setup."""
        a=self.a
        edge=self.muted if a.limit_valid() else RED
        self.text(x+38,y+6,'Agent limit',12,color or self.muted,anchor='center')
        self.limit_box.configure(bg=self.fg if self.limit_focus and edge!=RED else edge)
        self.limit.configure(bg=self.bg,fg=self.fg,insertbackground=self.fg)
        self.limit_all.configure(bg=self.bg,fg=self.muted)
        if a.option.get() or self.limit_focus:self.limit_all.place_forget()
        else:self.limit_all.place(relx=.5,rely=.5,anchor='center')
        self.limit_box.place(x=x,y=y+16,width=76,height=28)
        self.used.add('limit')

    def review(self,x,y,w,h,pop=False):
        a=self.a
        locked=a.running and not a.paused
        fn=a.toggle_pause if locked else a.review_selected
        enabled=not locked or (self.flags>0 and str(a.pausebtn.cget('state'))!='disabled')
        title=('Pause to review' if locked else 'Review flags')+f' ({self.flags})'
        if not self.flags and locked:
            title='No flags'
        self.button('review',x,y,w,h,title,fn,(PINK if pop else RED) if enabled else self.line,BLACK if pop else WHITE,enabled)

    def tools(self,x,y,flagged,choices,filtered):
        """Flag filter, and one button that checks or clears every agent listed on any page."""
        on=self.only_flagged
        if flagged or on:
            self.button('flagged',x,y,98,30,f'Flagged ({len(flagged)})',self.toggle_flagged,self.accent if on else self.line,self.bg if on else self.fg)
            x+=106
        if choices:
            clear=all(self.a.checks[n].get() for n in choices)
            self.button('check',x,y,116,30,('Clear ' if clear else 'Select ')+('shown' if filtered else 'all'),lambda:self.a.select_all(not clear,choices))

    def index(self,x,y,w,h,kind):
        a=self.a
        night=kind=='night'
        cover=kind=='cover'
        query=self.search.get().casefold().strip()
        flagged=[n for n in self.names if a.worktree.cache.get(('characters',n),({},(),False))[2]]
        keys=[n for n in (flagged if self.only_flagged else self.names) if query in ck.display(n).casefold() or query in n.casefold()]
        choices=[n for n in keys if n in a.checks] if a.mode.get()==2 and not a.running else []
        # A second row of tools, only while there is something for it to do.
        tools=34 if flagged or self.only_flagged or choices else 0
        if tools:self.tools(x,y+38,flagged,choices,bool(query) or self.only_flagged)
        h-=tools
        cols=1 if night else 2 if cover else 4 if w>=600 else 3 if w>=444 else 2
        rows=max(1,min(10,int((h-55)/(56 if night else 61 if cover else 132))))
        count=rows*cols
        self.pages=max(1,(len(keys)+count-1)//count)
        self.page=min(self.page,self.pages-1)
        if self.focus in keys:
            self.page=keys.index(self.focus)//count
            self.focus=None
        if not night:self.text(x,y+17,'Agent directory' if cover else 'Agent queue',18 if cover else 21,self.fg,'Barlow Condensed' if cover else SANS,width=min(192,w*.4-8),italic=not cover)
        field=x if night else x+min(200,int(w*.4))
        self.entry.configure(bg=self.line,fg=self.fg,insertbackground=self.fg)
        margin=0 if night else 43
        self.entry.place(x=field+margin,y=y+2,width=max(42,x+w-field-margin-106),height=30)
        if not night:self.text(field,y+17,'Find',14,self.muted)
        self.button('back',x+w-97,y+2,26,30,'‹',lambda:self.flip(-1),enabled=self.page>0)
        self.text(x+w-48.5,y+17,f'{self.page+1}/{self.pages}',12,self.fg,MONO,width=43,anchor='center')
        self.button('next',x+w-26,y+2,26,30,'›',lambda:self.flip(1),enabled=self.page+1<self.pages)
        y+=45+tools
        cw=int((w+10)/cols);rh=int((h-45)/rows)
        if not keys:
            self.text(x,y+24,'No matches' if query else 'No flagged agents' if self.only_flagged else 'No agents yet',17,self.muted)
            if not query and not self.only_flagged and not a.running:
                self.text(x,y+53,'Start a scan, or use one you have.',13,self.muted,width=w)
                self.button('open',x,y+74,112,38,'Open scan…',a.open_scan)
                # The narrowest list has no room for both side by side.
                beside=w>=240
                self.button('import',x+120 if beside else x,y+74 if beside else y+118,118,38,'Import JSON…',a.import_scan)
        for i,n in enumerate(keys[self.page*count:][:count]):
            xx=x+(i%cols)*cw;yy=y+(i//cols)*rh
            ww=cw-10;hh=rh-7
            record,notes,warn=a.worktree.cache.get(('characters',n),({},(),False))
            state=a.worktree.states.get(n,'complete' if record else 'pending')
            if warn and state not in ('pending','scanning'):state='review'
            if not a.running and state=='scanning':state='pending'
            color={'complete':'#72d5a9' if a.dark.get() else '#126443','pending':self.muted,
                   'review':'#ff9090' if a.dark.get() else RED,'failed':'#ff9090' if a.dark.get() else RED}.get(state,self.accent)
            mark={'scanning':'LIVE','pending':'WAIT','complete':'SAVED','review':'REVIEW','failed':'FAILED'}.get(state,state.upper())
            photo=a.worktree.assets.source(n)
            checkable=not a.running and a.mode.get()==2 and n in a.checks
            # Listed ahead of the agent's own area, so the box wins the click.
            if checkable:self.areas.append((xx,yy,36,36,('check',n)))
            self.areas.append((xx,yy,ww,hh,n))
            if kind=='pop':
                self.box(xx,yy,ww,hh,self.card,self.accent if state=='scanning' else self.line,10)
                if photo:
                    size=(ww-10,min(hh-33,122))
                    cached=self.zoom.get(n)
                    if not cached or cached[0] is not photo or cached[1]!=size:
                        cached=(photo,size,ImageTk.PhotoImage(portraits.fit(photo,size),master=self.c))
                        self.zoom[n]=cached
                    self.c.create_image(xx+ww/2,yy+(hh-28)/2,image=cached[2])
                else:self.text(xx+12,yy+22,mark,12,color,MONO)
                self.text(xx+10,yy+hh-17,ck.display(n),14,self.fg,width=ww-36)
                self.box(xx+ww-21,yy+hh-22,10,10,color,r=5)
            else:
                if night:self.box(xx,yy,ww,hh,self.line if state=='scanning' else self.card)
                else:self.box(xx,yy,ww,1,self.muted)
                pw=min(106 if cover else 84,max(51,ww-204))
                ph=min(hh-6,int(pw*.55))
                if photo:
                    self.image(('agent',n),photo,xx+4,yy+(hh-ph)/2,pw,ph,center=portraits.center(photo))
                
                elif not checkable:self.text(xx+9,yy+hh/2,str(self.page*count+i+1).zfill(2),16,self.muted,MONO)
                if state=='scanning':self.box(xx,yy+2,3,hh-3,self.accent)
                self.text(xx+pw+12,yy+hh/2,ck.display(n).upper() if cover else ck.display(n),
                          min(26,ww//14) if cover else 15,self.fg,'Barlow Condensed' if cover else SANS,width=ww-pw-74)
                self.text(xx+ww-57,yy+hh/2,mark,12,color,MONO)
            if checkable:self.checkbox(n,xx+7,yy+7)

    def night(self):
        w,h=self.w,self.h
        for x in range(0,w,42):self.c.create_line(x,0,x,h,fill=self.card)
        for y in range(0,h,42):self.c.create_line(0,y,w,y,fill=self.card)
        self.text(22,37,'///',36,self.accent,MONO)
        self.text(105,37,'AGENT SCANNER',32,self.fg,'Barlow Condensed')
        if w>1030:self.text(328,39,'V'+VERSION,14,self.muted,MONO)
        self.nav(18)
        self.box(0,74,w,1,self.line)
        left=max(243,int(w*.235)); right=max(219,int(w*.265))
        x=left+28;rw=w-right-16;mid=rw-x-12
        for xx,ww in ((16,left),(x,mid),(rw,right)):
            self.box(xx,91,ww,h-207,self.card,self.line)
        self.text(29,119,'01   AGENT INDEX',17,self.accent,MONO)
        self.text(28,136,'Find agent',11,self.muted)
        self.index(28,144,left-20,h-268,'night')
        self.text(x+16,120,'02   LIVE FEED',17,self.accent,MONO)
        self.text(x+15,165,self.agent.upper(),min(48,mid//7),self.fg,'Barlow Condensed',mid-30)
        self.text(x+16,208,self.a.frame_title.cget('text'),14,self.muted,MONO,mid-32)
        self.capture(x+14,229,mid-28,h-522)
        self.text(x+16,h-266,'03   EXTRACTION',16,self.accent,MONO)
        rec=self.a.worktree.cache.get(('characters',self.active),({},))[0]
        eq=rec.get('equipment',{})
        engine=eq.get('engine') or {}
        vals=[('W-Engine',('Missing' if engine.get('status')=='missing' else 'Saved') if engine else '—'),
              ('Drive Discs',str(sum(bool(eq.get(k)) and eq[k].get('status')!='missing' for k in SLOTS))+' / 6' if eq else '—')]
        for k,title in [('mindscapes','Mindscape'),('potential_vision','Potential'),('skins','Skins')]:
            vals.append((title,describe(k,rec.get(k))))
        vals.append(('OCR threads',self.a.threads.get()))
        for j,(k,v) in enumerate(vals):
            xx=x+16+(j%3)*(mid-20)//3
            yy=h-231+(j//3)*54
            self.text(xx,yy,k,13,self.muted,width=mid//3-12)
            self.text(xx,yy+20,v,14,width=mid//3-12)
        end=105
        if self.a.artwork:
            i=self.a.cover_index
            ph=min(int((h-212)*.64),h-436)
            self.image('night',screens.cover(i),rw+12,104,right-24,ph,False)
            for j in range(len(screens.COVERS)):
                self.box(rw+right//2-39+j*16,ph+113,12,4,self.accent if i==j else self.line)
            end=ph+129
        self.box(rw+12,end,right-24,1,self.line)
        self.text(rw+14,end+22,'04   EVENT LOG',17,self.accent,MONO)
        logs=self.a.log.get('end-16l','end-1c').splitlines()
        num=max(1,int((h-245-end)/25))
        for j,v in enumerate(logs[-num:]):self.text(rw+14,end+48+j*25,v,13,self.fg,MONO,right-26)
        self.review(rw+12,h-177,right-24,46)
        self.box(0,h-100,w,100,self.card)
        self.text(20,h-72,self.count+'   '+self.percent,17,self.accent,MONO)
        self.meter(20,h-46,left)
        self.text(x+12,h-72,'Elapsed  '+self.a.elapsed.get(),16,self.fg,MONO)
        self.text(x+12,h-38,'Left     '+self.a.remaining.get(),16,self.fg,MONO)
        self.transport(w-258,h-71)
        extra=0
        if self.limited:
            extra=86
            self.agent_limit(w-342,h-71)
        if w-x>580+extra:self.text(x+232,h-54,self.status,14,self.muted,width=w-x-502-extra)
        else:self.text(20,h-21,self.status,12,self.muted,width=left)

    def cover(self):
        w,h=self.w,self.h
        self.box(0,0,w,9,RED)
        self.nav(36)
        room=self.nav_left-32
        self.text(20,59,'AGENT SCANNER',min(91,int(room/6)),self.fg,'Barlow Condensed',room,True)
        self.box(20,107,w-40,4,self.fg)
        self.text(20,132,'SCAN MODE    /    '+self.mode.upper(),15,self.fg,MONO)
        self.text(w-211,132,'EDITION   /   '+VERSION,15,self.fg,MONO)
        poster=min(int(w*.27),int((h-254)*.64))
        x=36+poster;fw=w-x-20
        self.box(20,154,poster,h-248,self.card)
        if self.a.artwork:
            if not self.feature('cover',20,154,poster,h-248):self.art('soldier',20,154,poster,h-248)
        else:self.capture(20,154,poster,h-248)
        self.box(x,154,fw,103,BLACK)
        self.text(x+16,178,self.status.upper(),15,WHITE,MONO,fw-32)
        self.text(x+16,219,self.agent.upper(),60,WHITE,'Barlow Condensed',fw-204,True)
        self.text(w-210,214,self.count,57,WHITE,'Barlow Condensed',185,True)
        self.meter(x,257,fw,self.line,RED)
        self.index(x,282,fw,h-460,'cover')
        self.box(x,h-170,fw,76,RED)
        self.text(x+16,h-132,str(self.flags).zfill(2),37,WHITE,'Barlow Condensed')
        self.text(x+87,h-132,self.flag_text,17,WHITE,width=fw-298)
        self.review(w-212,h-153,177,42)
        self.buttons['review'].configure(bg=BLACK,highlightbackground=BLACK,disabledforeground=WHITE)
        self.box(20,h-79,w-40,3,self.fg)
        self.text(20,h-41,'ELAPSED '+self.a.elapsed.get()+'    /    LEFT '+self.a.remaining.get(),16,self.fg,MONO,w-301-(86 if self.limited else 0))
        if self.limited:self.agent_limit(w-341,h-61)
        self.transport(w-255,h-61)

    def pop(self):
        w,h=self.w,self.h
        height=min(int(h*.27),h-374)
        for y in range(height,h,9):
            self.c.create_line(0,y,w,y,fill=self.card,dash=(1,8))
        self.player.banner(w,height)

        sw=min(360,int((height-9)*1.65))
        if not self.sticker or self.sticker.width()!=sw:
            self.sticker=ImageTk.PhotoImage(lettering.sticker(sw),master=self.c)
        self.c.create_image(24,8,image=self.sticker,anchor='nw')
        self.nav(22)
        y=height
        self.box(18,y,w-36,192,BLACK,'#494249',22)
        self.box(34,y+15,w-68,99,CREAM,r=13)
        start=int(w*.36)
        self.text(50,y+39,'SIDE A  /  '+self.mode.upper(),14,BLACK,MONO,start-60)
        self.text(50,y+79,self.agent.upper(),49,BLACK,'Barlow Condensed',start-60,True)
        for j in range(3):self.box(start+j*9,y+16,5,97,ORANGE)
        self.text(start+45,y+41,self.count+'   '+self.percent,17,BLACK,MONO)
        tape=min(300,int(w*.245))
        self.meter(start+45,y+74,w-tape-start-118,'#c6bca8',ORANGE)
        self.box(w-tape-49,y+27,tape,76,BLACK,r=38)
        for cx in (w-tape-10,w-88):
            self.player.reel(cx,y+65)
        self.player.rotate()
        self.player.run()
        self.meter(w-tape+26,y+59,tape-150,'#514948',ORANGE)
        room=w-502
        times='Elapsed '+self.a.elapsed.get()
        if self.limited:
            room-=86
            self.agent_limit(w-545,y+131,CREAM)
        # Nothing is left to time between scans, so a narrow window can drop it.
        if not self.limited or room>290:times+='   /   Left '+self.a.remaining.get()
        self.text(38,y+139,times,14,CREAM,MONO,room)
        self.text(38,y+167,self.status,14,CREAM,width=room)
        self.review(w-459,y+131,175,44,True)
        self.transport(w-274,y+131,True)
        xx=int(w*.62)
        self.box(22,y+200,w-44,2,self.line)
        self.box(xx-11,y+212,2,h-y-228,self.line)
        self.index(22,y+206,xx-42,h-y-222,'pop')
        self.text(xx,y+223,self.a.frame_title.cget('text'),20,self.fg,SANS,w-xx-20,True)
        self.capture(xx,y+251,w-xx-22,h-y-272)

    def draw(self):
        self.job=None
        if not self.visible:return
        a=self.a
        self.w,self.h=self.c.winfo_width(),self.c.winfo_height()
        if self.w<740 or self.h<540:return
        _,_,night,day=theme.DESIGNS[a.design]
        self.bg,self.card,self.fg,self.muted,self.line,self.accent=night if a.dark.get() else day
        self.c.configure(bg=self.bg)
        if a.design!='Random Play':self.player.stop()
        self.c.delete('all')
        self.used=set()
        self.areas=[]
        if self.path!=a.worktree.path:
            self.path=a.worktree.path
            if not a.running:self.active=None
            self.page=0
            self.only_flagged=False
        self.mode=MODES[a.mode.get()]
        self.status=a.status.get()
        self.checked=sum(v.get() for v in a.checks.values())
        if a.mode.get()==2 and a.checks and not self.checked and not a.running:self.status='Check the agents you want to update'
        # Only a new scan has a limit, and it cannot change once the scan starts.
        self.limited=a.mode.get()==0 and not a.running
        if self.limited and not a.limit_valid():self.status='Enter a whole number above 0, or leave the limit blank'
        self.names=list(dict.fromkeys([*a.worktree.states,*(n for g,n in a.worktree.cache if g=='characters')]))
        queue=a.worktree.queue
        self.flags=len(queue)
        self.flag_text='No flags to review'
        if queue:
            n,k=queue[0]
            desc='Disc '+str(SLOTS.index(k)+1) if k in SLOTS else k.replace('_',' ').title()
            self.flag_text=(n if k=='disc_set' else ck.display(n))+'  /  '+desc
        self.agent=ck.display(self.active) if self.active and not a.signing_in else ('Signing in' if a.signing_in else 'Preparing' if a.running else 'Ready')
        self.count=f'{a.clock.done} / {a.clock.total}' if a.clock and a.clock.total else '0 / —'
        self.fraction=max(0,min(1,float(a.bar['value'])/100)) if str(a.bar['mode'])=='determinate' else 0
        self.percent=f'{self.fraction*100:.1f}'.removesuffix('.0')+'%'
        {'Night Signal':self.night,'Random Play':self.pop,'Cover Story':self.cover}[a.design]()
        for k,b in self.buttons.items():
            if k not in self.used:b.place_forget()
