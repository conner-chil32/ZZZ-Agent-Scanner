"""Choosing the artwork an agent is shown with: a skin, or a picture of your own."""
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from agent_scanner.gamedata import character_keys as ck, skin_catalog
from agent_scanner.ui import boxes, css, portraits, theme
from agent_scanner.ui.sections import BOX, Sections, rgba
from agent_scanner.ui.typography import font

WORDS={'owned':'Owned','locked':'Locked',None:'Not in this scan','own':'Your picture','add':'Add your own'}
COLUMNS,ROWS=3,2
GAP=10
# The part of a card below its picture.
FOOT=62

def padlock(d,x,y,u):
    d.ellipse((x-6*u,y-6.4*u,x+6*u,y+5.6*u),'#101013')
    d.arc((x-1.7*u,y-3.6*u,x+1.7*u,y+.4*u),180,360,'#fffaf4',max(1,round(.8*u)))
    d.rounded_rectangle((x-2.5*u,y-1.5*u,x+2.5*u,y+2.3*u),.5*u,'#fffaf4')

def letters(face,size):
    """A font for a card. Olive Drab's have no name, as they come with Windows."""
    from agent_scanner.ui.olive_build import plain
    return plain(round(size,1),face=='bold') if face in (None,'bold') else font(face,size)

def lines_of(text,face,width):
    """Wrap a name onto two lines at most."""
    lines=['']
    for word in text.split():
        line=(lines[-1]+' '+word).strip()
        if lines[-1] and face.getlength(line)>width:lines.append(word)
        else:lines[-1]=line
    if len(lines)>2:lines=[lines[0],' '.join(lines[1:])]
    for i,line in enumerate(lines):
        if face.getlength(line)>width:
            while line and face.getlength(line+'…')>width:line=line[:-1]
            lines[i]=line+'…'
    return lines

