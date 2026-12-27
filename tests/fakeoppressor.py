"""The Oppressor's reel and its ball, drawn after recordings of it (test helper)."""
import numpy as np

FRETS = (0.0875, 0.171, 0.275, 0.389, 0.526, 0.688, 0.868)


def ball_look(age, second):
    """(bracket width at 1080 rows, glow, light 0..1, boom 0..1) `age` s after it came (or after the first parry)."""
    if second:
        return None, False, float(np.clip((age - 0.95) / 0.3, 0, 1)) if age < 1.5 else 0., 1 - age / .4 if age < .4 else 0.
    if age > 1.43:
        return None, False, 0., 0.
    return float(np.interp(age, (.42, 1.28), (140, 52))), age >= 1.30, 0., 0.


def reel(img, ox, oy, rw, rh, fish, bar, bar_w, prog=0.3, red=False, spot=None, width=None, glow=False,
         light=0.0, boom=0.0):
    """Draw on img, a cut of the rw x rh window whose top left corner is (ox, oy). Everything 0..1 of the track."""
    u, H, W = rh / 1080.0, img.shape[0], img.shape[1]
    cx, cy, tw = rw / 2 - ox, 0.8565 * rh - oy, 0.404 * rw
    x0, top, bot = cx - tw / 2, cy - 21 * u, cy + 21 * u
    if bot + 100 * u < 0 or top - 100 * u > H:
        return
    tint = np.array((1.25, .5, .45) if red else (.88, .97, 1.08))

    def box(a, b, c, d, col, alpha=1.0, own=False):
        a, c, b, d = max(0, round(a)), min(W, round(c)), max(0, round(b)), min(H, round(d))
        if c > a and d > b:
            col = np.asarray(col, float) if own else np.asarray(col, float) * tint
            img[b:d, a:c] = np.clip(img[b:d, a:c] * (1 - alpha) + col * alpha, 0, 255).astype(np.uint8)
    rng = np.random.default_rng(3)
    for i in range(60):                                         # torn ink above and below the neck
        x = rng.uniform(-.06, .75) * tw
        box(x0 + x, top - rng.uniform(4, 60) * u, x0 + x + 26 * u, top, (0, 0, 0))
        x = rng.uniform(.0, .8) * tw
        box(x0 + x, bot, x0 + x + 26 * u, bot + rng.uniform(4, 40) * u, (0, 0, 0))
    box(x0 - 30 * u, top - 3 * u, x0 + tw + 60 * u, bot + 3 * u, (2, 2, 2))
    for y in range(int(top + 20 * u), int(bot - 2 * u)):        # light dots, denser downwards
        if 0 <= y < H:
            g = 25 + 60 * (y - top - 20 * u) / (20 * u)
            box(x0, y, x0 + .93 * tw, y + 1, (g, g, g))
    box(x0, top, x0 + .93 * tw, top + 3 * u, (112, 112, 112))
    box(x0, bot - 3 * u, x0 + .93 * tw, bot, (80, 80, 80))
    for f in (0.003,) + FRETS:
        box(x0 + f * tw - 2.5 * u, top, x0 + f * tw + 2.5 * u, bot, (165, 165, 165))
    if light and spot is not None:
        for k in range(-40, 41, 4):
            box(x0 + spot * tw + k * u, top + 3 * u, x0 + spot * tw + (k + 4) * u, top + 24 * u, (105, 105, 105),
                light * .7 * (1 - (k / 41) ** 2))
    bl, br = x0 + (bar - bar_w / 2) * tw, x0 + (bar + bar_w / 2) * tw
    on = abs(fish - bar) <= bar_w / 2
    for y in range(int(round(top)), int(round(bot))):
        q = (y - top) / (bot - top)
        g = np.interp(q, (0, .1, .45, .7, 1), (130, 98, 140, 95, 25))
        box(bl, y, br, y + 1, (g, g, g) if on else (33, 35, 30), 1.0 if on else .85)
    box(bl, top, bl + 2 * u, bot, (60, 60, 60)), box(br - 2 * u, top, br, bot, (60, 60, 60))
    fx = x0 + fish * tw
    for y in range(-51, 54):                                    # spear: wide shoulder, thin waist, pointed end
        hw = np.interp(y, (-51, -38, 5, 38, 45, 54), (1, 8, 4.5, 3, 6, 1))
        box(fx - (hw + 1.5) * u, cy + y * u, fx + (hw + 1.5) * u, cy + (y + 1) * u, (40, 44, 48))
        box(fx - hw * u, cy + y * u, fx + hw * u, cy + (y + 1) * u, (195, 195, 195))
    if width is not None and spot is not None:
        c, a = x0 + spot * tw, width / 2 * u
        box(c - a, top - 5 * u, c + a, bot + 5 * u, (150, 178, 205) if glow else (100, 110, 122), .9 if glow else .25,
            own=True)
        for y in range(-21, 22):
            d = (22 - abs(y)) * u
            box(c - d, cy + y * u, c + d, cy + (y + 1) * u, (8, 9, 14), own=True)
        box(c - 1.5 * u, cy - 9 * u, c + 1.5 * u, cy + 9 * u, (240, 240, 240), own=True)
        for sx in (-1, 1):
            for y0, y1, z in ((top - 6 * u, top + 12 * u, top - 6 * u), (bot - 12 * u, bot + 6 * u, bot + 1 * u)):
                e = c + sx * a
                box(min(e, e - sx * 5 * u), y0, max(e, e - sx * 5 * u), y1, (255, 255, 255), own=True)
                box(min(e, e - sx * 20 * u), z, max(e, e - sx * 20 * u), z + 5 * u, (255, 255, 255), own=True)
    if boom and spot is not None:
        r = (30 + 90 * (1 - boom)) * u
        yy, xx = np.ogrid[:H, :W]
        ring = np.abs(np.hypot(yy - cy, xx - x0 - spot * tw) - r) < 14 * u
        img[ring] = (225, 235, 245)
    p0, p1 = cx - 0.1083 * rw, cx + 0.1083 * rw
    box(p0, bot + 30 * u, p1, bot + 38 * u, (22, 22, 24))
    box(p0, bot + 31 * u, p0 + (p1 - p0) * prog, bot + 37 * u, (140, 140, 145))
