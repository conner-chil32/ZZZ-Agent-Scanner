"""Elapsed time, ETA and local comparisons for whole-roster runs."""
import math
import os
import tempfile
from pathlib import Path

def duration(seconds):
    hours,rest=divmod(max(0,int(seconds)),3600)
    minutes,seconds=divmod(rest,60)
    return f'{hours:02}:{minutes:02}:{seconds:02}'

def last_full(folder):
    """Seconds the most recent full scan took, or None."""
    try:
        path=max(Path(folder).glob('last-full-*.seconds'),key=lambda p:p.stat().st_mtime)
        value=float(path.read_text(encoding='ascii'))
    except (OSError,ValueError):return None
    return value if math.isfinite(value) and value>0 else None

class ScanTime:
    def __init__(self,start,full=False):
        self.start=start
        self.full=full
        self.end=None
        self.total=self.done=0
        self.first=self.last=None

    def update(self,now,done,total):
        if self.first is None:self.first=now
        self.total=total
        if done>self.done:
            self.last=now
            self.done=done

    def display(self,now):
        elapsed=(self.end if self.end is not None else now)-self.start
        if self.end is not None:
            return duration(elapsed),'00:00:00' if self.total and self.done==self.total else '—'
        if not self.done:return duration(elapsed),'Estimating…'
        if self.done==self.total:return duration(elapsed),'Finishing…'
        average=(self.last-self.first)/self.done
        remaining=average*(self.total-self.done)-(now-self.last)
        eta=duration(math.ceil(remaining)) if remaining>0 else 'Recalculating…'
        return duration(elapsed),eta

    def summary(self,folder):
        elapsed=self.end-self.start
        if not self.total or self.done!=self.total:return 'Stopped'
        result=f'{elapsed/self.total:.1f} s / character'
        if not self.full:return result
        # Compare only completed all-visible runs of the same roster size.
        path=Path(folder)/f'last-full-{self.total}.seconds'
        try:
            previous=float(path.read_text(encoding='ascii'))
        except (OSError,ValueError):previous=0
        if math.isfinite(previous) and previous>0:
            change=(previous-elapsed)*100/previous
            result+=f"   •   Previous {duration(previous)}"
            result+=f" ({abs(change):.1f}% {'less' if change>=0 else 'more'} time)"
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile('w',dir=folder,delete=False) as tmp:
                tmp.write(str(elapsed))
            os.replace(tmp.name,path)
        except OSError:result+='   •   Timing not saved'
        return result
