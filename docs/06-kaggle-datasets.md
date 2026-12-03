# 06 — Kaggle Datasets: Research and Integration Plan

| Field | Value |
|---|---|
| Document role | **Source of truth for external data**: which Kaggle datasets are used, why, under which licence, and exactly how they enter scenarios and experiments. |
| Status | **Issue 7 scope decided 2026-12-01 (protocol Revision 4, A10–A13); gate completed 2026-12-01.** K2 NYC Taxi: **verified and integrated**. Gate technical PASS and fidelity PASS. The student accepted the competition rules on 2026-12-01; this is recorded as the student's statement, not an independent legal review. K3 Maze Dataset: **verified and integrated, with conditions**. Gate technical PASS; licence review **PASS WITH CONDITIONS** on 2026-12-02 (§6.1). K1 Olist and K4 Stanford Drone: **dropped from the current scope**, kept as documented fallbacks. |
| Verification status | **Checked (2026-12-01 to 2026-12-02):** the downloaded files passed the gate (§5.1; `results/data_gate/gate.md`; V-21 and V-23): K2, `train.zip` from the competition; K3, the 60 planned mazes, the sample file of 2026-11-30 and the full file listing. The student read and accepted the K2 competition rules. The K3 dataset page, its credited sources and the CC0 1.0 legal code were reviewed on 2026-12-02 (§6.1). **Not checked:** legal ownership of the underlying content (no independent legal review was made for either dataset); the K1 and K4 files (dropped, never downloaded). The 2026-11-17 metadata-only facts in §3 are kept as the original research record. |

---

## 1. Role of data in this project

No Kaggle dataset contains "multi-robot coordination" data with our grid semantics. The project's own surveys found no Kaggle-hosted multi-agent path-finding or warehouse-robot benchmark. The value of Kaggle data is therefore to make **scenarios realistic and diverse** in the dimensions the specification names:

| Scenario dimension | Synthetic default | Data-driven replacement |
|---|---|---|
| *Where* tasks appear (pickup/drop-off spatial distribution) | Uniform over free cells | Empirical origin–destination (OD) samples from real delivery and trip data |
| *When* tasks appear (arrival process) | Bernoulli/Poisson with constant rate | Bernoulli arrivals modulated by an empirical hour-of-week intensity profile (§4.3) |
| *How urgent* tasks are (priority) | Fixed categorical distribution | Priority derived from a real urgency proxy (promised delivery slack) |
| *What maps look like* | Random density, rooms, aisles | Externally generated maze maps (perfect and imperfect), d up to 150 (grids up to 301 × 301 cells) |
| *How dynamic obstacles move* | Random walk, patrol, bounce | (Conditional) correlated random walk calibrated on real pedestrian trajectories |

**Current scope (A10):** only the *where* and *when* rows (K2 NYC) and the *maps* row (K3) are implemented. The *how urgent* row (K1) and the *dynamic obstacles* row (K4) were dropped. Priorities stay synthetic, and obstacles keep the synthetic motion models.

Data enters through **distributions and maps**, not as training labels. This makes the integration genuine (real structure changes the difficulty and character of scenarios) without pretending the data is something it is not (assumption A-9 in `01-requirements.md`).

---

## 2. Evaluation criteria

Each candidate was scored on:

1. **Relevance**: does it inform a specific scenario dimension above?
2. **Structure and quality**: needed fields present (coordinates, timestamps), size and cleanliness.
3. **Licence**: academic, non-commercial use permitted; rules for derived data.
4. **Integration cost**: download size, preprocessing effort.
5. **Genuine contribution**: does it change experimental conclusions or just decorate?

---

## 3. Candidates and decisions

