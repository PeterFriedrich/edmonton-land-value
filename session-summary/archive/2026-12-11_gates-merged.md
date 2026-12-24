# 2026-12-10/11 (S20): blinding guard fixed, every gates guard broken on purpose, review fixes, PR #38 (T-6) merged

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch. The `/code-review medium` ran as a forked agent on the same model.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-10 to 2026-12-11, S20. S19 is in `session-summary/2026-12-09_gates-build.md`.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** finish T-6, following S19's steps 2–6:
  - fix the failing blinding guard;
  - break every guard on purpose;
  - correct the airport polygon;
  - rerun G3 and G5;
  - code review;
  - open the PR.

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start.
- **PR #38 (T-6) merged as `9948f6a`.** Its last commit, `f080fa3`, is confirmed on `origin/master` with `git merge-base --is-ancestor`. CI `test` was green.
- **The blinding guard failure was non-determinism, not a leak.**
  - `betas()` summed weight cells in `group_by`'s random order, so `beta` differed by up to 7e-18, even between runs on identical input.
  - Fix: the joined cells are sorted by key before the sum (`src/gates.py`, `betas`).
- **The `test_g2_joint…` failure was the test's own stub.** It returned frames without the `ring_<line>` columns that `g2` filters on.
- **Every guard was broken on purpose: 24 breaks, all red.**
  - 10 were green at first and got new or sharper tests:
    - the 800 m spacing constant (the test now types 800 and 1600 rather than reading the constants);
    - `G2_QUANTILE` at 0.5, 0.90 and 0.99 (the test now sits on the 95th-percentile boundary, 0.04705);
    - G1 ±0.03 and the band, G3 20% and G5 15% (new boundary tests that also catch `<` vs `<=`);
    - `TRACKS_M` 60 and `PLACEBO_DRAWS` 1000 (`test_settings_equal_the_spec`, which only pins the values).
  - **The end-to-end byte guard (`test_treated_after_year_values_change_no_output_byte`) is a tripwire only.**
    - It stays green with `blind()` removed, because no current gate reads treated after-year values.
    - It goes red once G2 is made to read them.
    - The unit test `test_blind_blanks_every_treated_value_after_the_reference` catches a removed mask.
- **Airport.**
  - `docs/SPEC_gates.md` §6, `docs/ASSUMPTIONS.md` A-4 and the DECISIONS row now say the boundary is the one "Blatchford Area" polygon.
  - The 41 `EDMONTON MUNICIPAL AIRPORT` accounts are all COMMERCIAL, first on the 2012 roll, and all inside that polygon.
  - The gates sample's 43 Blatchford Area accounts are all `not_in_2012`.
- **G3 and G5 on the real panel are final for T-6.** Outputs are byte-identical before and after the review fixes.
  - G3: within share 0.50–0.79, so no merge.
  - G5, 0–800 m: Metro house-like 10.0%, Metro condo 9.7%, VLSE house-like 7.0%, VLSE condo 0.2%. All pass.
  - Two inner rings are over 15% (reported only): Metro house-like 0–400 m at 18.75% (64 accounts) and Metro condo 400–800 m at 15.3% (418).
- **Gates report wording:** "of which 109 hold a house-like or condo account". All 111 mature names are in the panel; the two University of Alberta neighbourhoods have no residential accounts.
- **Code review (medium, 9 findings): 5 fixed, each with a test that goes red without the fix.**
  - `distance_to_segments` and `inside` now join with `maintain_order="left"`. No test can go red for this: the order holds on polars 2.2.0 today.
  - `study_rolls` raises a GateError for an ambiguous or missing event roll.
  - G2's joint test fails on a judged year with no β and reports `judged_estimable`.
  - G2 fails, rather than crashing, when the placebo p95 is None.
  - Pretend stations are drawn only from accounts with a market area (`_with_ma`).
  - Two more were dealt with:
    - a mature row with no name now raises a GateError;
    - the `station_kinds` docstring now says "at least half".
  - Rejected: the "blanked count doubled" finding (`s` is reassigned per line, so already-blanked cells are null).
  - The 1991+ year band is left for the owner (T-18).
- **`docs/DECISIONS.md`:** five 2026-12-08 rows now cite tests. The all-accounts row and the airport row stay `[unverifiable]`, with the reason updated.
- **`TODO.md`:**
  - T-6 is closed (Done line 2026-12-11, body in `docs/TODO_archive.md`).
  - **New T-18:** the owner rules on the interpretations listed in PR #38's body, before T-17's gates are read.

