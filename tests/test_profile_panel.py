"""The guards and parsers in src/profile_panel.py (docs/SPEC_panel_profile.md §4, §5).

Every test builds synthetic years in tmp_path or in memory; none reads data/raw.
"""

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import profile_panel as pp  # noqa: E402

LOT = "Plan: 123 Block: 1 Lot: {}"
# About 10 m of latitude.
D10 = 10 / pp.M_PER_DEG_LAT


def acct(number, year, *, lat=53.5, lon=-113.5, **kw):
    """One raw row: every field is text or null, as the downloader stores it."""
    r = {f: None for f in pp.RAW_FIELDS}
    r.update(account_number=number, assessment_year=str(year), house_number="100",
             street_name="100 STREET NW", legal_description=LOT.format(number),
             latitude=None if lat is None else f"{lat:.7f}",
             longitude=None if lon is None else f"{lon:.7f}",
             neighbourhood_name="A", year_built="1990", zoning="RF1", lot_size="500",
             assessed_value="300000", mill_class_1="RESIDENTIAL", tax_class_pct_1="100")
    r.update(kw)
    r[":id"] = f"row-{number}-{year}"
    return r


def frame(rows):
    return pl.DataFrame(rows, schema={c: pl.String for c in pp.RAW_FIELDS + [":id"]})


def typed(rows):
    return pp.typed(frame(rows))


CURRENT_COLS = ["account_number", "suite", "house_number", "street_name", "neighbourhood_id", "neighbourhood",
                "ward", "assessed_value", "tax_class", "garage", "mill_class_1", "mill_class_2", "mill_class_3",
                "tax_class_pct_1", "tax_class_pct_2", "tax_class_pct_3", "latitude", "longitude",
                "point_location", ":id"]
INFO_COLS = ["account_number", "suite", "house_number", "street_name", "legal_description", "zoning", "lot_size",
             "total_gross_area", "year_built", "garage", "neighbourhood_id", "neighbourhood", "ward", "latitude",
             "longitude", "point_location", ":id"]
# fhxi-cnhe platforms: "A Station" has two, 20 m apart; "B Stop" one.
PLATFORMS = [("1", "A Station", 53.5 + 5 * D10, -113.5), ("2", "A Station", 53.5 + 3 * D10, -113.5),
             ("3", "B Stop", 53.65, -113.5)]


def platforms():
    return pl.DataFrame([{"lrt_stop_number": n, "lrt_stop_description": d, "latitude": f"{a:.7f}",
                          "longitude": f"{o:.7f}", "location": None, "geometry_point": None, ":id": n}
                         for n, d, a, o in PLATFORMS], schema={c: pl.String for c in
                        ["lrt_stop_number", "lrt_stop_description", "latitude", "longitude", "location",
                         "geometry_point", ":id"]})


def _slice(raw_dir, key, dataset, name, df, year=None):
    df.write_parquet(raw_dir / name)
    return {"dataset": dataset, "file": name, "rows": df.height, "year": year,
            "sha256": hashlib.sha256((raw_dir / name).read_bytes()).hexdigest(),
            "publisher_last_modified": "Mon, 12 Jan 2026 15:09:57 GMT"}


