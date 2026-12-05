"""The guards of src/build_panel.py (docs/SPEC_panel_linker.md §5).

Every test builds synthetic rolls in tmp_path with the profile tests' helpers; none reads data/raw.
"""

import hashlib
import json
import sys
from pathlib import Path

import pytest

pl = pytest.importorskip("polars")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import build_panel as bp  # noqa: E402
from tests.test_profile_panel import D10, acct, write_panel  # noqa: E402


def build(tmp_path, years):
    raw = tmp_path / "raw"
    write_panel(raw, years)
    out = tmp_path / "out"
    bp.run(raw, out)
    return {n: pl.read_parquet(out / f"{n}.parquet") for n in ("panel", "accounts", "lineage", "renames")}


def account(res, panel_id):
    rows = res["accounts"].filter(pl.col("panel_id") == panel_id)
    assert rows.height == 1
    return rows.row(0, named=True)


def addr(n):
    """A distinct address and point per account, so only the test's own key can connect two."""
    return {"house_number": str(n), "lat": 53.5 + n * 10 * D10}


# --- rows and uniqueness -------------------------------------------------------

def test_panel_rows_equal_the_manifest_and_a_mismatch_stops_the_run(tmp_path):
    years = {2014: [acct("1", 2014), acct("2", 2014)], 2015: [acct("1", 2015)]}
    res = build(tmp_path, years)
    assert res["panel"].group_by("roll").len().sort("roll").rows() == [("2014", 2), ("2015", 1), ("current", 1)]
    raw = tmp_path / "raw"
    m = json.loads((raw / "manifest.json").read_text())
    frames, _, _ = bp.load_rolls(raw)
    m["slices"]["2015"]["rows"] = 2
    with pytest.raises(bp.LinkError, match="roll 2015"):
        bp.build_panel(frames, {}, m)


def test_two_accounts_of_one_panel_id_in_one_roll_stop_the_run(tmp_path):
    raw = tmp_path / "raw"
    write_panel(raw, {2014: [acct("1", 2014), acct("2", 2014)]})
    frames, m, _ = bp.load_rolls(raw)
    with pytest.raises(bp.LinkError, match="unique"):
        bp.build_panel(frames, {"2": "1"}, m)


# --- reconciliation -------------------------------------------------------------

def test_every_pair_reconciles(tmp_path):
    years = {2014: [acct("1", 2014), acct("2", 2014)],
             2015: [acct("1", 2015), acct("3", 2015), acct("4", 2015)]}
    raw = tmp_path / "raw"
    write_panel(raw, years)
    frames, _, _ = bp.load_rolls(raw)
    _, lineage, _, recon = bp.link(frames)
    r = recon.filter(pl.col("pair") == "2014-2015").row(0, named=True)
    assert (r["continuing"], r["vanished"], r["appeared"]) == (1, 1, 2)
    for r in recon.iter_rows(named=True):
        assert r["continuing"] + r["vanished"] == r["last_roll_rows"]
        assert r["continuing"] + r["appeared"] == r["this_roll_rows"]


# --- link keys ------------------------------------------------------------------

LEGAL = "Plan: 999 Block: 9 Lot: 9"


def test_a_one_to_one_legal_description_links_a_renumbering(tmp_path):
    years = {2014: [acct("1", 2014, legal_description=LEGAL, **addr(1))],
             2015: [acct("2", 2015, legal_description=LEGAL, **addr(2))]}
    res = build(tmp_path, years)
    a = account(res, "1")
    assert a["account_numbers"] == ["1", "2"] and a["link_method"] == "legal"
    assert a["linked_by_legal"] and a["linked_by_legal_roll"] == "2015"
    assert res["panel"].filter(pl.col("panel_id") == "1")["account_number"].to_list() == ["1", "2", "2"]
    lin = res["lineage"].filter(pl.col("pair") == "2014-2015").sort("side")
    assert lin.select("side", "account_number", "class", "linked").rows() == [
        ("appeared", "2", "one_to_one", True), ("vanished", "1", "one_to_one", True)]
    assert lin["keys"].to_list() == [["legal"], ["legal"]]