### ⚠️ In Progress
- Nothing in code. This handoff is on branch `docs/handoff-s20`, off `origin/master` `9948f6a`.

### ❌ Blocking Issues
- G1, G2 and G4 still wait for T-1 (`data/market_areas.csv`, columns `neighbourhood, market_area, submarket`). Without it they raise `MarketAreasMissing`.

## 3. Technical Learnings
- **polars 2.2.0 `join` defaults to `maintain_order="none"`.** Its docs say the order "might differ … between different runs". Any code that joins and then places the result by position needs `maintain_order="left"`.
  - **Not checked:** the same pattern elsewhere in `src/profile_panel.py`, `src/build_panel.py` and others. Worth a grep: `join(` followed by `["col"]` assigned by position.
- **`group_by` without `maintain_order` then a float sum is not bit-reproducible.** Sort before summing when a guard compares bytes.
- **The downtown-edge numbers:** 114,811 Metro house-like **sample** accounts are `edge_station`. Across all statuses it is 130,456 (+15,161 not_in_2012, +443 beside_tracks, +41 no_2012_value).
- **2012 builds:** 1,371 rows on the 2012 roll have `year_built` 2012, of which 1,353 are in the gates sample. They fall in the `1991+` band.
- **Sandbox and git:**
  - `git push` and `gh` need a bare call (`git -C … push` failed for lack of credentials).
  - `gh` needs `--repo PeterFriedrich/edmonton-land-value` when the cwd isn't passed.
  - `git switch -c <new> origin/master` failed partway once: the branch was created and the index half-updated, but HEAD stayed. Recovery:
    1. `git restore --staged --worktree --source=HEAD session-summary`;
    2. remove the stray added file;
    3. `git switch <new>`, which then worked.
  - `git checkout master` was denied at session start; read handoffs from `origin/master` instead.
- **`tests/test_todo_archive.py` does not exist in this repo**, although the template lists it. Running it by path makes pytest exit 1.
- **Break-on-purpose scripts:** `breaks.py`, `breaks2.py` and `breaks3.py` in this session's scratchpad. They are reusable: they apply each string replacement to `src/gates.py`, run the gates tests and restore the file in `finally`. They will be lost when the scratchpad is cleaned.

## 4. Next Steps (prioritized)
1. **Press Sync in the claude.ai Project** (none confirmed since S17):
   - `docs/SPEC_gates.md` (PRs #36 and #38)
   - `data/DATA.md` (PR #32)
   - `docs/SPEC_event_study.md` (PR #32)
   - `docs/SPEC_panel_linker.md` (PR #29)
2. **T-18: the owner rules on PR #38's nine interpretations.** The main ones:
   - the `1991+` band vs the spec's 1991–2011;
   - the downtown-edge rule.

   Record each approval as a `docs/DECISIONS.md` row citing a test, or change `src/gates.py`.
3. **T-1:** market areas from the map images in `2026_RES_Improved.pdf`, written to `data/market_areas.csv`. This unblocks T-17 (G1, G2 and G4).
4. **Grep the other `src/` modules for joins whose result is placed by position** (see §3). Open a TODO item if any are found.
5. **Still open from S19:**
   - the template update notice: now 13 files, `12893bf...7042c8e`, not evaluated;
   - `docs/DATA_ISSUES.md` rows marked NOT SENT;
   - a source for the current roll's assessment year;
   - the profile's non-deterministic row order (likely the same `group_by`/join cause as above).
   - The `polars` `cut` deprecation warnings (about 1,700 in the tests) are still unsilenced.
6. **Housekeeping:**
   - Delete the merged local branches: `feat/gates`, `docs/handoff-s13`, `-s14`, `-s16b`, `-s17`, `-s18`, `-s19`, `docs/gates-plan`, `docs/gates-approved`, `feat/build-panel`, `data/nait-point`, `data/vlw-stops`.
   - Local `master` is behind; branch from `origin/master`.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call.
- `git fetch origin`, then branch from `origin/master` for new work.
- Tests: `.venv/bin/python -m pytest tests -q` (335 passed, 1 skipped on `9948f6a`'s tree; about 22 s).
- Gates: `.venv/bin/python -m src.gates --gates G3 G5`. It takes about 3 s and 2.7 GB RSS; output goes to `output/gates/` (gitignored).
- Push and gh work only as bare calls. Write PR bodies with the Write tool, then run `gh pr create --body-file`.
- Disk: 5.2 GB free on 2026-12-11.
