"""The CSS that styles are written in: what is supported, and what a stylesheet says about each part of the app.

Everything a style can do is listed in PARTS, PROPERTIES and SETTINGS. The checks in the Style Editor and its
CSS reference are made from the same lists, so they always agree with what the app really draws.
"""
import difflib
import re
from collections import namedtuple
from functools import lru_cache

from PIL import ImageColor

# What can be styled

Part=namedtuple('Part','selector name parent note states')
PARTS=[Part(*p) for p in (
    ('.window','Window','','Everything behind the other parts. Its font and color are used wherever a part has none of its own.',''),
    ('.titlebar','Title bar','.window','The strip along the top, with the close button.',''),
    ('.top','Header','.window','The app name and the page links.',''),
    ('.title','App name','.top','',''),
    ('.title .mark','Mark','.title','Something in front of the app name. Needs content.',''),
    ('.version','Version','.top','Hidden unless you give it display: block.',''),
    ('.nav a','Page link','.top','','on flagged hover'),
    ('.dashboard','Dashboard','.window','Where the portrait, summary and agent list go.',''),
    ('.poster','Portrait','.dashboard','The agent you picked.',''),
    ('.poster .art','Picture','.poster','The box behind the picture, in the sheet layout.',''),
    ('.poster .info','Caption','.poster','The box behind the words.',''),
    ('.poster h2','Agent name','.poster .info','',''),
    ('.poster p','Agent facts','.poster .info','',''),
    ('.bounty','Bounty','.poster','Only in the wanted layout.',''),
    ('.poster .button','Portrait button','.button','Open build and Update.','hover'),
    ('.headline','Summary','.dashboard','How many agents are saved.',''),
    ('.count','Agent count','.headline','',''),
    ('.headline h3','Summary title','.headline','',''),
    ('.headline p','Summary note','.headline','',''),
    ('.roster','Agent list','.dashboard','',''),
    ('.search','Search','.roster','',''),
    ('.column','Column title','.roster','Only in the table layout.',''),
    ('.agent','Agent','.roster','','picked review waiting reading'),
    ('.agent .name','Name','.agent','','picked review waiting reading'),
    ('.agent .number','Number','.agent','Only in the list layout.','picked review waiting reading'),
    ('.agent .status','Status','.agent','Colored by status unless you set a color.','picked review waiting reading'),
    ('.button','Button','.window','Every button without a name of its own.','hover'),
    ('.scan','Scan bar','.window','The bar along the bottom.',''),
    ('.scan p','Scan bar label','.scan','',''),
    ('.start','Start button','.button','Also Pause and Resume.','hover'),
    ('.meter','Progress bar','.scan','Its color is the filled part.',''),
    ('.capture','Screenshot','.dashboard','The latest capture, while scanning.',''),
)]
# Builds and the pictures that Save image makes of them have nearly the same parts: selector, name, parent, note and where it is.
# Their places and sizes are fixed, so only their boxes and text can change.
BUILDS=(('.build','Build','Everything behind a build, and its outline. Its font and color pass down to all the text on it.'),
        ('.share','Saved picture','The pictures that Save image makes. They look like the build, except for what is set here.'))
for _root,_name,_note in BUILDS:
    PARTS.append(Part(_root,_name,'',_note,''))
    PARTS+=[Part(f'{_root} {part}',name,f'{_root} {up}'.strip(),note,'') for part,name,up,note,only in (
        ('.banner','Banner','','The strip of art along the top. A background of your own takes its pattern away.',''),
        ('.label','Style name','.banner','In the corner of the banner. Use content to write something else.',''),
        ('.number','Large number','.banner','Under the style name. On Bounty board pages, the bounty in saved pictures.',''),
        ('.title','Name bar','','Behind the agent name.',''),
        ('h2','Agent name','.title','',''),
        ('.tag','Small tag','.title','Beside the agent name, on some pages.',''),
        ('.portrait','Portrait','','Behind the agent.',''),
        ('.facts','Level and Mindscape','','',''),
        ('.caption','Art caption','','What the portrait shows.','.build'),
        ('h3','Section title','','',''),
        ('.note','Section note','h3','At the end of a section title.',''),
        ('.stat','Stat','','',''),
        ('.stat .name','Name','.stat','',''),
        ('.stat .value','Number','.stat','',''),
        ('.engine','W-Engine','','',''),
        ('.engine .name','Name','.engine','',''),
        ('.engine .note','Note','.engine','Its level, or what it is.',''),
        ('.engine .main','Stats','.engine','','.share'),
        ('.disc','Drive Disc','','',''),
        ('.disc .number','Slot','.disc','','.build'),
        ('.disc .name','Name','.disc','','.share'),
        ('.disc .note','Level','.disc','','.share'),
        ('.disc .main','Main stat','.disc','',''),
        ('.disc .sub','Substat','.disc','','.share'),
        ('.icon','Item picture','','The circle behind a W-Engine or Drive Disc.',''),
        ('.lines','Lines','','What joins the discs to the W-Engine. Only has a color.',''),
        ('.button','Button','','Save image, Update and Change. These always show.','.build'),
        ('.credit','Credit line','','Along the bottom. It always shows.','.share'),
    ) if only in ('',_root)]
