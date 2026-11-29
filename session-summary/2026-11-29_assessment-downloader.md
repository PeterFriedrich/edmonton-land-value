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
