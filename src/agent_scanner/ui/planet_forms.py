"""The Stage's Settings and Review: round panels under the stars, with round buttons and fields.

Widgets cannot be see-through, so these panels have one color all over. Only their corners show the sky.
"""
import tkinter as tk
from tkinter import font as fonts

from PIL import Image, ImageTk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import boxes, css, theme
from agent_scanner.ui.pages import BORDERS, around
from agent_scanner.ui.painter import SANS
from agent_scanner.ui.planet_pages import round_face, slim
from agent_scanner.ui.wanted_forms import Hung

RADIUS=18
# A flag in the list.
FLAG=64

def rgba(color):return css.color(str(color))

def glass(base):
    """The colors of things on a panel."""
    back=theme.solid(theme.clear('--glass') or rgba(theme.token('--panel')),theme.token('--dusk'))
    def over(name,usual):return theme.solid(theme.clear(name) or rgba(usual),back)
    return base._replace(bg=back,line=over('--edge',base.line),field=over('--well',base.field))

def rounded(w,h,r,back,fill,edge=None,width=1):
    """A round box on a plain color."""
    look=css.Look({'fill':rgba(fill),'border-radius':r,**around(css.Edge(width,'solid',rgba(edge)) if edge else None)})
    im=Image.new('RGBA',(max(1,w),max(1,h)),rgba(back))
    im.alpha_composite(boxes.paint(look,w,h,('#ffffff','#000000'),theme.style.picture))
    return im

class Sky(Hung):
    """The sky, and the panels on it."""

    def pane(self,frame,tone):
        self.sheets.append((frame,tone))
        self.hang(frame)

    def lay(self,scene):
        for frame,tone in self.sheets:
            look=theme.look(frame.part)
            side=max(boxes.sides(look),key=lambda s:s.width) if any(b in look for b in BORDERS) else css.Edge(1,'solid',rgba(tone.line))
            full=css.Look({'fill':rgba(tone.bg),'border-radius':RADIUS,**around(side)})
            art=boxes.paint(full,frame.winfo_width(),frame.winfo_height(),theme.edges(theme.mode),theme.style.picture)
            scene.paste(art,self.at(frame),art)

    def taller(self,im,h):
        """The sky is as tall as the window. Below it, its last line goes on."""
        if im.height>=h:return im
        more=Image.new('RGB',(im.width,h))
        more.paste(im.crop((0,im.height-1,im.width,im.height)).resize((im.width,h)),(0,0))
        more.paste(im,(0,0))
        return more

