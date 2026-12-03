# E1-maze: A\* and RRT\* on Kaggle mazes, and comparison with E1a

| Field | Value |
|---|---|
| Status | **Complete (analysis).** Experiment run 2026-12-01 under protocol Revision 4 (A12). Descriptive analysis; no cross-dataset hypothesis test. |
| Raw data | `results/experiments/e1_maze/records.jsonl` (4 000 runs, SHA-256 `d195b0d2…4c5c`), with `spec.json`, `env.json`, `run_metadata.json`. Unchanged by the analysis. |
| Comparison data | `results/experiments/e1a_planners_static_r3/records.jsonl` (11 200 runs, SHA-256 `0f81070c…93a5`) and `spec.json` (E1a, `05` §B.6). |
| Analysis outputs | `results/experiments/e1_maze/analysis/{tables.md, analysis.json}`; figures, CSV data and `SOURCES.md` in `results/experiments/e1_maze/figures/`. |
| Code | `src/robocoord/experiments/e1_maze_analysis.py` (tests: `tests/unit/experiments/test_e1_maze_analysis.py`); `tools/figures/e1_maze.py`. |
| Rule | H1 is assessed with its approved wording (`05` §B.5); it is not redefined. |

## 1. Design (as run)

- **Maps:** 50 mazes from `mexwell/maze-dataset` (`data/processed/mazes/selection.json`): sides 2d + 1 = 21, 31, 63, 127 and 201 (d = 10, 15, 31, 63, 100), 5 perfect + 5 imperfect per side, no substitution. Perfect mazes are spanning trees of 1-cell corridors (no loops); imperfect mazes have ~~5 % of eligible inner walls removed~~ extra inner walls removed (loops) *[corrected 2026-12-02: 5 % is the default stated in the dataset description; 23 of the 25 imperfect mazes used here provably exceed it; see §7]*. Licence review of the dataset was pending at the time of the analysis (completed 2026-12-02; see §7).
- **Queries:** 20 start–goal pairs per maze from `make_pair` (two distinct free cells, seeded by `(33 000, maze family index 100, side, map, pair)`), the same function E1a uses. Each pair is planned by A\* and by RRT\* with 500, 2 000 and 5 000 iterations: **4 000 runs** (1 000 per planner, 800 per side).
- **Settings:** identical planner definitions to E1a (`spec.json`), 30 s cap per run (RRT\* `time_limit_s`), 10 worker processes, seed base 33 000.

**Commands (reproducible):**
```
python -m robocoord experiment --config configs/experiments/e1_maze.toml   # the run (done)
python -m robocoord.experiments.e1_maze_analysis                           # tables + JSON
python tools/figures/e1_maze.py --out results/experiments/e1_maze/figures  # figures
```

## 2. Verification (recomputed from the raw records)

4 000 records, 4 000 unique run ids, 1 000 per planner, 800 per side; 50 maps used, all E1-selected, no E7 map; 1 000 queries, each planned by all four planners on the same start and goal; A\* solved all 1 000 with a path as short as the BFS optimum. Outcomes: **1 351 `ok`, 2 649 `budget_exhausted`, 0 `timeout`, 0 `error`**. `budget_exhausted` means RRT\* completed its full iteration budget without connecting start and goal: it is a planner result, not an implementation error and not a timeout (no run approached the 30 s cap; the slowest took 1.45 s). RRT\* budgets are **nested** on every query (0 violations): a query solved with 500 iterations is also solved with 2 000 and 5 000, because the runs share their random stream.

## 3. Results

Intervals are 95 % cluster-bootstrap intervals over **mazes** (10 000 resamples): the 20 queries of a maze share the maze and are not independent. When perfect and imperfect mazes are pooled, the bootstrap is stratified by kind. With 5 mazes per kind and side, the intervals are coarse and describe these mazes, not all mazes.

**3.1 Outcomes by planner (1 000 queries each)**