| # | Dataset (Kaggle) | Metadata facts (2026-11-17; labels as stated, not independently verified) | Decision |
|---|---|---|---|
| K1 | **Brazilian E-Commerce Public Dataset by Olist** — `kaggle.com/datasets/olistbr/brazilian-ecommerce` | Licence label **CC BY-NC-SA 4.0**. ~126 MB. Description: ~100 k real, anonymised orders 2016–2018, provided by Olist; multiple linked tables incl. orders with timestamps and a zip-code geolocation table. *Column names unverified.* | **Dropped (2026-12-01, A10)**: not needed for AC-9 with K2 + K3; documented fallback if K2 is not usable |
| K2 | **NYC Taxi Trip Duration**: source = Kaggle competition `kaggle.com/competitions/nyc-taxi-trip-duration`, file `train.zip` (`train.csv`, 1 458 644 trips; data page: 3 files, 89.91 MB zipped). The mirror `kaggle.com/datasets/yasserh/nyc-taxi-trip-duration` is **not** used | Data page licence: **"Subject to Competition Rules"**. Rules (read 2026-12-01) §7.A: after accepting the rules, the data may be used "for the purposes of the Competition", forum participation, "academic research and education, and other non-commercial purposes"; §7.B: no transmission, publication or redistribution to non-participants; no licence or ownership is granted. The mirror's CC0 label conflicts with §7.B and is not relied on. Original data: 2016 NYC TLC Yellow Cab records (NYC.gov terms; TLC disclaims accuracy) | **Selected and integrated (A11).** The student accepted the competition rules on 2026-12-01 (a statement, not an independent legal review). Raw and derived NYC data stay local and are never published |
| K3 | **🧩 Maze Dataset** — `kaggle.com/datasets/mexwell/maze-dataset` | Licence label **CC0: Public Domain**. ~197 MB. Description: 3 000 mazes (≈1 500 perfect, ≈1 500 imperfect), 10×10 to 150×150. *File format unverified.* | **Selected and integrated (2026-12-01, A10, A12); licence review PASS WITH CONDITIONS (2026-12-02, §6.1)**: only the files needed for E1-maze (d ∈ {10, 15, 31, 63, 100}, 10 per size) and the E7 maze pool (imperfect, d = 21, up to 10) are downloaded; observed format (2026-11-30): (2d + 1)² text grid, 1 = wall; each maze has its own d (10–150) |
| K4 | **Stanford Drone Dataset** — `kaggle.com/datasets/brendanalvey/stanford-drone-dataset` | ~72 GB total (videos + annotations). Kaggle licence label CC BY-SA 3.0, **but** the description states the original **CC BY-NC-SA 3.0**. Re-upload of Robicquet et al., ECCV 2016. | **Dropped (2026-12-01, A10)**: fallback documented — the synthetic dynamic-obstacle models (random walk, patrol) remain; no calibration against real pedestrian motion |
| K5 | Swiggy-Warehouse-Level-Picklist-Optimization — `kaggle.com/datasets/abhaygupta619/swiggy-warehouse-level-picklist-optimization` | Uploader's licence label Apache 2.0. Anonymised hackathon data; columns include zone, bin rank, priority. | **Rejected** |
| K6 | Logistics Warehouse Dataset — `kaggle.com/datasets/ziya07/logistics-warehouse-dataset` | Synthetic, ~3 200 records, no timestamps. | **Rejected** |
| — | MovingAI grid benchmarks (Sturtevant, 2012) | Not found on Kaggle. Hosted by the Moving AI Lab. | **Not a Kaggle source**: optional external cross-check only |

### 3.1 Justification of decisions

The justifications below were written before the download, from the dataset descriptions. The gate results and the decisions of 2026-12-01 are in §3 and §5.1.

- **K1 Olist (dropped, A10; kept as the fallback rationale).** If the described fields exist as expected, it is the only candidate with a *real urgency signal*. Each order would have a purchase timestamp and a promised (estimated) delivery date, so *slack* = promised − purchase gives a priority proxy. It would also provide seller → customer OD pairs, mapping to pickup → drop-off, and purchase-time patterns for arrivals. The licence label (CC BY-NC-SA 4.0) indicates academic non-commercial use is permitted; full terms are reviewed at the gate. We do not redistribute derived data (§4.1).
- **K2 NYC Taxi (selected and integrated).** As described, it has dense, timestamped pickup and drop-off events with coordinates within one city. That suits estimating a time-varying arrival intensity $\lambda(t)$ and an intra-city OD distribution with spatial hotspots. Hotspots create *contention*, where coordination and priority matter. The mirror's CC0 label conflicts with the competition rules (§7.B) and is not relied on. The source is the competition's `train.zip` (A11).
- **K3 Maze Dataset (selected and integrated).** Independently generated maps with very different topology from our generators: long corridors, dead ends, and loops in the imperfect mazes. These are the conditions where A\* and RRT\* are expected to differ most (hypothesis H1). External maps reduce the risk that our own generator favours one planner.
- **K4 Stanford Drone (dropped, A10).** Real pedestrian motion would ground the dynamic-obstacle model. However, the dataset is 72 GB and only the small annotation files are needed. Its licence labelling is inconsistent, so we must assume the stricter NC-SA terms. It will be used **only if** annotation files can be downloaded individually (`kaggle datasets download -f <file>`), and only as aggregate statistics with attribution. Otherwise the synthetic motion models remain, and this fallback is documented.
- **K5 Swiggy (rejected).** No geometry (bins are ranks within zones, not coordinates), so it cannot inform spatial distributions. Redistribution rights of the original hackathon data are unclear.
- **K6 (rejected).** Synthetic data adds no realism over our own generators.

