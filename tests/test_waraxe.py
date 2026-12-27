"""Bellona's Waraxe: a simulated two-bar reel, plus frames of the real one when they are around.
Run: python tests/test_waraxe.py [name ...]"""
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from autofisch.config import AppConfig                                # noqa: E402
from autofisch.waraxe import LEFT, RIGHT, TwinReel, WarVision          # noqa: E402

PICS = os.environ.get("WAR_PICS") or os.path.join(os.path.dirname(HERE), "..", "..", "skins")


class One:
    """One bar and its fish; the physics of tests/fakegame.py."""
    def __init__(self, rng, bar_w, start=0.35):
        self.rng, self.bar_w = rng, bar_w
        self.fish = self.bar = 0.5
        self.vel, self.prog, self.down = 0.0, start, False
        self.goal, self.next = 0.5, 0.8
        self.slash = (-1.0, 0.0)                 # until, angle
        self.stun = -1.0
        self.done = None
        self.inside_n = [0, 0]

    def step(self, dt, t):
        if self.done is not None:
            return
        if t >= self.next:
            self.goal = float(self.rng.uniform(0.12, 0.88))
            self.next = t + float(self.rng.uniform(0.5, 1.3))
            if self.rng.random() < 0.3:          # the axe's stab
                self.slash = (t + 0.25, float(self.rng.choice([0.1, 1.45, 1.5])))
                self.stun = t + 0.35
                self.prog += 0.10
        if t >= self.stun:
            self.fish += max(-0.45, min(0.45, (self.goal - self.fish) * 3)) * dt
        self.vel += (2.4 if self.down else -2.4) * dt
        self.bar += self.vel * dt
        h = self.bar_w / 2
        if self.bar < h:
            self.bar, self.vel = h, -0.25 * self.vel
        if self.bar > 1 - h:
            self.bar, self.vel = 1 - h, -0.25 * self.vel
        ok = self.inside
        self.inside_n[0] += ok
        self.inside_n[1] += 1
        self.prog += (0.14 if ok else -0.18) * dt
        if self.prog >= 1 or self.prog <= 0:
            self.done = (t, self.prog >= 1)

    @property
    def inside(self):
        return abs(self.fish - self.bar) <= self.bar_w / 2