| Planner | ok | budget_exhausted | timeout | error |
|---|---|---|---|---|
| A\* | 1 000 | 0 | 0 | 0 |
| RRT\* 500 | 58 | 942 | 0 | 0 |
| RRT\* 2 000 | 113 | 887 | 0 | 0 |
| RRT\* 5 000 | 180 | 820 | 0 | 0 |

**3.2 Success by side and maze kind** (successes/100 queries per cell; full table with intervals in `tables.md` §3)

| Planner | Kind | 21 | 31 | 63 | 127 | 201 |
|---|---|---|---|---|---|---|
| A\* | both | 100 | 100 | 100 | 100 | 100 |
| RRT\* 500 | perfect / imperfect | 12 / 28 | 2 / 14 | 0 / 0 | 1 / 1 | 0 / 0 |
| RRT\* 2 000 | perfect / imperfect | 21 / 66 | 3 / 18 | 0 / 2 | 1 / 2 | 0 / 0 |
| RRT\* 5 000 | perfect / imperfect | 37 [31, 46] / 91 [87, 96] | 8 [3, 14] / 38 [18, 59] | 0 / 3 | 1 / 2 | 0 / 0 |

Imperfect − perfect, pooled over sides (500 queries per kind, strata = sides): +0.06 [0.03, 0.08] at 500, +0.13 [0.10, 0.16] at 2 000, +0.18 [0.13, 0.22] at 5 000 iterations.

**3.3 Iteration budget** (`tables.md` §4; figure `e1_maze_budget.svg`). At side 21 success rises from 0.20 [0.14, 0.26] (500) to 0.44 [0.38, 0.51] (2 000) and 0.64 [0.60, 0.69] (5 000); at side 31 from 0.08 to 0.23; at sides 63–201 it stays at 0–0.015 for every budget. Ten times more iterations do not rescue RRT\* on mazes of side ≥ 63.

**3.4 Path quality of successful RRT\* runs** (`tables.md` §5; figure `e1_maze_path_quality.svg`). Measured as executed 4-connected RRT\* steps / optimal A\* steps on the same query (A\* = 1 by construction): median **1.00** in every cell with a success; means 1.00–1.05; maximum 2.22 (side 31, 5 000). **Selection effect:** the solved queries are the short ones (median BFS distance of solved queries 6–22 steps against 26–329 for all queries), so near-optimal quality describes easy queries only and must not be read as RRT\* path quality on mazes in general.

**3.5 Time and search effort** (`tables.md` §6; figure `e1_maze_cost.svg`; times measured with 10 concurrent workers, as in E1a)
- A\*: median 0.23 ms (side 21) to 14.9 ms (side 201). It expands about a third of the free cells (0.31–0.37 per free cell, side-independent): 0.43–0.49 in perfect mazes, 0.15–0.25 in imperfect ones.
- RRT\*: median 13.6–31.0 ms (500), 48.3–91.5 ms (2 000), 121.8–443.7 ms (5 000). RRT\* always uses its whole budget (it keeps refining after a first solution). In mazes most iterations add no node because the steer segment hits a wall: nodes per iteration fall from 0.23 (side 21, 5 000) to 0.003 (side 201); the median final tree has 11 nodes at side 201 after 5 000 iterations.

**3.6 Query difficulty** (`tables.md` §7). Maze queries are much longer than the straight line between start and goal: median detour (BFS steps / straight-line distance) 1.78–2.07 in imperfect and 4.58–20.58 in perfect mazes, against 1.27–1.73 in E1a. Median BFS distance: 20–163 steps (imperfect), 53–2 479 (perfect), 10.5–117.5 (E1a).

## 4. Comparison with E1a

**What is the same:** planner definitions and options (identical `spec.json` planner tables), the 30 s cap, the query generator (`make_pair`), 20 pairs per map, the outcome definitions, the 10-worker setup and the recorded environment (`env.json` identical).

