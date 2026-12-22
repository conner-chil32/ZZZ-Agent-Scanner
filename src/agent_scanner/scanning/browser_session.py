"""Open a signed-in HoYoLAB page, hidden when the saved login allows it."""
from contextlib import contextmanager

from agent_scanner.scanning import scanner as s

@contextmanager
def open_page(driver,profile,background,check,log):
    for hidden in ([True,False] if background else [False]):
        check()
        try:
            context=driver.chromium.launch_persistent_context(str(profile),timeout=20000,
                headless=hidden,viewport={'width':1120,'height':720},device_scale_factor=1)
        except s.BrowserError:
            if not hidden:raise
            log('Background Chromium unavailable. Opening a visible browser.')
            continue
        with context as ctx:
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            page.set_default_timeout(6500)
            if hidden:
                log('Checking saved login in background Chromium…')
                try:
                    ready=s.login(page,check,background=True)
                except s.PlaywrightTimeout:
                    ready=False
                if not ready:
                    log('Opening visible Chromium for sign-in or page verification.')
                    continue
            else:
                s.login(page,check)
            check()
            yield page
            return
