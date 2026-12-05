# Browser-dashboard campaign: tables

Seed 10020 for every run (a single-seed demonstration; no statistics). Columns name their source: *engine* = the engine's episode summary as the dashboard reported it; *records* = counted from the engine's step records; *trace* = recomputed from the copied trace file.

## T1. Coverage

| Scenario | Map, robots, horizon | Executed | Main | Sample checks | Repeats | Not run (redundant) | Checks passed |
|---|---|---:|---:|---:|---:|---:|---:|
| level: static | 32x32, 8, 400 | 34 | 32 | 2 | 0 | 30 | 34/34 |
| level: obstacles | 32x32, 8, 400 | 62 | 60 | 1 | 1 | 3 | 62/62 |
| level: full | 32x32, 8, 400 | 63 | 60 | 1 | 2 | 3 | 63/63 |
| preemption | 32x4, 2, 120 | 62 | 60 | 1 | 1 | 3 | 62/62 |
| planning_detour | 14x7, 2, 80 | 62 | 60 | 1 | 1 | 3 | 62/62 |
| occupied_goal | 14x6, 3, 60 | 61 | 60 | 1 | 0 | 3 | 61/61 |
| data_maze | 43x43, 8, 400 | 62 | 60 | 1 | 1 | 3 | 62/62 |
| data_nyc | 32x32, 8, 400 | 62 | 60 | 1 | 1 | 3 | 62/62 |
| corridor_queue | 12x3, 3, 40 | 34 | 32 | 2 | 0 | 30 | 34/34 |
| demo_delivery | 12x7, 3, 60 | 61 | 60 | 1 | 0 | 3 | 61/61 |
| headon_single_lane | 12x3, 2, 40 | 34 | 32 | 2 | 0 | 30 | 34/34 |
| headon_two_lane | 12x4, 2, 60 | 34 | 32 | 2 | 0 | 30 | 34/34 |
| random_warehouse | 20x11, 6, 80 | 62 | 60 | 1 | 1 | 3 | 62/62 |
| rooms_dynamic | 21x13, 5, 60 | 62 | 60 | 1 | 1 | 3 | 62/62 |
| shield_corridor | 14x3, 1, 40 | 62 | 60 | 1 | 1 | 3 | 62/62 |

Total executed: 817 of 817 planned; 960 valid combinations, of which 153 redundant ones are represented by sample checks (listed by id in `plan.json`).

## T2. By controller and execution layers (main runs, all scenarios, planners and allocators)

Pooled over heterogeneous scenarios: a descriptive overview, not a comparison of algorithms.

| Setting | Runs | All delivered | Horizon reached | Completion (engine): median [min] | Proposed conflicts per 100 robot-steps (engine): median | Physical collisions (engine) | Shield interventions (engine), total | Supervisor changes (engine), total |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Baseline | 60 | 34 | 26 | 1.00 [0.00] | 0.00 | 0 | — | — |
| Reference | 60 | 18 | 42 | 0.71 [0.00] | 11.30 | 0 | — | — |
| Reference + shield | 44 | 14 | 30 | 0.81 [0.00] | 1.92 | 0 | 442 | — |
| MADQL | 60 | 0 | 60 | 0.18 [0.00] | 0.00 | 0 | — | — |
| MADQL + shield | 44 | 0 | 44 | 0.33 [0.00] | 0.00 | 0 | 53 | — |
| MADQL R+S+D | 60 | 17 | 43 | 0.50 [0.00] | 0.00 | 0 | — | 641 |
| MADQL R+S+D + shield | 44 | 13 | 31 | 0.51 [0.00] | 0.00 | 0 | 6 | 490 |
| MAPPO | 60 | 28 | 32 | 0.86 [0.00] | 0.00 | 0 | — | — |
| MAPPO + shield | 44 | 20 | 24 | 0.86 [0.00] | 0.06 | 0 | 16 | — |
| MAPPO R+S+D | 60 | 31 | 29 | 1.00 [0.00] | 0.00 | 0 | — | 57 |
| MAPPO R+S+D + shield | 44 | 23 | 21 | 1.00 [0.00] | 0.03 | 0 | 17 | 54 |
| IPPO | 60 | 33 | 27 | 1.00 [0.00] | 0.35 | 0 | — | — |
| IPPO + shield | 44 | 26 | 18 | 1.00 [0.00] | 0.06 | 0 | 349 | — |
| IPPO R+S+D | 60 | 33 | 27 | 1.00 [0.00] | 0.24 | 0 | — | 63 |
| IPPO R+S+D + shield | 44 | 27 | 17 | 1.00 [0.00] | 0.06 | 0 | 335 | 83 |

