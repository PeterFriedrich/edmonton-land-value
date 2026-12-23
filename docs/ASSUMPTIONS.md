# Assumptions index

One row per premise a published number rests on that no guard proves. Use it to
come back to an assumption, and read it before scoping an audit. **This is an
index, not an argument:** each row points at the place that holds the evidence,
and the reasoning stays there. A row copies no figures, so it can't drift from
its source. Only a rough size is kept here, for ranking.

How this differs from the other docs:
- `docs/DECISIONS.md` records *choices*. An `[unverifiable]` decision row is
  not a premise; add one here only if a published number rests on it.
- `docs/DATA_ISSUES.md` records *defects* in other people's data. One belongs
  here only once a number rests on working around it.
- `docs/AUDIT_LEDGER.md` records *what has been checked*.
- This index records *what we take as true without having proven it*.

Rules:
- **Add a row when a number starts depending on something unproven.** That
  includes a "looks like" or "probably" inference written in `data/DATA.md`.
- **Point at the machine-readable source when there is one** (a data file's
  field, a notebook row), not at prose that describes it. Prose about a field
  goes stale while the field moves.
- **Update a row in place when its status changes; never reuse an ID.** A row a
  test now proves becomes `VERIFIED`, naming the test. A premise found wrong
  gets a test before it gets a new status.
- **Keep the pointer live.** When the evidence moves, move the pointer.
- **Add a completeness test once the project keeps a register of its own** (a
  verified notebook's sized rows, a `confidence` field in a data file): it fails
  when a register entry has no row here. The template can't write it, because
  every project's registers differ.

Status values:
- `VERIFIED`: a guard proves it; the row names the test.
- `SUPPORTED`: the evidence agrees, but doesn't cover every year or member the
  row applies to.
- `UNVERIFIED`: taken on trust.
- `ACCEPTED`: known to be off by a measured amount, and used anyway by decision.

`scripts/check_assumptions.py` fails on an unknown status, a VERIFIED row with
no existing test, a row other than VERIFIED with no size, a row with no evidence,
or a repeated ID. `scripts/check_doc_citations.py` checks the `.md` pointers.
Extra columns (`Build`, `Lens`) and several tables are fine: columns are found
by header name, and any table with a `Status` column is part of the index.

| ID | Assumption | Status | If wrong (rough size) | Evidence and test |
|----|------------|--------|-----------------------|-------------------|
| A-1 | Bare-land condo units, which the City values with its house model, are few enough inside the panel's condo group not to move a condo estimate. No field identifies them, and position cannot find them. | UNVERIFIED | Unknown: could bias the condo group's level and trend wherever bare-land condos cluster | `docs/SPEC_panel_linker.md` §2.4; `data/DATA.md` (property groups); `property_group()` in `src/profile_panel.py` |
| A-2 | A `Unit` account assessed under $50,000 is a parking or storage unit, not a dwelling, and any other `Unit` account is a condo unit. | UNVERIFIED | Small to moderate: misclassified units move between the condo group and the accessory class, and `group_changed` fires when a value crosses the line | `docs/SPEC_panel_linker.md` §2.4; `docs/SPEC_panel_profile.md` block F; `ACCESSORY_MAX_VALUE` in `src/profile_panel.py` |
| A-3 | A house-like account whose fixed position is within 60 m of the LRT track centreline is one the City codes with its LRT influence (abutting the right of way, or across a road or lane from it), and one beyond 60 m is not. | UNVERIFIED | Small to moderate: too short leaves coded accounts in the gate and headline estimates; too long drops uncoded ones; the 40 m and 80 m counts bound it | `docs/SPEC_gates.md` §3.1, §10.7; `docs/SPEC_event_study.md` §5 |
| A-4 | The 2019 neighbourhood polygon "Blatchford Area" (`xu6q-xcmj`; the set has no separate airport polygon) traces the former City Centre Airport closely enough for G4's 0–1,600 m ring. | UNVERIFIED | Small: an edge off by tens of metres shifts few accounts in or out of a 1,600 m ring | `docs/SPEC_gates.md` §4 (G4), §6, §10.8 |
| A-5 | The Valley Line West and Capital Line South stop points taken from the City's engagement-era project maps are close to where the stops are built. | UNVERIFIED | Small: a stop off by up to a few hundred metres moves comparison accounts at the 1.6 km edge in or out | `data/DATA.md` §LRT (exclusion-only stations); `data/stations.csv` rows of `valley_line_west` and `capital_line_south` |
| A-6 | Every roll 2012–2023 is built from five years of sales, all weighted equally, so an event's effect ramps in over five rolls and is complete only in 2022–2023. The window was read for the 2023, 2025 and 2026 rolls only; the weighting is not published. | UNVERIFIED | Moderate: decides which rolls are the headline and how much of an effect any gate roll can show | `docs/SPEC_event_study.md` §3A; `docs/FINDINGS_event_study_gates.md` F1 |
| A-7 | The airport closure moved the Metro Line's treated accounts and its airport-side comparison accounts by the same amount. The treated houses are closer to the airport than the comparison houses; the condos are about level. | UNVERIFIED | Moderate for houses: an effect that fades with distance from the airport would stay in the Metro Line estimate; G4 shows whether there is an airport effect at all, not how it fades | `docs/DECISIONS.md` 2026-12-23 (airport-side row); `d_airport` in `src/gates.py` |
