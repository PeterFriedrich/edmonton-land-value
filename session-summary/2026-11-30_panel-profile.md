# 2026-11-29/30: TODO IDs and the panel profile, blocks A–G (S7)

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch during the session.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** S7, started 2026-11-29 and ended 2026-11-30. S5 and S6 are in `session-summary/2026-11-29_assessment-downloader.md`.
- ⚠️ **The session hit the usage limit while building the profile.** The profile code was written in one pass and checked only by running it on the real data. It has no unit tests and no review yet, so give it a full review before trusting any number from it.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, and show it on an interactive map.
- **This session:**
  1. Confirm that PRs #13 and #14 landed.
  2. Adopt the template's stable TODO IDs, which the `template` session asked for.
  3. Build the panel profile, stage 1 (blocks A–G of `docs/SPEC_panel_profile.md`). The owner approved this on 2026-11-29 ("yeah sure", in reply to the staged plan below).

## 2. Current State
### ✅ Completed
- **#13 (events table) and #14 (S6 handoff) landed:** `c1c3d70` and `7a29f3d` are on `origin/master`, checked with `git merge-base --is-ancestor`.
- **PR #15, template update `74ac13c..12893bf`, stable TODO IDs: merged.** Its commit `2d4f101` is confirmed on `origin/master`.
  - Ported by hand, because copier can't run under the sandbox. `tools/todo_ids.py` and `tests/test_todo_ids.py` were copied whole from the template.
  - `TODO.md` got the "Item IDs" paragraph, and `--assign` numbered the 13 open items `T-1`..`T-13`. There were no letter IDs, so there are no aliases.
  - `.copier-answers.yml` now reads `_commit: 12893bf`.
  - Break-on-purpose: an open item with no ID turned `test_this_repo_todo_ids_hold` red.
  - The `template` session confirmed the port is complete and asked for no reply.
- **The owner approved the profile, staged:**
  - **Stage 1 (this PR):** blocks A–G plus the §5 self-tests, all on `data/raw/`.
  - **Stage 2:** the station-ring counts in B, D and F, plus H–K. These need station points from `fhxi-cnhe`, a hand-kept NAIT point, and a download of `dkk9-cj3x`.

### ⚠️ In Progress (where exactly did we stop?)
- **Branch `feat/profile-panel` holds one WIP commit, `71c59d8`, pushed. No PR is open.**
  - `src/profile_panel.py` (new): blocks A–G, the self-tests and the report writer.
  - `requirements.txt` and `requirements-ci.txt`: added `polars==2.2.0`. It is installed in `.venv` together with `polars-runtime-32`.
- **Running it:** `.venv/bin/python -m src.profile_panel` takes about 18 s and peaks at 9.8 GB RSS.
  - It writes `output/profile/profile_report.md` and 41 CSVs. That folder is gitignored and is about 420 KB.
  - All 20 self-tests pass, and every reconciliation passes.
- **Tests:** the existing suite gives 204 passed, 1 skipped on that branch. **There is no `tests/test_profile_panel.py` yet.**
- **Still to do for stage 1:** see §4, steps 1–6.

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
### Design of `src/profile_panel.py`
- **Loading:**
  - `typed()` keeps the raw text and adds `n_<field>` floats for the numeric fields, so a value that fails to parse is counted in A2, not silently nulled.
  - It also adds `legal` (whitespace collapsed), `house` (trailing `.0` stripped), `address` (`house|street|suite`), `x`/`y` in metres (equirectangular at 53.54°N), `accounts_at_coord` (exact text lat/lon) and `group`.
  - `load_years()` takes A2's field counts, then drops `point_location` and `:id` to save memory.
- **`group`:** `mill_class_1`, except that RESIDENTIAL is split into the candidate classes of block F. The rule is in `property_group()`:
  - `res_condo_accessory`: `Unit` and under $50k.
  - `res_bareland_condo`: `Unit`, alone at its point, lot of 200 m² or more.
  - `res_condo_unit`: other `Unit` accounts.
  - `res_unclassified`: legal kind none or other.
  - `res_lot_with_suite`, `res_vacant_candidate` (no `year_built`), and `res_house_like` for the rest.
