# 2026-12-01/02: profile docs, the suite fix, PR #18 (S9)

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch during the session.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** S9, started 2026-12-01, ended 2026-12-02. S7 and S8 are in `session-summary/2026-11-30_panel-profile.md`.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, and show it on an interactive map.
- **This session:** S8 §4 steps 1–2: the profile's doc updates, then the stage-1 PR. The owner approved both ("yeah sure", "Just do it").

## 2. Current State
### ✅ Completed
- **The SessionStart "handoff owed" warning was stale again.** The checkout was on `feat/profile-panel`, which lacked the S8 handoff (merged on `origin/master` as PR #17). S8 covers every commit it named.
- **Bug found while checking the handoff's figures against raw data, fixed in `ccaa1e7`:**
  - 2025 writes `suite` as a float (`68.0`) on 9,510 rows. No other year has a `.` in `suite`.
  - The profile normalised only `house_number`, so 2.2% of 2024→2025 continuing accounts showed a false suite change, and their address key broke.
  - `typed()` now adds `suite_norm` (trailing `.0` stripped), which feeds `address` and `CHANGE_FIELDS`, and A1 counts `suite_dot0`.
  - **Report change:** C2 2024→2025 suite change went from 0.02196 to 4e-05, and E4 2024→2025 address stability from 0.9773 to 0.9992. Nothing else moved (diffed with the lines sorted).
  - **Break-on-purpose:** dropping the normalisation turned 2 tests red; changing `CHANGE_FIELDS` back to raw `suite` turned 1 red.
  - S8's "2025 suite format changed on about 2%" was this artifact. Only 8 suites really changed, 3 of them hyphen forms like `1-610`→`1610`.
- **Docs, `5815791`:**
  - **`docs/SPEC_panel_profile.md`:** status approved 2026-11-29 in two stages; the 315 accounts counted under three spellings; the 2,448 figure reproduced and the 58 m shift not.
  - **`data/DATA.md`:** the "Profiled 2026-11-30" block under the historical dataset's quirks.
  - **`docs/DATA_ISSUES.md`:** 7 rows, all NOT SENT. They cover the 2025 float fields, 2024 `lot_size` null on all 148,116 `Unit:` legals, 2025 `zoning` null (153,463), the street typos, the 2023 loss of 4,447 coordinates, the 349 rows in 2018 with null mill class, and two coordinate errors:
    - account 4308334 sits 16.5 km outside Westview Village in 2020 only;
    - account 3265154 sits 5.5 km south of Oliver in 2023 only.

    Both were checked against their neighbourhood's coordinate range in both years.
  - **`docs/DECISIONS.md`:** a row for the two-stage profile (2026-11-29), citing 3 tests. Pointing it at a fake test name turned `check_decisions_log.py` red.
  - **`TODO.md`:** T-2 is now stage 1, T-14 (new) is stage 2, and T-3 reads both stages.
  - **`CLAUDE.md`:** the key-files line for the spec no longer says "awaiting approval".
- **WIP commit reworded.** `71c59d8` became `9d27366`, "Add the panel profile, blocks A-G". The branch was replayed by cherry-pick onto `b6591d9` (`git rebase -i` is unavailable here). The tree was identical to the old tip, and the push used `--force-with-lease` on the old tip.
- **PR #18 was merged by the owner on 2026-12-02 at 17:26Z, with CI `test` green.**
  - All five commits (`9d27366 c715888 e2bf510 ccaa1e7 5815791`) were confirmed on `origin/master` with `git merge-base --is-ancestor`.
  - Merge commit: `3fff6fd`.
- **Last local results** before the PR: 259 passed, 1 skipped; every `scripts/check_*.py` exited 0.
  - Real run: 20 s, 10.3 GB peak RSS; self-tests passed, 41 tables.

### ⚠️ In Progress
- **`/code-review` was never run on PR #18**, and it merged with "Code review: pending" in its body. CHANGE_PIPELINE step 1.7 calls for `medium` on `src/`. Run it now against the merged code and fix any findings on a fresh branch.

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
- **Report output order is not stable between runs.** D2's pivot columns and some row orders (C3 rename lists, C5) change from run to run while the values stay the same. To compare two reports, diff them with the lines sorted: `diff <(sort a.md) <(sort b.md)`. It's worth fixing (sort the pivot columns) if a review flags it.
- **Raw file names** are `data/raw/assessments_<year>.parquet` and `current_roll.parquet`, not `<year>.parquet`.
- **Handoff figures can be wrong even when the report is right.** The S8 suite claim was an artifact of the profile's own bug. Re-derive any figure before it goes into `DATA.md`.
- **`gh` needs a bare call** with `--repo PeterFriedrich/edmonton-land-value`. Inside a `cd … &&` chain it reported "gh auth login" (see memory `sandbox-bare-git-push`).
- **Rewording a commit without `-i`:**
  1. `git switch --detach <base>`, then `git cherry-pick --no-commit <sha>` and `git commit -F -`.
  2. Cherry-pick the rest.
  3. `git diff --quiet OLD NEW`, then `git branch -f`, then `git push --force-with-lease=<branch>:<old sha>`.
- **Untracked files appear in the repo root under the sandbox** (`.bashrc`, `.gitconfig`, `.mcp.json`, `.claude/hooks`, `.idea`, …). They look like sandbox placeholder files. Never `git add -A`; add paths by name.
- **The template update notice** now lists 9 files since `12893bf` (it was 3 in S8). It is still unevaluated, and the owner hasn't been asked.
- **Local `master` was 29 commits behind origin** at session start. The fast-forward (`git fetch origin master:master`) was denied by permissions, so use `origin/master` refs or ask the owner.

## 4. Next Steps (prioritized)
1. **Press Sync in the claude.ai Project** (PR #18 changed synced files):
   - `data/DATA.md`
   - `docs/SPEC_panel_profile.md`
2. **Run `/code-review` at `medium` on what PR #18 merged:** the diff `b6591d9..5815791`, which is mainly `src/profile_panel.py` and `tests/test_profile_panel.py`.
   - Put fixes on a fresh branch (`git switch -c fix/profile-review --no-track origin/master`).
   - A real finding older than this code goes in a TODO item, not the fix PR.
   - Consider making D2's column order deterministic.
3. **Ask the owner about the two linker-shaped findings before T-3.** Should either be locked as a `DECISIONS.md` row now, or left for the linker plan?
   - Bare-land condos are not a group.
   - Link by account number, and treat position as a replat detector, not a link key.
4. **T-14: profile stage 2.** Ring counts in B, D and F, and blocks H–K. It needs:
   - station points from `fhxi-cnhe`;
   - a hand-kept NAIT point;
   - a download of `dkk9-cj3x`.

   Plan first, because it adds a download.
5. **T-3: the linker plan**, after T-14.
6. **Ask the owner** whether to evaluate the template update (9 files, `12893bf...601eb10`).
7. **Leave the `DATA_ISSUES.md` rows marked NOT SENT** until the owner decides whether and how to report them to the City.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`, then run `gh issue list --state open` as a bare call. There were no open issues on 2026-12-01.
- `git fetch origin`, and work from `origin/master` (now at `3fff6fd` or later).
- Make new branches with `git switch -c <name> --no-track origin/master`, and push with a bare `git push -u origin <name>`.
- PR bodies go through `--body-file` in `/tmp/claude-1000/`.
- Tests: `.venv/bin/python -m pytest tests -q` should give 259 passed, 1 skipped.
- The profile: `.venv/bin/python -m src.profile_panel`. Check `free -g` and `/proc/loadavg` first; it needs about 10 GB RSS.
- Disk: 6.8 GB free on 2026-12-02.
