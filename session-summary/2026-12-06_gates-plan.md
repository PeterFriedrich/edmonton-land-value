# 2026-12-05/06 (S18): T-6 gates plan written (PR #34 merged), waiting for the owner's §10 choices

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** started 2026-12-05, handoff 2026-12-06, S18. S17–S12 are in `session-summary/2026-12-05_profile-stage2.md`.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** read the S17 handoff, then write the T-6 plan (the feasibility gates of `docs/SPEC_event_study.md` §7) while PR #32 waits.

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start. PR #33 (S17 handoff) had merged.
  - The first plain `git fetch` printed nothing and left `origin/master` stale at `75f7c87`. A second `git fetch origin` brought `11a78ef`. Local `master` was then fast-forwarded.
- **`docs/SPEC_gates.md` written (the T-6 plan). Branch `docs/gates-plan`, commit `62440b8`, PR #34: MERGED; `62440b8` confirmed on `origin/master` (merge `ba946af`).**
  - Its status is still **"proposed"**: merging did not approve it.
  - The PR body asked for a Sync of `docs/SPEC_gates.md`.
  - The same commit has a `CLAUDE.md` Key Files line and a pointer in T-6 in `TODO.md`.
- **What the plan says, in short:**
  - **§2 blinding.** Treated-ring outcomes are read for 2012–2016 only. A guard test perturbs treated values in 2017–2023 and asserts every output is byte-identical. The reference roll comes from `src/events.py` (both study events → first roll 2017 → reference 2016).
  - **§3.2 estimator.** A long difference against 2016, computed in polars from a wide table of per-account log changes. It equals the spec's model on a balanced panel. The venv has **only polars and pyarrow**: no numpy, shapely or pyfixest.
  - **§3.3 weights.** Ring quintiles of 2012 value × year-built bands (<1946, 1946–60, 1961–75, 1976–90, 1991–2011, unknown).
  - **§3.4 placebo.** k pretend stations per draw (Metro 2, Valley Line SE 9), each at a random sample account's position.
    - Each is drawn from the same neighbourhood kind (mature or not) as the real station it stands in for.
    - Each is more than 1.6 km from every real station and at least 800 m from the others in its draw.
    - 1,000 draws, fixed seed.
  - **§4 the gates as computed.**
    - G2 is one joint test: the largest absolute before-year β against the placebo draws' 95th percentile.
    - G4 uses reference 2014 and the airport polygon.
  - **§6 inputs that don't exist yet:**
    - T-1 market areas;
    - tracks `8r95-rjy4`;
    - mature list `gnzw-67i5`;
    - airport polygon from `xu6q-xcmj` (2019);
    - the VLW and CLS stops of PR #32.

    The three datasets are to be added to `src/download_assessments.py`.
  - **§7 guards. §10: eight owner choices**, each with a recommendation.
