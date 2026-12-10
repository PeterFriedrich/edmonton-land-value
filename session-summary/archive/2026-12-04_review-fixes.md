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

---

# 2026-12-04 (S11): T-14 profile stage 2, half built on `feat/profile-stage2`

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-12-04, S11. S10 is above in this file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** T-14, profile stage 2: ring counts in blocks B, D, F and blocks H–K of `docs/SPEC_panel_profile.md`.

## 2. Current State
### ✅ Completed
- **Owner decisions this session:**
  - The claude.ai Project sync is **on hold**: the project is moving to a new claude.ai Project type soon. Don't ask about it again.
  - The two linker findings stay **unlocked until T-3** (no `DECISIONS.md` rows now):
    - bare-land condos are not a group;
    - link by account number, and use position to detect replats, not as a link key.

    T-3 must also supersede the 2026-11-14 linker row ("account number, then position within a tolerance").
  - **T-14 plan approved with my three defaults:**
    1. NAIT is the approximate point from spec §4 (53.5657, −113.5043), labelled approximate, with a TODO to pin it before T-6.
    2. The comparison zone is counted without the Valley Line West exclusion and without the market-area rule, labelled "upper bound". There will be a TODO for Valley Line West points (and to check whether the Capital Line south extension counts).
    3. The ring code stays inside `src/profile_panel.py`, with no new module.
- **`40447c5`: downloader, finished and tested.**
  - `src/download_assessments.py` has `CURRENT_ONLY = {current: q7d6-ambg, property_info: dkk9-cj3x, lrt_stations: fhxi-cnhe}`.
  - New arguments: `run(..., current=<keys>, history=True)`; CLI flags `--only KEY...` and `--no-history`. `--no-current` now skips every current-only slice.
  - New and updated tests in `tests/test_download_assessments.py`: 27 pass.
  - Fetched 2026-12-04:
    - `data/raw/property_info.parquet`: 439,806 rows, publisher stamp Mon 23 Nov 2026 10:07:42 GMT;
    - `data/raw/lrt_stations.parquet`: 54 rows, stamp Sat 28 Nov 2026 08:03:25 GMT.

    Both are in `manifest.json`.
- **`84aa0df` (WIP): stage-2 code.**
  - `data/stations.csv` is hand-kept: 15 event stations (Metro Line: MacEwan as the downtown edge, Kingsway RAH, NAIT; Valley Line SE: 12 stops, with Quarters, Churchill and 102 Street as the downtown edge).
  - New code in `src/profile_panel.py`: `load_stations`, `ring_expr`, `add_rings`, `anchor_points`, `by_ring`, `block_b_rings` (B5), `block_d_rings` (D7), `block_f_rings` (F8), `load_current`, `match_current`, `block_h` (H1–H3), `block_i` (I1–I2), `block_j` (J1–J2), `chain_present`, `block_k` (K1) and `spec4_checks` (S3); S4 lists the stations.
  - `block_d` now returns `links[pair] = {"one_to_one": {view: edges}, "classes": (vc, ac)}`.
  - `self_test_manifest` also checks the rows and sha256 of the 3 current-only files.
  - The CLI has `--stations`.
  - Branch pushed; there is **no PR yet**.
- **The real run worked:** `.venv/bin/python -m src.profile_panel --out-dir $TMPDIR/prof` finished in 45 s, peaked at 10.8 GB RSS and wrote 54 tables. The output was in the scratchpad, which may be gone.

