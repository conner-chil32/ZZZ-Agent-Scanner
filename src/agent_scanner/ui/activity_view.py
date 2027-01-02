"""Activity: how long a scan takes and why, the log, and the latest screenshot."""
import tkinter as tk
from tkinter import ttk

from agent_scanner.ui import css, portraits, problem_report, theme, timing
from agent_scanner.ui.lineup_pages import LineupActivity
from agent_scanner.ui.olive_activity import OliveActivity
from agent_scanner.ui.page import Page
from agent_scanner.ui.pages import BORDERS, TEXT, Canvas
from agent_scanner.ui.painter import BLACK, BROWN, CREAM, MONO, PLAIN, RED
from agent_scanner.ui.planet_pages import PlanetActivity
from agent_scanner.ui.scan_bar import BAR, ScanBar
from agent_scanner.ui.wanted_pages import WantedActivity

BIG='Barlow Condensed'

class LogView(tk.Text):
    """Second view of a Text widget. Both always hold the same lines."""
    def __init__(self,source,master,**options):
        tk.BaseWidget._setup(self,master,{})
        self.tk.call(source._w,'peer','create',self._w)
        self.configure(**options)

class ActivityView(Page):
    title='Activity'
    key='activity'

    def build(self):
        # The board draws the same scan bar as the dashboard in place of a footer.
        self.footer.destroy()
        canvas=tk.Canvas(self.win,highlightthickness=0,bd=0)
        canvas.pack(fill='both',expand=True)
        self.board=Board(self.app,canvas)

    def lock(self):
        self.board.refresh()

    def sync(self):
        self.board.refresh()

    def logged(self):
        # Stay put if the user has scrolled up to read.
        if self.board.follow_log:self.board.log.see('end')

    def captured(self):
        self.board.refresh()

    def close(self,restore=True):
        self.board.stop()
        super().close(restore)

