# 2026-12-08/09 (S19): gates plan approved (PR #36), PR #32 merged, `src/gates.py` built as WIP; the blinding guard fails

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** started 2026-12-06, worked 2026-12-08, handoff 2026-12-09, S19. S18 is in `session-summary/2026-12-06_gates-plan.md`.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:**
  - take the owner through the gates plan's §10 choices;
  - get PR #32 merged;
  - start building T-6 (`src/gates.py`).

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start.
- **The owner took the recommended option in all eight §10 choices** (2026-12-08). PR #36 merged them; `f2e069b` is confirmed on `origin/master`.
  - `docs/SPEC_gates.md` is now marked approved.
  - Seven `docs/DECISIONS.md` rows dated 2026-12-08, each `[unverifiable]`.
  - `docs/ASSUMPTIONS.md` A-3 (the 60 m tracks distance) and A-4 (the 2019 airport polygons).
  - `TODO.md`: T-6 is now "build `src/gates.py` and run G3 and G5". The new T-17 is "run G1, G2 and G4 after T-1".
- **PR #32 (T-16, VLW and CLS stops) merged** after a conflict with #36. It was resolved by merge commit `c3e9a19` on `data/vlw-stops`:
  - #32's stops assumption was renumbered **A-3 → A-5**;
  - both sides' DECISIONS rows were kept.

  Merge `1a61033`; `c3e9a19` is confirmed on `origin/master`. Tests on master: **315 passed, 1 skipped**.
- **Downloader:** `src/download_assessments.py` `CURRENT_ONLY` now includes:
  - `lrt_tracks` (`8r95-rjy4`);
  - `mature_neighbourhoods` (`gnzw-67i5`);
  - `neighbourhoods_2019` (`xu6q-xcmj`).

  All three are downloaded into `data/raw/` with manifest entries. `tests/test_download_assessments.py` was updated and passes (30).

### ⚠️ In Progress
- **Branch `feat/gates`, commit `880fc5c` (WIP), pushed. No PR.** It holds `src/gates.py` (about 560 lines), `tests/test_gates.py` and the downloader change.
- **Where it stopped:** `test_treated_after_year_values_change_no_output_byte` FAILS. Run with `-x`, so the tests after it never ran.
  - Repro: `.venv/bin/python -m pytest tests/test_gates.py -q -x`
  - The failure: `AssertionError: placebo_draws.parquet ... At index 1509 diff: b'\xd4' != b'\xd2'`. The CSVs compared before it were equal (alphabetical order: accounting, beside_tracks, g1…g5, no_market_area).
  - Not yet known whether it is a real leak or a parquet byte difference with equal data. **First check:** `pl.read_parquet(a).equals(pl.read_parquet(b))`.
    - If the frames are equal, compare frames (or write CSV) in the guard.
    - If they differ, find which rows: the fixture perturbs ×3 every panel row ≥2017 of accounts in either line's 0–400 or 400–800 ring.
- **Order of work:** the module was written before its guards, the reverse of the order spec §7 asks for. Say so in the PR. None of the guards has been broken on purpose yet.
- **G3 and G5 on the real panel** (`.venv/bin/python -m src.gates --gates G3 G5`: 2.2 s, 2.7 GB RSS, output in `output/gates/`). **Not final until the tests pass.**
  - **G3:** the within-neighbourhood share is 0.65 for the Metro Line and 0.72 for Valley Line SE (pooled, all accounts), and 0.50–0.79 across the groups and the no-flag variant. That is above 0.20, so no ring merge.
  - **G5, 0–800 m ring:**

    | Line | Group | Accounts | Flagged | Result |
    |---|---|---|---|---|
    | Metro | house-like | 700 | 10.0% | pass |
    | Metro | condo | 659 | 9.7% | pass |
    | Valley Line SE | house-like | 6,207 | 7.0% | pass |
    | Valley Line SE | condo | 3,373 | 0.2% | pass |

    The Metro 0–400 m house-like ring is 64 accounts in 2 neighbourhoods, 18.75% flagged.
  - **Beside the tracks at 60 m:** Metro 17 + 13 and Valley Line SE 234 + 93 house-like accounts (0–400 + 400–800). 479 accounts in total are excluded.
  - **Blinding:** 79,973 treated-ring values were blanked for 2017–2023.

### ❌ Blocking Issues
- The blinding guard above.
- G1, G2 and G4 also wait for T-1. With no `data/market_areas.csv` they raise `MarketAreasMissing`; `--gates G3 G5` runs.

## 3. Technical Learnings
- **`xu6q-xcmj` columns:**
  - `neighbourh` is the neighbourhood **number**;
  - `descriptiv` is the **name**, in mixed case;
  - `descriptio` is a blurb.

  **The only airport polygon is "Blatchford Area" (1111).** There is no "Edmonton Municipal Airport" polygon, although the panel has 41 accounts under that name. `docs/SPEC_gates.md` §6 and A-4 name both polygons and need correcting. Not yet checked: whether those 41 accounts fall inside the Blatchford polygon.
