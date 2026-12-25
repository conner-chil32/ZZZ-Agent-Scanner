"""Saved scans: how their folders are named, what is inside, and which are the app's own."""
import json
import re
import time
from pathlib import Path

from agent_scanner.paths import EXPORT, OLD_EXPORT, ROOT, SCANS
from agent_scanner.scanning import agent_workflow as w, review

# How folders were named before 0.10.3, such as scan-20261224-155930-t0pex87j.
OLD=re.compile(r'(scan|import)-(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)\d\d(-.*)?')

def title(path):
    """What to call a scan on screen: its folder's name, in the current style."""
    name=Path(path).parent.name
    match=OLD.fullmatch(name)
    return '{}_{}-{}-{}_{}-{}'.format(*match.groups()) if match else name

def new_folder(folder,kind='scan'):
    """Make the folder for a scan, such as scan_2026-12-24_15-59."""
    # Windows does not allow a colon in the time.
    name=time.strftime(kind+'_%Y-%m-%d_%H-%M')
    n=1
    while True:
        path=Path(folder)/(name+(f'_{n}' if n>1 else ''))
        try:path.mkdir()
        except FileExistsError:n+=1
        else:return path

def is_saved(path,folder):
    """Whether a file is one of the app's own scans, rather than a copy from somewhere else."""
    path=Path(path).resolve()
    if path.name not in (EXPORT,OLD_EXPORT):return False
    home=path.parent
    if home.parent in {Path(folder).resolve(),SCANS.resolve()} or home.parent==ROOT and home.name.startswith('scan-'):return True
    # A scan kept elsewhere still has its screenshots beside it. A copy would leave them behind.
    return any(p.is_dir() for pattern in ('review-*','rescan-*') for p in home.glob(pattern))

def contents(path):
    """The agents in a scan and how many items need review. Raises ValueError or OSError if it cannot be read."""
    path=Path(path)
    data=review.File(path).data
    file=path.with_name(path.name+'.review.json')
    notes=json.loads(file.read_text(encoding='utf8')) if file.is_file() else {}
    return list(data['characters']),len(w.review_queue(data,notes))
