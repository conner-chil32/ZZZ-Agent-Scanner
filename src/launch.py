"""One entry point for the desktop, catalog, and frozen multiprocessing workers."""
import multiprocessing
import sys

def main():
    from agent_scanner.paths import configure
    configure()
    if '--self-test' in sys.argv:
        from agent_scanner.self_test import check
        check()
    elif '--catalog' in sys.argv:
        from agent_scanner.catalog import app
        app.main()
    else:
        from agent_scanner.ui import desktop
        desktop.main()

if __name__ == '__main__':
    multiprocessing.freeze_support()
    try:
        main()
    except Exception:
        import traceback
        from pathlib import Path
        error = traceback.format_exc()
        print(error, file=sys.stderr)
        if getattr(sys, 'frozen', False):
            log = Path.home() / 'AgentScanner-startup.log'
            log.write_text(error, encoding='utf8')
            if '--self-test' in sys.argv:sys.exit(1)
            else:
                from tkinter import messagebox
                messagebox.showerror('Agent Scanner', 'Launch failed. See '+str(log))
        raise
