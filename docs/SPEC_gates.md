# SPEC: the feasibility gates (`src/gates.py`, T-6)

Written 2026-12-05 (S18). **Status: approved 2026-12-08: the owner took the recommended option in every §10 choice. Built as `src/gates.py` (T-6); amended 2026-12-23 after the audit (`docs/FINDINGS_event_study_gates.md`): G2's reference, G4's windows, placebo spacing, G3's block similarity, the last year-built band.** It turns the gates in `docs/SPEC_event_study.md` §7 into a build: what each gate computes, on which accounts, against which placebo band, and what it must never compute. The design choices of the event study itself (rings, comparison group, headline rolls, G1's ±3 points) are locked in `docs/DECISIONS.md` and are not reopened here.

**Read this before** building or changing `src/gates.py`, and before the event-study plan (T-7), which reuses its estimator and placebo draws.

Tags as in `docs/SCOPE_research.md`: *[measured]* was computed this session with a scratch script on the linked panel (`data/processed/`, built 2026-12-05) and the stations of PR #32; *[inferred]* is reasoning, untested.

## 1. What the gates module does

It reads the linked panel (`panel.parquet`, `accounts.parquet`), `data/stations.csv`, `data/events.csv`, and four inputs that do not exist yet (§6). It writes the gate results to `output/gates/`. It answers, per line and property group, the five questions of spec §7 and nothing else. **It computes no treated-ring estimate for any after-year roll** (§2).

It reuses `load_stations`, `ring_expr` and `dist_m` from `src/profile_panel.py` by import, and `src/events.py` for every roll it relies on. The estimator and the placebo draws are written so T-7 can import them unchanged.

## 2. Blinding

Spec §7 says the gates come before any treated after-year estimate is looked at. A promise in prose is not enough, so the module enforces it:

- The treated rings' outcomes are read for the before-years and the reference roll only: 2012–2016 for both lines. G4's airport accounts are not in a treated ring.
- Placebo draws and comparison accounts use every roll 2012–2023. They are not treated.
- **Guard:** a test perturbs every treated-ring account's `assessed_value` in 2017–2023 and asserts every output file is byte-identical.

The before-years and reference roll are not typed. They are read from `data/events.csv` through `src/events.py`: the reference is the roll before the study event's first affected roll (`metro_open_restricted` and `vlse_groundbreaking` both give 2017, so the reference is 2016). A guard checks the result equals spec §3's statement.

## 3. Shared machinery

### 3.1 Sample

- Accounts with `group_fixed` in `res_house_like` or `res_condo_unit`, present in the 2012 roll, and placed (`unplaced` false). An account that first appears after 2012 has no 2012 value to weight on (§3.3), so it is left out and counted.
- **The Metro Line is judged on `res_house_like` only** (2026-12-23, `LINE_GROUPS`): 364 of its 659 treated condos would be compared with fewer than 10 distinct points. Its pretend stations are drawn from house-like accounts only. Its condos stay in the accounting and in `thin_cells`.
- Rings are `ring_expr` on the fixed position and `neighbourhood_fixed`, so downtown and the downtown-edge rule apply exactly as in the profile.
- **Beside the tracks:** accounts whose fixed position is within the §10.7 distance of the track geometry (`8r95-rjy4`) are left out of every gate estimate and counted, as they will be left out of the headline (spec §5, houses only; the condo guides have no LRT term, so condos are not flagged).
- **Flagged accounts** (spec §4): not present in every roll 2012–2023, a `gap`, `linked_by_legal`, or `year_built_changed`. They stay in. Each gate estimate is also computed without them and reported beside it (§10.3).
- **Airport side:** the Metro Line's comparison accounts are those within 1,600 m of the former airport (§10.8), because nearly every treated account is (2026-12-23). The rest are labelled `not_airport_side` in `ring_metro_line` and counted. This applies to G2 and G3 and to the headline (T-7). G4 compares against the `not_airport_side` accounts. The report counts, per line and group, the treated accounts compared with fewer than 10 distinct points (`thin_cells`).
- **Market area:** comparison accounts must share the treated accounts' market area and submarket (`docs/DECISIONS.md`, 2026-11-16). This needs T-1's membership table (§6).

### 3.2 Estimator

For a ring *r*, a roll *t* and the reference roll 2016:

> β(r, t) = weighted mean over ring accounts of [log value(t) − log value(2016)] − weighted mean over comparison accounts of the same.

Only accounts present in both *t* and 2016 enter. On a balanced panel this is exactly the ring × year coefficient of the spec §6 model (account effects, year effects, ring × year terms). The panel is nearly balanced: 98.6% of 2012 house-like accounts are present every year to 2023 (`docs/SPEC_panel_linker.md` §2.1). It needs only polars, with no new dependency (§10.2).

