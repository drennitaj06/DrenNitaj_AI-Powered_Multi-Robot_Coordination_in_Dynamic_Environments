# Issues #7 and #8: evaluation protocol (E1-maze, E5, E6, E7), fidelity definitions and the data-driven task generator

| Field | Value |
|---|---|
| Status | **Revision 4, approved 2026-12-01.** A1–A6 and A8 approved 2026-11-30. **A7 (§7) and A9 (§8) approved and frozen 2026-12-01** with the Revision 4 decisions R4-1 to R4-4 and the Issue 7 scope decisions A10–A13 (§10). The frozen constants are in `configs/data/fidelity.toml`; its SHA-256 is recorded in `docs/verification-log.md`. |
| Executed so far | E5 (9 750 episodes) and E6 (1 760 episodes) are complete (`results/final/`). **No** E7 episode, **no** E1-maze query and **no** real-data fidelity statistic yet. |
| Authoritative baseline | `05` §B.1, §B.3, §B.4, §B.5 (H1–H6); `07` Issues #7 and #8; Issue 6A closure |
| Rule | The research questions of E5, E6 and E7 and hypotheses H1–H6 are **not redefined**. Every change is listed in §10. |

History:
- Revision 1 proposed A1–A7.
- Revision 2 corrected the accounting and proposed fresh E5 seeds.
- Revision 3 records the approvals, clarifies the accounting, and gives the complete §7 and §8 for review.
- Revision 4 (2026-12-01) records the Issue 7 scope (mazes + NYC; Olist and the Stanford Drone Dataset dropped and kept as documented fallbacks), the NYC source and licence decision, R4-1 to R4-4, the maze sizes, the E7 composition, and freezes §7 and §8.

---

## 1. Forward configuration and approach

**Forward configuration** (Issue 6A closure §1):
- Execution Supervisor **R + S + D**: `ExecutionSupervisor("R+S", frozen_params(planner))` plus the deadlock resolver, with O off;
- PPO = the **SCB-C v5 picks**;
- MADQL = the **historical Issue #5** `best.pt`;
- **P1 and P2 off**; A\* unchanged.

**Approach:** every original arm of `05` §B.4 is kept. The forward configuration is added only as separate, paired arms analysed in their own families. Wherever an expansion is not essential, the minimum defensible size is used.

## 2. Policies (fixed before any test-seed run)

| Family | Checkpoints | Selection score (seed 1 / 2 / 3), from stored files | Median-validation policy (ties → lower seed) |
|---|---|---|---|
| MADQL (historical) | `results/training/madql_seed{1,2,3}/best.pt` | block-A completion 0.7151 / 0.6352 / 0.6310 (`best.json`) | **seed 2** |
| MAPPO v5 | `mappo_seed{1,2,3}/checkpoints/step_{300k,500k,500k}.pt` | block-S completion 0.9928 / 0.9881 / 0.9888 (`selections.json`) | **seed 3** |
| IPPO v5 | `ippo_seed{1,2,3}/checkpoints/step_{500k,250k,500k}.pt` | block-S completion 0.9878 / 0.9893 / 0.9881 | **seed 3** |

MADQL-v2 n3 is in no arm. It is deferred under D8.

## 3. Experiment counts

**Column definitions:**
- *Original (as counted)* = the number written in `05` §B.4.
- *Original (unique)* removes runs that §B.4 counts twice.
- *Reused* = an identical task from another arm of this campaign, executed once.
- *Additional* = new runs beyond the original unique count.
- ***Total unique*** = the number of episodes (or queries) that will actually be **executed**.

| Experiment / arm | Original (as counted) | Original (unique) | Reused | Additional | **Total unique (executed)** |
|---|---|---|---|---|---|
| E5-OFF, rule-based controllers (baseline, reference), **run with the shared runner (A8)** | 1 200 | 1 200 | 0 | 0 | **1 200** |
| E5-OFF, learned (MADQL, MAPPO, IPPO × 3) | 3 600 | 3 600 | 0 | +1 800 | **5 400** |
| E5-RSD, A\* only (A2) | — | — | 0 | +2 700 | **2 700** |
| Shield ablation: off arm | 300 | 0 | **450 (E5-OFF cells full / A\* / auction)** | 0 | **0** |
| Shield ablation: predictive arm | 300 | 300 | 0 | +150 | **450** |
| E6 | ≈ 1 500 | 1 320 | overlapping cells counted once | +440 | **1 760** |
| E7 (Revision 4: synthetic, NYC, maze; Olist dropped, A10/A13) | 800 | 800 | 0 | +100 | **900** |
| **All episodes** | **7 700** | **7 220** | **450** | **+5 490 / +5 190** | **12 710 / 12 410 total unique episodes** |
| E1-maze planner queries (not episodes) | 4 000 | 4 000 | 0 | 0 | **4 000** |

