"""Profile the raw assessment panel: docs/SPEC_panel_profile.md, blocks A–G.

Read-only over the downloader's parquet files in data/raw/. It writes one
markdown report and its CSV tables to output/profile/ and nothing else: no
panel, no links, no data contract.

Two rules from the spec hold throughout:
  1. It measures no effect. There are no station rings in this stage, and no
     value change is ever tabulated by distance to a station.
  2. Every table reconciles. Each pair-of-years table satisfies
     continuing + vanished = last year's total and continuing + appeared = this
     year's total, and every by-group table sums to its total. A count that
     does not reconcile raises ProfileError; it is never a footnote.

Self-tests (spec §5) stop the run: each year's rows and sha256 equal the
manifest, and the five known facts of spec §2 are reproduced exactly. The two
figures reported by edmonton-tax-viz are checked and reported, not enforced.

Blocks H–K (the current-roll join, the rings, the 2024–25 loss in the rings,
fixed positions, study counts) need station points and dkk9-cj3x and are the
next stage.

Usage:
    .venv/bin/python -m src.profile_panel
    .venv/bin/python -m src.profile_panel --raw-dir data/raw --out-dir output/profile
"""

import argparse
import hashlib
import json
import logging
import math
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW = ROOT / "data" / "raw"
DEFAULT_OUT = ROOT / "output" / "profile"

NUMERIC = ["assessment_year", "latitude", "longitude", "year_built", "lot_size",
           "assessed_value", "tax_class_pct_1", "tax_class_pct_2", "tax_class_pct_3"]
# docs/DATA_ISSUES.md: whole buildings are missing from these slices.
INCOMPLETE_YEARS = {2024, 2025}
# The usable historical window ends here (docs/SCOPE_research.md §3).
LAST_SOUND_YEAR = 2023
# A generous box around the city limits, including the 2019 annexation to the
# south (the 2022 roll reaches 53.3386 N). Only gross errors fall outside it.
BBOX = {"lat": (53.30, 53.75), "lon": (-113.75, -113.20)}
# Equirectangular metres at Edmonton's latitude; under 0.5% error across the city.
LAT0 = math.radians(53.54)
M_PER_DEG_LAT = 110_574.0
M_PER_DEG_LON = 111_320.0 * math.cos(LAT0)
# 2012–2023 coordinates are rounded to 5 decimals (about 1 m), so a shift under
# 2 m can be rounding alone.
MOVED_M = 2.0
SHIFT_THRESHOLDS_M = (5, 10, 25, 50, 100)
TOLERANCES_M = (5, 10, 25, 50, 100)
# Position edges used when classifying successors in block D (the "with
# position" view). The tolerance table measures the alternatives.
WORKING_RADIUS_M = 25
# A pair of years where at least this share of continuing accounts moved is a
# re-centroiding, not single moves.
RECENTROID_SHARE = 0.5
# Spec block F: parking and storage units.
ACCESSORY_MAX_VALUE = 50_000
# A bare-land condo unit is a house (spec block F): a `Unit` account alone at its
# point with a lot this size or larger. Unit accounts share a point with other
# units (D4), so this finds almost none; F5 counts it and the report flags it, rather than
# making it a group that would hold one account.
HOUSE_LOT_MIN_M2 = 200
# At or below this many accounts in every year, the bare-land rule has found nothing.
BARELAND_FEW = 5
LOG_TAIL = 0.5
EXAMPLES_PER_CLASS = 20

# Spec §2, rows 1–5. The address count includes two misspellings of the street
# (block E): 309 + 4 + 2 = 315 in each of 2021–2023.
KNOWN_ROWS = {2012: 337_298, 2015: 367_386, 2023: 425_728}
KNOWN_UNIQUE_YEARS = (2012, 2015, 2023)
KNOWN_VALUE_ZEROS = {2012: 1_058, 2015: 992, 2023: 988}
KNOWN_MISSING_COORDS = {2012: 381, 2015: 326, 2023: 9_472}
KNOWN_ADDRESS = ("10310", ("102 STREET NW", "102 SSTREET NW", "102 STSREET NW"),
                 {2021: 315, 2022: 315, 2023: 315, 2024: 0, 2025: 0})
# Reported by edmonton-tax-viz, not measured here: checked, never enforced.
TAXVIZ_MISSING_2025 = 2_448
TAXVIZ_MEDIAN_SHIFT_M = 58
TAXVIZ_MAX_SHIFT_M = 559

STREET_TYPES = {"STREET", "AVENUE", "ROAD", "DRIVE", "WAY", "CRESCENT", "CLOSE",
                "COURT", "PLACE", "BOULEVARD", "LANE", "TRAIL", "GATE", "LINK",
                "WYND", "GREEN", "POINT", "BAY", "HEIGHTS", "VIEW", "LANDING",
                "COMMON", "TERRACE", "SQUARE", "PARK", "RISE", "WALK", "GROVE",
                "HILL", "BEND", "VISTA", "MANOR", "MEWS", "ROW", "CIRCLE", "COVE",
                "PARKWAY", "ISLAND", "WEST", "EAST", "NORTH", "SOUTH", "BLUFF",
                "GARDENS", "VILLAGE", "WOOD", "GLEN", "RIDGE", "HAVEN", "PATH",
                "CAPE", "ESTATES", "MOUNT", "HARBOUR", "ACRES", "BROOK", "CHASE",
                "LOOP", "FREEWAY", "HIGHWAY", "LINE", "ALLEY", "PROMENADE",
                "CROSSING", "PASS", "GARDEN", "GLADE", "PLAZA", "TRACE", "VALE",
                "WALKWAY", "SPUR", "RUN", "DALE", "DOWNS", "CENTRE", "MALL"}
QUADRANTS = {"NW", "NE", "SW", "SE"}

log = logging.getLogger("profile_panel")


class ProfileError(RuntimeError):
    """A self-test failed or a table did not reconcile."""


# ---------------------------------------------------------------- loading

def load_manifest(raw_dir):
    return json.loads((Path(raw_dir) / "manifest.json").read_text())


def historical_years(manifest):
    return sorted(int(k) for k, s in manifest["slices"].items() if s["dataset"] == "qi6a-xuwt")


def typed(df):
    """Typed copies of the numeric fields, beside the raw text, plus derived keys.

    The raw text is kept, so a value that fails to parse is counted (block A),
    never silently turned into a null.
    """
    legal = pl.col("legal_description").str.replace_all(r"\s+", " ").str.strip_chars()
    # The 2025 slice writes house numbers and suites as floats ("870.0" for "870").
    house = pl.col("house_number").str.replace(r"\.0$", "")
    suite = pl.col("suite").str.replace(r"\.0$", "")
    out = df.with_columns(
        *[pl.col(c).cast(pl.Float64, strict=False).alias(f"n_{c}") for c in NUMERIC],
        legal.alias("legal"),
        house.alias("house"),
        suite.alias("suite_norm"),
    ).with_columns(
        (pl.col("n_longitude") * M_PER_DEG_LON).alias("x"),
        (pl.col("n_latitude") * M_PER_DEG_LAT).alias("y"),
        has_coords=pl.col("n_latitude").is_not_null() & pl.col("n_longitude").is_not_null(),
        legal_kind=legal_kind(pl.col("legal")),
        address=pl.when(pl.col("house").is_not_null() & pl.col("street_name").is_not_null())
        .then(pl.concat_str([pl.col("house"), pl.col("street_name"),
                             pl.col("suite_norm").fill_null("")], separator="|"))
        .otherwise(None),
    )
    coord_n = out.filter(pl.col("has_coords")).group_by("latitude", "longitude").agg(
        pl.len().alias("accounts_at_coord"))
    out = out.join(coord_n, on=["latitude", "longitude"], how="left")
    return out.with_columns(group=property_group())