class ArtPicker:
    """The Choose art view for Build. The choice is saved with the app's settings, never in the scan."""

    def outfits_changed(self):
        """Match the record's skins to their artwork, and show the art chosen for this agent."""
        self.outfits=skin_catalog.outfits(ck.key(self.name),self.record.get('skins'))
        self.show_look()

    def show_look(self):
        assets=self.records.assets
        self.look=assets.look(self.name)
        self.figure=assets.figure(self.name) or self.portrait

    @property
    def choices(self):
        """[(look, name, state, picture)] for every card. A look of None is the default outfit."""
        rows=[]
        for i,(name,state,path) in enumerate(self.outfits):
            image=self.portrait if not i else portraits.skin(path) if path else None
            rows.append((name if i else None,name,state,image))
        own=portraits.load(portraits.own_path(self.name))
        return rows+[(portraits.OWN,'Your own picture','own' if own else 'add',own)]

    def caption(self):
        """What the portrait shows now, and whether it is owned."""
        if self.look==portraits.OWN:return 'Your own picture','Custom art'
        name,state,_=next((o for o in self.outfits if o[0]==self.look),self.outfits[0])
        return name,WORDS[state]

    def pick_center(self,usual):
        """Bundled art stands a little right of center. A picture of your own may not."""
        return (.5,.2) if self.look==portraits.OWN else usual

    # Actions. Each key is ('art', what, value).

    def art_action(self,what,value=None):
        if what=='open':self.open_art(True)
        elif what=='close':self.open_art(False)
        elif what=='page':
            self.art_page+=value
            self.repaint()
        elif what=='own':self.choose_own()
        elif what=='remove':
            portraits.own_path(self.name).unlink(missing_ok=True)
            self.wear(None if self.look==portraits.OWN else self.look)
        elif what=='wear':self.wear(value)

    def open_art(self,on):
        self.art_page=0
        if on:
            looks=[c[0] for c in self.choices]
            if self.look in looks:self.art_page=looks.index(self.look)//(COLUMNS*ROWS)
        if self.olive:self.turn('art' if on else 'build')
        else:
            self.picking=on
            self.repaint()

    def repaint(self):
        if not self.olive:self.card=self.paint()
        self.resize()

    def wear(self,look):
        self.records.assets.set_look(self.name,look)
        self.show_look()
        self.layout.a.save_settings()
        self.repaint()

    def step_art(self,step):
        """Move to the next or previous picture with the arrow keys."""
        looks=[look for look,_,_,image in self.choices if image is not None or look is None]
        at=looks.index(self.look) if self.look in looks else 0
        look=looks[(at+step)%len(looks)]
        self.art_page=[c[0] for c in self.choices].index(look)//(COLUMNS*ROWS)
        self.wear(look)

    def choose_own(self):
        root=self.layout.a.root
        path=filedialog.askopenfilename(parent=root,title='Choose a picture for '+ck.display(self.name),
            filetypes=[('Pictures','*.png *.webp *.jpg *.jpeg *.bmp'),('All files','*.*')])
        # A scan can close the build while the dialog is open.
        if not path or not self.c.winfo_exists():return
        try:portraits.save_own(self.name,path)
        except (OSError,ValueError,Image.DecompressionBombError):
            messagebox.showerror('Choose a picture','This picture could not be used. Try a PNG, WebP or JPG file.',parent=root)
            return
        self.wear(portraits.OWN)

    # Drawing

    def draw_cards(self,im,scale,x,y,w,h,parts,tone):
        """Paint one page of cards. Returns the spots that can be clicked.

        parts are the Sections of .picker. tone has the colors back, fg, muted, edge and line, the corner radius, and the fonts name and note.
        """
        spots=[]
        d=theme.Ink(im)
        choices=self.choices
        per=COLUMNS*ROWS
        pages=-(-len(choices)//per)
        self.art_page=max(0,min(pages-1,self.art_page))
        def at(*values):return tuple(round(v*scale) for v in values)
        def say(where,pen,part,place,title,size,color,face,anchor,width=None,states=()):
            """Write a line. place is in pixels, and where is the Sections that pen draws on."""
            found=where.words(part,title,size,color,face,states=states)
            if not found:return
            title,size,color,face=found
            while width and size>8 and letters(face,size*scale).getlength(title)>width*scale:size-=1
            pen.text(place,title,color,letters(face,size*scale),anchor=anchor)
            where.wrote(part,place[0]/scale,place[1]/scale,title,letters(face,size*scale),anchor)
        def button(a,b,wide,tall,title,key):
            def plate():d.rounded_rectangle(at(a,b,a+wide,b+tall),tone['radius']*scale/2,tone['back'],tone['edge'],max(1,round(scale)))
            parts.box('.button',a,b,wide,tall,plate,tone['back'],tone['radius']/2,css.Edge(1,'solid',rgba(tone['edge'])))
            say(parts,d,'.button',at(a+wide/2,b+tall/2),title,13,tone['fg'],tone['note'],'mm',wide-4)
            spots.append((a,b,wide,tall,key))
        if pages>1:
            h-=40
            if self.art_page:button(x,y+h+8,90,30,'‹  Back',('art','page',-1))
            say(parts,d,'.note',at(x+w/2,y+h+23),f'{self.art_page+1} / {pages}',14,tone['fg'],tone['note'],'mm',w-200)
            if self.art_page<pages-1:button(x+w-90,y+h+8,90,30,'More  ›',('art','page',1))
        wide=(w-GAP*(COLUMNS-1))/COLUMNS
        # Few choices still get cards of the usual height, so the page does not change shape.
        tall=(h-GAP*(ROWS-1))/ROWS
        for i,(look,name,state,image) in enumerate(choices[self.art_page*per:(self.art_page+1)*per]):
            a,b=x+i%COLUMNS*(wide+GAP),y+i//COLUMNS*(tall+GAP)
            picked=look==self.look
            states=('on',) if picked else ()
            size=at(wide,tall)
            edge=css.Edge(3 if picked else 1,'solid',rgba(tone['edge'] if picked else tone['line']))
            usual=parts.usually('.card',tone['back'],tone['radius'],edge,None,states)
            parts.mark('.card',a,b,wide,tall)
            own=parts.own('.card',BOX,states)
            style=css.Look({**usual,**parts.look('.card',states)})
            tile=Image.new('RGBA',size,tone['back'])
            # The card's own parts are drawn on the tile, and marked where the tile goes.
            inner=Sections('.picker',tile,scale,parts.edges,parts.dark)
            inner.usual,inner.spare=parts.usual,parts.spare
            if own:
                u,v=at(a,b)
                tile.paste(im.crop((u,v,u+size[0],v+size[1])))
                inner.paint(css.Look({k:v for k,v in style.items() if not k.startswith('border-')}),0,0,wide,tall)
            room=(size[0],size[1]-round(FOOT*scale))
            pen=theme.Ink(tile)
            if image is not None:
                # Wings and wide poses are cropped at the sides, so the agent stays large enough to tell outfits apart.
                fill=look==portraits.OWN or image.width/image.height>room[0]/room[1]
                art=(ImageOps.fit(image.convert('RGBA'),room,Image.Resampling.LANCZOS,centering=(.5,.2)) if fill else
                     ImageOps.contain(image.convert('RGBA'),room,Image.Resampling.LANCZOS))
                if state!='owned' and state!='own' and not picked:
                    art=ImageEnhance.Brightness(ImageEnhance.Color(art).enhance(.35)).enhance(.6)
                tile.alpha_composite(art,((room[0]-art.width)//2,room[1]-art.height))
            else:
                cx,cy,r=room[0]/2,room[1]/2,20*scale
                if state=='add':
                    pen.ellipse((cx-r,cy-r,cx+r,cy+r),None,tone['edge'],max(1,round(2*scale)))
                    for dx,dy in ((9,0),(0,9)):pen.line((cx-dx*scale,cy-dy*scale,cx+dx*scale,cy+dy*scale),tone['edge'],max(1,round(2*scale)))
                else:say(inner,pen,'.card .note',(cx,cy),'No picture',13,tone['muted'],tone['note'],'mm',wide-12,states)
            if state=='locked':padlock(pen,size[0]-20*scale,20*scale,2.1*scale)
            inner.box('.card .caption',0,room[1]/scale,wide,size[1]/scale-room[1]/scale,lambda:pen.rectangle((0,room[1],size[0],size[1]),tone['strip']),tone['strip'],states=states)
            found=inner.words('.card .name',name,14,tone['fg'],tone['name'],states=states)
            if found:
                words,tall_,color,face=found
                while True:
                    letter=letters(face,tall_*scale)
                    names=lines_of(words,letter,size[0]-18*scale)
                    if tall_<=8 or len(names)*tall_<=28:break
                    tall_-=1
                for j,line in enumerate(names):
                    place=9*scale,room[1]+(13+j*16)*scale
                    pen.text(place,line,color,letter,anchor='lm')
                    inner.wrote('.card .name',place[0]/scale,place[1]/scale,line,letter,'lm')
            say(inner,pen,'.card .note',(9*scale,size[1]-13*scale),'Showing' if picked else WORDS[state],12,tone['edge'] if picked else tone['muted'],tone['note'],'lm',wide-18,states)
            if own:
                inner.paint(css.Look({k:v for k,v in style.items() if k.startswith('border-') or k in ('opacity','color')}),0,0,wide,tall)
                mask=boxes.mask(*size,min(round((style.border_radius or 0)*scale),size[0]//2,size[1]//2))
            else:
                pen.rounded_rectangle((0,0,size[0]-1,size[1]-1),tone['radius']*scale,None,tone['edge'] if picked else tone['line'],max(1,round((3 if picked else 1)*scale)))
                mask=Image.new('L',size)
                ImageDraw.Draw(mask).rounded_rectangle((0,0,size[0]-1,size[1]-1),tone['radius']*scale,255)
            im.paste(tile,at(a,b),mask)
            parts.marks+=[(part,a+l,b+t,r,g) for part,l,t,r,g in inner.marks]
            if state=='own':
                # Before the card itself, so these get the click.
                button(a+8,b+8,68,26,'Change',('art','own'))
                button(a+wide-76,b+8,68,26,'Remove',('art','remove'))
            if state=='add':spots.append((a,b,wide,tall,('art','own')))
            elif image is not None or look is None:spots.append((a,b,wide,tall,('art','wear',look)))
        return spots
