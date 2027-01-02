"""Agent detail panels rendered from the current saved record."""
from PIL import Image, ImageDraw, ImageOps

from agent_scanner.gamedata import character_keys as ck
from agent_scanner.ui import css, portraits, theme
from agent_scanner.ui.cassette_label import paste_label
from agent_scanner.ui.equipment_view import ScrollSheet
from agent_scanner.ui.formatting import label, describe, display
from agent_scanner.ui.sections import BOX, Sections, rgba
from agent_scanner.ui.typography import font, B, M, F

W=640
SKILLS=('basic_attack','dodge','assist','special_attack','chain_attack','core_skill')
LABELS={'automatic_sharpness_accumulation':'Sharpness Accum.', 'anomaly_proficiency':'Anomaly Proficiency',
        'laceration_dmg':'Laceration DMG','crit_rate':'CRIT Rate','crit_dmg':'CRIT DMG'}

def attributes(record):
    raw=record.get('stats') or {}
    base=['hp','atk' if 'atk' in raw or 'laceration_dmg' not in raw else 'laceration_dmg','def','impact']
    order=base+['crit_rate','crit_dmg','anomaly_mastery','anomaly_proficiency','sheer_force','pen_ratio','energy_regen','pen']
    def value(k):
        v=raw.get(k)
        if isinstance(v,dict) and 'value' in v:return describe(k,v)
        if isinstance(v,int) and k in ('hp','def','atk'):return f'{v:,}'
        if isinstance(v,(int,float)) and (k.endswith('_dmg_bonus') or k=='laceration_dmg'):return f'{v}%'
        return display(k,v)
    return [(LABELS.get(k,label(k)),value(k)) for k in dict.fromkeys(order+list(raw)) if k in raw or k in base]