**Accounting clarifications:**
- **12 710 / 12 410 are total unique executed episodes, not additional episodes.** The additional episodes relative to the original unique design are +5 490 / +5 190.
- **The 1 200 rule-based E5 episodes are included** in 12 710 / 12 410. They are executed with the shared runner (`src/robocoord/experiments/final_eval.py`, which calls the frozen `marl.evaluation.run_episode`) on the approved E5 seeds 20 500–20 549. No historical `e5_recovery*` record is reused (A8).
- **Shield accounting (A3):** the 450 off-arm episodes are the E5-OFF episodes of the cells full / A\* / auction for the 9 learned policies. They are counted once, in E5-OFF. The 450 predictive-shield episodes are new.

## 4. Runtime estimate (measured timings, this machine)

**Machine:** Windows 11, CPython 3.14.3, Intel Core i7-1355U (2 performance + 8 efficiency cores, 12 logical CPUs), AC power.

**Timing source:** the stored per-episode `wall_s`, measured under 10-way concurrency:
- `results/dev6a/phase6/eval/records.jsonl` (22 080 episodes);
- `results/experiments/e5_recovery*`;
- `results/dev6/shield/records.jsonl`.

**Calibration:** the Phase 6 per-episode times sum to 58.34 CPU-hours, and that run took 5 h 51 min on 10 workers. So **wall-clock ≈ CPU-hours ÷ 10**.

| Measured mean s per episode | A\* | RRT\* |
|---|---|---|
| Baseline | 0.45 | 19.2 (`e5_recovery`: 7.9–8.4) |
| Reference (`e5_recovery_reference`) | 0.67–0.88 | 9.1–14.8 |
| MADQL OFF / R+S+D | 2.05 / 1.23 | 123.3 / 56.1 |
| IPPO OFF / R+S+D | 0.95 / 0.81 | 24.8 / 21.7 |
| MAPPO OFF / R+S+D | 0.89 / 0.80 | 24.5 / 20.6 |
| Predictive shield, full level, MADQL / PPO | 3.30 / 0.59 | — |

| Item (all planned executions) | CPU-hours | Wall-clock, 10 workers |
|---|---|---|
| E5-OFF rule-based (1 200; **includes A8**) | 2.7 | 0.3 h |
| E5-OFF learned (5 400) | 44.1 | 4.4 h |
| E5-RSD A\* (2 700) | 0.7 | 0.1 h |
| Shield predictive (450) | 0.2 | < 0.1 h |
| E6 (1 760): **extrapolated** (cost assumed proportional to N) | 6–8 (worst case 20) | 0.7 h (worst case 2 h) |
| E7 (1 200) | 0.3–1 | < 0.1 h |
| E1-maze (4 000 queries) | 1–2 (worst case 25) | 0.2 h (worst case 2.5 h) |
| **Total** | **≈ 55–59 (worst case ≈ 94)** | **≈ 5.5–6 h (worst case ≈ 9.5 h)** |

**What the estimate covers:**
- It **includes** A8 (the 1 200 rule-based episodes) and every planned execution of §3.
- It **excludes**:
  - data preprocessing (minutes);
  - the fidelity sampling of §7 (≈ 10 000 scenario generations without simulation, minutes);
  - the per-cell overhead of loading checkpoints in each worker process (seconds);
  - statistical analysis.

## 5. Research questions and statistics (unchanged)

| Experiment | Question (`05` §B.4) | Arm answering it | Added (separate family) |
|---|---|---|---|
| E5 | Best planner × controller × allocator in static vs dynamic settings; H4; H6 (shield) | E5-OFF and the shield ablation | E5-RSD, family F: F1 = R+S+D − OFF per learned family on A\* (a test-seed replication of Phase 6 H-L2); F2 = forward system vs baseline and vs reference, descriptive |
| E6 | Scaling of runtime and quality; generalisation to larger teams | E6 with learned controllers **in R + S + D** (A4). Statements concern *policy + supervisor* | — |
| E7 | Do conclusions hold on Kaggle-derived scenarios, out of distribution? | E7 OFF arms | E7 R+S+D arms |