class Board(OliveActivity,WantedActivity,PlanetActivity,LineupActivity,Canvas,ScanBar):
    page_area='.activity'

    def __init__(self,app,canvas):
        super().__init__(app,canvas)
        self.job=self.beat=None
        self.by='agent'
        self.first=0
        self.follow_rows=True
        self.follow_log=True
        self.over=None
        self.areas=[]
        self.list=(0,0,0,0)
        self.fits=1
        # Olive Drab's table and graph: sort column, rows in order, headings, and where the bars are.
        self.sort=(None,False)
        self.order=[]
        self.heads=[]
        self.bars=[]
        self.plot=(0,0,0,0)
        self.source=self.data=None
        self.log=LogView(app.log,canvas,state='disabled',relief='flat',wrap='word',width=10,height=3,padx=0,pady=0,highlightthickness=0,yscrollcommand=self.log_moved)
        self.log_scroll=ttk.Scrollbar(canvas,command=self.scroll_log)
        self.row_scroll=ttk.Scrollbar(canvas,command=self.scroll_rows)
        # In self.buttons, so finish() hides the ones a style did not place.
        self.buttons.update(log=self.log,log_scroll=self.log_scroll,row_scroll=self.row_scroll)
        # A disabled Text does not take focus by itself, and selecting text to copy needs it.
        self.log.bind('<Button-1>',lambda e:self.log.focus_set())
        # Only the user leaves the newest line. A resize does not.
        self.log.bind('<Configure>',lambda e:self.follow_log and self.log.see('end'))
        for key in ('<MouseWheel>','<KeyRelease>','<ButtonRelease-1>'):self.log.bind(key,lambda e:self.c.after_idle(self.left_log),add='+')
        canvas.bind('<Configure>',self.refresh)
        canvas.bind('<Motion>',lambda e:self.point(e.x,e.y))
        canvas.bind('<Button-1>',self.press)
        canvas.bind('<Leave>',lambda e:self.point(-1,-1))
        canvas.bind('<MouseWheel>',self.wheel)
        self.traces=[(v,v.trace_add('write',self.refresh)) for v in (app.status,app.meta,app.elapsed,app.remaining,app.mode,app.option)]
        self.tick()

    def stop(self):
        for var,trace in self.traces:var.trace_remove('write',trace)
        for job in (self.job,self.beat):
            if job is not None:self.c.after_cancel(job)
        self.traces=[];self.job=self.beat=None

    def tick(self):
        """Timing changes all through a scan, with or without a message."""
        self.beat=self.c.after(500,self.tick)
        if self.a.running or self.data is None:self.refresh()

    def refresh(self,*args):
        if self.traces and self.job is None:self.job=self.c.after(50,self.draw)

    def read_timing(self):
        a=self.a
        if a.meter:
            # A finished report never changes, so read it once more and keep it.
            if a.meter.end is None or self.source is not a.meter:
                self.data=timing.Timing(a.meter.report(),a.meter.end is None)
                self.source=a.meter if a.meter.end is not None else None
        elif a.running:self.data=self.source=None
        elif self.source!=a.records.path or self.data is None:
            self.source=a.records.path
            self.data=timing.saved(self.source) if self.source else None

    def draw(self):
        self.job=None
        if self.c.winfo_width()<740 or self.c.winfo_height()<440:return
        a=self.a
        self.start()
        self.areas=[]
        self.heads=[]
        self.bars=[]
        self.active=a.layout.active
        self.read_state()
        self.follow()
        self.read_timing()
        # The color of each kind of work in the chart.
        self.colors={part:theme.Fixed(theme.token('--chart-'+part.lower())) for part in timing.PARTS}
        page=self.bg
        self.thin=6 if a.design in ('The Stage','The Lineup') else 16
        self.bar_style('Vertical.TScrollbar')
        self.behind(self.h-BAR)
        {'Cover Story':self.cover,'Random Play':self.pop,'Night Signal':self.night,'Olive Drab':self.olive,'Wanted':self.wanted,'The Stage':self.planet,'The Lineup':self.pegged}.get(a.design,self.cover)()
        self.bg=page
        self.scan_bar()
        self.finish()

    # Layouts

    def cover(self):
        """Cover Story: the answer in large type, then a bar for each agent."""
        w,end=self.w,self.h-BAR-14
        d=self.data
        side=max(176,min(300,int(w*.2)))
        y=14
        self.words('.note',20,y+8,'Scan time so far' if self.live else 'Last run' if d and not self.a.meter else 'Scan time',14,self.muted,width=side)
        self.words('.time',20,y+50,timing.clock(d.total) if d else '–:––',72,self.fg,BIG,side,True)
        self.box(20,y+90,side,4,RED)
        yy=y+118
        if d:
            for value,note in ((f'{d.average:.1f} S' if d.average else '',f'per agent, {d.agents} read'),(timing.PHRASES[d.top].upper() if d.top else '',f'took the most time, {d.share:.0%}'),
                               (d.slowest.title.upper() if d.slowest and d.agents>1 else '',f'took the longest, {d.slowest.total:.1f} s' if d.slowest else '')):
                if not value or yy+34>end:continue
                self.words('.fact',20,yy,value,30,self.fg,BIG,side,True)
                self.words('.note',20,yy+24,note,13,self.muted,width=side)
                yy+=62
        if self.a.last_frame is not None and end-yy>110:self.shot(20,yy,side,end-yy,self.muted)
        x=20+side+24
        self.rule(x-12,y,1,end-y,draw=lambda color:self.c.create_line(x-12,y,x-12,end,fill=color))
        width=w-20-x
        self.words('h2',x,y+18,'WHERE THE TIME GOES' if self.live else 'HOW THE TIME WAS SPENT',36,self.fg,BIG,width-190,True)
        self.switch(x+width,y+3,self.fg,self.bg)
        log=max(112,int((end-y)*.3))
        self.timeline(x,y+44,width,end-log-y-56,self.fg,self.muted,self.line,self.bg,'photo')
        self.rule(x,end-log,width)
        self.words('h3',x,end-log+20,'LOG',28,self.fg,BIG,italic=True)
        self.log_buttons(x+width,end-log+6)
        self.show_log(x,end-log+40,width,log-40,self.bg,self.fg)

    def pop(self):
        """Random Play: the back of a tape, with a track for each agent."""
        w,end=self.w,self.h-BAR-14
        d=self.data
        y=14
        side=max(230,min(420,int(w*.32)))
        width=w-40-side-14
        self.put('.panel',20,y,width,end-y,CREAM,r=13)
        self.words('h2',36,y+28,'TRACK LIST',38,BLACK,BIG,italic=True)
        if d and width>560:self.words('.note',200,y+30,f"{d.agents} track{'' if d.agents==1 else 's'}, {timing.clock(d.total)}",13,BROWN,MONO,width-390)
        self.switch(20+width-14,y+13,BLACK,CREAM,'#e2d3ac')
        self.timeline(36,y+52,width-32,end-y-60,BLACK,BROWN,'#e2d3ac',CREAM,'number')
        x=w-20-side
        frame=self.a.last_frame is not None
        split=y+int((end-y)*.52) if frame else end
        self.put('.panel',x,y,side,split-y,self.card,r=13)
        self.words('h3',x+16,y+24,'Liner notes',16,self.accent,italic=True)
        self.log_buttons(x+side-12,y+10,side<300)
        self.show_log(x+16,y+46,side-26,split-y-58,self.card,self.fg)
        if frame:self.shot(x,split+12,side,end-split-12,self.muted)

    def night(self):
        """Night Signal: four readouts, a timeline on a grid, and the event log."""
        w,end=self.w,self.h-BAR-14
        d=self.data
        y=14
        cell=(w-40-36)/4
        for i,(title,value) in enumerate((('Scan time',timing.clock(d.total) if d else '–'),('Per agent',f'{d.average:.1f} s' if d and d.average else '–'),
                ('Slowest',d.slowest.title if d and d.slowest else '–'),('Read again',(f"{d.retries} item{'' if d.retries==1 else 's'}" if d.retries else 'None') if d else '–'))):
            x=20+i*(cell+12)
            self.put('.panel',x,y,cell,62,self.card,self.line)
            self.words('.note',x+14,y+16,title,13,self.muted,width=cell-28)
            self.words('.fact',x+14,y+42,value.upper(),28,self.fg,BIG,cell-28)
        y+=74
        side=max(226,min(400,int(w*.31)))
        width=w-40-side-12
        self.put('.panel',20,y,width,end-y,self.card,self.line)
        self.words('h2',34,y+22,'Timeline',15,self.accent,MONO)
        self.switch(20+width-12,y+9,self.accent,self.card)
        self.timeline(34,y+44,width-28,end-y-52,self.fg,self.muted,self.line,self.card,'grid')
        x=w-20-side
        frame=self.a.last_frame is not None
        split=y+int((end-y)*.55) if frame else end
        self.put('.panel',x,y,side,split-y,self.card,self.line)
        self.words('h3',x+14,y+22,'Event log',15,self.accent,MONO)
        self.log_buttons(x+side-10,y+9,side<300)
        self.show_log(x+14,y+46,side-24,split-y-56,self.card,self.fg)
        if frame:self.shot(x,split+12,side,end-split-12,self.muted)

    # Pieces

    def switch(self,right,y,on,off,rest=None):
        """Choose between a bar for each agent and one for each kind of work."""
        for key,title,width in (('step','By step',80),('agent','By agent',86)):
            right-=width
            here=self.by==key
            self.push('.button','by '+key,right,y,width-4,28,title,lambda k=key:self.choose(k),on if here else rest or self.line,off if here else on if rest else self.fg,size=12,states=('on',) if here else ())

    def choose(self,by):
        self.by=by
        self.first=0
        self.follow_rows=True
        self.over=None
        self.refresh()

    def timeline(self,x,y,w,h,ink,muted,rule,back,kind):
        """The chart, its key, and a line of detail for the row under the pointer."""
        d=self.data
        foot=y+h-12
        if not d or not (d.rows if self.by=='agent' else d.steps):
            self.no_timing(x,y,w,ink,muted)
            return
        if self.by=='agent':
            xx=x
            for part in timing.PARTS:
                if part=='Other' and d.parts[part]<.05:continue
                size=self.wide('.note',part,13)
                if xx+size+19>x+w:break
                if kind=='round':self.dot(xx,y+10,self.colors[part])
                else:self.box(xx,y+4,11,11,self.colors[part])
                self.words('.note',xx+17,y+10,part,13,muted)
                xx+=size+(34 if w>430 else 26)
            y+=26;h-=26
            rows=d.rows
            longest=max(r.total for r in rows)
        else:
            rows=d.steps
            longest=rows[0][1]
        size=38 if kind in ('photo','print') and self.by=='agent' else 40 if kind=='round' else 34
        room=h-24
        self.fits=max(1,room//size)
        size=min(size+6,room/self.fits)
        last=max(0,len(rows)-self.fits)
        # Keep up with a scan until the user scrolls back.
        self.first=last if self.live and self.follow_rows and self.by=='agent' else min(self.first,last)
        self.list=(x,y,w,room)
        if last:
            w-=22
            self.row_scroll.place(x=x+w+22-self.thin,y=y,width=self.thin,height=room)
            self.used.add('row_scroll')
            self.row_scroll.set(self.first/len(rows),(self.first+self.fits)/len(rows))
        names=min(190,max(132 if kind=='round' else 92,int(w*.27)))
        if self.by=='step':names=min(280,int(w*.5))
        start=x+names
        value=104 if self.by=='step' else 58
        length=w-names-value-8
        number=0
        for i,row in enumerate(rows):
            if self.by=='agent' and row.agent:number+=1
            if not self.first<=i<self.first+self.fits:continue
            yy=y+(i-self.first)*size
            middle=yy+size/2
            hot=('hover',) if self.over==i else ()
            self.put('.row',x-6,yy+1,w+12,size-1,rule if hot else '',states=hot)
            if kind!='round':self.rule(x,yy,w,2 if kind=='number' else 1,rule)
            if kind=='grid':
                for j in range(1,9):self.c.create_line(start+j*length/8,yy+5,start+j*length/8,yy+size-4,fill=theme.tint(muted if self.over==i else rule))
            left=x
            if self.by=='step':
                name,seconds,share,calls=row
                self.words('.row .name',left,middle,name,13,ink,width=names-10,states=hot)
                if kind=='round':self.colored(start,middle,length*seconds/longest,[(length,self.colors[timing.part(name)])])
                else:self.box(start,middle-6,max(2,length*seconds/longest),12,self.colors[timing.part(name)])
                self.words('.row .value',x+w,middle,f'{seconds:.1f} s {share:4.0%}',12,ink,MONO,anchor='e',states=hot)
            else:
                if kind=='number':
                    if row.agent:self.words('.note',left,middle,str(number),12,muted,MONO)
                    left+=28
                elif kind in ('photo','print'):
                    photo=self.a.records.assets.source(row.agent) if row.agent else None
                    if photo and kind=='print':self.printed(('row',row.agent),photo,left,yy+3,44,int(size)-5)
                    elif photo:self.image(('row',row.agent),photo,left,yy+3,44,int(size)-5,center=portraits.center(photo))
                    if names>140 or photo:left+=52
                elif kind=='round':
                    photo=self.a.records.assets.source(row.agent) if row.agent else None
                    face=min(36,int(size)-6)
                    if photo:self.round_photo(photo,left,middle-face/2,face)
                    left+=face+12
                self.words('.row .name',left,middle,row.title,13,self.red if kind=='print' and d.slowest and row is d.slowest else ink if row.agent else muted,'Cinzel' if kind=='print' else None,start-left-8,kind=='number',states=hot)
                xx=start
                if kind=='round':self.colored(start,middle,length*row.total/longest,[(length*row.parts[p]/longest,self.colors[p]) for p in timing.PARTS if length*row.parts[p]/longest>=.8])
                for part in timing.PARTS if kind!='round' else ():
                    piece=length*row.parts[part]/longest
                    if piece<.8:continue
                    self.box(xx,middle-7,max(1,piece-1.5),14,self.colors[part])
                    xx+=piece
                self.words('.row .value',x+w,middle,timing.clock(row.total) if kind=='number' and row.total>=60 else f'{row.total:.1f} s',12,ink,MONO,anchor='e',states=hot)
            self.areas.append((yy,yy+size,i))
        if kind!='round':self.rule(x,y+self.fits*size,w,1,rule)
        self.words('.note',x,foot,self.detail(rows),12,muted,width=w)

    def no_timing(self,x,y,w,ink=None,muted=None):
        self.words('.fact',x,y+34,'Finding agents…' if self.live else 'No timing for this scan',17,ink,width=w)
        if not self.live:self.words('.note',x,y+60,'Run a scan to see where the time goes.' if self.data is None else 'The last run ended too soon to measure.',13,muted or self.muted,width=w)

    def detail(self,rows):
        d=self.data
        if self.over is not None and self.over<len(rows):
            row=rows[self.over]
            if self.by=='agent':return row.words()
            name,seconds,share,calls=row
            return f'{name}: {seconds:.2f} s, {share:.1%} of the time'+(f', {calls} times, {1000*seconds/calls:.0f} ms each' if calls else '')
        if self.by=='step':return d.together
        against=self.a.speed.get().partition('•')[2].strip() if not self.live else ''
        if self.a.design in ('Cover Story','Wanted'):return against or 'Point at an agent to see the numbers.'
        return d.headline()+(f'. {against}' if against else '')

    def shot(self,x,y,w,h,muted):
        """The latest screenshot, under its name."""
        self.words('.note',x,y+8,self.a.capture_title,12,muted,width=w)
        self.capture(x,y+22,w,h-22)

    def log_buttons(self,right,y,narrow=False):
        for key,title,width,fn in (('report','Report' if narrow else 'Report a problem',68 if narrow else 132,lambda:problem_report.show(self.a)),('copy','Copy',54,self.copy)):
            right-=width
            self.push('.button',key,right,y,width-6,26,title,fn,size=12)

    def log_look(self,x,y,w,h,bg,fg):
        """The colors and font of the log, as (background, text, font, size, bold, italic). Draws the border around it."""
        part=self.named('.log')
        face=PLAIN if self.plain else MONO
        usual=css.Look({'fill':css.color(str(theme.tint(bg))),'color':css.color(str(theme.tint(fg))),'font-family':(face,),'font-size':13,'font-weight':False,'font-style':False,'text-transform':'none'})
        self.usually('.log',{**usual,**{b:css.NONE for b in BORDERS}})
        self.mark(part,x-8,y-6,w+10,h+12)
        look=theme.look(part)
        if look.fill:bg=theme.solid(look.fill,bg)
        if look.fill or any(b in look for b in BORDERS):
            self.dress(css.Look({'fill':css.color(str(theme.tint(bg))),**{b:look.get(b) for b in BORDERS}}),(part,),*map(round,(x-8,y-6,w+10,h+12)))
        if look.color or look.fill:fg=theme.readable(theme.solid(look.color or usual.color,bg),str(bg))
        if not any(k in look for k in TEXT):return bg,fg,face,13,False,False
        full=css.Look({**usual,**look})
        if look.font_family:face=self.face(look)
        return bg,fg,face,full.font_size,bool(full.font_weight and face!=MONO),bool(full.font_style)

    def show_log(self,x,y,w,h,bg,fg):
        bg,fg,face,size,bold,italic=self.log_look(x,y,w,h,bg,fg)
        style=' '.join(word for word,on in (('bold',bold),('italic',italic)) if on)
        self.log.configure(bg=bg,fg=fg,font=(face,-size,*([style] if style else [])),insertbackground=fg,selectbackground=self.accent,selectforeground=self.bg)
        self.log.place(x=x,y=y,width=w-20,height=h)
        self.used.add('log')
        first,last=self.log.yview()
        if first>0 or last<1:
            self.log_scroll.place(x=x+w-self.thin,y=y,width=self.thin,height=h)
            self.used.add('log_scroll')

    def bar_style(self,name):
        """Give both scrollbars a look. The Style Editor draws its own."""
        for bar in (self.row_scroll,getattr(self,'log_scroll',None)):
            if isinstance(bar,ttk.Scrollbar) and str(bar.cget('style'))!=name:bar.configure(style=name)

    def scroll_log(self,*args):
        self.log.yview(*args)
        self.left_log()

    def left_log(self):
        if self.traces:self.follow_log=self.log.yview()[1]>=1

    def log_moved(self,first,last):
        self.log_scroll.set(first,last)
        if (float(first)>0 or float(last)<1)!=('log_scroll' in self.used):self.refresh()

    def copy(self):
        """Copy the selected lines, or the whole log."""
        try:text=self.log.get('sel.first','sel.last')
        except tk.TclError:text=self.a.log.get('1.0','end-1c')
        self.c.clipboard_clear()
        self.c.clipboard_append(text)
        if self.a.design=='Wanted':return self.mark_copied()
        self.buttons['copy'].configure(text='Copied')
        self.c.after(1200,self.refresh)

    # Pointer and scrolling

    def point(self,x,y):
        left,_,width,_=self.list
        over=next((i for top,bottom,i in self.areas if top<=y<bottom),None) if left-6<=x<=left+width else None
        if over is None and self.by=='agent':over=self.bar_at(x,y)
        self.c.configure(cursor='hand2' if any(a<=x<a+w and b<=y<b+h for a,b,w,h,_ in self.heads) else '')
        if over!=self.over:
            self.over=over
            self.refresh()

    def wheel(self,event):
        x,y,w,h=self.list
        if x<=event.x<=x+w and y<=event.y<=y+h:self.go(self.first+(-2 if event.delta>0 else 2))

    def go(self,first):
        count=len((self.data.rows if self.by=='agent' else self.data.steps)) if self.data else 0
        last=max(0,count-self.fits)
        self.first=max(0,min(last,first))
        self.follow_rows=self.first==last
        self.refresh()

    def scroll_rows(self,kind,amount,what=''):
        count=len((self.data.rows if self.by=='agent' else self.data.steps)) if self.data else 0
        self.go(round(float(amount)*count) if kind=='moveto' else self.first+int(amount)*(self.fits if what=='pages' else 1))
