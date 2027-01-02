"""Manual review of flagged readings, shown inside the main window."""
import json
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.scanning import agent_workflow as w
from agent_scanner.ui import boxes, controls, css, portraits, theme
from agent_scanner.ui.formatting import SLOTS, label
from agent_scanner.ui.lineup_forms import LineupReview
from agent_scanner.ui.olive_review import ROW as LINE, OliveReview
from agent_scanner.ui.pages import BORDERS, TEXT, around
from agent_scanner.ui.planet_forms import PlanetReview
from agent_scanner.ui.painter import BLACK, BROWN, CREAM, MONO, ORANGE, PINK, PLAIN, RED, SANS, WHITE
from agent_scanner.ui.review_sheet import Sheet
from agent_scanner.ui.wanted_forms import WantedReview
from agent_scanner.ui.widgets import open_path

BIG='Barlow Condensed'
ROW=58
GROUPS={'stats':'Stats','skills':'Skills','skins':'Skins','base_stats':'Main stat','random_stats':'Substats','advanced_stats':'Advanced stat','equipment':'Equipment'}

def field_title(key):
    return {'disc_set':'Set bonuses','details':'Details','build':'New build'}.get(key) or label(key)

def picture_title(path):
    """A screenshot's file name in words."""
    stem=path.stem
    if stem in ('engine',*SLOTS):return label(stem)
    kind,_,number=stem.rpartition('-')
    if kind in ('stats','skins') and number.isdecimal():return f'{kind.capitalize()} {int(number)+(kind=="stats")}'
    return {'details':'Agent page','potential-vision':'Potential Vision','stats-bottom':'End of stats'}.get(stem,stem.replace('-',' ').capitalize())