**Statistics** (`05` §B.3):
- paired bootstrap, Wilcoxon, Holm within each metric family, rank-biserial r;
- algorithm level: two-level bootstrap without p-values;
- added arms are never pooled with original arms;
- the Holm families grow with the MAPPO/IPPO split, and family sizes are reported;
- no global family-wise error rate is claimed.

## 6. Seeds (approved, A6)

**E5 = 20 500–20 549**, a fresh range.

20 200–20 249 had been used, intentionally and as planned (`e5_prelim.toml` lines 4 and 17), as a preliminary non-learned slice of E5. But the diagnosis of the baseline's failures on those seeds motivated endpoint recovery, which is now part of the baseline system. Reusing them could have given the baseline an optimistic bias. The fresh range removes that risk, at the cost of losing the descriptive pairing with the Issue #4 records.

| Range | Use |
|---|---|
| 0–9 999 · 10 000–10 019 · 10 020–10 099 | training · validation A · validation B |
| 11 000–11 119 · 12 000–12 199 · 13 000–13 079 · 14 000–14 199 | Issue 6A Blocks C · D · S · V (to be added to `05` §B.1, D7) |
| 20 000–20 019 · 20 100–20 129 · 20 200–20 249 | E2 · E3b · Issue #4 comparison |
| **20 300–20 349 · 20 400–20 419 · 20 500–20 549** | **E7 · E6 · E5** |
| 30 000 · 30 400 · 30 500–30 509 · 31 000 · 32 000 · **33 000** · 39 900 | E1a · E3a · perf · E1b · E1c · **E1-maze** · a test fixture (micro-benchmark seed bases, used as RNG keys) |

**Automated checks** (`tests/unit/experiments/test_final_eval.py`, passing):
- every range in `final_eval.SEED_REGISTRY` is pairwise disjoint;
- `TEST_BLOCKS` equals the approved E5/E6/E7 ranges and lies inside the test range;
- E5 does not intersect the Issue #4 seeds;
- no seed in any `configs/experiments/*.toml` lies in an E5/E6/E7 block;
- every config seed lies in a documented range;
- the runner's guard rejects any seed outside its block, including test seeds under a validation-block name.

---

## 7. Fidelity checks (A7): complete definitions — FROZEN 2026-12-01 (Revision 4)

**Scope (A10):** the applicable datasets are **K2 (NYC)** and **K3 (mazes)**. Every K1 (Olist) item below is **not applicable** in the current scope and is kept only as the documented fallback; it is not part of the frozen constants.

**Freezing procedure:**
1. Write `configs/data/fidelity.toml` with exactly the constants of §7.6.
2. Record its SHA-256 in the verification log.
3. Only then compute any real-data fidelity statistic.

After step 2 no definition, filter, sample size or threshold changes. A failing dataset is reported as failing. The fidelity checker refuses to run if the TOML's hash differs from the value recorded in each manifest.

### 7.1 Notation and data flow

- **Source rows** pass the filters of §7.2 and then the clip box. Let n_src be their count.
- Source points are projected and mapped to cells **without snapping**. Snapping needs a map, and the reference histogram must not depend on any particular map.
- **Sampler output** is the tasks of the data-driven generator (§8). It is produced from scenario seeds σ ∈ {0, …, 9 999} (the training range; never test seeds), **one scenario per seed, all 10 000 seeds, no early stop**.
- N_rel is the number of arrival releases produced (random, ≈ 10⁵; reported). N_task is the number of all tasks, initial plus arrivals (≈ 2.6 × 10⁵; reported).

### 7.2 Source filters

