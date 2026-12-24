# 2026-12-24 (S23): T-1 market areas, map read and older guides found; table not written yet

## 0. Session Metadata
- **Model:** Opus 5.6 (`claude-opus-5-6`). **Date / session #:** 2026-12-23 to 2026-12-24, S23. S22 is `session-summary/2026-12-23_gates-audit.md`.
- **Branch:** `data/market-areas`, from `origin/master` at `1556ad2` (PR #45 merged). No PR yet.

## 1. Goal
- **Project:** estimate how much city investments and major events contributed to Edmonton assessed values, on an interactive map.
- **This session:** the owner said "yeah t-1": build `data/market_areas.csv` (neighbourhood, market_area, submarket).

## 2. Current State
### ✅ Completed
- **The market-area map can be read by colour.** The 1932 × 2500 image on p. 37 of `2026_RES_Improved.pdf` (printed page 36) was fitted to the 2019 neighbourhood polygons (`xu6q-xcmj`). The boundaries follow neighbourhood lines: of 399 polygons, 22 have under 97% of their coloured pixels in one market area, and the second colour is grey map text or river blue in all but two (Pembina and Lorelei, both North).
  - Two sit under map labels and were settled by eye and account points: **Argyll is North Whitemud, Delton is Central.**
  - Cross-check: all 19 neighbourhoods named in the 2026 submarket note (Parkview and Crestwood by study area) read as River Valley.
- **Guides for the 2015, 2016, 2018 and 2020 to 2024 rolls were found.** `docs/SPEC_event_study.md` §3A says the 2012–2022 guides were not found; that is now wrong. 2015 to 2020 came from the Wayback Machine, 2021 to 2024 from the City's site. The archived 2019 guides are cut off at 1 MiB and do not open. 2014 and 2017 failed under the names tried. 2012 and 2013 were not found.
- The map image in the 2022, 2023, 2024 and 2026 guides is the same file (md5), printed 2019-10-08. By eye, the 2015, 2016, 2018 and 2020 maps show the same areas inside the pre-2019 city limits. **That was not measured.**

### ⚠️ In Progress
- `data/market_areas.csv` is **not written**, so G1, G2 and G4 still stop with their named error.

### ❌ Findings that change the plan
1. **The River Valley submarket changes from year to year.** The 2026 list (17 neighbourhoods, with Bonnie Doon and Cloverdale) is not the one used for the study's rolls:
   - 2021 and 2022: Brookside, Laurier Heights, Patricia Heights, Ramsay Heights, Westridge, Windsor Park.
   - 2023: the same plus Brander Gardens.
   - 2024: 20 neighbourhoods, including Bonnie Doon, Cloverdale and Strathearn.
   - 2015, 2016, 2018 and 2020: a text search found no "submarket".
   - Spec §3A and `docs/DECISIONS.md` (2026-11-16) rest on the 2026 list.
2. **The nine areas are the house model's, not the condos'.** In the 2026 condo guides, living units have no market-area variable and each condo type has one city-wide time adjustment; the condo market-area map is for accessory units. The 2015 condo guide had six townhouse areas and two highrise areas split by the river. The 2016 guide had North, South and Central for lowrise. This matters for Valley Line SE only, because the Metro Line is houses only.

## 3. Technical Learnings
- Guides and scripts are in `data/raw/market_area_guides/` (gitignored): `fit.py` (fit and colour read), `pts.py` (account-point check), `assign.json` (name, area, share, second area, pixels), `pts.json`, `A.npy`. They need `pypdfium2`, `pillow` and `numpy`, which the project `.venv` lacks; make a scratch venv.
- Single account points near a road line read as the wrong colour (blended pixels). Use the majority, never one point.
- `load_market_areas` accepts empty cells. A null `submarket` may drop accounts in the weight join (polars does not match null keys; not tested here), so use a word such as `none` and add a guard that goes red on a null.
- Wayback: `https://web.archive.org/web/<year>id_/<url>` works; the CDX search timed out.

## 4. Next Steps (prioritized)
1. **Write `data/market_areas.csv`** from `assign.json`, with Argyll and Delton fixed.
   - Add the 18 `neighbourhood_fixed` names that have no 2019 polygon, from `pts.json`. `RURAL WEST` is split (one account River Valley, one West) and `RIVER VALLEY WINDEMERE` has no colour; leave out what cannot be settled and say so.
   - Submarket: recommended is the 2021–2023 list, because the headline rolls are 2022 and 2023. **The owner decides**, since it departs from the 2026 list.
   - Tests: every panel neighbourhood is in the table or on a named exception list; no nulls; the submarket names lie in River Valley.
2. **Ask the owner about condos** (finding 2): keep the house areas for Valley Line SE condos, or drop the rule for them.
3. Measure the 2015 or 2018 map against the 2019 one the same way.
4. Update `data/DATA.md`, spec §3A and §5, `docs/DECISIONS.md`, `docs/ASSUMPTIONS.md` (2012–2014 boundaries unseen) and `TODO.md`. Then count, without any estimate, the comparison accounts left per line and group.
5. **T-18 items 3 to 9** still wait for the owner, then T-17.
6. **Press Sync** (unconfirmed): `docs/SPEC_gates.md`, `docs/SPEC_event_study.md`, `docs/SPEC_events_table.md`, `docs/SPEC_map_display.md`, `docs/SPEC_panel_linker.md`, `data/DATA.md`.
7. Template update `b0e2889...1363c36` (19 files) is not evaluated; T-19 waits for it. Other carried items are in S22 §4.

## 5. Restoration Procedure
- `cd ~/edmonton-land-value`; `git fetch`; `git switch data/market-areas`.
- Tests: `.venv/bin/python -m pytest tests -q`. Push and `gh` only as bare calls.
- No background processes running.

## 6. Counts behind the two owner decisions (no estimates; `gates._estimable` accounts, 0–800 m treated, 1.6–5 km comparison)
- **Metro Line houses:** all 700 treated are in Central. The rule leaves 4,274 of 6,555 comparison houses (2,281 are Northwest). No submarket list touches this line.
- **Submarket, 2021–2023 lists:** no treated or comparison account on either line, so the submarket changes nothing.
- **Submarket, 2026 list:** 513 of 553 treated River Valley condos on Valley Line SE would have 6 comparison condos; 1,078 treated houses would have 2,240.
- **Valley Line SE condos with the house areas:** comparison condos are 5,885 Southeast, 995 North Whitemud, 839 River Valley; only 122 (Southwest) drop out.
- 4 Valley Line SE comparison houses had no area yet (names without a 2019 polygon).