# What a build opens, in the same form as PAGES below.
OPENED=(
    ('.detail','Detail views','Everything behind Stats + Skills, a W-Engine or a Drive Disc. Its font and color pass down to the text on it, and follow the build.',(
        ('.bar','Top bar','','The strip along the top. Not on Old game client pages.',''),
        ('.spine','Spine','','Only on Magazine pages.',''),
        ('.banner','Banner','','Behind the name. Not on Old game client pages.',''),
        ('.title','Name plate','','Only on Video shop pages, with an agent’s name on it.',''),
        ('h2','Name','','',''),
        ('.facts','Facts','','Rank, specialty, Mindscape and so on.',''),
        ('.level','Level','','Not on Old game client pages.',''),
        ('.icon','Picture','','Behind the picture of an item or agent.',''),
        ('h3','Section title','','Follows the build.',''),
        ('.note','Note','','Small text.',''),
        ('.stat','Stat','','Follows the build.',''),
        ('.stat .name','Name','.stat','',''),
        ('.stat .value','Number','.stat','',''),
        ('.skill','Skill','','',''),
        ('.skill .name','Name','.skill','',''),
        ('.skill .value','Level','.skill','',''),
        ('.steps','Skill blocks','-','One for each level. Only has a color. Not on every page.',''),
        ('.panel','Panel','','Only on Console, Old game client and Under the stars pages.',''),
        ('.column','Column title','','Only on Old game client pages.',''),
        ('.choice','Choice','','An Overclock level, or a disc in a list. These always show.','on'),
        ('.text','Effect','','What an item or set does.',''),
        ('.mark','Numbers in an effect','-','Only has a color.',''),
        ('.line','Lines','-','Only has a color.',''),
        ('.button','Link','','Details and Back to build. These always show. On Old game client pages they are buttons of the build.',''),
    )),
    ('.picker','Choose art','Behind the pictures to choose from. Its font and color pass down to the text on it, and follow the build.',(
        ('h3','Title','','Follows the build.',''),
        ('.note','Note','','Beside the title, and which page this is.',''),
        ('.card','Picture','','These always show.','on'),
        ('.card .caption','Caption','.card','Behind the name.','on'),
        ('.card .name','Name','.card','','on'),
        ('.card .note','Details','.card','Whether it is owned.','on'),
        ('.button','Button','','Change, Remove and the pages. They follow the build and always show.',''),
    )),
)
# The pages that open in place of the dashboard: selector, name, parent, note and states. What is where stays fixed here too.
PAGES=(
    ('.activity','Activity','Everything behind the page. Its font and color pass down to the text on it.',(
        ('h2','Chart title','','',''),
        ('.time','Scan time','','The large number.',''),
        ('.fact','Number','','What the scan was like: the average, the slowest agent and so on.',''),
        ('.note','Note','','Small text, such as the key of the chart.',''),
        ('.panel','Panel','','The boxes the page is made of.',''),
        ('.column','Column title','','Only on Old game client pages.',''),
        ('.row','Row','','An agent or a step in the chart.','hover'),
        ('.row .name','Name','.row','','hover'),
        ('.row .value','Time','.row','','hover'),
        ('.line','Lines','-','Between the rows. Only has a color.',''),
        ('h3','Log title','','',''),
        ('.log','Log','','Every message from the scan.',''),
        ('.button','Button','.button','Report, Copy, and what the chart shows.','on hover'),
    )),
    ('.import','Import','Everything behind the page. Its font and color pass down to the text on it.',(
        ('.panel','Panel','','The boxes the page is made of.',''),
        ('h3','File title','','',''),
        ('.well','Drop picture','','The box with the arrow. Its color is the arrow’s.',''),
        ('.file','Choose file','.button','','hover'),
        ('.button','Button','.button','Open, and Open scan folder.','hover'),
        ('h2','List title','','',''),
        ('.note','Note','','Small text.',''),
        ('.column','Column title','','Only on Old game client pages.',''),
        ('.row','Scan','','One of your scans.','on'),
        ('.row .name','Name','.row','','on'),
        ('.row .note','Details','.row','How many agents it has and when it was saved.','on'),
        ('.row .flags','Flags','.row','How many agents need review.','on'),
        ('.line','Lines','-','Only has a color.',''),
    )),
    ('.settings','Settings','Everything behind the page. Its font and color pass down to the text on it.',(
        ('h2','Large title','','Only on Magazine and Bounty board pages.',''),
        ('.link','Section link','','Only on Magazine and Bounty board pages.','on'),
        ('h3','Section title','','',''),
        ('.panel','Panel','','The boxes around some sections.',''),
        ('.name','Name of a setting','','',''),
        ('.note','Note','','Small text under a setting.',''),
        ('.switch','Switch','-','Its color is what it has while it is on.',''),
        ('.field','Field','','Your UID, region and threads.',''),
        ('.button','Button','','','hover'),
        ('.line','Lines','-','Between the settings. Only has a color.',''),
    )),
    ('.styles','Styles','Everything behind the page. Its font and color pass down to the text on it.',(
        ('h2','Title','','',''),
        ('.note','Note','','Small text beside the title.',''),
        ('.choice','Style','','A style to choose from.','on'),
        ('.choice .name','Name','.choice','','on'),
        ('.choice .note','Note','.choice','Which one is in use, and which are yours.','on'),
        ('.button','Button','.button','Settings, Import style and Style Editor.','hover'),
    )),
    ('.review','Review','Everything behind the page. Its font and color pass down to the text on it.',(
        ('h2','Large title','','Only on Magazine, Video shop and Bounty board pages.',''),
        ('.panel','Panel','','The boxes the page is made of. Only on Video shop, Console, Bounty board and Under the stars pages.',''),
        ('.column','Column title','','Only on Old game client pages.',''),
        ('.flag','Flag','','Something to check.','on'),
        ('.flag .name','Name','.flag','','on'),
        ('.flag .note','Details','.flag','What was flagged.','on'),
        ('h3','Section title','','',''),
        ('.picture','Screenshot','','The box behind it, and the words when there is none.',''),
        ('.who','Agent and item','','',''),
        ('.problem','Problem','','What went wrong, in large letters.',''),
        ('.note','Note','','Small text.',''),
        ('.name','Name of a value','','','flagged'),
        ('.old','Scanned value','','What the scan read.','flagged'),
        ('.value','Saved value','','Click one to change it.','flagged hover'),
        ('.field','Field','','','flagged'),
        ('.button','Button','','','hover'),
        ('.main','Main button','','Save and next.','hover'),
        ('.line','Lines','-','Only has a color.',''),
    )),
    ('.dialog','Small windows','Updates, Report a problem, HoYoLAB account, and Sign out and clear data. They share their parts. The font and color of this one pass down to the text on them.',(
        ('h2','Title','','',''),
        ('.name','Text','','What a window says, and the names of its fields.',''),
        ('.note','Note','','Small text.',''),
        ('.check','Option','','Something to tick.',''),
        ('.switch','Tick','-','The box of an option that is on. Only has a color.',''),
        ('.meter','Progress bar','-','Only in Updates. Its color is the filled part.',''),
        ('.field','Field','','Your UID and region, and the text of a report.',''),
        ('.button','Button','','','hover'),
        ('.main','Main button','','Download, Copy, Save and sign in, and Clear selected.','hover'),
    )),
)
for _root,_name,_note,_parts in (*OPENED,*PAGES):
    PARTS.append(Part(_root,_name,'',_note,''))
    # A parent of - is for parts that do not take the color of the text around them.
    PARTS+=[Part(f'{_root} {part}',name,'' if up=='-' else up if up=='.button' else f'{_root} {up}'.strip(),note,states) for part,name,up,note,states in _parts]