- **`legal_kind()`:** one of `lot`, `unit`, `multi` (`" / "`), `ats` (quarter section, e.g. `NE 29-51-25-4`), `plan_only`, `none`, `other`.
- **Rule 2:** `reconcile()` raises `ProfileError`. `turnover()` checks continuing + vanished and continuing + appeared for every pair, and each block reconciles its group tables.
- **Block D:**
  - Edges come from identical `legal`, identical `address`, and position within `WORKING_RADIUS_M` (25 m), found by a grid join in `candidate_pairs()`.
  - Components come from a union-find in `classify()` and are reported in two views: `legal_or_address` and `plus_position_25m`.
  - The tolerance is scored in `tolerance_rows()` with mutual-nearest matching (`mutual_nearest()`). It is scored against two truth sets, `legal` and `legal_or_address`, each for all points and for unshared points.
- **Self-test constants:** `KNOWN_*` at the top of the file (spec §2 rows 1–5). The tax-viz figures in `TAXVIZ_*` are reported, not enforced.

### Findings from the run, which go into `data/DATA.md` / `docs/DATA_ISSUES.md`
- **The 315 accounts at 10310 102 St NW in spec §2** reproduce only when two misspellings are counted: `102 STREET NW` 309, `102 SSTREET NW` 4, `102 STSREET NW` 2, in each of 2021–2023. In 2024–25 the count is 0.
- **2025 writes `house_number` and `year_built` as floats** ("870.0"): 386,360 and 412,964 rows. Raw-text comparisons across 2024→2025 are wrong unless normalised.
- **2025 suite format changed** on about 2% of continuing accounts (e.g. `1-610` became `1610`, and `2-301` became `2`).
- **Missing columns in the incomplete years:**
  - 2024: `lot_size` is null on every condo unit (152,728 null in all).
  - 2025: `zoning` is null on 153,463 rows, 148,641 of them `Unit` legals.
  - 2023→2024: zoning changed on 87% of accounts. The new zoning bylaw took effect then, so this is a real change, not a defect.
- **Coordinates:**
  - **No account moved in 2012→2018.** Movers in later sound pairs number 30–864 a year.
  - **2023→2024:** 25.6% of accounts moved more than 2 m, with a median of 5.7 m among those that moved. No pair is a majority re-centroiding.
  - **Max moves:** 16.5 km (2020→21) and 5.5 km (2022→23). These look like errors and are worth reading by eye.
  - tax-viz's 58 m median / 559 m max is **not reproduced** in any pair.
- **Missing coordinates (A4):** in 2023, 4,447 of the 9,472 accounts with no coordinates had them in 2022. Downtown is the largest neighbourhood, with 1,710.
- **tax-viz's 2,448** (in 2023 and the current roll, missing from 2025) **is reproduced exactly.**
- **Persistence (B4):** 98.6% of 2012 house-like accounts are present in every year to 2023. Condo units: 98.2%. Accessory units: 99.6%.
- **Gaps (B3):** 38 accounts have a gap, and 33 of the gaps lie outside 2024–25, which the spec didn't expect. In 2018 there are 349 rows with null `mill_class_1` and `tax_class_pct_1`.
- **Renumbering with an identical legal description is rare:** 52 one-to-one cases in the 11 sound pairs. Most vanished accounts are replats or subdivisions.
  - **Replats break address truth.** Example: plan 1425542 became 1820330 at 222 St NW in 2018→2019. Addresses were kept but lots were redrawn, so the old position sits on a different new lot.
  - **Against legal truth, among accounts alone at their point:** position matching at 25 m gets recall 0.92 and precision 0.97. Against legal-or-address truth, precision is about 0.62 at every radius.
  - **This is the main input to the linker:** link by account number, and treat position as a replat detector, not a link key.
- **Shared points (D4):** condo units and accessory units share a point 100% of the time. House-like accounts share one 0.04% of the time. So the bare-land condo rule finds 0–1 accounts, and needs another signal.
- **Street spellings (E5):** 46 streets have more than one spelling. All of them are real typos of the street-type word. `7327 SOUTH TERWILLEGAR DRIVE NW` is a street name with a house number inside it.
- **Mill classes:** 2024 and 2025 have a new class, `MA DERELICT RESIDENTIAL` (198 and 223 accounts). `NONRES MUNICIPAL/RES EDUCATION` and `DESIGNATED IND PROPERTIES` each have only a few rows.
- **Lot sizes:** accessory-unit `lot_size` has a median of 3 m² and condo units 97 m², so these look like unit shares, not land. Only one point in any year has lot sizes summing to about 1.

### Environment
- **polars 2.2.0:** `group_by(...).head()` puts the key column first, so select the columns before a `vstack`. `pl.read_parquet` works on the downloader's string schema.
- **Installing:** `uv pip install --python .venv/bin/python <pkg>`, with `allowed_domains` set to `pypi.org` and `files.pythonhosted.org`.