def card(build):
    """Draw the sheet. Returns the picture and the Sections that drew it."""
    if build.wanted:
        from agent_scanner.ui import wanted_build
        return wanted_build.stats(build)
    if build.starry:
        from agent_scanner.ui import planet_build
        return planet_build.stats(build)
    if build.pegged:
        from agent_scanner.ui import lineup_build
        return lineup_build.stats(build)
    rec=build.record
    stats=attributes(rec)
    raw=rec.get('skills') or {}
    skills=[(label(k),describe(k,raw.get(k))) for k in SKILLS]
    name=ck.display(build.name).upper()
    path=portraits.ICONS.get(portraits.slug(ck.key(build.name)))
    if path and path.stem.startswith('Agent_') and path.stem.endswith('_Icon') and '(' not in path.stem:
        name=path.stem[6:-5].replace('_',' ').upper()
    lv='LV '+describe('level',rec.get('level'))
    mind=build.banner or build.figure
    fig=build.figure
    t=1 if build.pop else 2 if build.night else 0
    extra=max(0,len(stats)-12)
    shift=(((extra+2)//3)*72,extra*39,extra*45)[t]
    H=784+shift
    meta='   /   '.join(title+' '+describe(k,rec[k]) for k,title in [('mindscapes','MIND'),('potential_vision','STR')] if k in rec)
    pop=t==1;night=t==2;cover=t==0
    bg,fg,muted,ac,rule,panel=map(theme.tint,[('#19191d','#fffaf4','#c0bfc4','#ff5263','#494950','#2c2d32'),('#211e25','#fff3d8','#d5c5bd',build.ac,'#655863','#38323b'),('#071a2b','#e0f5ff','#9bbdd5','#68eeff','#254b69','#102d45')][t])
    red=theme.tint('#ed2242');ink='#17171b';cream='#fff0ce';paper='#f4eee2'
    im=Image.new('RGB',(W*2,H*2),bg);d=theme.Ink(im)
    parts=Sections('.detail',im,2,theme.edges(True))
    parts.back('',0,0,W,H,fill=bg)
    def xy(*args):return tuple(round(v*2) for v in args)
    def box(x,y,w,h,c,r=0,edge=None):
        d.rounded_rectangle(xy(x,y,x+w-.5,y+h-.5),2*r,c,edge,2)
    def tx(x,y,s,n=14,c=fg,f=M,anc='lm',limit=600,part=None,case='none'):
        if part:
            found=parts.words(part,s,n,c,f,case)
            if not found:return
            s,n,c,f=found
        while font(f,n*2).getlength(s)>limit*2 and n>10:n-=1
        if font(f,n*2).getlength(s)>limit*2:
            while s and font(f,n*2).getlength(s+'…')>limit*2:s=s[:-1]
            s+='…'
        d.text(xy(x,y),s,c,font=font(f,n*2),anchor=anc)
        if part:parts.wrote(part,x,y,s,font(f,n*2),anc)
    def inset(name):return 9*parts.own(name,BOX)
    def pic(p,x,y,w,h,fit=False):
        if p is None:return
        if p.mode!='RGBA':p=p.convert('RGBA')
        z=ImageOps.fit(p,xy(w,h),Image.Resampling.LANCZOS,centering=(.5,.14)) if fit else ImageOps.contain(p,xy(w,h),Image.Resampling.LANCZOS)
        im.paste(z,xy(x+w/2-z.width/4,y+h/2-z.height/4),z)
    def bracket(x,y,w,h):
        for u in (0,1):
            for v in (0,1):
                xx=x+u*w;yy=y+v*h
                d.line(xy(xx+(1-2*u)*16,yy,xx,yy,xx,yy+(1-2*v)*16),ac,4)
    L=36 if cover else 0
    if L:
        parts.spine(L,H,'NEW ERIDU     /     AGENT FILES     •     VOL. 04',15)
    shade='#0c0c0f' if not night else '#051421'
    parts.box('.bar',L,0,W-L,44,lambda:box(L,0,W-L,44,shade),shade)
    tx(L+22,22,['ISSUE 03','SIDE B','CH. 03'][t],14,ac,limit=130,part='.bar')
    tx(320,22,'AGENT   /   STATS + SKILLS',14,fg,M,'mm',330,'.bar')
    cross=parts.look('.bar').color
    for dy in (-6,6):d.line(xy(610,22-dy,622,22+dy),theme.solid(cross) if cross else fg,4)
    if night and not parts.own(''):
        for x in range(0,640,22):box(x,44,1,166,'#123149')
        for y in range(44,210,22):box(0,y,640,1,'#123149')
    if cover:
        icon=build.records.assets.source(build.name) or fig
        def strip():
            box(L,44,604,170,paper)
            d.polygon(xy(L,44,168,44,257,214,L,214),red)
        parts.box('.banner',L,44,604,170,strip,paper)
        if parts.box('.icon',50,44,163,170):pic(icon,50,44,163,170,True)
        parts.box('.facts',232,71,373,24)
        tx(240,83,meta or 'AGENT PROFILE',15,ink,limit=365,part='.facts')
        tx(240,125,name,53,ink,B+'_Italic',limit=364,part='h2',case='uppercase')
        parts.box('.level',240,154,86,26,lambda:box(240,154,86,26,None,3,ink),None,3,css.Edge(1,'solid',rgba(ink)))
        tx(283,167,lv,15,ink,M,'mm',80,'.level')
    elif pop:
        def tape():
            box(12,46,616,167,cream,16)
            for k,c in enumerate([ac,'#fd784e','#fbc25e']):box(12,75+k*28,616,25,c)
        parts.box('.banner',12,46,616,167,tape,cream,16)
        parts.box('.title',23,56,238,146,lambda:box(23,56,238,146,ink,12),ink,12)
        if parts.box('.icon',261,45,368,168) and mind:
            compact=build.banner is not None and ck.key(build.name) in ('miyabi','hoshimi_miyabi')
            paste_label(im,mind,(261,52,368,154) if compact else (261,45,368,168),2,compact=compact)
        parts.box('.facts',28,66,226,24)
        tx(34,78,lv+'   /   '+meta if meta else lv,14,ac,limit=213,part='.facts')
        first,_,last=name.rpartition(' ')
        tx(30,161 if first else 137,last,58,fg,B+'_Italic',limit=214,part='h2',case='uppercase')
        if first:tx(32,115,first,37,fg,B+'_Italic',limit=211,part='h2',case='uppercase')
    else:
        parts.box('.banner',0,44,640,76,lambda:box(0,44,640,76,panel),panel)
        # The side panel stretches along with the stats.
        parts.box('.panel',0,120,199,H-172,lambda:box(0,120,199,612,'#0b2337'),'#0b2337')
        tx(23,82,name,35,fg,M,limit=486,part='h2',case='uppercase')
        parts.box('.level',536,66,86,32)
        tx(612,82,lv,19,fg,M,'rm',80,'.level')
        if parts.box('.icon',12,133,175,221,lambda:bracket(12,133,175,221)):pic(fig,14,135,174,218)
    def section(x,y,w,title,no):
        if cover:
            parts.box('h3',x,y,w,30,lambda:box(x,y,w,30,paper),paper)
            tx(x+40,y+15,title,18,ink,B,limit=w-48,part='h3');tx(x+8,y+15,no,16,red,B,limit=28,part='h3')
            return
        parts.box('h3',x,y,w,30,lambda:box(x,y+29,w,1,rule),bottom=(1,rule))
        dx=inset('h3')
        if pop:tx(x+dx,y+15,'TRACK '+no+'  /  '+title,14,ac,M,limit=w-3-2*dx,part='h3')
        else:tx(x+dx,y+14,no+'  //  '+title,15,ac,limit=w-2*dx,part='h3')
    def metric(x,y,w,h,k,v,large=False):
        def plate():
            if pop:box(x,y,w,h,panel,10)
            elif night:box(x,y,w,h,panel);box(x,y,2,h,ac)
            else:box(x,y+h-1,w,1,rule)
        parts.box('.stat',x,y,w,h,plate,None if cover else panel,10 if pop else 0,left=(2,ac) if night else None,bottom=(1,rule) if cover else None)
        if large:
            tx(x+11,y+16,k,13,muted,M,limit=w-17,part='.stat .name',case='uppercase')
            tx(x+11,y+h-21,v,24 if night else 30,fg,M if night else B,limit=w-17,part='.stat .value')
        else:
            tx(x+9,y+h/2,k,14,muted,M,limit=w-83,part='.stat .name')
            tx(x+w-10,y+h/2,v,18 if night else 22,fg,M if night else B,'rm',72,'.stat .value')
    if cover:
        x=L+20;w=620-x
        section(x,230,w,'ATTRIBUTES','01')
        for q,(k,v) in enumerate(stats):
            cw=(w+8)//3
            metric(x+q%3*cw,271+q//3*72,cw-8,65,k,v,True)
        section(x,566+shift,w,'SKILL LEVELS','02')
        for q,(k,v) in enumerate(skills):
            xx=x+q%3*cw;yy=608+shift+q//3*60
            parts.box('.skill',xx,yy,cw-8,52,lambda:box(xx,yy,cw-8,52,panel),panel)
            tx(xx+9,yy+26,k,14,fg,F,limit=cw-64,part='.skill .name')
            tx(xx+cw-21,yy+26,v,22,ac,M,'rm',44,'.skill .value')
    elif pop:
        section(20,230,339,'ATTRIBUTES','01');section(380,230,240,'SKILL LEVELS','02')
        for q,(k,v) in enumerate(stats):metric(20,269+q*39,339,34,k,v)
        parts.rule(369,230,1,500+shift,rule)
        for q,(k,v) in enumerate(skills):
            yy=269+q*79
            parts.box('.skill',380,yy,240,69,lambda:box(380,yy,240,69,panel,10),panel,10)
            tx(392,yy+21,k,15,fg,F,limit=165,part='.skill .name');tx(607,yy+21,v,21,ac,M,'rm',44,'.skill .value')
            count=min(24,int(v)) if v.isdecimal() else 0
            step=min(18,214//max(1,count))
            lit=parts.tone('.steps',ac) if count else None
            if lit:
                parts.mark('.steps',393,yy+43,count*step-4,11)
                for r in range(count):box(393+r*step,yy+43,step-4,11,lit,5)
    else:
        for q,(k,v) in enumerate(skills):
            yy=405+q*53
            parts.box('.skill',23,yy,160,53,lambda:box(23,yy,160,1,rule),top=(1,rule))
            dx=6*parts.own('.skill',BOX)
            tx(24+dx,yy+26,k,13,fg,F,limit=127-dx,part='.skill .name')
            tx(181-dx,yy+26,v,21,ac,M,'rm',34,'.skill .value')
        section(218,137,402,'BASE STATS','01')
        for q,(k,v) in enumerate(stats[:4]):metric(218+q%2*205,177+q//2*77,197,70,k,v,True)
        section(218,337,402,'ADVANCED STATS','02')
        for q,(k,v) in enumerate(stats[4:]):metric(218,378+q*45,402,40,k,v)
        parts.box('h3',16,367,174,30)
        tx(103,382,'SKILL LEVELS',16,ac,M,'mm',166,'h3')
    parts.rule(L,H-41,W-L,1,rule)
    parts.box('.button',L+12,H-34,110,28)
    tx(L+21,H-20,'DETAILS  +',14,ac,limit=94,part='.button')
    if night:tx(315,H-20,meta,13,muted,M,'mm',260,'.facts')
    parts.box('.button',472,H-34,154,28)
    tx(618,H-20,'‹  BACK TO BUILD',14,ac,M,'rm',140,'.button')
    parts.front('',0,0,W,H)
    if pop:
        mask=Image.new('L',im.size);ImageDraw.Draw(mask).rounded_rectangle((0,0,1279,H*2-1),40,255);im.putalpha(mask)
    return im,parts

class AgentSheet(ScrollSheet):
    def __init__(self,build):
        super().__init__(build,W,build.ac)
        self.art,_=card(build)
        self.fit()
        self.focus_set()
        self.bind('d',lambda _:build.show('agent_details'))

    def hit(self,e):
        x=e.x/self.scale
        y=e.y/self.scale+self.offset
        if y<44 and x>588:return 'close'
        if y>=self.art.height/2-41:return 'details' if x<190 else 'close' if x>440 else None

    def click(self,e):
        target=self.hit(e)
        if target=='details':self.owner.show('agent_details')
        elif target=='close':self.owner.dismiss()
