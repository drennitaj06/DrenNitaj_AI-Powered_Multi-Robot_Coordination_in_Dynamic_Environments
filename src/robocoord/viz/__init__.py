"""Interactive viewer (Issue #8, ADR-7: pygame-ce).

* :mod:`robocoord.viz.frames` — pygame-free: live sessions on the real engine and trace replay,
  both producing :class:`~robocoord.viz.frames.Frame` snapshots (tested without a display).
* :mod:`robocoord.viz.app` — the pygame window (imported lazily; ``robocoord view``).
"""
