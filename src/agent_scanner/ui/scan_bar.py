"""The bar for starting and following a scan, shared by the dashboard and Activity."""
import tkinter as tk

from PIL import Image, ImageOps

from agent_scanner import VERSION
from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import USER_DATA
from agent_scanner.scanning.scan_time import last_full
from agent_scanner.ui import css, space, theme
from agent_scanner.ui.formatting import SLOTS
from agent_scanner.ui.painter import MONO, RED, SANS, Painter
from agent_scanner.ui.stage_bar import PICTURED, StageBar

MODES=('New scan','Retry flagged','Update by name','Manual review')
# Height of the scan bar along the bottom.
BAR=76

class ScanBar(StageBar,Painter):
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
        # How much of this agent is done, from 0 to 1.
        self.reading=0
        self.limit_focus=False
        self.widgets()

    def widgets(self):
        """The controls that are not drawn. A preview has none."""
        app,c=self.a,self.c
        # In self.buttons, so finish() hides it whenever it is not drawn.
        self.buttons['limit']=self.limit_box=tk.Frame(c)
        self.limit=tk.Entry(self.limit_box,textvariable=app.option,relief='flat',bd=0,highlightthickness=0,justify='center',font=(SANS,-14))
        self.limit.pack(fill='both',expand=True,padx=2,pady=2)
        self.limit_all=tk.Label(self.limit_box,text='All',bd=0,font=(SANS,-14),cursor='xterm')
        self.limit_all.bind('<Button-1>',lambda e:self.limit.focus_set())
        self.limit.bind('<Escape>',lambda e:app.option.set(''))
        self.limit.bind('<Return>',lambda e:c.focus_set())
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
        self.reading=max(0,min(1,(a.progress or 0)/100*a.clock.total-a.clock.done)) if a.clock and a.clock.total else 0
        return 'Paused' if a.paused else self.step or 'Getting ready'

    def image(self,key,im,x,y,w,h,fit=True,center=(.5,.5)):
        size=(int(w),int(h))
        if min(size)<2:return
        cached=self.images.get(key)
        if not cached or cached[0]!=size or cached[1] is not im:
            self.images[key]=cached=(size,im,self.photo(ImageOps.fit(im,size,method=Image.Resampling.LANCZOS,centering=center) if fit else ImageOps.contain(im,size)))
        self.c.create_image(x+w/2,y+h/2,image=cached[2])

    def capture(self,x,y,w,h):
        x,y,w,h=self.part('.capture',x,y,w,h)
        im=self.a.last_frame
        if im is not None:self.image('capture',im,x+2,y+2,w-4,h-4,False)
        else:self.say('.capture',x+17,y+h/2,'Waiting for a capture',size=15,width=w-28)

    def choose_mode(self):
        self.modes.configure(selectcolor=self.fg)
        self.drop(self.modes,'mode',True)

    def meter(self,x,y,w,bg=None,fill=None):
        look=theme.look('.meter')
        kind=look.get('--layout')
        if kind=='thin':
            y+=4
            filled=round(w*self.fraction)
            self.mark('.meter',x,y,w,5)
            self.box(x,y,w,5,theme.solid(look.fill) if look.fill else self.line,r=2)
            if filled>4:self.box(x,y,filled,5,fill or theme.solid(look.color),r=2)
            return
        if kind=='blocks':
            self.segments(x,y,w,28 if fill is None else 13,self.fraction)
            return
        if bg:self.box(x,y,w,13,bg)
        else:self.part('.meter',x,y,w+1,14)
        filled=int(w*self.fraction)
        self.box(x,y,filled,13,fill or theme.solid(look.color))
        if kind=='stripes':
            stripe=theme.token('--stripe') or (css.hexa(look.fill) if look.fill else self.line)
            for i in range(4,filled-5,11):self.c.create_line(x+i,y+12,x+i+5,y+1,fill=stripe,width=2)

    def scan_bar(self):
        """Everything needed to start a scan, or to follow and stop one."""
        a=self.a
        look=theme.look('.scan')
        if look.get('--layout')=='fields':
            self.plain_bar()
            return
        if look.get('--layout') in PICTURED:
            self.pictured_bar(look.get('--layout'),self.h-BAR,BAR)
            return
        if look.get('--layout')=='floating':
            self.floating_bar()
            return
        w,y=self.w,self.h-BAR
        right=w-20-235
        left=look.get('margin-left',0)
        self.part('.scan',left,y,w-left-look.get('margin-right',0),BAR+1)
        if a.running:
            x=20
            if not a.signing_in:
                for title,value,width in (('Elapsed',a.elapsed.get(),82),('Left',a.remaining.get(),122)):
                    self.say('.scan p',x,y+22,title)
                    self.text(x,y+46,value,14,theme.solid(look.color),MONO,width)
                    x+=width+10
            share='' if a.signing_in or not self.count else self.count+'   '+self.percent
            taken=self.size_of('.scan',share)+14 if share else 0
            if share:self.say('.scan',right-16,y+22,share,anchor='e')
            working=self.live and not a.paused and self.step and '•' in self.status
            self.say('.scan',x,y+22,f'{self.agent}: {self.step}' if working else self.status,width=right-16-taken-x)
            self.meter(x,y+40,right-16-x)
            self.button('run',right,y+16,112,44,'Resume' if a.paused else 'Pause',a.toggle_pause,None if a.can_pause else self.line,enabled=a.can_pause,part='.start')
            self.button('stop',right+120,y+16,115,44,'Stop safely',a.cancel_run)
            return
        self.say('.scan p',20,y+15,'Mode')
        self.button('mode',20,y+27,152,32,self.mode+' ▾',self.choose_mode,size=13)
        x=188
        if self.limited:
            self.agent_limit(x,y+9)
            x+=92
        past=self.last_scan() if a.mode.get()==0 else ''
        self.say('.scan',x,y+(27 if past else 38),self.status,width=right-14-x)
        if past:self.say('.scan p',x,y+49,past,size=13,width=right-14-x)
        title,ready=self.action()
        self.button('run',right,y+16,235,44,title,a.begin,None if ready else self.line,enabled=ready,part='.start')

    def floating_bar(self):
        """Round buttons straight on the page, under whatever is above them."""
        a=self.a
        w,y=self.w,self.h-41
        if self.view is not None and not self.scene:
            # Keeps the words clear of whatever the background picture has here.
            low=space.fade(w,BAR+12,css.color(str(self.bg)))
            self.view=self.view.copy()
            self.view.paste(low,(0,self.h-low.height),low)
            self.piece((theme.version,'low',w),lambda:low,0,self.h-low.height)
        self.part('.scan',0,self.h-BAR,w,BAR)
        right=w-28
        wide=268 if w>=1100 else 200
        if a.running:
            x=24
            self.button('stop',right-wide*.56,y-23,wide*.56,46,'Stop safely',a.cancel_run,part='.start')
            pause=right-wide
            self.button('run',pause,y-23,wide*.44-14,46,'Resume' if a.paused else 'Pause',a.toggle_pause,enabled=a.can_pause,size=16)
            if a.signing_in:
                self.say('.scan',x,y,self.status,width=pause-24-x)
                return
            clock=a.clock
            known=self.live and clock and clock.total and ('•' in self.status or a.paused)
            text=f'Agent {min(clock.done+1,clock.total)} of {clock.total}' if known else self.status
            if known and a.paused:text='Paused. '+text
            left=a.remaining.get()
            note=a.elapsed.get()+' so far'+(f', {left} left' if left[:1].isdigit() else '. '+left if left not in ('','—') else '')
            room=300 if w>=1100 else 224
            self.say('.scan',x,y-11,text,width=room-8)
            self.say('.scan p',x,y+11,note,width=room-8)
            self.meter(x+room,y-6,pause-16-x-room)
            return
        x=24
        x+=self.say('.scan p',x,y,'Mode')+12
        width=self.measure(self.mode+' ▾',13)+34
        self.button('mode',x,y-20,width,40,self.mode+' ▾',self.choose_mode,size=13)
        x+=width+22
        if self.limited:
            x+=self.say('.scan p',x,y,'Agent limit')+12
            look=theme.look('.button')
            back=theme.solid(look.fill,self.bg) if look.fill else self.bg
            edge=theme.tint(RED) if not a.limit_valid() else self.accent if self.limit_focus else None
            if edge:look=css.Look({**look,**{'border-'+s:css.Edge(2,'solid',css.color(str(edge))) for s in css.AROUND}})
            self.dress(look,('.button','limit',str(edge)),x,y-20,70,40)
            self.place_limit(x+15,y-11,40,22,0,back,back,theme.solid(look.color,back),theme.solid(look.color,back),self.font_of(look,13))
            self.used.add('limit')
            x+=92
        title,ready=self.action()
        self.button('run',right-wide,y-25,wide,50,title,a.begin,enabled=ready,part='.start' if ready else '.button',size=18)
        past=self.last_scan() if a.mode.get()==0 else ''
        end=right-wide-24
        self.say('.scan',end,y-(10 if past else 0),self.status,width=end-x,anchor='e')
        if past:self.say('.scan p',end,y+11,past,width=end-x,anchor='e')

    def action(self):
        """What the start button says, and whether it can be used."""
        a=self.a
        ready=self.checked>0 if a.mode.get()==2 else a.mode.get()!=0 or a.limit_valid()
        return ('Start scan','Retry flags',f'Update ({self.checked})','Review')[a.mode.get()],ready and not self.needs_scan

    def plain_bar(self):
        """Olive Drab: a row of form fields, over a status line."""
        a=self.a
        w,y=self.w,self.h-BAR
        self.part('.scan',0,y+3,w,BAR-2)
        for i,color in enumerate(self.edges[::-1]):self.box(24,y+i,w-48,0,'',color)
        self.status_line()
        y+=9
        if a.running:
            self.button('stop',w-124,y,100,28,'Stop safely',a.cancel_run)
            self.button('run',w-214,y,82,28,'Resume' if a.paused else 'Pause',a.toggle_pause,enabled=a.can_pause,part='.start')
            share='' if a.signing_in or not self.count else self.count+'    '+self.percent
            taken=self.measure(share,13)+14 if share else 0
            self.meter(24,y,w-214-16-taken-24)
            if share:self.text(w-228,y+14,share,13,anchor='e')
            return
        self.text(24,y+14,'Mode',13,self.muted)
        x=32+self.measure('Mode',13)
        self.bevel(x,y,150,28,False)
        self.button('mode',x,y,128,28,self.mode,self.choose_mode,self.card)
        self.button('mode arrow',x+126,y,24,28,'▾',self.choose_mode,self.card,self.muted)
        arrow=self.buttons.get('mode arrow')
        if arrow:arrow.configure(takefocus=0)
        x+=168
        if self.limited:
            self.text(x,y+14,'Agent limit',13,self.muted)
            self.limit_field(x+8+self.measure('Agent limit',13),y,28)
        title,ready=self.action()
        # A black outline marks the button that Enter would press in an old dialog.
        if ready:self.box(w-24-171,y-1,171,29,'','#000000')
        self.button('run',w-24-170,y,170,28,title,a.begin,enabled=ready,part='.start')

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

    def agent_limit(self,x,y):
        """How many agents a new scan covers."""
        self.say('.scan p',x,y+6,'Agent limit')
        self.limit_field(x,y+18)

    def limit_field(self,x,y,h=32):
        a=self.a
        valid=a.limit_valid()
        fields=theme.look('.scan').get('--layout')=='fields'
        # Form fields are sunk into the page, so their border only shows when it has something to say.
        back=self.card if fields else theme.solid(theme.look('.scan').fill) if theme.look('.scan').fill and not theme.look('.scan').layers else self.bg
        ink=theme.readable(self.fg if fields else theme.solid(theme.look('.scan').color),back)
        quiet=ink if fields else theme.readable(theme.solid(theme.look('.scan p').color),back)
        rest=back if fields else quiet
        edge=(self.warn if fields else theme.tint(RED)) if not valid else (self.accent if fields else ink) if self.limit_focus else rest
        if fields:
            self.part('.search',x,y,76,h)
            x+=1;y+=1
        self.place_limit(x,y,74 if fields else 76,h-2 if fields else h,1 if fields else 2,edge,back,ink,quiet,self.font(13) if fields else (SANS,-14))
        self.used.add('limit')

    def place_limit(self,x,y,w,h,line,edge,back,ink,quiet,face,left=False):
        self.limit_box.configure(bg=edge)
        self.limit.configure(bg=back,fg=ink,insertbackground=ink,font=face,justify='left' if left else 'center')
        self.limit_all.configure(bg=back,fg=quiet,font=face)
        self.limit.pack_configure(padx=line,pady=line)
        if self.a.option.get() or self.limit_focus:self.limit_all.place_forget()
        elif left:self.limit_all.place(relx=0,rely=.5,anchor='w')
        else:self.limit_all.place(relx=.5,rely=.5,anchor='center')
        self.limit_box.place(x=x,y=y,width=w,height=h)
