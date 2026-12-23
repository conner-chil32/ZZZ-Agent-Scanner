"""Print the release notes for the current version, taken from CHANGELOG.md."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from agent_scanner import VERSION

FILES = f'''## Which file do I need?

| System | File |
| --- | --- |
| Windows 10/11, recommended | `AgentScanner-{VERSION}-Windows-x64-Setup.exe` |
| Windows 10/11, portable | `AgentScanner-{VERSION}-Windows-x64.zip` |
| Ubuntu 24.04 desktop | `AgentScanner-{VERSION}-Linux-x64.tar.gz` |

The Windows files are unsigned, so Windows may show a warning. Agent Scanner is an unofficial fan project and is not affiliated with or endorsed by HoYoverse.'''

def notes(changelog):
    section = re.search(rf'^## {re.escape(VERSION)}[ \t]*\n(.*?)(?=^## |\Z)', changelog, re.M | re.S)
    if not section or not section[1].strip():
        sys.exit(f'CHANGELOG.md has no notes under "## {VERSION}". Add them, or update VERSION in src/agent_scanner/__init__.py.')
    return f"## What's new\n\n{section[1].strip()}\n\n{FILES}\n"

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8', newline='\n')
    print(notes((ROOT / 'CHANGELOG.md').read_text(encoding='utf8')), end='')
