# TODO

The source of truth for what's left. Read first every session; update in place.

**Format contract** (`tools/todo_archive.py` depends on it): top-level items are
`- [ ]` / `- [x]` lines directly under `## Open work`; `###` sub-headings may
group them; closed items are moved to `docs/TODO_archive.md` by the tool, which
leaves a one-line stub under `## Done`. An open item can be stale — reproduce the
symptom and re-measure the stated cause before acting on it.

**By-hand actions** only the owner can do (a command a session's permissions
block, a settings change) go under `### Waiting on the owner`, the last group in
`## Open work`, one line each, so they can be collated across repos with
`grep -n '^- \[ \] \*\*Owner runs:'` (anchored, so this example doesn't match):
``- [ ] **Owner runs:** `<command or action>` — why · confirm: `<check>` · urgency · since YYYY-MM-DD``
The SessionStart hook lists the open ones; run each `confirm:` check and tick
the lines that pass.

## Open work

### v1: the Metro Line study (in order)
- [ ] **Build neighbourhood-to-market-area membership** (nine assessment market areas plus the River Valley submarket). The boundaries are map images in the appendix of `2026_RES_Improved.pdf`; no open dataset was found. Needed for the same-market-area comparison rule in `docs/SPEC_event_study.md` §5. Also look again for the 2012–2022 methodology guides, which §3A could not find. Done when: a hand-kept table with its source page exists, or the owner drops the rule.
- [ ] **Profile the raw panel**, following `docs/SPEC_panel_profile.md` (blocks A–K, the two rules, the self-tests). A coding task; the spec says what to measure and what the report looks like. Done when: the report exists, its self-tests pass, and new facts are in `data/DATA.md`.
- [ ] **Write the linker plan** from the profile report, deciding the items in `docs/SPEC_panel_profile.md` §6 (link-key order, position tolerance, splits and rebuilds, property-group rule, fixed position, current-roll join, 2024–25). Done when: the owner has approved or changed the plan.
- [ ] **Panel linker, `src/build_panel.py`.** Blocked on the plan above.
- [ ] **Find the event dates and sources still missing** (`data/events.csv`; edit the row, never a doc). Each from a primary source: the day of the March 2013 federal announcement (`vlse_p3_canada_fund`); the provincial release for 2014-03-11 (`vlse_alberta_commitment`); financial close (`vlse_financial_close` rests on company releases); the Valley Line SE corridor and concept-plan approvals and the phased airport-closure decision (all before June 2011, where the council-minutes dataset begins; no rows yet); when Metro Line speed restrictions ended for good; which neighbourhoods the Airport Protection Overlay covered. Also record the URLs for the three Government of Canada releases (2012-11-16, March 2013, 2016-04-22) and the CTV report, read in S4 without one. The City's Valley Line booklet (August 2016, page images) likely holds the early history and needs a PDF renderer this box lacks. Done when: each is a row or a corrected row, or recorded as not findable.
- [ ] **Run the gates in `docs/SPEC_event_study.md` §7 on the linked panel** (precision, before-years, granularity, airport, composition), before any after-year estimate is looked at. Done when: the owner has seen the gate results and the first case is confirmed or switched.
- [ ] **Event-study module, first case.** New module, so plan first; the design is `docs/SPEC_event_study.md`, and the first case is whichever line the gates leave standing. Includes the Allinott replication arm. Add `docs/ASSUMPTIONS.md` rows with the first estimate.
- [ ] **Second LRT case.** The other line, or the Metro Line's "not estimable" write-up if it failed. Valley Line SE's opening effect is one flagged point from the current roll.
- [ ] **Map v1.** Plan first. What the reader sees is `docs/SPEC_map_display.md` (the two-layer design is approved; its §8 choices 2–4 are open). Stack is locked (`docs/DECISIONS.md`). How `edmonton-civic-map` builds tiles is recorded in that spec's §7: measure the hexagon GeoJSON's gzipped size before choosing PMTiles. Read `docs/WEB_CACHE_BUSTING.md` first.

### Later (each needs its own plan)
- [ ] **Owner decides on sales data** once a Metro Line result exists.
- [ ] **Land layer.** Estimated land value per m².
- [ ] **Downtown study.** Downtown as one unit (synthetic control).
- [ ] **Zoning 2024 change and reversal.** Gated on the land layer and a usable post-2024 roll; the reversal half on the 2028 roll. Check the Edmonton and Calgary repeal dates against primary sources first.

### Waiting on the owner

## Done

Closed items moved out of `## Open work` live in **`docs/TODO_archive.md`** — one line each below, reasoning there.

- [x] **Events table, `data/events.csv`** — CLOSED 2026-11-29 · `docs/TODO_archive.md`

- [x] **Assessment downloader, `src/download_assessments.py`** — CLOSED 2026-11-29 · `docs/TODO_archive.md`

- [x] **Foundational planning.** · `docs/TODO_archive.md`
- [x] **Answer the `docs/CHANGE_PIPELINE.md` "This project's fit" table.** · `docs/TODO_archive.md`
- [x] **Owner reviews `docs/SPEC_event_study.md`.** All eight §11 choices answered 2026-11-16 and recorded in `docs/DECISIONS.md`. · `docs/TODO_archive.md`
