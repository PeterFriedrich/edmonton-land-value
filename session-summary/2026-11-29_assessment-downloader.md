# 2026-11-29: assessment downloader and first download handoff (S5)

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch during the session.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-11-29, S5. S4 is `session-summary/2026-11-16_events-and-map-specs.md`.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, and show it on an interactive map.
- **This session:** build the approved downloader `src/download_assessments.py` and pull every assessment year into `data/raw/`.

## 2. Current State
### ✅ Completed
PR #10 is merged (merge `b6a79e2`), and its last commit `4c49a5f` is confirmed on `origin/master` with `git merge-base --is-ancestor`.
- **`src/download_assessments.py`** (new). It pages `qi6a-xuwt` with `$where=assessment_year=<Y>` and `$order=:id` at 50,000 rows a page, then the current roll `q7d6-ambg`. It writes `data/raw/assessments_<Y>.parquet`, `data/raw/current_roll.parquet` and `data/raw/manifest.json`.
  - **Storage:** every value is stored as nullable text exactly as the API sent it, plus Socrata's `:id`. A missing key is stored as null, never `''`. `point_location` and other non-text values are stored as JSON text.
  - **Manifest:** for each slice it records the dataset, year, rows, server count, the publisher's `Last-Modified`, fetch time, an `incomplete` flag (2024 and 2025), the field list and a sha256.
  - **A slice is refused when:** its rows differ from `count(*)` (taken before and after paging); the server count moves during the download; an `:id` repeats or is missing; a row is from another year; a field isn't in `X-SODA2-Fields`; or `Last-Modified` changes mid-slice.
  - **The whole run is refused when:** a row has a null year; the year counts don't sum to the dataset count; or less than 2 GB is free.
  - **Network:** `fetch` retries 5xx, 429 (honouring `Retry-After`), resets, and truncated gzip or JSON bodies. It does not retry other 4xx.
  - **Exit codes:** `main` logs failures as JSON lines and exits 1.
- **`tests/test_download_assessments.py`:** 21 tests against a fake SODA2 server. Each of the 17 guards was mutated on purpose and its test went red, then restored. The parquet tests need pyarrow and use `importorskip`.
- **Dependencies:** `certifi==2026.11.20` and `pyarrow==26.0.1` were added to both `requirements.txt` and `requirements-ci.txt`, and installed into `.venv` with `uv pip install --python .venv/bin/python …`. The venv has no pip.
- **Review:** `/code-review medium` raised 8 findings. 7 were fixed, and 1 was not needed (`assessment_year` is typed `number` on the server).
- **The download, 2026-11-29, 09:33–10:09 UTC:** all 14 years plus the current roll, each equal to its server count, with no retries.
  - Historical total: 5,501,958 rows. The current roll has 439,806 (439,825 on 11-14).
  - `data/raw/` holds 175 MB (gitignored).
  - **This ran on the code from before the review fixes.** The two run-level guards added afterwards were checked by hand against the live server: the year sum equals the total, and 0 rows have a null year.
- **`data/DATA.md`:** retrieval vintage, the API types, the current roll's fields, and the coordinate finding below.
- **`TODO.md`:** the downloader item is closed and archived with `tools/todo_archive.py`.

### ⚠️ In Progress
- Nothing half-done.

### ❌ Blocking Issues
- None.

## 3. Technical Learnings
- **Coordinates were regenerated in 2024.**
  - 2012–2023: latitude has at most 5 decimals (about 1 m). Rows with no coordinates: 326–381 a year in 2012–2015, 1,218–3,996 in 2016–2022, and 9,472 in 2023.
  - 2024, 2025 and the current roll: full precision with no nulls.
  - The first row of 2023 sits about 90 m from its 2024 position.
  - This is why the 2024–25 files are about 40% larger. It feeds the linker's position tolerance (`docs/SPEC_panel_profile.md`).
- **Publisher stamps:** `qi6a-xuwt` `Last-Modified: Mon, 12 Jan 2026 15:09:57 GMT`; `q7d6-ambg` `Mon, 23 Nov 2026 09:51:47 GMT`.
- **SoQL details:** `$select=*, :id` works, but `:id, *` is refused ("Star selections must come at the start"). Socrata leaves the key out of a null `$group` row. One year takes about 2.5 minutes to download.
- **⚠️ The Bash sandbox trial starts this session** (approved by the owner; config is the `sandbox` block in `.claude/settings.local.json`, owned by `server`):
  - `gh *`, `git push|pull|fetch *` run unsandboxed only as a bare Bash call. Any `&&`, `;`, pipe, redirect, `cd`, `git -C` or `$(…)` keeps the call sandboxed, and then the push fails with "could not read Username for 'https://github.com'". I piped the first push, and it failed for this reason.
  - Writes to `.git/config` are blocked in the sandbox. `.git/config.lock` is a sandbox placeholder; leave it. `git checkout -b X origin/master` fails ("could not lock config file") because it writes upstream tracking. Use `git switch -c X --no-track origin/master`, which was tested and works.
  - Unix sockets and reading `~/.config/gh` or `~/.ssh` are blocked on purpose.
  - Network calls need `allowed_domains` (for example `data.edmonton.ca`, `pypi.org`, `files.pythonhosted.org`).
  - This is also recorded in auto-memory (`sandbox-bare-git-push`).
