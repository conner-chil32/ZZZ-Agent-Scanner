"""Olive Drab's Activity: a monitor graph of the scan, over a table of the same times."""
from agent_scanner.ui import timing
from agent_scanner.ui.painter import MONO
from agent_scanner.ui.scan_bar import BAR

ROW=24

class OliveActivity:
    """Drawing for Board. Uses its timing, log and scrolling."""

    def olive(self):
        w,h=self.w,self.h
        self.sheet(12,-1,w-24,h-26)
        y,end=10,h-BAR-10
        side=max(226,min(400,int(w*.31)))
        width=w-48-side-14
        self.monitor(24,y,width,end-y)
        x=w-24-side
        frame=self.a.last_frame is not None
        split=y+int((end-y)*.55) if frame else end
        self.words('h3',x,y+13,'Event log',13,self.muted)
        self.log_buttons(x+side+6,y,side<300)
        self.raised('.panel',x,y+32,side,split-y-32,False)
        self.show_log(x+9,y+38,side-11,split-y-44,self.card,self.fg)
        if frame:self.shot(x,split+10,side-1,end-split-10,self.muted)

    def monitor(self,x,y,w,h):
        d=self.data
        if not d or not d.rows:
            self.raised('.panel',x,y,w,h,False)
            self.no_timing(x+16,y,w-32)
            return
        tall=max(96,min(190,int(h*.27)))
        self.words('h2',x,y+8,'Seconds per agent',13,self.muted)
        if d.retries:
            size=self.wide('.note','Reading again',13)
            self.words('.note',x+w,y+8,'Reading again',13,self.muted,anchor='e')
            self.box(x+w-size-17,y+3,10,10,self.warn)
        self.graph(x+34,y+22,w-34,tall)
        yy=y+22+tall+8
        cell=w/4
        for i,(title,value) in enumerate((('Scan time',timing.clock(d.total)),('Average',f'{d.average:.1f} s' if d.average else '-'),
                ('Slowest',d.slowest.title if d.slowest else '-'),('Read again',f"{d.retries} item{'' if d.retries==1 else 's'}" if d.retries else 'None'))):
            self.words('.note',x+i*cell,yy+8,title,12,self.muted,width=cell-8)
            self.words('.fact',x+i*cell,yy+26,value,14,self.fg,width=cell-8,bold=True)
        yy+=46
        xx=x+2
        for key,title in (('agent','By agent'),('step','By step')):
            here=self.by==key
            top=yy if here else yy+3
            size=max(84,self.measure(title,13)+24)
            self.push('.button','by '+key,xx,top,size,yy+27-top,title,lambda k=key:self.pick(k),fg=self.accent if here else self.fg,states=('on',) if here else ())
            xx+=size+2
        self.table(x,yy+27,w,y+h-yy-27-24)
        rows=d.rows if self.by=='agent' else d.steps
        self.words('.note',x,y+h-9,self.detail(rows),12,self.muted,width=w)

    def pick(self,by):
        self.sort=(None,False)
        self.choose(by)

    def graph(self,x,y,w,h):
        """A bar for each agent, in the order they were read. Second attempts are the top of the bar."""
        rows=[(i,r) for i,r in enumerate(self.data.rows) if r.agent]
        self.raised('.panel',x,y,w,h,False)
        self.plot=(x,y,w,h)
        high=max((r.total for _,r in rows),default=1)
        # Round the scale up, so its middle is a round number too.
        top=next((n for n in (2,4,6,8,10,12,16,20,30,40,60,80,100,200,400,600) if n>=high),high)
        for part,value in ((0,top),(.5,top/2),(1,0)):
            yy=y+3+(h-7)*part
            self.words('.note',x-8,max(y+6,min(y+h-7,yy)),f'{value:g}',12,self.muted,anchor='e')
            if part==.5:self.rule(x+2,yy,w-4,0,draw=lambda color:self.box(x+2,yy,w-4,0,'',color))
        if not rows:return
        step=min(22,(w-10)/len(rows))
        for j,(i,row) in enumerate(rows):
            left=x+5+j*step
            tall=(h-7)*row.total/top
            again=(h-7)*row.parts['Retries']/top
            base=y+h-3
            if self.over==i and self.by=='agent':self.box(left-1,y+2,step,h-4,self.line)
            wide=max(1,step-(3 if step>8 else 1))
            self.box(left,base-tall,wide-1,tall-1,self.accent)
            if again>=1:self.box(left,base-tall,wide-1,again,self.warn)
            self.bars.append((left,left+step,i))

    def table(self,x,y,w,h):
        d=self.data
        inner=w-20
        if self.by=='agent':
            rows=d.rows
            part=int(min(84,(inner*.78)/6))
            columns=[('Agent',inner-6*part)]+[(p,part) for p in timing.PARTS]+[('Total',part)]
            values=[[r.title]+[r.parts[p] for p in timing.PARTS]+[r.total] for r in rows]
            words=[[r.title]+[f'{v:.1f}' if v>=.05 else '-' for v in line[1:]] for r,line in zip(rows,values)]
        else:
            rows=d.steps
            part=int(min(84,(inner*.5)/4))
            columns=[('Step',inner-4*part),('Seconds',part),('Share',part),('Times',part),('Each',part)]
            values=[[name,seconds,share,calls,seconds/calls if calls else 0] for name,seconds,share,calls in rows]
            words=[[name,f'{seconds:.1f}',f'{share:.0%}',str(calls) if calls else '-',f'{1000*seconds/calls:.0f} ms' if calls else '-'] for name,seconds,share,calls in rows]
        key,down=self.sort
        order=list(range(len(rows)))
        if key is not None:order.sort(key=lambda i:values[i][key].casefold() if key==0 else values[i][key],reverse=down)
        self.order=order
        self.raised('.panel',x,y+ROW,w,h-ROW,False)
        xx=x
        for i,(title,width) in enumerate(columns):
            width+=20 if i==len(columns)-1 else 0
            self.raised('.column',xx,y,width,ROW)
            mark=(' ▾' if down else ' ▴') if key==i else ''
            if i:self.words('.column',xx+width-(28 if i==len(columns)-1 else 8),y+12,title+mark,12,self.fg,width=width-10,anchor='e')
            else:self.words('.column',xx+8,y+12,title+mark,12,self.fg,width=width-12)
            self.heads.append((xx,y,width,ROW,i))
            xx+=width
        top=y+ROW+3
        room=h-ROW-5
        self.fits=max(1,room//ROW)
        last=max(0,len(rows)-self.fits)
        # Keep up with a scan until the user scrolls back or sorts.
        self.first=last if self.live and self.follow_rows and self.by=='agent' and key is None else min(self.first,last)
        self.list=(x,top,inner,self.fits*ROW)
        if last:
            self.row_scroll.place(x=x+w-17,y=y+ROW+1,width=16,height=h-ROW-2)
            self.used.add('row_scroll')
            self.row_scroll.set(self.first/len(rows),(self.first+self.fits)/len(rows))
        for j,i in enumerate(order[self.first:self.first+self.fits]):
            yy=top+j*ROW
            on=self.over==i
            hot=('hover',) if on else ()
            self.put('.row',x+1,yy,inner-1,ROW-1,(self.edges[1] if self.a.dark.get() else self.line) if on else '',states=hot)
            xx=x
            for k,(word,(title,width)) in enumerate(zip(words[i],columns)):
                if not k:self.words('.row .name',xx+8,yy+12,word,13,self.fg if self.by=='step' or rows[i].agent else self.muted,width=width-12,states=hot)
                else:
                    color=self.warn if title=='Retries' and word!='-' else self.fg if on or title in ('Total','Seconds') else self.muted
                    self.words('.row .value',xx+width-8,yy+12,word,12,color,MONO,anchor='e',states=hot)
                xx+=width
            self.areas.append((yy,yy+ROW,i))

    def press(self,event):
        """Sort by a heading, or find a bar's row in the table."""
        x,y=event.x,event.y
        head=next((i for a,b,w,h,i in self.heads if a<=x<a+w and b<=y<b+h),None)
        if head is not None:
            key,down=self.sort
            # Numbers start with the largest. A third click goes back to the usual order.
            first=head>0
            self.sort=(head,first) if key!=head else (head,not first) if down==first else (None,False)
            self.first=0
            self.follow_rows=self.sort[0] is None
            self.refresh()
            return
        bar=self.bar_at(x,y)
        if bar is not None and self.by=='agent':self.go(self.order.index(bar)-self.fits//2)

    def bar_at(self,x,y):
        a,b,w,h=self.plot
        return next((i for left,right,i in self.bars if left<=x<right),None) if a<=x<a+w and b<=y<b+h else None