- **`8r95-rjy4`:** 3 rows (Capital, Metro, Valley Line), each a MultiLineString. Fields: `lrt_rout_2` (name), `lrt_route_`, `the_geom`.
- **`gnzw-67i5`:** all 111 names match `neighbourhood_fixed` once upper-cased. The S18 "109 of 111" came from the earlier scratch check; the gates report counts again on each run.
- **The downtown-edge rule is very wide.** `ring_expr` (profile) labels an account `edge_station` whenever it is nearer a downtown-edge station than a core one, at any distance. That puts 114,811 Metro house-like accounts in `edge_station` and takes them out of the comparison group. This is existing behaviour, kept "exactly as in the profile" (spec §3.1). Raise it with the owner, then open a TODO item.
- **Interpretations in `src/gates.py` the owner hasn't seen:**
  - Weight cells are market area × submarket × value quintile × year-built band (`MA_CELLS`), so a treated account is compared only within its own market area.
  - The expected T-1 file is `data/market_areas.csv` with columns `neighbourhood, market_area, submarket`.
  - Year-built bands end at `1991+` (not 1991–2011), with an `unknown` band.
  - Placebo draws are shared by both property groups of a line. Pretend stations are a seeded draw (`PLACEBO_SEED + line index`) from sample accounts more than 1.6 km from every real station.
  - G3's comparison accounts are `ring_expr`'s comparison label, with no market-area rule.
  - β is in log points, so ±0.03 ≈ ±3 percentage points.
  - Treated = 0–400 and 400–800 only. The 800–1600 m ring is not blanked: pretend rings are at least 800 m from every real station, so they never touch blanked accounts.
- **`polars` `cut` is deprecated** (`bin_intervals`). It only produces warnings (about 1,700 in the tests); silence it or switch later.
- **Sandbox stubs:** `.bashrc`, `.gitconfig`, `.claude/agents`, `.claude/commands` and other `.claude/` entries show as untracked in the repo root. They are sandbox artifacts; never `git add -A`.
- **Scratch:** S18's measurement scripts and the mature list are at `/tmp/claude-1000/t6/`.

## 4. Next Steps (prioritized)
1. **Press Sync in the claude.ai Project** (none confirmed):
   - `docs/SPEC_gates.md` (PR #36)
   - `data/DATA.md` (PR #32)
   - `docs/SPEC_event_study.md` (PR #32)
   - `docs/SPEC_panel_linker.md` (PR #29)
2. **Fix the blinding guard.** Run `git switch feat/gates`, then compare the two `placebo_draws.parquet` frames (§2).
   - If it is a real leak, fix it in `src/gates.py`.
   - If only the bytes differ, compare frames in the test.
   - Then run the whole of `tests/test_gates.py` and fix what fails.
3. **Break each guard on purpose** and record each red run:
   - remove `blind()`'s mask;
   - drop `MA_CELLS` from the weights;
   - change the 800 m spacing check;
   - remove the unmatched-cell filter;
   - change `G2_QUANTILE`;
   - make `accounting` skip a category.
4. **Correct `docs/SPEC_gates.md` §6 and A-4 to the single "Blatchford Area" polygon.** Check where the 41 `EDMONTON MUNICIPAL AIRPORT` accounts fall against it.
5. **Rerun G3 and G5** on the real panel. Run every `scripts/check_*.py` and the full pytest, chained with `&&` before the commit.
6. **Then:** `/code-review medium` (it's `src/`), an explainer offer, and a PR.
   - Risk: medium (new `src/` module; no published number yet).
   - The PR body lists the §3 interpretations and the downtown-edge finding for the owner to rule on.
   - Squash or rebase the WIP commit as you like (it is unreviewed).
   - Add `docs/DECISIONS.md` rows only for what the owner approves; the existing seven rows can cite their tests once those pass.
7. **T-1** (market areas from the map images in `2026_RES_Improved.pdf`) still blocks T-17.
8. **Still open:**
   - the template update (`12893bf...293680f`, 12 files, not evaluated);
   - `docs/DATA_ISSUES.md` rows marked NOT SENT;
   - a source for the current roll's assessment year;
   - the profile's non-deterministic row order.
9. **Housekeeping:**
   - Delete the merged local branches: `docs/handoff-s13`, `-s14`, `-s16b`, `-s17`, `-s18`, `docs/gates-plan`, `docs/gates-approved`, `feat/build-panel`, `data/nait-point`, `data/vlw-stops`.
   - Local `master` is behind `origin/master`. Fast-forwarding it was denied once this session, so branch from `origin/master`.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call.
- `git fetch origin`, then `git switch feat/gates`.
- Tests:
  - gates only: `.venv/bin/python -m pytest tests/test_gates.py -q -x` (about 12 s to the failure);
  - full suite: `.venv/bin/python -m pytest tests -q`.
- Gates: `.venv/bin/python -m src.gates --gates G3 G5`. Output goes to `output/gates/` (gitignored).
- Downloads: `.venv/bin/python -m src.download_assessments --no-history --only lrt_tracks mature_neighbourhoods neighbourhoods_2019` with `allowed_domains: data.edmonton.ca`.
- Push and gh work only as bare calls. Write PR bodies with the Write tool, then run `gh pr create --body-file`.
- Disk: 6.0 GB free on 2026-12-08.
