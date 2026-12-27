"""Stellarwave Melody: the reader and the Zodiac Wheel, on drawn reels (and on saved pictures, if there)."""
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from autofisch.stellar import BAR_RGB, FISH_RGB, SLOT, STAR, StellarVision, TRACK_HALF, ZodiacWheel
from autofisch.vision import ReelVision

PICS = os.environ.get("STELLAR_PICS", os.path.join(ROOT, "..", "..", "skins"))
FONT = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "seguisym.ttf")
GLYPHS = [chr(0x2648 + i) for i in range(12)]
_glyph = {}
fails = []


def check(name, ok, info=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"   {info}"), flush=True)
    if not ok:
        fails.append(name)


def glyph(i, w, h, bold=0):
    k = (i, w, h, bold)
    if k not in _glyph:
        f = ImageFont.truetype(FONT, 160)
        m = Image.new("L", (260, 260))
        ImageDraw.Draw(m).text((130, 130), GLYPHS[i], 255, font=f, anchor="mm", stroke_width=bold)
        m = m.crop(m.getbbox()).resize((max(1, w), max(1, h)), Image.LANCZOS)
        _glyph[k] = m
    return _glyph[k]


class Game:
    """The reel, drawn: fish and bar go their way, the signs come up, clicks count."""

    def __init__(self, W, H, lit=0, seed=1, bar=0.75, world=None, wheel=True, instant=False, first=0.15):
        self.W, self.H, self.kx, self.ky = W, H, W / 1920, H / 1080
        self.rng = np.random.default_rng(seed)
        self.lit, self.wheel, self.bar, self.world = lit, wheel, bar, world
        self.sets, self.wrong, self.done = 0, 0, []
        self.star_at = []
        self.instant = instant
        self.new_set(-1.0 if instant else first)
        n = self.rng.integers(-6, 7, (H // 4 + 1, W // 4 + 1, 1)).repeat(4, 0).repeat(4, 1)[:H, :W]
        base = np.array(world or (13, 5, 20))
        self.back = np.clip(base + n * (1.6 if world else 0.3), 0, 255).astype(np.uint8)

    def new_set(self, t):
        spots = self.rng.permutation(12)
        self.signs = {i: dict(slot=int(spots[i]), t=t + 0.17 * (i - self.lit), white=None)
                      for i in range(self.lit, 12)}

    def sx(self, slot):
        return self.W / 2 + (slot - 5.5) * SLOT * self.kx

    def fish(self, t):
        return 0.5 if t < 1.4 else 0.5 + 0.38 * math.sin(1.7 * (t - 1.4))

    def bar_c(self, t):
        if t < 1.4:
            return 0.5
        h = self.bar / 2
        return min(1 - h, max(h, 0.5 + 0.5 * math.sin(1.1 * (t - 1.4) + 0.2)))

    def click(self, x, y, t):
        hit = [i for i, s in self.signs.items() if abs(self.sx(s["slot"]) - x) < 25 * self.kx and t >= s["t"]]
        nxt = min((i for i, s in self.signs.items() if s["white"] is None), default=None)
        if not hit or hit[0] != nxt:
            self.wrong += 1
            return
        self.signs[nxt]["white"] = t
        self.done.append(nxt)
        self.star_at.append(t + 0.08)

    def step(self, t):
        while self.star_at and t >= self.star_at[0]:
            self.star_at.pop(0)
            self.lit += 1
            if self.lit == 12:
                self.full_t = t
        if self.lit == 12 and t > self.full_t + 0.45:
            self.lit, self.sets = 0, self.sets + 1
            self.new_set(t + 0.3)

    def draw(self, t, prog=0.4):
        W, H, kx, ky = self.W, self.H, self.kx, self.ky
        im = Image.fromarray(self.back)
        d = ImageDraw.Draw(im)
        yc, cx = 0.8704 * H, W / 2
        half = TRACK_HALF * kx
        c = cx - half + 2 * half * self.bar_c(t)
        l, r = c - self.bar * half, c + self.bar * half
        self.truth = (self.fish(t), (l - cx + half) / (2 * half), (r - cx + half) / (2 * half))
        # bar: frame, rim, gradient, piano
        d.rounded_rectangle((l - 6 * kx, yc - 32 * ky, r + 6 * kx, yc + 32 * ky), 10 * ky, (90, 76, 118))
        d.rounded_rectangle((l, yc - 28 * ky, r, yc + 28 * ky), 7 * ky, (190, 226, 248))
        gx = np.linspace(0, 1, max(2, int(r - l - 8 * kx)))
        g = np.stack([np.interp(gx, np.linspace(0, 1, 25), BAR_RGB[:, k]) for k in range(3)], 1).astype(np.uint8)
        im.paste(Image.fromarray(np.repeat(g[None], int(48 * ky), 0)), (int(l + 4 * kx), int(yc - 24 * ky)))
        d.line((l + 8 * kx, yc - 26 * ky, r - 30 * kx, yc - 26 * ky), (213, 150, 207), max(1, int(3 * ky)))
        d.line((l + 8 * kx, yc + 26 * ky, r - 30 * kx, yc + 26 * ky), (212, 161, 220), max(1, int(3 * ky)))
        c -= 0.005 * (r - l)
        d.rectangle((c - 20 * kx, yc - 20 * ky, c + 20 * kx, yc + 20 * ky), (190, 130, 185), (60, 25, 65),
                    max(1, int(round(1.4 * kx))))
        d.rectangle((c - 19 * kx, yc - 20 * ky, c + 19 * kx, yc - 13 * ky), (12, 2, 8))
        for k in (-10, 0, 10):
            d.rectangle((c + (k - 2.6) * kx, yc - 14 * ky, c + (k + 2.6) * kx, yc + 7 * ky), (12, 2, 8))
        for s in (-1, 1):
            d.polygon([(cx + s * (half + 9 * kx), yc), (cx + s * (half + 28 * kx), yc - 10 * ky),
                       (cx + s * (half + 28 * kx), yc + 10 * ky)], (255, 220, 240))
        # signs
        if self.wheel:
            for i, s in self.signs.items():
                f = min(1.0, (t - s["t"]) / 0.18)
                if f <= 0.05:
                    continue
                x = self.sx(s["slot"])
                w, h = int(52 * kx * f), int(52 * ky * f)
                if s["white"] is not None:
                    a = max(0.0, 1 - (t - s["white"]) / 0.5)
                    if a > 0:
                        R = int(110 * kx)
                        yy, xx = np.mgrid[-R:R, -R:R] / R
                        m = np.clip((1 - np.hypot(xx, yy)) * 190 * a, 0, 255).astype(np.uint8)
                        im.paste((230, 210, 240), (int(x - R), int(yc - R)), Image.fromarray(m))
                    im.paste((255, 255, 255), (int(x - w / 2), int(yc - h / 2)), glyph(i, w, h, 5))
                else:
                    im.paste((200, 180, 245), (int(x - w / 2 - 2), int(yc - h / 2 - 2)), glyph(i, w + 4, h + 4, 10))
                    im.paste((130, 100, 162), (int(x - w / 2), int(yc - h / 2)), glyph(i, w, h, 4))
            for i in range(12):
                x, y = cx + (i - 5.5) * STAR * kx, yc - 141 * ky
                on = i < self.lit
                q = [(x, y - 31 * ky), (x + 6 * kx, y - 6 * ky), (x + 31 * kx, y), (x + 6 * kx, y + 6 * ky),
                     (x, y + 31 * ky), (x - 6 * kx, y + 6 * ky), (x - 31 * kx, y), (x - 6 * kx, y - 6 * ky)]
                d.polygon(q, (255, 255, 255) if on else (62, 38, 105), (240, 235, 250))
                w, h = int(30 * kx), int(30 * ky)
                im.paste((255, 255, 255), (int(x - w / 2), int(yc - 197 * ky - h / 2)), glyph(i, w, h, 4))
        # fish line, note, progress
        fx = cx - half + 2 * half * self.fish(t)
        n = int(79 * ky)
        g = np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, 12), FISH_RGB[:, k]) for k in range(3)], 1)
        im.paste(Image.fromarray(np.repeat(g.astype(np.uint8)[:, None], max(3, int(11 * kx)), 1)),
                 (int(round(fx - 5.5 * kx)), int(yc - 40 * ky)))
        d.ellipse((fx - 17 * kx, yc - 76 * ky, fx + 5 * kx, yc - 54 * ky), (255, 140, 80))
        y, p = yc + 72 * ky, 259 * kx
        d.rectangle((cx - p, y - 6 * ky, cx + p, y + 6 * ky), (4, 2, 6), (235, 235, 235))
        d.rectangle((cx - p, y - 6 * ky, cx - p + 2 * p * prog, y + 6 * ky), (172, 235, 252))
        return np.asarray(im.filter(ImageFilter.GaussianBlur(0.5 * ky)))