## 4. Next Steps (prioritized)
1. **Before writing tests, check the profile's PR state:** `gh pr list --head feat/profile-panel`. There is none yet. Then `git switch feat/profile-panel`.
2. **Write `tests/test_profile_panel.py`** with synthetic years in `tmp_path` (parquet files plus `manifest.json`). Cover:
   - a manifest row or sha mismatch raises;
   - `self_test_known` raises on a changed expected value;
   - `reconcile` raises;
   - `turnover` counts are right;
   - B3 gap detection;
   - `legal_kind` shapes;
   - `classify`, one case for each class;
   - the `tolerance_rows` true / wrong / unconfirmed scoring;
   - `street_skeleton` / `_edit1`;
   - the `.0` house-number normalisation.

   Break each guard once on purpose and record it.
3. **Fix the known rough spots in the profile:**
   - The D3 heading still says "against legal-or-address one-to-one links"; rename it to cover both truths.
   - The bare-land condo rule finds nothing (Unit accounts always share a point); report it as a finding rather than as a group.
   - `RECENTROID_SHARE = 0.5` follows the spec's "most", and no pair reaches it; record that.
4. **Update docs:**
   - `docs/SPEC_panel_profile.md`: status approved and staged (2026-11-29), and the three-spellings definition of the 315.
   - `docs/DECISIONS.md`: a row citing the new tests.
   - `data/DATA.md`: the §3 findings.
   - `docs/DATA_ISSUES.md`: the 2025 float formats, the 2024 lot sizes, the 2025 zoning nulls, the street typos and the 16.5 km move.
   - `TODO.md`: T-2 is partly done, so add a stage-2 item.
5. **Run** `.venv/bin/python -m pytest tests -q && for c in scripts/check_*.py; do .venv/bin/python "$c" || exit 1; done`, then squash or reword the WIP commit and open the PR.
   - It changes `data/DATA.md`, so the body opens with "After merge: press Sync in the claude.ai Project." and the changed synced paths.
   - It touches `src/`, so the owner merges it.
