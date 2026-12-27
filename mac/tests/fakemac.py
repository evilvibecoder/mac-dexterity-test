"""A pretend macOS: stand-ins for the pyobjc modules, so the Mac parts run here on Windows.

Nothing in it can reach the real mouse, keyboard, screen or windows. `install()` also makes sure that
Windows' own user32 is never handed to Dexterity, and records every input in autofisch.SAFETY.events
(the older tests in tests/ look there)."""
import contextlib
import ctypes
import io
import sys
import threading
import time
import types
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / "tests")]
sys.dont_write_bytecode = True


def P(x, y):
    return NS(x=float(x), y=float(y))


def S(w, h):
    return NS(width=float(w), height=float(h))


class Mac:
    """The state of the pretend computer."""
    def __init__(self):
        self.displays = {1: (0, 0, 4000, 2500)}
        self.cursor = (0.0, 0.0)
        self.late = False                     # a move only arrives a little later, as on a real Mac
        self.events = []
        self.sinks = []
        self.keys, self.buttons = set(), set()
        self.windows = []                     # front to back
        self.front = 0
        self.full = False
        self.bar = 28                         # None = no Accessibility answer
        self.activates = True
        self.record = self.control = self.listen = True
        self.asked = []
        self.lines = []                       # what Vision finds: (text, x, y, w, h) in parts from the BOTTOM left
        self.reader = None                    # or: fn(rgb picture) -> such a list
        self.request = None
        self.screen = None                    # fn(display id, w, h) -> BGRA
        self.streams = []
        self.pools = 0
        self.activity = []

    def window(self, owner="Roblox", box=(100, 60, 1280, 748), ident=11, pid=500, layer=0, shown=True, alpha=1.0):
        w = dict(kCGWindowNumber=ident, kCGWindowOwnerPID=pid, kCGWindowOwnerName=owner, kCGWindowLayer=layer,
                 kCGWindowAlpha=alpha, kCGWindowBounds=dict(zip(("X", "Y", "Width", "Height"), box)), shown=shown)
        self.windows.append(w)
        return w


MAC = Mac()


def reset():
    MAC.__init__()
    from dexmac import capture
    capture._seen = (-1e9, [])
    W = sys.modules.get("autofisch.win32_utils")
    if W is not None:
        u = W.MAC
        u.forget()
        u._last, u._shift, u._press, u._held = None, False, 0, {0: False, 1: False}
    return MAC


class Event:
    def __init__(self, kind, **kw):
        self.kind, self.fields, self.flags, self.text = kind, {}, None, None
        self.__dict__.update(kw)


def _quartz():
    q = types.ModuleType("Quartz")
    names = """kCGEventSourceStateHIDSystemState=1 kCGEventSourceStateCombinedSessionState=0 kCGHIDEventTap=0
        kCGEventLeftMouseDown=1 kCGEventLeftMouseUp=2 kCGEventRightMouseDown=3 kCGEventRightMouseUp=4 kCGEventMouseMoved=5
        kCGEventLeftMouseDragged=6 kCGEventRightMouseDragged=7 kCGMouseEventNumber=0 kCGMouseEventClickState=1
        kCGMouseEventDeltaX=4 kCGMouseEventDeltaY=5 kCGScrollEventUnitLine=1 kCGEventFlagMaskShift=131072
        kCGEventFlagMaskSecondaryFn=8388608 kCGWindowListOptionAll=0 kCGWindowListOptionOnScreenOnly=1
        kCGWindowListExcludeDesktopElements=16 kCGNullWindowID=0"""
    for part in names.split():
        k, v = part.split("=")
        setattr(q, k, int(v))
    q.kCGColorSpaceSRGB = "sRGB"
    q.CGEventSourceCreate = lambda state: ("source", state)
    q.CGEventCreate = lambda src: Event(None, at=MAC.cursor)
    q.CGEventGetLocation = lambda e: P(*e.at)
    q.CGEventCreateMouseEvent = lambda src, kind, at, button: Event(kind, at=(float(at[0]), float(at[1])), button=button)
    q.CGEventCreateKeyboardEvent = lambda src, code, down: Event("key", code=code, down=bool(down))
    q.CGEventCreateScrollWheelEvent = lambda src, unit, n, amount: Event("wheel", amount=amount)
    q.CGEventSetIntegerValueField = lambda e, f, v: e.fields.__setitem__(f, int(v))
    q.CGEventSetFlags = lambda e, f: setattr(e, "flags", f)

    def unicode_string(e, n, text):
        assert n == len(text)
        e.text = text
    q.CGEventKeyboardSetUnicodeString = unicode_string

    def post(tap, e):
        assert tap == q.kCGHIDEventTap
        MAC.events.append(e)
        if e.kind in (5, 6, 7) and not MAC.late:
            MAC.cursor = e.at
        for button, down, up in ((0, 1, 2), (1, 3, 4)):
            if e.kind == down:
                MAC.buttons.add(button)
            elif e.kind == up:
                MAC.buttons.discard(button)
        for s in list(MAC.sinks):
            s(e)
    q.CGEventPost = post
    q.CGEventSourceKeyState = lambda state, code: code in MAC.keys
    q.CGEventSourceButtonState = lambda state, b: b in MAC.buttons
    q.CGGetActiveDisplayList = lambda n, a, b: (0, tuple(MAC.displays), len(MAC.displays))
    q.CGDisplayBounds = lambda d: NS(origin=P(*MAC.displays[d][:2]), size=S(*MAC.displays[d][2:]))
    q.CGWindowListCopyWindowInfo = lambda opt, rel: [w for w in MAC.windows if w["shown"] or not opt & 1]
    q.CGPreflightScreenCaptureAccess = lambda: MAC.record
    q.CGPreflightListenEventAccess = lambda: MAC.listen
    q.CGRequestScreenCaptureAccess = lambda: MAC.asked.append("record")
    q.CVPixelBufferLockBaseAddress = lambda b, f: b.locks.append(f) or 0
    q.CVPixelBufferUnlockBaseAddress = lambda b, f: b.locks.remove(f) or 0
    q.CVPixelBufferGetWidth = lambda b: b.w
    q.CVPixelBufferGetHeight = lambda b: b.h
    q.CVPixelBufferGetBytesPerRow = lambda b: b.row
    q.CVPixelBufferGetBaseAddress = lambda b: NS(as_buffer=lambda n: memoryview(b.raw)[:n])
    return q


