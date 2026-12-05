# Browser-dashboard campaign: curated screenshots (2026-12-05)

45 full-page captures of the real browser dashboard at the end of an episode, selected by a fixed rule, written into `tools/dashboard_campaign/analyse.py` before the full campaign ran (not chosen by outcome): for each of the 15 scenarios, (1) the baseline with A\* and the auction, (2) MAPPO (policy seed 3) with R+S+D and the predictive shield, A\* and the auction, and (3) a third controller with RRT\* and the sequential auction (MADQL, IPPO and the reference follower in turn). On the four obstacle-free maps the shield is redundant and was not run, so pick (2) is its shield-off twin.

- **Source:** the browser-dashboard campaign (`docs/research/2026-12-05-dashboard-campaign.md`); every run of the campaign (817) has a screenshot in the local, git-ignored `results/evidence/dashboard_campaign/runs/<run id>/`, with its trace and `run.json`.
- **Unchanged copies:** each file here is a byte-identical copy of `runs/<run id>/screenshot.png`; `manifest.csv` holds the full SHA-256 of the screenshot and of the run's trace, the configuration and the end-of-episode numbers (engine-reported).
- **Seed:** 10 020 for every run (validation block B); a single-seed demonstration.
- **Capture:** headless Microsoft Edge, 1680 px wide, full page; driven through the page's own controls by `tools/dashboard_campaign/campaign.py`; automated, not a manual check.