---

## 4. Integration design

### 4.1 Pipeline

```text
data/raw/<dataset>/...          (downloaded by the student; git-ignored)
        │  python -m robocoord data prepare <dataset>      (deterministic, seeded, logged)
        ▼
data/processed/<dataset>/       derived files: histograms, OD samples, .map files (git-ignored)
data/manifests/<dataset>.json   provenance manifest (committed): source URL, licence label and
                                terms reviewed, download date, raw-file SHA-256 hashes, row counts,
                                filters, parameters, processed-file hashes
        ▼
scenario samplers (src/robocoord/scenario + data/)  →  ScenarioSpec  →  engine / training / experiments
```

**Repository policy (decision 8, ADR-9).**
- **Raw and derived datasets are not committed by default**: `data/raw/` and `data/processed/` are git-ignored.
- Committed: the acquisition instructions (§5), the preprocessing code, the manifests, attribution (§6), and small **synthetic** test fixtures (`tests/fixtures/data/`). Fixtures contain invented rows in each dataset's schema, not real records.
- Anyone with the raw downloads can regenerate the processed files deterministically, and the manifests' hashes confirm identical results.
- Redistribution of any derived data is considered only after the dataset's licence and terms are verified, and only with the student's explicit approval. CC BY-NC-SA sources (K1, K4) would require share-alike licensing and attribution.
- Consequence: data-driven experiments (E1 maze maps, E7) run locally, not in CI. CI uses only synthetic fixtures.

### 4.2 Spatial mapping (K1, K2): coordinates → grid cells

1. Restrict to a coherent region. For NYC this is the study box R = {λ ∈ [−74.03, −73.90], φ ∈ [40.70, 40.88]} (protocol §7.2), a coarse rectangle around Manhattan. (Olist, dropped: São Paulo municipality.) Drop rows with missing or out-of-range coordinates.
2. Project with a local equirectangular projection: $X = R\,\Delta\lambda \cos\varphi_0$, $Y = R\,\Delta\varphi$. Over a city-sized region the error is negligible for our purpose.
3. Clip to the 1st–99th percentile box to remove outliers, then apply the affine map onto $[0, W) \times [0, H)$ and floor to cells.
4. If the cell is an obstacle, snap to the nearest free cell by BFS. The snapping distance is recorded as a quality statistic.
5. Pickup and drop-off may not coincide after discretisation; such samples are re-drawn.

In E7 the NYC tasks are placed on the 32 × 32 maps of the synthetic `full` family (protocol §8.1). The data determines where and when demand appears, not the street layout.

### 4.3 Temporal mapping: arrivals

- **Profile:** an hour-of-week intensity $\hat\lambda(h)$, $h \in \{0, \dots, 167\}$, from the pickup timestamps of the filtered NYC rows. It is the count per hour-of-week divided by their mean, so mean $\hat\lambda = 1$, with **no smoothing**.
- **Simulation (protocol Revision 4 §8.2–§8.3, frozen):**
  - one Bernoulli arrival trial per step $t = 0, \dots, 200$, with $p_t = \min(1, r\,\hat\lambda(w(t)))$, $r = 0.05$ and $w(t) = (h_0 + \lfloor t/50 \rfloor) \bmod 168$;
  - the start hour-of-week $h_0$ is uniform per scenario, and 50 steps equal 1 simulated hour;
  - a mandatory cap guard refuses to generate unless $\max \hat\lambda \le 1/r = 20$. For NYC, $\max \hat\lambda = 1.7294$.