- **Template update pending:** the session-start notice reports 8 template files changed since `49c205b`. Not evaluated or applied. See `docs/COPIER.md` §"When the session-start notice appears".
- **Disk:** 7.9 GB free after the download.

## 4. Next Steps (prioritized)
1. **Coding session: run the profile**, following `docs/SPEC_panel_profile.md`, on the `data/raw/` files. Its block on coordinate shifts should include the 2023→2024 regeneration above.
2. **Coding session: write `data/events.csv`** from `docs/SPEC_events_table.md` §4, with the date-to-roll rule, its test against the five worked cases in §2, and the row guards in §3, each broken on purpose once. Then point `docs/SPEC_event_study.md` §3 at the file.
3. **Tell the owner about the template update** (8 files) and evaluate it if they want it.
4. **Build neighbourhood-to-market-area membership** from `2026_RES_Improved.pdf`. The same-market-area rule is blocked on it.
5. **Find the event dates still missing a primary source** (the list is in the `TODO.md` events-table item).
6. **Planning, after the profile report exists:** the linker plan (`docs/SPEC_panel_profile.md` §6).
7. **Ask the owner** the three open choices in `docs/SPEC_map_display.md` §8 when the map build is planned.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`, then run `gh issue list --state open` as a bare call. It showed no open issues on 2026-11-29.
- Branch with `git switch -c <name> --no-track origin/master`; `feat/download-assessments` is merged and dead. Push with a bare `git push -u origin <name>`.
- Tests: `.venv/bin/python -m pytest tests -q` (145 passed, 1 skipped). Guards: `for c in scripts/check_*.py; do .venv/bin/python "$c"; done` (the doc-citation guard prints 33 warnings and exits 0).
- Re-download: `.venv/bin/python -m src.download_assessments` (all years plus the current roll, about 40 min), or `--years 2012 2013 --no-current`. Pass `allowed_domains: ["data.edmonton.ca"]` under the sandbox.
- Read parquet with `.venv/bin/python` (pyarrow is installed; pandas is not).

---

# 2026-11-29: template update and events table handoff (S6)

## 0. Session Metadata
- **Model:** Opus 5.5 (`claude-opus-5-5`); no model switch during the session.
- **Effort:** `high` (checked with `echo "$CLAUDE_EFFORT"`).
- **Date / session #:** 2026-11-29, S6, written after S5 above in the same file.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, and show it on an interactive map.
- **This session:** the owner asked for "whichever one is easiest" from S5's next steps. It did two of them: the pending template update, then `data/events.csv`.

## 2. Current State
### ✅ Completed
- **PR #12, template update `49c205b..74ac13c`: merged.** Its commit `329fac9` is confirmed on `origin/master` with `git merge-base --is-ancestor`.
  - **Ported by hand**, because `copier update` can't run under the sandbox (see §3).
  - **Six files were byte-identical to the template base**, so each took the new version whole: `.gitignore`, `scripts/check_decisions_log.py` (`rglob` finds nested tests), `scripts/check_fit_table.py`, `scripts/handoff_gap.py` (SessionStart lists open `Owner runs:` lines), `tests/test_check_decisions_log.py` and `tests/test_handoff_gap.py`.
  - **`docs/CHANGE_PIPELINE.md` was merged with `git merge-file`.** The fit table came back as one conflict block. All 30 local answers were kept, and the Merging row was renamed to the template's new step.
  - **`TODO.md`** gained the `Owner runs:` format paragraph and an empty `### Waiting on the owner` group.
  - **`.copier-answers.yml`:** `_commit: 74ac13c`, set by hand.
  - **Break-on-purpose:** putting `glob` back for `rglob` turned the nested-test test red.
- **PR #13, events table: OPEN, waiting on the owner** (it changes `src/` and synced files).
  - **Branch and commit:** `feat/events-table`, commit `c1c3d70`.
  - **`data/events.csv`:** 31 rows (Metro Line 14, Valley Line SE 13, City Centre Airport 4).
  - **`src/events.py`:** `window`, `first_affected_roll`, `first_fully_affected_roll`, `window_share`, `rolls` and `load_events`. Run it with `python -m src.events`, which checks the file and prints JSON lines.
  - **`tests/test_events.py`:** 38 tests.
  - **Docs changed:** `docs/SPEC_event_study.md` §3, where the typed timing table became a pointer to the file; `docs/SPEC_events_table.md`, its status line and the new kind; `data/DATA.md`, an events section and a minutes quirk; `CLAUDE.md`; and `TODO.md`, where the events item is closed and archived and a new item, "Find the event dates and sources still missing", is open.
  - **Every computed first-affected roll matches the spec's §4 column.** The only ambiguous row is `metro_row_preparation` (2011–2013).
  - **Each guard was broken on purpose:** 10 mutations, and every one turned a test red. A bad row in the committed file also fails.
  - **Roles:** `event` rows are `metro_open_restricted`, `vlse_groundbreaking` and `vlse_opening`. Airport rows and the Metro service history are `confound`. Most pre-event funding and planning rows are `anticipation`.
  - **Kinds:** one was added, `construction_milestone` (tunnel breakthrough; spring-2014 construction complete). Spring 2014 is stored as 2014-03-01..05-31.
