"""Choosing the artwork an agent is shown with: a skin, or a picture of your own."""
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

from agent_scanner.gamedata import character_keys as ck, skin_catalog
from agent_scanner.ui import portraits

WORDS={'owned':'Owned','locked':'Locked',None:'Not in this scan','own':'Your picture','add':'Add your own'}
COLUMNS,ROWS=3,2
GAP=10
# The part of a card below its picture.
FOOT=62

def padlock(d,x,y,u):
    d.ellipse((x-6*u,y-6.4*u,x+6*u,y+5.6*u),'#101013')
    d.arc((x-1.7*u,y-3.6*u,x+1.7*u,y+.4*u),180,360,'#fffaf4',max(1,round(.8*u)))
    d.rounded_rectangle((x-2.5*u,y-1.5*u,x+2.5*u,y+2.3*u),.5*u,'#fffaf4')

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

    def draw_cards(self,im,scale,x,y,w,h,tone):
        """Paint one page of cards. Returns the spots that can be clicked.

        tone has the colors back, fg, muted, edge and line, the corner radius, and the fonts name(size) and note(size).
        """
        spots=[]
        d=ImageDraw.Draw(im)
        choices=self.choices
        per=COLUMNS*ROWS
        pages=-(-len(choices)//per)
        self.art_page=max(0,min(pages-1,self.art_page))
        def at(*values):return tuple(round(v*scale) for v in values)
        def button(a,b,wide,tall,title,key,strong=False):
            d.rounded_rectangle(at(a,b,a+wide,b+tall),tone['radius']*scale/2,tone['edge'] if strong else tone['back'],tone['edge'],max(1,round(scale)))
            d.text(at(a+wide/2,b+tall/2),title,tone['on'] if strong else tone['fg'],tone['note'](13*scale),anchor='mm')
            spots.append((a,b,wide,tall,key))
        if pages>1:
            h-=40
            if self.art_page:button(x,y+h+8,90,30,'‹  Back',('art','page',-1))
            d.text(at(x+w/2,y+h+23),f'{self.art_page+1} / {pages}',tone['fg'],tone['note'](14*scale),anchor='mm')
            if self.art_page<pages-1:button(x+w-90,y+h+8,90,30,'More  ›',('art','page',1))
        wide=(w-GAP*(COLUMNS-1))/COLUMNS
        # Few choices still get cards of the usual height, so the page does not change shape.
        tall=(h-GAP*(ROWS-1))/ROWS
        for i,(look,name,state,image) in enumerate(choices[self.art_page*per:(self.art_page+1)*per]):
            a,b=x+i%COLUMNS*(wide+GAP),y+i//COLUMNS*(tall+GAP)
            picked=look==self.look
            size=at(wide,tall)
            tile=Image.new('RGBA',size,tone['back'])
            room=(size[0],size[1]-round(FOOT*scale))
            pen=ImageDraw.Draw(tile)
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
                else:pen.text((cx,cy),'No picture',tone['muted'],tone['note'](13*scale),anchor='mm')
            if state=='locked':padlock(pen,size[0]-20*scale,20*scale,2.1*scale)
            pen.rectangle((0,room[1],size[0],size[1]),tone['strip'])
            face=tone['name'](14*scale)
            names=lines_of(name,face,size[0]-18*scale)
            for j,line in enumerate(names):pen.text((9*scale,room[1]+(13+j*16)*scale),line,tone['fg'],face,anchor='lm')
            pen.text((9*scale,size[1]-13*scale),'Showing' if picked else WORDS[state],tone['edge'] if picked else tone['muted'],tone['note'](12*scale),anchor='lm')
            pen.rounded_rectangle((0,0,size[0]-1,size[1]-1),tone['radius']*scale,None,tone['edge'] if picked else tone['line'],max(1,round((3 if picked else 1)*scale)))
            mask=Image.new('L',size)
            ImageDraw.Draw(mask).rounded_rectangle((0,0,size[0]-1,size[1]-1),tone['radius']*scale,255)
            im.paste(tile,at(a,b),mask)
            if state=='own':
                # Before the card itself, so these get the click.
                button(a+8,b+8,68,26,'Change',('art','own'))
                button(a+wide-76,b+8,68,26,'Remove',('art','remove'))
            if state=='add':spots.append((a,b,wide,tall,('art','own')))
            elif image is not None or look is None:spots.append((a,b,wide,tall,('art','wear',look)))
        return spots