class Pill(tk.Button):
    """A button with round ends. With hung, it is on the sky and not on a panel."""

    def __init__(self,parent,text,command,hung=None,high=34,pad=15,wide=0):
        self.hung,self.high,self.pad,self.wide=hung,high,pad,wide
        self.command,self.off,self.hot,self.skin=command,False,False,None
        super().__init__(parent,text=text,command=self.pressed,relief='flat',bd=0,highlightthickness=0,padx=0,pady=0,cursor='hand2',compound='center')
        for event,hot in (('<Enter>',True),('<Leave>',False)):self.bind(event,lambda e,h=hot:self.warm(h),add='+')
        for event in ('<FocusIn>','<FocusOut>'):self.bind(event,lambda e:self.draw(),add='+')
        if hung:
            hung.stamps.append(self)
            self.bind('<Configure>',lambda e:self.draw(),add='+')

    def pressed(self):
        if not self.off:self.command()

    def dressed(self,look):
        """Take the colors it was given so far for its own shape, and the panel's for what is around it."""
        get=lambda name:str(self.cget(name))
        side=max(boxes.sides(look),key=lambda s:s.width) if any(b in look for b in BORDERS) else css.Edge(1,'solid',rgba(get('highlightbackground')))
        self.skin=get('bg'),get('fg'),get('activebackground'),get('activeforeground'),get('disabledforeground'),side
        back=self.master.cget('bg')
        super().configure(bg=back,activebackground=back)
        self.draw()

    def configure(self,cnf=None,**options):
        if cnf is None and not options:return super().configure()
        options={**(cnf or {}),**options}
        state=options.pop('state',None)
        if state:
            # Tk covers the picture of a disabled button with dots, so it only looks disabled.
            self.off=state=='disabled'
            options.update(takefocus=0 if self.off else 1)
            options.setdefault('cursor','' if self.off else 'hand2')
        if options:super().configure(**options)
        if self.skin and (state or 'text' in options):self.draw()

    def warm(self,hot):
        self.hot=hot
        self.draw()

    def draw(self):
        if not self.skin or not self.winfo_exists():return
        back,ink,warm,lit,dim,side=self.skin
        hot=self.hot and not self.off
        w=max(self.wide,fonts.Font(root=self,font=self.cget('font')).measure(self.cget('text'))+2*self.pad)
        h=self.high
        focus=self.focus_get() is self
        fill=warm if hot else back
        edge=theme.token('--accent') if focus else css.hexa(side.color or rgba(ink)) if side.width else None
        under=str(self.master.cget('bg'))
        sky=self.hung and self.hung.scene
        now=w,h,fill,edge,side.width,under,self.off,(self.hung.at(self),id(sky)) if sky else None
        super().configure(**{k:lit if hot else dim if self.off else ink for k in ('fg','activeforeground')})
        if now==getattr(self,'now',None):return
        self.now=now
        if self.off:
            # Fainter than the rest.
            fill,edge=(css.hexa([round(a*.5+b*.5) for a,b in zip(rgba(c),rgba(under))]) if c else None for c in (fill,edge))
        if sky:
            im=self.hung.crop(self,w,h).convert('RGBA')
            im.alpha_composite(rounded(w,h,h//2,under+'00' if under.startswith('#') else under,fill,edge,max(1,side.width)))
        else:im=rounded(w,h,h//2,under,fill,edge,max(1,side.width))
        self.picture=ImageTk.PhotoImage(im.convert('RGB'),master=self)
        super().configure(image=self.picture)

class Well(tk.Frame):
    """A field with round ends. What is typed goes on a widget inside it."""

    def __init__(self,parent,tone,high=38,pad=16,**options):
        super().__init__(parent,bg=tone.bg,height=high,**options)
        self.tone,self.pad=tone,pad
        self.back=tk.Label(self,bd=0,highlightthickness=0,padx=0,pady=0,bg=tone.bg)
        self.back.place(x=0,y=0)
        self.lit=False
        self.bind('<Configure>',lambda e:self.draw())

    def hold(self,widget,part,states=(),edge=None):
        self.inside,self.part,self.states,self.edge=widget,part,states,edge or self.tone.line
        widget.pack(fill='both',expand=True,padx=self.pad,pady=3)
        self.pack_propagate(False)
        for event,on in (('<FocusIn>',True),('<FocusOut>',False)):widget.bind(event,lambda e,on=on:self.light(on),add='+')

    def light(self,on):
        self.lit=on
        self.draw()

    def draw(self):
        w,h=self.winfo_width(),self.winfo_height()
        if min(w,h)<4:return
        look=theme.look(self.part,*self.states)
        side=max(boxes.sides(look),key=lambda s:s.width) if any(b in look for b in BORDERS) else css.Edge(2 if 'flagged' in self.states else 1,'solid',rgba(self.edge))
        edge=self.tone.accent if self.lit else css.hexa(side.color) if side.width and side.color else None
        self.picture=ImageTk.PhotoImage(rounded(w,h,h//2,self.tone.bg,self.inside.cget('bg'),edge,max(1,side.width)).convert('RGB'),master=self)
        self.back.configure(image=self.picture)
        self.back.place(x=0,y=0,width=w,height=h)

class PlanetKit:
    """Goes before Kit, and changes nothing in other styles."""
    # Where new buttons are, if not on a panel.
    sky=None

    def push(self,parent,key,text,command,part='.button',**more):
        if self.app.design!='The Stage':return super().push(parent,key,text,command,part,**more)
        t=parent.tone
        main=part=='.main'
        small=abs(more['font'][1])<13 if 'font' in more else False
        b=self.focusable[key]=Pill(parent,text,command,self.sky,46 if self.sky else 28 if small else 34,22 if self.sky else 13 if small else 15,34 if len(text)==1 else 0)
        b.configure(bg=t.accent if main else t.field,fg=t.ink if main else t.fg,activebackground=t.fg if main else t.accent,activeforeground=t.bg if main else t.ink,
            disabledforeground=t.muted,highlightbackground=t.accent if main else t.line,font=(SANS,-16 if main else -13,'bold'))
        self.usually(part,around(None if main else t.line))
        self.wear(b,part,sides=False)
        b.dressed(theme.look(self.named(part)))
        return b

    def heading(self,parent,text):
        if self.app.design!='The Stage':return super().heading(parent,text)
        label=tk.Label(parent,text=text,bg=parent.tone.bg,fg=parent.tone.accent,font=(SANS,-17,'bold'))
        label.pack(anchor='w')
        return self.wear(label,'h3')

    def pane(self,parent,**options):
        """A panel on the sky."""
        t=self.surface('.panel',glass(self.base))
        self.usually('.panel',around(t.line))
        frame=self.frame(parent,t,**{'padx':20,'pady':14,**options})
        frame.part=self.named('.panel')
        self.hung.pane(frame,t)
        return frame

    def round_field(self,well,widget,states=(),edge=None):
        self.wear(widget,'.field',states,sides=False)
        if widget.winfo_class()=='Entry':widget.configure(disabledbackground=widget.cget('bg'))
        self.usually('.field',around(edge or well.tone.line),states)
        well.hold(widget,self.named('.field'),states,edge)

    def slim_bar(self,bar,tone):
        """A thin scrollbar, or the usual one in other styles."""
        starry=self.app.design in ('The Stage','The Lineup')
        mix=lambda color,solid:theme.solid((*rgba(color)[:3],solid),tone.bg)
        bar.configure(style=slim(bar,mix(tone.muted,40),mix(tone.muted,170)) if starry else 'Vertical.TScrollbar')

class PlanetSettings(PlanetKit):
    """Layout for SettingsView."""

    def planet(self):
        """Every group of settings on a panel of its own."""
        page=self.page
        page.configure(padx=28,pady=14)
        self.hung=hung=Sky(self,self.win,self.canvas,self.base.bg)
        hung.hang(page)
        self.skirting(hung)
        hung.behind(self.canvas)
        self.panes=[]
        for title,groups in (('Display',(self.styles,self.look,self.portraits)),('Scanner',(self.scanner,self.scans)),('Account',(self.round_account,)),('Tools',())):
            pane=self.pane(page)
            self.panes.append(pane)
            self.heading(pane,title)
            for group in groups:group(pane)
        self.tool_rows=self.frame(pane,pane.tone)
        self.tool_rows.pack(fill='x')
        self.wide_page=None
        self.arrange(self.width or self.canvas.winfo_width())
        # After Tk, which is told here how wide the page is.
        page.bind('<Configure>',lambda e:self.arrange(e.width),add='+')

    def arrange(self,width):
        """Three panels beside each other, or two when the window is small."""
        wide=width>=1040
        if wide==self.wide_page or width<50:return
        self.wide_page=wide
        page=self.page
        look,scanner,account,tools=self.panes
        for row in self.tool_rows.winfo_children():row.destroy()
        halves=[self.frame(self.tool_rows,self.tool_rows.tone) for _ in range(2)] if wide else [self.tool_rows]*2
        if wide:
            for i,half in enumerate(halves):
                half.grid(row=0,column=i,sticky='ew',padx=(0,28) if not i else (28,0))
                self.tool_rows.columnconfigure(i,weight=1,uniform='tool')
        self.tools_in(*halves)
        for i in range(3):page.columnconfigure(i,weight=(424,424,374)[i] if wide else int(i<2),uniform='pane' if wide or i<2 else '')
        gap=dict(sticky='nsew',pady=(0,16))
        if wide:
            look.grid(row=1,column=0,**gap)
            scanner.grid(row=1,column=1,padx=16,**gap)
            account.grid(row=1,column=2,rowspan=2,columnspan=1,**gap)
            tools.grid(row=2,column=0,columnspan=2,padx=(0,16),**gap)
        else:
            look.grid(row=1,column=0,padx=(0,8),**gap)
            scanner.grid(row=1,column=1,padx=(8,0),**gap)
            account.grid(row=2,column=0,rowspan=1,columnspan=1,padx=(0,8),**gap)
            tools.grid(row=2,column=1,columnspan=1,padx=(8,0),**gap)

    def round_row(self,parent,title,note,last):
        """Like row(), with more room around it."""
        line=self.frame(parent,parent.tone)
        line.pack(fill='x')
        line.rowconfigure(0,minsize=59)
        line.columnconfigure(0,weight=1)
        words=self.frame(line,parent.tone)
        words.grid(row=0,column=0,sticky='ew')
        name=self.text(words,title,font=(SANS,-15,'bold'))
        name.pack(anchor='w')
        if note:
            small=self.text(words,note,True,font=(SANS,-13)) if isinstance(note,str) else self.text(words,'',True,textvariable=note,font=(SANS,-13))
            small.pack(anchor='w',fill='x')
            words.bind('<Configure>',lambda e:small.configure(wraplength=max(80,e.width-6)))
        if not last:self.rule(parent)
        return line,name

    def round_account(self,parent):
        t=parent.tone
        def titled(title,gap):self.text(parent,title,True,font=(SANS,-13)).pack(anchor='w',pady=(gap,4))
        titled('UID',10)
        well=Well(parent,t)
        well.pack(fill='x')
        entry=self.focusable['uid']=tk.Entry(well,textvariable=self.uid,width=10,**self.field(t))
        entry.configure(highlightthickness=0,font=(SANS,-14,'bold'),disabledbackground=t.field)
        self.round_field(well,entry)
        titled('Region',12)
        well=Well(parent,t)
        well.pack(fill='x')
        choice=self.region_choice(well,highlightthickness=0,padx=0,pady=0,activebackground=t.field,activeforeground=t.accent)
        self.round_field(well,choice)
        self.text(parent,'',True,textvariable=self.account_text(),wraplength=300,font=(SANS,-13)).pack(anchor='w',pady=(14,12))
        row=self.frame(parent,t)
        row.pack(anchor='w')
        self.sign_in=self.push(row,'sign in','Sign in',self.app.sign_in)
        self.sign_out=self.push(row,'sign out','Sign out…',self.forget_account)
        for button in (self.sign_in,self.sign_out):button.pack(side='left',padx=(0,8))
        self.scanner_controls+=[entry,choice,self.sign_out]

    def round_threads(self,box):
        less=self.push(box,'less','−',lambda:self.step(-1))
        well=Well(box,box.tone,34,8,width=48)
        entry=self.focusable['threads']=tk.Entry(well,textvariable=self.threads,width=3,justify='center',**self.field(box.tone))
        entry.configure(highlightthickness=0,font=(SANS,-15,'bold'))
        self.round_field(well,entry)
        more=self.push(box,'more','+',lambda:self.step(1))
        for widget in (less,well,more):widget.pack(side='left',padx=(6 if widget is not less else 0,0))
        return [less,entry,more]

class PlanetReview(PlanetKit):
    """Layout for Editor. Uses its queue, sheets and commands."""

    def sky_bar(self):
        """The buttons, on the sky along the bottom."""
        self.hung=hung=self.sky=Sky(self,self.win,self.win,self.base.bg)
        hung.hang(self.win)
        foot=self.foot=self.frame(self.win,self.base,height=74)
        foot.pack(side='bottom',fill='x')
        hung.hang(foot)
        row=self.frame(foot,self.base)
        row.place(x=28,y=10,relwidth=1,width=-56,height=46)
        hung.hang(row)
        row.tone=glass(self.base)
        self.missing=self.push(row,'missing','Slot is empty',self.mark_missing)
        self.discard=self.push(row,'discard','Keep old build',self.discard_build)
        self.skipper=self.push(row,'skip','Skip',self.skip)
        row.tone=self.base
        self.count=hung.write(self.text(row,'',True,font=(SANS,-14,'bold')))
        row.tone=glass(self.base)
        self.push(row,'save','Save and next',self.submit,'.main').pack(side='right')
        self.push(row,'finish','Finish later',self.close).pack(side='right',padx=(0,10))
        self.sky=None

    def planet(self):
        """Flags, the screenshot and the values, each on a panel."""
        hung=self.hung
        hung.hang(self.body)
        self.body.pack_configure(padx=28,pady=(14,0))
        self.row=FLAG
        panes=[]
        for i,weight in enumerate((0,5,7)):
            pane=self.pane(self.body)
            pane.grid(row=0,column=i,sticky='nsew',padx=(0,16) if i<2 else 0)
            # A fixed size, so nothing inside can push the columns around.
            pane.configure(width=1 if weight else 236)
            pane.pack_propagate(False)
            self.body.columnconfigure(i,weight=weight,uniform='pair' if weight else '')
            panes.append(pane)
        self.heading(panes[0],'Flags')
        self.flag_list(panes[0])
        self.list.configure(yscrollincrement=FLAG//2,highlightthickness=0)
        for event in ('<FocusIn>','<FocusOut>'):self.list.bind(event,lambda e:self.draw_list(),add='+')
        self.heading(panes[1],'Screenshot').pack_configure(pady=(0,8))
        self.screenshot(panes[1])
        self.image.configure(bg=panes[1].tone.bg)
        self.wear(self.image,'.picture')
        self.values(panes[2])

    def round_thumb(self,name,on):
        if (name,on) not in self.thumbs:
            raw=self.app.records.assets.source(name)
            t=self.list.tone
            self.thumbs[name,on]=ImageTk.PhotoImage(round_face(raw,42,1.5,rgba(theme.token('--face') or t.field),rgba(t.accent if on else t.line)),master=self.list) if raw is not None else None
        return self.thumbs[name,on]

    def round_box(self,parent,line,part,width,size):
        """Like box(), with round ends."""
        t=self.tone
        well=Well(parent,t,32,12,width=width*9+34)
        var=tk.StringVar(well,getattr(line,part))
        def typed(*a):
            before=self.sheet.dirty
            setattr(line,part,var.get())
            if self.sheet.dirty!=before:self.draw_list()
        var.trace_add('write',typed)
        entry=tk.Entry(well,textvariable=var,width=1,**{**self.bare(t),'font':(SANS,size,'bold')})
        entry.var=var
        entry.configure(highlightthickness=0)
        self.round_field(well,entry,('flagged',) if line.flagged else (),self.bad if line.flagged else None)
        return entry,well

    def round_choice(self,parent,line,names):
        """The menu that changes which stat a line is."""
        t=self.tone
        text=(line.title or 'Choose a stat')+' ▾'
        well=Well(parent,t,32,14)
        b=tk.Menubutton(well,text=text,relief='flat',bd=0,padx=0,pady=0,cursor='hand2',bg=t.field,fg=t.fg,activebackground=t.field,activeforeground=t.accent,highlightthickness=0,
            takefocus=1,font=(SANS,-13,'bold'),anchor='w')
        b.configure(menu=names(b))
        self.round_field(well,b)
        def fit(event=None):well.configure(width=b.winfo_reqwidth()+32)
        fit()
        b.bind('<Configure>',fit,add='+')
        return well

    def draw_flags(self):
        c=self.list
        t=c.tone
        c.delete('all')
        c.spots=[]
        c.skins=[]
        width=c.winfo_width()
        if width<30:return
        c.configure(scrollregion=(0,0,width,max(len(self.jobs)*FLAG,c.winfo_height())))
        for i,(n,k) in enumerate(self.jobs):
            y=i*FLAG
            here=i==self.index
            states=('on',) if here else ()
            part=self.named('.flag')
            c.spots.append((part,0,y+2,width,FLAG-6))
            self.usually('.flag',around(t.accent if here else None),states)
            look=theme.look(part,*states)
            back=theme.solid(look.fill,t.bg) if look.fill else t.field if here else t.bg
            side=max(boxes.sides(look),key=lambda s:s.width) if any(b in look for b in BORDERS) else None
            edge=css.hexa(side.color or rgba(t.fg)) if side and side.width else None if side else t.accent if here else None
            if here and c.focus_get() is c:edge=t.fg
            if edge or back!=t.bg:
                c.skins.append(ImageTk.PhotoImage(rounded(width,FLAG-6,(FLAG-6)//2,t.bg,back,edge).convert('RGB'),master=c))
                c.create_image(0,y+2,image=c.skins[-1],anchor='nw')
            photo=None if k=='disc_set' else self.round_thumb(n,here)
            if photo:c.create_image(8,y+10,image=photo,anchor='nw')
            left=60 if photo else 20
            edited=(n,k) in self.sheets and self.sheets[n,k].dirty
            for what,text,dy,ink,size in (('.name',n if k=='disc_set' else ck.display(n),21,t.accent if here else t.fg,-14),('.note',self.field_title(k)+(' •' if edited else ''),41,t.muted,-13)):
                self.flag_words(c,left,y+dy,what,text,ink,(SANS,size,'bold'),here,width-16,back)
