"""
Bellona's Waraxe: two fish on the hook, two reels at once  (FischMacro / elderclock).

Each half of the window shows a reel of its own (the usual dark track, white bar and slate fish
marker). The left mouse button moves the left bar, the right one the right bar. A fish that is
done takes its reel away, the other one stays where it is and goes on.

  * WarVision reads one half. It is tuned to this reel: the bar turns see-through while the fish
    is outside, and slashes cross the marker all the time.
  * TwinReel looks after both halves: a reader, SteadyReel and a controller for each.
"""
from __future__ import annotations

from collections import deque
from typing import Callable, List, Optional, Set, Tuple

import numpy as np

from .config import AppConfig
from .controller import ReelController
from .detector import DetectionResult
from .lemon import LemonVision, MARK_RGB
from .steady import SteadyReel
from .vision import (PILL_CY_MIN, Pill, ReelVision, SEARCH_Y0, SEARCH_Y1, TRACK_H_PER_PILL, TRACK_W_PER_PILL, track_ratios,
                     VisionResult, _best_segment, _column_profile, _refine_edge)

WAR_MODE = "rod:bellonas_waraxe"
LEFT, RIGHT = 0, 1
OFF_W = 0.2233              # middle of each reel, from the middle of the window (x its width)
OFF_H = 0.397               # the same x its height, should the game place them that way