## T3. By planner (main runs)

| Planner | Runs | All delivered | Completion (engine): median [min] | Planner calls (engine): median | Dashboard ms per step: median |
|---|---:|---:|---|---:|---:|
| A* | 394 | 169 | 0.80 [0.00] | 45 | 3.41 |
| RRT* | 394 | 148 | 0.70 [0.00] | 39 | 82.52 |

Dashboard ms per step: the dashboard session's wall time (engine step plus frame building) on one laptop, power state as recorded per session; not NFR-PERF evidence.

## T4. Completion (engine) per scenario and setting

Each cell: the four planner × allocator runs (A\* auction, A\* sequential, RRT\* auction, RRT\* sequential), delivered ÷ released. — : not run (redundant; see T1).

**level: static**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 16/16 | 16/16 | 16/16 | 16/16 |
| Baseline + shield | 16/16 | — | — | — |
| Reference | 16/16 | 14/16 | 13/16 | 14/16 |
| Reference + shield | — | 14/16 | — | — |
| MADQL | 3/16 | 2/16 | 9/16 | 12/16 |
| MADQL + shield | — | — | — | — |
| MADQL R+S+D | 16/16 | 16/16 | 16/16 | 16/16 |
| MADQL R+S+D + shield | — | — | — | — |
| MAPPO | 16/16 | 16/16 | 16/16 | 16/16 |
| MAPPO + shield | — | — | — | — |
| MAPPO R+S+D | 16/16 | 16/16 | 16/16 | 16/16 |
| MAPPO R+S+D + shield | — | — | — | — |
| IPPO | 16/16 | 16/16 | 16/16 | 16/16 |
| IPPO + shield | — | — | — | — |
| IPPO R+S+D | 16/16 | 16/16 | 16/16 | 16/16 |
| IPPO R+S+D + shield | — | — | — | — |

**level: obstacles**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 16/16 | 16/16 | 16/16 | 16/16 |
| Baseline + shield | 16/16 | — | — | — |
| Reference | 16/16 | 16/16 | 16/16 | 14/16 |
| Reference + shield | 16/16 | 16/16 | 16/16 | 14/16 |
| MADQL | 13/16 | 12/16 | 14/16 | 10/16 |
| MADQL + shield | 13/16 | 12/16 | 14/16 | 10/16 |
| MADQL R+S+D | 16/16 | 16/16 | 16/16 | 16/16 |
| MADQL R+S+D + shield | 16/16 | 16/16 | 16/16 | 16/16 |
| MAPPO | 16/16 | 16/16 | 16/16 | 16/16 |
| MAPPO + shield | 16/16 | 16/16 | 16/16 | 16/16 |
| MAPPO R+S+D | 16/16 | 16/16 | 16/16 | 16/16 |
| MAPPO R+S+D + shield | 16/16 | 16/16 | 16/16 | 16/16 |
| IPPO | 16/16 | 16/16 | 16/16 | 16/16 |
| IPPO + shield | 16/16 | 16/16 | 16/16 | 16/16 |
| IPPO R+S+D | 16/16 | 16/16 | 16/16 | 16/16 |
| IPPO R+S+D + shield | 16/16 | 16/16 | 16/16 | 16/16 |