**K2: NYC taxi.** Source (A11): `train.csv` from `train.zip` of the Kaggle competition `nyc-taxi-trip-duration` (licence "Subject to Competition Rules"), downloaded by the student after personally accepting the competition rules; **not** the `yasserh/nyc-taxi-trip-duration` mirror. A row r is kept iff all of:
1. `pickup_datetime` parses with `datetime.fromisoformat`;
2. `pickup_longitude`, `pickup_latitude`, `dropoff_longitude` and `dropoff_latitude` parse as finite floats;
3. both endpoints lie in the **study box** R = {λ ∈ [−74.03, −73.90], φ ∈ [40.70, 40.88]} (degrees, closed intervals);
4. the pickup and drop-off coordinates are not identical;
5. after §7.3, both projected endpoints lie in the clip box;
6. **(R4-3)** after §7.3, the **unsnapped** pickup cell differs from the unsnapped drop-off cell (same-cell trips are removed from the source population, because the generator can never emit them).

Every K2 statistic of §7.4 and the arrival profile λ̂ of §8 use **exactly the rows passing filters 1–6** (R4-4). The row counts after each filter are reported.

Timestamps are used as written (local NYC time). `trip_duration` and the other columns are not used. R is a coarse rectangle around Manhattan; it also covers small parts of New Jersey, Brooklyn and Queens.

**K1: Olist — not applicable (dropped from the current scope, A10; documented fallback only).** A **task row** is an (order, seller) pair: `order_items` joined with `orders` on `order_id`, with `sellers` on `seller_id` and with `customers` on `customer_id`, deduplicated on (order_id, seller_id). It is kept iff:
1. `order_purchase_timestamp` and `order_estimated_delivery_date` parse;
2. `order_status` ∉ {`canceled`, `unavailable`};
3. the customer city and the seller city, lower-cased with accents removed (Unicode NFKD, combining marks dropped), both equal `sao paulo`;
4. both zip prefixes have a **geocode**;
5. after §7.3, both endpoints lie in the clip box.

The geocode of a prefix is the arithmetic mean of `geolocation_lat`/`geolocation_lng` over that prefix's rows lying in SP = {λ ∈ [−46.83, −46.36], φ ∈ [−24.01, −23.36]}. Prefixes with no such row have no geocode.

### 7.3 Projection, clip box, cells, snapping

- **Projection** (equirectangular):
  - X = R_E·(λ − λ₀)·cos φ₀ and Y = R_E·(φ − φ₀);
  - λ, φ in radians; R_E = 6 371 008.8 m;
  - (λ₀, φ₀) = the centre of the study box (R or SP), fixed *before* clipping so the projection does not depend on the data.
- **Clip box** B = [X₀.₀₁, X₀.₉₉] × [Y₀.₀₁, Y₀.₉₉]:
  - per-axis percentiles (NumPy `percentile`, method "linear") over the multiset of **all pickup and all drop-off points** of rows passing filters 1–4 (1–4 for K1);
  - rows with either endpoint outside B are dropped (not clamped).
- **Cells:**
  - u = (X − X_lo)/(X_hi − X_lo), v = (Y − Y_lo)/(Y_hi − Y_lo) ∈ [0, 1];
  - x = min(W − 1, ⌊W·u⌋), y = min(H − 1, ⌊H·v⌋), with W = H = 32 (E7 map size);
  - y increases northwards (`core.grid`);
  - the two axes are scaled independently, as `06` §4.2 documents. The resulting distortion is reported as the box aspect (X_hi − X_lo)/(Y_hi − Y_lo).
- **Snapping** (generator only):
  - If (x, y) is blocked on the scenario map, it is replaced by the nearest free cell under 4-connected BFS over in-bounds cells (blocked cells may be crossed by the search; only the target must be free).
  - **(R4-2)** Ties at equal distance are broken **uniformly at random** among the tied free cells, using the generator's stream `rng` of §8.2 (`data/geo.py`, `snap(grid, cell, rng)`). The draw is part of the pure function (family, σ) → `ScenarioSpec`, so the result is deterministic per scenario and identical across paired arms. A draw is made only when two or more cells tie.
  - The snap distance d ∈ ℕ (steps) is recorded per sampled endpoint.

### 7.4 Statistics

**(a) Arrivals: hour of day (K2).**
- Source hour k_src(r) = clock hour (0–23) of `pickup_datetime`, over the rows passing filters 1–6 (R4-4: the same rows as λ̂).
- Simulated hour of a release at step t in a scenario with start hour-of-week h₀ (§8): k_sim = (h₀ + ⌊t/s⌋) mod 24, with s = 50.
- **Only arrival releases (t ∈ {0, …, 200}) enter. The initial tasks are excluded.**
- Bins k = 0, …, 23, with the origin fixed at midnight.
- p(k) = count(k)/total; F(k) = Σ_{j ≤ k} p(j).
- **D = max_{k ∈ {0..23}} |F_sim(k) − F_src(k)|.**

