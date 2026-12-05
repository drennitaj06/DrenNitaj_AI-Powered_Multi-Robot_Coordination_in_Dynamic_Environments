# AC-8 complexity scaling: measurements for the unmeasured and single-size rows of `04` §9 (Issue #8)

| | |
|---|---|
| Date | 2026-12-05 |
| Scope | Acceptance criterion AC-8 (`01` §9): compare the documented complexity with measured scaling for the rows of `04` §9 that `04` §9.1 (Phase F audit) listed as *not measured* (5) or *single size or configuration only* (6) |
| Approved | Gate 1, option A, by the student (2026-12-05): bounded micro-benchmark harness, 4–6 sizes per series, raw results under `results/complexity/`, no conditional RRT\* experiments, no repetition of existing benchmarks |
| Harness | `tools/complexity/bench.py` (tests: `tests/tools/test_complexity_bench.py`) |
| Final run | `results/complexity/2026-12-05-ac8-r3/` (local, git-ignored: `samples.csv` with every timed call or step, `summary.json`, `tables.md`) |
| Record | `verification-log.md` V-30 |

## 1. What this note does and does not claim

- A fitted exponent is a description of the measured range. It is **not** an asymptotic bound, and no bound in `04` is proved or disproved by these data.
- An upper bound $O(f)$ is *consistent* with a measured exponent below or near the exponent of $f$. A measured exponent above it, if it is not explained by overhead or workload, would point to a mismatch between the stated bound and the code. Two such mismatches were found by reading the code (§4); the measurements agree with the corrected bounds.
- Every number comes from one machine, one process and one power state. They are relative measurements (growth with size) and are not comparable with the mains-power figures of NFR-PERF-1 or NFR-PERF-2.

## 2. Method

**Two kinds of measurement.**
- *Isolated micro-benchmarks* call one function on synthetic inputs whose size parameter is controlled exactly. Every call is first run once as a warm-up. The sizes are then timed **round-robin in a freshly shuffled order per round**, until each size has at least 0.3 s and at least 10 timed calls. Interleaving keeps slow drift of the machine (power, temperature) from correlating with size.
- *In-engine component timing* runs real engine episodes and wraps each component with `time.perf_counter`, the method of NFR-PERF-1 (`experiments/perf.py`). The workload:
  - A\* and the auction allocator;
  - `obstacles` dynamics on a 64 × 64 map with 15 % static obstacles and 16 moving obstacles;
  - 2 tasks per robot, no arrivals;
  - 120 steps per episode;
  - seeds 30 500–30 502, the NFR-PERF-1 micro-benchmark range, never test seeds;
  - $N \in \{4, 8, 16, 32, 64, 128\}$, with seeds in the outer loop and $N$ in the inner loop.

  Two configurations run per seed and $N$:
  - (i) the baseline controller with the deadlock resolver, endpoint recovery and the predictive shield;
  - (ii) the reference follower with the Execution Supervisor (mode `full`) and endpoint recovery, where the observation build is also timed on every view.

  A second sweep varies the map at $N = 8$ (16², 32², 64², 128² cells) for the observation build.

**Per-step statistic.** The median over all 360 steps (3 seeds × 120) of the component's time in the step. Idle steps are included, since the bounds are per step. The mean, quartiles and maximum are in `summary.json`.

**Fit rule.** A least-squares line through $\log(\text{median})$ against $\log(\text{size})$, with a 95 % t-interval for the slope. A fit is reported only when all of these hold:
- there are at least 4 sizes;
- the sizes span at least one decade;
- every median is at least 10× the timer overhead.

Otherwise the series is reported without a fit. The slope between the two largest sizes is shown as a descriptive extra: fixed per-call overhead flattens the full-range fit when the smallest sizes cost only microseconds.