@pytest.mark.parametrize("extra", [
    # two appeared accounts share the description: a split, not a renumbering
    {2015: [acct("3", 2015, legal_description=LEGAL, **addr(3))]},
    # a continuing account also holds it in both rolls
    {2014: [acct("4", 2014, legal_description=LEGAL, **addr(4))],
     2015: [acct("4", 2015, legal_description=LEGAL, **addr(4))]},
])
def test_a_legal_description_shared_with_any_other_account_does_not_link(tmp_path, extra):
    years = {2014: [acct("1", 2014, legal_description=LEGAL, **addr(1))],
             2015: [acct("2", 2015, legal_description=LEGAL, **addr(2))]}
    for y, rows in extra.items():
        years[y] = years[y] + rows
    res = build(tmp_path, years)
    assert account(res, "1")["account_numbers"] == ["1"]
    assert account(res, "2")["link_method"] == "account"
    assert not res["lineage"]["linked"].any()


def test_a_split_whose_sibling_shares_the_address_does_not_link(tmp_path):
    # 1 is renumbered to 2 with the same description, but 3 appears at 1's address: a split.
    years = {2014: [acct("1", 2014, legal_description=LEGAL, **addr(1))],
             2015: [acct("2", 2015, legal_description=LEGAL, **addr(2)),
                    acct("3", 2015, legal_description="Plan: 999 Block: 9 Lot: 9A", **addr(1))]}
    res = build(tmp_path, years)
    assert account(res, "1")["account_numbers"] == ["1"]
    lin = res["lineage"].filter(pl.col("pair") == "2014-2015")
    assert not lin["linked"].any()
    assert lin.filter(pl.col("side") == "vanished")["class"].to_list() == ["one_to_many"]


def test_a_candidate_already_in_one_series_is_not_counted_as_refused():
    ids = bp._Ids({"1": {2014, 2016}, "2": {2015}})
    assert ids.link("1", "2") is True
    assert ids.link("2", "1") is None
    assert bp._Ids({"1": {2014}, "2": {2014}}).link("1", "2") is False


def test_address_or_position_alone_never_links(tmp_path):
    # Same address and the same point, different legal descriptions.
    years = {2014: [acct("1", 2014, house_number="7")], 2015: [acct("2", 2015, house_number="7")]}
    res = build(tmp_path, years)
    assert res["accounts"].height == 2
    lin = res["lineage"].filter((pl.col("pair") == "2014-2015") & (pl.col("side") == "vanished")).row(0, named=True)
    assert lin["class"] == "one_to_one" and not lin["linked"]
    assert lin["partners"] == ["2"] and lin["keys"] == ["address", "position_25m"]


def test_the_current_roll_joins_by_account_number_only(tmp_path):
    years = {2014: [acct("1", 2014, legal_description=LEGAL, **addr(1))]}
    raw = tmp_path / "raw"
    write_panel(raw, years)
    # Renumber the current roll's and dkk9-cj3x's only account.
    for f in ("current_roll.parquet", "property_info.parquet"):
        pl.read_parquet(raw / f).with_columns(account_number=pl.lit("2")).write_parquet(raw / f)
    m = json.loads((raw / "manifest.json").read_text())
    for k in ("current", "property_info"):
        m["slices"][k]["sha256"] = hashlib.sha256((raw / m["slices"][k]["file"]).read_bytes()).hexdigest()
    (raw / "manifest.json").write_text(json.dumps(m))
    out = tmp_path / "out"
    bp.run(raw, out)
    acc = pl.read_parquet(out / "accounts.parquet")
    assert sorted(acc["panel_id"]) == ["1", "2"]
    lin = pl.read_parquet(out / "lineage.parquet").filter(pl.col("side") == "appeared").row(0, named=True)
    assert lin["pair"] == "2014-current" and "legal" in lin["keys"] and not lin["linked"]


