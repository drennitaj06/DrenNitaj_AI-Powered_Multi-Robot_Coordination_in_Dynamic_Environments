# Session Handoff: final state after Issue #8, and the remaining plan (report and audit; benchmarking decided)

| Field | Value |
|---|---|
| Written | 2026-12-06, after the session of 2026-12-05 that closed Issue #8 and integrated everything into `main`. Replaces the handoff of 2026-11-19 (written after Issue #4); its still-valid rules, history and conventions are kept below |
| Purpose | Let a **fresh Claude Code session** continue without the old conversation: what exists, what was verified, what was decided, and exactly what to do next |
| Not a source of truth | The sources of truth are `README.md`, `docs/01`–`07` and `docs/verification-log.md` (V-0 to V-38). This file points to them and summarises them; if this file and the repository disagree, **the repository wins**, so say so to the student |
| Status | All 8 planned issues are complete and integrated into `main`. **The remaining work is not development:** Task 3 (final academic report), Task 4 (final documentation and repository audit; see §11). Task 5 (external benchmarking) was **decided on 2026-12-06** (V-37): no external benchmark. The literature comparison for the report is **prepared and verified** (V-38). **Next major task: the final academic report (Task 3).** See §11 |

## How to read this file: evidence tags

- **[V]** *Verified in the repository* when this file was written: file reads, directory listings, the read-only decoding of `.git` objects (no Git command was run), or the cited verification-log entry.
- **[D]** *Documented* in the repository (docs or verification log); not re-run for this file.
- **[R]** *Reported by the student*, not observable by Claude (for example GitHub CI results). Treat it as reliable, but never upgrade it to "verified by Claude".
- **[C]** *Known only from the conversation*: instructions, approvals and decisions. Re-confirm with the student before relying on it for anything important.

---

## 0. First actions for the new session

1. **Read, in this order:**
   - this file;
   - `README.md`;
   - `docs/README.md` (the documentation index);
   - `docs/verification-log.md` V-28 to V-38 (the final verification, documentation, evidence, campaign, closure and integration records, the external-benchmarking decision, and the literature verification);
   - `docs/research/external-benchmarking-audit.md` (the Task 5 decision and the report-ready literature comparison, with its verified bibliography);
   - `docs/05-testing-and-evaluation.md` §B.4, §B.6 and §B.7;
   - `docs/04-algorithms.md` §9 and §9.1.
2. **Read the memory files** in the Claude project memory folder [V]. They hold the standing rules of §10:
   - `no-git-operations.md`;
   - `project-multirobot-decisions.md`;
   - `project-external-benchmarks-deferred.md`;
   - `project-issue6-status.md`, `project-issue7-scope.md`, `project-issue6a-phase-decisions.md` (historical context).
3. **Read `MASTER_PROJECT_CONTEXT`** if the student provides it. It lives outside the repository; two copies were seen in the student's Downloads folder [V]:
   - `MASTER_PROJECT_CONTEXT (1).md`: dated 2026-12-04, contains §14 on external benchmarking, but its header still says "Last consolidated: 19 November 2026";
   - `MASTER_PROJECT_CONTEXT.md`: dated 2026-11-19, without §14.

   The newer copy was used as authoritative, but **the student never confirmed which copy is authoritative** [C]. Ask.
4. **Ask the student:**
   - whether the V-37/V-38 documentation changes were committed (§3; this file itself was committed in `87d0dac`);
   - **the final report's format** (§11, Task 3).
5. **Task 5 is decided (2026-12-06, V-37; final).** External experimental benchmarking was **not performed** and is future work. Do not implement, download or run any benchmark or external algorithm. The approved addition, a **literature comparison** for the report, is prepared and verified (V-38; §11). No further literature verification is planned.

---

## 1. Project identity and academic objectives

- **Title:** *AI-Powered Multi-Robot Coordination in Dynamic Environments*. Python package `robocoord`.
- **Course:** *Design and Analysis of Algorithms* (FIEK, year 3, semester 5) [C].
- **Student:** works through GitHub user `drennitaj06` [V]. Do not send personal details to external services.
- **Repository:** `https://github.com/drennitaj06/DrenNitaj_AI-Powered_Multi-Robot_Coordination_in_Dynamic_Environments` [V].

**The professor's four requirements** (MASTER_PROJECT_CONTEXT §3) [C/D]:
1. A **multi-agent reinforcement-learning** algorithm to train robots to cooperate (MADQL or PPO).
2. **Online path planning** (A\* or RRT\*) for dynamic obstacle avoidance.
3. **Priority handling** to resolve task conflicts dynamically, with **market-based (auction) task allocation** using task priority and robot availability.
4. Simulated **changing conditions**: moving obstacles and newly appearing tasks.

**Inputs, outputs and metrics:**
- *Inputs:* a map with dynamic obstacles, initial robot positions and tasks, and a reward structure.
- *Output:* a simulated execution.
- *Metrics:* task completion time, collisions avoided, overall efficiency.
- *Challenges named:* reward design, high-dimensional state, real-time change, scalability.

**Agreed interpretation (binding).** "A\* or RRT\*" and "MADQL or PPO" mean **implement both alternatives in each family, make them selectable, and compare them**. Keep the rule-based baseline for comparison. Do not simplify the scope to one option.

**Academic objectives.** These are the student's standing expectations, and the report must reflect them:
- algorithm **correctness** (proofs, property tests, a guarantees register with explicit statuses);
- **complexity** (theoretical bounds paired with measured scaling);
- **empirical evaluation** (held-out test seeds, paired statistics, Holm correction);
- **defensible conclusions** (negative and null results reported; no claim beyond the evidence).

The student is strict about mathematical honesty: every guarantee is labelled *Guaranteed*, *Conditional* or *Not claimed* (`docs/02` §12).

---

## 2. Implementation and architecture [V/D]

**Size:**
- `src/robocoord`: 107 Python files, about 26 000 lines;
- tests: 108 test files, 921 test functions (many parametrised), of which 56 are Hypothesis property tests in 30 files [V, counted 2026-12-05].

**Packages** (`docs/03` §10 has the full tree):

