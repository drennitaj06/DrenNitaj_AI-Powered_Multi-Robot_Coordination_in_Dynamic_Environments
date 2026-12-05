"""Provenance manifests (``06`` §4.1): ``data/manifests/<dataset>.json`` (committed).

A manifest records the source, the reviewed licence, the download date, the SHA-256 of every
raw file, the preprocessing parameters and the SHA-256 of every processed file. Re-running the
pipeline on the same raw files must reproduce the processed hashes (``07`` Issue #7 tests).
Serialisation is canonical (sorted keys, fixed indentation, trailing newline) so the file is
byte-stable.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

FORMAT = 1


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def hash_tree(root: Path) -> dict[str, str]:
    """``{relative posix path: sha256}`` of every file below ``root``, sorted."""
    return {
        p.relative_to(root).as_posix(): sha256_file(p)
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def build(
    dataset: str,
    *,
    source: dict[str, Any],
    licence: dict[str, Any],
    raw_root: Path,
    processed_root: Path,
    parameters: dict[str, Any],
    statistics: dict[str, Any],
) -> dict[str, Any]:
    return {
        "format": FORMAT,
        "dataset": dataset,
        "source": source,
        "licence": licence,
        "raw_files": hash_tree(raw_root),
        "parameters": parameters,
        "statistics": statistics,
        "processed_files": hash_tree(processed_root),
    }


def dumps(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def write(manifest: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(manifest), encoding="utf-8", newline="\n")


def reproducible(manifest: dict[str, Any], raw_root: Path, processed_root: Path) -> list[str]:
    """Differences between a stored manifest and the files on disk (empty list: reproduced)."""
    out: list[str] = []
    for label, stored, root in (
        ("raw", manifest["raw_files"], raw_root),
        ("processed", manifest["processed_files"], processed_root),
    ):
        now = hash_tree(root)
        for name in sorted(set(stored) | set(now)):
            if stored.get(name) != now.get(name):
                out.append(f"{label}:{name}")
    return out
