"""The Oppressor: reading its reel, its parry with a moving bar, scenery, speed, recorded pictures."""
import glob
import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from fakegame import Sim
from fakeoppressor import ball_look, reel
from autofisch import skins
from autofisch.oppressor import OPP_MODE, Oppressor, Parry
from autofisch.vision import ReelVision
from test_engine import Rig, eq, fish

skins.SKINS.setdefault(OPP_MODE, (Oppressor,))
PICS = os.environ.get("OPP_PICS", "")               # folder with op_*.png recordings (not in the repo)
SIZES = ((1920, 1080), (2560, 1369), (1280, 720))
TESTS = {}


def scene(W, H, kind=0):
    x, y, w, h = ReelVision.search_region(W, H)
    bg = Sim(rect=(0, 0, W, H)).bg(W, H)[y:y + h, x:x + w].astype(float)
    bg = bg * (1, .25, 1.6)[kind] + (0, 0, 20)[kind]
    return np.clip(bg, 0, 255).astype(np.uint8), x, y


def reading(W, H, kind):
    bg, x, y = scene(W, H, kind)
    rng, v = np.random.default_rng(5), skins.SkinVision(OPP_MODE)
    bar, f, vb, vf, bw, e, p, ms = .5, .5, 0., 0., .42, [], [], []
    for i in range(160):
        vb, vf = np.clip(vb + rng.normal(0, .003), -.018, .018), np.clip(vf + rng.normal(0, .003), -.013, .013)
        bar, f = bar + vb, f + vf
        if not bw / 2 <= bar <= 1 - bw / 2:
            bar, vb = float(np.clip(bar, bw / 2, 1 - bw / 2)), -vb / 2
        if not .02 <= f <= .98:
            f, vf = float(np.clip(f, .02, .98)), -vf / 2
        img = bg.copy()
        reel(img, x, y, W, H, f, bar, bw, i / 170, red=100 <= i < 125)
        t = time.perf_counter()
        r = v.analyze(img, W, H, x)
        ms.append(time.perf_counter() - t)
        assert r.present and v.own, (W, kind, i, r.reason)
        e.append((abs(r.det.fish_x - f), abs(r.det.bar_center - bar)))
        if v.progress is not None:
            p.append(abs(v.progress - i / 170))
    e = np.array(e)
    assert np.percentile(e, 95) < .015 and e.max() < .08, (np.percentile(e, 95, axis=0), e.max(axis=0), e.argmax(axis=0))
    return f"off by {e.mean():.4f}, at most {e.max():.3f}; progress {len(p)}/160; {1000 * np.median(ms):.1f} ms"