def run(W, H, secs, dt=1 / 45, late=0.05, start=0.0, deaf=None, **kw):
    g, v, z = Game(W, H, **kw), StellarVision(), ZodiacWheel()
    x, y, w, h = v.search_region(W, H)
    t, seen, err, frames, cost = start, 0, [], 0, []
    busy = -1
    asked = []
    while t < secs:
        g.step(t)
        img = np.ascontiguousarray(g.draw(t)[y:y + h, x:x + w])
        q = time.perf_counter()
        r = v.analyze(img, W, H, x)
        z.look(img, r, W, H, x, t)
        cost.append(time.perf_counter() - q)
        frames += 1
        if r.present:
            seen += 1
            err.append([abs(a - b) for a, b in zip((r.det.fish_x, r.det.bar_left, r.det.bar_right), g.truth)])
        p = z.next_click(t)
        if p is not None and t >= busy:
            asked.append((t, p))
            z.clicked(t)
            busy = t + late
            if not (deaf and deaf(t)):
                g.click(p[0], p[1], t)
        t += dt() if callable(dt) else dt
    return g, z, v, dict(seen=seen / frames, err=np.array(err), ms=1000 * float(np.median(cost)), asked=asked)


def sizes():
    for W, H in ((1920, 1080), (2560, 1369), (1280, 720)):
        g, z, v, o = run(W, H, 7.5, seed=W)
        e, mid = np.percentile(o["err"], 98, axis=0), np.median(o["err"], axis=0)
        check(f"{W}x{H}: found in every frame", o["seen"] > 0.99, o["seen"])
        check(f"{W}x{H}: fish and bar right", e.max() < 0.025 and mid.max() < 0.003, (e, mid))
        check(f"{W}x{H}: progress", v.progress is not None and abs(v.progress - 0.4) < 0.02, v.progress)
        check(f"{W}x{H}: signs in order, none wrong", g.wrong == 0 and g.done[:12] == list(range(12)), (g.wrong, g.done))
        check(f"{W}x{H}: goes on with the next set", g.sets >= 1 and len(g.done) > 14, (g.sets, g.done))
        print(f"      {o['ms']:.1f} ms per frame, {len(g.done)} signs in 7.5 s")


