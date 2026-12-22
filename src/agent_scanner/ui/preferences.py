"""Saved dashboard preferences."""
import json

from agent_scanner.paths import USER_DATA

PATH=USER_DATA/'dashboard.json'

def load():
    try:
        settings=json.loads(PATH.read_text(encoding='utf8'))
        return settings if isinstance(settings,dict) else {}
    except (ValueError,OSError):
        return {}
