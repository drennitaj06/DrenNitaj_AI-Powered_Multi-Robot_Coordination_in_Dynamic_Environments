# Screenshots: sources and provenance (2026-12-05)

Screenshots of the project's two visualisations, captured from real runs of the unchanged code. They are evidence for the final report and presentation.

- **No mock data, and nothing edited:** every image is a capture of the running application, not a mock-up, and was not retouched.
- **Seeds:** every run uses seed 10 020 (validation block B; held-out test seeds are refused by both visualisations).
- **Machine:** Windows 11, CPython 3.14.3, pygame-ce 2.5.8 (SDL 2.32.10), Microsoft Edge (headless) for the dashboard.
- **Commands:** run from the repository root with the project's `.venv`.

## How the images were captured (and what that means)

**Pygame viewer (`viewer/`).**
- *Window:* the viewer was launched as a **real window** on the Windows desktop (`python -m robocoord view …`, not `--headless-steps`).
- *Keys:* key presses (Space, →, ←, L, R) were delivered as real keyboard messages to the window by a scratch automation script.
- *Capture:* each image is the window's client area, captured with the Windows `PrintWindow` API, so no other desktop content is included.
- *What it is not:* an **automated drive of the real GUI**, observed through these captures. It is not a human manual check.

**Browser dashboard (`dashboard/`).**
- *Server:* the dashboard server was started with the documented command (`python -m robocoord dashboard --no-browser --port 8770`).
- *Browser:* the page was operated in a real Microsoft Edge (headless) through the DevTools protocol, using only the page's own controls: selects, buttons, tabs, layer toggles and the timeline.
- *Capture:* images were taken by the browser engine with a 1680 × 1050 CSS-pixel viewport: the viewport, the full page height (1680 × 1531), or, for `dashboard_04`, the map panel only (912 × 900).
- *What it is not:* an **automated drive of the real UI**, not a human manual check. The student's own manual confirmation covers the Paths and Trails toggles only (`docs/verification-log.md` V-32).

**Labels.**
- *Real execution:* a state reached by running the real engine.
- *Initial state:* a real session at t = 0, before any step.
- *Static view:* a page state that shows stored data, not a running simulation.

## Pygame viewer (`viewer/`, 1200 × 820)

