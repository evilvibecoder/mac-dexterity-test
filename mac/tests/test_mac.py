"""The Mac parts against a pretend macOS.   py mac/tests/test_mac.py [name ...]"""
import ast
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fakemac
from fakemac import MAC, ROOT, reset

W = fakemac.install()
from dexmac import access, app, capture, keys, layer                    # noqa: E402

TESTS = {}


def test(fn):
    TESTS[fn.__name__] = fn
    return fn


def eq(a, b, what=""):
    assert a == b, f"{what}: got {a!r}, expected {b!r}"


@test
def import_order():
    """The layer refuses to come too late, and every module really uses it."""
    code = ("import sys, types; sys.path[:0] = [r'%s', r'%s']; "
            "sys.modules['autofisch.win32_utils'] = types.ModuleType('w'); from dexmac import layer; layer.install()"
            % (ROOT, ROOT / "mac"))
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
    assert "must run before" in r.stderr, r.stderr
    import autofisch.angler, autofisch.appraise, autofisch.engine, autofisch.screentext, autofisch.state_machine   # noqa
    import mss
    assert W.user32 is W.MAC and W._winmm is None
    for m in (autofisch.engine, autofisch.appraise, autofisch.state_machine):
        assert m.ensure_roblox_cast_ready is W.ensure_roblox_cast_ready
        assert m.mss.mss is capture.Grabber
    assert autofisch.screentext.TextReader.__name__ == "MacTextReader" and mss.MSS is capture.Grabber


@test
def user32_complete():
    """Every user32 call in the shared code exists here (or its function is replaced)."""
    replaced = {"find_roblox_hwnd", "setup_report", "enable_dpi_awareness"}
    used = set()
    for name in ("win32_utils", "angler"):
        tree = ast.parse((ROOT / "autofisch" / f"{name}.py").read_text(encoding="utf-8"))
        for part in tree.body:
            if getattr(part, "name", None) not in replaced:
                used |= {n.attr for n in ast.walk(part) if isinstance(n, ast.Attribute)
                         and isinstance(n.value, ast.Name) and n.value.id == "user32"}
    lack = [n for n in sorted(used) if not hasattr(W.MAC, n)]
    assert used and not lack, lack


@test
def client_rect():
    reset()
    MAC.window("Finder", (0, 0, 900, 900), 1, 9)
    MAC.window("RobloxStudio", (0, 0, 1900, 1000), 2, 8)
    MAC.window(box=(100, 60, 1280, 748))
    MAC.window(box=(110, 70, 300, 200), ident=12)
    eq(W.find_roblox_hwnd(), 11)
    eq(W.find_roblox_client_rect(), (100, 88, 1280, 720), "28 title bar")
    W.MAC.forget(); MAC.bar = 32
    eq(W.find_roblox_client_rect(), (100, 92, 1280, 716), "32 title bar")
    W.MAC.forget(); MAC.bar = None
    eq(W.find_roblox_client_rect(), (100, 88, 1280, 720), "no answer")
    W.MAC.forget(); MAC.bar = 28; MAC.windows = []; MAC.full = True
    MAC.window(box=(0, 38, 1512, 944))
    eq(W.find_roblox_client_rect(), (0, 38, 1512, 944), "full screen under a notch")
    W.MAC.forget(); MAC.full, MAC.bar = False, None; MAC.windows = []
    MAC.window(box=(0, 0, 4000, 2500))
    eq(W.find_roblox_client_rect(), (0, 0, 4000, 2500), "full screen, no answer")
    W.MAC.forget(); MAC.windows = []; MAC.window(shown=False)
    assert W.find_roblox_hwnd() == 11 and W.find_roblox_client_rect() is None and W.user32.IsIconic(11)
    W.MAC.forget(); MAC.windows = []
    assert W.find_roblox_hwnd() is None and W.find_roblox_client_rect() is None


