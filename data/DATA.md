# Data Sources

Reference for raw input files. Update this file when you discover column name
quirks, encoding issues, or anything unexpected. Do not rely on memory — write it
down here. A defect in the *publisher's* data goes in `docs/DATA_ISSUES.md`,
with a status saying whether they have been told.

**Download completeness:** an API that pages or caps (`$limit` on Socrata, for
instance) truncates *silently* — it returns exactly that many rows with no
error. Every downloader verifies its row count against the live server count
and fails hard on a mismatch.

**Vintage:** record, per source, the dataset id, the retrieval timestamp and
the publisher's own last-updated stamp. A guard must measure the DATA (row
counts, max date in the file), never a metadata string that can go stale
while the guard stays green.

## Sources

`src/download_assessments.py` downloaded `qi6a-xuwt` and `q7d6-ambg` on 2026-11-29 into `data/raw/` (gitignored, 175 MB): one parquet file per year plus `current_roll.parquet`; `dkk9-cj3x` and `fhxi-cnhe` followed on 2026-12-04 as `property_info.parquet` and `lrt_stations.parquet` (`data/raw/` is now 192 MB). Each has an entry in `manifest.json` (rows, server count, publisher stamp, fetch time, fields, sha256 per file). Every value is stored as the text the API returned, plus Socrata's `:id`. The other entries come from Socrata metadata and API queries made while scoping. Background: `docs/SCOPE_research.md` §3.