| File (= run id + `.png`) | Selection | End | Steps | Delivered / released | Proposed conflicts | Physical collisions | Screenshot SHA-256 (first 12) |
|---|---|---|---:|---:|---:|---:|---|
| `level-static__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 103 | 16 / 16 | 0 | 0 | `a00b80b86494` |
| `level-static__astar__auction__mappo-p3__rsd-on__shield-off__s10020.png` | MAPPO with R+S+D, A\*, auction (shield-off twin; shield redundant here) | all delivered | 100 | 16 / 16 | 0 | 0 | `300e42871057` |
| `level-static__rrtstar__sequential__madql-p2__rsd-off__shield-off__s10020.png` | madql-p2, RRT\*, sequential | horizon | 400 | 12 / 16 | 0 | 0 | `7b62bb618f48` |
| `level-obstacles__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 100 | 16 / 16 | 2 | 0 | `26c2ced0b8f2` |
| `level-obstacles__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | all delivered | 104 | 16 / 16 | 3 | 0 | `3e0a9ffb128d` |
| `level-obstacles__rrtstar__sequential__ippo-p3__rsd-off__shield-off__s10020.png` | ippo-p3, RRT\*, sequential | all delivered | 134 | 16 / 16 | 2 | 0 | `84bf70676674` |
| `level-full__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 201 | 29 / 29 | 2 | 0 | `d5ac6c9607e4` |
| `level-full__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | all delivered | 201 | 29 / 29 | 4 | 0 | `ec5ccc1df3a4` |
| `level-full__rrtstar__sequential__reference__rsd-off__shield-off__s10020.png` | reference, RRT\*, sequential | all delivered | 216 | 29 / 29 | 94 | 0 | `e0e01658980c` |
| `preemption__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 12 | 3 / 3 | 0 | 0 | `a3cf1d3fc581` |
| `preemption__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | all delivered | 12 | 3 / 3 | 0 | 0 | `23c87c77029f` |
| `preemption__rrtstar__sequential__madql-p2__rsd-off__shield-off__s10020.png` | madql-p2, RRT\*, sequential | horizon | 120 | 1 / 3 | 0 | 0 | `7313a1dc118e` |
| `planning_detour__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | horizon | 80 | 0 / 2 | 0 | 0 | `413a06a4de49` |
| `planning_detour__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | all delivered | 51 | 2 / 2 | 0 | 0 | `4ee7dd008a38` |
| `planning_detour__rrtstar__sequential__ippo-p3__rsd-off__shield-off__s10020.png` | ippo-p3, RRT\*, sequential | all delivered | 48 | 2 / 2 | 0 | 0 | `a4970485230e` |
| `occupied_goal__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | horizon | 60 | 1 / 2 | 0 | 0 | `e218fbf7df2f` |
| `occupied_goal__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | horizon | 60 | 1 / 2 | 0 | 0 | `eec609224639` |
| `occupied_goal__rrtstar__sequential__reference__rsd-off__shield-off__s10020.png` | reference, RRT\*, sequential | horizon | 60 | 1 / 2 | 14 | 0 | `9541f6aa74ae` |
| `data_maze__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 313 | 29 / 29 | 1 | 0 | `0156b702b614` |
| `data_maze__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | all delivered | 389 | 29 / 29 | 12 | 0 | `e12acc9ab19e` |
| `data_maze__rrtstar__sequential__madql-p2__rsd-off__shield-off__s10020.png` | madql-p2, RRT\*, sequential | horizon | 400 | 1 / 29 | 1 | 0 | `7f21178b1ddc` |
| `data_nyc__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 210 | 27 / 27 | 4 | 0 | `f21c390d1652` |
| `data_nyc__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | all delivered | 214 | 27 / 27 | 1 | 0 | `f89f7575c51e` |
| `data_nyc__rrtstar__sequential__ippo-p3__rsd-off__shield-off__s10020.png` | ippo-p3, RRT\*, sequential | all delivered | 221 | 27 / 27 | 6 | 0 | `dd4354d39e60` |
| `corridor_queue__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | horizon | 40 | 1 / 3 | 0 | 0 | `426096b767ce` |
| `corridor_queue__astar__auction__mappo-p3__rsd-on__shield-off__s10020.png` | MAPPO with R+S+D, A\*, auction (shield-off twin; shield redundant here) | horizon | 40 | 1 / 3 | 0 | 0 | `854e587eda25` |
| `corridor_queue__rrtstar__sequential__reference__rsd-off__shield-off__s10020.png` | reference, RRT\*, sequential | all delivered | 6 | 3 / 3 | 0 | 0 | `771e2c3ab847` |
| `demo_delivery__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 28 | 4 / 4 | 0 | 0 | `c9431dee0ce9` |
| `demo_delivery__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | all delivered | 33 | 4 / 4 | 1 | 0 | `caab564c4254` |
| `demo_delivery__rrtstar__sequential__madql-p2__rsd-off__shield-off__s10020.png` | madql-p2, RRT\*, sequential | horizon | 60 | 2 / 4 | 0 | 0 | `94ba839017c9` |
| `headon_single_lane__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | horizon | 40 | 0 / 2 | 0 | 0 | `9ebf004245af` |
| `headon_single_lane__astar__auction__mappo-p3__rsd-on__shield-off__s10020.png` | MAPPO with R+S+D, A\*, auction (shield-off twin; shield redundant here) | horizon | 40 | 0 / 2 | 0 | 0 | `d14b1729491b` |
| `headon_single_lane__rrtstar__sequential__ippo-p3__rsd-off__shield-off__s10020.png` | ippo-p3, RRT\*, sequential | horizon | 40 | 0 / 2 | 33 | 0 | `da1595a1e7c4` |
| `headon_two_lane__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 16 | 2 / 2 | 0 | 0 | `c2b166ce708a` |
| `headon_two_lane__astar__auction__mappo-p3__rsd-on__shield-off__s10020.png` | MAPPO with R+S+D, A\*, auction (shield-off twin; shield redundant here) | all delivered | 11 | 2 / 2 | 0 | 0 | `63c28d1e7000` |
| `headon_two_lane__rrtstar__sequential__reference__rsd-off__shield-off__s10020.png` | reference, RRT\*, sequential | horizon | 60 | 0 / 2 | 42 | 0 | `1f3d9fd95f5b` |
| `random_warehouse__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | all delivered | 72 | 7 / 7 | 0 | 0 | `969c2bf3881f` |
| `random_warehouse__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | horizon | 80 | 6 / 7 | 3 | 0 | `1ef0527a249f` |
| `random_warehouse__rrtstar__sequential__madql-p2__rsd-off__shield-off__s10020.png` | madql-p2, RRT\*, sequential | horizon | 80 | 3 / 7 | 2 | 0 | `548d8ccd15b1` |
| `rooms_dynamic__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | horizon | 60 | 8 / 10 | 1 | 0 | `7568b8c663b0` |
| `rooms_dynamic__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | horizon | 60 | 8 / 10 | 1 | 0 | `f9a32cc335a1` |
| `rooms_dynamic__rrtstar__sequential__ippo-p3__rsd-off__shield-off__s10020.png` | ippo-p3, RRT\*, sequential | horizon | 60 | 7 / 10 | 1 | 0 | `d779a316b2ef` |
| `shield_corridor__astar__auction__baseline__rsd-off__shield-off__s10020.png` | baseline, A\*, auction | horizon | 40 | 0 / 1 | 0 | 0 | `678447c6e289` |
| `shield_corridor__astar__auction__mappo-p3__rsd-on__shield-on__s10020.png` | MAPPO with R+S+D and the shield, A\*, auction | horizon | 40 | 0 / 1 | 0 | 0 | `79f8071e5c0e` |
| `shield_corridor__rrtstar__sequential__reference__rsd-off__shield-off__s10020.png` | reference, RRT\*, sequential | horizon | 40 | 0 / 1 | 37 | 0 | `eb8a63645698` |