- **Magnitude:** matched to the synthetic family's rate (10.05 expected arrivals per episode, averaged over $h_0$), so E7's families differ only in where and when tasks appear. The utilisation calibration $\lambda_0 = u \cdot N / \bar s$ of the original design was **not adopted**. The *shape* comes from the data; the *magnitude* is fixed by the synthetic family. Results state this.

### 4.4 Priority mapping (K1; dropped, A10; fallback design only)

- Slack $\sigma$ = `order_estimated_delivery_date − order_purchase_timestamp` (days). The exact column names are verified at download.
- Priority levels by slack terciles: shortest third → $\pi = 3$, middle → 2, longest → 1. Tercile boundaries are stored in the manifest.
- For K2 there is no urgency signal. Priority uses the configured synthetic distribution, and this is stated in K2 scenario descriptions rather than invented from unrelated fields. NYC: initial tasks uniform over 1–3; arrivals with probabilities (0.5, 0.3, 0.2) (protocol §8.2).

### 4.5 Maps (K3)

- **Source encoding (verified):** space-separated 0/1 text, with 1 = wall and shape $(2d+1) \times (2d+1)$. Converted to MovingAI `.map` (walls `@`, open `.`) by `robocoord data prepare mazes` (`data/mazes.py`). The converted maps stay in `data/processed/` (git-ignored).
- **Selection (protocol Revision 4 §9, A12; `data/prepare.py`, `_pick`):** for each requested d and kind, the files are chosen from the listing's maze indices of that d and kind, sorted ascending, by `np.random.default_rng([seed, d_act, k]).choice(len(pool), size=want, replace=False)`, with `seed = 33000` (`configs/data/fidelity.toml`, `[mazes] selection_seed`), `d_act` the actual d (equal to the requested d; 0 substitutions), `k = 0` for perfect and `k = 1` for imperfect, `want = 5` per kind for E1-maze (d ∈ {10, 15, 31, 63, 100}) and `want = 10` for the E7 pool (imperfect, d = 21). The plan (`data/manifests/mazes_plan.json`) records the rule; `data/processed/mazes/selection.json` records the selection, and the manifest stores both SHA-256 values. Per scenario σ, E7 takes the maze `np.random.default_rng([zlib.crc32(b"issue7-maze-map"), σ]).integers(10)`.
- **Counts:**
  - **Planned:** 60 files: E1-maze 50 (25 perfect + 25 imperfect) and the E7 pool of 10 imperfect.
  - **Downloaded:** 61, the 60 planned plus `imperfect_maze/maze0_dim52.txt`, the single sample inspected on 2026-11-30 before the plan (protocol §7.7). That extra sample is converted but used by no experiment.
  - **Converted:** 61, with 0 failures and every free space connected.
  - **Used by experiments:** 60 (E1-maze 50, E7 pool 10, no overlap).
  - **Gate:** 60/60 planned files present and valid.
- Validation: the free space is connected (perfect mazes) or the largest component is used; the converted map round-trips through our loader.
- **What the maze data is:** synthetic, procedurally generated evaluation maps, used as static environments for the path-planning and coordination experiments E1-maze and E7. It is not real-world robot navigation data and not reinforcement-learning training data; no policy is trained on it.

### 4.6 Dynamic obstacle calibration (K4): dropped (A10), not implemented

- From annotation tracks, compute per-agent speed and heading-change distributions, converted to grid units at the scenario's cell scale.
- Fit a *correlated random walk*: per-step move probability $p_{\text{move}}$ and probability $p_{\text{turn}}$ of changing direction, by maximum likelihood on discretised tracks.
- Use as a fourth obstacle motion model ("data-driven"), alongside random walk, patrol and bounce.

### 4.7 Fidelity validation (X-8 tests and E7)

A data-driven generator is accepted only if generated scenarios reproduce the source distributions within tolerance. Frozen definitions are in protocol Revision 4 §7; the constants are in `configs/data/fidelity.toml` (SHA-256 `725382ad…`).

| Check | Definition | Pass rule |
|---|---|---|
| Arrivals (K2) | D = max over the 24 hour-of-day bins of \|F_sim − F_src\|: the KS distance used as an effect size, with no p-value | D ≤ 0.05 |
| Spatial (K2) | Pearson r between the 64 block shares (8 × 8 blocks of 4 × 4 cells) of sampled and source pickups | r ≥ 0.90 and split-half noise ceiling r_ceil ≥ 0.95 |
| Priority (K1) | Not applicable (dropped) | — |
| Maps (K3) | Conversion validity | No statistical threshold |