def legal_kind(legal):
    return (pl.when(legal.is_null()).then(pl.lit("none"))
            .when(legal.str.contains(" / ")).then(pl.lit("multi"))
            .when(legal.str.contains(r"^Plan: \S+ Unit: \S+$")).then(pl.lit("unit"))
            .when(legal.str.contains(r"^Plan: \S+( Block: \S+)?( Lot: \S+)$")
                  | legal.str.contains(r"^Plan: \S+ Block: \S+$")).then(pl.lit("lot"))
            .when(legal.str.contains(r"^Plan: \S+$")).then(pl.lit("plan_only"))
            .when(legal.str.contains(r"^([A-Z]{2} )?\d+-\d+-\d+-\d$")
                  | legal.str.contains(r"^[A-Z]{2} \d+-\d+-\d+-\d")).then(pl.lit("ats"))
            .otherwise(pl.lit("other")))


def property_group():
    """Candidate property group (block F); non-residential accounts keep mill_class_1.

    Whatever the candidate rule cannot place is its own class, never folded in.
    """
    res = pl.col("mill_class_1") == "RESIDENTIAL"
    unit = pl.col("legal_kind") == "unit"
    return (pl.when(pl.col("mill_class_1").is_null()).then(pl.lit("NO CLASS"))
            .when(~res).then(pl.col("mill_class_1"))
            .when(unit & (pl.col("n_assessed_value") < ACCESSORY_MAX_VALUE))
            .then(pl.lit("res_condo_accessory"))
            .when(unit).then(pl.lit("res_condo_unit"))
            .when(pl.col("legal_kind").is_in(["none", "other"])).then(pl.lit("res_unclassified"))
            .when(pl.col("suite").is_not_null()).then(pl.lit("res_lot_with_suite"))
            .when(pl.col("n_year_built").is_null()).then(pl.lit("res_vacant_candidate"))
            .otherwise(pl.lit("res_house_like")))


def field_stats(df, year):
    """Block A's per-field counts, taken before the bulky text fields are dropped."""
    rows = []
    for c in RAW_FIELDS:
        col = df[c]
        f = {"year": year, "field": c, "null": col.null_count(), "empty": int((col == "").sum())}
        if c in NUMERIC:
            n = df[f"n_{c}"]
            f.update(unparseable=int((col.is_not_null() & n.is_null()).sum()),
                     zero=int((n == 0).sum()), negative=int((n < 0).sum()))
        rows.append(f)
    return rows


def load_years(raw_dir, years):
    """(typed frames, block A field counts). ``point_location`` repeats latitude and
    longitude as JSON text; it is counted, then dropped to halve memory."""
    frames, fields = {}, []
    for y in years:
        df = typed(pl.read_parquet(Path(raw_dir) / f"assessments_{y}.parquet"))
        fields += field_stats(df, y)
        frames[y] = df.drop("point_location", ":id")
    return frames, fields


def dist_m(x1, y1, x2, y2):
    return ((x1 - x2) ** 2 + (y1 - y2) ** 2).sqrt()


# ---------------------------------------------------------------- report

class Report:
    def __init__(self):
        self.sections = []  # (block title, [table dicts])
        self.csvs = {}
        self.notes = []  # findings the spec did not ask about

    def block(self, title):
        self.sections.append((title, []))

    def table(self, tid, question, scope, df, total=None, md=None, note=None, section=-1):
        """Add a table. ``md`` is the subset shown in the markdown; the CSV is whole."""
        self.csvs[tid] = df
        self.sections[section][1].append(dict(tid=tid, question=question, scope=scope, df=df,
                                         md=df if md is None else md, total=total, note=note))

    def write(self, out_dir, header):
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        lines = [header]
        for title, tables in self.sections:
            lines += ["", f"## {title}"]
            for t in tables:
                lines += ["", f"### {t['tid']}. {t['question']}", "",
                          f"Scope: {t['scope']}. "
                          + (f"Row total: {t['total']:,}. " if t["total"] is not None else "")
                          + f"Full table: `{t['tid']}.csv` ({t['df'].height} rows)."]
                if t["note"]:
                    lines += ["", t["note"]]
                lines += ["", md_table(t["md"])]
        lines += ["", "## Found, not asked by the spec", ""]
        lines += [f"- {n}" for n in self.notes] or ["- Nothing flagged automatically."]
        (out_dir / "profile_report.md").write_text("\n".join(lines) + "\n")
        for tid, df in self.csvs.items():
            df.write_csv(out_dir / f"{tid}.csv")


# Integer columns that are labels, printed without a thousands separator.
LABEL_INTS = {"year", "gap_from", "gap_to", "radius_m"}


def md_table(df, max_rows=60):
    if df.width == 0:
        return "_CSV only._"
    if df.height == 0:
        return "_(no rows)_"
    cols = df.columns
    def fmt(v, col):
        if v is None:
            return ""
        if isinstance(v, bool):
            return "yes" if v else "no"
        if isinstance(v, float):
            return f"{v:.4g}" if abs(v) < 100 else f"{v:,.1f}"
        if isinstance(v, int):
            return str(v) if col in LABEL_INTS else f"{v:,}"
        return str(v).replace("|", "\\|")
    rows = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.head(max_rows).iter_rows():
        rows.append("| " + " | ".join(fmt(v, c) for v, c in zip(r, cols)) + " |")
    if df.height > max_rows:
        rows.append(f"\n_{df.height - max_rows} more rows in the CSV._")
    return "\n".join(rows)


def reconcile(label, lhs, rhs):
    if lhs != rhs:
        raise ProfileError(f"{label}: {lhs} != {rhs} (rule 2: every table reconciles)")


def pairs(years):
    return list(zip(years, years[1:]))


def pair_label(a, b):
    tag = " (incomplete)" if a in INCOMPLETE_YEARS or b in INCOMPLETE_YEARS else ""
    return f"{a}→{b}{tag}"


# ---------------------------------------------------------------- self-tests

def self_test_manifest(raw_dir, manifest, frames):
    for y, df in frames.items():
        s = manifest["slices"][str(y)]
        if df.height != s["rows"]:
            raise ProfileError(f"{y}: {df.height} rows, manifest says {s['rows']}")
        h = hashlib.sha256((Path(raw_dir) / s["file"]).read_bytes()).hexdigest()
        if h != s["sha256"]:
            raise ProfileError(f"{y}: file sha256 differs from the manifest")


def self_test_known(frames, rows=KNOWN_ROWS, unique_years=KNOWN_UNIQUE_YEARS,
                    zeros=KNOWN_VALUE_ZEROS, missing=KNOWN_MISSING_COORDS, address=KNOWN_ADDRESS):
    """Reproduce spec §2 rows 1–5 exactly; return the checks for the report."""
    checks = []
    def check(fact, year, want, got):
        checks.append({"fact": fact, "year": year, "expected": str(want), "measured": str(got)})
        if want != got:
            raise ProfileError(f"spec §2 not reproduced: {fact} {year}: expected {want}, got {got}")
    for y, n in rows.items():
        check("rows", y, n, frames[y].height)
    for y in unique_years:
        check("account_number unique", y, True, frames[y]["account_number"].n_unique() == frames[y].height)
    for y, n in zeros.items():
        df = frames[y]
        check("assessed_value nulls", y, 0, df["assessed_value"].null_count())
        check("assessed_value zeros", y, n, int((df["n_assessed_value"] == 0).sum()))
    for y, n in missing.items():
        check("missing coordinates", y, n, int((~frames[y]["has_coords"]).sum()))
    house, streets, counts = address
    for y, n in counts.items():
        df = frames[y]
        got = df.filter((pl.col("house") == house) & pl.col("street_name").is_in(list(streets))).height
        check(f"accounts at {house} {streets[0]}", y, n, got)
    return pl.DataFrame(checks)


# ---------------------------------------------------------------- A

