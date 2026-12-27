"""
The Oppressor's own reel and its parry  (FischMacro / elderclock).

The reel is a black guitar neck with light frets, always at the same places; the bar is a blue-grey
box while the fish is on it and a nearly black one (a bit lighter than the neck) while it isn't; the
marker is a silver spear. After a missed parry everything is red and the bar stands still for 2 s.

The parry, timed on recordings of it (seconds):
  * a black diamond in white corner brackets marks the landing spot; the brackets stay wide for
    0.4 s, close, and 1.3 s after they came the inside turns light blue (the glow) for 0.13 s,
  * the ball lands 0.2 s after the glow began. A press then, with the bar on the spot, parries it,
  * the ball bounces and is back about 1.5 s after that press, somewhere else. There is no mark this
    time, only a soft light on the neck, from about 1 s after the press on.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

from .skins import SKINS, TRACK_HALF, _Skin, _runs

OPP_MODE = "rod:oppressor"
FRETS = (0.0875, 0.171, 0.275, 0.389, 0.526, 0.688, 0.868)      # along the track
TALL = 42                       # track height at 1080 rows


def _mid(I, y0: int, y1: int) -> np.ndarray:
    """Brightest channel per column in the upper half of the track: bare neck ~3, bar 30 or 90-240."""
    h = y1 - y0
    return np.median(I[y0 + int(0.2 * h):y0 + int(0.48 * h) + 1].max(axis=2), axis=0)


class Oppressor(_Skin):
    name = "oppressor"

    def rows(self, I, s):
        n = I.shape[1]
        k, far = max(1, int(round(3 * s))), max(4, int(round(10 * s)))
        hit = np.zeros(I.shape[0], int)
        for f in FRETS:
            x = int(round(f * (n - 1)))
            V = I[:, x - far - k:x + far + k + 1].max(axis=2)
            m = V.shape[1] // 2
            line = V[:, m - k:m + k + 1].max(axis=1)
            side = np.maximum(V[:, :k + 1].mean(axis=1), V[:, -k - 1:].mean(axis=1))
            hit += line - side > 28
        out, tall = [], int(round(TALL * s)) - 1
        for a, b in _runs(hit >= 2, max(2, int(4 * s))):
            if not 32 * s <= b - a + 1 <= 54 * s or a + tall >= I.shape[0]:
                continue
            # its light upper edge
            strip = I[max(0, a - int(6 * s)):a + int(14 * s)].max(axis=2)
            bare = strip[-int(5 * s):].max(axis=0) < 24
            if bare.sum() < 60 * s:
                continue
            line = np.median(strip[:, bare], axis=1)
            q = max(2, int(3 * s))
            top = max(range(len(line) - 2 * q), key=lambda i: line[i:i + q].mean() - line[i + q + 1:i + 2 * q + 1].mean())
            a = max(0, max(0, a - int(6 * s)) + top - int(round(2 * s)))
            if a + tall >= I.shape[0]:
                continue
            # the bare neck: black upper half, dotted light lower half
            v = _mid(I, a, a + tall)
            low = I[a + int(0.68 * tall):a + int(0.86 * tall)].max(axis=2).mean(axis=0)
            neck = float(((v < 20) & (low > v + 18)).mean())
            if neck > 0.2:
                out.append((neck * int(hit[a:b + 1].sum()), a, a + tall))
        out.sort(reverse=True)
        return [(a, b) for _, a, b in out[:3]]

    def bar(self, I, y0, y1, s, width):
        v = _mid(I, y0, y1)
        n = v.size
        on = v > 20
        for f in FRETS:                                         # frets are no bar
            x, k = int(round(f * (n - 1))), max(2, int(round(5 * s)))
            a, b = max(0, x - k), min(n, x + k + 1)
            on[a:b] = v[max(0, a - 2)] > 20 and v[min(n - 1, b + 1)] > 20
        runs = [r for r in _runs(on, int(3 * s)) if r[1] - r[0] >= 40 * s]
        if not runs:
            return None
        big = max(runs, key=lambda r: r[1] - r[0])
        m = float(np.median(v[big[0]:big[1] + 1]))              # its shade now
        same = on & (np.abs(v - m) <= max(12.0, 0.28 * m))
        parts, runs = [r for r in _runs(same, int(16 * s)) if r[1] - r[0] >= 20 * s], []
        for r in parts:                                         # brackets or the spear may split it
            if runs and r[0] - runs[-1][1] <= 64 * s:
                runs[-1] = (runs[-1][0], r[1])
            else:
                runs.append(r)
        if not runs:
            return None
        a, b = max(runs, key=lambda r: r[1] - r[0])
        # on to the very edge: the rim is a little lighter or darker than the box
        while a > 0 and on[a - 1] and big[0] <= a - 1 and a > runs[0][0] - 5 * s:
            a -= 1
        while b < n - 1 and on[b + 1] and b + 1 <= big[1] and b < runs[-1][1] + 5 * s:
            b += 1
        self.score = float(b - a)
        if width and abs((b - a) - width) > 5 * s:
            # part of it hidden (ball, brackets, a flash): where does the known width fit best?
            w = int(round(width))
            if w >= n:
                return None
            c = np.r_[0, np.cumsum(same)]
            fit = c[w:] - c[:-w]
            best = int(fit.max())
            if best < 0.55 * w:
                return None
            at = np.flatnonzero(fit >= best - 1)
            # equal places: the one whose edges are edges
            old = np.r_[False, same, False]
            edge = [int(old[i + 1] and not old[i]) + int(old[min(n, i + w)] and not old[min(n + 1, i + w + 1)])
                    for i in at]
            a = int(at[int(np.argmax(edge))])
            b = a + w
        return a, min(n - 1, b)

    def fish(self, I, y0, y1, s, bar, last):
        # light against both sides, from above the neck to below it (a fret ends at the neck)
        a, b = max(0, y0 - int(24 * s)), min(I.shape[0], y1 + int(26 * s))
        L = I[a:b].astype(np.float32).mean(axis=2)
        k = max(4, int(round(13 * s)))
        r = np.full_like(L, -99)
        r[:, k:-k] = L[:, k:-k] - np.maximum(L[:, 2 * k:], L[:, :-2 * k])
        t0, t1 = y0 - a, y1 - a
        g = max(2, int(5 * s))
        up, dn = (r[:max(1, t0 - g)] > 14).mean(axis=0), (r[t1 + g:] > 14).mean(axis=0)
        score = 0.5 * (r[t0 + g:t1 - g] > 12).mean(axis=0) + 0.25 * up + 0.25 * dn
        n = score.size
        for f in FRETS + (0.0,):
            x, q = int(round(f * (n - 1))), max(2, int(round(6 * s)))
            w = slice(max(0, x - q), x + q + 1)
            score[w] -= 0.4 * (up[w] + dn[w] < 0.5)
        if last is not None:
            score = score - 0.15 * np.minimum(1.0, np.abs(np.arange(n) - last) / (90 * s))
        m = max(1, int(round(2 * s)))
        score = np.convolve(score, np.ones(2 * m + 1) / (2 * m + 1), mode="same")
        x = int(np.argmax(score))
        if score[x] < 0.33:
            return None
        q = max(3, int(9 * s))
        near = np.arange(max(0, x - q), min(n, x + q + 1))
        v = np.clip(score[near] - 0.6 * score[x], 0, None)
        return float((near * v).sum() / v.sum())

    def sure(self, I, y0, y1, s, bar):
        v = _mid(I, y0, y1)
        p, n = int(10 * s), v.size
        out = np.r_[v[int(.02 * n):max(0, bar[0] - p)], v[bar[1] + p:int(.95 * n)]]
        inner = v[bar[0] + p:bar[1] - p]
        return (out.size > 40 * s and float(np.median(out)) < 26 and inner.size > 40 * s
                and float(np.median(inner)) > float(np.median(out)) + 14)


SKINS[OPP_MODE] = (Oppressor,)


class Parry:
    """Reads the landing spot and says where the bar should be and when to press the special key.
    Give look() the picture the reel was read from (search region or lock band) and its result."""
    GLOW_AT = 1.30          # s from the brackets to the glow
    HOLD = 0.04             # press this long into the glow (as soon as it ends if that is earlier)
    LATE = 0.20             # the bar may still arrive this long after the glow began
    BACK = 1.45             # s from the first press until the ball is back
    BACK_LATE = 1.55
    LIGHT_AT = 0.85         # look for the light of the second ball from here on

    def __init__(self) -> None:
        self.hits = self.misses = 0
        self.reset()

    def reset(self) -> None:
        """A new reel; the counters stay."""
        self.stage = 0                          # 0 nothing, 1 the marked ball, 2 the bounced one
        self.spot: Optional[float] = None       # landing spot, 0..1 along the track
        self.t0 = self.seen = 0.0               # brackets first / last seen, or time of the first press
        self.glow: Optional[float] = None
        self._new: Optional[Tuple[float, float]] = None
        self._light: List[float] = []
        self._done: Optional[float] = None      # pressed (or landed): wait for the red
        self._pressed = False
        self._red = False
        self._bar: Optional[Tuple[float, float]] = None

    def region(self, vr, client_w: int, client_h: int) -> Tuple[int, int, int, int]:
        """x, y, w, h inside the window. All of it lies in the reel reader's own search region."""
        half = int(TRACK_HALF * client_w) + int(0.02 * client_h)
        return client_w // 2 - half, int(0.72 * client_h), 2 * half, int(0.24 * client_h)

    # ------------------------------------------------------------------ reading
    @staticmethod
    def _brackets(T, s: float) -> Optional[Tuple[float, float, bool]]:
        """(middle, width, glowing) of the brackets on the track rows T, in pixels."""
        h = T.shape[0]
        c, q, e = h // 2, max(2, int(round(4 * s))), max(1, int(round(s)))
        lo = T.min(axis=2)
        u = max(3, int(round(10 * s)))
        arm = ((lo[e:u] > 195).mean(axis=0) > 0.6) & ((lo[h - u:h - e] > 195).mean(axis=0) > 0.6) \
            & ((lo[c - q:c + q + 1] > 195).mean(axis=0) < 0.35)
        runs = [r for r in _runs(arm, 1) if r[1] - r[0] + 1 <= 9 * s + 1]
        mid = np.median(T[c - q:c + q + 1].max(axis=2), axis=0)
        best = None
        for i, l in enumerate(runs):
            for r in runs[i + 1:]:
                w, m = r[1] - l[0], (l[0] + r[1]) / 2
                if not 40 * s <= w <= 155 * s:
                    continue
                d0, d1, x = int(5 * s), int(12 * s), int(m)
                side = np.r_[mid[x - d1:x - d0], mid[x + d0 + 1:x + d1 + 1]]      # the black diamond
                if side.size and np.median(side) < 45 and (best is None or w < best[1]):
                    i0, i1 = max(2, int(6 * s)), max(4, int(11 * s))
                    y = slice(max(2, int(3 * s)), max(4, int(9 * s)))
                    p = np.concatenate([T[y, l[0] + i0:l[0] + i1].reshape(-1, 3),
                                        T[y, r[1] - i1 + 1:r[1] - i0 + 1].reshape(-1, 3)])
                    R, G, B = np.median(p, axis=0)
                    best = (m, w, bool(w <= 64 * s and G > 152 and R > 128 and B >= G >= R))
        return best

    @staticmethod
    def _is_red(T) -> bool:
        p = T.reshape(-1, 3)
        p = p[p.max(axis=1) > 70]
        return len(p) > 50 and float(((p[:, 0] > 1.7 * p[:, 1]) & (p[:, 0] > 1.4 * p[:, 2])).mean()) > 0.75

    @staticmethod
    def _soft_light(T, s: float, bar: Tuple[float, float], fish: float) -> Optional[float]:
        """Pixel column of the wide soft light the second ball throws ahead."""
        n = T.shape[1]
        v = _mid(T, 0, T.shape[0] - 1).astype(np.float32)
        a, b = int(bar[0] * n), int(bar[1] * n)
        ok = np.ones(n, bool)

        def off(x, k):
            ok[max(0, int(x - k)):max(0, int(x + k) + 1)] = False
        for f in FRETS:
            off(f * (n - 1), 6 * s)
        off(fish * n, 14 * s), off(a, 9 * s), off(b, 9 * s), off(0, 12 * s)
        inside = np.zeros(n, bool)
        inside[max(0, a):b + 1] = True
        d = v - 4
        q = ok & inside
        if q.sum() > 20 * s:
            m = float(np.median(v[q]))
            d[inside] = (v[inside] - m) * (1.0 if m < 60 else 1.6)
        xs = np.flatnonzero(ok)
        if xs.size < 0.4 * n:
            return None
        d = np.interp(np.arange(n), xs, d[xs])
        k = max(5, int(36 * s))
        sm = np.convolve(d, np.ones(k) / k, mode="same")
        x = int(np.argmax(sm))
        if sm[x] < 13:
            return None
        w = np.clip(sm - 0.5 * sm[x], 0, None)
        lo, hi = max(0, x - int(60 * s)), min(n, x + int(60 * s) + 1)
        return float((np.arange(lo, hi) * w[lo:hi]).sum() / w[lo:hi].sum())

    def look(self, img, vr, region_x: int, region_y: int, client_w: int, client_h: int, now: float) -> None:
        if vr is None or not vr.present or vr.track_rows is None:
            self._clock(now)
            return
        s = client_h / 1080.0
        y0, y1 = vr.track_rows
        half, cx = TRACK_HALF * client_w, client_w / 2.0 - region_x
        x0, x1 = max(0, int(round(cx - half))), min(img.shape[1], int(round(cx + half)) + 1)
        if y0 < 0 or y1 >= img.shape[0]:
            self._clock(now)
            return
        T = img[y0:y1 + 1, x0:x1].astype(np.int16)
        n = float(T.shape[1] - 1)
        d = vr.det
        self._bar = (d.bar_center, d.bar_width)
        self._red = self._is_red(T)
        if self._red:
            if self.stage or self._done is not None:
                self.misses += 1
                self.stage, self._done, self.spot = 0, None, None
            self._new = None
            return
        b = self._brackets(T, s)
        if b is not None and self.stage == 2 and now - self.t0 < 0.5:
            b = None                                            # the mark that was just pressed
        if b is not None:
            x, glow = b[0] / n, b[2]
            if self.stage != 1 or self.spot is None or abs(x - self.spot) > 0.03:
                if self._new is None or abs(x - self._new[0]) > 0.02 or now - self._new[1] > 0.25:
                    self._new = (x, now)                        # believe it the second time
                else:
                    if self._done is not None:
                        self.hits, self._done = self.hits + 1, None
                    self.stage, self.spot, self.t0, self.glow = 1, x, self._new[1], None
                    self._new, self._pressed = None, False
            if self.stage == 1:
                self.spot, self.seen = 0.5 * (self.spot + x), now
                if glow and self.glow is None:
                    self.glow = now
        elif self.stage == 2 and self.LIGHT_AT <= now - self.t0 and not self._pressed:
            x = self._soft_light(T, s, (d.bar_left, d.bar_right), d.fish_x)
            if x is not None:
                self._light = (self._light + [x / n])[-9:]
                if len(self._light) >= 2:
                    self.spot = float(np.median(self._light))
        self._clock(now)

    def _clock(self, now: float) -> None:
        if self._done is not None and now - self._done > 0.35:
            self.hits, self._done = self.hits + 1, None         # nothing turned red
        if self.stage == 1 and now - self.seen > 0.35:
            self.stage, self.spot = 0, None                     # landed, or it was taken away
        elif self.stage == 2 and now - self.t0 > self.BACK_LATE + 0.25:
            self.stage, self.spot = 0, None

    # ------------------------------------------------------------------ steering and pressing
    def lands_in(self, now: float) -> Optional[float]:
        """Seconds until the press is due."""
        if self.stage == 1:
            return (self.glow + self.HOLD if self.glow is not None else self.t0 + self.GLOW_AT + self.HOLD) - now
        return self.t0 + self.BACK - now if self.stage == 2 else None

    def target(self, fish_x: float, bar_center: float, bar_width: float, now: float) -> Optional[float]:
        left = self.lands_in(now)
        if left is None or self._pressed:
            return None
        h, lo, hi = bar_width / 2, bar_width / 2, 1 - bar_width / 2
        if lo > hi:
            return 0.5
        room = max(0.0, h - max(0.035, 0.12 * bar_width))
        if self.spot is None:                   # it can come down anywhere: near the middle, fish kept
            c = min(max(0.5, fish_x - room), fish_x + room)
            return float(min(max(c, lo), hi))
        c = min(max(fish_x, self.spot - room), self.spot + room)
        c = min(max(c, lo), hi)
        if abs(c - fish_x) > h - 0.01:          # not both: the fish as long as there is time
            if left > 0.40 + abs(c - bar_center) / 0.8:
                return None
        if left < 0.6 and abs(bar_center - self.spot) > room:
            c = min(max(self.spot, lo), hi)     # not on it yet: straight there, no soft landing beside it
        return float(c)

    def covered(self) -> bool:
        return self.spot is None or (self._bar is not None
                                     and abs(self._bar[0] - self.spot) <= self._bar[1] / 2 - 0.008)

    def press(self, now: float) -> bool:
        if self._pressed or self._red or not self.stage:
            return False
        if self.stage == 1:
            if self.glow is None or now - self.glow > self.LATE:
                return False
            due = now - self.glow >= self.HOLD or now - self.seen > 0.03
        else:
            due = self.BACK <= now - self.t0 <= self.BACK_LATE
        if not due or not self.covered():
            return False
        self._done = now
        if self.stage == 1:                     # it bounces: once more
            self.stage, self.t0, self.spot, self._light, self.glow = 2, now, None, [], None
        else:
            self._pressed = True
        return True