def test_a_link_whose_two_series_share_a_roll_is_refused(tmp_path):
    # 1 vanishes in 2015 and returns in 2016; 2 appears in 2015 with its description.
    years = {2014: [acct("1", 2014, legal_description=LEGAL, **addr(1))],
             2015: [acct("2", 2015, legal_description=LEGAL, **addr(2))],
             2016: [acct("1", 2016, **addr(1)), acct("2", 2016, legal_description=LEGAL, **addr(2))]}
    raw = tmp_path / "raw"
    write_panel(raw, years)
    frames, _, _ = bp.load_rolls(raw)
    ids, lineage, _, recon = bp.link(frames)
    r = recon.filter(pl.col("pair") == "2014-2015").row(0, named=True)
    assert (r["legal_candidates"], r["legal_links"], r["legal_refused_shared_roll"]) == (1, 0, 1)
    assert ids == {} and not lineage["linked"].any()


# --- lineage --------------------------------------------------------------------

def test_every_vanished_and_appeared_account_has_one_lineage_row(tmp_path):
    years = {2014: [acct("1", 2014, **addr(1)), acct("2", 2014, **addr(2)), acct("3", 2014, **addr(3))],
             2015: [acct("1", 2015, **addr(1)), acct("4", 2015, **addr(4)), acct("5", 2015, **addr(5))]}
    res = build(tmp_path, years)
    lin = res["lineage"].filter(pl.col("pair") == "2014-2015")
    assert sorted(lin.filter(pl.col("side") == "vanished")["account_number"]) == ["2", "3"]
    assert sorted(lin.filter(pl.col("side") == "appeared")["account_number"]) == ["4", "5"]
    assert set(lin["class"]) == {"no_successor", "no_predecessor"}


def test_a_duplicated_lineage_row_stops_the_run(tmp_path):
    years = {2014: [acct("1", 2014, **addr(1))], 2015: [acct("2", 2015, **addr(2))]}
    raw = tmp_path / "raw"
    write_panel(raw, years)
    frames, _, _ = bp.load_rolls(raw)
    van, app = frames["2014"], frames["2015"]
    empty = pl.DataFrame(schema={"v_acct": pl.String, "a_acct": pl.String})
    assert bp.lineage_rows("2014", "2015", van, app, empty).height == 2
    # An upstream join that fans out repeats an account.
    with pytest.raises(bp.LinkError, match="one row per account"):
        bp.lineage_rows("2014", "2015", pl.concat([van, van]), app, empty)


# --- fixed position -------------------------------------------------------------

@pytest.mark.parametrize("points,want", [
    ({2014: 1, 2015: 2, 2016: 3}, ("2015", 2)),
    ({2014: 1, 2016: 3}, ("2014", 1)),          # tie: the earlier roll
    ({2013: 1, 2016: 3}, ("2016", 3)),
    ({}, (None, None)),
])
def test_fixed_position_is_2015_else_nearest_earlier_on_a_tie(tmp_path, points, want):
    years = {y: [acct("1", y, lat=53.5 + points[y] * D10 if y in points else None,
                      lon=-113.5 if y in points else None)] for y in (2013, 2014, 2015, 2016)}
    res = build(tmp_path, years)
    a = account(res, "1")
    # The current roll copies 2016's point, but it ranks after every year.
    got_n = None if a["latitude"] is None else round((a["latitude"] - 53.5) / D10)
    assert (a["position_year"], got_n) == want
    assert a["unplaced"] is (want[0] is None)
    if want[0] is None:
        assert a["neighbourhood_fixed"] is None