| File | What it shows | Source and configuration | Kind |
|---|---|---|---|
| `viewer_01_full_baseline_initial_paused.png` | Full-dynamics level at t = 0: 8 robots, walls, moving obstacles, task markers, side panel with legend | `view --scenario level:full --seed 10020 --controller baseline --record results/evidence/2026-12-05/viewer_full_baseline_s10020.jsonl` | Initial state |
| `viewer_02_full_baseline_running.png` | The same episode running: reference paths, robots carrying tasks, HUD counters | Same session, 8 s after Space at 10 steps/s | Real execution |
| `viewer_03_full_baseline_paused.png` | Paused after a second Space (step 84) | Same session | Real execution |
| `viewer_04_full_baseline_single_step.png` | One → step while paused: step 84 → 85 | Same session | Real execution |
| `viewer_05_full_baseline_paths_hidden.png` | L hides the reference paths; everything else unchanged (step 85) | Same session | Real execution |
| `viewer_06_full_baseline_completed.png` | Episode completed at step 201: 29 / 29 delivered, 2 proposed conflicts, 0 physical collisions, 100 planner calls (identical to the dashboard and backend runs of this seed) | Same session, played to the end | Real execution |
| `viewer_07_full_baseline_restarted.png` | R restarts on the same seed: pixel-identical to `viewer_01` | Same session | Initial state |
| `viewer_08_map_events_initial.png` | Map-events demo at t = 0 | `view --scenario configs/scenarios/planning_detour.toml --seed 10020 --controller baseline --record results/evidence/2026-12-05/viewer_planning_detour_s10020.jsonl` | Initial state |
| `viewer_09_map_events_corridor_closed.png` | After 5 single steps: the corridor cell closed by a map event (orange) | Same session | Real execution |
| `viewer_10_map_events_detour.png` | Step 9: the robot carrying its task follows its replanned path through the upper corridor | Same session | Real execution |
| `viewer_11_map_events_end.png` | The episode at its horizon (80 steps) | Same session, played to the end | Real execution |
| `viewer_12_mappo_rsd_shield_initial.png` | Learned controller with both execution layers, t = 0 | `view --scenario level:full --seed 10020 --controller mappo --policy-seed 3 --supervisor rsd --shield predictive` (committed policy `models/mappo_seed3.pt`) | Initial state |
| `viewer_13_mappo_rsd_shield_running.png` | MAPPO + R+S+D + shield running (step 73): supervisor and shield counters in the HUD | Same session, 7 s after Space | Real execution |
| `viewer_14_mappo_rsd_shield_running_later.png` | The same run later | Same session, about 9 s later | Real execution |
| `viewer_15_mappo_rsd_shield_later.png` | The same run later still | Same session, about 14 s later | Real execution |
| `viewer_16_shield_corridor_initial.png` | Shield demo at t = 0: a robot behind an obstacle in a single lane | `view --scenario configs/scenarios/shield_corridor.toml --seed 10020 --controller reference --shield predictive` | Initial state |
| `viewer_17_shield_corridor_intervention.png` | Step 6: the purple square marks the robot whose move into the obstacle-held cell the shield replaced by stay; HUD: 3 shield interventions | Same session, stepped with → | Real execution |
| `viewer_19_kaggle_maze_initial.png` | Kaggle maze demo (43 × 43 imperfect maze, K3) at t = 0 | `view --scenario configs/scenarios/data_maze.toml --seed 10020 --controller baseline` (needs the local processed Kaggle data) | Initial state |
| `viewer_20_kaggle_maze_running.png` | Step 82: 8 robots routing through the maze; 9 / 21 delivered, 1 proposed conflict, 0 collisions | Same session, 8 s after Space | Real execution |
| `viewer_21_replay_initial.png` | Replay of the recorded map-events trace, frame 1 / 81 | `view --replay results/evidence/2026-12-05/viewer_planning_detour_s10020.jsonl` | Real execution (recorded) |
| `viewer_22_replay_frame9.png` | After 9 → steps: frame 10 / 81 | Same session | Real execution (recorded) |
| `viewer_23_replay_stepped_back.png` | After 4 ← steps back: frame 6 / 81 | Same session | Real execution (recorded) |
| `viewer_24_replay_end.png` | Played to the end of the trace: frame 81 / 81 | Same session | Real execution (recorded) |

*There is no `viewer_18`: the numbering left a gap for a capture that was not taken.*

## Browser dashboard (`dashboard/`; 1680 × 1050, full pages 1680 × 1531, `dashboard_04` 912 × 900)

All runs below were started from the page's own form ("Apply and start from t = 0") with the A\* planner and the auction allocator unless stated.