**level: full**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 29/29 | 29/29 | 29/29 | 29/29 |
| Baseline + shield | — | 29/29 | — | — |
| Reference | 25/29 | 29/29 | 27/29 | 29/29 |
| Reference + shield | 25/29 | 29/29 | 24/29 | 29/29 |
| MADQL | 23/29 | 18/29 | 19/29 | 20/29 |
| MADQL + shield | 23/29 | 18/29 | 19/29 | 20/29 |
| MADQL R+S+D | 29/29 | 28/29 | 29/29 | 28/29 |
| MADQL R+S+D + shield | 29/29 | 28/29 | 29/29 | 28/29 |
| MAPPO | 29/29 | 29/29 | 29/29 | 29/29 |
| MAPPO + shield | 29/29 | 29/29 | 29/29 | 29/29 |
| MAPPO R+S+D | 29/29 | 29/29 | 29/29 | 29/29 |
| MAPPO R+S+D + shield | 29/29 | 29/29 | 29/29 | 29/29 |
| IPPO | 29/29 | 29/29 | 29/29 | 29/29 |
| IPPO + shield | 29/29 | 29/29 | 29/29 | 29/29 |
| IPPO R+S+D | 29/29 | 29/29 | 29/29 | 29/29 |
| IPPO R+S+D + shield | 29/29 | 29/29 | 29/29 | 29/29 |

**preemption**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 3/3 | 3/3 | 3/3 | 3/3 |
| Baseline + shield | — | — | 3/3 | — |
| Reference | 3/3 | 3/3 | 3/3 | 3/3 |
| Reference + shield | 3/3 | 3/3 | 3/3 | 3/3 |
| MADQL | 1/3 | 1/3 | 1/3 | 1/3 |
| MADQL + shield | 1/3 | 1/3 | 1/3 | 1/3 |
| MADQL R+S+D | 3/3 | 3/3 | 3/3 | 3/3 |
| MADQL R+S+D + shield | 3/3 | 3/3 | 3/3 | 3/3 |
| MAPPO | 3/3 | 3/3 | 3/3 | 3/3 |
| MAPPO + shield | 3/3 | 3/3 | 3/3 | 3/3 |
| MAPPO R+S+D | 3/3 | 3/3 | 3/3 | 3/3 |
| MAPPO R+S+D + shield | 3/3 | 3/3 | 3/3 | 3/3 |
| IPPO | 3/3 | 3/3 | 3/3 | 3/3 |
| IPPO + shield | 3/3 | 3/3 | 3/3 | 3/3 |
| IPPO R+S+D | 3/3 | 3/3 | 3/3 | 3/3 |
| IPPO R+S+D + shield | 3/3 | 3/3 | 3/3 | 3/3 |

**planning_detour**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 0/2 | 2/2 | 2/2 | 1/2 |
| Baseline + shield | — | — | — | 1/2 |
| Reference | 2/2 | 2/2 | 2/2 | 2/2 |
| Reference + shield | 2/2 | 2/2 | 2/2 | 2/2 |
| MADQL | 0/2 | 0/2 | 0/2 | 0/2 |
| MADQL + shield | 0/2 | 0/2 | 0/2 | 0/2 |
| MADQL R+S+D | 1/2 | 0/2 | 1/2 | 0/2 |
| MADQL R+S+D + shield | 1/2 | 0/2 | 1/2 | 0/2 |
| MAPPO | 1/2 | 1/2 | 1/2 | 1/2 |
| MAPPO + shield | 1/2 | 1/2 | 1/2 | 1/2 |
| MAPPO R+S+D | 2/2 | 1/2 | 1/2 | 1/2 |
| MAPPO R+S+D + shield | 2/2 | 1/2 | 1/2 | 1/2 |
| IPPO | 2/2 | 2/2 | 1/2 | 2/2 |
| IPPO + shield | 2/2 | 2/2 | 1/2 | 2/2 |
| IPPO R+S+D | 2/2 | 2/2 | 1/2 | 2/2 |
| IPPO R+S+D + shield | 2/2 | 2/2 | 1/2 | 2/2 |

**occupied_goal**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 1/2 | 1/2 | 1/2 | 1/2 |
| Baseline + shield | 1/2 | — | — | — |
| Reference | 1/2 | 1/2 | 1/2 | 1/2 |
| Reference + shield | 1/2 | 1/2 | 1/2 | 1/2 |
| MADQL | 0/2 | 0/2 | 0/2 | 0/2 |
| MADQL + shield | 0/2 | 0/2 | 0/2 | 0/2 |
| MADQL R+S+D | 0/2 | 0/2 | 0/2 | 0/2 |
| MADQL R+S+D + shield | 0/2 | 0/2 | 0/2 | 0/2 |
| MAPPO | 1/2 | 1/2 | 1/2 | 1/2 |
| MAPPO + shield | 1/2 | 1/2 | 1/2 | 1/2 |
| MAPPO R+S+D | 1/2 | 1/2 | 1/2 | 1/2 |
| MAPPO R+S+D + shield | 1/2 | 1/2 | 1/2 | 1/2 |
| IPPO | 1/2 | 1/2 | 1/2 | 1/2 |
| IPPO + shield | 1/2 | 1/2 | 1/2 | 1/2 |
| IPPO R+S+D | 1/2 | 1/2 | 1/2 | 1/2 |
| IPPO R+S+D + shield | 1/2 | 1/2 | 1/2 | 1/2 |