**What differs (and limits the comparison):**
| Aspect | E1a | E1-maze |
|---|---|---|
| Map generation | 7 synthetic families: open, random density 10/20/30/35 %, rooms, warehouse (project generators) | Kaggle mazes generated by randomized depth-first search (perfect) plus 5 % wall removal (imperfect) |
| Sides | 16, 32, 64, 128 | 21, 31, 63, 127, 201 (odd, 2d + 1) |
| Maps per cell | 5 per family and side | 5 per kind and side (10 per side) |
| Structure | open space with scattered or block obstacles; most free cells have free neighbours in several directions | 1-cell corridors everywhere, walls between every pair of corridor cells; perfect mazes have a unique path between any two cells |
| Query distance | median BFS 10.5–117.5, detour 1.27–1.73 | median BFS 20–2 479, detour 1.78–20.58 |
| Seeds | 30 000 | 33 000 |
| Code version | not recorded in either record set | — |

Neither record set stores a code hash, so identity of the planner code between the two runs cannot be proven from the records alone; the planner settings and the environment are identical. Timings are compared only qualitatively.

**Comparable result 1: success at nearly equal side** (RRT\* 5 000; `tables.md` §8a). Side 31/32: perfect mazes 0.08 [0.03, 0.14], imperfect 0.38 [0.18, 0.59]; E1a open 1.00, rooms 1.00, 30 % density 0.97, 35 % density 0.71 [0.49, 0.93]. Side 63/64: mazes 0.00 / 0.03; E1a 35 % density 0.27, rooms 0.78, open 1.00. Side 127/128: mazes 0.01 / 0.02; E1a 35 % 0.03, 30 % 0.09, rooms 0.20, open 1.00.

**Comparable result 2: success at equal query distance** (`tables.md` §8b; figure `e1_maze_vs_e1a_distance.svg`). Because maze queries are much longer, raw success rates confound map structure with query distance. Conditioning on the BFS distance of the query (sides pooled; clusters = mazes / maps):

| BFS distance | Maze perfect | Maze imperfect | E1a, all families | E1a, 35 % density |
|---|---|---|---|---|
| 1–10 | 13/13 = 1.00 | 24/25 = 0.96 | 0.998 (n = 429) | 1.00 (n = 48) |
| 11–20 | 17/20 = 0.85 | 49/57 = 0.86 | 0.98 (n = 651) | 0.93 (n = 90) |
| 21–40 | 12/31 = 0.39 [0.17, 0.57] | 54/97 = 0.56 [0.36, 0.70] | 0.91 [0.87, 0.94] (n = 668) | 0.68 [0.51, 0.81] (n = 80) |
| 41–80 | 4/57 = 0.07 [0, 0.16] | 7/108 = 0.06 [0.01, 0.16] | 0.71 [0.64, 0.78] (n = 616) | 0.19 [0.10, 0.28] (n = 81) |
| 81–160 | 0/96 | 0/128 | 0.41 [0.29, 0.54] (n = 395) | 0/85 |
| > 160 | 0/283 | 0/85 | 0.29 (n = 41) | 0/16 |

(RRT\* 5 000.) At equal distance, maze success is still clearly below E1a pooled and somewhat below the densest E1a family in the 21–80 range. Conditioning on distance also removes most of the perfect/imperfect gap (21–40: 0.39 vs 0.56; 41–80: 0.07 vs 0.06): perfect mazes are harder mainly because their queries are much longer.

No significance test is reported across the datasets: the maps come from different generators, the clusters differ, and the query distributions barely overlap at long distances.

## 5. H1 assessment

**Approved wording** (`05` §B.5): *"A\* expansions grow super-linearly with obstacle density. RRT\* success within budget drops sharply in mazes and narrow passages. Under the k-d index, RRT\* per-iteration query work grows sub-linearly in n, but at online budgets (n ≤ 5 000) the brute-force index may be faster."* E1-maze addresses the second sentence directly; it was not designed to test the first or the third.

**Observations supported by the results**
- A\* solves every maze query with a shortest path, in at most 105 ms.
- RRT\* success within budget on mazes is low overall (5.8 %, 11.3 % and 18.0 % at 500, 2 000 and 5 000 iterations, against 56 %, 72 % and 82 % over all E1a runs) and is essentially zero at sides ≥ 63 for every budget.
- RRT\* success falls with maze side, with query distance and from imperfect to perfect mazes; larger budgets help only on the smallest mazes.

