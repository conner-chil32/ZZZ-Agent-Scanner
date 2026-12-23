"""Fonts and headings shared by the pages and dialogs."""
from PIL import ImageTk

from agent_scanner.ui import portraits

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
    if app.design=='Olive Drab':
        title,section,normal=('Barlow Condensed',-27,'bold'),('Tahoma',-13,'bold'),('Tahoma',-13)
    s.configure('Title.TLabel',font=title)
    s.configure('Primary.TButton',padding=(15,10),font=normal if app.design=='Olive Drab' else ('Montserrat',-14,'bold italic' if pop else 'bold'))
    s.configure('Band.TLabel',font=section,background=accent,foreground=ink,padding=(10,6))
    s.configure('Detail.TLabel',font=section,foreground=accent)
    s.configure('TButton',font=normal,padding=(7,7))
    s.configure('TNotebook.Tab',font=normal,padding=(9,6))
    s.configure('Treeview.Heading',font=normal)
    s.configure('Clock.TLabel',font=('DM Mono',-14))
    s.map('TNotebook.Tab',background=[('selected',accent),('active',line)],foreground=[('selected',ink),('disabled',muted),('active',fg)])
    s.configure('Small.TLabel',font=('Tahoma',-12) if app.design=='Olive Drab' else ('Segoe UI',-13))
    app.log.configure(font=('DM Mono',-13))

def icon(app,name,widget):
    raw=app.records.assets.source(name)
    widget.icon=ImageTk.PhotoImage(portraits.fit(raw,(40,40)),master=app.root) if raw is not None else ''
    widget.configure(image=widget.icon,compound='left')
