"""Olive Drab's review: every flag in a table, like a server list, over the screenshot and its values."""
import tkinter as tk

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import boxes, css, theme
from agent_scanner.ui.pages import BORDERS, TEXT, around
from agent_scanner.ui.painter import MONO, PLAIN

ROW=22
HEAD=24

class OliveReview:
    """Layout for Editor. Uses its queue, sheets and commands."""

    def table_page(self):
        body=self.body
        body.rowconfigure(0,weight=0)
        body.rowconfigure(1,weight=1)
        for i,weight in enumerate((6,5)):body.columnconfigure(i,weight=weight,uniform='pair')
        self.upper=upper=self.frame(body,self.base,height=HEAD+4*ROW)
        upper.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,10))
        upper.pack_propagate(False)
        self.heads=tk.Canvas(upper,height=HEAD,width=1,bg=self.base.bg,highlightthickness=0,bd=0)
        self.heads.pack(fill='x')
        well=self.well(upper,1)
        well.pack(fill='both',expand=True)
        self.flag_list(well)
        self.edge(well,self.base,False,self.list)
        for i,part in enumerate((self.screenshot,self.values)):
            side=self.frame(body,self.base,width=1,height=1)
            side.grid(row=1,column=i,sticky='nsew',padx=(0,14) if not i else 0)
            side.pack_propagate(False)
            part(side)
        body.bind('<Configure>',lambda e:self.size_table())

    def well(self,parent,gap=0):
        """A sunken box. Its edges are added by the caller, which knows what takes the focus."""
        tone=parent.tone._replace(bg=parent.tone.field)
        return self.frame(parent,tone,padx=gap,pady=gap)

    def size_table(self):
        """As tall as its rows, up to a share of the page."""
        most=max(4,int(self.body.winfo_height()*.33-HEAD)//ROW)
        height=HEAD+2+ROW*max(3,min(most,len(self.jobs)))
        if self.upper.winfo_reqheight()!=height:self.upper.configure(height=height)

    def problem(self,job):
        if job not in self.problems:self.problems[job]=(self.sheets.get(job) or self.make_sheet(*job)).headline()
        return self.problems[job]

    def draw_table(self):
        self.size_table()
        c,t=self.list,self.list.tone
        c.delete('all')
        c.spots=[]
        width=c.winfo_width()
        if width<100:return
        starts=(0,int(width*.27),int(width*.46),width-66)
        self.draw_heads(starts)
        c.configure(scrollregion=(0,0,width,max(len(self.jobs)*ROW,c.winfo_height())))
        for i,(n,k) in enumerate(self.jobs):
            y=i*ROW
            here=i==self.index
            back=self.flag_box(c,0,y,width,ROW,here,(theme.edges(True)[1] if self.app.dark.get() else t.line) if here else '')
            photo=None if k=='disc_set' else self.thumb(n)
            if photo:c.create_image(8,y+2,image=photo,anchor='nw')
            edited=(n,k) in self.sheets and self.sheets[n,k].dirty
            words=(n if k=='disc_set' else ck.display(n),self.field_title(k),self.problem((n,k)),'Edited' if edited else '')
            for j,text in enumerate(words):
                color=t.accent if j==3 or here and not j else t.fg if here or not j else t.muted
                x=starts[j]+(32 if not j else 8)
                self.flag_words(c,x,y+ROW//2,'.note' if j else '.name',text,color,(PLAIN,-13),here,(starts[j+1] if j<3 else width)-4,back)
        c.tag_raise('border')
        edited=sum(sheet.dirty for sheet in self.sheets.values())
        self.tell(self.unsaved,f'{edited} edited, not saved' if edited else '')

    def draw_heads(self,starts):
        c,t=self.heads,self.base
        c.delete('all')
        c.spots=[]
        part=self.named('.column')
        look=theme.look(part)
        usual=css.Look({'fill':css.color(str(t.bg)),'color':css.color(str(t.fg)),'font-family':(PLAIN,),'font-size':12,'font-weight':False,'font-style':False,'text-transform':'none',**around(css.Edge(1,'outset',None))})
        self.usually('.column',usual)
        back=theme.solid(look.fill,t.bg) if look.fill else t.bg
        ink=theme.readable(theme.solid(look.color or usual.color,back),str(back)) if look.color or look.fill else t.fg
        light,dark=theme.edges(self.app.dark.get())
        width=c.winfo_width()
        for i,title in enumerate(('Agent','Item','Problem','Status')):
            # The list starts one pixel in from the well's edge.
            x=starts[i]+(1 if i else 0)
            right=(starts[i+1] if i<3 else width-1)
            c.spots.append((part,x,0,right-x,HEAD))
            if look.fill:c.create_rectangle(x,0,right,HEAD,fill=back,width=0)
            if any(b in look for b in BORDERS):
                for (a,b,u,v),color in boxes.border(look,right-x+1,HEAD,(light,dark)):
                    if u>a and v>b:c.create_rectangle(x+a,b,x+u,v,fill=css.hexa(color),width=0)
            else:
                c.create_line(x,HEAD-1,x,0,right,0,fill=light)
                c.create_line(x,HEAD-1,right,HEAD-1,right,-1,fill=dark)
            title=title.upper() if look.text_transform=='uppercase' else title.lower() if look.text_transform=='lowercase' else title
            item=c.create_text(x+8,HEAD//2,text=title,anchor='w',fill=ink,font=self.lettering(c,look,usual) if any(k in look for k in TEXT) else (PLAIN,-12))
            self.clip(c,item,title,right-4)

    def buttons_row(self):
        """The buttons at the foot of the page, over the window's status line."""
        t=self.base
        status=self.frame(self.win,t,padx=12,pady=4)
        status.pack(side='bottom',fill='x')
        self.count=self.wear(tk.Label(status,bg=t.bg,fg=t.fg,font=(PLAIN,-12)),'.note')
        self.unsaved=self.wear(tk.Label(status,bg=t.bg,fg=t.accent,font=(PLAIN,-12)),'.note')
        self.unsaved.pack(side='right',padx=4)
        # The count is hidden and shown again with the buttons, so this keeps the line's height.
        self.frame(status,t,width=1,height=self.count.winfo_reqheight()).pack(side='right')
        foot=self.foot=self.frame(self.win,t)
        foot.pack(side='bottom',fill='x',padx=24,pady=(0,10))
        light,dark=theme.edges(self.app.dark.get())
        for color in (dark,light):
            line=tk.Frame(foot,bg=color,height=1)
            line.pack(fill='x')
            self.wear_line(line,False)
        row=self.frame(foot,t)
        row.pack(fill='x',pady=(9,0))
        self.missing=self.push(row,'missing','Slot is empty',self.mark_missing)
        self.discard=self.push(row,'discard','Keep old build',self.discard_build)
        self.skipper=self.push(row,'skip','Skip',self.skip)
        # A black outline marks the main button, as in old dialogs.
        ring=self.frame(row,t._replace(bg='#000000'),padx=1,pady=1)
        ring.tone=t
        save=self.push(ring,'save','Save and next',self.submit,'.main',font=(PLAIN,-13,'bold'),padx=18)
        save.pack()
        ring.pack(side='right')
        finish=self.push(row,'finish','Finish later',self.close)
        finish.pack(side='right',padx=(0,8))
        status.update_idletasks()
        self.page_sides(status.winfo_reqheight())

    def group_title(self,text):
        """A yellow heading with an etched line after it."""
        t=self.tone
        row=self.frame(self.form,t)
        title=tk.Label(row,text=text.upper(),bg=t.bg,fg=t.accent,font=(PLAIN,-12,'bold'))
        title.pack(side='left')
        self.wear(title,'h3')
        line=tk.Frame(row,bg=t.line,height=1)
        line.pack(side='left',fill='x',expand=True,padx=(8,0))
        self.wear_line(line)
        return row

    def form_row(self,line):
        """A name on the right of its column, what was scanned, and the field."""
        t=self.tone
        name=self.name_part(self.form,line,quiet=True)
        # Menus and boxes fill the column. Plain names end beside the values.
        words=isinstance(name,tk.Label)
        name.grid(row=self.at,column=0,sticky='e' if words else 'ew',padx=(1,0),pady=3)
        if words:
            name.configure(justify='right')
            self.names.append((name,False))
        wide=line.group in ('name','rename')
        if not wide:
            scan='—' if not line.scanned or line.added else line.scanned.capitalize() if line.group=='skins' else line.scanned
            self.wear(tk.Label(self.form,text=scan,bg=t.bg,fg=self.bad if line.flagged else t.muted,font=(PLAIN if line.group=='skins' else MONO,-13)),'.old',('flagged',) if line.flagged else ()).grid(
                row=self.at,column=1,sticky='w',padx=(12,0))
        value=self.value_part(self.form,line,-13,10)
        value.grid(row=self.at,column=1 if wide else 2,columnspan=2 if wide else 1,sticky='ew' if wide and line.open else 'w',padx=(12,1),pady=3)
        self.at+=1
