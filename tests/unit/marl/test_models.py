"""Committed policies in ``models/`` (Issue #8, Phase D; ADR-9, X-7): byte-exact copies of the
three median-validation checkpoints, with a manifest whose paths, sizes and SHA-256 values hold,
complete sidecars, inference-only weights under 5 MB, safe loading and the median rule."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from robocoord.experiments.final_tasks import MEDIAN_SEED

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "models" / "manifest.json"
MODELS = json.loads(MANIFEST.read_text("utf-8"))["models"]
ADR9_FIELDS = ("algorithm", "variant", "model", "observation", "reward", "config", "config_hash",
               "seeds", "env_steps", "validation", "experiment_id", "code_version")  # fmt: skip


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_manifest_lists_exactly_the_three_median_policies() -> None:
    assert {(m["family"], m["training_seed"]) for m in MODELS} == set(MEDIAN_SEED.items())
    assert {m["name"] for m in MODELS} == {"madql_seed2", "mappo_seed3", "ippo_seed3"}
    committed = {p.name for p in (ROOT / "models").iterdir()}
    expected = {f"{m['name']}.{x}" for m in MODELS for x in ("pt", "json")}
    assert committed == expected | {"manifest.json", "README.md"}  # nothing else in models/


@pytest.mark.parametrize("m", MODELS, ids=lambda m: m["name"])
def test_paths_sizes_and_hashes_match_the_manifest_and_sidecar(m: dict) -> None:  # type: ignore[type-arg]
    pt, side = ROOT / m["file"], ROOT / m["sidecar"]
    assert pt.stat().st_size == m["bytes"] < 5_000_000  # ADR-9: < 5 MB
    assert _sha(pt) == m["sha256"]
    assert side.stat().st_size == m["sidecar_bytes"] and _sha(side) == m["sidecar_sha256"]
    meta = json.loads(side.read_text("utf-8"))
    assert meta["sha256"] == m["sha256"] and meta["file_bytes"] == m["bytes"]
    assert all(f in meta for f in ADR9_FIELDS)
    assert meta["algorithm"] == m["algorithm"] and meta["env_steps"] == m["env_steps"]


@pytest.mark.parametrize("m", MODELS, ids=lambda m: m["name"])
def test_selected_seed_is_the_median_of_the_recorded_scores(m: dict) -> None:  # type: ignore[type-arg]
    sel = m["selection"]
    scores = sorted((float(v), int(k)) for k, v in sel["scores_by_seed"].items())
    assert len(scores) == 3 and scores[1][1] == sel["selected_seed"] == m["training_seed"]


@pytest.mark.parametrize("m", MODELS, ids=lambda m: m["name"])
def test_copies_are_byte_identical_to_the_local_sources(m: dict) -> None:  # type: ignore[type-arg]
    src, side = ROOT / m["source"], ROOT / m["source_sidecar"]
    if not src.is_file():
        pytest.skip("local training results not present (git-ignored)")
    assert src.read_bytes() == (ROOT / m["file"]).read_bytes()
    assert side.read_bytes() == (ROOT / m["sidecar"]).read_bytes()


@pytest.mark.parametrize("m", MODELS, ids=lambda m: m["name"])
def test_weights_are_inference_only_and_load_safely(m: dict) -> None:  # type: ignore[type-arg]
    torch = pytest.importorskip("torch")
    from robocoord.marl.checkpoint import load_inference

    state = torch.load(ROOT / m["file"], map_location="cpu", weights_only=True)
    assert isinstance(state, dict) and all(isinstance(v, torch.Tensor) for v in state.values())
    assert all(re.fullmatch(r"\d+\.(weight|bias)", k) for k in state)  # one network, no optimiser
    net, meta, obs = load_inference(ROOT / m["file"])  # checks the SHA-256 against the sidecar
    out = net(torch.zeros(1, obs.dim))
    assert out.shape == (1, meta["model"]["output"])


def test_viewer_resolves_median_seeds_to_models_and_never_substitutes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from robocoord.viz.frames import checkpoint_for, committed_model

    monkeypatch.chdir(ROOT)
    for family, seed in MEDIAN_SEED.items():
        assert (
            checkpoint_for(family, seed)
            == committed_model(family, seed)
            == f"models/{family}_seed{seed}.pt"
        )
    # A non-median seed is never replaced by a committed model: in a tree without the local
    # training results it is reported as missing.
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "manifest.json").write_bytes(MANIFEST.read_bytes())
    monkeypatch.chdir(tmp_path)
    assert committed_model("mappo", 1) is None
    with pytest.raises((FileNotFoundError, OSError)):
        checkpoint_for("mappo", 1)