def block_a(rep, frames, fields):
    years = sorted(frames)
    rep.block("A. Is each year's file sound?")
    rows = []
    for y in years:
        df = frames[y]
        acct = df["account_number"]
        n_lat, n_lon = df["n_latitude"], df["n_longitude"]
        outside = df.filter(pl.col("has_coords") & ~(
            pl.col("n_latitude").is_between(*BBOX["lat"]) & pl.col("n_longitude").is_between(*BBOX["lon"]))).height
        rows.append({"year": y, "rows": df.height, "distinct_accounts": acct.n_unique(),
                     "account_null": acct.null_count(),
                     "acct_len_min": acct.str.len_chars().min(), "acct_len_max": acct.str.len_chars().max(),
                     "acct_leading_zero": int(acct.str.starts_with("0").sum()),
                     "acct_non_digit": int(acct.str.contains(r"\D").sum()),
                     "house_number_dot0": int(df["house_number"].str.ends_with(".0").sum()),
                     "year_built_dot0": int(df["year_built"].str.ends_with(".0").sum()),
                     "suite_dot0": int(df["suite"].str.ends_with(".0").sum()),
                     "no_coords": int((~df["has_coords"]).sum()),
                     "outside_bbox": outside})
    a1 = pl.DataFrame(rows)
    rep.table("A1", "Rows, accounts, account-number shape and coordinates per year", "every year",
              a1, total=int(a1["rows"].sum()))
    a2 = pl.DataFrame(fields)
    wide = a2.pivot(on="year", index="field", values="null")
    rep.table("A2", "Nulls (and empty strings, unparseable numbers, zeros, negatives) per field",
              "every year and field; markdown shows nulls only", a2, md=wide)
    bad = a2.filter((pl.col("empty") > 0) | (pl.col("unparseable").fill_null(0) > 0)
                    | ((pl.col("negative").fill_null(0) > 0) & (pl.col("field") != "longitude")))
    for r in bad.iter_rows(named=True):
        rep.notes.append(f"{r['year']} `{r['field']}`: {r['empty']} empty, "
                         f"{r.get('unparseable') or 0} unparseable, {r.get('negative') or 0} negative.")

    by_group, prior, by_nbhd = [], [], []
    for i, y in enumerate(years):
        df = frames[y]
        miss = df.filter(~pl.col("has_coords"))
        g = miss.group_by("group").len().sort("group")
        reconcile(f"A3 {y}", int(g["len"].sum()), miss.height)
        by_group += [{"year": y, "group": r[0], "no_coords": r[1]} for r in g.iter_rows()]
        nb = miss.group_by("neighbourhood_name").len().sort("len", descending=True)
        by_nbhd += [{"year": y, "neighbourhood": r[0], "no_coords": r[1]} for r in nb.iter_rows()]
        if i:
            prev = frames[years[i - 1]].select("account_number", prev_coords="has_coords")
            j = miss.select("account_number").join(prev, on="account_number", how="left")
            p = {"year": y, "no_coords": miss.height,
                 "had_coords_last_year": int(j["prev_coords"].eq(True).sum()),
                 "no_coords_last_year_either": int(j["prev_coords"].eq(False).sum()),
                 "absent_last_year": int(j["prev_coords"].is_null().sum())}
            reconcile(f"A4 {y}", p["had_coords_last_year"] + p["no_coords_last_year_either"]
                      + p["absent_last_year"], p["no_coords"])
            prior.append(p)
    a3 = pl.DataFrame(by_group)
    rep.table("A3", "Accounts with no coordinates, by group", "every year; sums to A1 no_coords",
              a3, total=int(a3["no_coords"].sum()),
              md=a3.pivot(on="year", index="group", values="no_coords").fill_null(0))
    rep.table("A4", "Did accounts with no coordinates have them the year before?",
              "every year after the first; sums to no_coords", pl.DataFrame(prior))
    a5 = pl.DataFrame(by_nbhd)
    rep.table("A5", "Accounts with no coordinates, by neighbourhood", "every year; markdown shows the top 15 of 2023",
              a5, total=int(a5["no_coords"].sum()),
              md=a5.filter(pl.col("year") == 2023).head(15))


RAW_FIELDS = ["account_number", "assessment_year", "suite", "house_number", "street_name",
              "legal_description", "latitude", "longitude", "point_location", "neighbourhood_name",
              "year_built", "garage", "zoning", "lot_size", "assessed_value", "mill_class_1",
              "tax_class_pct_1", "mill_class_2", "tax_class_pct_2", "mill_class_3", "tax_class_pct_3"]


# ---------------------------------------------------------------- B

def turnover(prev, cur):
    """(continuing joined both years, vanished rows of prev, appeared rows of cur)."""
    cont = prev.join(cur, on="account_number", how="inner", suffix="_t")
    van = prev.join(cur.select("account_number"), on="account_number", how="anti")
    app = cur.join(prev.select("account_number"), on="account_number", how="anti")
    reconcile("continuing + vanished = last year", cont.height + van.height, prev.height)
    reconcile("continuing + appeared = this year", cont.height + app.height, cur.height)
    return cont, van, app


def block_b(rep, frames, turn):
    years = sorted(frames)
    rep.block("B. How long do accounts last?")
    rows, grp = [], []
    for (a, b), (cont, van, app) in turn.items():
        rows.append({"pair": pair_label(a, b), "last_year_total": frames[a].height,
                     "continuing": cont.height, "vanished": van.height, "appeared": app.height,
                     "this_year_total": frames[b].height,
                     "vanished_share": round(van.height / frames[a].height, 5)})
        c = cont.group_by("group").len().rename({"len": "continuing"})
        v = van.group_by("group").len().rename({"len": "vanished"})
        p = app.group_by("group").len().rename({"len": "appeared"})
        g = c.join(v, on="group", how="full", coalesce=True).join(p, on="group", how="full", coalesce=True).fill_null(0)
        reconcile(f"B2 {a}-{b} last year", int(g["continuing"].sum() + g["vanished"].sum()), frames[a].height)
        reconcile(f"B2 {a}-{b} appeared", int(g["appeared"].sum()), app.height)
        grp.append(g.with_columns(pair=pl.lit(pair_label(a, b))).select("pair", "group", "continuing",
                                                                        "vanished", "appeared"))
    rep.table("B1", "Continuing, vanished and appeared accounts per pair of years",
              "consecutive years; continuing + vanished = last year, continuing + appeared = this year",
              pl.DataFrame(rows))
    b2 = pl.concat(grp).sort("pair", "group")
    rep.table("B2", "The same by group (continuing and vanished by last year's group, appeared by this year's)",
              "consecutive years; each pair sums to B1", b2,
              md=b2.pivot(on="pair", index="group", values="vanished").fill_null(0),
              note="Markdown shows vanished accounts only.")

    presence = pl.concat([frames[y].select("account_number", pl.lit(y).alias("year")) for y in years])
    gaps = (presence.sort("account_number", "year")
            .with_columns(prev=pl.col("year").shift(1).over("account_number"))
            .filter(pl.col("year") - pl.col("prev") > 1)
            .with_columns(gap_from=pl.col("prev") + 1, gap_to=pl.col("year") - 1))
    g3 = gaps.group_by("gap_from", "gap_to").agg(pl.len().alias("gaps"),
                                                pl.col("account_number").n_unique().alias("accounts")).sort("gap_from", "gap_to")
    note = (f"{gaps['account_number'].n_unique():,} accounts have at least one gap. "
            "A gap inside 2024–2025 is the known defect; any other is new.")
    rep.table("B3", "Accounts present, absent, then present again, by the years of the gap",
              "every year", g3, total=int(g3["gaps"].sum()) if g3.height else 0, note=note)
    other = g3.filter(~((pl.col("gap_from") >= 2024) & (pl.col("gap_to") <= 2025)))
    if other.height:
        rep.notes.append(f"B3: {int(other['gaps'].sum()):,} gaps fall outside 2024–2025 "
                         f"(the spec expected only the 2024–25 defect).")

    sound = [y for y in years if y <= LAST_SOUND_YEAR]
    first = frames[sound[0]].filter(pl.col("mill_class_1") == "RESIDENTIAL").select("account_number", "group")
    n_years = presence.filter(pl.col("year").is_in(sound)).group_by("account_number").agg(pl.len().alias("n"))
    b4 = (first.join(n_years, on="account_number", how="left")
          .group_by("group").agg(pl.len().alias("accounts"),
                                 (pl.col("n") == len(sound)).sum().alias("present_every_year"))
          .with_columns(share=(pl.col("present_every_year") / pl.col("accounts")).round(4)).sort("group"))
    reconcile("B4 residential", int(b4["accounts"].sum()), first.height)
    rep.table("B4", f"Share of {sound[0]} residential accounts present in every year to {sound[-1]}",
              f"{sound[0]} residential accounts, by {sound[0]} group; city-wide (rings are the next stage)",
              b4, total=first.height)