def parrying(W, H, kind=0, n=24, react=0.03, lag=0.02, speed=0.9, fps=60):
    """Balls at random spots; the bar follows target() at a limited speed. The game's rule here: a press counts
    while the inside glows or the ball is just about to land, and only with the bar on the spot."""
    bg, x, y = scene(W, H, kind)
    rng, P, late, on_fish, ms, slow = np.random.default_rng(11), Parry(), [], [], [], 0
    won = {1: 0, 2: 0}
    for k in range(n):
        v = skins.SkinVision(OPP_MODE)
        P.reset()
        bw, bar, f, t, vf, vel = .42, .5, .5, 100. * k, 0., 0.
        start, spot, stage, out, press_at, red = t + .5, float(rng.uniform(.06, .94)), 1, None, None, 0.
        seen_bar = [bar] * 4
        while t < start + 5.0 and out is None:
            t += 1 / fps
            vf = float(np.clip(vf + rng.normal(0, .0012), -.006, .006))
            f = float(np.clip(f + vf, .03, .97))
            age = t - start
            width, glow, light, boom = ball_look(age, stage == 2) if age >= 0 else (None, False, 0., 0.)
            img = bg.copy()
            reel(img, x, y, W, H, f, bar, bw, .4, spot=old if stage == 2 and boom else spot, width=width, glow=glow,
                 light=light, boom=boom)
            r = v.analyze(img, W, H, x)
            a = time.perf_counter()
            P.look(img, r, x, y, W, H, t)
            ms.append(time.perf_counter() - a)
            c = None
            if r.present:
                c = P.target(r.det.fish_x, r.det.bar_center, r.det.bar_width, t)
                c = r.det.fish_x if c is None else c
            if P.press(t):
                press_at = t + react
            want = np.clip(c if c is not None else bar, bw / 2, 1 - bw / 2)
            vel += float(np.clip((want - bar) * 8 - vel, -8 / fps, 8 / fps))       # it has weight
            vel = float(np.clip(vel, -speed, speed))
            bar = float(np.clip(bar + vel / fps, bw / 2, 1 - bw / 2))
            on_fish.append(abs(f - bar) <= bw / 2)
            covers = abs(bar - spot) <= bw / 2
            if press_at is not None and t >= press_at:
                ok = covers and ((1.30 <= age <= 1.50) if stage == 1 else (1.36 <= age <= 1.56))
                late.append((stage, round(age, 3), covers))
                press_at = None
                if not ok:
                    out = f"{stage} pressed at {age:.2f}, covers {covers}"
                    break
                won[stage] += 1
                if stage == 2:
                    out = ""
                    break
                old, spot, stage, start = spot, float(rng.uniform(.06, .94)), 2, t
            elif age > (1.50 if stage == 1 else 1.56):
                out = f"{stage} never pressed (spot {spot:.2f} read {P.spot} bar {bar:.2f} fish {f:.2f})"
        if out:
            slow += 1
            print("     ", k, out)
    a1 = [q[1] for q in late if q[0] == 1]
    assert won[1] >= n - 1 and won[2] >= 0.8 * won[1], (won, n)
    return (f"first {won[1]}/{n}, second {won[2]}/{won[1]}, first pressed {min(a1):.2f}-{max(a1):.2f} s after the "
            f"brackets, fish in the bar {np.mean(on_fish):.2f}, look {1000 * np.median(ms):.1f} ms")


def counting():
    """A missed ball turns the reel red: counted once, nothing is pressed any more, the next ball works."""
    W, H = 1920, 1080
    bg, x, y = scene(W, H)
    P, v, pressed = Parry(), skins.SkinVision(OPP_MODE), []
    for i in range(int(9 * 60)):
        t = i / 60
        age, red = (t - 1, 2.5 <= t < 4.5) if t < 5 else (t - 5, False)
        spot = .9 if t < 5 else .3
        width, glow, *_ = ball_look(age, False) if age >= 0 else (None, False)
        img = bg.copy()
        reel(img, x, y, W, H, .3, .3, .4, .4, red=red, spot=spot, width=width, glow=glow)
        P.look(img, v.analyze(img, W, H, x), x, y, W, H, t)
        if P.press(t):
            pressed.append(round(t, 2))
        assert not (t < 5 and pressed), "pressed without the bar on it"
    eq(P.misses, 1, "misses")
    assert len(pressed) == 2 and 6.3 <= pressed[0] <= 6.46 and 1.4 < pressed[1] - pressed[0] < 1.52, pressed
    eq(P.hits, 2, "hits")


def quiet():
    """No ball: never a press, never a target; the frets and the spear are no brackets."""
    for W, H in SIZES:
        for kind in range(3):
            bg, x, y = scene(W, H, kind)
            P, v = Parry(), skins.SkinVision(OPP_MODE)
            for i in range(80):
                img = bg.copy()
                f, b = .5 + .45 * np.sin(i / 9), .5 + .28 * np.sin(i / 13)
                reel(img, x, y, W, H, f, b, .42, .4)
                P.look(img, v.analyze(img, W, H, x), x, y, W, H, i / 60)
                assert not P.press(i / 60) and P.target(f, b, .42, i / 60) is None, (W, kind, i)