The per-account log changes against 2016 are computed once into one wide table (one row per account, one column per roll). Each placebo draw is then a distance computation and a weighted group mean on about 310,000 rows, not a pass over the 5.9-million-row panel.

### 3.3 Weights

Spec §5: comparison accounts are weighted so their mix of 2012 value band and year-built band matches the ring's.

- **Value bands:** quintiles of the ring's own 2012 assessed values, per line and group.
- **Year-built bands:** before 1946, 1946–1960, 1961–1975, 1976–1990, 1991 and later, unknown. Accounts built in 2012 join the last band; they show no partial-assessment jump (approved 2026-12-23).
- Comparison weight in a cell = the ring's share of accounts in that cell ÷ the comparison group's share. A ring account in a cell with no comparison account is left out of that estimate and counted.
- Weights are set separately for each ring and for each placebo draw, against its own comparison group.

### 3.4 Placebo draws

Spec §6: pretend stations, the same model, and the middle 95% of the estimates as the placebo band.

- A draw for a line has as many pretend stations as the line has stations outside the downtown edge: Metro 2, Valley Line SE 9.
- **Each pretend station stands in for one real station and is drawn from the same kind of neighbourhood** (§10.4). Kinds come from the City's Mature Neighbourhoods list (`gnzw-67i5`, 111 names; 109 match `neighbourhood_fixed`) *[measured]*.
  - Kingsway, NAIT and six Valley Line SE stations (Davies to Muttart) have 97–100% of the accounts within 800 m in mature neighbourhoods.
  - **Mill Woods, Grey Nuns and Millbourne/Woodvale have none** (2,021, 1,700 and 1,655 accounts within 800 m). A mature-only pool would never resemble them.
- A pretend station is the fixed position of a randomly drawn sample account (§3.1) in a neighbourhood of the right kind. That puts pretend stations where people live, at the density they live in.
- **Exclusions:**
  - Each pretend station is more than 1.6 km from every real station open or under construction in 2012–2023, including the exclusion-only Valley Line West and Capital Line South stops (PR #32).
  - Pretend stations in one draw are at least 800 m apart, so their inner rings do not merge.
  - A draw that fails these is redrawn. The redraw count is reported.
- **Spacing** (2026-12-23): no two stations in a draw are farther apart than the real line's own two farthest core stations (Metro 977 m, Valley Line SE 9.2 km). Stations scattered over the city average out local shocks that a real line's neighbouring stations share, which makes the band too narrow. They are placed one at a time in random order.
- **Metro Line draws mirror the airport side** (2026-12-23): the airport's outline is moved and turned with the pretend stations, and their comparison group is cut to within 1,600 m of it, as the real one is. Real airport-side accounts are in no Metro draw, because the real estimate cancels the closure and its band must not hold it. G4's band keeps the whole 1.6–5 km comparison group, as G4 does.
- Each draw's comparison group follows the same rule around its pretend stations (1.6–5 km, more than 1.6 km from any real station, same market area), with weights set as in §3.3.
- 1,000 draws per line and group, with a fixed seed. The report gives the band from the first 500 beside the band from all 1,000, so its stability shows.
- **Room** *[measured]*: 64 mature neighbourhoods have accounts more than 1.6 km from every station, holding 35,370 house-like and 6,795 condo accounts.

## 4. The gates, as computed

| Gate | Computed as | Pass rule |
|---|---|---|
| **G1 Precision** | For the 0–800 m ring: the placebo distribution of the headline (mean of β for 2022 and 2023), per line and group. | Both ends of the middle 95% lie within ±3 percentage points (§10.5). |
| **G2 Before-years** | β for the 0–800 m ring in each before-year, per group, against the last roll before the line's G2 event: Metro 2012–2015 against 2016; Valley Line SE 2012–2013 against **2014**, with 2015 and 2016 reported as "after funding" (2026-12-23). Against 2016, a funding effect would sit in the reference and show, reversed, in the judged years. The same statistic over the placebo draws. | **One joint test per line and group** (§10.6): the largest absolute judged β lies within the 95th percentile of the placebo draws' largest absolute judged β. Each year's own band and the 0–400 and 400–800 m rings are reported beside it. A pass is weak evidence: a drift too small to fail can keep growing (T-7 reports how large it would have to be). |
| **G3 Granularity** | The yearly log change of each account for the before-year pairs 2012→2013 … 2015→2016, over the line's rings to 1,600 m and its comparison accounts. The share of its variance that lies within neighbourhood × group × pair cells. | Reported. Below 20%, rings 0–400 and 400–800 are merged and no distance gradient is published. A share of 20% or more **does not support a gradient by itself**: it also counts renovations and corrections. The similarity of accounts at different points in the same 200 m block (−1 to 1, 0 is none; changes clipped at the 1st and 99th percentiles; units at one point are not paired, because a building's units are reassessed together) is reported beside it (2026-12-23). |
| **G4 Airport** | Accounts 0–1,600 m from the former airport boundary (§10.8) and more than 1,600 m from every real station of any line (2026-12-23; before, Metro Line stations only), against the accounts that meet the Metro Line's comparison rule but lie outside the airport zone (`not_airport_side`), over two windows (2026-12-23): β for 2015 and 2016 against 2014, the last roll before `airport_closes`; and the **headline** (mean of 2022 and 2023) against 2016. By the ramp, the first window can show only about 12% and 32% of a closure effect, and the headline carries all of it. Band: the Metro placebo draws' 0–1,600 m ring on the same rolls and reference, with neither the ring nor its comparison group holding accounts within 1,600 m of a real station or of the airport: the band must not contain the effect it tests for. | None of the three lies outside its band, per group. |
| **G5 Composition** | The share of flagged accounts (§3.1) in the 0–800 m ring, per line and group. | At most 15%; above that, every published estimate carries the flag. |

