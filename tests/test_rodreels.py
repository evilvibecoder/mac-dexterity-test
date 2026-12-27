"""Whole catches with the rods that have a minigame of their own: Bellona's Waraxe (two reels at once,
one per mouse button) and Stellarwave Melody (Zodiac Wheel). The game is simulated, no real input."""
import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import test_stellar as TS
import test_waraxe as TW
from fakegame import Sim
from autofisch import win32_utils as W
from autofisch.stellar import STELLAR_MODE
from autofisch.waraxe import WAR_MODE
from test_engine import Rig, eq, fish

TESTS = {}


class WarSim(Sim):
    """Two fish per bite, like Bellona's Waraxe; single = only one of them (0 left, 1 right)."""
    single, rmb, war_w = None, False, 0.5
    right_clicks = 0

    def start_reel(self):
        super().start_reel()
        _, _, w, h = self.rect
        self.g = TW.Game(w, h, seed=self.casts, bar_w=self.war_w, single=self.single)
        self.ends = []

    def reel_step(self, dt, t):
        g = self.g
        g.s[0].down, g.s[1].down = self.lmb, self.rmb
        g.step(dt)
        if all(s.done is not None for s in g.s):
            got = [s.done[1] for s in g.s if s.done[1] is not None]
            self.won += sum(got)
            self.fled += len(got) - sum(got)
            self.reel_inside.append(min(s.inside_n[0] / max(1, s.inside_n[1]) for s in g.s if s.done[1] is not None))
            self.go("idle")

    def on_mouse(self, flags, dx, dy, data):
        super().on_mouse(flags, dx, dy, data)
        if flags & W.MOUSEEVENTF_RIGHTDOWN:
            self.rmb = True
            self.right_clicks += 1
        if flags & W.MOUSEEVENTF_RIGHTUP:
            self.rmb = False

    def draw(self, out, ox, oy, rw, rh):
        if self.phase != "reel":
            return super().draw(out, ox, oy, rw, rh)
        self.phase = "none"
        super().draw(out, ox, oy, rw, rh)
        self.phase = "reel"
        a, b = max(0, self.g.y0 - oy), min(out.shape[0], self.g.y1 - oy)
        if b > a:
            out[a:b] = self.g.shot()[a + oy - self.g.y0:b + oy - self.g.y0, ox:ox + out.shape[1]]


class StarSim(Sim):
    """Stellarwave Melody: the wheel runs for the first five seconds of every reel."""
    WHEEL = 5.0

    def start_reel(self):
        super().start_reel()
        _, _, w, h = self.rect
        lit = self.g.lit if hasattr(self, "g") else 0
        self.old = getattr(self, "old", []) + ([self.g] if hasattr(self, "g") else [])
        g = self.g = TS.Game(w, h, lit=lit, seed=self.casts, bar=.72)
        g.fish, g.bar_c = (lambda t: self.fish), (lambda t: self.bar)
        self.bar_w = .72

    def reel_step(self, dt, t):
        el = t - self.phase_t
        if el < 1.7:                                   # bar and fish stand still while the signs come up
            self._in[0] += 1
            self._in[1] += 1
        else:
            super().reel_step(dt, t)
        if self.phase == "reel":
            self.g.step(el)
            if el > self.WHEEL and self.g.wheel:
                self.g.wheel, self.g.bar, self.bar_w = False, .46, .46
                self.g.back = np.full_like(self.g.back, (70, 110, 90))

    def on_mouse(self, flags, dx, dy, data):
        super().on_mouse(flags, dx, dy, data)
        if flags & W.MOUSEEVENTF_LEFTDOWN and self.phase == "reel" and self.g.wheel:
            x, y = self.cursor[0] - self.rect[0], self.cursor[1] - self.rect[1]
            if abs(y - .87 * self.rect[3]) < 30:
                self.g.click(x, y, self.clock.t - self.phase_t)

    def draw(self, out, ox, oy, rw, rh):
        if self.phase != "reel":
            return super().draw(out, ox, oy, rw, rh)
        im = self.g.draw(self.clock.t - self.phase_t, self.prog)
        out[:] = im[oy:oy + out.shape[0], ox:ox + out.shape[1]]