def carry_over():
    for lit in (4, 9, 11):
        g, z, v, o = run(1920, 1080, 3.2, lit=lit, seed=lit)
        check(f"starts with {lit} stars", g.wrong == 0 and g.done[:12 - lit] == list(range(lit, 12)), (g.wrong, g.done))


def missed_start():
    wrong = done = 0
    for seed in range(6):
        g, z, v, o = run(1920, 1080, 6.0, start=2.0, instant=True, lit=seed, seed=40 + seed)
        wrong += g.wrong
        done += len(g.done) >= 3
    check("signs were there already: by shape, none wrong", wrong == 0, wrong)
    check("signs were there already: gets on with it", done == 6, done)


def swallowed():
    g, z, v, o = run(1920, 1080, 3.5, seed=3, deaf=lambda t: 0.8 < t < 1.2)
    check("a lost click is made again", g.wrong == 0 and len(g.done) >= 10, (g.wrong, g.done))
    g, z, v, o = run(1920, 1080, 3.5, seed=3, deaf=lambda t: True)
    check("gives up after 3 tries", len(o["asked"]) == 3, len(o["asked"]))


def covered():
    """Signs come up while fish and bar move over their places, with an engine's uneven frames."""
    wrong = done = again = 0
    for seed in range(8):
        W, H = ((1280, 720), (1920, 1080))[seed % 2]
        rng = np.random.default_rng(seed)
        g, z, v, o = run(W, H, 9.0, start=1.5, first=1.6, late=0.045, seed=100 + seed, dt=lambda: rng.uniform(0.025, 0.06))
        wrong += g.wrong
        done += len(g.done)
        again = max([again] + [sum(q == p and 0 < u - t < 1.2 for u, q in o["asked"]) for t, p in o["asked"]])
        print(f"      seed {seed}: {len(g.done)} signs, {g.wrong} wrong", flush=True)
    check("fish over the slots: at most 1 wrong in 100", wrong <= done / 100, (wrong, done))
    check("fish over the slots: no slot clicked over and over", again <= 1, again)
    check("fish over the slots: gets on with it", done >= 8 * 10, done)


