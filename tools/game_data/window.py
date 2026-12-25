"""The Add game data window. Wiki and Git work runs on a worker thread and reports through a queue."""
import queue
import threading
import tkinter as tk
import webbrowser
from io import BytesIO
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageOps, ImageTk

from game_data import publish, store, wiki

BACK, PANEL, INK, MUTED, ACCENT, WARN = '#10191c', '#15272c', '#eaf6f6', '#9abcbc', '#78ffdf', '#ffc677'
KINDS = {'agent': 'Agents', 'engine': 'W-Engines', 'disc': 'Drive Discs'}
ONE = {'agent': 'agent', 'engine': 'W-Engine', 'disc': 'Drive Disc set'}
HINTS = {
    'agent': 'The first name must match HoYoLAB exactly, or the app will not find the artwork. The wiki sometimes shortens it.',
    'engine': 'Write each scaling value as its five star levels, such as 10/12/14/16/18%. Use ? for one you do not know.',
    'disc': 'Write the effects as they appear in the game.',
}

class Window:
    def __init__(self, root):
        self.root = root
        root.title('Add game data')
        root.geometry('1080x760')
        root.minsize(900, 720)
        root.configure(bg=BACK)
        self.events = queue.Queue()
        self.busy = False
        self.rows = {}
        self.found = {}
        self.outfits = []
        self.item = None
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=INK, rowheight=24,
                        bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL)
        style.map('Treeview', background=[('selected', '#27665e')], foreground=[('selected', 'white')])
        style.configure('TCombobox', fieldbackground=PANEL, background='#26434b', foreground=INK, arrowcolor=INK,
                        bordercolor='#26434b', lightcolor=PANEL, darkcolor=PANEL)
        style.map('TCombobox', fieldbackground=[('readonly', PANEL)], foreground=[('readonly', INK)])

        top = tk.Frame(root, bg=BACK)
        top.pack(fill='x', padx=18, pady=(14, 8))
        self.label(top, 'Add game data', INK, 16, bold=True).pack(side='left')
        self.refresh = self.button(top, 'Check the wiki again', self.search)
        self.refresh.pack(side='right')

        # Packed before the body, so a short window never hides it.
        foot = tk.Frame(root, bg=PANEL)
        foot.pack(side='bottom', fill='x')
        self.send = self.button(foot, 'Publish…', self.plan, main=True)
        self.send.pack(side='right', padx=18, pady=12)
        self.waiting = self.label(foot, '', MUTED)
        self.waiting.configure(bg=PANEL, justify='left', anchor='w')
        self.waiting.pack(side='left', fill='x', expand=True, padx=18, pady=12)
        self.status = self.label(root, '', ACCENT)
        self.status.configure(anchor='w')
        self.status.pack(side='bottom', fill='x', padx=18, pady=8)
        for label in (self.waiting, self.status):
            label.bind('<Configure>', lambda e: e.widget.configure(wraplength=e.width - 4))

        body = tk.Frame(root, bg=BACK)
        body.pack(fill='both', expand=True, padx=18)
        left = tk.Frame(body, bg=BACK, width=310)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        self.query = tk.StringVar()
        self.label(left, 'Filter by name', MUTED).pack(anchor='w')
        self.entry(left, self.query).pack(fill='x', pady=(2, 8))
        self.query.trace_add('write', lambda *_: self.fill())
        self.tree = ttk.Treeview(left, show='tree', selectmode='browse')
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', self.pick)
        self.form = tk.Frame(body, bg=BACK)
        self.form.pack(side='left', fill='both', expand=True, padx=(18, 0))
        self.welcome()
        self.fill()
        self.pending()
        self.poll()
        self.search()

    # Small widget helpers

    def label(self, parent, text, color=INK, size=10, bold=False):
        return tk.Label(parent, text=text, bg=BACK, fg=color, font=('Segoe UI', size, 'bold' if bold else 'normal'))

    def button(self, parent, text, command, main=False):
        return tk.Button(parent, text=text, command=command, bd=0, padx=14, pady=6, font=('Segoe UI', 10), cursor='hand2',
                         bg=ACCENT if main else '#26434b', fg='#10191c' if main else INK,
                         activebackground='#a5ffe9' if main else '#33606b', activeforeground='#10191c' if main else INK,
                         disabledforeground='#5d7c7c')

    def entry(self, parent, variable):
        return tk.Entry(parent, textvariable=variable, bg=PANEL, fg=INK, insertbackground=INK, bd=0, font=('Segoe UI', 11),
                        disabledbackground=BACK, disabledforeground=MUTED, highlightthickness=1,
                        highlightbackground='#26434b', highlightcolor=ACCENT)

    # Work in the background

    def run(self, text, work, done):
        """Run work() on a thread, then done(result) here. One job at a time."""
        if self.busy:
            return
        self.busy = True
        self.tell(text)
        self.enable()
        def job():
            try:
                self.events.put((done, work()))
            except Exception as error:
                self.events.put((None, error))
        threading.Thread(target=job, daemon=True).start()

    def poll(self):
        # Scheduled first, so an error in one step cannot stop later ones from reporting.
        self.root.after(80, self.poll)
        while not self.events.empty():
            done, value = self.events.get()
            if done == 'say':
                self.tell(value)
                continue
            self.busy = False
            if done:
                self.tell('')
                done(value)
            else:
                text = str(value) or type(value).__name__
                if isinstance(value, OSError):
                    text = 'Could not connect. Check your internet connection and try again.\n' + text
                self.tell(text.splitlines()[0], WARN)
                messagebox.showerror('Add game data', text[:1200], parent=self.root)
            self.enable()

    def tell(self, text, color=ACCENT):
        self.status.configure(text=text, fg=color)

    def enable(self):
        state = 'disabled' if self.busy else 'normal'
        for button in (self.refresh, self.send, *getattr(self, 'actions', ())):
            if button.winfo_exists():
                button.configure(state=state)

    # The list

    def search(self):
        def work():
            return {kind: wiki.new_items(kind, store.known(kind), store.slug) for kind in KINDS}, wiki.skins()
        def done(result):
            found, self.outfits = result
            self.found = found
            self.fill()
            count = sum(map(len, found.values())) + sum(map(len, self.new_skins().values()))
            self.tell(f'{count} item{"" if count == 1 else "s"} on the wiki {"is" if count == 1 else "are"} not in the app yet.'
                      if count else 'The app has everything the wiki lists.')
        self.run('Checking the wiki for new items…', work, done)

    def new_skins(self):
        """{agent key: [skins]} on the wiki but not in the app, for agents the app has."""
        keys, saved, result = store.agent_keys(), store.load(store.SKINS), {}
        for full, name, _ in self.outfits:
            key = keys.get(store.slug(full))
            if key and store.slug(name) not in map(store.slug, saved.get(key, ())):
                result.setdefault(key, []).append(name)
        return result

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        wanted = store.slug(self.query.get())
        fresh = self.tree.insert('', 'end', text='New on the wiki', open=True)
        for kind in KINDS:
            for fields, files, upcoming in self.found.get(kind, ()):
                if wanted in store.slug(fields['name'] + fields.get('full', '')):
                    row = self.tree.insert(fresh, 'end', text=f'{fields["name"]}  ·  {ONE[kind]}{", upcoming" if upcoming else ""}')
                    self.rows[row] = (kind, fields, files, False)
        if not self.tree.get_children(fresh):
            self.tree.insert(fresh, 'end', text='Nothing new')
        skins = {key: names for key, names in self.new_skins().items() if wanted in store.slug(store.ck.display(key) + ''.join(names))}
        if skins:
            group = self.tree.insert('', 'end', text=f'New skins on the wiki ({sum(map(len, skins.values()))})', open=True)
            for key, names in sorted(skins.items()):
                row = self.tree.insert(group, 'end', text=f'{store.ck.display(key)}  ·  {", ".join(names)}')
                self.rows[row] = ('agent', store.ck.display(key), {'skins': True}, True)
        blank = self.tree.insert('', 'end', text='Add by hand', open=True)
        for kind in KINDS:
            self.rows[self.tree.insert(blank, 'end', text=f'New {ONE[kind]}')] = (kind, {}, {}, False)
        for kind, title in KINDS.items():
            names = ([store.ck.display(k) for k in store.ck.KNOWN | {d.name for d in store.AGENTS.iterdir()}] if kind == 'agent'
                     else store.load(store.ENGINES if kind == 'engine' else store.DISCS))
            names = sorted((n for n in names if wanted in store.slug(n)), key=str.casefold)
            group = self.tree.insert('', 'end', text=f'{title} in the app ({len(names)})', open=bool(wanted) and len(names) < 30)
            for name in names:
                self.rows[self.tree.insert(group, 'end', text=name)] = (kind, name, {}, True)

    def pick(self, _):
        chosen = self.tree.selection()
        if not chosen or chosen[0] not in self.rows:
            return
        if self.busy:
            return self.tell('Wait for the current step to finish.', WARN)
        kind, fields, files, existing = self.rows[chosen[0]]
        if existing:
            fields = store.saved(kind, fields)
        if not self.discard():
            return
        self.edit(kind, fields, existing)
        if files:
            self.download({} if existing else files)

    def discard(self):
        return not self.item or self.state() == self.item['start'] or messagebox.askyesno(
            'Unsaved changes', 'Leave this item without saving it?', parent=self.root)

    # The form

    def clear(self):
        for child in self.form.winfo_children():
            child.destroy()
        self.actions = []

    def welcome(self):
        self.clear()
        self.item = None
        self.label(self.form, 'Pick an item from the list', INK, 14, bold=True).pack(anchor='w', pady=(20, 8))
        for line in ('1.  Choose something under New on the wiki. Its details and pictures fill in for you.',
                     '2.  Check them, then click Save to app.',
                     '3.  When everything is in, click Publish to send it to GitHub.'):
            self.label(self.form, line, MUTED, 11).pack(anchor='w', pady=3)

    def edit(self, kind, fields, existing):
        self.clear()
        self.item = {'kind': kind, 'existing': existing, 'values': {}, 'pictures': {}, 'tiles': {}, 'skins': []}
        head = tk.Frame(self.form, bg=BACK)
        head.pack(fill='x')
        self.label(head, ('Edit ' if existing else 'New ') + ONE[kind], INK, 14, bold=True).pack(side='left')
        save = self.button(head, 'Save to app', self.save, main=True)
        save.pack(side='right')
        look = self.button(head, 'Fill in from the wiki', self.look_up)
        look.pack(side='right', padx=8)
        self.actions = [save, look]
        hint = self.label(self.form, HINTS[kind], MUTED)
        hint.configure(justify='left', anchor='w')
        hint.bind('<Configure>', lambda e: hint.configure(wraplength=e.width - 4))
        hint.pack(fill='x', pady=(6, 10))
        art = tk.Frame(self.form, bg=BACK)
        art.pack(side='bottom', fill='x', pady=(12, 0))
        grid = tk.Frame(self.form, bg=BACK)
        grid.pack(fill='both', expand=True)
        grid.columnconfigure(1, weight=1)
        for row, (label, key, _) in enumerate(store.FIELDS[kind]):
            self.label(grid, label, MUTED).grid(row=row, column=0, sticky='nw', padx=(0, 14), pady=6)
            if key in ('effect', '2_piece', '4_piece'):
                box = tk.Text(grid, height=2 if key == '2_piece' else 6, width=20, wrap='word', undo=True, bg=PANEL, fg=INK, insertbackground=INK,
                              bd=0, padx=8, pady=6, font=('Segoe UI', 11), highlightthickness=1, highlightbackground='#26434b', highlightcolor=ACCENT)
                box.grid(row=row, column=1, sticky='nsew', pady=4)
                if key != '2_piece':
                    grid.rowconfigure(row, weight=1)
                self.item['values'][key] = box
                continue
            value = tk.StringVar()
            choices = {'rank': store.RANKS, 'specialty': store.SPECIALTIES}.get(key)
            field = ttk.Combobox(grid, textvariable=value, values=choices, state='readonly') if choices else self.entry(grid, value)
            if existing and key == 'name':
                field.configure(state='disabled')
            field.grid(row=row, column=1, sticky='ew', pady=4, ipady=3)
            self.item['values'][key] = value
        for column, (label, key, needed, _) in enumerate(store.PICTURES[kind]):
            tile = tk.Frame(art, bg=BACK)
            tile.grid(row=0, column=column, padx=(0, 14), sticky='n')
            self.label(tile, label + ('' if needed else ' (optional)'), MUTED).pack(anchor='w')
            holder = tk.Frame(tile, bg=PANEL, width=150, height=120)
            holder.pack(pady=4)
            holder.pack_propagate(False)
            view = tk.Label(holder, bg=PANEL, fg=MUTED, text='No picture')
            view.pack(fill='both', expand=True)
            choose = self.button(tile, 'Choose…', lambda k=key: self.choose(k))
            choose.pack(anchor='w')
            self.actions.append(choose)
            self.item['tiles'][key] = view
        if kind == 'agent':
            self.skin_section(grid, len(store.FIELDS[kind]))
        self.put(fields)
        if existing:
            paths = store.targets(kind, store.saved(kind, fields['name']))
            for key, path in paths.items():
                if path.is_file():
                    self.show(key, path)
            if kind == 'agent':
                for name, path in store.skins(store.ck.key(fields['name'])).items():
                    self.skin(name, path)
        self.item['start'] = self.state()

    # An agent's skins

    def skin_section(self, grid, row):
        grid.rowconfigure(row, weight=1)
        box = tk.Frame(grid, bg=BACK)
        box.grid(row=row, column=0, columnspan=2, sticky='nsew', pady=(12, 0))
        bar = tk.Frame(box, bg=BACK)
        bar.pack(fill='x', pady=(0, 6))
        self.label(bar, 'Skins', INK, 12, bold=True).pack(side='left')
        get = self.button(bar, 'Get skins from the wiki', self.wiki_skins)
        get.pack(side='right')
        hand = self.button(bar, 'Add a skin…', self.skin_by_hand)
        hand.pack(side='right', padx=8)
        self.actions += [get, hand]
        # The row of skins scrolls sideways when it is wider than the window.
        self.strip = tk.Canvas(box, bg=BACK, height=182, highlightthickness=0)
        slide = ttk.Scrollbar(box, orient='horizontal', command=self.strip.xview)
        def moved(first, last):
            slide.set(first, last)
            if float(first) > 0 or float(last) < 1:
                slide.pack(fill='x')
            else:
                slide.pack_forget()
        self.strip.configure(xscrollcommand=moved)
        self.strip.pack(fill='x')
        self.shelf = tk.Frame(self.strip, bg=BACK)
        self.strip.create_window(0, 0, window=self.shelf, anchor='nw')
        self.shelf.bind('<Configure>', lambda e: self.strip.configure(scrollregion=(0, 0, e.width, e.height)))
        self.no_skins = self.label(self.shelf, 'No skins saved. The default outfit is the portrait below.', MUTED)
        self.no_skins.pack(anchor='w')

    def skin(self, name, source):
        """Add a skin's tile, or replace the picture on the one it has."""
        key = 'skin:' + name
        if name not in self.item['skins']:
            self.no_skins.pack_forget()
            tile = tk.Frame(self.shelf, bg=BACK)
            tile.pack(side='left', anchor='n', padx=(0, 14))
            title = self.label(tile, name, MUTED)
            title.configure(width=20, anchor='w')
            title.pack(anchor='w')
            holder = tk.Frame(tile, bg=PANEL, width=150, height=116)
            holder.pack(pady=4, anchor='w')
            holder.pack_propagate(False)
            view = tk.Label(holder, bg=PANEL, fg=MUTED, text='No picture')
            view.pack(fill='both', expand=True)
            tools = tk.Frame(tile, bg=BACK)
            tools.pack(anchor='w')
            def remove():
                tile.destroy()
                self.item['skins'].remove(name)
                self.item['pictures'].pop(key, None)
                self.item['pictures'].pop('face:' + name, None)
                self.item['tiles'].pop(key)
                if not self.item['skins']:
                    self.no_skins.pack(anchor='w')
            for text, command in (('Choose…', lambda: self.choose(key)), ('Remove', remove)):
                button = self.button(tools, text, command)
                button.configure(padx=8, pady=3)
                button.pack(side='left', padx=(0, 6))
                self.actions.append(button)
            self.item['skins'].append(name)
            self.item['tiles'][key] = view
        self.show(key, source)
        if isinstance(source, bytes):
            self.item['pictures'][key] = source

    def skin_files(self):
        """Wiki pictures for this agent's skins that are not on the form yet."""
        have = set(map(store.slug, self.item['skins']))
        full = store.slug(self.get('full'))
        found = [(name, file) for agent, name, file in self.outfits if store.slug(agent) == full and store.slug(name) not in have]
        return {**{'skin:' + name: file for name, file in found}, **{'face:' + name: wiki.face(file) for name, file in found}}

    def wiki_skins(self):
        def done(found):
            self.outfits = found
            files = self.skin_files()
            if files:
                self.root.after_idle(self.download, {})
            else:
                self.tell('The wiki has no other skins for this agent.')
        self.run('Checking the wiki for skins…', wiki.skins, done)

    def skin_by_hand(self):
        name = ' '.join((simpledialog.askstring('Add a skin', 'Skin name, as shown on HoYoLAB after the agent’s name:', parent=self.root) or '').split())
        if not name:
            return
        if store.slug(name) in map(store.slug, self.item['skins']):
            return self.tell(f'{name} is already listed.', WARN)
        raw = self.open_picture(lambda data: self.skin(name, data))
        if raw:
            self.tell(f'Added {name}. Click Save to app to keep it.')

    def put(self, fields):
        for key, value in self.item['values'].items():
            if key not in fields or (key == 'name' and self.item['existing'] and self.get(key)):
                continue
            if isinstance(value, tk.Text):
                value.delete('1.0', 'end')
                value.insert('1.0', fields[key])
            else:
                value.set(fields[key])

    def get(self, key):
        value = self.item['values'][key]
        return (value.get('1.0', 'end') if isinstance(value, tk.Text) else value.get()).strip()

    def state(self):
        return {key: self.get(key) for key in self.item['values']}, dict(self.item['pictures']), list(self.item['skins'])

    def show(self, key, source):
        """Preview a file, or raw image bytes."""
        view = self.item['tiles'][key]
        with Image.open(BytesIO(source) if isinstance(source, bytes) else source) as im:
            im = ImageOps.exif_transpose(im).convert('RGBA')
        im.thumbnail((144, 114), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(im, master=self.root)
        view.configure(image=photo, text='')
        view.image = photo

    def choose(self, key):
        raw = self.open_picture(lambda data: self.show(key, data))
        if raw:
            self.item['pictures'][key] = raw
            # The wiki's face picture would not match a portrait chosen by hand.
            if key.startswith('skin:'):
                self.item['pictures'].pop('face:' + key[5:], None)

    def open_picture(self, show):
        """Ask for a picture file and preview it. Returns its bytes, or None."""
        path = filedialog.askopenfilename(parent=self.root, title='Choose a picture',
                                          filetypes=[('Pictures', '*.png *.webp *.jpg *.jpeg *.bmp'), ('All files', '*.*')])
        if path:
            try:
                raw = Path(path).read_bytes()
                show(raw)
                return raw
            except (OSError, ValueError, Image.DecompressionBombError):
                messagebox.showerror('Add game data', 'This picture could not be read. Try a PNG, WebP or JPG file.', parent=self.root)

    def download(self, files):
        if self.item['kind'] == 'agent':
            files = {**files, **self.skin_files()}
        def done(raw):
            for key, data in raw.items():
                try:
                    if key.startswith('face:'):
                        self.item['pictures'][key] = data
                        continue
                    if key.startswith('skin:'):
                        self.skin(key[5:], data)
                        continue
                    self.show(key, data)
                except (OSError, ValueError, Image.DecompressionBombError):
                    continue
                self.item['pictures'][key] = data
            blank = [label for label, key, _ in store.FIELDS[self.item['kind']] if not self.get(key)]
            blank += [label for label, key, _, _ in store.PICTURES[self.item['kind']]
                      if key not in self.item['pictures'] and not self.item['tiles'][key].cget('image')]
            blank += [f'{key[5:]} (skin picture)' for key in files if key.startswith('skin:') and key not in raw]
            if blank:
                self.tell('The wiki does not have these yet: ' + ', '.join(blank) + '.', WARN)
            else:
                self.tell('Filled in from the wiki. Check it, then click Save to app.')
        self.run('Downloading pictures…', lambda: wiki.pictures(files), done)

    def look_up(self):
        kind = self.item['kind']
        name = self.get('full') if kind == 'agent' and self.get('full') else self.get('name')
        if not name:
            return self.tell('Type a name first.', WARN)
        if self.item['existing'] and not messagebox.askyesno('Fill in from the wiki',
                f'Replace the details shown for {name} with the wiki’s? Nothing is saved until you click Save to app.', parent=self.root):
            return
        def done(found):
            self.put(found[0])
            # Let this job finish before starting the next one.
            self.root.after_idle(self.download, found[1])
        self.run(f'Looking up {name}…', lambda: wiki.look_up(kind, name), done)

    def save(self):
        kind = self.item['kind']
        fields, pictures, skins = self.state()
        try:
            if not self.item['existing'] and store.slug(store.ck.key(fields['name']) if kind == 'agent' else fields['name']) in store.known(kind):
                if not messagebox.askyesno('Already in the app', f'{fields["name"]} is already in the app. Replace it?', parent=self.root):
                    return
            name = store.add(kind, fields, pictures, skins)
        except (ValueError, OSError) as error:
            self.tell(str(error), WARN)
            return messagebox.showwarning('Check this item', str(error), parent=self.root)
        for group in self.found:
            if group == kind:
                self.found[group] = [i for i in self.found[group] if store.slug(i[0]['name']) != store.slug(name)
                                     and (kind != 'agent' or store.slug(i[0]['full']) != store.slug(fields['full']))]
        self.welcome()
        self.fill()
        self.pending()
        self.tell(f'Saved {name}. Add another, or click Publish.')

    # Publishing

    def pending(self):
        try:
            lines = [line.replace('**', '')[2:] for line in publish.summary(publish.pending())]
        except (ValueError, OSError, KeyError) as error:
            lines = ['Git is not available: ' + str(error)]
        self.waiting.configure(text='Ready to publish\n' + '\n'.join(lines) if lines else 'Nothing waiting to be published.')

    def plan(self):
        if self.item and not self.discard():
            return
        self.run('Checking GitHub…', publish.plan, self.confirm)

    def confirm(self, todo):
        self.pending()
        if not todo['lines'] and not todo['unpushed']:
            return self.tell('There is nothing new to publish.')
        text = '\n'.join(line.replace('**', '')[2:] for line in todo['lines']) or 'Changes you already committed.'
        text += f'\n\nVersion: {todo["version"]}' + (' (new)' if todo['bump'] and todo['lines'] else '') + f'\nBranch: {todo["target"]}'
        if todo['unpushed'] and todo['lines']:
            text += '\n\nThis branch also has earlier commits that are not on GitHub yet. They will be pushed too.'
        text += '\n\nThis commits the game data, adds it to the changelog and pushes the branch to GitHub. Nothing reaches users until you merge it and publish a release.'
        if not messagebox.askokcancel('Publish to GitHub?', text, parent=self.root):
            return self.tell('Not published.')
        self.root.after_idle(self.push, todo)

    def push(self, todo):
        def done(link):
            self.pending()
            self.tell(f'Pushed to {todo["target"]}. Create the pull request in your browser, merge it, then run Publish release.')
            if link:
                webbrowser.open(link)
        self.run('Publishing…', lambda: publish.publish(todo, lambda text: self.events.put(('say', text))), done)

def main():
    root = tk.Tk()
    Window(root)
    root.mainloop()
