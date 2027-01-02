"""An easter egg of the Wanted style: Kafka may say something after being scanned."""
import math
import os
import random
import shutil
import subprocess
import tempfile
import time
import wave

import numpy as np

from agent_scanner.paths import ASSETS

AGENT='kafka'
CHANCE=.25
STYLE='Wanted'
# Seconds of sound that build up to the first word.
LEAD=1.9
# When the heart beats in it, and how loud.
BEATS=(.3,.3),(.56,.22),(1.15,.47),(1.41,.33)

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

def read(path):
    """A sound as numbers from -1 to 1, and how many there are in a second."""
    with wave.open(str(path)) as f:return np.frombuffer(f.readframes(f.getnframes()),np.int16)/32768,f.getframerate()

def rise(line,rate):
    """The sound before a line: the echo of its first words, played backward, so the voice seems to come closer. A low hum swells with it, over a heartbeat."""
    room=round(LEAD*rate)
    t=np.arange(room)/rate
    words=line[:round(1.2*rate)]
    # An echo is the sound through noise that dies out. It is the same every time.
    echo=np.random.default_rng(3).normal(size=room)*np.exp(-t*1.2)
    size=2**math.ceil(math.log2(room+len(words)))
    pitch=np.fft.rfftfreq(size,1/rate)
    # Without the lowest and the sharpest tones.
    soft=np.exp(-pitch/2600)*np.clip(pitch/220,0,1)**2
    back=np.fft.irfft(np.fft.rfft(words[::-1],size)*np.fft.rfft(echo,size)*soft,size)[:room+len(words)][::-1]
    after=np.arange(len(back))/rate-LEAD
    # It is gone soon after the voice starts.
    back*=np.where(after<0,np.clip(1+after/LEAD,0,1)**.8,np.clip(1-after/.3,0,1)**2)
    back/=abs(back).max() or 1
    swell=np.where(after<0,np.clip(1+after/LEAD,0,1)**1.3,np.clip(1-after/.5,0,1)**2)
    hum=(np.sin(2*np.pi*55*(after+LEAD))+.5*np.sin(2*np.pi*110*(after+LEAD)))*swell
    sound=(.5*back+.13*hum)*abs(line).max()
    for at,loud in BEATS:
        t=np.clip(after+LEAD-at,0,None)
        sound+=loud*np.sin(2*np.pi*(48*t+2.2*(1-np.exp(-t*30))))*np.exp(-t*13)*np.clip(t/.006,0,1)
    return sound

class Voice:
    """A line with the sound before it, as one file. Knows how loud it is at any time."""
    STEP=.01

    def __init__(self,path):
        line,rate=read(path)
        start=round(LEAD*rate)
        sound=np.zeros(start+len(line))
        sound[start:]=line
        before=rise(line,rate)[:len(sound)]
        sound[:len(before)]+=before
        sound=sound.clip(-1,1)
        place,self.path=tempfile.mkstemp('.wav','agent-scanner-')
        with os.fdopen(place,'wb') as raw,wave.open(raw,'wb') as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes((sound*32767).astype('<i2').tobytes())
        self.length=len(sound)/rate
        size=max(1,round(rate*self.STEP))
        power=(sound[:len(sound)//size*size].reshape(-1,size)**2).mean(axis=1)
        # Smooth over a few steps, or the thread would jump.
        self.levels=np.minimum(1,np.sqrt(np.convolve(power,np.ones(5)/5,'same'))*5)

    def loud(self,t):
        """From 0 to 1."""
        at=int(t/self.STEP)
        return float(self.levels[at]) if 0<=t and at<len(self.levels) else 0

    def remove(self):
        try:os.unlink(self.path)
        except OSError:pass

def hold(done,stop,longest=60):
    """Keep the scan waiting until the line is over, or the scan is stopped."""
    end=time.monotonic()+longest
    while not done.wait(.05) and not stop.is_set() and time.monotonic()<end:pass