### Property Assessment Data (Historical)
- **Publisher / URL:** City of Edmonton, https://data.edmonton.ca/d/qi6a-xuwt
- **Dataset id:** `qi6a-xuwt`
- **Retrieved:** 2026-11-29, every year 2012–2025, each matching its server count (5,501,958 rows in all; the year counts sum to the dataset count, and no row has a null year). **Publisher last-updated:** `Last-Modified: Mon, 12 Jan 2026 15:09:57 GMT` on every page of every year.
- **API types** (`X-SODA2-Types`): `assessment_year`, `latitude`, `longitude`, `year_built`, `lot_size` and `assessed_value` are `number`; `point_location` is `point`; the rest are `text`. JSON sends numbers as strings, and `point_location` as a GeoJSON object (stored as JSON text).
- **Rows / columns:** 2012–2025, 337,298 (2012) to 431,706 (2025) rows per year (a `group by assessment_year` query, 2026-11-14). 21 fields: `account_number, assessment_year, suite, house_number, street_name, legal_description, latitude, longitude, point_location, neighbourhood_name, year_built, garage, zoning, lot_size, assessed_value, mill_class_1..3, tax_class_pct_1..3`
- **CRS (if spatial):** WGS84 lat/lon points (one point per account)
- **Quirks:**
  - `assessed_value` is the **total**; there is no land/improvement split.
  - 🛑 **2024 and 2025 are incomplete:** whole buildings are missing. See `docs/DATA_ISSUES.md`.
  - API: the default page size is 1,000 and the server caps each request at 50k rows, so page and verify against the server count.
  - Identifiers churn (accounts, neighbourhood names, coordinates), and `lot_size` sometimes holds ownership shares instead of m². First reported by `edmonton-tax-viz`; measured here by the profile (below).
  - Assessment year Y values the market at July 1 of Y−1 (City methodology).
  - **Measured 2026-11-15 by API count queries** (2012, 2015 and 2023 only):
    - `account_number` (text) is unique within a year.
    - `assessed_value` is never null; about 1,000 rows a year are zero.
    - Missing coordinates: 381 (2012), 326 (2015), 9,472 (2023). The jump is unexplained.
    - `legal_description` has at least two shapes: `Plan: … Block: … Lot: …` for a lot and `Plan: … Unit: …` for a condo unit.
    - `zoning` is never null. `year_built` is null on about 20,000 rows a year. `tax_class_pct_1..3` are text.
    - What the full profile must measure is in `docs/SPEC_panel_profile.md`.
  - **Coordinates were regenerated in 2024** (measured 2026-11-29 on the downloaded files):
    - 2012–2023: `latitude` has at most 5 decimals (about 1 m), and 97.8–99.9% of rows have exactly 5 or fewer. Rows with no coordinates: 326–381 a year in 2012–2015, rising to 9,472 in 2023.
    - 2024, 2025 and the current roll: full float precision (up to 15 decimals), and no row lacks coordinates.
    - The same account can move: the first row of 2023 is at 53.43517, and in 2024 it is at 53.43600571 (about 90 m north). How often and how far is the profile's job (`docs/SPEC_panel_profile.md`), and it sets the linker's position tolerance.
  - **Profiled 2026-11-30** (`.venv/bin/python -m src.profile_panel`, stage 1 of `docs/SPEC_panel_profile.md`; tables in `output/profile/`, gitignored). Defects in the City's data are in `docs/DATA_ISSUES.md`.
    - `account_number` is unique in every year, 7–8 digits, with no leading zeros or non-digits.
    - **2025 writes `house_number`, `year_built` and `suite` as floats** (`870.0`): 386,360, 412,964 and 9,510 rows. No earlier year does. Strip a trailing `.0` before comparing 2025 with any other year.
    - **2024 `lot_size` is null on every `Unit:` legal description** (148,116 rows). 2025 has them again.
    - **2025 `zoning` is null on 153,463 rows**, 148,641 of them `Unit:` legal descriptions.
    - `zoning` changed on 87% of continuing accounts in 2023→2024. That is the new zoning bylaw, a real change.
    - 2018 has 349 rows with null `mill_class_1` and `tax_class_pct_1`. `MA DERELICT RESIDENTIAL` is a new mill class in 2024 (198 accounts) and 2025 (223).
    - **Missing coordinates** grow from 326–381 a year (2012–2015) to 3,996 (2022) and 9,472 (2023). Of 2023's, 4,447 had coordinates in 2022; Downtown has the most (1,710).
    - **Coordinates:** no continuing account moves more than 2 m in 2012→2018. In 2018→2023, 30–864 accounts a year move. In 2023→2024, 25.6% move, by a median of 5.7 m (the regenerated precision). No year pair is a re-centroiding of most accounts, so `edmonton-tax-viz`'s 58 m median shift is not reproduced. Two moves are coordinate errors (`docs/DATA_ISSUES.md`).
    - **Persistence:** of 2012 residential accounts, the share present in every year to 2023 is 98.6% for house-like, 98.2% for condo units, 99.6% for accessory units, 95.5% for vacant candidates and 90.4% for unclassified. 38 accounts are present, absent, then present again; 33 of those gaps are not wholly inside 2024–25.
    - **Renumbering is rare:** 52 vanished accounts have a one-to-one successor with an identical legal description, across the 11 complete year pairs. Most vanished accounts are subdivisions, replats or removals.
    - **A replat keeps addresses and redraws lots**, so an address match is not a link. Example: plan 1425542 fell from 285 accounts in 2018 to 200 in 2019, as plan 1820330 appeared with 102, on 222 St NW.
    - **Position as a link key:** among accounts alone at their point, matching on position alone within 25 m finds 35 of the 38 renumberings confirmed by legal description, with 1 wrong link. The confirmed set is small. Against links confirmed by legal description or address, precision is about 0.62 at every radius from 5 to 100 m.
    - **Shared points:** every condo unit and accessory unit shares its exact coordinate with another account, against 0.03–0.11% of house-like accounts. Position cannot tell units in one building apart.
    - **Property groups:** there is no property-type field. The candidate rule is `property_group()` in `src/profile_panel.py`. A bare-land condo (a `Unit` account alone at its point, with a lot of 200 m² or more) matches 1 account in 14 years, so position cannot find bare-land condos and they are not a group.
    - **Street spellings:** 46 streets have more than one spelling, each a one-letter typo of the street-type word (`102 SSTREET NW`). `7327 SOUTH TERWILLEGAR DRIVE NW` is a street name with a house number inside it.
    - **`lot_size`:** in 2023 the median is 511 m² for house-like accounts, 97 m² for condo units and 3 m² for accessory units, so on `Unit` accounts it is not land area. One shared point a year has lot sizes summing to about 1.
  - **Profiled 2026-12-05, stage 2** (the ring counts and blocks H–K; same command and output folder). Rings are straight-line distance from an account's 2015 point (its own year's point without one) to the line's nearest event station in `data/stations.csv`, by the rule of `docs/SPEC_event_study.md` §4. The comparison zone (1.6–5 km) is an upper bound: the market-area rule is not applied. Since T-16 (2026-12-05) it excludes accounts within 1.6 km of Valley Line West and Capital Line South Phase 1 stations (below); that moved 2015 residential comparison accounts from 25,619 to 21,633 on the Metro Line and from 46,038 to 45,683 on Valley Line SE, and no treated ring.
    - **Spec §4's first ring counts are not reproduced** (2015 residential; no suite, suite, neighbourhoods with 50+): Metro Line within 800 m measures 842 / 581 / 4 (with the City's NAIT point, T-15; 909 / 581 / 4 with the approximate one) against the spec's 1,015 / 786 / 4; Valley Line SE within 800 m, 8,932 / 2,547 / 18 against 9,093 / 2,677 / 19. The cause: those counts left the downtown-edge stations out of the station list but did not drop the accounts nearest them (the 2026-11-16 decision; the profile does). Leaving them out the same way reproduces every suite and neighbourhood count exactly, and the no-suite counts within 1.5% (Metro 189 and 1,029 against 185 and 1,015; Valley Line SE 3,147 and 9,160 against 3,120 and 9,093). The residual is not explained; station points differ (platform means here). That comparison used the approximate NAIT point in both; the City's point (2026-12-05) moves the NAIT ring and the Metro counts no longer match the spec's by construction.
    - **Persistence by ring:** the share of 2012 residential accounts present every year to 2023 is lowest in the Metro Line's 400–800 m ring (0.902, 1,102 accounts). Elsewhere it is 0.93–0.97 on the Metro Line and 0.97–0.99 on Valley Line SE.
    - **Ring stability:** of the accounts within 1.6 km of a line in any year 2012–2023 (7,228 Metro, 29,645 Valley Line SE), 1 changes ring depending on which year's point is used. 632 (Metro) and 1,630 (Valley Line SE) have no 2015 point and take their own year's.
    - **2024–25 in the rings:** of the 420,030 accounts in both 2023 and the current roll, 2,321 are missing from 2024 and 2,448 from 2025 city-wide, but at most 1 in any study ring (0–1,600 m and comparison) of either line. The residential accounts missing are nearly all ones with no point in 2015 or 2023 (1,933 in 2024, 1,931 in 2025), plus, in 2025, 126 (Metro) and 123 (Valley Line SE) nearest a downtown-edge station. The incomplete years barely touch the study rings.
    - **Linking adds little in the rings:** following 2012 residential accounts to 2023, one-to-one links by legal description, then address, then position within 25 m, add 1,742 accounts to the 308,402 followed by account number alone. In the Metro Line's 0–400 m ring, 241 condo units (one neighbourhood with 50 or more) and 67 house-like accounts (none) are followed to 2023.

