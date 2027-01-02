"""Shows a change of page or style all at once. Without this, every part of the window appears when it happens to be drawn."""
import os
import tkinter as tk
from contextlib import contextmanager

if os.name=='nt':
    import ctypes
    from ctypes import wintypes as t

    class Blend(ctypes.Structure):
        _fields_=[('op',ctypes.c_ubyte),('flags',ctypes.c_ubyte),('alpha',ctypes.c_ubyte),('format',ctypes.c_ubyte)]

    # Not shared with other code, which may describe the same functions in another way.
    user,gdi=ctypes.WinDLL('user32'),ctypes.WinDLL('gdi32')
    for library,name,result,takes in ((user,'GetAncestor',t.HWND,(t.HWND,t.UINT)),(user,'GetDC',t.HDC,(t.HWND,)),(user,'ReleaseDC',t.INT,(t.HWND,t.HDC)),
            (user,'PrintWindow',t.BOOL,(t.HWND,t.HDC,t.UINT)),(user,'GetWindowRect',t.BOOL,(t.HWND,t.LPRECT)),(user,'DestroyWindow',t.BOOL,(t.HWND,)),
            (user,'CreateWindowExW',t.HWND,(t.DWORD,t.LPCWSTR,t.LPCWSTR,t.DWORD,t.INT,t.INT,t.INT,t.INT,t.HWND,t.HMENU,t.HINSTANCE,t.LPVOID)),
            (user,'GetWindow',t.HWND,(t.HWND,t.UINT)),(user,'SetWindowPos',t.BOOL,(t.HWND,t.HWND,t.INT,t.INT,t.INT,t.INT,t.UINT)),
            (user,'UpdateLayeredWindow',t.BOOL,(t.HWND,t.HDC,t.LPPOINT,t.LPSIZE,t.HDC,t.LPPOINT,t.COLORREF,ctypes.POINTER(Blend),t.DWORD)),
            (gdi,'CreateCompatibleDC',t.HDC,(t.HDC,)),(gdi,'CreateCompatibleBitmap',t.HBITMAP,(t.HDC,t.INT,t.INT)),(gdi,'SelectObject',t.HGDIOBJ,(t.HDC,t.HGDIOBJ)),
            (gdi,'GetDIBits',t.INT,(t.HDC,t.HBITMAP,t.UINT,t.UINT,t.LPVOID,t.LPVOID,t.UINT)),(gdi,'DeleteObject',t.BOOL,(t.HGDIOBJ,)),(gdi,'DeleteDC',t.BOOL,(t.HDC,))):
        function=getattr(library,name)
        function.restype,function.argtypes=result,takes

# How long the new page may take to reach the screen after it is drawn, in milliseconds.
SETTLE=70
_depth=0
_cover=None

@contextmanager
def photographed(window,w,h):
    """A window as it looks now, as (device, bitmap), or None. Windows in front of it are not in the picture."""
    screen=user.GetDC(None)
    memory=gdi.CreateCompatibleDC(screen)
    bitmap=gdi.CreateCompatibleBitmap(screen,w,h)
    old=gdi.SelectObject(memory,bitmap)
    try:yield (memory,bitmap) if user.PrintWindow(window,memory,2) else None
    finally:
        gdi.SelectObject(memory,old)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(memory)
        user.ReleaseDC(None,screen)

def snapshot(root):
    """The window as a picture, or None."""
    if os.name!='nt':return
    from PIL import Image
    w,h=root.winfo_width(),root.winfo_height()
    with photographed(root.winfo_id(),w,h) as found:
        if not found:return
        head=(ctypes.c_int32*10)(40,w,-h,1|32<<16)
        pixels=ctypes.create_string_buffer(w*h*4)
        if not gdi.GetDIBits(*found,0,h,pixels,head,0):return
    return Image.frombuffer('RGB',(w,h),pixels,'raw','BGRX',0,1)

def cover(root):
    """Put a still of the window on top of it. Returns its handle, or None. Clicks go through it, and it never takes the focus."""
    if os.name!='nt':return
    window=user.GetAncestor(root.winfo_id(),2)
    place=t.RECT()
    user.GetWindowRect(window,ctypes.byref(place))
    w,h=place.right-place.left,place.bottom-place.top
    # It goes right behind whatever is in front of the window, such as the Style Editor.
    ahead=user.GetWindow(window,3)
    with photographed(window,w,h) as found:
        if not found:return
        # Layered, see-through for the mouse, not in the taskbar, never active. Owned by the window, so it stays right above it.
        still=user.CreateWindowExW(0x80000|0x20|0x80|0x8000000,'STATIC',None,0x80000000,place.left,place.top,w,h,window,None,None,None)
        if not still:return
        blend=Blend(0,0,max(0,min(255,round(float(root.attributes('-alpha'))*255))),0)
        if not user.UpdateLayeredWindow(still,None,ctypes.byref(t.POINT(place.left,place.top)),ctypes.byref(t.SIZE(w,h)),found[0],ctypes.byref(t.POINT(0,0)),0,ctypes.byref(blend),2):
            user.DestroyWindow(still)
            return
        user.SetWindowPos(still,ahead,0,0,0,0,0x1|0x2|0x10|0x40)
    return still

def uncover():
    global _cover
    if _cover:user.DestroyWindow(_cover)
    _cover=None

def finish(app):
    """Draw whatever is still waiting for its turn."""
    for _ in range(3):
        app.root.update_idletasks()
        again=False
        for view in (app.layout,app.header,getattr(app.page,'board',None)):
            late=False
            for name in ('resize','job'):
                job=getattr(view,name,None)
                if isinstance(job,str):
                    view.c.after_cancel(job)
                    setattr(view,name,None)
                    late=again=True
            if late:view.draw()
        if not again:break

@contextmanager
def steady(app):
    """Everything done inside shows in one go. One of these inside another adds nothing."""
    global _depth,_cover
    root=app.root
    outer=_depth==0 and hasattr(app,'header') and bool(root.winfo_viewable())
    if outer:
        uncover()
        _cover=cover(root)
    _depth+=1
    try:
        yield
        if outer:finish(app)
    finally:
        _depth-=1
        if outer:
            mine=_cover
            def done():
                if _cover==mine:uncover()
            try:root.after(SETTLE,done)
            except tk.TclError:uncover()