| Package | Role |
|---|---|
| `core` | Types, grid primitives, distance fields (BFS), map I/O, seeded RNG |
| `world` | Robots, moving obstacles (random walk, patrol), motion, task arrivals (Bernoulli/Poisson), map events (block/unblock) |
| `scenario` | TOML scenario specs, loader, generated evaluation levels (`level:static\|obstacles\|full`) |
| `sim` | Engine (the step pipeline), conflict detection and **arbiter**, metrics, JSON-Lines traces (ADR-7), text renderer |
| `planning` | Shared constraints and planning procedure, **A\***, **RRT\*** (brute-force or log-method k-d neighbour index), path monitor with replanning triggers **T1–T8**, **deadlock resolver** (T7), **endpoint recovery** (T8) |
| `allocation` | **Bertsekas forward auction with ε-scaling** (primary), **sequential single-item auction** (comparison), weighted-priority benefits with **aging** and **hysteresis**, allocation policy |
| `control` | **Right-of-way baseline** (rule-based), **reference follower** (diagnostic), **predictive shield**, **Execution Supervisor** (Issue 6A; R+S modes) |
| `marl` | Multi-agent environment with action masks, observations and rewards, **MADQL** (parameter-shared Double DQN), **PPO** (**MAPPO** with a centralised critic, **IPPO**), trainers, checkpoints, evaluation composition (`marl/evaluation.py`) |
| `data` | Kaggle pipeline: verification gate, manifests, maze conversion (K3), NYC-taxi arrivals and fidelity checks (K2) |
| `experiments` | Resumable experiment runner, statistics (bootstrap, Wilcoxon, Holm), E1–E7 tasks and analyses (`final_eval.py`, `final_analysis*.py`), NFR-PERF-1 benchmark (`perf.py`) |
| `viz` | **Pygame viewer** (`app.py`; live and replay, overlays, keyboard selection), pygame-free frames and sessions (`frames.py`), NFR-PERF-2 benchmark (`bench.py`) |
| `dashboard` | **Browser dashboard**: standard-library HTTP server on 127.0.0.1, live engine and trace replay, KPIs, charts, event log, session runs, the historical E5/E6 results. The primary visualisation |
| `cli.py` | `simulate`, `validate`, `experiment`, `view`, `dashboard`, `data`, `train` |

**Step pipeline** (`README.md`, `docs/03` §2):

```text
events (task releases, map events) → obstacles move → coordinator: allocation + planning (A*/RRT*)
  → controller proposes actions (action mask always on)
  → [Execution Supervisor]  optional, learned controllers only, off by default
  → [predictive shield]     optional, off by default
  → conflict detection + arbiter (always on: no physical collision, G1)
  → motion, pickups and deliveries → metrics and trace
```

**Roles of the algorithms:**
- **Planners:** A\* (optimal on the grid) and RRT\* (sampling-based, 1 000 iterations in the evaluation, viewer and dashboard; 2 000 in `simulate` by default). They plan reference paths; the path monitor replans on triggers T1–T8.
- **Allocators:** the auction assigns tasks to robots using weighted priority (with aging) and availability, and re-auctions on events. The sequential auction is the comparison.
- **Controllers:** they propose actions:
  - the baseline (right-of-way rules) and the reference follower (follows the plan);
  - MADQL, MAPPO and IPPO (learned, with masked actions).
- **Safety:** the arbiter cancels every conflicting move, so **no physical collision is possible for any controller** (G1). The shield replaces a move into a current or predicted obstacle cell by `stay`. The supervisor (R+S) changes learned actions; it is **not** a safety layer.
- **R+S+D:** the recommended configuration for learned controllers: supervisor R+S with frozen Stage 3a parameters, plus the deadlock resolver. It is off by default.

**Configurations are selectable:**
- through `simulate` flags (`--planner`, `--allocator`, `--controller`, `--checkpoint`, `--shield`, `--supervisor`, `--deadlock`, `--endpoint`);
- through viewer keys (P, A, C, 1–3, V, S);
- through the dashboard form.

Every change restarts the episode on the same seed.

**Committed models:** `models/` holds the median policies MADQL seed 2, MAPPO seed 3 and IPPO seed 3, with checksummed sidecars (ADR-9). The other six policies are local only.

**Scenarios:**
- `configs/scenarios/` (12 files, including `data_maze.toml` and `data_nyc.toml`, which need the local Kaggle data);
- the generated levels;
- the demo set `configs/demo/demo_set.toml`.

**Tools** (`tools/`):
- `figures/`: SVG figure scripts, including `svgplot.py`;
- `complexity/bench.py`: the AC-8 harness;
- `dashboard_campaign/`: `campaign.py`, `cdp.py`, `analyse.py`;
- the Issue 6A tooling.

**Environment** [D/C]:
- Windows 11, CPython 3.14.3, the project `.venv`;
- CPU-only PyTorch (`marl` extra), pygame-ce 2.5.8 (`viz` extra);
- a 13th-generation Intel Core i7-1355U laptop.

---

## 3. Repository and Git state [V: `.git` objects decoded read-only on 2026-12-06]

- **Current branch: `main` at `fe44ec3`**, equal to `origin/main`.
- **Last fix on `main`:** `fe44ec3` "docs: fix Dashboard campaign row in results register".
- **`develop` is at `c077e11`.** `main`'s previous merge `af5e75c` has exactly `develop`'s tree; `fe44ec3` is one commit ahead of it on `main` only.
- **Working tree.** Tracked files equal `fe44ec3` plus the uncommitted records written with this handoff: V-36 in `docs/verification-log.md`, two lines in `README.md`, one line in `docs/07`.
- **Update of 2026-12-06 (V-37)** [from the Git status shown at the start of the 2026-12-06 session; not re-checked]: `main` is at `87d0dac` ("docs: record final integration and project handoff (V-36)"), which committed the V-36 records and this file. The V-37 and V-38 changes (`docs/research/external-benchmarking-audit.md`, `docs/verification-log.md`, `docs/07`, `README.md`, `docs/README.md`, this file) are uncommitted; the student commits them.
- **Untracked, and deliberately never committed (so far):**
  - `docs/SESSION_HANDOFF.md` (this file);
  - `tools/kaggle/` (`compare.py`, `kaggle_run.py`, `package.py`, `README.md`, `smoke.py`, `stage2_probe_smoke.ipynb`);
  - `tools/figures/kaggle_stage2.py`.

  These are the student's unrelated local files; do not modify, move or commit them.
- **Ignored:** `results/` (raw records, training runs, evidence), `data/raw`, `data/processed`, `.venv/`.

**Pull-request merges** (read from the commit objects; local time +01:00):