def _services():
    a = types.ModuleType("ApplicationServices")
    a.kAXValueCGPointType, a.kAXValueCGSizeType, a.kAXTrustedCheckOptionPrompt = 1, 2, "prompt"
    a.AXIsProcessTrusted = lambda: MAC.control
    a.AXIsProcessTrustedWithOptions = lambda o: MAC.asked.append("control") or MAC.control
    a.AXUIElementCreateApplication = lambda pid: ("app", pid)
    a.AXUIElementSetMessagingTimeout = lambda e, t: 0

    def copy(e, name, none):
        assert none is None
        if not MAC.control or MAC.bar is None:
            return -25211, None
        if e[0] == "app":
            wins = [("win", w) for w in MAC.windows if w["kCGWindowOwnerPID"] == e[1]]
            return (0, wins) if name == "AXWindows" else (0, wins[0]) if name == "AXMainWindow" and wins else (-1, None)
        b = e[1]["kCGWindowBounds"]
        if e[0] == "win":
            got = {"AXSize": (2, S(b["Width"], b["Height"])), "AXPosition": (1, P(b["X"], b["Y"])),
                   "AXFullScreen": MAC.full, "AXCloseButton": ("button", e[1])}
        else:
            got = {"AXSize": (2, S(14, 16)), "AXPosition": (1, P(b["X"] + 7, b["Y"] + MAC.bar / 2 - 8))}
        return (0, got[name]) if name in got else (-1, None)
    a.AXUIElementCopyAttributeValue = copy
    a.AXValueGetValue = lambda v, kind, none: (v[0] == kind, v[1])

    def put(e, name, value):
        if name == "AXFrontmost" and MAC.activates and MAC.control:
            MAC.front = e[1]
            return 0
        return -1
    a.AXUIElementSetAttributeValue = put
    a.AXUIElementPerformAction = lambda e, name: 0
    return a


def _vision():
    v = types.ModuleType("Vision")
    v.VNRequestTextRecognitionLevelAccurate = 0

    class Request:
        @classmethod
        def alloc(cls):
            return cls()

        def init(self):
            self.set = {}
            return self

        def __getattr__(self, name):
            if name.startswith("set") and name.endswith("_"):
                return lambda value: self.set.__setitem__(name[3:-1], value)
            raise AttributeError(name)

        def results(self):
            return [NS(topCandidates_=lambda n, t=t: [NS(string=lambda: t)],
                       boundingBox=lambda b=(x, y, w, h): NS(origin=P(*b[:2]), size=S(*b[2:])))
                    for t, x, y, w, h in self.found]

    class Handler:
        @classmethod
        def alloc(cls):
            return cls()

        def initWithData_options_(self, data, options):
            from PIL import Image
            self.picture = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))
            return self

        def performRequests_error_(self, requests, none):
            for r in requests:
                MAC.request = r
                r.found = MAC.reader(self.picture) if MAC.reader else MAC.lines
            return True, None
    v.VNRecognizeTextRequest, v.VNImageRequestHandler = Request, Handler
    return v


class _Alloc:
    @classmethod
    def alloc(cls):
        return cls()

    def init(self):
        return self


