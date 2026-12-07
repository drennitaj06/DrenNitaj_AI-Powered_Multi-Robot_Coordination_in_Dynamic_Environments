# AI-Powered Multi-Robot Coordination in Dynamic Environments

A Python simulator and algorithm study for coordinating a team of robots on a grid with moving obstacles, map changes and prioritised tasks that arrive over time. It combines three algorithm families behind one simulation engine:
- **path planning:** A\* and RRT\* with online replanning;
- **task allocation:** an auction and a sequential auction;
- **execution control:** a rule-based baseline and learned multi-agent policies (MADQL, MAPPO, IPPO).

It also evaluates the combinations experimentally. I developed it as a course project for *Design and Analysis of Algorithms*. The package is `robocoord`.

> **Status (2026-12-05).** `docs/07-development-plan.md` records the outcomes of Issues #4–#7, including their open items; Issues #1–#3 are documented in the verification log (`docs/verification-log.md`, V-0 to V-6). Issue #8 (visualisation, final evaluation and documentation) has completed its documentation and final evidence work (V-29, V-30); its outcome is in `docs/07`. All 13 project acceptance criteria are **verified** (`docs/01-requirements.md` §9.1; `docs/verification-log.md` V-30). I **closed Issue #8** (GitHub issue #22) after completing the planned integration, evaluation and documentation work, with its criterion 1 still **partially verified** (`docs/verification-log.md` V-35, V-36).
>
> - **Issue #8, criteria 2–4:** verified.
> - **Issue #8, criterion 1:** **partially verified**.
>   - NFR-PERF-2 was met in 296/296 runs on battery power but in 294/296 on mains power. I decided not to rerun it (Gate 2, decision (c)).
>   - I waived the manual check of the interactive viewer window. Instead, an automation script drove the real window (V-33); that is automated evidence, not a manual check.
> - **CI:** the Issue #8 work reached `develop` through pull requests #20 and #21. I recorded that CI passed on them, including run #92 on `develop` after the last merge (V-33, V-35); I have not independently re-verified those historical runs.
> - **Integration into `main`:** pull request #24 (merge commit `af5e75c`, 2026-12-05), which closed GitHub issue #22. I recorded that the latest CI runs on `main` passed (V-36); I have not independently re-verified them.
>
> I do **not** claim that the system meets every requirement; see [Limitations](#limitations).

---

## Contents

- [What is implemented](#what-is-implemented)
- [How one simulation step works](#how-one-simulation-step-works)
- [Installation](#installation)
- [Windows PowerShell: install and run step by step](#windows-powershell-install-and-run-step-by-step)
- [Usage](#usage)
- [Tests and quality gates](#tests-and-quality-gates)
- [Evaluation and results](#evaluation-and-results)
- [Acceptance-criteria status](#acceptance-criteria-status)
- [Limitations](#limitations)
- [Data, models and results: what is in the repository](#data-models-and-results-what-is-in-the-repository)
- [Repository layout and documentation](#repository-layout-and-documentation)
- [Licence](#licence)

---

## What is implemented

| Area | Implementation | Details |
|---|---|---|
| World | 4-connected occupancy grid; moving obstacles (random walk, patrol, …); map events (cells blocked and reopened); task arrivals with priority levels; pickup and drop-off | `docs/02` §1–§4 |
| Safety | A conflict detector and an **arbiter** that cancel every conflicting move. In the simulation model, no physical collision can occur for any controller (guarantee G1); every proposed conflict is recorded. The guarantee is not claimed for physical robots (see Limitations) | `docs/02` §3, `docs/04` §1 |
| Path planning | **A\*** (optimal on the grid; property-tested against BFS on 1 000 random grids) and **RRT\*** (valid paths, non-increasing best cost; brute-force or k-d neighbour index). Both share one constraint set and planning procedure. A path monitor triggers replanning (triggers T1–T8) | `docs/04` §2–§3, §5.2 |
| Task allocation | **Bertsekas forward auction** with ε-scaling (exact optimum for integer benefits, tested against SciPy's Hungarian algorithm) and a **sequential single-item auction** baseline; weighted priority with aging | `docs/04` §4 |
| Controllers | **Right-of-way baseline** (rule-based); **reference follower** (diagnostic: follows the planner); **MADQL** (parameter-shared Double DQN); **PPO** in two variants, **MAPPO** (centralised critic) and **IPPO** | `docs/04` §5–§7 |
| Optional execution layers | **Predictive shield** (replaces a move into a current or predicted obstacle cell by `stay`); **Execution Supervisor** (learned controllers only, off by default; below); **deadlock resolver** (detours for detected robot–robot wait-for cycles; resolution guaranteed only conditionally, see Limitations); **endpoint recovery** (parking idle robots, retreating from a held goal) | `docs/04` §5.4–§5.7 |
| Data-driven scenarios | Two Kaggle datasets: **NYC Taxi Trip Duration** (task origins, destinations and arrival times) and the **Maze Dataset** (maps) | `docs/06` |
| Visualisation | **Browser dashboard** (`python -m robocoord dashboard`; the primary visualisation): live simulation of the real engine and trace replay in the default browser, with KPIs, charts, an event log, session runs and the historical E5/E6 results; standard library only. Also the **Pygame viewer**: live and replay, overlays (paths, goals, assignments, priorities, conflicts, supervisor and shield changes); keyboard selection of planner, allocator, controller, policy seed, R+S+D and shield, where each change restarts the episode on the same seed (no mid-episode switch) | `docs/03` §5.8 |
| Experiments | Resumable experiment runner, statistics (bootstrap, Wilcoxon, Holm), experiments E1–E7 | `docs/05` |

**Execution Supervisor** (Issue 6A):
- an optional stage between a learned policy's proposal and the shield;
- per robot, it keeps the policy's action or replaces it by `stay` or the planner's filtered suggestion: a stall breaker, an oscillation detector and right-of-way on contested free cells;
- **off by default** and only for learned controllers;
- the recommended configuration, **R+S+D**, combines its `R+S` mode (frozen calibrated parameters) with the deadlock resolver;
- it is **not a safety layer**: the arbiter remains the final authority, and it guarantees no progress or deadlock freedom (`docs/02` §3.1 and G28–G37, `docs/04` §5.7).

## How one simulation step works

```text
events (task releases, map events) → obstacles move → coordinator: allocation (auction or sequential auction) and planning (A*/RRT*)
  → controller proposes actions (action mask always on)
  → [Execution Supervisor]   optional, learned controllers only, off by default
  → [predictive shield]      optional, off by default
  → conflict detection + arbiter (always on: no physical collision in the simulation model)
  → motion, pickups and deliveries → metrics and trace
```

Every random source is seeded, so a scenario and seed are designed to give a byte-identical trace (guarantee G3, ADR-8). Determinism is tested piece by piece; see [Limitations](#limitations).

## Installation

Requires **Python 3.12, 3.13 or 3.14**. CI tests 3.12, 3.13 and 3.14 on Linux and 3.14 on Windows; local development used 3.14 on Windows 11. Install inside a virtual environment from the repository root:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
```

| Purpose | Command |
|---|---|
| Base (simulator, planners, allocators, rule-based controllers) | `pip install -e .` |
| Development tools (pytest, Hypothesis, SciPy, ruff, mypy) | `pip install -e ".[dev]"` |
| Learned controllers (PyTorch, **CPU build**) | `pip install -e ".[marl]" --extra-index-url https://download.pytorch.org/whl/cpu` |
| Viewer (pygame-ce) | `pip install -e ".[viz]"` |
| Everything, as CI installs it | `pip install -e ".[dev,marl,viz]" --extra-index-url https://download.pytorch.org/whl/cpu` |
| Exact pinned versions (base + dev tools, MARL, viewer) | `pip install -r requirements-lock-marl.txt -r requirements-lock-viz.txt -e ".[marl,viz]"` |

- **CPU index required:** always use the CPU index for the `marl` extra; without it pip installs the CUDA build of PyTorch on Linux (`docs/03` §3.4).
- **Optional extras:** PyTorch and pygame-ce are optional. Without them the simulator, planners and allocators still work, and `simulate` with a learned controller, `train` or `view` report the missing extra (exit code 2).
- **How these were verified:**
  - The "Everything" command is the one CI runs.
  - The clean-clone verification (`docs/verification-log.md` V-28, task E2; Windows 11 / Python 3.14.3) installed the two lock files with `pip install -r requirements-lock-marl.txt -r requirements-lock-viz.txt`. The combined command in the last row, which adds `-e ".[marl,viz]"`, was not tested there.

## Windows PowerShell: install and run step by step

A beginner-friendly guide for Windows PowerShell. The same commands, with longer explanations, are in Appendix C of the final academic report (*Shtojca C: Udhëzuesi i ekzekutimit në PowerShell*). There, the longest commands are split over two lines with PowerShell's backtick line continuation; they are the same commands.

**Verification status.** The commands below were checked against the source code and run on 2026-12-07 (Windows 11, Windows PowerShell 5.1, Python 3.14.3, the project's `.venv`), **except the dependency-installation commands** (step 4), which download several hundred megabytes and were not re-run; the existing environment was checked with `pip check` and imports instead. Automatic browser opening by `dashboard` and Ctrl+C were verified in the source code only.

### Prerequisites

- Windows 10 or 11 with Windows PowerShell.
- Python **3.12, 3.13 or 3.14** (`requires-python = ">=3.12,<3.15"`).
- Internet access for the first installation only.

### Initial setup (once)

**1. Go to the repository root.** Every command runs from the folder that contains `pyproject.toml`. Replace the example path with your own; keep the quotes, because the path may contain spaces.

```powershell
cd "C:\path\to\DrenNitaj_AI-Powered_Multi-Robot_Coordination_in_Dynamic_Environments"
Test-Path .\pyproject.toml
```

`Test-Path` must print `True`. Scenarios (`configs/...`) and the committed policies (`models/...`) are found by relative paths, so the commands fail from another folder.

**2. Check Python.**

```powershell
python --version
```

Expected: `Python 3.12.x`, `3.13.x` or `3.14.x`. With the Python Launcher, `py --version` and `py -0` also work.

**3. Create and activate the virtual environment.** The virtual environment (`.venv`) keeps the project's packages (for example pygame-ce 2.5.8 and the CPU build of PyTorch 2.15.0) separate from the rest of the computer.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

`python -m venv .venv` runs once and prints nothing. `Activate.ps1` must be run in **every new PowerShell window**; the prompt then starts with `(.venv)`, and `(Get-Command python).Source` ends with `\.venv\Scripts\python.exe`. `deactivate` leaves the environment.

**4. Install the dependencies** (the same command as CI; not re-run for this guide):

```powershell
python -m pip install -e ".[dev,marl,viz]" --extra-index-url https://download.pytorch.org/whl/cpu
```

- `-e` installs the project in editable mode; `".[dev,marl,viz]"` adds the extras `dev` (pytest, Hypothesis, SciPy, ruff, mypy), `marl` (PyTorch, for the learned controllers) and `viz` (pygame-ce, for the viewer); the extra index supplies the CPU build of PyTorch.
- Viewer and rule-based controllers only: `python -m pip install -e ".[viz]"`.
- Exact pinned versions: `python -m pip install -r requirements-lock-marl.txt -r requirements-lock-viz.txt -e ".[marl,viz]"`.

**5. Verify the installation.**

```powershell
python -m pip check
python -c "import robocoord, numpy, pygame; print('OK', robocoord.__version__)"
python -c "import torch; print(torch.__version__)"
python -m robocoord --help
```

Expected: `No broken requirements found.`, then `OK 0.1.0` (pygame-ce prints its own `pygame-ce 2.5.8 (SDL ...)` line first; this is normal), then `2.15.0+cpu`, then the list of sub-commands.

### Pygame viewer (desktop window)

```powershell
python -m robocoord view
```

- Runs `src/robocoord/viz/app.py` through `python -m robocoord` (`__main__.py` → `cli.py`).
- Defaults: scenario `level:full` (moving obstacles, map events, task arrivals), seed 10 020, A\*, auction, baseline controller, 10 steps/s.
- A window titled **robocoord viewer** opens, **paused at step 0**; press **Space** to start.
- Keys: Space play/pause · → or `.` single step · ← step back (replay only) · `+`/`−` speed · R restart · N next seed · P planner · A allocator · C controller · 1/2/3 policy seed · V R+S+D · S shield · L paths · G grid · H help · **Esc quit**.
- Stop: **Esc** or the window's close button; Ctrl+C in PowerShell if the window does not respond.

Useful variants:

```powershell
python -m robocoord view --scenario level:obstacles --seed 10021
python -m robocoord view --planner rrtstar --allocator sequential
python -m robocoord view --scenario configs/scenarios/planning_detour.toml
python -m robocoord view --controller mappo --policy-seed 3 --supervisor rsd
```

The committed policies are MADQL seed 2, MAPPO seed 3 and IPPO seed 3; learned controllers need the `marl` extra. The E5, E6 and E7 test seeds are refused. `--record results\scratch\episode.jsonl` records an episode and `--replay results\scratch\episode.jsonl` replays it.

### Browser dashboard (localhost)

```powershell
python -m robocoord dashboard
```

- One Python process serves both the page (HTML, CSS, JavaScript from `src/robocoord/dashboard/static/`) and the JSON API; there is no separate front-end process and no Node.js. The page polls the server for new simulation state.
- PowerShell prints `robocoord dashboard: http://127.0.0.1:8765/  (Ctrl+C to stop)` and the default browser opens that URL. Otherwise open **http://127.0.0.1:8765/** yourself.
- In the browser: choose scenario, seed, planner, allocator and controller, then **Apply and start from t = 0** and **Play**.
- Options: `--port 8766` (URL `http://127.0.0.1:8766/`), `--no-browser`, `--replay <trace.jsonl>`.
- Stop: **Ctrl+C** in the PowerShell window running the server (it prints `dashboard stopped`). Closing the browser tab does **not** stop the server.

**Viewer and dashboard are independent.** Each starts its own simulation engine in its own process. Use either one; to use both, start each in its own PowerShell window. The dashboard does not need pygame-ce.

### Quick check without graphics

```powershell
python -m robocoord validate --scenario configs/scenarios/preemption.toml
python -m robocoord simulate --scenario configs/scenarios/preemption.toml --planner astar --allocator auction --no-animate
```

### Basic troubleshooting

| Problem | Solution |
|---|---|
| `python` is not recognised | Install Python 3.12–3.14 from python.org with *Add python.exe to PATH*, open a new PowerShell window; or use `py -3.14 -m venv .venv`. |
| "running scripts is disabled on this system" when activating | For the current window only: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again. Or skip activation and run `.\.venv\Scripts\python.exe -m robocoord ...`. (Not tested here: the machine's policy was already `RemoteSigned`.) |
| `No module named robocoord` | Activate `.venv` and run `python -m pip install -e ".[viz]"`. |
| File not found under `models\` or `results\` | You are not in the repository root: `cd` there and check `Test-Path .\pyproject.toml`. |
| `pygame-ce is not installed; install the viz extra` | `python -m pip install -e ".[viz]"` |
| Learned controllers unavailable | `python -m pip install -e ".[marl]" --extra-index-url https://download.pytorch.org/whl/cpu`; rule-based controllers work without PyTorch. |
| `WinError 4551: An Application Control policy has blocked this file` when PyTorch loads | A Windows security policy, not a project error. It occurred once during testing and a retry worked. Do not disable security; if it persists, use the rule-based controllers or ask the administrator. |
| Port 8765 busy, or the page shows another session | On Windows a second dashboard can start on the same port without an error (observed during testing). Stop the old one with Ctrl+C in its window, or use `--port 8766`. Check: `Get-NetTCPConnection -LocalPort 8765 -State Listen`. |
| The browser does not open | Open `http://127.0.0.1:8765/` manually. |
| The viewer refuses a seed | E5–E7 test seeds are reserved; use the default 10 020 or another seed outside the test blocks. |
| `data_maze` / `data_nyc` scenarios fail | They need the local processed Kaggle data, which is not in the repository. |

### Summary

Once (setup):

```powershell
cd "C:\path\to\DrenNitaj_AI-Powered_Multi-Robot_Coordination_in_Dynamic_Environments"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,marl,viz]" --extra-index-url https://download.pytorch.org/whl/cpu
python -m pip check
```

Every time:

```powershell
cd "C:\path\to\DrenNitaj_AI-Powered_Multi-Robot_Coordination_in_Dynamic_Environments"
.\.venv\Scripts\Activate.ps1
python -m robocoord view
```

or `python -m robocoord dashboard` and open `http://127.0.0.1:8765/`. Quit the viewer with Esc; stop the dashboard with Ctrl+C.

## Usage

All commands run from the repository root; `python -m robocoord --help` lists the sub-commands `simulate`, `validate`, `experiment`, `view`, `dashboard`, `data` and `train`. **Tested** marks commands run headlessly while writing this README (on Windows 11 / Python 3.14.3); the others are documented but were not run for it.
- **Output paths:** the examples write to `results/scratch/`, which is git-ignored. `--trace` creates the folder; `--screenshot` needs it to exist, so run the trace example first or create the folder.
- **When tested,** these output paths pointed to a scratch directory outside the repository; the commands were otherwise identical.

### Browser dashboard (recommended)

From the repository root, with the project's virtual environment:

```powershell
.venv\Scripts\python.exe -m robocoord dashboard
```

The command opens `http://127.0.0.1:8765/` in your default browser. It runs locally and offline, adds no dependency, and needs PyTorch only for the learned controllers. Stop it with Ctrl+C in the terminal.

- **Options:**
  - `--port N` uses another port;
  - `--no-browser` does not open a browser;
  - `--replay results/dashboard/traces/<file>.jsonl` opens a recorded trace directly.
- **Run a simulation:**
  1. Choose a scenario: an evaluation level, a demo, or any file in `configs/scenarios/`.
  2. Choose the seed, the planner (A\* or RRT\*), the allocator (auction or sequential) and the controller (baseline, reference follower, MADQL, MAPPO or IPPO, with the policy's training seed).
  3. Optionally switch on R+S+D (learned controllers only), the predictive shield, and **Record trace**.
  4. Click **Apply and start from t = 0**.

  Every setting is applied to the real engine with the evaluation's composition. A change always restarts the episode on the same seed; nothing is switched mid-episode. Held-out test seeds are refused.
- **Controls:**
  - ▶ Play / ❚❚ Pause (Space); Step (→); step back (←, replay); Restart (R); Fit (F);
  - speed from 1 step/s to as fast as possible;
  - zoom with the mouse wheel and pan by dragging;
  - hover for details; click a robot or a table row to select it;
  - layer toggles for paths, trails, tasks, events and IDs. Paths and trails are off by default, so the map starts clean; switch them on when needed.
- **Replay:** choose **Replay a trace**, pick a recorded trace (from `results/dashboard/traces/` or `results/scratch/`) or type a path, then **Open trace**. Use the timeline to seek.
- **What the statistics mean:**
  - *Tasks created:* scheduled plus arrived tasks, not robot commands.
  - *Remaining:* open (released, not delivered) plus not yet released.
  - *Completion:* delivered ÷ released.
  - *Waiting:* busy robots that did not move this step.
  - *Proposed conflicts:* conflicts the arbiter cancelled before motion; *physical collisions:* after arbitration, always 0 (G1).
  - *Replans:* planner calls with triggers T2–T8.
  - *Supervisor* and *shield:* actions changed.
  - *Steps per second:* the dashboard session's compute rate.

  Live counters come from the engine's own records and summary. In replay they come from the trace. Anything a trace does not store (reference paths, wall-clock times, the controller name) is shown as not available, never estimated.
- **Other tabs:** *Session runs* lists the finished live runs of this session (measured here, one episode each; not experiment results). *Experiment results* shows the tracked E5/E6 analyses unchanged.
- **Known limitation, trace file names (not fixed):**
  - A recorded trace is named `results/dashboard/traces/<YYYYMMDD-HHMMSS>_<controller>_<planner>_s<seed>.jsonl`.
  - Two recordings started in the same second with the same controller, planner and seed get the same name, and the second overwrites the first.
  - The name does not record the scenario, the allocator or the execution layers. The trace header records the scenario and seed; the rest are not stored in traces.
  - The dashboard experiment campaign avoids the collision: it starts at most one recording per second and copies each trace at once to a file named after its full configuration (`docs/03` §5.9).

The Pygame viewer (`view`, below) remains available.

**Validate and run a scenario** (tested):

```bash
python -m robocoord validate --scenario configs/scenarios/preemption.toml
python -m robocoord simulate --scenario configs/scenarios/preemption.toml --planner astar --allocator auction --no-animate
```

**Choose the algorithms.** These flags of `simulate` can be combined:

| Choice | Flag | Values |
|---|---|---|
| Planner | `--planner` | `astar`, `rrtstar` (with `--rrt-iterations N`; default 2 000 in `simulate`, 1 000 in the evaluation and viewer) |
| Allocator | `--allocator` | `auction`, `sequential` (needs `--planner`) |
| Controller | `--controller` | with an allocator: `baseline` (default), `reference`, `follow`, `madql`, `ppo` (the learned ones need `--checkpoint`); without an allocator also `scripted`, `random`, `stay` |
| Shield | `--shield` | `off` (default), `predictive` |
| Supervisor | `--supervisor` | `off` (default), `rsd` (learned controller + allocator) |
| Deadlock resolver / endpoint recovery | `--deadlock`, `--endpoint` | `auto`/`on`/`off`; `on`/`off` |
| Output | `--trace FILE`, `--json`, `--no-animate` | JSON-Lines trace; metrics as JSON; final state only |

Tested examples:

```bash
# RRT* with the sequential auction and the reference follower
python -m robocoord simulate --scenario configs/scenarios/preemption.toml --planner rrtstar --allocator sequential --controller reference --no-animate
# committed MAPPO policy with the R+S+D supervisor configuration, writing a trace
python -m robocoord simulate --scenario configs/scenarios/preemption.toml --planner astar --allocator auction --controller ppo --checkpoint models/mappo_seed3.pt --supervisor rsd --no-animate --trace results/scratch/out.jsonl
# committed MADQL policy
python -m robocoord simulate --scenario configs/scenarios/preemption.toml --planner astar --allocator auction --controller madql --checkpoint models/madql_seed2.pt --no-animate
# predictive shield
python -m robocoord simulate --scenario configs/scenarios/shield_corridor.toml --planner astar --allocator auction --shield predictive --no-animate
```

**Viewer** (needs the `viz` extra). With a display, run `view` without `--headless-steps` to open the window. The headless forms were tested, with `SDL_VIDEODRIVER=dummy`:

```bash
python -m robocoord view --scenario level:full --controller baseline --headless-steps 30 --screenshot results/scratch/view.png
python -m robocoord view --controller mappo --policy-seed 3 --supervisor rsd --headless-steps 30
python -m robocoord view --replay results/scratch/out.jsonl --headless-steps 10
```

- **Live options:** `--planner`, `--allocator`, `--controller baseline|reference|madql|mappo|ippo`, `--policy-seed`, `--supervisor`, `--shield`, `--speed`, `--record`.
- **Policies:** only the committed median policies are available from a clean clone (MADQL seed 2, MAPPO seed 3, IPPO seed 3); other seeds need local training results.
- **Demo scenarios:** listed in `configs/demo/demo_set.toml`; the maze and NYC demos need the local processed Kaggle data.
- **Test seeds refused:** the viewer will not run the E5, E6 or E7 test seeds.
- **Known defect, `--record` with a restart (found 2026-12-05, not fixed):**
  - With `--record FILE`, every key that restarts the episode starts writing `FILE` again from the beginning. These keys are R (restart), N (next seed), P (planner), A (allocator), C (controller), V (R+S+D), S (shield) and 1–3 (policy seed).
  - The earlier episode's trace is lost; the file then holds only the new episode.
  - To keep a recording, close the viewer after the recorded episode, or record with the dashboard (**Record trace**) or `simulate --trace` instead.

**Documented, not run for this README** (long-running, or needing local data):
- `python -m robocoord train --config configs/training/madql.toml --seed 1 --out <new dir>`: training; also `mappo.toml` and `ippo.toml`; needs the `marl` extra; hours per run.
- `python -m robocoord experiment --config configs/experiments/e1a_planners_static.toml --out <dir>`: an experiment specification.
- `python -m robocoord data gate|prepare|plan-mazes|select-mazes|fidelity ...`: the Kaggle pipeline (`docs/06` §5); needs the raw data.
- `python -m robocoord.viz.bench --out <dir>`: the NFR-PERF-2 viewer benchmark.
- The evaluation's analyses, figures and runs: see [Reproducing the evaluation](#reproducing-the-evaluation).

## Tests and quality gates

```bash
pytest                                   # fast suite (tested here only on one file, see below)
pytest -m "slow or training or e2e"      # long suite: slow, training and end-to-end tests
ruff check . && ruff format --check .
mypy
```

- **Fast suite:** excludes the `slow`, `training` and `e2e` markers. Some tests skip with a stated reason when optional extras, stored results or local Kaggle data are missing.
- **Recorded results, CI (GitHub Actions; historical):**
  - CI run #80 (commit `4b28466`): 1 465 passed / 48 skipped on each Linux job and 1 463 / 49 on Windows, 0 failed;
  - the later changes (Phase F, the AC-8 and AC-13 work, and the browser dashboard; V-29 to V-32) were merged into `develop` through pull request #20. I recorded that all 5 CI jobs passed on that merge, but not the run number or the test counts; I have not independently re-verified that historical run (V-33).
  - the dashboard campaign and the V-33/V-34 documentation were merged into `develop` through pull request #21.
    - CI passed on the pull request, and on `develop` after the merge: run #92, commit `be68160`.
    - I recorded both results, but not the test counts; I have not independently re-verified these historical runs (V-35).
  - the final integration into `main` and the last fix: pull request #23 (closure record, into `develop`), pull request #24 (`develop` → `main`, merge commit `af5e75c`) and commit `fe44ec3` on `main`.
    - I recorded that the latest CI runs passed (workflow `tests`).
    - I did not record their run numbers or test counts, and I have not independently re-verified these runs (V-36).
- **Recorded results, local (Windows 11, Python 3.14.3; not CI):**
  - current working tree (`docs/verification-log.md` V-32): fast suite 1 531 passed, 1 skipped; long suite 62 passed;
  - historical: the long suite, 62 passed at commit `d2b0770` (V-28);
  - coverage targets met (V-28).
- **Tested while writing this README:** only `pytest -p no:cacheprovider -q tests/unit/planning/test_astar.py` (4 passed).

## Evaluation and results

Experiments E1–E7 and the NFR-PERF benchmarks are defined and reported in `docs/05-testing-and-evaluation.md`, with the hypothesis outcomes H1–H6 in §B.7. All results come from one Windows laptop, and they hold for the instances measured. Main findings:

- **E1 planners:**
  - A\* solved all 2 800 static queries optimally and was 2–4 orders of magnitude faster than RRT\*.
  - RRT\* success drops sharply in mazes and dense or corridor maps (also E1-maze).
  - The brute-force neighbour index was faster than the k-d tree at every measured budget up to 10 000 iterations.
- **E3 allocation:**
  - The ε-scaling auction was optimal in 280/280 solves.
  - Its pure-Python implementation is slower than SciPy's compiled Hungarian algorithm (7–11× at k = 400). Weighted priority had the intended effect on this suite; aging only partly.
- **E5 full system** (9 750 episodes on held-out test seeds; analysis v2):

  | Controller | Completion (average pooled over planner, allocator and dynamics level, weighted by episodes) |
  |---|---|
  | Right-of-way baseline | 0.998 |
  | MAPPO / IPPO | 0.990 / 0.988 |
  | Reference follower | 0.884 |
  | MADQL | 0.655 pooled (the negative result stands); 0.38–0.53 on the static level |
  | Learned policies with R+S+D (A\* only) | 0.997–0.999 |

  These are pooled averages; individual configurations differ, and the per-configuration results are in `docs/05` (E5 section).

  - Learned policies propose far fewer conflicts than the reference follower (H4, conflict part), but slightly more than the baseline.
  - The predictive shield lowers robot–obstacle conflicts (full dynamics, A\* and auction only; significant for 5 of 9 policies); no wait-ratio cost was detected.
- **E6 scalability** (1 760 episodes, descriptive only):
  - On the 32×32, 15 % density team-size sweep (2–32 robots), per-cell completion stays ≥ 0.985 for every controller and planner. This does not hold at every density: on the 32×32 map with 30 % density, MADQL reaches only 0.897.
  - Across all cells it ranges from 0.897 to 1.000, lowest on dense (30 %) and crowded small maps.
- **E7 data-driven scenarios** (900 episodes):
  - The E5 pattern holds on the synthetic and NYC families.
  - In the maze family MAPPO falls below the baseline and MADQL collapses; R+S+D raises MADQL's completion in every family.
- **Performance:**
  - NFR-PERF-1 (A\* step < 20 ms) is met for the requirement workload after optimisation (maximum 9.53 ms, on mains power, on this machine). RRT\* steps are outside the requirement and often exceed 20 ms.
  - NFR-PERF-2 (viewer ≥ 10 steps/s) was met in 296/296 runs on battery but only 294/296 on mains power. MADQL + RRT\* on the full-dynamics level ran at 8.06 and 8.84 steps/s there, and the cause of that run's slowdown is inconclusive.
- **Browser-dashboard campaign** (2026-12-05; a single-seed demonstration, not statistical evidence; `docs/research/2026-12-05-dashboard-campaign.md`, V-34):
  - **Coverage:** of the 960 valid dashboard configurations enumerated, 172 are redundant.

    | Runs through the real dashboard | Count |
    |---|---|
    | The other 788 (non-redundant) configurations | 788 |
    | Representative checks of redundant configurations | 19 |
    | Determinism repeats | 10 |
    | **Executions in total** | **817** |

    The remaining 153 redundant configurations were not executed individually. Each execution has a screenshot, a trace and the engine's numbers. 45 representative screenshots are in `docs/screenshots/experiments/`.
  - **Integrity:** every run passed its consistency checks, with 0 physical collisions. All sample checks matched, and 10 determinism repeats were byte-identical.
  - **Direction:** the results are consistent in direction with E5–E7. They are not tests.

### Reproducing the evaluation

The E5 and E6 results come from stored episode records. The records are git-ignored and stay local; their SHA-256 values are tracked in `results/final/e5/records.sha256` and `results/final/e6/records.sha256`. These commands were not run while updating this README. The analysis and figure commands are the ones the verification log records for the reproduction check (V-26), which reproduced the stored analyses byte for byte.

**1. Analyses and figures from the records** (needs the local records):

```bash
python -m robocoord.experiments.final_analysis results/final/e5/records.jsonl --out <new dir>
python -m robocoord.experiments.final_analysis_e6 results/final/e6/records.jsonl --out <new dir>
python tools/figures/final_e5.py --out <new dir>    # reads results/final/e5 by default
python tools/figures/final_e6.py --out <new dir>    # reads results/final/e6 by default
```

Compare the outputs with the tracked `results/final/e5|e6/analysis/` and `figures/`. The SVG clip-path identifiers of the stored figures differ from regenerated ones (V-26).

**2. Re-running the episodes** (hours; needs the `marl` extra and all nine policies, of which only the three median policies are committed):

```bash
python -m robocoord.experiments.final_eval plan
python -m robocoord.experiments.final_eval smoke --experiment E5 --out <new dir>
python -m robocoord.experiments.final_eval run E5 --out <new dir> --workers N --authorized-campaign
```

- **E6 and E7** use the same commands; E7 also needs the local Kaggle data.
- **Authorisation flag:** `run` needs `--authorized-campaign`.
- **Provenance:** the command line, environment and code version of the original E5/E6 runs were not recorded (see [Limitations](#limitations)).

**3. Benchmarks** (each gives new measurements on your machine, not the recorded ones):
- `python -m robocoord.experiments.perf --out <dir>`: NFR-PERF-1;
- `python -m robocoord.viz.bench --out <dir>`: NFR-PERF-2;
- `python tools/complexity/bench.py --out <dir>`: AC-8 (`docs/research/2026-12-05-ac8-complexity-scaling.md`).

**4. The browser-dashboard campaign** (about 2 h; needs the `marl` extra, plus the local Kaggle data for the maze and NYC scenarios): `python tools/dashboard_campaign/campaign.py plan|run|verify --out <new dir>`, then `python tools/dashboard_campaign/analyse.py --campaign <new dir> --out <new dir>/analysis` (`docs/research/2026-12-05-dashboard-campaign.md` §8).

## Acceptance-criteria status

The authoritative checklist with evidence is `docs/01-requirements.md` §9.1:
- **Verified (13):**
  - AC-1 (algorithms selectable via CLI and UI; UI selection shown by headless key tests and an automated drive of the real window, V-33; I waived the manual check of the window, V-35), AC-2 (A\* optimality, 1 000 BFS grids), AC-3 (RRT\* validity and invariants), AC-4 (auction optimality), AC-5 (no physical collision in the simulation model; conflicts recorded), AC-6 (dynamic replanning; baseline delivers in the designated demos);
  - AC-7 (learned policies: ≥ 3 seeds, learning curves, paired held-out evaluation against the baseline and the reference follower, MADQL's negative result reported; `docs/05` E4, E5 and §B.7);
  - AC-9 (two Kaggle datasets), AC-10 (test suites pass and are recorded);
  - AC-11 (documentation consistent with the implementation; final Phase F consistency audit, a self-audit within the project, not an independent review);
  - AC-12 (A\*/RRT\* status consistency);
  - AC-8 (complexity compared with measured time scaling for every row of `docs/04` §9, except the conditional RRT\* bound, which is not testable; `docs/research/2026-12-05-ac8-complexity-scaling.md`);
  - AC-13 (every guarantee in model §12, G1–G46, with its status and basis; keyword-based self-review, not a formal proof).
- **Partially verified:** none. **Not verified:** none.

## Limitations

- **Performance:** NFR-PERF-2 is not unconditionally met (above); performance figures come from one machine.
- **Browser dashboard:** added after the final evaluation as a visualisation front-end. It is not an acceptance criterion, and it changes no evidence. It is tested by unit tests and a local HTTP test, and was checked during development in a built-in browser pane (`docs/verification-log.md` V-31). I manually verified that the Paths and Trails layers toggle independently and correctly (V-32); I have not manually verified any other dashboard feature. A trace replay cannot show reference paths, wall-clock times or which controller and supervisor were used, because traces do not store them.
- **Viewer:**
  - I have not manually validated the interactive viewer window; I waived that check (V-35). The evidence is headless viewer tests, off-screen rendering and the off-screen benchmark.
  - On 2026-12-05 the real window was also driven by an automation script, which sent key messages to the window and captured its client area (`docs/screenshots/SOURCES.md`). Play, pause, single step, the path toggle, restart, a full episode, the map-events detour, a learned controller with R+S+D and the shield, the shield demo, the maze demo and replay behaved as expected.
  - That run is automated evidence, not a manual check. It also found the `--record` restart defect (Usage → Viewer).
- **Unmeasured metrics:** E5 did not record blocked moves, the counterfactual avoided / introduced / persisted conflict sets, plan adherence or replans by trigger; E6 did not record arbitration time. These are reported as missing, not estimated.
- **Run provenance:** the command line, environment and code version of the E5 and E6 runs were not recorded.
- **External benchmarking:** not performed.
  - E1–E7 are the completed experimental scope; there is no E8.
  - No established MAPF algorithm (CBS, ECBS/EECBS, PIBT, LaCAM/LaCAM\*) was implemented or run, so no performance comparison with them is claimed.
  - I prepared a literature-based comparison for the final report instead (`docs/research/external-benchmarking-audit.md`; V-37, V-38).
  - An experimental comparison would need a separate, controlled MAPF setup and is future work.
- **Learned controllers:**
  - MADQL performs poorly without the supervisor.
  - RRT\* was never used in training, and the trainer's completion-first checkpoint-selection rule was not revised. Both are open Issue #6 items, not delivered work.
- **Guarantees:**
  - the collision guarantee (G1) holds in the simulation model: on the discrete grid, the arbiter cancels every conflicting move before motion. It is not claimed for physical robots in the real world, whose sensing, actuation and timing errors the model does not include;
  - no end-to-end task-completion, progress or deadlock-freedom guarantee is claimed for any controller, the supervisor included (`docs/02` §12, G15, G20, G37);
  - the deadlock resolver detects robot–robot wait-for cycles (head-on pairs and rotations of four or more robots) but not blocking by idle robots or obstacles. Its resolution guarantee is conditional (G22): a detected two-robot deadlock with a passing cell is resolved under conditions R1–R9, which include planner success and both robots running the baseline. That every deadlock is resolvable is not claimed, nor in general the resolution of cycles of four or more robots.
- **Complexity analysis:** measured exponents describe the measured ranges on one machine (on battery power) and are not asymptotic bounds. The conditional RRT\* bounds cannot be tested at feasible budgets. Space bounds and secondary parameters are mostly not measured. Two bounds were corrected to the implementation: the path monitor's per-robot cost, and the observation build, which is quadratic in $N$ (`docs/04` §5.2, §8, §9.1).
- **Tests and CI:**
  - the X-1 determinism tests have gaps (no single full-matrix test, no PPO or R+S+D trace test);
  - CI runs the fast suite only;
  - Python 3.12 and 3.13 were tested only in CI;
  - the CI status of the Issue #7 pull request (#19) is unknown.
- **Interface:** `simulate` cannot run the generated `level:` scenarios that the viewer and the evaluation use.

## Data, models and results: what is in the repository

| Item | In the repository? | Notes |
|---|---|---|
| Source, tests, configurations, documentation | yes | |
| `models/` (MADQL seed 2, MAPPO seed 3, IPPO seed 3) | yes | Inference-only weights with checksummed sidecars (`models/README.md`); trained on synthetic scenarios only |
| `data/manifests/*.json` | yes | Provenance, checksums and licence records of the Kaggle data |
| E5 and E6 analyses and figures (`results/final/e5`, `e6`) and the overview figures (`results/figures/overview`) | yes | Plus `records.sha256` for the raw records |
| Raw experiment records, training runs, E7 and E1-maze outputs, benchmark results | **no** (local, git-ignored) | Needed to re-run the analyses; checksums are recorded in the documentation |
| Kaggle data (raw and processed) | **no** (external) | Download it yourself with your own Kaggle account (`docs/06` §5). **NYC Taxi** is a competition dataset whose rules allow academic, non-commercial use and forbid redistribution. The **Maze Dataset** passed its licence review with conditions: cite it, and keep the maps local and unredistributed (`docs/06` §6.1). Without local data, the data tests and the maze and NYC demos are skipped or refused |

## Repository layout and documentation

```text
src/robocoord/   core · world · scenario · sim · planning · allocation · control · marl · data · experiments · viz · dashboard · cli.py
tests/           unit · integration · e2e · tools · fixtures
configs/         scenarios · experiments · training · data · demo
tools/           figure scripts (SVG), Issue 6A analysis tooling, the AC-8 complexity harness (complexity/), the dashboard campaign (dashboard_campaign/)
docs/            design documentation, research notes (research/), screenshots (screenshots/), the verification log
models/          committed median policies
```

| Document | Content |
|---|---|
| [`docs/01-requirements.md`](docs/01-requirements.md) | Requirements, acceptance criteria and the evidence checklist (§9.1) |
| [`docs/02-mathematical-model.md`](docs/02-mathematical-model.md) | Formal model and the summary of guarantees (§12) |
| [`docs/03-architecture.md`](docs/03-architecture.md) | Architecture, step pipeline, technology stack, CI, repository layout |
| [`docs/04-algorithms.md`](docs/04-algorithms.md) | Algorithms, correctness and complexity, with the pairing to measurements (§9.1) |
| [`docs/05-testing-and-evaluation.md`](docs/05-testing-and-evaluation.md) | Test strategy, experiment protocol, results and hypothesis outcomes |
| [`docs/06-kaggle-datasets.md`](docs/06-kaggle-datasets.md) | Dataset selection, verification gate, licences, pipeline |
| [`docs/07-development-plan.md`](docs/07-development-plan.md) | Issues #1–#8, their outcomes and open items |
| [`docs/verification-log.md`](docs/verification-log.md) | Chronological verification record (V-0 to V-38) |
| [`docs/research/`](docs/research/) | Research notes and protocols (Issue 6A, the evaluation protocol, E1-maze and E7 results, the AC-8 complexity-scaling note, the browser-dashboard campaign, the external-benchmarking audit with the MAPF literature comparison) |
| [`docs/screenshots/SOURCES.md`](docs/screenshots/SOURCES.md) | Screenshots of the Pygame viewer and the browser dashboard, with their commands and provenance; the campaign's curated screenshots are in `docs/screenshots/experiments/` (`MANIFEST.md`) |

## Licence

No `LICENSE` file is included and **no reuse licence is currently granted** for this code. The Kaggle datasets keep their own terms (`docs/06`); they are not part of this repository.