**data_maze**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 29/29 | 29/29 | 6/29 | 7/29 |
| Baseline + shield | — | 29/29 | — | — |
| Reference | 22/29 | 15/29 | 6/29 | 4/29 |
| Reference + shield | 22/29 | 15/29 | 6/29 | 4/29 |
| MADQL | 5/29 | 5/29 | 2/29 | 1/29 |
| MADQL + shield | 5/29 | 5/29 | 2/29 | 1/29 |
| MADQL R+S+D | 19/29 | 15/29 | 5/29 | 5/29 |
| MADQL R+S+D + shield | 19/29 | 15/29 | 5/29 | 5/29 |
| MAPPO | 15/29 | 18/29 | 6/29 | 8/29 |
| MAPPO + shield | 15/29 | 18/29 | 6/29 | 8/29 |
| MAPPO R+S+D | 29/29 | 29/29 | 6/29 | 8/29 |
| MAPPO R+S+D + shield | 29/29 | 29/29 | 6/29 | 8/29 |
| IPPO | 13/29 | 19/29 | 8/29 | 8/29 |
| IPPO + shield | 13/29 | 19/29 | 6/29 | 8/29 |
| IPPO R+S+D | 22/29 | 26/29 | 8/29 | 8/29 |
| IPPO R+S+D + shield | 22/29 | 22/29 | 6/29 | 8/29 |

**data_nyc**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 27/27 | 27/27 | 27/27 | 27/27 |
| Baseline + shield | — | — | 27/27 | — |
| Reference | 22/27 | 27/27 | 25/27 | 27/27 |
| Reference + shield | 26/27 | 27/27 | 24/27 | 22/27 |
| MADQL | 26/27 | 20/27 | 24/27 | 21/27 |
| MADQL + shield | 23/27 | 20/27 | 24/27 | 21/27 |
| MADQL R+S+D | 27/27 | 25/27 | 27/27 | 27/27 |
| MADQL R+S+D + shield | 27/27 | 25/27 | 27/27 | 27/27 |
| MAPPO | 27/27 | 27/27 | 27/27 | 27/27 |
| MAPPO + shield | 27/27 | 27/27 | 27/27 | 27/27 |
| MAPPO R+S+D | 27/27 | 27/27 | 27/27 | 27/27 |
| MAPPO R+S+D + shield | 27/27 | 27/27 | 27/27 | 27/27 |
| IPPO | 27/27 | 27/27 | 27/27 | 27/27 |
| IPPO + shield | 27/27 | 27/27 | 27/27 | 27/27 |
| IPPO R+S+D | 27/27 | 27/27 | 27/27 | 27/27 |
| IPPO R+S+D + shield | 27/27 | 27/27 | 27/27 | 27/27 |

**corridor_queue**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 1/3 | 1/3 | 1/3 | 1/3 |
| Baseline + shield | — | — | — | — |
| Reference | 1/3 | 3/3 | 1/3 | 3/3 |
| Reference + shield | — | — | — | — |
| MADQL | 0/3 | 0/3 | 0/3 | 0/3 |
| MADQL + shield | — | — | 0/3 | — |
| MADQL R+S+D | 1/3 | 1/3 | 1/3 | 1/3 |
| MADQL R+S+D + shield | — | — | — | 1/3 |
| MAPPO | 1/3 | 2/3 | 1/3 | 2/3 |
| MAPPO + shield | — | — | — | — |
| MAPPO R+S+D | 1/3 | 2/3 | 1/3 | 2/3 |
| MAPPO R+S+D + shield | — | — | — | — |
| IPPO | 1/3 | 2/3 | 1/3 | 2/3 |
| IPPO + shield | — | — | — | — |
| IPPO R+S+D | 1/3 | 2/3 | 1/3 | 2/3 |
| IPPO R+S+D + shield | — | — | — | — |

