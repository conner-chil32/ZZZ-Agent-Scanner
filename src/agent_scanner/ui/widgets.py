"""Small ttk helpers shared by the main window and its dialogs."""
import os, subprocess, sys
from tkinter import ttk

from PIL import Image, ImageTk

from agent_scanner.paths import ASSETS

def btn(parent,label,action,accent=False):
    return ttk.Button(parent,text=label,command=action,style='Primary.TButton' if accent else 'TButton')

def label(parent,text,style='TLabel',**kw):
    return ttk.Label(parent,text=text,style=style,**kw)

def open_path(p):
    if os.name=='nt':os.startfile(str(p))
    else:subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(p)])

def set_icon(root):
    """Use the app icon for this window and every dialog it opens."""
    with Image.open(ASSETS/'icon.png') as im:
        root.app_icon=[ImageTk.PhotoImage(im.resize((n,n),Image.Resampling.LANCZOS),master=root) for n in (256,48,32,16)]
    root.iconphoto(True,*root.app_icon)
