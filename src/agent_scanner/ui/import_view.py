"""Import: bring in a file, or go back to one of the scans on this PC."""
import tkinter as tk
from tkinter import ttk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.paths import saved_scans
from agent_scanner.scanning import scan_library
from agent_scanner.ui import portraits, theme
from agent_scanner.ui.formatting import when
from agent_scanner.ui.lineup_pages import LineupImport
from agent_scanner.ui.page import Page
from agent_scanner.ui.pages import Canvas
from agent_scanner.ui.painter import BLACK, BROWN, CREAM, MONO, RED, WHITE
from agent_scanner.ui.planet_pages import PlanetImport
from agent_scanner.ui.scan_bar import ScanBar
from agent_scanner.ui.sections import rgba
from agent_scanner.ui.wanted_pages import WantedImport

BIG='Barlow Condensed'
ROW=78
# Olive Drab's list.
LINE=24
ABOUT=('A backup, an older export,','or a scan from another PC.')
NOTES=('The original is not changed.','Missing values are flagged.')

class ImportView(Page):
    title='Import'
    key='import'

    def build(self):
        self.footer.destroy()
        canvas=tk.Canvas(self.win,highlightthickness=0,bd=0)
        canvas.pack(fill='both',expand=True)
        self.board=Board(self.app,canvas)

    def lock(self):
        self.board.reload()

    def sync(self):
        self.board.reload()

    def close(self,restore=True):
        self.board.stop()
        super().close(restore)