class Editor(OliveReview,WantedReview,PlanetReview,LineupReview,controls.Kit):
    page_area='.review'

    def __init__(self,app,name=None):
        self.app=app
        self.session=app.session
        app.editor=self
        app.layout.hide()
        app.header.show('review')
        bg,card,fg,muted,line,accent=app.palette
        ink=theme.ink_for(app.palette,app.dark.get())
        self.pop=app.design=='Random Play'
        self.night=app.design=='Night Signal'
        self.plain=app.design=='Olive Drab'
        self.wanted=app.design=='Wanted'
        self.starry=app.design=='The Stage'
        self.pegged=app.design=='The Lineup'
        # Height of a line in the list of flags.
        self.row=LINE if self.plain else ROW
        # The accent when it is used for words. Cover Story's red is too dark for that on black.
        self.warm=accent
        if app.design=='Cover Story':accent,ink=theme.tint(RED),theme.readable('#ffffff',theme.tint(RED))
        self.unseen=[]
        self.base=self.surface('',controls.Tone(bg,fg,muted,line,card,accent,ink))
        self.raised=controls.Tone(card,fg,muted,line,bg,accent,ink)
        if self.night:self.raised=self.surface('.panel',self.raised)
        self.deck=controls.tone(BLACK,WHITE,'#dbcaba','#4a4048','#302e33',ORANGE,BLACK)
        self.label_card=controls.tone(CREAM,BLACK,BROWN,'#cbb78d','#ffffff','#933c00','#ffffff')
        if self.pop:self.deck,self.label_card=(self.surface('.panel',t) for t in (self.deck,self.label_card))
        self.bad='#a01450' if self.pop else '#ff9090' if app.dark.get() and self.night else self.warm if not self.night else RED
        if self.plain:self.bad=theme.Fixed(theme.token('--warn'))
        if self.wanted:self.bad=theme.Fixed(theme.token('--ink'))
        if self.starry or self.pegged:self.bad=theme.Fixed(theme.token('--warn'))
        self.focusable={}
        self.sheets={}
        self.inputs=[]
        self.paths=[]
        self.source=None
        self.shown=0
        self.zoomed=False
        self.preview_job=None
        self.win=self.window(self.base.bg)
        self.win.part=self.page_area
        self.bar()
        self.body=self.frame(self.win,self.base)
        self.body.pack(fill='both',expand=True,padx=24 if self.plain else 20,pady=12)
        self.body.rowconfigure(0,weight=1)
        {'Cover Story':self.proofs,'Random Play':self.rewind,'Night Signal':self.compare,'Olive Drab':self.table_page,'Wanted':self.posters,'The Stage':self.planet,'The Lineup':self.strung}.get(app.design,self.proofs)()
        self.index=next((i for i,(n,_) in enumerate(self.session.queue()) if n==name),0)
        self.reload()

    def window(self,bg):
        win=tk.Frame(self.app.root,bg=bg)
        win.pack(fill='both',expand=True)
        return win

    def face(self,size,bold=True):
        """The font for words. Olive Drab's is regular, with bold only where asked for by name."""
        return (PLAIN,size) if self.plain else (SANS,size,'bold') if bold else (SANS,size)

    field_title=staticmethod(field_title)

    # Layout. Each style places the flags, the screenshot and the values.

    def proofs(self):
        """Cover Story: a marked up proof, with the correction as a headline."""
        left=self.column(0,self.base,0,(0,20))
        self.title(left,'PROOFS',-48)
        self.flag_list(left)
        self.screenshot(self.column(1,self.base,1,(0,20)))
        self.values(self.column(2,self.base,1))

    def title(self,parent,words,size):
        label=tk.Label(parent,text=words,bg=self.base.bg,fg=self.base.fg,font=(BIG,size,'bold italic'))
        label.pack(anchor='w')
        self.wear(label,'h2')

    def rewind(self):
        """Random Play: the screenshot and the saved values as two sides of a tape."""
        left=self.column(0,self.base,0,(0,14))
        self.title(left,'REWIND',-40)
        self.flag_list(left)
        deck=self.column(1,self.deck,1,padx=14,pady=10)
        self.wear(deck,'.panel')
        deck.rowconfigure(1,weight=1)
        for i,(title,weight) in enumerate((('Side A: screenshot',9),('Side B: saved values',11))):
            deck.columnconfigure(i,weight=weight,uniform='side')
            self.text(deck,title,part='h3').grid(row=0,column=i,sticky='w',padx=(0 if i==0 else 7,0),pady=(0,8))
        a=self.frame(deck,self.deck)
        a.grid(row=1,column=0,sticky='nsew',padx=(0,7))
        b=self.frame(deck,self.label_card,padx=14,pady=10)
        b.grid(row=1,column=1,sticky='nsew',padx=(7,0))
        self.wear(b,'.panel')
        for side in (a,b):
            side.configure(width=1,height=1)
            side.pack_propagate(False)
        self.screenshot(a)
        self.values(b)

    def compare(self):
        """Night Signal: three panels, with the scanned and saved values in columns."""
        panels=[self.column(i,self.raised,weight,(0,12) if i<2 else 0,padx=12,pady=10,highlightthickness=1,highlightbackground=self.base.line)
                for i,weight in enumerate((0,5,7))]
        for panel in panels:self.wear(panel,'.panel',edge=self.base.line)
        self.count_title=tk.Label(panels[0],bg=self.raised.bg,fg=self.raised.accent,font=(MONO,-15))
        self.count_title.pack(anchor='w',pady=(0,8))
        self.wear(self.count_title,'h3')
        self.flag_list(panels[0])
        self.heading(panels[1],'Screenshot')
        self.screenshot(panels[1])
        self.values(panels[2])

    def column(self,i,tone,weight,gap=0,**options):
        frame=self.frame(self.body,tone,**options)
        frame.grid(row=0,column=i,sticky='nsew',padx=gap)
        # A fixed size, so wrapped text and scrollbars inside can never push the columns around.
        frame.configure(width=1 if weight else 164 if self.pop else 180)
        frame.pack_propagate(False)
        frame.grid_propagate(False)
        self.body.columnconfigure(i,weight=weight,uniform='pair' if weight else '')
        return frame

    def bar(self):
        if self.plain:return self.buttons_row()
        if self.wanted:return self.torn_bar()
        if self.starry:return self.sky_bar()
        if self.pegged:return self.tag_bar()
        tone=self.deck if self.pop else self.raised if self.night else self.base
        if not self.pop and not self.night:
            foot=self.frame(self.win,tone)
            foot.pack(side='bottom',fill='x',padx=20,pady=(0,12))
            line=tk.Frame(foot,bg=self.base.fg,height=4)
            line.pack(fill='x',pady=(0,10))
            self.wear_line(line)
            foot=self.inner(foot)
        else:
            foot=self.frame(self.win,tone,padx=20,pady=11)
            foot.pack(side='bottom',fill='x')
            self.wear(foot,'.panel')
        self.missing=self.push(foot,'missing','Slot is empty',self.mark_missing,pady=7)
        self.discard=self.push(foot,'discard','Keep old build',self.discard_build,pady=7)
        self.skipper=self.push(foot,'skip','Skip',self.skip,pady=7)
        self.count=self.text(foot,'',True,font=(SANS,-14,'bold'))
        save=self.push(foot,'save','Save and next',self.submit,'.main',pady=7,bg=tone.accent,fg=tone.ink,activebackground=tone.fg,activeforeground=tone.bg,font=(SANS,-15,'bold italic' if self.pop else 'bold'),padx=20)
        finish=self.push(foot,'finish','Finish later',self.close,pady=7)
        save.pack(side='right')
        finish.pack(side='right',padx=(0,8))
        self.foot=foot

    def inner(self,parent):
        frame=self.frame(parent,parent.tone)
        frame.pack(fill='x')
        return frame

    def scroller(self,parent,canvas):
        """A scrollbar that hides when everything fits. Its space stays, so showing it never changes the
        layout, which could otherwise show and hide it forever."""
        bar=ttk.Scrollbar(parent,command=canvas.yview)
        self.slim_bar(bar,parent.tone)
        gutter=tk.Frame(parent,bg=parent.cget('bg'),width=bar.winfo_reqwidth()+4)
        gutter.pack(side='right',fill='y')
        bar.lift()
        def moved(first,last):
            bar.set(first,last)
            if float(first)<=0 and float(last)>=1:bar.place_forget()
            elif not bar.winfo_manager():bar.place(in_=gutter,x=4,y=0,relheight=1)
        canvas.configure(yscrollcommand=moved)

    # Flags

    def flag_list(self,parent):
        self.list=tk.Canvas(parent,width=150 if not self.night else 142,height=1,bg=parent.tone.bg,highlightthickness=1,highlightbackground=parent.tone.bg,highlightcolor=parent.tone.fg,
                            bd=0,takefocus=1,cursor='hand2',yscrollincrement=LINE if self.plain else ROW//2)
        if self.plain:self.list.configure(highlightthickness=0)
        self.list.tone=parent.tone
        self.scroller(parent,self.list)
        self.list.pack(fill='both',expand=True,pady=(0 if self.plain else 4,0))
        self.list.bind('<Button-1>',lambda e:(self.list.focus_set(),self.pick(int(self.list.canvasy(e.y))//self.row)))
        self.list.bind('<Up>',lambda e:self.pick(self.index-1))
        self.list.bind('<Down>',lambda e:self.pick(self.index+1))
        self.list.bind('<Configure>',lambda e:self.draw_list())
        self.list.bind('<MouseWheel>',lambda e:self.list.yview()!=(0.0,1.0) and self.list.yview_scroll(-2 if e.delta>0 else 2,'units'))
        self.thumbs={}

    def thumb(self,name):
        if name not in self.thumbs:
            raw=self.app.records.assets.source(name)
            self.thumbs[name]=ImageTk.PhotoImage(portraits.fit(raw,(18,18) if self.plain else (44,40)),master=self.list) if raw is not None else None
        return self.thumbs[name]

    def draw_list(self):
        if self.plain:return self.draw_table()
        if self.wanted:return self.draw_cards()
        if self.starry:return self.draw_flags()
        if self.pegged:return self.draw_pegged()
        c=self.list
        t=c.tone
        c.delete('all')
        c.spots=[]
        width=c.winfo_width()-2
        if width<20:return
        height=len(self.jobs)*ROW
        c.configure(scrollregion=(0,0,width,max(height,c.winfo_height()-2)))
        for i,(n,k) in enumerate(self.jobs):
            y=i*ROW
            here=i==self.index
            fg,muted=t.fg,t.muted
            x=10
            if self.pop:
                if here:
                    back=theme.tint(CREAM if self.app.dark.get() else ORANGE)
                    fg,muted=(theme.readable(theme.tint(c),back) for c in (BLACK,BROWN))
                color=self.flag_box(c,0,y,width,ROW-7,here,back if here else self.raised.bg)
                c.create_rectangle(0,y,8,y+ROW-7,fill=theme.tint(PINK if self.app.dark.get() else '#d95f92'),width=0)
                x=18
                middle=y+(ROW-7)//2
            elif self.night:
                edge=t.accent if here else t.line
                color=self.flag_box(c,1,y+1,width-1,ROW-8,here,'',css.Edge(1,'solid',css.color(str(edge))),lambda:c.create_rectangle(1,y+1,width-1,y+ROW-8,outline=edge))
                middle=y+(ROW-7)//2
            else:
                color=self.flag_box(c,0,y,width,ROW,here,'',None,lambda:c.create_rectangle(0,y,width,y+(3 if here else 1),fill=theme.tint(RED) if here else t.line,width=0))
                photo=None if k=='disc_set' else self.thumb(n)
                if photo:c.create_image(0,y+10,image=photo,anchor='nw')
                x=54 if photo else 0
                if here:fg=self.warm
                middle=y+30
            title=n if k=='disc_set' else ck.display(n)
            edited=(n,k) in self.sheets and self.sheets[n,k].dirty
            for part,text,dy,ink,size in (('.name',title,-9,fg,-14),('.note',field_title(k)+(' •' if edited else ''),10,muted,-13)):
                self.flag_words(c,x,middle+dy,part,text,ink,(SANS,size,'bold italic' if self.pop and dy<0 else 'bold'),here,width-6,color)
        # Over the portraits.
        c.tag_raise('border')

    def flag_box(self,c,x,y,w,h,here,fill,edge=None,draw=None):
        """What is behind a flag. draw adds its usual border. Returns the color the stylesheet gave it, if any."""
        states=('on',) if here else ()
        part=self.named('.flag')
        c.spots.append((part,x,y,w,h))
        self.usually('.flag',{'fill':css.color(str(fill)) if fill else None,**around(edge)},states)
        look=theme.look(part,*states)
        own=theme.solid(look.fill,fill or c.cget('bg')) if look.fill else None
        if own or fill:c.create_rectangle(x,y,x+w,y+h,fill=own or fill,width=0)
        if any(b in look for b in BORDERS):
            for (a,b,u,v),color in boxes.border(look,round(w),round(h),theme.edges(self.app.dark.get())):
                if u>a and v>b:c.create_rectangle(x+a,y+b,x+u,y+v,fill=css.hexa(color),width=0,tags='border')
        elif draw:draw()
        return own

    def flag_words(self,c,x,y,part,text,color,font,here,right,back=None):
        """Words on a flag. back is the color the stylesheet put behind them, if any."""
        states=('on',) if here else ()
        part='.flag '+part
        if self.is_hidden(part):return
        style=font[2] if len(font)>2 else ''
        usual=css.Look({'color':css.color(str(color)),'font-family':(font[0],),'font-size':-font[1],'font-weight':'bold' in style,'font-style':'italic' in style,'text-transform':'none'})
        self.usually(part,usual,states)
        look=theme.look(self.named(part),*states)
        if any(k in look for k in TEXT):font=self.lettering(c,look,usual)
        if look.color:color=theme.solid(look.color,back or c.cget('bg'))
        if look.color or back:color=theme.readable(str(color),str(back or c.cget('bg')))
        text=text.upper() if look.text_transform=='uppercase' else text.lower() if look.text_transform=='lowercase' else text
        item=c.create_text(x,y,text=text,anchor='w',fill=color,font=font)
        self.clip(c,item,text,right)
        left,top,end,bottom=c.bbox(item) or (x,y,x,y)
        c.spots.append((self.named(part),left,top,end-left,bottom-top))

    def clip(self,c,item,text,right):
        while text and c.bbox(item)[2]>right:
            text=text[:-1]
            c.itemconfigure(item,text=text.rstrip()+'…')

    def pick(self,i):
        if 0<=i<len(self.jobs) and i!=self.index:
            self.show(i)
            self.list.focus_set()
        return 'break'

    def reveal(self):
        """Scroll the list to the current flag."""
        height=self.list.winfo_height()
        top=self.list.canvasy(0)
        y=self.index*self.row
        if y<top or y+self.row>top+height:self.list.yview_moveto(max(0,y-height//2)/max(1,len(self.jobs)*self.row))

    # Screenshot

    def screenshot(self,parent):
        t=parent.tone
        foot=self.frame(parent,t)
        if self.plain:
            # Above the picture, so it lines up with the values.
            foot.configure(height=28)
            foot.pack_propagate(False)
            foot.pack(fill='x',pady=(0,8))
            title=tk.Label(foot,text='SCREENSHOT',bg=t.bg,fg=t.accent,font=(PLAIN,-12,'bold'))
            title.pack(side='left',padx=(0,12))
            self.wear(title,'h3')
        else:foot.pack(side='bottom',fill='x',pady=(6,0))
        self.choice=self.push(foot,'picture','',self.choose_picture,padx=8)
        self.choice.pack(side='left')
        self.opener=self.push(foot,'open image','Open',self.open_image,padx=8)
        self.opener.pack(side='right')
        self.pictures=tk.Menu(foot,tearoff=0,font=self.face(-13 if self.plain else -14,False),bg=t.field,fg=t.fg,activebackground=t.accent,activeforeground=t.ink)
        self.image=c=tk.Canvas(parent,width=1,height=1,bg=t.field,highlightthickness=0,bd=0)
        c.tone=t
        c.pack(fill='both',expand=True)
        if self.plain:
            c.configure(highlightthickness=1,highlightbackground=t.field)
            self.edge(c,t,False)
        self.wear(c,'.picture',edge=css.Edge(1,'inset',None) if self.plain else None)
        c.bind('<Configure>',self.defer_preview)
        c.bind('<Button-1>',self.grab)
        c.bind('<B1-Motion>',self.drag)
        c.bind('<ButtonRelease-1>',self.release)
        c.bind('<MouseWheel>',lambda e:self.zoomed and c.yview_scroll(-1 if e.delta>0 else 1,'units'))

    def choose_picture(self):
        self.pictures.tk_popup(self.choice.winfo_rootx(),self.choice.winfo_rooty()-self.pictures.winfo_reqheight())

    def look_at(self,i):
        self.shown=i
        self.zoomed=False
        if self.paths:self.tell(self.choice,picture_title(self.paths[i])+(' ▾' if len(self.paths)>1 else ''))
        self.preview()

    def defer_preview(self,event):
        if self.preview_job is not None:self.win.after_cancel(self.preview_job)
        self.preview_job=self.win.after(100,self.preview)

    def preview(self,at=None):
        """Draw the screenshot to fit, or at full size around a point given as fractions."""
        if self.preview_job is not None:
            self.win.after_cancel(self.preview_job)
            self.preview_job=None
        c=self.image
        c.delete('all')
        width,height=c.winfo_width(),c.winfo_height()
        if self.wanted and not self.zoomed:self.wall_behind(c,width,height)
        try:
            if not self.paths:raise OSError
            path=self.paths[self.shown]
            if path!=self.source:
                with Image.open(path) as src:self.original=src.convert('RGB')
                self.source=path
        except OSError:
            self.source=None
            c.configure(cursor='',scrollregion=(0,0,width,height))
            face=self.face(-14)
            usual=css.Look({'font-family':(face[0],),'font-size':14,'font-weight':len(face)>2,'font-style':False})
            look=theme.look(self.named('.picture'))
            words='No screenshot was saved' if not self.paths else 'The screenshot could not be opened'
            c.create_text(width//2,height//2,text=words.upper() if look.text_transform=='uppercase' else words,width=max(40,width-24),
                          fill=theme.readable(theme.solid(look.color,c.cget('bg')) if look.color else c.tone.fg,str(c.cget('bg'))) if look.color or look.fill else c.tone.fg,
                          font=self.lettering(c,look,usual) if any(k in look for k in TEXT) else face,justify='center')
            return
        im=self.original
        self.scale=min(1,width/im.width,height/im.height)
        if self.zoomed and self.scale<1:
            c.configure(cursor='fleur',scrollregion=(0,0,max(width,im.width),max(height,im.height)))
        else:
            self.zoomed=False
            im=im.resize((max(1,round(im.width*self.scale)),max(1,round(im.height*self.scale))),Image.Resampling.LANCZOS)
            c.configure(cursor='plus' if self.scale<1 else '',scrollregion=(0,0,width,height))
        self.pic=ImageTk.PhotoImage(im,master=c)
        # Line the top up with the values beside it.
        self.left=max(0,(width-im.width)//2)
        c.create_image(self.left,0,image=self.pic,anchor='nw')
        if at:
            c.xview_moveto((at[0]*im.width-width/2)/max(width,im.width))
            c.yview_moveto((at[1]*im.height-height/2)/max(height,im.height))
        elif not self.zoomed:
            c.xview_moveto(0)
            c.yview_moveto(0)

    def grab(self,event):
        self.start=event.x,event.y
        self.image.scan_mark(event.x,event.y)

    def drag(self,event):
        if self.zoomed:self.image.scan_dragto(event.x,event.y,1)

    def release(self,event):
        """A click zooms in on that spot, or back out. A drag only moves the picture."""
        if self.source is None or abs(event.x-self.start[0])+abs(event.y-self.start[1])>4:return
        self.zoomed=not self.zoomed
        im=self.original
        self.preview((min(1,max(0,(event.x-self.left)/(im.width*self.scale))),min(1,event.y/(im.height*self.scale))) if self.zoomed else None)

    def open_image(self):
        if self.paths:open_path(self.paths[self.shown])

    # Values

    def values(self,parent):
        t=self.tone=parent.tone
        top=self.inner(parent)
        self.toggle_json=self.push(top,'json','Edit as JSON',self.switch,padx=8,pady=2,font=self.face(-12))
        self.toggle_json.pack(side='right',anchor='n')
        if self.plain:
            top.configure(height=28)
            top.pack_propagate(False)
            self.toggle_json.pack_configure(anchor='center')
        if self.night:self.heading(top,'Values')
        self.who=tk.Label(top if not self.night else parent,bg=t.bg,fg=t.fg if self.night or self.wanted else t.accent if self.pop else self.warm,font=(SANS,-14,'bold italic' if self.pop else 'bold'),anchor='w',justify='left')
        self.who.pack(anchor='w',fill='x',pady=(6 if self.night else 2,0))
        self.top=tk.Label(parent,bg=t.bg,fg=t.accent if self.wanted else t.fg,anchor='w',justify='left',font=('Cinzel',-27,'bold') if self.wanted else (SANS,-18,'bold italic') if self.pop else (BIG,-26,'bold') if self.night else (BIG,-40,'bold italic'))
        self.top.pack(anchor='w',fill='x')
        self.why=self.text(parent,'',True,font=(PLAIN,-12) if self.plain else (SANS,-13,'bold'))
        self.why.pack(anchor='w',fill='x',pady=(2,8))
        for words in (self.top,self.why) if self.plain else (self.who,self.top,self.why):words.bind('<Configure>',lambda e,x=words:self.fit(x,max(80,e.width-4)))
        if self.plain:
            self.who.configure(fg=t.accent,font=(PLAIN,-13,'bold'))
            self.who.pack_configure(side='left',pady=0)
            self.top.configure(font=(PLAIN,-17))
            self.top.pack_configure(pady=(4,0))
        self.wear(self.who,'.who')
        self.wear(self.top,'.problem')
        self.hold=self.frame(parent,t)
        self.hold.pack(fill='both',expand=True)
        self.area=None

    def fill(self,focus=None):
        """Draw the values again, keeping the scroll position."""
        at=self.area.canvasy(0) if self.area else 0
        for child in self.hold.winfo_children():child.destroy()
        self.inputs=[]
        self.area=self.raw=None
        sheet,t=self.sheet,self.tone
        self.tell(self.toggle_json,('View as JSON' if self.key=='build' else 'Edit as JSON') if sheet.json is None else 'Show values')
        if sheet.json is not None:
            if self.pegged:self.put_right(None)
            name=next((x for x in sheet.lines if x.group=='rename'),None)
            if name:
                row=self.inner(self.hold)
                self.name_part(row,name).pack(side='left',padx=(0,8))
                self.value_part(row,name).pack(side='left',fill='x',expand=True,pady=(0,6))
            self.names=[]
            self.raw=tk.Text(self.hold,width=1,height=1,wrap='word',undo=True,padx=8,pady=6,**{**self.bare(t),'font':(MONO,-13)})
            self.scroller(self.hold,self.raw)
            self.raw.pack(fill='both',expand=True)
            if self.plain:self.edge(self.raw,t,False)
            self.wear(self.raw,'.field',edge=css.Edge(1,'inset',None) if self.plain else t.line)
            self.raw.insert('1.0',sheet.json)
            self.raw.edit_reset()
            self.raw.bind('<KeyRelease>',lambda e:self.typed_json())
            if self.key=='build':self.raw.configure(state='disabled')
            self.sweep()
            return
        c=self.area=tk.Canvas(self.hold,width=1,height=1,bg=t.bg,highlightthickness=0,bd=0,yscrollincrement=1)
        self.scroller(self.hold,c)
        c.pack(fill='both',expand=True)
        form=self.form=self.frame(c,t)
        item=c.create_window(0,0,window=form,anchor='nw')
        c.bind('<Configure>',lambda e:(c.itemconfigure(item,width=e.width),self.wrap(e.width)))
        self.names=[]
        form.bind('<Configure>',lambda e:c.configure(scrollregion=(0,0,1,max(form.winfo_reqheight(),1))))
        cover=self.app.design=='Cover Story' and self.key!='build'
        bad=sheet.flagged if cover else []
        # The Lineup has the first one under the screenshot.
        lead=self.lead() if self.pegged else None
        if self.pegged:self.put_right(lead)
        rest=[x for x in sheet.lines if x not in bad and x is not lead]
        self.at=0
        for line in bad:self.correction(line,len(bad)==1)
        if bad and rest:
            self.push(form,'fold',('Hide' if sheet.unfolded else 'Show')+f' the other {len(rest)} value{"s" if len(rest)>1 else ""} '+('▴' if sheet.unfolded else '▾'),self.unfold).grid(
                row=self.at,column=0,columnspan=3,sticky='w',pady=(8,6))
            self.at+=1
        if not bad or sheet.unfolded:self.table(rest)
        self.sweep()
        if self.plain and self.key!='build':
            for i,(weight,least) in enumerate(((0,136),(0,62),(1,0))):form.columnconfigure(i,weight=weight,minsize=least)
        else:
            for i in range(3):form.columnconfigure(i,weight=1 if i==0 or self.key=='build' else 0,uniform='build' if i and self.key=='build' else '')
        self.wrap(self.hold.winfo_width())
        self.bind_wheel(form)
        c.bind('<MouseWheel>',self.wheel)
        form.update_idletasks()
        c.configure(scrollregion=(0,0,1,max(form.winfo_reqheight(),1)))
        c.yview_moveto(at/max(1,form.winfo_reqheight()))
        widget=next((x for line,x in self.inputs if line is focus),None)
        if widget:self.see(widget)

    def fit(self,words,width):
        if int(str(words.cget('wraplength')))!=width:words.configure(wraplength=width)

    def wrap(self,width):
        """Fit names, and the columns of a new build, to the space there is."""
        for words,share in self.names:
            if words.winfo_exists():self.fit(words,(100 if words.grid_info()['column']==0 else max(70,(width-108)//2-10)) if share else 132 if self.plain else max(80,width-(145 if self.pegged else 170 if self.night or self.wanted or self.starry else 105)))

    def see(self,widget):
        """Focus an input and scroll it into view."""
        widget.focus_set()
        if isinstance(widget,tk.Entry):widget.selection_range(0,'end');widget.icursor('end')
        c=self.area
        if not str(widget).startswith(str(c)):return
        y=widget.winfo_rooty()-self.form.winfo_rooty()
        top,height=c.canvasy(0),c.winfo_height()
        if y<top or y+widget.winfo_reqheight()+8>top+height:c.yview_moveto(max(0,y-height//3)/max(1,self.form.winfo_reqheight()))

    def wheel(self,event):
        if self.area and self.area.yview()!=(0.0,1.0):self.area.yview_scroll(-60 if event.delta>0 else 60,'units')

    def bare(self,t):
        return {k:v for k,v in self.field(t).items() if not k.startswith('disabled')}

    def unfold(self):
        self.sheet.unfolded=not self.sheet.unfolded
        self.fill()

    def table(self,lines):
        """Rows of values. Ones that passed every check stay locked until clicked."""
        t,form=self.tone,self.form
        build=self.key=='build'
        both=self.night or self.plain or self.wanted or self.starry or self.pegged or build
        if any(not x.long for x in lines) and both:
            for i,title in enumerate(('Saved','New') if build else ('Scan','Save as'),1):
                self.wear(tk.Label(form,text=title,bg=t.bg,fg=t.muted,font=(MONO,-13) if self.night else self.face(-12)),'.note').grid(row=self.at,column=i,sticky='w',padx=(12 if self.plain else 8,0))
            self.at+=1
        group=None
        for i,line in enumerate(lines):
            if line.group!=group and line.group in GROUPS:
                if self.plain:self.group_title(GROUPS[line.group]).grid(row=self.at,column=0,columnspan=3,sticky='ew',pady=(8,3))
                else:self.wear(tk.Label(form,text=GROUPS[line.group],bg=t.bg,fg=t.accent if not (self.base is t) else self.warm,
                                        font=(MONO,-14) if self.night else ('Cinzel',-16,'bold') if self.wanted else ('Zen Dots',-15) if self.pegged else (SANS,-13,'bold italic' if self.pop else 'bold')),'h3').grid(row=self.at,column=0,columnspan=3,sticky='w',pady=(8,2))
                self.at+=1
            group=line.group
            if line.long:self.paragraph(line)
            elif build:self.change(line)
            else:self.entry_row(line,both)
            if self.pegged and not build and not line.long:self.underline()
            if not build and (i+1==len(lines) or lines[i+1].group!=group):self.adder(group)
        # A build being added to has no lines to follow in an empty group.
        if self.key=='details' and not build:
            for name in ('stats','skins'):
                if (name!='skins' or self.sheet.unlocks) and not any(x.group==name for x in self.sheet.lines):self.adder(name)

    def adder(self,group):
        if not self.sheet.room(group):return
        def add():
            line=self.sheet.blank(group)
            self.fill(line)
        b=self.push(self.form,'add '+group,'+ Add a '+('skin' if group=='skins' else 'stat'),add,pady=1,padx=8,font=self.face(-12))
        if self.plain:b.grid(row=self.at,column=2,sticky='w',padx=(12,0),pady=(4,3))
        else:b.grid(row=self.at,column=0,columnspan=3,sticky='w',pady=(3,2))
        self.at+=1

    def color(self,line):
        return self.bad if line.flagged else self.tone.fg

    def change(self,line):
        """One value of a refreshed build. These are only shown."""
        t=self.tone
        states=('flagged',) if line.flagged else ()
        for i,(part,text,color) in enumerate((('.name',line.title,self.color(line)),('.old',line.old,t.muted),('.value',line.value,self.color(line)))):
            words=tk.Label(self.form,text=text,bg=t.bg,fg=color,font=self.face(-13),anchor='w',justify='left')
            words.grid(row=self.at,column=i,sticky='nw',padx=(8 if i else 0,0),pady=2)
            self.wear(words,part,states)
            self.names.append((words,True))
        self.at+=1

    def entry_row(self,line,both):
        t=self.tone
        if self.plain:return self.form_row(line)
        if line.group in ('name','rename'):
            # A long name takes the whole row. The scanned column would leave it no room.
            row=self.frame(self.form,t)
            row.grid(row=self.at,column=0,columnspan=3,sticky='ew',pady=2)
            self.name_part(row,line).pack(side='left')
            self.value_part(row,line).pack(side='left' if line.open else 'right',fill='x',expand=line.open,padx=(8,0))
            self.at+=1
            return
        name=self.name_part(self.form,line)
        name.grid(row=self.at,column=0,sticky='w',pady=2)
        if isinstance(name,tk.Label):self.names.append((name,False))
        if both:
            self.wear(tk.Label(self.form,text='—' if not line.scanned or line.added else line.scanned.capitalize() if line.group=='skins' else line.scanned,bg=t.bg,
                               fg=self.bad if line.flagged else t.muted,font=(SANS,-14,'bold',*(['overstrike'] if line.flagged and line.scanned else [])) if self.pegged else (MONO,-14,*(['overstrike'] if self.wanted and line.flagged and line.scanned else []))),'.old',('flagged',) if line.flagged else ()).grid(row=self.at,column=1,sticky='w',padx=(8,0))
        self.value_part(self.form,line).grid(row=self.at,column=2 if both else 1,columnspan=1 if both else 2,sticky='ew' if line.open else 'w',padx=(8,0),pady=2)
        self.at+=1

    def name_part(self,parent,line,size=-14,quiet=False):
        """A line's name, or the menu or box that changes it."""
        t=self.tone
        states=('flagged',) if line.flagged else ()
        if line.group=='skins' and line.open:
            return self.box(parent,line,'name',16,-13,PLAIN if self.plain else MONO)[1]
        if line.open and line.choices and not line.fixed:
            def names(b):
                menu=b.menu=tk.Menu(b,tearoff=0,font=self.face(-13,False),bg=t.field,fg=t.fg,activebackground=t.accent,activeforeground=t.ink)
                for name in line.choices:menu.add_command(label=label(name),command=lambda n=name:self.rename(line,b,n))
                menu.add_separator()
                menu.add_command(label='Remove this row',command=lambda:self.remove(line))
                return menu
            if self.starry:return self.round_choice(parent,line,names)
            b=tk.Menubutton(parent,text=(line.title or 'Choose a stat')+' ▾',relief='flat',bd=0,padx=6,pady=3,cursor='hand2',bg=t.line,fg=self.bad if line.flagged and self.pop else t.fg,
                activebackground=t.accent,activeforeground=t.ink,highlightthickness=1,highlightbackground=t.bg,highlightcolor=t.fg,takefocus=1,font=self.face(-13),anchor='w')
            if self.plain:
                b.configure(bg=t.field,fg=self.color(line),activebackground=t.line,activeforeground=t.fg,highlightbackground=t.field,pady=2)
                self.edge(b,t,False)
            b.configure(menu=names(b))
            if self.plain:return self.wear(b,'.field',states,css.Edge(1,'inset',None))
            return self.wear(b,'.button')
        color=t.muted if quiet and not line.flagged else self.color(line)
        return self.wear(tk.Label(parent,text=line.title,bg=t.bg,fg=color,font=self.face(-13 if self.plain else size),anchor='w',justify='left'),'.name',states)

    def rename(self,line,button,name):
        line.name=name
        self.tell(button,line.title+' ▾')
        self.draw_list()

    def remove(self,line):
        self.sheet.remove(line)
        self.fill()
        self.draw_list()

    def value_part(self,parent,line,size=-15,width=8):
        t=self.tone
        if line.group=='skins':
            if not line.open:return self.locked(parent,line)
            def flip():
                line.value='locked' if line.value=='owned' else 'owned'
                self.tell(b,line.value.capitalize())
                self.draw_list()
            b=tk.Button(parent,text=line.value.capitalize(),command=flip,relief='flat',bd=0,padx=8,pady=3,cursor='hand2',bg=t.line,fg=t.fg,activebackground=t.accent,
                activeforeground=t.ink,highlightthickness=1,highlightbackground=t.bg,highlightcolor=t.fg,font=self.face(-13))
            if self.plain:
                b.configure(bg=t.bg,activebackground=t.line,activeforeground=t.fg)
                self.edge(b,t)
            return self.wear(b,'.button',edge=css.Edge(1,'outset',None) if self.plain else None)
        if not line.open:return self.locked(parent,line)
        entry,edge=self.box(parent,line,'value',width,size)
        self.inputs.append((line,entry))
        return edge

    def box(self,parent,line,part,width,size,face=MONO):
        """A bordered text box tied to a line's name or value."""
        t=self.tone
        if self.starry:return self.round_box(parent,line,part,width,size)
        edge=tk.Frame(parent,bg=(theme.tint(PINK) if self.pop and t is self.deck else self.bad if not self.night else t.accent) if line.flagged else t.line)
        var=tk.StringVar(edge,getattr(line,part))
        def typed(*a):
            before=self.sheet.dirty
            setattr(line,part,var.get())
            if self.sheet.dirty!=before:self.draw_list()
        var.trace_add('write',typed)
        if self.plain and not line.flagged:edge.configure(bg=t.field)
        inside=2 if line.flagged or self.plain else 1
        inner=edge
        if self.plain or self.pegged:
            # Space before the words, inside the colored border.
            inner=tk.Frame(edge,bg=t.field,padx=4)
            inner.pack(fill='x',padx=inside,pady=inside)
            inside=0
        entry=tk.Entry(inner,textvariable=var,width=width,**{**self.bare(t),'font':(face,size)})
        entry.var=var
        entry.configure(highlightthickness=0)
        entry.pack(fill='x',padx=inside,pady=inside,ipady=1 if self.plain else 3)
        if self.plain:self.edge(edge,t,False,entry)
        color=css.color(str(edge.cget('bg')))
        self.wear_field(edge,entry,inner if self.plain or self.pegged else None,css.Edge(2,'solid',color) if line.flagged else css.Edge(1,'inset',None) if self.plain else css.Edge(1,'solid',color),
                        ('flagged',) if line.flagged else (),True)
        if not self.plain:self.outline(entry,edge,t)
        return entry,edge

    def locked(self,parent,line):
        """A value that opens for editing when clicked."""
        t=self.tone
        text=line.value.capitalize() if line.group=='skins' else line.value or '—'
        def unlock():
            line.open=True
            self.fill(line)
        b=tk.Button(parent,text=text,command=unlock,relief='flat',bd=0,padx=4,pady=2,cursor='hand2',bg=t.bg,fg=t.fg,activebackground=t.line,activeforeground=t.fg,
                         highlightthickness=1,highlightbackground=t.bg,highlightcolor=t.fg,font=(SANS if line.group in ('name','skins') or line.long or self.pegged else MONO,-14 if not line.long else -13,'bold' if line.group in ('name','skins') or line.long or self.pegged else 'normal'),
                    anchor='w',justify='left')
        if self.plain:b.configure(highlightcolor=t.accent,pady=1,font=(PLAIN if line.group in ('name','skins') or line.long else MONO,-13))
        return self.wear(b,'.value')

    def paragraph(self,line,named=True):
        """A long text, such as an effect, across the full width."""
        t=self.tone
        states=('flagged',) if line.flagged else ()
        if named:
            self.wear(tk.Label(self.form,text=line.title,bg=t.bg,fg=self.color(line),font=self.face(-13 if self.plain else -14)),'.name',states).grid(row=self.at,column=0,columnspan=3,sticky='w',pady=(8,2))
            self.at+=1
        if line.open:
            edge=tk.Frame(self.form,bg=self.bad if line.flagged else t.line)
            box=tk.Text(edge,width=1,height=6 if line.name=='2_piece' else 9,wrap='word',padx=8,pady=6,**{**self.bare(t),'font':self.face(-13)})
            box.configure(highlightthickness=0)
            box.insert('1.0',line.value)
            box.edit_modified(False)
            def typed(event):
                if not box.edit_modified():return
                line.value=box.get('1.0','end-1c')
                box.edit_modified(False)
                self.draw_list()
            box.bind('<<Modified>>',typed)
            # Tab moves on, as in the other boxes.
            box.bind('<Tab>',lambda e:(box.tk_focusNext().focus_set(),'break')[1])
            box.pack(fill='x',padx=2 if line.flagged else 1,pady=2 if line.flagged else 1)
            if self.plain:self.edge(edge,t,False,box)
            self.wear_field(edge,box,edge=css.Edge(2 if line.flagged else 1,'solid',css.color(str(edge.cget('bg')))),states=states,ring=True)
            if not self.plain:self.outline(box,edge,t)
            self.inputs.append((line,box))
            edge.grid(row=self.at,column=0,columnspan=3,sticky='ew',pady=(0,6))
        else:
            b=self.locked(self.form,line)
            b.grid(row=self.at,column=0,columnspan=3,sticky='ew')
            b.bind('<Configure>',lambda e:b.configure(wraplength=max(80,e.width-14)))
        self.at+=1

    def correction(self,line,alone):
        """Cover Story's flagged value: what was scanned, crossed out, over the correction."""
        t=self.tone
        if line.long:return self.paragraph(line,not alone)
        block=self.frame(self.form,t)
        block.grid(row=self.at,column=0,columnspan=3,sticky='ew',pady=(4,6))
        self.at+=1
        head=self.inner(block)
        if not alone or line.choices or line.group=='skins':self.name_part(head,line).pack(side='left')
        if line.scanned and not line.added:
            old=tk.Label(head if not alone else block,text=line.scanned,bg=t.bg,fg=t.muted,font=(BIG,-22 if not alone else -38,'bold italic overstrike'))
            self.wear(old,'.old',('flagged',))
            if alone:
                self.text(block,'Scanned',True).pack(anchor='w')
                old.pack(anchor='w')
            else:old.pack(side='right')
        if alone:self.text(block,'Correct to',True).pack(anchor='w',pady=(4,0))
        if line.group=='skins':return self.value_part(block,line).pack(anchor='w',pady=(2,0))
        var=tk.StringVar(block,line.value)
        def typed(*a):
            before=self.sheet.dirty
            line.value=var.get()
            if self.sheet.dirty!=before:self.draw_list()
        var.trace_add('write',typed)
        entry=tk.Entry(block,textvariable=var,width=1,**{**self.bare(t),'bg':t.bg,'font':(BIG,-46 if alone else -26,'bold italic')})
        entry.var=var
        entry.configure(highlightthickness=0)
        entry.pack(fill='x')
        under=tk.Frame(block,bg=t.fg,height=4 if alone else 2)
        under.pack(fill='x')
        self.wear(entry,'.field',('flagged',),sides=False)
        self.usually('.field',{**around(None),'border-bottom':css.Edge(4 if alone else 2,'solid',css.color(str(t.fg)))},('flagged',))
        look=theme.look(entry.part,'flagged')
        if any(b in look for b in BORDERS):
            under.configure(bg=t.bg)
            self.trim(entry,look,entry.cget('bg'))
        else:
            entry.bind('<FocusIn>',lambda e:under.configure(bg=theme.tint(RED)))
            entry.bind('<FocusOut>',lambda e:under.configure(bg=t.fg))
        self.inputs.append((line,entry))

    # JSON

    def dump(self,value):
        return json.dumps(value,indent=2,ensure_ascii=False)

    def typed_json(self):
        self.sheet.json=self.raw.get('1.0','end-1c')
        self.draw_list()

    def switch(self):
        """Swap between the values and the same item as JSON, keeping the edits."""
        sheet=self.sheet
        if sheet.json is None:
            sheet.json=self.dump(sheet.merged())
            sheet.began_json=sheet.json
        else:
            if sheet.json!=sheet.began_json:
                try:sheet.replace(json.loads(sheet.json))
                except ValueError as exc:
                    messagebox.showerror('Could not read the JSON',str(exc),parent=self.win)
                    return
            sheet.json=sheet.began_json=None
        self.fill()
        self.draw_list()

    # The queue

    def close(self):
        """Return to the dashboard. Edits that were not saved are lost, so ask first."""
        edited=[job for job in self.sheets if self.sheets[job].dirty]
        if edited:
            n,k=edited[0]
            what=self.job_title(n,k) if len(edited)==1 else f'{len(edited)} items'
            if not messagebox.askyesno('Unsaved changes',f'Leave without saving your changes to {what}?',parent=self.win):return
        self.app.status.set(f'{len(self.session.queue())} items still flagged. Changes saved.')
        if self.preview_job is not None:self.win.after_cancel(self.preview_job)
        self.win.destroy()
        self.app.editor=None
        if self.app.restyle_later:
            self.app.restyle_later=False
            self.app.restyle()
        self.app.layout.show()
        self.app.meta.set(f'{len(self.session.queue())} items for review')
        if self.app.paused:self.app.pause_status()

    def reload(self):
        self.jobs=self.session.queue()
        self.problems={}
        self.sheets={job:sheet for job,sheet in self.sheets.items() if job in self.jobs}
        if not self.jobs:
            self.close()
            messagebox.showinfo('Review','All flags resolved. JSON saved.')
            return
        self.show(min(self.index,len(self.jobs)-1))

    def job_title(self,n,k):
        return f'{n if k=="disc_set" else ck.display(n)}, {field_title(k)}'

    def skip(self):
        if self.index+1==len(self.jobs):self.close()
        else:self.show(self.index+1)

    def make_sheet(self,n,k):
        note=self.session.notes.get(n,{}).get(k,{})
        return Sheet(n,k,self.session.get(n,k),note.get('reason') or '',self.session.data['characters'].get(n) if k=='build' else None)

    def show(self,i):
        self.index=i
        self.name,self.key=n,k=self.jobs[i]
        if (n,k) not in self.sheets:self.sheets[n,k]=self.make_sheet(n,k)
        sheet=self.sheet=self.sheets[n,k]
        self.tell(self.count,f'{i+1} of {len(self.jobs)}')
        if self.night or self.pegged:self.tell(self.count_title,f'{len(self.jobs)} flag'+('s' if len(self.jobs)>1 else ''))
        for b in (self.missing,self.discard,self.skipper,self.count):b.pack_forget()
        if k in w.SLOTS:self.missing.pack(side='left',padx=(0,8))
        if 'build' in self.session.notes.get(n,{}):self.discard.pack(side='left',padx=(0,8))
        self.skipper.pack(side='left',padx=(0,8))
        if not self.is_hidden('.note'):self.count.pack(side='left',padx=4)
        self.tell(self.who,self.job_title(n,k))
        headline=sheet.headline()
        self.tell(self.top,headline.upper() if self.app.design=='Cover Story' else headline)
        self.tell(self.why,sheet.reason())
        self.paths=self.session.images(n,k)
        self.pictures.delete(0,'end')
        for j,path in enumerate(self.paths):self.pictures.add_command(label=picture_title(path)+(f' (agent {path.parent.name})' if k=='disc_set' else ''),command=lambda j=j:self.look_at(j))
        if len(self.paths)>1:self.choice.configure(state='normal',cursor='hand2')
        else:self.choice.configure(state='disabled',cursor='')
        for b,side in ((self.choice,'left'),(self.opener,'right')):b.pack(side=side) if self.paths else b.pack_forget()
        self.look_at(0)
        self.draw_list()
        self.reveal()
        self.area=None
        self.fill(next((x for x in sheet.lines if x.flagged and not x.long and x.group!='skins'),None) if k!='build' else None)

    # Saving

    def read(self):
        if self.key=='build':return self.sheet.value
        return json.loads(self.sheet.json) if self.sheet.json is not None else self.sheet.read()

    def discard_build(self):
        if messagebox.askyesno('Keep old build','Discard the pending build and keep the previous character record?',parent=self.win):
            self.session.notes.pop(self.name,None)
            self.session.save()
            self.sheets={job:sheet for job,sheet in self.sheets.items() if job[0]!=self.name}
            self.reload()

    def mark_missing(self):
        if messagebox.askyesno('Confirm','Mark this equipment slot as empty?',parent=self.win):self.submit(True)

    def submit(self,missing=False):
        name,key=self.name,self.key
        try:
            val={'status':'missing'} if missing else self.read()
            new=self.sheet.newname if not missing else None
            if self.sheet.newname=='':raise ValueError('Enter the agent\'s name.')
            self.session.apply(name,key,val,new)
        except Exception as exc:
            messagebox.showerror('Could not save',str(exc),parent=self.win)
            return
        del self.sheets[name,key]
        # The agent may have just been given its real name. Keep edits to its other flags.
        if new:self.sheets={(ck.key(new) if n==name else n,k):sheet for (n,k),sheet in self.sheets.items()}
        # Saving can change what an agent's new build holds.
        self.sheets.pop((ck.key(new) if new else name,'build'),None)
        self.reload()