def scenery():
    for W, H in SIZES:
        for kind in range(3):
            bg, x, y = scene(W, H, kind)
            v = skins.SkinVision(OPP_MODE)
            assert not v.analyze(bg, W, H, x).present and not v.own, (W, kind)


class OppSim(Sim):
    def draw(self, out, ox, oy, rw, rh):
        if self.phase != "reel":
            return super().draw(out, ox, oy, rw, rh)
        self.phase = "none"
        super().draw(out, ox, oy, rw, rh)
        self.phase = "reel"
        reel(out, ox, oy, rw, rh, self.fish, self.bar, self.bar_w, self.prog)


def catching(W, H):
    s = OppSim(rect=(0, 0, W, H), shakes=1, win_rate=.22, lose_rate=.14)
    r = Rig(s, detector_mode=OPP_MODE)
    assert r.run(fish(3), vmax=200), f"stuck: {r.states[-4:]} {r.messages[-3:]}"
    eq((s.fled, r.tel.lost, r.tel.catches), (0, 0, s.won), "lost, lost, caught")
    return f"3 of 3, on the fish {min(s.reel_inside):.2f}"


class BallSim(OppSim):
    """With balls: one 1.5 s into the reel, the next ones later. Parried with the right button while the
    inside glows (or the second time just before it lands); missed: red, and the bar stands still for 2 s."""
    ball, red_to, next_t, rmb = None, -1.0, 0.0, False

    def start_reel(self):
        super().start_reel()
        self.ball, self.red_to, self.next_t = None, -1.0, self.clock.t + 1.5
        self.par, self.mis, self.wild = getattr(self, "par", [0, 0]), getattr(self, "mis", [0, 0]), getattr(self, "wild", 0)

    def miss(self, t):
        self.mis[self.ball[0]] += 1
        self.ball, self.red_to, self.next_t = None, t + 2, t + 5
        self.prog -= .06

    def reel_step(self, dt, t):
        if t < self.red_to:
            b, v = self.bar, self.vel
            super().reel_step(dt, t)
            self.bar, self.vel = b, v * 0
        else:
            super().reel_step(dt, t)
        if self.ball is None and t >= self.next_t:
            self.ball = (0, t, float(self.rng.uniform(.08, .92)), None)
        if self.ball is not None and t - self.ball[1] > (1.50, 1.56)[self.ball[0]]:
            self.miss(t)

    def on_mouse(self, flags, dx, dy, data):
        super().on_mouse(flags, dx, dy, data)
        if flags & 0x10:
            self.rmb = False
        if flags & 8:
            self.rmb = True
            t = self.clock.t
            if self.phase != "reel" or self.ball is None:
                self.wild += 1
                return
            k, t0, spot, _ = self.ball
            lo, hi = ((1.30, 1.50), (1.36, 1.56))[k]
            if lo <= t - t0 <= hi and abs(self.bar - spot) <= self.bar_w / 2:
                self.par[k] += 1
                pass                                # (no bonus: longer reels, more balls)
                self.ball = (1, t, float(self.rng.uniform(.08, .92)), spot) if k == 0 else None
                self.next_t = t + 5
            else:
                self.miss(t)

    def draw(self, out, ox, oy, rw, rh):
        if self.phase != "reel" or self.ball is None and self.clock.t >= self.red_to:
            return super().draw(out, ox, oy, rw, rh)
        self.phase = "none"
        Sim.draw(self, out, ox, oy, rw, rh)
        self.phase = "reel"
        q = dict(red=self.clock.t < self.red_to)
        if self.ball is not None:
            k, t0, spot, old = self.ball
            width, glow, light, boom = ball_look(self.clock.t - t0, k == 1)
            q.update(spot=old if k and boom else spot, width=width, glow=glow, light=light, boom=boom)
        reel(out, ox, oy, rw, rh, self.fish, self.bar, self.bar_w, self.prog, **q)


