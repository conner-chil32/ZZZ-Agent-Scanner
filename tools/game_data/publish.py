"""Commit game data on a branch and push it to GitHub."""
import json
import os
import re
import subprocess
import sys

from game_data import store

REPO = store.REPO
VERSION = 'src/agent_scanner/__init__.py'
NOTES = 'CHANGELOG.md'
ENGINES = 'src/w_engine_lookup.json'
DISCS = 'src/disc_drive_lookup.json'
SKINS = 'src/skin_lookup.json'
# Only these are ever committed. Scans, settings and other edits stay out.
DATA = ('src/agents', 'src/w_engines', 'src/disc_drives', ENGINES, DISCS, SKINS)
LABELS = {'agent': 'agents', 'engine': 'W-Engines', 'disc': 'Drive Discs', 'skin': 'skins'}

def git(*args, ok=(0,)):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0')
    done = subprocess.run(['git', *args], cwd=REPO, env=env, capture_output=True, text=True, encoding='utf8', errors='replace',
                          stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
    if done.returncode not in ok:
        raise ValueError((done.stderr or done.stdout).strip() or f'git {args[0]} failed')
    return done.stdout

def succeeds(*args):
    try:
        git(*args)
        return True
    except ValueError:
        return False

def pending():
    """{kind: {'new': [...], 'updated': [...]}} for game data that is not committed yet."""
    result = {kind: {'new': [], 'updated': []} for kind in LABELS}
    changed = [entry[3:] for entry in git('status', '--porcelain', '-z', '-uall', '--no-renames', '--', *DATA).split('\0') if entry]
    if not changed:
        return result
    before = set(git('ls-tree', '--name-only', 'HEAD', 'src/agents/', '-z').split('\0'))
    for key in sorted({path.split('/')[2] for path in changed
                       if path.startswith('src/agents/') and not path.split('/')[-1].startswith('Skin_')}):
        result['agent']['updated' if 'src/agents/' + key in before else 'new'].append(store.ck.display(key))
    for kind, path in (('engine', ENGINES), ('disc', DISCS)):
        old, new = json.loads(git('show', 'HEAD:' + path)), store.load(REPO / path)
        for name, record in new.items():
            pictures = [record.get('icon'), *record.get('ranks', {}).values()]
            if name not in old:
                result[kind]['new'].append(name)
            elif record != old[name] or any('src/' + str(p) in changed for p in pictures):
                result[kind]['updated'].append(name)
        result[kind]['updated'] += [name + ' (removed)' for name in old if name not in new]
    old, new = json.loads(git('show', 'HEAD:' + SKINS)), store.load(REPO / SKINS)
    for key in {**old, **new}:
        label, before, after = store.ck.display(key), old.get(key, {}), new.get(key, {})
        result['skin']['new'] += [f'{name} ({label})' for name in after if name not in before]
        result['skin']['updated'] += [f'{name} ({label})' for name in after if name in before and 'src/' + after[name] in changed]
        result['skin']['updated'] += [f'{name} ({label}, removed)' for name in before if name not in after]
    return result

def summary(items):
    """Changelog lines, such as '- **New agents:** Roxy, Claret.'"""
    return [f'- **{word} {LABELS[kind]}:** {", ".join(items[kind][state])}.'
            for word, state in (('New', 'new'), ('Updated', 'updated')) for kind in LABELS if items[kind][state]]

def read_version(text):
    return re.search(r"^VERSION = '([\d.]+)'", text, re.M)[1]

def numbers(version):
    return tuple(int(part) for part in version.split('.'))

def next_version(version):
    parts = version.split('.')
    return '.'.join([*parts[:-1], str(int(parts[-1]) + 1)])

def plan():
    """Look at the repo and GitHub, without changing any files, and decide what publishing will do."""
    git('fetch', 'origin')
    branch = git('branch', '--show-current').strip()
    # Nothing here that main lacks: this branch was already merged, so start again from main.
    merged = succeeds('merge-base', '--is-ancestor', 'HEAD', 'origin/main')
    base = 'origin/main' if merged else 'HEAD'
    version = read_version(git('show', f'{base}:{VERSION}'))
    released = set(re.findall(r'refs/tags/v([\d.]+)$', git('ls-remote', '--tags', 'origin'), re.M))
    bump = version in released
    if bump:
        version = next_version(max((v for v in released if v.count('.') == version.count('.')), key=numbers))
    if merged or branch in ('', 'main'):
        target = f'version-{version}'
        number = 2
        while target != branch and any(succeeds('rev-parse', '--verify', '--quiet', ref + target) for ref in ('refs/heads/', 'refs/remotes/origin/')):
            target = f'version-{version}-{number}'
            number += 1
    else:
        target = branch
    items = pending()
    remote = f'refs/remotes/origin/{target}'
    has_remote = succeeds('rev-parse', '--verify', '--quiet', remote)
    if target == branch and has_remote and not succeeds('merge-base', '--is-ancestor', remote, 'HEAD') and not merged:
        raise ValueError(f'GitHub has newer changes on {branch}. Pull them first, then publish again.')
    unpushed = not merged and target == branch and git('rev-list', '--count', remote + '..HEAD' if has_remote else 'origin/main..HEAD').strip() != '0'
    return {'branch': branch, 'target': target, 'base': base, 'merged': merged, 'version': version, 'bump': bump,
            'items': items, 'lines': summary(items), 'unpushed': unpushed}

def add_notes(text, version, lines):
    """Put the lines at the end of this version's section, creating the section if it is new."""
    section = re.search(rf'^## {re.escape(version)}[ \t]*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    if section:
        body = section[1].strip()
        # Keep the list first when the section also has headings, such as "Updating from".
        head, mark, rest = body.partition('\n### ')
        body = (head.rstrip() + ('\n' if head.rstrip().splitlines()[-1:] and head.rstrip().splitlines()[-1].startswith('- ') else '\n\n')
                + '\n'.join(lines)).strip() + (('\n\n### ' + rest) if mark else '')
        return text[:section.start(1)] + '\n' + body + '\n\n' + text[section.end():]
    first = re.search(r'^## ', text, re.M)
    at = first.start() if first else len(text)
    return text[:at] + f'## {version}\n\n' + '\n'.join(lines) + '\n\n' + text[at:]

def rewrite(path, change):
    """Edit a text file without touching its line endings."""
    raw = path.read_bytes().decode('utf8')
    text = change(raw.replace('\r\n', '\n'))
    path.write_bytes((text.replace('\n', '\r\n') if '\r\n' in raw else text).encode('utf8'))

def publish(todo, say):
    """Carry out a plan. Returns the address that opens the pull request."""
    if todo['lines']:
        problems = store.problems()
        if problems:
            raise ValueError('Fix these first:\n' + '\n'.join(problems[:12]))
        if git('status', '--porcelain', '--', VERSION, NOTES).strip():
            raise ValueError('CHANGELOG.md or the version file has edits that are not committed. Commit or undo them first.')
        if todo['merged'] and todo['target'] == todo['branch']:
            say('Getting the latest version from GitHub…')
            git('merge', '--ff-only', 'origin/main')
        elif todo['target'] != todo['branch']:
            say(f'Starting the branch {todo["target"]}…')
            # Git refuses, and changes nothing, if this would overwrite the new data.
            git('switch', '--no-track', '-c', todo['target'], todo['base'])
        files = [REPO / VERSION, REPO / NOTES]
        before = [f.read_bytes() for f in files]
        try:
            if todo['bump']:
                rewrite(files[0], lambda t: re.sub(r"^VERSION = '[\d.]+'", f"VERSION = '{todo['version']}'", t, count=1, flags=re.M))
            rewrite(files[1], lambda t: add_notes(t, todo['version'], todo['lines']))
            say('Saving a commit…')
            git('add', '-A', '--', *DATA)
            title = 'Add game data' if any(i['new'] for i in todo['items'].values()) else 'Update game data'
            git('commit', '-m', f'{title} for {todo["version"]}', '-m', '\n'.join(l.replace('**', '') for l in todo['lines']),
                '--', *DATA, VERSION, NOTES)
        except (ValueError, OSError):
            for file, raw in zip(files, before):
                file.write_bytes(raw)
            raise
    elif not todo['unpushed']:
        raise ValueError('There is nothing new to publish.')
    say('Pushing to GitHub…')
    git('push', '-u', 'origin', f'HEAD:refs/heads/{todo["target"]}')
    return pull_request(todo['target'])

def pull_request(branch):
    """The page that opens a pull request, or blank if the project is not on GitHub."""
    match = re.search(r'github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$', git('remote', 'get-url', 'origin').strip())
    return f'https://github.com/{match[1]}/compare/main...{branch}?expand=1' if match else ''
