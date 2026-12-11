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

---

# 2026-12-05 (S13): linker plan written (T-3), PR #24 merged, waiting for the owner's choices

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-05, S13. S12 is above in this file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** read the S12 handoff, tidy the local branches, then write the T-3 linker plan from the profile report.

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start.
- PR #22 (profile stage 2) and #23 (S12 handoff) had merged; `dac956d` is on `origin/master`.
- Local `master` fast-forwarded to `b53e41a`. Local `docs/handoff-s12` deleted. Its `[branch "docs/handoff-s12"]` section is still in `.git/config`, because the sandbox blocks writes to it; the owner said to leave it.
- **`docs/SPEC_panel_linker.md` written (the T-3 plan), PR #24, MERGED 2026-12-05T07:53Z.** `f326bdf` is confirmed on `origin/master`. Its status is still **"proposed"**: merging did not approve it. §8 lists eight choices for the owner, each with a recommendation:
  1. Link by account number, then by an identical legal description in one-to-one cases only. No links by address or position alone.
  2. Splits and merges end the series. `lineage.parquet` records every vanished and appeared account.
  3. The rebuild flag is a change in `year_built` only. No flag is built from `assessed_value`, which would select on the outcome.
  4. Groups: `res_house_like` and `res_condo_unit`, each account's group fixed from 2012. The other classes stay their own. Bare-land condos fall into the condo group, as an ASSUMPTIONS row.
  5. Fixed position: the 2015 point, else the point from the roll nearest 2015 (earlier on a tie). `neighbourhood_fixed` comes from the same roll, and a renames table is written.
  6. The current roll joins by account number only. Its fields come from `dkk9-cj3x`. Its assessment year is unsourced, so it is labelled `current` with a null year.
  7. 2024–25 stay in the panel with `roll_incomplete`. Change flags use the 2012–2023 pairs only.
  8. Five output files in `data/processed/`: `panel`, `accounts`, `lineage`, `renames` and `build_report.md`.
- CLAUDE.md Key Files has a line for the new spec. T-3 in `TODO.md` points at it.
- **Verified before commit:** 287 passed, 1 skipped. Every `scripts/check_*.py` exited 0.

### ⚠️ In Progress
- **T-3 waits on the owner's answers to §8 of `docs/SPEC_panel_linker.md`.** On approval:
  - set the spec's status line;
  - write the §6 rows: supersede the 2026-11-14 "two separate modules" row where it says "position within a tolerance", add new `[unverifiable]` rows, and add two `docs/ASSUMPTIONS.md` rows (bare-land condos inside the condo group; the $50k accessory threshold);
  - close T-3 with `tools/todo_archive.py`.

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
- **Address-only links are mostly different properties** (measured this session with a scratch script, not in the repo). Of 2,629 one-to-one address-only matches between consecutive rolls in 2012–2023, 187 (7%) keep both `year_built` and a lot size within 5%; for house-like, 79 of 1,301. Their median distance is 4 m and p90 34 m.
- `load_years(raw, years)` returns a tuple `(frames, fields)`, not a dict.
- **Under the sandbox, `gh pr create --body "<multi-line>"` fails with "gh auth login".** Write the body to a file and pass `--body-file`. `git switch -c X --no-track origin/master` works. Both are noted in memory `sandbox-bare-git-push`.
- **A chained `git checkout master && git merge --ff-only …; ls .bash_profile .bashrc` was denied** by the permission check. The plain checkout and merge then ran fine, so the `ls` of the placeholder dotfiles is the likely trigger.
- More untracked sandbox placeholders now sit in the repo root (`.claude/agents`, `.gitconfig`, `.mcp.json`, `.vscode`, `.zshrc`, …). Left alone and not committed.
- `docs/BRIEF.md` does not exist, so there is no Sync check from the handoff skill. PR #24 still asked for a Sync of `docs/SPEC_panel_linker.md`, because CLAUDE.md lists `docs/SPEC_*.md` as synced.

