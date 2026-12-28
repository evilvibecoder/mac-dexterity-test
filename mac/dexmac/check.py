"""Looks at the Mac parts one by one without fishing. Used by check_mac.py and by the app's Setup page.
Nothing here clicks, types or sends anything; pictures stay in the folder `out`."""
import platform
import time
import traceback
from pathlib import Path


def part(say, title, fn, *args):
    say(f"\n== {title}")
    try:
        return fn(say, *args)
    except Exception:
        say(traceback.format_exc(limit=4).replace(str(Path.home()), "~"))


def system(say):
    import tkinter
    from importlib.metadata import PackageNotFoundError, version
    from dexmac import capture
    say(f"macOS {platform.mac_ver()[0]}  {platform.machine()}  Python {platform.python_version()}  Tk {tkinter.TkVersion}")
    for p in ("mss", "numpy", "customtkinter", "pyobjc-core"):
        try:
            say(f"{p} {version(p)}")
        except PackageNotFoundError:              # the app doesn't carry every version number
            pass
    say(f"capture: {capture.backend()}")


def windows(say, W):
    for status, text in W.setup_report():
        say(f"[{status}] {text}")
    win = W.MAC.roblox()
    say(f"window {win and win['box']}  game {W.find_roblox_client_rect()}  screens {W.MAC.displays()}")
    try:
        import AppKit
        for s in AppKit.NSScreen.screens():
            say(f"screen scale {s.backingScaleFactor()}  colours {s.colorSpace().localizedName()}")
    except Exception as e:
        say(f"screen details: {e}")


def pictures(say, W, out):
    import mss
    import numpy as np
    from PIL import Image
    from dexmac import capture
    x, y, w, h = W.find_roblox_client_rect()
    box = {"left": x, "top": y, "width": w, "height": h}

    def save(sct, name):
        Image.fromarray(np.asarray(sct.grab(box))[:, :, 2::-1]).save(out / name)
    with mss.mss() as sct:
        t = time.perf_counter()
        img = np.asarray(sct.grab(box))[:, :, :3].copy()
        say(f"first picture after {time.perf_counter() - t:.2f} s, size {img.shape[1]}x{img.shape[0]} (should be {w}x{h})")
        save(sct, "game.png")
        stream = next(iter(capture.POOL.streams.values()), None)
        n0, busy, n, start = stream.count if stream else 0, 0.0, 0, time.perf_counter()
        while time.perf_counter() - start < 3:
            t = time.perf_counter()
            sct.grab(box)
            busy += time.perf_counter() - t
            n += 1
            time.sleep(0.02)                          # leave room for the window and the game
        dt = time.perf_counter() - start
        say(f"{busy / n * 1000:.1f} ms for a grab" + (f", {(stream.count - n0) / dt:.0f} new pictures a second" if stream else ""))
    if capture.backend() == "sck":
        import Quartz
        with capture.Grabber(pool=capture.Pool(Quartz.kCGColorSpaceSRGB)) as sct:
            save(sct, "game_srgb.png")
    return img


def text(say, img, out):
    from autofisch import screentext
    t = time.perf_counter()
    lines = screentext.read(img)
    say(f"{len(lines)} lines of text in {time.perf_counter() - t:.2f} s")
    (out / "text_read.txt").write_text("\n".join(f"{l.x},{l.y} {l.w}x{l.h}  {l.text}" for l in lines), encoding="utf-8")


def look(say, W, out):
    """Everything that needs no answer from the player."""
    out.mkdir(parents=True, exist_ok=True)
    part(say, "System", system)
    part(say, "Permissions and window", windows, W)
    if W.find_roblox_client_rect():
        img = part(say, "Pictures", pictures, W, out)
        if img is not None:
            part(say, "Text reader", text, img, out)