PART={p.selector:p for p in PARTS}
# Parts that start with one of these are not on the dashboard.
AREAS=('.build','.share','.detail','.picker','.activity','.import','.settings','.styles','.review','.dialog')
# Made of Tk's own widgets, which only have plain colors and square corners.
FLAT={p for p in PART if p.startswith(('.settings','.review','.dialog'))}|{'.activity .log'}
# On those pages, only boxes, titles, notes and lines can be hidden. The rest is what the page is for.
HIDES={p for p in PART if p.startswith(('.activity ','.import ','.settings ','.styles ','.review ')) and p.split()[-1] in ('h2','h3','.note','.line','.panel','.well','.time','.fact','.column','.flags') and p not in ('.settings .panel','.review .panel','.review .column')}
ALWAYS={p for p in PART if p.startswith(('.activity','.import','.settings','.styles','.review','.dialog'))}-HIDES

def area(part):
    """Which of AREAS a part is in, or '' for the dashboard and what is around it."""
    head=part.split()[0]
    return head if head in AREAS else ''

def within(part):
    """What a part is listed under: its parent, or its page when it takes its look from somewhere else."""
    up=PART[part].parent
    return area(part) if up!=area(part) and area(up or '-')!=area(part) and part!=area(part) else up

# What these look like on the build, they look like here too.
LIKE={'.detail':('h3','.stat','.stat .name','.stat .value','.icon'),'.picker':('h3','.button')}

def twin(part):
    """The part of a build that a part of a saved picture, or of what a build opens, looks like. None if there is none."""
    root,_,name=part.partition(' ')
    found='.build'+part[6:] if root=='.share' else '.build '+name if name in LIKE.get(root,()) else ''
    return found if found in PART else None
STATES={'on':'the page or choice you are on','flagged':'what needs review','picked':'the agent you picked','review':'needs review','waiting':'not scanned yet',
        'reading':'being scanned now','hover':'under the mouse'}

Property=namedtuple('Property','name group value note example')
PROPERTIES=[Property(*p) for p in (
    ('color','Text','color','Text color. Parts inside this one use it too.','color: var(--accent);'),
    ('font-family','Text','font','A font on this PC, or one you added to the style. The first one found is used.','font-family: Barlow Condensed, Impact;'),
    ('font-size','Text','8px to 160px','Long names shrink or are cut short to fit.','font-size: 21px;'),
    ('font-weight','Text','normal | bold | 100 to 900','600 and up is bold.','font-weight: bold;'),
    ('font-style','Text','normal | italic','','font-style: italic;'),
    ('text-transform','Text','none | uppercase | lowercase','','text-transform: uppercase;'),
    ('text-align','Text','left | center | right','For buttons and the app name.','text-align: left;'),
    ('content','Text','"text"','The words of .title and .title .mark, and of .label, .number and .tag on builds.','content: "///";'),
    ('background','Box','color | gradient | picture','Up to 8 layers with commas between them, the top one first. A color can only be last.','background: linear-gradient(150deg, #e7dfcf 50%, #c51c33 50%);'),
    ('background-color','Box','color','Only the color, leaving any picture as it is.','background-color: rgb(0 0 0 / 60%);'),
    ('background-image','Box','gradient | picture','Only the picture, leaving the color as it is.','background-image: url(images/paper.png);'),
    ('border','Box','width style color','Styles: solid, dashed, outset (raised) and inset (sunken).','border: 1px solid var(--line);'),
    ('border-top','Box','width style color','','border-top: 4px solid var(--text);'),
    ('border-right','Box','width style color','','border-right: none;'),
    ('border-bottom','Box','width style color','','border-bottom: 2px solid #70f8eb;'),
    ('border-left','Box','width style color','','border-left: 3px solid red;'),
    ('border-color','Box','color','Recolors the border this part already has.','border-color: var(--accent);'),
    ('border-width','Box','0 to 40px','','border-width: 3px;'),
    ('border-radius','Box','0 to 200px','Round corners.','border-radius: 12px;'),
    ('opacity','Box','0 to 1, or a percentage','How solid the box is. The words on it stay solid.','opacity: 80%;'),
    ('display','Box','block | none','none hides the part. Buttons and fields on other pages always show.','display: none;'),
    ('padding','Space','1 to 4 lengths','Space inside. In order: top, right, bottom, left.','padding: 12px 20px;'),
    ('padding-top','Space','length','','padding-top: 4px;'),
    ('padding-right','Space','length','','padding-right: 4px;'),
    ('padding-bottom','Space','length','','padding-bottom: 4px;'),
    ('padding-left','Space','length','','padding-left: 4px;'),
    ('margin','Space','1 to 4 lengths','For .top and .scan. Keeps their border away from the sides of the window.','margin: 0 20px;'),
    ('gap','Space','1 or 2 lengths','For .dashboard, .roster and .nav a. Rows first, then columns.','gap: 14px 22px;'),
    ('height','Size','length or %','For .top, and for .agent in the list and cards layouts.','height: 64px;'),
    ('transform','Size','rotate(angle)','Turns .title, up to 20 degrees.','transform: rotate(-4deg);'),
    ('grid-template','Layout','"areas" row / columns','For .dashboard. Places poster, headline and roster. A dot is an empty space, and a piece you leave out is not shown.',
        'grid-template:\n    "poster headline" auto\n    "poster roster" 1fr / 30% 1fr;'),
)]
PROPERTY={p.name:p for p in PROPERTIES}

Setting=namedtuple('Setting','name parts choices note')
# Our own properties. CSS starts the names of these with two dashes.
SETTINGS=[Setting(*s) for s in (
    ('--pages',':root',{'cover-story':'Magazine','random-play':'Video shop','night-signal':'Console','olive-drab':'Old game client',
        'wanted':'Bounty board','step-out':'Row of slots','lineup':'Photos on a thread','the-stage':'Under the stars'},
        'How Settings, Review, Activity, Import, builds and saved pictures are laid out. Only works in :root.'),
    ('--contrast',':root',{'auto':'Fix text that cannot be read','exact':'Use my colors as they are'},
        'auto turns text black or white where its own color would disappear. Only works in :root.'),
    ('--layout','.titlebar',{'slashes':'Slashes and a barcode','tape':'A tape and its stripes','pulse':'A heartbeat','plain':'The app name',
        'thread':'A spider on its thread','slats':'Slanted blocks','pegs':'Photos pegged to a thread','pills':'Round buttons'},''),
    ('--layout','.top',{'bar':'Name on the left, links on the right','banner':'Key art behind a sticker','tabs':'A row of tabs','center':'Links in the middle','icons':'Icons in the middle'},''),
    ('--layout','.poster',{'cutout':'Figure over a caption','facts':'Name, figure, then facts','sheet':'Framed picture, then facts','deck':'A wide tape deck',
        'wanted':'Wanted, with a bounty','stage':'Stepping out of the row below','hung':'At the end of the threads','planet':'Standing on a planet, across the whole window'},''),
    ('--layout','.headline',{'count':'How many agents','name':'The agent’s name in 3D','details':'The agent’s name and what is saved'},''),
    ('--layout','.roster',{'list':'Lines','cards':'Cards','shelf':'Tapes on a shelf','table':'A table you can sort',
        'wings':'Wanted posters on both sides','slats':'A row of slots','photos':'Photos on threads','faces':'Round portraits'},'The wings go on both sides of a portrait that is beside them.'),
    ('--columns','.roster','1 to 8','For the list and cards layouts. Leave it out to fit the window.'),
    ('--scanning','.dashboard',{'preview':'Portrait beside the capture','map':'Map, capture and event log','tape':'A turning tape','same':'Same as before the scan'},
        'What takes over while a scan runs.'),
    ('--layout','.scan',{'bar':'Large buttons','fields':'Form fields over a status line',
        'torn':'Torn paper and ink stamps','slots':'A slot for every agent','tags':'Paper tags on a thread','floating':'Round buttons on the page'},''),
    ('--layout','.meter',{'bar':'Solid','stripes':'Striped','blocks':'Blocks','thin':'A thin line'},''),
    ('--pattern','.window',{'none':'None','grid':'Grid lines','dots':'Dotted lines','threads':'Threads across the page','scene':'Where the agent is from','space':'Stars and a planet'},
        'Grids and lines are only on the dashboard. A scene and stars are behind every page, and builds and saved pictures too.'),
    ('--picture-strength','.window','5% to 100%','How much of the background picture shows through the page color.'),
)]

