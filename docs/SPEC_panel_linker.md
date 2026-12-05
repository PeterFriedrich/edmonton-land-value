# SPEC: the panel linker (`src/build_panel.py`)

Written 2026-12-05 (S13). **Status: approved by the owner 2026-12-05, all eight §8 choices as recommended (T-3 closed); the rows owed in §6 are written. Built as `src/build_panel.py` (T-4, 2026-12-05); §9 records the first run.** It decides the items in `docs/SPEC_panel_profile.md` §6 from the profile report (`output/profile/profile_report.md`, run 2026-12-05) and the facts in `data/DATA.md`. Table IDs (B5, D3, K1, …) refer to that report. The owner's choices are listed in §8.

**Read this before** building or changing the linker, and before writing the event-study plan (T-7), which reads its output.

## 1. What the linker does

It reads the downloader's parquet files (`data/raw/`, 2012–2025 plus the current roll and `dkk9-cj3x`). It follows each property across rolls and writes the panel the gates (T-6) and the event study run on. It measures no effect and computes no ring: rings depend on `data/stations.csv`, which T-15 and T-16 still change, so they belong to the event study. It reuses the profile's parsing (`typed`, `legal_kind`, `property_group`, `key_edges`, `classify`, `candidate_pairs`) by import, not by copy.

## 2. Decisions, with the evidence

Each was a recommendation; §8 lists the alternatives, and the owner chose every recommendation.

### 2.1 Link keys: account number, then one-to-one identical legal description. No address or position links.

