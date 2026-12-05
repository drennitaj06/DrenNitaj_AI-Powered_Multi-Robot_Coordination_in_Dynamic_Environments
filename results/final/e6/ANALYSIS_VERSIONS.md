# E6 analysis versions

Raw records: `records.jsonl` (1 760 episodes), never modified. SHA-256 in `records.sha256`
(`c9809b47042bb39e2f5ca80a7dd58267720e45489be62847a1b589eec57187ae`), verified before and after
every analysis run.

| Directory | Version | Status |
|---|---|---|
| `analysis_v1/`, `figures_v1/` | v1, 2026-12-01 00:35 | superseded; kept for traceability |
| `analysis/`, `figures/` | **v2, 2026-12-01 (current)** | primary |

Changes v1 → v2 (analysis and documentation only; records, configurations, seeds, protocol
unchanged). Integrity, density and outcome sections of `analysis.json` are identical between
versions; `figures/e6_outcomes.csv` is byte-identical.

1. **C3, scaling intervals.** The exponent point estimates are unchanged (log–log least squares
   on Σ wall / Σ steps per N). Primary 95 % CI now resamples the 20 test seeds within each
   robot-count level independently (10 000 resamples, refit per replicate); sensitivity CI
   `*_joint` uses one seed draw shared by all levels; the v1 intervals (bootstrap over the 5 N
   points) are kept as `low_points` / `high_points`. Independently re-implemented and verified
   (8 of 8 rows within 0.02). New `figures/e6_scaling.csv`.
2. **C2, methodology and limitations** section in `tables.md`: descriptive only, no hypothesis
   tests; separate intervals are not paired tests; [1, 1] intervals; concurrent-load timing
   (10 single-threaded workers on 10 physical / 12 logical cores, other applications running);
   limited early-record comparison; exponent range N = 2–32; flow-time lower bound uses
   generator release times.
3. **C4, step time vs the 100 ms/step reference:** new table and data-driven statements
   (learned controllers with RRT* below 100 ms/step at N = 2, 4 and above from N = 8; baseline
   with RRT* below at N = 2–16 and above at N = 32; every A* configuration below). Explicitly
   not NFR-PERF-2 evidence.
4. **C5, robot-count figure note:** "one single-threaded worker process, 10 running
   concurrently"; 100 ms/step reference line; exponents with seed-level CIs in the note.
