# External benchmarking: audit, final decision and the literature comparison for the final report

| | |
|---|---|
| Date | 2026-12-06 |
| Scope | Task 5 of `docs/SESSION_HANDOFF.md` §11. It covers what the project had done about external benchmarking, which established benchmarks and methods exist, whether a fair comparison is feasible, the decision, and a report-ready literature comparison. Research and documentation only |
| Decision | **Option A with a literature comparison.** Decided by the student on 2026-12-06 (§2). This decision is **final** |
| Literature verification | Two passes on 2026-12-06: V-37 (first pass) and V-38 (second pass, with corrected attributions). The remaining limitations are listed in §13.3 |
| Origin of the initiative | `MASTER_PROJECT_CONTEXT (1).md` §14, "Deferred post-Issue-8 initiative: external multi-robot benchmark" (outside the repository) |
| Records | `verification-log.md` V-37 (audit and decision), V-38 (literature verification and the report-ready comparison) |

**How to use this note for the report.** §6–§12 are the report material. §11 is a draft subsection, and §13 is the bibliography, with how each reference was verified. §1–§5 are the audit record.

**Evidence labels** used in §6–§12:

| Label | Meaning |
|---|---|
| **[O]** | Established in the **original paper**; the statement or theorem was read in the paper's text (proceedings page, arXiv full text, or author-hosted copy) |
| **[O-abs]** | Stated in the **original paper's abstract**; the full text could not be accessed |
| **[S]** | **Reported by a later paper** (named); the original source was not accessible for that statement |
| **[A]** | **Our own analysis or interpretation**; not a statement of any cited paper |
| **[D]** | **This project's documentation** (design, guarantees G1–G46 in `02` §12) |
| **[M]** | **Measured in this project** (E1–E7), with the source named |

No [O], [O-abs] or [S] statement was tested in this project.

## 1. Two separate things

| | External experimental benchmarking | Academic literature comparison |
|---|---|---|
| What it is | Our system and established external methods run on standard benchmark instances under one protocol, with the measured results compared | A cited, analytical comparison of established MAPF algorithms with our architecture: the problem each solves, how it works, its proven properties, its assumptions |
| Status | **Not performed.** Future work (§10.3) | **Approved and prepared** for the final report (§6–§13) |
| Evidence it produces | Measured numbers. **None exist** | Statements from the literature, labelled as such. No measured numbers for external methods |

**E7 and E1-maze are not external benchmarking.** They use *external data* (Kaggle mazes, NYC taxi records) with *our own* algorithms, compared with *our own* baselines.

## 2. Final decision (2026-12-06)

1. **Experimental scope unchanged.** E1–E7 are the completed experimental scope. **No E8** was performed or approved.
2. **Not done, by decision:**
   - no MovingAI benchmark download and no `.scen` integration;
   - no implementation or execution of CBS, ECBS, EECBS, PIBT, LaCAM, LaCAM\* or any other external algorithm;
   - no change to simulation code, algorithms, tests, datasets, models or existing results.
3. **External experimental benchmarking remains future work.**
4. **Literature comparison:** the comparison of CBS, ECBS/EECBS, PIBT and LaCAM/LaCAM\* is approved for the final report and prepared here.
5. **No experimental superiority claims.** The report must not claim that our system outperforms or underperforms any of these methods.

## 3. Historical audit (the state before 2026-12-06)

