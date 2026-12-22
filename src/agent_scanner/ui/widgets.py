"""Small ttk helpers shared by the main window and its dialogs."""
import os, subprocess, sys
from tkinter import ttk

def btn(parent,label,action,accent=False):
    return ttk.Button(parent,text=label,command=action,style='Primary.TButton' if accent else 'TButton')

def label(parent,text,style='TLabel',**kw):
    return ttk.Label(parent,text=text,style=style,**kw)

def open_path(p):
    if os.name=='nt':os.startfile(str(p))
    else:subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(p)])
