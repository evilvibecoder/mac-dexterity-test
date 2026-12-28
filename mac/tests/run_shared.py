"""Runs the older tests (tests/) with the Mac layer underneath instead of Windows.

    py mac/tests/run_shared.py test_engine [test name ...]
    py mac/tests/run_shared.py test_reel
    py mac/tests/run_shared.py test_app

The fake game then only sees what comes out as a macOS event, so a fish that is caught here was
caught through the Mac mouse and keyboard code. Text pictures are read by Windows' own reader, but
handed over the way Apple's reader does (parts of the picture, counted from the bottom left)."""
import os
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fakemac
from fakemac import MAC, ROOT


def windows_reader():
    """Windows' text reader from the untouched class, as the pretend Vision."""
    import autofisch.screentext as T
    import threading
    kept = threading.local()

    def read(rgb):
        if not hasattr(kept, "r"):
            kept.r = WindowsReader()
        h, w = rgb.shape[:2]
        return [(l.text, l.x / w, 1 - (l.y + l.h) / h, l.w / w, l.h / h) for l in kept.r.read(rgb[:, :, ::-1], 1)]
    # the class was replaced in the module: get it from the file again
    import types
    m = types.ModuleType("windows_screentext")
    sys.modules[m.__name__] = m
    exec(compile(Path(T.__file__).read_text(encoding="utf-8"), T.__file__, "exec"), m.__dict__)
    WindowsReader = m.TextReader
    return read


def record(e):
    import autofisch
    import time
    kind, data = fakemac.as_windows(e)
    W = sys.modules["autofisch.win32_utils"]
    if kind == "mouse" and data[0] & 0x8000:                    # back to Windows' numbers
        vx, vy, vw, vh = W.MAC._desktop()
        data = (data[0], round((data[1] - vx) * 65535 / (vw - 1)), round((data[2] - vy) * 65535 / (vh - 1)), 0)
    autofisch.SAFETY.events.append((time.time(), kind, data))


def setup():
    W = fakemac.install()
    MAC.sinks.append(record)
    MAC.reader = windows_reader()
    return W


def wire_simulator():
    """The fake game listens to macOS events only."""
    import fakegame

    def join(inner, sim):
        def feel(e):
            kind, data = fakemac.as_windows(e)
            if kind == "key":
                sim.on_key(data[1], bool(data[2] & 2))
            elif data[0] & 0x8000:
                sim.cursor = (data[1], data[2])
            else:
                sim.on_mouse(*data)
        MAC.sinks[:] = [record, feel]
        MAC.buttons.clear()
        inner._last = None
        return inner
    fakegame._User32 = join


W = setup()


def one(name):
    import test_engine
    wire_simulator()
    return test_engine.run_one(name)


if __name__ == "__main__":
    which, rest = sys.argv[1], sys.argv[2:]
    if which == "test_engine":
        import time
        from concurrent.futures import ProcessPoolExecutor
        import test_engine
        t0 = time.time()
        names = rest or list(test_engine.TESTS)
        with ProcessPoolExecutor(max(2, min(8, (os.cpu_count() or 4) - 2)), max_tasks_per_child=1) as ex:
            got = list(ex.map(one, names))
        for name, ok, info, sec in got:
            print(f"{'ok  ' if ok else 'FAIL'} {name:32s} {sec:5.1f}s  {info}")
        bad = sum(not r[1] for r in got)
        print(f"{len(got) - bad}/{len(got)} passed in {time.time() - t0:.0f} s")
        sys.exit(1 if bad else 0)
    if which == "test_app" and rest[:1] != ["--worker"]:          # one process for each
        import re
        import subprocess
        from concurrent.futures import ThreadPoolExecutor
        text = (ROOT / "tests" / "test_app.py").read_text(encoding="utf-8")
        names = rest or re.findall(r"^@\w+[^\n]*\ndef (\w+)\(", text, re.M)

        def alone(name):
            r = subprocess.run([sys.executable, "-B", __file__, which, "--worker", name], capture_output=True,
                               text=True, encoding="utf-8", errors="replace")
            lines = [q for q in r.stdout.splitlines() if q.startswith(("  FAIL", "RESULT")) or "callback errors" in q]
            return name, r.returncode, lines
        with ThreadPoolExecutor(3) as ex:
            got = list(ex.map(alone, names))
        for name, code, lines in got:
            print("ok  " if code == 0 else "FAIL", name, "|", "  ".join(lines)[:400])
        print(f"{sum(g[1] == 0 for g in got)}/{len(got)} passed")
        sys.exit(any(g[1] for g in got))
    if which == "test_app":                       # the whole window, as the Mac class; hidden, like always
        import tempfile
        from types import SimpleNamespace as NS
        from dexmac import app, keys
        MAC.window()                              # Roblox is open and in front
        MAC.front = 500
        app.show_folder = lambda path: None
        fm = app.prepare(Path(tempfile.mkdtemp(prefix="dexmac_")))

        class Tested(app.make_app(fm)):
            def _key_pressed(self, e):            # the test gives Windows' number, a Mac gives a name
                name = next((k for k, v in keys._NAMES.items() if v == e.keycode), "a")
                super()._key_pressed(NS(keycode=99999, keysym=name))
        fm.App = Tested
    sys.argv = [str(ROOT / "tests" / f"{which}.py")] + rest
    runpy.run_path(sys.argv[0], run_name="__main__")