Token=namedtuple('Token','name title note')
TOKENS=[Token(*t) for t in (
    ('--bg','Page','Behind everything'),('--panel','Panels','Lists, fields and cards'),('--text','Text',''),('--quiet','Quiet text','Notes and labels'),
    ('--line','Lines and buttons',''),('--accent','Accent','Links, and whatever is on or picked'),
    ('--good','Saved','Status of a finished agent'),('--warn','Needs review','Flags and errors'),
    ('--edge-light','Light edge','Top and left of raised boxes. Follows --bg if left out.'),('--edge-dark','Dark edge','Bottom and right of raised boxes. Follows --bg if left out.'),
    ('--cover','Cover color','Cover Story pages, builds and saved pictures'),('--block','Dark blocks','Cover Story builds and saved pictures'),('--paper','Paper','Cover Story'),
    ('--deck','Tape deck','Random Play pages, builds and the deck'),('--label','Tape labels','Random Play'),('--first','First stripe','Random Play'),
    ('--second','Second stripe','Random Play'),('--shelf','Shelf','Random Play'),
    ('--stripe','Progress stripes','For the striped progress bar. Uses its background if left out.'),
    ('--lit','Letters','Big letters in 3D'),('--depth','Sides of letters','Big letters in 3D'),
    ('--poster','Poster paper','Wanted'),('--ink','Stamp ink','Wanted'),('--gold','Bounties','Wanted'),('--photo','Photos and tags','The Lineup'),
    ('--chart-waiting','Waiting','Activity chart'),('--chart-capture','Capture','Activity chart'),('--chart-reading','Reading','Activity chart'),
    ('--chart-retries','Retries','Activity chart'),('--chart-other','Other','Activity chart'),
    ('--sky','Top of the sky','Stars and a planet'),('--dusk','Bottom of the sky','Stars and a planet'),('--nebula','Right cloud','Stars and a planet'),('--haze','Left cloud','Stars and a planet'),
    ('--planet','Planet','Stars and a planet'),('--ground','Planet, nearer','Stars and a planet'),('--shade','Planet, nearest','Stars and a planet'),('--rim','Edge and rings','Stars and a planet'),
    ('--glow','Glow','Night Signal builds and saved pictures'),('--screen','Screen','Night Signal builds and saved pictures'),
)]
# The colors of a page, in the order the drawing code takes them.
PALETTE=('--bg','--panel','--text','--quiet','--line','--accent')
VALUES=(
    ('Colors','#c51c33   #fff   #00000080   rgb(197 28 51)   rgb(0 0 0 / 50%)   hsl(352 75% 44%)   red   transparent'),
    ('Mixed colors','color-mix(in srgb, var(--accent) 30%, var(--bg))'),
    ('Your own names','Set --anything: value; in :root, then use var(--anything) anywhere. var(--anything, red) has a fallback.'),
    ('The agent’s colors','var(--agent-light)   var(--agent)   var(--agent-mid)   var(--agent-dark)\nThese change with the agent on screen, to go with where they are from.'),
    ('Gradients','linear-gradient(150deg, #e7dfcf 50%, #c51c33 50% 66%, black 66%)\nradial-gradient(#fff, #888)\nrepeating-linear-gradient(90deg, #fff 0 2px, transparent 2px 12px)'),
    ('Pictures','url(images/paper.png) center / cover\nPositions: left, center, right, top, bottom or a percentage.\nSizes: cover, contain, or a width such as 64px. no-repeat stops it repeating.'),
    ('Lengths','12px for most things. 30% and 1fr share out space in grid-template. clamp(236px, 30%, 400px) sets limits.'),
)

# Colors that come from the agent on screen: light, main, mid and dark. theme.follow() changes them.
AGENT=('--agent-light','--agent','--agent-mid','--agent-dark')
agent=dict(zip(AGENT,('#ffd3ec','#ff3dac','#6d0d4c','#22061f')))

# Reading values

class Bad(ValueError):
    """A value that cannot be used, and why."""

def split(text,sep=','):
    """Cut text at a separator, but not inside brackets or quotes. A space means any white space."""
    parts=[];depth=0;quote='';now=''
    for c in text:
        if quote:
            if c==quote:quote=''
        elif c in '"\'':quote=c
        elif c=='(':depth+=1
        elif c==')':depth-=1
        elif not depth and (c.isspace() if sep==' ' else c==sep):
            parts.append(now)
            now=''
            continue
        now+=c
    parts=[p.strip() for p in parts+[now]]
    return [p for p in parts if p] if sep==' ' else parts

def call(text):
    """The name and the inside of something like name(inside)."""
    m=re.fullmatch(r'([a-z-]+)\((.*)\)',text.strip(),re.S|re.I)
    return (m[1].lower(),m[2].strip()) if m else ('','')

def number(text,low=None,high=None):
    if not re.fullmatch(r'[+-]?(\d{1,6}(\.\d{1,6})?|\.\d{1,6})',text.strip()):raise Bad(f'“{text[:30]}” is not a number')
    value=float(text)
    if low is not None:value=max(low,min(high,value))
    return value

def part_of(text,whole):
    """A number, or a percentage of something."""
    text=text.strip()
    return number(text[:-1])/100*whole if text.endswith('%') else number(text)

