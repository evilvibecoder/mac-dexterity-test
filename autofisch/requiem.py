"""
Steering for the Requiem  (FischMacro / elderclock).

Every start and end of a click gives +5% progress while the fish is on the bar, but a click that
follows the last one too fast snaps the line (players say under about 0.25 s; the game doesn't tell).
So the button changes as often as it safely may, never sooner than GAP after the last change, and
each change is planned ahead so that the bar keeps covering the fish all the time.
"""
from __future__ import annotations

from typing import Optional

import numpy as np

GAP = 0.30                      # s between two changes of the button, at the very least
ACCEL = 2.4                     # how fast the bar speeds up, track widths / s^2
STEP = 0.03                     # s, the plan is worked out in steps of this
FIRST = np.array([0.0, 0.04, 0.09, 0.15, 0.24, 0.36, 0.60])        # the next change: in ... s
NEXT = np.array([0.30, 0.42, 0.60, 0.90])                           # and how long each of the two after it


class PacedSteer:
    KF, KV, FADE, SOFT, OFTEN = 0.4, 10.0, 0.90, 0.75, 0.10

    def __init__(self) -> None:
        self.plans = np.array([(a, a + b, a + b + c) for a in FIRST for b in NEXT for c in NEXT])
        n = int(1.5 / STEP)
        t = (np.arange(n) + 0.5) * STEP
        self._flips = (t[None, :, None] >= self.plans[:, None, :]).sum(axis=2) % 2      # 1 = not as it is now
        self.reset(False, -1e9)

    def reset(self, held: bool, now: float) -> None:
        self.held = held
        self.last_change = now
        self._t: Optional[float] = None
        self._x = self._v = 0.0
        self._f = self._fv = 0.0
        self._w = 0.4

    def may_change(self, now: float) -> bool:
        return now - self.last_change >= GAP

    def update(self, bar: Optional[float], fish: Optional[float], width: Optional[float], now: float) -> bool:
        """Is the button to be down now? bar / fish = None when they can't be seen."""
        dt = 0.0 if self._t is None else min(0.1, now - self._t)
        first, self._t = self._t is None, now
        self._w = float(width or self._w)
        h = 0.5 * self._w
        a = ACCEL if self.held else -ACCEL
        self._x += self._v * dt + 0.5 * a * dt * dt
        self._v += a * dt
        if not h <= self._x <= 1 - h:
            self._x, self._v = min(1 - h, max(h, self._x)), 0.0
        self._f += self._fv * dt
        if bar is not None and fish is not None:
            if first:
                self._x, self._f = bar, fish
            off, foff = bar - self._x, fish - self._f
            self._x += 0.6 * off
            self._f += 0.6 * foff
            if dt > 0:
                self._v += min(0.5, 6.0 * dt) * off / max(dt, 0.02)
                self._fv += min(self.KF, self.KV * dt) * foff / max(dt, 0.02)
            self._fv = max(-1.0, min(1.0, self._fv))
        self._f = min(1.0, max(0.0, self._f))
        if not self.may_change(now):
            return self.held
        if self._plan(h) == 0:
            self.held, self.last_change = not self.held, now
        return self.held

    def _plan(self, h: float) -> int:
        """Number of FIRST in the best plan."""
        n = self._flips.shape[1]
        acc = np.where(self._flips == 1, -1.0, 1.0) * (ACCEL if self.held else -ACCEL)
        x = np.full(len(acc), self._x)
        v = np.full(len(acc), self._v)
        f, cost = self._f, np.zeros(len(acc))
        for i in range(n):
            v = v + acc[:, i] * STEP
            x = x + v * STEP
            hit = (x < h) | (x > 1 - h)
            x = np.clip(x, h, 1 - h)
            v = np.where(hit, -0.25 * v, v)
            f = min(1.0, max(0.0, f + self._fv * self.FADE ** i * STEP))
            goal = min(1 - h, max(h, f))
            d = np.abs(x - goal) / h
            cost += d * d + 12.0 * np.maximum(0.0, np.abs(x - f) / h - self.SOFT)
        cost = cost * STEP + self.OFTEN * self.plans[:, 0]        # changing often is what fills the bar
        return int(cost.argmin()) // (len(NEXT) ** 2)
