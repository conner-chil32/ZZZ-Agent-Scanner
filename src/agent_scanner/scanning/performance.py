"""One scan per process. Charge elapsed seconds to the innermost foreground operation."""
from collections import Counter
from contextlib import contextmanager
from functools import wraps
from threading import Lock,get_ident
import time,json
from datetime import datetime

active=None
OTHER='Other scan work'
OCR='OCR processing / waiting'
JOIN='Waiting for equipment OCR'

class Meter:
    def __init__(self,mode,clock=time.monotonic):
        self.clock=clock
        self.start=self.last=clock()
        self.owner=get_ident()
        self.mode=mode
        self.lock=Lock()
        self.end=None
        self.category=OTHER
        self.workers=0
        self.last_read=None
        self.retry=0
        self.rows=[]
        self.add_row('Roster detection')

    def add_row(self,name):
        self.row={'name':name,'seconds':Counter(),'calls':Counter(),'overlap':Counter(),'retried':Counter()}
        self.rows.append(self.row)

    def charge(self):
        if self.end is not None:return
        now=self.clock()
        dt=now-self.last
        self.last=now
        self.row['seconds'][self.category]+=dt
        aux=self.row['overlap']
        if self.workers:
            aux['ocr_active_seconds']+=dt
            aux['ocr_summed_seconds']+=dt*self.workers
            if self.category not in (OCR,JOIN):aux['ocr_concurrent_with_other_work_seconds']+=dt
        if self.retry:
            aux['retry_seconds']+=dt
            # The part of each category's seconds that went on second attempts.
            self.row['retried'][self.category]+=dt

    def phase(self,name,rename=False):
        with self.lock:
            self.charge()
            if rename:self.row['name']=name
            else:self.add_row(name)

    @contextmanager
    def span(self,label,task=True):
        foreground=get_ident()==self.owner
        if not foreground and (label!=OCR or not task):
            yield
            return
        with self.lock:
            self.charge()
            prev=self.category
            if task:self.row['calls'][label]+=1
            if label==OCR and task:self.workers+=1
            if label=='Retry':self.retry+=1
            elif foreground:self.category=label
        try:yield
        finally:
            with self.lock:
                self.charge()
                if label==OCR and task:
                    self.workers-=1
                    self.last_read=time.monotonic()
                if label=='Retry':self.retry-=1
                elif foreground:self.category=prev

    def reading(self,grace=.25):
        """True during OCR. The grace period bridges the gaps between back-to-back reads."""
        if self.end is not None:return False
        return self.workers>0 or (self.last_read is not None and time.monotonic()-self.last_read<grace)

    def finish(self):
        with self.lock:
            self.charge()
            self.end=self.last

    def report(self):
        with self.lock:
            self.charge()
            seconds=Counter();calls=Counter();extra=Counter()
            records=[]
            for row in self.rows:
                seconds.update(row['seconds']);calls.update(row['calls']);extra.update(row['overlap'])
                records.append(dict(name=row['name'],elapsed=sum(row['seconds'].values()),seconds=dict(row['seconds']),calls=dict(row['calls']),overlap=dict(row['overlap']),retried=dict(row['retried'])))
            total=self.last-self.start
            return dict(mode=self.mode,elapsed=total,seconds=dict(seconds),calls=dict(calls),overlap=dict(extra),
                        percent={k:v*100/total if total else 0 for k,v in seconds.items()},phases=records)

    def write(self,path,status):
        data=self.report()
        data['status']=status
        if hasattr(self,'ocr_config'):data['ocr_config']=self.ocr_config
        data['user_paused_seconds']=getattr(self,'paused_seconds',0)
        data['notes']='Only seconds and percent are additive. Overlap and retry durations are already included. Pauses are programmed waits, not network measurements.'
        stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        dest=path.with_name(path.stem+'-timing-'+stamp+'.json')
        with dest.open('x',encoding='utf8') as f:json.dump(data,f,indent=2,ensure_ascii=False)
        return dest

@contextmanager
def span(label,task=True):
    meter=active
    if meter is None:yield
    else:
        with meter.span(label,task):yield

def phase(name,rename=False):
    if active:active.phase(name,rename)

def timed(label,task=True):
    def decorate(fn):
        @wraps(fn)
        def call(*args,**kwargs):
            with span(label,task):return fn(*args,**kwargs)
        return call
    return decorate

def pause(page,ms,label='Page and layout pauses'):
    with span(label):page.wait_for_timeout(ms)

def pending(jobs):
    from concurrent.futures import as_completed
    it=as_completed(jobs)
    for _ in range(len(jobs)):
        with span(JOIN):future=next(it)
        yield future