# ---------------------------------------------------------------- C

# House number and suite without a trailing ".0", and year built as a number: the
# 2025 slice writes all three as floats, a format change, not a property change.
CHANGE_FIELDS = ["legal", "house", "street_name", "suite_norm", "neighbourhood_name",
                 "zoning", "mill_class_1", "n_year_built", "garage"]


def change_flags(cont):
    """Flags on continuing accounts. A null on one side and a value on the other is a change."""
    flags = {f"chg_{c}": ~pl.col(c).eq_missing(pl.col(f"{c}_t")) for c in CHANGE_FIELDS}
    lot0, lot1 = pl.col("n_lot_size"), pl.col("n_lot_size_t")
    return cont.with_columns(
        shift_m=pl.when(pl.col("has_coords") & pl.col("has_coords_t"))
        .then(dist_m(pl.col("x"), pl.col("y"), pl.col("x_t"), pl.col("y_t"))),
        lot_smaller=(lot1 < lot0 * 0.95).fill_null(False),
        lot_larger=(lot1 > lot0 * 1.05).fill_null(False),
        lot_null_change=lot0.is_null() != lot1.is_null(),
        dlog=pl.when((pl.col("n_assessed_value") > 0) & (pl.col("n_assessed_value_t") > 0))
        .then((pl.col("n_assessed_value_t") / pl.col("n_assessed_value")).log()),
        **flags,
    ).with_columns(
        dlog_dev=pl.col("dlog") - pl.col("dlog").median().over("neighbourhood_name", "group"),
        moved=(pl.col("shift_m") > MOVED_M).fill_null(False),
    )


def block_c(rep, turn):
    rep.block("C. Is a continuing account the same property?")
    shift, chg, chg_grp, renames, values, val_grp, combos, reuse = [], [], [], [], [], [], [], []
    for (a, b), (cont, _, _) in turn.items():
        lab = pair_label(a, b)
        c = change_flags(cont)
        s = c.filter(pl.col("shift_m").is_not_null())
        moved = s.filter(pl.col("moved"))
        row = {"pair": lab, "continuing": c.height, "with_coords_both": s.height,
               "moved_over_2m": moved.height, "moved_share": round(moved.height / max(s.height, 1), 4)}
        for t in SHIFT_THRESHOLDS_M:
            row[f"share_over_{t}m"] = round(float((s["shift_m"] > t).mean() or 0), 5)
        for q in (0.5, 0.9, 0.99):
            row[f"moved_p{int(q * 100)}_m"] = round(float(moved["shift_m"].quantile(q) or 0), 1) if moved.height else None
        row["max_m"] = round(float(s["shift_m"].max() or 0), 1)
        row["recentroiding"] = row["moved_share"] >= RECENTROID_SHARE
        shift.append(row)

        r = {"pair": lab, "continuing": c.height}
        for f in CHANGE_FIELDS:
            r[f] = round(float(c[f"chg_{f}"].mean()), 5)
        r["lot_over_5pct"] = round(float((c["lot_smaller"] | c["lot_larger"]).mean()), 5)
        r["lot_null_change"] = round(float(c["lot_null_change"].mean()), 5)
        chg.append(r)
        gg = c.group_by("group").agg(pl.len().alias("continuing"),
                                     *[pl.col(f"chg_{f}").mean().round(5).alias(f) for f in CHANGE_FIELDS],
                                     (pl.col("lot_smaller") | pl.col("lot_larger")).mean().round(5).alias("lot_over_5pct"))
        reconcile(f"C2 {lab}", int(gg["continuing"].sum()), c.height)
        chg_grp.append(gg.with_columns(pair=pl.lit(lab)))

        # A rename moves (nearly) every account of a neighbourhood to one new name.
        nm = c.filter(pl.col("chg_neighbourhood_name"))
        if nm.height:
            sizes = c.group_by("neighbourhood_name").len().rename({"len": "old_accounts"})
            moves = (nm.group_by("neighbourhood_name", "neighbourhood_name_t").len()
                     .join(sizes, on="neighbourhood_name", how="left")
                     .with_columns(share=(pl.col("len") / pl.col("old_accounts")).round(4)))
            ren = moves.filter(pl.col("share") >= 0.9)
            renames.append({"pair": lab, "changed": nm.height, "renames": ren.height,
                            "accounts_in_renames": int(ren["len"].sum()),
                            "single_changes": nm.height - int(ren["len"].sum()),
                            "renamed": "; ".join(f"{o} → {n}" for o, n in ren.select(
                                "neighbourhood_name", "neighbourhood_name_t").iter_rows())[:300]})
        else:
            renames.append({"pair": lab, "changed": 0, "renames": 0, "accounts_in_renames": 0,
                            "single_changes": 0, "renamed": ""})

        v = c.filter(pl.col("dlog").is_not_null())
        qs = {f"p{int(q * 100)}": round(float(v["dlog"].quantile(q)), 4) for q in (0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99)}
        values.append({"pair": lab, "with_values_both": v.height, **qs,
                       "dev_over_+0.5": int((v["dlog_dev"] > LOG_TAIL).sum()),
                       "dev_under_-0.5": int((v["dlog_dev"] < -LOG_TAIL).sum())})
        vg = v.group_by("group").agg(pl.len().alias("n"), pl.col("dlog").median().round(4).alias("median"),
                                     (pl.col("dlog_dev").abs() > LOG_TAIL).mean().round(5).alias("tail_share"))
        val_grp.append(vg.with_columns(pair=pl.lit(lab)))

        cb = (c.with_columns(value_tail=(pl.col("dlog_dev").abs() > LOG_TAIL).fill_null(False),
                             moved_25m=(pl.col("shift_m") > 25).fill_null(False))
              .group_by("chg_n_year_built", "value_tail", "chg_legal", "lot_smaller", "lot_larger", "moved_25m")
              .len().with_columns(pair=pl.lit(lab)))
        reconcile(f"C5 {lab}", int(cb["len"].sum()), c.height)
        combos.append(cb)

        ru = c.filter((pl.col("shift_m") > 100) & pl.col("chg_legal")
                      & (pl.col("chg_house") | pl.col("chg_street_name")))
        reuse.append(ru.select(pl.lit(lab).alias("pair"), "account_number", "legal", "legal_t",
                               "house_number", "street_name", "house_number_t", "street_name_t",
                               pl.col("shift_m").round(1), "group", "group_t"))

    c1 = pl.DataFrame(shift)
    if not c1["recentroiding"].any():
        top = c1.sort("moved_share", descending=True).row(0, named=True)
        rep.notes.append(f"C1: no pair reaches the re-centroiding share ({RECENTROID_SHARE:.0%}, the spec's "
                         f"'most accounts moved'); the largest is {top['pair']} at {top['moved_share']:.1%}, "
                         "so every pair is reported as single moves.")
    rep.table("C1", "How far do continuing accounts' coordinates move?", "consecutive years, accounts with "
              f"coordinates in both; 'moved' is over {MOVED_M:g} m (2012–2023 rounding is about 1 m); a pair "
              f"with at least {RECENTROID_SHARE:.0%} moved is a re-centroiding", c1)
    rep.table("C2", "Share of continuing accounts whose field changed", "consecutive years; a null on one "
              "side counts as a change", pl.DataFrame(chg))
    rep.table("C2g", "The same by group", "consecutive years; each pair sums to C2's continuing",
              pl.concat(chg_grp).sort("pair", "group"), md=pl.DataFrame())
    rep.table("C3", "Neighbourhood renames versus single changes", "consecutive years; a rename moves at "
              "least 90% of a neighbourhood's continuing accounts to one new name", pl.DataFrame(renames))
    rep.table("C4", "Yearly log change in assessed value, and tails against the neighbourhood-and-group median",
              "consecutive years, city-wide; accounts with a positive value in both years (no rings: rule 1)",
              pl.DataFrame(values))
    rep.table("C4g", "The same by group", "consecutive years", pl.concat(val_grp).sort("pair", "group"),
              md=pl.DataFrame())
    allc = pl.concat(combos)
    flags = ["chg_n_year_built", "value_tail", "chg_legal", "lot_smaller", "lot_larger", "moved_25m"]
    # Flags break ties so the markdown's cut-off row is the same every run.
    tot = (allc.group_by(flags).agg(pl.col("len").sum().alias("accounts"))
           .sort(["accounts", *flags], descending=[True] + [False] * len(flags)))
    rep.table("C5", "Which changes happen together", "all consecutive pairs pooled; markdown shows the "
              "combinations other than 'nothing changed'", allc.sort("pair", "len", descending=[False, True]),
              total=int(tot["accounts"].sum()), md=tot.filter(pl.any_horizontal(flags).fill_null(True)).head(25),
              note="year_built changed with a value tail suggests a redevelopment; a new legal description "
                   "with a smaller lot suggests a subdivision.")
    ru = pl.concat(reuse)
    rep.table("C6", "Could an account number be reused for a different property?",
              "continuing accounts that moved over 100 m and changed both legal description and address",
              ru, total=ru.height, md=ru.group_by("pair").len().sort("pair"))


