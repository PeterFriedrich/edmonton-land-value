# 2026-12-05 (S12): T-14 profile stage 2 finished, reviewed, PR #22 open

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-05, S12. S11 and S10 are in `session-summary/2026-12-04_review-fixes.md`.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** finish T-14 (profile stage 2) from S11's half-built branch: fix the failing tests, write the stage-2 tests, re-run the real profile, close out the docs, review, open the PR.

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start.
- **PR #22** `feat/profile-stage2` → `master`, opened 2026-12-05 and **OPEN, CI `test` green** (run 47480178062). Head is `dac956d`. Commits this session:
  - `c5e396e`: fixtures for the 3 tests that were failing.
    - `write_panel()` in `tests/test_profile_panel.py` now writes `current_roll.parquet`, `property_info.parquet` and `lrt_stations.parquet` with manifest entries. New helpers: `platforms()`, `_slice()`, `write_stations()`.
    - Two latent fixes in `src/profile_panel.py`. Block H looped `(LAST_SOUND_YEAR, max(frames))` and ran 2023 twice when the panel ends at 2023; it is now `sorted({...})`. Block I failed on an empty concat with no 2024/2025; it now returns with a note.
  - `a96beb0`: 14 stage-2 tests: `load_stations` (good and bad rows), `ring_expr` (edges, order, near-other), `add_rings`, `match_current`, `chain_present`, and K1 cumulative links. Each was turned red by putting its bug back (`$TMPDIR/mut.py`).
  - `3c893ee`: close-out.
    - `data/DATA.md` stage-2 facts, plus the `dkk9-cj3x`/`fhxi-cnhe` retrieval and `data/stations.csv`.
    - The `docs/SPEC_panel_profile.md` status line.
    - T-14 and T-2 closed (archived by `tools/todo_archive.py`; PR #18 had merged 2026-12-02).
    - T-15 opened: pin NAIT. T-16 opened: Valley Line West stations for the comparison zone.
  - `3246212`: **the S11 "spec §4/§5 conflict" was a misdiagnosis.**
    - `docs/DECISIONS.md` row 2026-11-16 already locks the downtown-edge rule, and §4 and §5 agree with it.
    - Spec §4's first counts left the edge stations out *without* dropping the accounts nearest them. Recomputed that way, every suite and neighbourhood count reproduces exactly, and the no-suite counts are within 1.5% (Metro 1,029 vs 1,015; Valley Line SE 9,160 vs 9,093).
    - T-17 ("owner decides") was dropped before it reached master. A note now sits under the `docs/SPEC_event_study.md` §4 first-counts table.
  - `992423f`: `/code-review medium` returned 6 nits; all fixed, with tests:
    - K1 `rebuilt` needs a year built in both years.
    - `dkk9-cj3x` duplicate accounts get `info_duplicated_accounts` in H1 and a note.
    - The H3, I1–I2, J2 and K1 labels follow `position_year` and `LAST_SOUND_YEAR`. The I1/I2 column is now `in_{LAST_SOUND_YEAR}_and_current`.
    - The downloader `p.error`s on `--no-current --only`, `--no-history --years` and `--no-history --no-current`.
    - `add_rings` takes the DOWNTOWN test from the anchor year (`anchor_points` now returns `nbhd15`).
    - The H2 description says matches can be many-to-one.
  - `dac956d`: `DATA.md` I2 wording. "At most 1 missing" holds only in the study rings. The missing residential accounts are nearly all `no_position` (1,933 in 2024, 1,931 in 2025), plus 126 (Metro) and 123 (Valley Line SE) `edge_station` in 2025.
- **Verified at `dac956d`:** 287 passed, 1 skipped. Every `scripts/check_*.py` exited 0.
- **Real profile re-run after the review fixes:** exit 0, 54 tables, 34 s, peak RSS 10.4 GiB. Output is in `output/profile/` (gitignored). Every figure quoted in `DATA.md` is unchanged.
- Replied to `server`'s footprint question before the run: RAM ~11 GB, under 1 MB written, ~45 s, no long-lived process.

### ⚠️ In Progress
- PR #22 is waiting on the owner's merge. After it merges, confirm with `git merge-base --is-ancestor dac956d origin/master` (or the landed SHA if squashed).

### ❌ Blocking Issues
- None.
- **Not proven by mutation:** the downloader's `--no-current --only` and `--no-history --years` checks. Without them the test would start a real download, so only the `--no-history --no-current` check was mutated.

## 3. Technical Learnings
- **A mutation that disables a downloader guard can start a real download.** The first mutation script hung past 120 s with `src/download_assessments.py` still mutated. It was stopped and the file restored by hand. Mutate only guards whose bypass is harmless, and run with `python -u` plus `timeout` so the output isn't buffered.
- **K1 counts each account once per line,** so K1 totals over both lines are doubled. Per line: 308,402 by account, then 308,414, 310,080 and 310,144 by legal description, address and position (+1,742).
- **`fhxi-cnhe` now has 29 names** (25 with two platforms, 4 with one); `DATA.md` said 28 on 2026-11-14. The largest platform spread is 104 m (Central Station), not the 93 m S11 gave.
- **H1:** `dkk9-cj3x` and the current roll match one to one, with identical lat/lon text (439,806 each).
- **Under the sandbox, `git -C <dir> push` fails for lack of credentials,** while a bare `git push` from the repo cwd works. Same for `gh`: bare calls only.
- **Untracked placeholder dotfiles** in the repo root (`.bashrc`, `.gitconfig`, `.mcp.json`, `.idea`, `.claude/hooks`, and others) appeared during the session, probably from the sandbox. Left alone and not committed. Reading them was denied.

## 4. Next Steps (prioritized)
1. **Check PR #22** (`gh pr view 22 --json state,mergedAt`). If merged, verify with `merge-base --is-ancestor`.
2. **T-3: the linker plan** from the profile report (stages 1 and 2), deciding the items in `docs/SPEC_panel_profile.md` §6. Also:
   - supersede the 2026-11-14 linker row;
   - settle the two unlocked findings (bare-land condos are not a group; link by account number with position as a replat detector).

   Plan only; the owner approves it.
3. **T-15 and T-16 come before T-6.** T-15 pins the NAIT point from a City source (track geometry `8r95-rjy4` is one candidate). T-16 adds the Valley Line West stations and dates, and checks the Capital Line south extension.
4. **Still open from S10/S11:**
   - whether to evaluate the template update (now 12 files, `12893bf...c9f5d3a`);
   - the `DATA_ISSUES.md` rows marked NOT SENT.
5. **Optional:** make C3 rename-list order and D2 column order deterministic.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call.
- `git fetch origin`. Once #22 merges, branch fresh with `git switch -c <name> --no-track origin/master`. Push with a bare `git push`.
- Tests: `.venv/bin/python -m pytest tests -q` should give 287 passed, 1 skipped.
- Profile: check `free -g` (needs ~11 GB) and `/proc/loadavg`, then run `.venv/bin/python -m src.profile_panel --out-dir output/profile` (~34 s).
- Disk: 4.8 GB free on 2026-12-05.
