"""Dashboard styles and their palettes."""
from agent_scanner.ui import screens

# Artwork name, heading font, dark and light palettes.
DESIGNS={
    'Cover Story':('soldier',('Impact',18),
        ('#201e1e','#302c2c','#fff6e6','#d3c3b8','#493c3b','#ff8478'),
        ('#efece1','#fffcf3','#181719','#594e49','#dbd2c5','#b51c2b')),
    'Random Play':('pop',('Arial Black',15,'italic'),
        ('#211f22','#302e33','#fff1ce','#dbcaba','#4a4048','#ffac49'),
        ('#fff0d2','#fffbf2','#211f22','#624935','#ebd1ac','#933c00')),
    'Night Signal':('night',('Consolas',17,'bold'),
        ('#091418','#102329','#edfffd','#a6c4ca','#25464e','#70f8eb'),
        ('#e3f2f2','#f8ffff','#112830','#375b64','#bdd9db','#00665e')),
    'Olive Drab':('list',('Tahoma',15),
        ('#4c5844','#3e4637','#f4f7ef','#c3cbb8','#62705a','#dccb5c'),
        ('#c9d1bf','#e2e8da','#1f251a','#465040','#a9b59c','#5f5300'))
}

DEFAULT='Cover Story'

# Olive Drab's raised boxes, as lit and shaded edges, for dark mode on and off.
EDGES={True:('#8b957f','#282e22'),False:('#f6f8f2','#78846c')}

def apply(app):
    dark=app.dark.get()
    _,font,night,day=DESIGNS[app.design]
    bg,card,fg,muted,line,accent=night if dark else day
    ink=bg if dark else '#ffffff'
    app.log.configure(bg=card,fg=fg,selectbackground=accent,selectforeground=ink)
    app.root.configure(bg=bg)
    app.windowbar.theme(app.design,night if dark else day)
    root=app.root
    style=app.style
    style.configure('Title.TLabel',font=font,foreground=accent)
    style.configure('.',background=bg,foreground=fg,fieldbackground=card,
                    bordercolor=line,lightcolor=line,darkcolor=line,troughcolor=bg,
                    insertcolor=fg,arrowcolor=fg)
    style.configure('Small.TLabel',foreground=muted)
    style.configure('Clock.TLabel',foreground=accent)
    style.configure('TButton',background=line,foreground=fg)
    for kind in ('TButton','TCheckbutton','TRadiobutton','TNotebook.Tab','TCombobox','TSpinbox','TEntry','Treeview.Heading'):
        style.map(kind,background=[('active',card),('selected',card)],
                  foreground=[('disabled',muted),('active',accent)],fieldbackground=[('disabled',bg),('readonly',card)])
    style.configure('Primary.TButton',background=accent,foreground=ink)
    style.map('Primary.TButton',background=[('disabled',line),('active',fg)],foreground=[('disabled',muted),('!disabled',ink)])
    for kind in ('TCheckbutton','TRadiobutton'):
        style.map(kind,indicatorbackground=[('selected',accent),('!selected',card)],indicatorforeground=[('selected',ink)])
    style.configure('Horizontal.TProgressbar',background=accent,troughcolor=line)
    style.configure('Treeview',fieldbackground=card,background=card,foreground=fg)
    style.map('Treeview',background=[('selected',accent)],foreground=[('selected',ink)])
    # Clam gives scrollbars the page color, which hides them on Olive Drab's flat green.
    style.configure('TScrollbar',background=line if app.design=='Olive Drab' else bg)
    root.option_add('*Text.background',card)
    root.option_add('*Text.foreground',fg)
    root.option_add('*Text.insertBackground',fg)
    root.option_add('*Listbox.background',card)
    root.option_add('*Listbox.foreground',fg)
    root.option_add('*Canvas.background',bg)
    app.bg=bg
    screens.style(app,(bg,card,fg,muted,line,accent))
    app.header.refresh()
