# TODO — archive of CLOSED items

Closed work moved out of `TODO.md` so the file that is read at the start of **every** session carries only live work. **Nothing here is a to-do.**

`TODO.md`'s `## Done` section keeps a one-line entry for each of these, so the *never redo a closed item without asking* rule still works by grepping there; this file holds the reasoning behind each one.

Items are verbatim as they were closed, newest-moved first in the order they appeared in `TODO.md`. Line numbers and "next up" markers inside them are historical — do not act on them.

---

- [x] **Events table, `data/events.csv`** (plan approved 2026-11-16, `docs/SPEC_events_table.md`). A coding task that needs no assessment data: write the file from the spec's §4 rows, the date-to-roll rule with its test, and the row guards in §3, each broken on purpose once. Then point `docs/SPEC_event_study.md` §3 at the file. Still to find, each from a primary source: the day of the March 2013 federal announcement; the provincial release for 2014-03-11; financial close (2016-02-11 rests on company releases); the Valley Line SE corridor and concept-plan approvals and the phased airport-closure decision (all before June 2011, where the council-minutes dataset begins); when Metro Line speed restrictions ended for good; which neighbourhoods the Airport Protection Overlay covered. The City's Valley Line booklet (August 2016, page images) likely holds the early history and needs a PDF renderer this box lacks. **Closed 2026-11-29 (S6):** file (31 rows), `src/events.py` and `tests/test_events.py` written; every guard and the roll boundary broken on purpose once; `docs/SPEC_event_study.md` §3 now points at the file. The still-to-find list moved to the item below.

- [x] **Assessment downloader, `src/download_assessments.py`** (plan approved 2026-11-14, see `docs/DECISIONS.md`). Pages `qi6a-xuwt` one assessment year at a time into `data/raw/` as one parquet file per year, plus the current roll `q7d6-ambg`. Fails if a year's row count differs from the server's count. Writes a manifest (dataset, year, rows, server count, fetch time). Keeps 2024–25, flagged incomplete. Use certifi's CA bundle; run `df -h /` first. Done when: all years are on disk, the count guard has been broken on purpose and gone red, and `data/DATA.md` records what was found. **Closed 2026-11-29:** all 14 years and the current roll are in `data/raw/`, each matching its server count; every guard was broken on purpose and went red (`tests/test_download_assessments.py`); `data/DATA.md` records the vintage and the 2024 coordinate change.

- [x] **Foundational planning.** Read `docs/SCOPE_research.md` (and, on the Oracle box, the three files in `/home/opc/research/edmonton-land-value/` it names). Take the owner through its §6 decisions. Write the locked ones into `docs/DECISIONS.md` and the rejected ideas into `docs/SCOPE.md`, then replace this item with the build backlog. Done when: §6 has an owner answer for each item, and `TODO.md` holds the first build items.

- [x] **Answer the `docs/CHANGE_PIPELINE.md` "This project's fit" table.** Every row still reads `not evaluated`. Do it during the planning session (it's a template obligation at project creation).

- [x] **Owner reviews `docs/SPEC_event_study.md`.** Closed 2026-11-16 (S4). The owner chose the recommended option in all eight §11 choices (gate threshold, rings, comparison group, accounts beside the tracks, the MacEwan rule, the failing-Metro outcome, the headline rolls, same market area). One `docs/DECISIONS.md` row each, dated 2026-11-16.
