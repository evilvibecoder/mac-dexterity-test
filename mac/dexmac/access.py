"""Permissions, the window in front and the title bar. Everything here asks macOS nicely: nothing is
granted or changed by the program, the player does that in System Settings."""
import functools

_activity = []


def pooled(fn):
    """Threads other than the main one must clean up after macOS calls themselves."""
    @functools.wraps(fn)
    def call(*args, **kw):
        import objc
        with objc.autorelease_pool():
            return fn(*args, **kw)
    return call


# ---- permissions
def can_record() -> bool:
    import Quartz
    return bool(Quartz.CGPreflightScreenCaptureAccess())


def can_control() -> bool:
    import ApplicationServices as A
    return bool(A.AXIsProcessTrusted())


def can_listen() -> bool:
    import Quartz
    return bool(Quartz.CGPreflightListenEventAccess())


def ask_permissions() -> None:
    """Shows the normal macOS questions for whatever is still missing."""
    import ApplicationServices as A
    import Quartz
    if not can_record():
        Quartz.CGRequestScreenCaptureAccess()
    if not can_control():
        A.AXIsProcessTrustedWithOptions({A.kAXTrustedCheckOptionPrompt: True})


def missing():
    return [name for ok, name in ((can_record(), "Screen Recording"), (can_control(), "Accessibility")) if not ok]


# ---- windows
def _get(element, name):
    import ApplicationServices as A
    err, value = A.AXUIElementCopyAttributeValue(element, name, None)
    return value if err == 0 else None


def _pair(element, name, kind):
    import ApplicationServices as A
    value = _get(element, name)
    if value is None:
        return None
    ok, got = A.AXValueGetValue(value, kind, None)
    return got if ok else None


def _app(pid):
    import ApplicationServices as A
    app = A.AXUIElementCreateApplication(pid)
    A.AXUIElementSetMessagingTimeout(app, 0.5)
    return app


@pooled
def title_bar(pid, box):
    """The round close button sits in the middle of the title bar. None = can't tell."""
    import ApplicationServices as A
    try:
        for win in _get(_app(pid), "AXWindows") or ():
            size = _pair(win, "AXSize", A.kAXValueCGSizeType)
            if size is None or abs(size.width - box[2]) > 2 or abs(size.height - box[3]) > 2:
                continue
            if _get(win, "AXFullScreen"):
                return 0
            button = _get(win, "AXCloseButton")
            if button is None:
                return None
            at = _pair(button, "AXPosition", A.kAXValueCGPointType)
            big = _pair(button, "AXSize", A.kAXValueCGSizeType)
            top = _pair(win, "AXPosition", A.kAXValueCGPointType)
            if at is None or big is None or top is None:
                return None
            bar = int(round(2 * (at.y + big.height / 2 - top.y)))
            return bar if 16 <= bar <= 60 else None
    except Exception:
        pass
    return None


@pooled
def front_pid() -> int:
    import AppKit
    app = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    return int(app.processIdentifier()) if app is not None else 0


@pooled
def bring_forward(pid) -> bool:
    """The Accessibility way: since macOS 14 a program may not simply activate another one."""
    import ApplicationServices as A
    try:
        app = _app(pid)
        ok = A.AXUIElementSetAttributeValue(app, "AXFrontmost", True) == 0
        win = _get(app, "AXMainWindow")
        if win is not None:
            A.AXUIElementPerformAction(win, "AXRaise")
        return ok
    except Exception:
        return False


# ---- keep macOS from slowing us down while Roblox is in front ("App Nap")
def stay_awake(fishing: bool) -> None:
    import Foundation as F
    options = F.NSActivityUserInitiatedAllowingIdleSystemSleep | (F.NSActivityLatencyCritical if fishing else 0)
    _activity.append(F.NSProcessInfo.processInfo().beginActivityWithOptions_reason_(options, "Dexterity"))


def rest() -> None:
    import Foundation as F
    if len(_activity) > 1:                    # the first one is for as long as the app is open
        F.NSProcessInfo.processInfo().endActivity_(_activity.pop())
