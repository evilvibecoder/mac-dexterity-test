"""Checks the Mac parts one by one, without fishing, and writes what it found into mac/Dexterity_check.
It never clicks and never types. It moves the mouse once, and only if you say yes."""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
OUT = HERE / "Dexterity_check"
LINES = []


def say(text=""):
    print(text, flush=True)
    LINES.append(text)


def yes(question):
    return input(question + " (y/n) ").strip().lower().startswith("y")


def stop_key(say, W):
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


def mouse(say, W):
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
    from dexmac import access, check, layer
    W = layer.install()
    print("Open Fisch in Roblox (a window, not full screen) and keep it in sight next to this one.")
    access.ask_permissions()
    lack = access.missing()
    if lack:
        print("\nAllow " + " and ".join(lack) + " for Terminal in System Settings > Privacy & Security,")
        print("quit Terminal completely (Cmd+Q) and run this check again.")
    input("Press Return to go on. ")
    check.look(say, W, OUT)
    if W.find_roblox_client_rect():
        check.part(say, "Mouse", mouse, W)
    check.part(say, "Stop key", stop_key, W)
    (OUT / "report.txt").write_text("\n".join(LINES), encoding="utf-8")
    print(f"\nSaved in {OUT}\nThe pictures and text_read.txt show your game (and Roblox name): look at them before you send them.")


if __name__ == "__main__":
    main()
