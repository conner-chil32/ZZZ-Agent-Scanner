"""Activity: how long a scan takes and why, the log, and the latest screenshot."""
import tkinter as tk
from tkinter import ttk

from agent_scanner.ui import portraits, problem_report, theme, timing
from agent_scanner.ui.olive_activity import OliveActivity
from agent_scanner.ui.page import Page
from agent_scanner.ui.painter import BLACK, BROWN, CREAM, MONO, PLAIN, RED
from agent_scanner.ui.scan_bar import BAR, ScanBar

BIG='Barlow Condensed'
COLORS={'Waiting':'#c98a3a','Capture':'#5b9bd5','Reading':'#8b7fd0','Retries':'#5fb389','Other':'#8c8c8c'}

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

class Board(OliveActivity,ScanBar):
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
        {'Cover Story':self.cover,'Random Play':self.pop,'Night Signal':self.night,'Olive Drab':self.olive}[a.design]()
        self.scan_bar()
        self.finish()

    # Layouts

    def cover(self):
        """Cover Story: the answer in large type, then a bar for each agent."""
        w,end=self.w,self.h-BAR-14
        d=self.data
        side=max(176,min(300,int(w*.2)))
        y=14
        self.text(20,y+8,'Scan time so far' if self.live else 'Last run' if d and not self.a.meter else 'Scan time',14,self.muted,width=side)
        self.text(20,y+50,timing.clock(d.total) if d else '–:––',72,self.fg,BIG,side,True)
        self.box(20,y+90,side,4,RED)
        yy=y+118
        if d:
            for value,note in ((f'{d.average:.1f} S' if d.average else '',f'per agent, {d.agents} read'),(timing.PHRASES[d.top].upper() if d.top else '',f'took the most time, {d.share:.0%}'),
                               (d.slowest.title.upper() if d.slowest and d.agents>1 else '',f'took the longest, {d.slowest.total:.1f} s' if d.slowest else '')):
                if not value or yy+34>end:continue
                self.text(20,yy,value,30,self.fg,BIG,side,True)
                self.text(20,yy+24,note,13,self.muted,width=side)
                yy+=62
        if self.a.last_frame is not None and end-yy>110:self.shot(20,yy,side,end-yy,self.muted)
        x=20+side+24
        self.c.create_line(x-12,y,x-12,end,fill=self.line)
        width=w-20-x
        self.text(x,y+18,'WHERE THE TIME GOES' if self.live else 'HOW THE TIME WAS SPENT',36,self.fg,BIG,width-190,True)
        self.switch(x+width,y+3,self.fg,self.bg)
        log=max(112,int((end-y)*.3))
        self.timeline(x,y+44,width,end-log-y-56,self.fg,self.muted,self.line,self.bg,'photo')
        self.box(x,end-log,width,1,self.line)
        self.text(x,end-log+20,'LOG',28,self.fg,BIG,italic=True)
        self.log_buttons(x+width,end-log+6)
        self.show_log(x,end-log+40,width,log-40,self.bg,self.fg)

    def pop(self):
        """Random Play: the back of a tape, with a track for each agent."""
        w,end=self.w,self.h-BAR-14
        d=self.data
        y=14
        side=max(230,min(420,int(w*.32)))
        width=w-40-side-14
        self.box(20,y,width,end-y,CREAM,r=13)
        self.text(36,y+28,'TRACK LIST',38,BLACK,BIG,italic=True)
        if d and width>560:self.text(200,y+30,f"{d.agents} track{'' if d.agents==1 else 's'}, {timing.clock(d.total)}",13,BROWN,MONO,width-390)
        self.switch(20+width-14,y+13,BLACK,CREAM,'#e2d3ac')
        self.timeline(36,y+52,width-32,end-y-60,BLACK,BROWN,'#e2d3ac',CREAM,'number')
        x=w-20-side
        frame=self.a.last_frame is not None
        split=y+int((end-y)*.52) if frame else end
        self.box(x,y,side,split-y,self.card,r=13)
        self.text(x+16,y+24,'Liner notes',16,self.accent,italic=True)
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
            self.box(x,y,cell,62,self.card,self.line)
            self.text(x+14,y+16,title,13,self.muted,width=cell-28)
            self.text(x+14,y+42,value.upper(),28,self.fg,BIG,cell-28)
        y+=74
        side=max(226,min(400,int(w*.31)))
        width=w-40-side-12
        self.box(20,y,width,end-y,self.card,self.line)
        self.text(34,y+22,'Timeline',15,self.accent,MONO)
        self.switch(20+width-12,y+9,self.accent,self.card)
        self.timeline(34,y+44,width-28,end-y-52,self.fg,self.muted,self.line,self.card,'grid')
        x=w-20-side
        frame=self.a.last_frame is not None
        split=y+int((end-y)*.55) if frame else end
        self.box(x,y,side,split-y,self.card,self.line)
        self.text(x+14,y+22,'Event log',15,self.accent,MONO)
        self.log_buttons(x+side-10,y+9,side<300)
        self.show_log(x+14,y+46,side-24,split-y-56,self.card,self.fg)
        if frame:self.shot(x,split+12,side,end-split-12,self.muted)

    # Pieces

    def switch(self,right,y,on,off,rest=None):
        """Choose between a bar for each agent and one for each kind of work."""
        for key,title,width in (('step','By step',80),('agent','By agent',86)):
            right-=width
            here=self.by==key
            self.button('by '+key,right,y,width-4,28,title,lambda k=key:self.choose(k),on if here else rest or self.line,off if here else on if rest else self.fg,size=12)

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
                size=self.measure(part,13)
                if xx+size+19>x+w:break
                self.box(xx,y+4,11,11,COLORS[part])
                self.text(xx+17,y+10,part,13,muted)
                xx+=size+(34 if w>430 else 26)
            y+=26;h-=26
            rows=d.rows
            longest=max(r.total for r in rows)
        else:
            rows=d.steps
            longest=rows[0][1]
        size=38 if kind=='photo' and self.by=='agent' else 34
        room=h-24
        self.fits=max(1,room//size)
        size=min(size+6,room/self.fits)
        last=max(0,len(rows)-self.fits)
        # Keep up with a scan until the user scrolls back.
        self.first=last if self.live and self.follow_rows and self.by=='agent' else min(self.first,last)
        self.list=(x,y,w,room)
        if last:
            w-=22
            self.row_scroll.place(x=x+w+6,y=y,width=16,height=room)
            self.used.add('row_scroll')
            self.row_scroll.set(self.first/len(rows),(self.first+self.fits)/len(rows))
        names=min(190,max(92,int(w*.27)))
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
            if self.over==i:self.box(x-6,yy+1,w+12,size-1,rule)
            self.box(x,yy,w,2 if kind=='number' else 1,rule)
            if kind=='grid':
                for j in range(1,9):self.c.create_line(start+j*length/8,yy+5,start+j*length/8,yy+size-4,fill=theme.tint(muted if self.over==i else rule))
            left=x
            if self.by=='step':
                name,seconds,share,calls=row
                self.text(left,middle,name,13,ink,width=names-10)
                self.box(start,middle-6,max(2,length*seconds/longest),12,COLORS[timing.part(name)])
                self.text(x+w,middle,f'{seconds:.1f} s {share:4.0%}',12,ink,MONO,anchor='e')
            else:
                if kind=='number':
                    if row.agent:self.text(left,middle,str(number),12,muted,MONO)
                    left+=28
                elif kind=='photo':
                    photo=self.a.records.assets.source(row.agent) if row.agent else None
                    if photo:self.image(('row',row.agent),photo,left,yy+3,44,int(size)-5,center=portraits.center(photo))
                    if names>140 or photo:left+=52
                self.text(left,middle,row.title,13,ink if row.agent else muted,width=start-left-8,italic=kind=='number')
                xx=start
                for part in timing.PARTS:
                    piece=length*row.parts[part]/longest
                    if piece<.8:continue
                    self.box(xx,middle-7,max(1,piece-1.5),14,COLORS[part])
                    xx+=piece
                self.text(x+w,middle,timing.clock(row.total) if kind=='number' and row.total>=60 else f'{row.total:.1f} s',12,ink,MONO,anchor='e')
            self.areas.append((yy,yy+size,i))
        self.box(x,y+self.fits*size,w,1,rule)
        self.text(x,foot,self.detail(rows),12,muted,width=w)

    def no_timing(self,x,y,w,ink=None,muted=None):
        self.text(x,y+34,'Finding agents…' if self.live else 'No timing for this scan',17,ink,width=w)
        if not self.live:self.text(x,y+60,'Run a scan to see where the time goes.' if self.data is None else 'The last run ended too soon to measure.',13,muted or self.muted,width=w)

    def detail(self,rows):
        d=self.data
        if self.over is not None and self.over<len(rows):
            row=rows[self.over]
            if self.by=='agent':return row.words()
            name,seconds,share,calls=row
            return f'{name}: {seconds:.2f} s, {share:.1%} of the time'+(f', {calls} times, {1000*seconds/calls:.0f} ms each' if calls else '')
        if self.by=='step':return d.together
        against=self.a.speed.get().partition('•')[2].strip() if not self.live else ''
        if self.a.design=='Cover Story':return against or 'Point at an agent to see the numbers.'
        return d.headline()+(f'. {against}' if against else '')

    def shot(self,x,y,w,h,muted):
        """The latest screenshot, under its name."""
        self.text(x,y+8,self.a.capture_title,12,muted,width=w)
        self.capture(x,y+22,w,h-22)

    def log_buttons(self,right,y,narrow=False):
        for key,title,width,fn in (('report','Report' if narrow else 'Report a problem',68 if narrow else 132,lambda:problem_report.show(self.a)),('copy','Copy',54,self.copy)):
            right-=width
            self.button(key,right,y,width-6,26,title,fn,size=12)

    def show_log(self,x,y,w,h,bg,fg):
        self.log.configure(bg=bg,fg=fg,font=(PLAIN if self.plain else MONO,-13),insertbackground=fg,selectbackground=self.accent,selectforeground=self.bg)
        self.log.place(x=x,y=y,width=w-20,height=h)
        self.used.add('log')
        first,last=self.log.yview()
        if first>0 or last<1:
            self.log_scroll.place(x=x+w-16,y=y,width=16,height=h)
            self.used.add('log_scroll')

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
