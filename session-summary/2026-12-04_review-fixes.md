# 2026-12-02/04: code review of PR #18, fixes in PR #20, re-running CI after the GitHub outage (S10)

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch during the session.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** S10, started 2026-12-02, handoff written 2026-12-04. S9 is in `session-summary/2026-12-02_profile-pr.md`.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, and show it on an interactive map.
- **This session:** S9 §4 step 2: run `/code-review medium` on what PR #18 merged, which nobody reviewed before the merge, and fix what it found. The owner said "yeah sure".

## 2. Current State
### ✅ Completed
- **Session start:** no open issues. Local `master` fast-forwarded with `git fetch origin master:master`, which worked this time (it was denied in S9).
- **`/code-review medium 18`** returned 3 findings. Each was checked against the code and the raw data before fixing:
  1. **Important, and confirmed.** The spec §2 self-test for 10310 102 St NW could never fail in 2025. It filtered the raw `house_number == "10310"`, but 2025 writes `"10310.0"`: the 2025 data has 0 rows of `10310` and 36 of `10310.0`. The only one with "102" in its street is on `102 AVENUE NW`. The fix filters on `typed()`'s normalised `house` column. The real 2025 count is still 0, so S1 doesn't change, but now it is a real measurement.
  2. **Nit, latent.** C5's markdown table used `tot.slice(1, 25)`, which assumed row 0 was "nothing changed". It now filters out the all-false combination (`pl.any_horizontal(flags).fill_null(True)`). The fix also showed that the 25th row was a tie at 4 accounts, which flipped between runs. Ties now sort by the flag columns.
  3. **Nit, cosmetic today.** The report header printed only 2012's publisher stamp. It now prints every distinct stamp. All 14 slices share `Mon, 12 Jan 2026 15:09:57 GMT`, so the output is unchanged.
- **Fix the class:** I grepped for other equality checks on raw float-format fields (`house_number`, `suite`, `year_built`, `lot_size`) and found none.
- **3 new tests** in `tests/test_profile_panel.py`:
  - `test_self_test_known_counts_the_2025_float_house_number`
  - `test_c5_markdown_drops_only_the_nothing_changed_row`
  - `test_run_header_gives_every_publisher_stamp`

  Reverting each fix turned exactly its own test red.
- **Verified:** 262 passed, 1 skipped. Every `scripts/check_*.py` exited 0. The real profile ran (exit 0, 41 tables). Diffing the report with its lines sorted showed only C5's 25th row changed, plus the known C3 and D2 order noise.
- **PR #20** (`eecba2e`) was merged by the owner on 2026-12-02 at 19:27Z, with CI green. Merge commit `bb68c79`. `eecba2e` was confirmed on `origin/master` with `merge-base --is-ancestor`.
- **GitHub webhooks/Actions incident, 2026-12-02 16:26–20:51 UTC** (githubstatus `121bhnw0ptrb`):
  - PR #19 was opened during it and never got a `pull_request` run; dropped events are not redelivered.
  - At `server`'s request, made on the owner's behalf, I pushed an empty commit `a3bb9c4` to `docs/handoff-s9`. Its run (46977522109) passed in 18 s.
  - The owner merged #19 on 2026-12-02 at 22:09Z (`a8c05be`), and I told `server` the result.
- **Archived** `2026-11-29_assessment-downloader.md` to `session-summary/archive/`, to keep 3 summaries at the top level.

### ⚠️ In Progress
- Nothing is half-done in code.
- The owner hasn't answered the linker question (§4 step 2).

### ❌ Blocking Issues
- None.
- **Auto mode denied two actions** as "Destructive or Unwanted Actions": `gh pr close 19` and `gh pr merge 19`, even though #19 met the self-merge rule. The owner merged it themselves. Expect PR merges and closes from this session to need the owner.

## 3. Technical Learnings
- **A PR with no checks at all is not a stuck test.** If `gh pr checks` says "no checks reported" and `actions/runs?head_sha=<full sha>` has `total_count` 0, the trigger was never received. Check githubstatus first (curl needs `allowed_domains: www.githubstatus.com`).
- **Re-triggering a dropped run:**
  - Close and reopen the PR, or push an empty commit.
  - Reopening PR #20 *during* the incident did not start a run either. Its run (19:06Z) arrived late.
  - The empty commit after recovery worked within seconds.
- **The `head_sha` filter on `actions/runs` needs the full 40-character SHA.** A short SHA returns 0.
- **`gh` loses its credentials inside `$(...)`, chains and loops** under the sandbox. The memory `sandbox-bare-git-push` already records this. Use bare calls; `gh pr checks N --watch` works bare for waiting on a run.
- **C5 and the other `md=` subsets:** `Report.table(..., md=...)` stores the subset shown in markdown, and tests can reach it via `rep.sections`. `rep.csvs` holds only the full frames.
- **Still nondeterministic:** C3's rename lists and D2's pivot column order change from run to run; the values don't. Compare reports with `diff <(sort a) <(sort b)`.
- **`.gitmodules` "Permission denied" warnings** on `git fetch` and `switch` come from the sandbox. They are harmless.

## 4. Next Steps (prioritized)
1. **Confirm with the owner that the claude.ai Project was synced after PR #18.** S9 asked for it, and nobody has confirmed. The paths:
   - `data/DATA.md`
   - `docs/SPEC_panel_profile.md`
2. **Ask the owner about the two linker-shaped findings, before T-3.** Should either be locked as a `DECISIONS.md` row now, or left for the linker plan?
   - Bare-land condos are not a group.
   - Link by account number, and treat position as a replat detector, not a link key.
3. **T-14: profile stage 2.** Ring counts in B, D and F, and blocks H–K. It needs:
   - station points from `fhxi-cnhe`;
   - a hand-kept NAIT point;
   - a download of `dkk9-cj3x`.

   Plan first, because it adds a download.
4. **T-3: the linker plan**, after T-14.
5. **Optional:** make C3 rename-list order and D2 column order deterministic, so report diffs are clean. Add a TODO item first if you want it tracked.
6. **Ask the owner** whether to evaluate the template update: 9 files, `12893bf...601eb10`. It is still unevaluated.
7. **Leave the `DATA_ISSUES.md` rows marked NOT SENT** until the owner decides whether and how to report them to the City.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`, then run `gh issue list --state open` as a bare call.
- `git fetch origin`, then `git fetch origin master:master` to fast-forward. Work from `origin/master`, at `a8c05be` or later.
- Make new branches with `git switch -c <name> --no-track origin/master`, and push with a bare `git push -u origin <name>`.
- PR bodies go through `--body-file` in the session scratchpad.
- Tests: `.venv/bin/python -m pytest tests -q` should give 262 passed, 1 skipped.
- The profile: `.venv/bin/python -m src.profile_panel`. Check `free -g` and `/proc/loadavg` first; it needs about 10 GB RSS and takes about 20 s.
- Disk: 6.8 GB free on 2026-12-02.