**demo_delivery**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 4/4 | 4/4 | 4/4 | 4/4 |
| Baseline + shield | — | — | — | 4/4 |
| Reference | 1/4 | 1/4 | 1/4 | 1/4 |
| Reference + shield | 1/4 | 1/4 | 1/4 | 1/4 |
| MADQL | 2/4 | 2/4 | 2/4 | 2/4 |
| MADQL + shield | 2/4 | 2/4 | 2/4 | 2/4 |
| MADQL R+S+D | 2/4 | 2/4 | 3/4 | 3/4 |
| MADQL R+S+D + shield | 2/4 | 2/4 | 3/4 | 3/4 |
| MAPPO | 4/4 | 4/4 | 4/4 | 4/4 |
| MAPPO + shield | 4/4 | 4/4 | 4/4 | 4/4 |
| MAPPO R+S+D | 4/4 | 4/4 | 4/4 | 4/4 |
| MAPPO R+S+D + shield | 4/4 | 4/4 | 4/4 | 4/4 |
| IPPO | 4/4 | 4/4 | 4/4 | 4/4 |
| IPPO + shield | 4/4 | 4/4 | 4/4 | 4/4 |
| IPPO R+S+D | 4/4 | 4/4 | 4/4 | 4/4 |
| IPPO R+S+D + shield | 4/4 | 4/4 | 4/4 | 4/4 |

**headon_single_lane**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 0/2 | 0/2 | 0/2 | 0/2 |
| Baseline + shield | — | — | — | — |
| Reference | 0/2 | 0/2 | 0/2 | 0/2 |
| Reference + shield | — | — | — | — |
| MADQL | 0/2 | 0/2 | 0/2 | 0/2 |
| MADQL + shield | — | — | — | — |
| MADQL R+S+D | 0/2 | 0/2 | 0/2 | 0/2 |
| MADQL R+S+D + shield | — | — | — | — |
| MAPPO | 0/2 | 0/2 | 0/2 | 0/2 |
| MAPPO + shield | 0/2 | — | — | — |
| MAPPO R+S+D | 0/2 | 0/2 | 0/2 | 0/2 |
| MAPPO R+S+D + shield | — | 0/2 | — | — |
| IPPO | 0/2 | 0/2 | 0/2 | 0/2 |
| IPPO + shield | — | — | — | — |
| IPPO R+S+D | 0/2 | 0/2 | 0/2 | 0/2 |
| IPPO R+S+D + shield | — | — | — | — |

**headon_two_lane**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 2/2 | 2/2 | 2/2 | 2/2 |
| Baseline + shield | — | — | — | — |
| Reference | 0/2 | 0/2 | 0/2 | 0/2 |
| Reference + shield | — | — | — | — |
| MADQL | 0/2 | 0/2 | 1/2 | 1/2 |
| MADQL + shield | — | — | — | — |
| MADQL R+S+D | 0/2 | 0/2 | 1/2 | 1/2 |
| MADQL R+S+D + shield | — | — | — | — |
| MAPPO | 2/2 | 2/2 | 2/2 | 2/2 |
| MAPPO + shield | — | — | — | — |
| MAPPO R+S+D | 2/2 | 2/2 | 2/2 | 2/2 |
| MAPPO R+S+D + shield | — | — | — | — |
| IPPO | 2/2 | 2/2 | 2/2 | 2/2 |
| IPPO + shield | — | — | 2/2 | — |
| IPPO R+S+D | 2/2 | 2/2 | 2/2 | 2/2 |
| IPPO R+S+D + shield | — | — | — | 2/2 |

