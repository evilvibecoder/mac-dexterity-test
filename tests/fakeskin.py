"""Fallen Divinity's, Black Fairy's and Apollo's Sunshot's own reels, drawn after recordings of them (test helper)."""
import numpy as np


def skin(img, ox, oy, rw, rh, kind, fish, bar, bar_w, prog=0.3, noise=0, right=None):
    """Draw on img, a cut of the rw x rh window whose top left corner is (ox, oy).
    Apollo and Requiem: with the fish in the bar there is one arrow, the right one while the button is down."""
    u, H, W = rh / 1080.0, img.shape[0], img.shape[1]
    cx, cy, tw = rw / 2 - ox, 0.8567 * rh - oy, 0.404 * rw
    x0 = cx - tw / 2

    def box(a, b, c, d, col):
        a, c, b, d = max(0, round(a)), min(W, round(c)), max(0, round(b)), min(H, round(d))
        if c > a and d > b:
            img[b:d, a:c] = col

    def pill(a, b, c, d, col):
        r = (d - b) / 2
        for y in range(max(0, round(b)), min(H, round(d))):
            q = r - np.sqrt(max(0.0, r * r - (y + 0.5 - b - r) ** 2))
            box(a + q, y, c - q, y + 1, col)
    if cy + 140 * u < 0 or cy - 90 * u > H:
        return
    bl, br, fx = x0 + (bar - bar_w / 2) * tw, x0 + (bar + bar_w / 2) * tw, x0 + fish * tw
    one = right if right is not None and abs(fish - bar) <= bar_w / 2 else None
    if kind == "angel":
        box(x0 - 20 * u, cy - 24 * u, x0 + tw + 20 * u, cy + 24 * u, (248, 248, 254))
        for side in (x0, x0 + tw - 60 * u):                                  # gold gems and swirls at the ends
            box(side, cy - 24 * u, side + 60 * u, cy - 6 * u, (245, 205, 45))
            box(side, cy + 8 * u, side + 60 * u, cy + 24 * u, (245, 205, 45))
        for k in (90, 125, 160):
            for y in range(-24, 24):
                box(x0 + (k + y * .5) * u, cy + y * u, x0 + (k + 6 + y * .5) * u, cy + (y + 1) * u, (240, 190, 60))
        pill(bl, cy - 22 * u, br, cy + 22 * u, (246, 200, 30))
        pill(bl + 9 * u, cy - 14 * u, br - 9 * u, cy + 14 * u, (236, 236, 248))
        box(fx - 4 * u, cy - 42 * u, fx + 4 * u, cy + 50 * u, (170, 170, 182))
        box(fx - 1 * u, cy - 42 * u, fx + 1 * u, cy + 50 * u, (128, 128, 144))
        py = 104
    elif kind == "devil":
        box(x0 - 10 * u, cy - 22 * u, x0 + tw + 10 * u, cy + 26 * u, (62, 54, 84))
        for i in range(int(tw / (4 * u))):                                    # its wavy pattern
            y = 14 * np.sin(i * .16)
            box(x0 + i * 4 * u, cy + (y - 3) * u, x0 + (i * 4 + 4) * u, cy + (y + 1) * u, (12, 10, 18))
            box(x0 + i * 4 * u, cy + (y + 1) * u, x0 + (i * 4 + 4) * u, cy + (y + 4) * u, (112, 100, 150))
        pill(bl, cy - 22 * u, br, cy + 22 * u, (4, 2, 6))
        pill(bl + 7 * u, cy - 15 * u, br - 7 * u, cy + 15 * u, (106, 102, 108))
        box(fx - 5 * u, cy - 36 * u, fx + 5 * u, cy + 28 * u, (22, 16, 32))
        box(fx - 1.5 * u, cy - 36 * u, fx + 1.5 * u, cy + 28 * u, (138, 130, 152))
        py = 91
    elif kind == "apollo":
        ins = abs(fish - bar) <= bar_w / 2

        def veil(a, b, c, d, col, k):                                          # see-through
            a, c, b, d = max(0, round(a)), min(W, round(c)), max(0, round(b)), min(H, round(d))
            if c > a and d > b:
                img[b:d, a:c] = (img[b:d, a:c] * (1 - k) + np.array(col) * k).astype(np.uint8)
        veil(x0, cy - 17 * u, x0 + tw, cy + 17 * u, (36, 20, 16), .74)
        for y in (cy - 17 * u, cy + 16 * u):
            veil(x0, y, x0 + tw, y + max(1, u), (170, 125, 80), .5)
        veil(bl, cy - 46 * u, br, cy - 36 * u, (110, 62, 48), .85)              # charge meter, over the bar
        veil(bl, cy - 46 * u, bl + (br - bl) * (prog * 3 % 1), cy - 36 * u, (250, 190, 80), .9)
        veil(bl, cy - 20 * u, br, cy + 20 * u, (92, 58, 46) if ins else (38, 17, 13), .95)
        g = lambda k: np.array((235, 145, 75)) * (1 - k) + np.array((235, 225, 110)) * k
        for k in range(20):
            a, c = bl + (br - bl) * k / 20, bl + (br - bl) * (k + 1) / 20
            box(a, cy - 20 * u, c, cy - 19 * u, g(k / 20))
            box(a, cy + 19 * u, c, cy + 20 * u, g(k / 20))
        box(bl, cy - 20 * u, bl + max(1, u), cy + 20 * u, g(0) * .6)
        box(br - max(1, u), cy - 20 * u, br, cy + 20 * u, g(1))
        for c, sg, k in ((bl + 36 * u, 1, 0), (br - 36 * u, -1, 1)):
            if one is not None and one != (sg < 0):
                continue
            for y in range(round(cy - 14 * u), round(cy + 14 * u)):
                r = abs(y + .5 - cy) / u
                a, b = (r - 17, r - 11) if r > 2.2 else (-14, 14)
                a, b = (max(-15, a), b) if sg > 0 else (-b, -max(-15, a))
                box(c + a * u, y, c + b * u, y + 1, g(k))
        veil(fx - 5 * u, cy - 33 * u, fx + 5 * u, cy + 29 * u, (30, 14, 10), .6)
        for a in (-5.5, 4.5):
            veil(fx + a * u, cy - 33 * u, fx + a * u + max(1, u), cy + 29 * u, (225, 150, 90), .55)
        py = 50
    elif kind == "requiem":
        box(x0, cy - 17 * u, x0 + tw, cy + 17 * u, (38, 28, 25))
        for y in range(round(cy - 22 * u), round(cy + 22 * u)):
            k = min(1, max(0, (y - cy + 20 * u) / (32 * u)))
            box(bl, y, br, y + 1, (30 + 36 * k, 70 + 110 * k, 52 + 92 * k))
        for y in (cy - 22 * u, cy + 17 * u):
            box(bl, y, br, y + 4 * u, (100, 193, 160))
        for c, sg in ((bl + 37.5 * u, 1), (br - 37.5 * u, -1)):
            if one is not None and one != (sg < 0):
                continue
            for y in range(round(cy - 14 * u), round(cy + 14 * u)):
                r = abs(y + .5 - cy) / u
                a, b = (r - 17, r - 11) if r > 2.2 else (-14, 14)
                a, b = (max(-15, a), b) if sg > 0 else (-b, -max(-15, a))
                box(c + a * u, y, c + b * u, y + 1, (6, 14, 10))
        for y in range(round(cy - 34 * u), round(cy + 29 * u)):
            k = (y - cy + 34 * u) / (63 * u)
            box(fx - 6 * u, y, fx + 6 * u, y + 1, (52, 115 + 15 * k, 98 + 12 * k))
            box(fx - 3.5 * u, y, fx + 3.5 * u, y + 1, (18 + 14 * k, 45 + 45 * k, 38 + 34 * k))
        py = 58
    else:
        rng = np.random.default_rng(4)
        for i in range(90):                                                    # leaves around the neck
            a, b = rng.uniform(-.02, 1.0) * tw, rng.choice((-1, 1)) * rng.uniform(22, 48)
            box(x0 + a, cy + (b - 6) * u, x0 + a + 14 * u, cy + (b + 6) * u, rng.integers(10, 70, 3))
        box(x0 - 30 * u, cy - 24 * u, x0 + tw + 30 * u, cy + 24 * u, (24, 26, 22))
        for k in (-14, -7, 0, 7, 14):
            box(x0, cy + k * u, x0 + tw, cy + (k + 1.4) * u, (66, 68, 62))
        box(bl, cy - 20 * u, br, cy + 20 * u, (92, 104, 92))
        box(bl + 3 * u, cy - 17 * u, br - 3 * u, cy + 17 * u, (52, 42, 42))
        m = (bl + br) / 2
        box(m - 24 * u, cy - 11 * u, m + 24 * u, cy + 5 * u, (18, 18, 14))
        box(m - 24 * u, cy - 11 * u, m + 24 * u, cy - 9 * u, (170, 166, 150))
        for y in range(-52, 56):
            hw = 8.0 if y < 5 else 8.0 - (y - 5) * .14
            box(fx - hw * u, cy + y * u, fx, cy + (y + 1) * u, (84, 84, 80))
            box(fx, cy + y * u, fx + hw * u, cy + (y + 1) * u, (172, 172, 170))
        py = 54
    p0, p1 = cx - 0.1083 * rw, cx + 0.1083 * rw
    full, empty = ((110, 172, 108), (14, 14, 12)) if kind == "fairy" else ((240, 175, 80), (46, 27, 31)) if kind == "apollo" else ((62, 178, 142), (38, 28, 26)) if kind == "requiem" else ((250, 250, 252), (50, 42, 52))
    box(p0, cy + (py - 5) * u, p1, cy + (py + 5) * u, empty)
    box(p0, cy + (py - 5) * u, p0 + (p1 - p0) * prog, cy + (py + 5) * u, full)