- **Tests on `feat/events-table`:** 193 passed, 1 skipped. Every `scripts/check_*.py` exits 0.

### ⚠️ In Progress
- PR #13 is waiting for the owner's merge. After it merges, confirm `c1c3d70` (or the squash commit) is on `origin/master`.

### ❌ Blocking Issues
- None. `docs/BRIEF.md` has never been generated, so `scripts/make_brief.py --check` reports it missing. That was true before this session and is not a blocker; flagged in PR #13.

## 3. Technical Learnings
- **`copier update` doesn't work under the sandbox:**
  - `~/.cache/copier` is read-only. `XDG_CACHE_HOME=$TMPDIR/...` gets past that.
  - The sandbox's untracked placeholder files (`.bashrc`, `.gitconfig`, `.mcp.json`, `.claude/agents`, and so on) make copier say "Destination repository is dirty".
  - The owner denied running it in a scratch clone.
  - **Workaround:** fetch each file at the old and new template commits from `raw.githubusercontent.com` with `curl` and `allowed_domains`. Copy the new version where the local file `cmp`s equal to the old one, and use `git merge-file local old new` otherwise.
  - Saved to auto-memory as `sandbox-copier-update`.
- **`gh pr create --body "…"` with backticks fails with "gh auth login".** Backticks are command substitution, which keeps the call sandboxed. Use `--body-file`, with the file in `/tmp/claude-1000/` (`$TMPDIR`).
- **Council minutes `7zht-i9ve`:**
  - It has a `motion_id` field. `?motion_id=<id>` fetches one motion's full `motion_description`.
  - **A multi-day meeting is dated to its first day.** All 248 rows of the 2011 budget meeting (meeting 648, held 2011-11-25..12-13) carry 2011-11-25. So `vlse_land_purchase` is stored as the range 2011-11-25..2011-12-13, which gives the 2013 roll either way.
  - Recorded in `data/DATA.md`.
- **Rows re-read on 2026-11-29:** the 11 council-minutes rows (`read_on` 2026-11-29), each against its motion id. Every date and claim matched spec §4. The other rows keep `read_on` 2026-11-16.
- **No URL was ever recorded** for the three Government of Canada releases (2012-11-16, March 2013, 2016-04-22) or for the CTV report (2014-03-11). Their `source` says so.

## 4. Next Steps (prioritized)
1. **After the owner merges #13: press Sync in the claude.ai Project**, with these paths:
   - `data/DATA.md`
   - `docs/SPEC_event_study.md`
   - `docs/SPEC_events_table.md`
2. **Confirm #13 landed:** `git fetch origin`, then `git merge-base --is-ancestor <landed sha> origin/master`.
3. **Coding session: run the profile**, following `docs/SPEC_panel_profile.md`, on `data/raw/`. Include the 2023→2024 coordinate regeneration (S5 §3).
4. **Build neighbourhood-to-market-area membership** from `2026_RES_Improved.pdf`. The same-market-area rule is blocked on it.
5. **Find the missing event dates and sources** (the open `TODO.md` item, including the 4 unrecorded URLs). Edit rows in `data/events.csv`, then run `python -m src.events`.
6. **Planning, after the profile report exists:** the linker plan (`docs/SPEC_panel_profile.md` §6).
7. **Ask the owner** the three open choices in `docs/SPEC_map_display.md` §8 when the map build is planned.
8. **Optional:** generate `docs/BRIEF.md` (`python scripts/make_brief.py --write`) if the owner wants the claude.ai brief. It has never existed here.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`, then run `gh issue list --state open` as a bare call. It showed no open issues on 2026-11-29.
- Branch with `git switch -c <name> --no-track origin/master`. Push with a bare `git push -u origin <name>`. Use `gh pr create --body-file <file>`.
- Tests: `.venv/bin/python -m pytest tests -q`. That gives 193 passed, 1 skipped once #13 is merged, and 155 passed, 1 skipped on master before it. Guards: `for c in scripts/check_*.py; do .venv/bin/python "$c"; done`.
- Events: `.venv/bin/python -m src.events` (exits 1 and lists the problems on a bad row).
- Council minutes lookups: `curl` `https://data.edmonton.ca/resource/7zht-i9ve.json?...` with `allowed_domains: ["data.edmonton.ca"]`.
