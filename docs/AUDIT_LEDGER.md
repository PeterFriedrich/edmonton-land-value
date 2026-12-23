# AUDIT LEDGER — what has been audited, when, and what came back

One row per **executed audit run**. This is the coverage map the audit docs
don't give individually: briefs are reusable *instruments*, findings docs record
*one run's output*, and the `project-audit` skill deliberately picks ONE target
per session — so nothing else says what has and hasn't been looked at. This does.

Rules: add a row when an audit **executes** (not when a brief is written); every
row carries a **pointer to the findings doc**; verdicts are **point-in-time** — a
row says the target was audited *as of that date*, not that it's still clean
after later changes. Not part of any session's mandatory reading — open it to
scope an audit or to check what has already been covered. Audits are framed
top-down, fundamental decisions first.

## Executed audits

| Date | Target / scope | Instrument | Output | Verdict (one line) | Outstanding |
|------|----------------|------------|--------|--------------------|-------------|
| 2026-12-23 | Event-study design and gates: `docs/SPEC_event_study.md`, `docs/SPEC_gates.md`, `src/gates.py` | `project-audit` skill, decision audit; blinded | `docs/FINDINGS_event_study_gates.md` | G4 and Valley Line SE's G2 UNSOUND as specified; placebo band and G3 CONDITIONAL; code does what the spec says | T-20, T-21, T-22 before T-17; F5 with T-7 |

## Queued — briefed, not yet run

## Never audited (candidates, roughly ranked)

- The linker's output (`src/build_panel.py`, `docs/SPEC_panel_linker.md`): every estimate rests on it.
- `data/events.csv` dates against their sources.
- The weights and comparison groups on real market areas, once T-1 exists.
