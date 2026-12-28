"""Tries the Mac parts on a real macOS without Roblox. For the build machine: it moves the mouse, clicks
and types into a window of its own, so don't start it on a computer you are using.
MUST = has to work in every build. The rest depends on what the machine allows and is only written down."""
import sys
import time
import traceback
from pathlib import Path

MUST, MAY = "must", "may"


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    log = open(out / "selftest.txt", "w", encoding="utf-8")
    bad = []

    def say(text):
        print(text, file=log, flush=True)
        if sys.stdout:
            print(text, flush=True)

    def step(kind, name, fn):
        try:
            say(f"ok    {name}: {fn()}")
        except Exception:
            say(f"{'FAIL ' if kind == MUST else 'no   '} {name}: {traceback.format_exc(limit=-5)}")
            if kind == MUST:
                bad.append(name)

    from . import access, app, check
    check.part(say, "System", check.system)
    fm = app.prepare(out / "home")
    app.show_folder = lambda path: None
    import autofisch.win32_utils as W
    mac = W.MAC
    say(f"allowed: record {access.can_record()}  control {access.can_control()}  listen {access.can_listen()}")

    def windows():
        return f"screens {mac.displays()}, {len(mac._list())} windows, front {access.front_pid()}, Roblox {W.find_roblox_hwnd()}"
    step(MUST, "windows", windows)
    step(MUST, "report", lambda: W.setup_report())
    step(MUST, "key state", lambda: (W.is_lmb_physically_down(), mac.GetAsyncKeyState(0x76)))

    def nap():
        access.stay_awake(False)
        W.begin_high_res_timer()
        W.end_high_res_timer()
        return len(access._activity)
    step(MUST, "stay awake", nap)

    def text():
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
        from autofisch import screentext
        im = Image.new("RGB", (900, 700), "#203040")
        ImageDraw.Draw(im).text((300, 500), "Giant Snook 23.3Kg", fill="white", font=ImageFont.load_default(26))
        t = time.perf_counter()
        got = screentext.read(np.asarray(im)[:, :, ::-1])
        first, t = time.perf_counter() - t, time.perf_counter()
        for _ in range(3):
            screentext.read(np.asarray(im)[:, :, ::-1])
        assert len(got) == 1 and "Snook" in got[0].text, got
        assert abs(got[0].x - 300) < 12 and abs(got[0].y - 505) < 15, got
        return got, f"first {first:.2f} s, then {(time.perf_counter() - t) / 3:.2f} s"
    step(MUST, "text reader", text)

    def pictures():
        import mss
        import numpy as np
        from PIL import Image
        x, y, w, h = mac.displays()[0]
        with mss.mss() as sct:
            t = time.perf_counter()
            img = np.asarray(sct.grab({"left": x, "top": y, "width": w, "height": h}))
            first, n, t = time.perf_counter() - t, 0, time.perf_counter()
            while time.perf_counter() - t < 2:
                sct.grab({"left": x, "top": y, "width": 800, "height": 600})
                n += 1
        Image.fromarray(img[:, :, 2::-1]).save(out / "screen.png")
        assert img.shape[:2] == (h, w) and img[:, :, :3].std() > 1, (img.shape, img.std())
        return f"{w}x{h}, first after {first:.2f} s, {n / 2:.0f} grabs a second"
    step(MUST, "pictures", pictures)

    window = []

    def run(sec, until=lambda: False):
        """Runs the window as the real program does (other threads may only talk to a running mainloop)."""
        root, end, going = window[0].root, time.time() + sec, [None]

        def look():
            if time.time() > end or until():
                root.quit()
            going[0] = root.after(20, look)
        look()
        while time.time() < end and not until():
            root.mainloop()
        root.after_cancel(going[0])

    def opened():
        window.append(app.make_app(fm)())
        a = window[0]
        run(4)
        for page in ("Setup", "Tuning", "Keybinds", "Home"):
            a.show(page)
            run(0.2)
        a.run_setup_check()
        saved = lambda: "Report saved" in "".join(a.log_lines)
        run(12, saved)
        assert saved(), a.log_lines[-3:]
        a.hud.deiconify()
        run(0.3)
        a.hud.withdraw()
        return a.log_lines[-4:]
    step(MUST, "app window", opened)

    def places():
        """What is in the picture is where the mouse numbers say, and it is new."""
        import mss
        import numpy as np
        import tkinter as tk
        from PIL import Image
        top = tk.Toplevel(window[0].root, bg="#00ff00")
        top.overrideredirect(True)
        top.geometry("300x200+350+250")
        top.attributes("-topmost", True)
        window[0].root.attributes("-topmost", False)
        top.lift()
        said = []
        with mss.mss() as sct:
            for colour, main in (("#00ff00", 1), ("#ff0000", 2), ("#0000ff", 0)):
                top.configure(bg=colour)
                run(0.6)
                x, y, w, h = mac.displays()[0]
                whole = np.asarray(sct.grab({"left": x, "top": y, "width": w, "height": h}))
                Image.fromarray(whole[:, :, 2::-1]).save(out / f"places{main}.png")
                img = np.asarray(sct.grab({"left": 300, "top": 200, "width": 400, "height": 300}))[:, :, :3].astype(int)
                on = (img.argmax(axis=2) == main) & (img.max(axis=2) - np.median(img, axis=2) > 100)
                ys, xs = np.flatnonzero(on.mean(axis=1) > .5), np.flatnonzero(on.mean(axis=0) > .4)
                said.append((colour, img[150, 200, ::-1].tolist(), xs[[0, -1]].tolist() if len(xs) else None,
                             ys[[0, -1]].tolist() if len(ys) else None))
        top.destroy()
        for _, _, xs, ys in said:
            assert xs and ys and abs(xs[0] - 50) < 3 and abs(xs[1] - 349) < 3 and abs(ys[0] - 50) < 3 and abs(ys[1] - 249) < 3, said
        return said

    def real_input():
        """A window of our own must get what a player's mouse and keyboard would send."""
        import tkinter as tk
        got = []
        top = tk.Toplevel(window[0].root)
        top.geometry("400x300+200+200")
        top.attributes("-topmost", True)
        top.bind("<ButtonPress-1>", lambda e: got.append(("down", e.x_root, e.y_root)))
        top.bind("<ButtonRelease-1>", lambda e: got.append(("up", e.x_root, e.y_root)))
        top.bind("<KeyPress>", lambda e: got.append(("key", e.keysym)))
        top.bind("<MouseWheel>", lambda e: got.append(("wheel", e.delta)))

        wait = run
        wait(1)
        access.bring_forward(__import__("os").getpid())
        top.focus_force()
        wait(0.5)
        W.move_and_click(400, 350)
        wait(0.5)
        at = W.get_cursor_pos()
        top.focus_force()
        for vk in (0x45, 0x32, 0x0D, 0xDC, 0x08):
            W.key_tap(vk)
            wait(0.15)
        W.mouse_wheel(1)
        wait(0.5)
        top.destroy()
        assert abs(at[0] - 401) <= 1 and at[1] == 350, at
        assert ("down", 401, 350) in got and ("up", 401, 350) in got, got
        assert [k[1] for k in got if k[0] == "key"] == ["e", "2", "Return", "backslash", "BackSpace"], got
        return got
    if window:
        step(MAY, "pictures are new and in place", places)
        step(MUST, "real mouse and keys", real_input)
        step(MUST, "close", window[0].close)
    say(f"\n{'FAILED: ' + ', '.join(bad) if bad else 'ALL THAT MUST WORK WORKS'}")
    log.close()
    return 1 if bad else 0
