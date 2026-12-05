# Browser-dashboard experiment campaign (Issue #8 follow-up, 2026-12-05)

The configurations the browser dashboard offers, enumerated and run through the real dashboard, with a screenshot, a trace and the engine's numbers for each execution. Record: `verification-log.md` V-34.

**Summary.**
- **Enumerated:** 960 valid configurations.
- **Executed:** 817 runs in total:
  - 788 non-redundant configurations;
  - 19 representative checks of redundant configurations;
  - 10 determinism repeats.
- **Not executed individually:** the remaining 153 redundant configurations. Each is listed by id in `plan.json`, with the executed configuration it is expected to equal.
- **Integrity:** every run passed its checks, and every trace recomputation matched the engine.
- **Safety and determinism:** 0 physical collisions. The 19 sample checks were identical to their shield-off twins, and the 10 repeats produced byte-identical traces.
- **What the results are:** one seed (10 020) per configuration. They are **demonstrations, not statistical evidence**.

## 1. Purpose and status

- **Purpose:** evidence that the configurations the dashboard offers run in the real dashboard and report consistent numbers, with a screenshot and a trace per run. Every non-redundant configuration was executed; the redundant ones were covered by representative checks (section 3).
- **Approval:** the campaign, its matrix and its options were approved by the student on 2026-12-05:
  - committed policies only;
  - sample checks for the redundant combinations;
  - seed 10 020;
  - every screenshot kept locally, 45 curated ones tracked;
  - the driver under `tools/`.
- **What it is:** a **single-seed demonstration**. Each configuration ran once, on seed 10 020 (validation block B, not a held-out test seed). The results are descriptive: they are not statistical evidence and do not replace E5–E7, which used held-out test seeds, paired designs and bootstrap intervals (`05`).
- **What it changes:** nothing. No algorithm, parameter, acceptance criterion, earlier result or the NFR-PERF-2 decision (decision (c)) was changed, and no external benchmark was run. The Pygame viewer was not used.

## 2. Method

**Tools** (`tools/dashboard_campaign/`, tested by `tests/tools/test_dashboard_campaign.py`):
- `campaign.py`: `plan`, `run`, `status`, `verify`;
- `cdp.py`: a standard-library DevTools client;
- `analyse.py`: tables, figures and the curated set; read-only.

**What one run does.**
1. *Start:* the driver starts the dashboard with the documented command (`python -m robocoord dashboard --no-browser --port 8790`).
2. *Browser:* it opens the page in a headless Microsoft Edge (viewport 1680 × 1050).
3. *Configure:* it operates the page's own controls, exactly as a user would: it selects the scenario, seed, planner, allocator, controller and policy; switches R+S+D, the shield and **Record trace**; and sets the speed to maximum. It then checks the page's own `currentConfig()`.
4. *Run:* it clicks **Apply and start from t = 0** and then **Play**, and waits until the dashboard reports the end of the episode (*Completed: all delivered*, or *Horizon reached*).
5. *Capture:* it takes a full-page screenshot and reads from the page:
   - the final state;
   - the engine summary;
   - the counters derived from the step records;
   - the KPI cards as displayed;
   - the dashboard's own *Session runs* entry.
6. *Trace:* the trace the dashboard recorded is copied into the run's folder at once.

**Checks per run.** Any failure stops the campaign, and the failed attempt is kept.
- The dashboard reports the requested configuration.
- The episode ended normally, with no error banner and no page error.
- The record-derived counters equal the engine summary: released, delivered, conflicts in total and by type, planner calls, shield interventions and supervisor changes.
- The *Session runs* entry matches.
- The trace is new and complete (header, one step record per step, summary), and its summary equals the engine's numbers.
- The screenshot is a PNG of the expected width.

**Reliability.**
- *Resumable:* a completed run (`runs/<id>/run.json`) is never repeated or overwritten.
- *Atomic:* each run is assembled in `staging/` and renamed into `runs/` only when complete.
- *Nothing is deleted.*
- *Trace names:* the dashboard's file names can collide within one second (`03` §5.9). The driver therefore starts at most one recording per second, refuses a trace name that already existed, and stores each trace under the run's full configuration.

