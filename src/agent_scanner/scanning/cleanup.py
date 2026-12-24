"""Track screenshots taken during a scan and keep only those needed for review."""
import json

from agent_scanner.paths import EXPORT
from agent_scanner.scanning import performance as perf
from agent_scanner.scanning.export_json import unpack

class Captures:
    def __init__(self):
        self.paths=set()
        self.preview=None

    @perf.timed('Write screenshots')
    def save(self,image,path):
        image.save(path,compress_level=1)
        self.paths.add(path)
        if self.preview:
            small=image.copy()
            small.thumbnail((540,420))
            self.preview(path.stem,small)

    def finish(self,out,expected,count,source=None):
        saved=unpack(json.loads((source or out/EXPORT).read_text(encoding='utf-8-sig')))
        if saved!=expected or len(saved['characters'])!=count:
            raise RuntimeError('Export verification failed. Screenshots retained.')
        def flagged(item):
            return item.get('status') in ('review','unconfirmed') or bool(item.get('unread_fields'))

        conflicts={name for name,item in saved.get('disc_sets',{}).items() if flagged(item)}
        keep=set()
        for i,(name,char) in enumerate(saved['characters'].items(),1):
            folder=out/str(i)
            if not folder.exists():continue
            related=set()
            if flagged(char):
                related.add(folder/'details.png')
                if folder/'potential-vision.png' in self.paths:related.add(folder/'potential-vision.png')
                related.update(p for p in self.paths if p.parent==folder and p.match('stats-*.png'))
            for slot,item in char.get('equipment',{}).items():
                if flagged(item) or (slot!='engine' and item.get('name') in conflicts):
                    crop=folder/(slot+'.png')
                    # A popup that never opened has no crop. Keep the wheel instead.
                    related.add(crop if crop in self.paths and crop.is_file() else folder/'details.png')
            if related:
                print('Review',name,'in folder',i,', '.join(sorted(p.name for p in related)))
                keep.update(related)
        removed=0
        for path in self.paths - keep:
            if path.parent.parent!=out or path.parent.is_symlink() or getattr(path.parent,'is_junction',lambda:False)():
                continue
            try:
                path.unlink()
                removed+=1
            except FileNotFoundError:
                pass
            except OSError as exc:
                print('Could not remove screenshot:',exc)
        for folder in {p.parent for p in self.paths if p.parent.parent==out}:
            try:
                if not folder.is_symlink() and not getattr(folder,'is_junction',lambda:False)():
                    folder.rmdir()
            except OSError:
                pass  # Never remove other files in a nonempty folder.
        print('Removed',removed,'temporary screenshots.')