**random_warehouse**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 7/7 | 7/7 | 6/7 | 6/7 |
| Baseline + shield | 7/7 | — | — | — |
| Reference | 5/7 | 5/7 | 1/7 | 1/7 |
| Reference + shield | 5/7 | 5/7 | 6/7 | 6/7 |
| MADQL | 4/7 | 4/7 | 3/7 | 3/7 |
| MADQL + shield | 4/7 | 4/7 | 3/7 | 3/7 |
| MADQL R+S+D | 4/7 | 4/7 | 3/7 | 3/7 |
| MADQL R+S+D + shield | 4/7 | 4/7 | 3/7 | 3/7 |
| MAPPO | 6/7 | 6/7 | 6/7 | 6/7 |
| MAPPO + shield | 6/7 | 6/7 | 6/7 | 6/7 |
| MAPPO R+S+D | 6/7 | 6/7 | 6/7 | 6/7 |
| MAPPO R+S+D + shield | 6/7 | 6/7 | 6/7 | 6/7 |
| IPPO | 7/7 | 7/7 | 6/7 | 6/7 |
| IPPO + shield | 7/7 | 7/7 | 7/7 | 6/7 |
| IPPO R+S+D | 7/7 | 7/7 | 6/7 | 6/7 |
| IPPO R+S+D + shield | 7/7 | 7/7 | 7/7 | 7/7 |

**rooms_dynamic**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 8/10 | 7/10 | 8/10 | 6/10 |
| Baseline + shield | — | 7/10 | — | — |
| Reference | 8/10 | 7/10 | 3/10 | 6/10 |
| Reference + shield | 8/10 | 7/10 | 3/10 | 6/10 |
| MADQL | 1/10 | 1/10 | 3/10 | 1/10 |
| MADQL + shield | 1/10 | 1/10 | 3/10 | 1/10 |
| MADQL R+S+D | 4/10 | 4/10 | 4/10 | 2/10 |
| MADQL R+S+D + shield | 4/10 | 4/10 | 4/10 | 2/10 |
| MAPPO | 8/10 | 7/10 | 7/10 | 7/10 |
| MAPPO + shield | 8/10 | 7/10 | 7/10 | 7/10 |
| MAPPO R+S+D | 8/10 | 7/10 | 7/10 | 7/10 |
| MAPPO R+S+D + shield | 8/10 | 7/10 | 7/10 | 7/10 |
| IPPO | 7/10 | 8/10 | 6/10 | 7/10 |
| IPPO + shield | 7/10 | 8/10 | 6/10 | 7/10 |
| IPPO R+S+D | 7/10 | 8/10 | 6/10 | 7/10 |
| IPPO R+S+D + shield | 7/10 | 8/10 | 6/10 | 7/10 |

**shield_corridor**

| Setting | A\*/auction | A\*/seq. | RRT\*/auction | RRT\*/seq. |
|---|---:|---:|---:|---:|
| Baseline | 0/1 | 0/1 | 0/1 | 0/1 |
| Baseline + shield | — | — | 0/1 | — |
| Reference | 0/1 | 0/1 | 0/1 | 0/1 |
| Reference + shield | 0/1 | 0/1 | 0/1 | 0/1 |
| MADQL | 0/1 | 0/1 | 0/1 | 0/1 |
| MADQL + shield | 0/1 | 0/1 | 0/1 | 0/1 |
| MADQL R+S+D | 0/1 | 0/1 | 0/1 | 0/1 |
| MADQL R+S+D + shield | 0/1 | 0/1 | 0/1 | 0/1 |
| MAPPO | 0/1 | 0/1 | 0/1 | 0/1 |
| MAPPO + shield | 0/1 | 0/1 | 0/1 | 0/1 |
| MAPPO R+S+D | 0/1 | 0/1 | 0/1 | 0/1 |
| MAPPO R+S+D + shield | 0/1 | 0/1 | 0/1 | 0/1 |
| IPPO | 0/1 | 0/1 | 0/1 | 0/1 |
| IPPO + shield | 0/1 | 0/1 | 0/1 | 0/1 |
| IPPO R+S+D | 0/1 | 0/1 | 0/1 | 0/1 |
| IPPO R+S+D + shield | 0/1 | 0/1 | 0/1 | 0/1 |

## T5. Integrity, sample checks and determinism

- Runs whose per-run checks passed: 817 / 817.
- Runs whose trace recomputation matched the engine and whose file hashes matched: 817 / 817.
- Physical collisions over all runs (engine): 0.