@test
def mouse_places():
    """Absolute places survive Windows' 0..65535 numbers exactly, also left of the main screen."""
    reset()
    MAC.displays = {1: (0, 0, 1512, 982), 2: (-1920, -200, 1920, 1080)}
    for p in [(0, 0), (1511, 981), (-1920, -200), (-1, 5), (733, 401), (1, 880)] + \
            [(x, x % 900) for x in range(-1900, 1500, 7)]:
        W.move_cursor(*p)
        eq(tuple(map(int, MAC.events[-1].at)), p)
        eq(W.get_cursor_pos(), p)
    eq(W.get_primary_screen_size(), (1512, 982))


@test
def clicks():
    reset(); MAC.late = True                 # the move hasn't arrived when the click is made
    MAC.cursor = (5.0, 5.0)
    W.move_and_click(300, 200, 0)
    kinds = [e.kind for e in MAC.events]
    eq(kinds, [5, 5, 5, 5, 1, 2])
    down, up = MAC.events[-2:]
    eq((down.at, up.at), ((301.0, 200.0),) * 2, "clicks where it moved to")
    eq(down.fields[0], up.fields[0], "same click number"); eq((down.fields[1], up.fields[1]), (1, 1))
    eq((MAC.events[0].fields[4], MAC.events[0].fields[5]), (295, 195), "how far it moved")
    n = down.fields[0]
    W.mouse_down(); W.move_cursor(310, 210); W.right_down(); W.right_up(); W.mouse_up()
    drag = [e for e in MAC.events[6:] if e.kind == 6]
    assert drag and MAC.events[-1].kind == 2 and MAC.events[6 + 2].fields[0] == n + 1
    assert W.is_lmb_physically_down() is False
    MAC.buttons.add(0)
    assert W.is_lmb_physically_down() is True


@test
def key_mapping():
    # from Apple's list of key numbers (HIToolbox/Events.h, kVK_...)
    apple = {"A": 0, "S": 1, "E": 14, "G": 5, "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26,
             "8": 28, "9": 25, "0": 29}
    for c, n in apple.items():
        eq(keys.MAC[ord(c)], n, c)
    for vk, n in {W.VK_RETURN: 36, 0x08: 51, 0x20: 49, W.VK_OEM_5: 42, W.VK_OEM_2: 44, W.VK_OEM_1: 41, W.VK_OEM_3: 50,
                  0xDE: 39, 0xBD: 27, 0xBE: 47, 0xBC: 43, 0x74: 96, 0x75: 97, 0x76: 98, 0x77: 100, 0x79: 109}.items():
        eq(keys.MAC[vk], n, hex(vk))
    eq(len(set(keys.MAC.values())), len(keys.MAC), "no number twice")
    eq(len([c for c in keys.MAC if 65 <= c <= 90]), 26)
    reset()
    W.key_tap(ord("E"), 0); W.key_tap(0xFE, 0); W.key_tap(0x32, 0)
    eq([(e.code, e.down, e.text, e.flags) for e in MAC.events],
       [(14, True, "e", 0), (14, False, "e", 0), (19, True, "2", 0), (19, False, "2", 0)])
    reset(); W.lower_roblox_graphics(1)
    shift, fn = 131072, 8388608
    eq([(e.code, e.down, e.flags) for e in MAC.events],
       [(56, True, shift), (109, True, shift | fn), (109, False, shift | fn), (56, False, 0)])
    reset(); W.mouse_wheel(2); W.mouse_wheel(-3)
    eq([e.amount for e in MAC.events], [2, -3])


@test
def picked_keys():
    """All keys of the Keybinds page work on a Mac and are found by their Tk name."""
    fm = fisch()
    lack = [n for vk, n in fm.KEY_NAMES.items() if vk not in keys.MAC]
    assert not lack, lack
    names = {keys.from_tk(k) for k in keys._NAMES}
    assert set(fm.KEY_NAMES) <= names, set(fm.KEY_NAMES) - names