# ---------------------------------------------------------------- D

class _UF:
    def __init__(self):
        self.p = {}

    def find(self, a):
        p = self.p.setdefault(a, a)
        while p != self.p[p]:
            self.p[p] = self.p[self.p[p]]
            p = self.p[p]
        self.p[a] = p
        return p

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def candidate_pairs(van, app, max_r=max(TOLERANCES_M)):
    """Vanished × appeared pairs within ``max_r`` metres, through a grid of max_r cells."""
    cols = ["account_number", "x", "y", "accounts_at_coord"]
    v = van.filter(pl.col("has_coords")).select(cols).with_columns(
        cx=(pl.col("x") / max_r).floor().cast(pl.Int64), cy=(pl.col("y") / max_r).floor().cast(pl.Int64))
    a = app.filter(pl.col("has_coords")).select(cols).with_columns(
        cx=(pl.col("x") / max_r).floor().cast(pl.Int64), cy=(pl.col("y") / max_r).floor().cast(pl.Int64))
    offs = pl.DataFrame({"dx": [dx for dx in (-1, 0, 1) for _ in range(3)],
                         "dy": [dy for _ in range(3) for dy in (-1, 0, 1)]})
    v = v.join(offs, how="cross").with_columns(cx=pl.col("cx") + pl.col("dx"), cy=pl.col("cy") + pl.col("dy"))
    j = v.join(a, on=["cx", "cy"], suffix="_a")
    return (j.with_columns(d=dist_m(pl.col("x"), pl.col("y"), pl.col("x_a"), pl.col("y_a")))
            .filter(pl.col("d") <= max_r)
            .select(v_acct="account_number", a_acct="account_number_a", d="d",
                    unshared=(pl.col("accounts_at_coord") == 1) & (pl.col("accounts_at_coord_a") == 1)))


def key_edges(van, app, key):
    return (van.filter(pl.col(key).is_not_null()).select("account_number", key)
            .join(app.filter(pl.col(key).is_not_null()).select("account_number", key), on=key, suffix="_a")
            .select(v_acct="account_number", a_acct="account_number_a").unique())


def classify(van_ids, app_ids, edges):
    """Class of every vanished and appeared account from the components of ``edges``."""
    uf = _UF()
    for v, a in edges:
        uf.union(("v", v), ("a", a))
    comp_v, comp_a = {}, {}
    for v in van_ids:
        if ("v", v) in uf.p:
            comp_v.setdefault(uf.find(("v", v)), []).append(v)
    for a in app_ids:
        if ("a", a) in uf.p:
            comp_a.setdefault(uf.find(("a", a)), []).append(a)
    cls_v, cls_a = {}, {}
    for root in set(comp_v) | set(comp_a):
        nv, na = len(comp_v.get(root, [])), len(comp_a.get(root, []))
        c = ("one_to_one" if nv == 1 and na == 1 else "one_to_many" if nv == 1
             else "many_to_one" if na == 1 else "many_to_many")
        for v in comp_v.get(root, []):
            cls_v[v] = c
        for a in comp_a.get(root, []):
            cls_a[a] = c
    return ({v: cls_v.get(v, "no_successor") for v in van_ids},
            {a: cls_a.get(a, "no_predecessor") for a in app_ids})


def mutual_nearest(cands, r):
    """One-to-one position matching: each side's nearest within r, kept when mutual."""
    c = cands.filter(pl.col("d") <= r).sort("d", "v_acct", "a_acct")
    bv = c.group_by("v_acct", maintain_order=True).first()
    ba = c.group_by("a_acct", maintain_order=True).first()
    return bv.join(ba, on=["v_acct", "a_acct"], how="semi").select("v_acct", "a_acct")


def tolerance_rows(cands, truth, label, points, view, truth_key):
    """Score position-only matching against one truth set of one-to-one links.

    ``points`` maps account -> accounts at its coordinate (absent: no coordinates).
    The ``unshared`` view keeps only accounts alone at their point, on both sides
    of every candidate and every truth link.
    """
    if view == "unshared":
        cands = cands.filter(pl.col("unshared"))
        truth = [(v, a) for v, a in truth if points.get(("v", v)) == 1 and points.get(("a", a)) == 1]
    t = dict(truth)
    t_a = {a: v for v, a in truth}
    with_pos = sum(1 for v, a in truth if ("v", v) in points and ("a", a) in points)
    rows = []
    for r in TOLERANCES_M:
        links = mutual_nearest(cands, r).rows()
        true = sum(1 for v, a in links if t.get(v) == a)
        wrong = sum(1 for v, a in links if (v in t or a in t_a) and t.get(v) != a)
        rows.append({"pair": label, "truth": truth_key, "points": view, "radius_m": r, "truth_links": len(truth),
                     "truth_with_coords_both": with_pos, "position_links": len(links),
                     "true": true, "wrong": wrong, "unconfirmed": len(links) - true - wrong,
                     "recall": round(true / len(truth), 4) if truth else None})
    return rows