**(b) Spatial: pickup blocks (K2).**
- Block b(x, y) = (⌊x/4⌋, ⌊y/4⌋): 8 × 8 = 64 blocks on the 32 × 32 grid.
- q_src(b) = share of source pickup cells (unsnapped) in b, over the rows passing filters 1–6.
- q_sim(b) = share of sampled pickup cells (snapped, all N_task tasks) in b.
- **r = Pearson correlation** of the two 64-vectors, with population moments.
- **Noise ceiling:**
  - split the source rows by row index parity (even, odd) into q_src^even and q_src^odd;
  - r_ceil = Pearson(q_src^even, q_src^odd).
- **Reported alongside:** the mean snap distance, its 95th percentile, and the share of snapped endpoints. They are not thresholded.

**(c) Priority (K1 only) — not applicable in the current scope (A10).**
- σ(r) = (estimated − purchase) in days, as a float (seconds/86 400).
- t₁ and t₂ are the 1/3 and 2/3 quantiles of σ over source task rows (NumPy `quantile`, method "linear").
- π(r) = 3 if σ ≤ t₁; 2 if t₁ < σ ≤ t₂; 1 if σ > t₂. **A slack equal to a boundary takes the higher priority** (deterministic tie rule).
- p_src(ℓ) and p_sim(ℓ) are the shares of level ℓ ∈ {1, 2, 3} over source rows and over sampled tasks (all N_task).
- **Δ = max_ℓ |p_sim(ℓ) − p_src(ℓ)|.**

### 7.5 Decision rules and threshold rationale

| Check | Pass iff | Rationale |
|---|---|---|
| Arrivals | **D ≤ 0.05** | D is the KS distance used as an **effect size**. Hour of day is discrete (24 bins), which invalidates KS p-values, and with n_src ≈ 10⁵–10⁶ any p-value would flag negligible differences. D ≤ 0.05 means no more than 5 percentage points of cumulative arrival mass misplaced. For a correct generator, E[D] is of order 1.36/√N_rel ≈ 0.004 at N_rel ≈ 10⁵ (§8.4 shows the generator is unbiased in expectation), so the margin to 0.05 is > 10×. A wrong time compression, a wrong h₀ or a timezone shift of 1 h on a diurnal profile gives D well above 0.05 |
| Spatial | **r ≥ 0.90 and r_ceil ≥ 0.95**; if r_ceil < 0.95 the check is **inconclusive** (not a pass) | 64 blocks keep ≈ 4 000 sampled pickups per block on average (N_task ≈ 2.6 × 10⁵), so sampling noise is ≈ 1.6 % relative. The 0.10 margin absorbs mass moved across block borders by snapping (reported). The ceiling rule prevents a pass when the source is nearly uniform, where r would measure noise rather than fidelity |
| Priority (K1; not applicable, A10) | Δ ≤ 0.02 | Standard error of a share at N_task ≈ 2.6 × 10⁵ is ≤ 0.001. 0.02 is > 20 standard errors, so only a systematic error (wrong column, inverted rule, join loss) can exceed it. p_src, not 1/3, is the reference, because the tie rule makes the source shares unequal |
| K2 priority | not applicable | No urgency signal. Synthetic priority distribution (§8.2) |
| K3 maps | conversion validity (§7.7), no statistical threshold | — |

**A dataset passes fidelity iff every applicable check passes.** An inconclusive spatial check is not a pass.

### 7.6 Frozen constants (`configs/data/fidelity.toml`, 2026-12-01)

`W = H = 32`; block = 4 × 4; study box `R` as in §7.2; `R_E = 6 371 008.8`; clip percentiles 1 and 99 (linear); source filters 1–6 of §7.2 (filter 6 = same-cell removal, R4-3); one filtered population for λ̂, k_src and q_src (R4-4); s = 50; h₀ ∈ {0, …, 167}; arrival window t ∈ {0, …, 200}; base rate r = 0.05; arrival rule **Bernoulli** p_t = min(1, r·λ̂) with the **cap guard** of §8.2 (R4-1); scenario seeds 0–9 999; thresholds D ≤ 0.05, r ≥ 0.90, r_ceil ≥ 0.95; snap tie rule **uniform random over tied cells from the generator stream** (R4-2); OD redraw limit 100. The K1 constants (SP box, Δ, priority tie rule) are not frozen (A10).

