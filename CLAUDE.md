# Claude Instructions

<!-- TEMPLATE: replace every <angle-bracket> placeholder; delete this comment.
     Keep this file short — it is loaded into EVERY session. Pitfalls, rationale
     and conventions that differ from defaults belong here; anything Claude can
     derive from the code (layout, dependency lists) does not. -->

## Project
Edmonton land value: model land values and estimate how much city investments (and the events and changes that matter most over time) contribute to them, shown on an interactive map. Sibling of `edmonton-tax-viz`, which already handles Edmonton assessment and parcel data (scoping 2026-11-14).

- **Who it's for:** Edmontonians, council watchers and reporters asking whether a city investment raised the value of property near it.
- **What it answers:** how much a city investment (first an LRT line) changed assessed values near it, compared with similar areas farther away, and how sure we can be.

<!-- TEMPLATE: write the two lines above at project start, before any code; edit them when
     they change. They feed the Claude web brief, and a portfolio case study's Summary
     cites them later instead of restating them. A project that can't fill them yet
     is still scoping. -->


## Key Files
- `TODO.md` — living backlog and **the source of truth for progress**. Read it first to know what to work on; update it in place as items open/close. Session summaries narrate *what happened*; TODO.md owns *what's left*. Never redo a closed item without asking — its `## Done` section lists every closed item in one line each. Conversely, an *open* item can be stale — reproduce the symptom and re-measure the stated cause before acting on it. **When an item closes, move its body to `docs/TODO_archive.md` and leave a `## Done` line** (`python tools/todo_archive.py` does it in bulk) — this file is read every session, so it must hold live work, not history.
- `docs/DECISIONS.md` — append-only index of locked decisions: one row + pointer to the doc holding the full reasoning. **Add a row whenever a decision locks.** Check it before re-opening anything that feels "already settled".
- `docs/CHANGE_PIPELINE.md` — the path a change takes, in order: before the PR, the PR, merging, after the merge, and when to stop and ask. **Read before opening your first PR of a session.**
- `docs/TOKEN_EFFICIENCY.md` — context/token hygiene (what NOT to read raw, session-summary archiving) and disk use (scratch intermediates, `df -h /` before a big build). **Read before bulk-reading data or summaries.**
- `docs/DATA_ISSUES.md` — register of defects in data we DON'T control: evidence, what it breaks here, and **whether the publisher has been told**. A finding that never leaves the repo is the standing failure mode; "the artifact exists" is not sent.
- `docs/ASSUMPTIONS.md` — index of the premises a published number rests on that no guard proves: status, rough size if wrong, pointer to the evidence. **Add a row when a number starts resting on something unproven; read it before scoping an audit.** Rows copy no figures.
- `docs/AUDIT_LEDGER.md` — coverage map of executed audit runs. **Add a row when an audit executes; check it before scoping a new one.**
- `data/DATA.md` — data source details, column names, known quirks. **Read before touching any data files. Update if you discover anything new.**
- `docs/REMOTE_VM.md` — **read FIRST in a Claude Code web/remote VM session**: network-policy constraints, environment setup.
- `docs/WEB_CACHE_BUSTING.md` — **read when the project first ships a web page**, or before touching the build step that stamps asset URLs.
- `docs/CLAUDE_WEB.md` — **read before a Claude web research chat**: the generated brief (`scripts/make_brief.py`), claude.ai Project sync, the reply format. `docs/SCOPE.md` is its one hand-kept input. **A PR that changes a synced file (`docs/BRIEF.md`, `docs/SPEC_*.md`, `docs/ARCHITECTURE.md`, `data/DATA.md`) opens its description with "After merge: press Sync in the claude.ai Project." and the changed synced paths, one per line** — the web side cannot notice it is stale, and the owner syncs by ticking paths. Asked "what do I sync?", answer with the paths first.
- `docs/COPIER.md` — **read before pulling template changes** (`copier update`) or starting a project from the template.
- `session-summary/` — session handoff notes. **`git fetch` first**: if local master is behind `origin/master`, pull before choosing the newest handoff — a handoff that landed only on origin is the one you need, and a local copy can be dozens of PRs stale. Read the latest before starting work; older ones live in `session-summary/archive/` (don't bulk-read them).
- `docs/SCOPE_research.md`: what the 2026-11-14 prior-art and data research established (prior art, Edmonton datasets and defects, assessment circularity, candidate events) and the decisions planning must make. **Read before planning or scoping any build.**
- `docs/SPEC_event_study.md`: the LRT event-study design (timing, sample, rings, comparison group, placebo-based uncertainty) and the gates that decide whether the Metro Line or Valley Line SE is the first result. Design choices locked 2026-11-16. **Read before planning the linker, the events table or the event-study module, and before quoting any LRT effect.**
- `docs/SPEC_events_table.md`: the hand-kept table of dated events (`data/events.csv`, built 2026-11-29; `src/events.py` derives the rolls and checks the rows), the rule from a date to the first affected assessment roll, and every Metro Line, Valley Line SE and airport date found so far with its source. **Read before coding or quoting any event date.**
- `docs/SPEC_map_display.md`: what the map shows for each kind of result: observed values on hexagons, estimates on rings in three states, the panel chart, the city-wide trend, and how the sibling map builds tiles. **Read before planning the map build or any output the map reads.**
- `docs/SPEC_panel_profile.md`: what the profile of the raw assessment files must measure (account persistence, coordinate shifts, splits and renumberings, property groups, the current-roll join) and which linker decision each measurement feeds. Approved 2026-11-29 in two stages; stage 1 (blocks A–G) is built as `src/profile_panel.py`. **Read before writing or running the profile, and before writing the linker plan.**
- `docs/SPEC_panel_linker.md`: the linker plan (T-3): link keys, splits and rebuilds, property groups, the fixed position, the current roll, 2024–25, and the output files, each with the profile evidence. Proposed 2026-12-05, waiting for the owner. **Read before building or changing `src/build_panel.py`, and before the event-study plan.**
- `docs/SPEC_gates.md`: the gates plan (T-6): blinding, the estimator, weights, placebo draws, each gate as computed, and the inputs still missing (market areas from T-1). Approved 2026-12-08. **Read before building `src/gates.py` or the event-study module.**
- <`docs/SPEC_*.md`, `docs/ARCHITECTURE.md`, `docs/RUNBOOK.md` … add as they are written, one line each, with WHEN to read it>

## Token Efficiency
- **Never `Read` raw data files** (`.geojson`/`.csv`/large `.json`) — inspect via a small python summary instead. See `docs/TOKEN_EFFICIENCY.md`.
- Read only the **latest** session summary for your role; keep the 3 most recent **per role** at top level, archive older — enforced by `tests/test_loaded_path.py`. A second session on a worktree (`<repo>-<role>`) ends its handoff names with `-<role>`, and the role is listed in `ROLES` in `scripts/handoff_gap.py` (the test and the SessionStart hook both read it).

## Session Management
- **At session start, run `gh issue list --state open` — nothing pushes these to a model.** Automated reports file GitHub issues that email the owner and nobody else; a session sees them solely by going to look. ⚠️ **A working guard on a channel nobody reads is the standing failure mode** — treat an unread report as a finding, not as background.
- Always run `/handoff` before `/clear` — never wipe context without a written record in `session-summary/`. **You do not need to be told when one is owed**: the `SessionStart` and `SessionEnd` hooks run `scripts/handoff_gap.py`, which names the commits and uncommitted files that landed after the newest handoff was last committed, and **says nothing when nothing is owed**. Silence there means no code has moved — not that the record is good.
- Commit after each working unit with a descriptive message, rather than batching a session into one commit.
- **Pushing is normal — push proactively after committing, in every environment.** Standing authorization; it overrides the harness default of pushing only when asked.
- **No timed PR check-ins, in any environment.** Each wake is a full turn that re-sends the whole context, and a PR waiting overnight on the owner's merge gains nothing from one. Never re-check a PR on a timer: not `send_later` or a trigger (cloud), not `/loop`, `CronCreate` or `ScheduleWakeup` (local CLI, e.g. a long-running tmux session). In a cloud session, subscribe to PR activity so CI and reviews still arrive; locally, check the PR at the next real turn. Details: `.claude/skills/steward/SKILL.md`.
- **Remote/cloud VM sessions: commit + push at every natural checkpoint.** The container is ephemeral; unpushed work is LOST when it is reclaimed. Never hold work waiting for a "push it". Quirks: `docs/REMOTE_VM.md`.
- **⚠️ The owner merges PRs MID-SESSION, often within minutes. Re-check before EVERY push to an existing branch — not once per session.** Commits pushed after the PR merged land on a dead branch: on origin, not on master.
  - Enforced by `.githooks/pre-push`, which blocks a push to a branch whose PR is `MERGED`. **A fresh clone must enable it: `git config core.hooksPath .githooks`.** It fails OPEN (no `gh`, no auth, no network, no PR), so it can never be the reason work goes unsaved. Escape hatch: `git push --no-verify`.
  - After any merge, confirm the work actually landed: `git merge-base --is-ancestor <sha> origin/master`. A merged PR is necessary, not sufficient.

## Code Style
- **A decision that protects a number is a test first, prose second.** Write the guard, then the `DECISIONS.md` row cites its ID; a row with nothing to cite is tagged `[unverifiable]`. `scripts/check_decisions_log.py` gates new rows on the merge path.
- Keep processing steps as separate, independently runnable modules in `src/`
- No silent data drops — flag unmatched or missing records explicitly
- <domain-specific invariants, e.g. "Always set CRS explicitly before any area calculation">

## Comments & Scope
- Comments only where the *why* is non-obvious. Don't narrate what the code plainly does.
- Make the **smallest change that satisfies the request**. Don't refactor, rename, or reformat code you weren't asked to touch. No new files unless required.
- No abstractions for a single use case — inline until there are 3+ call sites. (The `src/` module split is a deliberate architecture choice, not an abstraction to collapse.)
- Deleting obsolete code is valid and **preferred** over leaving it behind.
- **Propose the plan first** for: a new module, a change to a data contract or output schema, or anything that changes CI behaviour. Routine edits don't need a proposal.
- These are scope rules, not verification rules. They do **not** relax `no silent data drops`, the guard scripts, or reproducing a bug before fixing it — data projects fail by silent-correctness, and that discipline is why failures get caught.

## Deployment Horizon
- Configurable paths over hardcoded ones
- Structured output over print statements for logging
- Clean module boundaries so rendering can be swapped out later