| File | What it shows | Configuration and actions | Kind |
|---|---|---|---|
| `dashboard_01_start_page.png` | The dashboard before any session: scenario catalogue, algorithm selectors, execution-layer toggles | Page loaded, nothing applied | Static view |
| `dashboard_02_live_full_baseline_overview.png` | Live engine, paused at t = 86: configuration chips, map (clean default layers), statistics cards, robots table, legend, map-event caption | Level full, baseline; Play at 10 steps/s for 9 s, then Pause | Real execution |
| `dashboard_03_live_full_baseline_fullpage.png` | The same state, full page: charts and event log below the map | Same state | Real execution |
| `dashboard_04_map_paths_and_trails_on.png` | Map panel with **Paths** (dashed, planned) and **Trails** (solid, last 24 steps) switched on | Same state; Paths and Trails buttons clicked | Real execution |
| `dashboard_05_robot_selected.png` | Robot 2 selected from the robots table: other robots dimmed, details panel with its task, goal, counters and events | Same state; table row clicked | Real execution |
| `dashboard_06_live_full_baseline_completed_fullpage.png` | The episode completed (all delivered), full page with complete charts | Same session; speed set to maximum, played to the end | Real execution |
| `dashboard_07_session_runs.png` | Session runs tab: the finished run with its engine summary | Tab clicked after the run | Static view (of a real run) |
| `dashboard_08_experiment_results_fullpage.png` | Experiment results tab: E5 completion by configuration (filters: level full, A\*, auction) and table; E6 wall time per step against team size (log–log) with exponents | Tab clicked; data read unchanged from `results/final/e5` and `e6` | Static view (historical results) |
| `dashboard_09_live_mappo_rsd_shield.png` | MAPPO (policy seed 3) with R+S+D and the predictive shield, paused at t = 113: a proposed conflict cancelled by the arbiter (red ring and caption); supervisor and shield counters | Level full; MAPPO, seed 3, R+S+D on, shield on, Record trace on; Play for 12 s, then Pause | Real execution |
| `dashboard_10_live_kaggle_maze.png` | Kaggle maze demo, live | Demo "maze" (`configs/scenarios/data_maze.toml`), baseline; Play for 9 s, then Pause | Real execution |
| `dashboard_11_live_map_event_detour.png` | Map-events demo at t = 9: two cells blocked by map events (red hatch), the corridor cell and the newest, the drop-off cell (2, 1), ringed and captioned | Demo "map-events" (`configs/scenarios/planning_detour.toml`), baseline; Step clicked 9 times | Real execution |
| `dashboard_12_replay_mappo_trace_trails.png` | Replay of the MAPPO trace recorded for `dashboard_09`, at t = 120 of 201, with Trails on; chips state what a trace header records | Replay a trace → the recorded trace → Open; timeline set to 120; Trails clicked | Real execution (recorded) |

## Browser-dashboard campaign (`experiments/`)

The 45 curated screenshots of the dashboard experiment campaign (817 runs, seed 10 020) are in `experiments/`, with their own manifest (`experiments/MANIFEST.md`, `experiments/manifest.csv`): the selection rule, each run's configuration, end-of-episode numbers and SHA-256. They were captured by `tools/dashboard_campaign/campaign.py` in a headless Microsoft Edge (1680 px wide, full page); the method is in `docs/research/2026-12-05-dashboard-campaign.md`.

## Recorded traces

The traces (git-ignored, under `results/`) are kept locally as the raw records behind the replay images:

- `results/evidence/2026-12-05/viewer_planning_detour_s10020.jsonl`: complete (header, 80 steps, summary); replayed in `viewer_21`–`viewer_24`.
- `results/evidence/2026-12-05/viewer_full_baseline_s10020.jsonl`: **contains only a header**, because the viewer's restart key overwrote the recording (see the finding below).
- `results/dashboard/traces/20261205-181040_mappo_astar_s10020.jsonl`: complete; replayed in `dashboard_12`.

## Findings recorded while capturing

- **Viewer: restart overwrites the recorded trace.** With `--record FILE`, pressing R (or any key that restarts the episode: N, P, A, C, V, S, 1–3) reopens `FILE` for writing. The finished episode's trace is lost; the file then holds only the restarted episode. Found in the `viewer_01`–`viewer_07` session. Reported, not fixed.
- **Dashboard: robots-table columns clipped.** At 1680 px the robots table's last columns ("Deliv.", "This step") are cut off at the right edge of the statistics panel. The table scrolls sideways, but these headless captures hide scrollbars. Cosmetic; reported, not fixed.
- **Dashboard: trace file names can collide.** A recorded trace is named by the second it started, the controller, the planner and the seed; a second recording with the same values in the same second overwrites the first (`docs/03` §5.9). Reported, not fixed.