### 7.7 K3 conversion validity (facts observed so far)

One file has been downloaded (`imperfect_maze/maze0_dim52.txt`). Its format is space-separated `0`/`1` rows with **1 = wall**, and the shape is **(2d + 1) × (2d + 1) = 105 × 105** for d = 52.

The dataset's "10 × 10 to 150 × 150" therefore refers to d, so grids range from about 21 × 21 to **301 × 301**.

**Validity per converted maze** (`data/mazes.py`):
- shape equals (2d + 1)²;
- values ∈ {0, 1};
- only the largest 4-connected open component is kept, and its share is reported;
- the `.map` round trip is identical.

The downloaded maze converts with all 6 153 open cells in one component.

---

## 8. Data-driven task generator (A9): precise interaction — FROZEN 2026-12-01 (Revision 4)

Applies to **K2 (NYC)** only in the current scope (A10). family_id 2 (Olist) is reserved and unused.

### 8.1 What stays identical to the synthetic family

For a scenario seed σ, the generator first builds the synthetic instance `LEVELS["full"].sample(σ)`, i.e. `e5_scenario(σ, "full", size=32, density=0.15, robots=8, tasks_per_robot=2, obstacles=8, max_steps=400, arrival_rate=0.05, arrivals_until=200)`. It keeps unchanged:
- the **map**;
- the **robot starts**;
- the **8 dynamic obstacles** (4 random walks, 4 patrols);
- the **6 map events** (blocked 20 steps each);
- the **horizon T = 400**.

It removes the 16 scheduled tasks and the Bernoulli arrival specification, and replaces them with data-driven **scheduled tasks** (§8.2). The resulting `ScenarioSpec` has `arrivals = ArrivalSpec()` (kind "none"), so **the engine draws no random tasks at run time**.

### 8.2 Tasks

All draws use one generator `rng = default_rng([crc32(b"issue7-data-tasks"), family_id, σ])`, with family_id 1 = NYC and 2 = Olist. It is independent of every engine stream and of the controller.