### Property Assessment Data (Current Calendar Year)
- **Dataset id:** `q7d6-ambg`. 439,825 rows on 2026-11-14; **retrieved 2026-11-29 with 439,806 rows**, publisher `Last-Modified: Mon, 23 Nov 2026 09:51:47 GMT`. Fields: `account_number, suite, house_number, street_name, neighbourhood_id, neighbourhood, ward, assessed_value, tax_class, garage, mill_class_1..3, tax_class_pct_1..3, latitude, longitude, point_location`. No `assessment_year` field. Has `ward` and `tax_class`. No `year_built`, `zoning` or `lot_size`: those are in `dkk9-cj3x`. Account numbers can differ from `qi6a-xuwt` for the same parcel (reported by `edmonton-tax-viz`).
- **Joined to the history** (profile H2, 2026-12-05): of the 439,806 current accounts, 420,030 are in 2023 by account number, 36 more by legal description and 1,026 by address (each matched only to a 2023 account not in the current roll); 18,714 are unmatched. Against 2025: 428,821 / 6 / 214, and 10,765 unmatched.

### Property Information (Current Calendar Year)
- **Dataset id:** `dkk9-cj3x`. Fields include `zoning, lot_size, total_gross_area, year_built, neighbourhood_id, ward`, lat/lon. Current year only. This is the only open floor-area source, needed for a residual land estimate.
- **Retrieved 2026-12-04:** 439,806 rows, publisher `Last-Modified: Mon, 23 Nov 2026 10:07:42 GMT`. Also has `legal_description`, `suite`, `house_number`, `street_name`, `garage`. **It matches the current roll one to one:** the same 439,806 account numbers, each once, with identical latitude and longitude text (profile H1). So the current roll gets its legal description, zoning, lot size and year built by account number.