def px(text,low=0,high=2000):
    text=text.strip().lower()
    if text.endswith('px'):text=text[:-2]
    elif text not in ('0','+0','-0'):raise Bad(f'“{text[:30]}” needs px after the number' if re.fullmatch(r'[\d.]+',text) else f'“{text[:30]}” is not a length. Use px')
    return number(text,low,high)

def degrees(text):
    text=text.strip().lower()
    if text.endswith('deg'):return number(text[:-3])
    if text.endswith('turn'):return number(text[:-4])*360
    if text=='0':return 0
    raise Bad(f'“{text[:30]}” is not an angle. Use deg')

@lru_cache(2000)
def color(text):
    """A color as (red, green, blue, solid), each up to 255."""
    text=text.strip().lower()
    if text=='transparent':return 0,0,0,0
    if re.fullmatch('#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})',text):
        digits=text[1:] if len(text)>5 else ''.join(c*2 for c in text[1:])
        return tuple(int((digits+'ff')[i:i+2],16) for i in (0,2,4,6))
    name,inside=call(text)
    if name in ('rgb','rgba','hsl','hsla'):
        front,_,solid=inside.partition('/')
        parts=split(front) if ',' in front else split(front,' ')
        if len(parts)==4 and not solid:solid=parts.pop()
        if len(parts)!=3:raise Bad(f'{name}() takes three numbers')
        alpha=255 if not solid.strip() else part_of(solid,1)*255
        if name[0]=='r':rgb=[part_of(p,255) for p in parts]
        else:
            import colorsys
            hue=parts[0].removesuffix('deg')
            rgb=[255*v for v in colorsys.hls_to_rgb(number(hue)/360%1,max(0,min(1,number(parts[2].rstrip('%'))/100)),max(0,min(1,number(parts[1].rstrip('%'))/100)))]
        return tuple(round(max(0,min(255,v))) for v in (*rgb,alpha))
    if name=='color-mix':
        parts=split(inside)
        if len(parts)!=3 or not re.fullmatch(r'in\s+\w+',parts[0]):raise Bad('color-mix() looks like color-mix(in srgb, red 30%, blue)')
        colors,shares=[],[]
        for part in parts[1:]:
            m=re.fullmatch(r'(.*?)\s+([\d.]+)%',part,re.S)
            colors.append(color(m[1] if m else part))
            shares.append(number(m[2],0,100)/100 if m else None)
        first=shares[0] if shares[0] is not None else 1-shares[1] if shares[1] is not None else .5
        return tuple(round(a*first+b*(1-first)) for a,b in zip(*colors))
    if re.fullmatch('[a-z]+',text) and text in ImageColor.colormap:return (*ImageColor.getrgb(text)[:3],255)
    raise Bad(f'“{text[:40]}” is not a color')

def hexa(rgba):
    """The color without its transparency, the way Tk takes it."""
    return '#%02x%02x%02x'%tuple(rgba[:3])

# Backgrounds

Gradient=namedtuple('Gradient','kind angle stops repeating')
Picture=namedtuple('Picture','file x y size repeat')
SIDES={'to top':0,'to right':90,'to bottom':180,'to left':270,'to top right':45,'to bottom right':135,'to bottom left':225,'to top left':315}
PLACES={'left':(0,None),'right':(1,None),'top':(None,0),'bottom':(None,1),'center':(None,None)}

def spot(text):
    """Where a color stops in a gradient, as ('%', 0 to 1) or ('px', length)."""
    return ('%',number(text[:-1])/100) if text.endswith('%') else ('px',px(text,-4000,4000))

def gradient(name,inside):
    parts=split(inside)
    repeating=name.startswith('repeating-')
    kind=name.removeprefix('repeating-').removesuffix('-gradient')
    angle=180
    first=' '.join(parts[0].lower().split())
    if kind=='linear':
        if first in SIDES:
            angle=SIDES[first]
            parts=parts[1:]
        elif re.fullmatch(r'[+-]?[\d.]+(deg|turn)',first) or first=='0':
            angle=degrees(first)
            parts=parts[1:]
    elif re.match(r'(circle|ellipse|closest|farthest|at)\b',first):parts=parts[1:]
    if not 2<=len(parts)<=24:raise Bad('A gradient needs between 2 and 24 colors')
    stops=[]
    for part in parts:
        pieces=split(part,' ')
        where=[]
        while len(pieces)>1 and re.fullmatch(r'-?[\d.]+(%|px)|0',pieces[-1]):where.insert(0,spot(pieces.pop()))
        shade=color(' '.join(pieces))
        stops+=[(shade,w) for w in where[:2]] or [(shade,None)]
    return Gradient(kind,angle,tuple(stops),repeating)

def picture(text):
    m=re.match(r'url\(\s*(["\']?)(.*?)\1\s*\)',text,re.I)
    file=m[2].strip()
    if re.match(r'[a-z][\w+.-]*:|//',file,re.I):raise Bad('Styles cannot load anything from the internet. Add the file to the style instead')
    if not re.fullmatch(r'(images/)?[\w][\w .()-]*\.(png|jpe?g|webp)',file,re.I) or '..' in file:raise Bad(f'“{file[:40]}” is not a picture in this style')
    place,_,size=text[m.end():].partition('/')
    repeat=True
    words=split(place,' ')
    sizes=split(size,' ')
    for group in (words,sizes):
        for word in [w for w in group if w in ('repeat','no-repeat')]:
            repeat=word=='repeat'
            group.remove(word)
    x=y=None
    loose=[]
    for word in words:
        if word in PLACES:
            a,b=PLACES[word]
            x,y=a if a is not None else x,b if b is not None else y
            if word=='center':loose.append(.5)
        elif word.endswith('%'):loose.append(number(word[:-1],0,100)/100)
        else:raise Bad(f'“{word[:30]}” does not belong after a picture')
    for value in loose:
        if x is None:x=value
        elif y is None:y=value
    if len(sizes)>2:raise Bad('A picture size is cover, contain or a width')
    wide=sizes[0] if sizes else ''
    wide=wide if wide in ('cover','contain','','auto') else ('%',number(wide[:-1],1,400)/100) if wide.endswith('%') else ('px',px(wide,1,4000))
    return Picture(file if file.lower().startswith('images/') else 'images/'+file,.5 if x is None else x,.5 if y is None else y,wide or 'auto',repeat and wide not in ('cover','contain'))