1. **Start hour-of-week:** h₀ = `rng.integers(0, 168)` (uniform; hour 0 = Monday 00:00).
2. **Initial tasks:** 16 tasks (= tasks_per_robot × N, as in the synthetic family) with release time 0. These model a backlog present at the start. Their time-of-day carries no meaning and they are excluded from the arrival check.
3. **Arrivals:** for each step t = 0, 1, …, 200 (the engine's Bernoulli window is t ≤ `until`, `world/arrivals.py:75`):
   - one arrival with probability p_t = min(1, r·λ̂(w(t))), where r = 0.05 and w(t) = (h₀ + ⌊t/s⌋) mod 168, s = 50 steps per simulated hour (**Bernoulli, R4-1**; the Poisson alternative was rejected);
   - **cap guard (R4-1, mandatory):** before any task is generated, `data.arrivals.cap_report` is computed on the real λ̂. The generator refuses to run unless **no** hour-of-week is capped (max λ̂ ≤ 1/r = 20). If the guard fails, the work stops and the failure is reported; the rule is not changed without the student's approval;
   - drawn as `rng.random() < p_t`, in step order;
   - λ̂ is the source hour-of-week profile (counts per hour-of-week of the source timestamps, divided by their mean, so mean(λ̂) = 1). There is no smoothing.
4. **Origin–destination:**
   - For each task, in creation order (initial tasks first, then arrivals by t), draw a source row index uniformly with replacement from the n_src filtered rows (`rng.integers(0, n_src)`).
   - Map both endpoints to cells (§7.3), then snap each on the scenario map, **pickup first, then drop-off**; a tie draw (R4-2) uses the same `rng`, immediately at the snap that needs it.
   - If pickup = drop-off after snapping, or they are not mutually reachable on the static map, draw a new row index (at most 100 attempts; an exhausted task is dropped and counted).
   - **The OD draw is independent of the release time:** the time–location correlation of the source is not modelled (a documented information loss).
5. **Priority:**
   - **NYC:** as in the synthetic family. Initial tasks get `rng.integers(1, 4)` (uniform 1–3); arrivals get level ℓ with probabilities (0.5, 0.3, 0.2) for ℓ = 1, 2, 3.
   - **Olist:** not applicable (A10).

### 8.3 Time scale and episode duration

| Quantity | Value | Simulated time |
|---|---|---|
| Steps per simulated hour | s = 50 | — |
| Arrival window | t = 0…200 (201 steps) | 4.02 h |
| Episode horizon | T = 400 steps | 8 h |
| Hour-of-week at step t | w(t) = (h₀ + ⌊t/50⌋) mod 168 | — |

- Each episode samples a different 4-hour window of the source week, chosen by h₀.
- The **number** of arrivals per episode therefore varies with the time of day (the diurnal shape).
- Their **mean over h₀** equals the synthetic family's: E_h₀[Σ_t p_t] = r·Σ_t E_h₀[λ̂(w(t))] = 0.05·201·mean(λ̂) = 10.05 (when no p_t is capped at 1, which needs λ̂ ≤ 20).
- **Magnitude is matched to the synthetic family; shape and location come from the data.** This instantiates `06` §4.3 ("magnitude is an experimental factor") with the synthetic rate rather than the utilisation formula, so that E7's families differ only in *where* and *when* tasks appear.
- Tasks released after the window and tasks undelivered at T are handled exactly as in the synthetic family. The episode terminates when every task is delivered (`sim/engine.py`).

### 8.4 Why the arrival check is unbiased

For a fixed step offset j = ⌊t/s⌋ and h₀ uniform on {0…167}, w(t) is uniform on {0…167}. The expected number of releases at hour-of-week w is therefore proportional to r·λ̂(w), the same for every offset. Summed over steps, P(release at hour-of-week w) ∝ λ̂(w) ∝ the source frequency of w. Folding to hour of day gives the source hour-of-day distribution, so E[D] → 0 as N_rel grows. This holds exactly as long as no p_t is capped.

### 8.5 Identical instances across paired arms

- The scenario for (family, σ) is a **pure function** of (family, σ, the frozen constants, the processed data files): no wall time, no global state. Every controller arm therefore receives the same `ScenarioSpec`, including the same pre-sampled tasks and release schedule.
- The engine's own streams (obstacles, map events, planner randomness) are derived from σ as for the synthetic family. They are identical across arms up to the point where trajectories differ, exactly as in every earlier paired experiment.
- **Automated check (to be implemented with the generator):**
  - the runner stores `instance_sha256` = SHA-256 of a canonical serialisation of the `ScenarioSpec` in every record;
  - the analysis refuses to pair records of different arms whose `instance_sha256` differ.

  This is the same safeguard Phase 6 used (`instance_check.json`).
- A unit test will assert that two independent generations of the same (family, σ) give byte-identical specs, and that the specs of different σ differ.

### 8.6 What is lost or assumed

- Time–space correlation of demand (OD drawn independently of time).
- Absolute demand volume (matched to the synthetic rate).
- Street topology (data shapes demand only; the map is synthetic).
- Day-of-week effects survive in λ̂ (hour-of-week); the 2016–2018 calendar does not.
- For NYC: no urgency signal.
- Same-cell trips are removed from the population (R4-3), so very short trips are under-represented by construction (their share is reported).
- For Olist: not applicable (A10).

---

## 9. E7 and E1-maze

**E7 (A13, Revision 4):**
- **Families (3):** synthetic = `LEVELS["full"]`; NYC (K2, §8); maze (K3). Olist dropped (A10).
- **Arms (6):** reference, baseline, MADQL seed 2 {OFF, R+S+D}, MAPPO seed 3 {OFF, R+S+D}; A\* and auction; seeds 20 300–20 349.
- **Count:** 3 families × 6 arms × 50 seeds = **900 episodes**.
- **Maze family:** imperfect mazes only (perfect mazes have no loops, so robots cannot pass one another). Requested d = 21 (43 × 43 grid, ≈ 880 open cells, close to the ≈ 865 free cells of the synthetic 32 × 32, 15 % maps, so the families differ in topology rather than free area). Pool: up to 10 imperfect d = 21 mazes chosen with the selection rule below (seed 33 000, kind imperfect). Per scenario σ, the maze is pool[i] with i = `default_rng([crc32(b"issue7-maze-map"), σ]).integers(len(pool))`. Everything else is generated **exactly as `e5_scenario(σ, "full", …)` of the synthetic family** (same parameters: 8 robots, 16 scheduled tasks, 8 obstacles = 4 random walks + 4 patrols, 6 map events of 20 steps, Bernoulli arrivals r = 0.05 until 200, T = 400, the same random streams), with the random-density map replaced by the converted maze map. The maze generator is implemented and unit-tested before any E7 run.
- **Statistics:** within-family comparisons are paired at seed level (as E5 v2: cluster unit = seed, Wilcoxon on seed means, Holm per metric with family sizes); cross-family comparisons are descriptive.

**E1-maze (A12, Revision 4):** 5 sizes × 10 mazes × 20 start–goal pairs × {A\*, RRT\* 500 / 2 000 / 5 000} = **4 000 queries**; cap 30 s; seed base 33 000.
- **Requested sizes:** d ∈ {10, 15, 31, 63, 100}, i.e. grid sides 2d + 1 ∈ {21, 31, 63, 127, 201} (31, 63, 127 next to E1a's 32, 64, 128; 21 is the smallest available; 201 extends the range).
- **Selection rule (fixed before any listing is seen):** for each requested d, take 5 perfect and 5 imperfect mazes; within each kind, sort the files of that d by maze index and choose without replacement with `default_rng([33 000, d, k])` (k = 0 perfect, 1 imperfect).
- **Fallback (recorded, never silent):** if a requested d has fewer than 5 files of a kind, that kind is taken from the nearest d with at least 5 files of that kind (ties → the smaller d). The selection file records, per size and kind, the **requested d, the actual d, the file counts available at both, and every substitution**; the report states substitutions explicitly.
- Only the selected files are downloaded (never the full dataset). The file list comes from the dataset's file listing, which lists names without downloading data.

## 10. Change list

| # | Change | Status |
|---|---|---|
| A1 | E5 "PPO" → MAPPO v5 and IPPO v5 (separate families) | **Approved** |
| A2 | E5-RSD, A\* only (2 700); no RRT\* RSD half | **Approved** |
| A3 | Shield: 450 off reused from E5-OFF, 450 predictive new | **Approved** |
| A4 | E6 + IPPO; learned controllers in R + S + D | **Approved** |
| A5 | E7 OFF/RSD arms; Olist conditional | **Approved** |
| A6 | E5 20 500–20 549; E6 20 400–20 419; E7 20 300–20 349; E1-maze 33 000; automated overlap checks | **Approved**; checks implemented and passing |
| A7 | Fidelity definitions §7 | **Approved and frozen 2026-12-01** (`configs/data/fidelity.toml`) |
| A8 | Rule-based E5 via the shared runner; no historical records reused | **Approved** |
| A9 | Data-driven task generator §8 | **Approved and frozen 2026-12-01** |
| A10 | Issue 7 scope: K3 mazes + K2 NYC; K1 Olist and K4 Stanford Drone dropped, kept as documented fallbacks | **Approved 2026-12-01** |
| A11 | NYC source = Kaggle competition `nyc-taxi-trip-duration` `train.zip`, used only after the student personally accepts the competition rules; academic, non-commercial use; no redistribution of raw or derived NYC data | **Approved 2026-12-01** |
| A12 | E1-maze sizes d ∈ {10, 15, 31, 63, 100}, 10 mazes per size, recorded fallback | **Approved 2026-12-01** |
| A13 | E7 = 3 families × 6 arms × 50 seeds = 900 episodes; maze family = imperfect d = 21 | **Approved 2026-12-01** |
| R4-1 | Poisson arrivals | **Rejected**; Bernoulli kept, with the mandatory real-data cap guard (§8.2) |
| R4-2 | Random snap tie-break from the generator stream | **Approved** |
| R4-3 | Same-cell source-trip filter (filter 6) | **Approved** |
| R4-4 | One filtered population for λ̂ and the hour-of-day / spatial references | **Approved** |

**Minimum defensible fallback if time runs short:**
- E6 one-factor-at-a-time only (−480 episodes);
- E7 without Olist (adopted in Revision 4, A10);
- E1-maze with A\* and RRT\* 2 000 only.

E5-OFF is not reduced.
