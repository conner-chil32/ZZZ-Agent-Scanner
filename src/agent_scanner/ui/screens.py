"""Shared visual elements for the dashboard, scan setup and manual review."""
from functools import lru_cache

from PIL import Image,ImageTk,ImageOps

from agent_scanner.paths import ASSETS
from agent_scanner.ui import portraits

COVERS=(('mission.webp',.46),('virtual.webp',.15),('zero.jpg',.20),('tape.webp',.21),('cat.webp',.32))
INTERVAL=15000

@lru_cache(maxsize=5)
def cover(i):
    with Image.open(ASSETS/'covers'/COVERS[i][0]) as im:
        return im.convert('RGB')

def cycle(app):
    if app.closing:return
    if app.design=='Night Signal' and app.artwork:
        app.cover_index=(app.cover_index+1)%len(COVERS)
        banner(app)
        app.layout.refresh()
    app.root.after(INTERVAL,lambda:cycle(app))

def banner(app):
    review=bool(app.editor)
    section='Manual review' if review else 'Settings' if app.settings_view else 'Scan setup'
    design=app.design
    night=design=='Night Signal'
    pop=design=='Random Play'
    text=('///  '+section.upper() if night else ('SIDE B   /   ' if review else 'SIDE A   /   ')+section if pop else section.upper())
    app.brand.configure(text=text)
    if night and app.artwork:
        index=app.cover_index
        strip=Image.new('RGB',(247,70),'#091418')
        for j in range(len(COVERS)):
            thumb=ImageOps.contain(cover(j),(40,64))
            if j==index:thumb=ImageOps.expand(thumb,2,'#70f8eb')
            strip.paste(thumb,(j*49+(49-thumb.width)//2,(70-thumb.height)//2))
        app.cover_photo=ImageTk.PhotoImage(strip,master=app.root)
        app.art.configure(image=app.cover_photo)
    if hasattr(app,'task_heading'):
        app.activity.configure(text=heading(app,3,'Activity'))
        steps(app)
        app.worktree.heading.configure(text='///  WORK TREE' if night else 'Work tree' if pop else 'WORK TREE')

def steps(app):
    night=app.design=='Night Signal'
    pop=app.design=='Random Play'
    def title(i,text):
        if night:return f'{i:02}   '+text.upper()
        if pop:return f'{i}   /   '+text
        return f'{i:02}    '+text.upper()
    app.task_heading.configure(text=title(1,'Choose a task'))
    app.pathlabel.configure(text=title(2,'Save new scans in' if app.mode.get()==0 else 'Open a character JSON file'))
    app.optlabel.configure(text=title(3,'Agent limit  (optional)'))
    app.pick_title.configure(text=title(3,'Select agents to update'))
    for button,name in zip(app.mode_buttons,('New scan','Retry flagged','Update by name','Manual review')):
        button.configure(text=name.upper() if not pop else name)

def heading(app,number,name):
    if app.design=='Night Signal':return f'{number:02}   {name.upper()}'
    if app.design=='Cover Story':return name.upper()
    return name

def style(app,palette):
    bg,card,fg,muted,line,accent=palette
    app.palette=palette
    s=app.style
    ink=bg if app.dark.get() else '#ffffff'
    pop=app.design=='Random Play'
    night=app.design=='Night Signal'
    title=('DM Mono',-18) if night else ('Montserrat',-20,'bold italic') if pop else ('Barlow Condensed',-27,'bold italic')
    section=('DM Mono',-13) if night else ('Montserrat',-14,'bold italic') if pop else ('Barlow Condensed',-18,'bold')
    normal=('Montserrat',-13,'bold italic' if pop else 'bold')
    app.brand.configure(font=('Barlow Condensed',-31,'bold italic' if not night else 'bold'),fg='#ffac49' if pop else '#70f8eb' if night else '#fff4df')
    s.configure('Title.TLabel',font=title)
    s.configure('Guide.TLabel',background=card,foreground=fg,font=('Segoe UI',-15),padding=(14,10))
    s.configure('Primary.TButton',padding=(15,10),font=('Montserrat',-14,'bold italic' if pop else 'bold'))
    s.configure('Band.TLabel',font=section,background=accent,foreground=ink,padding=(10,6))
    s.configure('Detail.TLabel',font=section,foreground=accent)
    s.configure('TButton',font=normal,padding=(7,7))
    s.configure('TNotebook.Tab',font=normal,padding=(9,6))
    s.configure('Treeview.Heading',font=normal)
    s.configure('Clock.TLabel',font=('DM Mono',-14))
    s.configure('Agent.TCheckbutton',background=card,foreground=fg,padding=(4,3),font=('Montserrat',-12,'bold'))
    s.map('Agent.TCheckbutton',background=[('selected',accent),('active',line)],foreground=[('selected',ink),('disabled',muted),('active',fg)],indicatorbackground=[('selected',ink),('!selected',line)],indicatorforeground=[('selected',accent)])
    s.layout('Mode.TRadiobutton',[('Radiobutton.padding',{'sticky':'nswe','children':[('Radiobutton.label',{'sticky':'nswe'})]})])
    s.configure('Mode.TRadiobutton',padding=(5,12),background=card,foreground=fg,font=('DM Mono',-14) if night else normal if pop else ('Barlow Condensed',-19,'bold'),anchor='center')
    for kind in ('Mode.TRadiobutton','TNotebook.Tab'):
        s.map(kind,background=[('selected',accent),('active',line)],foreground=[('selected',ink),('disabled',muted),('active',fg)])
    s.configure('Small.TLabel',font=('Segoe UI',-13))
    app.log.configure(font=('DM Mono',-13))
    banner(app)

def icon(app,name,widget):
    raw=app.worktree.assets.source(name)
    widget.icon=ImageTk.PhotoImage(portraits.fit(raw,(40,40)),master=app.root) if raw is not None else ''
    widget.configure(image=widget.icon,compound='left')