**Results** (recorded in the verification log):
- K2 PASS: D = 0.01174, r = 0.99994, r_ceil = 0.99997 (`robocoord data fidelity nyc-taxi`, V-21).
- K3 conversion valid for all 61 downloaded files: the 60 planned plus the 2026-11-30 sample (V-23).

---

## 5. Acquisition procedure (performed by the student)

Kaggle downloads require the student's own Kaggle account. Claude never handles Kaggle credentials.

**The procedure used (2026-11-30 to 2026-12-01).** Commands run from the repository root.

**K2 NYC.** After personally accepting the competition rules, the student placed `train.zip` of the competition `nyc-taxi-trip-duration` in `data/raw/nyc-taxi/`. Its SHA-256 `e645f157…9456` is recorded in the manifest. The `yasserh/nyc-taxi-trip-duration` mirror is **not** used (A11).

**K3 mazes: only the planned files, never the full dataset.**
1. The 15 saved text pages of the dataset's Kaggle file listing are in `data/raw/mazes/listing/`. The metadata record `data/raw/mazes/dataset-metadata.json` is in the format written by `kaggle datasets metadata`.
2. Write the plan and the download script:

   ```bash
   python -m robocoord data plan-mazes --listing data/raw/mazes/listing
   ```

3. The student runs the generated script. It downloads each planned file with the Kaggle CLI, validates it, and stops at the first failure:

   ```powershell
   powershell -ExecutionPolicy Bypass -File data\raw\mazes\download_selected.ps1
   ```

**Preparation:**

```bash
python -m robocoord data prepare mazes
```

```bash
python -m robocoord data select-mazes --plan data/manifests/mazes_plan.json
```

```bash
python -m robocoord data prepare nyc-taxi
```

```bash
python -m robocoord data fidelity nyc-taxi
```

**Verification gate** (read-only on the data). Re-runs write to a new folder so that the 2026-12-01 report in `results/data_gate/` is kept:

```bash
python -m robocoord data gate --raw data/raw --out results/data_gate/rerun
```

`configs/scenarios/data_maze.toml` and `data_nyc.toml` need the processed files. They refuse held-out test seeds.

### 5.1 Verification gate (first task of Issue #7)

For each provisionally selected dataset, before any integration code depends on it:

1. **Licence and terms:** read the dataset page's licence section and any linked terms (and, for K2, the original competition's data rules). Record the exact text or link in the manifest. If use for an academic project is not clearly permitted, drop the dataset.
2. **Files and schema:** list files, sizes, columns and dtypes. Confirm that the fields required by §4 exist:
   - K1: purchase timestamp, estimated delivery date, seller and customer zip prefixes, geolocation table;
   - K2: pickup/drop-off timestamps and coordinates;
   - K3: an encoding convertible to occupancy grids.
3. **Suitability:** check value ranges, missing-value rates, and whether the proposed proxies are meaningful. For K1: is the slack distribution non-degenerate? For K2: are coordinates dense enough inside the chosen bounding box?
4. **Record** the findings in this document, replacing "provisional" with "verified" or "dropped", and in the verification log.
5. If fewer than two datasets pass, select replacements from the §3 candidates or new research, with the student's approval, before continuing (acceptance criterion AC-9).

**Result (2026-12-01):**
- K2: technical PASS.
- K3: technical PASS, with 60/60 planned files valid (`results/data_gate/gate.md`, kept as written that day).
- K1: metadata only (dropped).

Licence and terms:
- K2: under the competition rules (§3).
- K3: PASS WITH CONDITIONS (§6.1). From V-23 onward the gate reads K3's review status from the manifest (`licence.review`), separately from the technical result.

---

## 6. Attribution and licences (to be included in the final README)

