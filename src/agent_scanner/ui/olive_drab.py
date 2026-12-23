"""Olive Drab dashboard: every agent in one sortable list, in the look of a 2003 game client."""
from PIL import Image, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import portraits
from agent_scanner.ui.formatting import SLOTS, describe
from agent_scanner.ui.painter import MONO, TABS
from agent_scanner.ui.scan_bar import BAR

ROW=24
# Headings of the list, in the order they appear.
GROUPS={'scanning':'Reading','review':'Needs review','failed':'Needs review','complete':'Saved','pending':'Waiting'}

class OliveDrab:
    """Drawing for Layout. Uses its state and the shared pieces of ScanBar."""

    def olive(self):
        w,h=self.w,self.h
        self.masthead()
        # The tab's page runs down to the status line.
        self.bevel(12,TABS-1,w-24,h-TABS-27)
        y=TABS+11
        height=h-BAR-8-y
        side=max(236,min(384,int(w*.3)))
        width=w-48-side-14
        if self.live:self.follow()
        self.match()
        self.agent_list(24,y,width,height-38)
        self.filters(24,y+height-28,width)
        self.inspector(w-24-side,y,side,height)
        self.scan_bar()

    # The list

    def columns(self,w):
        """Columns that fit, as (key, title, width). A narrow list keeps the ones that matter most."""
        fixed=[('level','Level',52),('mind','Mindscape',82),('state','Status',150 if w>700 else 112)]
        if w<560:fixed.pop(1)
        left=w-sum(c[2] for c in fixed)
        named=[('name','Agent',.27),('engine','W-Engine',.38),('set','Disc set',.35)] if w>700 else [('name','Agent',.48),('engine','W-Engine',.52)]
        return [(k,t,int(left*part)) for k,t,part in named]+fixed

    def cells(self,n):
        """What the list says about an agent, by column."""
        rec=self.a.records.cache.get(('characters',n),({},))[0]
        engine=(rec.get('equipment') or {}).get('engine') or {}
        sets=rec.get('set_effects') or {}
        best=max(sets,key=lambda k:(sets[k] or {}).get('pieces') or 0) if sets else ''
        name=engine.get('name')
        return dict(name=ck.display(n),engine='None' if engine.get('status')=='missing' else str(name) if name else '-',set=best or '-',
                    level=str(rec.get('level') or '-'),mind=describe('mindscapes',rec['mindscapes']) if rec.get('mindscapes') is not None else '-',state='')

    def lines(self):
        """The list from top to bottom: ('group', title, count) and ('agent', name, state)."""
        groups={}
        for n in self.keys:
            state=self.state(n)[0]
            groups.setdefault(GROUPS.get(state,'Waiting' if self.live else 'Not saved'),[]).append((n,state))
        if not self.live and 'Waiting' in groups:groups['Not saved']=groups.pop('Waiting')
        key,down=self.sort
        lines=[]
        for title in ('Reading','Needs review','Saved','Waiting','Not saved'):
            names=groups.get(title)
            if not names:continue
            if key and key!='state':
                def order(item):
                    value=self.cells(item[0])[key]
                    # Agents with nothing in this column stay last either way.
                    return (value=='-')!=down,(0,int(value.split()[0]),'') if value.split()[0].isdigit() else (1,0,value.casefold())
                names=sorted(names,key=order,reverse=down)
            lines.append(('group',title,len(names)))
            if title not in self.closed:lines+=[('agent',n,state) for n,state in names]
        return lines

    def agent_list(self,x,y,w,h):
        inner=w-20
        columns=self.columns(inner-8)
        self.bevel(x,y+ROW,w,h-ROW,False)
        xx=x
        for i,(key,title,width) in enumerate(columns):
            # Headings start 8 pixels before the values under them.
            width+=1 if i==0 else w-(xx-x)-width if i==len(columns)-1 else 0
            self.bevel(xx,y,width,ROW)
            on=self.sort[0]==key
            self.text(xx+8,y+12,title+(' ▾' if self.sort[1] else ' ▴') if on else title,12,self.fg,width=width-12)
            if self.names and key!='state':self.areas.append((xx,y,width,ROW,('sort',key)))
            xx+=width
        top=y+ROW+3
        lines=self.rows=self.lines()
        fits=self.fits=max(1,(h-ROW-5)//ROW)
        if not self.keys:
            self.nothing(x+14,top+8,w-28)
            return
        if self.focus in self.keys:
            # Follow the scanner to the agent it moved to.
            at=next((i for i,line in enumerate(lines) if line[1]==self.focus),0)
            if not self.top<=at<self.top+fits:self.top=max(0,at-1)
            self.focus=None
        self.top=max(0,min(self.top,len(lines)-fits))
        if len(lines)>fits:
            self.list_scroll.place(x=x+w-17,y=y+ROW+1,width=16,height=h-ROW-2)
            self.list_scroll.set(self.top/len(lines),(self.top+fits)/len(lines))
            self.used.add('list_scroll')
        for i,(kind,name,extra) in enumerate(lines[self.top:self.top+fits]):
            yy=top+i*ROW
            if kind=='group':
                closed=name in self.closed
                self.text(x+9,yy+13,'+' if closed else '−',13,self.accent,bold=True)
                title=f'{name.upper()} ({extra})'
                self.text(x+26,yy+13,title,12,self.accent,bold=True)
                start=x+36+self.measure(title,12,bold=True)
                self.box(start,yy+13,x+inner-8-start,1,self.line)
                self.areas.append((x,yy,inner,ROW,('group',name)))
            else:self.agent_row(name,extra,x+1,yy,inner,columns)

    def agent_row(self,n,state,x,y,w,columns):
        picked=n==self.shown
        if picked:self.box(x,y,w-1,ROW-1,self.edges[1] if self.a.dark.get() else self.line)
        cells=self.cells(n)
        xx=x+8
        for key,_,width in columns:
            left=xx
            if key=='name':
                if self.checkable(n):
                    self.tick(xx,y+5,self.a.checks[n].get())
                    self.areas.append((x,y,28,ROW,('check',n)))
                    left+=22
                photo=self.a.records.assets.source(n)
                if photo:self.image(('row',n),photo,left,y+2,19,19,center=portraits.center(photo))
                left+=27
            if key=='state':
                if state=='scanning' and not self.a.paused:self.segments(left,y+4,min(118,width-14),15,self.part)
                else:
                    word={'review':'! Needs review','failed':'! Failed','complete':'Saved','scanning':'Paused'}.get(state,'Waiting' if self.live else 'Not saved')
                    self.text(left,y+12,word,13,self.warn if word[0]=='!' else self.muted if state=='pending' else self.fg,width=width-8)
            else:
                plain=key in ('level','mind')
                self.text(left,y+12,cells[key],12 if plain else 13,self.fg if key=='name' or picked or plain else self.muted,MONO if plain else None,xx+width-left-8)
            xx+=width
        self.areas.append((x,y,w,ROW,n))

    def scroll_list(self,action,amount,unit=None):
        """Called by the scrollbar."""
        self.top=round(float(amount)*len(self.rows)) if action=='moveto' else self.top+int(amount)*(self.fits-1 if unit=='pages' else 1)
        self.top=max(0,min(self.top,len(self.rows)-self.fits))
        self.refresh()

    def browse(self,kind,value):
        """A click on a column heading or a group."""
        if kind=='group':self.closed^={value}
        else:
            key,down=self.sort
            # A third click goes back to the order of the scan.
            self.sort=(value,False) if key!=value else (value,True) if not down else (None,False)
        self.refresh()

    def filters(self,x,y,w):
        """Search and filters, under the list."""
        if not self.names:return
        self.text(x,y+14,'Find agent',13,self.muted)
        xx=x+self.measure('Find agent',13)+10
        width=min(210,int(w*.34))
        self.bevel(xx,y,width,28,False)
        self.entry.configure(bg=self.card,fg=self.fg,insertbackground=self.fg,font=self.font(13))
        self.entry.place(x=xx+6,y=y+3,width=width-10,height=22)
        self.hint.place_forget()
        self.used_entry=True
        xx+=width+16
        size=self.measure('Flagged only',13)+34
        if xx+size<=x+w:
            self.check_button('flagged',xx,y,size,'Flagged only',self.only_flagged,self.toggle_flagged)
            xx+=size+14
        if self.choices:
            clear=all(self.a.checks[n].get() for n in self.choices)
            self.button('check',x+w-104,y,104,28,('Clear ' if clear else 'Select ')+('shown' if self.search.get().strip() or self.only_flagged else 'all'),
                        lambda:self.a.select_all(not clear,self.choices))
        elif not self.live:
            count=len(self.names)
            note=f"{count} agent{'' if count==1 else 's'}. {self.headline()}".strip()
            if self.measure(note,13)<x+w-xx:self.text(x+w,y+14,note,13,self.muted,anchor='e')

    # The agent beside it

    def glow(self):
        """A soft light behind the portrait."""
        key=self.card,self.line
        if self.light is None or self.light[0]!=key:
            shade=Image.radial_gradient('L').resize((160,160))
            self.light=key,ImageOps.colorize(shade,self.line,self.card,mid=self.card,midpoint=150)
        return self.light[1]

    def inspector(self,x,y,w,h):
        n=self.active if self.live else self.shown
        if not n:
            self.bevel(x,y,w,h,False)
            self.text(x+16,y+26,'Getting ready…' if self.live else 'No agent selected',14,self.muted,width=w-32)
            return
        rec=self.a.records.cache.get(('characters',n),({},))[0]
        eq=rec.get('equipment') or {}
        if self.live:
            facts=[]
            foot=max(150,min(int(w*.62),h-300))
        else:
            cells=self.cells(n)
            discs=sum(bool(eq.get(k)) and eq[k].get('status')!='missing' for k in SLOTS)
            facts=[('Level',cells['level']),('W-Engine',cells['engine']),('Drive Discs',f'{discs} / 6' if eq else '-'),('Disc set',cells['set']),('Mindscape',cells['mind'])]
            facts+=[(title,describe(k,rec[k])) for k,title in (('potential_vision','Potential'),('skins','Skins')) if k in rec]
            foot=len(facts)*26+42
        words=74 if self.live else 48
        tall=h-foot-words
        figure=self.a.records.assets.figure(n) if self.a.artwork else None
        if tall>110 and figure is not None:
            self.bevel(x,y,w,tall,False)
            self.image('glow',self.glow(),x+1,y+1,w-2,tall-2)
            self.image('featured',figure,x+8,y+8,w-16,tall-16,False)
            yy=y+tall
        else:yy=y;foot=h-words if self.live else foot
        self.text(x,yy+27,ck.display(n).upper(),36,self.fg,'Barlow Condensed',w)
        if self.live:
            self.text(x,yy+55,'Paused' if self.a.paused else self.step or 'Getting ready',13,self.accent,width=w)
            self.capture(x,yy+words,w-1,y+h-yy-words-1)
            return
        yy+=words
        for i,(title,value) in enumerate(facts):
            self.text(x,yy+13+i*26,title,13,self.muted)
            self.text(x+w,yy+13+i*26,value,13,self.fg,width=w-96,anchor='e')
            self.box(x,yy+25+i*26,w,1,self.line)
        half=(w-8)//2
        base=y+h-30
        self.open_button(x,base,half,30)
        self.button('update',x+w-half,base,half,30,'Update',lambda:self.a.update_agent(n),enabled=not self.a.running and n in self.a.checks)