| Item | Evidence | Status |
|---|---|---|
| External benchmarking as an intention | `MASTER_PROJECT_CONTEXT (1).md` §14. It names candidates (MAPF benchmarks with CBS, PIBT, EPIBT; League of Robot Runners; the IROS multi-robot perception and navigation challenge), sets fairness rules, makes the student's approval a gate, and preselects no option. ESA Programmable Cubes was an example of a leaderboard competition, not a comparable benchmark | **Deferred**; candidates named, not researched |
| Deferral records | `SESSION_HANDOFF.md` §9 and §11 (Task 5); `verification-log.md` V-29 ("Deferred post-Issue-8 work (not started)": comparative benchmarking); `docs/research/2026-12-05-dashboard-campaign.md` ("no external benchmark was run") | **Deferred** |
| Related work in the design | `01` §11: optimal MAPF solvers (CBS, ICTS) and space-time or reservation planning (space-time A\*, cooperative A\*) are out of scope, "related work only". Issue 6A notes (`2026-11-20-issue-6a-proposal.md` P4; `2026-11-20-post-issue6-analysis.md` A1): windowed cooperative A\* reservations proposed as a hypothesis, never implemented | Mentioned only |
| MovingAI | FR-ENV-9 and `core/mapio.py`: MovingAI `.map` read and write. `06` §3: "MovingAI grid benchmarks … optional external cross-check only" | **Map-format support only**; no `.scen` loader; no benchmark maps on disk |
| Proposal, protocol, code or results | No research note, protocol, `.scen`, MAPF, PIBT or CBS file; nothing under `results/` | **Not started** |
| `tools/kaggle/` (untracked, the student's local files) | A portability and smoke-test probe for running the project on Kaggle's machines | **Not benchmarking** |

**Partial external reference points that already exist** (none is a benchmark):
- **E3a:** the auction is compared with SciPy's `linear_sum_assignment` for the assignment subproblem.
- **AC-2:** A\* is checked against BFS optimality on 1 000 random grids. This is a correctness oracle.
- **MAPPO and IPPO** are published algorithms (`04` §7), implemented in this project. Our implementation was never compared with published results.

## 4. Benchmarks considered (research of 2026-12-06)

The facts below are what the primary pages stated on 2026-12-06. Their bibliography is in §13.4.

| Candidate | What it evaluates | Format (as documented) | Fit with this project |
|---|---|---|---|
| **MovingAI MAPF benchmark** (Stern et al. 2019) | One-shot MAPF on static grid maps | 33 maps; 25 "random" and 25 "even" scenario files per map; `.scen` lines with bucket, map, width, height, start x/y, goal x/y, optimal length; up to 1 000 agents per file; Open Data Commons Attribution licence; intended use: add agents one at a time until a solver fails within a time or memory limit | **Partial.** `.map` is supported; `.scen` is not. `TaskSpec` requires pickup ≠ dropoff (`scenario/spec.py`), so a plain start→goal instance cannot be expressed without new code |
| **League of Robot Runners** (Chan et al. 2024; start kit, current edition) | Lifelong MAPF with task scheduling at large scale under a time limit per planning call | C++ with Python bindings; JSON problem file with map, agent and task files; actions forward, clockwise turn, counter-clockwise turn, wait (robots have a heading); planner called with a default period of 1 000 ms; the default planner is a guided-PIBT variant | **No.** Heading-based action model, a C++ execution harness, and team sizes far beyond our pure-Python stack (E6: up to N = 32) |
| **POGEMA** (Skrynnik et al. 2025) | Partially observable multi-agent pathfinding; compares learning, search-based and hybrid solvers | Python package; instance generator, predefined instances, benchmarking tool | **Partial at best.** Our policies use their own observations; an adapter or retraining would be needed; new dependency |
| **RWARE / EPyMARL** (Papoudakis et al. 2021) | Cooperative MARL on a warehouse fetch-and-deliver task | Python gym environment | **Poor.** It would compare MAPPO/IPPO implementations, not coordination architectures; retraining is costly on CPU |
| **CARIC** (Cao et al. 2026; IROS 2024 workshop challenge) | Heterogeneous multi-UAV inspection in 3-D | ROS/Gazebo simulation | **No** |

## 5. Options assessed

| | Option A: keep E1–E7, literature comparison, benchmarking as future work | Option B: bounded external benchmark (MovingAI subset, one external reference method) |
|---|---|---|
| Academic value | Positions the work in the MAPF literature without measured claims | One external anchor, for the static coordination layer only |
| Effort | Report text only | About 5–8 working days: `.scen` loader, goal-only mode, metrics, reference solver, protocol, runs, analysis |
| Reproducibility and fairness | No risk | Offline central solvers vs an online reactive system; out-of-distribution policies; a reimplemented reference needs separate validation |
| Risk | None to the closed, verified codebase | Changes to frozen, verified code; risk to the report deadline |

**Chosen:** Option A, extended with the literature comparison (§2).

## 6. The classical MAPF problem: formulation and assumptions

- **Formulation** (Stern et al. 2019, a unifying terminology for MAPF [O-abs]):
  - a graph, a set of agents, and a start and a goal vertex per agent;
  - discrete time; at each timestep an agent moves to an adjacent vertex or waits;
  - a solution is a set of paths without conflicts.
- **Conflicts:** the variant used by Li et al. (2021) counts a conflict when two agents occupy the same vertex, or traverse the same edge in opposite directions, at the same timestep (vertex and swapping conflicts). Agents stay at their targets after arriving [O].
- **Objectives:**
  - CBS and EECBS minimise the sum of costs (Li et al. 2021) [O];
  - Yu and LaValle (2013) study minimum total arrival time, makespan and total distance [O].
- **Hardness:** Yu and LaValle (2013, Theorem 13) prove that computing a minimum total arrival time, minimum makespan or minimum total distance solution is NP-complete [O]. This holds for:
  - pebble motion on graphs (PMG);
  - multi-robot path planning with parallel moves (MPP_p);
  - MPP_pr, which also allows synchronous rotations along fully occupied cycles.

  The time-optimal versions remain NP-hard even with only two groups of interchangeable robots (Theorem 7) [O].
  - [A] Our conflict model also permits rotations along cycles (`02` §3). The total arrival time corresponds to the sum of costs under the stay-at-target convention.
- **Environment assumptions:** Li et al. (2021) frame MAPF as finding conflict-free paths "in a known environment" [O]. The graph is static, and every moving entity is an agent under the planner's control. [A] There are no exogenous moving obstacles, no map changes and no task stream.
- **One-shot vs iterative:**
  - CBS, ECBS, EECBS and LaCAM solve **one-shot** instances: all goals are known up front, and the problem ends when every agent is at its goal.
  - **Iterative** (lifelong) MAPF gives agents new goals over time. Multi-agent pickup and delivery (MAPD) is a typical example (Okumura et al. 2019) [O]. PIBT was designed for this setting.

## 7. The methods

### 7.1 CBS: Conflict-Based Search (Sharon et al. 2012; 2015)

- **Designed for:** optimal one-shot MAPF (sum of costs).
- **Mechanism:** two-level search (as described by Li et al. 2021 [S]).
  - The *high level* runs best-first search on a binary *constraint tree*. Each node holds constraints and one path per agent; the root holds every agent's shortest path.
  - On a conflict, the node is split. Each child adds a constraint for one of the two agents, whose path is replanned by the *low level*, a single-agent A\*.
- **Optimality:** the original abstract states that CBS maintains optimality [O-abs].
- **Completeness:** Li et al. (2021) state that CBS is complete because it eventually explores both ways of resolving each conflict [S]. The original theorems could not be read (§13.3). Behaviour on unsolvable instances is **not established by the sources read**.
- **Conflicts:** resolved in the plan, before execution.
- **Priorities:** none. All agents count equally in the objective [A, from the objective's definition].
- **Environment:** a known static graph [O, Li et al. framing].
- **One-shot vs lifelong:** one-shot.
- **Task allocation:** none; goals are given.
- **Complexity:** optimal MAPF is NP-complete (§6). The sources read give **no closed-form runtime bound** for CBS, and this note states none.
- **Strengths and limitations** [A]: optimal plans with a simple decomposition into single-agent searches. Effort grows with the conflicts that must be resolved, so dense, highly coupled instances are its hard cases. It assumes complete, static knowledge of the world.

### 7.2 ECBS: Enhanced CBS (Barer et al. 2014)

- **Designed for:** bounded-suboptimal one-shot MAPF.
- **Guarantee:** the original abstract states that the paper's bounded-suboptimal CBS variants return a solution guaranteed to be within a constant factor of the optimal cost [O-abs].
- **Mechanism:** ECBS uses *focal search* with the same suboptimality factor w at both the high and the low level, so the sum of costs is at most w times the optimum (as described by Li et al. 2021) [S]. The original full text could not be read (§13.3).
- **Conflicts, priorities, environment, allocation:** as for CBS.
- **Complexity:** no bound is stated in the sources read.

### 7.3 EECBS: Explicit Estimation CBS (Li, Ruml and Koenig 2021)

- **Designed for:** bounded-suboptimal one-shot MAPF that scales further than ECBS.
- **Mechanism** [O]:
  - the high level uses *explicit estimation search* (EES) to choose the next node, with inadmissible cost estimates learned online;
  - the low level keeps ECBS's focal search;
  - ECBS and EECBS differ from CBS only in their node-selection rules.
- **Guarantee** [O]: a node is selected only if its cost is at most w times the current lower bound, which the paper states guarantees bounded suboptimality (solution cost ≤ w × optimal sum of costs).
  - **No completeness claim:** the EECBS full text contains no completeness theorem for EECBS or ECBS, so this note makes no completeness claim for either.
- **Conflicts:** vertex and swapping conflicts, stay-at-target [O].
- **Priorities, environment, allocation:** as for CBS.
- **Complexity:** no bound is stated.
- **Strengths and limitations** [A]: a tunable trade-off between solution quality and speed, but the same static, one-shot, centralised assumptions as CBS.

### 7.4 PIBT: Priority Inheritance with Backtracking (Okumura et al. 2019; 2022)

- **Designed for:** *iterative* MAPF. PIBT is "aimed at iterative use rather than one-shot use" [O]. The graph is simple and strongly connected (this includes all connected simple undirected graphs) [O].
- **Mechanism** [O]:
  - PIBT plans **one timestep at a time** and gives every agent a unique priority at each timestep.
  - The priority is p_i(t) = η_i(t) + ε_i. Here η_i is the number of timesteps since the agent last updated its goal (0 when the agent is free), and ε_i ∈ [0, 1) is unique to the agent.
  - *Priority inheritance* handles priority inversion: a lower-priority agent in the way inherits the higher priority and moves first.
  - *Backtracking* stops agents from getting stuck.
  - It can be fully decentralised, with communication within two hops.
- **Guarantee (reachability)** [O]: if every pair of adjacent nodes lies on a simple cycle C with |C| ≥ 3, all agents reach their destinations within diam(G)·|A| timesteps after the destinations are given (IJCAI 2019, Theorem 2).
  - The journal version and its arXiv abstract state the condition as "a simple cycle (e.g., biconnected)" [O]. [A] In a simple graph every simple cycle has length ≥ 3, so the two wordings coincide.
  - PIBT neither ensures nor requires that all agents are on their goals at the same time [O].
  - The journal version states that PIBT is **neither complete nor optimal for (one-shot) MAPF** [O].
- **Pickup and delivery** [O]: under the same cycle condition, PIBT with a simple allocation process solves MAPD (IJCAI 2019, Theorem 4). In that process each free agent moves to the nearest pickup location of a non-assigned task and is assigned the task if it reaches the pickup and the task remains.
- **Complexity** [O]: O(|A|·Δ(G)·F) per timestep (IJCAI 2019, Proposition 3).
  - Δ(G) is the maximum degree; F is the maximum time to compute the most valuable next node.
  - The journal version restates the per-timestep cost with a different expression; this note cites only the verified conference proposition.
- **Conflicts:** avoided within each step's joint move.
- **Priorities:** agent-level and based on time, used to resolve contention. Task urgency is not part of the method.
- **Environment:** a static graph.
- **Strengths and limitations** [A]: very cheap per step, decentralisable, and naturally lifelong, with a reachability guarantee. However:
  - the guarantee needs the cycle condition; **edges in dead-end corridors lie on no cycle, and perfect mazes are trees**, which is relevant to our E1-maze and E7-maze maps;
  - solution quality is not optimised.

### 7.5 LaCAM and LaCAM\* (Okumura 2023a; 2023b)

- **Designed for:** fast one-shot MAPF (LaCAM); LaCAM\* adds eventual optimality.
- **Mechanism** [O]: two-level search.
  - The high level searches sequences of *configurations* (all agents' locations at one timestep).
  - The low level searches constraints on agents' locations, generated lazily.
  - In the experiments, successor configurations are generated by PIBT.
- **LaCAM guarantee** [O]: Theorem 1 (completeness): it returns a solution for solvable instances and otherwise reports that none exists.
  - LaCAM is a sub-optimal algorithm; the paper focuses on sub-optimal LaCAM [O].
  - The completeness proof bounds the number of high-level configurations by O(|V|^|A|) [O]. This is a search-space size, not a runtime bound.
- **LaCAM\* guarantee** [O]: an anytime version that eventually converges to optimal solutions, provided that solution costs are accumulated transition costs. Its Theorem 1 states that LaCAM\* is complete and optimal.
  - [A] A run stopped before its search finishes returns its best solution so far, which need not be optimal.
- **Conflicts:** resolved in the plan.
- **Priorities:** inside the PIBT successor generator.
- **Environment and allocation:** a static graph, with goals given.
- **Complexity:** no runtime bound beyond the NP-completeness of optimal MAPF.
- **Strengths and limitations** [A]: completeness (and with LaCAM\*, eventual optimality) at large scale, but one-shot, centralised and static.

## 8. Detailed comparison table

The literature columns use [O], [O-abs] and [S] statements (§7). The project column uses [D] and [M]. **No cell is a measured comparison between the methods.**

| Dimension | CBS | ECBS / EECBS | PIBT | LaCAM / LaCAM\* | This project |
|---|---|---|---|---|---|
| Problem | One-shot MAPF | One-shot MAPF | Iterative MAPF (incl. MAPD) | One-shot MAPF | Online pickup and delivery with task arrivals, priorities, moving obstacles and map events |
| Central mechanism | Constraint tree over single-agent A\* | CBS with focal search (ECBS) or EES (EECBS) | One-step, priority inheritance and backtracking | Search over configurations, lazy constraints, PIBT successors | Auction allocation → single-agent A\*/RRT\* reference paths on a snapshot → per-step controller proposals → arbiter |
| Completeness | Complete [S] | Not established by the sources read | Not complete for one-shot MAPF [O]; reachability under the cycle condition [O] | Complete [O] (both) | **Not claimed** for completion, progress or deadlock freedom (G15, G20, G37) [D] |
| Optimality | Optimal, sum of costs [O-abs] | Within a factor w of optimal [O-abs]/[O] | Not optimal [O] | LaCAM sub-optimal; LaCAM\* eventually optimal under accumulated transition costs [O] | A\* path optimal per robot on the snapshot (G4); no joint optimality [D] |
| Conflicts | Resolved in the plan | Resolved in the plan | Avoided in each step's joint move | Resolved in the plan | Proposed conflicts cancelled by the arbiter; **no physical collision (G1)** [D]; 0 physical collisions in E5's 9 750 episodes [M] |
| Priorities | None | None | Agent-level, time-based, for contention | Via PIBT | Task-level weighted priority with aging (α) and hysteresis (h) in allocation; effective priority in the baseline's right-of-way [D] |
| Environment | Known, static | Known, static | Static | Static | Moving obstacles (random walk, patrol), map events, replanning triggers T1–T8 [D] |
| One-shot or lifelong | One-shot | One-shot | Iterative | One-shot | Continuous, with task arrivals (Bernoulli, Poisson) [D] |
| Task allocation | None | None | Nearest-pickup rule for MAPD (Theorem 4) [O] | None | Bertsekas ε-scaling auction (G10) and the sequential auction (G17) [D] |
| Complexity (from sources) | Optimal MAPF NP-complete; no bound stated | No bound stated | O(\|A\|·Δ(G)·F) per timestep [O] | Configurations O(\|V\|^\|A\|) (search space) [O] | A\* O(V log V) per query; auction O(k³ log(kC)); arbitration O(N + K) expected per step (`04` §9) [D] |
| Learning | None | None | None | None | MADQL, MAPPO, IPPO with action masks (G45); cooperation is empirical (G16) [D] |

## 9. Our system against these methods, component by component

| Our component | Implementation and guarantees [D] | Closest MAPF counterpart | Key difference [A] |
|---|---|---|---|
| Task allocation | Bertsekas forward auction with ε-scaling: a maximum-cardinality matching, optimal for integer benefits (G10); re-auctions on events; the sequential auction for comparison (G17). E3a: optimal in 280/280 [M] | None in one-shot MAPF; PIBT's nearest-pickup rule for MAPD | Allocation is a joint optimisation of priority against travel cost, not a greedy rule. Classical MAPF assumes the goals are given |
| Priority handling | Benefit κ·w̃_j − c_ij + h·[current task], with aging w̃_j = w(π_j)(1 + α·a_j) (`02` §4, §8); properties P1–P3 guaranteed; starvation freedom not claimed (G13). E3b measured κ, α and h effects [M] | PIBT's time-based agent priorities | Our priority expresses **task urgency** and is traded against travel cost. PIBT's priority orders **agents in contention**, so that every agent eventually reaches its goal |
| Path planning | A\*: κ-optimal and valid on the query snapshot (G4). RRT\*: asymptotic optimality, finite-budget success and O(n log n) not claimed (G7–G9). Both are spatial; there is no time dimension | CBS's low-level A\* | Our planners ignore other robots' future positions. They plan reference paths that the controllers may leave (G15) |
| Replanning | Path monitor with triggers T1–T8, deadlock resolver (G22 conditional), endpoint recovery (G25 guaranteed, G26 not claimed) | None (static problem) | Replanning reacts to moving obstacles, map events and blockages that MAPF does not model |
| Execution controllers | Right-of-way baseline (conflict-free under conditions, G19; not deadlock-free, G20); reference follower (diagnostic) | PIBT (one-step, priority-based) | The baseline resolves contests by effective priority, without inheritance or backtracking, so PIBT's reachability guarantee does not transfer |
| Learned controllers | MADQL (parameter-shared Double DQN), MAPPO (centralised critic), IPPO; masked actions (G45); cooperation not guaranteed (G16). E5: pooled completion 0.655–0.990 without the supervisor, 0.997–0.999 with R+S+D [M] | None | A learned, decentralised policy for movement decisions, evaluated empirically |
| Safety | The arbiter cancels every conflicting move (vertex, swap, robot–obstacle), so **no physical collision is possible (G1)**; an optional predictive shield | Conflict-free plans by construction | Safety is enforced at execution time, not by planning; it does not imply progress |
| Dynamic environment | Moving obstacles that are not controlled, map events, task arrivals (`02` §2, §4) | None | Outside the classical MAPF problem definition |

## 10. Synthesis

### 10.1 Where our system differs from classical MAPF methods [A]

1. **Problem scope.** Classical MAPF finds conflict-free paths for given goals on a known static graph. Our system also decides who serves which task (allocation with priorities), and it operates in a world that changes on its own.
2. **Planning vs execution-time coordination.** CBS, ECBS, EECBS and LaCAM coordinate by *planning* joint, conflict-free paths. Our system plans each robot independently in space and coordinates at *execution time*: rule-based or learned proposals plus an arbiter.
3. **Kind of guarantee.** The literature methods carry plan-level guarantees under their assumptions: optimality, bounded suboptimality, completeness, reachability. Our system guarantees collision freedom (G1) and component-level properties (G4, G10). Completion, progress and deadlock freedom are not claimed, and are measured instead (E5–E7).
4. **Priority.** PIBT's priority serves fairness in contention among agents; ours serves task urgency in allocation.
5. **Learning.** None of the classical methods learns. Our learned controllers are an empirical component, with their own negative result (MADQL without the supervisor).

### 10.2 Why these methods are not drop-in replacements

1. **Different inputs:** a static graph with start–goal pairs, against a scenario with tasks, arrivals, priorities, obstacles and map events.
2. **Different outputs:** a complete joint plan (CBS, ECBS, EECBS, LaCAM) or a joint move per step (PIBT), against an executed simulation with allocation, replanning and arbitration.
3. **Different objectives:** sum of costs and makespan, against completion, weighted flow time and conflicts (`02` §9).
4. **Broken assumptions:** exogenous moving obstacles and map events invalidate a precomputed joint plan. Using a MAPF solver inside our loop would need a replanning wrapper and an interface to allocation, which would be a **new system design**, not the method as published.
5. **No shared instances or metrics:** no instance has been run by both, so any ranking would be unfounded.

### 10.3 What a fair experimental comparison would require (future work)

A separately defined and controlled MAPF study, with its own experiment name and E1–E7 left untouched:
1. **A pre-registered protocol:** a research question; standard instances (for example a subset of the MovingAI MAPF maps and scenario files); agent counts; a step limit; metrics (success, sum of costs, makespan, time per step).
2. **A goal-only mode** in the scenario model, plus a `.scen` loader, with tests.
3. **Reference solvers:** either the authors' implementations or our own reimplementations validated against published results. Hardware, language and time budgets would have to be stated.
4. **Explicitly stated differences:** offline central planning against online reactive execution; learned policies outside their training distribution.
5. **Reporting limited to the static coordination layer**, with no extrapolation to the dynamic system.

## 11. Draft subsection for the final report

*Related work: classical multi-agent path finding.* Multi-agent path finding (MAPF) asks for conflict-free paths that bring every agent from its start to its goal on a graph. Time is discrete, and agents move or wait at each step (Stern et al., 2019). Optimal MAPF is computationally hard: computing a solution with minimum total arrival time, minimum makespan or minimum total distance is NP-complete, including the variant that allows synchronous rotations (Yu & LaValle, 2013).

Conflict-Based Search (CBS) solves MAPF optimally for the sum of costs. It runs a high-level search over a tree of constraints and replans single agents with A\* (Sharon et al., 2012, 2015). Its bounded-suboptimal variants trade solution quality for speed (Barer et al., 2014): ECBS uses focal search, and EECBS uses explicit estimation search at the high level. EECBS guarantees a solution cost within a user-chosen factor w of the optimum (Li et al., 2021). Priority Inheritance with Backtracking (PIBT) plans one timestep at a time for iterative MAPF. It uses time-based agent priorities with priority inheritance and backtracking, and it guarantees that every agent reaches its goal in finite time when every pair of adjacent nodes lies on a simple cycle. PIBT is aimed at iterative use and is not complete for one-shot MAPF (Okumura et al., 2019, 2022). LaCAM searches over joint configurations with lazily generated constraints and PIBT-generated successors, and it is complete. Its anytime extension LaCAM\* eventually converges to optimal solutions (Okumura, 2023a, 2023b).

These methods address a related but different problem from ours. They assume a known, static environment in which every moving entity is a controlled agent, and goals that are given rather than allocated. Our system allocates prioritised tasks by auction, plans each robot's reference path independently with A\* or RRT\*, and coordinates at execution time: rule-based or learned controllers propose moves, and an arbiter cancels every conflicting move. This guarantees that no physical collision occurs, but not task completion. Our system also handles moving obstacles, map changes and task arrivals, which lie outside the classical MAPF model. Table X summarises these differences.

**We did not run any of these algorithms**, and our experiments (E1–E7) contain no instance shared with them. We therefore make no claim that our system performs better or worse than they do. A controlled comparison would require a separately defined MAPF setup on standard benchmark instances, such as the MovingAI MAPF benchmark (Stern et al., 2019). We leave it to future work.

*(Table X = §8 of this note. Citation style to be harmonised with the report template.)*

## 12. Rules for the report

- Present §6–§11 as **literature-based analysis**, cited. Report **no performance numbers** for CBS, ECBS, EECBS, PIBT or LaCAM, and do not imply that this project tested them.
- **Do not claim** that our system outperforms or underperforms any of these methods.
- Keep three kinds of statement apart:
  - literature properties ([O], [O-abs], [S]);
  - our guarantees ([D], `02` §12);
  - our measured results ([M], E1–E7).
- Attribute with care:
  - CBS completeness to Li et al. (2021), as a restatement;
  - CBS optimality to the CBS abstract;
  - ECBS's focal search and factor w to Li et al. (2021);
  - do not call EECBS complete;
  - give PIBT's condition with its qualification and its iterative scope.
- State plainly that **external experimental benchmarking was not performed** and is future work.

## 13. Bibliography and verification record (2026-12-06)

Verification routes: Crossref REST API records, OpenAlex, the IJCAI proceedings pages, arXiv abstract pages and full texts (arXiv HTML or ar5iv), an author-hosted PDF (Yu–LaValle), and the cited papers' own reference lists. The AAAI OJS site and ScienceDirect blocked automated access, so publisher full texts from those hosts were **not** read.

### 13.1 MAPF literature

| Key | Reference | Metadata verified via | Properties used, and their source |
|---|---|---|---|
| Barer et al. 2014 | Barer, M., Sharon, G., Stern, R., & Felner, A. (2014). Suboptimal variants of the conflict-based search algorithm for the multi-agent pathfinding problem. *Proceedings of the International Symposium on Combinatorial Search (SoCS)*, 5(1), 19–27. https://doi.org/10.1609/socs.v5i1.18315 | Crossref; Semantic Scholar; OpenAlex | Constant-factor bound [O-abs]. The name ECBS, focal search at both levels and factor w come from Li et al. 2021 [S]. A duplicate IOS Press record (DOI 10.3233/978-1-61499-419-0-961) exists; cite the SoCS DOI |
| Li et al. 2021 | Li, J., Ruml, W., & Koenig, S. (2021). EECBS: A bounded-suboptimal search for multi-agent path finding. *Proceedings of the AAAI Conference on Artificial Intelligence*, 35(14), 12353–12362. https://doi.org/10.1609/aaai.v35i14.17466 (arXiv:2010.01367) | Crossref; arXiv; full text (ar5iv) | EES high level, focal-search low level, w-bound, conflict definitions [O]; no completeness claim |
| Okumura 2023a | Okumura, K. (2023). LaCAM: Search-based algorithm for quick multi-agent pathfinding. *Proceedings of the AAAI Conference on Artificial Intelligence*, 37(10), 11655–11662. https://doi.org/10.1609/aaai.v37i10.26377 (arXiv:2211.13432) | Crossref; arXiv; arXiv full text (v1) | Completeness (Theorem 1), sub-optimality, configuration bound [O] (arXiv text; the AAAI text itself was not read) |
| Okumura 2023b | Okumura, K. (2023). Improving LaCAM for scalable eventually optimal multi-agent pathfinding. In *Proceedings of the Thirty-Second International Joint Conference on Artificial Intelligence (IJCAI-23)* (pp. 243–251). https://doi.org/10.24963/ijcai.2023/28 (arXiv:2305.03632) | IJCAI proceedings page; OpenAlex; arXiv | Eventual optimality under accumulated transition costs; "complete and optimal" (Theorem 1) [O] |
| Okumura et al. 2019 | Okumura, K., Machida, M., Défago, X., & Tamura, Y. (2019). Priority inheritance with backtracking for iterative multi-agent path finding. In *Proceedings of the Twenty-Eighth International Joint Conference on Artificial Intelligence (IJCAI-19)* (pp. 535–542). https://doi.org/10.24963/ijcai.2019/76 | IJCAI proceedings page and full text; Crossref | Mechanism, priority rule, Theorem 2, Theorem 4 (MAPD), Proposition 3, iterative scope [O] |
| Okumura et al. 2022 | Okumura, K., Machida, M., Défago, X., & Tamura, Y. (2022). Priority inheritance with backtracking for iterative multi-agent path finding. *Artificial Intelligence*, 310, 103752. https://doi.org/10.1016/j.artint.2022.103752 (arXiv:1901.11282) | Crossref; OpenAlex; arXiv v5 full text | "Simple cycle (e.g., biconnected)"; not complete or optimal for MAPF [O] (arXiv v5; the Elsevier text was not read) |
| Sharon et al. 2012 | Sharon, G., Stern, R., Felner, A., & Sturtevant, N. (2012). Conflict-based search for optimal multi-agent path finding. *Proceedings of the AAAI Conference on Artificial Intelligence*, 26(1), 563–569. https://doi.org/10.1609/aaai.v26i1.8140 | Crossref | Same abstract as the journal version: optimality [O-abs] |
| Sharon et al. 2015 | Sharon, G., Stern, R., Felner, A., & Sturtevant, N. R. (2015). Conflict-based search for optimal multi-agent pathfinding. *Artificial Intelligence*, 219, 40–66. https://doi.org/10.1016/j.artint.2014.11.006 | Crossref; OpenAlex | Optimality [O-abs]; completeness [S] (Li et al. 2021). Semantic Scholar lists the year as 2012, conflicting with the journal record; use 2015 |
| Stern et al. 2019 | Stern, R., Sturtevant, N. R., Felner, A., Koenig, S., Ma, H., Walker, T. T., Li, J., Atzmon, D., Cohen, L., Kumar, T. K. S., Boyarski, E., & Barták, R. (2019). Multi-agent pathfinding: Definitions, variants, and benchmarks. *Proceedings of the International Symposium on Combinatorial Search (SoCS)*, 10(1), 151–158. https://doi.org/10.1609/socs.v10i1.18510 (arXiv:1906.08291) | Crossref; arXiv; the paper's title block (ar5iv) | Terminology and objectives [O]. The author order follows the paper's title block (Crossref swaps the last two). Crossref's "issued" date reads 2021; the symposium is 2019 |
| Yu & LaValle 2013 | Yu, J., & LaValle, S. M. (2013). Structure and intractability of optimal multi-robot path planning on graphs. *Proceedings of the AAAI Conference on Artificial Intelligence*, 27(1), 1443–1449. https://doi.org/10.1609/aaai.v27i1.8541 | Crossref; OpenAlex; author-hosted PDF (msl.cs.uiuc.edu) | Theorem 13 (NP-completeness of all three objectives for PMG, MPP_p, MPP_pr), Theorem 7 [O], from the author-hosted copy. arXiv:1204.3830 is a **different** paper; do not cite it for this |

### 13.2 References for our own components (cited in §8–§9)

| Reference | Metadata verified via |
|---|---|
| Bertsekas, D. P. (1988). The auction algorithm: A distributed relaxation method for the assignment problem. *Annals of Operations Research*, 14(1), 105–123. https://doi.org/10.1007/BF02186476 | Crossref |
| Schroeder de Witt, C., Gupta, T., Makoviichuk, D., Makoviychuk, V., Torr, P. H. S., Sun, M., & Whiteson, S. (2020). Is independent learning all you need in the StarCraft multi-agent challenge? arXiv:2011.09533 | arXiv (preprint; no venue listed) |
| Hart, P., Nilsson, N., & Raphael, B. (1968). A formal basis for the heuristic determination of minimum cost paths. *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 100–107. https://doi.org/10.1109/TSSC.1968.300136 | Crossref (Crossref gives the given names Peter, Nils and Bertram, without middle initials) |
| Karaman, S., & Frazzoli, E. (2011). Sampling-based algorithms for optimal motion planning. *The International Journal of Robotics Research*, 30(7), 846–894. https://doi.org/10.1177/0278364911406761 | Crossref |
| Mnih, V., Kavukcuoglu, K., Silver, D., et al. (2015). Human-level control through deep reinforcement learning. *Nature*, 518(7540), 529–533. https://doi.org/10.1038/nature14236 | OpenAlex (Crossref rate-limited) |
| Schulman, J., Wolski, F., Dhariwal, P., Radford, A., & Klimov, O. (2017). Proximal policy optimization algorithms. arXiv:1707.06347 | arXiv (preprint) |
| van Hasselt, H., Guez, A., & Silver, D. (2016). Deep reinforcement learning with double Q-learning. *Proceedings of the AAAI Conference on Artificial Intelligence*, 30(1), 2094–2100. https://doi.org/10.1609/aaai.v30i1.10295 | OpenAlex (Crossref rate-limited) |
| Yu, C., Velu, A., Vinitsky, E., Gao, J., Wang, Y., Bayen, A., & Wu, Y. (2022). The surprising effectiveness of PPO in cooperative multi-agent games. In *Advances in Neural Information Processing Systems 35* (Datasets and Benchmarks Track) (pp. 24611–24624). (arXiv:2103.01955) | arXiv ("accepted by NeurIPS 2022 Datasets and Benchmarks"); OpenAlex (pages; DOI 10.52202/068431-1787, landing page not read). The arXiv title has a comma: "Cooperative, Multi-Agent Games" |

The other references in `04` (GAE; Tampuu et al.; Gupta et al.; Foerster et al.; Bertsekas & Eckstein) were **not** re-verified here.

### 13.3 Remaining source limitations

1. **CBS** (Sharon et al. 2012, 2015): the full text was not accessible (ScienceDirect and AAAI OJS blocked; no open copy found). Optimality rests on the original abstract. Completeness and the two-level mechanism rest on Li et al. (2021). The paper's theorem wording and its treatment of unsolvable instances are unverified.
2. **ECBS** (Barer et al. 2014): the full text was not accessible. The focal-search mechanism and factor w rest on Li et al. (2021).
3. **PIBT journal** (2022): the Elsevier text was not read; arXiv v5 was used. Its per-timestep complexity expression differs from the conference version and was not used.
4. **LaCAM** (2023a): the AAAI text was not read; arXiv v1 was used.
5. **MAPPO**: the NeurIPS proceedings page and DOI landing page were not read; pages come from OpenAlex.
6. **Mnih et al. 2015 and van Hasselt et al. 2016:** OpenAlex only.

**Strongest verifiable alternatives used:** Li et al. (2021, full text read) for CBS and ECBS; the arXiv full texts for the PIBT journal and LaCAM; the author-hosted PDF for Yu–LaValle.

### 13.4 Benchmark sources (§4; for the future-work discussion)

| Reference | Verified via |
|---|---|
| Cao, M., Nguyen, T.-M., Yuan, S., et al. (2026). Cooperative aerial robot inspection challenge: A benchmark for heterogeneous multi-uncrewed-aerial-vehicle planning and lessons learned. *IEEE Robotics & Automation Magazine*, 33(2), 125–136. https://doi.org/10.1109/MRA.2025.3584341 (arXiv:2501.06566, titled "…Heterogeneous Multi-UAV Planning…") | Crossref; arXiv (15 authors) |
| Chan, S.-H., Chen, Z., Guo, T., Zhang, H., Zhang, Y., Harabor, D., Koenig, S., Wu, C., & Yu, J. (2024). The League of Robot Runners: Competition goals, designs, and implementation. ICAPS 2024 System's Demonstration Track | Author's publication page; **no DOI found** (Crossref has no record) |
| League of Robot Runners Start-Kit. https://github.com/MAPF-Competition/Start-Kit | Repository documentation (`Input_Output_Format.md`, `Prepare_Your_Submission.md`) |
| Moving AI Lab. MAPF benchmarks. https://movingai.com/benchmarks/mapf.html (formats: https://movingai.com/benchmarks/formats.html) | Pages read |
| Papoudakis, G., Christianos, F., Schäfer, L., & Albrecht, S. V. (2021). Benchmarking multi-agent deep reinforcement learning algorithms in cooperative tasks. NeurIPS 2021 Datasets and Benchmarks Track (arXiv:2006.07869) | arXiv; NeurIPS Datasets and Benchmarks proceedings page |
| Skrynnik, A., Andreychuk, A., Borzilov, A., Chernyavskiy, A., Yakovlev, K., & Panov, A. (2025). POGEMA: A benchmark platform for cooperative multi-agent pathfinding. ICLR 2025 (arXiv:2407.14931) | arXiv; ICLR proceedings page |
| Sturtevant, N. R. (2012). Benchmarks for grid-based pathfinding. *IEEE Transactions on Computational Intelligence and AI in Games*, 4(2), 144–148. https://doi.org/10.1109/TCIAIG.2012.2197681 | Crossref |
| Yukhnevich, E., & Andreychuk, A. (2026). Enhancing PIBT via multi-action operations. *Proceedings of the AAAI Conference on Artificial Intelligence*, 40(35), 29865–29873. https://doi.org/10.1609/aaai.v40i35.40233 (arXiv:2511.09193) | Crossref; OpenAlex; arXiv |

## 14. What this note does not do

- It runs, downloads or implements nothing. No code, test, algorithm, dataset, model, experiment or result was changed.
- It reports no measured result for any external algorithm and makes no ranking claim.
- It does not reopen the decision of §2.
