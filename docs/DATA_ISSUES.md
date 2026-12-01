# DATA_ISSUES — defects in data we do not control, and what we've told the publisher

**What belongs here:** a defect in a source we consume — plus the evidence, what
it breaks on our side, and **whether anyone has been told**. One row per defect,
newest first.

**What does NOT belong here:**

| this file | where it goes instead |
|---|---|
| how a source is shaped, its columns, its quirks | `data/DATA.md` |
| our own build work and backlog | `TODO.md` |
| a locked decision + its reasoning | `docs/DECISIONS.md` |
| an audit we ran over our own pipeline | `docs/AUDIT_LEDGER.md` |

⚠️ **The point of the file is the last column.** Findings that never leave the
repo are the standing failure mode: a measured upstream defect can be archived
unsent as a sub-item of a closed parent and go invisible. Status must be one of
**NOT SENT · SENT (date) · ACKNOWLEDGED (date) · FIXED (date) · WONTFIX**, and
"the artifact exists" is **not** sent.

---

| Date found | Source / dataset | Defect | Evidence | What it breaks here | Status |
|------------|------------------|--------|----------|---------------------|--------|
| 2026-11-30 | `qi6a-xuwt` Property Assessment Data (Historical) | Two accounts carry a coordinate far outside their own neighbourhood for one year: 4308334 (1608 West Royal Place NW, Westview Village) is 16.5 km away in 2020, and 3265154 (9928 110 St NW, Oliver) is 5.5 km south in 2023. Each is back inside its neighbourhood in the other year | Profile block C1 (largest moves per pair, `.venv/bin/python -m src.profile_panel`, 2026-11-30), then each point checked against its neighbourhood's coordinate range in both years | A ring assignment from that year's point is wrong for those accounts; the linker's fixed position must not take a single-year outlier | NOT SENT |
| 2026-11-30 | `qi6a-xuwt` Property Assessment Data (Historical) | Street-type words are misspelled: 46 streets appear under more than one spelling (`102 SSTREET NW`, `102 STSREET NW` beside `102 STREET NW`) | Profile block E5 (`.venv/bin/python -m src.profile_panel`, 2026-11-30); the 315 accounts at 10310 102 St NW in 2021–23 include 6 under the two misspellings | Address keys split one street in two; any address match must fold the variants | NOT SENT |
| 2026-11-30 | `qi6a-xuwt` Property Assessment Data (Historical) | 2025 `zoning` is null on 153,463 rows, 148,641 of them condo units (`Unit:` legal descriptions); every earlier year has no null `zoning` | Profile block A2 (`.venv/bin/python -m src.profile_panel`, 2026-11-30), recounted on the raw file | Zoning cannot be read or flagged for condo units in 2025 | NOT SENT |
| 2026-11-30 | `qi6a-xuwt` Property Assessment Data (Historical) | 2024 `lot_size` is null on every condo unit (all 148,116 rows with a `Unit:` legal description); 2023 and 2025 have values | Profile blocks A2, F5 and G1 (`.venv/bin/python -m src.profile_panel`, 2026-11-30), recounted on the raw file | The `lot_size` change flag and any 2024 lot comparison fail for condo units | NOT SENT |
| 2026-11-30 | `qi6a-xuwt` Property Assessment Data (Historical) | 2025 writes `house_number`, `year_built` and `suite` as floats (`870.0`, `1990.0`, `68.0`) on 386,360, 412,964 and 9,510 rows; no earlier year does | Profile block A1 (`.venv/bin/python -m src.profile_panel`, 2026-11-30) | Raw-text comparisons across 2024→2025 report false changes; the profile strips the `.0` (`test_change_flags_ignore_the_2025_float_format`) | NOT SENT |
| 2026-11-30 | `qi6a-xuwt` Property Assessment Data (Historical) | 2023 lost the coordinates of 4,447 accounts that had them in 2022; 9,472 rows in all have none, against 3,996 in 2022. Downtown has the most (1,710) | Profile blocks A4 and A5 (`.venv/bin/python -m src.profile_panel`, 2026-11-30) | Those accounts cannot be placed in a ring from the 2023 roll; the linker must take position from another year | NOT SENT |
| 2026-11-30 | `qi6a-xuwt` Property Assessment Data (Historical) | 2018 has 349 rows with null `mill_class_1` and `tax_class_pct_1`; no other year has any | Profile block A2 (`.venv/bin/python -m src.profile_panel`, 2026-11-30) | Those accounts have no property group in 2018 | NOT SENT |
| 2026-11-14 (first found by `edmonton-tax-viz`) | `qi6a-xuwt` Property Assessment Data (Historical) | 2024 and 2025 slices are missing 2,448 accounts that exist in earlier years and in the current roll, in whole buildings | Re-checked here: 10310 102 St NW has 315 accounts in 2021–2023 and 0 in 2024–2025 (`$group=assessment_year` query, 2026-11-14). Full evidence: https://peterfriedrich.github.io/edmonton-tax-viz/notebooks/historical-2024-gap.html | The historical panel is usable for 2012–2023 only; the Valley Line SE post-opening period is missing | NOT SENT (the draft report belongs to `edmonton-tax-viz`, `docs/DRAFT_bug_report_historical_dropout.md`) |
