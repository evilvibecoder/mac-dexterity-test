"""Puts the Mac parts in place. Must run before anything imports `autofisch`.

The Windows files stay as they are. win32_utils.py asks Windows for "user32" while it is imported:
it gets our User32 instead, so its own logic (aiming, clicking, typing, hotkeys, zoom, graphics) is
the same code on both systems. Only what can't work that way is replaced below.
"""
import ctypes
import sys

from . import access, capture


def _import_win32_utils(user32):
    had = ctypes.__dict__.get("WinDLL")

    def dll(name, *args, **kw):
        if name == "user32":
            return user32
        raise OSError(f"{name} is not on a Mac")
    ctypes.WinDLL = dll
    try:
        import autofisch.win32_utils as W
    finally:
        if had is None:
            del ctypes.WinDLL
        else:
            ctypes.WinDLL = had
    return W


def install():
    done = sys.modules.get("autofisch.win32_utils")
    if done is not None:
        if hasattr(done, "MAC"):
            return done
        raise RuntimeError("dexmac.layer.install() must run before autofisch is imported")
    from .user32 import User32
    user32 = User32()
    W = _import_win32_utils(user32)
    W.MAC = user32
    W.find_roblox_hwnd = user32.find_roblox_hwnd
    W.setup_report = lambda: setup_report(W)
    W.begin_high_res_timer = lambda: access.stay_awake(True)
    W.end_high_res_timer = access.rest

    click_to_focus = W.ensure_roblox_cast_ready

    def ensure_roblox_cast_ready(rect):
        """Bring the game forward without a click first; the shared code clicks if that didn't do it."""
        if rect is not None and not W.is_roblox_foreground():
            user32.SetForegroundWindow(user32.find_roblox_hwnd())
            W.time.sleep(0.15)
        click_to_focus(rect)
    W.ensure_roblox_cast_ready = ensure_roblox_cast_ready

    from autofisch import screentext
    from .text import MacTextReader
    screentext.TextReader = MacTextReader
    capture.install()
    return W


def setup_report(W):
    """The Setup page's checks. Without permission macOS hands out pictures with only the wallpaper
    on them and ignores our clicks silently, so ask for the permissions themselves."""
    out = []
    where = "System Settings > Privacy & Security"
    for ok, name, why in ((access.can_record(), "Screen Recording", "see the game"),
                          (access.can_control(), "Accessibility", "click and press keys")):
        out.append(("ok", f"{name} is allowed") if ok else
                   ("bad", f"{name} is not allowed, so it can't {why}. Turn it on in {where}, then reopen Dexterity"))
    if not access.can_listen():
        out.append(("warn", f"If F6 / F7 don't work while Roblox is in front, also allow Input Monitoring in {where}"))
    win = W.MAC.roblox()
    if win is None:
        return out + [("bad", "Roblox isn't open (open Fisch in the Roblox app)")]
    if not win["shown"]:
        return out + [("bad", "Roblox is minimised or on another desktop - put it next to Dexterity")]
    rect = W.find_roblox_client_rect()
    if rect is None:
        return out + [("bad", "Roblox window is too small to read")]
    x, y, w, h = rect
    out.append(("warn", f"Roblox is small ({w}x{h}) - make it bigger, 1280x720 or more works best")
               if w < 1100 or h < 620 else ("ok", f"Roblox found: {w}x{h}"))
    bar = W.MAC.title_bar(win)
    out.append(("ok", f"Windowed (title bar {bar})" if bar else "Fullscreen"))
    if not any(x >= a and y >= b and x + w <= a + c and y + h <= b + d for a, b, c, d in W.MAC.displays()):
        out.append(("warn", "Part of Roblox is off-screen - move it fully onto one screen"))
    try:
        import mss
        import numpy as np
        with mss.mss() as sct:
            img = np.asarray(sct.grab({"left": x, "top": y, "width": w, "height": h}))[:, :, :3]
        out.append(("bad", "The picture of the screen is black") if float(img.mean()) < 3 else
                   ("ok", "Screen capture works"))
    except Exception as e:
        out.append(("bad", f"Screen capture failed: {e}"))
    front = W.is_roblox_foreground()
    out.append(("ok", "Roblox is focused") if front else
               ("warn", "Roblox isn't focused right now (Start focuses it for you)"))
    return out