@lru_cache(1000)
def background(text):
    """(layers from the top down, color or None)."""
    if text.strip().lower()=='none':return (),None
    layers,shade=[],None
    parts=split(text)
    if len(parts)>8:raise Bad('Use 8 layers at most')
    for i,part in enumerate(parts):
        name=call(part)[0]
        if re.match(r'url\(',part,re.I):layers.append(picture(part))
        elif name in ('linear-gradient','radial-gradient','repeating-linear-gradient','repeating-radial-gradient'):layers.append(gradient(name,call(part)[1]))
        else:
            value=color(part)
            if i<len(parts)-1:raise Bad('A plain color can only be the last layer')
            shade=value
    return tuple(layers),shade

# Borders and spacing

Edge=namedtuple('Edge','width style color')
NONE=Edge(0,'none',None)
LINES=('solid','dashed','outset','inset','none')

@lru_cache(500)
def edge(text):
    if text.strip() in ('none','0'):return NONE
    width,style,shade=3,'none',None
    for word in split(text,' '):
        if word.lower() in LINES:style=word.lower()
        elif re.fullmatch(r'[\d.]+(px)?',word):width=px(word,0,40)
        elif word.lower() in ('dotted','double','groove','ridge'):raise Bad(f'{word} borders are not supported. Use solid, dashed, outset or inset')
        else:shade=color(word)
    return Edge(round(width),style,shade) if style!='none' and width else NONE

def four(text,low=0,high=400):
    parts=[px(p,low,high) for p in split(text,' ')]
    if not 1<=len(parts)<=4:raise Bad('Use 1 to 4 lengths')
    top=parts[0]
    right=parts[1] if len(parts)>1 else top
    return top,right,parts[2] if len(parts)>2 else top,parts[3] if len(parts)>3 else right

def choice(*words):
    def read(text):
        text=text.strip().lower()
        if text not in words:raise Bad(f'“{text[:30]}” is not one of '+', '.join(words))
        return text
    return read

def weight(text):
    text=text.strip().lower()
    if text in ('bold','bolder'):return True
    return False if text in ('normal','lighter') else number(text)>=600

def words(text):
    m=re.fullmatch(r'(["\'])(.*)\1',text.strip(),re.S)
    if not m and text.strip().lower() not in ('none','normal'):raise Bad('Put the text in quotes')
    return ''.join(c for c in m[2] if c.isprintable())[:40] if m else ''

def family(text):
    names=tuple(' '.join(n.strip().strip('"\'').split())[:60] for n in split(text))
    if not all(re.fullmatch(r'[\w .&+-]+',n) for n in names):raise Bad('Write font names with commas between them')
    return names

def rotate(text):
    if text.strip().lower()=='none':return 0
    name,inside=call(text)
    if name!='rotate':raise Bad('Only rotate() is supported')
    return max(-20,min(20,degrees(inside)))

def length(text):
    text=text.strip().lower()
    return ('%',number(text[:-1],0,100)/100) if text.endswith('%') else ('px',px(text))

def size(text):
    """One row or column of a grid: ('px', n), ('%', n), ('fr', n), 'auto' or ('clamp', low, size, high)."""
    text=text.strip().lower()
    if text=='auto':return 'auto'
    if text.endswith('fr'):return 'fr',number(text[:-2],.01,100)
    name,inside=call(text)
    if name=='clamp':
        parts=split(inside)
        if len(parts)!=3:raise Bad('clamp() takes a smallest size, a size and a largest size')
        return ('clamp',*(length(p) for p in parts))
    return length(text)

Grid=namedtuple('Grid','areas rows columns')
PIECES=('poster','headline','roster')

@lru_cache(200)
def grid(text):
    """Where each piece goes: areas as {name: (row, column, rows, columns)}, and the sizes."""
    body,slash,columns=text.partition('/')
    lines=[];rows=[]
    for word in split(body,' '):
        if word[0] in '"\'':
            lines.append(word.strip('"\'').split())
            rows.append('auto')
        elif not lines:raise Bad('Start with the areas, in quotes')
        else:rows[len(lines)-1]=size(word)
    if not lines or len(lines)>6:raise Bad('Use 1 to 6 rows of areas, each in quotes')
    wide=len(lines[0])
    if not 1<=wide<=6 or any(len(line)!=wide for line in lines):raise Bad('Every row needs the same number of areas')
    sizes=[size(p) for p in split(columns,' ')] if slash else [('fr',1)]*wide
    if len(sizes)!=wide:raise Bad(f'There are {wide} columns of areas, but {len(sizes)} column sizes')
    areas={}
    for name in dict.fromkeys(n for line in lines for n in line):
        if set(name)=={'.'}:continue
        if name not in PIECES:raise Bad(f'“{name[:30]}” is not a piece. Use poster, headline or roster')
        cells=[(r,c) for r,line in enumerate(lines) for c,n in enumerate(line) if n==name]
        top,left,bottom,right=min(r for r,_ in cells),min(c for _,c in cells),max(r for r,_ in cells),max(c for _,c in cells)
        if len(cells)!=(bottom-top+1)*(right-left+1):raise Bad(f'{name} has to be one rectangle')
        areas[name]=top,left,bottom-top+1,right-left+1
    if 'roster' not in areas:raise Bad('The roster has to be somewhere, so agents can be picked')
    return Grid(areas,tuple(rows),tuple(sizes))

def gaps(text):
    parts=[px(p,0,200) for p in split(text,' ')]
    if not 1<=len(parts)<=2:raise Bad('Use 1 or 2 lengths')
    return parts[0],parts[-1]

def ratio(text):return max(0,min(1,part_of(text,1)))

READERS={'color':color,'font-family':family,'font-size':lambda t:round(px(t,8,160)),'font-weight':weight,'font-style':lambda t:choice('normal','italic')(t)=='italic',
    'text-transform':choice('none','uppercase','lowercase'),'text-align':choice('left','center','right'),'content':words,
    'background':background,'background-color':color,'background-image':lambda t:background(t)[0],
    'border':edge,'border-top':edge,'border-right':edge,'border-bottom':edge,'border-left':edge,'border-color':color,'border-width':lambda t:round(px(t,0,40)),
    'border-radius':lambda t:round(px(t,0,200)),'opacity':ratio,'display':lambda t:choice('block','none')(t)!='none',
    'padding':four,**{'padding-'+s:lambda t:px(t,0,400) for s in ('top','right','bottom','left')},'margin':four,'gap':gaps,
    'height':length,'transform':rotate,'grid-template':grid}
AROUND=('top','right','bottom','left')
INHERITED=('color','font-family','font-weight','font-style','text-transform')

def setting(name,selector):
    """The Setting a property stands for on a part, or None."""
    return next((s for s in SETTINGS if s.name==name and s.parts==selector),None)