- **Measured this session** (scratch scripts in `$TMPDIR/t6/`, not in the repo; stations from the PR #32 branch):
  - `gnzw-67i5` has 111 mature names; 109 match `neighbourhood_fixed`. The 2 that don't match were not identified.
  - 64 mature neighbourhoods have accounts more than 1.6 km from every station: 35,370 house-like and 6,795 condo accounts.
  - **Mill Woods, Grey Nuns and Millbourne/Woodvale have 0% mature accounts within 800 m**. Kingsway, NAIT and Davies…Muttart have 97–100%.
  - Accounts present in 2012, by ring (0–400 m / 400–800 m):

    | Line | Group | 0–400 m | 400–800 m |
    |---|---|---|---|
    | Metro | house-like | 81 (18.5% flagged), 2 neighbourhoods | 649 (8.9%) |
    | Metro | condo | 241 (0%) | 418 (15.3%) |
    | Valley Line SE | house-like | 2,143 (5.9%) | 4,392 (7.5%) |
    | Valley Line SE | condo | 1,064 (0.6%) | 2,309 (0%) |

    Flagged = not present 2012–2023, `gap`, `linked_by_legal` or `year_built_changed`. These figures apply no market-area rule and no beside-the-tracks exclusion.
- **Verified before commit (chained with `&&`):** every `scripts/check_*.py` exited 0; 310 passed, 1 skipped.
- This handoff archives `session-summary/2026-12-02_profile-pr.md` to `archive/` (keep 3 at top level).

### ⚠️ In Progress
- **The plan waits on the owner's §10 answers.** The session offered to go through them one at a time; the owner ran `/handoff` instead.
  1. **Order against T-1:** build now; run G3 and G5 now; run G1, G2 and G4 after T-1.
  2. **Estimator:** the polars long difference.
  3. **Gate sample:** judge on all accounts, with the no-flag result reported beside.
  4. **Placebo:** stratified by neighbourhood kind, 1,000 draws.
  5. **G1:** both ends of the band within ±3 points.
  6. **G2:** one joint test.
  7. **Beside the tracks:** 60 m from the centreline (*inferred*), with 40 m and 80 m reported.
  8. **Airport boundary:** the 2019 neighbourhood polygons.
- **PR #32** (`data/vlw-stops`, T-16, commit `f58630e`) is **still OPEN**, CI green. The plan depends on its stations.

### ❌ Blocking Issues
- None. The owner owes Syncs in the claude.ai Project (none confirmed):
  - `docs/SPEC_gates.md` (PR #34);
  - `docs/SPEC_panel_linker.md` (PR #29);
  - `data/DATA.md` and `docs/SPEC_event_study.md` (PR #29, and again after #32 merges).

## 3. Technical Learnings
- **The open-data-search MCP takes `queries` (a list), not `query`.** Example: `{"queries": [...], "sources": "edmonton", "k": 4}`.
- Useful dataset ids:
  - `gnzw-67i5`: Mature Neighbourhoods; field `neighbourh`, mixed case.
  - `xu6q-xcmj`: Neighbourhood Boundaries 2019.
  - `3did-mjnj`: neighbourhoods as of 2016-05-10.
  - `6w3s-58pv`: Zoning Overlays.
  - `dm3i-bp8w`: assessment parcel centroids.
- The panel names the former airport `BLATCHFORD AREA` (469 accounts) and `EDMONTON MUNICIPAL AIRPORT` (41).
- **Socrata from this box:** `curl --cacert "$(.venv/bin/python -c 'import certifi;print(certifi.where())')"` with `allowed_domains: data.edmonton.ca` worked.
- **`accounts.parquet` columns:**
  - identity and links: `panel_id`, `account_numbers`, `link_method`, `first_roll`/`last_roll` (text), `present_2012_2023`, `gap`, `group_fixed`;
  - flags, each with its `<flag>_roll`: `year_built_changed`, `legal_changed`, `lot_changed_5pct`, `zoning_changed`, `moved_25m`, `group_changed`, `linked_by_legal`;
  - position: `latitude`/`longitude`, `position_year`, `unplaced`, `neighbourhood_fixed`;
  - other: `units_at_point`, `units_in_plan`, `in_current`.
- `ring_expr(stations, line, x, y, nbhd)` takes x/y in metres (`lon * M_PER_DEG_LON`, `lat * M_PER_DEG_LAT`). `load_stations(raw_dir, csv)` returns `(event, every)`.
- **`/home/opc/edmonton-land-value/.gitmodules` is a sandbox stub:** `git fetch` warns "unable to access … Permission denied". Harmless.

## 4. Next Steps (prioritized)
1. **Press Sync in the claude.ai Project** (if not done):
   - `docs/SPEC_gates.md`
   - `docs/SPEC_panel_linker.md`
   - `data/DATA.md`
   - `docs/SPEC_event_study.md`
2. **Check PR #32** (`gh pr view 32 --json state`). Once merged, run `git merge-base --is-ancestor f58630e origin/master` (or test the landed SHA).
3. **Take the owner through `docs/SPEC_gates.md` §10**, one choice at a time with AskUserQuestion. On approval, on a fresh branch:
   - set the spec's status line;
   - add the `DECISIONS.md` rows of §9, `[unverifiable]` until tests exist;
   - add `ASSUMPTIONS.md` rows for the tracks distance and the airport polygon;
   - split T-6 in `TODO.md` if choice 1 is taken as recommended.
4. **Then build `src/gates.py`.** Write the §7 guards first and break each one on purpose. Add the three downloads to `src/download_assessments.py`. Run G3 and G5; G1, G2 and G4 wait for T-1. Run `/code-review medium`.
5. **T-1** (market-area membership from `2026_RES_Improved.pdf` map images) now blocks G1, G2 and G4.
6. **Still open:**
   - the template update (`12893bf...7c43fbf`, 12 files, not evaluated);
   - `docs/DATA_ISSUES.md` rows marked NOT SENT;
   - a source for the current roll's assessment year;
   - the profile's non-deterministic row order.
7. **Housekeeping:**
   - Delete merged local branches: `docs/handoff-s13`, `-s14`, `-s16b`, `-s17`, `docs/gates-plan`, `feat/build-panel`, `data/nait-point`. Delete `data/vlw-stops` once #32 merges.
   - Delete the scratch folders `$TMPDIR/t15/` and `$TMPDIR/t16/`. Keep `$TMPDIR/t6/` (mature list, measurement scripts) until the gates are built.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call.
- Run `git fetch origin`, and check that `origin/master` actually moved (see §2).
- Branch fresh: `git switch -c <name> --no-track origin/master`. Push with a bare `git push -u origin <name>`.
- PRs: write the body file with the Write tool, then run a bare `gh pr create --body-file <file>`.
- Tests: `.venv/bin/python -m pytest tests -q` → 310 passed, 1 skipped (master without #32).
- Panel: `.venv/bin/python -m src.build_panel` (~25 s, ~6 GB).
- Profile: `.venv/bin/python -m src.profile_panel --out-dir output/profile` (~11 GB RAM).
- Disk: 6.1 GB free on 2026-12-06.
