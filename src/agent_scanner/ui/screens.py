"""Fonts and headings shared by the pages and dialogs."""
from PIL import ImageTk

from agent_scanner.ui import portraits

def heading(app,number,name):
    if app.design=='Night Signal':return f'{number:02}   {name.upper()}'
    if app.design=='Cover Story':return name.upper()
    return name

def fonts(design):
    """The fonts of titles, sections, buttons, main buttons and small text."""
    if design=='Olive Drab':return ('Barlow Condensed',-27,'bold'),('Tahoma',-13,'bold'),('Tahoma',-13),('Tahoma',-13),('Tahoma',-12)
    if design=='Wanted':return ('Cinzel',-24,'bold'),('Cinzel',-16,'bold'),('Montserrat',-13,'bold'),('Montserrat',-14,'bold'),('Segoe UI',-13)
    if design=='The Lineup':return ('Zen Dots',-22),('Zen Dots',-15),('Montserrat',-13,'bold'),('Montserrat',-14,'bold'),('Segoe UI',-13)
    if design=='The Stage':return ('Saira SemiBold',-24),('Saira SemiBold',-16),('Saira SemiBold',-14),('Saira SemiBold',-15),('Segoe UI',-13)
    pop=design=='Random Play'
    night=design=='Night Signal'
    title=('DM Mono',-18) if night else ('Montserrat',-20,'bold italic') if pop else ('Barlow Condensed',-27,'bold italic')
    section=('DM Mono',-13) if night else ('Montserrat',-14,'bold italic') if pop else ('Barlow Condensed',-18,'bold')
    slant='bold italic' if pop else 'bold'
    return title,section,('Montserrat',-13,slant),('Montserrat',-14,slant),('Segoe UI',-13)

def style(app,palette,ink):
    bg,card,fg,muted,line,accent=palette
    app.palette=palette
    s=app.style
    title,section,normal,main,small=fonts(app.design)
    s.configure('Title.TLabel',font=title)
    s.configure('Primary.TButton',padding=(15,10),font=main)
    s.configure('Band.TLabel',font=section,background=accent,foreground=ink,padding=(10,6))
    s.configure('Detail.TLabel',font=section,foreground=accent)
    s.configure('TButton',font=normal,padding=(7,7))
    s.configure('TNotebook.Tab',font=normal,padding=(9,6))
    s.configure('Treeview.Heading',font=normal)
    s.configure('Clock.TLabel',font=('DM Mono',-14))
    s.map('TNotebook.Tab',background=[('selected',accent),('active',line)],foreground=[('selected',ink),('disabled',muted),('active',fg)])
    s.configure('Small.TLabel',font=small)
    app.log.configure(font=('DM Mono',-13))

def icon(app,name,widget):
    raw=app.records.assets.source(name)
    widget.icon=ImageTk.PhotoImage(portraits.fit(raw,(40,40)),master=app.root) if raw is not None else ''
    widget.configure(image=widget.icon,compound='left')
