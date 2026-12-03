# E5 analysis versions

Raw records: `records.jsonl` (9 750 episodes), never modified. SHA-256 in `records.sha256`
(`ed80063a8294ec4e2ed1ec37fd3b14c49dd8124b16bd16465c82d970386afb8a`), verified before and after
every analysis run.

| Directory | Version | Statistical unit | Status |
|---|---|---|---|
| `analysis_v1_episode_level/` | v1, 2026-11-30 | episode pair (300 per comparison, treated as independent) | superseded; kept for traceability |
| `figures_v1/` | v1 figures | episode bootstrap | superseded; kept for traceability |
| `audit/` | audit, 2026-11-30 | episode pair vs seed cluster (sensitivity computation) | the findings that motivated v2 |
| `analysis/` | **v2, 2026-12-01 (current)** | **test seed (50)**: cluster bootstrap, Wilcoxon on seed means, Holm per metric family | primary |
| `figures/` | v2 figures | seed-cluster bootstrap | current |

Changes v1 → v2 (analysis only; protocol, configurations, seeds and records unchanged):

1. Primary inference uses the test seed as the unit (`docs/05` §B.3 "resample seeds"): the three
   dynamics levels of a seed share map and scheduled tasks and both allocators share the instance.
   The v1 episode-pair statistics are reproduced exactly as the `*_ep` sensitivity columns
   (verified: 1 188 values identical).
2. Flow time is labelled `flow_time_delivered_only` everywhere, reported with a lower bound over
   all released tasks (`flow_time_lb_all_released`); comparisons with a side below 0.95
   completion carry a `caveat`.
3. H4 wording corrected (resolver-matched comparison; blocked moves not measured).
4. Holm family sizes (`holm_m`) stated in every tested table.

Significance changes (Holm α = 0.05 or CI excluding 0), v1 → v2: listed in `analysis/tables.md` §9.

## v2 documentation update (2026-12-01, audit C1 and C2)

Previous v2 outputs preserved in `analysis_v2/` and `figures_v2/`. No number changed:
`analysis/analysis.json` and every figure CSV are byte-identical to `analysis_v2/` and
`figures_v2/`; only text changed.

- **C1:** the conflicts-figure note and the H4 text now state that the engine's arbiter runs for
  every controller and resolves each proposed conflict before motion (physical collisions 0),
  and that under OFF the deadlock resolver is off for both the reference follower and the
  learned controllers (on for the baseline), so H4 is resolver-matched.
- **C2:** the tables header states that the all-released-task flow-time lower bound also uses
  scheduled release times regenerated from the scenario generator.
