"""Checks the Mac parts one by one, without fishing, and writes what it found into mac/Dexterity_check.
It never clicks and never types. It moves the mouse once, and only if you say yes."""
import platform
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
OUT = HERE / "Dexterity_check"
LINES = []


def say(text=""):
    print(text, flush=True)
    LINES.append(text)


def part(title, fn, *args):
    say(f"\n== {title}")
    try:
        return fn(*args)
    except Exception:
        say(traceback.format_exc(limit=4).replace(str(Path.home()), "~"))


def yes(question):
    return input(question + " (y/n) ").strip().lower().startswith("y")


def system():
    import tkinter
    from importlib.metadata import version
    from dexmac import capture
    say(f"macOS {platform.mac_ver()[0]}  {platform.machine()}  Python {platform.python_version()}  Tk {tkinter.TkVersion}")
    say("  ".join(f"{p} {version(p)}" for p in ("mss", "numpy", "customtkinter", "pyobjc-core")))
    say(f"capture: {capture.backend()}")


def windows(W):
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


def pictures(W):
    import mss
    import numpy as np
    from PIL import Image
    from dexmac import capture
    x, y, w, h = W.find_roblox_client_rect()
    box = {"left": x, "top": y, "width": w, "height": h}

    def save(sct, name):
        Image.fromarray(np.asarray(sct.grab(box))[:, :, 2::-1]).save(OUT / name)
    with mss.mss() as sct:
        t = time.perf_counter()
        img = np.asarray(sct.grab(box))[:, :, :3].copy()
        say(f"first picture after {time.perf_counter() - t:.2f} s, size {img.shape[1]}x{img.shape[0]} (should be {w}x{h})")
        save(sct, "game.png")
        stream = next(iter(capture.POOL.streams.values()), None)
        n0, n, t = stream.count if stream else 0, 0, time.perf_counter()
        while time.perf_counter() - t < 3:
            sct.grab(box)
            n += 1
        dt = time.perf_counter() - t
        say(f"{n / dt:.0f} grabs a second" + (f", {(stream.count - n0) / dt:.0f} new pictures a second" if stream else ""))
    if capture.backend() == "sck":
        import Quartz
        with capture.Grabber(pool=capture.Pool(Quartz.kCGColorSpaceSRGB)) as sct:
            save(sct, "game_srgb.png")
    return img


def text(img):
    from autofisch import screentext
    t = time.perf_counter()
    lines = screentext.read(img)
    say(f"{len(lines)} lines of text in {time.perf_counter() - t:.2f} s")
    (OUT / "text_read.txt").write_text("\n".join(f"{l.x},{l.y} {l.w}x{l.h}  {l.text}" for l in lines), encoding="utf-8")


def stop_key(W):
    keys = W.HotkeyPoller((0x75, 0x76))
    print("Click into Roblox, then press F7 there (on a MacBook: hold fn and press F7). You have 15 seconds.")
    end = time.time() + 15
    while time.time() < end:
        got = keys.poll()
        if 0x76 in got:
            say("F7 was seen, Roblox in front: " + str(W.is_roblox_foreground()))
            return
        time.sleep(0.05)
    say("F7 was NOT seen")


def mouse(W):
    if not yes("Move the mouse to the middle of the Roblox window and back? It doesn't click."):
        say("skipped")
        return
    x, y, w, h = W.find_roblox_client_rect()
    old, want = W.get_cursor_pos(), (x + w // 2, y + h // 2)
    W.move_cursor(*want)
    time.sleep(0.5)
    say(f"wanted {want}, mouse is at {W.get_cursor_pos()}")
    W.move_cursor(*old)


def main():
    if sys.platform != "darwin":
        sys.exit("This check is for a Mac.")
    from dexmac import access, layer
    W = layer.install()
    OUT.mkdir(exist_ok=True)
    print("Open Fisch in Roblox (a window, not full screen) and keep it in sight next to this one.")
    access.ask_permissions()
    lack = access.missing()
    if lack:
        print("\nAllow " + " and ".join(lack) + " for Terminal in System Settings > Privacy & Security,")
        print("quit Terminal completely (Cmd+Q) and run this check again.")
    input("Press Return to go on. ")
    part("System", system)
    part("Permissions and window", windows, W)
    if W.find_roblox_client_rect():
        img = part("Pictures", pictures, W)
        if img is not None:
            part("Text reader", text, img)
        part("Mouse", mouse, W)
    part("Stop key", stop_key, W)
    (OUT / "report.txt").write_text("\n".join(LINES), encoding="utf-8")
    print(f"\nSaved in {OUT}\nThe pictures and text_read.txt show your game (and Roblox name): look at them before you send them.")


if __name__ == "__main__":
    main()
