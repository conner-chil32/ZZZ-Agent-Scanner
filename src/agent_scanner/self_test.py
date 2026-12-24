"""Offline release check. Called on each native runner after packaging."""
import json
import subprocess
import sys
import time

def check():
    import tkinter as tk
    from PIL import Image
    from playwright.sync_api import sync_playwright
    from agent_scanner.ui import desktop, lettering
    from agent_scanner.catalog import app, builder
    from agent_scanner.scanning import scanner, persistent_ocr
    from agent_scanner.gamedata import engine_catalog, disc_catalog
    from agent_scanner.paths import ROOT, TESS, FROZEN
    from agent_scanner import updates
    # Secure connections must work in the packaged app. Nothing is requested here.
    updates.context()
    def check_window(factory):
        root=tk.Tk()
        errors=[]
        root.report_callback_exception=lambda typ,exc,tb:errors.append(exc)
        factory(root)
        root.update_idletasks()
        root.update()
        root.destroy()
        if errors:raise errors[0]
    if '--catalog-test' in sys.argv:
        check_window(app.App)
        return
    if FROZEN and scanner.find_tess()!=str(TESS):
        raise RuntimeError('Bundled OCR not found')
    subprocess.run([scanner.find_tess(),'--list-langs'],check=True,capture_output=True)
    if b'eng' not in subprocess.check_output([scanner.find_tess(),'--list-langs']).split():
        raise RuntimeError('Missing English data')
    with persistent_ocr.Pool(scanner.find_tess(),1,lambda:None,print) as pool:
        sample=Image.new('L',(128,50),255)
        if pool.started:
            pool.recognize(sample,7,False)
        else:
            scanner.ocr(sample)
    rows=json.loads((ROOT/'w_engine_lookup.json').read_text('utf8'))
    if not rows or builder.DB!=ROOT/'w_engine_lookup.json':
        raise RuntimeError('Catalog path mismatch')
    for key,record in rows.items():
        if not engine_catalog.find(key)[1]:raise RuntimeError(key)
        with Image.open(ROOT/record['icon']) as im:im.verify()
    for _,(key,record) in disc_catalog.INDEX.items():
        with Image.open(disc_catalog.icon(key)) as im:im.verify()
    if '--core-only' in sys.argv and not FROZEN:return
    lettering.register()
    def main_window(root):
        app=desktop.App(root)
        root.update()
        app.settings()
        root.update()
        app.layout.show()
    check_window(main_window)
    command=[sys.executable] if FROZEN else [sys.executable,str(ROOT/'launch.py')]
    subprocess.run(command+['--self-test','--catalog-test'],check=True,timeout=60)
    with sync_playwright() as p:
        for hidden in (True,False):check_browser(p.chromium,hidden)

def check_browser(chromium,hidden,attempts=3):
    """Open a page and take a screenshot. Build machines sometimes fail the first one."""
    from playwright.sync_api import Error
    mode='headless' if hidden else 'visible'
    for attempt in range(1,attempts+1):
        try:
            with chromium.launch(headless=hidden) as browser:
                page=browser.new_page()
                page.set_content('<title>Agent Scanner</title><p>Offline test</p>')
                if page.title()!='Agent Scanner' or not page.screenshot():
                    raise RuntimeError('Chromium smoke test failed')
            return
        except (Error,RuntimeError) as error:
            print(f'Chromium check failed ({mode}, attempt {attempt} of {attempts}): {error}',file=sys.stderr,flush=True)
            if attempt==attempts:raise
            time.sleep(2)
