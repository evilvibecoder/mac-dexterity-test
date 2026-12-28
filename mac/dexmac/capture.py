"""Pictures of the screen with ScreenCaptureKit, behind the few parts of `mss` that Dexterity uses.

mss itself uses an old call (CGWindowListCreateImage) that Apple has withdrawn: on some macOS 26 and 27
versions it was reported to hang for 30 seconds. It stays as the way for macOS 12 and older.
One stream per screen keeps the newest picture ready, so grab() only cuts a piece out of it.
Pictures are taken in points, not Retina pixels: the same numbers as windows and the mouse.
"""
import os
import platform
import threading
import time

import numpy as np

from .access import pooled

BGRA = 0x42475241
FPS = 120
FIRST = 5.0                                   # seconds to wait for the first picture

_Output = None


def _output_class():
    global _Output
    if _Output is None:
        import objc
        import ScreenCaptureKit  # noqa: F401  (knows the protocols)
        from Foundation import NSObject

        class DexterityStreamOutput(NSObject, protocols=[objc.protocolNamed("SCStreamOutput"),
                                                         objc.protocolNamed("SCStreamDelegate")]):
            def stream_didOutputSampleBuffer_ofType_(self, stream, sample, kind):
                self.owner.got(sample)

            def stream_didStopWithError_(self, stream, error):
                self.owner.failed(str(error))
        _Output = DexterityStreamOutput
    return _Output


_core_media = None


def _image(sample):
    """The picture inside a sample, or None. Asks CoreMedia directly: its Python package doesn't load on
    Intel Macs (it can't find libswiftCoreMedia)."""
    global _core_media
    import ctypes
    import objc
    if _core_media is None:
        lib = ctypes.CDLL("/System/Library/Frameworks/CoreMedia.framework/CoreMedia")
        lib.CMSampleBufferGetImageBuffer.argtypes = [ctypes.c_void_p]
        lib.CMSampleBufferGetImageBuffer.restype = ctypes.c_void_p
        _core_media = lib
    at = getattr(sample, "pointerAsInteger", None) or objc.pyobjc_id(sample)
    image = _core_media.CMSampleBufferGetImageBuffer(at)
    return objc.objc_object(c_void_p=image) if image else None


def _ask(start, seconds, what):
    """Calls start(handler) and waits for the handler's answer."""
    done, got = threading.Event(), []

    def handler(*args):
        got.extend(args)
        done.set()
    start(handler)
    if not done.wait(seconds):
        raise OSError(f"Screen capture: no answer from macOS ({what})")
    return got


class Stream:
    """The newest picture of one screen."""

    def __init__(self, display_id, size, colour=None):
        self.id, self.size, self.colour = display_id, size, colour
        self.frame = None
        self.count = 0
        self.error = None
        self._new = threading.Event()
        self._stream = None

    @pooled
    def start(self):
        import ScreenCaptureKit as S
        content, err = _ask(S.SCShareableContent.getShareableContentWithCompletionHandler_, FIRST, "screens")
        if content is None:
            raise OSError(f"Screen capture is not allowed: {err}")
        display = next((d for d in content.displays() if d.displayID() == self.id), None)
        if display is None:
            raise OSError("Screen capture: screen not found")
        cfg = S.SCStreamConfiguration.alloc().init()
        cfg.setWidth_(int(display.width()))                  # points
        cfg.setHeight_(int(display.height()))
        cfg.setPixelFormat_(BGRA)
        cfg.setShowsCursor_(False)
        cfg.setMinimumFrameInterval_((1, FPS, 1, 0))            # a CMTime: 1/FPS seconds, valid
        if self.colour:
            cfg.setColorSpaceName_(self.colour)
        flt = S.SCContentFilter.alloc().initWithDisplay_excludingWindows_(display, [])
        self._out = _output_class().alloc().init()
        self._out.owner = self
        self._stream = S.SCStream.alloc().initWithFilter_configuration_delegate_(flt, cfg, self._out)
        ok, err = self._stream.addStreamOutput_type_sampleHandlerQueue_error_(
            self._out, S.SCStreamOutputTypeScreen, None, None)
        if not ok:
            raise OSError(f"Screen capture failed: {err}")
        err = _ask(self._stream.startCaptureWithCompletionHandler_, FIRST, "start")[0]
        if err is not None:
            raise OSError(f"Screen capture failed: {err}")

    def got(self, sample):
        import Quartz
        buf = _image(sample)
        if buf is None:                       # nothing on the screen changed
            return
        if Quartz.CVPixelBufferLockBaseAddress(buf, 1) != 0:              # 1 = only reading
            return
        try:
            w, h = Quartz.CVPixelBufferGetWidth(buf), Quartz.CVPixelBufferGetHeight(buf)
            row = Quartz.CVPixelBufferGetBytesPerRow(buf)
            raw = Quartz.CVPixelBufferGetBaseAddress(buf).as_buffer(row * h)
            self.frame = np.frombuffer(raw, np.uint8, row * h).reshape(h, row)[:, :w * 4].reshape(h, w, 4).copy()
        finally:
            Quartz.CVPixelBufferUnlockBaseAddress(buf, 1)
        self.count += 1
        self._new.set()

    def failed(self, error):
        self.error = error
        self._new.set()

    def latest(self):
        if self.frame is None:
            self._new.wait(FIRST)
        if self.error:
            raise OSError(f"Screen capture stopped: {self.error}")
        if self.frame is None:
            raise OSError("Screen capture gives no picture")
        return self.frame

    def stop(self):
        s, self._stream = self._stream, None
        if s is not None:
            s.stopCaptureWithCompletionHandler_(lambda err: None)


