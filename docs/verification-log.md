# Verification Log

Central, chronological record of **executed** verification: automated test runs, quality gates and manual reviews. Each entry is written from the actual command output. Nothing is recorded that was not run. The procedure is defined in `05-testing-and-evaluation.md` §A.5.

## Entry template

```markdown
### V-<n> — Issue #<k>: <short title> (<YYYY-MM-DD>)
- **Environment:** OS, CPU, Python x.y.z, key library versions (numpy, torch, scipy, pygame-ce)
- **Commands:**
  - `pytest ...`
  - `ruff check .` · `ruff format --check .` · `mypy src/robocoord`
- **Results:** passed P · failed F · skipped S · errors E · duration T s
- **Long suite:** passed … (or "not applicable")
- **Coverage:** total X % (core Y %, sim Z %, planning …, allocation …)
- **Quality gates:** ruff ✔/✘ · format ✔/✘ · mypy ✔/✘
- **New/changed tests:** list of modules or test IDs
- **Failures and resolution:** what failed, root cause, fix, re-run result
- **Known limitations / open problems:** …
- **Raw report:** `results/test-reports/issue-<k>.xml` (local, not committed)
```

---

## Entries

### V-0 — Issue #1: Design documentation review (2026-11-17)
- **Scope:** documentation only. No application code exists, so **no automated tests were run**.
- **Checks performed:**
  - Cross-references between documents (file names and section references) checked with a text search over `docs/`.
  - Traceability: every specification item maps to requirements, design sections and an issue (`01-requirements.md` §10).
  - Required algorithms (A\*, RRT\*, MADQL, PPO, auction) present in requirements, model, architecture, algorithm design and issue plan.
- **Environment noted for later issues:** Windows 11, Python 3.14.3, pip 26.2.2. PyPI lists Python 3.14-compatible releases of torch, pygame-ce and numpy (checked 2026-11-17).
- **Open items:** decisions awaiting student approval (`07-development-plan.md` §5).

### V-1 — Issue #1: Design revision 2 and cross-document consistency review (2026-11-17)
- **Scope:** documentation only. **No application code, simulation code, tests or experiments were created, and no automated tests were run.** No Git or GitHub operations were performed.
- **Trigger:** the student's design review requested seven technical corrections and resolved the 12 approval decisions.
- **Changes by document:**
  - `02-mathematical-model.md` (rewritten): conflict taxonomy, arbitration and the physical-collision invariant (C7); aging properties P1–P3 and the starvation non-guarantee (C2); shared dynamic-constraint set, goal-availability policy, empty-set convention, reactive-planning statement (C5); path monitor T1–T6 and reference-vs-executed motion with execution layers (C4); phase-aware potential, invariance argument and its scope (C6); weighted vs strict priority (C3); conflict, counterfactual and adherence metrics (C7); summary of guarantees §12.
  - `04-algorithms.md` (rewritten): `detect_conflicts` / `arbitrate` split (C7); shared constraint builder and procedure (C5); RRT\* neighbour index redesign (brute force + Bentley–Saxe k-d tree), weighted segment cost, and complexity analysis split into worst, expected, amortised and conditional bounds, with no $O(n\log n)$ claim (C1); weighted-priority and aging tests (C2, C3); path monitor, reference follower and shield (C4); potential tests (C6).
  - `03-architecture.md` (rewritten): pipeline with shield, arbiter, counterfactual and monitor steps; CI matrix; spatial-hash rejection; ADR-2/5/9 updated; new ADR-10 (execution layers); interfaces (`PlanConstraints`, procedure, `NeighborIndex`, shield, reference follower); layout (`kdtree.py`, `neighbors.py`, `constraints.py`, `procedure.py`, `conflicts.py`, `control/reference.py`, `control/shield.py`, `data/manifests/`, `models/`).
  - `05-testing-and-evaluation.md` (rewritten): evidence levels L1–L4; new cross-cutting tests X-10…X-13; seed ranges; paired bootstrap, Wilcoxon, effect sizes, two-level bootstrap; explicit experiment budgets (incl. E6 one-factor-at-a-time design); revised hypotheses H1–H6.
  - `01-requirements.md` (edited): FR-ENV-5/6, FR-TASK-3/4, FR-ALLOC-3, FR-PLAN-1…7, FR-RL-7/8, NFR-PORT-1, C-4, A-1/5/8/10, AC-3/5/6/7/8, new AC-12/13, out-of-scope additions.
  - `06-kaggle-datasets.md` (edited): provisional status; explicit verified vs unverified facts; no-commit data policy; manifests; verification gate §5.1.
  - `07-development-plan.md` (rewritten): issue scopes and acceptance criteria updated for the corrections, same 8 issues and order; resolved decision table; new risks.
  - `docs/README.md`: index descriptions updated. `.gitignore`: `data/processed/` added.
- **Consistency checklist (manual review, text search across all `docs/` files):**
  - [x] Symbols: $B_i$, $Q_i$, $\omega_i$, $\Lambda_i$, $\Phi_i$, $\Psi_i$, $\tilde w_j$, conflict types (RRv, RRs, ROv, ROs, INV, SH) used identically in 02, 03, 04, 05.
  - [x] Algorithm descriptions match the model: one shared constraint and goal policy for A\* and RRT\*; arbiter semantics; potential definition.
  - [x] Complexity claims match the designed implementations (RRT\* table in `04` §3.6; no remaining $O(n\log n)$ claim; spatial hash only mentioned as rejected).
  - [x] No guarantee stated beyond model §12 (search for "starvation", "first", "optimal", "guarantee").
  - [x] Acceptance criteria reflect weighted priority, aging as mitigation, and no end-to-end completion guarantee.
  - [x] Every *Guaranteed* item in §12 has a test, and *Not claimed* items are measured, not tested.
  - [x] Metric definitions are identical in 02 §9, 03, 04, 05 (proposed conflicts, avoided, introduced, persisted, physical-collision invariant).
  - [x] 8 issues, unchanged order and dependencies; no milestones.
  - [x] Python-only constraint respected (own k-d tree in Python/NumPy; no compiled extensions).
  - [x] Cross-references (file names, section numbers) resolve.
