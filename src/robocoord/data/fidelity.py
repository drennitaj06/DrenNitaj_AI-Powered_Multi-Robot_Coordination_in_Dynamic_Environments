"""Fidelity statistics of protocol §7.4 (X-8). **Configurable, not frozen**: every threshold is
an argument; no default is binding until ``configs/data/fidelity.toml`` is approved and frozen.

* :func:`hour_of_day_distance` — D = max_k |F_sim(k) − F_src(k)|, k = 0…23, origin midnight.
* :func:`block_shares` / :func:`pearson` / :func:`split_half_ceiling` — spatial check on blocks.
* :func:`terciles`, :func:`priority_levels`, :func:`level_shares` — Olist priority check.
* :func:`verdict_spatial` — "pass", "fail" or "inconclusive" (a low noise ceiling is never a pass).

Aggregation: all statistics pool events over every sampled scenario (counts are summed first,
then normalised); no per-scenario averaging.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float64]


def hour_shares(hours: Sequence[int] | npt.NDArray[np.int64]) -> FloatArray:
    """p(k) = count(k) / total over k = 0…23 (pooled)."""
    c = np.bincount(np.asarray(hours, dtype=np.int64), minlength=24).astype(float)
    if c.size != 24 or c.sum() == 0:
        raise ValueError("hours must be non-empty and lie in 0..23")
    out: FloatArray = c / c.sum()
    return out


def hour_of_day_distance(sim_hours: Sequence[int], src_hours: Sequence[int]) -> float:
    """KS distance between the two hour-of-day CDFs, F(k) = Σ_{j ≤ k} p(j)."""
    fs, fr = np.cumsum(hour_shares(sim_hours)), np.cumsum(hour_shares(src_hours))
    return float(np.abs(fs - fr).max())


def block_shares(
    cells: npt.NDArray[np.int64], width: int, height: int, block: int = 4
) -> FloatArray:
    """q(b) over (width/block) × (height/block) blocks, b = (⌊x/block⌋, ⌊y/block⌋), flattened."""
    if width % block or height % block:
        raise ValueError("the grid must be divisible into whole blocks")
    xy = np.asarray(cells, dtype=np.int64).reshape(-1, 2)
    bw = width // block
    idx = (xy[:, 1] // block) * bw + xy[:, 0] // block
    c = np.bincount(idx, minlength=bw * (height // block)).astype(float)
    out: FloatArray = c / c.sum()
    return out


def pearson(a: FloatArray, b: FloatArray) -> float:
    """Pearson correlation with population moments; NaN if either vector is constant."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    sa, sb = a.std(), b.std()
    if sa == 0 or sb == 0:
        return float("nan")
    return float(((a - a.mean()) * (b - b.mean())).mean() / (sa * sb))


def split_half_ceiling(
    src_cells: npt.NDArray[np.int64], width: int, height: int, block: int = 4
) -> float:
    """r between the block shares of the even- and odd-indexed source rows (noise ceiling)."""
    xy = np.asarray(src_cells, dtype=np.int64).reshape(-1, 2)
    return pearson(block_shares(xy[0::2], width, height, block),
                   block_shares(xy[1::2], width, height, block))  # fmt: skip


def verdict_spatial(r: float, r_ceil: float, r_min: float, ceil_min: float) -> str:
    """'inconclusive' whenever the ceiling is below ``ceil_min`` (or undefined), whatever r is;
    otherwise 'pass' iff r ≥ r_min."""
    if not np.isfinite(r_ceil) or r_ceil < ceil_min:
        return "inconclusive"
    return "pass" if np.isfinite(r) and r >= r_min else "fail"


def terciles(slack: Sequence[float]) -> tuple[float, float]:
    """t₁, t₂ = the 1/3 and 2/3 quantiles (NumPy 'linear')."""
    t1, t2 = np.quantile(np.asarray(slack, float), [1 / 3, 2 / 3], method="linear")
    return float(t1), float(t2)


def priority_levels(slack: Sequence[float], t1: float, t2: float) -> npt.NDArray[np.int64]:
    """π = 3 if σ ≤ t₁; 2 if t₁ < σ ≤ t₂; 1 if σ > t₂ (a boundary value takes the higher level)."""
    s = np.asarray(slack, float)
    out: npt.NDArray[np.int64] = np.where(s <= t1, 3, np.where(s <= t2, 2, 1)).astype(np.int64)
    return out


def level_shares(levels: Sequence[int] | npt.NDArray[np.int64]) -> FloatArray:
    """p(ℓ) for ℓ = 1, 2, 3 (pooled)."""
    c = np.bincount(np.asarray(levels, dtype=np.int64), minlength=4)[1:4].astype(float)
    out: FloatArray = c / c.sum()
    return out


def max_share_difference(sim_levels: Sequence[int], src_levels: Sequence[int]) -> float:
    """Δ = max_ℓ |p_sim(ℓ) − p_src(ℓ)|."""
    return float(np.abs(level_shares(sim_levels) - level_shares(src_levels)).max())
