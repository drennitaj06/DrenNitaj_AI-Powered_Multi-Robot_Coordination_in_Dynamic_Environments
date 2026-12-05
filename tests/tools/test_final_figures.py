"""Figure generation is deterministic (Issue #8, Phase C).

Until 2026-12-03 ``tools/figures/svgplot.py`` named each axes' clip path after ``id(self)``, a
process-dependent memory address, so regenerating a figure never reproduced its SVG bytes. The ids
are now numbered per figure. These tests regenerate figures twice and require byte-identical
output; they need no local data (the E6 test builds its own tiny analysis on validation seeds).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "figures"))

import final_e6  # noqa: E402
from svgplot import Axes, Figure  # noqa: E402

from robocoord.experiments import final_analysis_e6 as a6  # noqa: E402
from robocoord.experiments import final_eval as fe  # noqa: E402
from robocoord.experiments import final_tasks as ft  # noqa: E402

CLIP_ID = re.compile(r'<clipPath id="([^"]+)"')
CLIP_REF = re.compile(r"url\(#([^)]+)\)")


def _figure() -> str:
    fig = Figure(640, 320, "Two panels", subtitle="determinism check")
    for k in range(2):
        ax = fig.add(Axes(60 + 300 * k, 80, 240, 160, xlim=(0, 1), ylim=(0, 1), title=f"panel {k}"))
        ax.line([0.0, 1.0], [0.0, 1.0], "#2563eb")
    return fig.svg()


def test_svg_is_byte_identical_across_builds_with_unique_resolving_clip_ids() -> None:
    a, b = _figure(), _figure()
    assert a == b
    ids = CLIP_ID.findall(a)
    assert ids == ["c0", "c1"] and len(set(ids)) == len(ids)
    assert set(CLIP_REF.findall(a)) == set(ids)  # every reference resolves, every id is used


def test_e6_figures_regenerate_byte_identically(tmp_path: Path) -> None:
    cells = ("e6:N2-T2-S32-D15", "e6:N4-T2-S32-D15")
    dists = ft.e6_dists()
    tasks = [fe.EvalTask("baseline", c, s, block="B", label="baseline")
             for c in cells for s in (10_020, 10_021)]  # fmt: skip
    records = tmp_path / "records.jsonl"
    fe.run(tasks, records, extra={c: dists[c] for c in cells}, cap_s=600.0)
    analysis = tmp_path / "analysis.json"
    analysis.write_text(json.dumps(a6.analyse(a6.load(records)), indent=1, default=str), "utf-8")
    outs = [tmp_path / "out1", tmp_path / "out2"]
    for out in outs:
        args = ["--analysis", str(analysis), "--records", str(records), "--out", str(out)]
        assert final_e6.main(args) == 0
    names = sorted(p.name for p in outs[0].iterdir())
    assert names == sorted(p.name for p in outs[1].iterdir())
    assert {n for n in names if n.endswith(".svg")} == {
        "e6_factors.svg", "e6_n_sweep.svg", "e6_size_by_n.svg"
    }  # fmt: skip
    for n in names:
        assert (outs[0] / n).read_bytes() == (outs[1] / n).read_bytes(), n
    sources = (outs[0] / "SOURCES.md").read_text("utf-8")
    assert "records.jsonl" in sources and "analysis.json" in sources
