# TODO

The source of truth for what's left. Read first every session; update in place.

**Format contract** (`tools/todo_archive.py` depends on it): top-level items are
`- [ ]` / `- [x]` lines directly under `## Open work`; `###` sub-headings may
group them; closed items are moved to `docs/TODO_archive.md` by the tool, which
leaves a one-line stub under `## Done`. An open item can be stale — reproduce the
symptom and re-measure the stated cause before acting on it.

**Item IDs** (`tools/todo_ids.py`, checked by `tests/test_todo_ids.py`): each
item line starts `- [ ] **T-12. Title.**`. An ID is never reused or renumbered,
and the `## Done` stub keeps it. `python tools/todo_ids.py --next` gives the next
free one; `--assign` numbers items that have none (the check is off until a repo's
first ID). Sub-steps are cited as
"T-12 step 3". `Owner runs:` lines take no ID.

**By-hand actions** only the owner can do (a command a session's permissions
block, a settings change) go under `### Waiting on the owner`, the last group in
`## Open work`, one line each, so they can be collated across repos with
`grep -n '^- \[ \] \*\*Owner runs:'` (anchored, so this example doesn't match):
``- [ ] **Owner runs:** `<command or action>` — why · confirm: `<check>` · urgency · since YYYY-MM-DD``
The SessionStart hook lists the open ones; run each `confirm:` check and tick
the lines that pass.

## Open work

### v1: the Metro Line study (in order)
- [ ] **T-1. Build neighbourhood-to-market-area membership** (nine assessment market areas plus the River Valley submarket). The boundaries are map images in the appendix of `2026_RES_Improved.pdf`; no open dataset was found. Needed for the same-market-area comparison rule in `docs/SPEC_event_study.md` §5. Also look again for the 2012–2022 methodology guides, which §3A could not find. Done when: a hand-kept table with its source page exists, or the owner drops the rule.
- [ ] **T-5. Find the event dates and sources still missing** (`data/events.csv`; edit the row, never a doc). Each from a primary source: the day of the March 2013 federal announcement (`vlse_p3_canada_fund`); the provincial release for 2014-03-11 (`vlse_alberta_commitment`); financial close (`vlse_financial_close` rests on company releases); the Valley Line SE corridor and concept-plan approvals and the phased airport-closure decision (all before June 2011, where the council-minutes dataset begins; no rows yet); when Metro Line speed restrictions ended for good; which neighbourhoods the Airport Protection Overlay covered. Also record the URLs for the three Government of Canada releases (2012-11-16, March 2013, 2016-04-22) and the CTV report, read in S4 without one. The City's Valley Line booklet (August 2016, page images) likely holds the early history and needs a PDF renderer this box lacks. Done when: each is a row or a corrected row, or recorded as not findable.
- [ ] **T-19. Owner copies the template's `.claude/skills/handoff/SKILL.md` (b0e2889)** — the sandbox blocks writes to `.claude/skills`, so the template pull to b0e2889 left it at 12893bf. The change is one sentence (a worktree session's handoff name ends `-<role>`). `_commit` already says b0e2889, so the drift notice won't offer it again. Done when: `git -C <template clone> show b0e2889:.claude/skills/handoff/SKILL.md | cmp - .claude/skills/handoff/SKILL.md` is silent.
- [ ] **T-20. Owner rules on Valley Line SE's G2 reference roll.** Measured against 2016, which is after funding, the 2012–2014 test fails on the anticipation it was meant to tolerate (`docs/FINDINGS_event_study_gates.md` F2). Proposed: reference 2014, judge 2012–2013, report 2015–2016. Done when: a `docs/DECISIONS.md` row amends 2026-11-16, and `src/gates.py` has a test with a funding shift that goes red on the old reference. Before T-17.
- [ ] **T-21. Owner rules on G4's rolls and the airport in the comparison group.** G4 reads 2015–2016, which can show about 12% and 32% of an airport effect; the headline carries all of it (F1, same doc). Proposed: also read 2022–2023, and fix the airport-side comparison rule before any result is seen. The 0–1,600 m pretend ring must then drop accounts near real stations. Done when: decided, built and tested. Before T-17.
- [ ] **T-22. Owner rules on placebo spacing and G3's reading.** Scattered pretend stations give too narrow a band for a real line (F3); G3's share does not support a distance gradient (F4). Proposed: draw each set within the real line's span; report block similarity beside G3. Done when: decided, built and tested. Before T-17.
- [ ] **T-18. Owner rules on the gates interpretations the T-6 PR lists** (`docs/SPEC_gates.md`): the 1991+ year-built band (spec says 1991–2011; 2012 builds join it), the downtown-edge rule that puts every account nearer an edge station than a core one in `edge_station` at any distance, and the other readings listed in the PR body. Done when: each is approved (a `docs/DECISIONS.md` row) or changed in `src/gates.py`, before T-17's gates are read. The audit recommends approving items 1 and 2 (`docs/FINDINGS_event_study_gates.md`, "For T-18").
- [ ] **T-17. Run G1, G2 and G4 once T-1's market-area table exists** (precision, before-years, airport; `docs/SPEC_gates.md` §4). Needs T-1, T-6 and T-20 to T-22. Done when: the owner has seen all five gate results, the verdict table is copied into the spec, and the first case is confirmed or switched.
- [ ] **T-7. Event-study module, first case.** New module, so plan first; the design is `docs/SPEC_event_study.md`, and the first case is whichever line the gates leave standing. Includes the Allinott replication arm. Add `docs/ASSUMPTIONS.md` rows with the first estimate.
- [ ] **T-8. Second LRT case.** The other line, or the Metro Line's "not estimable" write-up if it failed. Valley Line SE's opening effect is one flagged point from the current roll.
- [ ] **T-9. Map v1.** Plan first. What the reader sees is `docs/SPEC_map_display.md` (the two-layer design is approved; its §8 choices 2–4 are open). Stack is locked (`docs/DECISIONS.md`). How `edmonton-civic-map` builds tiles is recorded in that spec's §7: measure the hexagon GeoJSON's gzipped size before choosing PMTiles. Read `docs/WEB_CACHE_BUSTING.md` first.

