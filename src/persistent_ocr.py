"""One isolated Tesseract C API instance per OCR lane, reused for a scan."""
import ctypes as c
import multiprocessing as mp
import os
from pathlib import Path
from queue import Queue, Empty
import time


def _library(executable):
    if os.name == 'nt':
        folder = Path(executable).resolve().parent
        with os.add_dll_directory(str(folder)):
            for pattern in ('libtesseract*.dll', 'tesseract*.dll'):
                for path in sorted(folder.glob(pattern), reverse=True):
                    try:
                        return c.CDLL(str(path))
                    except OSError:
                        continue
        raise OSError('No compatible Tesseract DLL beside tesseract.exe')
    from ctypes.util import find_library
    return c.CDLL(find_library('tesseract') or 'libtesseract.so.5')


def _worker(pipe, executable):
    os.environ['OMP_THREAD_LIMIT'] = '1'
    handle = None
    try:
        lib = _library(executable)
        ptr, string, integer = c.c_void_p, c.c_char_p, c.c_int

        def bind(name, result, *args):
            fn = getattr(lib, 'Tess' + name)
            fn.restype, fn.argtypes = result, args
            return fn

        create = bind('BaseAPICreate', ptr)
        delete = bind('BaseAPIDelete', None, ptr)
        init = bind('BaseAPIInit3', integer, ptr, string, string)
        mode = bind('BaseAPISetPageSegMode', None, ptr, integer)
        variable = bind('BaseAPISetVariable', integer, ptr, string, string)
        image = bind('BaseAPISetImage', None, ptr, string, integer, integer, integer, integer)
        read = bind('BaseAPIGetUTF8Text', ptr, ptr)
        free = bind('DeleteText', None, ptr)
        clear = bind('BaseAPIClear', None, ptr)
        reset = bind('BaseAPIClearAdaptiveClassifier', None, ptr)
        handle = create()
        data = Path(executable).resolve().parent / 'tessdata'
        location = str(data).encode() if (data / 'eng.traineddata').is_file() else None
        if not handle or init(handle, location, b'eng'):
            raise RuntimeError('English language initialization failed')
        pipe.send((True, 'ready'))
        while True:
            task = pipe.recv()
            if task is None:
                break
            width, height, pixels, psm, digits = task
            mode(handle, psm)
            if not variable(handle, b'tessedit_char_whitelist', b'0123456789.%' if digits else b''):
                raise RuntimeError('Cannot configure OCR whitelist')
            image(handle, pixels, width, height, 1, width)
            text = read(handle)
            if not text:
                raise RuntimeError('No OCR result')
            try:
                value = c.string_at(text).decode('utf8').strip()
            finally:
                free(text)
                clear(handle)
                reset(handle)
            pipe.send((True, value))
    except (EOFError, BrokenPipeError):
        pass
    except Exception as exc:
        pipe.send((False, str(exc)))
    finally:
        if handle:
            delete(handle)
        pipe.close()


class Pool:
    def __init__(self, executable, count, check, log):
        self.executable, self.count = executable, count
        self.check, self.log = check, log
        self.available = Queue()
        self.live = []
        self.started = 0

    def receive(self, lane, deadline):
        process, pipe = lane
        while True:
            self.check()
            if pipe.poll(.1):
                ok, value = pipe.recv()
                self.check()  # Stop may have arrived while waiting for this result.
                if not ok:
                    raise RuntimeError(value)
                return value
            if not process.is_alive() or time.monotonic() >= deadline:
                raise RuntimeError('Worker exited or timed out')

    def __enter__(self):
        ctx = mp.get_context('spawn')
        try:
            for _ in range(self.count):
                self.check()
                parent, child = ctx.Pipe()
                process = ctx.Process(target=_worker, args=(child, self.executable), daemon=True)
                try:
                    process.start()
                except Exception:
                    parent.close()
                    raise
                finally:
                    child.close()
                self.live.append((process, parent))
            deadline = time.monotonic() + 20
            for lane in self.live:
                self.receive(lane, deadline)
                self.available.put(lane)
            self.started = len(self.live)
            self.log(f'Persistent Tesseract ready • {self.started} OCR threads')
        except Exception as exc:
            self.close()
            self.log('Using standard Tesseract for this scan.', exc)
        except BaseException:
            self.close()
            raise
        return self

    def recognize(self, im, mode, digits):
        if not self.started:
            return None
        while True:
            self.check()
            try:
                lane = self.available.get(timeout=.1)
                break
            except Empty:
                continue
        try:
            if lane is None:
                return None
            gray = im.convert('L')
            lane[1].send((*gray.size, gray.tobytes(), mode, digits))
            return self.receive(lane, time.monotonic() + 12)
        except (EOFError, OSError, RuntimeError) as exc:
            self.log('OCR worker unavailable. Switching this lane to standard Tesseract.', exc)
            self.retire(lane)
            lane = None
            self.check()
            return None
        finally:
            self.available.put(lane)

    def retire(self, lane):
        process, pipe = lane
        pipe.close()
        if process.is_alive():
            process.terminate()
        process.join(1)
        if process.is_alive():
            process.kill()
            process.join()
        process.close()
        self.live.remove(lane)

    def close(self):
        for process, pipe in self.live:
            try:
                pipe.send(None)
            except (OSError, EOFError):
                pass
        deadline = time.monotonic() + 1
        for lane in self.live.copy():
            lane[0].join(max(0, deadline-time.monotonic()))
            self.retire(lane)

    def __exit__(self, *args):
        self.close()