class WarVision(LemonVision):
    """One half's reel. Marker search and lock are LemonVision's, track and bar are read here."""

    def analyze(self, img: np.ndarray, client_w: int, client_h: int,
                region_x: int, row_off: int = 0) -> VisionResult:
        center = client_w / 2.0 - region_x
        self._client_h, self._row_off = client_h, row_off
        if self._lock_rows is None:
            self._ratios = sorted(track_ratios(client_w, client_h), reverse=True)     # a wider one can only be real
        self._region_y = int(client_h * SEARCH_Y0) + row_off
        last, coast = VisionResult(reason="no fish marker"), None
        if self._lock_rows is not None and self._color is not None:
            for p in self._locked_pill(img):
                r = self._read(img, p, center)
                if r.present and not self._hidden:
                    return self._keep(r, p, row_off)
                if r.present:
                    coast = (r, p)              # hidden behind a slash: look again first
                last = r
        for p in self._slate(img, center, client_w, client_h):
            if coast is not None and abs(p.top - coast[1].top) > 0.12 * p.height:
                continue
            r = self._read(img, p, center)
            if r.present:
                self._hidden = 0
                return self._keep(r, p, row_off)
            last = r
        if coast is not None:
            return self._keep(*coast, row_off)
        self._looks += 1
        if self._lock_rows is None and self._looks % 5 == 1:        # e.g. a marker of another colour
            r = ReelVision.analyze(self, img, client_w, client_h, region_x, row_off)
            if r.present:
                self._color = np.array(r.pill.color, np.int16)
                self._pw, self._hidden = r.pill.x1 - r.pill.x0 + 1, 0
            return r
        self._on_miss()
        return last

    COLOR_TOL = 18
    _looks = 0

    def _slate(self, img: np.ndarray, center: float, cw: int, ch: int) -> List[Pill]:
        """Upright slate-blue lines of the marker's size, best first."""
        ph = 0.0585 * ch
        half = 0.5 * max(self._ratios) * ph * 1.03
        x0, x1 = max(0, int(center - half)), min(img.shape[1], int(center + half) + 1)
        y0 = max(0, int((PILL_CY_MIN - 0.04) * ch) - self._region_y)
        part = img[y0:, x0:x1].astype(np.int16)
        if part.shape[0] < 0.7 * ph or part.shape[1] < 20:
            return []
        r, g, b = part[..., 0], part[..., 1], part[..., 2]
        hit = (np.abs(r - MARK_RGB[0]) <= 24) & (np.abs(g - MARK_RGB[1]) <= 24) \
            & (np.abs(b - MARK_RGB[2]) <= 24) & (b - r >= 7) & (b >= g - 5)
        cnt = hit.sum(axis=0)
        cols = np.flatnonzero(cnt >= 0.62 * ph)
        out: List[Pill] = []
        if cols.size == 0:
            return out
        for c in np.split(cols, np.flatnonzero(np.diff(cols) > 2) + 1):
            if not 2 <= c[-1] - c[0] + 1 <= max(5, 0.013 * cw):
                continue
            rows = np.flatnonzero(hit[:, c[0]:c[-1] + 1].mean(axis=1) >= 0.4)
            if rows.size == 0:
                continue
            run = max(np.split(rows, np.flatnonzero(np.diff(rows) > 4) + 1), key=len)
            n = run[-1] - run[0] + 1
            if not 0.68 * ph <= n <= 1.25 * ph:
                continue
            mid = 0.5 * (run[0] + run[-1]) + y0
            tall = min(max(n, 0.95 * ph), 1.1 * ph)              # blurred ends don't count as slate
            top = int(round(mid - 0.5 * tall))
            bot = int(round(mid + 0.5 * tall))
            if top < 0 or bot >= img.shape[0]:
                continue
            col = np.median(part[run[0] + 2:run[-1] - 1, c].reshape(-1, 3), axis=0)
            out.append(Pill(x0=int(c[0]) + x0, x1=int(c[-1]) + x0, top=top, bot=bot,
                            color=tuple(int(v) for v in col), score=float(cnt[c].max() / ph)))
        near = self._last_pill_cx
        out.sort(key=lambda p: -p.score if near is None else abs(p.cx - near))
        return out[:5]

    def _read_as(self, img: np.ndarray, pill: Pill, center: float, wide: float) -> VisionResult:
        res = VisionResult(pill=pill)
        h, w = img.shape[:2]
        ph = pill.height
        cy = 0.5 * (pill.top + pill.bot)
        exp = 0.5 * wide * ph
        if not center - exp * 1.05 <= pill.cx <= center + exp * 1.05:
            res.reason = "marker outside track area"
            return res
        r0, r1 = int(round(cy - 0.17 * ph)), int(round(cy + 0.17 * ph)) + 1
        out = [int(round(cy + s * k * ph)) for s in (-1, 1) for k in (0.42, 0.47)]
        if min(out) < 0 or max(out) >= h:
            res.reason = "cut off"
            return res
        full = _column_profile(img, r0, r1, 0, w)
        lum = full.mean(axis=1)

        # ---- track ends: symmetric, dark inside and brighter outside
        if self._lock_cols is not None:
            tx0, tx1 = self._lock_cols
        else:
            best, use = 0.0, None
            for hw in range(int(exp * 0.90), int(exp * 1.06) + 1):
                xl, xr = int(round(center - hw)), int(round(center + hw))
                if xl < 6 or xr > w - 7:
                    continue
                a = min(60.0, abs(float(lum[xl + 1:xl + 4].mean() - lum[xl - 4:xl - 1].mean())))
                b = min(60.0, abs(float(lum[xr - 3:xr].mean() - lum[xr + 2:xr + 5].mean())))
                if a + b > best:
                    best, use = a + b, hw
            if use is None or best < 16:
                res.reason = "no track ends"
                return res
            tx0, tx1 = int(round(center - use)), int(round(center + use))
        n = tx1 - tx0 + 1
        if n < 40 or not tx0 - 4 <= pill.cx <= tx1 + 4:
            res.reason = "track too short"
            return res

        # ---- bar: the piece that isn't dark, with the marker painted out
        prof = full[tx0:tx1 + 1].copy()
        q0, q1 = max(0, pill.x0 - tx0 - 3), min(n - 1, pill.x1 - tx0 + 3)
        if q1 >= q0:
            a = prof[q0 - 1] if q0 > 0 else prof[min(n - 1, q1 + 1)]
            b = prof[q1 + 1] if q1 + 1 < n else a
            t = np.linspace(0.0, 1.0, q1 - q0 + 1, dtype=np.float32)[:, None]
            prof[q0:q1 + 1] = a[None] * (1 - t) + b[None] * t
        step = max(1, n // 160)
        coarse = prof[:(n // step) * step].reshape(-1, step, 3).mean(axis=1)
        seg = _best_segment(coarse, max(2, int(0.1 * coarse.shape[0])))
        if seg is None or seg[2] < 0.45 or seg[3] < 14:
            res.reason = "no bar"
            return res
        ba = _refine_edge(prof, seg[0] * step, step + 3) if seg[0] > 0 else 0
        bb = _refine_edge(prof, seg[1] * step, step + 3) if seg[1] < coarse.shape[0] else n
        pl = prof.mean(axis=1)
        inside = np.zeros(n, bool)
        inside[ba:bb] = True
        if pl[inside].mean() < pl[~inside].mean():      # resting on an end: that was the track
            if ba <= 0.03 * n:
                ba, bb = bb, n
            elif bb >= 0.97 * n:
                ba, bb = 0, ba
            else:
                res.reason = "bar darker than track"
                return res
            inside = ~inside
        if not 0.12 * n <= bb - ba <= 0.88 * n:
            res.reason = "bar size wrong"
            return res

        # ---- the rest of the track is an even dark strip, darker than the scene around it
        rest = ~inside
        rest[max(0, ba - 4):bb + 4] = False
        rest[max(0, q0 - 2):q1 + 3] = False
        rest[:3] = rest[-3:] = False
        if rest.sum() < max(5, 0.04 * n):
            res.reason = "no free track"
            return res
        cols = tx0 + np.flatnonzero(rest)
        lin = float(np.median(lum[cols]))
        lout = float(np.median(img[out][:, cols].mean(axis=2)))
        mad = float(np.median(np.abs(lum[cols] - lin)))
        res.track_mad, res.dark_ratio = mad, lin / max(1.0, lout)
        bar_l = float(np.median(pl[ba + 2:bb - 2]))
        if not (lin <= 0.66 * lout and lout - lin >= 4 or bar_l - lin >= 110 and lin <= 0.95 * lout + 2):
            res.reason = "track not darker than scene"
            return res
        if bar_l - lin < 14 or mad > max(6.0, 0.12 * (bar_l - lin)):
            res.reason = "track not even"
            return res

        # its ends show where the bar leaves them free, whatever was locked before
        ends = [lum[max(0, tx0 - 5):max(1, tx0 - 1)].mean() - lum[tx0 + 1:tx0 + 5].mean()] if ba > 6 else []
        if bb < n - 6:
            ends.append(lum[tx1 + 2:tx1 + 6].mean() - lum[tx1 - 4:tx1].mean())
        need = min(20.0, max(2.0, 0.3 * (lout - lin)))
        if ends and max(ends) < need:
            res.reason = "no track ends"
            return res

        res.track_cols, res.bar_px = (tx0, tx1), (tx0 + ba, tx0 + bb - 1)
        ht = 0.5 * TRACK_H_PER_PILL * ph
        res.track_rows = (int(round(cy - ht)), int(round(cy + ht)))
        res.bar_contrast, res.edge_strength = seg[3], 1.0
        span, d = float(tx1 - tx0), res.det
        d.fish_detected = d.bar_detected = d.active = True
        d.fish_x = float(np.clip((pill.cx - tx0) / span, 0.0, 1.0))
        d.fish_confidence = 0.6 if self._hidden else 0.95
        d.bar_left, d.bar_right = float(ba / span), float(min(1.0, bb / span))
        d.bar_center = 0.5 * (d.bar_left + d.bar_right)
        d.bar_width = d.bar_right - d.bar_left
        res.present = True
        return res


class _Side:
    """One of the two reels."""

    def __init__(self, idx: int, config: AppConfig) -> None:
        self.idx = idx
        self.vision, self.spare = WarVision(), WarVision()
        self.steady = SteadyReel()
        self.ctrl = ReelController(config)
        self.reset()

    def reset(self) -> None:
        self.vision.reset()
        self.spare.reset()
        self.steady.reset()
        self.ctrl.reset()
        self.det = DetectionResult()
        self.present = False
        self.reason = ""
        self.center = 0                         # which guess of the reel's middle fits
        self.start: Optional[float] = None      # first / last time it was seen in this reel
        self.last: float = 0.0
        self.proven = -1e9
        self.back = 0
        self.hits, self.key, self.rows = 0, None, None          # while waiting for the bite
        self.geo = None                         # track rows (region) + columns
        self.progress: Optional[float] = None
        self.prog_f: Optional[float] = None
        self.prog_hist: deque = deque(maxlen=200)
        self.hist: List[Tuple[float, float]] = []
        self.reclick_t = -1e9
        self.relock_t = -1e9
        self.hold = False
        self.tick = 0

    # -- geometry: this half of the picture, and a region_x that puts the reel's middle right
    def cut(self, img: np.ndarray, cw: int, region_x: int) -> Tuple[np.ndarray, int]:
        mid = int(round(cw / 2)) - region_x
        return (img[:, :mid], 0) if self.idx == LEFT else (img[:, mid:], mid)

    def fake_x(self, cw: int, ch: int, region_x: int, x0: int, guess: int) -> float:
        off = OFF_W * cw if guess == 0 else OFF_H * ch
        c = cw / 2 + (off if self.idx == RIGHT else -off) - region_x - x0
        return cw / 2 - c

    def look(self, vision: WarVision, img: np.ndarray, cw: int, ch: int, region_x: int,
             row_off: int = 0) -> Tuple[VisionResult, np.ndarray]:
        sub, x0 = self.cut(img, cw, region_x)
        r = vision.analyze(sub, cw, ch, self.fake_x(cw, ch, region_x, x0, self.center), row_off)
        if not r.present and self.geo is None and abs(OFF_W * cw - OFF_H * ch) > 3 and vision._lock_rows is None:
            other = 1 - self.center
            r2 = vision.analyze(sub, cw, ch, self.fake_x(cw, ch, region_x, x0, other), row_off)
            if r2.present:
                self.center, r = other, r2
        return r, sub

    def lost_after(self) -> float:
        return 1.4 if self.progress is not None and 0.35 <= self.progress < 0.95 else TwinReel.LOST_AFTER

    def over(self, now: float) -> bool:
        return self.start is None or now - self.last >= self.lost_after()


class TwinReel:
    CONFIRM = 4             # frames in a row, both reels at the same place
    CONFIRM_ONE = 14        # the same with only one of them to be seen
    LOST_AFTER = 0.65
    MAX_REEL = 90.0

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._s = [_Side(LEFT, config), _Side(RIGHT, config)]
        self.reclicks: Set[int] = set()
        self._t0: Optional[float] = None

    def reset(self) -> None:
        for s in self._s:
            s.reset()
        self.reclicks = set()
        self._t0 = None

    # ---------------------------------------------------------------- what the engine shows
    @property
    def sides(self) -> List[DetectionResult]:
        return [s.det for s in self._s]

    @property
    def seen(self) -> bool:
        """Something that looks like one of the reels, not confirmed yet."""
        return any(s.hits for s in self._s)

    @property
    def present(self) -> List[bool]:
        return [s.present for s in self._s]

    @property
    def progress(self) -> List[Optional[float]]:
        return [s.progress for s in self._s]

    # ---------------------------------------------------------------- where to look
    @staticmethod
    def region(client_w: int, client_h: int) -> Tuple[int, int, int, int]:
        y0, y1 = int(client_h * SEARCH_Y0), int(client_h * SEARCH_Y1)
        return 0, y0, client_w, y1 - y0

    def band(self, client_h: int) -> Optional[Tuple[int, int]]:
        """Rows (of the region) worth capturing: both reels lie at the same height."""
        rows = [s.geo[0] for s in self._s if s.geo is not None]
        if not rows:
            return None
        top, bot = min(r[0] for r in rows), max(r[1] for r in rows)
        th = bot - top + 1
        return max(0, int(top - 0.5 * th - 0.03 * client_h)), \
            min(self.region(1, client_h)[3], int(bot + 2.0 * th + 0.02 * client_h))

    # ---------------------------------------------------------------- waiting for the bite
    def find(self, img: np.ndarray, client_w: int, client_h: int, region_x: int) -> bool:
        for i, s in enumerate(self._s):
            if i and not self._s[0].hits and not s.hits and s.tick % 3:
                s.tick += 1                             # nothing on the left: look here now and then
                continue
            s.tick += 1
            r, _ = s.look(s.vision, img, client_w, client_h, region_x)
            s.reason = r.reason
            if not r.present or s.vision._hidden:
                s.hits, s.key = 0, None
                continue
            key = (r.track_rows[0], *r.track_cols, round(100 * r.det.bar_width))
            same = s.key is not None and all(abs(a - b) <= 4 for a, b in zip(key, s.key))
            s.hits, s.key = (s.hits + 1 if same else 1), key
            s.det, s.rows = r.det, r.track_rows
        a, b = self._s
        if not (min(a.hits, b.hits) >= self.CONFIRM and abs(a.key[0] - b.key[0]) <= 4
                or max(a.hits, b.hits) >= self.CONFIRM_ONE):
            return False
        for s in self._s:
            if s.hits >= self.CONFIRM:
                s.geo = (s.rows, s.key[1:3])
        return True

    # ---------------------------------------------------------------- one frame of the reel
    def update(self, img: np.ndarray, row_off: int, client_w: int, client_h: int, region_x: int, now: float,
               latency_extra: float = 0.0, full: Optional[Callable[[], np.ndarray]] = None) -> Tuple[bool, bool]:
        if self._t0 is None:
            self._t0 = now
        self.reclicks = set()
        fresh = None
        for s in self._s:
            s.tick += 1
            over = s.over(now)
            if over and s.tick % 3:                     # done (or never there): only a look now and then
                s.present, s.hold = False, False
                continue
            r, sub = s.look(s.vision, img, client_w, client_h, region_x, row_off)
            ro = row_off
            if not over and s.steady.ready:
                if r.present:
                    s.proven = now
                if not r.present or s.steady.odd(r) or s.vision._hidden:
                    r0 = s.steady.track(sub, ro, now)
                    if r0.present and now - s.proven < 3.0:
                        if not r.present:
                            s.vision.hold(r0, ro)
                        r = r0
                else:
                    s.steady.learn(r, sub, ro, now)
            elif r.present and not s.vision._hidden:
                s.steady.learn(r, sub, ro, now)
            if not r.present and not over and now - s.last > 0.04 and now - s.relock_t > 0.12:
                s.relock_t = now
                try:
                    if fresh is None:
                        fresh = full() if full is not None else img
                    fo = 0 if full is not None else row_off
                    s.spare.reset()
                    r2, sub2 = s.look(s.spare, fresh, client_w, client_h, region_x, fo)
                    if r2.present and self._fits(s, r2, fo):
                        r, sub, ro = r2, sub2, fo
                        s.vision, s.spare = s.spare, s.vision
                        s.proven = now
                        s.steady.learn(r, sub, ro, now)
                except Exception:
                    fresh = None
            if r.present and not self._fits(s, r, ro):
                r = VisionResult(reason="somewhere else on screen")
            if over and s.start is not None:            # was it really over? it has to prove that
                s.back = s.back + 1 if r.present else 0
                if s.back < 3:
                    s.present, s.hold = False, False
                    continue
                s.ctrl.reset()
                s.hist.clear()
            s.present, s.reason = r.present, r.reason
            if r.present:
                s.det = r.det
                if s.start is None:
                    s.start = s.proven = now
                s.back, s.last = 0, now
                s.geo = ((r.track_rows[0] + ro, r.track_rows[1] + ro), r.track_cols)
                self._read_progress(s, sub, r, now)
            self._steer(s, now, latency_extra)
        return self._s[0].hold, self._s[1].hold

    @staticmethod
    def _fits(s: _Side, r: VisionResult, ro: int) -> bool:
        if s.geo is None:
            return True
        (y0, y1), (x0, x1) = s.geo
        return abs(r.track_rows[0] + ro - y0) <= 0.8 * (y1 - y0) and abs(r.track_cols[0] - x0) <= 0.05 * (x1 - x0) \
            and abs(r.track_cols[1] - x1) <= 0.05 * (x1 - x0)

    @staticmethod
    def _read_progress(s: _Side, sub: np.ndarray, r: VisionResult, now: float) -> None:
        from .engine import FischEngine                 # here: the engine imports this module
        if s.prog_f is None and s.tick % 4:
            return                                      # looking for it on every row takes a while
        p, f = FischEngine._find_progress(sub, r, s.prog_f)
        if f is not None:
            s.prog_f = f
        if p is not None:
            s.progress = p
            s.prog_hist.append((now, p))

    def _steer(self, s: _Side, now: float, latency_extra: float) -> None:
        if s.start is None or now - s.last >= 0.25:
            s.hold = False
            return
        s.ctrl.latency_extra = latency_extra
        hold = bool(s.ctrl.update(s.det if s.present else DetectionResult(), now).hold_mouse)
        if not s.present and s.progress is not None and s.progress >= 0.95:
            hold = hold and s.hold                      # just caught: a new click would cast
        s.hold = hold
        d = s.det
        if not s.present or d.bar_center is None:
            return
        # swallowed clicks: the bar goes (or rests) the wrong way for 0.3 s
        s.hist.append((now, d.bar_center))
        while s.hist and now - s.hist[0][0] > 0.30:
            s.hist.pop(0)
        if len(s.hist) < 6 or now - s.reclick_t <= 0.45 or now - s.ctrl._last_flip_t <= 0.50:
            return
        dv = s.hist[-1][1] - s.hist[0][1]
        at_right, at_left = (d.bar_right or 0) >= 0.985, (d.bar_left or 1) <= 0.015
        want_right = hold != getattr(s.ctrl, "_controls_inverted", False)
        pinned = abs(dv) < 0.005 and (at_left if want_right else at_right) and not (at_left and at_right)
        if pinned or (want_right and dv < -0.02 and not at_right) or (not want_right and dv > 0.02 and not at_left):
            self.reclicks.add(s.idx)
            s.reclick_t = now
            s.ctrl.notify_watchdog_reclick(now, pinned)

    # ---------------------------------------------------------------- the end
    def gone(self, now: float) -> bool:
        if self._t0 is None:
            return False
        if now - self._t0 > self.MAX_REEL:
            return True
        return now - self._t0 >= self.LOST_AFTER and all(s.over(now) for s in self._s)

    def results(self) -> List[bool]:
        """Caught or not, for every fish that was on the line."""
        out = []
        for s in self._s:
            if s.start is None:
                continue
            dur = s.last - s.start
            near = [p for t, p in s.prog_hist if t >= s.last - 1.0]
            best = max(near) if near else s.progress
            caught = best >= 0.5 if best is not None else dur >= 1.0
            if dur >= 0.6 or caught:
                out.append(bool(caught))
        return out