What follows from the results is spec §7's list. **A G4 failure alone no longer drops the Metro Line: it adds an airport warning** (2026-12-23). A window with no estimate or no band is marked not `estimable`; that is not a failure to act on, and it returns to the owner.

**Preview of G5** *[measured; stations of PR #32, accounts present in 2012, no market-area rule, no beside-the-tracks exclusion]*:

| Line | Group | 0–400 m accounts (flagged) | 400–800 m accounts (flagged) | 0–800 m flagged |
|---|---|---|---|---|
| Metro | house-like | 81 (18.5%) | 649 (8.9%) | about 10% |
| Metro | condo | 241 (0%) | 418 (15.3%) | about 10% |
| Valley Line SE | house-like | 2,143 (5.9%) | 4,392 (7.5%) | about 7% |
| Valley Line SE | condo | 1,064 (0.6%) | 2,309 (0%) | under 1% |

The Metro Line's 0–400 m house-like ring holds 81 accounts in 2 neighbourhoods. That is the size spec §7's "honest expectation" warned of.

## 5. What it does not decide

Anything about after-year treated estimates, the event-study chart, dollar figures or the map: those are T-7 and T-9. Whether Valley Line SE's opening point (current roll) is shown: no gate applies (spec §2).

## 6. Inputs that do not exist yet

| Input | Source | Needed by |
|---|---|---|
| Neighbourhood → market area and submarket | T-1 (map images in `2026_RES_Improved.pdf`) | G1, G2, G4 (every comparison group) |
| Track geometry | `8r95-rjy4` | Beside-the-tracks exclusion in every estimate |
| Mature neighbourhood names | `gnzw-67i5` | Placebo draws (G1, G2, G4) |
| Former airport boundary | `xu6q-xcmj` (2019 neighbourhood boundaries): the one polygon `descriptiv` = "Blatchford Area". The 2019 set has no "Edmonton Municipal Airport" polygon. The panel's 41 accounts under that name are all commercial, first on the 2012 roll, and all lie inside the Blatchford Area polygon (checked 2026-12-11), so the one polygon covers them. `AIRPORT_NAMES` in `src/gates.py` | G4 |
| Valley Line West and Capital Line South stops | PR #32 | Placebo exclusions and comparison groups |

The three open datasets are small. They are added to `src/download_assessments.py`, which already fetches `fhxi-cnhe` and `dkk9-cj3x`, with manifest entries. That is a change to an existing module, not a new one.

**G3 and G5 need no comparison group.** They can run before T-1 is done (§10.1).

## 7. Guards (tests first)

Each is turned red by putting its bug back before it counts.

- **Blinding:** perturbing treated-ring values in 2017–2023 leaves every output byte-identical (§2).
- Before-years and reference come from `data/events.csv` and equal spec §3's statement.
- On a balanced fixture, the estimator equals the ring × year coefficient worked by hand. An account missing in *t* or 2016 is left out of β(r, t) and counted.
- Weights: on a fixture, the weighted comparison mix equals the ring's mix. A ring cell with no comparison account is counted and dropped, never silently.
- **Placebo:**
  - every pretend station is more than 1.6 km from every real station, at least 800 m from the others in its draw, and in a neighbourhood of its real station's kind;
  - the same seed gives the same draws.
- **G2 joint test:** on fixtures, a line whose largest before-year β is above the placebo draws' 95th percentile fails, and one below passes.
- **G2 reference:** a funding shift from the 2015 roll leaves the judged years at zero and shows in 2015 and 2016.
- **G4 headline:** an airport effect that starts after 2016 fails the gate.
- **Airport side:** no account away from the airport enters a Metro Line estimate.
- **Moved zone:** it keeps its place beside the pretend stations, and accounts outside it do not enter a Metro Line draw.
- **G4 band:** an airport effect or a real station's effect never enters it, and an airport-side account near another line's station is not in G4.
- **Block similarity:** never above 1, and pairs at one point do not count.
- **Spacing:** no pretend set is wider than its real line.
- **Market area:** a comparison account in another market area never enters. While T-1's table is missing, G1, G2 and G4 stop with a named error, never a silent fallback.
- **Reconciliation:** every sample account is counted once per line in the report, in a ring, in the comparison group or under a named exclusion.

## 8. Outputs and cost

- `output/gates/` (gitignored):
  - `gates_report.md`: one table per gate and line, with the pass/fail line and every exclusion count;
  - `placebo_draws.parquet`: one row per draw, with its stations and statistics, for T-7 to reuse;
  - the per-gate CSVs.
- Once the owner has seen it, the verdict table is copied into a new section of this spec, so it is on record.
- **Cost** *[inferred]*: the wide table is about 310,000 rows. About 4,000 draws (2 lines × 2 groups × 1,000), at well under a second each, should take minutes. RAM should stay below the linker's 5.6 GiB, since only the panel's 2012–2023 rows for the two groups are read.

## 9. Rows owed on approval

- **`docs/DECISIONS.md`:** one row per §10 choice that operationalises a locked rule (estimator, gate sample, placebo design, G1 reading, G2 joint test, beside-the-tracks distance, airport boundary). Each is `[unverifiable]` until §7's tests exist, then cites them.
- **`docs/ASSUMPTIONS.md`:** the beside-the-tracks distance stands in for "abutting or across a road or lane" (UNVERIFIED); the 2019 neighbourhood polygon stands in for the airport's boundary.
- **`TODO.md`:** T-6 points here. If §10.1 is chosen as recommended, T-6 splits into a build-and-partial-run step and a full-run step after T-1.

## 10. The owner's choices

**Answered 2026-12-08: the recommended option in all eight.** The rows are in `docs/DECISIONS.md` (2026-12-08) and `docs/ASSUMPTIONS.md` (A-3, A-4).

1. **Order against T-1:** build the module now, run G3 and G5 now, and run G1, G2 and G4 once T-1's market-area table exists (recommended).
   - Or run every gate now on the comparison group as first written, then rerun after T-1. Turned down here: G2 would be seen under two comparison groups, which is the "run both" the owner rejected on 2026-11-16.
   - Or do T-1 before any T-6 code.
2. **Estimator:** the long difference of §3.2, polars only (recommended). Or a regression with account and year effects, through a new dependency (`pyfixest` or `numpy`). The two give the same β on a balanced panel.
3. **Gate sample:** gates are judged on all sample accounts, with the no-flag result reported beside (recommended, since spec §4 keeps flagged accounts in). Or judged on the no-flag sample. Or a gate must pass on both.
4. **Placebo design:** each pretend station drawn from the kind of neighbourhood (mature or not) of the real station it stands in for, at the position of a random sample account, 1,000 draws (recommended).
   - Or mature neighbourhoods only, as spec §6 first wrote it. Valley Line SE's three suburban stations would then have no like-for-like placebo.
   - Or a rigid copy of the line moved and rotated at random. Valley Line SE's nine stations over about 8 km do not fit between the real stations with a 1.6 km clearance *[inferred]*.
5. **G1's "no wider than ±3 points":** both ends of the band within ±3 (recommended; an off-centre band also fails). Or the band's half-width at most 3.
6. **G2 across several before-years:** one joint test per line and group on the 0–800 m ring (recommended). With each year in its own 95% band, a sound line fails by chance roughly a fifth to a third of the time over 3–4 years and 2 groups *[inferred; the years are correlated]*. Or each year in its own band, as spec §7 words it.
7. **Beside-the-tracks distance:** fixed position within 60 m of the track centreline, with counts at 40 m and 80 m reported (recommended). The 60 m is *[inferred]*: half a 35–45 m lot plus half a 20–30 m right of way puts an abutting lot's centroid about 30–35 m from the track, and a 20 m road across adds about 20 m. Or measure it from parcel polygons first, a new download and a step of its own.
8. **Airport boundary:** the 2019 neighbourhood polygons of the former airport (recommended). Or the outline of the account points in those neighbourhoods, which needs no download but is a rougher edge.