class Pool:
    """Streams shared by everybody who has a Grabber open; the last one out turns them off."""

    def __init__(self, colour=None):
        self.colour = colour
        self.lock = threading.RLock()
        self.streams = {}
        self.users = 0

    def enter(self):
        with self.lock:
            self.users += 1

    def leave(self):
        with self.lock:
            self.users -= 1
            if self.users <= 0:
                self.users = 0
                for s in self.streams.values():
                    s.stop()
                self.streams.clear()

    def picture(self, display_id, size):
        with self.lock:
            s = self.streams.get(display_id)
            if s is not None and (s.error or s.size != size):  # sleep, unplugged, new resolution: start again
                s.stop()
                s = None
            if s is None:
                s = Stream(display_id, size, self.colour)
                try:
                    s.start()
                except Exception:
                    s.stop()
                    raise
                self.streams[display_id] = s
        return s.latest()


POOL = Pool()


class Grabber:
    """Used like mss.mss()."""

    def __init__(self, *args, pool=None, **kw):
        self._pool = pool or POOL
        self._open = True
        self._pool.enter()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self._open:
            self._open = False
            self._pool.leave()

    @property
    def monitors(self):
        boxes = [b for _, b in _screens()]
        x, y = min(b[0] for b in boxes), min(b[1] for b in boxes)
        whole = (x, y, max(b[0] + b[2] for b in boxes) - x, max(b[1] + b[3] for b in boxes) - y)
        return [dict(zip(("left", "top", "width", "height"), b)) for b in [whole] + boxes]

    def grab(self, m):
        from mss.screenshot import ScreenShot
        x, y, w, h = (int(m[k]) for k in ("left", "top", "width", "height"))
        out = np.zeros((h, w, 4), np.uint8)                  # black where there is no screen, like mss
        for ident, (sx, sy, sw, sh) in _screens():
            x0, y0, x1, y1 = max(x, sx), max(y, sy), min(x + w, sx + sw), min(y + h, sy + sh)
            if x0 < x1 and y0 < y1:
                part = self._pool.picture(ident, (sw, sh))[y0 - sy:y1 - sy, x0 - sx:x1 - sx]
                out[y0 - y:y0 - y + part.shape[0], x0 - x:x0 - x + part.shape[1]] = part
        return ScreenShot(bytearray(out.tobytes()), {"left": x, "top": y, "width": w, "height": h})


_seen = (-1e9, [])


def _screens():
    """[(id, (x, y, w, h))]; asked at most once a second, grab() runs 100 times in that."""
    global _seen
    if time.monotonic() - _seen[0] > 1.0:
        import Quartz
        _, ids, n = Quartz.CGGetActiveDisplayList(16, None, None)
        got = []
        for d in list(ids or ())[:n]:
            b = Quartz.CGDisplayBounds(d)
            got.append((d, tuple(int(v) for v in (b.origin.x, b.origin.y, b.size.width, b.size.height))))
        _seen = (time.monotonic(), got)
    return _seen[1]


def backend() -> str:
    """DEXTERITY_CAPTURE=mss or sck picks one by hand, for testing."""
    want = os.environ.get("DEXTERITY_CAPTURE", "")
    if want in ("mss", "sck"):
        return want
    major = int((platform.mac_ver()[0] or "0").split(".")[0])
    return "sck" if major >= 13 else "mss"


def install() -> str:
    """Every `mss.mss()` in Dexterity opens a Grabber from now on."""
    kind = backend()
    if kind == "sck":
        import mss
        mss.mss = mss.MSS = Grabber
    return kind