### Linked panel (built by `src/build_panel.py`, gitignored)
- **Where:** `data/processed/` (`panel`, `accounts`, `lineage`, `renames` parquet files, plus `build_report.md`). Rules: `docs/SPEC_panel_linker.md`. Rebuild: `.venv/bin/python -m src.build_panel` (~25 s, ~6 GB RAM).
- **Keys:** `panel_id` is the account's first account number; `roll` is `2012`–`2025` or `current` (text, sorts in roll order). `position_year`, `group_year` and every `<flag>_roll` hold a roll in the same form, so they can be `current`.
- **Numbers (first run, 2026-12-05):** 5,941,764 panel rows over 456,221 panel accounts; 57 legal-description links (52 in 2012–2023, as D3); 140,440 lineage rows. 2,454 accounts absent from 2025 return in the current roll (`gap_roll = current`).
- **Quirk:** `group_changed` fires on 39,656 vacant candidates; 36,525 of them become `res_house_like` (a vacant lot gaining a `year_built`), which is a real change, not a defect.

### Capital Projects
- **Dataset ids:** `552h-hjwj` (attributes), `xw7u-7mr6` (points), `nmn5-5yzc` (lines). Fields: `asset_type, project_name, current_phase, approved_budget_m, forecasted_budget, approved_profile_schedule, forecasted_completion_date, ward, neighbourhood`, lat/lon. Despite its name, `approved_budget_m` holds dollars (e.g. 5923095). **Not checked:** whether completed projects stay in the dataset.

### LRT
- **Dataset ids:** stations `fhxi-cnhe`, routes `rpjw-4jft`, network `p4jk-ys2y`, tracks `8r95-rjy4`. Geometry only, with no opening dates. Dates go in the hand-kept events table (`docs/SPEC_events_table.md`).
- **`fhxi-cnhe` is platform-level and has no NAIT entry** (measured 2026-11-14): 54 rows, two per station for most, 28 distinct names. The Metro Line's NAIT terminus is absent under any name, so its position must come from the track geometry or a hand-kept point. First treated-account counts by line are in `docs/SPEC_event_study.md` §4.
- **`fhxi-cnhe` retrieved 2026-12-04:** 54 rows, publisher `Last-Modified: Sat, 28 Nov 2026 08:03:25 GMT`, now 29 distinct names (25 with two platforms, 4 with one). There is no field for the line. Platforms of one station are up to 104 m apart (Central Station); the profile uses their mean. Valley Line SE's Churchill **Stop** and the Capital Line's Churchill **Station** are separate names.
- **`data/stations.csv` (hand-kept, committed):** 15 event stations and 18 exclusion-only stations (T-16, next bullet). The event stations, which the rings use: Metro Line MacEwan (downtown edge), Kingsway RAH and NAIT; Valley Line SE's 12 stops, with Quarters, Churchill and 102 Street as the downtown edge. A row names its `fhxi-cnhe` station or carries a typed point, with a source and the date read. NAIT is a typed point from the City's GTFS feed (T-15, below). `load_stations()` stops the run on an unknown name, a row with both or neither, or a line with no station outside the downtown edge.
- **Exclusion-only stations (T-16, read 2026-12-05):** lines under construction within 2012–2023 but not studied (`EXCLUSION_LINES` in `src/profile_panel.py`). Their stations get no rings; they only count as other stations for the comparison zone (`docs/SPEC_event_study.md` §5). No open dataset has them (searched: `fhxi-cnhe`, `4vt2-8zrq`, `8r95-rjy4`, `xw7u-7mr6`, `nmn5-5yzc`); the points come from the Google My Maps maps embedded on the City's project pages, read as KML (`https://www.google.com/maps/d/kml?mid=<id>&forcekml=1`).
  - **Valley Line West, 16 rows:** the 14 stops and 2 elevated stations the City's page lists, from the map's "Valley Line: West" folder (`mid=1s78pE99lwGtjs8ZBqgEch3I9gjs`, sha256 `08729585…13087be8`). The map dates from the engagement period: its "Proposed Changes" folder moves the 124 Street stop one block east, the 156 Street stop and the Lewis Farms terminus. The stop points used are 33 m (124 Street), 91 m (Jasper Place, the 156 Street change) and 39 m (Lewis Farms) from those proposed points. Where each stop is built was not checked; an error of this size is small against the 1.6 km rule. Construction began in 2021 (`vlw_construction_start`).
  - **Capital Line South, 2 rows:** Phase 1's Twin Brooks and Heritage Valley North stations from the "LRT Infrastructure" folder (`mid=1zYff0Vgzfeg076BC4pYPOn1RkfPUKKw`, sha256 `67527a0f…1188aa287`). Early works ran 2022–2024 and major construction began in spring 2025; the owner counted the early works as under construction (2026-12-05). Phase 2's three concept stations are not included. Twin Brooks is 6.1 km from the nearest Valley Line SE station and reaches only the edge of its comparison zone; neither station is within 6.6 km of a Metro Line station.