def after_wheel():
    for world in ((25, 57, 42), (150, 190, 215), (225, 232, 245), (120, 90, 150)):
        g, z, v, o = run(1920, 1080, 4.0, dt=1 / 20, wheel=False, bar=0.48, world=world, seed=5)
        e = np.percentile(o["err"], 95, axis=0) if len(o["err"]) else np.ones(3)
        check(f"no wheel, world {world}", o["seen"] > 0.97 and e.max() < 0.015, (o["seen"], e))
        check(f"no wheel, no clicks {world}", not o["asked"], o["asked"][:3])
    # the bar gets narrower when the wheel ends
    v, x = StellarVision(), None
    a, b = Game(1920, 1080, bar=0.75), Game(1920, 1080, bar=0.48, wheel=False, world=(25, 57, 42))
    x, y, w, h = v.search_region(1920, 1080)
    for k in range(40):
        g = a if k < 20 else b
        r = v.analyze(np.ascontiguousarray(g.draw(2 + k / 40)[y:y + h, x:x + w]), 1920, 1080, x)
    check("bar shrinks", r.present and abs(r.det.bar_width - 0.48) < 0.015, r.det.bar_width)


def scenery():
    rng = np.random.default_rng(0)
    W, H = 1920, 1080
    x, y, w, h = StellarVision.search_region(W, H)
    bad = 0
    for k in range(120):
        v = StellarVision()
        im = Image.new("RGB", (w, h), tuple(int(c) for c in rng.integers(0, 256, 3)))
        d = ImageDraw.Draw(im)
        for _ in range(60):
            a, b = rng.integers(0, w), rng.integers(0, h)
            c = (172, 217, 237) if rng.random() < 0.4 else tuple(int(q) for q in rng.integers(0, 256, 3))
            d.rectangle((a, b, a + rng.integers(4, 200), b + rng.integers(4, 90)), c)
        bad += v.analyze(np.array(im), W, H, x).present
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    check("nothing found in 120 cluttered scenes", bad == 0, bad)
    import glob
    n = 0
    for f in glob.glob(os.path.join(PICS, "*.png")):
        if not os.path.basename(f).startswith(("st", "seq")):
            a = np.array(Image.open(f).convert("RGB"))[y:y + h, x:x + w].copy()
            n += StellarVision().analyze(a, W, H, x).present
    check("not taken for other rods' reels", n == 0, n)


def pictures():
    if not os.path.exists(os.path.join(PICS, "st1397.png")):
        print("      (no saved pictures)")
        return
    W, H = 1920, 1080
    x, y, w, h = StellarVision.search_region(W, H)

    def pic(n):
        return np.array(Image.open(os.path.join(PICS, n + ".png")).convert("RGB"))[y:y + h, x:x + w].copy()
    tr = 960 - TRACK_HALF
    for n, bl, br, fish, lit, slot in (("st1370", 218, 938, 576, None, None), ("st1397", 95, 815, 718, 4, 2),
                                       ("st1416", 329, 1049, 698, 4, 2), ("st1547", 130, 850, 605, 5, 3),
                                       ("st1390", 143, 863, 604, 4, 2), ("st1566", 263, 983, 638, 7, 7),
                                       ("st1884", 129, 594, 394, None, None), ("st1886", 129, 594, 400, None, None)):
        v, z = StellarVision(), ZodiacWheel()
        if n in ("st1390", "st1397", "st1416", "st1566"):
            v._bw = 718.0                                    # known from the frames before
        a = pic(n)
        r = v.analyze(a, W, H, x)
        z.look(a, r, W, H, x, 1.0)
        ok = r.present
        if ok:
            got = (r.bar_px[0] + x - 384, r.bar_px[1] + x - 384, r.pill.cx + x - 384)
            ok = abs(got[0] - bl) <= 4 and abs(got[1] - br) <= 4 and abs(got[2] - fish) <= 4
        check(f"{n}: bar and fish", ok, r.present and got)
        check(f"{n}: stars", z.lit == lit, z.lit)
        if slot is not None and z.lit is not None:
            check(f"{n}: next sign by shape", z._by_shape(lit, z.read_shapes()) == slot)
    v, z = StellarVision(), ZodiacWheel()
    for t in range(15195, 15396, 10):
        a = pic(f"seq{t}")
        z.look(a, v.analyze(a, W, H, x), W, H, x, t / 100)
    check("recorded reel: order of the eight signs", z.order() == [0, 3, 10, 7, 4, 8, 1, 11], z.order())
    check("recorded reel: first sign known", z._first() == 0)


if __name__ == "__main__":
    todo = sys.argv[1:] or ["pictures", "sizes", "carry_over", "missed_start", "swallowed", "covered", "after_wheel", "scenery"]
    for name in todo:
        print("--", name)
        globals()[name]()
    print(f"\n{len(fails)} failed" + (": " + ", ".join(fails) if fails else ""))
    sys.exit(bool(fails))
