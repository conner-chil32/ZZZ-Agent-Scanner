"""Resources owned by one desktop scan."""
import os
import subprocess
from threading import Lock
from contextlib import contextmanager


class OCRProcesses:
    def __init__(self, check):
        self.check = check
        self.lock = Lock()
        self.children = set()

    def cancel(self):
        # The worker remains responsible for draining pipes and reaping.
        with self.lock:
            for child in self.children:
                try:
                    if child.poll() is None:
                        child.terminate()
                except OSError:
                    pass  # worker also enforces a hard timeout

    def run(self, args, *, timeout, input=None, env=None, capture_output=True, check=True):
        with self.lock:
            self.check()
            child = subprocess.Popen(args, env=env, stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.children.add(child)
        try:
            with child:
                try:
                    out, err = child.communicate(input, timeout=timeout)
                except BaseException:
                    if child.poll() is None:
                        child.kill()
                    child.communicate()
                    raise
                finally:
                    self.check()
                result = subprocess.CompletedProcess(args, child.returncode, out, err)
                if check:
                    result.check_returncode()
                return result
        finally:
            with self.lock:
                self.children.discard(child)


def driver_job(playwright):
    # Assign the fresh driver before it launches Chromium. Never attach to
    # the desktop process, an external browser, or the package installer.
    import ctypes as c
    from ctypes import wintypes as wt
    pid = playwright._impl_obj._connection._transport._proc.pid
    kernel = c.WinDLL('kernel32', use_last_error=True)
    H, D = wt.HANDLE, wt.DWORD
    def api(name, result, *args):
        fn = getattr(kernel, name)
        fn.restype, fn.argtypes = result, args
        return fn
    create = api('CreateJobObjectW', H, c.c_void_p, wt.LPCWSTR)
    close = api('CloseHandle', wt.BOOL, H)
    config = api('SetInformationJobObject', wt.BOOL, H, c.c_int, c.c_void_p, D)
    assign = api('AssignProcessToJobObject', wt.BOOL, H, H)
    open_process = api('OpenProcess', H, D, wt.BOOL, D)
    job = create(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    try:
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, LimitFlags at offset 16.
        size = 144 if c.sizeof(H) == 8 else 112
        info = c.create_string_buffer(size)
        D.from_buffer(info, 16).value = 0x2000  # KILL_ON_JOB_CLOSE
        if not config(job, 9, info, size):
            raise c.WinError(c.get_last_error())
        driver = open_process(0x101, False, pid)
        if not driver:
            raise c.WinError(c.get_last_error())
        try:
            if not assign(job, driver):
                raise c.WinError(c.get_last_error())
        finally:
            close(driver)
    except BaseException:
        close(job)
        raise
    return lambda: close(job)


@contextmanager
def browser(factory, log):
    release = None
    try:
        with factory() as playwright:
            if os.name == 'nt':
                try:
                    release = driver_job(playwright)
                except Exception as error:
                    log('Using standard Playwright cleanup only.', error)
            yield playwright
    finally:
        # Allow normal context and driver shutdown first.
        if release:
            release()


class ScanGate:
    """Park only at a checkpoint where no worker is using the session."""
    def __init__(self):
        import threading
        self.request = threading.Event()
        self.release = threading.Event()
        self.lock = Lock()
        self.since = None
        self.excluded = 0.0

    def clock(self):
        import time
        with self.lock:
            return (self.since if self.since is not None else time.monotonic()) - self.excluded

    @contextmanager
    def waiting(self):
        """Time spent in here does not count as scanning."""
        import time
        with self.lock:
            self.since = time.monotonic()
        try:
            yield
        finally:
            with self.lock:
                self.excluded += time.monotonic() - self.since
                self.since = None

    def checkpoint(self, stop, events):
        if not self.request.is_set() or stop.is_set():
            return
        self.release.clear()
        try:
            with self.waiting():
                events.put(('paused',))
                while not stop.is_set() and not self.release.wait(.1):
                    pass
        finally:
            self.request.clear()
            events.put(('resumed',))
