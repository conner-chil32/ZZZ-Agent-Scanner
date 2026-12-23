"""Where a scan's time went, grouped for the Activity page."""
import json
from collections import Counter

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.scanning import performance as perf

# Order of the parts of each bar. Retries hold every second attempt, whatever it was doing.
PARTS=('Waiting','Capture','Reading','Retries','Other')
PHRASES={'Waiting':'Waiting for pages','Capture':'Taking screenshots','Reading':'Reading text','Retries':'Reading again','Other':'Other work'}
STEPS={'Roster detection':'Agent list','Final save and cleanup':'Final save'}

def part(category):
    if category in (perf.OCR,perf.JOIN):return 'Reading'
    if category in ('Screenshot capture','Image decoding'):return 'Capture'
    return 'Waiting' if category.endswith(('pauses','waits')) or category=='Page navigation' else 'Other'

def clock(seconds):
    seconds=round(seconds)
    return f'{seconds//3600}:{seconds//60%60:02}:{seconds%60:02}' if seconds>=3600 else f'{seconds//60}:{seconds%60:02}'

class Row:
    def __init__(self,phase):
        name=phase['name']
        self.agent=None if name in STEPS else name
        self.title=STEPS.get(name) or ck.display(name)
        self.total=phase['elapsed']
        again=phase.get('retried') or {}
        self.parts=Counter()
        for category,seconds in phase['seconds'].items():
            repeated=min(seconds,again.get(category,0))
            self.parts[part(category)]+=seconds-repeated
            self.parts['Retries']+=repeated
        self.retries=phase['calls'].get('Retry',0)

    def words(self):
        return f'{self.title}: '+', '.join(f'{p.lower()} {self.parts[p]:.1f} s' for p in PARTS if self.parts[p]>=.05)

class Timing:
    """A readable form of a Meter report, live or saved."""
    def __init__(self,report,running=False):
        self.total=report['elapsed']
        self.rows=[Row(p) for p in report['phases'] if p['elapsed']>=.05]
        self.parts=sum((r.parts for r in self.rows),Counter())
        agents=[r for r in self.rows if r.agent]
        # The agent being read now would pull the average down.
        done=agents[:-1] if running else agents
        self.agents=len(done)
        self.average=sum(r.total for r in done)/len(done) if done else None
        self.slowest=max(done,key=lambda r:r.total) if done else None
        self.retries=sum(r.retries for r in self.rows)
        self.top=max(self.parts,key=self.parts.get) if self.parts else None
        self.share=self.parts[self.top]/self.total if self.top and self.total else 0
        calls=report['calls']
        self.steps=[(name,seconds,seconds/self.total if self.total else 0,calls.get(name,0) if name!=perf.OCR else 0)
                    for name,seconds in sorted(report['seconds'].items(),key=lambda x:-x[1]) if seconds>=.005]
        extra=report['overlap']
        self.together=f"Text was being read for {extra.get('ocr_active_seconds',0):.0f} s, {extra.get('ocr_concurrent_with_other_work_seconds',0):.0f} s of it during other work."

    def headline(self):
        return f'{PHRASES[self.top]} took the most time, {self.share:.0%}' if self.top else ''

def saved(path):
    """The newest timing report next to a scan, or None."""
    try:
        file=max(path.parent.glob(path.stem+'-timing-*.json'),key=lambda p:p.name,default=None)
        return Timing(json.loads(file.read_text(encoding='utf8'))) if file else None
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return None
