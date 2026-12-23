"""The scan on screen: saved agents, scan progress and portraits."""
from agent_scanner.scanning.agent_workflow import review_queue
from agent_scanner.scanning.review import flagged
from agent_scanner.ui import portraits

class Records:
    def __init__(self):
        self.path=None
        # (group, name) -> (record, pending notes, needs review). Groups are characters and disc_sets.
        self.cache={}
        # Progress of each agent in the current scan.
        self.states={}
        self.queue=[]
        self.changed=None
        self.assets=portraits.Store()

    @property
    def names(self):
        return [name for group,name in self.cache if group=='characters']

    def update(self,path,data,notes):
        """Show a saved file, or the latest version of the one already shown."""
        if path!=self.path:
            self.states.clear()
            self.path=path
        self.queue=review_queue(data,notes)
        self.cache={}
        for group in ('characters','disc_sets'):
            for name,record in data.get(group,{}).items():
                flags=notes.get(name,())
                warn=bool(flags) or flagged(record) or any(flagged(v) for v in record.get('equipment',{}).values())
                self.cache[group,name]=(record,flags,warn)
        if self.changed:self.changed()