class Board(WantedImport,PlanetImport,LineupImport,Canvas,ScanBar):
    page_area='.import'

    def __init__(self,app,canvas):
        super().__init__(app,canvas)
        self.job=None
        self.open=True
        self.first=0
        self.fits=1
        self.scans=[]
        # What is in each scan, kept until its file changes.
        self.read={}
        self.areas=[]
        self.picked=app.records.path
        self.bar=self.buttons['scroll']=ttk.Scrollbar(canvas,command=self.scroll)
        canvas.bind('<Configure>',self.refresh)
        canvas.bind('<MouseWheel>',lambda e:self.go(self.first+(-1 if e.delta>0 else 1)))
        canvas.bind('<Button-1>',self.click)
        canvas.bind('<Double-Button-1>',lambda e:self.at(e) and self.a.open_scan(self.at(e)))
        # Coming back from the scan folder, where scans may have been moved or deleted.
        self.focus=app.root.bind('<FocusIn>',lambda e:e.widget is app.root and self.reload(),add='+')
        self.reload()

    def stop(self):
        self.open=False
        self.a.root.unbind('<FocusIn>',self.focus)
        if self.job is not None:self.c.after_cancel(self.job)

    def reload(self):
        """List the scans on this PC again."""
        shown=self.a.records.path
        self.scans=saved_scans(self.a.output)
        # One opened from somewhere else belongs in the list while it is on screen.
        if shown and shown.is_file() and not any(p.resolve()==shown for _,p in self.scans):self.scans.insert(0,(shown.stat().st_mtime,shown))
        if not any(p.resolve()==self.picked for _,p in self.scans):self.picked=shown
        self.refresh()

    def refresh(self,*args):
        if self.open and self.job is None:self.job=self.c.after(30,self.draw)

    def contents(self,path,stamp):
        """Agents and flags in a scan, or None if it cannot be read."""
        if self.read.get(path,(None,))[0]!=stamp:
            try:found=scan_library.contents(path)
            except (OSError,ValueError,KeyError,TypeError,AttributeError):found=None
            self.read[path]=stamp,found
        return self.read[path][1]

    def draw(self):
        self.job=None
        if self.c.winfo_width()<400 or self.c.winfo_height()<300:return
        self.start()
        self.areas=[]
        self.free=not self.a.running
        self.behind(self.h)
        {'Cover Story':self.cover,'Random Play':self.pop,'Night Signal':self.night,'Olive Drab':self.olive,'Wanted':self.wanted,'The Stage':self.planet,'The Lineup':self.pegged}.get(self.a.design,self.cover)()
        self.finish()

    # Layouts

    def cover(self):
        """Cover Story: a black column for files, beside a ruled list."""
        w,end=self.w,self.h-20
        side=max(250,min(400,int(w*.3)))
        black,ink,muted='#111113','#fff6e6','#d3c3b8'
        if self.put('.panel',20,14,side,end-14,black):self.box(20,14,side,8,RED)
        self.words('h3',40,54,'FROM A FILE',34,ink,BIG,side-40,True)
        self.source(40,84,side-40,end-16,ink,muted,'#4a3d3c','#19191c',RED,WHITE)
        x=20+side+28
        self.heading(x,34,w-20-x,'YOUR SCANS',36,self.fg,self.muted,italic=True)
        self.rule(x,58,w-20-x,4,self.fg)
        self.rows(x,70,w-20-x,end-70,'line')

    def pop(self):
        """Random Play: a tape to record over, beside the shelf of tapes."""
        w,end=self.w,self.h-20
        side=max(250,min(400,int(w*.3)))
        self.put('.panel',20,14,side,end-14,CREAM,r=13)
        self.words('h3',40,48,'FROM A FILE',34,BLACK,BIG,side-40,True)
        self.source(40,78,side-40,end-16,BLACK,BROWN,'#cdb98a','#f7e6ba',BLACK,CREAM)
        x=20+side+20
        self.heading(x,34,w-20-x,'YOUR SCANS',36,self.fg,self.muted,italic=True)
        self.rows(x,62,w-20-x,end-62,'card')

    def night(self):
        """Night Signal: two outlined panels."""
        w,end=self.w,self.h-20
        side=max(250,min(400,int(w*.3)))
        self.put('.panel',20,14,side,end-14,self.card,self.line)
        self.words('h3',36,38,'From a file',15,self.accent,MONO)
        self.source(36,62,side-32,end-14,self.fg,self.muted,self.line,self.bg,self.accent,self.bg)
        x=20+side+14
        self.put('.panel',x,14,w-20-x,end-14,self.card,self.line)
        self.heading(x+16,38,w-52-x,'Your scans',15,self.accent,self.muted,MONO)
        self.rows(x+16,62,w-52-x,end-74,'line')

    def olive(self):
        """Olive Drab: a table of scans, with its buttons underneath."""
        w,h=self.w,self.h
        self.sheet(12,-1,w-24,h-11)
        y,end=12,h-24
        wide=w-48
        self.words('.note',24,y+13,'Open one of your scans, or bring in a file. '+NOTES[0],13,self.muted,width=wide-150)
        self.push('.file','file',w-24-138,y,138,28,'Choose file…',self.a.import_file,enabled=self.free)
        y+=38
        inner=wide-20
        extra=[('Agents',70),('Review',118)]
        saved=150
        name=int((inner-saved-188)*.5) if inner>640 else inner-saved-188
        columns=[('Name',name),('Saved',saved),*extra]
        if inner>640:columns.insert(1,('First agents',inner-saved-188-name))
        xx=24
        for i,(title,width) in enumerate(columns):
            width+=20 if i==len(columns)-1 else 0
            self.raised('.column',xx,y,width,LINE)
            self.words('.column',xx+8,y+12,title,12,self.fg,width=width-12)
            xx+=width
        top=y+LINE
        room=end-38-top
        self.raised('.panel',24,top,wide,room,False)
        self.window(LINE,room-6,24+wide-17,top+1,room-2)
        if not self.scans:self.empty(38,top+8,wide-28)
        for i,(stamp,path) in enumerate(self.scans[self.first:self.first+self.fits]):
            yy=top+3+i*LINE
            on=('on',) if path.resolve()==self.picked else ()
            self.put('.row',25,yy,inner-1,LINE-1,(self.edges[1] if self.a.dark.get() else self.line) if on else '',states=on)
            found=self.contents(path,stamp)
            agents,flags=found or ([],0)
            here=path.resolve()==self.a.records.path
            cells={'Name':scan_library.title(path)+(' (on screen)' if here else ''),'Saved':when(stamp).replace('today','Today'),
                   'First agents':', '.join(map(ck.display,agents[:8])) or '-','Agents':str(len(agents)) if found else '-',
                   'Review':'Cannot be read' if not found else f'{flags} to review' if flags else '-'}
            xx=24
            for title,width in columns:
                self.words({'Name':'.row .name','Review':'.row .flags'}.get(title,'.row .note'),xx+8,yy+12,cells[title],13,self.warn if title=='Review' and (flags or not found) else self.accent if here and title=='Name' else self.fg if title=='Name' else self.muted,width=width-12,states=on)
                xx+=width
            self.areas.append((25,yy,inner,LINE,path))
        picked=next((p for _,p in self.scans if p.resolve()==self.picked),None)
        on=picked is not None and self.free
        self.push('.button','open',24,end-28,96,28,'Open',lambda:self.a.open_scan(picked),enabled=on and self.picked!=self.a.records.path)
        self.push('.button','folder',w-24-150,end-28,150,28,'Open scan folder',self.a.open_scan_folder)

    # Pieces

    def heading(self,x,y,w,title,size,ink,muted,face=BIG,italic=False):
        self.words('h2',x,y,title,size,ink,face,w-110,italic)
        n=len(self.scans)
        if n:self.words('.note',x+w,y+2,f'{n} saved',13,muted,anchor='e')

    def source(self,x,y,w,end,ink,muted,edge,well,accent,face):
        """What can be brought in, and the button for it."""
        for i,line in enumerate(ABOUT):self.words('.note',x,y+i*20,line,13,muted,width=w)
        y+=46
        folder=end-36
        # The picture gives way first when the window is short.
        tall=min(230,folder-y-46-10-62)
        if tall>=84:
            self.usually('.well',{'color':rgba(ink)})
            shown=self.put('.well',x,y,w,tall,well,edge,8 if self.a.design=='Random Play' else 0)
            words=tall>=140
            middle=x+w/2
            top=y+tall/2-(52 if words else 34)
            own=theme.look(self.named('.well')).color
            arrow=theme.solid(own,self.bg) if own else ink
            if shown:
                self.box(middle-3,top,6,42,arrow)
                self.c.create_polygon(middle-19,top+36,middle+19,top+36,middle,top+60,fill=theme.tint(arrow),outline='')
                self.c.create_line(middle-38,top+50,middle-38,top+72,middle+38,top+72,middle+38,top+50,fill=theme.tint(accent),width=6,joinstyle='miter')
            if words and shown:self.words('.note',middle,top+100,'Agent Scanner JSON',13,muted,MONO,w-20,anchor='center')
            y+=tall+12
        self.push('.file','file',x,y,w,46,'Choose file…',self.a.import_file,accent if self.free else edge,face,self.free,15)
        self.buttons['file'].configure(disabledforeground=muted)
        y+=66
        for i,line in enumerate(NOTES if self.free else ('Wait for the scan to finish first.',)):
            if y+i*20<folder-12:self.words('.note',x,y+i*20,line,12,muted,width=w)
        self.push('.button','folder',x,folder,w,34,'Open scan folder',self.a.open_scan_folder,edge,ink,size=13)

    def empty(self,x,y,w):
        self.words('.row .name',x,y+18,'No scans yet',19,self.fg,width=w)
        self.words('.note',x,y+44,'Run a scan, or choose a file.',14,self.muted,width=w)

    def window(self,size,room,x,y,h):
        """Work out which rows fit, and show the scrollbar if some do not."""
        count=len(self.scans)
        self.fits=max(1,int(room//size))
        self.first=max(0,min(self.first,count-self.fits))
        if count<=self.fits:return False
        self.bar.place(x=x,y=y,width=6 if self.a.design in ('The Stage','The Lineup') else 16,height=h)
        self.used.add('scroll')
        self.bar.set(self.first/count,(self.first+self.fits)/count)
        return True

    def rows(self,x,y,w,h,kind):
        """A row for each scan: name, date, faces, flags and a button."""
        if not self.scans:
            self.empty(x,y+6,w)
            return
        if self.window(ROW+6,h+6,x+w-16,y,h):w-=26
        pad=16
        for i,(stamp,path) in enumerate(self.scans[self.first:self.first+self.fits]):
            yy=y+i*(ROW+6)
            here=path.resolve()==self.a.records.path
            found=self.contents(path,stamp)
            agents,flags=found or ([],0)
            on=('on',) if here else ()
            if kind=='card':self.put('.row',x,yy,w,ROW,self.card,self.accent if here else '',13,on)
            else:
                night=self.a.design=='Night Signal'
                self.put('.row',x,yy,w,ROW,(self.line if night else self.card) if here else '',states=on)
                if here:self.box(x,yy,5,ROW,self.accent if night else RED)
                self.rule(x,yy+ROW+2,w)
            right=x+w-12
            right-=86
            # The one on screen has nothing to open, so its words are not a button.
            if here:self.words('.row .note',right+43,yy+ROW/2,'On screen',13,self.accent,anchor='center',states=on)
            else:
                ready=bool(self.free and found)
                self.push('.button',f'open {i}',right,yy+22,86,34,'Open',lambda p=path:self.a.open_scan(p),self.fg if ready else self.line,self.bg if ready else self.fg,ready,13)
            right-=8
            left=x+pad
            total=right-left
            name=min(300,total) if total<430 else max(210,min(300,int(total*.42)))
            big=self.a.design!='Night Signal'
            self.words('.row .name',left,yy+27,scan_library.title(path),25 if big else 23,self.fg,BIG,name-8,big,states=on)
            facts=f"{len(agents)} agent{'' if len(agents)==1 else 's'}, saved {when(stamp)}" if found else 'This file cannot be read'
            self.words('.row .note',left,yy+54,facts,13,self.muted if found else self.warn,width=name-8,states=on)
            if not found:continue
            words=f'{flags} to review' if flags else ''
            size=self.wide('.row .flags',words,13)+16 if words else 0
            if words and total-name>=size:self.words('.row .flags',right-4,yy+ROW/2,words,13,self.warn,anchor='e',states=on)
            photos=[photo for n in agents[:12] if (photo:=self.a.records.assets.source(n))]
            room=int((total-name-size-8)//52)
            for j,photo in enumerate(photos[:max(0,room)]):
                self.image(('face',i,j),photo,left+name+j*52,yy+17,48,44,center=portraits.center(photo))

    # Pointer and scrolling

    def at(self,event):
        return next((p for x,y,w,h,p in self.areas if x<=event.x<x+w and y<=event.y<y+h),None)

    def click(self,event):
        path=self.at(event)
        if path:
            self.picked=path.resolve()
            self.refresh()

    def go(self,first):
        self.first=max(0,min(first,len(self.scans)-self.fits))
        self.refresh()

    def scroll(self,kind,amount,what=''):
        self.go(round(float(amount)*len(self.scans)) if kind=='moveto' else self.first+int(amount)*(self.fits if what=='pages' else 1))