| When | PR | What | Merge commit |
|---|---|---|---|
| 2026-11-17 19:48 | #2 | `docs/project-design` → `develop`: requirements, model, architecture, plan (Issue 1) | `ce7d11f` |
| 2026-11-17 19:52 | #3 | `develop` → `main`: "Checkpoint: approved project design" | `e5e2d1c` |
| 2026-11-17 22:09 | #5 | `feature/simulation-core` → `develop` (Issue 2) | `5eb0d72` |
| 2026-11-18 13:17 | #7 | `feature/path-planning` → `develop` (Issue 3) | `b8e5fb1` |
| 2026-11-19 13:41 | #9 | `feature/task-allocation` → `develop` (Issue 4) | `cf555f7` |
| 2026-11-19 13:57 | #10 | `develop` → `main`: Checkpoint 1 (Issues 2–4) | `7885906` |
| 2026-11-20 00:17 | #12 | `feature/marl-madql` → `develop` (Issue 5) | `e457ca7` |
| 2026-11-20 22:30 | #14 | `feature/marl-ppo` → `develop` (Issue 6) | `42515c3` |
| 2026-11-23 23:58 | #15 | `feature/system-review` → `develop` (Issue 6A, a workstream of Issue 6) | `4ebbaf3` |
| 2026-11-24 00:27 | #16 | `fix/frozen-line-endings` → `develop` | `9730a2f` |
| 2026-11-24 00:41 | #17 | `develop` → `main`: checkpoint after Issue 6 | `5fdb0a7` |
| 2026-12-03 18:55 | #19 | `feature/kaggle-scenarios` → `develop` (Issue 7) | `b70b956` |
| 2026-12-05 16:18 | #20 | `feature/visualisation-evaluation` → `develop` (Issue 8) | `b170029` |
| 2026-12-05 22:07 | #21 | `feature/dashboard-campaign` → `develop` (campaign, V-33, V-34) | `be68160` |
| 2026-12-05 22:56 | #23 | `docs/issue-8-closure` → `develop` (V-35) | `c077e11` |
| 2026-12-05 23:21 | #24 | `develop` → `main`: "Final integration: Issues 7 and 8 into main" | `af5e75c` |
| 2026-12-05 23:38 | — | Direct commit on `main` (the formatting fix) | `fe44ec3` |

**Numbering: do not mix these up** [V/D]:
- GitHub issues and pull requests share one counter.
- "Issue #n" in the docs is the **plan's** numbering (`docs/07`).
- **The plan's Issue 4 is GitHub issue #8; the plan's Issue 8 is GitHub issue #22** (created on 2026-12-05 after the work; `docs/07` Issue #8 outcome).
- The GitHub numbers of the plan's Issues 1–3 and 5–7 are not recorded. The gaps in the PR numbers (#1, #4, #6, #11, #13, #18) are probably those issues, but this is **not verified**.

**CI** (`.github/workflows/tests.yml`, workflow `tests`, on every push and pull request) [V]:
- one job `lint, format, types` (ruff check, ruff format check, mypy with and without the `viz` extra);
- fast-suite jobs on Ubuntu Python 3.12/3.13/3.14 and Windows Python 3.14.
- CI never runs the long suite (`slow`, `training`, `e2e`).

**CI results:**

