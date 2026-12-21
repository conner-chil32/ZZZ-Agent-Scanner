import screens
"""Local dashboard preferences and presentation helpers."""
from pathlib import Path
from contextlib import contextmanager
import os, json, hashlib
from PIL import Image, ImageOps
import scanner as s

HOME=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'AgentScanner'
PREFS=HOME/'dashboard.json'

def load():
    try:
        settings=json.loads(PREFS.read_text(encoding='utf8'))
        return settings if isinstance(settings,dict) else {}
    except (ValueError,OSError):
        return {}

def portrait_path(name):
    return HOME/'Portraits'/(hashlib.sha256(name.encode()).hexdigest()+'.png')

def portrait(image,position):
    # Use the large portrait from the existing agent capture at native resolution.
    return image.crop(tuple(round(v*scale) for v,scale in zip(
        (78,245,941,729),(image.width/1576,image.height/1846)*2))).convert('RGB')

@contextmanager
def open_page(driver,profile,background,check,log):
    for hidden in ([True,False] if background else [False]):
        check()
        try:
            context=driver.chromium.launch_persistent_context(str(profile),timeout=20000,
                headless=hidden,viewport={'width':1120,'height':720},device_scale_factor=1)
        except s.BrowserError:
            if not hidden:raise
            log('Background Chromium unavailable. Opening a visible browser.')
            continue
        with context as ctx:
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(6500)
            if hidden:
                log('Checking saved login in background Chromium…')
                try:
                    ready=s.login(page,check,background=True)
                except s.PlaywrightTimeout:
                    ready=False
                if not ready:
                    log('Opening visible Chromium for sign-in or page verification.')
                    continue
            else:
                s.login(page,check)
            check()
            yield page
            return

# Artwork, heading font, dark and light palettes.
DESIGNS={
    'Cover Story':('soldier',('Impact',18),
        ('#201e1e','#302c2c','#fff6e6','#d3c3b8','#493c3b','#ff8478'),
        ('#efece1','#fffcf3','#181719','#594e49','#dbd2c5','#b51c2b')),
    'Random Play':('pop',('Arial Black',15,'italic'),
        ('#211f22','#302e33','#fff1ce','#dbcaba','#4a4048','#ffac49'),
        ('#fff0d2','#fffbf2','#211f22','#624935','#ebd1ac','#933c00')),
    'Night Signal':('night',('Consolas',17,'bold'),
        ('#091418','#102329','#edfffd','#a6c4ca','#25464e','#70f8eb'),
        ('#e3f2f2','#f8ffff','#112830','#375b64','#bdd9db','#00665e'))
}

def theme(app):
    dark=app.dark.get()
    asset,font,night,day=DESIGNS[app.design]
    bg,card,fg,muted,line,accent=night if dark else day
    ink=bg if dark else '#ffffff'
    head=night[0]
    app.banner.configure(bg=head)
    app.brand.configure(bg=head,fg=night[-1],font=font)
    app.art.configure(bg=head,image=app.images.get(asset,'') if app.artwork else '')
    app.log.configure(bg=card,fg=fg,selectbackground=accent,selectforeground=ink)
    app.live.configure(bg=card,fg=muted)
    app.root.configure(bg=bg)
    app.windowbar.theme(app.design,night if dark else day)
    app.split.configure(bg=line)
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
    for kind in ('Treeview','Work.Treeview'):
        style.configure(kind,fieldbackground=card,background=card,foreground=fg)
        style.map(kind,background=[('selected',accent)],foreground=[('selected',ink)])
    app.canvas.configure(bg=bg)
    app.worktree.preview.configure(bg=card,fg=fg)
    for tag,color in [('group',accent),('missing',muted),('complete','#7cdeb1' if dark else '#156a49'),
                      ('scanning','#78c3ff' if dark else '#10589e'),('pending',muted),
                      ('failed','#ff8f99' if dark else '#ad1838'),('review','#ffcf76' if dark else '#92400e')]:
        app.worktree.tree.tag_configure(tag,foreground=color,background=card)
    root.option_add('*Text.background',card)
    root.option_add('*Text.foreground',fg)
    root.option_add('*Text.insertBackground',fg)
    root.option_add('*Listbox.background',card)
    root.option_add('*Listbox.foreground',fg)
    root.option_add('*Canvas.background',bg)
    app.bg=bg
    screens.style(app,(bg,card,fg,muted,line,accent))