def balls(W, H, seed=1, n_fish=1):
    s = BallSim(rect=(0, 0, W, H), shakes=1, win_rate=.028, lose_rate=.05, seed=seed)
    r = Rig(s, detector_mode=OPP_MODE)
    assert r.run(fish(n_fish), vmax=160), f"stuck: {r.states[-4:]} {r.messages[-3:]}"
    eq((s.fled, r.tel.catches), (0, s.won), "lost, caught")
    n = [s.par[k] / max(1, s.par[k] + s.mis[k]) for k in (0, 1)]
    note = f"parried first {s.par[0]} missed {s.mis[0]}, second {s.par[1]} missed {s.mis[1]}, for nothing {s.wild}"
    assert s.par[0] >= 3 and n[0] >= .75 and n[1] >= .6 and s.wild <= 1 and not s.rmb, note
    return note


def pictures():
    """name: fish, bar left, bar right, spot, glow (pixels of a 1920 x 1080 window, read by eye)."""
    want = dict(j1117=(875, 627, 981), j1123=(819, 810, 1162, 1188, False), j1131=(789, 987, 1341, 1189, True),
                j1145=(837, 932, 1285), j11465=(840, 856, 1209), j1153=(845, 665, 963), j1205=(959, 784, 1136),
                j13675=(889, 753, 1105), j13688=(891, 755, 1108), j1980=(894, 581, 933, 689, False),
                j1997=(875, 778, 1131), k146=(1091, 1004, 1337, 1264, False), k159=(1126, 1041, 1324),
                k517=(1037, 804, 1138), k523=(1102, 932, 1264, 1159, False), k532=(1158, 1015, 1349, 1158, True),
                k740=(1048, 869, 1197, 681, False))
    if not glob.glob(os.path.join(PICS, "op_*.png")):
        return "skipped (no recordings here)"
    from PIL import Image
    W, H, worst = 1920, 1080, 0
    x, y, w, h = ReelVision.search_region(W, H)
    for name, t in want.items():
        im = np.array(Image.open(os.path.join(PICS, f"op_{name}.png")).convert("RGB"))[y:y + h, x:x + w].copy()
        v, P = skins.SkinVision(OPP_MODE), Parry()
        for i in range(3):
            r = v.analyze(im, W, H, x)
            assert r.present and v.own, (name, r.reason)
            P.look(im, r, x, y, W, H, i / 60)
        got = (x + (r.pill.x0 + r.pill.x1) / 2, x + r.bar_px[0], x + r.bar_px[1])
        d = max(abs(a - b) for a, b in zip(got, t))
        worst = max(worst, d)
        assert d <= 20, (name, got, t)
        eq((P.stage, P.glow is not None), (1, t[4]) if len(t) > 3 else (0, False), name)
        assert len(t) < 4 or abs(572 + P.spot * 776 - t[3]) < 4, (name, P.spot)
        eq(P._red, name in ("j1153", "k159"), name + " red")
    return f"{len(want)} recorded pictures, at most {worst:.0f} px off"


for _s in SIZES:
    for _k in range(3):
        TESTS[f"read_{_s[0]}_{('mid', 'dark', 'bright')[_k]}"] = lambda s=_s, k=_k: reading(*s, k)
    TESTS[f"parry_{_s[0]}"] = lambda s=_s: parrying(*s)
TESTS["parry_slow_pc"] = lambda: parrying(1920, 1080, 1, fps=30, react=.05)
TESTS["counting"] = counting
TESTS["quiet"] = quiet
TESTS["scenery"] = scenery
TESTS["catch_1920"] = lambda: catching(1920, 1080)
TESTS["catch_1280"] = lambda: catching(1280, 720)
TESTS["balls_1920"] = lambda: balls(1920, 1080)
TESTS["balls_1280"] = lambda: balls(1280, 720, seed=4, n_fish=2)
TESTS["balls_720b"] = lambda: balls(1280, 720, seed=9, n_fish=2)
TESTS["pictures"] = pictures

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
            print(f"FAIL  {name}  {type(e).__name__}: {str(e)[:400]}", flush=True)
    print(f"{bad} failed", flush=True)
    os._exit(1 if bad else 0)