@test
def hotkeys():
    reset()
    MAC.keys.add(98)
    h = W.HotkeyPoller((0x75, 0x76)); time.sleep(0.1); h.poll()
    MAC.keys.clear(); time.sleep(0.1); eq(h.poll(), [])
    MAC.keys.add(97); time.sleep(0.1); MAC.keys.clear(); time.sleep(0.05)
    eq(h.poll(), [0x75], "F6 once")


@test
def focus():
    reset(); MAC.window("Dexterity", (0, 0, 700, 700), 1, 77, layer=3); MAC.window(); MAC.front = 77
    rect = W.find_roblox_client_rect()
    assert not W.is_roblox_foreground()
    W.ensure_roblox_cast_ready(rect)
    assert W.is_roblox_foreground() and not [e for e in MAC.events if e.kind == 1], "forward without a click"
    x, y = W.get_cursor_pos()
    assert x > 700 or y > 700, "not under Dexterity's own window"
    MAC.events.clear(); W.ensure_roblox_cast_ready(rect)
    eq(MAC.events, [], "nothing to do")
    MAC.front, MAC.activates = 77, False
    W.ensure_roblox_cast_ready(rect)
    eq(len([e for e in MAC.events if e.kind == 1]), 1, "clicks when macOS refuses")


@test
def text_boxes():
    from autofisch import screentext
    reset()
    MAC.lines = [("low", 0.5, 0.1, 0.25, 0.1), (" Snook ", 0.1, 0.8, 0.2, 0.1), ("", 0, 0, 1, 1)]
    img = np.zeros((100, 400, 3), np.uint8); img[:, :, 0] = 200          # blue in BGR
    seen = []
    MAC.reader = lambda pic: seen.append(pic) or MAC.lines
    for scale in (1, 2, 3):
        got = screentext.read(img, scale)
        eq([(l.text, l.x, l.y, l.w, l.h) for l in got], [("Snook", 40, 10, 80, 10), ("low", 200, 80, 100, 10)], scale)
        eq(seen[-1].shape, (100 * scale, 400 * scale, 3)); eq(tuple(seen[-1][0, 0]), (0, 0, 200), "colours")
    eq(got[0].center, (80, 15))
    screentext.read(np.zeros((1400, 900, 4), np.uint8))
    assert MAC.request.set["MinimumTextHeight"] <= 7 / 1400 and MAC.request.set["UsesLanguageCorrection"] is False
    eq(screentext.read(np.zeros((5, 50, 3), np.uint8)), []); eq(screentext.available(), None)
    assert MAC.pools, "cleans up in threads"


def paint(ident, w, h):
    y, x = np.mgrid[0:h, 0:w]
    return np.dstack([x % 251, y % 241, np.full_like(x, ident * 50), np.full_like(x, 255)]).astype(np.uint8)