**Run identifier.** For example `level-full__astar__auction__mappo-p3__rsd-on__shield-on__s10020`, read as follows:
- scenario;
- planner;
- allocator;
- controller (with its policy's training seed);
- R+S+D;
- shield;
- seed.

Repeats end in `__repeat`. The screenshot, the trace and every number of a run carry this identifier, and its `run.json` records the SHA-256 of both files.

**Metric sources** (column prefixes in `runs.csv`):

| Prefix | Source |
|---|---|
| `engine_` | The engine's own episode summary (`Engine.summary`), as the dashboard reported it at the end of the episode |
| `records_` | Counted by the dashboard from the engine's step records (its `Timeline`) |
| `trace_` | Recomputed by `analyse.py` from the copied trace file: steps, deliveries, conflicts, planner calls, shield and supervisor events. An independent cross-check |
| `dashboard_` | Wall-clock time measured by the dashboard session (engine step plus frame building) on one laptop. **Not** NFR-PERF evidence |

**Pilot.**
- *Runs:* 11, in a separate folder (`results/evidence/dashboard_campaign_pilot/`). They covered A\* and RRT\*, rule-based and learned controllers, R+S+D, the shield, a Kaggle-maze scenario, a sample check and a repeat.
- *Also tested:* resuming (completed runs are skipped) and a deliberately invalid configuration in a scratch folder (kept in `failed/`; the driver stopped with exit code 3).
- *Outcome:* everything passed. The full campaign then ran from a fresh plan, so the pilot runs are not part of the 817.

## 3. Configuration coverage

**The matrix** comes from the dashboard's own catalogue (`build_options`, the same function the server uses) and the committed policies (`models/manifest.json`):
- **15 scenarios:**
  - the 3 evaluation levels;
  - 5 demos: priority conflict, map events, occupied goal, and the Kaggle maze and NYC;
  - the 7 other scenario files.
- **Planner (2) × allocator (2):** A\* or RRT\* (the evaluation's 1 000-iteration budget); auction or sequential auction.
- **16 controller and execution-layer settings:**
  - baseline ± shield;
  - reference follower ± shield;
  - MADQL (seed 2), MAPPO (seed 3) and IPPO (seed 3), each with R+S+D on or off and the shield on or off.

That gives 15 × 4 × 16 = **960 valid combinations**. The deadlock resolver follows the evaluation's rule (on for the baseline and with R+S+D), and endpoint recovery is always on; the dashboard does not offer either as a switch.

**Excluded by rule:**
- R+S+D with the baseline or the reference follower (refused by the dashboard: learned controllers only);
- the controllers `follow`, `scripted`, `random` and `stay`, and the resolver and endpoint switches (only `simulate` offers them);
- held-out test seeds (refused);
- the 6 policies that are not committed (not reproducible from a clean clone).

**Redundant, represented by sample checks** (153 not run, each listed by id with the run it equals):
- **Shield on obstacle-free maps:** on `level:static`, `corridor_queue`, `headon_single_lane` and `headon_two_lane` the shield has no moving obstacle to act on. That is 128 combinations, sampled by 8: every shield-on setting once, every planner × allocator pair twice.
- **Baseline + shield** on the other 11 scenarios: the shield is not expected to intervene for the baseline (model §12, G42). That is 44 combinations, sampled by 11: one per scenario.

**Executed:** 788 non-redundant configurations + 19 representative checks + 10 determinism repeats = **817** executions (table T1 in `tables.md`). The remaining 153 redundant configurations were not executed individually.

**Sessions:**

| Batch | Scenarios | Runs | Run time | Power |
|---|---|---:|---:|---|
| 1 | preemption, planning_detour, occupied_goal, shield_corridor | 247 | 11.9 min | battery |
| 2 | corridor_queue, demo_delivery, headon_single_lane, headon_two_lane | 163 | 11.0 min | battery |
| 3 | random_warehouse, rooms_dynamic | 124 | 11.5 min | mains |
| 4 | level:static, level:obstacles | 96 | 18.0 min | mains |
| 5 | level:full | 63 | 23.5 min | mains |
| 6 | data_maze, data_nyc | 124 | 47.3 min | mains |

- **Timing:** 2026-12-05 19:03–21:09, about 2 h in total, within the estimate approved beforehand (3.5–4.5 h). The longest run took 97 s.
- **Environment:**
  - Windows 11, CPython 3.14.3, Microsoft Edge 158 (headless);
  - the same source tree in every session (`src/robocoord` tree digest `3ef52f69…`) and the same driver files (SHA-256 in each `sessions/*.json`).

## 4. Integrity

| Check | Result |
|---|---|
| Per-run checks (section 2) | 817 / 817 passed; 0 failed attempts |
| Trace recomputation equals the engine; screenshot and trace hashes equal `run.json` | 817 / 817 |
| Physical collisions (engine) | 0 in 817 runs |
| Sample checks: shield on an obstacle-free map (8) and baseline + shield (11) | 19 / 19 with 0 shield interventions, step records identical to the shield-off twin (apart from the empty shield field) and identical engine summaries |
| Determinism repeats (A\* and RRT\*; rule-based and learned; with and without R+S+D and the shield; Kaggle maze and NYC) | 10 / 10 byte-identical traces |

- **Consistency with earlier claims:** these results are consistent with G1 (no physical collision), G3 (byte-identical traces for the same scenario and seed) and G42 (no shield intervention for the baseline) on the configurations run.
- **Scope:** they are single-run observations, not proofs.
- **Analysis reproduced:** `analyse.py` was run twice; the second output was byte-identical to the first.

## 5. Results (single seed; descriptive)

All numbers below are engine-reported unless stated; per-run values are in `runs.csv`, and the full tables are in `tables.md`.

**End of episode.**
- *All 817 runs:* 330 delivered every task before the horizon; 487 reached the horizon.
- *Main runs:* 317 of 788 delivered every task.
- *Designed so that the tasks cannot all be completed:*
  - `occupied_goal` holds an undeliverable task by design (G26); its completion was at most 0.50 in its 60 main runs;
  - `headon_single_lane`: 0 of 32 runs delivered within the 40-step horizon, in line with `tests/integration/test_baseline_integration.py::test_head_on_is_conflict_free_but_not_resolved`;
  - `shield_corridor`: 0 of 60 runs delivered its one task within 40 steps.
- *Not resolved in this campaign:* `rooms_dynamic` completed at most 0.80 of its tasks within its 60-step horizon.

![Completion per scenario and setting](2026-12-05-dashboard-campaign/f1_completion_matrix.svg)

**By controller and execution layers** (main runs pooled over the 15 scenarios, both planners and both allocators; T2 in `tables.md`):

| Setting | Runs | All delivered | Completion: median [min] | Conflicts per 100 robot-steps: median |
|---|---:|---:|---|---:|
| Baseline | 60 | 34 | 1.00 [0.00] | 0.00 |
| Reference follower | 60 | 18 | 0.71 [0.00] | 11.30 |
| MADQL | 60 | 0 | 0.18 [0.00] | 0.00 |
| MADQL R+S+D | 60 | 17 | 0.50 [0.00] | 0.00 |
| MAPPO | 60 | 28 | 0.86 [0.00] | 0.00 |
| MAPPO R+S+D | 60 | 31 | 1.00 [0.00] | 0.00 |
| IPPO | 60 | 33 | 1.00 [0.00] | 0.35 |
| IPPO R+S+D | 60 | 33 | 1.00 [0.00] | 0.24 |

Pooling heterogeneous scenarios gives an overview, not a ranking. Rows with the shield are in T2; they have 44 runs because the obstacle-free maps are not included.

**Paired by configuration** (the same scenario, planner, allocator and other settings; one seed each, so each pair is a single observation).

*R+S+D on against off* (312 pairs):
- completion higher in 75, equal in 237, lower in none;
- MADQL: higher in 64 of 104 pairs; MAPPO: 6 of 104; IPPO: 5 of 104.

*Predictive shield on against off* (308 pairs: scenarios with moving obstacles, every controller except the baseline):
- robot–obstacle conflicts proposed to the arbiter: fewer in 79, equal in 224, more in 5;
- completion: equal in 295, higher in 6, lower in 7.

![Robot–obstacle conflicts with and without the shield](2026-12-05-dashboard-campaign/f4_shield_ro_conflicts.svg)

*RRT\* against A\** (394 pairs):
- completion: equal in 284, lower with RRT\* in 84, higher in 26;
- median dashboard time per step: 3.4 ms with A\* and 82.5 ms with RRT\* (dashboard wall time, not NFR-PERF evidence).

![A* against RRT*](2026-12-05-dashboard-campaign/f3_astar_vs_rrtstar.svg)

*Sequential auction against the auction* (394 pairs): completion equal in 297, higher in 48, lower in 49.

**Proposed conflicts** (every one cancelled by the arbiter before motion):

![Proposed conflicts per 100 robot-steps](2026-12-05-dashboard-campaign/f2_conflicts_matrix.svg)

**Reading these results.**
- *Consistent in direction with earlier results:* the pattern matches the earlier evaluation:
  - MADQL weak without the supervisor, and R+S+D raising it;
  - MAPPO and IPPO close to the baseline;
  - the reference follower proposing the most conflicts;
  - the shield lowering robot–obstacle conflicts;
  - RRT\* slower and less complete than A\* on several maps.
- *Not a test:* this is consistency of direction only. With one seed per configuration no difference here is a statistical result, and none should be read as one algorithm being better than another. The evaluation's statistically tested findings are in `05` (E5–E7, §B.7).
- *One observation:* on the map-events demo (`planning_detour`), the baseline with A\* and the auction delivered 0 of 2 tasks within the 80-step horizon. The other three planner × allocator combinations delivered 2, 2 and 1. This demo is not one of AC-6's designated demos, so no criterion is affected.

## 6. Representative screenshots

Every run has a full-page screenshot in the local evidence folder. The 45 tracked ones are in `docs/screenshots/experiments/`, with the selection rule, each run's numbers and the SHA-256 values in `MANIFEST.md` and `manifest.csv`. Three examples:
- MAPPO with R+S+D and the shield on the full-dynamics level: ![MAPPO, R+S+D, shield, full level](../screenshots/experiments/level-full__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png)
- The baseline on the NYC-taxi demand scenario: ![Baseline, NYC](../screenshots/experiments/data_nyc__astar__auction__baseline__rsd-off__shield-off__s10020.png)
- MADQL with RRT\* on the Kaggle maze (horizon reached, 1 of 29 delivered): ![MADQL, RRT*, maze](../screenshots/experiments/data_maze__rrtstar__sequential__madql-p2__rsd-off__shield-off__s10020.png)

## 7. Limitations

- **One seed per configuration**, a validation seed: no variance, no confidence interval and no significance test. The learned controllers are one committed policy per family, so training-seed variation is not covered either.
- **Heterogeneous scenarios:** the pooled rows mix maps from 12 × 3 to 43 × 43 with horizons from 40 to 400 steps. The horizons are those of the scenario files, and many small scenarios are designed to stop at their horizon.
- **What the dashboard offers is what was covered:** the resolver and endpoint switches, the other controllers and other RRT\* budgets were not covered.
- **Redundant combinations:** 153 were represented by 19 samples, not run. The samples agreed fully; the rest is an inference from that agreement and from G42.
- **Timing:** one laptop, headless browser running at the same time, battery for batches 1–2 and mains for 3–6. The `dashboard_` columns describe this setting only and are not NFR-PERF-1 or NFR-PERF-2 evidence.
- **Screenshots:**
  - each shows the end of an episode only; intermediate states are in the traces, which the dashboard can replay;
  - the robots table's last columns are clipped at this width (a known cosmetic issue, `docs/screenshots/SOURCES.md`).
- **Not manual:** the runs were driven automatically, not checked by hand, and only Microsoft Edge (headless) was used.

## 8. Files and reproduction

**Tracked:**
- this note;
- `2026-12-05-dashboard-campaign/` (`plan.json`, `runs.csv`, `tables.md`, `verify.json`, the four SVG figures, `SHA256SUMS`);
  - *Byte-exact storage:* these files are tracked byte-exact: `.gitattributes` gives the folder the `-text` attribute, so Git does not convert their line endings.
  - *Why it matters:* their SHA-256 values in `SHA256SUMS`, the plan hash in every `sessions/*.json` and the values in V-34 identify the evidence exactly. A checkout that rewrote line endings would change those hashes, even though the data would not change.
  - *Mixed endings are deliberate:* the files mix LF (`plan.json`, `verify.json`) and CRLF (CSV, Markdown, SVG), exactly as they were written; that mix is preserved as it is.
- `docs/screenshots/experiments/` (45 screenshots, `MANIFEST.md`, `manifest.csv`);
- the tools.

**Local** (git-ignored, about 290 MB): `results/evidence/dashboard_campaign/`:
- `plan.json`;
- `runs/<id>/{run.json, screenshot.png, trace.jsonl}` for all 817 runs (screenshots 245 MB, traces 44 MB);
- `progress.jsonl`;
- `sessions/` (environment per batch, the dashboard's own *Session runs* exports);
- `logs/` (server output and batch logs);
- `analysis/`, plus `analysis_draft1/`, the first rendering before the figure correction (same data, `runs.csv` byte-identical).

The pilot is in `results/evidence/dashboard_campaign_pilot/`.

**Reproduce** (from the repository root; needs the `marl` extra and, for the maze and NYC scenarios, the local processed Kaggle data):

```bash
python tools/dashboard_campaign/campaign.py plan   --out <new dir>
python tools/dashboard_campaign/campaign.py run    --out <new dir> [--batch <scenario slug> ...]
python tools/dashboard_campaign/campaign.py verify --out <new dir>
python tools/dashboard_campaign/analyse.py --campaign <new dir> --out <new dir>/analysis
```

`plan` writes the same `plan.json` (SHA-256 `0b50ef33…`) when the catalogue and the committed policies are unchanged.

**Driver version.** The campaign ran with `campaign.py` `c885de45…` and `cdp.py` `04b85163…` (recorded in every `sessions/*.json`). Afterwards `cdp.Browser.close` was changed to close the headless browser through DevTools, because the old method left the browser's child processes running on Windows (V-34). Nothing else changed.