- **The NAIT point (T-15, read 2026-12-05):** the temporary NAIT station (2015-09-06 to 2024-01-20) is platform stop `1116` "NAIT Station" at 53.566013, −113.506136 in ETS's own GTFS feed (`gtfs.edmonton.ca`, `feed_version` 231214_0905, valid 2023-12-14 to 2024-02-03). The City's archive does not keep old feeds, so the copy read is OpenMobilityData's (`openmobilitydata-data.s3.us-west-1.amazonaws.com/public/feeds/edmonton-transit-system/27/20231215/gtfs.zip`, sha256 `0dc46726…ac0e3cb`; the Mobility Database lists it as `tfs-27`).
  - The 2021-11-25 snapshot has the same point. Its parent station (`P1659`/`Q1659`) is 29–32 m east, between the east and west access points.
  - The 2016-06-03 snapshot has 53.566677, −113.504181: 149 m away and 82 m off the track in `8r95-rjy4`, against 8 m for stop `1116`. Taken as an early rough point, since the station did not move in 2015–2024. The 2019-06-01 snapshot has no LRT stops at all.
  - The approximate point used before (53.5657, −113.5043) is 126 m east of `1116`. Moving it changed the Metro Line ring counts above (S3 within 400 m: 189 → 127 no-suite; within 800 m: 909 → 842); no Valley Line SE figure changed.
  - The current feed (`4vt2-8zrq`, 2026-11-30) has only NAIT/Blatchford Market, platforms `11163`/`11164`, about 220 m from `1116`. Its access points `E162`/`E164` ("NAIT Blatchford Station East/West Access") keep the old station's coordinates.
  - `8r95-rjy4` (tracks, `Last-Modified` 2024-02-06) already shows the 2024 extension, so its end of track is the new station, not the old one.

### Events table (hand-kept, committed)
- **File:** `data/events.csv`, 31 rows (Metro Line 14, Valley Line SE 13, City Centre Airport 4), written 2026-11-29 from `docs/SPEC_events_table.md` §4. Columns and allowed values are in that spec's §3. The only change from the spec is one added `kind`, `construction_milestone` (the tunnel breakthrough and construction complete).
- **Rolls are never stored.** `src/events.py` derives them from `date_earliest`/`date_latest`; `.venv/bin/python -m src.events` checks the file and prints each row's rolls. Any study reads its event date through `load_events()`, which refuses the whole file on any guard failure.
- **`read_on`:** 2026-11-16 for rows read in S4. The 11 council-minutes rows were re-read on 2026-11-29 against `7zht-i9ve`, and their `source` now names the item title and motion id. Every date matched.
- **No URL was recorded** for the three Government of Canada releases or the CTV report; their `source` says so.

