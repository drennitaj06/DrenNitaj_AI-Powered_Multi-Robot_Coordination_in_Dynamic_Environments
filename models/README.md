# Committed policies (`models/`)

Inference-only weights of the three **median-validation** learned policies (protocol Revision 4
§2), committed under ADR-9 (`docs/03-architecture.md`). They are the policies used by E6, E7, the
viewer (`robocoord view`) and the NFR-PERF-2 benchmark, so those run from a clean clone without the
git-ignored training results.

| File | Algorithm | Training seed | Selected checkpoint | Size | SHA-256 |
|---|---|---|---|---|---|
| `madql_seed2.pt` | MADQL (parameter-shared Double DQN) | 2 | `best.pt` of the Issue #5 run | 636 401 B | `c66bd8c2d606e70586e639027d5a15987b302e799bfe022e060034d9524f6856` |
| `mappo_seed3.pt` | MAPPO (actor) | 3 | step 500 000 (SCB-C v5 selection) | 636 829 B | `6b00a5a5cbcba78ffcf912e22e13a563a2e17f45d05dc5df537f188c1c73f6db` |
| `ippo_seed3.pt` | IPPO (actor) | 3 | step 500 000 (SCB-C v5 selection) | 636 829 B | `63214e5f676719010aba4190b942b7339332492497aefe8e388f19a6beebbb29` |

- **Byte-for-byte copies.** Each `.pt` and its `.json` sidecar were copied unchanged from
  `results/training/…` (paths in `manifest.json`); nothing was retrained, re-exported or edited.
  The sidecars keep their original content (algorithm and variant, model / observation / reward
  specification versions, full training configuration and its hash, seeds, environment steps,
  validation, experiment ID, code version, `file_bytes` and `sha256` of the weights).
- **Selection (fixed before any test-seed run).** Per family, the median of the three training
  seeds' validation scores (ties → lower seed): MADQL block-A completion 0.7151 / 0.6352 / 0.6310
  → seed 2; MAPPO block-S completion 0.9928 / 0.9881 / 0.9888 → seed 3; IPPO 0.9878 / 0.9893 /
  0.9881 → seed 3. Scores, rules and the SHA-256 of the selection records are in
  `manifest.json`.
- **Inference only.** Each file holds one network's `state_dict` (three linear layers); no
  optimiser state, replay buffer or critic. Training checkpoints (`*.train.pt`) stay in
  `results/`.
- **Loading** (`robocoord.marl.checkpoint.load_inference`): the weights' SHA-256 is checked
  against the sidecar before loading, and `torch.load(..., weights_only=True)` is used.
- **Data.** The policies were trained on generated (synthetic) scenarios only; no Kaggle data is
  contained or needed.
- **Byte-exact storage.** `.gitattributes` marks `models/*` as `-text`.

Usage:

```bash
python -m robocoord view --controller mappo --policy-seed 3 --supervisor rsd
python -m robocoord simulate --scenario configs/scenarios/preemption.toml --planner astar --allocator auction --controller ppo --checkpoint models/mappo_seed3.pt --supervisor rsd
```

The non-median seeds (MADQL 1 and 3, MAPPO 1 and 2, IPPO 1 and 2) are not committed; the viewer
uses them only when the local training results exist and reports them as unavailable otherwise.