**Timer.** `perf_counter` has a stated resolution of 100 ns. An empty timed region reads a median of 0–100 ns (quantised clock; 0 ns in run 3) and a p99 of 100–200 ns. The fit rule's noise floor is the larger of the median and the resolution, so 100 ns. The smallest median here is 1.1 µs, so every series passes the 10× rule. *(Run 3 computed its analysis with the median, 0 ns. The harness was corrected afterwards to use the larger value; no series' fit decision changes, because every median is ≥ 1 µs.)*

**Environment.**
- Windows 11 (build 26300), Intel64 Family 6 Model 186, 12 logical CPUs.
- CPython 3.14.3, NumPy 2.4.6, torch 2.15.0+cpu (the installed version; run 3's summary does not record it, and later runs do) with `torch.set_num_threads(1)` (single thread, so BLAS threading does not distort the growth).
- **Battery power** (45 % → 43 %) during the final run, 13:06:35–13:07:57 on 2026-12-05. Battery power slows absolute times (`05` NFR-PERF-2), which is why only growth is interpreted.

**Runs.**

| Run | Directory | Status |
|---|---|---|
| 1 | `results/complexity/2026-12-05-ac8/` | Preliminary. The observation-build map sweep keyed its sizes per instance, giving 12 points, not 4 |
| 2 | `results/complexity/2026-12-05-ac8-r2/` | Preliminary. The largest PPO sizes had only 1–2 timed calls each |
| 3 | `results/complexity/2026-12-05-ac8-r3/` | **Final.** The harness as committed |

Runs 2 and 3 used the same harness except for the minimum of 10 calls per size. Their fitted exponents agree within ±0.05 for every series (table in §3), which is the run-to-run noise estimate used here. The two-largest-size slopes are noisier, up to ±0.3 (conflict detection: 0.87 in run 2, 1.20 in run 3).

**Correctness of the measured runs.** 48 engine episodes, 0 physical collisions.

## 3. Results (final run 3; run 2's fitted exponent for comparison)

| Series | `04` §9 row | Size | Sizes and median time per call or step (ms) | Fitted exponent [95 % CI], R² | Run 2 | Slope, two largest sizes |
|---|---|---|---|---|---|---|
| `conflict_detect_arbitrate` | Conflict detection + arbitration | $N$ ($K = N/2$) | 8: 0.0139, 32: 0.0448, 128: 0.155, 512: 0.691, 2048: 3.66 | 1.00 [0.86, 1.14], 0.994 | 1.03 | 1.20 |
| `supercover_traverse` | Supercover check / segment cost | $\ell$ (cells) | 1: 0.0011, 4: 0.0018, 16: 0.0047, 64: 0.0161, 256: 0.0610, 1024: 0.261 | 0.81 [0.64, 0.98], 0.978 | 0.81 | 1.05 |
| `segment_cost` | Supercover check / segment cost | $\ell$ | 1: 0.0019, 4: 0.0031, 16: 0.0079, 64: 0.0272, 256: 0.107, 1024: 0.496 | 0.82 [0.63, 1.00], 0.974 | 0.81 | 1.11 |
| `path_monitor` | Path monitor (planner queries excluded) | $N$ | 4: 0.0395, 8: 0.0751, 16: 0.177, 32: 0.322, 64: 0.686, 128: 1.43 | 1.04 [0.99, 1.09], 0.999 | 1.02 | 1.06 |
| `deadlock_resolver` | Deadlock resolver | $N$ | 4: 0.0057, 8: 0.0072, 16: 0.0106, 32: 0.0190, 64: 0.0596, 128: 0.179 | 1.00 [0.60, 1.39], 0.926 | 0.98 | 1.59 |
| `observation_build` | Observation build | $N$ | 4: 0.0558, 8: 0.0728, 16: 0.140, 32: 0.313, 64: 0.775, 128: 2.34 | 1.10 [0.82, 1.37], 0.968 | 1.14 | 1.59 |
| `observation_build_by_V` | Observation build | $W \cdot H$ ($N = 8$) | 256: 0.0974, 1 024: 0.0722, 4 096: 0.0754, 16 384: 0.0721 | −0.06 [−0.22, 0.09], 0.591 | −0.04 | −0.03 |
| `bfs_field` | BFS distance field | $V$ (free cells) | 218: 0.0562, 865: 0.249, 3 456: 1.05, 13 918: 4.45, 55 690: 19.2 | 1.05 [1.04, 1.06], 1.000 | 1.06 | 1.06 |
| `baseline_controller` | Baseline / reference follower / shield | $N$ | 4: 0.0238, 8: 0.0383, 16: 0.0680, 32: 0.117, 64: 0.217, 128: 0.407 | 0.82 [0.77, 0.87], 0.998 | 0.80 | 0.91 |
| `reference_follower` | Baseline / reference follower / shield | $N$ | 4: 0.0023, 8: 0.0035, 16: 0.0053, 32: 0.0088, 64: 0.0159, 128: 0.0313 | 0.75 [0.64, 0.85], 0.990 | 0.70 | 0.98 |
| `shield` | Baseline / reference follower / shield | $N$ | 4: 0.0122, 8: 0.0209, 16: 0.0390, 32: 0.0705, 64: 0.132, 128: 0.236 | 0.86 [0.84, 0.89], 1.000 | 0.86 | 0.84 |
| `endpoint_recovery` | Endpoint recovery | $N$ | 4: 0.0104, 8: 0.0160, 16: 0.0297, 32: 0.0658, 64: 0.196, 128: 0.672 | 1.20 [0.89, 1.51], 0.967 | 1.19 | 1.78 |
| `supervisor` | Execution Supervisor | $N$ | 4: 0.0357, 8: 0.0597, 16: 0.0988, 32: 0.189, 64: 0.394, 128: 0.921 | 0.93 [0.79, 1.07], 0.989 | 0.89 | 1.22 |
| `madql_update_batch` | MADQL update | $B$ ($P$ = 158 469) | 32: 1.85, 64: 2.27, 128: 3.40, 256: 5.72, 512: 9.75, 1024: 17.6 | 0.67 [0.53, 0.80], 0.980 | 0.66 | 0.86 |
| `madql_update_params` | MADQL update | $P$ ($B$ = 256; widths 32–512) | 12 645: 1.17, 27 333: 1.66, 62 853: 2.65, 158 469: 5.84, 448 005: 14.5 | 0.71 [0.54, 0.89], 0.982 | 0.68 | 0.88 |
| `ppo_update_samples` | PPO iteration | $n = E N T_r$ ($P_\pi + P_V$ = 315 910) | 500: 92.0, 1 000: 131, 2 000: 208, 4 000: 382, 8 000: 736 | 0.75 [0.59, 0.92], 0.985 | 0.75 | 0.95 |
| `ppo_update_params` | PPO iteration | $P_\pi + P_V$ ($n$ = 2 000; widths 32–512) | 25 158: 53.1, 54 406: 69.1, 125 190: 113, 315 910: 216, 893 958: 528 | 0.65 [0.47, 0.83], 0.978 | 0.68 | 0.86 |

*PPO:* IPPO, $K = 4$ epochs, 4 minibatches, `target_kl` off so that every epoch runs. *MADQL:* one gradient update (online and target forward passes, backward pass, clipping, Adam step) on synthetic batches of the real observation size $d_o = 356$.

## 4. Row by row

**Conflict detection + arbitration** (bound $O(N + K)$ expected, hashing; previously *not measured*).
- *Measured:* synthetic joint proposals with $K = N/2$ obstacles on grids sized to keep density constant, $N$ = 8–2 048 (2.4 decades). Exponent 1.00.
- *Comparison:* consistent with linear expected time.
- *Not measured:* the hash worst case and the arbitration cascade on adversarial inputs.
- The engine-level "arbitration time per step" that the E6 analysis lists as not measured remains unmeasured *inside E6*.

**Supercover check / segment cost** (bound $O(\ell + 1)$; previously *not measured*).
- *Measured:* random non-axis-aligned segments, $\ell$ = 1–1 024 cells (3 decades).
- *Comparison:* the full-range exponent (0.81–0.82) is flattened by the constant term at small $\ell$. Between 256 and 1 024 cells the slope is 1.05–1.11, the behaviour of an affine $a + b\ell$ cost. Consistent with the bound.

**Path monitor** (previously *not measured*).
- *Code reading:* on a non-degraded plan, the T2 check rebuilds the robot's constraint snapshot every step. The per-robot cost is therefore $O(H_r + H_v + \min((2r_s+1)^2, K) + \lvert Z_i\rvert r_{\text{infl}}^2)$, not the stated $O(H_r + H_v)$. `04` §5.2 and §9 now state the implemented bound.
- *Measured:* the monitor's time minus the time of its planner queries (`plan_with_procedure`); the constraint build of a query stays in the monitor's time. Over $N$ = 4–128, exponent 1.04 [0.99, 1.09]: a constant cost per robot, consistent with $O(N)$ per step at fixed parameters.
- *Not measured:* the dependence on $H_r$, $H_v$, $r_s$ and $r_{\text{infl}}$, which were not varied.

**Deadlock resolver** (bound as implemented $O(N\log N + NL)$ per step, plus $O(c(V + K + N + cL))$ per detection attempt; previously *not measured*).
- *Measured:* the full-range exponent is 1.00, but the slope between 64 and 128 robots is 1.59 (1.67 in run 2).
- *Code reading:* the per-step part is linear (successor map, cycle search) plus work per active cycle and detour. On a fixed 64 × 64 map, the number of cycles, detours and detection attempts grows with congestion, so the workload is not constant in $N$.
- *Comparison:* the series is consistent with the bound as implemented, but it does **not** isolate the $N\log N$ term. Attempts and detours per step were not counted.

**Observation build** (previously *not measured*).
- *Code reading:* the stated $O(V + N r^2)$ per step is not what the code does.
  - Each robot scans **all** robots and **all** obstacles to fill its window channels, so the cost is $O(N^2 + NK + N r^2)$ per step.
  - The padded static map is cached per map version, so the $O(V)$ term is paid once per map version, not per step.
  - `04` §8 and §9 now state the implemented bound.
- *Measured, N:* over $N$ = 4–128, full-range exponent 1.10, with a slope of 1.59 (1.65) between 64 and 128. The $N^2$ term becomes visible at the top of the range, consistent with the implemented bound.
- *Measured, map size:* at $N = 8$ and 256–16 384 cells (1.8 decades), the time is flat (exponent −0.06, CI includes 0), consistent with the cached $O(V)$ term.

**BFS distance field** (bound $O(V)$; previously *single size*).
- *Measured:* $V$ = 218–55 690 free cells (2.4 decades). Exponent 1.05 [1.04, 1.06], R² = 1.000.
- *Comparison:* the time per free cell rises from 0.26 µs to 0.35 µs. The CI just excludes 1.0. The code enqueues each free cell once and inspects 4 neighbours, so there is no algorithmic super-linear term. The small excess is attributed, untested, to memory effects of large Python lists. Read as close to linear, consistent with $O(V)$ within this caveat.

**Baseline controller, reference follower, shield** (bound $O(N)$; previously *single size*).
- *Measured:* exponents 0.82, 0.75 and 0.86 over $N$ = 4–128; slopes between the two largest sizes 0.84–0.98.
- *Comparison:* consistent with linear time per step, with fixed overhead at small $N$.

**Endpoint recovery** (bound as implemented $O(N^2 + K + N\lvert J\rvert)$ per step; previously *single size*).
- *Measured:* full-range exponent 1.20; slope between 64 and 128 robots 1.78 (1.74).
- *Comparison:* the per-step blockage tracking that scans all robots per robot (`04` §9.1, Phase F) becomes the dominant term at the top of the range. Consistent with the as-implemented quadratic bound, and incompatible with the earlier design statement $O(N + K + \lvert J\rvert)$, which Phase F had already corrected.
- *Not separated:* the trigger-driven searches (retreat BFS, parking BFS, cut vertices).

**Execution Supervisor** (bound $O(N^2 + N(K_{\text{osc}} + \min((2r_s+1)^2, K)) + N\log N + M + K)$ per step; previously *single size*).
- *Measured:* mode `full` with the reference follower as the proposing controller, $N$ = 4–128. Exponent 0.93; slope between 64 and 128 robots 1.22 (1.28).
- *Comparison:* consistent with the quadratic worst case; the quadratic term is not reached in this workload.
- *Not measured:* with learned policies, whose proposals trigger more recoveries.

**MADQL update** (bound $O(BP)$; previously *single configuration*).
- *Measured:* exponents in $B$ 0.67 and in $P$ 0.71 over 1.5 decades each. Slopes between the two largest sizes 0.86 and 0.88.
- *Comparison:* sub-linear growth at small sizes, because fixed per-update costs (Python and torch dispatch, an Adam step whose cost depends on $P$ but not on $B$) dominate there. Consistent with $O(BP)$.

**PPO iteration** (bound $O(K E N T_r (P_\pi + P_V))$; previously *single configuration*).
- *Measured:* exponents in the sample count $n = ENT_r$ 0.75 and in the parameter count 0.65. Slopes between the two largest sizes 0.95 and 0.86.
- *Comparison:* consistent with the bound.
- *Not varied:* $K$, $E$, $N$ and $T_r$ separately; only their product $n$.

## 5. Rows that remain without a test, and why

- **RRT\* + k-d index under U**, and the conditional part of **RRT\* + brute force under U**: assumption U does not hold at feasible budgets ($r_n$ stays capped at $\eta$ until $n \approx 47\,400$ on 64 × 64, `04` §9.1). By the approved decision, the long runs that might reach that regime were not made. Even if made, a finite run could not establish an asymptotic conditional bound. These rows stay **not testable at the measured budgets**; the unconditional RRT\* row is measured (E1b).
- **Secondary parameters** not varied in this programme:
  - the auction's $\log(kC)$ factor and the fixed-ε $C/\varepsilon$ dependence (E3a used two values of $C$ and one ε);
  - $H_r$, $H_v$, $r_s$ and $r_{\text{infl}}$ of the monitor, shield and supervisor;
  - $K$ separately from $N$;
  - the cycle length $c$ and path length $L$ of the resolver.
- **Space bounds** are measured only where `04` §9.1 already cites a measurement (k-d tree memory exponent; replay and rollout buffer sizes). No new memory measurement was made.

## 6. Threats to validity

- **One machine, one process, battery power.** Absolute times are slower than on mains power; growth is what is interpreted, and sizes were interleaved against drift. A mains-power repeat was not run.
- **Python-level timing.** Per-call times of 1–10 µs include interpreter overhead, which flattens fits at small sizes. The fit rule excludes nothing here (every median is ≥ 10× the timer overhead), so the two-largest-size slope is reported alongside.
- **Workload-dependent components** (resolver, endpoint recovery, supervisor): their cost depends on congestion, which changes with $N$ on a fixed map. Their exponents describe this workload, not the worst case.
- **Synthetic inputs** for the isolated benchmarks (random proposals, random segments, random batches) do not reproduce the distribution of real episodes. They control the size parameter, which is what the comparison needs.

## 7. Reproduction

`python tools/complexity/bench.py --out results/complexity/<run-id>` (about 80 s on this machine). An existing output directory is never replaced without `--overwrite`. `--quick` runs tiny sizes in seconds; it is used by the tests and is not evidence.