def read_setting(s,text):
    text=text.strip().lower()
    if isinstance(s.choices,dict):return choice(*s.choices)(text)
    if s.name=='--columns':return round(number(text,1,8))
    if not text.endswith('%'):raise Bad('Use a percentage')
    return number(text[:-1],5,100)/100

# Stylesheets

Rule=namedtuple('Rule','selectors items line start end')
Item=namedtuple('Item','name value line')
# mode is 'light' for a rule that starts with .light, or else ''.
Target=namedtuple('Target','mode part states')
Problem=namedtuple('Problem','line text')

def target(text):
    """What a selector stands for. Raises Bad if it is nothing in the app."""
    text=' '.join(text.split())
    mode=''
    m=re.match(r'(:root)?\.light(?=\s|$)',text)
    if m:mode,text='light',text[m.end():].strip()
    if not text or text in (':root','html'):return Target(mode,':root',frozenset())
    states=set()
    def take(m):
        # At the start, .review is the page and not a state.
        if not m.start():return m[0]
        states.add(m[1])
        return ''
    plain=re.sub(r'[.:]('+'|'.join(STATES)+r')(?![\w-])',take,text)
    if plain not in PART:
        near=difflib.get_close_matches(plain,PART,1,.5)
        raise Bad(f'“{text[:40]}” is not a part of the app'+(f'. Did you mean {near[0]}?' if near else ''))
    extra=states-set(PART[plain].states.split())
    if extra:raise Bad(f'{plain} has no .{min(extra)} state')
    return Target(mode,plain,frozenset(states))

def scan(text):
    """Every rule of a stylesheet with its place in the text, and what is wrong with its shape."""
    problems=[]
    # Comments become spaces, so places and line numbers stay the same.
    clean=re.sub(r'/\*.*?(\*/|\Z)',lambda m:re.sub(r'[^\n]',' ',m[0]),text,flags=re.S)
    rules=[]
    at=0
    def line(i):return text.count('\n',0,i)+1
    while True:
        opened=clean.find('{',at)
        closed=clean.find('}',at)
        if opened<0:
            rest=clean[at:]
            if closed>=0:problems.append(Problem(line(closed),'There is a } without a { before it.'))
            elif rest.strip():problems.append(Problem(line(at+len(rest)-len(rest.lstrip())),'This text is outside a rule.'))
            break
        if 0<=closed<opened:
            problems.append(Problem(line(closed),'There is a } without a { before it.'))
            break
        head=clean[at:opened]
        start=at+len(head)-len(head.lstrip())
        inner=clean.find('{',opened+1)
        if closed<0 or 0<=inner<closed:
            problems.append(Problem(line(start),'Rules cannot go inside other rules. Start the selector with .light for light mode.' if head.strip().startswith('@') else 'This rule is missing its }.'))
            break
        items=[]
        where=opened+1
        for piece in split(clean[opened+1:closed],';'):
            # split() trims, so find the piece again to know its line.
            if not piece:continue
            where=clean.find(piece,where)
            name,colon,value=piece.partition(':')
            if not colon:problems.append(Problem(line(where),f'“{piece[:40]}” needs a colon after the property.'))
            else:items.append(Item(name.strip() if name.strip().startswith('--') else name.strip().lower(),' '.join(value.split()),line(where)))
            where+=len(piece)
        rules.append(Rule([s for s in split(head) if s],items,line(start),start,closed+1))
        at=closed+1
    return rules,problems

def broken(text):
    """Whether the brackets or quotes do not add up, as happens halfway through typing."""
    return any('}' in p.text or 'outside' in p.text for p in scan(text)[1])

class Look(dict):
    """What a part looks like: its properties, ready to draw with."""
    def __getattr__(self,name):
        return self.get(name.replace('_','-'))

