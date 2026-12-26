"""The bar for starting and following a scan, shared by the dashboard and Activity."""
import tkinter as tk

from PIL import ImageOps, Image, ImageTk

from agent_scanner import VERSION
from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import USER_DATA
from agent_scanner.scanning.scan_time import last_full
from agent_scanner.ui import theme
from agent_scanner.ui.formatting import SLOTS
from agent_scanner.ui.painter import BLACK, CREAM, MONO, ORANGE, RED, SANS, WHITE, Painter

MODES=('New scan','Retry flagged','Update by name','Manual review')
# Height of the scan bar along the bottom.
BAR=76

class ScanBar(Painter):
    """A canvas with the scan bar along its bottom edge. Subclasses provide refresh()."""
    def __init__(self,app,c):
        super().__init__(app,c)
        # The agent being read, or picked.
        self.active=None
        self.images={}
        self.step=''
        # Drive Disc being read, from 0. All six are done at 6, none yet at -1.
        self.disc=-1
        self.past=None
        # In self.buttons, so finish() hides it whenever it is not drawn.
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
        self.modes=tk.Menu(c,tearoff=0,font=(SANS,-14))
        for i,title in enumerate(MODES):
            self.modes.add_radiobutton(label=title,variable=app.mode,value=i)

    def read_state(self):
        """Take what the bar and the scanning views show from the app."""
        a=self.a
        self.mode=MODES[a.mode.get()]
        self.status=a.status.get()
        self.checked=sum(v.get() for v in a.checks.values())
        if a.mode.get()==2 and a.checks and not self.checked and not a.running:self.status='Check the agents you want to update'
        self.needs_scan=a.mode.get()>0 and not a.records.path
        if self.needs_scan and not a.running:self.status='Open a saved scan first'
        # Only a new scan has a limit, and it cannot change once the scan starts.
        self.limited=a.mode.get()==0 and not a.running
        if self.limited and not a.limit_valid():self.status='Enter a whole number above 0, or leave the limit blank'
        # Signing in leaves the last scan on screen.
        self.live=a.running and not a.signing_in
        self.agent=ck.display(self.active) if self.active else 'Starting'
        self.count=f'{a.clock.done} / {a.clock.total}' if a.clock and a.clock.total else ''
        self.fraction=max(0,min(1,(a.progress or 0)/100))
        self.percent=f'{self.fraction*100:.1f}'.removesuffix('.0')+'%'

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
        return 'Paused' if a.paused else self.step or 'Getting ready'

    def image(self,key,im,x,y,w,h,fit=True,center=(.5,.5)):
        size=(int(w),int(h))
        if min(size)<2:return
        cached=self.images.get(key)
        if not cached or cached[0]!=size or cached[1] is not im:
            pic=ImageOps.fit(im,size,method=Image.Resampling.LANCZOS,centering=center) if fit else ImageOps.contain(im,size)
            cached=(size,im,ImageTk.PhotoImage(pic,master=self.c))
            self.images[key]=cached
        self.c.create_image(x+w/2,y+h/2,image=cached[2])

    def capture(self,x,y,w,h):
        self.box(x,y,w,h,'#1d1e1e',self.line)
        im=self.a.last_frame
        if im is not None:self.image('capture',im,x+3,y+3,w-6,h-6,False)
        else:self.text(x+18,y+h/2,'Waiting for a capture',15,'#c0c6c6',width=w-28)

    def choose_mode(self):
        self.modes.configure(selectcolor=self.fg)
        self.drop(self.modes,'mode',True)

    def meter(self,x,y,w,bg=None,fill=None):
        if self.plain:
            self.segments(x,y,w,28,self.fraction)
            return
        self.box(x,y,w,13,bg or self.line)
        filled=int(w*self.fraction)
        self.box(x,y,filled,13,fill or self.accent)
        if self.a.design!='Cover Story':
            for i in range(4,filled-5,11):
                self.c.create_line(x+i,y+12,x+i+5,y+1,fill=theme.tint('#bd6923') if fill else self.line,width=2)

    def scan_bar(self):
        """Everything needed to start a scan, or to follow and stop one."""
        a=self.a
        if self.plain:
            self.plain_bar()
            return
        color,ink,muted,accent,face={'Cover Story':('',self.fg,self.muted,RED,WHITE),'Random Play':(BLACK,CREAM,'#dbcaba',ORANGE,BLACK),
                                     'Night Signal':(self.card,self.fg,self.muted,self.accent,self.bg)}[a.design]
        w,y=self.w,self.h-BAR
        right=w-20-235
        if color:self.box(0,y,w,BAR,color)
        if a.design=='Cover Story':self.box(20,y,w-40,4,self.fg)
        elif a.design=='Night Signal':self.box(0,y,w,1,self.line)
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
        title,ready=self.action()
        self.button('run',right,y+16,235,44,title,a.begin,accent if ready else self.line,face,ready)

    def action(self):
        """What the start button says, and whether it can be used."""
        a=self.a
        ready=self.checked>0 if a.mode.get()==2 else a.mode.get()!=0 or a.limit_valid()
        return ('Start scan','Retry flags',f'Update ({self.checked})','Review')[a.mode.get()],ready and not self.needs_scan

    def plain_bar(self):
        """Olive Drab: a row of form fields, over a status line."""
        a=self.a
        w,y=self.w,self.h-BAR
        for i,color in enumerate(self.edges[::-1]):self.box(24,y+i,w-48,0,'',color)
        self.status_line()
        y+=9
        if a.running:
            self.button('stop',w-124,y,100,28,'Stop safely',a.cancel_run)
            self.button('run',w-214,y,82,28,'Resume' if a.paused else 'Pause',a.toggle_pause,enabled=a.can_pause)
            share='' if a.signing_in or not self.count else self.count+'    '+self.percent
            taken=self.measure(share,13)+14 if share else 0
            self.meter(24,y,w-214-16-taken-24)
            if share:self.text(w-228,y+14,share,13,anchor='e')
            return
        self.text(24,y+14,'Mode',13,self.muted)
        x=32+self.measure('Mode',13)
        self.button('mode',x,y,128,28,self.mode,self.choose_mode,self.card)
        self.button('mode arrow',x+126,y,24,28,'▾',self.choose_mode,self.card,self.muted)
        self.buttons['mode arrow'].configure(takefocus=0)
        self.bevel(x,y,150,28,False)
        x+=168
        if self.limited:
            self.text(x,y+14,'Agent limit',13,self.muted)
            self.limit_field(x+8+self.measure('Agent limit',13),y,28)
        title,ready=self.action()
        # A black outline marks the button that Enter would press in an old dialog.
        if ready:self.box(w-24-171,y-1,171,29,'','#000000')
        self.button('run',w-24-170,y,170,28,title,a.begin,enabled=ready)
        self.buttons['run'].configure(font=self.font(13,bold=True))

    def status_line(self):
        """The last line of Olive Drab's window."""
        a=self.a
        y=self.h-14
        if a.running and not a.signing_in:note=f'Elapsed {a.elapsed.get()}    Left {a.remaining.get()}'
        else:note=self.last_scan() if a.mode.get()==0 else ''
        right=self.w-16
        for value in (VERSION,note):
            if value:
                self.text(right,y,value,12,self.muted,anchor='e')
                right-=self.measure(value,12)+20
        working=self.live and not a.paused and self.step and '•' in self.status
        self.text(16,y,f'{self.agent}: {self.step}' if working else self.status,12,width=right-16)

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
        self.text(x,y+6,'Agent limit',12,color)
        self.limit_field(x,y+18)

    def limit_field(self,x,y,h=32):
        a=self.a
        valid=a.limit_valid()
        # Olive Drab sinks the field into the page, so its border only shows when it has something to say.
        back=self.card if self.plain else self.bg
        rest=back if self.plain else self.muted
        self.limit_box.configure(bg=(self.warn if self.plain else RED) if not valid else (self.accent if self.plain else self.fg) if self.limit_focus else rest)
        face=self.font(13) if self.plain else (SANS,-14)
        self.limit.configure(bg=back,fg=self.fg,insertbackground=self.fg,font=face)
        self.limit_all.configure(bg=back,fg=self.fg if self.plain else self.muted,font=face)
        self.limit.pack_configure(padx=1 if self.plain else 2,pady=1 if self.plain else 2)
        if self.plain:
            self.bevel(x,y,76,h,False)
            x+=1;y+=1
        if a.option.get() or self.limit_focus:self.limit_all.place_forget()
        else:self.limit_all.place(relx=.5,rely=.5,anchor='center')
        self.limit_box.place(x=x,y=y,width=74 if self.plain else 76,height=h-2 if self.plain else h)
        self.used.add('limit')
