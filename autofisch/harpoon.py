"""Halibut Harpoon support, used by the Halibut profile only.

Halibut's harpoons land on a spot marked with a gold (!) badge above the track; a harpoon only
counts while the fish is inside the bar there. This finds the badge (detector.py's
detect_halibut_exclamation, tuned on real Halibut frames) and moves the aim point so the bar
covers the fish AND the (!) when both fit. Aiming logic ported from the legacy controller.

It used to run with every rod, but lava, sand and golden gear above the track passed for a
badge and pulled the bar off the fish, so engine.py only turns it on for the Halibut profile.
"""
from __future__ import annotations

from typing import Optional

from .detector import HalibutHarpoonDetector, detect_halibut_exclamation
from .halibut import find_badge

HOLD_AFTER = 0.72          # keep covering the spot this long after the badge goes (arrows landing)
HOLD_FRAMED = 0.7          # ... on the framed reel (measured: they land within half a second)
ON_FISH = 0.045            # never less room than this between the fish and the bar's edge
BRAKE_LEAD = 0.15          # aim this many seconds of bar travel short: it slides on when braking
SURE_AFTER = 3             # confirmed badges before far (!) are chased too (it's a Halibut)


# a (!) too far from the fish: the bar leaves it just for the landing and comes straight back
SHOWN = 0.95               # the (!) is up this long, then they land
GO_EARLY = 0.25            # be there this long before
BACK_AFTER = 0.6           # they have landed by then (after the (!) was last seen)
MIN_PROGRESS = 0.2         # nearly lost: stay on the fish


class HarpoonAim:
    def __init__(self, always_sure: bool = False) -> None:
        self.always_sure = always_sure
        # the badge is gold only on the Pufferfish skin; default is blue, Krakenling/Mastery green
        self._skins = HalibutHarpoonDetector() if always_sure else None
        self.confirmed = 0                 # badges confirmed this session
        self.reset()

    def reset(self) -> None:
        if self._skins is not None:
            self._skins.reset()
        self._active: Optional[float] = None
        self._pending: Optional[float] = None
        self._pending_hits = 0
        self._last_t: Optional[float] = None
        self._since: Optional[float] = None    # when this (!) showed up
        self.progress: Optional[float] = None  # of the catch, set by the engine
        self._hold = HOLD_AFTER
        self._bar_hist: list = []          # (time, bar middle) of the last 0.09 s

    @property
    def sure(self) -> bool:
        return self.always_sure or self.confirmed >= SURE_AFTER

    @property
    def active(self) -> bool:
        return self._active is not None

    def look(self, strip_rgb, fish_x: Optional[float], now: float, track_rgb=None,
             framed: float = 0) -> None:
        """Feed one capture of the strip above the track (same width as the track).
        track_rgb = the track just below it (Halibut profile only: finds every skin's badge).
        framed = height of the track when it is the rod's own framed reel (halibut.py)."""
        ex = None
        try:
            self._hold = HOLD_FRAMED if framed else HOLD_AFTER
            if framed:
                ex = find_badge(strip_rgb, framed) if strip_rgb is not None else None
            elif strip_rgb is not None and strip_rgb.shape[0] >= 12:
                ex = detect_halibut_exclamation(strip_rgb, fish_x)
            if ex is None and not framed and self._skins is not None and track_rgb is not None:
                ex = self._skins.detect(track_rgb, strip_rgb).excl_x
        except Exception:
            ex = None
        if ex is not None:
            if self._active is not None and abs(ex - self._active) < 0.08:
                self._active = 0.65 * ex + 0.35 * self._active
                self._last_t = now
                self._pending, self._pending_hits = None, 0
                return
            if self._pending is not None and abs(ex - self._pending) < 0.05:
                self._pending_hits += 1
            else:
                self._pending, self._pending_hits = ex, 1
            # framed reel: a drifting "Z" of the sleep effect passed twice in a row, never three times
            if self._pending_hits >= (3 if framed else 2):
                if self._active is None or now - (self._last_t or 0.0) > 0.4 or self._since is None \
                        or abs(ex - self._active) >= 0.08:
                    self._since = now
                self._active, self._last_t = ex, now
                self._pending, self._pending_hits = None, 0
                self.confirmed += 1
        else:
            self._pending, self._pending_hits = None, 0
            if self._active is not None and self._last_t is not None and now - self._last_t > self._hold:
                self._active, self._last_t = None, None

    def _bar_speed(self, bar_c: float, now: float) -> float:
        h = self._bar_hist
        if h and now - h[-1][0] > 0.25:
            h.clear()
        h.append((now, bar_c))
        while now - h[0][0] > 0.09:
            h.pop(0)
        dt = now - h[0][0]
        return (bar_c - h[0][1]) / dt if dt >= 0.04 else 0.0

    def _go_now(self, way: float, now: float) -> bool:
        """Time to leave the fish for a far (!)? (framed reel only: its timing is measured)"""
        if self._hold != HOLD_FRAMED or self._since is None or self._last_t is None:
            return False
        if self.progress is not None and self.progress < MIN_PROGRESS:
            return False
        up = now - self._since
        return SHOWN - GO_EARLY - way / 0.9 <= up <= SHOWN + 1.0 and now - self._last_t <= BACK_AFTER

    def target(self, fish_x: float, bar_c: float, bar_w: float, now: float) -> float:
        """Where the middle of the bar should be: a place that covers the fish AND the (!). When
        they are too far apart it leans towards the (!) with the fish still inside, goes over just
        for the landing and then straight back."""
        if self._active is None or bar_w <= 0:
            return fish_x
        ex = self._active
        half = bar_w * 0.5
        safe = min(ON_FISH, half * 0.4)
        near, far = fish_x - (half - safe), fish_x + (half - safe)       # the bar holds the fish
        # (framed reel: they come down up to 0.07 either side of the (!))
        m = min(0.07, bar_w * 0.18) if self._hold == HOLD_FRAMED else min(0.026, bar_w * 0.10)
        lo, hi = max(near, ex - (half - m)), min(far, ex + (half - m))   # ... and the (!)
        if lo <= hi:
            c = max(lo, min(hi, fish_x))               # room for the fish: it may swim off
        elif not self.sure:                            # far (!) and not sure it's a Halibut
            return fish_x
        else:
            c = far if ex > fish_x else near
            over = ex - (half - m) if ex > fish_x else ex + (half - m)
            if self._go_now(abs(over - bar_c), now):
                c = over
        c -= BRAKE_LEAD * self._bar_speed(bar_c, now)
        return max(half, min(1.0 - half, c))
