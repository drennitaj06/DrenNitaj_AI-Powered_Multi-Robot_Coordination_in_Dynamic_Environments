# 02 — Mathematical Model

| Field | Value |
|---|---|
| Document role | **Source of truth for formal definitions**: notation, state, dynamics, conflicts, planning constraints, execution layers, objectives, RL formulation, assignment problem, metrics and the summary of guarantees (§12). Algorithms (`04-algorithms.md`) and code use these symbols. |
| Status | Revision 2 (Issue #1, after design review). Changes are listed in `verification-log.md` V-1. |

Notation conventions: sets are calligraphic or upper-case ($\mathcal{V}, R, J$); $\mathbb{1}[\cdot]$ is the indicator function; $\|\cdot\|_1$, $\|\cdot\|_2$, $\|\cdot\|_\infty$ are the Manhattan, Euclidean and Chebyshev norms. By convention $\min \varnothing = +\infty$.

Statements are labelled **[Req]** when they encode a project requirement and **[Asm]** when they encode a modelling assumption from `01-requirements.md` §7. Claims of mathematical properties are labelled **Guaranteed**, **Conditional** (holds under stated assumptions) or **Not claimed / empirical**. §12 collects them.

---

## 1. Time and space

**Time.** Discrete, synchronous steps $t \in \{0, 1, \dots, T_{\max}\}$. [Asm A-1]

**Grid.** A rectangular grid of $W \times H$ unit cells

$$
\mathcal{C} = \{(x, y) \in \mathbb{Z}^2 : 0 \le x < W,\; 0 \le y < H\}.
$$

Cell $(x,y)$ covers the closed-open square $[x, x+1) \times [y, y+1) \subset \mathbb{R}^2$; its centre is $(x+\tfrac12, y+\tfrac12)$. This embedding lets the continuous planner RRT\* and the discrete planner A\* work on the *same* map.

**Static obstacles.** $S(t) \subseteq \mathcal{C}$ is the set of blocked cells at time $t$. It is piecewise constant and changes only at **map events** $e = (t_e, c_e, b_e)$ with $b_e \in \{\text{block}, \text{unblock}\}$. [Req FR-ENV-3]
- A *block* event on a cell that is currently occupied by a robot or a dynamic obstacle is deferred until the cell is vacated, so a wall never appears on top of an agent.
- Map events are applied at the start of a step, before observations and action masks are computed (`03-architecture.md` §2). A masked controller therefore never chooses a move into a static obstacle.

**Free-space graph.** At time $t$, the free cells $\mathcal{V}(t) = \mathcal{C} \setminus S(t)$ form the undirected graph $G(t) = (\mathcal{V}(t), \mathcal{E}(t))$ with 4-neighbourhood edges

$$
\mathcal{E}(t) = \big\{\{u, v\} \subseteq \mathcal{V}(t) : \|u - v\|_1 = 1\big\}, \qquad |\mathcal{E}(t)| \le 2WH.
$$

So $|\mathcal{V}| = O(WH)$ and $|\mathcal{E}| = O(WH)$. Every graph algorithm here has $|E| = \Theta(|V|)$.

**Static shortest-path distance.** $D_t(u, v)$ is the number of edges on a shortest $u$–$v$ path in $G(t)$, or $+\infty$ if $v$ is unreachable. For a fixed target $v$, all values $D_t(\cdot, v)$ are computed by one breadth-first search (a *distance field*) in $O(WH)$.

**Capped distance.** $\bar D_t(u,v) = \min\big(D_t(u,v),\, D_{\text{cap}}\big)$ with $D_{\text{cap}} = WH$. Every finite distance is $< WH$, so the cap only replaces $+\infty$. It keeps potentials and features bounded (§7).

---

## 2. Dynamic obstacles

A finite set $K$ of dynamic obstacles. Obstacle $k$ has position $z_k(t) \in \mathcal{C}$ and a motion model $m_k$ that proposes a desired next cell $\tilde z_k(t+1)$:

| Model | Proposal |
|---|---|
| Random walk | $\tilde z_k(t+1) = z_k(t) + \delta$, with $\delta$ uniform over $\{(0,0), (\pm1,0), (0,\pm1)\}$ |
| Patrol | Next cell on a shortest path towards the current waypoint $w_{k,\ell}$; cycle $\ell \leftarrow \ell+1 \bmod L_k$ on arrival |
| Bounce | Keep the current direction $\delta_k$; reverse $\delta_k$ when the next cell is blocked |
| Data-driven (Issue #7, conditional) | Correlated random walk with parameters estimated from trajectory data |

**Obstacle move rule** [Asm A-5]. The proposal is accepted only if it is in bounds, not occupied at time $t$ by a static obstacle, a robot or another dynamic obstacle, and not already claimed by an earlier obstacle (lower index) in the same step. Otherwise $z_k(t+1) = z_k(t)$. Obstacles are processed in a fixed index order, so the outcome is deterministic. All randomness comes from the obstacle's own seeded generator. Obstacle moves at step $t$ do **not** depend on the robots' actions at step $t$, only on positions at time $t$. This makes counterfactual conflict evaluation (§9.2) well-defined.

**Velocity and prediction.** $v_k(t) = z_k(t) - z_k(t-1)$. The one-step constant-velocity prediction is $\hat z_k(t+1) = z_k(t) + v_k(t)$, kept only if it is a free in-bounds cell. It is a heuristic: obstacles may turn or stop.

---

## 3. Robots, actions, conflicts and arbitration

**Robots.** $R = \{1, \dots, N\}$. Robot $i$ has position $x_i(t) \in \mathcal{V}(t)$, a mode $\mu_i(t) \in \{\textsf{idle}, \textsf{to\_pickup}, \textsf{to\_dropoff}\}$, an assigned task $\tau_i(t) \in J \cup \{\varnothing\}$ and a goal cell

$$
g_i(t) = \begin{cases} p_{\tau_i} & \mu_i = \textsf{to\_pickup} \\ d_{\tau_i} & \mu_i = \textsf{to\_dropoff} \\ \varnothing & \mu_i = \textsf{idle}. \end{cases}
$$

**Actions.** $\mathcal{A} = \{\textsf{stay}, \textsf{up}, \textsf{down}, \textsf{left}, \textsf{right}\}$, with displacement $\Delta(a)$ (e.g. $\Delta(\textsf{up}) = (0,1)$).

**Execution layers.** An action passes through up to four layers before it changes the world. §5.5 gives the full specification of the mask, the shield and the arbiter; §3.1 specifies the supervisor.
1. **Action mask** $M_i(t) \subseteq \mathcal{A}$ (always on): removes actions whose target is out of bounds or in $S(t)$.
2. **Execution Supervisor** (optional, configuration `supervisor`, off by default; learned controllers only): may replace a chosen action by $\textsf{stay}$ or by the planner's filtered suggestion (§3.1).
3. **Safety shield** (optional, configuration `shield`): may replace a chosen action by $\textsf{stay}$ (§5.5).
4. **Arbiter** (always on, the simulator's physical layer): cancels every move involved in a conflict (below).

**Proposed positions.** For the joint proposal $a = (a_1,\dots,a_N)$ that reaches the arbiter, $\hat x_i = x_i(t) + \Delta(a_i)$.

**Conflict types** (defined on *proposals*; nothing has happened physically yet). For robots $i \ne j$ and obstacle $k$, with $z_k' = z_k(t+1)$:

| Conflict | Condition |
|---|---|
| Robot–robot **vertex** $\textsf{RRv}$ | $\hat x_i = \hat x_j$ (includes moving into a robot that stays, since then $\hat x_j = x_j(t)$) |
| Robot–robot **swap** $\textsf{RRs}$ | $\hat x_i = x_j(t) \wedge \hat x_j = x_i(t) \wedge \hat x_i \ne x_i(t)$ |
| Robot–obstacle **vertex** $\textsf{ROv}$ | $\hat x_i = z_k'$ and $a_i \ne \textsf{stay}$ |
| Robot–obstacle **swap** $\textsf{ROs}$ | $\hat x_i = z_k(t) \wedge z_k' = x_i(t)$ |
| Invalid proposal $\textsf{INV}$ | $\hat x_i \notin \mathcal{V}(t)$. Only possible for controllers that ignore the mask. |

A staying robot can never be in an $\textsf{ROv}$ or $\textsf{ROs}$ conflict, because obstacles never enter robot-occupied cells. Following moves (robot $j$ enters the cell robot $i$ leaves in the same step) and rotations along cycles of length ≥ 3 are **not** conflicts.

**Conflict event.** A conflict event is the tuple $e = (t, \text{type}, \{\text{entity}_1, \text{entity}_2\})$, with an unordered pair of robot or obstacle identifiers, or a single robot for $\textsf{INV}$. The set of events of a joint proposal $a$ at state $s_t$ is $\mathcal{K}(s_t, a)$. It is computed by a pure function `detect_conflicts`. The **at-fault** robots of an event are those with $a_i \ne \textsf{stay}$.

**Arbitration (resolution operator)** [Asm A-8]. Let $\mathcal{F} \subseteq R$ be the set of robots whose move is cancelled ("frozen"; they stay at $x_i(t)$). $\mathcal{F}_0$ = all robots involved in any event of $\mathcal{K}(s_t, a)$ (vertex, swap, obstacle or invalid). Then

$$
\mathcal{F}_{n+1} = \mathcal{F}_n \cup \Big\{ i \notin \mathcal{F}_n : \exists j \ne i,\; \hat x_i = \text{pos}_n(j) \Big\},
\quad
\text{pos}_n(j) = \begin{cases} x_j(t) & j \in \mathcal{F}_n \\ \hat x_j & \text{otherwise}, \end{cases}
$$

until a fixed point $\mathcal{F}^\*$ is reached (at most $N$ rounds). Then $x_i(t+1) = x_i(t)$ for $i \in \mathcal{F}^\*$, else $\hat x_i$. Robots in $\mathcal{F}^\* \setminus \mathcal{F}_0$ were frozen only by the cascade: they wanted the cell of a robot that was itself frozen, without a conflict of their own. Each is counted as a **blocked move**, not as a conflict.

**Physical collision.** A *physical collision* is a post-resolution state violating occupancy: two robots in one cell, a robot in an obstacle cell, or two robots that exchanged cells. **Guaranteed (Lemma 3.1):** the arbiter output contains no physical collision, for any joint proposal; proof in `04-algorithms.md` §1. The simulator therefore models every proposed conflict as *prevented by an emergency stop*. The physical-collision count is an invariant check that must equal 0; a non-zero value aborts the run as a simulator defect. The safety performance of a controller is measured by its **proposed conflicts** (§9), not by physical collisions.

### 3.1 Execution Supervisor (optional; Issue 6A)

*Added in Issue #8 Phase F to document the existing implementation `src/robocoord/control/supervisor.py` (Issue 6A Phase 3). Where the design note `docs/research/2026-11-21-issue-6a-phase3-execution-supervisor-design.md` and the code differ, this section follows the code; in particular, the design's anti-backtrack rule was replaced in the implementation by the recovery-cycle guard below.*

**Position in the step.** The supervisor maps the controller's joint proposal $a^{\text{pol}}$ to a supervised proposal $a^{\text{sup}}$. The engine (`sim/engine.py`, `apply_actions`) applies the layers in this order: action mask (inside the controller) → **supervisor** ($a^{\text{pol}} \to a^{\text{sup}}$) → shield ($a^{\text{sup}} \to a^{\text{arb}}$) → conflict detection and arbitration on $a^{\text{arb}}$ (above) → the physical-collision check (G1). Each optional layer is the identity when it is not configured. The deadlock resolver (`04` §5.5), which the label "D" refers to, is not part of the supervisor: it acts earlier in the step, in the coordinator, by changing goals; the supervisor only reads which robots are members of an active resolver detour.

**Configuration.**
- **Modes:** `off`, `full` (= R+S+O), or any `+`-joined subset of the mechanisms R, S and O (for example `R+S`). An unknown mode is a configuration error.
- **Default: off.** The engine installs a supervisor only if one is passed and its mode is not `off`; the evaluation task default is `supervisor = "off"`, and the CLI default is `--supervisor off`. (The class constructor's own default argument is `full`; no shipped configuration relies on it.)
- **Learned controllers only.** The evaluation refuses a supervisor for a rule-based controller (`ValueError`), and `--supervisor rsd` with a rule-based controller exits with status 2 (`tests/integration/test_supervisor_regression.py::test_supervisor_is_for_learned_controllers_only`, `tests/integration/test_cli_supervisor.py::test_invalid_rsd_combinations_exit_2`).
- **Forward configuration R+S+D** (Issue 6A closure, `docs/research/2026-11-23-issue-6a-closure.md`): mode `R+S` with the frozen Stage 3a parameters of the planner in use, together with the deadlock resolver. It is what `simulate --supervisor rsd`, `view --supervisor rsd` and the R+S+D arms of experiments E5, E6 and E7 run. The oscillation detector O is implemented and tested but not part of the forward configuration.

**Inputs and output.** Inputs: the controller's world view (robot positions, modes, tasks and goals; action masks $M_i(t)$; the planner's suggested actions; obstacle positions and velocities; the view extra $\bar D_i(t)$, the capped static distance from $x_i(t)$ to $g_i(t)$ of §1), the proposal $a^{\text{pol}}$ and the set of detour members. Output: $a^{\text{sup}}$ and one event per changed robot (time, robot, reason `recovery` or `R_loss`, the policy's action, the executed action). The events are written to the trace.

**Definitions.**
- **Leg** of robot $i$: the triple (task, mode, goal) while $i$ is not idle and has a goal. A robot is *eligible* in a step if it has a leg and $\bar D_i(t)$ is defined. Every leg change resets the robot's bookkeeping.
- **Progress:** a strict decrease of the best $\bar D_i$ seen in the current leg.
- **Filtered suggestion** $f_i$: the planner's suggested action, replaced by $\textsf{stay}$ if there is no suggestion or it is $\textsf{stay}$, if it is masked, or if its target cell holds a robot, holds an obstacle, or is a predicted obstacle cell within the sensing radius $r_s$ (the baseline controller's rules 1–4, `04` §5.3). Hence $f_i \in M_i(t)$.

**Mechanisms**, applied per step in this order (robots in increasing id):
1. **Recovery termination.** A running recovery ends, checked in this order: a kind-D recovery when the robot is no longer a detour member; a kind-S or kind-O recovery when the robot becomes a detour member; on $\Delta_{\text{prog}}$ cells of progress since the recovery started (kinds S and O, and not under the optional escalation); when the robot, after moving, stands on a cell it already occupied during this recovery (**recovery-cycle guard**); after $H$ steps; after $H_{\text{stay}}$ consecutive $\textsf{stay}$ actions. A leg change also ends it.
2. **S, stall breaker.** An eligible robot without a recovery and without progress in this step increments a stall counter, except on *excused* steps, which neither count nor reset it: $f_i = \textsf{stay}$, the robot lost an R contest in the previous step, or it is a detour member. When the counter reaches $W$, a kind-S recovery starts.
3. **O, oscillation detector** (if enabled; checked before S): if the robot has made no progress for at least $K_{\text{osc}}$ steps and its last $K_{\text{osc}}$ steps visit at most $c_{\text{osc}}$ distinct cells with at least $m_{\text{osc}}$ moves, a kind-O recovery starts at once.
4. **D-kind recovery** (requires S): a detour member whose policy declines a movable filtered suggestion for $W$ consecutive steps starts a kind-D recovery, which ends when its detour ends.
5. **Recovery action.** During a recovery of any kind the robot executes $f_i$ (possibly $\textsf{stay}$) instead of $a^{\text{pol}}_i$.
6. **R, right-of-way** on the joint proposal after S and O. A cell is *free* if no robot targets it by staying. For every free cell targeted by two or more moving robots, the mover with the highest key $(\ell_i \ge L_{\max},\ \tilde\pi_i,\ \ell_i,\ -i)$ keeps its move and the others are replaced by $\textsf{stay}$ (event `R_loss`). Here $\tilde\pi_i$ is the baseline's effective (aged) priority with rate $\alpha$ and $\ell_i$ the robot's number of consecutive R losses (reset to 0 in any step it does not lose). Moves into a cell whose occupant stays and head-on swaps are **not** changed: the arbiter cancels them anyway, and they stay in its conflict record. They are only counted.

**Why R needs one pass.** Each robot targets one cell, so the free-cell groups are disjoint. Replacing a mover by $\textsf{stay}$ only removes movers from groups, and the loser's own cell then holds a staying robot, so it is not free. No new free-cell contest can therefore arise, and a second application of R changes nothing (G31).

**Parameters** (`SupervisorParams`; the frozen values are pinned by `tests/unit/control/test_supervisor.py::test_stage3a_frozen_parameters_are_pinned`):

| Symbol | Field | Design default (class default; scripted tests) | Frozen, A\* | Frozen, RRT\* |
|---|---|---|---|---|
| $W$ | `stall_window` | 12 | **24** | **32** |
| $H$ | `hold` | 8 | 8 | 8 |
| $\Delta_{\text{prog}}$ | `progress_cells` | 2 | 2 | 2 |
| $H_{\text{stay}}$ | `stay_limit` | 3 | 3 | 3 |
| $K_{\text{osc}}$ | `osc_window` | 8 | **14** | 8 |
| $m_{\text{osc}}$ | `osc_moves` | 4 | **7** | 4 |
| $c_{\text{osc}}$ | `osc_cells` | 2 | **3** | **3** |
| $L_{\max}$ | `fairness_losses` | 3 | 3 | 3 |
| $\alpha$ | `alpha` (aging rate of $\tilde\pi$) | 0.01 | 0.01 | 0.01 |
| $r_s$ | `sensing_radius` | 3 | 3 | 3 |
| — | `escalate` / `repeat_window` | off / 4 | off / 4 | off / 4 |

The frozen values were calibrated on validation Block B only (`docs/research/2026-11-21-issue-6a-stage3a-calibration-freeze.md`) and are selected by planner (`frozen_params`). The optional escalation (a faster re-trigger for a robot that stalls again in the same leg) is off in every shipped configuration.

**Effect on metrics.** The engine's step outcome keeps the policy's proposal $a^{\text{pol}}$ as the controller's actions, and $\mathcal{K}^{\text{ctrl}}_t$ and plan adherence (§9.2–9.3) are computed from $a^{\text{pol}}$, so the policy's own conflicts stay visible. The per-step counters of requested actions (for example non-idle $\textsf{stay}$ requests) count $a^{\text{sup}}$, the actions passed on to the shield and the arbiter.

**What the supervisor does not provide.** It does not guarantee progress, task completion, deadlock freedom or starvation freedom (G37): R leaves swaps to the arbiter, a persisting swap needs the deadlock resolver (whose guarantee G22 is conditional), and a recovery can end without progress. Its measured effect is reported separately: Issue 6A Phase 6 on held-out validation Block V (`docs/research/2026-11-23-issue-6a-phase6-results.md`) and experiments E5 (family F, `results/final/e5/analysis/tables.md` §7) and E7. Its properties and their evidence are G28–G37 in §12.

---

## 4. Tasks and priorities

**Tasks.** $J$ is the (possibly growing) set of tasks. Task $j$ is the tuple

$$
j = (p_j, d_j, \pi_j, \rho_j), \quad p_j, d_j \in \mathcal{C},\; \pi_j \in \{1, \dots, P\},\; \rho_j \in \mathbb{N},
$$

with pickup cell $p_j$, drop-off cell $d_j$, priority level $\pi_j$ (larger = more urgent) and release time $\rho_j$. Status $\sigma_j(t) \in \{\textsf{unreleased}, \textsf{pending}, \textsf{assigned}, \textsf{picked}, \textsf{delivered}\}$. The completion time $C_j$ is the step at which $\sigma_j$ becomes $\textsf{delivered}$. The waiting age is $a_j(t) = t - \rho_j$ for released, not yet picked tasks.

**Availability.** A released, unpicked task is **available** at $t$ iff $D_t(p_j, d_j) < \infty$ and $p_j, d_j \notin S(t)$. Map events can make a task temporarily unavailable. Scenario validation rejects tasks unavailable on the initial map. *Dynamic* obstacles never make a task unavailable (§5.2).

**Arrival processes** [Req FR-ENV-4]: *scheduled* (release times in the scenario); *Bernoulli* (one arrival per step with probability $\lambda$, i.e. geometric inter-arrival times); *non-homogeneous Poisson* (per-step count $\sim \text{Poisson}(\lambda(t))$, with $\lambda(t)$ estimated from data in Issue #7).

**Priority weight.** $w(\pi) = 2^{\pi - 1}$ by default (configurable), so $w_{\min} = 1$ and $w_{\max} = 2^{P-1}$.

**Aging** [Req FR-TASK-4]. A task's *effective* weight grows linearly with waiting age:

$$
\tilde w_j(t) = w(\pi_j)\,\big(1 + \alpha\, a_j(t)\big), \qquad \alpha \ge 0.
$$

**Properties of the aging rule.** Here "outranks" compares only the priority terms $\tilde w$. Allocation also involves travel cost (§8).

- **P1 (Guaranteed): FIFO within a level.** If $\pi_j = \pi_l$ and $\rho_j \le \rho_l$, then $\tilde w_j(t) \ge \tilde w_l(t)$ for all $t$.
- **P2 (Guaranteed): outranking newly released tasks.** If $\alpha > 0$ and $a_j(t) \ge A^\* := (w_{\max}/w_{\min} - 1)/\alpha$, then $\tilde w_j(t) \ge w(\pi_l) = \tilde w_l(t)$ for every task $l$ with $\rho_l = t$, whatever its priority. *Proof:* $w(\pi_j)(1+\alpha a_j) \ge w_{\min}(1 + w_{\max}/w_{\min} - 1) = w_{\max} \ge w(\pi_l)$.
- **P3 (Guaranteed, a limitation): no permanent overtaking of higher levels.** If $\pi_j < \pi_l$ and both tasks remain pending, then $\tilde w_j(t)/\tilde w_l(t) \to w(\pi_j)/w(\pi_l) < 1$ as $t \to \infty$. Any advantage of an older low-priority task over a younger high-priority one is temporary. Exactly: with $\rho_l = \rho_j + \Delta$, task $j$ outranks $l$ iff $\alpha\, w(\pi_l)\,\Delta \ge \big(w(\pi_l) - w(\pi_j)\big)\big(1 + \alpha a_j(t)\big)$, and the right-hand side grows with $t$. Multiplicative aging lets higher levels gain weight faster in absolute terms.
- **Not claimed: starvation freedom.** The rule does not guarantee that every task is eventually allocated. (i) P3 shows that a persistent backlog of higher-priority tasks can keep outranking it. (ii) The travel-cost and hysteresis terms of §8 can make a task unattractive even when its priority term is high. (iii) Under overload (arrival rate above service capacity) no allocation rule can serve every task in finite time. (iv) A task can stay unavailable because of map events.

Aging is therefore a **starvation-mitigation** mechanism. Its effect is an empirical question: maximum and high-percentile waiting time per priority level, measured with and without aging in E3 (`05-testing-and-evaluation.md`). *Documented alternative, not adopted:* additive aging $w(\pi_j) + \alpha a_j$ gives a time-invariant overtaking guarantee (task $j$ outranks every task released at least $(w_{\max} - w_{\min})/\alpha$ steps after it). It still does not give starvation freedom, for reasons (ii)–(iv), and it changes the requested design.

---

## 5. Path planning model

### 5.1 Reference paths

A planner returns, for robot $i$ with goal $g_i$, a cell sequence $P_i = (c_0 = x_i, c_1, \dots, c_L = g_i)$ with $\|c_{\ell+1} - c_\ell\|_1 = 1$, or a failure status. Planning is **reactive and spatial**: each query is solved on a *snapshot* of the constraints at its query time. There is no time dimension and no reservation of cells over time. Other robots are not planner constraints; they are handled by the controller and the arbiter. Space-time planning (e.g. space-time A\*, cooperative A\*) is out of scope (`01-requirements.md` §11).

### 5.2 Dynamic constraint set (shared by A\* and RRT\*)

For a query by robot $i$ at time $t$, both planners use the **same** constraint sets, built by one shared function:

- Sensed obstacles: $Z_i(t) = \{z_k(t) : \|z_k(t) - x_i(t)\|_\infty \le r_s\}$. Their predictions are $\hat Z_i(t) = \{\hat z_k(t+1) : z_k(t) \in Z_i(t)\}$.
- **Hard dynamic block set:** $B_i(t) = \big(Z_i(t) \cup \hat Z_i(t)\big) \setminus \{x_i(t),\, g_i\}$. The robot's own cell and its **goal cell are never dynamically blocked**: an obstacle on a pickup or drop-off cell must not make a task unreachable *for the planner*. *(Corrected in the Project Issue #4 endpoint follow-up.)* This does **not** make the occupation transient: under the obstacle move rule (A-5) an obstacle whose next move is the waiting robot's cell never leaves (measured: 61 undelivered tasks in the Issue #4 system comparison). A persistent occupation is handled by endpoint recovery (§5.3, `04` §5.6).
- **Proximity set:** $Q_i(t) = \{v \in \mathcal{C} : \min_{z \in Z_i(t)} \|v - z\|_1 \le r_{\text{infl}}\}$. If $Z_i(t) = \varnothing$, the minimum is $+\infty$ and $Q_i(t) = \varnothing$. This includes the goal cell when it is near an obstacle.
- **Cost density** over the plane: $\omega_i(p) = 1 + \lambda_{\text{prox}} \cdot \mathbb{1}[\text{cell}(p) \in Q_i(t)]$, so $1 \le \omega_i \le 1 + \lambda_{\text{prox}}$.

**A\* problem.** Graph $G(t)$ with cells in $B_i(t)$ removed. Entering cell $v$ costs $\kappa_i(v) = \omega_i(v)$, the density value of that cell.

**RRT\* problem.** Free space $X_{\text{free}} = [0,W)\times[0,H) \setminus \bigcup_{c \in S(t) \cup B_i(t)} \text{square}(c)$. Path cost is the **weighted length** $\int_{\text{path}} \omega_i(p)\, ds$, which equals the Euclidean length when $Q_i = \varnothing$ or $\lambda_{\text{prox}} = 0$. The start is the centre of $x_i$ and the goal region is $\text{square}(g_i)$. A segment is collision-free iff every cell its **supercover** touches is free; at an exact lattice-corner crossing all touching cells must be free.

Both planners therefore minimise the same proximity-weighted travel density under identical hard constraints. They differ only in their path spaces: 4-connected lattice paths vs polylines. **Lemma 5.1 (Guaranteed):** under the supercover rule, two free cells are connected in continuous free space iff they are connected in the 4-connected grid graph of free cells. A segment that crosses between diagonal cells passes through a side cell or an exact corner, and an exact corner requires all touching cells free. Consequently grid BFS decides RRT\* feasibility exactly.

### 5.3 Planning procedure and goal-availability policy

Identical for both planners:

1. **Invalid query** (start or goal out of bounds): status `invalid_query`. A goal inside $S(t)$ can only arise from a map event, because scenario validation rejects such tasks. It is handled as statically unreachable (step 4).
2. **Stage 1, constrained.** Plan with $S(t) \cup B_i(t)$ and density $\omega_i$. If BFS on the constrained grid shows the goal is unreachable, skip to stage 2 without spending RRT\* iterations (Lemma 5.1).
3. **Stage 2, static fallback.** If stage 1 is infeasible because of dynamic blocking, plan with $S(t)$ only, keeping $\omega_i$. If that succeeds, the result is marked `degraded = true`. The robot follows it; the controller, shield and arbiter prevent entering occupied cells. The monitor retries a non-degraded plan every $T_{\text{cd}}$ steps.
4. **Statically unreachable goal** ($D_t(x_i, g_i) = \infty$, e.g. a map event blocked the corridor or the goal cell): status `unreachable`.
   - In mode to_pickup, the robot releases its task. The task returns to pending and is excluded from auctions while unavailable (§4), and a re-auction is triggered.
   - In mode to_dropoff (task already picked), the robot keeps the task, stays in place (suggested action $\textsf{stay}$), and retries after $T_{\text{cd}}$ steps. This time is counted as *blocked-goal time*.
5. **Budget exhaustion (RRT\* only):** the goal is reachable by Lemma 5.1, but no path was found within the iteration budget. Status `budget_exhausted`: the robot stays and retries after $T_{\text{cd}}$.

**Occupied goal cells.** When the goal is currently or predictedly occupied by a dynamic obstacle, the goal stays valid. The robot approaches and waits until the cell is free. Waiting is enforced by the shield (if on), by the controller's own choice, or by the arbiter.

**Endpoint recovery** (Project Issue #4 follow-up; on by default with an allocator, `04` §5.6). Waiting alone can last forever: an obstacle never enters the waiting robot's cell (A-5), and an idle robot never leaves an endpoint. Two rules change only the goal the monitor plans to (trigger T8); occupancy, arbitration and obstacle motion are unchanged:
1. *Retreat.* If robot $i$ has waited $W = T_{\text{stall}}$ consecutive steps adjacent to its task goal $g_i$ while the same occupant (an obstacle, or an idle robot) holds $g_i$, it moves to a free cell at distance ≥ 2 from the occupant and from its own cell. It holds there for at most $H = 2T_{\text{stall}}$ steps, or until $g_i$ is free, and then restores $g_i$. It makes at most $M = 3$ attempts per blockage episode; after that the blockage is reported as exhausted.
2. *Parking.* An idle robot standing on an endpoint of a released, undelivered task receives a temporary *parking cell*: the nearest free cell that is no active endpoint, not reserved, and not a cut vertex of the free grid. While parking it keeps mode idle, $g_i = \varnothing$ and priority 0. A task assignment cancels parking.

Neither rule is a delivery guarantee (G26); every unresolved case is counted.

### 5.4 Path monitor and replanning

Robot $i$ follows $P_i$ with progress index $\ell_i$ (it is at $c_{\ell_i}$). After each step:

- **Advance / rejoin.** If $x_i(t+1) = c_{\ell'}$ for some $\ell' \in \{\ell_i, \dots, \ell_i + H_r\}$, set $\ell_i \leftarrow \ell'$ (no replanning).
- Otherwise the robot is **off-path**: trigger T3 below.

Replanning triggers (at most one planner call per robot per step):

| ID | Trigger | Attribution |
|---|---|---|
| T1 | Goal changed (new assignment, pickup completed) | allocation |
| T2 | One of the next $H_v$ path cells (excluding the goal) entered $S(t) \cup B_i(t)$ | environment |
| T3 | Robot off-path after its own action (deviation) | controller |
| T4 | **Stall**: valid plan, but $\ell_i$ has not advanced for $T_{\text{stall}}$ consecutive steps while $c_{\ell_i+1}$ is occupied. That cell, unless it is the goal, is added to a per-robot temporary block list for $T_{\text{stall}}$ steps, and the robot replans (detour). | interaction |
| T5 | Previous call failed and the cooldown $T_{\text{cd}}$ elapsed | retry |
| T6 | Current plan is `degraded` and $T_{\text{cd}}$ elapsed | retry |
| T7 | **Deadlock detour** (Issue #4, opt-in resolver, `04` §5.5): the goal is set to a passing cell, or restored from it to the task goal. The leg to the task goal continues across the detour. | deadlock |
| T8 | **Endpoint recovery** (Issue #4 follow-up, `04` §5.6): the goal is set to a retreat or parking cell, or restored from a retreat cell to the task goal. No leg is closed or started. | endpoint |

T4 is a planning-monitor trigger that replans one stalled robot; it is not a deadlock-resolution rule. Two robots blocking each other both stall, and their T4 replans are symmetric (measured in Issue #4: they meet again even with a second lane). Mutual blocking is handled by the separate resolver of `04` §5.5 (T7). While a detour is active, T4 is suspended for the robots of that cycle.

The monitor is **controller-agnostic**: it applies identically to the baseline, reference-follower and learned controllers. Every planner call is logged with its trigger.

*Clarifications (Issue #3; implementation notes in `04` §5.2).*
- In T2, "excluding the goal" refers to the dynamic set $B_i$, which never contains the goal anyway. The goal is still checked against $S(t)$ at every step, so that a map event on the goal leads to the `unreachable` policy of §5.3.
- For a `degraded` plan, T2 checks $S(t)$ only. Dynamic re-checks of degraded plans are made by T6.
- T4 fires only for an *occupied* next cell and never targets the goal. Two robots contending for the same free cell are frozen by the arbiter without a T4. *Issue #4:* the right-of-way baseline resolves such contests: exactly one claimant moves. Mutual blocking cycles are handled by the deadlock resolver (T7, `04` §5.5).

**Suggested action.** $\hat a_i^{\text{plan}}$ is the action moving from $x_i$ to $c_{\ell_i+1}$, or $\textsf{stay}$ if the robot has no valid plan or is at its goal.

### 5.5 Reference plans vs executed motion

**What the reference planners guarantee** (precise statements in `04-algorithms.md` §2–3):

| Property | A\* | RRT\* |
|---|---|---|
| Returned path valid for the **query snapshot** (free of $S(t) \cup B_i(t)$, 4-connected, correct endpoints) | Guaranteed | Guaranteed (discretisation lemma) |
| Decides reachability on the snapshot | Guaranteed (complete on a finite graph) | Guaranteed via BFS guard (Lemma 5.1); the RRT\* search itself is not complete with a finite budget |
| Optimal on the snapshot | Guaranteed: minimum $\kappa_i$-cost among 4-connected lattice paths | Not claimed. The implemented Karaman–Frazzoli radius ($\propto (\log n/n)^{1/d}$) does not satisfy the corrected asymptotic-optimality condition of Solovey et al. (2020), which needs exponent $1/(d+1)$ (`04` §3.4–3.5). Not claimed for the weighted cost or for finite budgets either. Not step-optimal after discretisation. Convergence is measured empirically (E1c). |
| Valid at later times | Not claimed: obstacles move, map events occur, other robots are not modelled | Not claimed (same reasons) |

**The executed trajectory is chosen by the controller.** MADQL, PPO, the baseline and the reference follower select $a_i(t)$ freely within the mask. They may follow, wait, yield, side-step or leave the reference path. Planner properties therefore **do not transfer** to executed trajectories or to task completion.
- An executed leg can be longer than the reference path.
- A goal reachable on every snapshot can still go unreached because of deadlock, livelock, persistent occupation, or a learned policy that never approaches it.
- The physical invariants (Lemma 3.1) hold for **every** controller, because they are enforced by the arbiter, not by the planner.

**Execution layers.**

| Layer | Always on? | Rule | Effect on an unsafe action |
|---|---|---|---|
| Action mask | Yes | $M_i(t)$ excludes out-of-bounds and $S(t)$ targets | Cannot be selected: probability 0 for PPO, excluded from the argmax for MADQL, never proposed by the rule-based controllers |
| Execution Supervisor | No: optional, `off` by default; learned controllers only | Stall breaker, oscillation detector and right-of-way (§3.1) | Not a safety layer: may replace the chosen action by $\textsf{stay}$ or the planner's filtered suggestion (§3.1); unsafe actions are left to the shield and the arbiter |
| Safety shield | Configurable: `off` (default in training and main experiments) or `predictive` | If the chosen target is in $Z_i(t) \cup \hat Z_i(t)$ (current or predicted obstacle cell), replace the action by $\textsf{stay}$ and log a shield intervention | Prevents predictable robot–obstacle conflicts. A heuristic, not a formal guarantee (obstacles can turn). Cannot address robot–robot conflicts, because decentralised controllers do not know other robots' choices. |
| Arbiter | Yes | Resolution of §3 | Cancels conflicting moves; the conflict is recorded and penalised (§7) |

The shield is off by default during training so that learned policies receive the conflict signal themselves. It is evaluated as an ablation in E5.

**Measuring how the controller uses the reference** (definitions in §9.3): plan adherence, deviation rate, replanning by trigger, executed-to-reference ratios per leg, and paired comparison against the **reference follower**. The reference follower is a diagnostic controller that always plays $\hat a_i^{\text{plan}}$.

---

## 6. Multi-agent decision problem (Dec-POMDP)

The low-level control problem is a decentralised partially observable Markov decision process

$$
\mathcal{M} = \langle R, \mathcal{S}, \{\mathcal{A}\}_{i\in R}, \mathcal{T}, \{r_i\}_{i\in R}, \{\Omega_i\}_{i \in R}, O, \gamma \rangle.
$$

- **State** $s_t \in \mathcal{S}$ includes:
  - robot positions, modes $\mu_i$, assignments $\tau_i$ and goals $g_i$;
  - obstacle positions, velocities and motion-model states;
  - the static map $S(t)$ (version) and scheduled future events;
  - task statuses, release times and ages;
  - the allocator's and planners' internal state (reference paths, progress indices, cooldowns, temporary block lists);
  - the generators' states.

  Assignment, task phase and map are part of the state. This matters for reward shaping (§7).
- **Transition** $\mathcal{T}(s_{t+1} \mid s_t, a_t)$ applies, in order: event application (task releases, map events), obstacle motion, allocation update, path monitoring and replanning, then the execution layers and arbitration of §3/§5.5, then pickups and deliveries. It is stochastic through arrivals, obstacle motion and RRT\* sampling.
- **Observation** $o_i = O_i(s_t)$: egocentric, local, fixed size (§6.1).
- **Discount** $\gamma \in (0,1)$, default 0.99.

The allocator and planners are **part of the environment** from the learner's perspective. The policy learns how to *execute* plans cooperatively. The responsibilities and limits of this split are given in §5.5. `03-architecture.md` ADR-2 records the alternatives.

### 6.1 Observation

Robot $i$ observes a $(2r+1) \times (2r+1)$ window centred on $x_i$ (Chebyshev radius $r$, default 3, i.e. 7×7). Cells outside the grid read as static obstacles. Channels ($C_o = 7$):

| Ch. | Content |
|---|---|
| 0 | Static obstacle or out of bounds |
| 1 | Dynamic obstacle (current) |
| 2 | Dynamic obstacle predicted next position $\hat z_k(t+1)$ |
| 3 | Other robot |
| 4 | Other robot's effective task priority $\pi / P$ (0 if idle) |
| 5 | Own reference path, next $L_o$ cells |
| 6 | Own goal cell (if within window) |

plus a scalar vector

$$
u_i = \Big[\tfrac{g_i - x_i}{\max(W,H)},\; \tfrac{\bar D(x_i, g_i)}{D_{\text{norm}}},\; \text{onehot}(\mu_i),\; \tfrac{\pi_{\tau_i}}{P},\; \text{onehot}(\hat a_i^{\text{plan}}),\; \mathbb{1}[\text{plan valid}]\Big] \in \mathbb{R}^{13},
$$

with goal-dependent entries set to 0 when idle. The sensing radius for channels 1–4 equals the window radius ($r_s = r$). The observation dimension is $d_o = C_o (2r+1)^2 + 13 = 356$ for $r = 3$. It is independent of $N$, $W$ and $H$ [Req FR-RL-5].

### 6.2 Centralised state for the critic (CTDE)

The MAPPO critic receives $s_i^c = [o_i,\, \phi(s_t)]$, where $\phi$ is a fixed-size global summary:
- channels {static obstacles, dynamic obstacles, robots, pending pickups weighted by $\tilde w$}, each average-pooled into $G \times G$ blocks (default $G = 8$);
- scalars {fraction delivered, $t/T_{\max}$, pending tasks$/N$}.

Size $4G^2 + 3$. IPPO uses $s_i^c = o_i$.

*Implemented in Issue #6:* the MAPPO critic input has $356 + 259 = 615$ entries for $G = 8$. Only $\phi$ carries the time $t / T_{\max}$, so the IPPO critic cannot see the remaining horizon. One critic is shared by all robots; the robot enters only through $o_i$.

### 6.3 Episode end

- **Termination:** every released task is delivered and no future releases are scheduled. In this state all robots are idle.
- **Truncation:** $t = T_{\max}$. Truncation is a time limit, *not* a terminal state of the process. Value targets bootstrap from the value of the final state (`04-algorithms.md` §6–7).

*Issue #6 (PPO):*
- The truncation bootstrap is $V(o_i(s_T), \phi(s_T))$ for MAPPO and $V(o_i(s_T))$ for IPPO. $s_T$ is the look-ahead state at the horizon, captured before the vector environment resets the episode.
- After termination the bootstrap is 0.
- Advantage recursions stop at both ends, so they never cross into the next episode.

### 6.4 Learned policies (Issue #6 note)

- **MADQL** acts greedily on $Q_\theta(o_i, \cdot)$ over the allowed actions $m_i$ (Issue #5).
- **PPO's shared actor** defines the masked categorical policy
  $$
  \pi_\phi(a \mid o_i) = \frac{\mathbb{1}[a \in m_i]\, e^{\ell_a(o_i)}}{\sum_{b \in m_i} e^{\ell_b(o_i)}},
  $$
  with logits $\ell(o_i) \in \mathbb{R}^5$. Stay is never masked, so $m_i \neq \emptyset$.
- **Execution modes.** The main evaluations execute the mode $\arg\max_{a \in m_i} \ell_a$, the *greedy* mode with ties broken to the lowest index. The Issue #6 stochastic diagnostic samples $a \sim \pi_\phi(\cdot \mid o_i)$ for PPO, and uses masked ε-greedy with ε = 0.05 for MADQL.
- **No identity input.** Neither policy receives a robot identity. Symmetric situations are therefore broken only by the observations, by the arbiter's fixed robot order, or by sampling in the stochastic mode.

---

## 7. Reward function

[Req FR-RL-4] **Base reward** (the objective the learner is meant to optimise). For robot $i$ at step $t$, let $j = \tau_i(t)$. Let $\mathbb{1}^{\text{pick}}_i$ and $\mathbb{1}^{\text{del}}_i$ indicate a pickup or delivery by $i$. Let $n^{\textsf{RR}}_i$, $n^{\textsf{RO}}_i$ and $n^{\textsf{SH}}_i$ count the robot–robot conflicts, robot–obstacle conflicts (after the shield) and shield interventions in which $i$ is at fault:

$$
r_i^{\text{base}} = -c_{\text{step}}\,\mathbb{1}[\mu_i \neq \textsf{idle}]
+ R_{\text{pick}} \mathbb{1}^{\text{pick}}_i + R_{\text{del}}\, w(\pi_j)\, \mathbb{1}^{\text{del}}_i
- c_{\text{rr}}\, n^{\textsf{RR}}_i - c_{\text{ro}}\, n^{\textsf{RO}}_i - c_{\text{sh}}\, n^{\textsf{SH}}_i .
$$

The terms are time pressure, task completion weighted by priority, and safety. Conflicts are penalised as proposed conflicts: the arbiter prevented them, but they would have been collisions without the emergency stop.

### 7.1 Potential-based shaping

**Phase-aware potential.** For each robot, define the remaining-route length in the current state:

$$
\Lambda_i(s) = \begin{cases}
\bar D(x_i, p_j) + \bar D(p_j, d_j) & \mu_i = \textsf{to\_pickup} \\
\bar D(x_i, d_j) & \mu_i = \textsf{to\_dropoff} \\
0 & \mu_i = \textsf{idle},
\end{cases}
\qquad
\Phi_i(s) = -\frac{\Lambda_i(s)}{D_{\text{norm}}},
$$

where $j = \tau_i$, $\bar D$ uses the static map $S(t)$ contained in $s$, and $D_{\text{norm}} = W + H$.
- $\Phi_i$ is a bounded function of the state alone: assignment, phase and map are state components (§6).
- It is **continuous across pickup**. At the pickup step $x_i = p_j$, so $\Lambda_i = 0 + \bar D(p_j, d_j)$ before and $\bar D(p_j, d_j)$ after.
- It jumps at assignment changes and at map events. This is allowed: those are state changes, and the shaping term below accounts for them exactly.
- Dynamic obstacles are deliberately excluded from $\Phi$. The potential does not depend on which planner is selected, which keeps the planner × learner comparison fair.

**Shaped reward.** $F_i(s_t, s_{t+1}) = \gamma\,\Phi_i(s_{t+1}) - \Phi_i(s_t)$. Both terms are evaluated on the actual states, with no goal held fixed. The individual reward is $r_i^{\text{ind}} = r_i^{\text{base}} + \zeta F_i$.

**Team mixing (collaboration).** With team-spirit coefficient $\beta \in [0,1]$:

$$
r_i = (1-\beta)\, r_i^{\text{ind}} + \frac{\beta}{N} \sum_{k \in R} r_k^{\text{ind}}
= \underbrace{(1-\beta)\, r_i^{\text{base}} + \frac{\beta}{N}\sum_k r_k^{\text{base}}}_{=: \; r_i^{\text{team-base}}}
+ \zeta\big(\gamma \Psi_i(s_{t+1}) - \Psi_i(s_t)\big),
\quad \Psi_i = (1-\beta)\Phi_i + \frac{\beta}{N}\sum_k \Phi_k .
$$

The shaping part of the mixed reward is again potential-based, with potential $\Psi_i$, a state function. $\beta = 0$ gives independent learners and $\beta = 1$ a fully shared team reward.

**Invariance argument and its scope.**
- *Telescoping (Guaranteed).* For any trajectory and any joint policy, including observation-based and stochastic ones, $\sum_{t=0}^{T-1} \gamma^t F(s_t, s_{t+1}) = \gamma^T \Psi_i(s_T) - \Psi_i(s_0)$.
- *Terminating episodes (Guaranteed).* At termination all robots are idle, so $\Psi_i(s_T) = 0$. The expected shaped return of agent $i$ therefore equals its expected base return minus $\zeta\,\mathbb{E}[\Psi_i(s_0)]$, a constant independent of the joint policy (the initial-state distribution is fixed by the scenario). Hence every agent's ranking of joint policies is unchanged. In particular, the set of Nash equilibria and, for $\beta = 1$, the set of team-optimal joint policies are preserved. This matches Ng, Harada & Russell (1999) for MDPs and Devlin & Kudenko (2011) for stochastic games, and the telescoping argument covers our partially observable, observation-based policies directly.
- *Truncated episodes (Conditional).* At $t = T_{\max}$ the boundary term $\gamma^{T}\Psi_i(s_T)$ is policy-dependent. Invariance then holds for the **continuing** objective that bootstrapped value targets estimate, treating the time limit as non-terminal. It does not hold for the literal finite-horizon return. Because the time limit is not part of the observation, this is the standard partial-episode-bootstrapping approximation, documented as a limitation.
- *Not claimed.* Invariance concerns which policies are optimal or equilibria. It says nothing about convergence of DQN or PPO with function approximation, nor about whether learning reaches those policies.

**Default weights** (initial; tuned in Issues #5–#6 and recorded there): $c_{\text{step}} = 0.01$, $\zeta = 1.0$, $R_{\text{pick}} = 0.5$, $R_{\text{del}} = 1.0$, $c_{\text{rr}} = 1.0$, $c_{\text{ro}} = 1.0$, $c_{\text{sh}} = 0.5$, $\beta = 0.3$. The trade-off between efficiency, safety and collaboration is examined by a reward ablation in E4.

---

## 8. Task allocation as an assignment problem

At each allocation event, let $R_f$ be the robots eligible for (re)assignment: modes idle or to_pickup, since carried tasks are never pre-empted. Let $J_p$ be the *available* tasks with status pending or assigned (not picked). The auction solves

$$
\max_{X} \sum_{i \in R_f} \sum_{j \in J_p} a_{ij}\, X_{ij}
\quad \text{s.t.} \quad
\sum_{j} X_{ij} \le 1 \;\; \forall i, \qquad
\sum_{i} X_{ij} \le 1 \;\; \forall j, \qquad
X_{ij} \in \{0, 1\},
$$

with **benefit**

$$
a_{ij}(t) = M + \kappa\, \tilde w_j(t) - c_{ij} + h\, \mathbb{1}[\tau_i = j], \qquad c_{ij} = D_t(x_i, p_j) + D_t(p_j, d_j),
$$

where pairs with $c_{ij} = \infty$ are infeasible. The terms:
- **Priority value** $\kappa\,\tilde w_j$, with aging (§4).
- **Travel cost** $c_{ij}$. Its robot-dependent part $D(x_i, p_j)$ encodes availability and proximity.
- **Switching hysteresis** $h \ge 0$: a robot keeps its current task unless another assignment is better by more than $h$.
- **Cardinality offset** $M = 1 + k(B + c_{\max})$, with $B = \max_j \kappa \tilde w_j + h$, $c_{\max} = \max_{ij: c_{ij}<\infty} c_{ij}$ and $k$ as below. It makes every feasible benefit positive and every larger-cardinality matching strictly better: for matchings of size $q+1$ and $q \le k-1$, $(q+1)(M - c_{\max}) > q(M + B)$ because $M > qB + (q+1)c_{\max}$. **Guaranteed:** the auction returns a **maximum-cardinality** feasible matching, so no eligible robot idles while a task it can reach is unassigned. Among maximum-cardinality matchings it maximises $\sum (\kappa \tilde w_j - c_{ij} + h\mathbb{1}[\tau_i = j])$.

### 8.1 Weighted priority vs strict priority

The design uses **weighted priority**. Priority is traded against travel cost at a fixed exchange rate $\kappa$ (distance units per unit of effective weight).
- *Single-robot view.* With other assignments fixed, robot $i$ prefers task $j$ to task $l$ iff $\kappa(\tilde w_j - \tilde w_l) > c_{ij} - c_{il}$, adjusted by $\pm h$ for its current task. A higher-priority task "buys" a detour of up to $\kappa(\tilde w_j - \tilde w_l)$ cells. With defaults $\kappa = 10$ and $w \in \{1,2,4\}$, a level-3 task outweighs a level-1 task until it is about 30 cells farther away, before aging.
- *Fleet view.* Among maximum-cardinality matchings, the auction maximises total weighted priority minus total travel. Under scarcity it chooses the set of served tasks and their robots jointly.
- **Not guaranteed:** that a higher-priority task is always assigned before a lower-priority one. A much closer low-priority task can be preferred. That is the intended efficiency trade-off.
- *Strict (lexicographic) priority*, which never serves a lower level while a higher one is unassigned, could be obtained with $\kappa$ larger than any possible travel-cost difference summed over a matching, or with sequential per-level auctions. It is **not adopted**: it can send a distant robot across the map for a marginally more urgent task and degrades throughput. The weighted design is validated empirically (E3: priority-sensitive metrics with $\kappa > 0$ vs $\kappa = 0$, and the travel-cost price paid).

**Rectangular case and integrality.** Pad to a square $k \times k$ problem with $k = \max(|R_f|, |J_p|)$. Dummy pairs *and infeasible pairs* get benefit 0 (`04-algorithms.md` §4.1 proves this preserves the optimum). Benefits are scaled by $s$ and rounded to integers. Bertsekas' auction with final $\varepsilon < 1/k$ then returns an **optimal** assignment for the integer benefits. The rounding changes each benefit by at most $1/(2s)$, so the total by at most $k/(2s)$, in original units.

**Duality view ("market-based").** Tasks are goods with prices $q_j$, and a robot's net value for good $j$ is $a_{ij} - q_j$. The auction maintains **ε-complementary slackness**: $a_{i j_i} - q_{j_i} \ge \max_{j}(a_{ij} - q_j) - \varepsilon$ for every assigned pair. Every robot holds a good within $\varepsilon$ of its best deal at current prices, which implies the optimality bound in `04-algorithms.md` §4.1.

**Pre-emption semantics** [Req FR-TASK-5]. A robot in mode to_pickup can lose or switch its task only through the auction and only beyond the hysteresis margin. Picked tasks are never reassigned.

---

## 9. Evaluation metrics

[Req FR-EXP-1] For an episode with released tasks $J_r$ and delivered tasks $J_d \subseteq J_r$.

### 9.1 Task completion and efficiency

| Metric | Definition | Spec metric |
|---|---|---|
| Completion rate | $\lvert J_d\rvert / \lvert J_r\rvert$ | Task completion |
| Makespan | $T_{\text{ms}} = \max_{j \in J_d} C_j$, reported only if $J_d = J_r$ | Task completion time |
| Mean flow time | $\bar F = \frac{1}{\lvert J_d\rvert}\sum_{j \in J_d}(C_j - \rho_j)$ | Task completion time |
| Flow time per priority level | $\bar F^{(\pi)}$, mean over delivered tasks of level $\pi$ | Priority |
| Priority-weighted flow time | $F_w = \sum_{j \in J_d} w(\pi_j)(C_j - \rho_j) / \sum_{j\in J_d} w(\pi_j)$ | Priority |
| Waiting-time tail per level | max and 95th percentile of pickup waiting time $(\text{pickup time} - \rho_j)$ per level, with undelivered tasks counted at their age at episode end (right-censored, flagged) | Starvation mitigation |
| Throughput | $\lvert J_d\rvert$ per 100 steps (continuous-arrival scenarios) | Efficiency |
| Path efficiency | $\eta_{\text{path}} = \sum_i L_i^\* / \sum_i \text{moves}_i$, where $L_i^\*$ is the sum of static shortest distances of the legs robot $i$ completed | Efficiency |
| Utilisation | fraction of robot-steps with $\mu_i \neq \textsf{idle}$ | Efficiency |
| Wait ratio | fraction of non-idle robot-steps with action $\textsf{stay}$ | Efficiency |
| Blocked moves | count of cascade freezes (§3) per 100 robot-steps | Efficiency |
| Blocked-goal time | robot-steps holding a task whose goal is statically unreachable | Dynamic handling |

"Overall efficiency" is the vector (completion rate, throughput per robot, $\eta_{\text{path}}$, utilisation). No arbitrarily weighted composite is used.

### 9.2 Safety and conflict metrics

All conflict metrics are computed from conflict-event **sets** keyed by $(t, \text{type}, \text{entity pair})$, not only from counts.

| Metric | Definition |
|---|---|
| Proposed robot–robot conflicts | $N^{\textsf{RR}} = \lvert\{e \in \mathcal{K}(s_t, a_t^{\text{arb}}) : \text{type} \in \{\textsf{RRv}, \textsf{RRs}\}\}\rvert$ summed over $t$, where $a^{\text{arb}}$ is the proposal reaching the arbiter. Reported per 100 robot-steps, split by vertex and swap. |
| Proposed robot–obstacle conflicts | $N^{\textsf{RO}}$, analogously for $\textsf{ROv}, \textsf{ROs}$ |
| Invalid proposals | $N^{\textsf{INV}}$ (0 for every masked controller; non-zero indicates a masking defect) |
| Shield interventions | $N^{\textsf{SH}}$: actions replaced by the shield. Each prevents a *predicted* robot–obstacle conflict; not all would have materialised, because predictions are heuristic. |
| Conflicts prevented by arbitration | $N^{\text{prev}} = N^{\textsf{RR}} + N^{\textsf{RO}} + N^{\textsf{INV}}$. Every proposed conflict reaching the arbiter is prevented by construction; reported to make the emergency-stop load explicit. |
| Physical collisions | $N^{\text{phys}}$: post-resolution occupancy violations. **Invariant = 0** (Lemma 3.1); checked every step. |

**Counterfactual comparison with the reference plan.** At each visited state $s_t$, let $a^{\text{ref}}_t = (\hat a^{\text{plan}}_1, \dots, \hat a^{\text{plan}}_N)$ be pure plan-following, with masked components replaced by $\textsf{stay}$. Let $a^{\text{ctrl}}_t$ be the controller's raw proposal before the shield. With $\mathcal{K}^{\text{ref}}_t = \mathcal{K}(s_t, a^{\text{ref}}_t)$ and $\mathcal{K}^{\text{ctrl}}_t = \mathcal{K}(s_t, a^{\text{ctrl}}_t)$:

$$
N^{\text{avoided}} = \sum_t \big|\mathcal{K}^{\text{ref}}_t \setminus \mathcal{K}^{\text{ctrl}}_t\big|, \qquad
N^{\text{introduced}} = \sum_t \big|\mathcal{K}^{\text{ctrl}}_t \setminus \mathcal{K}^{\text{ref}}_t\big|, \qquad
N^{\text{persisted}} = \sum_t \big|\mathcal{K}^{\text{ref}}_t \cap \mathcal{K}^{\text{ctrl}}_t\big|.
$$

Avoidance rate $= N^{\text{avoided}} / \sum_t |\mathcal{K}^{\text{ref}}_t|$ (undefined if the denominator is 0).

**"Collisions avoided" (specification metric) := $N^{\text{avoided}}$, reported together with the avoidance rate and $N^{\text{introduced}}$.** Why this is a defensible proxy:
- Obstacle moves at step $t$ do not depend on robot actions (§2), so $\mathcal{K}^{\text{ref}}_t$ is exactly the set of conflicts that faithful plan-following would have proposed *from the same state*.
- Its set difference with the controller's conflicts credits only conflicts the controller's decision removed. $N^{\text{introduced}}$ exposes conflicts the controller created that the plan would not have.

*Limitations:*
- The counterfactual is one step deep and evaluated on the controller's own state distribution.
- It does not credit avoiding states in which conflicts become likely, nor penalise leading the team into them.

It is therefore complemented by the **episode-level paired comparison** with the reference-follower controller on identical seeds (proposed conflicts per 100 robot-steps, flow times). That comparison is the primary safety comparison between controllers. For the reference follower itself, $N^{\text{avoided}} = N^{\text{introduced}} = 0$ by definition.

**Conflict categories per step (X-10, Issue #4).** With the shield, the proposal reaching the arbiter is $a^{\text{arb}}_t$, which may differ from $a^{\text{ctrl}}_t$; let $\mathcal{K}^{\text{arb}}_t = \mathcal{K}(s_t, a^{\text{arb}}_t)$. All sets are computed by the same detector from the same state $s_t$ and the same resolved obstacle moves. None is reconstructed from final positions.

| Category | Definition |
|---|---|
| suggested conflict | $e \in \mathcal{K}^{\text{ref}}_t$ ($a^{\text{ref}}$ = the actually suggested actions, masked → stay; recorded per step in the trace as `suggested`) |
| conflict-free suggestion | $\mathcal{K}^{\text{ref}}_t = \varnothing$ |
| avoided / introduced / persisted by the controller | $\mathcal{K}^{\text{ref}}_t \setminus \mathcal{K}^{\text{ctrl}}_t$ / $\mathcal{K}^{\text{ctrl}}_t \setminus \mathcal{K}^{\text{ref}}_t$ / $\mathcal{K}^{\text{ref}}_t \cap \mathcal{K}^{\text{ctrl}}_t$ |
| prevented by the shield | $\mathcal{K}^{\text{ctrl}}_t \setminus \mathcal{K}^{\text{arb}}_t$ (and *introduced by the shield*: $\mathcal{K}^{\text{arb}}_t \setminus \mathcal{K}^{\text{ctrl}}_t$) |
| prevented by the arbiter | every $e \in \mathcal{K}^{\text{arb}}_t$: the involved moves are cancelled (emergency stop, Lemma 3.1); counted as $N^{\text{prev}}$ |
| executed | a physical collision after resolution; $0$ by Lemma 3.1, checked every step ($N^{\text{phys}}$) |

Counts: $N^{\textsf{SH}}$, $\sum_t |\mathcal{K}^{\text{ctrl}}_t \setminus \mathcal{K}^{\text{arb}}_t|$ and $\sum_t |\mathcal{K}^{\text{arb}}_t \setminus \mathcal{K}^{\text{ctrl}}_t|$ are reported under `extra["shield"]` when a shield is configured. Note: in this simulator obstacles never enter robot-occupied cells (§2), so a robot–obstacle swap ($\textsf{ROs}$) cannot be proposed.

### 9.3 Plan-adherence metrics

| Metric | Definition |
|---|---|
| Plan adherence | fraction of non-idle robot-steps with a valid plan in which $a_i = \hat a^{\text{plan}}_i$ |
| Deviation rate | T3 (off-path) events per 100 non-idle robot-steps |
| Replans by trigger | counts of T1–T8 per episode (planner calls attributed to allocation, environment, controller, interaction, retry, deadlock, endpoint; T7 and T8 occur only when their opt-in mechanisms are enabled) |
| Leg execution ratio | for each completed leg, executed steps $/$ length of the first reference path of that leg; also executed moves $/$ static shortest distance |
| Planning status mix | fractions `ok`, `ok` + degraded, `unreachable`, `budget_exhausted` |

### 9.4 Computational metrics

Planner time per call, nodes expanded or iterations, neighbour-query and cost-propagation work (RRT\*), auction time and bids per call, policy inference time per step, wall time per simulation step, training environment steps and wall-clock time to a performance threshold.

---

## 10. Overall objective

Over the scenario distribution $\mathcal{D}$ the system aims at the multi-objective goal

$$
\min \; \mathbb{E}\big[F_w\big] \quad \text{while minimising } \mathbb{E}\big[N^{\textsf{RR}} + N^{\textsf{RO}}\big] \text{ and maximising the completion rate}.
$$

The RL base reward of §7 is a *scalarisation* of it. The evaluation reports the objectives separately so that trade-offs remain visible.

---

## 11. Symbol table

| Symbol | Meaning | Default |
|---|---|---|
| $W, H$ | grid width, height | scenario |
| $N = \lvert R\rvert$, $K$ | robots, dynamic obstacles | scenario |
| $P$ | priority levels | 3 |
| $T_{\max}$ | horizon | scenario |
| $r = r_s$ | observation window radius = sensing radius (Chebyshev) | 3 |
| $\lambda_{\text{prox}}, r_{\text{infl}}$ | proximity penalty, inflation radius (both planners) | 2.0, 1 |
| $H_v, H_r$ | validity look-ahead, rejoin window | 5, 3 |
| $T_{\text{cd}}, T_{\text{stall}}$ | replan cooldown, stall threshold | 3, 4 |
| $D_{\text{cap}}, D_{\text{norm}}$ | distance cap, normaliser | $WH$, $W+H$ |
| $\alpha$ | aging rate | 0.01 |
| $\kappa, h, s$ | priority scale, hysteresis, integer scale | 10, 2, 100 |
| $\gamma$ | discount | 0.99 |
| $\zeta, \beta$ | shaping scale, team-spirit | 1.0, 0.3 |

---

## 12. Summary of guarantees

| # | Property | Status | Basis |
|---|---|---|---|
| G1 | No physical collision after arbitration (any controller) | **Guaranteed** | Lemma 3.1, `04` §1 |
| G2 | Masked controllers never propose moves into static obstacles or out of bounds | **Guaranteed** | Mask definition, events before masks (§1) |
| G3 | Determinism for fixed scenario and seed | **Guaranteed** (by design). *Evidence: tested piece by piece* by X-1, which has gaps: no single full-matrix test, no PPO trace-determinism test, no determinism test with R+S+D (`verification-log.md` V-28, task E4; label wording revised in the Issue #8 traceability review) | ADR-8 |
| G4 | A\* path is $\kappa$-optimal and valid for the query snapshot; unreachability correctly reported | **Guaranteed** | `04` §2.2 |
| G5 | RRT\* path is valid for the query snapshot; best cost non-increasing in iterations; the tree-cost invariant $\text{cost}[q] = \text{cost}[\text{parent}(q)] + c(\text{parent}(q), q)$ holds after every iteration (added in the Issue #8 traceability review: stated in `04` §3.5 and tested, `tests/unit/planning/test_rrtstar.py::test_paths_valid_monotone_and_invariant`). With the optional P2 stopping rules (off by default), the run is an exact prefix of the full-budget run: the guarantee is unchanged, the returned cost is ≥ the full-budget cost, and success equals the full budget's | **Guaranteed** | `04` §3 (implementation notes, budget control) |
| G6 | Continuous feasibility ⇔ 4-connected grid feasibility under the supercover rule | **Guaranteed** | Lemma 5.1 |
| G7 | RRT\* asymptotic optimality | **Not claimed for the implemented radius** (revised in Issue #3, see `verification-log.md` V-6; earlier: "Conditional"). The implementation uses the Karaman–Frazzoli radius $\min(\gamma(\log n/n)^{1/d}, \eta)$. Solovey et al. (2020) identified a logical gap in the original optimality proof and proved asymptotic optimality (Euclidean cost) for $\gamma(\log n/n)^{1/(d+1)}$ with a stated lower bound on $\gamma$. The implemented exponent $1/d$ does not meet that condition for any constant. Finite-budget convergence is measured (E1c). | Karaman & Frazzoli 2011 (Thm 38, original radius); Solovey, Janson, Schmerling, Frazzoli & Pavone 2020 (arXiv:1909.09688, Thm 1, corrected radius) |
| G8 | RRT\* finds a path within a finite budget | **Not claimed** (measured: success rate). The P2 stopping rules do not change success for a given budget; with a rule set, RRT\* is no longer anytime, so the E1c convergence measurements do not describe its output | — |
| G9 | RRT\* runtime $O(n \log n)$ | **Not claimed**. Unconditional and conditional bounds in `04` §3.6 | — |
| G10 | Auction returns a maximum-cardinality matching, optimal for integer benefits (fixed $\varepsilon$: additive bound $V \ge \mathrm{OPT} - k\varepsilon$ only, **no relative-error guarantee**) | **Guaranteed** (tested against the Hungarian oracle; E3a: 280/280 optimal, every fixed-ε gap ≤ k) | `04` §4.1, §8 |
| G11 | Higher-priority tasks always assigned first | **Not claimed** (weighted priority, §8.1) | — |
| G12 | Aging properties P1, P2, P3 | **Guaranteed** | §4 |
| G13 | Starvation freedom | **Not claimed**; mitigation measured in E3 | §4 |
| G14 | Shaping preserves optimal policies and equilibria | **Guaranteed** for terminating episodes; **Conditional** (continuing objective) under truncation | §7.1 |
| G15 | Reference-planner optimality or completeness carries over to executed trajectories or task completion | **Not claimed** | §5.5 |
| G16 | Learned policies converge, cooperate, or outperform baselines | **Not claimed** a priori; established or refuted only by experiments | `05` Part B |
| G17 | Sequential auction: $2V \ge \mathrm{OPT}$ on the offset-inclusive integer objective; maximal matching. Under the connected-component assumption (CC): maximum cardinality and $V \ge \frac{k-1}{k+1}\mathrm{OPT}$. Neither holds in original (unshifted) units. | **Guaranteed** (½); **Conditional** on CC (cardinality, ratio) | `04` §4.2 (proofs, assumptions, counter-examples) |
| G18 | Keep-current tie-break (`prefer_current`): an optimum of $(k+1)A + E$ is an optimum of $A$ keeping the most current assignments, so no switch at gain $= h$ | **Guaranteed** | `04` §4.3 notes |
| G19 | Right-of-way baseline (all robots on it, same view): no $\textsf{RR}$ conflict, no $\textsf{ROs}$, no invalid move; no conflict at all if obstacles stay or keep their velocity and $r_s \ge 2$ | **Conditional** on these assumptions (property-tested; label revised from "Guaranteed under these assumptions" in the Issue #8 traceability review, statement unchanged) | `04` §5.3 |
| G20 | Baseline or deadlock resolver guarantees progress / task completion | **Not claimed**. Conflict-free ≠ deadlock-free. Without endpoint recovery, idle robots are not parked, and a robot waiting for an obstacle that occupies its goal (robot–obstacle goal deadlock: obstacles never enter robot cells, §2; the occupied-goal policy is to wait, §5.3) is handled by neither. Measured in the Issue #4 system comparison without recovery: 89 of 91 undelivered baseline tasks. With recovery see G26. | `04` §5.3 (limitations 3, 6), §5.5; `05` §B.6 |
| G21 | Deadlock detour preserves G19 (it changes only goals, never actions) | **Guaranteed** | `04` §5.5 |
| G22 | A *detected* two-robot deadlock with a passing cell is resolved | **Conditional** on R1–R9 (`04` §5.5, including planner success, which holds for A\* and not for RRT\*'s finite budget, and both robots on the baseline); verified on constructed instances. Only robot–robot wait-for cycles are detected; blocking by idle robots or obstacles is not. Every deadlock resolvable: **Not claimed** (single-lane counter-example). Cycles of ≥ 4 robots: **Not claimed** in general (one constructed geometry tested). | `04` §5.5 |
| G23 | Shield: never creates a move, so the shielded robot is never at fault in a conflict it causes; removes RO conflicts of moving robots | **Guaranteed** (never at fault); RO removal **Conditional** (constant-velocity obstacles, $r_s \ge 2$); RR conflicts out of scope | `04` §5.4 |
| G24 | Reference follower: $N^{\text{avoided}} = N^{\text{introduced}} = 0$ and $\mathcal{K}^{\text{ctrl}}_t = \mathcal{K}^{\text{ref}}_t$ (X-10) | **Guaranteed** (by definition; tested in every planner × allocator × shield combination) | §9.2, `04` §5.3 |
| G25 | Endpoint recovery preserves G1, G19 and the shield's G23 (it changes only monitor goals, never actions, occupancy or obstacle motion) | **Guaranteed** (argument in `04` §5.6; 0 physical collisions and, for the baseline, 0 RR/ROs/INV in every test and every recovery run of the Issue #4 system comparison) | `04` §5.6 |
| G26 | Endpoint recovery delivers every task whose endpoint is held | **Not claimed.** A parking cell or retreat cell may not exist; the occupant may never leave (one-waypoint patrol); after a retreat an obstacle may block a 1-wide approach. Each case is counted (`attempts_exhausted`, `no_retreat_cell`, `no_parking_cell`, `parking_blocked_dynamic`, `unresolved_*_at_end`). Effect measured in the Issue #4 system comparison. | `04` §5.6; `05` §B.6 |
| G27 | Distance optimisations O1/O2 and symmetric reuse return the same distances and reachability as before | **Guaranteed** (BFS distances are independent of the neighbour expansion order; $D < \infty$ ⇔ same component on an undirected graph; $D$ symmetric). Property-tested against the legacy implementation; identical `e5_scenario`-workload trajectories before/after in the benchmark. | `04` §2.1 |
| G28 | Execution Supervisor off (the default in the engine, the evaluation and the CLI) leaves every step unchanged: no supervisor is installed and traces are byte-identical to the code without it | **Guaranteed** (by construction: the engine installs only a supervisor whose mode is not `off`). *Evidence: directly tested* — `tests/integration/test_supervisor_integration.py::test_disabled_supervisor_is_byte_identical` (3 scenarios), `tests/integration/test_cli_supervisor.py::test_supervisor_off_equals_omitting_the_option`; stored records reproduced by `tests/integration/test_supervisor_regression.py::test_default_records_are_reproduced_exactly` (runs only where the stored `results/` exist) | §3.1; `sim/engine.py` |
| G29 | Supervisor output alphabet: for every robot, $a^{\text{sup}}_i \in \{a^{\text{pol}}_i,\ \textsf{stay},\ f_i\}$ with $f_i \in M_i(t)$; hence $a^{\text{sup}}$ is masked whenever $a^{\text{pol}}$ is (G2) | **Guaranteed** (by construction: the output starts as $a^{\text{pol}}$ and is changed only to $f_i$ by a recovery or to $\textsf{stay}$ by R). *Evidence: property-tested, not a proof* — `tests/unit/control/test_supervisor.py::test_property_supervised_output_alphabet_masks_and_arbiter_safety` (200 Hypothesis examples: obstacle-free 6×6 grid, 1–6 robots, mode `full`, 3 steps) | §3.1 |
| G30 | G1 holds with the supervisor, with or without the shield: no physical collision after arbitration | **Guaranteed** (G1 holds for every joint proposal; the supervisor only changes the proposal before the arbiter, and the engine's post-step check aborts on any violation). *Evidence: property-tested* in the same test as G29 (arbitration of the supervised proposal, no physical violation); 0 physical collisions in the stored experiment E5 records (including the 2 700 R+S+D episodes) and E7 records (including the R+S+D arms) | G1, Lemma 3.1; §3.1 |
| G31 | Right-of-way R: afterwards no free cell is targeted by two or more movers; R only replaces moves by $\textsf{stay}$; each replaced robot lost a contest for its target cell to a mover with a higher key; a second application changes nothing. R does **not** remove moves into a cell whose occupant stays or head-on swaps (left to the arbiter) | **Guaranteed** (one-pass argument in §3.1). *Evidence: property-tested* — `tests/unit/control/test_supervisor.py::test_property_right_of_way_is_conflict_free_idempotent_and_only_stops` (300 examples); *example tests* `::test_right_of_way_vertex_contest_keeps_the_highest_key`, `::test_motion_neutral_conflicts_are_left_to_the_arbiter`, `tests/integration/test_supervisor_integration.py::test_conflict_loop_over_a_free_cell_is_resolved_by_right_of_way`, `::test_head_on_swap_needs_the_resolver` | §3.1 |
| G32 | Supervisor determinism: identical views and proposals give identical outputs and statistics | **Guaranteed** (by construction: no randomness; robots in id order, cells in sorted order; consistent with G3). *Evidence: property-tested* — `tests/unit/control/test_supervisor.py::test_property_determinism` (100 examples, 5 steps); record-level repeat with `R+S` and the resolver in `tests/integration/test_madql_nstep_training.py::test_n_step_checkpoint_runs_in_the_production_evaluation`. No trace-level determinism test with R+S+D (V-28, task E4) | §3.1; ADR-8 |
| G33 | Recovery-cycle guard. Precondition: a step on which the robot is eligible (§3.1). A recovery ends no later than the first such step at which the robot, after moving (its position differs from the previous step), stands on a cell that was its position on an earlier step on which this recovery acted | **Guaranteed** (by construction: on every eligible step of a running recovery the termination rules are checked before any action, and the revisit rule ends the recovery unless an earlier rule already did). *Evidence: single example only* — `tests/unit/control/test_supervisor.py::test_recovery_cycle_guard_ends_a_recovery_that_revisits_a_cell`; not property-tested | §3.1 |
| G34 | A single recovery acts — sets the robot's action to $f_i$ before R is applied — on at most $H$ steps (frozen $H = 8$). R may still turn that action into $\textsf{stay}$ | **Guaranteed** (by construction: a recovery starts with budget $H$, each step on which it acts decrements the budget, and a recovery with budget 0 ends at its next eligible step before acting; it does not act on ineligible steps). *Evidence: example tests only* — `tests/unit/control/test_supervisor.py::test_recovery_ends_by_hold_and_by_stay_limit` (also the stay-limit end), `::test_stall_breaker_triggers_after_w_counted_steps_and_ends_on_progress` (progress end), `::test_leg_change_resets_and_ends_recovery`; not property-tested | §3.1 |
| G35 | R fairness: a robot whose consecutive R losses have reached $L_{\max}$ wins every contest in which it is the only contestant to have reached $L_{\max}$ | **Conditional** on being the only such contestant; with several, $\tilde\pi$, the loss count and the robot id decide. A general bound on consecutive losses: **Not claimed**. *Evidence: single example* — `tests/unit/control/test_supervisor.py::test_r_fairness_bounds_consecutive_losses` (2 robots, $L_{\max} = 2$) | §3.1 |
| G36 | The supervisor writes nothing but its own state and its returned actions and events. An `apply` call changes no task state, task goal, robot, map, obstacle, policy proposal or view. The supervisor imports no learning code and is not installed in the training environment, so it changes neither the policy, its network outputs, the reward function nor training. **Scope:** it does change the executed actions, and through them later positions, task progress and any return computed from the supervised outcome (the evaluation return of `marl/evaluation.py` is computed from that outcome). That indirect effect is the supervisor's purpose and is not covered by G36 | **Guaranteed** (by construction; code inspection of `control/supervisor.py`: `apply` receives the frozen view, the proposal and the detour set, assigns only to the supervisor's own state and to a new output list, and reads the map only through `sense`; the training environment `marl/env.py` builds its `Engine` without a supervisor). *Revised in the Issue #8 traceability review: previously "Not independently verified".* *Evidence: tested* — `tests/integration/test_supervisor_integration.py::test_g36_supervisor_writes_no_task_robot_goal_map_or_policy_state` (snapshots around every `apply` call in four runs in which S, O, R and R+S+D change actions); `tests/unit/control/test_supervisor.py::test_g36_supervisor_is_not_wired_into_training` (import graph: only `cli.py`, `marl/evaluation.py` and `viz/frames.py` import the supervisor; `marl/env.py` passes no `supervisor`; the module imports no `robocoord.marl` or torch code); `tests/integration/test_supervisor_integration.py::test_policy_proposal_is_kept_for_metrics`. Tests show these properties on the runs and code they check; the guarantee rests on the construction | §3.1 |
| G37 | The supervisor, alone or with the deadlock resolver (R+S+D), guarantees progress, task completion, deadlock freedom or starvation freedom | **Not claimed.** R leaves swaps to the arbiter, and a persisting swap needs the resolver (G22, conditional); a recovery can end without progress; the longest time without progress is only monitored. The effect is measured, not guaranteed: Issue 6A Phase 6 (validation Block V), experiments E5 (family F) and E7 (R+S+D arms). *Example:* `tests/integration/test_supervisor_integration.py::test_head_on_swap_needs_the_resolver` | §3.1; G20, G22 |
| G38 | BFS distance field: exact static shortest-path distance $D_t(\cdot, v)$ on the 4-connected free-cell graph, −1 exactly for unreachable cells | **Guaranteed** (BFS visits vertices in non-decreasing distance order on a unit-weight graph). *Evidence: property-tested* against Floyd–Warshall, `tests/unit/core/test_distance_and_rng.py::test_bfs_matches_floyd_warshall` (Hypothesis, grids up to 6×6); G27 for the optimised implementation | `04` §2.1 |
| G39 | The log-method k-d index returns the same nearest neighbour (ties to the lowest id) and the same radius set as the brute-force index | **Guaranteed** (exact pruning by bounding rectangles and best distance so far). *Evidence: property-tested* against the brute-force index, `tests/unit/planning/test_neighbors.py::test_kdtree_equals_brute_force`, `::test_nearest_ties_go_to_lowest_id`; RRT\* output independent of the index, `tests/unit/planning/test_rrtstar.py::test_determinism_and_index_independence` | `04` §3.2 |
| G40 | Shared planning procedure (both planners): the start and goal are never dynamically blocked; `degraded` is set only together with `ok`; `unreachable` is returned exactly when the goal is statically unreachable; RRT\* spends no iteration on a goal that the constrained BFS guard shows unreachable, so `budget_exhausted` implies that a path exists. A\* and RRT\* return the same status and `degraded` flag on the same query whenever RRT\* finds a path within its budget | **Guaranteed** (one procedure around both planners; BFS guard and Lemma 5.1); the status agreement is **Conditional** on RRT\* success within the budget. The general statement rests on this construction. *Evidence: example tests* — `tests/unit/planning/test_constraints_procedure.py` (`::test_start_and_goal_are_never_dynamically_blocked`, `::test_static_unreachability_and_invalid_queries`, `::test_rrtstar_budget_exhausted_only_when_reachable`); X-11, `tests/unit/planning/test_consistency.py::test_x11_astar_and_rrtstar_agree_on_status_and_degraded` (318/318 queries, AC-12) | `04` §2.2; §5.3, §5.5 |
| G41 | Fixed-ε auction from zero prices on a non-negative integer matrix with largest entry $C$: at most $k(\lfloor C/\varepsilon \rfloor + 1) + 1$ bids | **Guaranteed** (derivation in `04` §4.1). Warm-started ε-scaling phases are not covered (Bertsekas & Eckstein 1988 cited). *Evidence: property-tested*, `tests/unit/allocation/test_auction.py::test_fixed_epsilon_within_k_eps_and_bid_bound`; the bound held in all 280 E3a fixed-ε solves | `04` §4.1 |
| G42 | With the baseline controller and the same sensing radius, the predictive shield never intervenes | **Conditional** on the same sensing radius (the baseline already stays in front of current and predicted obstacle cells, which is the shield's whole rule set). *Evidence: tested* on the 5 demo scenarios × 2 planners × 2 allocators, `tests/integration/test_shield_x10_integration.py::test_shield_never_intervenes_for_the_baseline` | `04` §5.4 |
| G43 | Allocation policy: a carried (picked) task is never pre-empted or reassigned; only robots in mode idle or to_pickup are eligible | **Guaranteed** (by construction of eligibility). *Evidence: example tests* — `tests/unit/allocation/test_policy.py::test_eligibility_carried_tasks_never_preempted`, `tests/integration/test_allocation_integration.py::test_carried_task_never_preempted` | §8; `04` §4.3 |
| G44 | Endpoint recovery parking: a parking cell is never a cut vertex of the free graph without the other stationary idle robots and the reserved cells (K3), so parking never disconnects that graph | **Guaranteed** (by construction: K3 excludes articulation points). *Evidence:* the articulation-point routine the exclusion relies on is property-tested against brute force (`tests/unit/planning/test_endpoint.py::test_articulation_points_match_brute_force`, `::test_articulation_points_of_a_corridor_and_a_ring`). The exclusion itself is not tested directly; it rests on the construction. That a parking cell exists: **Not claimed** (G26) | `04` §5.6 |
| G45 | Learned controllers and their training: `stay` is never masked, so every mask is non-empty; MADQL's masked ε-greedy and PPO's masked sampling and arg-max never select a masked action; advantage and n-step recursions stop at termination and at truncation and never cross an auto-reset | **Guaranteed** (by construction). *Evidence:* that `stay` is never masked — *example test*, `tests/integration/test_marl_env.py::test_dict_api_and_masks` (the masked-selection property tests below set `stay` unmasked themselves, so they assume it rather than test it); masked selection — *property-tested* — `tests/unit/marl/test_madql.py::test_masked_epsilon_greedy_never_selects_masked`, `tests/unit/marl/test_madql_nstep.py::test_epsilon_greedy_never_returns_a_masked_action`, `tests/unit/marl/test_ppo.py::test_sampling_never_selects_a_masked_action`, `::test_masked_categorical_probabilities_and_entropy`; *tested* — `tests/unit/marl/test_rollout.py::test_gae_termination_cuts_and_bootstraps_zero`, `::test_gae_truncation_bootstraps_the_final_value_and_cuts`, `tests/integration/test_marl_env.py::test_vector_env_auto_reset_with_different_team_sizes` | §6; `04` §6, §7 |
| G46 | Time and space bounds of `04` §9, each with its stated type: worst case, amortised, expected under a named probability model (R), or conditional on an assumption (U) | **Guaranteed** for worst-case and amortised rows (derivations in the cited `04` sections; cited results for the ε-scaling auction and the Hungarian oracle); **Conditional** for expected and U-conditional rows. Not measurement claims: the comparison with measured scaling is `04` §9.1 (AC-8). RRT\* $O(n\log n)$: **Not claimed** (G9) | `04` §9 and the algorithm sections |

*Issue #8 traceability review.* G38–G46 record properties that `04` or §5 already stated as guaranteed but that had no entry here; G5 gained the tree-cost invariant stated in `04` §3.5; G36 was revised (above). Method and scope of the review: `verification-log.md` V-30. *Later refinement (V-32):* the evidence labels of G40, G43, G44 and G45 were narrowed to what their tests check: G40 and G43 rest on example tests; G44's exclusion of cut vertices rests on the construction, its routine being property-tested; G45's masked-selection tests assume, rather than test, that `stay` is never masked. The matching `04` labels of G17 and G19 now read Conditional. No status changed.