def block_d(rep, turn):
    rep.block("D. What happened to accounts that vanished or appeared?")
    counts, by_group, tol, examples, split_values = [], [], [], [], []
    for (a, b), (_, van, app) in turn.items():
        lab = pair_label(a, b)
        legal = key_edges(van.filter(pl.col("legal_kind") != "none"), app.filter(pl.col("legal_kind") != "none"), "legal")
        addr = key_edges(van, app, "address")
        cands = candidate_pairs(van, app)
        pos = cands.filter(pl.col("d") <= WORKING_RADIUS_M).select("v_acct", "a_acct")
        strict_edges = pl.concat([legal, addr]).unique()
        all_edges = pl.concat([strict_edges, pos]).unique()
        vids, aids = van["account_number"].to_list(), app["account_number"].to_list()
        sv, sa = classify(vids, aids, strict_edges.rows())
        av, aa = classify(vids, aids, all_edges.rows())
        for view, cv, ca in (("legal_or_address", sv, sa), (f"plus_position_{WORKING_RADIUS_M}m", av, aa)):
            vc = pl.DataFrame({"account_number": list(cv), "cls": list(cv.values())},
                              schema={"account_number": pl.String, "cls": pl.String})
            ac = pl.DataFrame({"account_number": list(ca), "cls": list(ca.values())},
                              schema={"account_number": pl.String, "cls": pl.String})
            row = {"pair": lab, "view": view, "vanished": van.height, "appeared": app.height}
            for k in ("one_to_one", "one_to_many", "many_to_one", "many_to_many", "no_successor"):
                row[f"v_{k}"] = int((vc["cls"] == k).sum())
            row["a_no_predecessor"] = int((ac["cls"] == "no_predecessor").sum())
            reconcile(f"D1 {lab} {view} vanished", sum(row[f"v_{k}"] for k in (
                "one_to_one", "one_to_many", "many_to_one", "many_to_many", "no_successor")), van.height)
            reconcile(f"D1 {lab} {view} appeared", ac.height, app.height)
            counts.append(row)
            if view != "legal_or_address":
                g = (van.select("account_number", "group").join(vc, on="account_number")
                     .group_by("group", "cls").len().with_columns(pair=pl.lit(lab), side=pl.lit("vanished")))
                ga = (app.select("account_number", "group").join(ac, on="account_number")
                      .group_by("group", "cls").len().with_columns(pair=pl.lit(lab), side=pl.lit("appeared")))
                reconcile(f"D2 {lab}", int(g["len"].sum()) + int(ga["len"].sum()), van.height + app.height)
                by_group += [g, ga]
                ex = vc.sort("account_number").group_by("cls", maintain_order=True).head(
                    EXAMPLES_PER_CLASS).select("cls", "account_number")
                examples.append(ex.with_columns(pair=pl.lit(lab)))
                # One-to-many: compare the successors' summed value with the predecessor's.
                one_many = [v for v, c in cv.items() if c == "one_to_many"]
                if one_many:
                    e = all_edges.filter(pl.col("v_acct").is_in(one_many))
                    sums = (e.join(app.select(a_acct="account_number", av="n_assessed_value"), on="a_acct")
                            .group_by("v_acct").agg(pl.col("av").sum().alias("successors_value"),
                                                    pl.len().alias("successors"))
                            .join(van.select(v_acct="account_number", pv="n_assessed_value"), on="v_acct")
                            .filter(pl.col("pv") > 0)
                            .with_columns(ratio=pl.col("successors_value") / pl.col("pv")))
                    split_values.append({"pair": lab, "one_to_many": len(one_many),
                                         "median_successors": float(sums["successors"].median() or 0),
                                         "median_value_ratio": round(float(sums["ratio"].median() or 0), 3)})
        truth = [(v, a) for v, a in strict_edges.rows() if sv[v] == "one_to_one"]
        points = {("v", k): n for k, n in van.filter(pl.col("has_coords")).select(
            "account_number", "accounts_at_coord").iter_rows()}
        points.update({("a", k): n for k, n in app.filter(pl.col("has_coords")).select(
            "account_number", "accounts_at_coord").iter_rows()})
        # A replat keeps addresses while redrawing lots, so an address-only link
        # can join two different parcels; an identical legal description cannot.
        legal_set = set(legal.rows())
        truth_legal = [e for e in truth if e in legal_set]
        for key, tr in (("legal", truth_legal), ("legal_or_address", truth)):
            for view in ("all", "unshared"):
                tol += tolerance_rows(cands, tr, lab, points, view, key)

    d1 = pl.DataFrame(counts)
    rep.table("D1", "Successor classes of vanished accounts, and appeared accounts with no predecessor",
              "consecutive years; two views: legal description or address only, and with position edges "
              f"within {WORKING_RADIUS_M} m; classes sum to vanished", d1)
    d2 = pl.concat(by_group).sort("pair", "side", "group", "cls")
    rep.table("D2", f"The same by group (view with position within {WORKING_RADIUS_M} m)",
              "consecutive years; sums to vanished + appeared", d2, md=(
                  d2.filter(pl.col("side") == "vanished").group_by("group", "cls").agg(pl.col("len").sum())
                  .pivot(on="cls", index="group", values="len").fill_null(0).sort("group")),
              note="Markdown pools every pair.")
    t = pl.DataFrame(tol)
    sound = t.filter(~pl.col("pair").str.contains("incomplete"))
    pooled = (sound.group_by("truth", "points", "radius_m").agg(pl.col(
                  "truth_links", "truth_with_coords_both", "position_links", "true", "wrong", "unconfirmed").sum())
              .with_columns(recall=(pl.col("true") / pl.col("truth_links")).round(4),
                            precision_confirmed=(pl.col("true") / (pl.col("true") + pl.col("wrong"))).round(4))
              .sort("truth", "points", "radius_m"))
    rep.table("D3", "The position tolerance: position-only matching against one-to-one links by identical "
              "legal description, and by legal description or address",
              "consecutive years; markdown pools the pairs with no incomplete year. 'wrong' links an account "
              "whose confirmed partner is another; 'unconfirmed' links two accounts neither key confirms; "
              "'unshared' keeps only accounts alone at their point. Truth 'legal' is one-to-one cases with an "
              "identical legal description; 'legal_or_address' adds address-only links, which a replat "
              "(lots redrawn, addresses kept) makes unreliable",
              t, md=pooled)
    at25 = t.filter((pl.col("radius_m") == 25) & (pl.col("points") == "unshared") & (pl.col("truth") == "legal"))
    rep.table("D3b", "The same for each pair", "consecutive years at 25 m, unshared points, legal truth", at25)
    rep.table("D5", "Example account numbers per class", f"{EXAMPLES_PER_CLASS} per class per pair, "
              "view with position", pl.concat(examples), md=pl.DataFrame())
    if split_values:
        rep.table("D6", "One-to-many cases: successors' summed value against the predecessor's",
                  "consecutive years, view with position", pl.DataFrame(split_values))


def block_d_shared(rep, frames):
    rows = []
    for y in sorted(frames):
        df = frames[y].filter(pl.col("has_coords"))
        g = df.group_by("group").agg(pl.len().alias("with_coords"),
                                     (pl.col("accounts_at_coord") > 1).sum().alias("sharing_a_point"))
        reconcile(f"D4 {y}", int(g["with_coords"].sum()), df.height)
        rows.append(g.with_columns(year=pl.lit(y), share=(pl.col("sharing_a_point") / pl.col("with_coords")).round(4)))
    d4 = pl.concat(rows).sort("year", "group")
    rep.table("D4", "Accounts that share an exact coordinate with another account", "every year, by group",
              d4, md=d4.pivot(on="year", index="group", values="share"),
              note="Markdown shows the share; units in one building share a point, so position cannot "
                   "tell them apart.")


# ---------------------------------------------------------------- E

def street_skeleton(name):
    """(canonical spelling, whether a type token was corrected) for one street name."""
    toks = name.split()
    out, fixed = [], False
    for i, t in enumerate(toks):
        if t in STREET_TYPES or t in QUADRANTS or any(ch.isdigit() for ch in t) or i == 0:
            out.append(t)
            continue
        near = [s for s in STREET_TYPES if _edit1(t, s)]
        if len(near) == 1:
            out.append(near[0])
            fixed = True
        else:
            out.append(t)
    return " ".join(out), fixed