| Source | Licence (as labelled) | Attribution |
|---|---|---|
| Olist, *Brazilian E-Commerce Public Dataset by Olist*, Kaggle (dropped from the current scope; listed only if reinstated) | CC BY-NC-SA 4.0 | Olist; Kaggle dataset `olistbr/brazilian-ecommerce` |
| NYC Taxi Trip Duration (Kaggle competition `nyc-taxi-trip-duration`) | Subject to the competition rules (academic, non-commercial use; no redistribution) | NYC Taxi & Limousine Commission (2016 Yellow Cab trip records); Kaggle competition *New York City Taxi Trip Duration* |
| Maze Dataset | CC0 1.0 (declared by the uploader; review PASS WITH CONDITIONS, 2026-12-02, §6.1) | Kaggle dataset `mexwell/maze-dataset`, Version 2. Perfect-maze generator: M. Gold, *Python's Path Through Mazes: A Journey of Creation and Solution*, Medium, 2023. The uploader credits this source; no reuse licence was identified for the code, which the project does not use |
| Stanford Drone Dataset (dropped; listed only if reinstated) | Treated as CC BY-NC-SA 3.0 | A. Robicquet, A. Sadeghian, A. Alahi, S. Savarese, *Learning Social Etiquette*, ECCV 2016 |

### 6.1 K3 licence review (2026-12-02)

**Verdict: PASS WITH CONDITIONS.** Evidence review prepared by Claude (AI assistant) on 2026-12-02; PASS WITH CONDITIONS conclusion accepted by the student on 2026-12-02; not an independent legal review. Recorded in the `licence` block of `data/manifests/mazes.json` (V-23).

- **Licence:** CC0 1.0 is the uploader's declared licence for the downloadable maze files. The declaration is attributable to the uploader; ownership of all underlying content has not been independently established. CC0 waives only rights the affirmer holds, and disclaims responsibility for clearing other people's rights (CC0 1.0 legal code, Statement of Purpose and §4).
- **Scope:** the 3 000 `.txt` files of Version 2 (1 500 perfect, 1 500 imperfect); the full listing contains no other file type. Not covered: the generator code shown in the description, and the cover image (credited to Mitchell Luo on Unsplash, Unsplash License), which is a page asset and not one of the downloadable files.
- **Generator code:** the perfect-maze code is attributed by the uploader to M. Gold's Medium article (2023) and matches it almost line for line. The imperfect-maze code reuses it and adds a wall-removal step that the uploader states they wrote; this cannot be verified. No reuse licence was identified for this code, and its licensing is not resolved. The project uses only the maze layouts, as data, and does not copy or redistribute the code.
- **Local inspection:**
  - All 25 downloaded perfect mazes (all E1-maze) are spanning trees.
  - 31 of the 36 inspected imperfect mazes provably exceed the documented default wall-removal share of 5%; the remaining 5 are undetermined by the bound used. Breakdown: E1-maze 23 of 25; E7 pool 7 of 10; unused 2026-11-30 sample (`maze0_dim52`) 1 of 1.
  - The finding applies only to these 36 inspected files, not to the full dataset. The parameter actually used is undocumented. The manifest's licence block states the same finding conservatively as "at least 30"; the exact recount (V-23) establishes 31.
- **Use:** synthetic, procedurally generated evaluation maps, serving as static environments for the E1-maze and E7 path-planning and coordination experiments. They are not real-world robot navigation data and not direct RL training data.
- **Conditions:** raw and processed maps stay local and are not redistributed; cite the dataset and credit Gold's article; describe the data as above.
- **Evidence:** the pre-review manifest is preserved byte-identically (`results/data_gate/evidence/mazes-manifest-original.json`, SHA-256 `b12ea762…`, V-22). The amended manifest is `168c0d81…`. Earlier experiment records cite `b12ea762…` and are not rewritten.

---

## 7. Sources consulted during research

- Kaggle dataset pages and metadata for K1–K6 (URLs in §3), accessed 2026-11-17.
- The Kaggle competition rules of `nyc-taxi-trip-duration`, read 2026-12-01.
- The Kaggle page of `mexwell/maze-dataset` (Data Card, metadata, version history, Code tab), M. Gold's Medium article and Medium's Terms of Service, the CC0 1.0 legal code and deed, and the Unsplash photo page and Unsplash License, all accessed 2026-12-02.
- R. Stern et al., *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks*, SoCS 2019 (arXiv:1906.08291), for the MovingAI MAPF benchmark context.
- N. Sturtevant, *Benchmarks for Grid-Based Pathfinding*, IEEE TCIAIG 2012.
- A. Robicquet et al., *Learning Social Etiquette: Human Trajectory Prediction in Crowded Scenes*, ECCV 2016.