| Check | Run | Compared with | Shield interventions | Identical |
|---|---|---|---:|---|
| check-obstacle-free-shield | `level-static__astar__auction__baseline__rsd-off__shield-on__s10020` | `level-static__astar__auction__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-obstacle-free-shield | `level-static__astar__sequential__reference__rsd-off__shield-on__s10020` | `level-static__astar__sequential__reference__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `level-obstacles__astar__auction__baseline__rsd-off__shield-on__s10020` | `level-obstacles__astar__auction__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `level-full__astar__sequential__baseline__rsd-off__shield-on__s10020` | `level-full__astar__sequential__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `preemption__rrtstar__auction__baseline__rsd-off__shield-on__s10020` | `preemption__rrtstar__auction__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `planning_detour__rrtstar__sequential__baseline__rsd-off__shield-on__s10020` | `planning_detour__rrtstar__sequential__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `occupied_goal__astar__auction__baseline__rsd-off__shield-on__s10020` | `occupied_goal__astar__auction__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `data_maze__astar__sequential__baseline__rsd-off__shield-on__s10020` | `data_maze__astar__sequential__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `data_nyc__rrtstar__auction__baseline__rsd-off__shield-on__s10020` | `data_nyc__rrtstar__auction__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-obstacle-free-shield | `corridor_queue__rrtstar__auction__madql-p2__rsd-off__shield-on__s10020` | `corridor_queue__rrtstar__auction__madql-p2__rsd-off__shield-off__s10020` | 0 | yes |
| check-obstacle-free-shield | `corridor_queue__rrtstar__sequential__madql-p2__rsd-on__shield-on__s10020` | `corridor_queue__rrtstar__sequential__madql-p2__rsd-on__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `demo_delivery__rrtstar__sequential__baseline__rsd-off__shield-on__s10020` | `demo_delivery__rrtstar__sequential__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-obstacle-free-shield | `headon_single_lane__astar__auction__mappo-p3__rsd-off__shield-on__s10020` | `headon_single_lane__astar__auction__mappo-p3__rsd-off__shield-off__s10020` | 0 | yes |
| check-obstacle-free-shield | `headon_single_lane__astar__sequential__mappo-p3__rsd-on__shield-on__s10020` | `headon_single_lane__astar__sequential__mappo-p3__rsd-on__shield-off__s10020` | 0 | yes |
| check-obstacle-free-shield | `headon_two_lane__rrtstar__auction__ippo-p3__rsd-off__shield-on__s10020` | `headon_two_lane__rrtstar__auction__ippo-p3__rsd-off__shield-off__s10020` | 0 | yes |
| check-obstacle-free-shield | `headon_two_lane__rrtstar__sequential__ippo-p3__rsd-on__shield-on__s10020` | `headon_two_lane__rrtstar__sequential__ippo-p3__rsd-on__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `random_warehouse__astar__auction__baseline__rsd-off__shield-on__s10020` | `random_warehouse__astar__auction__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `rooms_dynamic__astar__sequential__baseline__rsd-off__shield-on__s10020` | `rooms_dynamic__astar__sequential__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| check-baseline-shield | `shield_corridor__rrtstar__auction__baseline__rsd-off__shield-on__s10020` | `shield_corridor__rrtstar__auction__baseline__rsd-off__shield-off__s10020` | 0 | yes |
| determinism repeat | `level-obstacles__astar__auction__madql-p2__rsd-off__shield-on__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `level-full__astar__auction__baseline__rsd-off__shield-off__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `level-full__rrtstar__sequential__mappo-p3__rsd-on__shield-on__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `preemption__rrtstar__sequential__madql-p2__rsd-on__shield-off__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `planning_detour__astar__auction__baseline__rsd-off__shield-off__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `data_maze__astar__sequential__ippo-p3__rsd-on__shield-off__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `data_nyc__rrtstar__auction__reference__rsd-off__shield-on__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `random_warehouse__rrtstar__auction__ippo-p3__rsd-off__shield-off__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `rooms_dynamic__astar__auction__mappo-p3__rsd-off__shield-on__s10020__repeat` | the same configuration | — | byte-identical trace |
| determinism repeat | `shield_corridor__astar__sequential__reference__rsd-off__shield-on__s10020__repeat` | the same configuration | — | byte-identical trace |