class Sheet:
    """A stylesheet on top of the app's own base rules."""

    def __init__(self,text,base=None):
        self.text=text
        self.rules,self.problems=scan(text)
        self.base=base
        self.entries=[]
        self.looks={}
        # The agent colors that looks were worked out with.
        self.seen=agent
        self.names={}
        for rule in self.rules:
            targets=[]
            for selector in rule.selectors:
                try:targets.append(target(selector))
                except Bad as exc:self.problems.append(Problem(rule.line,str(exc)+'.'))
            self.entries+=[(t,rule) for t in targets]
        for where,rule in self.entries:
            if where.part==':root':
                for item in rule.items:
                    if item.name.startswith('--'):self.names[where.mode,item.name]=item.value
        self.check()

    # Names such as --accent

    def raw(self,name,dark):
        """The text a name stands for, or None."""
        for key in ([] if dark else [('light',name)])+[('',name)]:
            if key in self.names:return self.names[key]
        return self.base.raw(name,dark) if self.base else agent.get(name)

    def fresh(self):
        """Forget every look when the agent's colors have changed."""
        if self.seen is not agent:
            self.seen=agent
            self.looks.clear()

    def fill_in(self,value,dark,depth=0):
        """A value with every var() replaced."""
        while 'var(' in value:
            if depth>12 or len(value)>4000:raise Bad('These names stand for each other in a circle')
            depth+=1
            start=value.rfind('var(')
            level=0
            for end in range(start+3,len(value)):
                level+=(value[end]=='(')-(value[end]==')')
                if not level:break
            else:raise Bad('A var() is missing its )')
            name,comma,spare=value[start+4:end].partition(',')
            name=name.strip()
            found=self.raw(name,dark)
            if found is None and not comma:raise Bad(f'{name[:40]} has no value in :root')
            value=value[:start]+(found if found is not None else spare.strip())+value[end+1:]
        return value

    def token(self,name,dark):
        """A color by name, as #rrggbb. Falls back to the base rules if it cannot be read. None if there is none."""
        self.fresh()
        key=name,dark
        if key not in self.looks:
            try:self.looks[key]=hexa(color(self.fill_in(f'var({name})',dark)))
            except Bad:self.looks[key]=self.base.token(name,dark) if self.base else None
        return self.looks[key]

    def setting(self,selector,name,dark=True):
        if selector!=':root':return self.look(selector,(),dark).get(name)
        try:return read_setting(setting(name,':root'),self.fill_in(f'var({name})',dark))
        except Bad:return None

    # Parts

    def steps(self,part,states,dark):
        """Every item that applies to a part, weakest first."""
        found=[]
        for order,(where,rule) in enumerate(self.entries):
            if where.part==part and where.states<=states and not (where.mode and dark):
                found.append((len(where.states),bool(where.mode),order,rule.items))
        found.sort(key=lambda f:f[:3])
        return [item for f in found for item in f[3]]

    def look(self,part,states=(),dark=True):
        self.fresh()
        key=part,frozenset(states),dark
        if key in self.looks:return self.looks[key]
        # What a build opens takes its font and color, but not what is behind it.
        up=PART[part].parent or ('.build' if part in LIKE else '')
        # The parts of an agent share its state.
        passed=frozenset(s for s in key[1] if up and s in PART[up].states.split())
        inherited=self.look(up,passed,dark) if up else {}
        look=Look({k:inherited[k] for k in INHERITED if k in inherited})
        # A named button is still a button.
        if up=='.button':look=Look(inherited)
        like=twin(part)
        for sheet in ([self.base] if self.base else [])+[self]:
            for item in (sheet.steps(like,key[1],dark) if like else [])+sheet.steps(part,key[1],dark):
                try:self.apply(look,part,item.name,self.fill_in(item.value,dark))
                except Bad:continue
        self.looks[key]=look
        return look

    def apply(self,look,part,name,value):
        s=setting(name,part)
        if s:
            look[name]=read_setting(s,value)
            return
        if name not in READERS:return
        value=READERS[name](value)
        if name=='background':look['layers'],look['fill']=value
        elif name=='background-color':look['fill']=value
        elif name=='background-image':look['layers']=value
        elif name=='border':look.update({'border-'+s:value for s in AROUND})
        elif name in ('border-color','border-width'):
            for s in AROUND:
                old=look.get('border-'+s) or NONE
                if old.width:look['border-'+s]=old._replace(color=value) if name=='border-color' else old._replace(width=value)
        elif name in ('padding','margin'):look.update({f'{name}-{s}':v for s,v in zip(AROUND,value)})
        else:look[name]=value

    # Checks

    def check(self):
        """Try every value, so problems show before anything is drawn."""
        for where,rule in self.entries:
            for item in rule.items:
                text=self.wrong(where,item)
                problem=Problem(item.line,text)
                if text and problem not in self.problems:self.problems.append(problem)
        self.problems.sort(key=lambda p:p.line)

    def wrong(self,where,item):
        name,part=item.name,where.part
        s=setting(name,part)
        if name.startswith('--') and not s:
            if part!=':root':
                known=[x for x in SETTINGS if x.name==name]
                if known:return f'{name} does nothing on {part}. It works on '+', '.join(x.parts for x in known)+'.'
                return f'Set {name[:40]} in :root, so every part can use it.'
            try:
                value=self.fill_in(item.value,not where.mode)
                if name in TOKEN:color(value)
            except Bad as exc:return str(exc)+'.'
            return ''
        if not s and name not in READERS:
            near=difflib.get_close_matches(name,PROPERTY,1,.7)
            return f'{name[:40]} isn’t supported, so it is skipped.'+(f' Did you mean {near[0]}?' if near else '')
        if part==':root' and not s:return f'Put {name} on a part such as .window. :root is for names.'
        value=item.value
        if '!important' in value:return '!important isn’t supported. A later rule wins.'
        try:
            value=self.fill_in(value,not where.mode)
            read_setting(s,value) if s else READERS[name](value)
            if part in ALWAYS and name=='display' and not READERS[name](value):return f'{part} always shows, so display is skipped.'
            if part in FLAT:
                if name in ('border-radius','opacity'):return f'{part} always has square corners and solid colors, so {name} is skipped.'
                if name in ('background','background-image') and background(value)[0]:return f'{part} can only have a plain color behind it.'
        except Bad as exc:return str(exc)+'.'
        return ''

    def files(self):
        """Every picture the stylesheet uses."""
        return set(self.pictures())

    def pictures(self):
        """Each picture's file and the line it is on."""
        found={}
        for where,rule in self.entries:
            for item in rule.items:
                for m in re.finditer(r'url\(\s*["\']?(.*?)["\']?\s*\)',item.value):
                    file=m[1].strip()
                    found.setdefault(file if file.startswith('images/') else 'images/'+file,item.line)
        return found

TOKEN={t.name for t in TOKENS}

# Changing a stylesheet while keeping the rest of what was typed

def find(text,selector):
    """The last rule for exactly this selector, or None."""
    wanted=' '.join(selector.split())
    return next((r for r in reversed(scan(text)[0]) if [' '.join(s.split()) for s in r.selectors]==[wanted]),None)

def get(text,selector,name):
    """The text of a property in a rule, or ''."""
    rule=find(text,selector)
    return next((i.value for i in reversed(rule.items) if i.name==name),'') if rule else ''

def put(text,selector,name,value):
    """Set a property in a rule, adding the rule if there is none. An empty value takes the property out."""
    rule=find(text,selector)
    if not rule:
        if not value:return text
        new=f'{selector} {{\n  {name}: {value};\n}}\n'
        if selector==':root':return new+text
        return text.rstrip()+('\n' if text.strip() else '')+new
    body=text[rule.start:rule.end]
    open_at=body.index('{')+1
    inside=body[open_at:-1]
    # Look for the property outside comments, but cut it from the real text.
    clean=re.sub(r'/\*.*?\*/',lambda m:re.sub(r'[^\n]',' ',m[0]),inside,flags=re.S)
    spots=[m for m in re.finditer(r'(?<![\w-])'+re.escape(name)+r'\s*:[^;]*;?',clean) if not clean[:m.start()].rstrip() or clean[:m.start()].rstrip()[-1]==';']
    if spots:
        m=spots[-1]
        if value:inside=inside[:m.start()]+f'{name}: {value};'+inside[m.end():]
        else:
            start=inside.rfind('\n',0,m.start())
            inside=(inside[:start] if start>=0 and not inside[start:m.start()].strip() else inside[:m.start()])+inside[m.end():]
    elif value:
        inside=inside.rstrip()
        if clean.rstrip() and clean.rstrip()[-1]!=';':inside+=';'
        inside+=f'\n  {name}: {value};\n'
    else:return text
    return text[:rule.start]+body[:open_at]+inside+'}'+text[rule.end:]

def replace_rule(text,selector,new):
    """Put a whole rule in place of the one for a selector, or add it at the end."""
    rule=find(text,selector)
    if rule:return text[:rule.start]+new.strip()+text[rule.end:]
    return text.rstrip()+('\n' if text.strip() else '')+new.strip()+'\n'

def rule_text(text,selector):
    rule=find(text,selector)
    return text[rule.start:rule.end] if rule else f'{selector} {{\n  \n}}'

def selector(part,states=(),light=False):
    """A selector as it is written in a stylesheet."""
    head,_,tail=part.partition(' ')
    names=''.join((':' if s=='hover' else '.')+s for s in states)
    # Agent states sit on the agent: .agent.picked .name
    if tail and PART[part].parent=='.agent':text=head+names+' '+tail
    else:text=part+names
    return ('.light ' if light else '')+text