| Run | Result |
|---|---|
| Run #80 (commit `4b28466`) | 1 465 passed / 48 skipped per Linux job, 1 463 / 49 on Windows, 0 failed [D, V-28] |
| PR #20 | 5/5 jobs passed [R, V-33] |
| PR #21 and run #92 on `develop` (run ID `47569338628`, commit `be68160`; `https://github.com/drennitaj06/DrenNitaj_AI-Powered_Multi-Robot_Coordination_in_Dynamic_Environments/actions/runs/47569338628`) | Passed [R, V-35] |
| **The latest runs** after the final integration (PR #23, PR #24) and the push of `fe44ec3` to `main` | **Completed successfully** [R, V-36]. Run numbers, IDs and test counts were not provided |
| PR #19 (Issue 7) | Never recorded; unknown |

**CI verification is successful** (as reported) **and is not an open item.**

---

## 4. Completed work: the eight issues [V/D]

| Plan issue | GitHub | Content | Status |
|---|---|---|---|
| 1 Design and documentation | not recorded | `docs/01`–`07`, design revision 2 approved 2026-11-17 | Complete (PR #2, #3) |
| 2 Simulation core and tooling | not recorded | Engine, scenarios, traces, CI | Complete (PR #5) |
| 3 A\*, RRT\*, replanning (E1, E2) | not recorded | Planners, monitor T1–T6 | Complete (PR #7) |
| 4 Allocation, priorities, baseline (E3) | **#8** | Auction, sequential auction, baseline, reference follower, shield, deadlock resolver, endpoint recovery, NFR-PERF-1 | Complete (PR #9; Checkpoint 1, PR #10) |
| 5 MARL environment and MADQL | not recorded | Environment, MADQL, trainer; development comparison | Complete (PR #12). MADQL is a negative result |
| 6 PPO and the comparison (E4) | not recorded | MAPPO, IPPO, Option C ablation; **Issue 6A** workstream (Execution Supervisor R+S+D, closed 2026-11-23) | Complete (PR #14, #15). Open items, by the student's decision (2026-12-03): RRT\* in training, the completion-first checkpoint-selection rule; VDN deferred |
| 7 Kaggle data (E7) | not recorded | K2 NYC Taxi and K3 Maze Dataset integrated; K1 Olist and K4 Stanford Drone dropped (A10); E1-maze; E7 | Complete (PR #19); PR #19's CI status unknown |
| 8 Visualisation, full evaluation, final documentation (E5, E6) | **#22** | Pygame viewer, browser dashboard, demo set, E5, E6, results, README, final audits, closure | **Closed** (V-35, PR #24). **Criterion 1 partially verified** (§9); criteria 2–4 verified |

**Acceptance criteria AC-1 to AC-13: all 13 verified** (`docs/01` §9.1). Qualifications:
- *AC-1:* UI selection rests on headless key tests and an automated real-window drive; the manual window check was waived.
- *AC-11:* the Phase F consistency audit was a self-audit by the author.
- *AC-13:* a keyword-based self-review, not a formal proof.

**Issue #8 milestones** (verification log):
- V-24 to V-27: Phases A–D (viewer, CI, demo set, NFR-PERF-2 benchmark, E5/E6 deliverables, committed models, `simulate --supervisor`);
- V-28: Phase E, final verification;
- V-29: Phase F documentation and the consistency audit;
- V-30: AC-8 measurements and AC-13 traceability;
- V-31: browser dashboard;
- V-32: dashboard layer defaults, the student's manual check of Paths and Trails, the final AC-8/AC-13 audit, local suites;
- V-33: CI on PR #20, real-window and dashboard screenshots, documentation corrections;
- V-34: dashboard campaign;
- V-35: closure;
- V-36: final integration and CI.

**Latest test evidence:**
- **Local full suites** (V-32, 2026-12-05): fast suite **1 531 passed, 1 skipped (POSIX-only), 0 failed**; long suite **62 passed**.
- **Since then:** `src/` is unchanged; its tree digest `3ef52f69…` was identical through the campaign and at closure [V].
- **Gates** (V-34): `ruff check .` clean; `ruff format --check .` flags only the untracked Kaggle notebook; `mypy` reports no issues in 107 files; 327 dashboard and tool tests passed.
- **Coverage:** targets met at V-28.

**Main documentation and result locations:**
- `README.md`: status, usage, results summary, reproduction, limitations.
- `docs/01`: requirements; acceptance criteria with evidence in §9.1.
- `docs/02`: formal model; **§12 guarantees G1–G46**.
- `docs/03`: architecture; §5.8 viewer; §5.9 dashboard; §10 layout.
- `docs/04`: algorithms; **§9 complexity; §9.1 pairing with measurements**.
- `docs/05`: test strategy; **§B.4 experiment design; §B.6 results register; result sections; §B.7 H1–H6**.
- `docs/06`: Kaggle datasets and licences.
- `docs/07`: plan and per-issue outcomes.
- `docs/research/`: Issue 6A reports, the evaluation protocol (2026-11-30), E1-maze, E7, AC-8, the dashboard campaign.
- `docs/screenshots/`: 23 viewer and 12 dashboard captures, `SOURCES.md`; `experiments/` holds 45 campaign captures, `MANIFEST.md` and `manifest.csv`.
- **Tracked results:**
  - `results/final/e5/` and `e6/`: `analysis/{analysis.json,tables.md}`, `figures/`, `records.sha256`, `ANALYSIS_VERSIONS.md`;
  - `results/figures/overview/`: 14 SVG figures with CSV and `index.html`, covering E1–E4 and the development comparisons.
- **Local only:**
  - raw records: `results/final/{e5,e6,e7}/records.jsonl` and `results/experiments/*`;
  - training runs (`results/training/`), Issue 6A results (`results/dev6a/`);
  - the benchmarks (`results/viz_bench/`, `results/perf*/`, `results/complexity/`);
  - the campaign evidence (`results/evidence/dashboard_campaign/`, about 290 MB).

---

## 5. Experiments E1–E7 [D: `docs/05` §B.4, §B.6, the result sections, §B.7; research notes]

All results come from one Windows laptop and hold for the measured instances. **Seed blocks:** training 0–9 999; validation 10 000–10 099; test 20 000–20 999; micro-benchmarks 30 000–39 999. Test seeds are never used for tuning.

### E1: planners on static maps (Issue 3; E1-maze in Issue 7)
- **Purpose:** compare A\* and RRT\* in quality, cost and scaling, and compare RRT\*'s neighbour indexes.
- **Method:**
  - *E1a:* 7 map families × 4 sizes (16–128) × 5 maps × 20 queries = 2 800 queries; RRT\* n ∈ {500, 2 000, 5 000}; 11 200 runs (`seed_base` 30000).
  - *E1b:* the k-d and brute-force indexes; 480 runs.
  - *E1c:* convergence up to 20 000 iterations.
  - *E1-maze:* 50 Kaggle mazes, 4 000 runs.
- **Measured:**
  - A\* solved 2 800/2 800 queries, median ≤ 3.2 ms.
  - A\* expansions per free cell rise from 0.013 (10 % density) to 0.111 (35 %) on 128×128.
  - RRT\* success falls with density, size and corridors (3 % at 35 %, 20 % on rooms, at 128×128 and 5 000 iterations). Its continuous paths are shorter in Euclidean length on open maps, but its executed lattice paths are never shorter than A\*'s.
  - E1b: k-d nodes examined grow with exponent 0.32/0.35; brute force was faster at every budget ≤ 10 000, so it is the default.
  - E1-maze: A\* 1 000/1 000, BFS-optimal; RRT\* 5.8 / 11.3 / 18.0 % at 500 / 2 000 / 5 000 iterations, about 0 at maze sides ≥ 63.
- **Supported:** H1, all three parts, on these instances.
- **Caveats:**
  - re-runs `e1a_planners_static_r3` (loop removal) and `e1b_neighbor_index_r2` (counter correction);
  - E1c: assumption U fails at feasible budgets, so the conditional RRT\* bound is not testable;
  - E1-maze is descriptive (`docs/research/2026-12-01-e1-maze-results.md`).

### E2: reactive replanning (Issue 3)
- **Method:** planner × obstacles K ∈ {0, 4, 8, 16} × map-event rate × team {1, 4} × seeds 20000–20019 = 640 episodes, 0 timeouts.
- **Measured:**
  - no detectable completion difference between planners;
  - RRT\* ≈ 140 ms per call vs A\* ≈ 0.2 ms;
  - incomplete 4-robot episodes are dominated by robot–robot deadlocks of the plan follower.
- **Caveat:** re-run `e2_replanning_r2`.

### E3: allocation (Issue 4)
- **E3a** (1 120 solves, 0 timeouts):
  - the ε-scaling auction was optimal in 280/280;
  - with fixed ε, every gap was ≤ k;
  - the sequential auction met 2V ≥ OPT in 280/280 but was optimal in only 10/280;
  - measured exponents (time 0.88–1.56, bids 0.81–1.53) are far below the worst-case 3 and 2;
  - the pure-Python auction is 7–11× slower than SciPy's Hungarian at k = 400, and about 30–70× slower at k ≤ 20.
  - **H2:** work well below the bound *supported*; competitive in wall time *not supported*.
- **E3b** (120 paired episodes, 30 test seeds):
  - κ > 0 lowers F_w by −3.4 [−4.9, −2.0] and the top-level flow time by −10.3 [−14.2, −7.0], at a mean-flow price of +2.0 [0.6, 3.7] (Holm p = 0.059);
  - α > 0 lowers the level-1 maximum wait by −20.3 [−34.0, −7.7];
  - h > 0 cuts reassignments by 4.0.
  - **H3:** κ part *supported*; aging *partly supported*. Aging is not a starvation-freedom guarantee (G13).

### E4: learning (Issues 5 and 6)
- **Method:**
  - MADQL × 3 seeds × 1 M environment steps (7 176–7 581 s each);
  - MAPPO and IPPO × 3 seeds × 1 M steps;
  - the Option C reward ablation (MAPPO × 2 seeds);
  - checkpoints selected on validation block A.
- **Measured:**
  - MADQL selected block-A completion 0.631–0.715, with fluctuations up to 0.25;
  - PPO 0.992–0.997, ≥ 0.95 within 50–100k steps;
  - the ablation showed no completion effect.
- **H5:** PPO stability *supported*; MADQL's sample-efficiency advantage *not supported*; memory *partly measured* (replay buffer 160.2 MB vs rollout buffer 11.7–12.7 MB).
- **Development comparisons** (validation block B, not E5): Issue #5 (1 500 episodes) and Issue #6 (15 360 episodes).
- **Issue 6A** (`docs/research/2026-11-23-issue-6a-closure.md`):
  - R+S+D was confirmed on held-out Block V (22 080 episodes): A\* completion MADQL 0.620 → 0.996;
  - MADQL-v2 was not confirmed;
  - P1 replanning repair: rejected;
  - P2 RRT\* budget control: inconclusive, kept off.

### E5: full system on the test seeds (Issue 8)
- **Method:**
  - test seeds 20500–20549;
  - {A\*, RRT\*} × {auction, sequential} × {static, obstacles, full} levels;
  - the 9 policies (3 per family);
  - arms: rule-based OFF, learned OFF, R+S+D (A\*), predictive shield (full level, A\*, auction);
  - **9 750 episodes**, all `ok`, 0 timeouts, 0 errors, 0 physical collisions;
  - statistics: analysis v2, the test seed as the unit, cluster bootstrap, Wilcoxon, Holm.
- **Measured pooled completion:**

  | Controller | Pooled completion |
  |---|---|
  | Baseline | 0.998 |
  | MAPPO | 0.990 |
  | IPPO | 0.988 |
  | Reference follower | 0.884 |
  | MADQL | 0.655 (static level 0.376–0.534) |
  | R+S+D (MADQL / MAPPO / IPPO) | 0.997 / 0.998 / 0.999 |

- **H4:** learned controllers propose fewer conflicts than the reference follower in 18/18 comparisons (−18.2 to −20.3 per 100 robot-steps, Holm p ≤ 3.2 × 10⁻¹⁴). They propose slightly *more* than the baseline (+3.0 to +11.3 per episode).
- **H6:** the shield lowers robot–obstacle conflicts for 9/9 policies (5/9 Holm-significant), with no detected wait-ratio or completion change.
- **F1:** R+S+D raises completion for 9/9 policies (MADQL +0.32 to +0.43). The supervisor and the resolver cannot be separated, because R+S+D switches both on.
- **Planners and allocators:** A\* gives 8–15 steps lower delivered-only flow time; the allocator choice matters little (±0.01).
- **Interpretation** (descriptive, this scenario family only): the right-of-way baseline with A\* is at least as good as any learned controller in completion and conflicts. This is not a general ranking.
- **Not measured:** blocked moves, the counterfactual avoided/introduced/persisted sets, plan adherence, replans by trigger, the compute breakdown per component.
- **Provenance:** the run's command line, environment and code version were **not recorded**.
- **Evidence:** `results/final/e5/analysis/tables.md`, `figures/`; raw records SHA-256 `ed80063a…`.

### E6: scalability on the test seeds (Issue 8; descriptive)
- **Method:**
  - test seeds 20400–20419;
  - 17 cells: one-factor sweeps around N = 8, 32×32, 15 % density, 2 tasks per robot, plus the N × size grid;
  - the baseline and the median policies in R+S+D;
  - A\* everywhere, RRT\* on the N-sweep;
  - **1 760 episodes**, all `ok`.
- **Measured:**
  - N-sweep: per-cell completion ≥ 0.985 up to N = 32.
  - All cells: 0.897–1.000. The worst settings are 30 % density (MADQL 0.897) and N = 32 on 16×16 (baseline 0.899).
  - Wall-time exponents vs N: A\* 0.52–0.66, RRT\* 0.81–1.01, measured under 10 concurrent workers.
- **Caveats:** the map-size effect is confounded with obstacle density (K is fixed); the timings are not NFR-PERF-2 evidence; provenance was not recorded.
- **Evidence:** `results/final/e6/`.

### E7: data-driven scenarios (Issue 7)
- **Method:**
  - families {synthetic, NYC (K2), maze (K3)};
  - 6 arms: reference follower, baseline, MADQL s2 OFF and R+S+D, MAPPO s3 OFF and R+S+D;
  - A\* and auction;
  - test seeds 20300–20349;
  - **900 episodes**.
- **Measured:**
  - synthetic and NYC reproduce the E5 pattern;
  - maze: MAPPO OFF falls below the baseline (Δ −0.250, Holm p 3.3 × 10⁻⁹), and MADQL OFF collapses (completion 0.091);
  - R+S+D raises MADQL's completion in every family, and MAPPO's on the maze (+0.175).
- **Evidence:** `docs/research/2026-12-01-e7-results.md`; records local (SHA-256 `8d049e5b…`).

### Supplementary evidence (not E1–E7)
- **Issue #4 system comparison:** 2 400 non-learned episodes; baseline 0.9921 completion (0.9993 with endpoint recovery).
- **NFR-PERF-1:** A\* step < 20 ms; met for workload R after optimisation, maximum 9.53 ms (mains); RRT\* is outside the requirement.
- **NFR-PERF-2:** viewer ≥ 10 steps/s; 296/296 runs on battery, **294/296 on mains** (MADQL + RRT\* on the full level, 8.06 and 8.84 steps/s; cause inconclusive).
- **AC-8 scaling:** every fitted exponent is consistent with its bound; two bounds were corrected to the implementation (`docs/research/2026-12-05-ac8-complexity-scaling.md`).
- **Dashboard campaign** (`docs/research/2026-12-05-dashboard-campaign.md`, V-34):
  - 960 valid dashboard configurations enumerated;
  - **788 non-redundant executed; 19 representative checks of redundant ones; the remaining 153 redundant ones not executed individually; plus 10 determinism repeats = 817 executions**;
  - all checks passed, 0 collisions, 10/10 repeats byte-identical;
  - **a single-seed demonstration, not statistical evidence.**

---

## 6. Complexity [D: `docs/04` §9 (bounds) and §9.1 (pairing with measurements); G46]

Each bound has a stated type: worst case, amortised, expected under the named probability model R, or conditional on assumption U. **Measured exponents describe the measured ranges on one machine; they are not asymptotic bounds.** Do not strengthen any of these.

| Algorithm | Time | Space | Type and qualification |
|---|---|---|---|
| Conflict detection + arbitration | O(N + K) expected per step | O(N + K) | Worst case for the worklist, expected for hashing. G1 (no physical collision) is guaranteed |
| BFS distance field | O(V) | O(V) | Worst case (G38) |
| A\* | O(V log V) worst; O(L log L) best (+ O(V) init) | O(V) | κ-optimal and valid (G4); AC-2 property test against BFS |
| RRT\*, unconditional | O(N_it² η + N_it³) | O(N_it) | Worst case, both indexes |
| RRT\* + k-d / brute force, under U | O(N_it^{3/2} + N_it η log N_it) + NN + propagation S / Θ(N_it²) + … | O(N_it) | **Conditional** on U, which fails at feasible budgets (E1c). Asymptotic optimality not claimed (G7), finite-budget success not claimed (G8), O(n log n) not claimed (G9) |
| Log-method k-d tree | insert O(log² n) amortised; radius O(√n + k'); NN O(n) worst | O(n) | NN expected under R; same results as brute force (G39) |
| Auction, ε-scaling | O(k³ log(kC)) | O(k²) | Worst case (cited); optimal for integer benefits with ε < 1/k (G10, AC-4) |
| Auction, fixed ε | O(k² C/ε) | O(k²) | Pseudo-polynomial; ≤ k(⌊C/ε⌋ + 1) + 1 bids (G41); additive bound only |
| Sequential auction | O(nm log m) | O(nm) | ½-approximation, 2V ≥ OPT (G17) |
| Path monitor | O(H_r + H_v + min((2r_s+1)², K) + \|Z_i\| r_infl²) per robot per step | O(L) per robot | As implemented, including the constraint rebuild (corrected in Phase F) |
| Baseline, reference follower, shield | O(N) per step | O(N) | Hash expected. Baseline conflict freedom is conditional (G19); not deadlock-free (G20) |
| Deadlock resolver | O(N log N + NL) per step, plus O(c(V + K + N + cL)) per detection | O(V + N + S) | Resolution conditional on R1–R9 (G22) |
| Endpoint recovery | O(N² + K + N\|J\|) per step | O(V + N + K + \|J\|) | Preserves safety (G25); delivery not claimed (G26) |
| Execution Supervisor | O(N² + N(K_osc + min((2r_s+1)², K)) + N log N + M + K) per step | O(N(K_osc + H) + K + M) | Not a safety layer; progress and deadlock freedom not claimed (G37) |
| Observation build | O(N² + NK + Nr²) per step, + O(V) per map version | O(V + Nr²) | Corrected to the implementation (O(N²) per step) |
| MADQL update | O(BP) per gradient step | O(C_D d_o + P) | Worst case |
| PPO iteration | O(K E N T_r (P_π + P_V)) | O(E N T_r d_o + P) | Worst case |

**Measured scaling** (AC-8 run 3; E1, E3, E6):
- conflict detection 1.00 over N = 8–2 048;
- BFS 1.05;
- path monitor 1.04;
- observation build in N 1.10 (top slope 1.59);
- E3a auction time 0.88–1.56 (worst case 3).

The AC-8 runs were on battery power; secondary parameters were not varied.

---

## 7. Verification summary [D]

**Framework:** pytest with markers `slow`, `training` and `e2e`. The fast suite excludes them; the long suite is `pytest -m "slow or training or e2e"`.

**Property-based tests (Hypothesis):**
- A\* = BFS on 1 000 random grids (AC-2);
- the auction against `scipy.optimize.linear_sum_assignment` (AC-4);
- RRT\* invariants (AC-3);
- the k-d index against brute force (G39);
- masked action selection (G45);
- and others: 56 `@given` tests in 30 files.

**Cross-cutting tests X-1 to X-13** (`docs/05` §A.3):
- X-1 (determinism) has gaps: no single full-matrix test, no PPO trace-determinism test, no R+S+D determinism test;
- X-3 and X-8 are covered but not tagged by ID.

**Manual vs automated:**

| Check | Kind |
|---|---|
| Dashboard Paths and Trails toggles (V-32) | Manual, by the student |
| Pygame window check | **Waived** (V-35) |
| Real-window Pygame drive and dashboard captures (V-33) | Automated |
| 817-run dashboard campaign (V-34) | Automated |

---

## 8. Do not over-claim (rules for the report and any further docs)

- Issue #8 criterion 1 is **partially verified**, never "verified":
  - NFR-PERF-2 is not unconditionally met (294/296 on mains power);
  - the manual Pygame window check was **waived**, not performed. The real window was tested only by an automation script (V-33).
- CI after PR #20 is **reported by the student**, not observed by Claude. Do not invent run numbers for PR #23, PR #24 or `fe44ec3`.
- The dashboard campaign: **960 enumerated, 817 executions** (788 + 19 + 10). Never write "all 960 executed". It is a single seed.
- E6 and the campaign are **descriptive**; E5, E7 and E3b are paired tests on the measured instances only.
- **No guarantee of task completion, progress, deadlock freedom or starvation freedom** for any controller (G15, G20, G26, G37, G13). Learned-policy cooperation is an empirical result, not a guarantee (G16).
- RRT\* asymptotic optimality, finite-budget success and an O(n log n) runtime are **not claimed** (G7–G9).
- The audits (F-H, AC-13) were self-audits by the author, not independent reviews.

---

## 9. Known limitations and outstanding issues [D: README *Limitations*, `docs/07`, V-33 to V-36]

**Incomplete criteria:**
- Issue #8 criterion 1: partially verified (above). Accepted by the student at closure.

**Known defects** (documented, not fixed):
- *Pygame viewer:* with `--record FILE`, any restart key (R, N, P, A, C, V, S, 1–3) overwrites `FILE`.
- *Dashboard:*
  - trace file names have one-second resolution plus controller, planner and seed, so they can collide;
  - the robots table clips its last columns on screens wider than 1 400 px.
- *`simulate`:* cannot run the generated `level:` scenarios.

**Metrics and provenance:**
- *E5 not measured:* blocked moves, the counterfactual sets, plan adherence, replans by trigger, the compute breakdown.
- *E6 not measured:* arbitration time.
- *Provenance:* the E5/E6 command line, environment and code version were not recorded.

**Determinism and reproducibility:**
- the X-1 gaps (above);
- the raw records, 6 of the 9 policies and the Kaggle data are local only;
- NYC data may not be redistributed, and the mazes stay local;
- no `LICENSE` file, so no reuse licence is granted.

**Performance:**
- NFR-PERF-2 on mains power;
- all timings come from one laptop (power state varies; recorded per run);
- RRT\* steps often exceed 20 ms.

**Methodology:**
- one machine;
- 3 training seeds per learned algorithm;
- R+S+D confounds the supervisor with the resolver;
- MADQL's negative result;
- RRT\* was never used in training.

**Deferred:**
- the Issue #6 open items (RRT\* in training, the checkpoint-selection rule), VDN;
- **external experimental benchmarking**: not performed; future work by the student's final decision of 2026-12-06 (§11, Task 5; V-37, V-38).

---

## 10. Workflow rules and constraints

**From the student (2026-12-05/06) [C], also in memory:**
- The student uses Claude Code for development and **personally handles Git and GitHub** through GitHub Desktop and the GitHub website.
- **Do not execute Git commands or perform GitHub operations** on the student's behalf. The only exception is an explicit request naming that exact action. On 2026-12-05 the student explicitly asked Claude to commit and push `fe44ec3`, and nothing more; treat such approval as one-time.
- **Remaining work goes directly on `main`.** Do not introduce branches or pull requests unless the student explicitly asks.
- **No implementation changes and no additional experiments** without discussing and agreeing the scope first. No new features, no scope expansion.
- **Never invent** results, test outcomes, identifiers, run numbers or evidence. Distinguish verified, documented and reported facts.
- **External benchmarking** was deferred until Issue 8 was complete, then decided on 2026-12-06 (Task 5; V-37; final): **no external benchmark**, no E8, no MovingAI download or `.scen` integration, and no implementation or execution of CBS, PIBT, EECBS, LaCAM or any other external algorithm. A **literature comparison** is approved for the report and was prepared and verified in V-38. No further benchmarking investigation. **No experimental superiority claims** over or under these methods are permitted.

**Standing rules carried over from earlier sessions [D/C]:**
- **Preserve CRLF** line endings in tracked text files; edit them with exact-match replacements.
- **Commit messages carry no attribution lines.**
- **Never modify** V-0 to V-38 in the verification log; add a new entry instead, only with verifiable information.
- **Never weaken** tests, assertions, Hypothesis properties or acceptance criteria to get a green result.
- **Test seeds** are never used for tuning.
- **New dependencies** need explicit approval.
- **No Windows security-policy exception** may be requested.
- **No committed binaries**, except the approved `models/` and screenshots.
- **The Kaggle data** must not be redistributed.
- **Reporting style:**
  - changed files and what changed;
  - exact commands and results;
  - honest limitations;
  - what the student must do next in GitHub Desktop.
- **Approval gates:** the student expects a plan or design to be approved before risky work. Stop at the gates the student sets.
- **Privacy:** never send the student's personal details (name, e-mail) to external services.

---

## 11. Remaining plan (the next working session)

### Task 3: prepare the final academic report (the largest remaining task)
- **Goal:** turn the implementation, algorithms, complexity analysis, E1–E7, results and limitations into a coherent university-level report.
- **First, ask the student:** format (PDF/Word/LaTeX), length, language, any template or structure the course requires, and the deadline. These are still **undecided**.
- **Proposed structure** (from the final audit of 2026-12-05; every chapter can be written from existing sources):
  1. Introduction and requirements (MASTER_PROJECT_CONTEXT §3; README).
  2. Problem formulation (`docs/02` §1–§9).
  3. Architecture (`docs/03` §1–2; ADR-7, ADR-8).
  4. Algorithms:
     - A\* and RRT\* (`04` §2–3);
     - allocation and priority (`04` §4);
     - baseline, shield, resolver and recovery (`04` §5);
     - MADQL and PPO (`04` §6–7);
     - the guarantees table (`02` §12);
     - the **literature comparison** with CBS, ECBS/EECBS, PIBT and LaCAM/LaCAM\* (`docs/research/external-benchmarking-audit.md`: comparison §6–§10, draft subsection §11, bibliography and verification record §13). It is analysis from the literature, not an experiment. It may also sit in its own related-work chapter.
  5. Complexity: bounds vs measured scaling (`04` §9 and §9.1; the AC-8 note).
  6. Data-driven scenarios (`docs/06`; E1-maze; E7).
  7. Experimental methodology (`05` §B.1–B.4; protocol note 2026-11-30).
  8. Results:
     - E1–E3 (`results/figures/overview` figures 01–04);
     - E4 (figures 05, 06, 12);
     - E5 and E6 (`results/final/e5`, `e6`);
     - E7; NFR-PERF;
     - H1–H6 (`05` §B.7).
  9. Visualisation and demonstration (viewer, dashboard, campaign as a demonstration; `docs/screenshots/`).
  10. Testing and verification (`01` §9.1; V-28, V-32, V-35, V-36).
  11. Limitations and threats to validity (§9 above; README).
  12. Conclusions and future work, including external experimental benchmarking (`docs/research/external-benchmarking-audit.md` §10.3).
  13. Appendices: reproduction commands, the traceability matrix, the repository index.
- **Traceability** (professor requirement → implementation → verification → evidence):

  | Requirement | Implementation | Verification | Evidence |
  |---|---|---|---|
  | R1 MARL | `marl/madql.py`, `marl/ppo.py`, `marl/env.py` | AC-7, G45 | E4, E5, E6, E7; H5 |
  | R2 A\*/RRT\* | `planning/astar.py`, `rrtstar.py`, `monitor.py` | AC-2, AC-3, AC-6, AC-12; G4–G6 | E1, E1-maze, E2, E5 |
  | R3 Priority and auction | `allocation/*` | AC-4; G10, G12, G17, G18, G41 | E3a/E3b (H2, H3), E5 |
  | R4 Dynamic conditions | `world/*`, `scenario/*` | AC-6; X-5, X-12 | E2, E5 levels, E6, E7 |
  | Safety | `sim/conflicts.py` | AC-5, G1 | 0 physical collisions throughout |
  | Selectable alternatives | `cli.py`, `viz/app.py`, `dashboard/` | AC-1 | Campaign (V-34) |

- **Rules:** use only measured numbers from the sources above; label descriptive vs tested results; apply §8. Do not run new experiments for the report without approval.
- **Literature comparison:**
  - report no performance numbers for CBS, ECBS, EECBS, PIBT, LaCAM or LaCAM\*, and do not imply that they were tested;
  - do not claim that this system outperforms or underperforms them;
  - keep their literature properties separate from our guarantees (`02` §12) and from our measured results;
  - follow the rules in `docs/research/external-benchmarking-audit.md` §12, and its source labels ([O], [O-abs], [S], [A], [D], [M]);
  - mention the remaining source limitations of note §13.3 where they matter (CBS and ECBS full texts not accessible).

### Task 4: final documentation and repository audit
- **Status (2026-12-06):** the student directed that the final academic report is the next and only remaining major task.
  - The V-38 consistency check covered only these topics: verification-log coverage, external benchmarking, the experimental scope, the literature comparison, deferred work, and the report's structure and next steps.
  - The broader audit described below was **not performed**. Do it only if the student asks.

Review for consistency between the implementation, the documentation and the reported results:
- the README;
- requirements traceability (`docs/01` §9.1);
- the experiment tables (`docs/05` §B.6, result sections, §B.7);
- the figures (`results/final/*/figures`, `results/figures/overview`, the campaign figures);
- the reproduction instructions (README "Reproducing the evaluation");
- the known limitations.

**Rules for Task 4:**
- Report findings first, then fix only what the student approves.
- Make fixes directly on `main` (no branches or PRs); show the diff first.
- Record a verification-log entry only if it adds verifiable information.

### Task 5: decide on external benchmarking (**decided 2026-12-06; final**)
- **Outcome** (V-37; `docs/research/external-benchmarking-audit.md`):
  - The audit found that external benchmarking had only been deferred, with candidates named. Nothing had been researched, implemented or run.
  - The student chose **Option A with a literature comparison**:
    - **external experimental benchmarking was not performed** and is future work;
    - E1–E7 remain the final experiments (no E8);
    - no MovingAI download or `.scen` integration, and no implementation or execution of CBS, PIBT, EECBS, LaCAM or any other external algorithm;
    - a **literature comparison** of CBS, PIBT, LaCAM and EECBS with this architecture is approved for the final report (Task 3).
  - No further benchmarking investigation is needed.
  - **Literature preparation done (V-38):** two verification passes, a report-ready comparison of CBS, ECBS, EECBS, PIBT, LaCAM and LaCAM\* (note §6–§11), and a bibliography with its verification record and remaining limitations (note §13).
- **Historical brief (superseded by the outcome above):**
- **Source:** MASTER_PROJECT_CONTEXT §14 ("Deferred post-Issue-8 initiative"). Candidates:
  - MAPF benchmarks and methods (CBS, PIBT, EPIBT);
  - League of Robot Runners;
  - relevant multi-robot logistics and navigation challenges, such as the IROS multi-robot perception and navigation challenge.
- **Not comparable:** ESA Programmable Cubes was mentioned only as an example of a leaderboard-driven competition, not as a comparable benchmark.
- **What to deliver:** a short **bounded proposal**, covering feasibility, fairness (problem-model mismatch: our 4-connected grid with moving obstacles, map events, task arrivals and an arbiter vs classical MAPF), effort, academic value, and risk to the submission deadline. Then the student decides:
  - a bounded comparison;
  - or keep the scope unchanged and discuss external benchmarking as future work in the report.
- **No benchmark implementation without explicit approval.**

---

## 12. Appendices

### 12.1 Verification commands (PowerShell, repository root, project `.venv`)

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider -m "slow or training or e2e"
```

- The fast suite took about 15 minutes and the long suite about 9 minutes in V-32. There is no `pytest-xdist`.
- For viewer tests without a display, set `SDL_VIDEODRIVER=dummy`.
- On a cp1252 console, set `PYTHONIOENCODING=utf-8` for `python -m robocoord.viz.bench --help`.

### 12.2 Running the system

```powershell
.\.venv\Scripts\python.exe -m robocoord dashboard
.\.venv\Scripts\python.exe -m robocoord view --scenario level:full --seed 10020
.\.venv\Scripts\python.exe -m robocoord simulate --scenario configs/scenarios/preemption.toml --planner astar --allocator auction --no-animate
```

Reproduction of E5/E6 analyses and figures, E1–E7 runs and the benchmarks: README "Reproducing the evaluation".

### 12.3 Vocabulary

| Term | Meaning |
|---|---|
| T1–T8 | Replanning triggers |
| G1–G46 | Guarantees (`docs/02` §12) |
| X-n | Cross-cutting tests |
| E1–E7 | Experiments |
| H1–H6 | Hypotheses |
| FR / NFR / AC | Requirement IDs (`docs/01`) |
| V-n | Verification-log entries |
| Proposed conflict | A conflict in the joint proposal, cancelled by the arbiter |
| Physical collision | A violation after arbitration; 0 by construction |
| OFF | A learned controller without the supervisor and resolver |
| R+S+D | Supervisor R+S plus the deadlock resolver |
| Rule-based OFF | The baseline (resolver on) and the reference follower |
| Block A / B / V | Validation seed blocks |
| Test blocks | E5 20500–20549, E6 20400–20419, E7 20300–20349 |
| K2 / K3 | The NYC Taxi and Maze datasets |
| A10–A13 | The scope decisions of protocol Revision 4 |

### 12.4 One-paragraph state summary

All eight planned issues are complete and integrated into `main` (`fe44ec3`, after PR #24 / `af5e75c`). The system implements A\* and RRT\* with replanning, the ε-scaling and sequential auctions with weighted priority, a right-of-way baseline, MADQL and PPO (MAPPO/IPPO), an optional shield and Execution Supervisor, collision-free arbitration, two Kaggle datasets, a Pygame viewer and a browser dashboard. E1–E7 are complete. All 13 acceptance criteria are verified. Issue #8 (GitHub #22) is closed with criterion 1 partially verified (NFR-PERF-2 294/296 on mains; the manual window check waived). The latest CI runs passed, as reported by the student. Task 5 was decided on 2026-12-06 (V-37): no external experimental benchmark (future work). The literature comparison with CBS, ECBS/EECBS, PIBT and LaCAM/LaCAM\* is prepared and verified for the report (V-38). E1–E7 are the completed experimental scope (no E8). **The next and only remaining major task is the final academic report (Task 3).** Task 4: see §11. Ask the student first for the report format.