- **The account number carries almost the whole panel.** Of 2012 residential accounts, 98.6% of house-like and 98.2% of condo units are present every year to 2023 under the same number (B4). Following 2012 residential accounts to 2023, every other key together adds 1,742 to the 308,402 followed by account number (K1).
- **An identical legal description is a renumbering.** Only one-to-one cases between consecutive rolls are linked: one account vanishes, one appears, and nothing else shares the key. The pair must also be one-to-one once address matches are counted (D3's view; the owner chose this 2026-12-05 after review): a split whose sibling shares the address ends its series (§2.3). Legal descriptions of continuing accounts are 99.98–100% stable (E4), and 52 such cases exist in the 11 complete pairs (D3). They are few but clean.
- **An address match is not the same property.** A replat keeps addresses and redraws lots (`data/DATA.md`, plan 1425542). Measured for this plan (S13, a scratch script, not in the repo): the 2,629 one-to-one address-only matches between consecutive rolls in 2012–2023 kept both `year_built` and a lot size within 5% in only 187 cases (7%); for house-like, 79 of 1,301.
- **Position alone is not a link.** Within 25 m it finds 36 of the 52 legal-description renumberings, but it proposes 3,302 links, and against links confirmed by legal description or address its precision is about 0.62 at every radius (D3). Every condo and accessory unit shares its exact point with another account (D4).
- **Convention:** repeat-sales indexes (Case–Shiller style) pair sales of the same unchanged property and drop pairs whose property changed. Here the changed ones are flagged, not dropped, because `docs/SPEC_event_study.md` §4 asks for every estimate with and without them. (The Case–Shiller practice is from memory, not re-read for this plan.)

### 2.2 Position tolerance: none for linking; position only detects and flags.

- Position (25 m, the profile's working radius) is one of the edges that classify what happened to a vanished account (§2.3). It never makes a link.
- A continuing account that moves more than 25 m gets `moved_25m`. In 2012→2018 no continuing account moves more than 2 m. In 2018→2023, 30–864 a year move, with median shifts of 12–239 m (C1).

### 2.3 Splits, merges and rebuilds: splits and merges end a series; rebuilds stay linked and flagged.

- **Splits and merges are not linked.** The predecessor's series ends and each successor starts its own. The lineage file (§4) records what happened to every vanished and appeared account, using the profile's view with legal description, address and position within 25 m as edges (D1). It records one-to-one, one-to-many, many-to-one, many-to-many, or no successor, plus the partners and the keys that connect them. Of the classes, only a one-to-one by legal description links. A one-to-many successor set is worth a median 1.1–2.4 times its predecessor (D6), so it is a different property, not a continuation.
- **A rebuild stays linked**, with `year_built_changed` (`docs/SPEC_event_study.md` §4). A change from a null `year_built` to a value is not a change.
- **No flag is defined by the value.** A "redevelopment" flag of `year_built` change plus a value jump (C5) would select accounts on the outcome the study estimates, so the panel carries no flag built from `assessed_value`.
- **Other flags carried:** `legal_changed`, `lot_changed_5pct`, `zoning_changed`, `moved_25m`, `gap` (present, absent, then present again; 38 accounts, B3), and `linked_by_legal`. Each is stored with the first roll it fires in.

### 2.4 Property groups: two study groups, fixed from 2012; everything else is its own class.

- **The rule is `property_group()` as profiled:**
  - a `Unit` legal description under $50,000 is an accessory unit, and any other `Unit` account is a condo unit;
  - a lot-type account with a suite is its own class; one with no `year_built` is a vacant candidate; the rest are house-like;
  - legal kind none or other is unclassified.
- **The study groups are `res_house_like` (detached-like) and `res_condo_unit` (condo).** Accessory units, vacant candidates, lots with a suite and unclassified accounts stay in the panel as their own classes and are in neither group (spec §3F: never folded in).
- **The group is fixed from the account's 2012 roll,** the year comparison accounts are matched on (`docs/SPEC_event_study.md` §5), or its first roll if it appears later. The group of each roll is kept too, and `group_changed` marks an account whose roll group ever differs from the fixed one. That happens, for example, when a condo unit's value crosses $50,000.
- **Bare-land condos are not a group.** The candidate rule finds 1 in 14 years (F5), because every `Unit` account shares its point with other units (D4). They fall into the condo group, although the City values them with the house model. That is an `docs/ASSUMPTIONS.md` row, with its size unknown.
- **Highrise, lowrise and townhome condos are not split in v1.** Units per point and per plan (F3, F4) suggest a split, but nothing tests it. The panel carries `units_at_point` and `units_in_plan`, so a later plan can split them.

### 2.5 One fixed position: the 2015 point, else the point nearest 2015.

- An account's fixed point is its 2015 point. Without one, it takes the point from the roll nearest 2015; on a tie, the earlier roll wins. `position_year` records which roll it came from.
- An account with no point in any roll is `unplaced`. It is counted, and it falls in no ring.
- **Evidence:** of 7,228 Metro Line (7,427 with the approximate NAIT point used before T-15) and 29,645 Valley Line SE accounts within 1.6 km in any year, 1 changes ring depending on the year's point (J1). No account moves in 2012→2018 (C1). 2015 is also the profile's ring year, so the panel and the profile agree.
- `neighbourhood_fixed` is the neighbourhood in `position_year`. Renames (C3) would otherwise split one neighbourhood's accounts across years. Each roll's own name is kept too. The linker also writes the renames it detects (the C3 rule) as a table, so T-1's market-area membership can be joined whichever year's names the guide uses.

### 2.6 The current roll attaches by account number only.

- The current roll (`q7d6-ambg`) is one more roll of the panel, joined by account number. Its `legal_description`, `zoning`, `lot_size` and `year_built` come from `dkk9-cj3x` by account number; the two match one to one with identical points (H1).
- Matches by legal description (36) and by address (1,026) against 2023 accounts are not linked; they go to the lineage file (§2.1). In the study rings they are 0–82 accounts per line and ring, most in the comparison zones (H3).
- **Open:** which assessment year the current roll is. `docs/SCOPE_research.md` implies 2026, but no source has been recorded. Until one is, the roll is labelled `current` and `assessment_year` stays null.

### 2.7 2024 and 2025 stay in the panel, flagged; change flags use 2012–2023 only.

- Their rows are kept with `roll_incomplete`. `house_number`, `year_built` and `suite` lose 2025's trailing `.0`.
- The missing buildings barely touch the study rings: at most 1 account per study ring of either line (I2).
- **Change flags are computed on the 2012–2023 pairs only.** From 2023 on, a flag would fire on defects and recodings, not on property changes:
  - 2024 nulls `lot_size` on every `Unit` (148,116 rows);
  - 2025 nulls `zoning` on 153,463 rows;
  - the 2024 bylaw recodes zoning on 87% of accounts (C2);
  - the 2024 point regeneration moves 25.6% of accounts (C1).
- Whether the event study uses the 2024, 2025 or current rolls (Valley Line SE's opening path, for example) is the event-study plan's decision. There, a rebuild after 2023 would not be flagged.

### 2.8 Outputs (see §4).

## 3. What the linker does not decide

- Rings, the downtown and downtown-edge exclusions, and the beside-the-tracks flag. All three need station or track geometry and belong to the event study. The beside-the-tracks distance was to come from the profile, which did not measure it.
- The market-area rule (T-1) and the G5 limit on flagged accounts (gates, T-6). In the Metro Line's rings, `year_built_changed` alone already marks 5.0% (400–800 m) and 8.1% (800–1,600 m) of house-like accounts present by account number (K1 `rebuilt`).

## 4. Output files

They go in `data/processed/` (gitignored), with sizes measured on the first run. The panel is about 5.9 million rows; `df -h /` is checked before the first run (4.7 GB free on 2026-12-05).

| File | One row per | Holds |
|---|---|---|
| `panel.parquet` | panel account × roll | `panel_id`, that roll's `account_number`, `roll` (2012–2025, `current`), `assessment_year`, `roll_incomplete`, `assessed_value`, the roll's group, `mill_class_1`, `neighbourhood_name`, `zoning`, `year_built`, `lot_size`, `garage`, `suite`, `house`, `street_name`, `legal`, `latitude`, `longitude` |
| `accounts.parquet` | panel account | `panel_id` (its first account number), `account_numbers`, `link_method` (`account` or `legal`), first and last roll, `present_2012_2023`, `gap`, `group_fixed`, `group_year`, `group_changed`, fixed `latitude`/`longitude`, `position_year`, `unplaced`, `neighbourhood_fixed`, each change flag with its first roll, `units_at_point`, `units_in_plan`, `in_current` |
| `lineage.parquet` | vanished or appeared account per consecutive pair | pair, side, account, class, partner accounts, connecting keys, whether it was linked. This is the unmatched report: nothing leaves the panel without a row here |
| `renames.parquet` | detected neighbourhood rename | pair, old name, new name, accounts moved |
| `build_report.md` | run | rows per roll against the manifest, reconciliation per pair, counts per class, flag and group |

## 5. Guards (tests first, in T-4)

Each is turned red by putting its bug back before it counts.

- Each roll's panel rows equal the manifest's rows, and (`panel_id`, `roll`) is unique. Any break stops the run.
- Every pair reconciles: continuing plus vanished equals last year's rows, and continuing plus appeared equals this year's (profile rule 2).
- A legal-description link happens only when its component is one-to-one. An address-only or position-only match never links.
- Every vanished and appeared account has exactly one lineage row.
- The fixed-position rule, including ties and `unplaced`.
- A null-to-value change is not a change. No change flag fires on a pair after 2023.
- 2025's `.0` is stripped before any comparison.

## 6. Rows owed on approval

- **`docs/DECISIONS.md`:** the 2026-11-14 row "The panel is built by two separate modules" is marked superseded where it says "account number, then position within a tolerance". New rows for §2.1, §2.3, §2.4, §2.5, §2.6 and §2.7, each `[unverifiable]` until T-4's tests exist, then citing them.
- **`docs/ASSUMPTIONS.md`:** bare-land condos are inside the condo group; the $50,000 accessory threshold.

## 7. Cost

The profile peaked at 10.4 GiB and took 34 s. The linker works one pair of rolls at a time, so it should need no more. It writes nothing outside `data/processed/`.

## 8. The owner's choices

1. **Link keys:** account number then one-to-one legal description (recommended); also address when `year_built` and lot size agree (+187 links city-wide in 11 pairs); or account number only.
2. **Splits and merges:** end the series and record the lineage (recommended); or continue a one-to-many split through its largest successor.
3. **Rebuild flag:** `year_built` changed (recommended, spec §4); or `year_built` changed with a value jump (rejected here: selects on the outcome).
4. **Groups:** house-like and condo unit, fixed from 2012, with the rest as their own classes (recommended); or split condos by units per point now.
5. **Fixed position:** the 2015 point, else the nearest roll's (recommended); or the 2016 reference roll's. No account moves in 2012→2018, so the two give the same point wherever both exist.
6. **Current roll:** by account number only (recommended); or also by one-to-one legal description.
7. **2024–25:** kept with `roll_incomplete`, with change flags on 2012–2023 only (recommended); or left out of the panel.
8. **Outputs:** the five files in §4 (recommended).

## 9. First run (2026-12-05)

- Exit 0 in 24 s, peak RSS 5.6 GiB. Every roll's rows equal the manifest, and every pair reconciles. Outputs: `panel` 5,941,764 rows (32 MB), `accounts` 456,221 (3.8 MB), `lineage` 140,440 (0.4 MB), `renames` 41.
- **Legal-description links: 57, of which 52 are in the 11 complete pairs, equal to D3 pair by pair.** The first build used the uniqueness rule alone and made 70 (75 in all). Code review showed the 18 extra were splits: mostly split-lot infill, where Lot 22A and Lot 22B share a street address. The owner chose D3's rule, now in §2.1. No candidate was refused for a shared roll.
- **Residential 2012 accounts present in every roll to 2023: 308,410.** K1 gives 308,402 by account number and 308,414 with its looser legal-only links.
- **`group_changed` is not a change flag of the null-to-value kind.** A vacant candidate is defined by a null `year_built`, so 36,525 of the 39,656 vacant candidates that change group turn house-like when a year is filled in. That is a vacant lot being built, a real change of group; `year_built_changed` stays false.
- **Gaps:** 38 accounts return within 2012–2025, as in B3. Another 2,454 return only in the current roll, after being absent from 2025 (the missing buildings).