def test_an_account_with_a_point_only_in_the_current_roll_takes_it():
    panel = pl.DataFrame({"panel_id": ["1", "1"], "rk": [2014, bp.CURRENT_RANK], "roll": ["2014", "current"],
                          "latitude": [None, 53.5], "longitude": [None, -113.5], "neighbourhood_name": ["A", "B"],
                          "accounts_at_coord": [None, 1], "units_in_plan": [None, None]})
    assert bp.fixed_position(panel).select("position_year", "neighbourhood_fixed").row(0) == ("current", "B")


# --- change flags ---------------------------------------------------------------

def test_null_to_value_is_not_a_change_and_no_flag_fires_after_2023(tmp_path):
    years = {2022: [acct("1", 2022, year_built=None, zoning=None, lot_size=None, **addr(1)),
                    acct("2", 2022, year_built="1950", **addr(2))],
             2023: [acct("1", 2023, year_built="1990", **addr(1)),
                    acct("2", 2023, year_built="2010", **addr(2))],
             2024: [acct("1", 2024, year_built="2020", zoning="RS", lot_size="900",
                         legal_description=LEGAL, lat=53.9, **{"house_number": "1"}),
                    acct("2", 2024, year_built="2010", **addr(2))]}
    res = build(tmp_path, years)
    one, two = account(res, "1"), account(res, "2")
    # 2022's null year built makes it a vacant candidate, so only the group moves.
    assert [f for f in bp.FLAGS if one[f]] == ["group_changed"]
    assert two["year_built_changed"] and two["year_built_changed_roll"] == "2023"
    assert not two["moved_25m"]


def test_lot_and_move_and_group_flags_fire_with_their_first_roll(tmp_path):
    years = {2014: [acct("1", 2014, lot_size="500", **addr(1))],
             2015: [acct("1", 2015, lot_size="520", **addr(1))],
             2016: [acct("1", 2016, lot_size="600", house_number="1", lat=53.5 + 10 * D10 + 30 / bp.pp.M_PER_DEG_LAT)],
             2017: [acct("1", 2017, lot_size="600", year_built=None, house_number="1",
                         lat=53.5 + 10 * D10 + 30 / bp.pp.M_PER_DEG_LAT)]}
    a = account(build(tmp_path, years), "1")
    assert (a["lot_changed_5pct"], a["lot_changed_5pct_roll"]) == (True, "2016")
    assert (a["moved_25m"], a["moved_25m_roll"]) == (True, "2016")
    assert (a["group_fixed"], a["group_changed"], a["group_changed_roll"]) == ("res_house_like", True, "2017")
    assert not a["year_built_changed"]


def test_a_gap_is_flagged_with_the_roll_it_returns_in(tmp_path):
    years = {2014: [acct("1", 2014)], 2015: [acct("2", 2015)], 2016: [acct("1", 2016), acct("2", 2016)]}
    a = account(build(tmp_path, years), "1")
    assert (a["gap"], a["gap_roll"], a["present_2012_2023"]) == (True, "2016", False)


# --- 2025's trailing .0 ---------------------------------------------------------

def test_2025_trailing_zero_is_stripped_before_any_comparison(tmp_path):
    years = {2023: [acct("1", 2023, suite="2", house_number="870", year_built="1990")],
             2025: [acct("1", 2025, suite="2.0", house_number="870.0", year_built="1990.0")]}
    res = build(tmp_path, years)
    p = res["panel"].filter(pl.col("roll") == "2025").row(0, named=True)
    assert (p["house"], p["suite"], p["year_built"]) == ("870", "2", 1990.0)
    assert p["roll_incomplete"]


# --- renames --------------------------------------------------------------------

def test_a_neighbourhood_rename_is_written(tmp_path):
    years = {2014: [acct(str(i), 2014, neighbourhood_name="OLD") for i in range(10)],
             2015: [acct(str(i), 2015, neighbourhood_name="NEW") for i in range(10)]}
    ren = build(tmp_path, years)["renames"]
    assert ren.filter(pl.col("pair") == "2014-2015").select("old_name", "new_name", "accounts_moved").rows() == [
        ("OLD", "NEW", 10)]