class Game:
    def __init__(self, W, H, seed=1, bar_w=0.5, single=None, dark=False, slashes=True, sizes=None):
        self.W, self.H = W, H
        self.rng = np.random.default_rng(seed)
        self.s = [One(np.random.default_rng(seed * 10 + i), (sizes or (bar_w, bar_w))[i]) for i in (0, 1)]
        if single is not None:
            self.s[1 - single].done = (-9, None)
        self.t = 0.0
        self.y0, self.y1 = int(H * 0.66), int(H * 0.97)
        lo, hi = (8, 26) if dark else (70, 170)
        small = np.random.default_rng(7).integers(lo, hi, (H // 60 + 3, W // 60 + 3, 3)).astype(np.float32)
        yy, xx = np.arange(self.y0, self.y1) / 60.0, np.arange(W) / 60.0
        a, b = yy.astype(int), xx.astype(int)
        fy, fx = (yy - a)[:, None, None], (xx - b)[None, :, None]
        self.bg = np.clip(small[a][:, b] * (1 - fy) * (1 - fx) + small[a + 1][:, b] * fy * (1 - fx)
                          + small[a][:, b + 1] * (1 - fy) * fx + small[a + 1][:, b + 1] * fy * fx, 0, 255).astype(np.uint8)
        self.slashes = slashes
        self.frames = 0

    def step(self, dt):
        while dt > 1e-9:
            d = min(dt, 0.004)
            self.t += d
            for s in self.s:
                s.step(d, self.t)
            dt -= d

    def shot(self, b0=0, b1=None):
        self.frames += 1
        out = self.bg.copy()
        H, W = self.H, self.W
        u = H / 1080.0
        cy, tw = 0.8575 * H - self.y0, 0.404 * W

        def box(x0, y0, x1, y1, col, a=1.0):
            X0, X1, Y0, Y1 = int(round(x0)), int(round(x1)), int(round(y0)), int(round(y1))
            if a >= 1:
                out[Y0:Y1, X0:X1] = col
            else:
                out[Y0:Y1, X0:X1] = (out[Y0:Y1, X0:X1] * (1 - a) + np.array(col) * a).astype(np.uint8)
        for i, s in enumerate(self.s):
            if s.done is not None:
                continue
            x0 = (0.2767 if i == LEFT else 0.7233) * W - tw / 2
            box(x0, cy - 16.5 * u, x0 + tw, cy + 16.5 * u, (6, 8, 8), 0.86)
            bl = x0 + (s.bar - s.bar_w / 2) * tw
            raw = self.bg[int(cy), int(bl):int(bl + s.bar_w * tw)].mean(axis=0)
            if s.inside:
                box(bl, cy - 20.5 * u, bl + s.bar_w * tw, cy + 20.5 * u, (240, 240, 240))
            else:                                       # see-through while the fish is outside
                box(bl, cy - 20.5 * u, bl + s.bar_w * tw, cy + 20.5 * u, np.maximum(30, raw * 0.8))
            right = s.down
            ax = bl + (s.bar_w * tw - 40 * u if right else 25 * u)
            box(ax, cy - 2 * u, ax + 24 * u, cy + 2 * u, (130, 130, 130))
            fx = x0 + s.fish * tw
            box(fx - 4.5 * u, cy - 31.5 * u, fx + 4.5 * u, cy + 31.5 * u, (67, 75, 91))
            if self.slashes and self.t < s.slash[0]:
                ca, sa = math.cos(s.slash[1]), math.sin(s.slash[1])
                for q in np.arange(-100 * u, 100 * u, 1.0):
                    X, Y, k = int(fx + q * ca), int(cy + q * sa), max(1, int(4 * u * (1 - abs(q) / (100 * u))))
                    if 0 <= Y < out.shape[0] - k and 0 <= X < W - k:
                        out[Y:Y + k, X:X + k] = (200, 80, 35)
            pw, py = 0.54 * tw, cy + 56 * u
            px = x0 + tw / 2 - pw / 2
            box(px, py, px + pw, py + 7 * u, (20, 20, 24))
            box(px, py, px + pw * min(1.0, s.prog), py + 7 * u, (250, 250, 250))
        return out[b0:b1]


def play(W, H, seed=1, fps=90, lag=0.012, hook=None, cfg=None, **kw):
    g = Game(W, H, seed, **kw)
    tw = TwinReel(cfg or AppConfig())
    x, y, w, h = tw.region(W, H)
    assert (x, w) == (0, W) and (y, y + h) == (g.y0, g.y1)
    n = 0
    while not tw.find(g.shot(), W, H, 0):
        g.step(1 / 45)
        n += 1
        assert n < 60, "never found: " + repr([s.reason for s in tw._s])
    cost, clicks = [], 0
    held = [False, False]
    swallowed = [0, 0]
    while not tw.gone(g.t) and g.t < 80:
        b = tw.band(H)
        ro = b[0] if b else 0
        img = g.shot(*(b if b else (0, None)))
        t0 = time.perf_counter()
        hold = tw.update(img, ro, W, H, 0, g.t, full=g.shot)
        cost.append(time.perf_counter() - t0)
        g.step(lag)
        for i in (0, 1):
            if i in tw.reclicks:
                g.s[i].down = bool(hold[i])
                clicks += 1
            elif hold[i] != held[i]:
                if hook is None or not hook(g, i, hold[i]):
                    g.s[i].down = bool(hold[i])
                else:
                    swallowed[i] += 1
            held[i] = bool(hold[i])
        g.step(max(0.0, 1 / fps - lag))
    res = [s.done and s.done[1] for s in g.s]
    return dict(res=res, seen=tw.results(), t=g.t, ms=round(1000 * float(np.median(cost)), 1),
                p95=round(1000 * float(np.percentile(cost, 95)), 1), reclicks=clicks, swallowed=swallowed,
                inside=[round(s.inside_n[0] / max(1, s.inside_n[1]), 2) for s in g.s],
                end=[s.done and round(s.done[0], 1) for s in g.s], hold=held)


TESTS = []


def test(f):
    TESTS.append(f)
    return f


def both(r):
    assert r["res"] == [True, True] and r["seen"] == [True, True] and r["hold"] == [False, False], r
    return r


@test
def full_hd():
    return [both(play(1920, 1080, s))["inside"] for s in (1, 2, 3)]


@test
def big_window():
    return [both(play(2560, 1369, s))["inside"] for s in (4, 5)]


@test
def small_window():
    return [both(play(1280, 720, s))["inside"] for s in (6, 7, 8)]


@test
def slow_pc():
    return both(play(1280, 720, 9, fps=30, lag=0.03))


@test
def night():
    return both(play(1920, 1080, 10, dark=True))


@test
def bars_of_other_sizes():
    return both(play(1920, 1080, 11, sizes=(0.40, 0.62)))


@test
def one_ends_early():
    """The left fish is nearly in at the start: its reel vanishes, the right one goes on."""
    def early(g, i, on):
        g.s[LEFT].prog = max(g.s[LEFT].prog, 0.8) if g.t < 1 else g.s[LEFT].prog
        return False
    r = both(play(1920, 1080, 12, hook=early))
    assert r["end"][1] - r["end"][0] > 1.5, r
    return r


@test
def one_gets_away():
    def lose(g, i, on):
        if g.t > 1.0 and g.s[RIGHT].done is None:
            g.s[RIGHT].prog = min(g.s[RIGHT].prog, 0.02)
            g.s[RIGHT].fish = 0.0 if g.s[RIGHT].bar > 0.5 else 1.0
        return False
    r = play(1920, 1080, 13, hook=lose)
    assert r["res"] == [True, False] and r["seen"] == [True, False], r
    return r


@test
def single_side():
    for side in (LEFT, RIGHT):
        r = play(1920, 1080, 14, single=side)
        assert r["res"][side] is True and r["seen"] == [True], r
    return r


@test
def narrow_bars_wild_fish():
    """Small bars and fast fish: the bar is see-through a lot, the reel must never be lost."""
    for W, H, seed, dark in ((1920, 1080, 21, False), (1280, 720, 22, False), (2560, 1369, 23, True)):
        g = Game(W, H, seed, bar_w=0.22, dark=dark)
        for s in g.s:
            s.prog = -1e9                               # it never ends
            s.step = _wild(s)
        tw = TwinReel(AppConfig())
        while not tw.find(g.shot(), W, H, 0):
            g.step(.02)
        seen, off, out = [0, 0], 0.0, 0
        t1 = g.t + 12
        while g.t < t1:
            b = tw.band(H)
            g.s[0].down, g.s[1].down = tw.update(g.shot(*b), b[0], W, H, 0, g.t, full=g.shot)
            for i, s in enumerate(g.s):
                seen[tw.present[i]] += 1
                out += not s.inside
                if tw.present[i]:
                    off = max(off, abs(tw.sides[i].fish_x - s.fish), min(.08, abs(tw.sides[i].bar_center - s.bar)))
            g.step(.011)
        r = (W, seen, out, round(off, 3), [round(s.inside_n[0] / s.inside_n[1], 2) for s in g.s])
        print("    ", r)
        assert out > 100 and seen[1] / sum(seen) > 0.97 and not tw.gone(g.t), r


def _wild(s):
    real = One.step

    def step(dt, t):
        s.done = None
        real(s, dt, t)
        s.done, s.prog = None, 0.5
        if t >= s.next - 0.4:
            s.next = t                                   # turns around all the time
        s.fish = min(.95, max(.05, s.fish + (0.9 if s.goal > s.fish + .02 else -0.9 if s.goal < s.fish - .02 else 0) * dt))
    return step


@test
def lost_clicks():
    """The game swallows every 7th press or release: the watchdog sends it again."""
    n = [0]

    def eat(g, i, on):
        n[0] += 1
        return n[0] % 7 == 0
    r = both(play(1920, 1080, 15, hook=eat))
    assert sum(r["swallowed"]) > 0, r
    return r


@test
def comes_back():
    """Something covers one reel for a second: it is picked up again."""
    g = Game(1920, 1080, 16, slashes=False)
    for s in g.s:
        s.step = lambda dt, t: None                    # just pictures
    tw = TwinReel(AppConfig())
    while not tw.find(g.shot(), 1920, 1080, 0):
        g.step(.02)
    seen = []
    for k in range(400):
        img = g.shot()
        if 60 <= k < 220:
            img[:, 960:] = g.bg[:, 960:]
        tw.update(img, 0, 1920, 1080, 0, g.t, full=lambda im=img: im)
        seen.append(tuple(tw.present))
        assert not tw.gone(g.t)
        g.step(.011)
    assert seen[50] == (True, True) and seen[200] == (True, False) and seen[-1] == (True, True), (seen[50], seen[200], seen[-1])
    return "ok"


@test
def scenery_is_no_reel():
    for W, H in ((1920, 1080), (2560, 1369), (1280, 720)):
        for dark in (False, True):
            g, tw = Game(W, H, 1, dark=dark), TwinReel(AppConfig())
            for s in g.s:
                s.done = (0, None)
            assert not any(tw.find(g.shot(), W, H, 0) for _ in range(40)) and tw.band(H) is None
    return "ok"


@test
def normal_reel_is_no_twin():
    """One ordinary reel in the middle (a fish that blocks the second hook) is not taken for two."""
    g, tw = Game(1920, 1080, 1), TwinReel(AppConfig())
    for s in g.s:
        s.done = (0, None)
    img = g.shot()
    cy = int(.8575 * 1080) - g.y0
    img[cy - 16:cy + 17, 572:1348] = (8, 8, 8)
    img[cy - 20:cy + 21, 740:1160] = 240
    img[cy - 31:cy + 32, 955:964] = (67, 75, 91)
    assert not any(tw.find(img, 1920, 1080, 0) for _ in range(40))
    return "ok"


@test
def speed():
    r = play(1920, 1080, 1)
    assert r["ms"] < 12, r
    return r


# what is on the recorded frames: fish, bar left, bar right for each half (None = not checked)
REAL = {"wx056": ((.50, .23, .78), (.50, .23, .77)), "wx067": (None, (.43, .12, .67)),
        "wx072": ((.50, .04, .59), (.37, .03, .58)), "wx083": ((.50, .01, .56), (.28, .11, .66)),
        "wx100": ((.50, .08, .63), (.22, .27, .82)), "wx105": ((.50, .38, .93), (.25, .02, .58)),
        "wx116": (None, (.54, .06, .61)), "wx127": ((.50, .45, 1.0), (.70, .43, .98)),
        "wx133": (None, (.75, .18, .73)), "wx138": (None, (.78, .33, .89))}


@test
def real_frames():
    if not os.path.exists(os.path.join(PICS, "wx056.png")):
        return "skipped (no pictures)"
    from PIL import Image
    tw, n = TwinReel(AppConfig()), 0
    y0, y1 = int(1080 * .66), int(1080 * .97)
    pics = {k: np.array(Image.open(os.path.join(PICS, k + ".png")).convert("RGB"))[y0:y1] for k in REAL}
    for k, want in REAL.items():
        for s, w in zip(tw._s, want):
            s.reset()
            r, _ = s.look(s.vision, pics[k], 1920, 1080, 0)
            if w is None:
                assert not r.present or k in ("wx067", "wx116"), (k, s.idx, "nothing there")
                continue
            got = (r.det.fish_x, r.det.bar_left, r.det.bar_right)
            assert r.present and max(abs(a - b) for a, b in zip(got, w)) < .02, (k, s.idx, r.reason, got)
            n += 1
    # in a row, as a reel: the slashed frames (marker hidden) are read too, the finished half is not
    tw.reset()
    for _ in range(5):
        tw.find(pics["wx056"], 1920, 1080, 0)
    t = 0.0
    for k in ("wx056", "wx056", "wx056", "wx067", "wx072", "wx072", "wx083", "wx105", "wx116", "wx127"):
        t += .02
        tw.update(pics[k], 0, 1920, 1080, 0, t)
        d = tw._s[LEFT].det
        assert tw.present == [True, True], (k, tw.present, [s.reason for s in tw._s])
        assert abs(d.fish_x - .5) < .03 and abs(d.bar_width - .55) < .03, (k, d)
    for _ in range(80):
        t += .02
        tw.update(pics["wx133"], 0, 1920, 1080, 0, t)
    assert tw.present == [False, True] and not tw.gone(t), tw.present
    return f"{n} halves read"


if __name__ == "__main__":
    want, bad = sys.argv[1:], 0
    for f in TESTS:
        if want and f.__name__ not in want:
            continue
        t0 = time.time()
        try:
            r = f()
            print(f"ok   {f.__name__} ({time.time() - t0:.0f} s) {r}", flush=True)
        except Exception as e:
            bad += 1
            print(f"FAIL {f.__name__} ({time.time() - t0:.0f} s) {type(e).__name__}: {e}", flush=True)
    print(f"{bad} failed")
    sys.exit(bool(bad))