def _capture_kit():
    s = types.ModuleType("ScreenCaptureKit")
    s.SCStreamOutputTypeScreen = 0

    def content(handler):
        if not MAC.record:
            return handler(None, "declined")
        ds = [NS(displayID=lambda d=d: d, width=lambda b=b: b[2], height=lambda b=b: b[3]) for d, b in MAC.displays.items()]
        threading.Thread(target=handler, args=(NS(displays=lambda: ds), None)).start()
    s.SCShareableContent = NS(getShareableContentWithCompletionHandler_=content)

    class Config(_Alloc):
        def __getattr__(self, name):
            if name.startswith("set") and name.endswith("_"):
                return lambda v: self.__dict__.__setitem__(name[3:-1], v)
            raise AttributeError(name)

    class Filter(_Alloc):
        def initWithDisplay_excludingWindows_(self, d, w):
            self.display = d
            return self

    class Stream(_Alloc):
        def initWithFilter_configuration_delegate_(self, f, c, d):
            self.f, self.c, self.running = f, c, False
            MAC.streams.append(self)
            return self

        def addStreamOutput_type_sampleHandlerQueue_error_(self, out, kind, queue, none):
            self.out = out
            return True, None

        def startCaptureWithCompletionHandler_(self, handler):
            self.running = True
            handler(None)
            threading.Thread(target=self.push).start()

        def stopCaptureWithCompletionHandler_(self, handler):
            self.running = False
            handler(None)

        def push(self, pad=64):
            """Send a picture; rows are padded, as Apple does."""
            w, h = self.c.Width, self.c.Height
            pic = MAC.screen(self.f.display.displayID(), w, h)
            row = w * 4 + pad
            raw = np.full((h, row), 77, np.uint8)
            raw[:, :w * 4] = pic.reshape(h, w * 4)
            self.last = NS(w=w, h=h, row=row, raw=bytearray(raw.tobytes()), locks=[])
            self.out.stream_didOutputSampleBuffer_ofType_(self, self.last, 0)
    s.SCStreamConfiguration, s.SCContentFilter, s.SCStream = Config, Filter, Stream
    return s


def _others():
    objc = types.ModuleType("objc")

    @contextlib.contextmanager
    def pool():
        MAC.pools += 1
        yield
    objc.autorelease_pool = pool
    objc.protocolNamed = lambda n: n

    class NSObject(_Alloc):
        def __init_subclass__(cls, protocols=(), **kw):
            super().__init_subclass__(**kw)
    f = types.ModuleType("Foundation")
    f.NSObject = NSObject
    f.NSData = NS(dataWithBytes_length_=lambda raw, n: raw[:n])
    f.NSActivityUserInitiatedAllowingIdleSystemSleep, f.NSActivityLatencyCritical = 0x00EFFFFF, 0xFF00000000
    info = NS(beginActivityWithOptions_reason_=lambda o, r: MAC.activity.append(o) or o,
              endActivity_=lambda t: MAC.activity.remove(t))
    f.NSProcessInfo = NS(processInfo=lambda: info)
    app = types.ModuleType("AppKit")
    front = NS(frontmostApplication=lambda: NS(processIdentifier=lambda: MAC.front) if MAC.front else None)
    app.NSWorkspace = NS(sharedWorkspace=lambda: front)
    app.NSApplication = NS(sharedApplication=lambda: NS(windows=lambda: []))
    cm = types.ModuleType("CoreMedia")
    cm.CMTimeMake = lambda a, b: (a, b)
    cm.CMSampleBufferGetImageBuffer = lambda s: s
    return {"objc": objc, "Foundation": f, "AppKit": app, "CoreMedia": cm}


class _Lock:
    """Records input for the older tests: (time, kind, data) with Windows' own flag numbers."""
    def __init__(self):
        self.events = []


def as_windows(e):
    """A posted Mac event -> (kind, data) as SendInput would have had it; moves carry the place."""
    from dexmac import keys
    if e.kind == "key":
        vk = next(v for v, c in keys.MAC.items() if c == e.code)
        return "key", (0, vk, 8 | (0 if e.down else 2))
    if e.kind == "wheel":
        return "mouse", (0x800, 0, 0, (120 * e.amount) & 0xFFFFFFFF)
    flag = {1: 2, 2: 4, 3: 8, 4: 16}.get(e.kind)
    return "mouse", (flag, 0, 0, 0) if flag else (0x8001, e.at[0], e.at[1], 0)


def install():
    """Fake macOS in, then the real Mac layer on top. Returns autofisch.win32_utils."""
    if "autofisch.win32_utils" in sys.modules:
        return sys.modules["autofisch.win32_utils"]
    sys.modules.update(Quartz=_quartz(), ApplicationServices=_services(), Vision=_vision(),
                       ScreenCaptureKit=_capture_kit(), **_others())
    import os
    os.environ["DEXTERITY_CAPTURE"] = "sck"
    import autofisch
    autofisch.SAFETY = _Lock()
    real = ctypes.WinDLL

    def refuse(name, *a, **k):
        assert "user32" not in str(name).lower(), "the real user32 was asked for"
        return real(name, *a, **k)
    ctypes.WinDLL = refuse
    from dexmac import layer
    W = layer.install()
    assert ctypes.WinDLL is refuse
    return W