def war(rect, n=4, **kw):
    s = WarSim(rect=rect, shakes=1, **kw)
    r = Rig(s, detector_mode=WAR_MODE)
    assert r.run(fish(n), vmax=240), f"stuck: {r.states[-4:]} {r.messages[-3:]}"
    eq((s.fled, r.tel.lost, r.tel.catches), (0, 0, s.won), "lost, lost, caught")
    assert not s.rmb and not s.lmb, "a mouse button is still down"
    assert s.right_clicks or s.single == 0, "never used the right button"
    return f"{s.won} fish in {s.casts} casts, on the fish {min(s.reel_inside):.2f}"


def war_stop():
    """Stopping in the middle of the two reels lets go of both buttons."""
    s = WarSim(rect=(0, 0, 1280, 720), shakes=1)
    r = Rig(s, detector_mode=WAR_MODE)
    r.run(lambda q: q.sim.phase == "reel" and q.sim.rmb and q.sim.clock.t - q.sim.phase_t > 1, vmax=60)
    assert s.right_clicks and not s.rmb and not s.lmb, (s.right_clicks, s.rmb, s.lmb)


def star(rect, n=2, **kw):
    s = StarSim(rect=rect, shakes=1, win_rate=.12, lose_rate=.12, **kw)
    r = Rig(s, detector_mode=STELLAR_MODE)
    assert r.run(fish(n), vmax=120), f"stuck: {r.states[-4:]} {r.messages[-3:]}"
    eq((s.fled, r.tel.lost, r.tel.catches), (0, 0, s.won), "lost, lost, caught")
    games = s.old + [s.g]
    done = [len(g.done) for g in games[:n]]
    assert not sum(g.wrong for g in games) and sum(done) >= 12, ("signs", done, [g.wrong for g in games])
    return f"signs {done}, none wrong, on the fish {min(s.reel_inside):.2f}"


def plain(mode):
    """The normal reel (its own minigame didn't come up)."""
    s = Sim(rect=(0, 0, 1280, 720), shakes=1, bar_w=.5)
    r = Rig(s, detector_mode=mode)
    assert r.run(fish(2), vmax=120), f"stuck: {r.messages[-3:]}"
    eq((s.fled, r.tel.catches), (0, s.won), "lost, caught")


TESTS["war_720"] = lambda: war((0, 0, 1280, 720))
TESTS["war_1080"] = lambda: war((0, 0, 1920, 1080), seed=2)
TESTS["war_narrow"] = lambda: war((40, 30, 1280, 720), war_w=.4, seed=3)
TESTS["war_only_left"] = lambda: war((0, 0, 1280, 720), n=2, single=0)
TESTS["war_only_right"] = lambda: war((0, 0, 1280, 720), n=2, single=1)
TESTS["war_stop"] = war_stop
TESTS["star_720"] = lambda: star((0, 0, 1280, 720))
TESTS["star_1080"] = lambda: star((0, 0, 1920, 1080), n=1, seed=2)
TESTS["plain_waraxe"] = lambda: plain(WAR_MODE)

if __name__ == "__main__":
    pick, bad = sys.argv[1:], 0
    for name, f in TESTS.items():
        if pick and not any(p in name for p in pick):
            continue
        t = time.time()
        try:
            print(f"ok    {name}  {f() or ''}  ({time.time() - t:.0f} s)", flush=True)
        except Exception as e:
            bad += 1
            print(f"FAIL  {name}  {type(e).__name__}: {str(e)[:500]}", flush=True)
    print(f"{bad} failed", flush=True)
    os._exit(1 if bad else 0)
