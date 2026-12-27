"""
Stellarwave Melody's reel  (FischMacro / elderclock).

The rod draws its own minigame: a wide bar with a light blue - pink - purple gradient and a thin
light blue rim, a fish line that is light blue at the top and pink at the bottom, and no track worth
the name. For the first seconds of a reel the scene goes dark and the Zodiac Wheel runs: twelve signs
pop up on twelve fixed spots along the track, one every ~0.2 s, in the order they want to be clicked.
A clicked sign turns white and lights a star in the row above. The stars carry over to the next reel
(only the signs still missing come up there); after the twelfth a fresh set comes up.

  * StellarVision reads bar, fish and progress, with and without the wheel.
  * ZodiacWheel remembers in which order the signs came up and says where to click next. When it did
    not see them come up it goes by their shapes, comparing them with the row of small signs on top.

Sizes measured at 1920 x 1080: sideways everything goes with the window's width, upright with its height.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

from .vision import Pill, ReelVision, VisionResult

STELLAR_MODE = "rod:stellarwave_melody"

X0, X1, Y0, Y1 = 0.20, 0.80, 0.66, 0.97     # what to capture
TRACK_HALF = 481.0                          # middle to the first / last sign = end of the track
SLOT = 2 * TRACK_HALF / 11                  # from sign to sign
STAR = 66.5                                 # from star to star
STAR_UP, ICON_UP = 141.0, 197.0             # stars and small signs above the middle of the bar
PROG_DOWN, PROG_HALF = 72.0, 259.0          # progress bar below it
RIM = (40, 60)                              # height of the light blue rim's upright parts
FISH_UP, FISH_DOWN = 38.0, 35.0

# the bar's colours from left to right, the fish line's from top to bottom
BAR_RGB = np.array([(175, 218, 243), (177, 211, 232), (186, 200, 226), (198, 189, 223), (204, 179, 218),
                    (208, 167, 211), (211, 158, 200), (214, 145, 193), (213, 137, 188), (208, 132, 187),
                    (200, 128, 186), (190, 123, 184), (179, 118, 182), (170, 114, 181), (161, 110, 180),
                    (152, 107, 179), (142, 103, 173), (130, 98, 170), (123, 93, 167), (120, 92, 166),
                    (117, 91, 161), (115, 91, 157), (109, 92, 152), (103, 88, 144), (96, 86, 136)], np.float32)
FISH_RGB = np.array([(168, 217, 228), (174, 207, 229), (177, 201, 227), (181, 196, 225), (184, 188, 220),
                     (184, 183, 218), (186, 176, 215), (189, 168, 206), (191, 162, 201), (191, 158, 199),
                     (197, 148, 192), (200, 143, 189)], np.float32)


def _cyan(a: np.ndarray) -> np.ndarray:
    r, g, b = a[..., 0].astype(np.int16), a[..., 1].astype(np.int16), a[..., 2].astype(np.int16)
    return (b > 195) & (g > 165) & (g - r >= 18) & (b >= g) & (b - g < 60)


def _runs(on: np.ndarray, gap: int = 0) -> List[Tuple[int, int]]:
    """(first, last) of every run of True, holes of up to `gap` filled."""
    ix = np.flatnonzero(on)
    if ix.size == 0:
        return []
    cut = np.flatnonzero(np.diff(ix) > gap + 1)
    return list(zip(ix[np.r_[0, cut + 1]].tolist(), ix[np.r_[cut, ix.size - 1]].tolist()))


PIANO = 0.005                                       # the piano sits that much left of the middle (of the width)


class StellarVision(ReelVision):
    """Drop-in for ReelVision (same results, its own capture region)."""
    COAST = 12                  # frames the fish line may be hidden (a white sign, the first slash)

    @staticmethod
    def search_region(client_w: int, client_h: int) -> Tuple[int, int, int, int]:
        x0, x1 = int(client_w * X0), int(client_w * X1)
        y0, y1 = int(client_h * Y0), int(client_h * Y1)
        return x0, y0, x1 - x0, y1 - y0

    def reset(self) -> None:
        super().reset()
        self.own = True
        self.progress: Optional[float] = None
        self.yc: Optional[int] = None               # middle of the bar, search region rows
        self._bar: Optional[Tuple[float, float]] = None
        self._bw: Optional[float] = None            # the bar's width, px
        self._bw_new = (0.0, 0)                     # another width, and how often in a row
        self._fish: Optional[float] = None
        self._hidden = 0

    def lock_band(self, client_h: int):
        return None                                 # stars and progress are wanted too

    def analyze(self, img: np.ndarray, client_w: int, client_h: int,
                region_x: int, row_off: int = 0) -> VisionResult:
        self._client_h, self._row_off = client_h, row_off
        self._region_y = int(client_h * Y0) + row_off
        kx, ky = client_w / 1920.0, client_h / 1080.0
        cx = client_w / 2.0 - region_x
        res = VisionResult(reason="no stellar bar")
        found = self._find_bar(img, cx, kx, ky)
        if found is None:
            self._miss += 1
            if self._miss > 8:
                self.yc = None
            if self._miss > 25:
                self._bar = self._bw = self._fish = None
            return res
        yc, l, r = found
        fish = self._find_fish(img, yc, cx, kx, ky, l, r)
        if fish is None:
            res.reason = "no fish line"
            self._miss += 1
            return res
        self._miss, self.yc, self._bar = 0, yc, (l, r)
        self.progress = self._read_progress(img, yc, cx, kx, ky)
        half = TRACK_HALF * kx
        x0, span = cx - half, 2 * half
        d = res.det
        d.fish_detected = d.bar_detected = d.active = True
        d.fish_x = float(np.clip((fish - x0) / span, 0.0, 1.0))
        d.fish_confidence = 0.5 if self._hidden else 0.95
        d.bar_left = float(np.clip((l - x0) / span, 0.0, 1.0))
        d.bar_right = float(np.clip((r - x0) / span, 0.0, 1.0))
        d.bar_center = 0.5 * (d.bar_left + d.bar_right)
        d.bar_width = d.bar_right - d.bar_left
        hh = int(round(26 * ky))
        res.track_rows = (yc - hh, yc + hh)
        res.track_cols = (int(round(x0)), int(round(x0 + span)))
        res.bar_px = (int(round(l)), int(round(r)))
        res.pill = Pill(x0=int(fish - 5 * kx), x1=int(fish + 5 * kx), top=int(yc - 39 * ky), bot=int(yc + 38 * ky),
                        color=(187, 170, 210), score=1.0)
        res.edge_strength = res.bar_contrast = 1.0
        res.reason, res.present = "", True
        self._last_pill_cx = fish
        return res

    # ---------------------------------------------------------------- bar
    def _find_bar(self, img, cx, kx, ky) -> Optional[Tuple[int, float, float]]:
        """Rows by the rim's upright parts (light blue for exactly the bar's height), ends by the rim."""
        h = img.shape[0]
        rows, wide = [] if self.yc is None else [self.yc], False
        while True:
            if not rows:
                if wide:
                    return None
                rows, wide = self._find_rows(img, ky), True
                continue
            yc = rows.pop(0)
            a, b = int(yc - 23 * ky), int(yc + 23 * ky) + 1
            if a < 0 or b > h:
                continue
            rim = _cyan(img[a:b]).mean(axis=0)
            if not wide and float(rim.max(initial=0.0)) < 0.95:      # it slides in, or got a bump
                y = self._find_rows(img, ky)
                if y and min(abs(q - yc) for q in y) > 1:
                    continue
            got = self._ends(img, rim, yc, cx, kx, ky)
            if got is not None:
                return (yc,) + got

    @staticmethod
    def _find_rows(img, ky) -> List[int]:
        """Rows that may be the middle of the bar, likeliest first."""
        a, b = int((0.80 - Y0) * 1080 * ky), min(img.shape[0], int((0.95 - Y0) * 1080 * ky))
        m = _cyan(img[a:b, ::2])
        n = m.shape[0]
        pad = np.zeros((m.shape[1], n + 2), np.int8)
        pad[:, 1:-1] = m.T
        ix = np.flatnonzero(pad[:, 1:] != pad[:, :-1])
        s, e = ix[0::2], ix[1::2]
        ln = e - s
        ok = (ln >= RIM[0] * ky - 1) & (ln <= RIM[1] * ky + 1)
        if ok.sum() < 3:
            return []
        mid = (s[ok] % (n + 1)) + ln[ok] / 2.0 - 0.5
        cnt = np.bincount(np.round(mid).astype(int), minlength=n)
        cnt = np.convolve(cnt, np.ones(5), "same")
        out = []
        for _ in range(3):
            y = int(np.argmax(cnt))
            if cnt[y] < 3:
                break
            out.append(a + int(round(float(np.median(mid[np.abs(mid - y) <= 3])))))
            cnt[max(0, y - 6):y + 7] = 0
        return out

    def _ends(self, img, rim, yc, cx, kx, ky) -> Optional[Tuple[float, float]]:
        """Every pair of ends that makes sense, judged by the colours in between."""
        w = img.shape[1]
        half = TRACK_HALF * kx
        lo, hi = cx - half - 14 * kx, cx + half + 14 * kx
        a, b = int(yc - 20 * ky), int(yc + 20 * ky) + 1
        mid = np.sort(img[a:b:3], axis=0)
        mid = mid[mid.shape[0] // 2].astype(np.float32)             # median colour per column
        lum = mid.mean(axis=1)
        fr = max(3, int(round(9 * kx)))                              # beyond the rim: the dark frame
        left, right = [], []
        for s, e in _runs(rim >= 0.6, max(1, int(3 * kx))):
            if e - s + 1 >= 5 * kx and lo <= s <= hi and lum[max(0, s - fr):s + 1].min() < lum[s:e + 1].mean() - 45:
                left.append(float(s))
            if e - s + 1 <= 9 * kx and lo <= e <= hi and lum[e:e + fr + 1].min() < lum[s:e + 1].mean() - 45 \
                    and lum[max(0, s - fr):s + 1].min() < lum[s:e + 1].mean() - 40:
                right.append(float(e))
        bw = self._bw
        frame = self._frame(img, yc, lo - 8 * kx, hi + 8 * kx, kx, ky) if bw is not None else None
        pairs = [(l, r, 0.0) for l in left for r in right if 0.18 * 2 * half <= r - l <= 0.98 * 2 * half]
        if bw is not None:                                           # one end covered by a sign
            pairs += [(l, l + bw, 0.06) for l in left] + [(r - bw, r, 0.06) for r in right]
            if frame is not None:
                pairs += [(frame[0], frame[0] + bw, 0.14), (frame[1] - bw, frame[1], 0.16)]
        elif not pairs and left:                                     # never seen whole: by the colours alone
            pairs = [(left[0], left[0] + f * 2 * half, 0.12) for f in np.arange(0.34, 0.9, 0.012)]
        keys = self._piano(lum, kx)
        if bw is not None:
            c = lo + bw / 2
            part = keys[int(c):int(hi - bw / 2) + 1]
            if part.size and part.max() >= 0.8:
                c = int(c) + float(np.flatnonzero(part >= part.max() - 0.02).mean())
                c += PIANO * bw
                pairs.append((c - bw / 2, c + bw / 2, 0.06))
            elif self._bar is not None and not any(p[2] == 0.0 for p in pairs):
                # both ends and the piano under signs: by its colours, near by
                pairs += [(self._bar[0] + q * kx, self._bar[0] + q * kx + bw, 0.10) for q in range(-42, 43, 3)]
        best = None
        for l, r, malus in pairs:
            if l < lo - 2 or r > hi + 2:
                continue
            q, near = self._colour_fit(mid, l, r, kx, 14 if malus == 0.12 else 30)
            fit, q = q - malus, q - malus + 0.6 * near
            if bw is not None and abs(r - l - bw) > 4 * kx:
                q -= 0.08
            c = int(round(0.5 * (l + r) - PIANO * (r - l)))                            # the piano sits right in the middle
            q += 0.25 * float(keys[max(0, c - 2):c + 3].max(initial=0.0))
            if best is None or q > best[0]:
                best = (q, l, r, malus, fit)
        if best is None or best[4] < (0.32 if self._bar is None else 0.15):   # (twelve signs hide a lot)
            return None
        _, l, r, malus, _ = best
        if malus == 0.0:                                             # both ends seen: that is the width
            v, n = self._bw_new
            self._bw_new = (r - l, n + 1) if abs(r - l - v) <= 3 * kx else (r - l, 1)
            if bw is None or abs(r - l - bw) <= 4 * kx or self._bw_new[1] >= 3:
                self._bw = r - l
        return l, r

    @staticmethod
    def _piano(lum, kx) -> np.ndarray:
        """Per column: how well three dark keys with light ones between them fit, if centred there."""
        dark = np.convolve((lum < 85).astype(np.float32), np.ones(max(1, int(round(3 * kx)))) / max(1, int(round(3 * kx))), "same")
        n = dark.size
        ix = np.arange(n)

        def at(d):
            return dark[np.clip(ix + int(round(d * kx)), 0, n - 1)]
        return np.maximum(0.0, (at(-10) + at(0) + at(10)) / 3 - (at(-15) + at(-5) + at(5) + at(15)) / 4)

    @staticmethod
    def _frame(img, yc, lo, hi, kx, ky) -> Optional[Tuple[float, float]]:
        """The bar's ends by the dark purple line above and below it, which no sign covers."""
        lo, hi = max(0, int(lo)), min(img.shape[1], int(hi) + 1)
        on = None
        for y in (yc - 30.5 * ky, yc + 30.5 * ky):
            y = int(round(y))
            if y < 1 or y + 1 >= img.shape[0]:
                return None
            d = np.abs(img[y - 1:y + 2, lo:hi].astype(np.int16) - np.array((84, 70, 118), np.int16)).max(axis=2).min(axis=0)
            on = d <= 22 if on is None else on & (d <= 22)
        runs = [q for q in _runs(on, int(16 * kx)) if q[1] - q[0] >= 12 * kx]
        if not runs:
            return None
        return lo + runs[0][0] + 2 * kx, lo + runs[-1][1] - 6 * kx

    @staticmethod
    def _colour_fit(mid, l, r, kx, tol=30) -> Tuple[float, float]:
        """Share of the bar whose colours are the gradient's (signs, piano and glow cover some), and how close they are."""
        u = np.linspace(0.02, 0.98, 60)
        x = np.clip(np.round(l + u * (r - l)).astype(int), 0, mid.shape[0] - 1)
        t = np.linspace(0, 1, len(BAR_RGB))
        want = np.stack([np.interp(u, t, BAR_RGB[:, k]) for k in range(3)], axis=1)
        d = np.abs(mid[x] - want).max(axis=1)
        return float((d <= tol).mean()), float(np.maximum(0.0, 1.0 - d / 30.0).mean())

    # ---------------------------------------------------------------- fish
    def _find_fish(self, img, yc, cx, kx, ky, l, r) -> Optional[float]:
        h, w = img.shape[:2]
        ys = np.round(yc + np.linspace(-FISH_UP, FISH_DOWN, 24) * ky).astype(int)
        if ys[0] < 0 or ys[-1] >= h:
            return None
        t = np.linspace(0, 1, len(FISH_RGB))
        want = np.stack([np.interp(np.linspace(0, 1, 24), t, FISH_RGB[:, k]) for k in range(3)], axis=1)
        half = TRACK_HALF * kx
        x0, x1 = max(0, int(cx - half - 12 * kx)), min(w, int(cx + half + 12 * kx))
        d = np.abs(img[ys, x0:x1].astype(np.float32) - want[:, None, :])
        hit = (np.maximum(np.maximum(d[..., 0], d[..., 1]), d[..., 2]) <= 40).astype(np.float32)
        # above and below the bar's frame nothing else has these colours
        tip = hit[:2].mean(axis=0) + hit[-2:].mean(axis=0)
        s = 0.75 * hit[2:-2].mean(axis=0) + 0.35 * tip
        k = max(3, int(round(8 * kx)))
        cs = np.concatenate([[0.0], np.cumsum(s)])
        box = (cs[k:] - cs[:-k]) / k
        # the line is narrow: what lies beside it doesn't match as well
        g = max(2, int(round(5 * kx)))
        side = np.full(box.size, 0.0)
        ix = np.arange(box.size)
        side = np.maximum(box[np.clip(ix - k - g, 0, box.size - 1)], box[np.clip(ix + k + g, 0, box.size - 1)])
        q = box - 0.5 * side
        if self._fish is not None:
            q = q - 0.15 * np.minimum(1.0, np.abs(ix + x0 + 0.5 * (k - 1) - self._fish) / (0.15 * 2 * half))
        i = int(np.argmax(q))
        if q[i] >= 0.42 and box[i] >= 0.62:
            top = np.flatnonzero(box[max(0, i - k):i + k + 1] >= box[i] - 0.02) + max(0, i - k)
            self._fish = float(top.mean() + x0 + 0.5 * (k - 1))
            self._hidden = 0
            return self._fish
        self._hidden += 1
        if self._fish is None or self._hidden > self.COAST:
            self._fish = None if self._hidden > self.COAST else self._fish
            return None
        return self._fish

    # ---------------------------------------------------------------- progress
    @staticmethod
    def _read_progress(img, yc, cx, kx, ky) -> Optional[float]:
        y = int(round(yc + PROG_DOWN * ky))
        x0, x1 = int(cx - (PROG_HALF - 3) * kx), int(cx + (PROG_HALF - 2) * kx)
        if y + 2 >= img.shape[0]:
            return None
        row = np.median(img[y - 1:y + 2, x0:x1], axis=0)
        on = _cyan(row)
        if not on[:max(2, int(8 * kx))].any():
            return None
        rest = float((~on & (row.max(axis=1) < 90)).mean())
        runs = _runs(on, int(26 * kx))                    # a red slash runs along it now and then
        end = runs[0][1] + 1
        if end + rest * row.shape[0] < 0.75 * row.shape[0]:
            return None                                   # not the bar's black rest behind it
        return float(min(1.0, end / row.shape[0]))