6. **Run `/code-review`** on the PR before handing it over.
7. **Then stage 2** (station points, `dkk9-cj3x`, blocks H–K), and after that the linker plan (T-3).

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`, then run `gh issue list --state open` as a bare call. It showed no open issues on 2026-11-29.
- `git fetch origin`, then `git switch feat/profile-panel`. New branches: `git switch -c <name> --no-track origin/master`. Push with a bare `git push -u origin <name>`. PR bodies go through `--body-file` in `/tmp/claude-1000/`.
- The profile: `.venv/bin/python -m src.profile_panel` (it reads `data/raw/`, 175 MB, and writes `output/profile/`). Before re-timing it, check `/proc/loadavg`.
- Tests: `.venv/bin/python -m pytest tests -q` (204 passed, 1 skipped, before the profile tests exist).
- Disk: 7.7 GB free on 2026-11-29.

---

# 2026-11-30: profile tests and rough spots (S8)

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch during the session.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-11-30, S8, written after S7 above in the same file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, and show it on an interactive map.
- **This session:** S7 §4 steps 2 and 3 for the profile's stage 1: unit tests for `src/profile_panel.py`, then its three rough spots.

## 2. Current State
### ✅ Completed
- **The SessionStart "handoff owed" warning was stale.** It read the S5/S6 file because this checkout lacked S7 (PR #16, merged). S7 covers all three commits it named.
- **`4c271f6`, `tests/test_profile_panel.py` (new):** 51 tests on synthetic years, built with `acct()` rows and `write_panel()` (parquet plus `manifest.json` in `tmp_path`). None reads `data/raw/`.
  - **Covers:** manifest rows and sha256; `self_test_known` (each changed value, repeated accounts); `reconcile`; `turnover` counts; a repeated account raising in `turnover`; B3 gaps inside and outside 2024–25; `legal_kind` shapes; one case per property group; the `.0` house-number and year-built normalisation in `typed` and `change_flags`; null-on-one-side as a change; `classify` (every class); `candidate_pairs` radius, unshared flag, and cross-cell pairs on both axes; `mutual_nearest`; `tolerance_rows` true/wrong/unconfirmed and the unshared view; `street_skeleton`/`_edit1`; a whole `run()` on a 3-year panel; `run()` stopping before writing; `main` exiting 1.
  - **Break-on-purpose:** 24 mutations of `src/profile_panel.py`, each turning a test red. Dropping the x-neighbour grid cells first stayed green, because the cross-cell test only stepped in latitude; it now steps on both axes with 1 m offsets.
- **`fe59647`, the three rough spots:**
  - **Bare-land condo is no longer a group.** The rule placed 1 account (2015) in 14 years. `property_group()` sends those accounts to `res_condo_unit`; F5 still counts `own_coordinate_lot_200m2_plus`, and the report notes it when no year exceeds `BARELAND_FEW = 5`.
  - **C1:** when no pair reaches `RECENTROID_SHARE` (0.5), the report says so and names the largest: 2023→2024 at 25.6%.
  - **D3's heading** names both truth sets. The `tolerance_rows` docstring was fixed to match.
  - 4 more tests, and 3 more mutations (each note's `if`, and the group put back), each red.
- **Real run after the fixes:** `.venv/bin/python -m src.profile_panel` finished, self-tests passed, 41 tables. The report's "Found, not asked" section has 4 lines: B3 (33 gaps outside 2024–25), C1, F5 and the unreproduced tax-viz shift.
- **Suite on `feat/profile-panel`:** 259 passed, 1 skipped. Every `scripts/check_*.py` exits 0.
- Both commits were pushed to `feat/profile-panel`. **No PR is open.**

### ⚠️ In Progress
- Stage 1 still lacks its doc updates and its PR (§4 steps 1–4).

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
- **polars:** an expression like `legal_kind(pl.col("legal"))` comes out named `literal`, so alias it (`select(k=...)`) before reading it.
- **The grid join in `candidate_pairs()`** searches 3×3 cells of 100 m. A test that steps in only one axis cannot see a broken neighbour on the other.
- **F5 per year:** `own_coordinate` is 0 in every year but 2015 (1). `lot_size_null` is 142,648 in 2024, which is every unit account that year.
- **The mutation script** is in this session's scratchpad (`mutate.py`), not in the repo. It applies each `(old, new)` replacement to `src/profile_panel.py`, runs the test file, and restores the source in a `finally`.
- **Memory:** the real run needs about 10 GB RSS. 16 GB was available.
- The template-update notice (3 files since `12893bf`: `tests/test_todo_ids.py`, `tools/todo_archive.py`, `tools/todo_ids.py`) was reported to the owner and is not evaluated.

## 4. Next Steps (prioritized)
1. **`git switch feat/profile-panel`** (check `gh pr list --head feat/profile-panel --state all` first), then do the doc updates from S7 §4 step 4:
   - `docs/SPEC_panel_profile.md`: status approved and staged (2026-11-29), and the three-spellings definition of the 315.
   - `docs/DECISIONS.md`: rows citing the new tests, e.g. the bare-land finding (`test_f5_records_when_the_bareland_rule_finds_almost_nothing`) and "link by account number, position as a replat detector" if the owner locks it.
   - `data/DATA.md`: the S7 §3 findings.
   - `docs/DATA_ISSUES.md`: the 2025 float formats, the 2024 lot sizes, the 2025 zoning nulls, the street typos and the 16.5 km move.
   - `TODO.md`: T-2 is partly done; add a stage-2 item.
2. **Run** `.venv/bin/python -m pytest tests -q && for c in scripts/check_*.py; do .venv/bin/python "$c" || exit 1; done`. Then reword the WIP commit `71c59d8` if wanted, and open the PR.
   - It changes `data/DATA.md`, so the body opens with "After merge: press Sync in the claude.ai Project." and the changed synced paths.
   - It touches `src/`, so the owner merges it.
3. **Run `/code-review`** on the PR before handing it over.
4. **Then stage 2** (station points, `dkk9-cj3x`, blocks H–K), and after that the linker plan (T-3).
5. **Ask the owner** whether to evaluate the template update (3 files).

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`, then run `gh issue list --state open` as a bare call. It showed no open issues on 2026-11-30.
- `git fetch origin`, then `git switch feat/profile-panel` (tip `fe59647`). Push with a bare `git push origin feat/profile-panel`. PR bodies go through `--body-file` in `/tmp/claude-1000/`.
- Tests: `.venv/bin/python -m pytest tests -q` (259 passed, 1 skipped on `feat/profile-panel`). Profile tests alone: `tests/test_profile_panel.py` (55).
- The profile: `.venv/bin/python -m src.profile_panel`. Check `free -g` and `/proc/loadavg` first.
- Disk: 7.7G free on 2026-11-30.
