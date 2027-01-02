"""An easter egg of the Wanted style: Kafka may say something after being scanned."""
import os
import random
import shutil
import subprocess
import time
import wave

from agent_scanner.paths import ASSETS

AGENT='kafka'
CHANCE=.25
STYLE='Wanted'

def pick(design,name,state):
    """A voice line for an agent that was just scanned, or None, as most of the time."""
    if design!=STYLE or name!=AGENT or state!='complete' or random.random()>=CHANCE:return
    lines=sorted((ASSETS/'audio'/AGENT).glob('*.wav'))
    return random.choice(lines) if lines else None

def in_front(root):
    """Whether the app is the one being used. A voice from a window behind others would only startle someone."""
    if os.name!='nt':return bool(str(root.tk.call('focus')))
    import ctypes
    from ctypes import wintypes
    user=ctypes.WinDLL('user32')
    user.GetForegroundWindow.restype=wintypes.HWND
    user.GetWindowThreadProcessId.argtypes=wintypes.HWND,ctypes.POINTER(wintypes.DWORD)
    owner=wintypes.DWORD()
    user.GetWindowThreadProcessId(user.GetForegroundWindow(),ctypes.byref(owner))
    return owner.value==os.getpid()

def start(path):
    """Play a sound without waiting for it. Returns what stops it."""
    if os.name=='nt':
        import winsound
        winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        return lambda:winsound.PlaySound(None,0)
    player=shutil.which('paplay') or shutil.which('aplay')
    if not player:raise OSError('No sound player was found.')
    return subprocess.Popen([player,str(path)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).terminate

def play(path,stop):
    """Play a sound and wait until it ends, or until the scan is stopped. Nothing waits if it can not play."""
    try:
        with wave.open(str(path)) as f:length=f.getnframes()/f.getframerate()
        quiet=start(path)
    except (OSError,RuntimeError,EOFError,wave.Error):return
    end=time.monotonic()+length+.2
    try:
        while time.monotonic()<end and not stop.wait(.05):pass
    finally:
        try:quiet()
        except (OSError,RuntimeError):pass
