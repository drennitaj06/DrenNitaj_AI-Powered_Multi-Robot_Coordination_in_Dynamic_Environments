"""Hour-of-week arrival profiles and the A9 per-step arrival rule (protocol §8; NOT frozen).

Profile: ``c(w)`` = number of source timestamps with hour-of-week ``w`` (Monday 00:00 = 0, …,
167), ``λ̂(w) = c(w) / mean_w c(w)`` (so ``mean λ̂ = 1``; hours without data have ``λ̂ = 0``).

Two arrival rules over steps ``t = 0 … until`` with ``w(t) = (h₀ + ⌊t/s⌋) mod 168``:

* **Bernoulli (revision 3):** one arrival with probability ``p_t = min(1, r·λ̂(w(t)))``. Valid for
  every profile, but if ``r·max λ̂ > 1`` the cap lowers the expected workload and flattens the
  weekly shape. :func:`cap_report` computes both effects exactly.
* **Poisson (cap-free alternative):** ``N_t ~ Poisson(r·λ̂(w(t)))`` arrivals at step ``t``. No cap
  is ever needed, ``E[Σ N_t] = r·(until+1)·mean(λ̂)`` holds exactly for every profile, and the
  hour-of-week distribution of releases is exactly ∝ λ̂ (averaged over a uniform ``h₀``).

Expectations are computed by exact enumeration over all 168 start hours, not by sampling.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import numpy.typing as npt

HOURS_PER_WEEK = 168
FloatArray = npt.NDArray[np.float64]


def hour_of_week(ts: datetime) -> int:
    """Monday 00:00–00:59 → 0, …, Sunday 23:00–23:59 → 167 (timestamps as written)."""
    return ts.weekday() * 24 + ts.hour


def profile(hours: Iterable[int]) -> FloatArray:
    """``λ̂`` from hour-of-week indices of the source timestamps (mean 1)."""
    c = np.bincount(np.fromiter(hours, dtype=np.int64), minlength=HOURS_PER_WEEK).astype(float)
    if c.size != HOURS_PER_WEEK:
        raise ValueError("hour-of-week indices must lie in 0..167")
    if c.sum() == 0:
        raise ValueError("no timestamps")
    out: FloatArray = c / c.mean()
    return out


def _w_matrix(until: int, s: int) -> npt.NDArray[np.int64]:
    """``w[h₀, t]`` for every start hour and step."""
    t = np.arange(until + 1)
    out: npt.NDArray[np.int64] = (np.arange(HOURS_PER_WEEK)[:, None] + t[None, :] // s) % 168
    return out


@dataclass(frozen=True)
class CapReport:
    """Exact effect of the Bernoulli cap (averaged over a uniform start hour)."""

    max_lambda: float
    cap_threshold: float  # λ̂ value above which p_t = 1 (= 1/r)
    capped_hours: tuple[int, ...]  # hour-of-week indices with r·λ̂ > 1
    expected_uncapped: float  # r·(until+1)·mean(λ̂)
    expected_bernoulli: float  # E Σ min(1, r·λ̂)
    expected_poisson: float  # E Σ r·λ̂ (= expected_uncapped)
    shape_tv_distance: float  # TV distance of the release hour-of-week distribution vs λ̂

    @property
    def capped(self) -> bool:
        return bool(self.capped_hours)

    @property
    def workload_ratio(self) -> float:
        """Bernoulli expected arrivals / intended expected arrivals (1.0 = preserved)."""
        return self.expected_bernoulli / self.expected_uncapped


def cap_report(lam: FloatArray, r: float = 0.05, until: int = 200, s: int = 50) -> CapReport:
    lam = np.asarray(lam, dtype=float)
    if lam.shape != (HOURS_PER_WEEK,) or (lam < 0).any():
        raise ValueError("λ̂ must be 168 non-negative values")
    w = _w_matrix(until, s)
    mu = r * lam[w]  # intended per-step mean, shape (168, until+1)
    p = np.minimum(1.0, mu)
    # release hour-of-week distribution (uniform h₀): mass of step-probabilities per w
    mass_b = np.bincount(w.ravel(), weights=p.ravel(), minlength=HOURS_PER_WEEK)
    mass_p = np.bincount(w.ravel(), weights=mu.ravel(), minlength=HOURS_PER_WEEK)
    tv = 0.5 * float(np.abs(mass_b / mass_b.sum() - mass_p / mass_p.sum()).sum())
    return CapReport(
        max_lambda=float(lam.max()),
        cap_threshold=1.0 / r,
        capped_hours=tuple(int(h) for h in np.flatnonzero(r * lam > 1.0)),
        expected_uncapped=r * (until + 1) * float(lam.mean()),
        expected_bernoulli=float(p.sum(axis=1).mean()),
        expected_poisson=float(mu.sum(axis=1).mean()),
        shape_tv_distance=tv,
    )


def release_steps(
    rng: np.random.Generator,
    lam: FloatArray,
    h0: int,
    *,
    rule: str,
    r: float = 0.05,
    until: int = 200,
    s: int = 50,
) -> list[int]:
    """Release steps of one scenario (with multiplicity for ``rule="poisson"``), in step order."""
    t = np.arange(until + 1)
    mu = r * np.asarray(lam, float)[(h0 + t // s) % HOURS_PER_WEEK]
    if rule == "bernoulli":
        return [int(x) for x in t[rng.random(t.size) < np.minimum(1.0, mu)]]
    if rule == "poisson":
        n = rng.poisson(mu)
        return [int(x) for x in np.repeat(t, n)]
    raise ValueError(f"unknown arrival rule {rule!r}")