### ⚠️ In Progress
- **Not re-run since the last edit.** K1's link counts now build on each other: each key keeps the links of the keys before it, so a position edge can't take a link away. The first run had `plus_position_25m` < `legal_or_address`. Also, `LABEL_INTS` now includes `year_missing_from` and `within_m`, so those years print without a thousands comma.
- **3 tests fail** in `tests/test_profile_panel.py`: `test_self_test_manifest_passes_then_catches_rows_and_sha`, `test_run_writes_the_report_on_a_synthetic_panel` and `test_run_header_gives_every_publisher_stamp`. The cause: `write_panel()` writes no current-only slices (`current_roll.parquet`, `property_info.parquet`, `lrt_stations.parquet` in the manifest) and no stations CSV. The run tests use years 2021–2023, so they must pass `position_year=2022` (or some year that's in the panel) and `stations_path=`.
- **No tests yet** for the stage-2 functions.

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
- **The current roll and `dkk9-cj3x` match exactly:** 439,806 accounts each, one to one, with identical latitude and longitude text. The legal description can be joined onto the current roll by account number.
- **`fhxi-cnhe`** has 29 names and no field for the line. Platform spread is at most about 93 m, and the mean of the platforms is used. The VLSE Churchill **Stop** and the Capital Line Churchill **Station** are separate names.
- **Ring rule as built** (`ring_expr`). The order: no position, then DOWNTOWN neighbourhood, then "nearest event station on the line is a downtown-edge one" (`edge_station`, at any distance). After that, the rings 0–400 / 400–800 / 800–1600, then `beyond_5km`. Within 5 km, `near_other_station` applies if any station not among the line's event stations is within 1,600 m; otherwise `comparison`. The position is the 2015 point, or the row's own point if there's none.
- **S3 doesn't reproduce spec §4's first counts.** Metro within 800 m: we get (909, 581, 4), the spec has (1,015, 786, 4). VLSE within 800 m: (8,932, 2,547, 18) against (9,093, 2,677, 19). The spec contradicts itself: §4 drops accounts whose nearest station is a downtown-edge one, while §5 measures distance to the nearest non-edge station. The build follows §4. The owner should settle this before T-6.
- **First-run findings** (put them in `data/DATA.md` once the re-run confirms them):
  - **I2:** the 2024–25 loss in the rings is 0–1 accounts per ring and line; city-wide it is 2,321 (2024) and 2,448 (2025).
  - **H2:** current to 2023 is 420,030 by account, 36 by legal description, 1,026 by address and 18,714 unmatched. In the rings almost everything matches by account; the VLSE comparison zone has 2,147 unmatched.
  - **J1:** 1 account in about 37,000 changes ring depending on which year's point is used.
  - **B5:** Metro 400–800 m persistence is 0.898, against VLSE 0.97–0.99.
- **Memory:** the profile peaks at about 10.8 GB. Check `free -g` first; about 14 GB were available today, with load around 4.

## 4. Next Steps (prioritized)
1. **Check out `feat/profile-stage2`** (`git switch feat/profile-stage2`, then `git pull`). Fix the 3 failing tests: extend `write_panel()` in `tests/test_profile_panel.py` to write the 3 current-only parquet files plus manifest entries (`dataset`, `file`, `rows`, `sha256`, `publisher_last_modified`), and a tiny stations CSV. Pass `position_year`/`stations_path` in the `pp.run(...)` calls.
2. **Write the stage-2 tests** (reintroducing each bug must turn exactly its own test red):
   - `load_stations`: unknown fhxi name, both a name and a point, no point, a line with only edge stations;
   - `ring_expr` edges at 400, 800, 1600 and 5000 m, plus edge-station, downtown, near-other-station and no-position cases;
   - `match_current` classes;
   - `chain_present` following a one-to-one successor;
   - K1's cumulative links (a position edge must not reduce the count);
   - `self_test_manifest` catching a missing current-only slice.
3. **Re-run the real profile** to `output/profile/`, then read K1, S3 and the notes.
4. **Close-out:**
   - `data/DATA.md`: the facts in §3 above, plus `dkk9-cj3x` and `fhxi-cnhe` retrieval details;
   - `docs/SPEC_panel_profile.md`: status line says stage 2 is built, and note the §4/§5 edge-rule conflict;
   - `TODO.md`: close T-14, and add new items for (a) pinning the NAIT point from a City source before T-6, (b) Valley Line West station points and dates (check the Capital Line south extension too), (c) owner decision on the §4/§5 downtown-edge rule;
   - a `DECISIONS.md` row only if something locks (nothing has so far).
5. **Run the full suite and every `scripts/check_*.py`**, chained with `&&` before the commit. Then open the PR. `data/DATA.md` and the spec are synced files, but the owner put syncing on hold, so mention them in the body without the Sync line, or ask.
6. **Still open from S10:** whether to evaluate the template update (`12893bf...601eb10`, 9 files), and the `DATA_ISSUES.md` rows marked NOT SENT.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; run `gh issue list --state open` as a bare call (`gh` loses its credentials in chains under the sandbox).
- `git fetch origin && git switch feat/profile-stage2`.
- Tests: `.venv/bin/python -m pytest tests -q` gives 3 failed, 265 passed, 1 skipped at `84aa0df`.
- Profile: `.venv/bin/python -m src.profile_panel` (about 45 s, about 10.8 GB). Redownload the new sets with `.venv/bin/python -m src.download_assessments --no-history --only property_info lrt_stations`, which needs `allowed_domains: data.edmonton.ca`.
- Disk: 5.5 GB free on 2026-12-04. `data/raw/` grew by about 18 MB.
- An untracked `.bash_profile` is in the repo root, probably left over from the sandbox. Leave it alone.