**Evidence consistent with H1 (second sentence)**
- At comparable sides, maze success (RRT\* 5 000: 0.08 and 0.38 at side 31; ≤ 0.03 at ≥ 63) is far below E1a's open, rooms and 30 % maps, and at or below its 35 % maps.
- At equal query distance, maze success is still below E1a's, so the drop is not only a consequence of longer queries.
- The mechanism is visible in the counters: in 1-cell corridors most steer segments are blocked and the tree barely grows (0.003–0.23 nodes per iteration at 5 000 iterations).

**Evidence that does not support H1, or qualifies it**
- RRT\* does not fail on short maze queries: at BFS distance ≤ 10 it succeeds on 37 of 38 queries. The "sharp drop" is a drop with query length inside the maze, not a uniform failure on mazes.
- The "narrow passages" contrast is weaker than the raw perfect/imperfect rates suggest: at equal query distance the two kinds differ little (41–80 steps: 0.07 vs 0.06).
- When RRT\* does succeed in a maze, its executed path is as short as A\*'s in the median, so maze structure affects whether RRT\* succeeds, not the quality of what it finds (on the short queries it solves).

**Conclusions that cannot be drawn from E1-maze**
- The first sentence (A\* expansions vs obstacle density): mazes do not vary density in a controlled way. E1-maze only shows that A\* expands 0.15–0.49 of the free cells, more than on any E1a family; E1a remains the evidence for this sentence.
- The third sentence (k-d vs brute-force index): E1-maze used the default index only; it says nothing about index scaling.
- Generalisation beyond these 50 mazes and this maze generator, and any statistically tested difference between mazes and E1a maps.
- Behaviour with budgets above 5 000 iterations or with a different RRT\* steering or sampling scheme.

**Verdict for the maze part of H1:** *supported on these instances*. RRT\* success within the online budgets drops sharply in mazes, also after accounting for the longer maze queries. Two qualifications: short maze queries remain solvable, and the perfect/imperfect contrast is mostly explained by query length.

## 6. Limitations

- 5 mazes per kind and side: cluster intervals are coarse, and the maze sample comes from a single generator (randomized depth-first search).
- Timings come from 10 concurrent workers; they are suitable for within-experiment comparison, not as isolated benchmarks.
- The path-quality results cover solved queries only (selection effect).
- The maze dataset licence review is still pending (Kaggle label CC0-1.0, not a completed review). (As of 2026-12-01; completed 2026-12-02, see §7.)

## 7. Addendum (2026-12-02): licence review and imperfect-maze description

The maze licence review (`06` §6.1) concluded **PASS WITH CONDITIONS**. The evidence review was prepared by Claude (AI assistant) on 2026-12-02, and the conclusion was accepted by the student on 2026-12-02. It is not an independent legal review. CC0 1.0 is the uploader's declared licence for the downloadable maze files; ownership of all underlying content has not been independently established. No reuse licence was identified for the generator code credited to M. Gold, which the project does not copy or redistribute. The mazes are synthetic, procedurally generated evaluation maps, not real-world navigation data and not direct RL training data.

The local inspection for the review found that 23 of the 25 imperfect E1-maze mazes provably exceed the documented default wall-removal share of 5%. Across all 36 inspected imperfect mazes, 31 provably exceed it and the remaining 5 are undetermined by the bound used (E1-maze 23 of 25; E7 pool 7 of 10; unused 2026-11-30 sample `maze0_dim52` 1 of 1). The finding applies only to these 36 inspected files, not to the full dataset. It corrects only the description of how the imperfect mazes were generated. No E1-maze result changes, because the analysis uses the maps as converted.

`run_metadata.json` keeps the manifest hash `b12ea762…`, the manifest this run used. The manifest amendment (→ `168c0d81…`) changed only its `licence` block; the original is preserved byte-identically in `results/data_gate/evidence/mazes-manifest-original.json` (V-22).