@test
def pictures():
    import mss
    reset(); MAC.screen = paint
    MAC.displays = {1: (0, 0, 900, 600), 2: (-500, 100, 500, 400)}
    with mss.mss() as sct:
        shot = sct.grab({"left": 100, "top": 50, "width": 300, "height": 200})
        eq((shot.width, shot.height, len(shot.bgra)), (300, 200, 300 * 200 * 4))
        assert (np.asarray(shot) == paint(1, 900, 600)[50:250, 100:400]).all(), "padding removed"
        with mss.MSS() as other:
            other.grab({"left": 0, "top": 0, "width": 5, "height": 5})
        eq(len(MAC.streams), 1, "shared"); assert MAC.streams[0].running
        a = np.asarray(sct.grab({"left": -50, "top": 90, "width": 100, "height": 20}))
        assert (a[10:, :50] == paint(2, 500, 400)[:10, 450:]).all() and (a[:, 50:] == paint(1, 900, 600)[90:110, :50]).all()
        assert not a[:10, :50].any(), "black where there is no screen"
        MAC.screen = lambda i, w, h: np.full((h, w, 4), 9, np.uint8)
        MAC.streams[0].push()
        eq(int(np.asarray(sct.grab({"left": 0, "top": 0, "width": 4, "height": 4})).max()), 9, "newest picture")
        eq(MAC.streams[0].last.locks, [])
        MAC.streams[0].out.stream_didStopWithError_(None, "sleep")
        sct.grab({"left": 0, "top": 0, "width": 4, "height": 4})
        MAC.displays[1] = (0, 0, 800, 500); capture._seen = (-1e9, [])
        eq(sct.grab({"left": 0, "top": 0, "width": 4, "height": 4}).width, 4)
        eq(MAC.streams[-1].c.Width, 800, "new resolution"); eq(MAC.streams[-1].c.ShowsCursor, False)
        eq(len(sct.monitors), 3)
    assert not any(s.running for s in MAC.streams), "off when nobody looks"
    MAC.record = False
    try:
        with mss.mss() as sct:
            sct.grab({"left": 0, "top": 0, "width": 4, "height": 4})
    except OSError as e:
        assert "not allowed" in str(e)
    else:
        raise AssertionError("no permission must be an error")


@test
def report():
    reset(); MAC.screen = lambda i, w, h: np.full((h, w, 4), 90, np.uint8)
    MAC.window(); MAC.front = 500
    rows = W.setup_report()
    assert all(s == "ok" for s, _ in rows), rows
    MAC.record = MAC.control = False
    eq([s for s, _ in W.setup_report()][:2], ["bad", "bad"])
    eq(access.missing(), ["Screen Recording", "Accessibility"])
    access.ask_permissions(); eq(MAC.asked, ["record", "control"])
    W.MAC.forget(); MAC.windows[0]["shown"] = False
    assert "minimised" in W.setup_report()[-1][1]
    W.begin_high_res_timer(); access.stay_awake(False); W.end_high_res_timer(); eq(len(MAC.activity), 1)
    access._activity.clear()


_fm = []


def fisch():
    if not _fm:
        import tempfile
        _fm.append(app.prepare(Path(tempfile.mkdtemp(prefix="dexmac_"))))
    return _fm[0]


@test
def files_and_app():
    fm = fisch()
    eq(fm.VERSION, app.VERSION)
    assert fm.IS_WIN and ROOT not in fm.SETTINGS.parents and ROOT not in fm.DEBUG_DIR.parents
    eq({fm.SETTINGS.parent, fm.UI_FILE.parent, fm.CUSTOM_DIR.parent}, {fm.BASE_DIR})
    assert any((d / "fish_mask.png").exists() for d in fm.ASSET_DIRS)
    M = app.make_app(fm)
    for name in ("start", "_key_pressed", "build_hud", "open_debug"):
        assert hasattr(fm.App, name), name
    reset(); MAC.control = False
    said = []
    old, fm.messagebox = fm.messagebox, type("B", (), {"showwarning": staticmethod(lambda *a, **k: said.append(a))})
    try:
        M.start(type("A", (), {"root": None})())
    finally:
        fm.messagebox = old
    assert "Accessibility" in said[0][1] and "Screen Recording" not in said[0][1]


@test
def windows_files_unchanged():
    r = subprocess.run(["git", "diff", "--stat", "beta", "--", ".", ":(exclude)mac"], cwd=ROOT, capture_output=True, text=True)
    eq((r.returncode, r.stdout), (0, ""))


def main():
    bad = 0
    for name in sys.argv[1:] or TESTS:
        try:
            TESTS[name]()
            print("ok  ", name)
        except Exception:
            bad += 1
            print("FAIL", name, traceback.format_exc()[-1200:])
    print(f"{len(sys.argv[1:] or TESTS) - bad} passed, {bad} failed")
    return bad


if __name__ == "__main__":
    import os
    code = main()
    sys.stdout.flush()
    os._exit(1 if code else 0)