## 4. Next Steps (prioritized)
1. **Ask the owner for the §8 answers** in `docs/SPEC_panel_linker.md` if they haven't given them. Then write the §6 rows on a fresh branch and close T-3. Remind them to press Sync for `docs/SPEC_panel_linker.md` if they haven't.
2. **T-4: build `src/build_panel.py`** to the approved plan. Write the §5 guards first and break each one on purpose. Check `df -h /` first: the panel is ~5.9M rows, with 4.7 GB free on 2026-12-05. Run `/code-review medium` (`src/` plus a data contract).
3. **T-15 and T-16 before T-6** (the NAIT point; Valley Line West stations).
4. **Still open:**
   - the template update, now `12893bf...7c43fbf`, 12 files, not evaluated;
   - the `docs/DATA_ISSUES.md` rows marked NOT SENT;
   - the current roll's assessment year needs a source (spec §2.6).

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call; `git fetch origin`.
- Branch fresh: `git switch -c <name> --no-track origin/master`. Push with a bare `git push -u origin <name>`. For PRs, use `gh pr create --body-file <file>`.
- Tests: `.venv/bin/python -m pytest tests -q` should give 287 passed, 1 skipped.
- The profile report is `output/profile/profile_report.md` (gitignored). Regenerate it with `.venv/bin/python -m src.profile_panel --out-dir output/profile` (~11 GB RAM, ~34 s).

---

# 2026-12-05 (S14): linker plan approved (T-3 closed), PR #26 merged

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-05, S14. S13 and S12 are above in this file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** read the S13 handoff, take the owner through the eight §8 choices in `docs/SPEC_panel_linker.md`, and write the rows owed in its §6.

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start. PR #25 (S13 handoff) had merged; local `master` fast-forwarded to `8afe750`.
- **The owner chose the recommendation on all eight §8 choices** (asked one by one with AskUserQuestion): account number then one-to-one legal description; splits and merges end the series; rebuild flag = `year_built` change only; groups `res_house_like` and `res_condo_unit` fixed from 2012; fixed position 2015 else nearest roll; current roll by account number only; 2024–25 kept with `roll_incomplete`; all five output files.
- **Branch `docs/linker-approved`, commit `74ad902`, PR #26: MERGED 2026-12-05, CI `test` green** (run 47519187351); `74ad902` confirmed on `origin/master` with `merge-base --is-ancestor`. It holds:
  - `docs/SPEC_panel_linker.md`: status line now "approved by the owner 2026-12-05".
  - `docs/DECISIONS.md`: six 2026-12-05 rows (§2.1–2.2 link keys; §2.3 splits/rebuilds; §2.4 groups; §2.5 fixed position; §2.6 current roll; §2.7 + §4 2024–25 and outputs), each `[unverifiable]` until T-4's guards exist. The 2026-11-14 "two separate modules" row starts with `PARTLY SUPERSEDED 2026-12-05`.
  - `docs/ASSUMPTIONS.md`: first rows, A-1 (bare-land condos inside the condo group) and A-2 (`Unit` under $50,000 = accessory), both UNVERIFIED.
  - `TODO.md`: T-3 archived by `tools/todo_archive.py`; T-4 rewritten to point at the approved spec and to swap the rows' `[unverifiable]` for test names once the guards exist.
- **Verified before commit (chained with `&&`):** every `scripts/check_*.py` exited 0; 287 passed, 1 skipped.
- Not self-merged: the PR changes a synced file (`docs/SPEC_panel_linker.md`), so it waits for the owner. Its body opens with the Sync line.