- **Open items (unresolved, assigned to issues):**
  1. Citations used from memory that must be checked against the sources before the corresponding code is final:
     - the corrected RRT\* radius constant (Solovey et al. 2020) and hence the default $\gamma_f$ (Issue #3). **Closed in V-6:** verified from the paper; the correction is to the exponent, so G7 is not claimed for the implemented radius;
     - the ε-scaling bound $O(kA\log(kC))$ (Bertsekas & Eckstein 1988) (Issue #4);
     - the k-d tree range-query bound (Lee & Wong 1977; de Berg et al.) and the expected nearest-neighbour result (Friedman, Bentley & Finkel 1977) (Issue #3). **Closed in V-6 as "not verified against the originals"**: the sources were not accessible; secondary support and the exact status are recorded there, and `04` §3.6 is worded accordingly.
  2. Default RRT\* neighbour index: chosen from E1b measurements (Issue #3).
  3. Kaggle datasets: provisional until the verification gate (Issue #7).
  4. Python 3.12/3.13 support: claimed only after CI passes (Issue #2).
  5. Numerical defaults (κ, α, h, λ_prox, reward weights, hyper-parameters) are initial values; any change is recorded in the implementing issue.
  6. RL training budgets: fixed in Issue #5 from measured throughput. RRT\*-in-training decision: Issue #6.
  7. Known modelling limitations (documented, not to be fixed): shaping invariance under truncation is conditional; the counterfactual conflict metric is one step deep; planning is reactive (no space-time); no end-to-end completion guarantee.
- **Approval:** the student approved design revision 2 on 2026-11-17. Implementation (Issue #2) starts only when the student authorises it.

### V-2 — Issue #2: Simulation core, scenario system and project tooling (2026-11-17)
- **Environment:** Windows 11 Pro, Python 3.14.3 (venv), numpy 2.4.6, pytest 9.2.0, hypothesis 6.170.15, ruff 0.17.5, mypy 2.4.1 (full list in `requirements-lock.txt`).
- **Environment issue found:** with numpy 2.5.5, `import numpy.random` failed: *"DLL load failed while importing _philox: An Application Control policy has blocked this file."* This is a Windows security policy on this machine, not a code defect. numpy 2.4.6 loads normally and is pinned in the lock file. The package requirement stays `numpy>=2.0`. No security setting was changed.
- **Commands and results (actual output):**
  - `ruff check .` → All checks passed. `ruff format --check .` → 56 files already formatted.
  - `mypy` (strict, `src/robocoord`) → Success: no issues found in 28 source files.
  - `pytest --cov=robocoord` (fast suite) → **126 passed**, 3 deselected (e2e), 0 failed, 0 skipped, 3.54 s. Coverage (statements + branches) **92 % total**. Statements only: `core` ≈ 96 %, `sim` ≈ 94 %. Lowest modules: `sim/text_render.py` 77 % (Windows console code paths) and `sim/view.py` 87 %.
  - `pytest -m "slow or training or e2e"` → **3 passed** (CLI in a subprocess, cross-process byte-identical traces, error exit codes), 1.86 s.
  - Reports: `results/test-reports/issue-2.xml`, `issue-2-long.xml` (local, not committed).
- **Tests added:**
  - core: grid and MovingAI I/O round-trip; BFS vs Floyd–Warshall (property); rng streams.
  - world: exhaustive task-state transitions (25 pairs); motion models; obstacle move rule (property); arrival processes incl. a statistical rate check; map-event deferral.
  - scenario: 29 invalid-field cases (X-3); file and generator loading; generator connectivity (3 properties).
  - sim: conflict hand cases plus **600-case property test vs a naive oracle**.
  - integration: hand-computed episode metrics (X-6); counterfactual avoided/introduced/persisted sets with a stub planner (X-10 basis); invariants under random play on 40 generated scenarios (X-2); byte-identical traces for the same seed and different traces for a different seed (X-1); assignment-API state machine; CLI.
- **Failures during development and resolution:**
  1. The numpy DLL policy block (above).
  2. One hand-written test placed an obstacle inside a robot's current cell, a state the obstacle move rule makes impossible. The invariant checker correctly flagged it, and the test now checks that case at detection level only.
  3. The first demo script deadlocked: a random-walk obstacle pushed two scripted robots into a symmetric head-on wait. The scenario now uses a patrol obstacle in an unused column.
- **Demo result (scripted, `configs/scenarios/demo_delivery.toml`, seed 7):**
  - 4/4 tasks delivered, makespan 29 steps;
  - 1 robot–obstacle conflict proposed and prevented by the arbiter;
  - 0 blocked moves, 0 physical collisions;
  - map event: block at t = 15, unblock at t = 24.
- **Not yet verified:** the GitHub Actions matrix (Python 3.12/3.13 on Linux, 3.14 on Linux and Windows) runs only after the branch is pushed. Python 3.12/3.13 compatibility is therefore unverified until the student reports the CI result.
- **Known limitations:**
  - Without planners (Issue #3) the counterfactual "collisions avoided" metric is reported as n/a in CLI runs.
  - Scripted robots cannot resolve symmetric deadlocks.
  - The shield and path monitor are pipeline placeholders until Issues #3–#4.
- **Superseded by V-3:** the test counts and coverage above were taken before the final review; V-3 has the final numbers.

### V-3 — Issue #2: final verification and review fixes (2026-11-17)
- **Method:** source review of every module against the approved model, architecture and Issue #2 acceptance criteria, then re-execution of all gates, plus independent checks that do not reuse the code under test.
- **Environment:** Windows 11 Pro, Python 3.14.3, numpy 2.4.6, pytest 9.2.0, hypothesis 6.170.15, ruff 0.17.5, mypy 2.4.1. Only Python 3.14 is installed locally.
- **Gates (actual output):**
  - `ruff check .` → All checks passed. `ruff format --check .` → 57 files already formatted. `mypy` (strict) → no issues in 28 source files.
  - `pytest` (default, what CI runs) → **142 passed, 3 deselected**, 3.0 s.
  - `pytest -m e2e` → **3 passed** (the 3 deselected tests).
  - Complete suite (`-o addopts="-ra --strict-markers"`, fast + e2e) → **145 passed**, 0 failed, 0 skipped, 5.2 s. Report: `results/test-reports/issue-2-final.xml` (local).
- **Why 3 tests are deselected by default:** `pyproject.toml` sets `addopts = -m "not slow and not training and not e2e"` (testing doc §A.2). The three tests in `tests/e2e/test_cli_subprocess.py` are marked `e2e` because they start fresh interpreters. They must be run before an issue is closed (§A.5) and were: 3 passed. They are excluded from CI's fast job by design.
- **Coverage** (`--cov-branch`, whole suite): lines 1732/1828 = **94.7 %**; line+branch combined 93.2 %. By package (lines / branches): **core 96.0 % / 93.1 %**, **sim 95.6 % / 89.9 %**, world 96.9 % / 87.0 %, scenario 91.4 % / 83.7 %, control 94.5 % / 90.0 %, top-level 92.8 % / 88.5 %. Target (≥ 90 % lines in core and sim) met. Lowest modules: `scenario/loader.py` 85 % (error branches), `core/mapio.py` 86 %, `scenario/generators.py` 86 %, `sim/view.py` 87 %, `sim/text_render.py` 88 %. `__main__.py` shows 0 % because it only runs in the subprocess tests.
- **Independent checks (scratch scripts, not committed; actual results):**
  - Determinism: 10 repeated runs of each of 3 configurations → exactly 1 distinct trace digest each.
  - Seed sensitivity: `random_warehouse` with seeds 0–7 → 8 distinct traces. The scripted demo's step records are identical across seeds 7/8/9, as designed (patrol and bounce obstacles use no randomness; only the header's seed field differs).
  - Detector + arbiter vs the naive oracle: 30 000 random situations (separate from the 600-case Hypothesis test) → 0 mismatches, 0 physical violations.
  - Full engine with a controller that ignores the mask: 60 scenarios, 3 600 steps, 7 922 conflicts proposed (6 011 of them moves into walls) → 0 physical violations.
  - Trace audit (re-derives legality and 15 metrics from the raw JSONL only): demo and corridor_queue → every recomputed value equals the engine's; no jumps, wall entries, shared cells, swaps or obstacle overlaps.
- **Findings and fixes (all within Issue #2):**
  1. *Bug:* `ScriptedCoordinator` assigned tasks that were pending but unavailable (a map event had cut off the drop-off) and crashed with `EngineStateError`. Now waits for availability. Test added.
  2. *Gap vs acceptance criterion 4:* the model §9.1 metric "blocked-goal time" (needs no planner) was missing. Added `blocked_goal_robot_steps`, plus per-100-robot-step rates for blocked moves and for each conflict kind. Hand-computed test added.
  3. *Interface gap for the approved design:* coordinators had no access to the shared `DistanceOracle` (auction benefits, planner reachability) or the `planner` random stream (RRT\*). `AssignmentAPI` now exposes `oracle` and `streams`, and `Coordinator.reset` receives the API. Documented in architecture §5.3. Test added.
  4. *CLI defect:* the default animation emitted clear-screen escape codes into redirected output. Now only on a real ANSI terminal. Test added.
  5. *Ambiguity:* scenarios run without a coordinator report 0 deliveries. The CLI now says so explicitly. See the `random_warehouse` explanation below.
  6. *Scope gap:* only 2 example scenarios shipped (scope: 3–4). Added `corridor_queue.toml` and `rooms_dynamic.toml`. One test now loads, validates and runs every shipped example.
  7. *Test strengthening:* generators are verified to be connected without the pruning step (300 random sizes probed: 0 needed pruning); the no-task sandbox rule (runs to `max_steps`) is documented and tested.
- **`random_warehouse` delivering 0/N tasks is expected, not a defect.** That scenario has no `[script]`, so the CLI attaches `NullCoordinator`, which never assigns tasks. Robots stay in mode *idle* for the whole run (modes seen: only `I`; assignments made: 0), and pickup requires an assignment, so the random walkers crossed 6 of 10 pickup cells without picking anything up. The auction (Issue #4) fixes this by design.
- **Demonstration findings (honest):**
  - Dynamic obstacles do influence movement: the demo's single robot–obstacle conflict (t = 27) stops robot 1 for one step; without obstacles the makespan is 28 instead of 29.
  - The demo's map event is applied and visible but does not change any robot's behaviour (makespan 29 with or without it). Deferral and unavailability are demonstrated by `corridor_queue.toml` and covered by tests.
  - Scripted robots follow pre-computed routes around static walls. They do not avoid dynamic obstacles or each other on their own: the arbiter stops them and they retry. Avoidance by planning arrives in Issue #3.
- **Not verified / limitations:** the GitHub Actions matrix (Python 3.12 and 3.13 on Linux, 3.14 on Linux and Windows) has not run, so 3.12 and 3.13 compatibility is unverified. CI resolves current ruff/mypy versions, which may differ from the pinned local ones. Counterfactual "collisions avoided" is n/a until a planner exists. Scripted robots cannot resolve symmetric head-on deadlocks.

### V-4 — Issue #3: Online path planning, A\* and RRT\* with dynamic replanning (2026-11-18)
- **Scope:** `planning/` (constraints, procedure, A\*, geometry, `BruteForceIndex`, `StaticKDTree` + `LogKDTreeIndex`, RRT\*, path monitor, planning coordinator), the engine's optional `PlanReporting` hooks, plan adherence, `SuggestionFollower`, CLI `simulate --planner` and `experiment`, `experiments/` (spec, runner, records, stats, planning_runs, analysis), example scenario `planning_detour.toml`, experiment configs E1a, E1b, E1b-memory, E1c and E2.
- **Environment:** Windows 11 Pro, CPython 3.14.3, NumPy 2.4.6, pytest 9.2.0, Hypothesis 6.170.15, ruff 0.17.5, mypy 2.4.1. CPU: Intel 64 Family 6 Model 186, 12 logical CPUs. Only Python 3.14 is installed locally.
- **Gates (actual output):**
  - `ruff check .` → All checks passed. `ruff format --check .` → 89 files already formatted. `mypy` (strict) → no issues in 47 source files.
  - `pytest --junitxml=results/test-reports/issue-3.xml --cov=robocoord --cov-branch` (fast suite, what CI runs) → **218 passed, 3 deselected**, 16.4 s.
  - `pytest -m "slow or training or e2e" --junitxml=results/test-reports/issue-3-long.xml` → **3 passed** (the deselected e2e tests).
  - Complete suite (`-o addopts="-ra --strict-markers"`) → **221 passed**, 0 failed, 0 skipped, 17.7 s.
- **Coverage** (branch, complete suite): total lines 95 % (TOTAL 3 708 statements, 138 missed). By package (lines): **planning 98.2 %**, **core 96.4 %**, **sim 96.1 %**, experiments 97.0 %, world 96.9 %, control 93.7 %, top-level 91.9 %, scenario 91.4 %. The ≥ 90 % targets for core, sim and planning are met.
- **Acceptance-criterion evidence:**
  1. A\* oracle: 1 200 random instances (600 unit-cost vs BFS, 600 proximity-weighted vs an independent $O(V^2)$ Dijkstra); all equal, all paths valid (`tests/unit/planning/test_astar.py`).
  2. RRT\*:
     - Validity, monotone best cost and the exact tree-cost invariant after every iteration (60 Hypothesis queries, both indexes).
     - Determinism per seed; identical trees with both indexes.
     - k-d tree ≡ brute force on all generated insert/query sequences (200 Hypothesis cases, with ties and duplicates).
     - Slot and static-tree invariants; supercover vs an exact rational oracle; weighted cost vs numerical integration.
  3. X-11: 318/318 random queries gave identical `status` and `degraded` (268 ok, 27 ok + degraded, 23 unreachable).
  4. Both planners are selectable by name (`make_planner`, CLI `--planner`, experiment specs). Triggers T1–T6 fire at the exact specified steps and are attributed (`test_monitor.py`, `test_planning_integration.py`). X-1 is byte-identical for both planners on `planning_detour.toml`.
  5. E1 and E2 ran and are recorded in `05` §B.6, with counters and exponents compared to the named bounds. U: **does not hold** at the measured budgets ($k$, $k'$ linear in $n$). R: consistent (k-d nearest-neighbour work exponent ≈ 0.1 as first reported; **corrected in V-5** to 0.32–0.35 once every examined node is counted, which still matches the expected $O(\log^2 n)$).
- **Experiments (actual runs; raw data in `results/experiments/`, local and git-ignored; commands: `python -m robocoord experiment --config configs/experiments/<name>.toml`, then `python -m robocoord.experiments.analysis results/experiments/<name>`):**
  - E1b timed: 480 runs, 1 worker, 461 s → 440 ok, 40 budget_exhausted, 0 timeouts, 0 errors. E1b memory: 80 runs → 72 ok, 8 budget_exhausted. **Default index set to `brute`** from these results.
  - E1a: 11 200 runs, 10 workers → 8 665 ok, 2 535 budget_exhausted (RRT\* only), 0 timeouts, 0 errors.
  - E1c: 20 runs → 20 ok.
  - E2: 640 episodes, 10 workers, 151 s → 640 done, 0 timeouts, 0 errors.
- **Demonstration** (`python -m robocoord simulate --scenario configs/scenarios/planning_detour.toml --planner astar|rrtstar --no-animate`): both deliver 2/2 tasks, with 0 physical collisions and plan adherence 1.00.
  - A\*: makespan 73, 16 calls (T1 4, T2 7, T4 1, T5 4), 4 `unreachable` while the drop-off cell is blocked.
  - RRT\*: makespan 49, 18 calls (T1 4, T2 8, T4 2, T5 4), 4 `unreachable`.
  - The shorter RRT\* makespan comes from its different detour around the crossing obstacle in this single scenario; it is not a general result (see E2).
- **Findings and fixes during the issue:**
  1. *Gap found by the demo:* T2 skipped the goal cell entirely, so a map event on the goal was never noticed and the `unreachable` hold/release policy (model §5.3) could not trigger. Fixed: the goal is checked against $S(t)$. Clarification added to model §5.4 and `04` §5.2; covered by X-5 tests.
  2. *Last leg not counted:* the final delivery leg was not closed because the episode ends before the next monitor update. Fixed with the `finish` hook.
  3. *Conservative corner tolerance:* a Hypothesis case passed within ~1e-219 of a lattice corner; the implementation adds the side cell (safe), the exact oracle does not. The test now checks "superset of the exact set, extra cells within 1e-7", as documented.
  4. *E1b procedure:* the first E1b attempt also ran a second, untimed pass under `tracemalloc` for memory, which made it about 10× slower. It was stopped and its partial output discarded. Timing and memory were then measured separately (`e1b_neighbor_index`, `e1b_memory`); no timing was taken under `tracemalloc`.
  5. *Steer step:* $\eta$ was unspecified. A pilot on micro-benchmark seeds 39000–39009 chose $\eta = 2$ (`04` §3 notes).
- **Known limitations (honest):**
  - The plan follower has no right-of-way rule. Robot–robot contention for a free cell, a robot waiting at a goal occupied by a patrol obstacle that in turn waits for the robot's cell, and an A\* replanning livelock next to an oscillating obstacle all leave E2 episodes incomplete (examined in `05` §B.6). These are controller-level issues for Issues #4–#6. T4 is specified for occupied cells only.
  - RRT\* succeeds within budget far less often than A\* on large or cluttered maps (G8 not claimed). The conditional complexity rows of `04` §3.6 do not apply at online budgets because U fails.
  - Wall times are indicative (mixed core types; E1a and E2 ran in parallel). Counters are the primary complexity evidence.
  - The Wilcoxon p-value is not yet implemented (SciPy arrives in Issue #4); paired bootstrap CIs and rank-biserial are reported.
  - GitHub Actions has not run for this branch; Python 3.12/3.13 remain unverified until it does.
  - No Git commands were executed. One shell command accidentally contained `git diff --stat`; the permission system blocked it before it ran.

### V-5 — Issue #3 review: k-d tree work counters, demo trace analysis (2026-11-18)
- **Requested by the student before committing Issue #3:**
  1. verify the k-d tree instrumentation;
  2. explain the 12 blocked-goal robot-steps and the 4 `unreachable` calls in both planning demos;
  3. explain why RRT\* makes two more planner calls than A\*;
  4. add regression tests for any real defect.
- **1. Instrumentation: an under-measurement, now corrected.** The algorithms were not affected.
  - `nn_visited` counted only leaf points whose distance was evaluated, not the internal or pruned nodes a nearest query examines.
  - `range_nodes` counted only nodes whose box intersects the query square, not examined-then-pruned nodes.
  - `rebuild_points` (points placed into newly built static trees, inserted point included) was summarised per *iteration* and described as re-insertion work.
  - Fix: the existing counters keep their meaning with precise docstrings. Added `nn_nodes`, `range_nodes_tested`, `rebuild_work` (Σ subtree sizes of all built nodes) in `kdtree.py` and `neighbors.py`, with matching `PlanStats` fields and RRT\* trace columns. The E1b analysis now reports rebuild quantities per insertion and picks the summary by the experiment name in `spec.json`.
  - Regression tests (`tests/unit/planning/test_neighbors.py`):
    - `rebuild_points` equals $\sum_{t=1}^{n} 2^{\mathrm{ctz}(t)}$ exactly; `rebuild_work` equals the sum of each built tree's Σ subtree sizes, with $m \le$ work $\le m(\text{depth}+1)$.
    - An all-covering radius examines and expands every node; a distant radius examines exactly one root per slot and expands none; examined ≤ slots + 2·expanded.
    - Nearest examines ≥ one node per slot, including the internal root of a multi-leaf tree; a single-leaf tree examines exactly 1 node.
    - Brute-force counters.
  - `test_rrtstar.py`: trace sums equal the totals for the new counters.
- **E1b re-run** into `results/experiments/e1b_neighbor_index_r2/` (same config and seeds, 1 worker): 480 runs → 440 ok, 40 budget_exhausted, 0 timeouts, 0 errors, 7.8 min.
  - The original `results/experiments/e1b_neighbor_index/records.jsonl` is unchanged (MD5 checked before and after).
  - All 9 120 counter values present in both runs are identical, as are every status and path length.
  - **Changed conclusions** (`05` §B.6 E1b, `04` §3 notes): k-d nearest-neighbour nodes examined grow with exponent 0.32–0.35, not the 0.10–0.13 of evaluated points. This still matches $O(\log^2 n)$ under R (local exponent of $\log^2 n$ over $n \in [64, 10^4]$ ≈ 0.32), and is far below $O(n)$.
  - Range nodes examined: 0.51 / 0.76 (open / d20), within $O(\sqrt n + k')$.
  - Rebuild work per insertion: exponent 0.17–0.19 (13–37 points), within amortised $O(\log^2 n)$. The earlier d20 rebuild exponent 0.30 was an artefact of the per-iteration denominator; per insertion it is 0.08.
  - **Unchanged:** U fails; total-time exponents (1.51–1.83); brute force faster at every budget (1.2–2.1× in median time across both runs); default index `brute`.
- **2. Blocked-goal time and `unreachable` calls in `planning_detour.toml`: expected, identical for both planners.**
  - Robot 1 picks up task 1 at t = 4. The scenario's map events block its drop-off (2, 1) at t = 8 and unblock it at t = 20.
  - Blocked-goal robot-steps count steps 8–19 = **12** (robot 1 holds a picked task whose goal is in $S(t)$).
  - The monitor's goal check fires T2 at t = 8 → `unreachable`. The hold policy keeps robot 1 at (12, 1) and retries every $T_{\text{cd}} = 3$: T5 at t = 11, 14, 17 → `unreachable`; T5 at t = 20 → `ok`. Total: **4** `unreachable` calls.
  - Both runs are identical up to t = 11 and these numbers depend only on the event times.
- **3. RRT\* makes 18 calls vs 16 for A\*** (T2 8 vs 7, T4 2 vs 1; T1 4 and T5 4 in both). Traced call by call:
  - Every dynamic T2 in both runs is caused by the bouncing obstacle in column 7, and **no trigger cell was blocked when the previous plan was made**. So no plan was invalid at creation.
  - RRT\*'s polylines cut through the central gap cells (7, 2)/(7, 1) on the obstacle's track. This caused back-to-back T2s: robot 0 at t = 13, 14 and robot 1 at t = 22, 23.
  - At t = 24–26 the two RRT\* robots met head-on in the bottom corridor: 3 swap conflicts (RRs), then a stall of $T_{\text{stall}} = 4$ steps, so T4 for both at t = 27 and a detour.
  - A\* had one stall (vertex conflict, T4 at t = 59). It also had three extra T2s for robot 1 (t = 30, 36, 42) as it switched corridors around the obstacle, which is also why its makespan is longer (73 vs 49).
  - Path-dependent and expected under the reactive, spatial-only planning model (§5.1); not a defect.
- **4.** The only defect found was the instrumentation gap in point 1 (measurement only). Regression tests were added for it. No behavioural bug was found.
- **Gates after the review (actual output):**
  - `ruff check .` → All checks passed. `ruff format --check .` → 89 files already formatted. `mypy` → no issues in 47 source files.
  - Fast suite `pytest --junitxml=results/test-reports/issue-3-review.xml --cov=robocoord --cov-branch` → **221 passed, 3 deselected**. Long suite → **3 passed**. Complete suite → **224 passed**.
  - Coverage: total lines 95 %; `kdtree.py` and `neighbors.py` 100 %.
  - The fast suite took 55–61 s in this session (16 s in V-4). The three new tests account for ≈ 7 s; unchanged tests were also 2–3× slower than in V-4, which points to machine load or power state. It remains under the 2-minute target.

### V-6 — Issue #3 final-review corrections and reference verification (2026-11-18)
- **Scope:** the corrections requested after the independent final review of Issue #3. Required: 1 (RRT\* optimality claim) and 2 (close the V-1 reference items). Recommended: 3 (E1a metrics) and 4 (E2 conflicts). Optional: 5 (loops in RRT\* paths), 6 (fixture re-offer), 7 (polylog fits), 8 (missing tests). The approved architecture and algorithms are unchanged. The RRT\* radius code is unchanged and has no new option.
- **1. RRT\* asymptotic-optimality claim: corrected (was wrong).**
  - The documents said Solovey et al. (2020) derived "a corrected, larger constant" and that asymptotic optimality was claimed "under that corrected condition". This was false.
  - Verified against the paper's own text (arXiv:1909.09688v2, abstract and HTML body, sections III–IV, Theorem 1, Eq. 2–3, Algorithm 2; authors Solovey, Janson, Schmerling, Frazzoli, Pavone; arXiv comment "To appear in ICRA2020"):
    - The original Karaman–Frazzoli radius is $\gamma^{KF}(\log n/n)^{1/d}$, their Theorem 38.
    - Solovey et al. identify a logical gap in its optimality proof.
    - They prove asymptotic optimality for $r(n) = \gamma(\log n/n)^{1/(d+1)}$, i.e. the **exponent** is reduced from $1/d$ to $1/(d+1)$, with $\gamma \ge (2+\theta)\big(\frac{(1+\varepsilon/4)c^\*}{(d+1)\theta(1-\mu)}\frac{|F|}{\zeta_d}\big)^{1/(d+1)}$, $\theta \in (0, 1/4)$, $\mu, \varepsilon \in (0, 1)$. The conclusion is $\Pr[c \le (1+\varepsilon)c^\*] \to 1$.
    - Their algorithm uses $\min\{r(|V|), \eta\}$ with a fixed $\eta > 0$.
    - The main text does not say the $1/d$ radius is proven *not* optimal. The appendix with a counterexample (arXiv v2 only) was not read.
  - The implementation uses exponent $1/d = 1/2$. It therefore does not satisfy the corrected condition for any $\gamma_f$.
  - **G7 is now "Not claimed for the implemented radius"** in model §12 and §5.5, `04` §3.1/3.4/3.5/3.6 notes, the `rrtstar.py` module docstring, the `gamma_factor` docstring, `gamma_star`, the `gamma_factor` error message and the convergence-test docstring.
  - The E1c measurements are unchanged and are now described as finite-budget empirical convergence.
- **2. Reference items from V-1 open item 1: closed with the verification status stated exactly.**
  - *Solovey et al. (2020):* **verified** from the paper's own text (above).
  - *k-d tree orthogonal range-query bound $O(\sqrt n + k)$ in 2-D (de Berg, Cheong, van Kreveld & Overmars, *Computational Geometry*, 3rd ed., Ch. 5; Lee & Wong, *Acta Informatica* 9:23–29, 1977, DOI 10.1007/BF00263763):* **not verified against the originals.**
    - The textbook was not accessible. The Lee & Wong article is behind a login, its zbMATH record (0349.68016) returned 403, and the MaRDI record has metadata only (it lists "K. Appert" before Lee and Wong; not resolved).
    - A search-engine summary of an IBM research record states $O(k\cdot N^{1-1/k})$ for region queries without an output term, unconfirmed.
    - Several university lecture notes state $O(\sqrt n + k)$ query, $O(n)$ storage and $O(n\log n)$ construction for 2-D kd-trees, citing the recurrence $Q(n) = 2 + 2Q(n/4)$. These are secondary sources.
    - The lemma number "5.5" previously cited in `04` §3.6 was **removed**, because it could not be checked.
    - Status: a standard bound supported by secondary sources only; the original statement and numbering are unverified. `04` §3.6 now says so.
  - *Friedman, Bentley & Finkel, ACM TOMS 3(3):209–226, 1977, DOI 10.1145/355744.355745:* bibliographic data **verified** (UKY record). Content **not verified**:
    - The available scan's abstract and algorithm pages are image-only and could not be read; ACM DL and zbMATH returned 403.
    - A search-engine summary of the abstract says the number of records examined is independent of file size and descent time is proportional to $\log N$. Their tree construction (discriminator choice), probabilistic assumptions, and whether their analysis covers our alternating-axis trees were **not verified**.
    - `04` §3.6 now states R as a modelling assumption "in the spirit of" FBF, not as a cited theorem about this tree.
  - Open item V-1.1 is closed for Issue #3 with these statuses. The Bertsekas–Eckstein item belongs to Issue #4.
- **3. E1a interpretation (`05` §B.6 E1a, `04` §3 notes, results register).** The two metrics are now defined separately:
  - "steps/BFS" is the executed 4-connected path.
  - "length/LB" is the reference curve: RRT\*'s continuous polyline, or A\*'s lattice path.
  - The text states that a shorter polyline gives **no** travel-time advantage in this simulator, and that RRT\*'s executed path is never shorter than A\*'s.
- **4. E2 conflict reporting.**
  - `summarize_e2` now reports mean / median / share of episodes with any conflict per cell, and lists every episode with ≥ 50 conflicts per 100 robot-steps.
  - `05` §B.6 E2 adds a per-(planner, team) table and names the two outliers of the RRT\*, 1-robot, $K = 4$ cell: seeds 20006 and 20017. Both are robot–obstacle deadlocks at an occupied goal, inspected step by step. Without them the cell mean is 0.13–0.16 instead of 8.84–8.86 (median 0).
- **5. Loop removal (`geometry.remove_loops`, used by `RRTStarPlanner.plan`).**
  - When a cell is revisited, the cells between the two visits are dropped. The result keeps the endpoints, uses only already-checked cells, stays 4-connected, is simple, and its lattice cost cannot increase.
  - Tests: example cases, a Hypothesis property test (sub-sequence, simple, 4-connected), and a regression test on a real looping query (d20, 16×16, map 0, pair 6: 18 → 16 steps). The RRT\* property test now asserts simple paths.
  - **Measured effect** (re-runs into new directories; original records untouched):
    - *E1a* (`e1a_planners_static_r3`): 0 outcome changes; A\* paths and RRT\* polyline lengths identical. 18.0–24.7 % of successful RRT\* paths were shortened by 2.9–3.3 steps on average (max 14), none lengthened. Selected mean steps/BFS changed by ≤ 0.05; `05` E1a now uses the re-run for this column.
    - *E2* (`e2_replanning_r2`): A\* episodes identical. RRT\* completion unchanged with 1 robot and 0.780 → 0.783 with 4 robots. Paired A\*−RRT\* CIs still contain 0.
    - *E1b/E1c:* unaffected (same tree, polyline and cost).
    - **No conclusion changed.** The `planning_detour.toml` demo output is unchanged (A\* makespan 73, 16 calls; RRT\* 49, 18 calls).
- **6. Fixture re-offer after a release (`PlanningCoordinator`, Issue #3 fixture logic only).**
  - A released task is re-offered to the same robot only after a map event (grid version) or after the robot has moved, and only while the task is available. Previously it was re-offered every $T_{\text{cd}}$ steps.
  - Review probe (robot cut off from an available pickup, 40 steps): 14 releases and 14 `unreachable` T1 calls before; 1 and 1 after.
  - Regression test `test_release_is_not_reoffered_until_something_changes`: one release, re-offer exactly at the map event at $t = 12$, then delivery.
  - The coordinator docstring and `04` §5.2 notes keep the distinction from the Issue #4 auction explicit.
- **7. Polylog fits** (`stats.polylog_fit`, residual sums in `PowerFit.rss`, table in `summarize_e1b`, `05` E1b, `04` §3 notes).
  - k-d NN nodes examined: $(\ln n)^{2.14}$ [2.09, 2.20] (open), RSS 1.701 vs 3.589 for the power law; $(\ln n)^{2.29}$ [2.25, 2.32] (d20), RSS 0.421 vs 1.463.
  - Stated as a description over $n \in [64, 10^4]$, not a proof of an asymptotic bound. Unit test with exact $(\ln n)^2$ data.
- **8. Tests added:**
  - T5 retries after `budget_exhausted` (RRT\* with a zero budget; retries at $t = 3, 6, 9$).
  - Degraded-plan/stall interaction: with $T_{\text{cd}} = 3 < T_{\text{stall}} = 4$, T6 at 3, 6, 9 and no T4; with $T_{\text{cd}} = 6$, T4 at 4. Documented as `04` §5.2 note 5.
  - E2 episode timeout recorded as `timeout` with partial metrics.
  - The fixture re-offer and loop-removal tests above.
- **Also fixed:** control characters in `docs/04-algorithms.md`. An earlier edit script had turned `\text` into a tab in 5 places and `\varnothing` into a vertical tab in 1, corrupting $T_{\text{cd}}$, $T_{\text{stall}}$ and $B_i = \varnothing$. A scan of docs, sources, tests and configs now finds none.
- **Gates (actual output):**
  - `ruff check .` → All checks passed. `ruff format --check .` → 89 files already formatted. `mypy` → no issues in 47 source files.
  - Fast suite (`--junitxml=results/test-reports/issue-3-fixes.xml`) → **229 passed, 3 deselected**, 15.1 s.
  - `pytest -m e2e` → **3 passed**. Complete suite with coverage → **232 passed**.
  - Line coverage 95 % total: planning 98.2 %, core 96.4 %, sim 96.2 %, experiments 96.1 %.
- **Data integrity:** MD5 of all six pre-existing `records.jsonl` files (e1a, e1b_memory, e1b, e1b_r2, e1c, e2) verified unchanged after all work. New data: `results/experiments/e1a_planners_static_r3/` and `results/experiments/e2_replanning_r2/`. Derived `summary.md` files were regenerated for `e2_replanning` (new conflict columns), `e1b_neighbor_index_r2` (polylog table) and the two new directories.
- **Left open:** primary-source verification of the de Berg / Lee & Wong statement and of the FBF content (sources not accessible from this environment; stated as unverified above).

### V-7 — Issue #4: environment and stage 1, benefit construction (2026-11-18)
- **Branch:** `feature/task-allocation` at `b8e5fb1`, equal to `develop` and `origin/develop` (Issue #3 merged); verified from `.git` metadata only, no Git commands.
- **Environment changes (approved by the student):**
  - *Hypothesis pinned to 6.155.7* in `pyproject.toml` (`dev` extra, exact pin) and `requirements-lock.txt`.
    - **Why:** 6.170.15 is a compiled build (maturin wheel `cp314-win_amd64`) whose `hypothesis._native` module is blocked by Windows Application Control on the development machine. It imports `_native` with no pure-Python fallback, so `pytest` could not even load `conftest.py`.
    - **How the version was found:** a binary search over PyPI metadata shows 6.155.7 is the newest release with a pure-Python wheel (`hypothesis-6.155.7-py3-none-any.whl`). Every release from 6.156.1 on is compiled per platform, and 6.156.0 is not in the index.
    - **Compatibility:** `requires_python >= 3.10`, 3.14 classifier; only runtime dependency `sortedcontainers` (already pinned).
    - **Verified locally:** in a scratchpad install and then in `.venv`, complete suite 232 passed. `--hypothesis-show-statistics`: all 22 property tests ran 4 185 passing examples, 0 failing. No property test was disabled and no security exception was requested.
  - *SciPy 1.18.1* added to the `dev` extra and the lock file, as a **test and experiment oracle only** (`scipy.optimize.linear_sum_assignment`, `scipy.stats`); never the allocator.
    - Installed into `.venv` only (37.4 MB wheel). NumPy stayed at 2.4.6.
    - It loads despite Application Control. `linear_sum_assignment(maximize=True)` matched brute force on 300 random instances.
    - PyPI provides cp312, cp313 and cp314 wheels for manylinux x86_64 and win_amd64, which covers the CI matrix.
  - *CI resolution:* `pip install -e ".[dev]" --dry-run --report` (what CI runs) resolves Hypothesis 6.155.7 and SciPy 1.18.1, the same as the lock file. **Not yet verified:** an actual CI run with the new pins.
  - *Pre-existing difference, documented rather than changed:* CI resolves NumPy 2.5.5 (`numpy>=2.0`), while the lock file pins 2.4.6 (Issue #2 Application Control pin). Explained in `03-architecture.md` §3.3 and in the lock-file header; recorded experiments use the lock file and store their NumPy version in `env.json`.
- **Stage 1 — benefits** (`src/robocoord/allocation/{__init__,benefits}.py`, `tests/unit/allocation/{__init__,test_benefits}.py`): implementation notes in `04` §4.1. The only deviation from the model is the formulation of $M$ on scaled integer components, a robustness refinement that is exact for every $\kappa$ and $k$, documented there. Tests: hand-computed instance; infeasible pairs and padding; 300 brute-force instances for maximum cardinality, optimality among maximum-cardinality matchings and padding equivalence; 300 instances for the rounding bound; 60 large instances ($k \le 120$, including $\kappa = 0$ and $h = 0$) for the offset margin; validation and overflow guard.
- **Gates (actual output):** `ruff check .` passed; `ruff format --check .` 93 files formatted; `mypy` no issues in 49 source files. Fast suite **236 passed, 3 deselected**; e2e **3 passed**; complete suite **239 passed**. Coverage: `allocation/benefits.py` 99 %, total 95 %.
- **Stage 2 — auction** (`src/robocoord/allocation/{base,auction}.py`, `tests/unit/allocation/test_auction.py`): implementation notes in `04` §4.1.
  - Exact int64 auction. ε-scaling uses a $(k+1)$ benefit scale, so integer ε = 1 is $\varepsilon = 1/(k+1) < 1/k$ (exact optimum). Fixed ε gives $V \ge \mathrm{OPT} - k\varepsilon$ and at most $k(\lfloor C/\varepsilon\rfloor + 1) + 1$ bids, derived in `04`.
  - Tests against SciPy's Hungarian solver: 200 square matrices ($k \le 60$) for exact optimality, final ε < 1/k and ε-CS; 200 rectangular benefit problems for integer optimality, maximum cardinality and the $q/s$ real-value bound; 200 matrices × 5 values of ε for the additive and bid bounds; a non-vacuous suboptimal fixed-ε case; edge cases, determinism, validation, caps.
  - **Defect found by the tests and fixed:** the time and bid caps were checked every 256 bids *per phase*, so an ε-scaling solve with short phases never checked them. Now counted cumulatively and also checked at each phase boundary.
  - **Finding:** two integer-optimal matchings can differ in original units by up to $q/s$ (observed 92.0 vs 92.1). Tests compare integer totals exactly and real values within that bound.
  - **Gates (actual output):** `ruff check .` passed; `ruff format --check .` 96 files formatted; `mypy` no issues in 51 source files. Fast suite **243 passed, 3 deselected**; e2e **3 passed**. Coverage: `allocation/auction.py` 99 % (only the `k = 0` return of `epsilon_cs_violation` is not covered), `allocation` 99 %, total 95 %.
  - **Not yet verified:** a CI run with the new pins (needs a push by the student).
- **Stage 3 — sequential auction** (`src/robocoord/allocation/sequential.py`, `tests/unit/allocation/test_sequential.py`): implementation notes in `04` §4.2.
  - Greedy rule on the padded integer matrix, implemented as one sort on $(-A_{ij}, i, j)$. Tie rule documented: lowest task index within a bid, lowest robot index among equal bids.
  - **Oracles:** a literal round-by-round simulation written from the `04` §4.2 rule; SciPy's Hungarian solver; full enumeration. A scratchpad mutation check confirmed the literal oracle detects a flipped tie rule (99/200 and 102/200 instances differ).
  - **Results:** same pairs as the literal rule on 200 matrices; $2V \ge \mathrm{OPT}$ on 200 matrices and 200 benefit problems; maximality; optimal on additive and single-robot instances; constructed counter-examples (tight ½ ratio; 3 vs 4; corridor cost 9 vs 7).
  - **Findings:**
    - The ½ guarantee is for the integer objective including the offset. In original units it does not hold: on the κ = 4 corridor, greedy −1 vs optimum +1.
    - On benefit problems the offset gives a derived integer ratio $V/\mathrm{OPT} \ge (k-1)/(k+1)$, also tested on the 200 benefit problems. It mostly measures $M$, so E3 will report the gap in original units.
    - On benefit problems with grid distances greedy always reaches maximum cardinality (component-complete feasibility; proof in `04` §4.2). This refines the §4.2 sentence that greedy reaches maximum cardinality "only if greedy happens to", which remains true for general matrices.
  - **Gates (actual output):** `ruff check .` passed; `ruff format --check .` 98 files formatted; `mypy` no issues in 52 source files. Fast suite **251 passed, 3 deselected**; e2e **3 passed**. Coverage: `allocation/sequential.py` 100 %, total 95 %.
  - **Not in this stage:** allocation triggers and policy (stage 4), so the second approved commit message ("…and allocation triggers") should wait until stage 4.
- **Stage 4 — allocation policy and coordinator** (`src/robocoord/allocation/policy.py`, `src/robocoord/planning/coordinator.py`, `tests/unit/allocation/{test_priority,test_policy}.py`, `tests/integration/test_allocation_integration.py`): implementation notes in `04` §4.3–4.4. `03` §5.5 updated.
  - **Policy:** triggers released, delivered, idle, unreachable (carried to the next step), map_event and retry; at most one auction per step; eligibility per model §8; application unassigns before it assigns; pre-emption only through the auction; a new goal leads to T1 in the same step.
  - **Refactor:** the fixture `PlanningCoordinator` keeps its interface and behaviour (shared base class). The existing planning, integration and e2e tests pass unchanged (107 + 3 before the new tests were added).
  - **Refinement — keep-current tie-break (`prefer_current`):** model §8 requires that a robot keep its task at a gain of exactly $h$. A scratchpad check showed both allocators switching at gain $= h$ whenever the other task was listed first. The exact lexicographic matrix $(k+1)A + E$ fixes this (proof in the code) without changing the optimum of $A$. The hysteresis test now runs both task orders.
  - **Documentation requested by the student:** `04` §4.2 now states that the $(k-1)/(k+1)$ ratio holds for the offset-inclusive integer objective, not the original unshifted benefits, with its proof and assumptions (i)–(iv). It also states the connected-component assumption (CC), why it holds for `build_problem` with `DistanceOracle`, and when it would fail.
  - **Finding (aging):** in a constructed single-robot stream, aging moved the low task's pickup from $t = 126$ to $t = 18$ when no backlog forms. With a backlog of level-3 tasks, the low task won an auction at $t = 42$ but was pre-empted twice by aged higher-level tasks and picked at $t = 135$, the same as without aging. This is model §4 P3 / "Not claimed (i)" observed in simulation. Both are kept as tests; neither is a guarantee.
  - **Observation:** with the allocation coordinator, the `map_event` auction normally removes infeasible pairs before the monitor runs (`releases = 0` in the map-event test). The `unreachable` release path is reached only when that solve is capped. A test with an allocator capped at the map-event step covers it: one release, then an auction triggered by `unreachable` and `retry`.
  - **Gates (actual output):** `ruff check .` passed; `ruff format --check .` 102 files formatted; `mypy` no issues in 53 source files. Fast suite **309 passed, 3 deselected**; e2e **3 passed**. Coverage: `allocation/policy.py` 100 %, `allocation/sequential.py` 100 %, `planning/coordinator.py` 97 % (uncovered: the two abstract hooks, the default no-op `_on_release` of the base class, and the fixture's length check), total 95 %.
  - **Not yet verified:** a CI run with the new pins (needs a push by the student); the CLI `--allocator` option (stage 6).
- **Stage 5A — baseline right-of-way controller** (`src/robocoord/control/baseline.py`; `planning/constraints.py` type-only change; `tests/unit/control/{__init__,test_baseline}.py`; `tests/integration/test_baseline_integration.py`): implementation notes in `04` §5.3, `03` §5.6 updated. No deadlock detour, reference follower, shield or X-10.
  - **Rule:** the `04` §5.3 pseudocode. Right-of-way goes to the largest (aged task weight π̃, −id) among the robots claiming a cell; idle robots are lowest. $\hat Z_i$ comes from the shared `sense`. Decision reasons are recorded per robot and step.
  - **Collision property (proof in `04`):** with every robot on the baseline, no RR, RO-swap or invalid move is proposed; with constant-velocity obstacles and $r_s \ge 2$, no conflict at all. Property-tested against the simulator's own `detect_conflicts` and `resolve_obstacle_moves` (400 + 400 examples), with a non-vacuity check.
  - **Measured on the 5 demo scenarios × {A\*, RRT\*} × {auction, sequential} (20 runs, exploration script in the scratchpad, then asserted in the integration tests):**

    | | baseline | plain follower |
    |---|---|---|
    | RR conflicts (vertex + swap), total over 20 runs | **0** | 0 – 126 per run (17 of 20 runs > 0) |
    | RO vertex conflicts | 1–2 in 4 runs | 1–4 in 4 runs |
    | Runs where it delivered more / fewer tasks than the other | more in 8, fewer in 4, equal in 8 | |

    - Examples: `demo_delivery` 4/4 with 0 conflicts (follower 1/4, 80–121 RR conflicts); `random_warehouse` A\* 10/10 (follower 7/10, 48 RRv).
    - Fewer for the baseline:
      - `corridor_queue` with the sequential allocator, both planners (1/3 vs 3/3): conservative following lets a timed wall split the convoy.
      - `planning_detour` A\*/auction (1/2 vs 2/2): waiting plus repeated T2 detours around a shuttling obstacle; the follower relied on 12 conflicts cancelled by the arbiter.
      - `rooms_dynamic` RRT\*/auction (5/9 vs 6/9).
  - **Finding (head-on, for stage 5B):** two robots carrying tasks to opposite ends of a corridor never pass, in a single lane *and* in two lanes. T4 fires for both robots at the same step, and the symmetric replans make them meet again. The expected test in `04` §5.3, "head-on corridor case resolved via T4", is **not met**. T4 resolved an asymmetric encounter in `planning_detour` (only one robot's T4 fired). Recorded in a test and listed as limitation 1; not changed in this stage.
  - **Interpretation recorded:** π̃ uses the age $t - \rho_j$ also after pickup (the engine's `Task.age`), with the allocation's α.
  - **Gates (actual output):** `ruff check .` passed; `ruff format --check .` 106 files formatted; `mypy` no issues in 54 source files. Fast suite **361 passed, 3 deselected**; e2e **3 passed**. Coverage: `control/baseline.py` 100 %, `allocation/policy.py` 100 %, total 95 %.
  - **Not yet verified:** a CI run with the new pins; the controller statistics in `EpisodeMetrics` and the CLI (stage 6).

### V-8 — Issue #4: full-scope completion (stages 5B, 6, 7, 8) (2026-11-18)
- **Authorization:** the student's final authorization restored the full `07` scope (reference follower, shield, X-10), approved the stage 5B deadlock-detour design, and required E3, the preliminary E5 and NFR-PERF-1. No Git operation was run by the assistant.
- **Regression method:** before any stage 5B change, SHA-256 hashes of complete traces were taken for 46 configurations: 5 demo scenarios × planners × {fixture, auction, sequential} × {follow, baseline}.
  - After stage 5B: **0 of 46 differ** (resolver off).
  - After stage 6: 0 of 46 differ once the new per-step `suggested` field (X-10) is removed. It is the only trace change for existing configurations.
  - The final run confirms the same.
- **Stage 5B — deadlock detour** (`planning/deadlock.py`; `planning/monitor.py` T7 and optional `RobotInput` fields; `planning/coordinator.py` hooks; `allocation/benefits.robot_priorities`): design and proof in `04` §5.5.
  - Safety proof re-checked against the stage 5A code: it holds for arbitrary suggestions, and the resolver changes only goals.
  - **Three design corrections found during implementation**, each with documented consequences: release horizon instead of the whole-path test; the attempt bound counts starts; static vs dynamic `no_passing_place`. Plus the exclusion of detour plans from the task-release policy, and T7 listed only when the resolver is enabled (trace stability).
  - **Bug found by self-review and fixed before testing:** cycles still persisting after an abort or a map change were never handled again (detection used `count == detect_steps`).
  - Results:
    - two-lane head-on resolved for both planners × both allocators × {unequal, equal} priority;
    - single lane reported `no_passing_place`;
    - a 4-robot rotation resolved for 3 priority patterns;
    - a map event on the passing cell gives an abort, then resolution;
    - an obstacle delays a detour, which still completes;
    - 0 RR / ROs / INV with the resolver on in 20 demo configurations.
  - Demo deliveries: 89 with the resolver vs 89 without (gains and losses listed in `04` §5.5).
  - One Issue #3 test assertion updated: the trigger table now has T7; the base triggers are unchanged.
- **Stage 6 — reference follower, shield, X-10** (`control/reference.py`, `control/shield.py`, `sim/engine.py` step 5 and `SafetyLayer`, `sim/metrics.py` shield counters, trace fields `suggested` / `shield` / `arb_actions`):
  - The reference follower is action-identical to `SuggestionFollower` (300 random worlds).
  - X-10 identities hold in 40 configurations (5 scenarios × 2 planners × 2 allocators × shield on/off).
  - The shield only replaces moves by `stay` and is never at fault (400 worlds). It removes RO conflicts under constant velocity (400 worlds); a counter-example exists with turning obstacles.
  - The shield never intervenes for the baseline (20 configurations).
  - Each X-10 category is demonstrated on a constructed episode.
- **Stage 7 — CLI and demos** (`cli.py`; `configs/scenarios/{headon_two_lane,headon_single_lane,preemption,shield_corridor}.toml`):
  - 144 runs (9 scenarios × 16 combinations) exit 0 with 0 physical collisions.
  - The baseline delivers every task in `demo_delivery`, `random_warehouse`, `headon_two_lane` and `preemption` in all 8 of its combinations.
  - **A wrong demo claim was corrected:** the pre-empted task in `preemption` is re-auctioned to robot 1 at t = 6, not to robot 0.
  - `shield_corridor` delivers nothing for any controller (the obstacle pins itself in the single lane). It is documented as a shield demo only.
- **Stage 8 — experiments** (`experiments/{allocation_runs,allocation_analysis,perf}.py`, `configs/experiments/{e3a_assignment,e3b_priority,e5_prelim}.toml`):
  - E3a: 1 120 solves.
  - E3b: 120 episodes. λ = 0.16 was chosen on validation seeds 10000–10004 before the test run.
  - Preliminary E5: 600 baseline episodes.
  - NFR-PERF-1: median 0.56 ms, p99 18.6 ms, max 36.3 ms (target missed at the maximum; cause BFS-cache rebuilds after map events).
  - Results in `05` §B.6.
  - **Overstatements caught while writing them up and corrected:**
    - the E3b verdict column first used the CI alone (now CI and Holm);
    - the first NFR-PERF-1 harness included idle tail steps (now natural episodes plus a busy-step statistic);
    - "3–10× slower at every k" was replaced by the measured 7–11× at k = 400 and up to ≈ 70× at k ≤ 20.
- **X-6 (task part)** was added as a hand-computed multi-level test: $F_w$ = 8.4, flow times 6 / 18, waits 5 / 17.
- **Final gates (actual output):**
  - `ruff check .` passed; `ruff format --check .` 119 files formatted; `mypy src/robocoord` no issues in 60 source files.
  - Fast suite **550 passed, 35 deselected**; long suite (`-m "slow or e2e"`) **35 passed**; experiment smoke tests 12 passed.
  - Coverage total **95 %**: `planning/deadlock.py` 96 %, `control/{baseline,reference,shield}.py` 100 %, `allocation/*` 99–100 %, `sim/engine.py` 98 %, `cli.py` 94 %.
- **Not verified here:** a CI run (needs a push by the student; it would also confirm the Hypothesis/SciPy pins); behaviour on hardware other than the one machine recorded in `env.json`.

### V-9 — Project Issue #4 (GitHub issue #8): audit corrections, complete preliminary E5, performance evidence (2026-11-18)
- **Numbering:** Project Issue #4 = GitHub issue #8. The plan's own Issue #8 is the final evaluation, where the final E5 belongs.
- **Trigger:** the student's audit (investigation only; no files changed) found:
  - NFR-PERF-1 reported without the per-step exceedance structure, and without raw samples;
  - E5 incompleteness explained only for the static dynamics, with "no unresolved deadlock" true only for robot–robot cycles;
  - the reference-follower half of the *non-learned* preliminary E5 missing, although GitHub issue #8 asks for "preliminary non-learned E5 numbers";
  - detour assumptions R7–R9 and the detection scope undocumented;
  - the numbering ambiguity.

  The student accepted the findings and authorised the corrections.
- **Overwrite protection:** SHA-256 of all 68 files under `results/` was recorded before any change and compared at the end (result below).
- **Code changes (evidence tooling only; no algorithm, resolver or model change):**
  - `experiments/allocation_runs.py`: `system_episode_setup()` is shared by the executor and the replays. A new `fixed.controller` option defaults to `baseline`, so the existing `e5_prelim` configuration behaves identically. `reference` runs the reference follower with its documented defaults (resolver off, shield off).
  - New `configs/experiments/e5_prelim_reference.toml`: identical factors, seeds, scenario parameters, metrics and caps to `e5_prelim.toml`; only the controller differs. Separate output directory.
  - New `experiments/e5_diagnostics.py`: deterministic replay of every incomplete episode, checked against its record, plus a rule-ordered cause classification. It writes `undelivered.json` / `undelivered.md` as new files.
  - `experiments/allocation_analysis.py`: the E5 summary adds pooled completion and incomplete-episode counts and names the controller. New `compare_e5_controllers` writes a paired baseline-vs-reference report; each controller is shown separately, and differences are paired per instance.
  - `experiments/perf.py`: raw per-step samples (`nfr_perf1_samples.csv`) and first-step / map-event / steady-state statistics. The workload and timing are unchanged; the new reads happen outside the timed region. It refuses to overwrite an existing result without `--overwrite`.
  - `experiments/analysis.py`: registers `e5_prelim_reference`.
  - New `tests/integration/test_e5_evidence.py` (20 tests, 11 of them the parametrised cause-name documentation check): executor pairing; each diagnostic cause on a hand-derived episode (including the contested free cell); replays reproduce the records; comparison output; the diagnostics CLI; perf samples and the overwrite guard.
- **Runs:**
  - `e5_prelim_reference`: 600 `done`, 0 timeouts.
  - Diagnostics of the baseline half: 83 incomplete episodes, **0 replay mismatches**. 91 undelivered tasks = 61 obstacle on the goal (54 patrol, 7 random-walk), 28 idle robot on the goal, 1 no plan, 1 horizon. This equals the audit's independent classification exactly.
  - Diagnostics of the reference half: 404 incomplete episodes, **0 replay mismatches**. 1 357 undelivered tasks = 1 138 contested free next cell, 65 horizon, 60 obstacle on the goal (49 patrol, 11 random-walk), 59 busy robot on the route, 19 idle robot on the goal, 11 unassigned but available, 3 idle robot on the route, 2 no plan, **0 other**.
  - Rule refinement found while running: the first reference diagnostics left 1 138 tasks as `other`. A replay of a sample showed that in every case the holder's next cell was free but was also another robot's next cell. The plain follower proposes that cell every step and the arbiter freezes all the claimants; T4 does not fire because the cell is not occupied. A `route_contested_cell` rule was added (rule 9) together with a hand-derived junction test (the baseline delivers both tasks there). Both halves were then re-diagnosed; the baseline counts were unchanged.
  - Paired comparison: `results/experiments/e5_prelim_comparison.md`.
  - NFR-PERF-1 re-run into `results/perf_r2/`; the original `results/perf/` is kept.
- **Documentation corrected:** `05` (E5 and NFR-PERF-1 sections, register, numbering), `04` (§5.3 limitations 3 and 6; §5.5 R1–R9, detection scope, unresolvable cases, rotation-test scope), `02` (G20, G22), `07` (scope table, numbering).
- **Docs checked against the raw evidence** (every E5 number recomputed from both `records.jsonl` files; every NFR-PERF-1 r2 number from `nfr_perf1_samples.csv`). Pooled counts, incomplete episodes, conflict ranges, paired-difference ranges, cause counts and the deadlock counters (`unresolved_at_end` = 0 in all 600 baseline episodes) all matched. Two corrections were made:
  - mean-of-episodes column: baseline RRT\*/sequential/full was 0.9874, recomputed 0.9867; reference RRT\*/sequential/full was 0.894, recomputed 0.8949. The column is now 4 decimals, rounded half-up throughout;
  - map-event exceedances: the doc said "11–16 %"; the three runs give 11, 13 and 19 of 116 (9–16 %).
- **Overwrite check** (SHA-256, 68 files before, 80 after; repeated after the test suites): changed only `results/experiments/e5_prelim/summary.md`, regenerated on purpose in the new format from unchanged records. Missing: none. New: `e5_prelim/undelivered.{json,md}`, `e5_prelim_reference/*` (6 files), `e5_prelim_comparison.md`, `perf_r2/*` (3 files). `results/perf/`, `e3a/` and `e3b/` and all record files are byte-identical.
- **Final gates (actual output):**
  - `ruff check .` passed; `ruff format --check .` 121 files formatted; `mypy src/robocoord` no issues in 61 source files.
  - Fast suite **570 passed, 35 deselected** (550 + 20 new); long suite (`-m "slow or e2e"`) **35 passed**.
  - Coverage total **95 %**; `e5_diagnostics.py` 91 %, `perf.py` 92 %, `allocation_runs.py` 95 %, `allocation_analysis.py` 87 %.
- **Not verified here:** a CI run (needs a push by the student); other hardware; the timing numbers are from one machine and vary between runs (21–29 exceedances).

### V-10 — Project Issue #4 (GitHub issue #8): endpoint recovery and NFR-PERF-1 optimisation (2026-11-19)
- **Trigger:** the student's focused review after V-9:
  - 89 of 91 undelivered baseline E5 tasks were permanent goal blockages, against the model's "transient" wording;
  - NFR-PERF-1 was not met as a per-step bound.

  An investigation (no code changed) found:
  - *Robot–obstacle mutual waits* (61 tasks; every patrol case had another free exit, but its deterministic next step was the robot's cell; 7 random walks on dead-end goals).
  - *Idle robots left on endpoints* (28 tasks; 24 had delivered there).
  - *BFS-field construction dominating* first and map-event steps.
  - *Verdict:* the planner matched the model; the cause was a specification gap (model §5.2's "transient" was an unstated assumption that A-5 falsifies) plus missing parking.

  The student approved robot-side recovery (A-5 unchanged), on-demand parking, default-on for both controllers with `--endpoint off`, workloads R/F, and optimisations O1/O2 first (O3 only if needed).
- **Parameters fixed before any run** (`EndpointParams`): W = 4 = T_stall, H = 8, M = 3, radius 8, abort 4. Not tuned. Development smoke runs used seeds 10000–10019 only.
- **Code:**
  - New `planning/endpoint.py` (parking: nearest safe cell, K1–K4 with a cut-vertex rule; retreat: blockage episodes, W/H/M, outcomes; counters; end-of-episode report).
  - `planning/coordinator.py` composes it after the resolver.
  - `planning/monitor.py`: T8; `RobotInput.trigger` / `count_active`.
  - `planning/deadlock.py`: `Override` carries both.
  - `core/distance.py`: O1 flat BFS with per-version neighbour lists; O2 component reachability; symmetric field reuse; the legacy implementation selectable for tests and the paired benchmark.
  - `allocation/benefits.py`: the leg D(p, d) is read from the pickup's field.
  - `cli.py`: `--endpoint on|off`; recovery statistics line.
  - `experiments/`: `fixed.endpoint` (absent = off, so stored records replay), recovery-aware diagnostics, `compare-recovery`, workloads R/F with paired legacy/fast runs, p90, exceedance counts, a per-step state digest and the power state.
- **Found and fixed during the work:**
  1. The episode can end on the delivery step, so `goal_reached_after_recovery` is also counted in `finish()` (integration test).
  2. The deviation rate is defined per non-idle robot-step, so parking steps and their T3 calls are excluded (`count_active`; unit test).
  3. A robot held by the resolver had its parking restarted and cancelled every step, which double-counted events. Recovery is now not started for robots the resolver overrides (unit test).
  4. Workload F first used RRT\*'s library default budget; set to the E5 n_max = 1 000.

  Runs made before fixes 2–3 were moved out of `results/` to the scratchpad (not used), and every reported run uses the final code.
- **Tests:**
  - New: `test_endpoint.py` (21), `test_endpoint_integration.py` (31), `test_endpoint_evidence.py` (7, 1 slow), `test_distance_equivalence.py` (5), and 17 in `test_cli_matrix.py`.
  - Changed: one assertion in `test_monitor.py` now names the full trigger set including T8 (still an equality). No test was deleted, skipped or weakened, and Hypothesis settings were not reduced.
- **E5 with recovery** (`e5_recovery*.toml`, the same 1 200 paired instances; `05` §B.6):
  - *Baseline:* 91 → 8 undelivered, 83 → 8 incomplete episodes; 75 episodes fixed, 0 regressions. The remaining 8 are 6 never-leaving patrols (all `attempts_exhausted`, reported unresolved), 1 horizon and 1 no-plan.
  - *Reference:* 1 357 → 1 286; 23 fixed, 3 regressions (all free-cell contests).
  - 0 physical collisions; baseline RR/ROs/INV 0; diagnostics replays 0 mismatches (8 + 384).
- **NFR-PERF-1** (original implementation benchmark, `results/perf_r4/`, on AC, legacy and fast interleaved per seed, identical state digests in 12/12 configurations):
  - *Workload R:* max 33.7–35.6 ms → **7.0–9.5 ms**, 40 → 0 steps ≥ 20 ms.
  - *Workload F, A\*:* max ≤ 15.43 ms, 0 exceedances.
  - *Workload F, RRT\*:* still 23–34 % of steps ≥ 20 ms.
  - The intermediate battery run (`perf_r3_R/`, O1/O2 only) had 3/40 first steps ≥ 20 ms (max 24.83 ms).
  - O3 was not needed and not implemented.
- **Overwrite check** (SHA-256 against the 68-file snapshot taken before V-9): changed only `e5_prelim/summary.md` (the intentional V-9 regeneration). Missing: none. New: the V-9 files plus `e5_recovery/*`, `e5_recovery_reference/*`, three comparison files, `perf_r3_R/*` and `perf_r4/*`.
- **Final gates (actual output):**
  - `ruff check .` passed; `ruff format --check .` 126 files formatted; `mypy src/robocoord` no issues in 62 source files.
  - Fast suite **650 passed, 36 deselected**; long suite (`-m "slow or e2e"`) **36 passed**.
  - Coverage total **96 %**; `planning/endpoint.py` 98 %, `core/distance.py` 99 %, `perf.py` 93 %, `e5_diagnostics.py` 92 %.
- **Not verified here:**
  - a CI run;
  - other hardware, and the final code on battery power;
  - a full E5 (learned controllers, shield ablation).

### V-11 — Project Issue #4: independent Windows verification, documentation and audit (2026-11-19)
- **Scope:** documentation, audit and commit planning only. No source file, test, configuration or result was changed in this step. No Git operations.
- **Independent verification** (performed by the student on Windows 11, build 26300; CPython 3.14.3; NumPy 2.4.6; Intel CPU, 12 logical CPUs; AC power, battery 100 % at start and end). The gate results below are as reported by the student; they were not re-run in this step.
  - `ruff check .` passed; `ruff format --check .`: 126 files already formatted; `mypy src/robocoord`: no issues in 62 source files.
  - Fast suite: 650 passed, 36 deselected. Slow/E2E suite: 36 passed, 650 deselected.
  - **Distinct passing tests: 686** (650 + 36). The focused endpoint run, 52 passed in 34.78 s, is a **subset** of those 686, not extra tests. It is `test_endpoint.py` (21) plus `test_endpoint_integration.py` (31); these counts were checked by collection in this step.
  - Benchmark: `python -m robocoord.experiments.perf --out results/perf_verify --workload R --impl legacy,fast`. Workload R, 4 401 measured steps per implementation. Fast maximum 10.56 ms and 0 fast steps at or above 20 ms; legacy 40 steps at or above 20 ms, all first steps. Per-step digests identical in 4/4 configurations; deliveries identical; 0 physical collisions. The figures in `05` §B.6 were read from `results/perf_verify/nfr_perf1.json` and match the student's report.
- **Two evidence sets, kept apart:**
  - the **original implementation benchmark** is `results/perf_r4/` (fast max 9.53 ms);
  - the **independent Windows verification** is `results/perf_verify/` (fast max 10.56 ms).

  They are not merged or averaged. Their p99 values differ (fast p99 up to 1.6× between the runs), so the documentation treats one run as evidence and not as a guarantee.
- **Scope statements added or corrected:**
  - NFR-PERF-1 is an **A\*** requirement; workload R is the A\* requirement workload;
  - RRT\* steps in workload F still exceed 20 ms in 23–34 % of steps, reported as a limitation of RRT\* and not as a failure of the A\* requirement;
  - the bound is established for workload R on AC power on this Windows machine, and not on battery, on other hardware, or for RRT\*.
- **Corrections made while checking the documents against the evidence** (no measured value changed):
  1. Removed "on battery, step times varied 2–4× between consecutive runs": not measured in a controlled way.
  2. Removed "RRT\* cost is RRT\* planning, not distance fields": RRT\* was not profiled after the optimisation.
  3. "each field about 5× cheaper" → "3–6× in the micro-benchmarks (3.0–5.7×)".
  4. Relabelled `results/perf_r4/` as the original implementation benchmark everywhere (it was called "final").
  5. The endpoint test counts in `04` §5.6 are 21 and 31 (plus 7 in the evidence file), matching collection.
- **Inconsistency found and corrected (comment-only):** the header comment of `configs/experiments/e5_prelim.toml` still said the reference-follower half and all learned controllers "remain for Issues #6/#8" and that the slice was "baseline only". It now names the reference half (`e5_prelim_reference.toml`) and the recovery configs (`e5_recovery*.toml`), and states that endpoint recovery is off for this file. The parsed configuration is unchanged (SHA-256 `13b112ae…` before and after).
- **Repository-level dependency pins approved by the student (2026-11-19):** `scipy==1.18.1` (dev extra, test and experiment oracle only) and `hypothesis==6.155.7` (dev extra, Windows Application Control) in `pyproject.toml` and `requirements-lock.txt`. The approval covers the repository change, not only the local install.
- **Preliminary E5 status (unchanged):** the non-learned preliminary evaluation (baseline and reference, with and without endpoint recovery). It is **not** the full E5, which needs the learned controllers and the shield ablation.
- **Offline regression: endpoint off equals the stored pre-recovery records** (evidence outside the repository tests; the script is in the session scratchpad and is not committed). Every 12th stored record of each half (100 of the 1 200 no-recovery records) was replayed with the `endpoint` key absent. Steps, released and delivered tasks, robot moves, conflicts, physical collisions, mean flow time and makespan matched the stored values in all 100 episodes (0 mismatches). The repository test `test_endpoint_off_equals_absent_key_and_adds_no_recovery` checks only that explicit `"off"` equals the absent key, not this comparison.
- **Documentation cleanup (comments and documents only, no algorithm change):** stale T1–T6 and "no deadlock detour / no parking" statements corrected in `control/baseline.py`, `planning/{deadlock,monitor}.py`, `tests/unit/planning/test_monitor.py`, `tests/integration/test_baseline_integration.py`, `docs/{01,02,03}`; FR-PLAN-4 annotated with the Issue #4 triggers without changing the requirement; the E5 run totals (1 200 without recovery, 2 400 in all) made explicit in `docs/05` and `docs/07`; the endpoint-off test renamed and its docstring corrected.
- **Not verified here:** a CI run; other hardware; the final code on battery power.

### V-12 — Issue #5 preparation: optional PyTorch (`marl` extra), CPU-only installation and CI configuration (2026-11-19)
- **Scope:** dependency and CI configuration only. No source file, test, scenario, experiment configuration or result was changed. No Git operations were run by Claude.
- **Approvals (student, 2026-11-19, in chat):** (1) read-only investigation of PyTorch CPU wheel availability; (2) a trial in a disposable virtual environment outside the repository; (3) installation of `torch==2.15.0` CPU into the project `.venv` only; (4) the repository changes below, with a separate lock file for the MARL packages. The local installation and the repository change were approved separately.
- **Environment:** Windows 11 (build 26300), AMD64, CPython 3.14.3, pip 26.3 in the project `.venv`. Project `.venv` versions: numpy 2.4.6, scipy 1.18.1, hypothesis 6.155.7, torch 2.15.0+cpu.
- **Wheel availability** (read-only, `pip install --dry-run`, `--only-binary`):
  - CPU index, Windows: `torch-2.15.0+cpu-cp314-cp314-win_amd64.whl`.
  - CPU index, Linux x86_64: `torch-2.15.0+cpu-cp312/cp313/cp314-…-manylinux_2_28_x86_64.whl`.
  - Metadata `Requires-Python >=3.11`, compatible with `requires-python = ">=3.12,<3.15"`.
  - PyPI only, Linux: the wheel `torch-2.15.0-…-manylinux_2_28_x86_64.whl` (no `+cpu`). The PyPI metadata of torch 2.15.0 lists `cuda-toolkit==13.2.2`, `nvidia-cudnn-cu13`, `nvidia-nccl-cu13`, `nvidia-nvshmem-cu13`, `nvidia-cusparselt-cu13`, `cuda-bindings` and `triton` for Linux. This is why the CPU index is required (`03` §3.4).
- **Disposable trial** (virtual environment in the session scratchpad, outside the repository, deleted afterwards; pip 25.3). Installed: torch 2.15.0+cpu, filelock 4.2.12, fsspec 2026.9.0, Jinja2 3.1.6, MarkupSafe 3.0.4, mpmath 1.3.0, networkx 3.7, setuptools 84.2.1, sympy 1.14.0, typing_extensions 4.16.0 (numpy 2.4.6 added afterwards for the interoperability check).
  - `import torch` succeeded (Windows Application Control blocked nothing); `torch.cuda.is_available()` False, `torch.version.cuda` None.
  - Forward and backward pass of a 356→256→256→5 MLP on a batch of 32: output (32, 5), finite loss, non-zero gradients.
  - With `torch.set_num_threads(1)`, `set_num_interop_threads(1)` and `torch.use_deterministic_algorithms(True)`, two identical seeded 20-step Adam runs (Huber loss, gradient clip 10) produced bitwise-identical weights (same machine and process).
  - Warnings: "Failed to initialize NumPy" at import while the venv had no NumPy (expected; absent after numpy 2.4.6 was installed, and `from_numpy`/`.numpy()` then worked); a `UserWarning` from the test script's own `float()` on a tensor with `requires_grad`; a pip "new release available" notice.
  - The project's 159 files (excluding `.venv`, `.git`, caches, `results`) had identical SHA-256 hashes before and after the trial.
- **Installation in the project `.venv`:** `pip install --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple torch==2.15.0 numpy==2.4.6 scipy==1.18.1 hypothesis==6.155.7`. Nine packages were added (torch 2.15.0+cpu and the eight dependencies listed in `03` §3.4); `typing_extensions` was already present. A before/after `pip list` comparison shows **no existing package changed**. `pip check` reports no broken requirements. The import, CPU-only, NumPy-interoperability, forward/backward and deterministic one-thread checks were repeated in the project `.venv` with the same results and no import-time warnings.
- **Dependency configuration changes:**
  - `pyproject.toml`: new optional extra `marl = ["torch==2.15.0"]`; the base dependency stays `numpy>=2.0`; `dev`, `requires-python` and the numpy, scipy and hypothesis pins unchanged.
  - New `requirements-lock-marl.txt`: `--extra-index-url https://download.pytorch.org/whl/cpu`, `-r requirements-lock.txt`, `torch==2.15.0+cpu` and its eight dependencies.
  - `requirements-lock.txt`: two header comment lines pointing to the MARL lock; no pin changed.
  - `.github/workflows/tests.yml` (`tests` job): installs `.[dev,marl]` with the CPU index, then a new step runs `python -c "import torch; assert torch.version.cuda is None, torch.version.cuda; print(torch.__version__)"`. This **CPU-only guard** fails the job if a CUDA build of torch is installed. The `quality` job is unchanged.
- **Dry-run resolutions** (`pip install --dry-run --ignore-installed --report`, against a copy of the project in the scratchpad, Windows 11 / Python 3.14.3):

  | Command | Result |
  |---|---|
  | `pip install -e .` | 2 packages (numpy 2.5.5, robocoord); no torch, nvidia, cuda or triton |
  | `pip install -r requirements-lock.txt -e .` | 20 packages; numpy 2.4.6, scipy 1.18.1, hypothesis 6.155.7; no torch, nvidia, cuda or triton |
  | `pip install -e ".[dev,marl]" --extra-index-url <CPU index>` (the CI command) | 29 packages; `torch==2.15.0+cpu`; numpy 2.5.5; no nvidia, cuda or triton |
  | `pip install -r requirements-lock-marl.txt -e ".[marl]"` | 29 packages; `torch==2.15.0+cpu`; numpy 2.4.6; no nvidia, cuda or triton |
  | `pip install -e ".[marl]"` without the index (unsupported, shown for contrast) | 12 packages; `torch==2.15.0` from PyPI |

  - Linux, Python 3.12, 3.13 and 3.14: `pip install --dry-run --no-deps --platform manylinux_2_28_x86_64 --python-version <v> --target <scratch>` with the CPU index as extra index selected `torch-2.15.0+cpu-cp<v>-…-manylinux_2_28_x86_64.whl`; without it the plain PyPI wheel. The `.metadata` files of the three Linux CPU wheels were read: their unconditional dependencies are filelock, typing-extensions, setuptools, sympy, networkx, jinja2 and fsspec, with no CUDA, nvidia or triton entry. **These are wheel-selection and metadata checks. Nothing was installed on Linux and no Linux runtime test was run.**
- **Quality gates** (project `.venv`, after the configuration changes): `ruff check .` passed · `ruff format --check .`: 127 files already formatted (V-11 recorded 126; the difference of one file is not explained by a recorded cause; the file list of the current run is given below) · `mypy src/robocoord`: no issues in 62 source files.
  - File list of the 127 (`ruff format --check . --verbose`, ruff 0.17.5, run after the documentation edits of this entry): `format_path` was called for **116 Python files** (the number `ruff check --show-files .` also reports for `.py`) and **11 Markdown files** (the ten files in `docs/` and the root `README.md`). The 126 recorded in V-11 was not accompanied by a file list, so whether it also contained ten Markdown files was not checked; the cause of the difference between 126 and 127 is therefore **not established**.
- **Fast suite** (`pytest -q -p no:cacheprovider --cov=robocoord`): **650 passed, 36 deselected**, 676.72 s (0:11:16), coverage total **96 %** (6 419 statements, 211 missed). An earlier run on the same environment, before the configuration changes and after the torch installation, gave 650 passed, 36 deselected, 283.31 s, 96 %. The difference in duration was not investigated.
- **Long suite:** not re-run. No source or test file changed and no module imports torch yet. The last recorded result is 36 passed (V-11).
- **Git state:** `.git/HEAD` read as `refs/heads/develop`; no Git command was run by Claude.
- **Known limitations / open problems:**
  - The GitHub Actions workflow with the new install and guard steps has **not been run**.
  - Python 3.12 and 3.13 are not installed on the development machine. The full dependency resolution and the tests were **not** run on them. Only the Linux wheel selection and metadata above cover those versions.
  - Runtime compatibility of torch 2.15.0 with the NumPy that CI resolves (2.5.5) was **not tested**. The local trial and installation used NumPy 2.4.6.
  - Linux and Windows-on-3.12/3.13 installation and runtime behaviour were not tested.
  - The slow and e2e suites were not re-run because no source code changed.
  - Torch determinism was shown only as bitwise-identical repeated runs on this machine, with one thread, for one small network. Throughput of simulation plus training is unmeasured; the Double-DQN gather/scatter operations under deterministic mode are untested.

### V-13 — Documentation: experiment terminology and seed blocks for Issues #5 and #6 (2026-11-19)
- **Scope:** documentation only. No code, test, configuration or result was changed. No Git operations were run by Claude.
- **Clarification of historical terminology.** V-8 to V-11, GitHub issue #8 and the stored file and directory names call the non-learned runs of Project Issue #4 "preliminary E5" or "E5". Under the approved eight-issue experiment mapping, E5 and E6 belong exclusively to plan Issue #8. These runs are now called the **Issue #4 system comparison**. The V-8 to V-11 entries are historical records and are not rewritten. The names `e5_prelim*`, `e5_recovery*`, `e5_scenario` and `e5_diagnostics.py` are file, directory and function names, not experiment labels.
- **Seed blocks** (`05` §B.1): the validation range is split into block A (10 000–10 019, periodic validation and checkpoint selection) and block B (10 020–10 099, development comparisons in Issues #5 and #6 after configuration freeze, never used for selection or tuning). Test seeds 20 000–20 999, including 20 200–20 249, are reserved for the official E5 and E6 evaluation in Issue #8. The Issue #4 system comparison already used 20 200–20 249 (and E3b used 20 100–20 129) without tuning on them.
- **Plan changes:** acceptance criterion 3 of Issue #5 now reads "paired held-out development comparisons (validation block B)"; the E4 row in `05` §B.4 states that Issues #5 and #6 evaluate final policies on block B.
- **Decisions recorded for Issue #5 (student, 2026-11-19):** checkpoint selection over the 60 block-A A\* episodes is lexicographic — maximum overall task completion rate, then maximum mean discounted base return (potential-based shaping excluded); both metrics are reported overall and per scenario level. Training root seeds are 1, 2 and 3, with the same scenario-sampling sequence across runs and independent algorithmic random streams.
- **Files changed:** `docs/02`, `docs/03`, `docs/04`, `docs/05`, `docs/07`, this log.

### V-14 — Issue #5 implementation: multi-agent environment, MADQL, training pipeline and learned controller (2026-11-19)
- **Scope:** implementation and verification of Issue #5 as approved by the student on 2026-11-19 (design final; selection rule and run seeds as in V-13). PPO (Issue #6) and E5/E6 (Issue #8) are not part of it. No Git operations were run by Claude. `docs/SESSION_HANDOFF.md` was not modified: SHA-256 `ba4a439c…5fa3` before and after.
- **Environment:** Windows 11 (build 26300), 12 logical CPUs, CPython 3.14.3, NumPy 2.4.6, SciPy 1.18.1, Hypothesis 6.155.7, torch 2.15.0+cpu, ruff 0.17.5.
- **New code:** `src/robocoord/marl/`.
  - NumPy only: `config`, `observation`, `reward`, `global_state`, `scenarios`, `env`, `vector_env`, `replay`.
  - Torch: `networks`, `madql`, `checkpoint`, `policy`, `trainer`.
  - Torch imported lazily: `evaluation` (learned controllers only).
  - `devcompare`.
  - Configs: `configs/training/madql.toml` and `madql_smoke.toml`.
- **Changed code:**
  - `sim/view.py`: optional `reference_paths` and `goal_distance` fields.
  - `sim/coordinator.py`: `PathReporting` protocol.
  - `planning/coordinator.py`: `reference_paths(limit)`.
  - `sim/engine.py`: opt-in `view_extras` and `path_limit`.
  - `cli.py`: `--controller madql`, `--checkpoint`, and the `train` subcommand.
  - `.github/workflows/tests.yml`: the `quality` job installs `.[dev,marl]` with the CPU index, because mypy needs torch's types.
  - Without view extras the engine's traces are byte-identical to before (`tests/integration/test_view_extras.py`, A\* and RRT\*).
- **New tests:**
  - `tests/unit/marl/` (`test_observation.py`, `test_reward.py`, `test_madql.py`, `test_devcompare.py`);
  - `tests/integration/` (`test_view_extras.py`, `test_marl_env.py`, `test_marl_training.py`, `test_marl_learning_sanity.py`, marked `training`);
  - `tests/e2e/test_train_subprocess.py`.

  They cover:
  - `04` §6 tests 1–6 (test 6 is the chain-MDP sanity check plus the `training`-marked test against a random policy);
  - `04` §8 tests;
  - X-1 with the learned controller (A\* and RRT\* × shield off and predictive);
  - X-7 (round-trip, sidecar, tamper check);
  - X-13 (telescoping with β ∈ {0, 0.3, 1} on terminated and truncated episodes; zero potential at termination);
  - truncation look-ahead equivalence and termination precedence;
  - seed-block enforcement.

  No existing test was changed or weakened.
- **Step budget decision (cited in `04` §6):**
  - A 40 000-step trial of the full configuration ran alone on this machine (curriculum fractions as approved, validation off). It took 133.2 s wall time, 26.5 s of which was the final block-A validation, with 9 186 gradient updates.
  - Interval throughput fell from 554 steps/s (stage 1, before learning updates dominate) to 245–327 steps/s in stage 3.
  - With three runs sharing the machine, 1 000 000 environment steps per run was chosen. That is about 2 h per run at the measured rates, including periodic validation.
  - Measured afterwards in the real runs: 183–193 training steps/s per run (validation excluded) and 7 176–7 581 s wall time per run.
  - The trial configuration and output are in the session scratchpad and are not committed.
- **Quality gates** (after all changes): `ruff check .` passed. `ruff format --check .`: 153 files already formatted (Python and Markdown). `mypy`: no issues in 78 source files.
- **Fast suite** (`pytest -q -p no:cacheprovider --cov=robocoord`): **809 passed, 45 deselected**, 274.16 s, total coverage **95 %** (7 719 statements, 307 missed).
  - An earlier run of the same suite, while the three trainings ran in parallel, gave 808 passed, 43 deselected, 699.84 s, 94 %. That was before the two learning-sanity tests and the cp1252 regression test were added.
  - Before Issue #5 the suite gave 650 passed, 96 % (V-12).
  - Per-module coverage of the new torch modules in this run: `trainer` 85 %, `madql` 86 %, `evaluation` 87 %, `devcompare` 82 %, `checkpoint` 96 %, `policy` 98 %. Their long-run paths are exercised by the `slow`, `e2e` and `training` tests rather than by the fast suite.
- **Long suite** (`pytest -p no:cacheprovider -m "slow or e2e or training"`): **45 passed, 809 deselected** in 166.54 s. The learning-sanity test took 33.4 s for run seed 1 and 32.1 s for run seed 2.
- **Defects found and fixed during verification:**
  1. `python -m robocoord.marl.devcompare` exited with code 1 **after** writing every result file. Printing the summary's "−" to a redirected Windows (cp1252) console raised `UnicodeEncodeError`. The fix replaces unencodable characters on console output only. The regression test is `test_main_prints_the_summary_on_a_cp1252_console`.
  2. `docs/03` §5 contained a backspace character in place of `\b` in `$\bar D$`. It was introduced by an Issue #5 documentation edit and is now corrected. The same cause, an escape sequence interpreted by the editing script, had turned the opening backtick and the `r` of `ruff` in the V-12 file-list note into a carriage return. That note is restored to its intended text (`ruff format --check . --verbose`); its content is otherwise unchanged. A scan of 178 text files (`docs`, `src`, `tests`, `configs`, `README.md`, `pyproject.toml`, the MARL lock and the workflow) now finds no control character, tab or lone carriage return.
  3. `ruff format` reformats Python code blocks in Markdown and flagged a comment spacing in `docs/03` §6; corrected.
  4. `docs/03` §3.4 still said the torch-import rule was "not yet implemented"; it now describes the implementation.
- **Not verified here:**
  - a GitHub Actions run, including the changed `quality` job;
  - Linux, and Python 3.12 and 3.13;
  - peak process memory of training (the replay buffer alone is 160.2 MB by `ReplayBuffer.nbytes`);
  - determinism across machines (shown only on this machine with one torch thread).

### V-15 — Issue #5 results: MADQL training (E4, MADQL part) and the block-B development comparison (2026-11-19)
- **Training runs:**
  - Command: `for s in 1 2 3; do python -m robocoord train --config configs/training/madql.toml --seed $s --out results/training/madql_seed$s; done`, run concurrently.
  - All three reached 1 000 000 environment steps. Their logs contain no error or warning.
  - The background shell that launched them reported exit code 1. That came from a trailing `tail` display command in the wrapper, not from a training process: all three `summary.json` files, the checkpoints and the validation logs are complete.
- **Selection verified by recomputation:**
  - For each run, the lexicographic maximum over `validation.jsonl` equals the step recorded in `best.json`: 800 000, 1 000 000 and 700 000.
  - The SHA-256 of each `best.pt` matches its sidecar, and its weights are tensor-identical to the selected step checkpoint. The file bytes differ only through torch's archive serialisation.

  | run seed | selected step | `best.pt` SHA-256 | config hash |
  |---|---|---|---|
  | 1 | 800 000 | `dd9f088c2bfe807844579548e7603751b6041de10c74532d422a40b92f31ce83` | `3ffb73239e1a48d0` |
  | 2 | 1 000 000 | `c66bd8c2d606e70586e639027d5a15987b302e799bfe022e060034d9524f6856` | `59fee33cc03bf89a` |
  | 3 | 700 000 | `492f2a61d23a5ed1bbf0dfd5847c59988d87fed94108ee0890ac7ab67a657258` | `fa1ea5b4509dd8a0` |

  The configuration hashes differ only through `run_seed`, which is part of the hashed configuration.
- **Seed hygiene (checked from the stored records):**
  - Training episodes used seeds 6–9 993.
  - Validation used 10 000–10 019.
  - The development comparison used 10 020–10 099.
  - No seed in 20 000–20 999 appears in any record.
- **Development comparison:**
  - `python -m robocoord.marl.devcompare … --workers 10`, run **once** after selection: 1 500 episodes in 2 109 s.
  - Its process also exited with code 1, after writing `manifest.json`, all 1 500 records, `analysis.json` and `summary.md`. The cause is defect 1 of V-14; the results were not re-run or changed.
- **Results** (details in `05` §B.6, E4 and the Issue #5 development comparison):
  - Block-A selected completion: 0.715, 0.635 and 0.631.
  - On block B, MADQL completes fewer tasks than the baseline (pooled −0.41 with A\*, −0.31 with RRT\*) and than the reference follower (−0.32, −0.21). This is a **negative result** for completion.
  - It proposes 13–16 fewer conflicts per 100 robot-steps than the reference follower.
  - Its per-step conflict rate against the baseline is not clearly different and is confounded by episode length.
  - 0 physical collisions in all training, validation and comparison episodes.
- **Storage:** results (192 MB of training output, plus the comparison) are local and git-ignored. No checkpoint was committed or placed in `models/` (ADR-9; the final selection for `models/` is Issue #6).

### V-16 — Issue #6 implementation: PPO (MAPPO/IPPO), rollout and GAE, separate trainer, learned-controller modes, matched baseline and block-B study tooling (2026-11-20)
- **Scope:** the approved Issue #6 design (Revisions 1 and 2, decisions D1–D12). No Git operations were run by Claude; the student performs all Git operations.
- **Environment:** as V-17 (Windows 11 build 26300, 12 logical CPUs, CPython 3.14.3, NumPy 2.4.6, torch 2.15.0+cpu).
- **New modules:** `marl/rollout.py`, `marl/ppo.py`, `marl/ppo_trainer.py`, `marl/pilot.py`, `marl/study.py`. Configurations `configs/training/{mappo,ippo,ppo_smoke}.toml` and `mappo_{zeta0,beta0,crr05,crr2}.toml`; each ablation file differs from `mappo.toml` only in its name and the one changed reward weight (checked with `diff`).
- **Additive changes to Issue #5 modules** (defaults keep the Issue #5 behaviour):
  - `vector_env`: `with_state=True` returns global states and $\phi(s_T)$ of truncated copies, captured before the auto-reset;
  - `checkpoint`: the model-version table (`mlp-q-v1`, `mlp-pi-v1`);
  - `policy`: `LearnedController` runs either network type; explicit `stochastic` mode (PPO sampling, MADQL ε-greedy with ε = 0.05);
  - `evaluation`: controllers `baseline-noresolver` and `ppo`; allocator, mode and replicate fields; additional per-episode record fields (`undelivered`, `conflicts_per_delivered`, `shaped_return`, `shield_interventions`, `makespan`, timing);
  - `devcompare`: the matched comparator, the absolute conflict metrics and the algorithm-level bootstrap;
  - `cli`: `--controller ppo`, `train --resume`, PPO configuration dispatch; a checkpoint of the wrong algorithm exits with code 2.
- **MADQL regression (frozen):**
  - `obs-v1`, `reward-v1` and the MADQL trainer are unchanged; the Issue #5 MADQL tests pass unchanged.
  - `devcompare.analyse` reproduces the stored Issue #5 `analysis.json` exactly (test).
  - Fresh greedy MADQL episodes reproduce the historical block-B records field by field (V-18, stochastic experiment).
  - No Issue #5 record, checkpoint or result file was modified: `results/dev5/comparison/records.jsonl` has the same SHA-256 (`53b4e114583b4811…`) before and after Issue #6 (`results/dev5_records_sha_before_issue6.txt`).
- **Tests added** (all pass): `tests/unit/marl/test_rollout.py`, `test_ppo.py`, `test_ppo_sanity.py`, `test_study.py`; `tests/integration/test_ppo_rollout.py` (R1–R6), `test_ppo_training.py`, `test_ppo_learning_sanity.py` (marked `training`), `test_ppo_pilot.py`, `test_x4_matrix.py` (X-4: all 16 combinations plus 8 shielded variants); `tests/e2e/test_ppo_subprocess.py`; three Issue #6 tests in `tests/unit/marl/test_devcompare.py`.
- **Quality gates (final run, after all experiments):**
  - `pytest --cov` (default fast suite): **885 passed, 62 deselected** in 357 s; branch coverage 94 % overall (`marl/rollout.py` 97 %, `ppo.py` 94 %, `ppo_trainer.py` 91 %, `pilot.py` 98 %, `study.py` 84 %).
  - `pytest -m "slow or e2e or training"`: **62 passed**, 885 deselected, in 279 s (includes the RRT\* X-4 cases, the PPO subprocess e2e test and both `training`-marked learning-sanity tests).
  - `ruff check src tests`, `ruff format --check src tests` (157 files) and `mypy` (strict, 83 source files): no issues. The formatter was run on an explicit file list that excludes `docs/` (the student's `docs/SESSION_HANDOFF.md`, SHA-256 `ba4a439c…`, is unchanged).
- **Deviations and fixes found during implementation:**
  1. **Training seed order wrap-around (deviation from the design).** PPO finishes episodes far faster than MADQL (about 9 400–9 900 episodes per 1 M steps against about 3 470). The first launch of the six runs was stopped by Claude after about 5 minutes (MAPPO at 40 000–50 000 steps, before its first validation; IPPO at 110 000 steps, after the validations at 50 000 and 100 000), because the 10 000 training seeds could have run out and the trainer would then have failed partway through. In the PPO trainer only, the fixed order now restarts from its beginning when exhausted (training block 0–9 999 only; every wrap is logged; `seed_order_passes` in the summary; tested). The aborted directories are kept in `results/training/_aborted_issue6_seedpool/`; none of their output is used for selection or results. They also serve as a reproducibility check: the aborted IPPO validations at 50 000 and 100 000 steps equal those of the final runs, and the step checkpoints there are byte-identical (verified by SHA-256 during the Issue #6 finalisation). **No final run actually wrapped:** the 14 runs used 0.938–0.992 passes.
  2. Rollout length $T_r$ = 125 instead of the documented 128, so that one iteration (1 000 environment steps) divides the 50 000-step validation interval (approved D4).
  3. The planned registry name `from_ppo` was not needed; `LearnedController.from_checkpoint` reads the network type from the model-version table.
  4. `03` §5: the heading "5.7 `experiments`" had been merged into the preceding line by an Issue #5 edit; restored.
  5. **Conflict-rate denominators differ by source (D10):** evaluation records divide by all robot-steps; the training log divides by non-idle robot-steps. The absolute metrics `conflicts_total` and `conflicts_per_delivered` are therefore reported alongside the rate.
  6. Summary field `episodes` counts scenarios started, including the 8 in progress at the end of a run; completed episodes are 8 fewer.
  7. **Procedure note.** One early `ruff format --check docs` run read the student's `docs/SESSION_HANDOFF.md` (check mode only; nothing was written, and its SHA-256 is unchanged). All later format commands use explicit file lists without `docs/`.

### V-17 — Issue #6: RRT\*-in-training feasibility pilot (D7) and the provenance of the earlier RRT\* step cost (2026-11-20)
- **Scope:** the approved measurement gate before any PPO training. No training run used RRT\*. No Git operations were run by Claude.
- **Command:** `python -m robocoord.marl.pilot --out results/pilot_rrt --validation-s 2093`, run alone on an otherwise idle machine. Raw output: `results/pilot_rrt/{environment.json, cells.jsonl, projection.json}` and `results/pilot_rrt.log`, local and git-ignored. `cells.jsonl` holds every per-step time.
- **Environment:**
  - Windows 11 (build 26300), Intel64 Family 6 Model 186, 12 logical CPUs;
  - CPython 3.14.3, NumPy 2.4.6, torch 2.15.0+cpu.
  - `environment.json` was written before the first cell configured torch, so it shows 10 threads and non-deterministic mode. Every cell calls `configure_torch(seed, deterministic=True, threads=1)` before measuring.
- **Protocol (approved D7):**
  - the real PPO collection-and-update loop (`marl.rollout` + `marl.ppo`; MAPPO, E = 8, T_r = 125, K = 4 × 4 minibatches, updates on);
  - 2 000 environment steps per curriculum stage, scenario seeds from the fixed training order (training block only);
  - RRT\* with $n_{\max}$ = 1 000, and A\* on the same seeds;
  - two action sources: an untrained seeded actor (run seed 1) and reference-follower actions (the planner's suggestion; updates still run);
  - 1 h cap per cell; **no cell hit the cap**.
  - Every planner `plan` call was timed through a wrapper on the planner factory, used only inside the pilot process.

| planner | source | stage | env steps/s | step mean / median / p95 (ms) | planner calls per env step | planner share | update share | episodes finished |
|---|---|---|---|---|---|---|---|---|
| A\* | untrained PPO | 1 | 457.9 | 0.66 / 0.57 / 1.20 | 1.50 | 0.030 | 0.170 | 8 |
| A\* | untrained PPO | 2 | 423.8 | 0.77 / 0.66 / 1.46 | 1.56 | 0.035 | 0.152 | 0 |
| A\* | untrained PPO | 3 | 258.2 | 1.98 / 1.34 / 6.47 | 3.01 | 0.045 | 0.166 | 0 |
| A\* | reference | 1 | 484.4 | 0.54 / 0.44 / 1.12 | 0.30 | 0.007 | 0.196 | 26 |
| A\* | reference | 2 | 527.4 | 0.53 / 0.44 / 1.01 | 0.17 | 0.005 | 0.139 | 15 |
| A\* | reference | 3 | 333.2 | 1.19 / 0.92 / 2.87 | 0.38 | 0.010 | 0.213 | 4 |
| RRT\* | untrained PPO | 1 | 9.06 | 108.1 / 89.6 / 242.0 | 1.51 | 0.976 | 0.004 | 8 |
| RRT\* | untrained PPO | 2 | 7.64 | 127.5 / 103.5 / 360.6 | 1.54 | 0.971 | 0.006 | 0 |
| RRT\* | untrained PPO | 3 | 7.44 | 130.8 / 113.2 / 284.3 | 3.02 | 0.962 | 0.005 | 0 |
| RRT\* | reference | 1 | 51.07 | 17.0 / 0.47 / 102.9 | 0.22 | 0.873 | 0.017 | 24 |
| RRT\* | reference | 2 | 46.63 | 17.7 / 0.69 / 109.1 | 0.21 | 0.850 | 0.018 | 18 |
| RRT\* | reference | 3 | 56.19 | 14.6 / 1.11 / 71.7 | 0.35 | 0.808 | 0.029 | 1 |

  Peak process memory (RSS) was at most 400 MB in every cell.
- **Projection:** $T_\text{proj} = \sum_\text{stage}$ share · 10⁶ / throughput $+ T_\text{val}$.
  - $T_\text{val}$ = 2 093 s: the mean measured validation time of the three Issue #5 MADQL runs (A\* block A every 50 000 steps plus RRT\* monitoring; the same procedure is used for PPO).

  | planner / source | training (h) | total (h) |
  |---|---|---|
  | A\* / untrained PPO | 0.86 | 1.44 |
  | A\* / reference | 0.69 | 1.27 |
  | RRT\* / untrained PPO | 35.72 | **36.30** |
  | RRT\* / reference | 5.35 | **5.93** |

  RRT\* takes 41.7× (untrained) and 7.8× (reference) the A\* training time.
- **Decision under the approved rule:** the untrained-actor projection is above 24 h and the reference projection is below it, so the result is **borderline**.
  - The evidence is reported to the student, and no RRT\* training run is added without the student's decision.
  - The approved A\*-only training proceeds, with cross-planner evaluation as for MADQL.
- **Limitations:**
  - 2 000 steps per stage cover only 8–34 scenarios.
  - The untrained actor finished no episode in stages 2 and 3, so resets are under-represented there.
  - A learning policy moves between the two action sources over training, so the real cost would lie between the projections, with a weighting the pilot cannot predict.
  - Throughput was measured with one process running. Three or more concurrent runs are slower, as in Issue #5.
- **Provenance of the earlier RRT\* figure (D12):**
  - The "about 717 ms per step against 1.9 ms for A\*" quoted in `03` §7 for Issue #5 came from a design-phase scratchpad script (uniform random masked actions, 8 robots, 100 steps, seed 10 000).
  - Its output was not stored and has no verification-log entry, so it cannot be reproduced from the repository's records.
  - It used a different configuration from this pilot (one environment, 32×32 maps, random actions instead of the PPO loop over the curriculum), so the numbers are not comparable.
  - This pilot replaces it as the recorded evidence for the Issue #6 decision. The `03` §7 sentence is kept as the historical reason for Issue #5's A\*-only training and now points here.

### V-18 — Issue #6 results: PPO training (E4, PPO part), Option C reward ablation and the block-B development experiments (2026-11-20)
- **Training runs** (A\* only, as decided after V-17):
  - `python -m robocoord train --config configs/training/<cfg>.toml --seed <s> --out results/training/<cfg>_seed<s>` for `mappo` and `ippo` × seeds 1–3 (six concurrent runs), then the four Option C cells × seeds 1–2 (eight concurrent runs, alongside the block-B evaluations).
  - All 14 runs reached 1 000 000 environment steps (1 000 iterations). No log contains a traceback; no run was resumed; no run wrapped the training seed order (0.938–0.992 passes).
  - 0 physical collisions in every training, validation and RRT\* monitoring episode.
- **Selection verified by recomputation:** for every run, the lexicographic maximum over the A\* records of `validation.jsonl` equals the step in `best.json`; the SHA-256 of `best.pt` matches its sidecar; its tensors equal those of the selected step checkpoint.

  | run | selected step | `best.pt` SHA-256 | config hash |
  |---|---|---|---|
  | MAPPO 1 | 200 000 | `e0979974682ec0709f62c31513cc6baf7dff7e171d697a21f9aa011b1b382f2b` | `ff0390663415d758` |
  | MAPPO 2 | 300 000 | `9ebc8afd047188f023a287056580d75697b1ac6a85f76b4a0b32739fe65ea810` | `769a47efaa198388` |
  | MAPPO 3 | 150 000 | `a0af8b8ac00ccf1a32e8672d60b8078b526d89fd283cc29ac95c120baf82de6d` | `811372818b356fe3` |
  | IPPO 1 | 550 000 | `3706f6c6895c289f336de47b4e955cd5eb985216a9f27e5fec605c718ee8d896` | `6f44e5a66efbf817` |
  | IPPO 2 | 250 000 | `47d849e4262d861493bc0ae19c32fb77afe6fef4bd4576fbb2ce53762390de08` | `0010f38af22fd0ac` |
  | IPPO 3 | 500 000 | `d350e4170d05aca6ea592f56cc0846591db8e909c4b3350305aac258d7b81c6d` | `6df5586db1fc2a91` |

  The eight ablation checkpoints (`results/training/mappo_{zeta0,beta0,crr05,crr2}_seed{1,2}/best.pt`) were verified the same way; their hashes are in `results/dev6/ablation/manifest.json`.
- **Seed hygiene (from the stored records):** training episodes used seeds 0–9 999; validation 10 000–10 019; every Issue #6 block-B record (15 360 episodes) lies in 10 020–10 099. No seed in 20 000–20 999 appears in any record.
- **Block-B experiments** (`python -m robocoord.marl.study <experiment> …`, each run once, after selection):

  | experiment | episodes | output |
  |---|---|---|
  | `matched-baseline` | 300 | `results/dev6/baseline_matched/` |
  | `ppo` (6 policies) | 1 800 | `results/dev6/ppo/` |
  | `ablation` (8 policies, A\* only) | 1 920 | `results/dev6/ablation/` |
  | `shield` (9 policies, full level) | 2 700 | `results/dev6/shield/` |
  | `stochastic` (9 policies, A\*; greedy + 3 replicates) | 8 640 | `results/dev6/stochastic/` |

  - All processes exited with code 0. 0 physical collisions in all 15 360 episodes.
  - **Determinism check:** the 720 fresh greedy MADQL episodes of the stochastic experiment equal the historical Issue #5 records in every stored field except `wall_s` (`results/dev6/stochastic/determinism_check.json`: 720 compared, 0 mismatches).
  - **Historical records untouched:** `results/dev5/comparison/records.jsonl` has SHA-256 `53b4e114583b4811aeba21e0deddb3210a79400b8c481f3dd088fd2841318e4b` before Issue #6 (`results/dev5_records_sha_before_issue6.txt`) and after all Issue #6 experiments.
- **Analysis:** `python -m robocoord.marl.study analyse --root results/dev6` (82 s) wrote `analysis.json` and `summary.md`. A first run labelled the Issue #5 MADQL records in the shield summaries with an empty allocator (`madql-seed1//off`), because those records predate the allocator and shield fields. The paired comparisons were already correct (they default to auction / off). The grouping was fixed in `marl/study.py`, a regression test added (`test_shield_analysis_labels_historical_records_as_auction_off`), and the analysis re-run; no record changed.
- **Results** (details in `05` §B.6: E4 PPO part, the reward ablation and the Issue #6 development comparison):
  - block-B completion: PPO 0.982–0.992 (A\*) and 0.983–0.995 (RRT\*); MADQL − PPO about −0.40 (A\*) and −0.30 (RRT\*);
  - PPO against the matched baseline: no detectable completion difference on A\*, slightly lower on RRT\*; against the original baseline (resolver on): −0.009 to −0.019 (A\*);
  - PPO proposes more conflicts than both baselines; MAPPO's two earliest selected checkpoints account for most of it (robot–obstacle conflicts), which the predictive shield removes;
  - the Option C ablation shows no completion effect; its return and conflict differences are confounded with the selected training step;
  - stochastic execution raises completion for every policy (PPO to 0.999; MADQL to 0.888–0.918).
- **Storage:** 1.5 GB of training output for the 14 runs, plus 15 MB in `results/dev6/` and 213 KB in `results/pilot_rrt/`; all local and git-ignored. No checkpoint was placed in `models/` or committed; the candidate files are proposed to the student for approval (ADR-9).

### V-19 — Issue #6 finalisation: completeness, integrity and documentation cross-check (2026-11-20)
- **Scope:** the student's Issue #6 finalisation request, on branch `feature/marl-ppo` (read from `.git/HEAD`; no Git command was run). Nothing was trained or evaluated for this entry.
- **Final quality gates** (no source change since; `-W default` shows warnings the default configuration hides):
  - `pytest --cov -W default` (fast suite): **885 passed, 62 deselected, 2 warnings**, 487 s; 94 % branch coverage.
  - `pytest -m "slow or e2e or training" -W default -rA`: **62 passed, 885 deselected, 0 warnings**, 409 s.
  - `ruff check src tests`, `ruff format --check src tests` and `mypy` (strict, 83 files): no issues.
  - **Open item (minor, not fixed):** the 2 warnings are `ResourceWarning`s from `test_resume_at_an_iteration_boundary`. `PPOTrainer.train` closes `train_log.jsonl` and `validation.jsonl` only on normal completion, so an exception leaves the handles to garbage collection. Every record is flushed when written, so no data can be lost. A `try`/`finally` in `train` would close them; the frozen MADQL trainer has the same pattern.
- **Experiments complete:** 14 training runs × 1 000 000 steps (6 main, 8 ablation; 20 validations each, no resume, no `pre_resume` files); block-B experiments with the expected record counts and unique keys (matched baseline 300, PPO 1 800, ablation 1 920, shield 2 700, stochastic 8 640), all seeds in 10 020–10 099.
- **No output overwritten:** each `results/dev6/<experiment>` directory was written once (manifest before records); only the derived `analysis.json` / `summary.md` were regenerated (V-18). Every file under `results/dev5/` and `results/training/madql_seed{1,2,3}/` was last written on 2026-11-19; the historical records keep SHA-256 `53b4e114…`, and the three MADQL `best.pt` hashes equal V-15.
- **Checkpoints:** the nine candidate `best.pt` files (MADQL, MAPPO and IPPO × run seeds 1–3) are 636 401 bytes each, contain only the six network tensors, match their sidecar SHA-256, and their sidecars contain every ADR-9 field (`mlp-q-v1` for MADQL, `mlp-pi-v1` for PPO). Renamed copies load through `LearnedController.from_checkpoint`.
- **Aborted runs as a reproducibility check:** the aborted IPPO runs of the first launch (V-16, deviation 1) reached 110 000 steps; their validations at 50 000 and 100 000 equal those of the final runs, and the step checkpoints are byte-identical.
- **Documentation cross-checked against the records** (scripted): 43 of the 46 algorithm-level rows of `analysis.json` that `05` reports appear verbatim (the other 3 are conflict rows against the original baseline, not tabulated by design); the pooled block-B table, the ablation table, the pilot projection and the parameter counts of `04` were recomputed. **Corrected:** two last-digit roundings in the ablation table (β = 0 return +1.27, not +1.28; $c_{\text{rr}}$ = 0.5 lower bound 0.46, not 0.47), IPPO 2's block-B A\* completion (0.989, not 0.990), and V-16's description of the aborted launch (IPPO had validated twice).
- **Deviations from the approved design**, all documented: the training seed-order wrap-around (V-16, `03` §7; never triggered); $T_r$ = 125 (D4); the unused registry name `from_ppo`; the stochastic diagnostic on block B A\* only (as approved in Revision 2); summary `episodes` counting started scenarios.

### V-20 — Issue #7: protocol Revision 4 and the frozen fidelity constants (2026-12-01)
- **Scope:** the student approved the Issue 7 decisions D1–D6 on 2026-12-01 (dataset scope, NYC source and licence conditions, maze sizes, E7 composition, R4-1 to R4-4). Documentation and configuration only; no dataset was downloaded and no experiment was run.
- **Protocol:** `docs/research/2026-11-30-issue-7-8-evaluation-protocol.md` is now Revision 4. §7 (A7) and §8 (A9) are frozen; the change list records A10–A13 and R4-1 (rejected; Bernoulli kept with a mandatory cap guard), R4-2, R4-3 and R4-4 (approved).
- **Frozen constants:** `configs/data/fidelity.toml`, SHA-256 `725382ad1568945cb55af05d22cd501739d68386f944077c5936034c7819c941` (LF bytes; `.gitattributes` pins `eol=lf`). Every data manifest stores this hash and the fidelity checker refuses to run when it differs.
- **Arrival rule:** Bernoulli is frozen together with its guard. The real-data cap check (`data.arrivals.cap_report`, no hour-of-week with r·λ̂ > 1) runs on the NYC data before any task is generated; if it fails, work stops and the student decides.
- **NYC (A11):** the source is the Kaggle competition `nyc-taxi-trip-duration` (`train.zip`), licence "Subject to Competition Rules". Rules §7.A allow academic research, education and other non-commercial use after the rules are accepted; §7.B forbids transmitting, publishing or redistributing the data to non-participants. The `yasserh/nyc-taxi-trip-duration` mirror (labelled CC0) is not used. NYC data is downloaded and processed only after the student confirms having accepted the rules; raw and derived NYC data are never published.
- **Not yet verified here:** no dataset gate result beyond the single maze file of 2026-11-30; no fidelity statistic.

### V-21 — Issue #7 Stage 2: NYC (K2) gate, preprocessing, generator and fidelity (2026-12-01)
- **Source (A11):** `data/raw/nyc-taxi/train.zip` from the Kaggle competition `nyc-taxi-trip-duration` (SHA-256 `e645f1572b6541cfb0d87d729a44d2419230b22d8c0f8d3a45d92ee426f89456`; one member `train.csv`, 1 458 644 rows, member date 2017-07-19). Licence: "Subject to Competition Rules" (academic and non-commercial use after acceptance; no redistribution). The student confirmed accepting the rules on 2026-12-01; recorded as the student's statement, not an independent legal review. The `yasserh` mirror's `dataset-metadata.json` in the same folder is ignored (not deleted).
- **Gate:** K2 now names the competition, reads `train.csv` inside the archive and records the fixed provenance/terms record; technical PASS (columns; pickup / drop-off inside the study box 93.7 % / 92.2 %; all 24 hours; manifest reproduces; `fidelity.toml` hash current; archive hash recorded).
- **Preprocessing (`robocoord data prepare nyc-taxi`, Revision 4 §7.2-§7.3):** filters 1-6 in order: 1 458 644 → f1 0 removed → f2 0 → f3 171 492 → f4 4 410 → f5 86 710 → f6 (R4-3) 7 099 → **n_src = 1 188 933**. One population for λ̂, the hour-of-day and the spatial references (R4-4). No other filter; the 7 rows identical except `id` are kept. Clip box aspect 0.593 (cells 229.7 m × 387.1 m). Manifest `data/manifests/nyc-taxi.json` (SHA-256 `48493110bf46baa6d1984ccd11114be1db13172caf3bffbc5fc991ff9e80a506`); processed files (local, git-ignored): `population.npy` `142b089f…2bef`, `profile.json` `bd366b90…f0ce`.
- **Cap guard (R4-1):** max λ̂ = 1.7294 against 1/r = 20; 0 capped hours; enforced in `NycTaskSource` (refuses, never clips, never switches to Poisson).
- **Fidelity (§7.4-§7.5; scenario seeds 0-9 999, all, generation only):** N_rel = 100 279, N_task = 260 279, 0 tasks dropped after 100 OD attempts. **D = 0.01174 (≤ 0.05, pass); r = 0.99994 (≥ 0.90, pass); r_ceil = 0.99997 (≥ 0.95, pass). K2 fidelity PASS.** Snapping: 14.97 % of 520 558 endpoints snapped, mean 0.15 steps, 95th percentile 1.
- **Interpretation recorded with the result:** D = 0.0117 is about 3× the §7.5 noise estimate 1.36/√N_rel ≈ 0.004 because arrivals are clustered by scenario (one start hour h₀ per scenario, about 10 arrivals each), so the effective sample is closer to the 10 000 scenarios; the margin to the frozen threshold is still about 4×. The threshold was not changed.
- **Generator draw order (made explicit, no deviation):** §8.2 lists the OD draws (step 4) before the priorities (step 5); the implementation draws every OD first and then the priorities of the kept tasks, in creation order.

### V-22 — Issue #7: preservation of the original pre-review maze manifest (2026-12-02)
- **Purpose:** keep the **original, pre-review** `data/manifests/mazes.json` as immutable evidence before its `licence` block is amended with the maze licence review. This is the manifest the E1-maze run (`results/experiments/e1_maze/run_metadata.json`, `inputs_sha256`) and the E7 run (`results/final/e7/run_metadata.json`, `config_sha256`) recorded; its `licence.review` reads "pending". By the student's decision there is no intermediate Git commit, so the byte-exact copy below is the preserved original.
- **Evidence file:** `results/data_gate/evidence/mazes-manifest-original.json`, created 2026-12-02 by a byte-for-byte copy (exclusive create, so no existing file could be overwritten).
- **Verification (Python `hashlib`, raw bytes):** source `data/manifests/mazes.json` SHA-256 `b12ea7627a2d0d8f08cb372d4e37bbebb7544084b52be6827960d02d5a1e4e87`, 16 116 bytes, LF line endings (0 CR, 195 LF); copy SHA-256 `b12ea7627a2d0d8f08cb372d4e37bbebb7544084b52be6827960d02d5a1e4e87`, 16 116 bytes, byte-identical to the source; both equal the value in the two run metadata files. The working manifest was not modified.
- **Limitation:** `results/` is git-ignored (`.gitignore`, `results/*`), so the evidence copy is local and is not part of the repository unless the student decides otherwise.

### V-23 — Issue #7: maze licence review, manifest amendment, manifest-derived gate status and re-verification of the Issue 7 evidence (2026-12-02)
- **Environment:** Windows 11 (build 26300), CPython 3.14.3, NumPy 2.4.6, SciPy 1.18.1, torch 2.15.0+cpu, ruff 0.17.5, mypy 2.4.1.
- **Licence review (K3): PASS WITH CONDITIONS.** Evidence review prepared by Claude (AI assistant) on 2026-12-02 from the Kaggle dataset page (Data Card, metadata, version history, Code tab), M. Gold's Medium article and Medium's Terms of Service, the CC0 1.0 legal code and deed, and the Unsplash photo page and licence; PASS WITH CONDITIONS conclusion accepted by the student on 2026-12-02; not an independent legal review. Findings and conditions: `06` §6.1.
- **Maze file counts:** planned 60 (E1-maze 50 = 25 perfect + 25 imperfect; E7 pool 10 imperfect, d = 21); downloaded 61 (the 60 planned plus the 2026-11-30 sample `imperfect_maze/maze0_dim52.txt`); converted 61 (0 failed, 0 disconnected); used by experiments 60 (no overlap between E1-maze and E7); the extra sample is used by no experiment. The full Kaggle file listing (15 pages, `data/raw/mazes/listing/`) has exactly 3 000 `.txt` files (1 500 + 1 500) and no other file type.
- **Local inspection:** all 61 downloaded mazes contain only 0/1; all 25 perfect mazes are spanning trees with the published entrance and exit. Imperfect mazes: a lower bound on the removed-wall share, removed / ((d−1)² + (d−1)²), compared exactly as 20·removed > bound, shows that **31 of the 36 inspected imperfect mazes provably exceed the documented default wall-removal share of 5%; the remaining 5 are undetermined by the bound used** (E1-maze 23 of 25; E7 pool 7 of 10; unused 2026-11-30 sample `maze0_dim52` 1 of 1). Lower-bound ranges: 0.041–0.154 over all 36; 0.051–0.154 over the 31. The finding applies only to these 36 inspected files, not to the full dataset. The manifest's licence block, written before this exact recount, states the finding conservatively as "at least 30"; that wording remains correct and the manifest is not changed again. The repository contains no copy of the generator code (search for its function names and distinctive lines).
- **Selection rule (as executed, `data/prepare.py` `_pick`):** `np.random.default_rng([seed, d_act, k]).choice(len(pool), size=want, replace=False)` with `seed = 33000` (`configs/data/fidelity.toml`, `[mazes] selection_seed`), `d_act` the actual d (0 substitutions), `k = 0` for perfect and `k = 1` for imperfect; recorded in `mazes_plan.json` (`rule`) and `selection.json` (`f918f17e…`).
- **Manifest amendment:** only the `licence` block of `data/manifests/mazes.json` changed (`kaggle_metadata_label` kept; `review` replaced; `licence`, `pre_review_manifest`, `reviewed_source` and `terms` added), written with `manifest.dumps` after confirming that re-serialising the unchanged manifest reproduces its bytes. SHA-256 `b12ea7627a2d0d8f08cb372d4e37bbebb7544084b52be6827960d02d5a1e4e87` → `168c0d8158e46fe51da9ab9a18460b225babd2528dced050781e6a62d8f19daa` (18 603 bytes, LF); every other top-level field identical. The preserved original (V-22) still hashes to `b12ea762…`. The E1-maze and E7 run metadata keep `b12ea762…` (the manifest those runs used) and are not rewritten.
- **Code change (`src/robocoord/data/gate.py`):** the obsolete `--licence-reviewed` reference is removed from the docstring. New `manifest_licence_review()` reads `licence.review` from the dataset manifest at run time (verdict `pending` when the manifest is missing or unreadable, the review is empty or starts with "pending"; otherwise the leading verdict among PASS WITH CONDITIONS / PASS / UNRESOLVED / FAIL, else "recorded (unrecognised wording)"). K3 (`review_manifest="mazes.json"`) shows it in `status` and as `licence_review` in `gate.json`; `gate.md` adds the full review text. Requirements and `technical_pass` are computed exactly as before and never read the review. K1 and K2 are unchanged.
- **Tests:** new in `tests/unit/data/test_gate.py`: `test_k3_licence_status_is_read_from_the_manifest` (6 cases: pending text, no review, PASS WITH CONDITIONS, PASS, FAIL, unrecognised wording; each also asserts `technical_pass` is True) and `test_k3_review_never_changes_the_technical_result` (no manifest vs PASS WITH CONDITIONS: identical requirements and technical result). `tests/unit/data/test_maze_manifest.py::test_gate_reports_planned_files_and_manifest_state` asserted the old fixed status string and failed on the first full run (1 failed, 1 443 passed); its assertion now checks that a freshly prepared manifest yields verdict `pending` in a status read from the manifest (same intent).
- **Gate rerun:** `python -m robocoord data gate --raw data/raw --out results/data_gate/rerun` (exit 0): K1 metadata only; K2 technical PASS (8 requirements); K3 technical PASS (5 requirements: encoding; 60/60 planned files valid; manifest reproduces 78 raw and 63 processed files; `fidelity.toml` hash current; selection and plan recorded), status "inspected; licence review PASS WITH CONDITIONS (from data/manifests/mazes.json, licence.review)". The 2026-12-01 report is unchanged: `results/data_gate/gate.md` `9abaf034…`, `gate.json` `4a4eb4b9…`.
- **E7 and E1-maze evidence (after all changes):** E7 records SHA-256 `8d049e5b62f964e0…` and E1-maze records `d195b0d293c8d911…`, both equal to their run metadata; `python -m robocoord.experiments.e7_analysis --out <scratch>` and `python -m robocoord.experiments.e1_maze_analysis --out <scratch>` reproduce `analysis.json` and `tables.md` byte for byte for both.
- **Data scenarios:** `python -m robocoord validate --scenario configs/scenarios/data_maze.toml` and `… data_nyc.toml` pass (maze 43 × 43, 980 free cells; NYC 32 × 32, 886 free cells); `simulate --seed` refuses 20 300 and 20 349 (E7), 20 549 (E5) and 20 410 (E6) for both files (exit 2, "held-out test block").
- **Full suite (final tree):** `pytest -q -p no:cacheprovider`: **1 444 passed, 1 skipped (POSIX-only), 62 deselected, 0 failed** (376 s). Issue 7 modules alone (`tests/unit/data`, `test_data_scenarios.py`, `test_e7.py`, `test_e7_analysis.py`, `test_e1_maze_analysis.py`, `tests/integration/test_review_findings.py`): 133 passed.
- **Quality gates:** `ruff check .` ✔; `mypy` ✔ (103 source files); `ruff format --check .` ✘ on one file outside Issue 7 (`tools/kaggle/stage2_probe_smoke.ipynb`, Kaggle-extension notebook, quote style; not modified here).
- **Documentation updated:** `06` (status rows, §1, §3, §3.1, §4.2–§4.7, §5 procedure and commands, §5.1 result, §6, new §6.1, §7); `03` (package tree, §5.2, §5.8, Appendix A `[data]` and `data_*.toml`); `05` (E1 and E7 design rows; E1-maze and E7 register rows; E5 and E6 marked as Issue #8); dated addenda in `docs/research/2026-12-01-e7-results.md` (§9) and `2026-12-01-e1-maze-results.md` (§7, plus a marked correction of the "5 %" sentence). Historical findings, records, run metadata, the protocol and the 2026-12-01 gate report are unchanged.

### V-24 — Issue #8 Phase A: optional viewer dependency, CI, mypy with and without pygame, E6 analysis path, `view` CLI (2026-12-03)
- **Scope (approved by the student 2026-12-03, Phase A only):** the `viz` optional extra `pygame-ce==2.5.8`; `requirements-lock-viz.txt` (add-on to the base lock); CI installs `.[dev,marl,viz]` in both jobs and the `quality` job runs mypy twice (with the extra, then after `pip uninstall -y pygame-ce`); a mypy override scoped to the modules `pygame` and `pygame.*` only (`ignore_missing_imports`; every other module keeps `strict`); `robocoord view` restored (the `view` parser and dispatch, identical to commit `f79a780`, restored in the working tree before this phase) with a guard that reports a missing `viz` extra as a configuration error (exit 2); `final_analysis_e6.analyse(recs, expected=None)`: the official CLI path still passes the E6 task list, while a call without it reports `missing_tasks` as "not checked" instead of reading the git-ignored checkpoint selections. `docs/03` §3.1, §3.3 and §3.4 updated. No experiment definition, record, result, Kaggle Stage 2 file or `docs/SESSION_HANDOFF.md` was modified; no Git operation was run by Claude.
- **Environment:** Windows 11 (build 26300), CPython 3.14.3, NumPy 2.4.6, SciPy 1.18.1, torch 2.15.0+cpu, pygame-ce 2.5.8 (SDL 2.32.10), ruff 0.17.5, mypy 2.4.1, pytest 9.2.0. PyPI lists pygame-ce 2.5.8 wheels for CPython 3.12, 3.13 and 3.14 on manylinux x86_64 and win_amd64 (read 2026-12-03); installation on Linux and on 3.12/3.13 is not verified locally (CI only).
- **Quality gates (working tree):** `ruff check .` ✔; `mypy` ✔ (103 source files, pygame-ce installed); `ruff format --check .` ✘ only on `tools/kaggle/stage2_probe_smoke.ipynb` (Kaggle Stage 2 extension, outside Issue #8, unchanged); with `--exclude tools/kaggle`: 308 files already formatted ✔.
- **mypy without pygame:** a scratch environment whose site-packages link every package of the project `.venv` except `pygame` and `pygame_ce-2.5.8.dist-info` (Windows directory junctions; nothing downloaded; `find_spec("pygame")` is None, NumPy 2.4.6 and torch 2.15.0+cpu present). `mypy --python-executable <scratch env>`: **no issues in 103 source files** ✔. Control with the project configuration disabled (`--config-file` empty, `--strict`): `src\robocoord\viz\app.py:193: error: Cannot find implementation or library stub for module named "pygame" [import-not-found]`, the error CI would have reported without the override.
- **Fast suite, clean copy** (every path of `develop` plus the Issue #8 files, working-tree bytes, so the `.gitattributes` CRLF rule for `tools/selection/block_c_analysis.py` is as checked out; no git-ignored `results/` content, no data, no checkpoints, no Kaggle Stage 2 files; `PYTHONPATH=<copy>/src`, `-p no:cacheprovider`):
  - with pygame-ce (project `.venv`): **1 401 passed, 45 skipped, 0 failed** (516 s);
  - without pygame (scratch environment above): **1 400 passed, 46 skipped, 0 failed** (476 s); the extra skip is `tests/unit/viz/test_viewer.py` (pygame not importable).
  - Skips are local data or checkpoints absent from a clean copy (including `test_final_tasks.py` lines 44 and 65 and `test_viewer.py` line 65: "local checkpoints not present") and one POSIX-only test.
- **Fast suite, working tree** (`pytest -q -p no:cacheprovider`, local data present): **1 445 passed, 1 skipped (POSIX-only), 0 failed** (451 s).
- **Long suite, working tree** (`pytest -m "slow or training or e2e"`): **62 passed, 0 failed** (352 s).
- **Fixed failure (audit F-02):** before this phase, `tests/unit/experiments/test_final_tasks.py::test_e6_analysis_runs_on_runner_records` failed without `results/` (`FileNotFoundError: results\dev6a\l1_selection\frozen\selections.json`, raised through `final_analysis_e6.analyse` → `final_tasks.e6_tasks` → `policies`). It now passes in the clean copy and additionally asserts `missing_tasks == "not checked"`.
- **New test:** `tests/unit/viz/test_viewer.py::test_view_without_pygame_is_a_configuration_error` (with `find_spec("pygame")` patched to None: `robocoord view` returns 2 and names `pip install -e ".[viz]"`).
- **Official E6 analysis unchanged:** `python -m robocoord.experiments.final_analysis_e6 results/final/e6/records.jsonl --out <scratch>` (exit 0; integrity: 1 760 ok, missing 0, duplicates 0, pairing errors 0, physical collisions 0) reproduces `results/final/e6/analysis/analysis.json` (`f2a9e4fc…`) and `tables.md` (`14cc1d02…`) **byte for byte**; the records (`c9809b47…`) and both stored files have the same SHA-256 before and after. Nothing under `results/final/` was written.
- **CLI smoke tests** (`SDL_VIDEODRIVER=dummy`, outputs in a scratch directory): `robocoord view --headless-steps 50 --record <trace> --screenshot <png>` exit 0 (trace: header + 50 step records); `robocoord view --replay <trace> --headless-steps 30 --screenshot <png>` exit 0; `view --controller mappo --policy-seed 3 --supervisor rsd --shield predictive --headless-steps 20` exit 0; in the environment without pygame, `robocoord view --headless-steps 5` prints `configuration error: viz: pygame-ce is not installed; install the viz extra: pip install -e ".[viz]"` and exits 2, and `robocoord simulate --scenario configs/scenarios/preemption.toml --planner astar --allocator auction` runs normally. The step rates printed by these smoke runs are not NFR-PERF-2 evidence (Phase B benchmark).
- **Not verified here:** the CI workflow changes have not run on GitHub yet. **The CI status of PR #19 is unconfirmed** until the student verifies it (audit Q10), so support for Python 3.12 and 3.13 rests on CI runs not seen by Claude. Coverage was not measured in this phase.
- **Issue #6 items recorded as not completed (student decision 2026-12-03, audit Q11):** RRT\* in training (measured as borderline in V-17, never added) and a revision of the completion-first checkpoint selection rule are **not implemented / not completed**. `docs/07` is updated accordingly in the documentation phase.

### V-25 — Issue #8 Phase B: viewer overlays and legend, startup errors, demo set, occupied-goal scenario, NFR-PERF-2 benchmark (2026-12-03)
- **Scope (approved by the student 2026-12-03, Phase B only; Q1–Q5 as recommended):** `viz/frames.py`: overlay fields filled identically live and in replay (deviations = robots with a T3 planner call, model §9.3; shield interventions per robot; map-event cells relative to the initial map; number of priority levels), a viewer-wide refusal of the E5/E6/E7 test seeds (the loader's rule, `final_eval.TEST_BLOCKS`), unknown levels reported as scenario errors, the demo-set loader and the local-data / checkpoint availability checks; `viz/app.py`: map-event cells, priority-coded task markers (fill light → dark, level number on cells ≥ 16 px; border = assigned robot), shield squares, dashed deviation rings, a legend of every symbol, "delivered so far" instead of "completion", startup errors raised before any window opens; `cli.py`: `view` startup failures reported as `viewer error: …`, exit 2; new `viz/bench.py` (NFR-PERF-2 benchmark), `configs/demo/demo_set.toml`, `configs/scenarios/occupied_goal.toml`; docs `03` (ADR-7 corrected to the trace actually written, §5.8 viewer, §10 layout) and `05` (X-9 row, NFR-PERF-2 register row). The engine, planners, allocators, controllers, supervisor, shield, trace format, experiment definitions and every result under `results/final/` are unchanged; no algorithm was tuned. No Git operation was run by Claude.
- **Environment:** Windows 11 (build 26300), Intel i7-1355U (12 logical CPUs), CPython 3.14.3, NumPy 2.4.6, torch 2.15.0+cpu (10 threads, the default), pygame-ce 2.5.8 (SDL 2.32.10), ruff 0.17.5, mypy 2.4.1, pytest 9.2.0.
- **Defect found and fixed during the phase:** a trace closed before the end of its episode replayed as "completed" (the last replayed frame was marked done unconditionally). A replay is now complete only when the trace holds the engine's end-of-episode `summary` record (`ReplaySession.complete`); new test `test_a_trace_closed_mid_episode_replays_as_not_completed`.
- **Startup errors (CLI, exit code and stderr checked):** `view --scenario configs/scenarios/data_maze.toml --seed 20300` and `view --seed 20500` → `viewer error: ScenarioError: seed: seed … lies in the held-out test block E7 / E5 …`; `--scenario level:nope` → unknown level; a missing scenario file; `--controller baseline --supervisor rsd` → `ValueError: R+S+D applies to learned controllers only`; `--replay` of a missing file → `FileNotFoundError`; `--replay` of a file that is not a trace → `ValueError: … not a robocoord trace`. Every case exits 2 with one line and no traceback; previously these ended in `AssertionError` (`app.py`).
- **Live = replay, overlays included:** frame by frame identical deviations, shield interventions, map-event cells and priority levels on `level:full` (baseline; map-event cells in 81 of 202 frames), `shield_corridor.toml` (reference follower + predictive shield; shield interventions in 37 of 41 frames), `planning_detour.toml` (map events in 77 of 81 frames) and `level:full` seed 10 021 with MAPPO seed 3 (T3 deviations in 67 of 267 frames).
- **Occupied-goal scenario (`configs/scenarios/occupied_goal.toml`, two disconnected lanes):** under all eight non-learned combinations (A\*/RRT\* × auction/sequential × baseline/reference) task 0 is delivered after endpoint recovery parks the idle robot off its drop-off (`parking_completed` 1), and task 1 is never delivered because a one-waypoint patrol obstacle holds its drop-off (`blockages_persistent_obstacle` 1, `unresolved_obstacle_at_end` 1), the documented G26 limitation. 0 physical collisions.
- **Visual check:** headless screenshots (1 200 × 820) of every demo scenario, live and replayed, and of MAPPO deviations, shield interventions and the priority conflict, inspected by Claude: legend present; every overlay type drawn where it occurs; replay states that reference paths are not stored.
- **Quality gates (working tree):** `ruff check .` ✔ and `ruff format --check .` ✔ with `--exclude tools/kaggle` (311 files; the only finding without the exclusion is the unchanged Kaggle Stage 2 notebook); `mypy` ✔ (104 source files); mypy against the pygame-free scratch environment (V-24 method) ✔ (104 source files).
- **Fast suite:** clean copy (HEAD `aa7a049` tree plus the Phase B files, no git-ignored data or checkpoints): with pygame-ce **1 434 passed, 51 skipped, 0 failed** (359 s); without pygame **1 418 passed, 67 skipped, 0 failed** (327 s). Skips carry their reasons: maze and NYC demos ("local data not present", with the preparation command), learned controllers ("local checkpoints not present"), pygame-only tests without pygame, one POSIX-only test. Working tree (local data and checkpoints present): **1 484 passed, 1 skipped (POSIX-only), 0 failed** (646 s).
- **Long suite (working tree):** **62 passed, 0 failed** (278 s).
- **NFR-PERF-2 benchmark:** `python -m robocoord.viz.bench --out results/viz_bench/2026-12-03` (22:43:43–23:01:07; no other workload): 8 demo scenarios × 37 configurations = **296 runs: 296 ok, 0 skipped, 0 errors, 0 capped**, every episode to its end (53 825 measured steps; `records.jsonl` SHA-256 `89add14cb7124a0c…`). Each measured step is one simulation step plus one full render to an off-screen 1 200 × 820 surface (screen copy and window events excluded). **Criterion (episode-mean ≥ 10 steps/s) met in 296 of 296 runs.** Slowest: MADQL (seed 2) + RRT\* on the full-dynamics level, 10.3 steps/s (auction; median 95.9 ms, p95 176.2 ms, max 295.3 ms, 196 of 400 steps over 100 ms) and 10.4 (sequential); MADQL + RRT\* on NYC 11.2 (max 700.9 ms). Lowest per planner × controller: A\* 142.2–160.7; RRT\* baseline 27.7, reference 27.6, MAPPO 19.3, IPPO 18.8, MADQL 10.3. Over all runs 2 082 steps (3.9 %) in 117 runs took more than 100 ms. **Limitations:** measured **on battery power** (`env.json`: `ac_power` false), one machine, one seed per demo, off-screen rendering; MADQL + RRT\* meets the criterion only at the limit, and individual RRT\* steps can stall the display. These are reported, not tuned.
- **Evidence unchanged:** `results/final/e5/records.jsonl` `ed80063a…`, `e6/records.jsonl` `c9809b47…`, E5 `analysis.json` `b84903f0…`, E6 `analysis.json` `f2a9e4fc…` and `tables.md` `14cc1d02…` hash as before.
- **Not verified here:** the CI run of these changes (the student pushes); a windowed (on-screen) benchmark; Linux and Python 3.12/3.13 locally. PR #19's CI status remains unconfirmed (V-24).

### V-26 — Issue #8 Phase C: E5/E6 results, analysis outputs and figures tracked as deliverables; deterministic SVG clip-path ids (2026-12-03)
- **Scope (approved by the student 2026-12-03; Q1–Q5 as recommended, plus options A + B after the SVG mismatch below):** the existing E5/E6 deliverables are tracked unchanged in place (22 files: `results/final/{e5,e6}/figures/` SVG, CSV and `SOURCES.md`; `analysis/{analysis.json,tables.md}`; `ANALYSIS_VERSIONS.md`; `records.sha256`) through a narrow `.gitignore` exception and `-text` rules in `.gitattributes`; `tools/figures/svgplot.py` numbers clip paths per figure instead of using `id(self)`; new `tests/tools/test_final_figures.py`; `docs/03` ADR-9 and the `docs/05` E5/E6 register rows (facts only; interpretation and H1–H6 belong to the documentation phase). No record, analysis, figure, experiment definition or protocol was modified or regenerated in place; all regeneration ran in scratch directories. No Git operation was run by Claude.

**Part 1 — Original experiment provenance (from the stored files only; nothing reconstructed).**
- **E5:** started 2026-11-30 19:20:46+01:00, finished 23:08:38+01:00 (`results/final/e5_started.txt`); run log `{"skipped_existing": 0, "ok": 9750}`, `exit 0` (`e5_run.log`); 9 750 records, SHA-256 `ed80063a8294ec4e2ed1ec37fd3b14c49dd8124b16bd16465c82d970386afb8a` (`records.sha256`). Analysis versions (`ANALYSIS_VERSIONS.md`): v1 (episode-pair unit, 2026-11-30, superseded), the audit (2026-11-30), v2 (test-seed unit, 2026-12-01, current; documentation update C1/C2 with byte-identical numbers).
- **E6:** started 2026-12-01 00:07:24+01:00, finished 00:33:39+01:00; run log `{"skipped_existing": 0, "ok": 1760}`, `exit 0`; 1 760 records, SHA-256 `c9809b47042bb39e2f5ca80a7dd58267720e45489be62847a1b589eec57187ae`; analysis v1 (2026-12-01 00:35, superseded) and v2 (2026-12-01, current).
- **Not recorded at execution time:** unlike E7 (`run_metadata.json`), E5 and E6 have no run metadata or environment file; the exact command line, the Python and library versions and the code version are not stored, and the code was not committed when they ran. These gaps are stated, not filled.
- **Figures as stored (v2):** written by `tools/figures/final_e5.py` and `final_e6.py` with the then `svgplot.py`, whose clip-path ids were `c` + `id(self)` (a CPython memory address of the axes object), i.e. process-dependent. The stored files are CRLF (written on Windows).

**Part 2 — Verification on 2026-12-03 (Phase C, on `6ab2bd6`; Windows 11, CPython 3.14.3, NumPy 2.4.6, torch 2.15.0+cpu).**
- **Inputs:** `records.jsonl` SHA-256 equals `records.sha256` and the value in `figures/SOURCES.md` (E5 and E6); `analysis/analysis.json` equals `SOURCES.md` (E5 `b84903f0…`, E6 `f2a9e4fc…`).
- **Analyses:** `python -m robocoord.experiments.final_analysis results/final/e5/records.jsonl --out <scratch>` and `python -m robocoord.experiments.final_analysis_e6 results/final/e6/records.jsonl --out <scratch>`: `analysis.json` and `tables.md` **byte-identical** to the stored v2 files (E5 and E6).
- **Figures, first regeneration (generator as committed in `6ab2bd6`):** `python tools/figures/final_e5.py --out <scratch>` and `final_e6.py --out <scratch>` produced the same 14 files; the 5 CSVs and both `SOURCES.md` were byte-identical, **all 7 SVGs differed**. Every differing line (2, 2, 2 and 4 lines in the E5 SVGs; 4, 4 and 8 in the E6 SVGs) is a `<clipPath id="c…">` element or its `clip-path="url(#c…)"` reference, e.g. stored `id="c2052990412064"` vs regenerated `id="c1689814198448"` in `e5_f1_completion.svg`. Phase C was stopped and the difference reported; the student approved options A (track the stored SVGs unchanged) and B (fix the generator).
- **Generator fix (B):** `tools/figures/svgplot.py`: `Axes.render(clip_id="c0")` and `Figure.svg` passes `c0`, `c1`, … per axes in drawing order (3 changed code lines plus a docstring). Each SVG is a separate document (the overview page embeds them with `<img>`), so ids need only be unique within one file. No other plotting logic changed; no other tool was modified.
- **Determinism after the fix:** the E5 and E6 figures generated twice into two scratch directories are **byte-identical** (all 14 files). In every SVG the clip ids are unique (`c0`; `c0`,`c1`; up to `c0`–`c3`) and every `url(#…)` resolves to one of them.
- **New vs stored originals:** after renaming **only** the `<clipPath id="c<digits>">` values and their `url(#c<digits>)` references in order of appearance (any reference without a matching id would raise), all 7 SVGs are identical to the stored ones; every raw differing line is a clip-path line. The 5 CSVs and both `SOURCES.md` are byte-identical. **The stored SVGs keep their original (memory-address) ids and are tracked unchanged**; a future regeneration differs from them in those ids only.
- **Independent cross-checks:** `e5_outcomes.csv` (13 rows; episodes, seeds, pooled completion Σ delivered / Σ released, flow episodes, delivered-only flow time, conflicts per episode) recomputed from the records by separate code: 0 mismatches; `e5_f1_completion.csv` (9 rows) and `e5_h6_ro.csv` (9) vs `analysis.json` `f1` / `h6`: 0 field mismatches; `e6_outcomes.csv` (88 rows) and `e6_scaling.csv` (8) vs the E6 `analysis.json`: 0. Every SVG parses as XML and every CSV has a constant column count.
- **Episodes:** the 15 stratified episodes of the audit sample (11 E5: baseline, reference, MADQL, MAPPO, IPPO; OFF, R+S+D and shield; 4 E6) re-run with the current code: **15 of 15 identical** to the stored records in every field except timings.
- **Tracking (`.gitignore`, `.gitattributes`):** with `pathspec` 1.1.1 (`GitIgnoreSpec`) and a Git-like walk that never enters an ignored directory, the committed and the new `.gitignore` were compared over the whole working tree: **exactly the 22 approved files** become trackable, none stops being trackable, and no other file under `results/` or `data/` becomes trackable (records, `analysis_v*`, `figures_v*`, the audit, smoke runs, logs, E7, E1-maze, `results/training`, `results/viz_bench`, `data/raw`, `data/processed` stay ignored). `.gitattributes`: the committed rules are kept verbatim; the 8 new `-text` patterns match exactly those 22 files and no committed file.
- **Regression test:** `tests/tools/test_final_figures.py` (2 tests: an `svgplot` figure built twice is byte-identical with ids `c0`, `c1` that resolve; `final_e6.py` run twice on a tiny analysis of 4 runner episodes on validation seeds 10 020–10 021 gives byte-identical output and a `SOURCES.md` naming both inputs). 2 passed in the working tree and in a clean copy without `results/` (with and without pygame); **2 failed** with the generator as committed in `6ab2bd6` (control), so the test detects the defect.
- **Quality gates:** `ruff check .` ✔, `ruff format --check .` ✔ (318 files, `--exclude tools/kaggle`), `mypy` ✔ (104 source files). **Fast suite (working tree): 1 486 passed, 1 skipped (POSIX-only), 0 failed** (414 s).
- **Stored files unchanged:** SHA-256 of all 53 files under `results/final/e5` and `results/final/e6` taken before Phase C and after all checks: identical.
- **Not verified here:** a checkout on Linux (the `-text` rules are checked by pattern, not by a Linux checkout); CI.

### V-27 — Issue #8 Phase D: committed median policies, checkpoint resolution, `simulate --supervisor`, learned-controller text-output fix, end-to-end matrix (2026-12-04)
- **Scope (approved by the student 2026-12-03/04; Q1–Q5 as recommended; the text-output fix and the D1/D2 handling approved separately):** `models/` (byte-exact copies of the three median-validation checkpoints and their sidecars, `manifest.json`, `README.md`) and the `.gitattributes` rule `models/* -text`; `viz/frames.py`: median seeds resolve to `models/`, other seeds only to the local training results, never substituted; `cli.py`: `simulate --supervisor off|rsd` (default `off`) and the text-summary fix; tests; `docs/03` (ADR-9 models, §5.8 CLI, D1/D2). Starting point: commit `2c277cc` (Phase C), verified present. `final_tasks.py`, experiment definitions, E5/E6 task identities, records, analyses, figures, protocol and trace format are unchanged; `.gitignore` is unchanged. No Git operation was run by Claude.
- **Environment:** Windows 11 (build 26300), CPython 3.14.3, NumPy 2.4.6, torch 2.15.0+cpu, pygame-ce 2.5.8, ruff 0.17.5, mypy 2.4.1, pytest 9.2.0.
- **Committed policies (sources only read; SHA-256 of each source `.pt` and sidecar identical before and after copying):**
  - `models/madql_seed2.pt` 636 401 B `c66bd8c2d606e70586e639027d5a15987b302e799bfe022e060034d9524f6856` ← `results/training/madql_seed2/best.pt`; sidecar 3 974 B.
  - `models/mappo_seed3.pt` 636 829 B `6b00a5a5cbcba78ffcf912e22e13a563a2e17f45d05dc5df537f188c1c73f6db` ← `results/training/mappo_seed3/checkpoints/step_00500000.pt`; sidecar 4 549 B.
  - `models/ippo_seed3.pt` 636 829 B `63214e5f676719010aba4190b942b7339332492497aefe8e388f19a6beebbb29` ← `results/training/ippo_seed3/checkpoints/step_00500000.pt`; sidecar 4 551 B.
  - Each sidecar's `sha256` and `file_bytes` equal its weights; every ADR-9 field is present. The weights are one network's `state_dict` (keys `0.weight` … `4.bias`; no optimiser, critic or replay state), each < 5 MB. Loading: `checkpoint.load_inference` checks the SHA-256 against the sidecar and uses `torch.load(..., weights_only=True)`; no unsafe deserialisation was added.
  - **Selection (from the stored records, recorded in `manifest.json` with the records' SHA-256):** MADQL block-A completion 0.7151 / 0.6352 / 0.6310 → seed 2 (`best.json` `validation.key`); MAPPO block-S completion at the selected step 0.9928 / 0.9881 / 0.9888 → seed 3; IPPO 0.9878 / 0.9893 / 0.9881 → seed 3 (`results/dev6a/l1_selection/frozen/selections.json`, SHA-256 `8eaa148a…`). Identical to protocol Revision 4 §2 and `final_tasks.MEDIAN_SEED`.
  - **Manifest verification:** every listed path exists; sizes and SHA-256 of all 6 files equal the manifest; each copy is byte-identical to its source.
- **Pre-existing defect found and fixed (approved 2026-12-04):** `simulate` with `--controller madql|ppo` in text mode ended with `KeyError: 'controller'` (`cli.py` `format_extra`) after the episode, exit 1, because the learned controllers' statistics carry no `controller` key; reproduced with the `src/` tree of commit `2c277cc` (ppo: exit 1, trace complete with 14 lines; madql: exit 1, 122 lines). Fix: the summary line takes the controller name from the run when the statistics have none. Output comparison of `2c277cc` vs the fixed code (stdout and exit code byte-identical): 24 rule-based text runs (preemption, occupied_goal, planning_detour × A\*/RRT\* × auction/sequential × baseline/reference), 16 learned JSON runs (preemption, occupied_goal × A\*/RRT\* × auction/sequential × madql/ppo), 3 further text runs (scripted demo, corridor, random): **43 of 43 identical**.
- **`simulate --supervisor`:** `rsd` runs with MADQL and MAPPO/IPPO (`--json` shows `extra.supervisor.mode = "R+S"` and the deadlock resolver in `extra.planning`; without the option neither is present); `--controller baseline|reference --supervisor rsd`, `--supervisor rsd --deadlock off` and `--supervisor rsd` without `--allocator` are configuration errors (exit 2). Traces with `--supervisor off` are byte-identical to traces without the option (baseline, reference, MAPPO).
- **End-to-end matrix (separate processes, seed 10 020; learned policies from `models/`):** scenarios `preemption`, `planning_detour`, `occupied_goal`, and locally `data_maze` and `data_nyc` (their processed data present on this machine) × A\*/RRT\* × auction/sequential × baseline, reference, MADQL s2, MAPPO s3, IPPO s3 (20) + R+S+D for the 3 learned controllers (12) = **160 configurations**: `simulate --trace` and `view --record` (headless) all exit 0; every `simulate` trace replays completely in the viewer (frames = steps + 1, summary present). Not run: the `level:` demo scenarios through `simulate` (it takes scenario files only; they run in the viewer, V-25).
- **`simulate` vs viewer traces (Q4: stopped, reported, documented without code change on the student's decision):** 0 of 160 byte-identical, for two reasons. **D1 (reporting only):** `simulate` records the controller's statistics (`metrics.extra.controller`) in the trace summary; the viewer, like the evaluation runner, does not. All 80 A\* configurations have identical header and step records and differ only in this field. **D2 (RRT\* budget default):** `simulate` without `--rrt-iterations` uses the library default of 2 000 iterations, the viewer and the evaluation runner 1 000; with `simulate --rrt-iterations 1000`, **80 of 80 RRT\* configurations** have identical header and step records and summaries identical apart from D1. Documented in `03` §5.8; defaults unchanged.
- **Clean clone without `results/`:** a copy of HEAD plus the Phase D files with **no `results/` directory** (none was created by any run or test): the median seeds resolve to `models/madql_seed2.pt`, `models/mappo_seed3.pt`, `models/ippo_seed3.pt`; `simulate` with each policy, R+S+D off and on, exits 0 (6 runs) and names the controller; `view --supervisor rsd` with each policy runs and its recording replays; a non-median seed (`view --controller mappo --policy-seed 1`) exits 2 with `viewer error: FileNotFoundError: … selections.json` (reported, not replaced).
- **Quality gates (working tree):** `ruff check .` ✔ and `ruff format --check .` ✔ (322 files, `--exclude tools/kaggle`); `mypy` ✔ (104 source files); mypy against the pygame-free environment (V-24 method) on the clean copy ✔ (104 source files).
- **Fast suite:** no `results/` at all, with pygame **1 463 passed, 49 skipped, 0 failed** (458 s); without pygame **1 447 passed, 65 skipped, 0 failed** (812 s); clean clone with the tracked `results/` deliverables only, with pygame **1 463 passed, 49 skipped, 0 failed** (766 s). The learned-controller viewer and demo tests now **run** there from `models/`; the remaining skips state their reasons (stored training results, local Kaggle data, the full checkpoint set needed by the E5/E7 task lists, pygame absent, POSIX only). Working tree (local data and checkpoints present): **1 511 passed, 1 skipped (POSIX-only), 0 failed** (379 s).
- **Long suite (working tree):** **62 passed, 0 failed** (222 s).
- **New/changed tests:** `tests/unit/marl/test_models.py` (manifest, hashes, sizes, sidecars, inference-only keys, median rule, safe loading, resolution without substitution), `tests/integration/test_cli_supervisor.py`, `tests/integration/test_cli_learned_text.py` (MADQL and PPO in text mode: exit 0, controller named, trace complete with its summary); `tests/unit/viz/test_viewer.py` and `test_demo_set.py`: learned-controller tests skip on the committed models (with a torch check) instead of the local results; the E5/E7 task-list skips are unchanged.
- **Earlier deliverables unchanged:** the 53 stored files under `results/final/e5` and `e6` hash as in the Phase C snapshot; no Phase A–C file other than the listed `cli.py`, `frames.py`, the two viewer tests, `docs/03` and `.gitattributes` (append-only) changed.
- **Not verified here:** CI; a Linux checkout; Python 3.12/3.13 locally; the `simulate` path for the `level:` scenarios (not supported by `simulate`). PR #19's CI status remains unconfirmed (V-24).

### V-28 — Issue #8 Phase E: final verification (complete 2026-12-04; commit `4b28466`, CI run #80)
- **Status:** consolidated record of Phase E (verification only; no feature, algorithm, experiment or configuration change). **Phase E is complete:** the student reviewed this entry and committed the Phase E changes as `4b2846682a60baec74f05082b4cd7d44d1b38c59` ("chore(verification): finalize Issue #8 Phase E evidence"), and CI run #80 on that commit passed all 5 jobs (task E1). Phase F documentation work is listed separately at the end; it is not part of these results.
- **Labels:** the Phase E tasks are numbered E1–E8 (verification tasks of Issue #8). The experiments use the same labels with other meanings (experiment E5 = full system, E6 = scalability, E7 = Kaggle data, Issue #7). In this entry "task E*n*" always means the Phase E task and "experiment E*n*" the experiment.
- **Starting point:** branch `feature/visualisation-evaluation` at `d2b0770` (Phase D, V-27). Phase E changes, committed by the student in `4b28466` (parent `d2b0770`; the commit changes exactly these four files): `tests/unit/planning/test_astar.py` and `docs/04-algorithms.md` §2.3 (AC-2), `docs/05-testing-and-evaluation.md` (task E7) and this entry. No source code, configuration, result or benchmark record was changed. No Git operation was run by Claude (the commit was read from `.git` without the `git` executable). This final update of the entry, recording the commit and run #80, was made after `4b28466` and is not part of it.
- **Phase E task summary:**

| Task | Content | Result | Evidence |
|---|---|---|---|
| E1 | CI evidence for the Phase A–D commits and the Phase E commit | **Complete.** Runs #76–#79: 20 of 20 jobs succeeded; 16 test jobs, 0 failed, 0 errors. Run #80 on the Phase E commit `4b28466`: 5 of 5 jobs succeeded; fast tests 1 465 passed / 48 skipped on each Linux job and 1 463 / 49 on Windows, 0 failed, 0 errors | task E1 below |
| E2 | Fresh-clone verification | **Complete.** 1 463 passed, 49 skipped, 62 deselected, 0 failed; 4 CLI checks exit 0; clone unchanged | task E2 below |
| E3 | Local gates, suites and coverage | **Complete.** *Baseline at `d2b0770`* (600 BFS cases): gates clean (the format check flags only one untracked out-of-scope file); fast 1 511 passed, 1 skipped; long 62 passed; 0 failed; coverage targets met. *Separate working-tree run after the AC-2 increase to 1 000 BFS cases:* fast 1 511 passed, 1 skipped, 0 failed (no coverage, long suite or full gates). The committed state passed CI run #80 (gates and fast suite) | task E3 below |
| E4 | Cross-cutting tests X-1…X-13 mapped | **Complete, with gaps:** X-1 incomplete; X-3 and X-8 not tagged | task E4 below |
| E5 | Reproducibility on the final code | **Complete.** All analyses byte-identical; figures identical up to SVG clip ids; 15 of 15 sampled episodes identical | task E5 below |
| E6 | AC-1…AC-13 evidence audit | **Complete.** 9 verified (AC-2 and AC-10 confirmed by CI run #80); 3 partially verified; 1 not verified | table below; AC-2 record |
| E7 | NFR-PERF-2 on mains power | **Complete as an evidence-gathering task; outcome partially verified.** Battery 296/296 (V-25), mains 294/296; cause and repeatability of the mains-run slowdown inconclusive | task-7 record below; `05` |
| E8 | Documentation consistency audit | **Complete.** 22 findings: 12 genuine, 2 historical/intentional, 5 planned Phase F work, 3 not documentation defects; nothing fixed | task-8 record below |

- **Task E1 — CI evidence** (read-only: GitHub REST API, and the job logs read through the student's own signed-in browser session; no credential handled by Claude). Workflow `tests` (`.github/workflows/tests.yml`), event `push`, branch `feature/visualisation-evaluation`, attempt 1, conclusion success; each run's commit SHA equals the local commit. Run pages: `https://github.com/drennitaj06/DrenNitaj_AI-Powered_Multi-Robot_Coordination_in_Dynamic_Environments/actions/runs/<run id>`.

| Run | Commit | Run id | Jobs | Fast tests, passed / skipped / failed + errors: each Linux job (3.12, 3.13, 3.14); Windows 3.14 |
|---|---|---|---|---|
| #76 | `aa7a049` (Phase A) | 47201948438 | 5 / 5 success | 1 403 / 44 / 0; 1 401 / 45 / 0 |
| #77 | `6ab2bd6` (Phase B) | 47214456336 | 5 / 5 success | 1 436 / 50 / 0; 1 434 / 51 / 0 |
| #78 | `2c277cc` (Phase C) | 47220642950 | 5 / 5 success | 1 438 / 50 / 0; 1 436 / 51 / 0 |
| #79 | `d2b0770` (Phase D) | 47344930115 | 5 / 5 success | 1 465 / 48 / 0; 1 463 / 49 / 0 |
| #80 | `4b28466` (Phase E) | 47380774512 | 5 / 5 success | 1 465 / 48 / 0; 1 463 / 49 / 0 |

  - The `lint, format, types` job passed in all four runs, including both mypy steps (with and without the `viz` extra). Every test job: pytest 9.2.0, 62 tests deselected (long suite); Python 3.12.16, 3.13.18, 3.14.10. Windows runs one test fewer (a POSIX-only test).
  - Warnings: run #79's Linux jobs report a `DeprecationWarning` from `multiprocessing` (fork in a multi-threaded process; 4 on 3.12 and 3.13, 2 on 3.14), raised by tests that start worker processes; not failures. Each job carries one annotation, GitHub's Node.js 20 deprecation notice for `actions/checkout@v4` and `actions/setup-python@v5`.
  - **Run #80** (Phase E commit `4b2846682a60baec74f05082b4cd7d44d1b38c59`; push to `feature/visualisation-evaluation`, attempt 1; 2026-12-04 16:52:19–17:07:04 UTC, 14 min 45 s; conclusion success; read from the public REST API): all 5 jobs and every step succeeded — in `lint, format, types` (job 145207966374) `Ruff lint`, `Ruff format` and both mypy steps; in each test job the install, the CPU-only PyTorch check and `Fast test suite` (jobs: ubuntu 3.12 145207967124, 3.13 145207966976, 3.14 145207966991; windows 3.14 145207966882). This run includes the AC-2 1 000-case test. **Job logs** (read afterwards through the student's own signed-in browser session; only the summary, collection, warning and annotation lines were copied): Linux 3.12.16, 3.13.18 and 3.14.10 each collected 1 575 items, 62 deselected, 1 513 selected → **1 465 passed, 48 skipped** (383.63 s, 525.54 s, 370.35 s); Windows 3.14.10 collected 1 574, 62 deselected, 1 512 selected → **1 463 passed, 49 skipped** (758.83 s); **0 failed and 0 errors** in every job; pytest 9.2.0. The counts equal run #79's, as expected: the AC-2 change raises the number of instances inside an existing test and adds no test. `lint, format, types`: `All checks passed!`, `320 files already formatted`, and mypy `Success: no issues found in 104 source files` with and without the `viz` extra. Warnings: the Linux jobs report the `multiprocessing` fork `DeprecationWarning` (4 on 3.12 and 3.13, 2 on 3.14), as in run #79; the Windows job reports none. Each of the 5 jobs carries the Node.js 20 deprecation annotation for `actions/checkout@v4` and `actions/setup-python@v5`.
  - **Not covered:** PR #19's CI status (V-24) was not checked.
- **Task E2 — fresh clone** made by the student with GitHub Desktop (`…\Project\E2-Fresh-Clone\DrenNitaj_AI-Powered_Multi-Robot_Coordination_in_Dynamic_Environments`, branch at `d2b0770`, 422 files). Run without modification; the environment, outputs and Hypothesis store were outside the clone (`HYPOTHESIS_STORAGE_DIRECTORY`, shown by a control run to redirect the writes).
  - **Checkout:** 422 committed files, 0 content differences, 0 missing, 0 extra; the byte-exact (`-text`) files, the LF-frozen files and `tools/selection/block_c_analysis.py` (CRLF; SHA-256 equal to `BLOCK_C_ANALYSIS_SHA256`) as required.
  - **Install:** Python 3.14.3, pip 25.3; `pip install -r requirements-lock-marl.txt -r requirements-lock-viz.txt` (29 pinned packages); `pip check` clean; torch 2.15.0+cpu, pygame-ce 2.5.8.
  - **Fast suite** (with pygame-ce): `pytest -p no:cacheprovider -q -rfs` → **1 463 passed, 49 skipped, 62 deselected, 0 failed** (645 s), equal to CI run #79's Windows job. Every skip states its reason (stored results, local checkpoints or Kaggle data absent; one POSIX-only test).
  - **CLI:** `simulate` with the baseline (3/3 delivered, 0 collisions, trace written); `simulate --controller ppo --checkpoint models/mappo_seed3.pt --supervisor rsd` (3/3, 0 collisions); `load_inference` on the three committed models (checksums equal their sidecars); `view --controller madql --policy-seed 2 --headless-steps 30 --record … --screenshot …`. All exit 0.
  - **Integrity:** hash snapshots before and after, 422 files: 0 added, removed or changed; HEAD and branch ref unchanged.
  - **Not covered:** the AC-2 1 000-case test (the clone has the 600-case version; the committed test ran in CI run #80 instead); a run without pygame; Linux.
- **Task E3 — gates, suites, coverage.** Two separate runs, kept apart. Both: Windows 11, CPython 3.14.3, ruff 0.17.5, mypy 2.4.1, pytest 9.2.0.
  - **Baseline evidence at commit `d2b0770`** (no tracked file modified; `tests/unit/planning/test_astar.py` with `N_UNIT` = 600 BFS cases; coverage 7.17.3).
    - `ruff check .` clean. `ruff format --check .` reports only the untracked Kaggle Stage 2 notebook `tools/kaggle/stage2_probe_smoke.ipynb` (outside the project; CI never sees it); with `--exclude tools/kaggle`, 322 files formatted. `mypy src/robocoord`: 0 issues in 104 files, with and without pygame.
    - Fast suite with coverage: **1 511 passed, 1 skipped (POSIX-only), 0 failed** (604 s). Long suite (`-m "slow or training or e2e"`, coverage appended): **62 passed, 0 failed** (346 s).
    - Coverage (fast + long, `--cov-branch`; the `05` §A.4 targets are line coverage): core 97.5 %, sim 97.5 %, planning 98.4 %, allocation 99.5 % (target ≥ 90 %: met); overall 92.0 % lines (target ≥ 80 %: met), 85.1 % branches. Lowest package: experiments, 79.8 % lines; its analysis modules are checked mainly by byte-identical reproduction (task E5). Tests run in subprocesses are not measured.
  - **Later working-tree run after the AC-2 increase** (uncommitted change `N_UNIT` 600 → 1 000 BFS cases; 2026-12-04 16:25:29–16:43:08): `pytest -p no:cacheprovider -q -rfs` with `SDL_VIDEODRIVER=dummy` → **1 511 passed, 1 skipped (POSIX-only), 0 failed**, 62 deselected, 1 055.33 s, without coverage (AC-2 record below). The count equals the baseline's because the change raises the number of instances inside an existing test and adds no test. On the changed file only, `ruff check` and `ruff format --check` were clean. Not re-run on the working tree: the long suite, coverage, mypy and the repository-wide gates. The change was then committed (`4b28466`); CI run #80 passed lint, format, both mypy runs and the fast suite on Linux 3.12, 3.13, 3.14 and Windows 3.14 (task E1).
- **Task E4 — cross-cutting tests** (`05` §A.3; all passing in task E3): X-2, X-4 to X-7 and X-9 to X-13 are covered by named tests. X-3 (`tests/unit/scenario/test_scenario.py` and others) and X-8 (`tests/unit/data/*`) are covered but not tagged by ID. **X-1 is incomplete:** determinism is covered piece by piece (engine, baseline, allocation, resolver, endpoint recovery, shield, CLI matrix, MADQL learned-controller traces, two-process end-to-end test), but there is no single full-matrix test, no trace-determinism test for the PPO controller and no trace-level determinism test with R+S+D enabled. A record-level repeat with `R+S` and the resolver exists (`tests/integration/test_madql_nstep_training.py`), and the task-E5 episode re-runs include R+S+D episodes. Gaps reported, not fixed.
- **Task E5 — reproducibility** (outputs to a scratch directory only): the experiment E5, E6, E7 and E1-maze analyses (`analysis.json`, `tables.md`) are **byte-identical** to the stored ones. E5/E6 figures: 5 CSVs and both `SOURCES.md` byte-identical; all 7 SVGs identical after normalising only the clip-path ids (V-26). **15 of 15** sampled E5/E6 episodes identical apart from timings. Records: E5 `ed80063a…`, E6 `c9809b47…` and E7 `8d049e5b…` equal their `records.sha256`; E1-maze `d195b0d2…` equals its run metadata. All 113 files under `results/final` and `results/experiments/e1_maze` unchanged; the 22 tracked `results/final` deliverables and the 8 `models/` files byte-identical to their committed versions. Observation: the 30 tracked `results/figures/overview/*` files equal their committed versions only after line-ending normalisation (no `-text` rule; task-8 item 17).
- **Task E6 — project acceptance criteria** (`01` §9 wording, authoritative; read-only audit of the development repository):

| AC | Criterion (short) | Status | Evidence | Gap |
|---|---|---|---|---|
| AC-1 | A\*, RRT\*, MADQL, PPO and the auction selectable via CLI and UI | **Verified** | `cli.py` (`simulate --planner/--allocator/--controller/--checkpoint`); `tests/integration/test_x4_matrix.py`; `view` options and keys, `tests/unit/viz/test_viewer.py`; Phase D 160-configuration matrix (V-27); task E2 CLI checks | A clean clone holds only the three median policies; other seeds need local training results (reported, never substituted) |
| AC-2 | A\* optimal: equals BFS on ≥ 1 000 random grids | **Verified** | `tests/unit/planning/test_astar.py` with `N_UNIT` = 1 000: 820 solvable instances at the optimal BFS cost, 180 correctly reported unreachable (AC-2 record below); `04` §2.3; committed in `4b28466` and passed in CI run #80 on Linux 3.12, 3.13, 3.14 and Windows 3.14. Supporting: experiment E1a (2 800 queries) and E1-maze (1 000/1 000 BFS-optimal, V-23) | — (runs #76–#79, task E2 and V-4 ran the earlier 600-case version; V-4 stays the historical record) |
| AC-3 | RRT\* paths valid, best cost non-increasing, tree invariant, k-d index = brute force | **Verified** | `tests/unit/planning/test_rrtstar.py::test_paths_valid_monotone_and_invariant`; `tests/unit/planning/test_neighbors.py::test_kdtree_equals_brute_force`; tasks E1–E3 | — |
| AC-4 | Auction within kε of the Hungarian optimum, exact for integer benefits | **Verified** | `tests/unit/allocation/test_auction.py::test_scaling_auction_equals_hungarian`, `::test_fixed_epsilon_within_k_eps_and_bid_bound`; experiment E3a, 280/280 optimal (`05` §B.6) | — |
| AC-5 | No physical collision; every proposed conflict recorded | **Verified** | `tests/unit/sim/test_conflicts.py` (naive oracle); X-2 `tests/integration/test_engine.py`; X-10 tests; trace fields `events` and `reference_events`; 0 physical collisions in experiments E5 (9 750), E6 (1 760) and E7 (900) and in the Phase D matrix (160) | Reference conflict sets are recorded where the controller has planner suggestions, as the model defines |
| AC-6 | Dynamic changes trigger replanning and re-auctioning; baseline delivers in the designated demos; completion reported | **Verified** | X-5, X-12 (`test_planning_integration.py`, `test_allocation_integration.py`, `tests/unit/planning/test_monitor.py`); designated demos `demo_delivery`, `random_warehouse`, `preemption` (`07` Issue #4 outcome) in `tests/integration/test_cli_matrix.py`; completion in the experiment E5/E6/E7 analyses; G15 not claimed (`02` §12) | `occupied_goal` (Phase B) is not a designated AC-6 demo; it deliberately holds an undeliverable task (G26) |
| AC-7 | ≥ 3 seeds, learning curves, paired held-out evaluation, honest reporting | **Partially verified** | MADQL, MAPPO, IPPO × seeds 1–3 (`05` §B.6 E4); curves (`05` E4 sections, `results/figures/overview/fig05_learning_curves.svg`); experiment E5 paired evaluation on test seeds 20 500–20 549 (`results/final/e5/analysis/tables.md`, reproduced in task E5) | Experiment E5 results not yet consolidated in `05` (H1–H6 answers pending) |
| AC-8 | Complexity documented and compared with measured scaling | **Partially verified** | `04` per-algorithm sections and §9; measured exponents in experiments E1a/E1b and E3a (`05` §B.6) and E6 (`results/final/e6/analysis/tables.md`) | `04` §9's claim that every bound is paired with a measurement does not hold for every row (task-8 item 11); experiment E6 exponents not compared with theory in the documentation |
| AC-9 | ≥ 2 Kaggle datasets integrated and used in evaluation | **Verified** | K2 NYC and K3 mazes: `src/robocoord/data/*`, `data/manifests/*.json`, `06`; V-21 to V-23; experiment E7 (900 episodes) and E1-maze (4 000 queries), analyses reproduced byte-for-byte (task E5) | Reproduction needs the student's local Kaggle data (NYC not redistributable); a clean clone skips those tests with the reason |
| AC-10 | Full test suite passes; results recorded | **Verified** | Task E1 (runs #76–#79: 16/16 test jobs, 0 failed; run #80 on the final commit `4b28466`: 4/4 test jobs, 1 465 / 48 on each Linux job and 1 463 / 49 on Windows, 0 failed), task E2 (0 failed), task E3 baseline at `d2b0770` (fast 1 511 and long 62 passed, 0 failed); a separate working-tree fast run after the AC-2 increase (1 511 passed, 1 skipped, 0 failed); recorded in V-24 to V-28 | The long suite last ran at `d2b0770`; the Phase E commit changes no source code and only a fast test |
| AC-11 | Documentation consistent; README describes the verified system | **Not verified** | Task E8: 12 genuine mismatches; `README.md` has 2 lines | — |
| AC-12 | A\* and RRT\* return the same status and `degraded` flag | **Verified** | `tests/unit/planning/test_consistency.py::test_x11_astar_and_rrtstar_agree_on_status_and_degraded` (≥ 300 queries) | — |
| AC-13 | Every guarantee in model §12 with status and backing | **Partially verified** | `02` §12 G1–G27, each with status and basis; weighted priority and aging validated by experiment E3b (`05` §B.6); G11 and G13 not claimed | The Execution Supervisor's properties are not in §12 (task-8 items 9 and 10) |

  - **Summary:** 9 verified (AC-1, 2, 3, 4, 5, 6, 9, 10, 12); 3 partially verified (AC-7, 8, 13); 1 not verified (AC-11). Total 13.
  - **Issue #8's own criteria (`07`):** (1) viewer at ≥ 10 steps/s for every demo × combination, and replay — **partially verified** (battery 296/296, mains 294/296, task E7; replay tested by X-9); (2) experiments E5 and E6 complete within budget, timeouts reported — **verified** (9 750 and 1 760 episodes per protocol Revision 4 §3; 0 timeouts, 0 errors; reproduced in V-26 and task E5); (3) AC-1…AC-13 checked off with evidence links — **partially verified** (this table; the checklist in `01` §9 is not written); (4) README accurate and full suite recorded — **not verified** (the suite is recorded here; the README is not written).
- **AC-2 — A\* optimality against BFS on ≥ 1 000 random grids (working-tree result; CI-verified afterwards in run #80):**
  - **Change (approved by the student 2026-12-04):** `tests/unit/planning/test_astar.py`: `N_UNIT` 600 → 1 000 (unit-cost instances against BFS, seeds 0–999). `N_WEIGHTED` = 600 is unchanged (proximity-weighted instances against the independent $O(V^2)$ Dijkstra, seeds 10 000–10 599). The test logic, oracles, generators and assertions are unchanged; only the two comments were reworded. Reason: the project criterion AC-2 (`docs/01` §9) requires ≥ 1 000 random grids, and the 600 unit-cost instances recorded in V-4 did not meet it. The wording of AC-2 in `docs/01` and of Issue #3 in `docs/07` is unchanged.
  - **Environment:** Windows 11 (build 26300), CPython 3.14.3, the project's `.venv`; uncommitted working tree on top of commit `d2b0770` (Phase D).
  - **Focused test:** `pytest -p no:cacheprovider -q --durations=0 tests/unit/planning/test_astar.py` → **4 passed** in 0.48 s (BFS test 0.21 s, Dijkstra test 0.13 s). Of the 1 000 unit-cost instances, 820 were solvable; on each, A\* returned a valid path whose cost equalled the optimal BFS distance. The other 180 were unreachable; on each, A\* correctly returned status `unreachable` with no path, and the independent reachability check confirmed that no path exists. `ruff check` and `ruff format --check` on the file: clean.
  - **Fast suite:** `pytest -p no:cacheprovider -q -rfs` (with `SDL_VIDEODRIVER=dummy`) → **1 511 passed, 1 skipped, 0 failed**, 62 deselected, 1 055.33 s. The skip is `tests/unit/marl/test_peak_rss.py` (getrusage branch, POSIX only).
  - **Historical record:** V-4 remains the record of the original Issue #3 run (600 unit-cost instances against BFS, 600 weighted instances against Dijkstra). It is not changed, and the 1 000-instance run is not part of V-4.
  - **Not verified in the working-tree run:** CI, Linux, Python 3.12 and 3.13.
  - **CI confirmation (added after the commit):** the change was committed in `4b28466`; CI run #80 passed the fast suite, which contains `test_astar_equals_bfs_on_unit_cost_instances` with `N_UNIT` = 1 000, on Linux 3.12, 3.13, 3.14 and Windows 3.14 (task E1). AC-2 is verified.
- **Phase E task 7 — NFR-PERF-2 on mains power (closed 2026-12-04 by the student's decision, no further run; the label is the Phase E task, not experiment E7):**
  - **Run:** `.venv/Scripts/python.exe -m robocoord.viz.bench --out results/viz_bench/2026-12-04-ac`, 16:58:06–17:17:37, exit code 0; code, matrix, criterion and configurations unchanged from the battery run of V-25. Before the start Windows reported AC power (battery 9 %, battery saver off); `env.json` records `ac_power` true; at the end the battery was charging at 24 %; power plan Balanced.
  - **Result:** 296 runs, 0 skipped, 0 errors, 0 capped; **294 of 296 met the criterion**. Below 10 steps/s: MADQL (seed 2) + RRT\* on full-dynamics, **8.06** (auction) and **8.84** (sequential); on battery (V-25) the same two ran at 10.29 and 10.41. `records.jsonl` SHA-256 `189bf2c148de392818e0cbd2a47825dd7d9cdb139a174e902c6690a7114fc89a`. The battery directory `results/viz_bench/2026-12-03/` (`89add14c…`) is unchanged.
  - **Read-only investigation:** `viz/bench.py` records the power state but no branch depends on it; there is no sleep, frame-rate limit or wall-clock planning budget in the benchmark path, and the 900 s cap was not reached; `rate` and `meets_target` are consistent in all 592 records. All 296 episodes have identical outcomes in both runs; only timings differ. In the mains-power run the first demo (static) was faster than on battery (median ratio 0.917), and the later demos slower (median 1.095, 202 of 259 runs); total 1 155 s against 1 028 s. MADQL + RRT\* on full-dynamics is at the threshold in both runs (best margin about 3 %).
  - **Not collected:** CPU frequency, temperatures, background processes, a per-step timeline, and the battery state during the battery run. Charging, heat, background load and thread scheduling are untested hypotheses; AC power is not established as the cause.
  - **Status:** NFR-PERF-2 **not unconditionally met** (296/296 on battery, 294/296 on mains power); Issue #8 criterion 1 **partially verified**; cause and repeatability of the slowdown **inconclusive**. Documented in `05` (results register and section "NFR-PERF-2 — Viewer step rate"). No benchmark code, configuration, threshold or record was changed.
- **Phase E task 8 — documentation consistency audit (read-only, 2026-12-04; nothing fixed in Phase E):** `docs/01`–`07`, `README.md` and the scenario TOML comments checked against the code, the stored records and the authoritative documents. Classes: **genuine** (the text is wrong for the current repository), **historical/intentional** (correct as a dated record, a rejected alternative or a deliberate limitation), **Phase F** (planned documentation work not yet done). Each item names the recommended Phase F action.
  1. `03` §3.1, lines 119–120: lists **pandas** (results handling) and **Matplotlib** (plots). No source, tool or test imports either; figures are written by `tools/figures/svgplot.py`, as `pyproject.toml` line 18 states. **Genuine.** Phase F: replace both rows with the stdlib/SVG approach. (Line 134, "Matplotlib animation" as a rejected UI option, is a rejected alternative and stays.)
  2. `03` §3.1, line 126: "Preprocessing is pure Python/pandas". No pandas in `data/`. **Genuine.** Phase F: "pure Python (stdlib + NumPy)".
  3. `03` §2 diagram line 40 ("plots"), §5.7 line 496 (`plots`) and §10 layout line 658 (`plots.py`): no such module exists. The layout also omits `core/errors.py`, `sim/view.py`, `planning/{coordinator,deadlock,endpoint}.py`, `allocation/policy.py`, `control/supervisor.py` and `experiments/{allocation_analysis,allocation_runs,analysis,e5_diagnostics,final_analysis,final_analysis_e6,perf,planning_runs}.py`. **Genuine.** Phase F: regenerate the layout from the source tree; drop `plots`.
  4. `05` header, line 7: the status line lists results only up to Issue #5. The register also holds Issue #6, #7 and #8 results. **Genuine.** Phase F: update the status line.
  5. `05` §B.6, E5 and E6 rows: facts only; "interpretation and the H4/H6 answers are consolidated in Issue #8's documentation phase". **Phase F** (as planned): consolidate E5/E6 and answer H1–H6.
  6. `05` §B.4, E5 and E6 rows (lines 173–174): promise "avoided / introduced / persisted, adherence, … replans by trigger" (E5) and a step-time breakdown "planning / allocation / inference / arbitration" (E6). The stored E5/E6 records contain neither (fields include `deviation_rate_per_100`, `planner_calls`, `shield_interventions`, `prepare_s`, `act_s`, `wall_s`); `final_analysis.py` and `final_analysis_e6.py` state that the blocked-move part of H4 and arbitration time were not measured. **Genuine** (plan vs executed). Phase F: record these as unmeasured limitations next to the E5/E6 results; do not rewrite the catalogue.
  7. `07` Issue #6 outcome, line 354 ("`models/` … **none committed**") and acceptance criterion 5 ("Pending the student's decision"), plus the open decisions (RRT\* in training, selection-rule revision). Correct when written (2026-11-20); `models/` was committed in Issue #8 Phase D (V-27). **Historical**, superseded. Phase F: add a dated follow-up note (models committed, V-27; RRT\* in training **not implemented**; selection-rule revision **not completed**) without rewriting the outcome.
  8. `07` Issue #8: no outcome section. **Phase F** (as planned).
  9. Execution Supervisor (Issue 6A): **implemented and tested, but documented only in part.** *Implemented:* `src/robocoord/control/supervisor.py` (mechanisms R, S, O and D; off by default), wired into the engine (`sim/engine.py`), the evaluation (`marl/evaluation.py`), experiments E5 and E7 (`final_tasks.py`, `e7.py`), the CLI (`simulate --supervisor off|rsd`) and the viewer. *Documented:* in `03` only for the trace fields, the CLI option and the viewer (lines 270, 273, 519, 528–530), and in the Issue 6A research notes (`docs/research/2026-11-21-issue-6a-phase3-execution-supervisor-design.md` and the calibration and evaluation notes); `05` reports R+S+D results. *Tested:* `tests/unit/control/test_supervisor.py` (including three Hypothesis property tests), `tests/integration/test_supervisor_integration.py`, `test_cli_supervisor.py` and `test_supervisor_regression.py`. *Missing documentation:* the component in `03`'s architecture and module layout, its model in `02`, its algorithm and complexity in `04`, the Issue 6A work in `07`, and `01` and the README (0 mentions). **Genuine gap: documentation of existing, tested code.** Phase F: document the existing implementation accurately in these documents; no new functionality.
  10. `02` §12 (G1–G27) has no entry for the supervisor; AC-13 requires each stated guarantee there with its status. Evidence for the properties stated in the `supervisor.py` docstring:
     - off mode is byte-identical to the engine without the supervisor — **tested** on three scenarios (`test_disabled_supervisor_is_byte_identical`) and through the CLI (`test_supervisor_off_equals_omitting_the_option`);
     - each robot's output is the policy action, `STAY` or the planner suggestion, and masked-valid — **property-tested** (`test_property_supervised_output_alphabet_masks_and_arbiter_safety`, 200 examples);
     - no physical collision after arbitration (the arbiter stays the final authority; G1, Lemma 3.1) — **property-tested** in the same test; 0 physical collisions in the experiment E5 and E7 records, which include R+S+D episodes;
     - right-of-way leaves no shared free target, is idempotent and only turns moves into `STAY` — **property-tested** (300 examples);
     - determinism — **property-tested** (100 examples), plus a record-level repeat in `tests/integration/test_madql_nstep_training.py`;
     - a recovery ends as soon as the robot revisits a cell of that recovery (recovery-cycle guard) — **tested by one example** (`test_recovery_cycle_guard_ends_a_recovery_that_revisits_a_cell`), not by a property test;
     - right-of-way fairness bounds consecutive losses — **tested by example** (`test_r_fairness_bounds_consecutive_losses`);
     - "never participates in training, and never touches the policy, its network outputs, the reward, task states or goals" — **asserted in the docstring, not independently verified**: the training modules contain no reference to the supervisor (code inspection), and the policy's proposal is kept unchanged for the metrics (`test_policy_proposal_is_kept_for_metrics`), but no test checks the reward, task states or goals;
     - progress or deadlock freedom — **not claimed** (the docstring states that right-of-way cannot resolve swaps).

     **Genuine** (AC-13). Phase F: add to §12 only these properties, each with the status and basis above, and mark the asserted-only property as such.
  11. `04` §9, line 1186: "Every bound in this table is paired with a measurement in `05` (E1–E7)." Not true for every row: arbitration time was not measured (`final_analysis_e6.py`: `not_measured` includes "arbitration time per step"), and no per-row pairing exists for, e.g., the observation build, the MADQL update or the PPO iteration. **Genuine.** Phase F: audit row by row and qualify the sentence (measured / not measured per row).
  12. `01` §9: AC-1…AC-13 have no evidence checklist. **Phase F** (Issue #8 criterion 3), from the E6 table in this entry.
  13. `README.md`: 2 lines (title and one sentence). **Phase F** (Issue #8 criterion 4).
  14. `configs/scenarios/random_warehouse.toml` line 2 ("Without an allocator (Issue #4) tasks are not assigned") and `rooms_dynamic.toml` line 2 ("no allocator yet (auction: Issue #4)"). `simulate --allocator auction|sequential` exists (with `--planner`). The `--controller random` commands in both comments are still valid. **Genuine** (stale comments). Phase F: reword the two comment lines only.
  15. `05` §A.4, line 87: `ruff format --check .` reports only the untracked Kaggle Stage 2 notebook `tools/kaggle/stage2_probe_smoke.ipynb` in this working tree; CI, which never sees it, is clean (E1). **Not a documentation defect** (local, out-of-scope file). No correction; the Kaggle Stage 2 files remain the student's decision.
  16. `05` §A.3: the X-3 and X-8 tests carry no ID tags, and X-1 has gaps (no single full-matrix test, no PPO trace-determinism test, no determinism test with R+S+D enabled) (E4). **Test-evidence gap, not a text error.** Phase F decision: document the gaps, or approve tests separately.
  17. `results/figures/overview/` (30 tracked files): no `-text` rule, so they are byte-identical across platforms only after line-ending normalisation (E5). **Not a documentation defect** (repository configuration). Optional: a `-text` rule, only if approved.
  18. *New.* `03` §10 layout line 664: "`results/` # git-ignored: runs, traces, training checkpoints, figures, test reports". The tracked exceptions (`results/figures/overview/`, `results/final/{e5,e6}/` deliverables) are documented in `03` lines 287–288 but not in the layout. **Genuine** (minor). Phase F: mention the tracked exceptions in the layout.
  19. *New.* `03` §3.1 line 188: "The CI workflow with the new steps has not been run yet" (V-12). CI has since run; runs #76–#79 passed all 5 jobs (task E1). **Genuine** (stale). Phase F: cite the CI evidence of V-28 (runs #76–#80).
  20. *New.* `07` Issue #7: no outcome section (only Issues #5 and #6 have one). Its plan text (line 375) still lists Olist, which was dropped (A10; recorded in `06`). **Phase F** (outcome section; the plan text is historical and stays).
  21. *New.* `05` §B.4 E5/E6 catalogue (line 173: 4 800 + 600 episodes, controllers {reference, baseline, MADQL, PPO}; line 174: ≈ 1 500 episodes, controllers {baseline, MADQL, PPO}) vs the executed protocol Revision 4 (E5: 9 750 episodes including R+S+D and the shield; E6: 1 760 episodes with R+S+D), which the register reports correctly. **Historical plan superseded** (the E7 row already cites Revision 4). Phase F: add a pointer to protocol Revision 4 for E5/E6, not a rewrite.
  22. *New.* `05` §A.4 line 88 (types gate `mypy src/robocoord`): CI runs mypy twice, with and without pygame (`03` §3.3, `.github/workflows/tests.yml`). **Genuine** (minor, incomplete). Phase F: mention both runs.
  - **Checked and consistent:** NFR-PORT-1 (`01` line 166), `03` §3.3 and `requires-python = ">=3.12,<3.15"` agree with the CI matrix (3.12/3.13/3.14 Linux, 3.14 Windows); NFR-PERF-2 in `01`, `03` and `05` agree after task 7; `06` marks Olist as dropped; the frozen protocol's "Executed so far" line and older log entries are historical and stay.
  - **Summary:** 22 items (17 from the earlier read-only audit, 5 new): **12 genuine** (1, 2, 3, 4, 6, 9, 10, 11, 14, 18, 19, 22); **2 historical/intentional**, each with a Phase F note (7, 21); **5 planned Phase F work** (5, 8, 12, 13, 20); **3 not documentation defects** (15, 16, 17). No item requires a change to code, tests or results; the corrections are documentation work deferred to Phase F. Items 9–14 and 18–22 bear on AC-11, and items 9–11 on AC-8 and AC-13 (task E6 table).
- **Outstanding limitations and deferred items** (verification results; not Phase F tasks):
  - **NFR-PERF-2:** not unconditionally met (battery 296/296, mains 294/296); cause and repeatability of the mains-run slowdown inconclusive; no further run (decision 2026-12-04).
  - **CI:** PR #19's status not checked (V-24); Python 3.12 and 3.13 verified in CI only (task E1), not locally.
  - **Experiments E5/E6:** command line, environment and code version not recorded (V-26); the blocked-move part of H4, the counterfactual metrics and experiment E6's arbitration time not measured (task-8 item 6).
  - **Earlier issues:** Issue #6: RRT\* in training not implemented, selection-rule revision not completed (`07` Issue #6 outcome). Issue 6A: checkpoint backups (D12) not satisfied, waived by the owner (`docs/research/2026-11-23-issue-6a-closure.md`).
  - **Tests:** X-1 gaps and untagged X-3/X-8 (task E4); `experiments` package at 79.8 % line coverage; subprocess tests not in the coverage figures.
  - **Functions:** `simulate` does not run the generated `level:` scenarios (V-27); the maze and NYC demos and data tests need the student's local Kaggle data.
  - **Repository:** `results/figures/overview/` is not byte-exact across platforms (no `-text` rule).
- **Phase F documentation tasks** (kept separate from the results above; none started): consolidate experiments E5/E6 and answer H1–H6 in `05`; record the unmeasured E5/E6 metrics as limitations; document the existing Execution Supervisor accurately in `02` (§12, per task-8 item 10), `03`, `04`, `07`, `01` and the README; audit `04` §9 row by row; write the AC-1…AC-13 checklist in `01` §9 from the table above; add the `07` outcomes for Issues #7 and #8 and a dated Issue #6 follow-up; add the AC-6 note on `occupied_goal`; correct the genuine task-8 mismatches; write the README.
- **Closed:** Phase E is complete (commit `4b28466`, CI run #80). Remaining work: Phase F documentation (above) and Phase G delivery.

### V-29 — Issue #8 Phase F: documentation consolidation and final consistency audit (F-H) (2026-12-04)
- **Status:** record of Phase F, documentation only. No feature, algorithm, experiment, training, benchmark, configuration value or test changed. Tasks F-A to F-H are done and were approved by the student on 2026-12-04. That approval covers the F-H findings, corrections H-1 to H-5 and the final wording of the Issue #8 overall outcome in `docs/07`. This entry records the consistency audit. It is not a CI record: CI has not been run or retrieved for the Phase F changes (below). **V-28 is unchanged** and remains the historical record of the statuses at the end of Phase E: 9 verified, 3 partially verified, 1 not verified; Issue #8 criterion 4 not verified at that time. Where this entry differs from V-28, the difference comes from Phase F and is stated below.
- **Labels:**
  - F-A to F-H are the Phase F tasks.
  - H-1 to H-11 are the findings of the F-H audit.
  - "E8 item n" refers to the 22 findings of Phase E task 8 in V-28.
  - D14 and D15 are decisions of the approved Phase F plan.
  - These labels are distinct from the experiment labels E1–E7.
- **Repository state audited** (read directly from `.git` with a read-only script; Claude ran no Git command):
  - **HEAD:** `dff3741804124548eec6dc955f75abdd04b818f9` on `feature/visualisation-evaluation`; the remote-tracking ref points to the same commit.
    - Its parent, `eb145a9`, is the V-28 record of Phase E completion and CI run #80.
    - The parent of `eb145a9` is `4b28466`, the Phase E commit.
  - **Committed in `dff3741` (F-A, F-B):**
    - `docs/02-mathematical-model.md`, SHA-256 `a5421a12947c90f80bff55196e6c884bab724f272f4fcb1fc5313ca2fbb2806a`;
    - `docs/04-algorithms.md`, SHA-256 `a8cbdd2d02526fc724346617be4da84f38c35dc5aa23fc0ca5064bf248317650`.
  - **Uncommitted (F-C to F-H; working tree on top of `dff3741`; approved but not yet committed).** The hashes identify the audited state:

    | File | Phase F tasks | SHA-256 (audited working-tree state) |
    |---|---|---|
    | `README.md` | F-G, F-H | `964f2d10cb91f42a6c2a407d37e4fa3c2e4c5bb1b4954730beff3ff98f1584f5` |
    | `docs/01-requirements.md` | F-F, F-H | `422039844ef9072f8e9493e0bc2d7805c93067d93f8b2276cb892040bb6aea24` |
    | `docs/03-architecture.md` | F-C, F-H | `924d3cde45b0de2a98ddce8303a940d56403bfa1853198f2584592606468299c` |
    | `docs/05-testing-and-evaluation.md` | F-D | `076e06c08ab27692316a2cc74872995dc50dd2e7ad0cc5dbaeede23d14674956` |
    | `docs/07-development-plan.md` | F-E, F-H | `a4800f0d97d6129d1a681bc43b9be233c05398577442bd036e420a5116589d0a` |
    | `configs/scenarios/random_warehouse.toml` | F-C (comments only) | `7c611e2a68a669ed008e31891e231259353b5e3bcb7cf4d867111d502ba7517e` |
    | `configs/scenarios/rooms_dynamic.toml` | F-C (comments only) | `98afa37b06f927b109875b61ead0ff1cf7c4a0803649f1344add0a44ed7565a4` |

  - **`docs/verification-log.md`:** this entry is appended to it and is also uncommitted. V-0 to V-28 are unchanged.
  - **Untracked and outside Phase F (preserved, not modified):**
    - `docs/SESSION_HANDOFF.md`;
    - `tools/figures/kaggle_stage2.py`;
    - `tools/kaggle/compare.py`, `kaggle_run.py`, `package.py`, `README.md`, `smoke.py` and `stage2_probe_smoke.ipynb`.
  - **Not changed in Phase F:**
    - source code, tests, scenario data, other configurations, datasets and manifests;
    - experiments, records, analyses and figures;
    - models;
    - `.gitignore` and `.gitattributes`.
- **Phase F scope and files:**

  | Task | Files | Content | State |
  |---|---|---|---|
  | F-A | `docs/02` | Four-layer list in §3; new §3.1 Execution Supervisor; supervisor row in the §5.5 execution-layers table; §12 G28–G37, each with a status and basis. G33 and G34: guaranteed by construction, with their preconditions. G35: conditional. G36: not independently verified. G37: not claimed | committed (`dff3741`) |
  | F-B | `docs/04` | §5.7 supervisor algorithm and complexity, noting that the module docstring's O(N²) right-of-way "fixed point" is inaccurate: right-of-way is one pass, and the O(N²) comes from rebuilding the `filtered_suggestion` set. §9 rows for the supervisor, deadlock resolver and endpoint recovery; the incorrect §9 sentence replaced. New §9.1 pairing the 20 rows with measurements: 7 consistent, 1 partly consistent, 1 not testable, 6 with a single size or configuration only, 5 not measured. "Complexity as implemented" notes in §5.5 and §5.6 | committed (`dff3741`) |
  | F-C | `docs/03`; the two scenario TOML files | Technology rows: SciPy as a dev extra; preprocessing in stdlib and NumPy; the project's own SVG writer; the lock files; the Kaggle CLI. CI section with the run history #76–#80. §3.4 verification status. The supervisor in §1, §2 (engine steps 5a and 5b, with a note), ADR-10 and §5.6. §5.7 module lists. §10 layout corrected. Dependency rule 2 clarified. The scenario comments in `random_warehouse.toml` and `rooms_dynamic.toml`; their data is byte-identical | uncommitted |
  | F-D | `docs/05` | Header status; mypy gate row; superseded counts in §B.4; register rows for E5 and E6. New sections: an Issue 6A pointer, the E5 v2 results, the E6 v2 results, and §B.7 answering H1–H6. Targeted-audit corrections: the H4/H6 contrasts, E6 per-cell scope, Issue 6A A\*-only scope, re-verification wording | uncommitted |
  | F-E | `docs/07` | Dated follow-up to the Issue #6 outcome; Issue #7 outcome; Issue #8 outcome; PR #19 CI recorded as unknown | uncommitted |
  | F-F | `docs/01` | §9.1 acceptance-criteria evidence checklist (AC-1 to AC-13) and a supervisor note after §10. The §9 criteria text is unchanged | uncommitted |
  | F-G | `README.md` | Full rewrite, followed by eight review corrections | uncommitted |
  | F-H | `docs/07`, `docs/03`, `README.md`, `docs/01` | Final consistency audit (read-only), then corrections H-1 to H-5 and the final Issue #8 "Overall" wording in `docs/07` (below) | uncommitted |

- **Evidence examined in F-H** (read-only):
  - **Documents:** `README.md`, `docs/README.md`, `docs/01` to `docs/07`, and this log (V-0 to V-28).
  - **Evidence:**
    - the E5 and E6 v2 analyses (`analysis.json`, `tables.md`, `ANALYSIS_VERSIONS.md`);
    - the Issue 6A closure report and the evaluation protocol;
    - the CLI parser and its help;
    - the supervisor, engine, viewer and trace-writer source;
    - `.gitignore`.
  - **Scripted checks:**
    - a stale-phrase scan across all documents;
    - the AC statuses compared across the README, `docs/01` §9.1, `docs/07` and V-28;
    - key numbers compared across documents;
    - every G and V reference (all defined);
    - every backticked repository path and Markdown link (all exist);
    - the README anchors (all resolve);
    - the `docs/03` module tree compared with `src/` (complete).
  - **File names:** two names in the audit assignment do not exist, `docs/04-algorithms-and-complexity.md` and `docs/06-experiment-specification.md`. The actual `docs/04-algorithms.md` and `docs/06-kaggle-datasets.md` were audited instead.
  - **After the corrections:**
    - the AC statuses agree across `docs/01` §9.1, the `docs/07` table and the README: 11 / 2 / 0;
    - the Issue #8 criteria agree between `docs/07` and the README;
    - the command in the corrected `docs/03` Appendix A row parses.
- **Tests and commands:**
  - No test suite was re-run in Phase F: Phase F changed only documentation and two TOML comments.
  - During F-G, the README commands marked **Tested** were run headlessly on Windows 11 / CPython 3.14.3. Their outputs went to a scratch directory outside the repository, and all exited with code 0.
  - `pytest tests/unit/planning/test_astar.py`: 4 passed.
  - The latest full-suite evidence is unchanged from V-28:
    - long suite: 62 passed at `d2b0770` (V-28, task E3);
    - fast suite: CI run #80 on `4b28466`.
  - Neither suite was re-run after Phase E or Phase F.
- **CI (H-10):** no CI run was retrieved or verified for `eb145a9`, `dff3741` or the uncommitted Phase F changes. The latest recorded CI run is #80 on `4b28466` (V-28). This entry does **not** claim that the Phase F documentation changes have passed CI. That evidence is pending the student's commit and push, and the resulting run.
- **E8 items 1–22 after Phase F:**

  | Item | Finding (V-28, Phase E task 8) | Disposition after Phase F | Where |
  |---|---|---|---|
  | 1 | `03` §3.1 lists pandas and Matplotlib, which nothing imports | **Fixed** | F-C (technology rows) |
  | 2 | `03` §3.1 "Preprocessing is pure Python/pandas" | **Fixed:** stdlib and NumPy | F-C |
  | 3 | `03` refers to a nonexistent `plots` module; the §10 layout omits modules | **Fixed** | F-C (§2, §5.7, §10) |
  | 4 | `05` header status lists results only up to Issue #5 | **Fixed** | F-D |
  | 5 | `05` §B.6: E5/E6 interpretation and the H4/H6 answers to be consolidated | **Done as planned** | F-D (E5 v2 and E6 v2 sections, §B.7) |
  | 6 | `05` §B.4 promises E5/E6 metrics that were not measured | **Fixed:** recorded as not measured; listed under limitations below | F-D |
  | 7 | `07` Issue #6 outcome: `models/` "none committed"; criterion 5 pending | **Historical, kept with a note.** The dated record stays; a dated follow-up points to the committed models (V-27) | F-E |
  | 8 | `07` Issue #8 has no outcome section | **Done as planned**, then corrected | F-E; F-H (H-1, H-3, final "Overall" wording) |
  | 9 | Execution Supervisor implemented and tested but only partly documented | **Fixed** | F-A (`02` §3, §3.1, §5.5); F-B (`04` §5.7, §9); F-C (`03`); F-F (`01` supervisor note); F-G (README) |
  | 10 | `02` §12 has no supervisor entry (AC-13) | **Fixed:** G28–G37, each with status and basis, including G36 "not independently verified" | F-A |
  | 11 | `04` §9: "Every bound … is paired with a measurement" is untrue | **Fixed:** sentence replaced; §9.1 pairing added | F-B |
  | 12 | `01` §9: no evidence checklist | **Done as planned**; updated in F-H (H-4, H-5) | F-F; F-H |
  | 13 | `README.md` has 2 lines | **Done as planned**; corrected in F-H (H-3; totals after H-4 and H-5) | F-G; F-H |
  | 14 | Scenario comments: "no allocator yet" | **Fixed:** the TOML comments in F-C; the same stale claim in `03` Appendix A in F-H | F-C; F-H (H-2) |
  | 15 | `05` §A.4: `ruff format --check .` flags the untracked Kaggle notebook | **Not a documentation defect.** Local working-tree effect of an untracked file outside the project; CI does not see it | — |
  | 16 | X-3 and X-8 tests not tagged; X-1 gaps | **Kept as a limitation** (D14: document as limitations, no new tests). The X-1 gaps are stated in the README and `docs/07`; the X-3/X-8 tags are recorded in V-28 and here | limitations below |
  | 17 | `results/figures/overview/` has no `-text` rule | **Kept as a limitation** (D15: no `-text` rule; `.gitattributes` unchanged). Recorded in V-28 and here | limitations below |
  | 18 | `03` §10: `results/` described as wholly git-ignored, despite its tracked exceptions | **Fixed** | F-C |
  | 19 | `03` §3.1: "The CI workflow … has not been run yet" | **Fixed:** CI history #76–#80 | F-C |
  | 20 | `07` Issue #7 has no outcome; its plan still lists Olist | **Done as planned** | F-E |
  | 21 | `05` §B.4 E5/E6 catalogue counts and controllers | **Historical, kept with a note:** superseded counts, with a pointer to protocol Revision 4 | F-D |
  | 22 | `05` §A.4 types gate shows one mypy run; CI runs two | **Fixed** | F-D |

  - **Totals:**
    - fixed: 12 (1, 2, 3, 4, 6, 9, 10, 11, 14, 18, 19, 22);
    - done as planned: 5 (5, 8, 12, 13, 20);
    - historical, kept with a note: 2 (7, 21);
    - not documentation defects or kept as limitations: 3 (15, 16, 17).
  - These are the same groups as V-28's classification. No item is left unaddressed.
- **F-H findings H-1 to H-11:**

  | ID | Severity | Finding | Disposition |
  |---|---|---|---|
  | H-1 | Major | `docs/07` Issue #8 outcome stale after F-F/F-G: README and checklist "not yet written", AC-11 note, incomplete phase list | **Applied.** Outcome rewritten; final "Overall" wording applied afterwards (below) |
  | H-2 | Minor | `docs/03` Appendix A, `random_warehouse.toml` row: "no allocator yet" (same stale claim as E8 item 14) | **Applied.** Without `--allocator` the tasks stay unassigned; `--planner astar\|rrtstar --allocator auction\|sequential` allocates them |
  | H-3 | Minor | No document states that the interactive viewer window was never validated by hand | **Applied.** Limitation added to the README and to `docs/07` |
  | H-4 | Decision | AC-7's only recorded gap was closed by F-D | **Applied** (student's decision): AC-7 **Verified** in `docs/01` §9.1, `docs/07` and the README |
  | H-5 | Decision | AC-11 and Issue #8 criteria 3 and 4 depended on this audit | **Applied** (student's decision): AC-11 **Verified**, noting a self-audit; criterion 4 **Verified**; criterion 3 kept **Partially verified** |
  | H-6 | Informational | Several places describe the final audit, or the Phase F log record, as still to come | **Deferred** (student's instruction: no reference to V-29 before it exists). Remaining locations are listed under "Pending" below. The README wording was replaced by H-4 and H-5 |
  | H-7 | Informational | Status header lines of `docs/01` to `04` and `07` still name their original revision | **Not implemented** (optional; the project's convention) |
  | H-8 | Informational | `docs/03` Appendix A lists 7 of the 12 scenario files: `headon_*`, `preemption`, `shield_corridor` and `occupied_goal` are absent. The table does not claim completeness | **Not implemented** (optional) |
  | H-9 | Informational | `docs/03` §5.8 planned `simulate … [--headless]` syntax | **Left** as a historical planned contract |
  | H-10 | Informational | No CI recorded for `eb145a9`, `dff3741` or the Phase F changes | **Recorded** here as not retrieved (CI above) |
  | H-11 | Informational (code, out of scope) | Supervisor docstring complexity claim; `UnicodeEncodeError` from `python -m robocoord.viz.bench --help` when piped through the Windows cp1252 console | **Recorded as known; no code change.** The complexity point is documented in `04` §5.7 |

  - **Final Issue #8 "Overall" wording in `docs/07`** (approved after H-1 to H-5):
    - Issue #8 remains partially complete.
    - Criteria 2 and 4 are verified.
    - Criterion 1 is partially verified: NFR-PERF-2 is not unconditionally met, and the interactive window has not been manually validated.
    - Criterion 3 is partially verified because AC-8 and AC-13 remain partially verified.
    - Separately from these statuses, the integration and merge to `main` (Phase G) is still pending.
  - **Readiness:** after H-1 to H-5, the audit found no other factual inconsistency. H-6 to H-11 are informational or recorded limitations.
- **Project acceptance criteria after Phase F** (`01` §9 wording, authoritative; evidence in `01` §9.1 and V-28, task E6):

  | AC | Status | Basis | Change since V-28 |
  |---|---|---|---|
  | AC-1 | **Verified** | `simulate` options and the UI selection, which is shown only by headless key tests (see interactive GUI validation below) | — |
  | AC-2 | **Verified** | 1 000 BFS cases; CI run #80 | — |
  | AC-3, AC-4, AC-5 | **Verified** | V-28, task E6 | — |
  | AC-6 | **Verified** | `occupied_goal` is not a designated AC-6 demo (G26) | — |
  | AC-7 | **Verified** | ≥ 3 seeds per algorithm and learning curves (`05` E4). Paired evaluation on the held-out test seeds against the baseline and the reference follower; MADQL's negative result is reported (`05` E5 section, §B.7) | Partially verified → Verified (F-H, H-4) |
  | AC-8 | **Partially verified** | `04` §9.1: 5 rows not measured, 6 with a single size or configuration only; the conditional RRT\* bounds are not testable. The comparison with measured scaling that AC-8 requires is therefore incomplete; not upgraded | — |
  | AC-9 | **Verified** | K2 NYC and K3 mazes (V-21 to V-23) | — |
  | AC-10 | **Verified** | Long suite: 62 passed at `d2b0770`; fast suite: CI run #80 on `4b28466` | — |
  | AC-11 | **Verified** | Phase F corrections to `02`, `03`, `04`, `05`, `07`, `01` §9.1 and the README; F-H audit and its corrections. A self-audit by the author, not an independent review | Not verified → Verified (F-H, H-5) |
  | AC-12 | **Verified** | V-28, task E6 | — |
  | AC-13 | **Partially verified** | `02` §12 G1–G37, each with status and basis. G36 is not independently verified, which is not one of AC-13's allowed statuses. F-H confirmed that every G reference is defined. It recorded no separate check that every guarantee stated elsewhere in the documentation appears in §12 | — |

  - **Totals:**
    - **11 verified:** AC-1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12;
    - **2 partially verified:** AC-8, AC-13;
    - **0 not verified.**
    - Total 13. V-28 recorded 9 / 3 / 1.
- **Issue #8 acceptance criteria (`07`):**
  1. **Partially verified.**
     - NFR-PERF-2 met in 296 of 296 runs on battery power and in 294 of 296 on mains power. On mains power, MADQL + RRT\* on the full-dynamics level ran at 8.06 and 8.84 steps/s, and the cause is inconclusive.
     - Replay is tested headlessly only.
     - The interactive window has not been manually validated.
  2. **Verified.** E5 (9 750 episodes) and E6 (1 760 episodes) are complete within their Revision 4 budgets, with 0 timeouts and 0 errors (V-26, V-28).
  3. **Partially verified.** Every AC has a status and evidence in `01` §9.1. AC-8 and AC-13 remain partially verified, so not every criterion can be checked off.
  4. **Verified.** The README and detailed documentation are complete and passed the F-H audit. The full test suite passes and is recorded: the long suite at `d2b0770` and the fast suite in CI run #80. CI for the Phase F changes is not part of this evidence (see CI above).
  - **Overall:** Issue #8 is **partially complete**.
  - **Phase G is separate:** the integration and merge to `main` is still pending. It is not an acceptance criterion and does not change any AC or criterion status above. Equally, completing it will not by itself change those statuses.
- **Interactive GUI validation (outstanding):**
  - The interactive Pygame window has not been validated by hand.
  - The evidence is the headless viewer tests (X-9, `test_headless_viewer_keys_and_render`), off-screen rendering and the off-screen NFR-PERF-2 benchmark. These do not establish interactive GUI behaviour.
  - The README and `docs/07` record this limitation (H-3).
- **Remaining limitations** (verification results, unchanged by Phase F unless stated):
  - **NFR-PERF-2:** not unconditionally met (296/296 on battery, 294/296 on mains). The cause and repeatability of the mains-run slowdown are inconclusive; no further run was made.
  - **Experiments E5/E6:**
    - Not measured:
      - E5 blocked moves, counterfactual sets, adherence, replans by trigger, and the per-component compute breakdown;
      - E6 arbitration time.
    - Run provenance (command line, environment, code version) was not recorded (V-26).
  - **AC-8:** 5 complexity rows not measured; 6 measured at a single size or configuration only.
  - **AC-13:** G36 is not independently verified.
  - **Tests:**
    - the X-1 determinism tests have gaps;
    - the X-3 and X-8 tests are not tagged;
    - CI runs the fast suite only, and the long suite was last run at `d2b0770`;
    - Python 3.12 and 3.13 are tested in CI only, not locally.
  - **CI:** PR #19's CI status is unknown. No CI is recorded after run #80.
  - **Earlier issues:**
    - Issue #6: RRT\* in training is not implemented, and the selection-rule revision is not completed.
    - Issue 6A: checkpoint backups (D12) waived.
  - **Functions:**
    - `simulate` cannot run the generated `level:` scenarios.
    - The maze and NYC demos and data tests need the student's local Kaggle data. NYC data is not redistributed.
  - **Repository:** `results/figures/overview/` is not byte-exact across platforms.
  - **Code (H-11, out of scope):** the supervisor docstring's complexity claim; the `viz.bench --help` encoding error under a cp1252 pipe.
  - **Review:** the F-H audit was a self-audit by the author, not an independent review.
- **Deferred post-Issue-8 work** (not started; outside Issue #8):
  - comparative benchmarking;
  - CLI and GUI end-to-end validation, including a manual interactive-window check;
  - the Issue #6 open items;
  - a further NFR-PERF-2 investigation;
  - the unmeasured E5/E6 metrics;
  - the X-1, X-3 and X-8 test work.
- **Not verified in Phase F:**
  - CI for `eb145a9`, `dff3741` and the uncommitted Phase F changes;
  - the full test suites after Phase E;
  - the interactive GUI;
  - Linux, Python 3.12 and 3.13 locally.
- **Pending (after this record):**
  - **Review:** the student reviews V-29.
  - **H-6 follow-up:** update the remaining references once V-29 is accepted. They were not changed in writing this entry:
    - `docs/01` §9.1 introduction: "The statuses are reassessed in the final Phase F consistency audit."
    - The AC-13 rows of `docs/01` §9.1 and `docs/07`: "pending the final Phase F audit".
    - `docs/07` Issue #8 outcome: the heading's "its verification-log record pending", "The verification-log record of Phase F has not been written yet", and "the verification-log record of Phase F" under "Not completed or open".
  - **Commit:** the student commits F-C to F-H and this entry.
  - **CI:** CI on that commit, then recorded.
  - **Phase G:** integration and merge to `main`.
- **Phase F state:** documentation tasks F-A to F-H are done. F-A and F-B are committed (`dff3741`); F-C to F-H and V-29 are uncommitted. Phase F is closed only after the student's review of this entry and the commit.

### V-30 — Issue #8: AC-8 complexity-scaling measurements, AC-13 guarantee traceability, final acceptance statuses (2026-12-05)
- **Status:** record of the work approved by the student on 2026-12-05 after V-29.
  - **Gate 1, option A:** a bounded AC-8 measurement programme.
  - **AC-13:** continue, with the review conditions set by the student.
  - **Gate 2, decision (c):** Issue #8 criterion 1 stays partially verified; no NFR-PERF-2 rerun and no MADQL + RRT\* optimisation.
  - **Phase G:** prepare only.
  - **Not done:** no Git or GitHub operation, experiment of `05` B.4, training, NFR-PERF-2 run or conditional RRT\* run. Experiment records, models and historical verification entries are unchanged; V-28 and V-29 keep their statuses as dated records.
  - **Not CI evidence:** CI has not run on any change recorded here.
- **Repository state:** HEAD `dff3741804124548eec6dc955f75abdd04b818f9` on `feature/visualisation-evaluation`, the same as the remote-tracking ref (read from `.git` without Git). Uncommitted on top of it:
  - the Phase F changes F-C to F-H, the H-6 follow-up and V-29 (V-29);
  - the changes of this entry (below).
  - The eight untracked files outside the project (V-29) are unchanged. `.gitignore` and `.gitattributes` are unchanged.
  - **`src/` is byte-identical to `d2b0770`** after line-ending normalisation; only test files differ: `tests/unit/planning/test_astar.py` (Phase E), the two supervisor test files and the new `tests/tools/test_complexity_bench.py`.
- **Files changed for this entry:**
  - `docs/02-mathematical-model.md` §12: G3, G5, G19 and G36 revised; G38–G46 and a note added.
  - `docs/04-algorithms.md`:
    - §5.2 and §8: complexity as implemented, for the path monitor and the observation build;
    - §9: the two corresponding rows;
    - §9.1: 11 rows, the reading rule and the summary.
  - `docs/05-testing-and-evaluation.md`: B.6 register row and the AC-8 section.
  - `docs/03-architecture.md` §10: `tools/complexity/`.
  - `docs/01-requirements.md` §9.1, the `docs/07` Issue #8 outcome and `README.md`: statuses.
  - New: `docs/research/2026-12-05-ac8-complexity-scaling.md`, `tools/complexity/bench.py`, `tests/tools/test_complexity_bench.py`.
  - Tests extended: `tests/integration/test_supervisor_integration.py`, `tests/unit/control/test_supervisor.py`.
  - This entry.
- **AC-13 — guarantee traceability (self-review):**
  - **Method:**
    - every sentence of `docs/02` and `docs/04` containing guarantee, never, always, cannot or ensure, and every lemma or proof reference, compared with `02` §12;
    - the same wording in `docs/01`, `03`, `05`, `07` and the README.
    - This is a keyword-based self-review by the author, not an independent review and not a formal proof of every property.
  - **Missing entries found and added:**
    - G38 BFS exactness;
    - G39 k-d index equals brute force;
    - G40 planning-procedure statuses (status agreement of A\* and RRT\* conditional on RRT\* success);
    - G41 fixed-ε bid bound;
    - G42 shield never intervenes for the baseline (conditional on the same sensing radius);
    - G43 carried tasks never pre-empted;
    - G44 parking never disconnects the free graph;
    - G45 masking and advantage-recursion properties;
    - G46 the complexity bounds of `04` §9 with their stated type.
    - G5 gained the tree-cost invariant, which `04` §3.5 already attributed to it.
  - **Labels aligned with AC-13's vocabulary** (guaranteed, conditional, not claimed):
    - G19 and G42 from "Guaranteed under these assumptions" to **Conditional**;
    - G3's evidence now says X-1 tests determinism piece by piece, with its known gaps (V-28, task E4).
  - **No contradictory or duplicated claims found.** The other matches were model rules (obstacle motion, masks), process statements or measurements.
  - **G36, revised.** The old wording "does not change … the reward" was broader than the code supports. The supervisor changes the executed actions, and the evaluation return of `marl/evaluation.py` is computed from that supervised outcome.
    - **New statement:** an `apply` call writes no task state, task goal, robot, map, obstacle, policy proposal or view; the supervisor imports no learning code and is not installed in the training environment.
    - **Out of scope:** the indirect effect of changed actions.
    - **Status: Guaranteed** (by construction; code inspection).
    - **Tests:**
      - `test_g36_supervisor_writes_no_task_robot_goal_map_or_policy_state`: snapshots around every `apply` call in four runs in which S, O, R and R+S+D change actions;
      - `test_g36_supervisor_is_not_wired_into_training`: import graph, the training `Engine` call, and the supervisor's own imports.
    - **Probe (not part of the suite):** a scratch script with a deliberately faulty supervisor writing a task, a robot or the proposal; the spy caught all three.
  - **Cited tests checked:** every test cited by G5 and G36–G46 exists. Their bodies were read and check the stated property on their cases. For G40, G43 and G44 the general statement rests on the construction; the tests cover examples or the articulation-point routine.
  - **Runs:** the files containing the cited tests passed (289 tests), and the supervisor test files passed (55 tests).
  - **AC-13: Verified.** Every guarantee found is in §12 with a status from AC-13's vocabulary and a basis (proof sketch, test or citation). Weighted priority and aging stay validated by E3b. Caveat as above: keyword-based self-review.
- **AC-8 — complexity-scaling measurements:**
  - **Harness:** `tools/complexity/bench.py`, tests in `tests/tools/test_complexity_bench.py` (4 passed).
    - *Isolated micro-benchmarks:* sizes timed round-robin in a shuffled order, at least 0.3 s and 10 calls per size.
    - *In-engine component timing* by wrapping, as in NFR-PERF-1: A\*, auction, `obstacles`, 64 × 64, $N$ = 4–128, seeds 30 500–30 502, 120 steps.
    - *Fit:* log–log least squares with a 95 % CI, only with ≥ 4 sizes over ≥ 1 decade.
  - **Runs:** all on 2026-12-05, Windows 11, CPython 3.14.3, torch 2.15.0+cpu with one thread, **on battery power**.

    | Run | Time | Directory | Status |
    |---|---|---|---|
    | 1 | 13:02–13:03 | `results/complexity/2026-12-05-ac8/` | Preliminary: the map sweep keyed sizes per instance |
    | 2 | 13:04–13:06 | `-r2/` | Preliminary: 1–2 calls at the largest PPO sizes |
    | 3 | 13:06:35–13:07:57 | `-r3/` | **Final.** Battery 45 % → 43 % |

    All three directories are local and git-ignored. Runs 2 and 3 agree within ±0.05 in every fitted exponent.
  - **Results (run 3):** every fitted exponent is consistent with its bound. Values in `04` §9.1, `05` (AC-8 section) and the research note.
  - **Bounds corrected to the implementation from reading the code:**
    - the path monitor's T2 check rebuilds the constraint snapshot every step;
    - the observation build is $O(N^2 + NK + N r^2)$ per step, with $O(V)$ once per map version;
    - the measurements agree with both corrected bounds.
  - **Statuses of the 20 rows of `04` §9:**
    - 18 have measured scaling consistent with their bound;
    - 1 is partly consistent and partly not testable (RRT\* + brute force under U);
    - 1 is not testable at feasible budgets (RRT\* + k-d under U; long runs not made by decision).
    - The deadlock resolver's $N\log N$ term is not isolated (congestion-dependent workload).
  - **Correctness:** 48 engine episodes, 0 physical collisions.
  - **Not measured:**
    - space beyond `04` §9.1's existing citations;
    - the auction's $\log(kC)$ and $C/\varepsilon$;
    - radii and horizons;
    - $K$ apart from $N$;
    - a mains-power repeat.
  - **AC-8: Verified**, under the approved Phase F rule D10: every row is paired with a measurement or marked not testable with a reason. The comparison is of **time** scaling for every major algorithm; space is compared only where measured. Fitted exponents describe the measured ranges and are not asymptotic bounds.
- **Tests and gates (local, Windows 11, CPython 3.14.3, the project `.venv`):**
  - `ruff check .`: clean.
  - `ruff format --check .`: only the untracked Kaggle notebook (known, V-28 E8 item 15).
  - `mypy src/robocoord`: no issues in 104 files.
  - `mypy tools/complexity/bench.py`: clean.
  - **Fast suite:** `pytest -p no:cacheprovider -q -rfs` with `SDL_VIDEODRIVER=dummy`:
    - before the harness tests: 1 516 passed, 1 skipped (POSIX only), 62 deselected;
    - on the final working tree: 1 520 passed, 1 skipped (POSIX only), 62 deselected, 0 failed (368 s, 2026-12-05 13:11:50–13:18:01).
  - **Long suite:** not rerun. Its result of 62 passed at `d2b0770` (V-28, task E3) still applies to the source, because `src/` is unchanged and no long-suite test file changed.
  - **Not run:** CI, Linux, Python 3.12 and 3.13, and mypy without the `viz` extra (CI runs it).
- **Final statuses:**
  - **Project acceptance criteria: 13 verified, 0 partially verified, 0 not verified.**
    - AC-8 and AC-13 were upgraded here; AC-7 and AC-11 were upgraded in F-H (V-29).
    - AC-1's UI selection rests on headless key tests until the interactive window is checked by hand.
  - **Issue #8 criteria:**
    1. **Partially verified**, unchanged. NFR-PERF-2: 296/296 on battery, 294/296 on mains (MADQL + RRT\* full dynamics at 8.06 and 8.84 steps/s; cause inconclusive). The interactive window has not been manually validated.
    2. **Verified.**
    3. **Verified** (upgraded here).
    4. **Verified.**
  - **Overall: Issue #8 is partially complete**, because criterion 1 is partially verified.
  - **Phase G is separate.** The integration and merge to `main` is pending and does not change any status above.
- **Not verified:**
  - CI for `eb145a9`, `dff3741`, the Phase F changes and this entry;
  - the interactive viewer window (manual check pending; the student will report it separately);
  - a mains-power repeat of the AC-8 measurements.
- **Pending:**
  - the student's review of this entry;
  - the manual GUI check;
  - the commit and push of all uncommitted changes;
  - CI on that commit, to be recorded;
  - Phase G: pull request `develop` ← `feature/visualisation-evaluation`, then `main` ← `develop`.

### V-31 — Browser dashboard: `python -m robocoord dashboard` (Issue #8 follow-up, 2026-12-05)
- **Status:** a visualisation front-end added after V-30, at the student's request (2026-12-05).
  - **Reference:** the experimental prototype `robocoord-dashboard-experimental` (outside the repository; read only, not modified or copied wholesale).
  - **Not acceptance evidence:** no acceptance criterion or Issue #8 status changes, and no evidence is re-measured.
  - **Not done:** no Git or GitHub operation, experiment, training or benchmark rerun.
- **Design:**
  - **Server:** standard library only (`http.server` on 127.0.0.1, JSON polling of deltas).
  - **UI:** dependency-free HTML, CSS and canvas JavaScript.
  - **Live sessions** use `viz.frames.LiveSession`, the evaluation's composition, and capture the engine's own trace records.
  - **Replays** use `viz.frames.ReplaySession`.
  - **One `Timeline`** turns records into the event log, series, trails and counters for both modes. Nothing is simulated in the browser. Architecture and API: `03` §5.9.
- **Files:**
  - New: `src/robocoord/dashboard/` (`__init__.py`, `model.py`, `server.py`, `static/index.html`, `static/css/dashboard.css`, `static/js/{api,charts,map,app}.js`); `tests/unit/dashboard/{__init__,test_model}.py`; `tests/integration/test_dashboard_server.py`.
  - Changed:
    - `src/robocoord/viz/frames.py`: `LiveSession` also accepts an existing `TraceWriter`; a path or `None` behave as before.
    - `src/robocoord/cli.py`: the `dashboard` sub-command.
    - `pyproject.toml`: package data for the static files.
    - Documentation: `docs/03` (§3.1 row, §5.9, §10), `README.md` and `docs/07` (Issue #8 deliverables row).
  - **Unchanged:** algorithms, engine, trace format, experiment records, models, `.gitignore`, `.gitattributes`.
- **Recorded traces:** `results/dashboard/traces/` and `results/dashboard/runs_*.json`, under `results/` (git-ignored).
- **Validation (local, Windows 11, CPython 3.14.3):**
  - **Engine agreement:** record-derived counters equal the engine summary in 6 configurations: released, delivered, conflicts by type, planner calls, shield interventions and supervisor changes.
    - MADQL seed 2 + R+S+D with RRT\*;
    - IPPO seed 3 + R+S+D + shield, sequential auction;
    - the Kaggle maze with the reference follower and shield;
    - `occupied_goal` (10 endpoint-recovery events);
    - `headon_single_lane` (2 deadlock-resolver events; 0 of 2 delivered, G22's counter-example);
    - `preemption` with the sequential auction.
    - Also tested: baseline with the shield on the full level, 80 steps.
  - **Replay:** a recorded episode replays to identical series, event log, positions and per-robot counters (tested). Its end-of-trace counters equal the live run's and the trace summary.
  - **Browser** (the in-app browser pane, the author's own check):
    - live full-level baseline with the shield, to completion: 29 of 29 delivered at t = 201, 2 proposed conflicts, 0 collisions; identical in a backend run with the same seed;
    - MAPPO seed 3 + R+S+D with RRT\* and the sequential auction, to completion: 29 of 29 at t = 226, 1 supervisor change;
    - trace replay with seeking and robot selection;
    - `--replay` start;
    - the map-events demo: blocked corridor cell shown;
    - the historical results tab (E5 9 750 and E6 1 760 episodes, read unchanged);
    - a refused test seed (20 500) reported on the page;
    - no console errors.
  - **Overhead** (mains power, full level, seed 10 020, baseline, A\*, 200 steps, 3 interleaved rounds):

    | Path | ms per step |
    |---|---|
    | Bare engine | 1.07 |
    | `LiveSession` frame building (as in the Pygame viewer) | 1.58 |
    | Dashboard session | 1.68 |
    | Dashboard with a client polling every 120 ms | 1.67 |

    Polling adds no measurable cost.
  - **Gates:** `ruff check .` clean; `ruff format --check .` flags only the untracked Kaggle notebook (known); `mypy src/robocoord` no issues in 107 files
  - **Fast suite:** `pytest -p no:cacheprovider -q -rfs` → **1 531 passed, 1 skipped (POSIX only), 62 deselected, 0 failed** (549 s, 2026-12-05 14:24:35–14:33:47): the 1 520 of V-30 plus the 11 dashboard tests.
  - **Dashboard tests:** 11, all passing: `tests/unit/dashboard/test_model.py` (7) and `tests/integration/test_dashboard_server.py` (4).
- **Not verified:**
  - CI;
  - Linux and Python 3.12/3.13;
  - other browsers than the in-app pane;
  - a manual check by the student (the Pygame window's manual check also remains outstanding).
- **Limitations:**
  - A trace replay cannot show reference paths, wall-clock times or the controller and supervisor used, because traces do not store them.
  - Wall-clock rates measure the dashboard session (engine step plus frame building) on this machine.
  - "Waiting" is derived: a busy robot that did not move in the step.

### V-32 — Dashboard layer defaults and manual check; final AC-8 and AC-13 audit; Issue #8 reassessment (2026-12-05)
- **Status:** record of the student's instructions of 2026-12-05 after V-31 (Stage 1: map layers; Stage 2: final audit).
  - **Not done:** no Git or GitHub operation, benchmark rerun, experiment or training.
  - **Unchanged:** V-0 to V-31, the raw AC-8 results of runs 1–3, algorithms and acceptance criteria.
  - **Not CI evidence:** CI has not run on any change recorded here.
- **Repository state** (read from `.git` without Git):
  - HEAD `dff3741804124548eec6dc955f75abdd04b818f9` on `feature/visualisation-evaluation`, the same as the remote-tracking ref;
  - nothing staged; 15 modified tracked files and 23 untracked files (15 new project files and the 8 unrelated untracked files of V-29).
- **Dashboard map layers (Stage 1):**
  - **Inspection:** `static/index.html`, `static/js/map.js` and `static/js/app.js`, and `Timeline.trails` in `dashboard/model.py`. Paths and Trails were already independent, purely visual (the server sends both regardless) and bounded (trails: the last 24 steps per robot, recomputed per frame; paths: the current reference path, at most 40 cells).
  - **Defect:** none in behaviour. Every layer defaulted to on, which cluttered the map.
  - **Change:**
    - Paths and Trails now default to off; Tasks, Events and IDs stay on; robots and obstacles are always drawn.
    - The buttons take their initial state from the renderer.
    - A guard assertion was added to `tests/integration/test_dashboard_server.py::test_static_ui_and_options`.
  - **Author's automated browser check** (in-app pane, canvas-hash comparison):
    - defaults on page load are correct;
    - each layer changes the map when switched on and restores the exact previous image when switched off;
    - the layers are independent, and states persist across polls while running, when paused (t unchanged by toggling), after a restart, and in replay;
    - in replay, Paths draws nothing because traces store no reference paths.
  - **Student's manual check (2026-12-05):** the student confirmed in the browser that Paths and Trails toggle independently and work as expected. No other dashboard feature is recorded as manually verified by the student.
  - The Pygame viewer's interactive window remains not manually validated (Issue #8 criterion 1).
- **AC-8 final audit (no rerun):**
  - **Raw evidence:** runs 1, 2 and 3 are present and unchanged (`results/complexity/2026-12-05-ac8{,-r2,-r3}/`: `samples.csv`, `summary.json`, `tables.md`). Run 3's summary has its full metadata (times, environment, power state, plan, timer, MADQL and PPO configuration, engine runs, phase durations, analysis).
  - **Reproducible:** every fit was recomputed from the raw samples of runs 2 and 3 with `tools/complexity/bench.py`'s analysis. The exponents, intervals and per-size sample counts are identical to the stored ones (largest difference 0.0).
  - **Samples:** run 3 has at least 10 timed calls per size for both PPO series and at least 17 for MADQL.
  - **Run to run:** runs 2 and 3 differ by at most 0.045 per fitted exponent, within the ±0.05 the research note states.
  - **Consistency:** the corrected path-monitor and observation-build bounds read the same in `04` §5.2, §8, §9 and §9.1, `05` (AC-8 section), the research note and V-30. One wording alignment in `04` §8: the path channel's constant $O(N L_o)$ term is now named separately, as §9 omits it.
  - **Row statuses:** every row of `04` §9 is measured, or marked not testable with its reason (RRT\* under U).
  - **AC-8 stays Verified**, with the V-30 caveats: time scaling only, secondary parameters not varied, battery power, fits are not bounds.
- **AC-13 final audit:**
  - **Statuses:** all 46 entries of `02` §12 start with an allowed status (Guaranteed, Conditional, Not claimed). The G3, G19 and G42 corrections of V-30 are in place.
  - **Proof wording:** the only "proved" in §12 refers to a cited published result (G7).
  - **Cited tests:** the tests cited by G5 and G36–G46 were read. Four evidence labels said more than their tests check, and now distinguish construction from testing:
    - G40: *example tests* (the general statement rests on the construction; X-11 on 318 random queries);
    - G43: *example tests*;
    - G44: the articulation-point routine is property-tested against brute force, but the K3 exclusion itself is not tested and rests on the construction;
    - G45: "`stay` is never masked" is an example test (`tests/integration/test_marl_env.py::test_dict_api_and_masks`); the masked-selection property tests set `stay` unmasked themselves and assume it.
  - **`04` labels aligned with §12:** §4.2 (the $(k-1)/(k+1)$ ratio) and §5.3 (the collision property) say "Conditional (model §12 G17 / G19)" instead of "Guaranteed under the assumptions".
  - **AC-13 stays Verified:** no missing guarantee and no wrong status was found. The caveat stands: a keyword-based self-review, not a formal proof.
- **Correction of a stale statement:**
  - **Stale claim:** V-30, `01` §9.1 (AC-10) and `07` (Issue #8 criterion 4) say that `src/` is unchanged since `d2b0770`, so the long suite there still applies. That was true at V-30, but the dashboard (V-31) changed `src/` (`viz/frames.py`, `cli.py`, the new `dashboard/` package).
  - **Rerun:** the long suite was therefore run again on the current working tree (below), and `01` and `07` cite this run. V-30 is kept as written.
- **Tests and gates (local, Windows 11, CPython 3.14.3, the project `.venv`):**
  - `ruff check .`: clean.
  - `ruff format --check .`: only the untracked Kaggle notebook (known).
  - `mypy src/robocoord`: no issues in 107 files.
  - `node --check` on the four dashboard scripts: clean.
  - **Fast suite:** **1 531 passed, 1 skipped (POSIX only), 62 deselected, 0 failed** (2026-12-05 15:00:19–15:15:07; started before the documentation edits of this entry, which no test reads).
  - **Long suite:** `pytest -m "slow or training or e2e"` → **62 passed, 1 532 deselected, 0 failed** (512 s, 2026-12-05 15:15:17–15:23:52; current working tree, including the dashboard).
  - **Not run:** CI, Linux, Python 3.12/3.13, mypy without the `viz` extra.
- **Statuses:**
  - **Project acceptance criteria:** 13 verified, 0 partially verified, 0 not verified (unchanged).
  - **Issue #8 criteria:**
    1. **Partially verified**, unchanged: NFR-PERF-2 not unconditionally met on mains power (294/296), and the Pygame viewer's interactive window not manually validated.
    2. **Verified.**
    3. **Verified.**
    4. **Verified:** documentation complete; fast and long suites pass on the current tree, recorded here. CI on the final commit is still to run.
  - **Overall:** Issue #8 is **partially complete**.
- **Remaining before Issue #8 can be marked complete:**
  1. Criterion 1: NFR-PERF-2 on mains power (open by the student's Gate 2 decision (c)) and the manual check of the Pygame viewer window.
  2. CI on the final commit, recorded.
  3. Phase G: the merge to `main` (separate from the criteria).

### V-33 — Issue #8: CI on the `develop` merge (as reported), visualisation evidence and documentation corrections (2026-12-05)
- **Status:** record of the student's instructions of 2026-12-05 after V-32.
  - **Done:** the real-window evidence capture, the execution and visualisation documentation audit (read-only), and the documentation corrections it recommended and the student approved.
  - **Not done:** no Git or GitHub operation, test run, benchmark rerun, experiment, training, or change to code, algorithms or acceptance criteria.
  - **Unchanged:** V-0 to V-32.
- **CI (as reported by the student; not checked here):**
  - The student merged `feature/visualisation-evaluation` into `develop` (pull request #20; merge commit `b170029`, as listed in the repository history at the start of this session) and reports that **all 5 CI jobs passed**.
  - **Not recorded:** the CI run number, the per-job test counts and the job logs.
  - **Scope:** CI runs the fast suite only. Changes made after that merge (this entry, `docs/screenshots/`, the dashboard campaign) are not covered by it.
- **Visualisation evidence** (`docs/screenshots/`, 23 viewer and 12 dashboard PNG files, provenance in `docs/screenshots/SOURCES.md`; unchanged code; seed 10 020):
  - **Pygame viewer:** the real window (`python -m robocoord view …`, not headless) was driven by a scratch automation script.
    - *Method:* key messages were posted to the window, and its client area was captured with `PrintWindow`.
    - *Behaved as expected:*
      - play, pause (paused captures are pixel-identical) and a single step (84 → 85);
      - L hides the paths;
      - R restarts on the same seed, pixel-identical to the first frame;
      - a full episode on the full-dynamics level: 29 / 29 delivered at step 201, 0 physical collisions and 100 planner calls, identical to the dashboard and backend runs of that seed;
      - the map-events detour;
      - MAPPO (policy seed 3) with R+S+D and the shield;
      - the shield demo: an intervention marked at step 6, with 3 interventions;
      - the maze demo;
      - replay forwards and backwards (frames 1 → 10 → 6 → 81 / 81).
  - **Browser dashboard:** the page was operated with its own controls in a headless Microsoft Edge through the DevTools protocol. All 12 captures were as expected, with no console errors.
  - **What this is not:** automated evidence, not a manual check. The student's manual checks remain those of V-32 (dashboard Paths and Trails only); the Pygame window has still not been manually validated (Issue #8 criterion 1).
- **Defects and limitations found (reported, not fixed):**
  1. **Viewer, `--record` with a restart** (medium).
     - *Cause:* `Viewer._restart` (`viz/app.py`) reopens the `--record` path for writing.
     - *Effect:* every restart key (R, N, P, A, C, V, S, 1–3) overwrites the earlier episode's trace.
     - *Observed:* `results/evidence/2026-12-05/viewer_full_baseline_s10020.jsonl` holds only a header.
  2. **Dashboard, trace file names** (low in interactive use).
     - *Collision:* recordings started in the same second with the same controller, planner and seed get the same file name, and the later one overwrites the earlier one.
     - *Missing from the name:* the scenario, allocator, policy seed and layers.
  3. **Dashboard, robots table** (cosmetic). On screens wider than 1 400 px the statistics column is 410 px wide and the last table columns are clipped. The table scrolls sideways.
- **Documentation corrections:**
  - `README.md`:
    - the status line and the CI results now state the `develop` merge and the reported CI outcome;
    - a new section, *Reproducing the evaluation* (records → analyses → figures, re-running E5/E6/E7, benchmarks);
    - defect 1 under Usage → Viewer, and limitation 2 under the dashboard;
    - the viewer limitation names the automated real-window evidence;
    - the repository layout adds `dashboard`, `complexity/`, `research/` and `screenshots/`;
    - the documentation table now reads V-0 to V-33 and adds `docs/research/` and `docs/screenshots/SOURCES.md`.
  - `docs/README.md`: rows for `research/` and `screenshots/`.
  - `docs/01` §9.1 (preamble, AC-10 note) and `docs/07` (Issue #8 criterion 4, AC-10 row, overall, open items, limitations): the reported CI outcome on the `develop` merge, defects 1 and 2, and the automated window evidence.
  - `docs/03`:
    - §5.8 describes defect 1;
    - §5.9 describes limitation 2 and the campaign's mitigation;
    - §10 lists `tools/dashboard_campaign/` and `docs/screenshots/`.
  - `docs/screenshots/SOURCES.md`:
    - the dashboard image sizes are corrected (1680 × 1050, full pages 1680 × 1531, `dashboard_04` 912 × 900; the heading said "1680 px wide");
    - the robots-table finding notes that the table scrolls;
    - limitation 2 is added.
- **Tests and gates:** none run.
  - *What changed:* documentation (Markdown) and screenshot assets: 35 PNG files in `docs/screenshots/viewer/` and `docs/screenshots/dashboard/`, captured from the unchanged code, plus `docs/screenshots/SOURCES.md`.
  - *What did not change:* no source code, test or configuration file.
  - *Correction:* the student asked for this wording on 2026-12-05. It was first recorded as "only Markdown files changed", which omitted the screenshots.
- **Statuses (unchanged):**
  - **Project acceptance criteria:** 13 verified, 0 partially verified, 0 not verified.
  - **Issue #8 criteria:**
    1. **Partially verified.** NFR-PERF-2 on mains power (294/296; the student's Gate 2 decision (c), no rerun). The Pygame window's manual check is still outstanding, and the automated drive does not replace it.
    2. **Verified.**
    3. **Verified.**
    4. **Verified.**
  - **Overall:** Issue #8 is **partially complete**.
- **Remaining:**
  1. Criterion 1 (as above).
  2. The CI run number, if it is to be recorded.
  3. Phase G: the merge to `main`.

### V-34 — Issue #8 follow-up: browser-dashboard experiment campaign (2026-12-05)
- **Status:** record of the campaign the student approved on 2026-12-05 (after V-33):
  - committed policies only;
  - sample checks for the redundant combinations;
  - seed 10 020;
  - every screenshot local, 45 curated ones tracked;
  - the driver under `tools/`;
  - the documentation first (V-33).
- **Scope:**
  - *Not done:* no change to algorithms, parameters, acceptance criteria, earlier results or the NFR-PERF-2 decision; no external benchmark; no use of the Pygame viewer.
  - *Git:* no Git operation except one read-only `git --version`, run inadvertently and reported to the student.
  - *Unchanged:* V-0 to V-32. V-33's tests-and-gates line was corrected at the student's request, because it omitted the screenshot assets.
- **Tools (new):** `tools/dashboard_campaign/{campaign.py, cdp.py, analyse.py}`; `tests/tools/test_dashboard_campaign.py` (3 tests of the plan builder).
- **Driver fix after the campaign (cleanup only):**
  - *Defect:* `cdp.Browser.close` ended only the process it had started, which on Windows is Edge's launcher. Each headless instance therefore left its child processes running: 96 processes from the pilot, the failure test, the six batches and four figure renderings.
  - *Fix:* `close` now ends the browser through DevTools (`Browser.close`) and then removes the temporary profile.
  - *Verified:* a test run left no process and no profile. The leftover processes (only those using the campaign's temporary profiles) were ended, and the 13 temporary profiles were removed.
  - *Scope:* the campaign ran with the earlier `cdp.py` (SHA-256 `04b85163…`, recorded in every session). The current file (`c2b46225…`) differs only in `close`: putting the old method back gives `04b85163…` again. Simulation, capture and checks are unaffected.
- **Pilot:** 11 runs in `results/evidence/dashboard_campaign_pilot/`, all passed.
  - *Coverage:* A\* and RRT\*, rule-based and learned controllers, R+S+D, the shield, the Kaggle maze, one sample check and one repeat.
  - *Resume:* completed runs are skipped.
  - *Failure path:* a deliberately invalid configuration, run in a scratch folder, was kept in `failed/` and stopped the driver with exit code 3.
  - *Reported first:* the student was told the pilot results before the full campaign started.
- **Campaign** (`results/evidence/dashboard_campaign/`, local, git-ignored; 6 batches, 2026-12-05 19:03–21:09, about 2 h of run time; battery for batches 1–2, mains for 3–6):
  - **Plan:** `plan.json` (SHA-256 `0b50ef33…`), built from the dashboard's own catalogue.
    - 960 valid combinations: 15 scenarios × A\*/RRT\* × auction/sequential × 16 controller and layer settings;
    - 788 non-redundant configurations executed;
    - 19 representative checks of redundant configurations (the shield on the 4 obstacle-free maps, and baseline + shield);
    - the remaining 153 redundant configurations not executed individually, each listed with the executed configuration it is expected to equal;
    - 10 determinism repeats.
    - **817 executions**; no planned execution was skipped.
  - **Execution:** each run went through the real dashboard (`python -m robocoord dashboard`) in headless Microsoft Edge 158, using the page's own controls. Each run left `screenshot.png`, `trace.jsonl` (copied under its full configuration) and `run.json`.
  - **Same code throughout:** every session recorded the same source-tree digest (`src/robocoord` `3ef52f69…`) and the same driver files.
- **Results (measured):**
  - **Per-run checks** (configuration, end state, record counters against the engine summary, *Session runs* entry, trace completeness and summary, screenshot): **817 / 817 passed**, 0 failed attempts.
  - **Trace recomputation** by `analyse.py` (steps, deliveries, conflicts, planner calls, shield and supervisor events) and file hashes: **817 / 817 equal**.
  - **Physical collisions:** **0** in 817 runs.
  - **Sample checks:** **19 / 19** had 0 shield interventions, with step records and engine summaries identical to the shield-off twin.
  - **Determinism repeats:** **10 / 10** byte-identical traces, among them RRT\*, MAPPO with R+S+D and the shield, IPPO with R+S+D on the maze, and NYC.
  - **End of episode:** 330 of 817 runs delivered every task before the horizon. Paired comparisons and tables are in `docs/research/2026-12-05-dashboard-campaign.md` (single seed, descriptive only).
  - **Analysis:** `analyse.py` was run twice; the outputs were byte-identical.
- **Observation (not a defect):** on the map-events demo (`planning_detour`), the baseline with A\* and the auction delivered 0 of 2 tasks within the 80-step horizon, while the other planner × allocator combinations delivered 2, 2 and 1. This demo is not one of AC-6's designated demos.
- **Documentation:**
  - *New:* `docs/research/2026-12-05-dashboard-campaign.md`, with `2026-12-05-dashboard-campaign/` (`plan.json`, `runs.csv`, `tables.md`, `verify.json`, 4 SVG figures, `SHA256SUMS`, all copied unchanged from the local evidence), and `docs/screenshots/experiments/` (45 screenshots, `MANIFEST.md`, `manifest.csv`).
  - *Updated:* `docs/05` (register row and campaign section), `README.md` (evaluation, reproduction, layout, documentation table), `docs/README.md`, `docs/07` (deliverables), `docs/screenshots/SOURCES.md`.
- **Tests and gates** (local, Windows 11, CPython 3.14.3, the project `.venv`):
  - `ruff check .`: clean.
  - `ruff format --check .`: only the untracked Kaggle notebook (known).
  - `mypy`: no issues in 107 files; `src/` was not changed.
  - `pytest tests/tools tests/unit/dashboard tests/integration/test_dashboard_server.py`: **327 passed**.
  - **Not run:** the full fast and long suites, and CI. Only `tools/`, `tests/tools/` and documentation changed.
- **Statuses (unchanged):**
  - **Project acceptance criteria:** 13 verified, 0 partially verified, 0 not verified. The campaign is not an acceptance criterion.
  - **Issue #8:**
    - criterion 1 is partially verified: NFR-PERF-2, decision (c), and the Pygame window's manual check;
    - criteria 2–4 are verified;
    - overall, partially complete.
  - **Remaining:** criterion 1, and Phase G (the merge to `main`).

### V-35 — Issue #8 (GitHub issue #22): closing record (2026-12-05)
- **Status:** the closing record, made on the student's instructions of 2026-12-05.
  - **Not done:** no test run, benchmark, experiment, code change or acceptance-criteria change, and no Git operation.
  - **Unchanged:** V-0 to V-34.
- **Numbering:** the plan's Issue #8 is **GitHub issue #22**, created on 2026-12-05 after the work had been done. GitHub issue #8 is the plan's Issue #4 (V-9).
- **Integration** (reported by the student; the GitHub results were not checked by Claude):
  - **Pull request #21** (`feature/dashboard-campaign` → `develop`; the campaign and the V-33/V-34 documentation): CI passed, and the pull request was merged.
  - **CI on `develop` after the merge:** workflow `tests`, run #92 (run ID `47569338628`), commit `be68160`, completed successfully. The per-job test counts were not recorded.
  - **Earlier:** pull request #20 (`feature/visualisation-evaluation` → `develop`), CI 5/5 jobs passed (V-33).
- **Branch state** (read by Claude from the local `.git` files, without Git commands; the local clone had last fetched before the pull request #21 merge):
  - `feature/dashboard-campaign` was at `125724c`, and the working tree matched it: 134 tracked files under `docs/`, `tools/dashboard_campaign/`, `tests/tools/`, `README.md` and `.gitattributes` compared, 0 differences.
  - `main` was at `5fdb0a7` (pull request #17, the checkpoint after Issue 6). Its tree equals that of `develop`'s commit `9730a2f`, so `main` holds no content that `develop` lacks, and the final merge is expected to be clean.
- **Manual check of the Pygame window: waived.**
  - *Decision:* on 2026-12-05 the student waived the manual inspection of the interactive Pygame viewer window.
  - *Evidence kept:* the automated drive of the real window (V-33; `docs/screenshots/viewer/`, `docs/screenshots/SOURCES.md`).
  - *Not claimed:* that drive is automated evidence. No manual check by the student is claimed.
- **Test suites: not rerun, by decision.**
  - *Unchanged source:* the `src/robocoord` tree digest (`3ef52f69…`) was the same in all six campaign batches (V-34) and again when checked on 2026-12-05 after the campaign.
  - *Earlier results:* the long suite passed in V-32.
  - *CI:* the fast suite ran in CI on pull requests #20 and #21 and in run #92 (as reported).
- **Final statuses:**
  - **Project acceptance criteria:** 13 verified, 0 partially verified, 0 not verified (unchanged).
  - **Issue #8 criteria:**
    1. **Partially verified.** NFR-PERF-2 was met in 296/296 runs on battery power and in 294/296 on mains power (Gate 2 decision (c): no rerun, no optimisation). The manual window check was waived; the automated real-window evidence is in V-33.
    2. **Verified.**
    3. **Verified.**
    4. **Verified.**
  - **Issue #8:** closed by the student's decision on this basis, with criterion 1 partially verified.
- **Closure:**
  - Issue #8 closes with the final pull request `develop` → `main` (Phase G), whose body carries `Closes #22`.
  - That merge comes after this entry and is not recorded here; the repository history records it.
- **Documented, not fixed** (README *Limitations*; `docs/07`):
  - NFR-PERF-2 on mains power;
  - the manual window check, waived;
  - the viewer's `--record` restart defect;
  - the dashboard's trace-name collision and robots-table clipping;
  - E5/E6 run provenance not recorded;
  - gaps in the X-1 determinism tests;
  - MADQL's negative result without R+S+D;
  - RRT\* not used in training;
  - six of the nine policies and the Kaggle data available locally only;
  - no licence file.
- **Changes in this entry:** documentation only (`README.md`, `docs/01-requirements.md`, `docs/07-development-plan.md`, this log). No code, tests, configuration or evidence changed.

### V-36 — Final integration into `main` and CI result (recorded 2026-12-06)
- **Status:** a record of the final integration of 2026-12-05 and of the CI result the student reported.
  - **Not done:** no test run, benchmark, experiment, or change to code, data or results.
  - **Unchanged:** V-0 to V-35.
- **Integration** (read by Claude from the local `.git` objects, without Git commands, on 2026-12-06):
  - **Pull request #23** (`docs/issue-8-closure` → `develop`, the V-35 closing record): merge commit `c077e11`, 2026-12-05 22:56.
  - **Pull request #24** (`develop` → `main`, "Final integration: Issues 7 and 8 into main"): merge commit `af5e75c`, 2026-12-05 23:21, with parents `5fdb0a7` (the previous `main`) and `c077e11`. The tree of `af5e75c` equals the tree of `c077e11` (`3226b43`): `main` holds exactly the integrated `develop`.
  - **Commit `fe44ec3` on `main`** ("docs: fix Dashboard campaign row in results register", 2026-12-05 23:38): removes one blank line that split the `docs/05` §B.6 results register, so that its "Dashboard campaign" row renders inside the table. No wording or data changed.
    - It was committed and pushed by Claude at the student's explicit request, after the student reviewed the diff.
    - The push report read `af5e75c..fe44ec3 main -> main`; afterwards `main` and `origin/main` were both `fe44ec3`.
  - **History of `main`:** the pull-request merges on `main` are #3 → #10 → #17 → #24. All 8 planned issues are integrated: Issues 1–4 by #10, Issues 5–6 and Issue 6A by #17, Issues 7–8 by #24.
- **CI** (workflow `tests`: the lint/format/type job plus the fast suite on Ubuntu Python 3.12, 3.13 and 3.14 and Windows Python 3.14):
  - **Latest runs:** the student reports (2026-12-06) that the latest CI runs, after the final integration and the push of `fe44ec3`, **completed successfully**. Their run numbers, run IDs and per-job test counts were not provided and are not recorded here.
  - **Earlier identified runs:** run #92 (run ID `47569338628`, commit `be68160`, after pull request #21), reported successful (V-35); run #80 (commit `4b28466`), with counts (V-28).
  - **Not a blocker:** CI verification is successful, as reported, and is no longer an open item. CI runs the fast suite only; the long suite was last run locally in V-32.
- **Repository state at this entry** (read on 2026-12-06):
  - the current branch is `main`, at `fe44ec3`, equal to `origin/main`;
  - the tracked working tree is unchanged apart from this entry and the matching README and `docs/07` lines;
  - untracked and excluded from commits by the student's choice: `docs/SESSION_HANDOFF.md`, `tools/kaggle/`, `tools/figures/kaggle_stage2.py`.
- **Statuses (unchanged):**
  - **Project acceptance criteria:** 13 verified, 0 partially verified, 0 not verified.
  - **Issue #8 (GitHub issue #22):** closed. Criterion 1 is partially verified: NFR-PERF-2 was 294/296 on mains power, and the manual window check was waived (V-35). Criteria 2–4 are verified.
- **Changes in this entry:** this log, `README.md` (the integration line, the CI record, the documentation table) and `docs/07` (the Phase G line).

### V-37 — External benchmarking: audit and final decision (2026-12-06)
- **Status:** a decision record for Task 5 of `docs/SESSION_HANDOFF.md` §11. Research and documentation only.
  - **Not done:** no test run, benchmark, experiment, training, download, or change to code, tests, algorithms, data, models or results.
  - **Unchanged:** V-0 to V-36; experiments E1–E7 and their results.
- **Audit result** (repository docs, research notes, verification log, `results/`, `data/` and `tools/` read on 2026-12-06; details in `docs/research/external-benchmarking-audit.md` §3):
  - **No external benchmark was ever performed.** Before this entry, external benchmarking had only been **deferred**: candidates were named in `MASTER_PROJECT_CONTEXT (1).md` §14, and the deferral is recorded in V-29 and in the handoff. No proposal, protocol, code, data or result existed.
  - **What did exist:** MovingAI `.map` support (FR-ENV-9, `core/mapio.py`), with no `.scen` support; CBS, ICTS and cooperative A\* named as out-of-scope related work (`01` §11); and three partial external reference points that are not benchmarks (E3a against SciPy's assignment solver, the AC-2 BFS oracle, MAPPO and IPPO as published algorithms implemented in this project).
  - **E7 and E1-maze are not external benchmarking:** they use external data with this project's own algorithms and baselines.
- **Research performed (2026-12-06):** the candidate benchmarks were checked against their primary pages: the MovingAI MAPF benchmark, the League of Robot Runners start kit, POGEMA, RWARE/EPyMARL and CARIC. A bounded external benchmark (Option B) was assessed at about 5–8 working days, with changes to verified code. The bibliography of the MAPF literature was checked against Crossref records, the IJCAI proceedings pages and arXiv. Items that could not be verified from a primary source were marked in the note (now §13, after the V-38 restructuring): the ECBS reference, and the CBS and Yu–LaValle properties, taken from secondary statements; V-38 updates these.
- **Decision (the student, 2026-12-06; final):** Option A, extended:
  - **External experimental benchmarking: not performed**, deferred to future work. E1–E7 remain the final experiments; there is no E8, no MovingAI download or `.scen` integration, and no implementation or execution of CBS, ECBS, EECBS, PIBT, LaCAM or any other external algorithm.
  - **Academic literature comparison: approved for inclusion in the final report.** CBS, PIBT, LaCAM and EECBS are compared with this project's architecture as literature-based analysis, with no measured numbers and no claim that this system outperforms or underperforms them (note §6–§13 since V-38).
  - No further benchmarking investigation is needed beyond the literature research for the report.
- **Process note:** during the audit Claude ran two read-only Git queries, a commit-message search with `git log` and a `git status` whose output was discarded, contrary to the standing no-Git rule. They changed nothing. No other Git or GitHub operation was performed.
- **Changes in this entry:** `docs/research/external-benchmarking-audit.md` (new), this log, `docs/07` (the post-Issue-8 decision), `docs/SESSION_HANDOFF.md` (Task 5 decided; the report plan). All are uncommitted; the student commits them.

### V-38 — Literature verification and the report-ready MAPF comparison (2026-12-06)
- **Status:** documentation only. It completes the literature preparation approved in V-37.
  - **Not done:** no test run, benchmark, experiment, training, dataset download, or change to code, tests, algorithms, data, models or results. No external algorithm was implemented or run, and there is no E8.
  - **Unchanged:** V-0 to V-36; V-37 except two section pointers into the restructured note (now §13 and §6–§13).
- **Second verification pass** (2026-12-06). Every reference of `docs/research/external-benchmarking-audit.md` was re-checked.
  - **Routes:** Crossref and OpenAlex records; the IJCAI proceedings pages and the IJCAI 2019 full text; arXiv abstract pages and full texts (arXiv HTML, ar5iv); the author-hosted PDF of Yu and LaValle (2013), text extracted locally in a scratch directory.
  - **Blocked:** AAAI OJS and ScienceDirect refused automated access, so the publisher full texts on those hosts were not read.
  - Each property in the note is labelled by source: original paper text [O], original abstract only [O-abs], a later paper [S], our analysis [A], project documentation [D], or measured in this project [M].
- **Corrections to the first pass (V-37):**
  - *EECBS:* the full text contains no completeness theorem, so no completeness claim is made for EECBS or ECBS. Its bounded suboptimality (cost ≤ w × optimal sum of costs) rests on the paper's node-selection rule [O].
  - *CBS:* optimality now rests on the original abstract [O-abs]. Completeness and the two-level mechanism are attributed to Li et al. (2021) [S]. The CBS full text remains inaccessible.
  - *ECBS:* DOI found (10.1609/socs.v5i1.18315). The constant-factor bound comes from the original abstract [O-abs]; focal search with factor w at both levels comes from Li et al. (2021) [S].
  - *Yu and LaValle (2013):* now verified from the author-hosted text. Theorem 13 states that minimum total arrival time, minimum makespan and minimum total distance are NP-complete for PMG, MPP_p and MPP_pr; Theorem 7 covers the two-group case. arXiv:1204.3830 is a different paper.
  - *PIBT:* from the IJCAI 2019 full text:
    - the priority rule;
    - Theorem 2 (reachability within diam(G)·|A| timesteps under the simple-cycle condition with |C| ≥ 3);
    - Theorem 4 (MAPD solved with a nearest-pickup allocation rule);
    - Proposition 3 (O(|A|·Δ(G)·F) per timestep).

    The journal (arXiv v5) states that PIBT is neither complete nor optimal for one-shot MAPF and words the condition as "a simple cycle (e.g., biconnected)".
  - *LaCAM and LaCAM\*:* completeness (LaCAM, Theorem 1, arXiv full text) and eventual optimality under accumulated transition costs (LaCAM\*, Theorem 1, IJCAI) confirmed. LaCAM is sub-optimal.
  - *Metadata:*
    - Stern et al. (2019): the author order follows the paper's title block, and the 11th author is T. K. Satish Kumar;
    - EPIBT is published in AAAI 40(35) (2026);
    - CARIC is published in IEEE Robotics & Automation Magazine 33(2) (2026);
    - the League of Robot Runners paper (ICAPS 2024 demonstration track) has no DOI found;
    - MAPPO: NeurIPS 35 (2022), pp. 24611–24624, per OpenAlex.
- **References verified for our own components:** A\* (Hart et al. 1968), RRT\* (Karaman and Frazzoli 2011), the auction (Bertsekas 1988), DQN (Mnih et al. 2015), Double DQN (van Hasselt et al. 2016), PPO (Schulman et al. 2017), MAPPO (Yu et al. 2022), IPPO (Schroeder de Witt et al. 2020). The other `04` references (GAE; Tampuu et al.; Gupta et al.; Foerster et al.; Bertsekas and Eckstein) were not re-verified.
- **Report-ready comparison:** the note now contains:
  - the classical MAPF formulation and assumptions (§6);
  - CBS, ECBS, EECBS, PIBT, LaCAM and LaCAM\* along ten dimensions (§7);
  - a detailed comparison table (§8) and a component-by-component comparison with this project's documented architecture and guarantees (§9);
  - a synthesis, why the methods are not drop-in replacements, and what a controlled MAPF comparison would require (§10);
  - a draft report subsection (§11), rules for the report (§12), and the bibliography with its verification record and remaining limitations (§13).
- **Remaining source limitations** (note §13.3): the CBS and ECBS full texts; the Elsevier text of the PIBT journal paper (arXiv v5 used); the AAAI text of LaCAM (arXiv v1 used); the MAPPO proceedings page (OpenAlex used); DQN and Double DQN (OpenAlex only).
- **Final scope statement:**
  - E1–E7 are the completed experimental scope, and there is no E8;
  - external experimental benchmarking was not performed and remains future work;
  - the literature comparison of CBS, ECBS/EECBS, PIBT and LaCAM/LaCAM\* is approved and prepared for the final report;
  - no experimental superiority claim is permitted.
- **Process:** no Git command or GitHub operation was run for this entry.
- **Changes in this entry:** `docs/research/external-benchmarking-audit.md` (restructured and extended), this log (V-38, and the V-37 pointers), `docs/07` (the post-Issue-8 decision), `docs/SESSION_HANDOFF.md`, `README.md` (the verification-log coverage, the research-notes row, a Limitations entry on external benchmarking), `docs/README.md` (the research-notes row). All are uncommitted; the student commits them.
