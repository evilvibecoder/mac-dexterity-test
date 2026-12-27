"""The part of Windows' user32 that Dexterity uses, done with macOS calls.

autofisch/win32_utils.py runs unchanged on top of this. All places are in points with (0, 0) at the
top left of the main screen: macOS uses the same for windows, the mouse and our screen pictures, so
Retina needs no conversion anywhere.
"""
import threading
import time

from . import keys
from .access import pooled

NAMES = ("roblox", "robloxplayer")            # not "RobloxStudio"
TITLE_BAR = 28                                # only if macOS won't tell
LIST_SECONDS = 0.05                           # one list of windows serves the questions asked together

LEFT, RIGHT = 0, 1
MOVE, LDOWN, LUP, RDOWN, RUP, WHEEL, ABSOLUTE = 0x1, 0x2, 0x4, 0x8, 0x10, 0x800, 0x8000
KEYUP = 0x2


def _function(method):
    """win32_utils writes .argtypes on some of these, which a bound method doesn't allow."""
    def call(*args):
        return method(*args)
    call.__name__ = method.__name__
    return call


class User32:
    def __init__(self):
        import Quartz
        self.Q = Quartz
        self._lock = threading.RLock()
        self._source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
        self._held = {LEFT: False, RIGHT: False}
        self._shift = False
        self._press = 0                       # number of the click: down, drag and up must share it
        self._last = None                     # (x, y, when) of our own last move
        self._windows = (-1e9, [])
        self._bars = {}
        for name in ("SendInput", "GetAsyncKeyState", "MapVirtualKeyW"):
            setattr(self, name, _function(getattr(self, name)))

    # ---- mouse and keyboard
    def _post(self, event):
        self.Q.CGEventPost(self.Q.kCGHIDEventTap, event)

    def _where(self):
        """Our own last move may not have arrived yet, so trust it for a moment."""
        if self._last and time.monotonic() - self._last[2] < 0.05:
            return self._last[:2]
        p = self.Q.CGEventGetLocation(self.Q.CGEventCreate(None))
        return p.x, p.y

    def _mouse(self, kind, x, y, button, dx=0, dy=0, click=False):
        Q = self.Q
        e = Q.CGEventCreateMouseEvent(self._source, kind, (x, y), button)
        Q.CGEventSetFlags(e, Q.kCGEventFlagMaskShift if self._shift else 0)
        if dx or dy:
            Q.CGEventSetIntegerValueField(e, Q.kCGMouseEventDeltaX, int(round(dx)))
            Q.CGEventSetIntegerValueField(e, Q.kCGMouseEventDeltaY, int(round(dy)))
        if click or self._held[LEFT] or self._held[RIGHT]:
            Q.CGEventSetIntegerValueField(e, Q.kCGMouseEventNumber, self._press)
        if click:
            Q.CGEventSetIntegerValueField(e, Q.kCGMouseEventClickState, 1)
        self._post(e)

    def _move(self, x, y):
        Q = self.Q
        ox, oy = self._where()
        kind, button = ((Q.kCGEventLeftMouseDragged, LEFT) if self._held[LEFT] else
                        (Q.kCGEventRightMouseDragged, RIGHT) if self._held[RIGHT] else
                        (Q.kCGEventMouseMoved, LEFT))
        self._last = (x, y, time.monotonic())
        self._mouse(kind, x, y, button, x - ox, y - oy)

    def _click(self, button, down):
        Q = self.Q
        x, y = self._where()
        if down:
            self._press += 1
        self._held[button] = down
        kind = {(LEFT, True): Q.kCGEventLeftMouseDown, (LEFT, False): Q.kCGEventLeftMouseUp,
                (RIGHT, True): Q.kCGEventRightMouseDown, (RIGHT, False): Q.kCGEventRightMouseUp}[button, down]
        self._mouse(kind, x, y, button, click=True)

    def _key(self, vk, up):
        Q = self.Q
        code = keys.MAC.get(vk)
        if code is None:
            return
        if vk == keys.VK_SHIFT:
            self._shift = not up
        e = Q.CGEventCreateKeyboardEvent(self._source, code, not up)
        flags = Q.kCGEventFlagMaskShift if self._shift else 0
        if vk in keys.FN_KEYS:
            flags |= Q.kCGEventFlagMaskSecondaryFn
        Q.CGEventSetFlags(e, flags)
        char = keys.CHAR.get(vk)
        if char and not self._shift:
            Q.CGEventKeyboardSetUnicodeString(e, len(char), char)
        self._post(e)

    @pooled
    def SendInput(self, n, ref, size):
        i = ref._obj
        with self._lock:
            if i.type == 1:
                self._key(int(i.ki.wScan), bool(i.ki.dwFlags & KEYUP))
                return n
            flags, dx, dy = int(i.mi.dwFlags), int(i.mi.dx), int(i.mi.dy)
            if flags & MOVE:
                if flags & ABSOLUTE:          # 0 .. 65535 over all screens
                    vx, vy, vw, vh = self._desktop()
                    self._move(vx + round(dx * max(1, vw - 1) / 65535), vy + round(dy * max(1, vh - 1) / 65535))
                else:
                    x, y = self._where()
                    self._move(x + dx, y + dy)
            for bit, button, down in ((LDOWN, LEFT, True), (LUP, LEFT, False),
                                      (RDOWN, RIGHT, True), (RUP, RIGHT, False)):
                if flags & bit:
                    self._click(button, down)
            if flags & WHEEL:
                data = int(i.mi.mouseData) & 0xFFFFFFFF
                notches = (data - 2 ** 32 if data >= 2 ** 31 else data) // 120
                self._post(self.Q.CGEventCreateScrollWheelEvent(
                    self._source, self.Q.kCGScrollEventUnitLine, 1, notches))
        return n

    def MapVirtualKeyW(self, code, kind):
        """Windows turns a key into a scan code first; here the key itself is passed on."""
        return code if code in keys.MAC else 0

    def GetAsyncKeyState(self, vk):
        Q, state = self.Q, self.Q.kCGEventSourceStateCombinedSessionState
        if vk in (1, 2):
            down = Q.CGEventSourceButtonState(state, vk - 1)
        else:
            code = keys.MAC.get(vk)
            down = code is not None and Q.CGEventSourceKeyState(state, code)
        return 0x8000 if down else 0

    def GetCursorPos(self, ref):
        x, y = self._where()
        ref._obj.x, ref._obj.y = int(x), int(y)
        return 1

    # ---- screens
    def displays(self):
        """[(x, y, w, h)], the main screen first."""
        err, ids, n = self.Q.CGGetActiveDisplayList(16, None, None)
        out = []
        for d in list(ids or ())[:n]:
            b = self.Q.CGDisplayBounds(d)
            out.append((int(b.origin.x), int(b.origin.y), int(b.size.width), int(b.size.height)))
        return sorted(out, key=lambda b: (b[0], b[1]) != (0, 0)) or [(0, 0, 1, 1)]

    def _desktop(self):
        ds = self.displays()
        x, y = min(d[0] for d in ds), min(d[1] for d in ds)
        return x, y, max(d[0] + d[2] for d in ds) - x, max(d[1] + d[3] for d in ds) - y

    def GetSystemMetrics(self, n):
        return self.displays()[0][2 + n] if n in (0, 1) else self._desktop()[n - 76]

    # ---- windows
    @pooled
    def _list(self, on_screen=True):
        """Windows from front to back."""
        now = time.monotonic()
        if on_screen and now - self._windows[0] < LIST_SECONDS:
            return self._windows[1]
        Q = self.Q
        option = (Q.kCGWindowListOptionOnScreenOnly if on_screen else Q.kCGWindowListOptionAll)
        out = []
        for w in Q.CGWindowListCopyWindowInfo(option | Q.kCGWindowListExcludeDesktopElements, Q.kCGNullWindowID) or ():
            b = w.get("kCGWindowBounds") or {}
            out.append(dict(id=int(w.get("kCGWindowNumber", 0)), pid=int(w.get("kCGWindowOwnerPID", 0)),
                            owner=str(w.get("kCGWindowOwnerName") or ""), layer=int(w.get("kCGWindowLayer", 0)),
                            alpha=float(w.get("kCGWindowAlpha", 1)),
                            box=tuple(int(round(b.get(k, 0))) for k in ("X", "Y", "Width", "Height"))))
        if on_screen:
            self._windows = (now, out)
        return out

    def forget(self):
        self._windows = (-1e9, [])
        self._bars.clear()

    def roblox(self):
        """The game's window as a dict (`shown` False: minimised or on another desktop), or None."""
        for shown in (True, False):
            mine = [w for w in self._list(shown) if w["owner"].strip().lower() in NAMES and w["layer"] == 0
                    and w["box"][2] >= 200 and w["box"][3] >= 150]
            if mine:
                return dict(max(mine, key=lambda w: w["box"][2] * w["box"][3]), shown=shown)
        return None

    def find_roblox_hwnd(self):
        w = self.roblox()
        return w["id"] if w else None

    def _by_id(self, hwnd):
        w = self.roblox()
        if w and w["id"] == hwnd:
            return w
        return next((dict(q, shown=True) for q in self._list() if q["id"] == hwnd), None)

    def IsIconic(self, hwnd):
        w = self._by_id(hwnd)
        return bool(w) and not w["shown"]

    def title_bar(self, w):
        """Height of the bar above the game: 0 in full screen."""
        key = (w["id"], w["box"][2:])
        got = self._bars.get(key)
        if got and time.monotonic() < got[1]:
            return got[0]
        from . import access
        bar = access.title_bar(w["pid"], w["box"])
        sure = bar is not None
        if not sure:
            covers = any(w["box"][:3] == d[:3] and w["box"][3] >= d[3] for d in self.displays())
            bar = 0 if covers else TITLE_BAR
        self._bars[key] = (bar, time.monotonic() + (30 if sure else 3))
        return bar

    def _client(self, hwnd):
        w = self._by_id(hwnd)
        if not w or not w["shown"]:
            return None
        x, y, width, height = w["box"]
        bar = min(self.title_bar(w), height)
        return x, y + bar, width, height - bar

    def GetClientRect(self, hwnd, ref):
        c = self._client(hwnd)
        r = ref._obj
        r.left = r.top = 0
        r.right, r.bottom = c[2:] if c else (0, 0)
        return int(c is not None)

    def ClientToScreen(self, hwnd, ref):
        c = self._client(hwnd)
        if c is None:
            return 0
        ref._obj.x += c[0]
        ref._obj.y += c[1]
        return 1

    def WindowFromPoint(self, pt):
        for w in self._list():
            x, y, width, height = w["box"]
            # the menu bar, the Dock and the mouse pointer have windows of their own from layer 20 up
            if 0 <= w["layer"] < 20 and w["alpha"] > 0.05 and x <= pt.x < x + width and y <= pt.y < y + height:
                return w["id"]
        return 0

    def GetAncestor(self, hwnd, kind):
        return hwnd

    def _title(self, hwnd):
        w = self._by_id(hwnd)
        return "" if not w else "Roblox" if w["owner"].strip().lower() in NAMES else w["owner"]

    def GetWindowTextLengthW(self, hwnd):
        return len(self._title(hwnd))

    def GetWindowTextW(self, hwnd, buf, n):
        buf.value = self._title(hwnd)[:n - 1]
        return len(buf.value)

    def GetForegroundWindow(self):
        from . import access
        pid = access.front_pid()
        w = self.roblox()
        if w and w["pid"] == pid:
            return w["id"]
        return next((q["id"] for q in self._list() if q["pid"] == pid), 0)

    def SetForegroundWindow(self, hwnd):
        from . import access
        w = self._by_id(hwnd) if hwnd else None
        return int(bool(w) and access.bring_forward(w["pid"]))