### ⚠️ In Progress
- None. This handoff went on `docs/handoff-s14` because #26 merged before it was pushed.

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
- **`scripts/check_decisions_log.py`** matches a supersession by date: "Supersedes the 2026-11-14 row" targets every 2026-11-14 row, and passes if any one carries `SUPERSEDED 2026-12-05` within 60 characters of the mark word. A mark at the start of the cell (`PARTLY SUPERSEDED <date>`) is not read as a new announcement.
- **`scripts/check_assumptions.py`** needs a non-blank "If wrong (rough size)" on every non-VERIFIED row; "Unknown: …" passes.
- `gh pr view`/`gh pr create` worked as bare calls; `gh pr list` inside a `;` chain failed with "gh auth login" (as memory `sandbox-bare-git-push` says).
- The local branch `docs/handoff-s13` is still there (its PR #25 merged); not deleted.

## 4. Next Steps (prioritized)
1. **Remind the owner to press Sync** in the claude.ai Project for `docs/SPEC_panel_linker.md` if they haven't.
2. **T-4: build `src/build_panel.py`** to `docs/SPEC_panel_linker.md`. New module, but the plan is approved, so start with the §5 guards as tests and break each on purpose. Reuse `typed`, `legal_kind`, `property_group`, `key_edges`, `classify`, `candidate_pairs` from `src/profile_panel.py` by import. Check `df -h /` and `free -g` first (panel ~5.9M rows; profile peaked at 10.4 GiB). Then replace `[unverifiable]` on the six 2026-12-05 `DECISIONS.md` rows with the test names. Run `/code-review medium`.
3. **T-15 and T-16 before T-6** (the NAIT point; Valley Line West stations and the Capital Line south extension).
4. **Still open:** the template update (`12893bf...7c43fbf`, 12 files, not evaluated); the `docs/DATA_ISSUES.md` rows marked NOT SENT; a source for the current roll's assessment year (spec §2.6).

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call; `git fetch origin`.
- Branch fresh: `git switch -c <name> --no-track origin/master`. Push with a bare `git push -u origin <name>`. PRs: `gh pr create --body-file <file>`.
- Tests: `.venv/bin/python -m pytest tests -q` should give 287 passed, 1 skipped.
- Profile report: `output/profile/profile_report.md` (gitignored); regenerate with `.venv/bin/python -m src.profile_panel --out-dir output/profile` (~11 GB RAM, ~34 s).

---

# 2026-12-05 (S15): panel linker built (T-4), branch pushed, code review running, no PR yet

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-05, S15. S14, S13 and S12 are above in this file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** build T-4, the panel linker `src/build_panel.py`, to the approved `docs/SPEC_panel_linker.md`. The spec's §5 guards were written as tests first.

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start. PR #27 (S14 handoff) had merged; local `master` fast-forwarded to `f60c7c3`.
- **Branch `feat/build-panel`, commit `4323148`, pushed. No PR opened yet.** It holds:
  - **`src/build_panel.py`** (new):
    - `load_rolls` → `link` (turnover per consecutive pair, `legal_links`, `lineage_rows`, the `_Ids` union-find) → `build_panel` → `build_accounts` (`change_flags`, `fixed_position`) → `build_report`.
    - `LinkError` stops the run when rows per roll differ from the manifest, when (`panel_id`, `roll`) repeats, or when a lineage row is missing or duplicated.
    - Rolls are text: `2012`–`2025`, then `current`.
  - **`src/profile_panel.py`:** `current_typed(raw_dir)` split out of `load_current`, and `neighbourhood_renames(cont)` out of `block_c`, plus the `RENAME_SHARE = 0.9` constant.
    - A re-run of the profile to scratch, diffed against `output/profile/`, changed no figure: files had the same rows in a different order, and C3 only reordered names inside its rename string.
  - **`tests/test_build_panel.py`:** 21 tests. It imports `acct`, `write_panel` and `D10` from `tests/test_profile_panel.py`.
    - 16 mutations (script at `$TMPDIR/mut/mut.py`, not in the repo) each turned their test red; the files were restored afterwards.
  - **Docs:**
    - The six 2026-12-05 `docs/DECISIONS.md` rows now cite test names instead of `[unverifiable]`.
    - `docs/SPEC_panel_linker.md`: status line, plus a new §9 "First run".
    - `data/DATA.md`: new section "Linked panel".
    - T-4 archived with `tools/todo_archive.py`.
- **Verified before commit (chained with `&&`):** 308 passed, 1 skipped; every `scripts/check_*.py` exited 0. The doc-citation warnings are pre-existing template placeholders.
- **Real build:** `.venv/bin/python -m src.build_panel` exited 0 in 24 s with peak RSS 5.6 GiB. Outputs in `data/processed/` (gitignored):

  | File | Rows | Size |
  |---|---|---|
  | `panel` | 5,941,764 | 32 MB |
  | `accounts` | 456,203 | 3.8 MB |
  | `lineage` | 140,440 | 0.4 MB |
  | `renames` | 41 | |

  `build_report.md` is written beside them. Disk: 3.8 GB free.

### ⚠️ In Progress
- **`/code-review medium` on `origin/master...feat/build-panel` was launched in the background (`@code-review`); its result had not arrived when this handoff was written.** If it never reports, run it again.
- After the review: fix or resolve each finding (fix the class, not the line). Re-run the tests and checks, then commit and push. Open the PR with `gh pr create --body-file <file>`. The body opens with "After merge: press Sync in the claude.ai Project." and then the synced paths changed: `docs/SPEC_panel_linker.md` and `data/DATA.md`. It also carries a `Code review:` line.
- Not self-mergeable: the PR changes `src/` and synced files.

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
- **Legal-description links: 75 in total, 70 of them in the 11 complete pairs, against D3's 52.**
  - The build follows §2.1's wording: the description appears exactly once in each whole roll, on a vanished account and an appeared one.
  - D3's 52 also required a one-to-one component when address edges are included.
  - Most of the 18 extra links are split-lot infill: Lot 22A and Lot 22B share a street address, and each half-lot keeps its own description through a renumbering.
  - Recorded in spec §9. **The owner has been told but has not decided**; a stricter rule would be a small change in `legal_links`.
- **K1 reproduces:** 2012 residential accounts present in every roll to 2023 total 308,414 in the panel. That equals K1 with legal-description links followed.
- **Gaps:** 38 accounts return within 2012–2025 (exactly B3). Another 2,454 return only in the current roll, after being absent from 2025.
- **`group_changed`:** 39,664 vacant candidates fire it. 36,533 of them turn `res_house_like` when the lot gains a `year_built`.
- **Polars quirks:**
  - Inside `group_by().agg()`, use `diff()` and `shift()` without `.over()`.
  - `is_in(list)` is deprecated; pass `pl.Series(...).implode()`.
- **Sandbox quirks:**
  - `git checkout master && git merge --ff-only …` chained with `ls .bash_profile .bashrc` was denied again. Without the `ls` it ran.
  - Untracked placeholder dotfiles (`.bash_profile`, `.bashrc`) are still in the repo root, uncommitted.

## 4. Next Steps (prioritized)
1. **Read the `@code-review` result**, or re-run `/code-review medium` on the branch. Fix the findings, verify with `&&`, commit, push, and open the PR (body as in §2 In Progress).
2. **Ask the owner** whether to keep the 70-link legal rule or tighten it to D3's 52 (spec §9). Only if they choose 52: change `legal_links`, add a test, and update §9 and `DATA.md`.
3. After the merge, confirm with `git merge-base --is-ancestor <sha> origin/master`. Remind the owner to press Sync for `docs/SPEC_panel_linker.md` and `data/DATA.md`.
4. **T-15 and T-16 before T-6:** the NAIT point, then the Valley Line West stations and the Capital Line south extension.
5. **Still open:**
   - the template update (`12893bf...7c43fbf`, 12 files, not evaluated);
   - the `docs/DATA_ISSUES.md` rows marked NOT SENT;
   - a source for the current roll's assessment year (spec §2.6);
   - the profile's non-deterministic row order (C3 rename strings and several CSVs).
6. **Housekeeping:** delete the local branches `docs/handoff-s13` and `docs/handoff-s14` (their PRs merged).

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call; `git fetch origin`; `git switch feat/build-panel`. Before pushing, check `gh pr list --head feat/build-panel`.
- Tests: `.venv/bin/python -m pytest tests -q` should give 308 passed, 1 skipped.
- Rebuild the panel with `.venv/bin/python -m src.build_panel` (~25 s, ~6 GB RAM). Check `free -g` first.
- Rebuild the profile with `.venv/bin/python -m src.profile_panel --out-dir output/profile` (~11 GB RAM).
- Push with a bare `git push`. PRs: `gh pr create --body-file <file>`.

### S15 addendum (after the review; supersedes the In Progress and Next Steps items above)
- **The review came back with 1 important finding and 3 nits.** The important one: the uniqueness-only legal rule linked splits.
  - **The owner chose D3's rule:** the pair must also be one-to-one once address matches count.
  - Commit `ab1659f`: 52 links in 2012–2023, equal to D3 pair by pair, plus 5 in 2023–25. 456,221 panel accounts.
  - New tests: `test_a_split_whose_sibling_shares_the_address_does_not_link` (mutated red) and `test_a_candidate_already_in_one_series_is_not_counted_as_refused`.
  - Spec §2.1, spec §9, `DATA.md` and the link-key `DECISIONS.md` row are updated.
  - `group_changed` on vacant lots that get a year built is kept, with the reason in spec §9.
- 310 passed, 1 skipped; every check exited 0. The panel was rebuilt after the fix.
- **PR #28 is open** (`feat/build-panel` → `master`) and waits for the owner. Its body opens with the Sync line for `docs/SPEC_panel_linker.md` and `data/DATA.md`.
- **Next:**
  1. Check PR #28 and its CI. After the merge, run `git merge-base --is-ancestor ab1659f origin/master` (or test the landed SHA), then remind the owner to press Sync.
  2. Then T-15 and T-16. The remaining items of §4 above still stand.

---

# 2026-12-05 (S16): NAIT point pinned (T-15, PR #29 merged); T-16 searched, not built

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-05, S16. S15, S14, S13 and S12 are above in this file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** T-15 (a City-sourced NAIT station point), then start T-16 (Valley Line West and Capital Line south stations for the comparison zone).

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start. PR #28 (panel linker) had merged as `295f7fc`; `b9626d6` confirmed on `origin/master`; local `master` fast-forwarded.
- **T-15 closed. PR #29 `data/nait-point` MERGED 2026-12-05T14:06Z** (merge `371a4e8`); `6b5c5de` confirmed on `origin/master` with `merge-base --is-ancestor`.
  - `data/stations.csv`: NAIT is now stop `1116` "NAIT Station", **53.566013, −113.506136**, from ETS's own GTFS feed (`gtfs.edmonton.ca`, `feed_version` 231214_0905, valid 2023-12-14 to 2024-02-03). Read from OpenMobilityData's archive copy (`openmobilitydata-data.s3.us-west-1.amazonaws.com/public/feeds/edmonton-transit-system/27/20231215/gtfs.zip`, sha256 `0dc467266070781d2ff4704ac25c05b0b67c93eec31c1e04aa70ae556ac0e3cb`).
  - Evidence: the 2021-11-25 snapshot has the same point; it is 8 m from the `8r95-rjy4` track. The 2016-06-03 snapshot has 53.566677, −113.504181 (149 m away, 82 m off the track), taken as an early rough point. The 2019-06-01 snapshot has no LRT stops at all. The old approximate point was 126 m east.
  - **Profile re-run** (exit 0, 43 s, peak RSS 10.4 GiB); `output/profile/` replaced with the new run. Only Metro Line ring figures moved; no Valley Line SE figure changed. S3 Metro within 400 m no-suite 189 → 127, within 800 m 909 → 842; K1/B5 0–400 m house-like 139 → 81; J1 7,427 → 7,228 (no 2015 point 643 → 632); 400–800 m persistence 0.898 (1,107) → 0.902 (1,102); linker-spec `rebuilt` shares 6.9%/7.8% → 5.0%/8.1%.
  - Docs updated with those figures: `data/DATA.md` (stage-2 bullets and a new "NAIT point (T-15)" bullet), `docs/SPEC_event_study.md` §4 limits note, `docs/SPEC_panel_linker.md` lines 50 and 75. The 2026-11-14 `DECISIONS.md` row ("about 1,000") was left alone (append-only).
  - Verified before commit with `&&`: 310 passed, 1 skipped; every `scripts/check_*.py` exited 0.
- **T-16 searched, nothing built.** Branch `data/vlw-stations`, commit `b480060` (pushed, PR opened with this handoff), adds to T-16 in `TODO.md` the list of datasets already searched.

### ⚠️ In Progress
- **T-16: no source found yet** for Valley Line West or Capital Line south stop locations or dates. Searched with no hit: `fhxi-cnhe`; current GTFS stops `4vt2-8zrq` (only open lines; VLW is not open); `8r95-rjy4`; capital-projects geometry `xw7u-7mr6` (188 rows) and `nmn5-5yzc` (159 rows), with no LRT rows; the open-data-search MCP for "Valley Line West", "future LRT stations", "Capital Line South extension".

### ❌ Blocking Issues
- None. **The owner still owes a Sync** in the claude.ai Project for PR #29's files: `data/DATA.md`, `docs/SPEC_event_study.md`, `docs/SPEC_panel_linker.md` (told at the PR; not confirmed done).

## 3. Technical Learnings
- **Old ETS GTFS feeds:** the Mobility Database catalogue `https://files.mobilitydatabase.org/feeds_v2.csv` lists ETS as `mdb-714` (current) and `tfs-27` (OpenMobilityData archive). Snapshots are at `.../public/feeds/edmonton-transit-system/27/<YYYYMMDD>/gtfs.zip`. The bucket refuses listing (403) and transitfeeds.com is behind Cloudflare (403); snapshot dates come from Wayback copies of `transitfeeds.com/p/edmonton-transit-system/27` (e.g. `web.archive.org/web/2017.../...`). Dates seen: 2016-06-03…08-26, 2019-02-28…07-05, 2021-10-12…11-25, 2023-12-15. The Mobility Database API needs a token.
- **Current GTFS quirk:** `4vt2-8zrq` access points `E162`/`E164` ("NAIT Blatchford Station East/West Access") still carry the old temporary station's coordinates, ~220 m from today's platforms `11163`/`11164`. Recorded in `DATA.md`; no `DATA_ISSUES.md` row (it breaks nothing here).
- `8r95-rjy4` (tracks) was last modified 2024-02-06 and already includes the Blatchford extension; it has 3 MultiLineStrings (Metro, Capital, Valley Line = SE only).
- **civic-docs-index has Metro Line reports** (all `not_acquired`): CR_5457 "Metro Line LRT NAIT to Blatchford" (2018-03-21, docs 13967–13970), CR_5350/CR_5428 Metro Line updates, Bylaw 18880. Search with `~/civic-docs-index/bin/search "<words>" --titles-only`.
- **Sandbox:** `gh pr create` fails with "gh auth login" when the same command also writes a heredoc; write the body file in one call, then run `gh pr create --body-file` bare. `git checkout master && git merge …; ls .bash_profile …` was denied again; plain `git switch -q master && git merge --ff-only -q origin/master` ran.
- The profile's row order is still non-deterministic (C3 rename order and several CSVs), so compare profile runs with sorted diffs.

## 4. Next Steps (prioritized)
1. **Remind the owner to press Sync** in the claude.ai Project, if not done:
   - `data/DATA.md`
   - `docs/SPEC_event_study.md`
   - `docs/SPEC_panel_linker.md`
2. **T-16:** branch fresh from `origin/master`. Find Valley Line West stop names and locations and its construction-start date, then the Capital Line south extension's stops and dates:
   - City project pages (curl with a browser User-Agent and certifi's bundle, as `data/DATA.md` sources note; web-fetch gets 502);
   - council reports via `civic-docs-index` (titles search; request text from the `civic-docs-index` session by DocumentId);
   - stops in `data/stations.csv` need a new `line` value; check what `load_stations()` and the profile do with a third line before adding rows (it may make the profile treat it as a study line). Dates go in `data/events.csv`, which needs a new `subject` value in `src/events.py`: a data-contract change, so propose it first.
3. Then T-6 (gates). Still open: the template update (`12893bf...7c43fbf`, 12 files, not evaluated); `docs/DATA_ISSUES.md` rows marked NOT SENT; a source for the current roll's assessment year; the profile's non-deterministic row order.
4. **Housekeeping:** delete local branches `docs/handoff-s13`, `docs/handoff-s14`, `feat/build-panel`, `data/nait-point` (all merged). Scratch `$TMPDIR/t15/` (~55 MB of GTFS zips and a profile run) can be deleted.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call; `git fetch origin`.
- Branch fresh: `git switch -c <name> --no-track origin/master`. Push with a bare `git push -u origin <name>`. PRs: write the body file first, then a bare `gh pr create --body-file <file>`.
- Tests: `.venv/bin/python -m pytest tests -q` should give 310 passed, 1 skipped.
- Profile: check `free -g` (~11 GB needed) and `/proc/loadavg`, then `.venv/bin/python -m src.profile_panel --out-dir output/profile` (~43 s). Panel: `.venv/bin/python -m src.build_panel` (~25 s, ~6 GB).
- Disk: 6.1 GB free on 2026-12-05.

### S16 addendum (after the handoff above; effort `high`, same model)
- The owner asked how the work leads to something deployable. The answer given:
  - The full v1 map needs T-16, T-1, T-5, T-6, T-7, T-8, then T-9, roughly 8–15 sessions.
  - Layer 1 of `docs/SPEC_map_display.md` (observed hexagons) needs only the linked panel, which exists, and could ship in roughly 2–3 sessions. That would reorder T-9, which the backlog puts after the study.
- **The owner chose to continue with T-16**, not the early observed map. The early map stays an option to raise again; it is not a TODO item.
- Next steps are unchanged: §4 above (Sync reminder, then T-16).

# 2026-12-05 (S17): T-16 built (VLW + Capital Line South exclusion stations), PR #32 open

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-05, S17. S16–S12 are above in this file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** T-16: station points and dates for Valley Line West (and Capital Line South), so the comparison zone excludes them.

## 2. Current State
### ✅ Completed
- **No open GitHub issues** at session start. PR #31 (S16 handoff) had merged; local `master` fast-forwarded to `75f7c87`.
- **T-16 closed (in `TODO.md` Done + `docs/TODO_archive.md`). PR #32 `data/vlw-stops` → `master`, OPEN, CI `test` green.** Commit `f58630e`:
  - `data/stations.csv`: +16 `valley_line_west` rows and +2 `capital_line_south` rows (Twin Brooks, Heritage Valley North), typed points, `downtown_edge` = no.
    - Source: the Google My Maps maps embedded on `edmonton.ca/projects_plans/transit/valley-line-west` (`mid=1s78pE99lwGtjs8ZBqgEch3I9gjs`, folder "Valley Line: West") and `.../capital-line-south` (`mid=1zYff0Vgzfeg076BC4pYPOn1RkfPUKKw`, folder "LRT Infrastructure"), read as KML via `https://www.google.com/maps/d/kml?mid=<id>&forcekml=1`. KML sha256 is in each row's `source`.
    - Phase 2's 3 Capital Line South concept stations were left out (not under construction).
  - `src/profile_panel.py`: `EXCLUSION_LINES = ("valley_line_west", "capital_line_south")`. `load_stations()` accepts them; they stay in the first returned frame (so S4 lists them) but `ring_expr` filters by study line, so they only count as "other stations". New guards: a typed point named like an fhxi-cnhe station, and two typed points sharing a name (`every.unique("key")` would have silently dropped one). The report header no longer says VLW is not excluded.
  - `src/events.py`: subjects `valley_line_west`, `capital_line_south`. `data/events.csv` +3 rows: `vlw_construction_start` (2021, confound), `cls_early_works` (2022, confound), `cls_major_construction` (2025-03..06, context). Both 2021/2022 rows are roll-ambiguous (`tests/test_events.py` count now 34 and the ambiguous set updated).
  - **Owner decision:** Capital Line South's 2022–2024 early works count as under construction (matches Metro's `metro_row_preparation`). `docs/DECISIONS.md` row cites `test_committed_exclusion_lines_were_under_construction_by_2023` (reads the committed CSVs).
  - Tests: 4 new in `tests/test_profile_panel.py` (exclusion station is only "other"; unknown line, fhxi-name clash, shared-name clash) + the committed-data guard. Each mutation-tested red (`$TMPDIR/pp.bak` approach, restored and `cmp`-checked).
  - **Profile re-run** (exit 0, 37 s, RSS 10.3 GiB). 2015 residential comparison: Metro 25,619 → 21,633; Valley Line SE 46,038 → 45,683. Only `comparison`/`near_other_station` rings moved. C3/F6 diffs are the known non-deterministic row/tie order.
  - Docs: `data/DATA.md` (stage-2 bullet + new "Exclusion-only stations (T-16)" bullet under §LRT), `docs/SPEC_event_study.md` §5 (other stations sentence), `docs/SPEC_events_table.md` §6, `docs/ASSUMPTIONS.md` A-3 (map points near built stops; UNVERIFIED, small).
  - Verified before commit with `&&`: 315 passed, 1 skipped; every `scripts/check_*.py` exit 0; `python -m src.events` exit 0.

### ⚠️ In Progress
- None. PR #32 waits for the owner's merge.

### ❌ Blocking Issues
- None. **The owner owes Syncs** in the claude.ai Project (not confirmed done):
  - from PR #29: `data/DATA.md`, `docs/SPEC_event_study.md`, `docs/SPEC_panel_linker.md`;
  - after merging #32: `data/DATA.md`, `docs/SPEC_event_study.md`.

## 3. Technical Learnings
- **City project pages embed Google My Maps** with stop placemarks; the KML export works from this box (`allowed_domains: www.google.com`). `edmonton.ca` answers curl with a browser User-Agent and certifi's bundle. `/projects_plans/transit/valley-line-west-lrt` is 404; the right paths are `valley-line-west`, `capital-line-south`, `south-lrt-project-history`, `valley-line-lrt-mill-woods-to-lewis-farms`.
- The VLW map is engagement-era: its "Proposed Changes" folder points are 33 m (124 St), 91 m (Jasper Place/156 St) and 39 m (Lewis Farms) from the stop points used.
- `civic-docs-index` search returns JSON with key `title_only` (list) and `title_only_total`; it shows only 10 hits per query. VLW/CLS council reports exist but are all `not_acquired` (e.g. 176564 VLW report 2023-03-01; IIS00553 CLS 2021; IIS01679 CLS update 2023) — not needed this time.
- Distances: Twin Brooks is 6.11 km from the nearest Valley Line SE station (edge of its comparison zone); Heritage Valley North and both CLS stations are > 6.6 km from Metro.
- The repo root shows many untracked sandbox stubs (`.bashrc`, `.gitmodules`, `.claude/agents`, …); not ours, never `git add -A`.

## 4. Next Steps (prioritized)
1. **Check PR #32's state**; once merged confirm `git merge-base --is-ancestor f58630e origin/master`, then remind the owner to **press Sync** in the claude.ai Project:
   - `data/DATA.md`
   - `docs/SPEC_event_study.md`
   - (and from PR #29, if not done) `docs/SPEC_panel_linker.md`
2. **T-6: run the gates** in `docs/SPEC_event_study.md` §7 on the linked panel (precision, before-years, granularity, airport, composition) before any after-year estimate is looked at. Read the spec §7 and `docs/SPEC_panel_linker.md` first; it may need a plan (new module → propose first).
3. Still open: the template update (`12893bf...7c43fbf`, 12 files, not evaluated); `docs/DATA_ISSUES.md` rows marked NOT SENT; a source for the current roll's assessment year; the profile's non-deterministic row order (C3, F6).
4. **Housekeeping:** delete merged local branches `docs/handoff-s13`, `docs/handoff-s14`, `docs/handoff-s16b`, `feat/build-panel`, `data/nait-point` (and `data/vlw-stops`, `docs/handoff-s17` once merged). Scratch `$TMPDIR/t16/` (pages, KMLs, old profile) and `$TMPDIR/t15/` can be deleted.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; `gh issue list --state open` as a bare call; `git fetch origin`.
- Branch fresh: `git switch -c <name> --no-track origin/master`. Push with a bare `git push -u origin <name>`. PRs: write the body file with the Write tool, then a bare `gh pr create --body-file <file>`.
- Tests: `.venv/bin/python -m pytest tests -q` → 315 passed, 1 skipped (on the PR #32 tree).
- Profile: check `free -g` (~11 GB) and `/proc/loadavg`, then `.venv/bin/python -m src.profile_panel --out-dir output/profile` (~40 s). Panel: `.venv/bin/python -m src.build_panel` (~25 s, ~6 GB).
- Disk: 6.2 GB free on 2026-12-05.