def write_panel(raw_dir, years):
    """Write assessments_<Y>.parquet, the three current-only files (the current roll and
    dkk9-cj3x copy the last year's accounts) and a manifest like the downloader's."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    slices = {str(y): _slice(raw_dir, str(y), "qi6a-xuwt", f"assessments_{y}.parquet", frame(rows), y)
              for y, rows in years.items()}
    last = frame(years[max(years)]).rename({"neighbourhood_name": "neighbourhood"})
    fill = lambda cols: last.with_columns(*[pl.lit(None, dtype=pl.String).alias(c)
                                            for c in cols if c not in last.columns]).select(cols)
    slices["current"] = _slice(raw_dir, "current", "q7d6-ambg", "current_roll.parquet", fill(CURRENT_COLS))
    slices["property_info"] = _slice(raw_dir, "property_info", "dkk9-cj3x", "property_info.parquet",
                                     fill(INFO_COLS))
    slices["lrt_stations"] = _slice(raw_dir, "lrt_stations", "fhxi-cnhe", "lrt_stations.parquet", platforms())
    (raw_dir / "manifest.json").write_text(json.dumps({"slices": slices}))
    return slices


STATIONS_HEAD = "line,station,fhxi_name,latitude,longitude,downtown_edge,source,read_on,note\n"


def write_stations(path, rows=None):
    """A hand-kept stations CSV: by default one fhxi-cnhe station and one typed edge per line."""
    rows = rows or ["metro_line,A,A Station,,,no,test,2026-12-05,",
                    f"metro_line,Edge,,{53.5 + 60 * D10:.7f},-113.5,yes,test,2026-12-05,",
                    "valley_line_se,B,B Stop,,,no,test,2026-12-05,",
                    "valley_line_se,Far,,53.9,-113.5,no,test,2026-12-05,"]
    path.write_text(STATIONS_HEAD + "\n".join(rows) + "\n")
    return path


# --- parsing -----------------------------------------------------------------

@pytest.mark.parametrize("legal,kind", [
    ("Plan: 123 Block: 4 Lot: 5", "lot"),
    ("Plan: 123 Lot: 5", "lot"),
    ("Plan: 123 Block: 4", "lot"),
    ("Plan: 0222ABC Unit: 12", "unit"),
    ("Plan: 1 Lot: 1 / Plan: 2 Lot: 2", "multi"),
    ("NE 29-51-25-4", "ats"),
    ("29-51-25-4", "ats"),
    ("SW 1-52-24-4 EXC PLAN 99", "ats"),
    ("Plan: 123", "plan_only"),
    (None, "none"),
    ("Descriptive: part of river lot 5", "other"),
])
def test_legal_kind_shapes(legal, kind):
    df = pl.DataFrame({"legal": [legal]}, schema={"legal": pl.String})
    assert df.select(k=pp.legal_kind(pl.col("legal")))["k"][0] == kind


def test_typed_normalises_house_number_suite_and_legal_whitespace():
    df = typed([acct("1", 2025, house_number="870.0", suite="68.0",
                     legal_description="Plan:  123   Block: 1 Lot: 2 "),
                acct("2", 2025, house_number="870", suite="68")])
    assert df["house"].to_list() == ["870", "870"]
    assert df["suite_norm"].to_list() == ["68", "68"]
    assert df["legal"][0] == "Plan: 123 Block: 1 Lot: 2"
    assert df["address"][0] == df["address"][1] == "870|100 STREET NW|68"


def test_unparseable_number_is_counted_not_silently_nulled():
    df = typed([acct("1", 2015, assessed_value="abc"), acct("2", 2015)])
    stats = {r["field"]: r for r in pp.field_stats(df, 2015)}
    assert stats["assessed_value"]["unparseable"] == 1
    assert stats["assessed_value"]["null"] == 0


def test_accounts_at_coord_counts_exact_text_coordinates():
    df = typed([acct("1", 2015), acct("2", 2015), acct("3", 2015, lat=53.6), acct("4", 2015, lat=None)])
    assert df["accounts_at_coord"].to_list() == [2, 2, 1, None]


def test_property_group_one_case_per_class():
    unit = "Plan: 0222 Unit: {}"
    rows = [
        acct("acc", 2015, legal_description=unit.format(1), assessed_value="20000", lat=53.51),
        acct("bare", 2015, legal_description=unit.format(2), lot_size="300", lat=53.52),
        acct("condo1", 2015, legal_description=unit.format(3), lat=53.53),
        acct("condo2", 2015, legal_description=unit.format(4), lat=53.53),
        acct("smalllot", 2015, legal_description=unit.format(5), lot_size="50", lat=53.54),
        acct("unclass", 2015, legal_description=None, lat=53.55),
        acct("other", 2015, legal_description="Descriptive: river lot", lat=53.56),
        acct("suite", 2015, suite="A", lat=53.57),
        acct("vacant", 2015, year_built=None, lat=53.58),
        acct("house", 2015, lat=53.59),
        acct("shop", 2015, mill_class_1="COMMERCIAL", lat=53.60),
        acct("nocls", 2015, mill_class_1=None, lat=53.61),
    ]
    got = dict(typed(rows).select("account_number", "group").iter_rows())
    # A bare-land candidate is not a group: it stays a condo unit, and F5 counts it.
    assert got == {"acc": "res_condo_accessory", "bare": "res_condo_unit",
                   "condo1": "res_condo_unit", "condo2": "res_condo_unit", "smalllot": "res_condo_unit",
                   "unclass": "res_unclassified", "other": "res_unclassified",
                   "suite": "res_lot_with_suite", "vacant": "res_vacant_candidate",
                   "house": "res_house_like", "shop": "COMMERCIAL", "nocls": "NO CLASS"}


@pytest.mark.parametrize("name,want", [
    ("102 SSTREET NW", ("102 STREET NW", True)),
    ("102 STSREET NW", ("102 STREET NW", True)),
    ("JASPER AVENEU NW", ("JASPER AVENEU NW", False)),  # two edits from AVENUE: left alone
    ("102 STREET NW", ("102 STREET NW", False)),
    ("STRET 1", ("STRET 1", False)),  # the first token is a name, never corrected
    ("ABBOTTSFIELD ROAD NW", ("ABBOTTSFIELD ROAD NW", False)),
])
def test_street_skeleton(name, want):
    assert pp.street_skeleton(name) == want


@pytest.mark.parametrize("a,b,want", [
    ("STREET", "STREET", False), ("STREAT", "STREET", True), ("STRET", "STREET", True),
    ("SSTREET", "STREET", True), ("STRETE", "STREET", False), ("ST", "STREET", False),
])
def test_edit1(a, b, want):
    assert pp._edit1(a, b) is want
    assert pp._edit1(b, a) is want


# --- rule 2: every table reconciles -------------------------------------------

def test_reconcile_raises_on_mismatch():
    pp.reconcile("ok", 3, 3)
    with pytest.raises(pp.ProfileError, match="rule 2"):
        pp.reconcile("bad", 3, 4)


def test_turnover_counts():
    prev = typed([acct(n, 2015) for n in ("1", "2", "3")])
    cur = typed([acct(n, 2016) for n in ("2", "3", "4", "5")])
    cont, van, app = pp.turnover(prev, cur)
    assert sorted(cont["account_number"]) == ["2", "3"]
    assert van["account_number"].to_list() == ["1"]
    assert sorted(app["account_number"]) == ["4", "5"]


def test_turnover_raises_on_a_repeated_account():
    prev = typed([acct("1", 2015)])
    cur = typed([acct("1", 2016), acct("1", 2016, lat=53.6)])
    with pytest.raises(pp.ProfileError):
        pp.turnover(prev, cur)


def test_change_flags_ignore_the_2025_float_format():
    prev = typed([acct("1", 2024, suite="68")])
    cur = typed([acct("1", 2025, house_number="100.0", year_built="1990.0", suite="68.0")])
    c = pp.change_flags(pp.turnover(prev, cur)[0])
    assert not c["chg_house"][0] and not c["chg_n_year_built"][0] and not c["chg_suite_norm"][0]
    assert c["shift_m"][0] == 0 and not c["moved"][0]


def test_change_flags_count_a_null_on_one_side_as_a_change():
    prev = typed([acct("1", 2015, zoning="RF1"), acct("2", 2015, lat=53.6)])
    cur = typed([acct("1", 2016, zoning=None), acct("2", 2016, lat=53.6 + 3 * D10)])
    c = pp.change_flags(pp.turnover(prev, cur)[0]).sort("account_number")
    assert c["chg_zoning"].to_list() == [True, False]
    assert c["moved"].to_list() == [False, True]
    assert c["shift_m"][1] == pytest.approx(30, abs=0.5)


# --- self-tests (spec §5) ------------------------------------------------------

def test_self_test_manifest_passes_then_catches_rows_and_sha(tmp_path):
    raw = tmp_path / "raw"
    slices = write_panel(raw, {2015: [acct("1", 2015), acct("2", 2015)]})
    manifest = {"slices": slices}
    frames, _ = pp.load_years(raw, [2015])
    pp.self_test_manifest(raw, manifest, frames)

    slices["2015"]["rows"] = 3
    with pytest.raises(pp.ProfileError, match="rows"):
        pp.self_test_manifest(raw, manifest, frames)

    slices["2015"]["rows"] = 2
    slices["2015"]["sha256"] = "0" * 64
    with pytest.raises(pp.ProfileError, match="sha256"):
        pp.self_test_manifest(raw, manifest, frames)

    slices["2015"]["sha256"] = hashlib.sha256((raw / "assessments_2015.parquet").read_bytes()).hexdigest()
    pp.self_test_manifest(raw, manifest, frames)
    slices["property_info"]["rows"] += 1
    with pytest.raises(pp.ProfileError, match="property_info: .* rows"):
        pp.self_test_manifest(raw, manifest, frames)
    del slices["property_info"]
    with pytest.raises(pp.ProfileError, match="no 'property_info' slice"):
        pp.self_test_manifest(raw, manifest, frames)


def _known_frames():
    return {2015: typed([acct("1", 2015, assessed_value="0"), acct("2", 2015, lat=None),
                         acct("3", 2015, house_number="10310", street_name="102 SSTREET NW", lat=53.6)])}


KNOWN = dict(rows={2015: 3}, unique_years=(2015,), zeros={2015: 1}, missing={2015: 1},
             address=("10310", ("102 STREET NW", "102 SSTREET NW"), {2015: 1}))


def test_self_test_known_reproduces():
    checks = pp.self_test_known(_known_frames(), **KNOWN)
    assert (checks["expected"] == checks["measured"]).all()


@pytest.mark.parametrize("key,value", [
    ("rows", {2015: 4}), ("zeros", {2015: 2}), ("missing", {2015: 0}),
    ("address", ("10310", ("102 STREET NW",), {2015: 1})),
])
def test_self_test_known_raises_on_a_changed_value(key, value):
    with pytest.raises(pp.ProfileError, match="spec §2 not reproduced"):
        pp.self_test_known(_known_frames(), **{**KNOWN, key: value})


def test_self_test_known_counts_the_2025_float_house_number():
    frames = {2025: typed([acct("1", 2025, house_number="10310.0", street_name="102 STREET NW")])}
    checks = pp.self_test_known(frames, rows={2025: 1}, unique_years=(), zeros={}, missing={},
                                address=("10310", ("102 STREET NW",), {2025: 1}))
    assert checks.filter(pl.col("fact").str.starts_with("accounts at"))["measured"].to_list() == ["1"]


def test_self_test_known_raises_on_repeated_accounts():
    frames = {2015: typed([acct("1", 2015, assessed_value="0"), acct("1", 2015, lat=None),
                           acct("3", 2015, house_number="10310", street_name="102 SSTREET NW")])}
    with pytest.raises(pp.ProfileError, match="unique"):
        pp.self_test_known(frames, **KNOWN)


# --- block D: successors and the position tolerance -----------------------------

def test_classify_every_class():
    van = ["v1", "v2", "v3", "v4", "v5", "v6", "v7"]
    app = ["a1", "a2", "a3", "a4", "a5", "a6", "a7", "a8"]
    edges = [("v1", "a1"),                          # one to one
             ("v2", "a2"), ("v2", "a3"),            # one to many
             ("v3", "a4"), ("v4", "a4"),            # many to one
             ("v5", "a5"), ("v6", "a5"), ("v6", "a6"), ("v5", "a7")]  # many to many
    cv, ca = pp.classify(van, app, edges)
    assert cv == {"v1": "one_to_one", "v2": "one_to_many", "v3": "many_to_one", "v4": "many_to_one",
                  "v5": "many_to_many", "v6": "many_to_many", "v7": "no_successor"}
    assert ca == {"a1": "one_to_one", "a2": "one_to_many", "a3": "one_to_many", "a4": "many_to_one",
                  "a5": "many_to_many", "a6": "many_to_many", "a7": "many_to_many",
                  "a8": "no_predecessor"}


def test_candidate_pairs_respect_the_radius_and_the_unshared_flag():
    base = 53.5
    van = typed([acct("v1", 2015, lat=base), acct("v2", 2015, lat=base + 50 * D10)])
    app = typed([acct("a1", 2016, lat=base + D10), acct("a2", 2016, lat=base + 65 * D10),
                 acct("a3", 2016, lat=base + D10)])
    c = pp.candidate_pairs(van, app).sort("v_acct", "a_acct")
    got = {(v, a): (round(d), u) for v, a, d, u in c.rows()}
    # a1 and a3 share a point, so neither pair is unshared; v2 is 150 m from a2.
    assert got == {("v1", "a1"): (10, False), ("v1", "a3"): (10, False)}


@pytest.mark.parametrize("axis", ["lat", "lon"])
def test_candidate_pairs_find_every_pair_across_cell_boundaries(axis):
    # 1.5 m steps from every 1 m offset across a 100 m cell, so some cross its edge.
    # Each pair sits 0.01° (over 600 m) from the next on the other axis.
    per_m = 1 / (pp.M_PER_DEG_LAT if axis == "lat" else pp.M_PER_DEG_LON)
    def at(i, step):
        off = (i + step) * per_m
        return ({"lat": 53.5 + off, "lon": -113.5 + i * 0.01} if axis == "lat"
                else {"lat": 53.5 + i * 0.01, "lon": -113.5 + off})
    van = typed([acct(f"v{i}", 2015, **at(i, 0)) for i in range(100)])
    app = typed([acct(f"a{i}", 2016, **at(i, 1.5)) for i in range(100)])
    c = pp.candidate_pairs(van, app)
    assert {(v[1:], a[1:]) for v, a in c.select("v_acct", "a_acct").rows()} == {
        (str(i), str(i)) for i in range(100)}


def _cands(rows):
    return pl.DataFrame(rows, schema={"v_acct": pl.String, "a_acct": pl.String, "d": pl.Float64,
                                      "unshared": pl.Boolean}, orient="row")


def test_mutual_nearest_keeps_only_mutual_pairs():
    c = _cands([("v1", "a1", 3, True), ("v2", "a1", 2, True), ("v2", "a2", 4, True)])
    assert pp.mutual_nearest(c, 25).rows() == [("v2", "a1")]


def test_tolerance_rows_score_true_wrong_and_unconfirmed():
    truth = [("v1", "a1"), ("v2", "a2")]
    cands = _cands([("v1", "a1", 3, True),    # true
                    ("v2", "a3", 4, True),    # wrong: v2's confirmed partner is a2
                    ("v4", "a4", 4, True),    # unconfirmed: neither key confirms it
                    ("v2", "a2", 30, True)])  # beaten by a3 at every radius
    points = {(s, k): 1 for s, k in [("v", "v1"), ("v", "v2"), ("v", "v4"),
                                     ("a", "a1"), ("a", "a2"), ("a", "a3"), ("a", "a4")]}
    rows = {r["radius_m"]: r for r in pp.tolerance_rows(cands, truth, "p", points, "all", "legal")}
    assert (rows[5]["true"], rows[5]["wrong"], rows[5]["unconfirmed"]) == (1, 1, 1)
    assert rows[5]["recall"] == 0.5 and rows[5]["truth_with_coords_both"] == 2
    assert all(r["true"] + r["wrong"] + r["unconfirmed"] == r["position_links"] for r in rows.values())


def test_tolerance_rows_unshared_view_drops_shared_points_from_both_sides():
    truth = [("v1", "a1"), ("v2", "a2")]
    cands = _cands([("v1", "a1", 3, True), ("v2", "a2", 3, False)])
    points = {("v", "v1"): 1, ("a", "a1"): 1, ("v", "v2"): 4, ("a", "a2"): 4}
    r5 = next(r for r in pp.tolerance_rows(cands, truth, "p", points, "unshared", "legal")
              if r["radius_m"] == 5)
    assert (r5["truth_links"], r5["position_links"], r5["true"], r5["recall"]) == (1, 1, 1, 1.0)


# --- block B gaps and the whole run ---------------------------------------------

def _panel():
    """Three sound years. 2001 skips 2022; 3001 is renumbered 3002 in 2022 with the
    same legal description and point; 4001/4002 are condo units on one point."""
    years = {}
    for y in (2021, 2022, 2023):
        rows = [acct(str(1000 + i), y, lat=53.5 + i * 10 * D10, house_number=str(100 + i))
                for i in range(1, 6)]
        rows += [acct("5001", y, lat=None, lon=None),
                 acct("6001", y, mill_class_1="COMMERCIAL", lat=53.7),
                 acct("4001", y, legal_description="Plan: 0222 Unit: 1", lat=53.65),
                 acct("4002", y, legal_description="Plan: 0222 Unit: 2", lat=53.65)]
        if y != 2022:
            rows.append(acct("2001", y, lat=53.68))
        rows.append(acct("3001" if y == 2021 else "3002", y, lat=53.66,
                         legal_description="Plan: 777 Block: 1 Lot: 1", house_number="300"))
        years[y] = rows
    return years


def test_block_b_reports_a_gap_outside_2024_25(tmp_path):
    frames = {y: typed(r) for y, r in _panel().items()}
    turn = {(a, b): pp.turnover(frames[a], frames[b]) for a, b in pp.pairs(sorted(frames))}
    rep = pp.Report()
    pp.block_b(rep, frames, turn)
    assert rep.csvs["B3"].rows() == [(2022, 2022, 1, 1)]
    assert any("outside 2024–2025" in n for n in rep.notes)


def test_block_b_gap_inside_2024_25_is_not_flagged():
    years = {y: [acct("1", y)] + ([acct("2", y, lat=53.6)] if y in (2023, 2026) else [])
             for y in (2023, 2024, 2025, 2026)}
    frames = {y: typed(r) for y, r in years.items()}
    turn = {(a, b): pp.turnover(frames[a], frames[b]) for a, b in pp.pairs(sorted(frames))}
    rep = pp.Report()
    pp.block_b(rep, frames, turn)
    assert rep.csvs["B3"].rows() == [(2024, 2025, 1, 1)]
    assert not rep.notes


def test_run_writes_the_report_on_a_synthetic_panel(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    years = _panel()
    write_panel(raw, years)
    known = dict(rows={y: len(r) for y, r in years.items()}, unique_years=(2021, 2022, 2023),
                 zeros={2021: 0}, missing={2021: 1, 2022: 1, 2023: 1},
                 address=("101", ("100 STREET NW",), {2021: 1}))
    rep = pp.run(raw, out, known=known, position_year=2022,
                 stations_path=write_stations(tmp_path / "stations.csv"))

    assert (out / "profile_report.md").exists()
    assert "2015 point" not in (out / "profile_report.md").read_text()
    assert {p.stem for p in out.glob("*.csv")} == set(rep.csvs)
    d1 = rep.csvs["D1"].filter((pl.col("pair") == "2021→2022") & (pl.col("view") == "legal_or_address"))
    assert d1.select("vanished", "appeared", "v_one_to_one", "v_no_successor").row(0) == (2, 1, 1, 1)
    d3 = rep.csvs["D3"].filter((pl.col("pair") == "2021→2022") & (pl.col("truth") == "legal")
                               & (pl.col("points") == "all") & (pl.col("radius_m") == 5))
    assert d3.select("truth_links", "true", "wrong").row(0) == (1, 1, 0)


def test_run_header_gives_every_publisher_stamp(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    years = _panel()
    slices = write_panel(raw, years)
    slices["2023"]["publisher_last_modified"] = "Tue, 13 Jan 2026 10:00:00 GMT"
    (raw / "manifest.json").write_text(json.dumps({"slices": slices}))
    known = dict(rows={y: len(r) for y, r in years.items()}, unique_years=(), zeros={}, missing={},
                 address=("101", ("100 STREET NW",), {2021: 1}))
    pp.run(raw, out, known=known, position_year=2022,
                 stations_path=write_stations(tmp_path / "stations.csv"))
    head = (out / "profile_report.md").read_text().split("\n\n")[1]
    assert "Mon, 12 Jan 2026 15:09:57 GMT" in head and "Tue, 13 Jan 2026 10:00:00 GMT" in head


def test_run_stops_on_a_known_fact_that_does_not_reproduce(tmp_path):
    raw = tmp_path / "raw"
    years = _panel()
    write_panel(raw, years)
    known = dict(rows={2021: len(years[2021]) + 1}, unique_years=(), zeros={}, missing={},
                 address=("101", ("100 STREET NW",), {}))
    with pytest.raises(pp.ProfileError):
        pp.run(raw, tmp_path / "out", known=known)
    assert not (tmp_path / "out").exists()


def test_main_exits_1_and_logs_json_on_a_bad_manifest(tmp_path, caplog):
    raw = tmp_path / "raw"
    slices = write_panel(raw, {2021: [acct("1", 2021)]})
    slices["2021"]["rows"] = 5
    (raw / "manifest.json").write_text(json.dumps({"slices": slices}))
    assert pp.main(["--raw-dir", str(raw), "--out-dir", str(tmp_path / "out")]) == 1
    assert any('"event": "failed"' in r.getMessage() for r in caplog.records)


# --- findings the report records ------------------------------------------------

def _turn(frames):
    return {(a, b): pp.turnover(frames[a], frames[b]) for a, b in pp.pairs(sorted(frames))}


@pytest.mark.parametrize("moved,flagged", [(1, False), (2, True)])
def test_c1_records_when_no_pair_reaches_the_recentroiding_share(moved, flagged):
    # Three accounts with coordinates; `moved` of them move 30 m (1/3, then 2/3).
    frames = {2015: typed([acct(str(i), 2015, lat=53.5 + i * 0.01) for i in range(3)]),
              2016: typed([acct(str(i), 2016, lat=53.5 + i * 0.01 + (3 * D10 if i < moved else 0))
                           for i in range(3)])}
    rep = pp.Report()
    pp.block_c(rep, _turn(frames))
    assert rep.csvs["C1"]["recentroiding"].to_list() == [flagged]
    notes = [n for n in rep.notes if n.startswith("C1:")]
    assert bool(notes) is not flagged
    if notes:
        assert "2015→2016 at 33.3%" in notes[0]


def test_c5_markdown_drops_only_the_nothing_changed_row():
    # Two of three accounts move 30 m, so "moved only" outnumbers "nothing changed".
    frames = {2015: typed([acct(str(i), 2015, lat=53.5 + i * 0.01) for i in range(3)]),
              2016: typed([acct(str(i), 2016, lat=53.5 + i * 0.01 + (3 * D10 if i < 2 else 0))
                           for i in range(3)])}
    rep = pp.Report()
    pp.block_c(rep, _turn(frames))
    md = next(t["md"] for _, ts in rep.sections for t in ts if t["tid"] == "C5")
    assert md["accounts"].to_list() == [2]
    assert md["moved_25m"].to_list() == [True]


@pytest.mark.parametrize("alone,flagged", [(1, True), (pp.BARELAND_FEW + 1, False)])
def test_f5_records_when_the_bareland_rule_finds_almost_nothing(alone, flagged):
    unit = "Plan: 0222 Unit: {}"
    rows = [acct(f"u{i}", 2015, legal_description=unit.format(i), lat=53.5 + i * 0.01)
            for i in range(alone)]
    rows += [acct(f"s{i}", 2015, legal_description=unit.format(100 + i), lat=53.4) for i in range(3)]
    rep = pp.Report()
    pp.block_f(rep, {2015: typed(rows)})
    assert rep.csvs["F5"]["own_coordinate_lot_200m2_plus"].to_list() == [alone]
    assert "res_bareland_condo" not in rep.csvs["F2"]["group"].to_list()
    assert any(n.startswith("F5:") for n in rep.notes) is flagged


# --- stage 2: stations, rings, the current roll, chains (spec blocks B, D, F, H–K) ----

def _stations_dir(tmp_path, rows=None):
    raw = tmp_path / "raw"
    raw.mkdir(exist_ok=True)
    platforms().write_parquet(raw / "lrt_stations.parquet")
    return raw, write_stations(tmp_path / "stations.csv", rows)


def test_load_stations_takes_the_platform_mean_and_typed_points(tmp_path):
    raw, path = _stations_dir(tmp_path)
    event, every = pp.load_stations(raw, path)
    a = event.filter(pl.col("station") == "A").row(0, named=True)
    assert a["key"] == "A Station" and a["origin"] == "fhxi-cnhe" and not a["downtown_edge"]
    assert a["lat"] == pytest.approx(53.5 + 4 * D10)
    edge = event.filter(pl.col("station") == "Edge").row(0, named=True)
    assert edge["origin"] == "hand-kept" and edge["downtown_edge"]
    assert sorted(every["key"]) == ["A Station", "B Stop", "Edge", "Far"]


@pytest.mark.parametrize("bad,match", [
    ("metro_line,A,Nowhere Station,,,no,test,2026-12-05,", "not a station in fhxi-cnhe"),
    ("metro_line,A,A Station,53.5,-113.5,no,test,2026-12-05,", "both an fhxi-cnhe name and a typed point"),
    ("metro_line,A,,53.5,,no,test,2026-12-05,", "no fhxi-cnhe name and no typed point"),
    ("metro_line,A,A Station,,,maybe,test,2026-12-05,", "downtown_edge not yes/no"),
    ("metro_line,A,A Station,,,no,,2026-12-05,", "no source"),
])
def test_load_stations_stops_on_a_bad_row(tmp_path, bad, match):
    raw, path = _stations_dir(tmp_path, [bad, "valley_line_se,B,B Stop,,,no,test,2026-12-05,"])
    with pytest.raises(pp.ProfileError, match=match):
        pp.load_stations(raw, path)


def test_load_stations_stops_on_a_line_with_only_edge_stations_or_a_repeat(tmp_path):
    vl = "valley_line_se,B,B Stop,,,no,test,2026-12-05,"
    raw, path = _stations_dir(tmp_path, ["metro_line,A,A Station,,,yes,test,2026-12-05,", vl])
    with pytest.raises(pp.ProfileError, match="metro_line has no station outside the downtown edge"):
        pp.load_stations(raw, path)
    raw, path = _stations_dir(tmp_path, ["metro_line,A,A Station,,,no,test,2026-12-05,",
                                         "metro_line,A again,A Station,,,no,test,2026-12-05,", vl])
    with pytest.raises(pp.ProfileError, match="listed twice"):
        pp.load_stations(raw, path)


def test_exclusion_line_station_is_only_an_other_station(tmp_path):
    raw, path = _stations_dir(tmp_path)
    rows = path.read_text().splitlines()[1:] + ["valley_line_west,W,,53.6,-113.5,no,test,2026-12-05,"]
    event, every = pp.load_stations(raw, write_stations(path, rows))
    assert "W" in every["key"].to_list()
    # No ring of its own; for a study line, an account 1 km from it is near another station.
    w = event.filter(pl.col("key") == "W").row(0, named=True)
    assert w["line"] == "valley_line_west"
    ring = pl.DataFrame({"rx": [w["x"]], "ry": [w["y"] + 1000], "neighbourhood_name": ["A"]}).select(
        pp.ring_expr((event, every), "valley_line_se").cast(pl.String)).item()
    assert ring == "near_other_station"


@pytest.mark.parametrize("extra,match", [
    ("valley_line_east,W,,53.6,-113.5,no,test,2026-12-05,", "unknown line"),
    ("valley_line_west,A Station,,53.6,-113.5,no,test,2026-12-05,", "named like an fhxi-cnhe station"),
    ("valley_line_west,Far,,53.6,-113.5,no,test,2026-12-05,", "two typed points share a station name"),
])
def test_exclusion_line_rows_are_checked(tmp_path, extra, match):
    raw, path = _stations_dir(tmp_path)
    rows = path.read_text().splitlines()[1:] + [extra]
    with pytest.raises(pp.ProfileError, match=match):
        pp.load_stations(raw, write_stations(path, rows))


def test_committed_exclusion_lines_were_under_construction_by_2023():
    """docs/SPEC_event_study.md §5: a line's stations keep comparison accounts away only if it was
    open or under construction within 2012–2023 (Capital Line South counts from its early works)."""
    import csv
    from src import events as ev
    with open(pp.DEFAULT_STATIONS, encoding="utf8") as f:
        lines = {r["line"] for r in csv.DictReader(f)} - set(pp.LINES)
    assert lines == set(pp.EXCLUSION_LINES)
    starts = {}
    for r in ev.load_events():
        if r["kind"] == "construction_start":
            starts.setdefault(r["subject"], []).append(r["date_latest"])
    for line in lines:
        assert min(starts.get(line, [dt.date.max])) <= dt.date(2023, 12, 31), line


def _xy_stations(event, other=()):
    """Stations already in metres: event rows (line, key, x, y, edge); other rows (key, x, y)."""
    ev = pl.DataFrame(event, schema={"line": pl.String, "key": pl.String, "x": pl.Float64, "y": pl.Float64,
                                     "downtown_edge": pl.Boolean}, orient="row")
    ot = pl.DataFrame(list(other), schema={"key": pl.String, "x": pl.Float64, "y": pl.Float64}, orient="row")
    return ev, pl.concat([ev.select("key", "x", "y"), ot])


def _rings(stations, points, line="metro_line"):
    df = pl.DataFrame(points, schema={"rx": pl.Float64, "ry": pl.Float64, "neighbourhood_name": pl.String},
                      orient="row")
    return df.select(pp.ring_expr(stations, line).cast(pl.String))[f"ring_{line}"].to_list()


def test_ring_edges_are_inclusive_at_400_800_1600_and_5000():
    st = _xy_stations([("metro_line", "S", 0, 0, False)])
    pts = [(0, d, "A") for d in (0, 400, 400.5, 800, 800.5, 1600, 1600.5, 5000, 5000.5)]
    assert _rings(st, pts) == ["0-400", "0-400", "400-800", "400-800", "800-1600", "800-1600",
                               "comparison", "comparison", "beyond_5km"]


def test_ring_order_no_position_downtown_edge_then_distance():
    st = _xy_stations([("metro_line", "S", 0, 0, False), ("metro_line", "E", 0, -20000, True)])
    pts = [(None, 0, pp.DOWNTOWN),     # no point beats downtown
           (0, 0, pp.DOWNTOWN),        # downtown beats the 0-400 ring
           (0, -15000, "A"),           # nearer the edge station than the line's own: dropped
           (0, -10000, "A")]           # equally near both: not an edge-station account
    assert _rings(st, pts) == ["no_position", "downtown", "edge_station", "beyond_5km"]


def test_ring_near_other_station_uses_stations_off_this_line():
    # T is another line's event station, O a station in no event list.
    st = _xy_stations([("metro_line", "S", 0, 0, False), ("valley_line_se", "T", 3000, 0, False)],
                      other=[("O", 0, 4000)])
    pts = [(3000, 1000, "A"), (3000, 1601, "A"), (0, 3000, "A")]
    assert _rings(st, pts) == ["near_other_station", "comparison", "near_other_station"]
    # Valley Line SE's own station T is not "other" for its own line.
    assert _rings(st, [(3000, 1000, "A")], line="valley_line_se") == ["800-1600"]


def test_add_rings_uses_the_anchor_point_then_the_rows_own():
    st = _xy_stations([("metro_line", "S", 0, 0, False), ("valley_line_se", "T", 0, 100000, False)])
    # Account 4 was relabelled DOWNTOWN after the anchor year: the anchor year's neighbourhood decides.
    df = pl.DataFrame({"account_number": ["1", "2", "3", "4"], "x": [0.0, 0.0, None, 0.0],
                       "y": [3000.0, 3000.0, None, 100.0], "has_coords": [True, True, False, True],
                       "neighbourhood_name": ["A", "A", "A", pp.DOWNTOWN]})
    anchor = pl.DataFrame({"account_number": ["1", "4"], "x15": [0.0, 0.0], "y15": [100.0, 100.0],
                           "nbhd15": ["A", "A"]})
    out = pp.add_rings(df, st, anchor)
    assert out["ring_metro_line"].cast(pl.String).to_list() == ["0-400", "comparison", "no_position", "0-400"]
    assert out["pos_source"].to_list() == ["position_year", "own_year", "none", "position_year"]


def test_match_current_classes_only_against_accounts_not_in_the_current_roll():
    cur = typed([acct("1", 2026, house_number="101"),
                 acct("2", 2026, legal_description="Plan: 9 Lot: 9", house_number="108"),
                 acct("3", 2026, house_number="108"),
                 # Its legal description is account 1's, which is in the current roll: no match.
                 acct("4", 2026, legal_description=LOT.format("1"), house_number="404")])
    year = typed([acct("1", 2023, house_number="101"),
                  acct("9", 2023, legal_description="Plan: 9 Lot: 9", house_number="909"),
                  acct("8", 2023, house_number="108")])
    m, y_only = pp.match_current(cur, year)
    assert dict(m.select("account_number", "match").iter_rows()) == {
        "1": "account", "2": "legal", "3": "address", "4": "unmatched"}
    assert y_only == 2


def test_chain_present_follows_a_one_to_one_successor_and_needs_every_year():
    ids = {2021: ["a", "b", "c", "d", "e"], 2022: ["a", "b2", "d2"], 2023: ["a", "b2", "e"]}
    frames = {y: pl.DataFrame({"account_number": v}) for y, v in ids.items()}
    edges = pl.DataFrame({"v_acct": ["b", "d"], "a_acct": ["b2", "d2"]})
    assert pp.chain_present(ids[2021], frames, [2021, 2022, 2023], {(2021, 2022): edges}) == {"a", "b"}
    assert pp.chain_present(ids[2021], frames, [2021, 2022, 2023], {}) == {"a"}


def test_k1_link_counts_are_cumulative_so_a_position_view_cannot_lose_a_link():
    st = _xy_stations([("metro_line", "S", 0, 0, False), ("valley_line_se", "T", 0, 0, False)])
    frames = {y: typed(r) for y, r in _panel().items()}
    frames = {y: pp.add_rings(df, st, pp.anchor_points(frames, 2021)) for y, df in frames.items()}
    turn = _turn(frames)
    empty = pl.DataFrame(schema={"v_acct": pl.String, "a_acct": pl.String})
    pos = f"plus_position_{pp.WORKING_RADIUS_M}m"
    renumber = pl.DataFrame({"v_acct": ["3001"], "a_acct": ["3002"]})
    # The renumbering is one-to-one by legal description; say a position edge merged it into a bigger case.
    links = {(2021, 2022): {"one_to_one": {"legal": renumber, "legal_or_address": renumber, pos: empty}},
             (2022, 2023): {"one_to_one": {"legal": empty, "legal_or_address": empty, pos: empty}}}
    rep = pp.Report()
    pp.block_k(rep, frames, turn, links)
    k1 = rep.csvs["K1"].filter(pl.col("line") == "metro_line")
    got = {v: int(k1[f"present_by_{v}"].sum()) for v in ("account", "legal", "legal_or_address", pos)}
    # 9 residential 2021 accounts: 2001 misses 2022, 3001 is renumbered.
    assert got == {"account": 8, "legal": 9, "legal_or_address": 9, pos: 9}


def test_k1_rebuilt_needs_a_year_built_in_both_years():
    st = _xy_stations([("metro_line", "S", 0, 0, False), ("valley_line_se", "T", 0, 0, False)])
    years = _panel()
    for r in years[2021]:
        if r["account_number"] == "1001":
            r["year_built"] = None       # blank, then filled: not a rebuild
        if r["account_number"] == "1002":
            r["year_built"] = "1950"     # 1950, then 1990: a rebuild
    frames = {y: typed(r) for y, r in years.items()}
    frames = {y: pp.add_rings(df, st, pp.anchor_points(frames, 2021)) for y, df in frames.items()}
    empty = pl.DataFrame(schema={"v_acct": pl.String, "a_acct": pl.String})
    views = ("legal", "legal_or_address", f"plus_position_{pp.WORKING_RADIUS_M}m")
    links = {p: {"one_to_one": {v: empty for v in views}} for p in [(2021, 2022), (2022, 2023)]}
    rep = pp.Report()
    pp.block_k(rep, frames, _turn(frames), links, 2021)
    assert int(rep.csvs["K1"].filter(pl.col("line") == "metro_line")["rebuilt"].sum()) == 1


def test_load_current_counts_and_notes_duplicated_property_info_accounts(tmp_path):
    raw = tmp_path / "raw"
    years = _panel()
    write_panel(raw, years)
    info = pl.read_parquet(raw / "property_info.parquet")
    pl.concat([info, info.filter(pl.col("account_number") == "1001")]).write_parquet(raw / "property_info.parquet")
    frames = {y: typed(r) for y, r in years.items()}
    st = _xy_stations([("metro_line", "S", 0, 0, False), ("valley_line_se", "T", 0, 0, False)])
    cur, facts = pp.load_current(raw, frames, st, 2022)
    assert facts["info_duplicated_accounts"] == 1
    assert cur.filter(pl.col("account_number") == "1001")["legal"].to_list() == [None]
    rep = pp.Report()
    pp.block_h(rep, cur, facts, frames, 2022)
    assert any(n.startswith("H1: 1 accounts appear more than once") for n in rep.notes)