class _Slot:
    def __init__(self) -> None:
        self.empty_t: Optional[float] = None        # last seen empty
        self.seen_t: Optional[float] = None         # first seen with a sign in it
        self.white = False                          # clicked
        self.done = False                           # the same, known from its star
        self.none = 0                               # looks in a row without a sign
        self.unsure = False                         # seen_t may be wrong


class ZodiacWheel:
    """Which sign to click next. Feed it every frame, also those before the reel is confirmed."""
    RETRY = 0.30
    TRIES = 3
    SETTLE = 0.10                                   # a sign grows to its size in about that time

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.slots = [_Slot() for _ in range(12)]
        self.lit: Optional[int] = None              # stars lit (None: no wheel on screen)
        self.last_look: Optional[float] = None
        self._stars_were: Optional[int] = None
        self._geo = None
        self._img = self._vr = None
        self._pick = None
        self._click_t = -1e9
        self._click = None                          # (slot, lit) of the last click
        self._tries = {}
        self._clicks = {}                           # sign -> slot clicked for it last
        self._shape_t = -1e9
        self._shape = None
        self._tpl = None

    # ---------------------------------------------------------------- reading
    def look(self, img: np.ndarray, vr: VisionResult, client_w: int, client_h: int, region_x: int, now: float) -> None:
        if not vr.present or vr.bar_px is None:
            return
        if self.last_look is not None and now - self.last_look > 1.0:
            self.reset()                            # another reel
        kx, ky = client_w / 1920.0, client_h / 1080.0
        yc = 0.5 * (vr.track_rows[0] + vr.track_rows[1])
        cx = client_w / 2.0 - region_x
        self._geo = (yc, cx, kx, ky, region_x, int(client_h * Y0))
        self._img, self._vr = img, vr
        lit = self._stars(img, yc, cx, kx, ky)
        if lit is not None and lit != self._stars_were:
            self._tries.clear()
            if self._stars_were is not None and lit < self._stars_were:      # a new set
                self.slots = [_Slot() for _ in range(12)]
                self._click = self._shape = None
                self._clicks.clear()
            for k, i in self._clicks.items():
                if k < lit:                         # its star is lit: that slot is done, whatever it looks like
                    self.slots[i].done = True
            self._stars_were = lit
        self.lit = lit
        self._read_slots(img, vr, yc, cx, kx, ky, now)
        self.last_look = now

    @staticmethod
    def _stars(img, yc, cx, kx, ky) -> Optional[int]:
        """Lit stars; None when the row is not there (or still sliding in)."""
        y = int(round(yc - STAR_UP * ky))
        g = max(1, int(round(3 * min(kx, ky))))
        if y - g < 0:
            return None
        state = []
        for i in range(12):
            x = int(round(cx + (i - 5.5) * STAR * kx))
            c = np.median(img[y - g:y + g + 1, x - g:x + g + 1].reshape(-1, 3), axis=0)
            if c.min() > 205:
                state.append(1)
            elif c[2] > c[1] + 25 and c[0] > c[1] + 8 and c.max() < 175:
                state.append(0)
            else:
                return None
        n = sum(state)
        return n if state == [1] * n + [0] * (12 - n) else None

    def _background(self, x, l, r, kx):
        t = np.linspace(0, 1, len(BAR_RGB))
        u = (x - l) / max(1.0, r - l)
        return np.stack([np.interp(u, t, BAR_RGB[:, k]) for k in range(3)], axis=1)

    @staticmethod
    def _columns(width, i, vr, cx, kx, bw):
        """Columns around slot i (first, last + 1) and which of them show neither fish, bar end nor piano."""
        x = cx + (i - 5.5) * SLOT * kx
        x0, x1 = max(0, int(x - bw * kx)), min(width, int(x + bw * kx) + 1)
        xs = np.arange(x0, x1)
        l, r = vr.bar_px
        use = (np.abs(xs - vr.pill.cx) > 9 * kx) & (np.abs(xs - l + kx) > 8 * kx) & (np.abs(xs - r - kx) > 8 * kx)
        use &= np.abs(xs - 0.5 * (l + r) + PIANO * (r - l)) > 25 * kx
        half = (TRACK_HALF + 6) * kx                        # the little arrows start there
        use &= (xs > cx - half) & (xs < cx + half)
        return use, x0, x1

    def _patch(self, img, i, vr, yc, cx, kx, ky, bw, bh):
        """(sign's pixels, usable columns, white pixels) around slot i."""
        use, x0, x1 = self._columns(img.shape[1], i, vr, cx, kx, bw)
        y0, y1 = int(yc - bh * ky), int(yc + bh * ky) + 1
        a = img[y0:y1, x0:x1].astype(np.float32)
        xs = np.arange(x0, x1)
        l, r = vr.bar_px
        inside = (xs > l) & (xs < r)
        lum = a.mean(axis=2)
        white = a.min(axis=2) > 222
        ink = np.zeros(lum.shape, bool)
        if inside.any():
            bg = self._background(xs[inside], l, r, kx)
            part = a[:, inside]
            d = np.abs(part - bg[None]).max(axis=2)
            ink[:, inside] = d > 13
        out = ~inside
        if out.any():
            part = a[:, out]
            bg = np.median(part.reshape(-1, 3), axis=0)
            purple = (part[..., 2] > part[..., 1] + 18) & (part[..., 0] > part[..., 1] + 4)
            ink[:, out] = (part - bg).max(axis=2) > 45
            ink[:, out] &= purple | white[:, out]
        return ink, use, white, x0, y0

    def _read_slots(self, img, vr, yc, cx, kx, ky, now) -> None:
        for i, s in enumerate(self.slots):
            use, x0, x1 = self._columns(img.shape[1], i, vr, cx, kx, 30.0)
            if use.mean() < 0.33:
                continue                                    # something in front of it: no telling
            # strokes: steps over a few pixels. The bar's gradient and the glow of a clicked sign have none
            a = img[int(yc - 17 * ky):int(yc + 17 * ky) + 1, x0:x1].astype(np.int16)
            g = max(2, int(round(6 * kx)))
            step = np.abs(a[:, g:] - a[:, :-g]).max(axis=2) > 24
            n = float(step[:, use[g:] & use[:-g]].mean())
            a = a[:, use]
            wh = float((a.min(axis=2) > 222).mean())
            purple = float((np.abs(a - np.array((130, 100, 162), np.int16)).max(axis=2) < 26).mean())
            if n < 0.02 and wh < 0.01:
                if use.mean() < 0.8 and s.seen_t is not None:
                    s.unsure = True                         # half covered and nothing there: was that a sign?
                    continue
                s.none += 1
                if s.seen_t is None or s.none >= 2:
                    s.seen_t, s.white, s.done, s.unsure = None, False, False, False
                    s.empty_t = now
                    if self._shape is not None:
                        self._shape[i] = np.nan
                continue
            s.none = 0
            if s.seen_t is None:
                s.seen_t = now
            s.white = s.done or wh > max(0.10, purple)

    # ---------------------------------------------------------------- choosing
    def order(self) -> List[int]:
        """Slots with a sign, first come first."""
        return sorted((i for i, s in enumerate(self.slots) if s.seen_t is not None),
                      key=lambda i: self.slots[i].seen_t)

    def _first(self) -> Optional[int]:
        """The oldest sign not clicked yet, if it was seen to come up before all others."""
        todo = [i for i in self.order() if not self.slots[i].white]
        if not todo:
            return None
        i = todo[0]
        t = self.slots[i].seen_t
        if self.slots[i].empty_t is None or any(self.slots[j].unsure for j in todo):
            return None                                      # it was there from the start
        for j, s in enumerate(self.slots):
            if j != i and not s.white and (s.empty_t is None or s.empty_t < t):
                return None                                  # that one may have been there before
        return i

    def _next_no(self) -> Optional[int]:
        """Number (0 = Aries) of the sign to click next."""
        if self.lit is None or self.lit >= 12:
            return None
        n = self.lit
        while n in self._clicks and self.slots[self._clicks[n]].white:
            n += 1                                           # its star is about to light up
        return n if n < 12 else None

    GRID = (28, 42)                                 # shapes are compared 2 px apart: rows, columns
    SCALES = (1.62, 1.75, 1.9, 2.1)                 # sign on the bar / small sign, differs per sign

    def _templates(self, img, yc, cx, kx, ky) -> Optional[np.ndarray]:
        """The row of small signs, blown up to the size of the big ones and moved about a little."""
        gh, gw = self.GRID
        ys = (np.arange(gh) - (gh - 1) / 2) * 2 * ky
        xs = (np.arange(gw) - (gw - 1) / 2) * 2 * kx
        y0 = yc - ICON_UP * ky
        if y0 - 26 * ky < 0:
            return None
        lum = img[:int(y0 + 28 * ky)].min(axis=2).astype(np.float32)
        out = []
        for i in range(12):
            x0 = cx + (i - 5.5) * STAR * kx
            box = lum[int(y0 - 22 * ky):int(y0 + 22 * ky), int(x0 - 24 * kx):int(x0 + 24 * kx)] > 170
            yy, xx = np.nonzero(box)
            if yy.size < 40 * kx * ky:
                return None
            # a big sign sits right in the middle of its spot, a small one only about
            my = int(y0 - 22 * ky) + 0.5 * (yy.min() + yy.max())
            mx = int(x0 - 24 * kx) + 0.5 * (xx.min() + xx.max())
            for f in self.SCALES:
                for dy in (-3, 0, 3):
                    for dx in (-3, 0, 3):
                        a = np.clip(np.round(my + (ys + dy * ky) / f).astype(int), 0, lum.shape[0] - 1)
                        b = np.clip(np.round(mx + (xs + dx * kx) / f).astype(int), 0, lum.shape[1] - 1)
                        out.append(self._soft((lum[a][:, b] > 150).astype(np.float32)))
        return np.stack(out).reshape(12, -1, gh * gw)

    @staticmethod
    def _soft(m: np.ndarray) -> np.ndarray:
        p = np.pad(m, 1)
        return (p[1:-1, 1:-1] * 2 + p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 6

    def _shapes(self, img, vr) -> Optional[np.ndarray]:
        """(12 slots x 12 signs) likeness, NaN where a slot can't be read."""
        yc, cx, kx, ky = self._geo[:4]
        if self._tpl is None:
            self._tpl = self._templates(img, yc, cx, kx, ky)
            if self._tpl is None:
                return None
        T = self._tpl
        gh, gw = self.GRID
        T2 = T * T
        out = np.full((12, 12), np.nan)
        for i, s in enumerate(self.slots):
            if s.seen_t is None or s.white:
                continue
            ink, use, _, x0, y0 = self._patch(img, i, vr, yc, cx, kx, ky, 44.0, 30.0)
            x = cx + (i - 5.5) * SLOT * kx
            a = np.round(yc + (np.arange(gh) - (gh - 1) / 2) * 2 * ky - y0).astype(int)
            b = np.round(x + (np.arange(gw) - (gw - 1) / 2) * 2 * kx - x0).astype(int)
            ok = (b >= 0) & (b < ink.shape[1])
            b = np.clip(b, 0, ink.shape[1] - 1)
            l, r = vr.bar_px
            col = b + x0
            inside = (col > l - 9 * kx) & (col < r + 9 * kx)
            W = np.repeat((ok & use[b])[None], gh, 0)
            W[:, inside] &= (np.abs(a + y0 - yc) < 23 * ky)[:, None]     # the rim and the frame
            if W.mean() < 0.42:
                continue
            m = self._soft(ink[np.clip(a, 0, ink.shape[0] - 1)][:, b].astype(np.float32)).ravel()
            W = W.ravel().astype(np.float32)
            n = W.sum()
            mm = (m * W).sum() / n
            mv = (m * m * W).sum() / n - mm * mm
            tm, tv = T @ W / n, T2 @ W / n
            tv = tv - tm * tm
            c = (T @ (m * W) / n - tm * mm) / np.sqrt(np.maximum(tv, 1e-3) * max(mv, 1e-3))
            out[i] = c.max(axis=1)
        return out

    def read_shapes(self) -> Optional[np.ndarray]:
        """Likeness of what is on the bar, kept between frames for slots that are covered now."""
        if self._img is None:
            return None
        m = self._shapes(self._img, self._vr)
        if m is None:
            return None
        if self._shape is not None:
            old = np.isnan(m) & np.array([s.seen_t is not None and not s.white for s in self.slots])[:, None]
            m = np.where(old, self._shape, m)
        self._shape, self._shape_t = m, self.last_look
        return m

    def _by_shape(self, n: int, m: np.ndarray) -> Optional[int]:
        """The slot that shows sign n, if there is no doubt about it."""
        open_ = np.array([s.seen_t is not None and not s.white for s in self.slots])
        col = np.where(np.isnan(m[:, n]) | ~open_, -1.0, m[:, n])
        i = int(np.argmax(col))
        rest = float(np.delete(col, i).max())
        row = max([float(v) for v in m[i, n + 1:]] + [-1.0])          # the ones before n are done
        all_read = int(open_.sum()) == 12 - self.lit and not np.isnan(m[open_, n]).any()
        if all_read and col[i] >= 0.55 and n < 11:
            # it is nothing else than n, and every other slot is something else than n
            lead = np.array([m[k, n] - m[k, n + 1:].max() for k in np.flatnonzero(open_)])
            if col[i] >= row + 0.03 and int((lead > -0.03).sum()) == 1:
                return i
        if col[i] < (0.48 if all_read else 0.60) or col[i] - rest < 0.10 or col[i] < row + 0.03:
            return None
        return i

    def _better(self, i: int, n: int, m: np.ndarray) -> bool:
        """Another open slot looks more like sign n than slot i does."""
        rest = [m[j, n] for j, s in enumerate(self.slots)
                if j != i and s.seen_t is not None and not s.white and not np.isnan(m[j, n])]
        return bool(rest) and not np.isnan(m[i, n]) and max(rest) > m[i, n] + 0.1

    def next_click(self, now: float) -> Optional[Tuple[int, int]]:
        """Client px to click now, or None."""
        n = self._next_no()
        if n is None or self._geo is None or self.last_look is None or now - self.last_look > 0.1:
            return None
        if now - self._click_t < self.RETRY and not (
                self._click is not None and self.slots[self._click[0]].white):
            return None
        if not any(s.seen_t is not None and not s.white for s in self.slots):
            return None
        # one click without an effect: the order was wrong, or the click got lost. Only the shape can tell
        i = None if any(k[1] == n for k in self._tries) else self._first()
        if i is not None and (now - self.slots[i].seen_t < self.SETTLE or self._tries.get((i, n), 0) >= self.TRIES):
            return None
        if now - self._shape_t > 0.05:              # its shape has a say too (~3 ms, so not every frame)
            self.read_shapes()
            self._shape_t = now
        m = self._shape
        j = self._by_shape(n, m) if m is not None else None
        if i is None:
            i = j
        elif m is not None and (m[i, n] < 0.2 or j not in (None, i) or self._better(i, n, m)):
            return None                             # the two ways don't agree: better no click
        if i is None or now - self.slots[i].seen_t < self.SETTLE or self._tries.get((i, n), 0) >= self.TRIES:
            return None
        self._pick = (i, n)
        yc, cx, kx, ky, rx, ry = self._geo
        return int(round(rx + cx + (i - 5.5) * SLOT * kx)), int(round(ry + yc))

    def clicked(self, now: float) -> None:
        """The click next_click() asked for has been made."""
        if self._pick is None:
            return
        self._click, self._click_t = self._pick, now
        self._clicks[self._pick[1]] = self._pick[0]
        self._tries[self._pick] = self._tries.get(self._pick, 0) + 1