### Later (each needs its own plan)
- [ ] **T-10. Owner decides on sales data** once a Metro Line result exists.
- [ ] **T-11. Land layer.** Estimated land value per m².
- [ ] **T-12. Downtown study.** Downtown as one unit (synthetic control).
- [ ] **T-13. Zoning 2024 change and reversal.** Gated on the land layer and a usable post-2024 roll; the reversal half on the 2028 roll. Check the Edmonton and Calgary repeal dates against primary sources first.

### Waiting on the owner

## Done

Closed items moved out of `## Open work` live in **`docs/TODO_archive.md`** — one line each below, reasoning there.

- [x] **T-6. Build `src/gates.py` and run G3 and G5** — 2026-12-11 · `docs/TODO_archive.md`

- [x] **T-16. Valley Line West station points and dates, for the comparison zone.** — CLOSED 2026-12-05 · `docs/TODO_archive.md`

- [x] **T-15. Pin the Metro Line's NAIT station point from a City source.** — CLOSED 2026-12-05 · `docs/TODO_archive.md`

- [x] **T-4. Panel linker, `src/build_panel.py`,** — 2026-12-05 · `docs/TODO_archive.md`

- [x] **T-3. Write the linker plan** — 2026-12-05 · `docs/TODO_archive.md`

- [x] **T-2. Profile the raw panel, stage 1** — CLOSED 2026-12-05 · `docs/TODO_archive.md`
- [x] **T-14. Profile the raw panel, stage 2:** — CLOSED 2026-12-05 · `docs/TODO_archive.md`

- [x] **Events table, `data/events.csv`** — CLOSED 2026-11-29 · `docs/TODO_archive.md`

- [x] **Assessment downloader, `src/download_assessments.py`** — CLOSED 2026-11-29 · `docs/TODO_archive.md`

- [x] **Foundational planning.** · `docs/TODO_archive.md`
- [x] **Answer the `docs/CHANGE_PIPELINE.md` "This project's fit" table.** · `docs/TODO_archive.md`
- [x] **Owner reviews `docs/SPEC_event_study.md`.** All eight §11 choices answered 2026-11-16 and recorded in `docs/DECISIONS.md`. · `docs/TODO_archive.md`