def _edit1(a, b):
    """True when a and b are one insertion, deletion or substitution apart (not equal)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def block_e(rep, frames, turn):
    rep.block("E. How good are the other keys?")
    kinds, uniq, addr, stab = [], [], [], []
    for y in sorted(frames):
        df = frames[y]
        k = df.group_by("legal_kind").len()
        reconcile(f"E1 {y}", int(k["len"].sum()), df.height)
        kinds += [{"year": y, "kind": r[0], "accounts": r[1]} for r in k.iter_rows()]
        dup = (df.filter(pl.col("legal").is_not_null()).group_by("legal_kind", "legal").len()
               .filter(pl.col("len") > 1).group_by("legal_kind")
               .agg(pl.len().alias("keys_shared"), pl.col("len").sum().alias("accounts_on_shared_keys")))
        uniq += [{"year": y, **r} for r in dup.iter_rows(named=True)]
        ad = df.filter(pl.col("address").is_not_null()).group_by("address").len().filter(pl.col("len") > 1)
        addr.append({"year": y, "no_address": int(df["address"].null_count()),
                     "addresses_shared": ad.height, "accounts_on_shared_addresses": int(ad["len"].sum())})
    for (a, b), (cont, _, _) in turn.items():
        both = cont.filter(pl.col("legal").is_not_null() & pl.col("legal_t").is_not_null())
        stab.append({"pair": pair_label(a, b), "continuing": cont.height,
                     "legal_unchanged": round(float((both["legal"] == both["legal_t"]).mean() or 0), 5),
                     "legal_kind_unchanged": round(float((cont["legal_kind"] == cont["legal_kind_t"]).mean()), 5),
                     "address_unchanged": round(float(cont["address"].eq_missing(cont["address_t"]).mean()), 5)})
    e1 = pl.DataFrame(kinds)
    rep.table("E1", "How legal descriptions parse", "every year; sums to rows", e1,
              total=int(e1["accounts"].sum()),
              md=e1.pivot(on="year", index="kind", values="accounts").fill_null(0).sort("kind"),
              note="lot: Plan with Block and/or Lot; unit: Plan and Unit; multi: several parcels joined by "
                   "' / '; ats: a quarter-section legal; plan_only: a plan number alone.")
    e2 = pl.DataFrame(uniq) if uniq else pl.DataFrame()
    rep.table("E2", "Is the parsed legal description unique within a year?", "every year, by kind; only "
              "kinds with a shared key appear; markdown shows accounts on shared keys", e2,
              md=e2.pivot(on="year", index="legal_kind", values="accounts_on_shared_keys").fill_null(0)
              .sort("legal_kind") if e2.height else e2)
    rep.table("E3", "Is the address unique within a year?", "every year; address = house number, street, suite",
              pl.DataFrame(addr))
    rep.table("E4", "Are the keys stable for continuing accounts?", "consecutive years; legal unchanged is "
              "among accounts with a legal description in both years", pl.DataFrame(stab))

    names = pl.concat([frames[y].select("street_name") for y in sorted(frames)]).drop_nulls()
    counts = names.group_by("street_name").len()
    sk = [(n, *street_skeleton(n), c) for n, c in counts.iter_rows()]
    sdf = pl.DataFrame(sk, schema=["street_name", "skeleton", "corrected", "account_years"], orient="row")
    multi = (sdf.group_by("skeleton").agg(pl.len().alias("spellings"),
                                          pl.col("account_years").sum().alias("account_years"))
             .filter(pl.col("spellings") > 1))
    variants = sdf.join(multi.select("skeleton"), on="skeleton").sort("skeleton", "account_years",
                                                                       descending=[False, True])
    rep.table("E5", "Spelling variants of one street", "every year pooled; a variant has a street-type word "
              "one letter away from a known type", variants,
              md=multi.sort("account_years", descending=True).head(25),
              note=f"{multi.height} streets have more than one spelling; markdown lists the largest.")


# ---------------------------------------------------------------- F

def bucket(col):
    return (pl.when(col == 1).then(pl.lit("1")).when(col <= 4).then(pl.lit("2-4"))
            .when(col <= 20).then(pl.lit("5-20")).when(col <= 100).then(pl.lit("21-100"))
            .otherwise(pl.lit(">100")))


def block_f(rep, frames):
    rep.block("F. Which property group is each residential account?")
    cross, classes, plan_b, coord_b, units, zoning, garage = [], [], [], [], [], [], []
    for y in sorted(frames):
        df = frames[y]
        res = df.filter(pl.col("mill_class_1") == "RESIDENTIAL")
        x = (res.with_columns(suite_filled=pl.col("suite").is_not_null(),
                              year_built_null=pl.col("n_year_built").is_null(),
                              pct1_under_100=(pl.col("n_tax_class_pct_1") < 100).fill_null(False))
             .group_by("legal_kind", "suite_filled", "year_built_null", "garage", "pct1_under_100").len()
             .with_columns(year=pl.lit(y)))
        reconcile(f"F1 {y}", int(x["len"].sum()), res.height)
        cross.append(x)
        g = df.group_by("group").len()
        reconcile(f"F2 {y}", int(g["len"].sum()), df.height)
        classes.append(g.with_columns(year=pl.lit(y)))
        u = res.filter(pl.col("legal_kind") == "unit").with_columns(
            plan=pl.col("legal").str.extract(r"^Plan: (\S+)", 1))
        pb = u.group_by("plan").len().with_columns(b=bucket(pl.col("len"))).group_by("b").agg(
            pl.len().alias("plans"), pl.col("len").sum().alias("units"))
        reconcile(f"F3 {y}", int(pb["units"].sum()), u.height)
        plan_b.append(pb.with_columns(year=pl.lit(y)))
        uc = u.filter(pl.col("has_coords"))
        cb = uc.group_by("latitude", "longitude").len().with_columns(b=bucket(pl.col("len"))).group_by("b").agg(
            pl.len().alias("points"), pl.col("len").sum().alias("units"))
        reconcile(f"F4 {y}", int(cb["units"].sum()), uc.height)
        coord_b.append(cb.with_columns(year=pl.lit(y)))
        v = u["n_assessed_value"]
        own = u.filter(pl.col("accounts_at_coord") == 1)
        units.append({"year": y, "unit_accounts": u.height,
                      "value_p10": v.quantile(0.1), "value_p50": v.median(), "value_p90": v.quantile(0.9),
                      "under_50k": int((v < ACCESSORY_MAX_VALUE).sum()),
                      "own_coordinate": own.height,
                      f"own_coordinate_lot_{HOUSE_LOT_MIN_M2}m2_plus": int((own["n_lot_size"] >= HOUSE_LOT_MIN_M2).sum()),
                      "lot_size_null": int(u["n_lot_size"].null_count())})
        z = res.group_by("group", "zoning").len().sort("len", descending=True).group_by(
            "group", maintain_order=True).head(5)
        zoning.append(z.with_columns(year=pl.lit(y)))
        garage.append(res.group_by("group", "garage").len().with_columns(year=pl.lit(y)))
    f1 = pl.concat(cross).sort("year", "len", descending=[False, True])
    rep.table("F1", "Cross-tabulation of the candidate fields for residential accounts", "every year; each year "
              "sums to its residential rows; markdown shows 2015", f1, total=int(f1["len"].sum()),
              md=f1.filter(pl.col("year") == 2015).head(30))
    f2 = pl.concat(classes)
    rep.table("F2", "Accounts per candidate group", "every year; sums to rows", f2, total=int(f2["len"].sum()),
              md=f2.pivot(on="year", index="group", values="len").fill_null(0).sort("group"),
              note=(f"Candidate rule: a residential `Unit` account under ${ACCESSORY_MAX_VALUE:,} is an "
                    "accessory unit; other `Unit` accounts are condo units (F5 tests whether a bare-land "
                    "condo can be told apart). A lot-type account with a suite is its own class, one with no year built is a "
                    "vacant candidate, and the rest are house-like. Legal kind none or other is unclassified."))
    f3 = pl.concat(plan_b)
    rep.table("F3", "Units per condo plan", "every year, residential `Unit` accounts; markdown shows plans",
              f3, md=f3.pivot(on="year", index="b", values="plans").fill_null(0).sort("b"))
    f4 = pl.concat(coord_b)
    rep.table("F4", "Units per coordinate", "every year, residential `Unit` accounts with coordinates; "
              "markdown shows points", f4, md=f4.pivot(on="year", index="b", values="points").fill_null(0).sort("b"))
    f5 = pl.DataFrame(units)
    rep.table("F5", "Unit accounts: value, accessory units, own coordinates and lots", "every year", f5)
    bare = f5[f"own_coordinate_lot_{HOUSE_LOT_MIN_M2}m2_plus"]
    if int(bare.max()) <= BARELAND_FEW:
        rep.notes.append(f"F5: the bare-land condo rule (a `Unit` account alone at its point with a lot of "
                         f"{HOUSE_LOT_MIN_M2} m² or more) finds at most {int(bare.max())} account(s) in any "
                         f"year ({int(bare.sum())} in all). Unit accounts share a point with other units (D4), so position "
                         "cannot find a bare-land condo; it needs another signal, and is not a group here.")
    f6 = pl.concat(zoning)
    rep.table("F6", "Top zoning codes per candidate group", "every year, top 5 per group; markdown shows 2023",
              f6, md=f6.filter(pl.col("year") == 2023).sort("group", "len", descending=[False, True]))
    rep.table("F7", "Garage by candidate group", "every year", pl.concat(garage).sort("year", "group", "garage"),
              md=pl.DataFrame())


# ---------------------------------------------------------------- G

def block_g(rep, frames, turn):
    rep.block("G. What does lot_size hold?")
    rows, sums, stab = [], [], []
    for y in sorted(frames):
        df = frames[y]
        g = df.group_by("group").agg(
            pl.len().alias("accounts"), pl.col("n_lot_size").null_count().alias("null"),
            (pl.col("n_lot_size") < 1).sum().alias("under_1"), (pl.col("n_lot_size") < 5).sum().alias("under_5"),
            (pl.col("n_lot_size") < 50).sum().alias("under_50"), pl.col("n_lot_size").median().alias("median"))
        reconcile(f"G1 {y}", int(g["accounts"].sum()), df.height)
        rows.append(g.with_columns(year=pl.lit(y)))
        pts = (df.filter(pl.col("has_coords") & (pl.col("accounts_at_coord") > 1))
               .group_by("latitude", "longitude").agg(pl.col("n_lot_size").sum().alias("s"), pl.len().alias("n"),
                                                      (pl.col("n_lot_size") < 1).all().alias("all_under_1")))
        near1 = pts.filter(pl.col("s").is_between(0.95, 1.05))
        sums.append({"year": y, "shared_points": pts.height, "points_summing_to_about_1": near1.height,
                     "accounts_at_them": int(near1["n"].sum()),
                     "points_all_under_1": int(pts["all_under_1"].sum())})
    for (a, b), (cont, _, _) in turn.items():
        c = cont.with_columns(chg=((pl.col("n_lot_size_t") - pl.col("n_lot_size")).abs()
                                   > 0.05 * pl.col("n_lot_size")).fill_null(False))
        s = c.group_by("group").agg(pl.len().alias("continuing"), pl.col("chg").sum().alias("lot_over_5pct"))
        reconcile(f"G3 {a}-{b}", int(s["continuing"].sum()), cont.height)
        stab.append(s.with_columns(pair=pl.lit(pair_label(a, b))))
    g1 = pl.concat(rows).sort("year", "group")
    rep.table("G1", "lot_size by group: nulls and small values (m²)", "every year; markdown shows 2023 and 2024",
              g1, total=int(g1["accounts"].sum()), md=g1.filter(pl.col("year").is_in([2023, 2024])))
    rep.table("G2", "Points shared by several accounts whose lot sizes sum to about 1",
              "every year; shared exact coordinates", pl.DataFrame(sums))
    g3 = pl.concat(stab)
    rep.table("G3", "Continuing accounts whose lot_size changed by over 5%", "consecutive years, by group",
              g3, md=g3.pivot(on="pair", index="group", values="lot_over_5pct").fill_null(0).sort("group"))


# ---------------------------------------------------------------- tax-viz figures

def taxviz_checks(rep, raw_dir, frames, c1):
    """Report, never enforce, the two figures edmonton-tax-viz reported."""
    out = []
    cur_path = Path(raw_dir) / "current_roll.parquet"
    if 2023 in frames and 2025 in frames and cur_path.exists():
        cur = pl.read_parquet(cur_path, columns=["account_number"])
        n = (frames[2023].select("account_number").join(cur, on="account_number", how="semi")
             .join(frames[2025].select("account_number"), on="account_number", how="anti").height)
        out.append({"figure": "accounts in 2023 and the current roll, missing from 2025",
                    "reported": str(TAXVIZ_MISSING_2025), "measured": str(n),
                    "reproduced": n == TAXVIZ_MISSING_2025})
    medians = [(r["pair"], r["moved_p50_m"], r["max_m"]) for r in c1.iter_rows(named=True)]
    hit = [p for p, m, _ in medians if m is not None and round(m) == TAXVIZ_MEDIAN_SHIFT_M]
    out.append({"figure": f"median coordinate shift {TAXVIZ_MEDIAN_SHIFT_M} m (moved accounts), up to "
                f"{TAXVIZ_MAX_SHIFT_M} m", "reported": f"{TAXVIZ_MEDIAN_SHIFT_M} m / {TAXVIZ_MAX_SHIFT_M} m",
                "measured": "; ".join(f"{p}: {m} m / {x} m" for p, m, x in medians),
                "reproduced": bool(hit)})
    df = pl.DataFrame(out)
    for r in out:
        if not r["reproduced"]:
            rep.notes.append(f"tax-viz figure not reproduced: {r['figure']} (reported {r['reported']}).")
    return df


# ---------------------------------------------------------------- run

def run(raw_dir=DEFAULT_RAW, out_dir=DEFAULT_OUT, known=None):
    raw_dir, out_dir = Path(raw_dir), Path(out_dir)
    manifest = load_manifest(raw_dir)
    years = historical_years(manifest)
    frames, fields = load_years(raw_dir, years)
    log.info(json.dumps({"event": "loaded", "years": years, "rows": sum(f.height for f in frames.values())}))
    self_test_manifest(raw_dir, manifest, frames)
    known_df = self_test_known(frames, **(known or {}))
    log.info(json.dumps({"event": "self_tests_passed", "checks": known_df.height}))

    turn = {(a, b): turnover(frames[a], frames[b]) for a, b in pairs(years)}
    rep = Report()
    rep.block("Self-tests (spec §5)")
    rep.table("S1", "Spec §2 rows 1–5, reproduced exactly", "the years the spec measured; the run stops on a "
              "mismatch, and each year's rows and sha256 already equal the manifest", known_df)
    for fn, args in ((block_a, (frames, fields)), (block_b, (frames, turn)), (block_c, (turn,)),
                     (block_d, (turn,)), (block_d_shared, (frames,)), (block_e, (frames, turn)),
                     (block_f, (frames,)), (block_g, (frames, turn))):
        fn(rep, *args)
        log.info(json.dumps({"event": "block_done", "block": fn.__name__}))
    rep.table("S2", "Figures reported by edmonton-tax-viz (checked, not enforced)",
              "2023, 2025 and the current roll; C1", taxviz_checks(rep, raw_dir, frames, rep.csvs["C1"]),
              section=0)
    stamps = sorted({manifest["slices"][str(y)]["publisher_last_modified"] for y in years})
    header = ("# Profile of the raw assessment panel (blocks A–G)\n\n"
              f"Spec: `docs/SPEC_panel_profile.md`. Source: `{raw_dir.name}/` ({len(years)} years, "
              f"{sum(f.height for f in frames.values()):,} rows; publisher stamp {' / '.join(stamps)}). "
              f"{', '.join(map(str, sorted(INCOMPLETE_YEARS)))} are incomplete (whole buildings missing) "
              "and are labelled where they appear. Every table reconciles (rule 2) or the run fails. "
              "No value change is tabulated by ring (rule 1); blocks H–K are the next stage.")
    rep.write(out_dir, header)
    log.info(json.dumps({"event": "wrote", "dir": str(out_dir), "tables": len(rep.csvs)}))
    return rep


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    try:
        run(args.raw_dir, args.out_dir)
    except (ProfileError, OSError, KeyError, ValueError) as exc:
        log.error(json.dumps({"event": "failed", "error": f"{type(exc).__name__}: {exc}"}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