### Council and committee minutes
- **Dataset id:** `7zht-i9ve` (Council and Committee Meetings: Meeting Details, Agenda Items, and Motions, multiple terms). 75,969 rows, meetings from 2011-06-01 to 2025-09-19 across four council terms (a `group by council_term` query, 2026-11-16). Fields include `meeting_date, meeting_type, item_title, motion_description, motion_status`. The 2025–2029 term is a separate dataset series (`usf6-2n86` motions, `abcm-eai5` votes).
- **Use:** the primary record for the date of anything council voted on. Full-text search works with `$q`; combine it with a `meeting_date` range.
- **Quirks:** one motion often appears two or three times (as moved, as amended, as the final "Action:" text), so de-duplicate before counting. `motion_status` is empty on items with no vote. A meeting held over several days is dated to its first day: all 248 rows of the 2011 budget meeting (meeting 648, held 2011-11-25 to 2011-12-13) carry `meeting_date` 2011-11-25, including a motion that cites a 2011-12-06 presentation (measured 2026-11-29). So a date read from a budget meeting is a range, not a day. Text has typos and stray encoding (`Â`). Nothing before June 2011.
- Found with the `edmonton-open-data-landscape` catalogue search (`python -m src.search "…"` in that repo, its `.venv`). The same search found no dataset of LRT opening or construction dates and no assessment market-area or study-area boundaries.

### City project pages (documents, not data)
- `https://www.edmonton.ca/projects_plans/transit/north-lrt-project-history` (Metro Line history back to 2005) and `https://www.edmonton.ca/projects_plans/transit/valley-line-southeast`, read 2026-11-16. They answer `curl` with a browser User-Agent and certifi's bundle, and return 502 to the web-fetch tool. What they establish is in `docs/SPEC_events_table.md` §4.
- The Valley Line booklet (`…/public-files/documents/valley_line_lrt_booklet.pdf`, 13.8 MB, 48 pages) is page images with no text layer.

### Permits
- **Dataset ids:** Development Permits `2ccn-pwtu` (2019+ variant `q4gd-6q9r`); General Building Permits `24uj-dj8v` (has `construction_value, floor_area, units_added`, lat/lon).

### Land parcels
- Only point datasets are open (`dm3i-bp8w` assessment parcels, `774r-kpz5` legal, `9tyx-zfd4` title, `78hg-w763` holding). No open parcel polygons.

### Assessment methodology (documents, not data)
- `https://www.edmonton.ca/sites/default/files/public-files/2026_RES_Land.pdf` and `2026_RES_Improved.pdf`, read 2026-11-14.
  - Valuation date is July 1 of the prior year.
  - The land model uses 8 market areas plus study areas, with sales from 2020-07-01 to 2025-06-30, time-adjusted.
  - **More guides, read 2026-11-15** (same folder): `2026_RES_HighriseCondo.pdf`, `2026_RES_LowriseCondo.pdf`, `2026_RES_TownhomeCondo.pdf`, `2026_RES_Cost.pdf`, `2025_RES_Improved.pdf`, `2023_RES_Land.pdf`, and the study-area maps `2026_StudyAreas_Neighbourhood.pdf` (20 MB). The index page is `https://www.edmonton.ca/residential_neighbourhoods/property_tax_assessment/reference-materials`. The Improved guides for 2016–2024 returned 404 under the same naming.
  - Residential Improved covers properties with one to three dwelling units. Its location variables are market area (nine, one model each), neighbourhood and study area. No distance-to-station variable exists in any guide read.
  - Every guide read uses a five-year sales window ending 30 June before the valuation date. Time adjustment factors are per market area, with a River Valley submarket.
  - The condo guides have no LRT or transit term. What this means for the studies is in `docs/SPEC_event_study.md` §3A.
  - Market-area boundaries are map images in the guide appendix. No open dataset of them was found.
  - Site influences are applied by rule. Positive: golf course, greenbelt, lake, noise barrier, park, ravine, river valley. Negative: includes **LRT influence** (abutting or across from an LRT right of way). See `docs/SCOPE_research.md` §4.
