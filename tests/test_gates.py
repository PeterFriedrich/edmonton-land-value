"""Guards for src/gates.py (docs/SPEC_gates.md §7), on a synthetic city."""

import json
import random

import polars as pl
import pytest

from src import events as ev
from src import gates as gt
from src import profile_panel as pp

LAT0, LON0 = 53.5, -113.5
SPACING = 250
HALF = 8000


def ll(x, y):
    return LAT0 + y / pp.M_PER_DEG_LAT, LON0 + x / pp.M_PER_DEG_LON


def geo_line(pts):
    return json.dumps({"type": "MultiLineString", "coordinates": [[[ll(x, y)[1], ll(x, y)[0]] for x, y in pts]]})


def geo_square(x0, y0, x1, y1):
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return json.dumps({"type": "MultiPolygon", "coordinates": [[[[ll(x, y)[1], ll(x, y)[0]] for x, y in ring]]]})


STATIONS = [("metro_line", "ME", -7500, 7500, "yes"), ("metro_line", "M1", -3000, 3000, "no"),
            ("metro_line", "M2", -3000, 1500, "no"), ("valley_line_se", "VE", 7500, 7500, "yes"),
            ("valley_line_se", "V1", 3000, -3000, "no"), ("valley_line_se", "V2", 4500, -3000, "no")]
AIRPORT = (-4500, -2500, -3500, -1500)  # its 1,600 m zone overlaps the Metro Line's comparison zone


# The Metro Line's core stations by name and the airport's edges, as placebo_stats takes them. The fixture's
# metres are offsets from (LON0, LAT0); the module's are absolute, so shift them.
_OX, _OY = LON0 * pp.M_PER_DEG_LON, LAT0 * pp.M_PER_DEG_LAT
_A = [(AIRPORT[0], AIRPORT[1]), (AIRPORT[2], AIRPORT[1]), (AIRPORT[2], AIRPORT[3]), (AIRPORT[0], AIRPORT[3])]
ZONE = ([(-3000 + _OX, 3000 + _OY), (-3000 + _OX, 1500 + _OY)],
        [(a[0] + _OX, a[1] + _OY, b[0] + _OX, b[1] + _OY) for a, b in zip(_A, _A[1:] + _A[:1])])


def nbhd(x, y):
    return f"N{(x + HALF) // 2000}_{(y + HALF) // 2000}"


@pytest.fixture(scope="module")
def city(tmp_path_factory):
    d = tmp_path_factory.mktemp("city")
    raw, proc = d / "raw", d / "processed"
    raw.mkdir()
    proc.mkdir()
    lat, lon = ll(50_000, 50_000)
    pl.DataFrame({"lrt_stop_description": ["Far Station"], "latitude": [str(lat)], "longitude": [str(lon)]}
                 ).write_parquet(raw / "lrt_stations.parquet")
    rows = []
    for line, name, x, y, edge in STATIONS:
        a, o = ll(x, y)
        rows.append({"line": line, "station": name, "fhxi_name": "", "latitude": str(a), "longitude": str(o),
                     "downtown_edge": edge, "source": "test", "read_on": "2026-12-08", "note": ""})
    pl.DataFrame(rows).write_csv(d / "stations.csv")
    pl.DataFrame({"the_geom": [geo_line([(-3000, 3000), (-3000, 1500)]), geo_line([(3000, -3000), (4500, -3000)])]}
                 ).write_parquet(raw / "lrt_tracks.parquet")
    names = sorted({nbhd(x, y) for x in range(-HALF, HALF + 1, SPACING) for y in range(-HALF, HALF + 1, SPACING)})
    mature = [n for n in names if int(n[1:].split("_")[0]) < 4]  # the west half
    pl.DataFrame({"neighbourh": [n.lower() for n in mature]}).write_parquet(raw / "mature_neighbourhoods.parquet")
    pl.DataFrame({"descriptiv": ["Blatchford Area", "Elsewhere"],
                  "the_geom": [geo_square(*AIRPORT), geo_square(0, 0, 100, 100)]}
                 ).write_parquet(raw / "neighbourhoods_2019.parquet")
    pl.DataFrame({"neighbourhood": names, "market_area": ["A" if n in mature else "B" for n in names],
                  "submarket": ["s"] * len(names)}).write_csv(d / "market_areas.csv")

    rng = random.Random(1)
    acc, panel = [], []
    i = 0
    for x in range(-HALF, HALF + 1, SPACING):
        for y in range(-HALF, HALF + 1, SPACING):
            i += 1
            pid = f"P{i:05d}"
            a, o = ll(x + rng.uniform(-50, 50), y + rng.uniform(-50, 50))
            acc.append({"panel_id": pid, "group_fixed": gt.GROUPS[i % 2], "first_roll": "2012",
                        "unplaced": False, "present_2012_2023": True, "gap": i % 17 == 0,
                        "linked_by_legal": False, "year_built_changed": False,
                        "latitude": a, "longitude": o, "neighbourhood_fixed": nbhd(x, y)})
            base = rng.uniform(200_000, 600_000)
            yb = float(rng.choice([1940, 1955, 1970, 1985, 2000]))
            for t in gt.ROLLS:
                panel.append({"panel_id": pid, "assessment_year": t, "year_built": yb,
                              "assessed_value": base * 1.02 ** (t - 2012) * rng.uniform(0.97, 1.03)})
    pl.DataFrame(acc).write_parquet(proc / "accounts.parquet")
    pl.DataFrame(panel).write_parquet(proc / "panel.parquet")
    return d


def _run(city, out, gates=gt.ALL_GATES, draws=30):
    return gt.run(city / "processed", city / "raw", city / "stations.csv", out, city / "market_areas.csv",
                  gates, draws)


@pytest.fixture(scope="module")
def sample(city):
    rolls = gt.study_rolls(ev.load_events())
    s, stations, _ = gt.load_sample(city / "processed", city / "raw", city / "stations.csv",
                                    gt.load_market_areas(city / "market_areas.csv"))
    return s, stations, rolls


# ---------------------------------------------------------------- timing

def test_rolls_from_events_equal_spec_section_3():
    r = gt.study_rolls(ev.load_events())
    assert r["metro_line"] == {"reference": 2016, "g2_reference": 2016, "judged": [2012, 2013, 2014, 2015],
                               "after_funding": []}
    assert r["valley_line_se"] == {"reference": 2016, "g2_reference": 2014, "judged": [2012, 2013],
                                   "after_funding": [2015, 2016]}
    assert r["airport"] == {"reference": 2014, "rolls": [2015, 2016]}


def test_a_study_event_whose_dates_span_two_rolls_stops_with_a_named_error():
    rows = [dict(r) for r in ev.load_events()]
    for r in rows:
        if r["event_id"] == gt.AIRPORT_EVENT:
            r["date_latest"] = r["date_latest"].replace(year=r["date_latest"].year + 2)
    with pytest.raises(gt.GateError, match=gt.AIRPORT_EVENT):
        gt.study_rolls(rows)


# ---------------------------------------------------------------- blinding

def _perturbed(city, tmp_path):
    s, _, _ = gt.load_sample(city / "processed", city / "raw", city / "stations.csv")
    treated = s.filter(pl.any_horizontal([pl.col(f"ring_{l}").is_in(gt.TREATED) for l in pp.LINES]))["panel_id"]
    p = pl.read_parquet(city / "processed" / "panel.parquet")
    hit = pl.col("panel_id").is_in(treated.implode()) & (pl.col("assessment_year") >= 2017)
    assert p.filter(hit).height > 0
    alt = tmp_path / "alt"
    (alt / "processed").mkdir(parents=True)
    p.with_columns(assessed_value=pl.when(hit).then(pl.col("assessed_value") * 3).otherwise("assessed_value")
                   ).write_parquet(alt / "processed" / "panel.parquet")
    (alt / "processed" / "accounts.parquet").write_bytes((city / "processed" / "accounts.parquet").read_bytes())
    for f in ("stations.csv", "market_areas.csv"):
        (alt / f).write_bytes((city / f).read_bytes())
    (alt / "raw").symlink_to(city / "raw")
    return alt


def test_treated_after_year_values_change_no_output_byte(city, tmp_path):
    _run(city, tmp_path / "a")
    _run(_perturbed(city, tmp_path), tmp_path / "b")
    files = sorted(p.name for p in (tmp_path / "a").iterdir())
    assert len(files) >= 8
    for f in files:
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes(), f


def test_blind_blanks_every_treated_value_after_the_reference(sample):
    s, _, rolls = sample
    b, n = gt.blind(s, rolls)
    treated = pl.any_horizontal([pl.col(f"ring_{l}").is_in(gt.TREATED) for l in pp.LINES])
    after = [f"v{y}" for y in gt.ROLLS if y > 2016]
    assert n > 0
    assert b.filter(treated).select(pl.sum_horizontal(pl.col(after).is_not_null())).sum().item() == 0
    assert b.filter(treated)["v2016"].null_count() == 0


# ---------------------------------------------------------------- estimator and weights

def _acc(ids, v2012, v2016, v2017, yband="a", ma="A"):
    return pl.DataFrame({"id": ids, "v2012": v2012, "v2016": v2016, "v2017": v2017, "yband": [yband] * len(ids),
                         "market_area": [ma] * len(ids), "submarket": ["s"] * len(ids)})


def test_estimator_equals_the_hand_worked_long_difference():
    ring = _acc(["r1", "r2"], [10.0, 10.0], [10.0, 10.0], [10.3, 10.1])
    comp = _acc(["c1", "c2", "c3"], [10.0, 10.0, 10.0], [10.0, 10.0, 10.0], [10.05, 10.15, None])
    b = gt.betas(ring, comp, [2017], 2016).row(0, named=True)
    assert b["beta"] == pytest.approx(0.2 - 0.1)
    assert (b["n_ring"], b["n_comparison"], b["n_unmatched"]) == (2, 2, 0)  # c3 has no 2017 value


def test_weights_match_the_ring_mix_and_drop_unmatched_cells_counted():
    ring = pl.concat([_acc(["r1"], [10.0], [10.0], [10.4], "old"), _acc(["r2", "r3", "r4"], [10.0] * 3,
                      [10.0] * 3, [10.0] * 3, "new"), _acc(["r5"], [10.0], [10.0], [11.0], "none_in_comp")])
    comp = pl.concat([_acc(["c1"], [10.0], [10.0], [10.2], "old"),
                      _acc([f"n{i}" for i in range(9)], [10.0] * 9, [10.0] * 9, [10.1] * 9, "new")])
    b = gt.betas(ring, comp, [2017], 2016).row(0, named=True)
    # Ring mix 1 old : 3 new, so the comparison is weighted 0.25 × 0.2 + 0.75 × 0.1, not its own 1 : 9.
    assert b["beta"] == pytest.approx((0.4 + 0 + 0 + 0) / 4 - (0.25 * 0.2 + 0.75 * 0.1))
    assert (b["n_ring"], b["n_unmatched"]) == (4, 1)


def test_a_comparison_account_in_another_market_area_never_enters():
    ring = _acc(["r1"], [10.0], [10.0], [10.3])
    comp = _acc(["c1"], [10.0], [10.0], [10.1])
    other = _acc(["c2"], [10.0], [10.0], [15.0], ma="B")
    one = gt.betas(ring, comp, [2017], 2016, gt.MA_CELLS)
    two = gt.betas(ring, pl.concat([comp, other]), [2017], 2016, gt.MA_CELLS)
    assert one.equals(two)


def test_g1_g2_g4_stop_with_a_named_error_without_the_market_area_table(city, tmp_path):
    for gate in gt.NEEDS_MARKET_AREAS:
        with pytest.raises(gt.MarketAreasMissing):
            gt.run(city / "processed", city / "raw", city / "stations.csv", tmp_path, tmp_path / "none.csv",
                   (gate,), 5)
    gt.run(city / "processed", city / "raw", city / "stations.csv", tmp_path, tmp_path / "none.csv",
           ("G3", "G5"), 5)


# ---------------------------------------------------------------- placebo

def test_pretend_stations_keep_their_distances_and_kind_and_repeat_by_seed(sample):
    s, stations, _ = sample
    event, every = stations
    real = pl.concat([event.select("x", "y"), every.select("x", "y")]).rows()
    for line in pp.LINES:
        kinds = gt.station_kinds(s, stations, line)
        d = gt.draw_stations(s, kinds, gt.line_span(stations, line), 40, 7)
        assert d.equals(gt.draw_stations(s, kinds, gt.line_span(stations, line), 40, 7))
        assert not d.equals(gt.draw_stations(s, kinds, gt.line_span(stations, line), 40, 8))
        for _, st in d.group_by("draw"):
            pts = st.select("x", "y").rows()
            # Spec §3.4 numbers, typed here so a change to the constant turns this red.
            assert all(((a - c) ** 2 + (b - e) ** 2) ** 0.5 > 1600
                       for a, b in pts for c, e in real)
            assert all(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 >= 800
                       for i, a in enumerate(pts) for b in pts[i + 1:])
            # Both fixture lines' core stations are 1,500 m apart: a set is never wider than its line.
            assert all(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 <= 1500.001
                       for i, a in enumerate(pts) for b in pts[i + 1:])
        pos = d.join(s.select("x", "y", "mature").unique(["x", "y"]), on=["x", "y"], how="left")
        assert pos["mature_right"].null_count() == 0
        assert (pos["mature"] == pos["mature_right"]).all()
    assert gt.station_kinds(s, stations, "metro_line")["mature"].all()
    assert not gt.station_kinds(s, stations, "valley_line_se")["mature"].any()


def test_pretend_stations_sit_only_on_accounts_with_a_market_area(sample):
    s, stations, _ = sample
    unmapped = pl.col("neighbourhood_fixed").str.ends_with("_0") | pl.col("neighbourhood_fixed").str.ends_with("_1")
    s2 = s.with_columns(market_area=pl.when(unmapped).then(None).otherwise(pl.col("market_area")))
    for line in pp.LINES:
        d = gt.draw_stations(s2, gt.station_kinds(s2, stations, line), gt.line_span(stations, line), 40, 7)
        pos = d.join(s2.select("x", "y", "market_area").unique(["x", "y"]), on=["x", "y"], how="left")
        assert pos.height == d.height and pos["market_area"].null_count() == 0


def test_a_mature_neighbourhood_row_without_a_name_stops_the_run(city, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    for f in (city / "raw").iterdir():
        (raw / f.name).write_bytes(f.read_bytes())
    m = pl.read_parquet(raw / "mature_neighbourhoods.parquet")
    pl.concat([m, pl.DataFrame({"neighbourh": [None]}, schema=m.schema)]).write_parquet(
        raw / "mature_neighbourhoods.parquet")
    with pytest.raises(gt.GateError, match="no name"):
        gt.load_sample(city / "processed", raw, city / "stations.csv")


# ---------------------------------------------------------------- G2 joint test

def test_g2_joint_test_fails_above_and_passes_below_the_placebo_p95(monkeypatch):
    rolls = {"metro_line": {"reference": 2016, "g2_reference": 2016, "judged": [2012, 2013], "after_funding": []},
             "valley_line_se": {"reference": 2016, "g2_reference": 2016, "judged": [2012], "after_funding": []}}
    placebo = pl.DataFrame([{"line": l, "group": g, "variant": v, "ring": r, "draw": d, "roll": t, "reference": 2016,
                             "beta": (d - 50) / 1000}
                            for l in pp.LINES for g in gt.GROUPS for v in ("all", "no_flag")
                            for r in ("0-800", "0-400", "400-800") for d in range(100) for t in range(2012, 2016)])
    # Placebo max |β| per draw is |d − 50| / 1000; its linear p95 is 0.04705 (position 94.05 of 100,
    # between 0.047 and 0.048). p90 is 0.045 and p99 0.04901, so both values below flip there.
    for real, want in ((0.0472, False), (0.0469, True)):
        empty = pl.DataFrame(schema={f"ring_{l}": pl.String for l in pp.LINES})
        monkeypatch.setattr(gt, "_real", lambda s, line, g, v: (empty, empty))
        monkeypatch.setattr(gt, "betas", lambda ring, comp, years, ref, cells=None: pl.DataFrame(
            {"roll": years, "reference": [ref] * len(years), "beta": [real] * len(years),
             "n_ring": [1] * len(years), "n_unmatched": [0] * len(years), "n_comparison": [1] * len(years)}))
        out = gt.g2(None, placebo, rolls).filter(pl.col("ring") == "joint")
        assert out.height == 6 and out["pass"].to_list() == [want] * 6
        assert out["band_high"].to_list() == pytest.approx([0.04705] * 6)


def _g2_fixed_betas(monkeypatch, beta_for_roll):
    empty = pl.DataFrame(schema={f"ring_{l}": pl.String for l in pp.LINES})
    monkeypatch.setattr(gt, "_real", lambda s, line, g, v: (empty, empty))
    monkeypatch.setattr(gt, "betas", lambda ring, comp, years, ref, cells=None: pl.DataFrame(
        {"roll": years, "reference": [ref] * len(years), "beta": [beta_for_roll(y) for y in years],
         "n_ring": [1] * len(years), "n_unmatched": [0] * len(years), "n_comparison": [1] * len(years)},
        schema_overrides={"beta": pl.Float64}))


def test_g2_fails_a_line_with_a_judged_year_it_could_not_estimate(monkeypatch):
    rolls = {"metro_line": {"reference": 2016, "g2_reference": 2016, "judged": [2012, 2013], "after_funding": []},
             "valley_line_se": {"reference": 2016, "g2_reference": 2016, "judged": [2012], "after_funding": []}}
    placebo = pl.DataFrame([{"line": l, "group": g, "variant": v, "ring": "0-800", "draw": d, "roll": t,
                             "reference": 2016, "beta": (d - 50) / 1000}
                            for l in pp.LINES for g in gt.GROUPS for v in ("all", "no_flag")
                            for d in range(100) for t in range(2012, 2016)])
    _g2_fixed_betas(monkeypatch, lambda y: None if y == 2013 else 0.0)  # well inside the band
    out = gt.g2(None, placebo, rolls).filter(pl.col("ring") == "joint")
    metro = out.filter(pl.col("line") == "metro_line")
    assert metro["pass"].to_list() == [False] * 2 and metro["judged_estimable"].to_list() == [1] * 2
    assert out.filter(pl.col("line") == "valley_line_se")["pass"].to_list() == [True] * 4


def test_g2_fails_without_crashing_when_no_placebo_draw_has_a_beta(monkeypatch):
    rolls = {l: {"reference": 2016, "g2_reference": 2016, "judged": [2012], "after_funding": []} for l in pp.LINES}
    placebo = pl.DataFrame([{"line": l, "group": g, "variant": v, "ring": "0-800", "draw": d, "roll": 2012,
                             "reference": 2016, "beta": None} for l in pp.LINES for g in gt.GROUPS for v in ("all", "no_flag")
                            for d in range(10)], schema_overrides={"beta": pl.Float64})
    _g2_fixed_betas(monkeypatch, lambda y: 0.0)
    out = gt.g2(None, placebo, rolls).filter(pl.col("ring") == "joint")
    assert out["pass"].to_list() == [False] * 6


def _shifted(s, cond, shift_from, size):
    """The sample with every ``cond`` account ``size`` higher in log value from roll ``shift_from`` on."""
    return s.with_columns([pl.when(cond & (y >= shift_from)).then(pl.col(f"v{y}") + size)
                           .otherwise(pl.col(f"v{y}")).alias(f"v{y}") for y in gt.ROLLS])


def _flat(s):
    return s.with_columns([pl.col("v2012").alias(f"v{y}") for y in gt.ROLLS])


def test_a_funding_effect_shows_in_the_after_funding_rolls_and_not_in_the_judged_years(sample):
    s, stations, rolls = sample
    treated = pl.col("ring_valley_line_se").is_in(gt.TREATED)
    s = _shifted(_flat(s), treated, 2015, 0.05)
    placebo = gt.placebo_stats(s, gt.draw_stations(s, gt.station_kinds(s, stations, "valley_line_se"), 1500, 5, 1),
                               "valley_line_se", rolls)
    metro = placebo.with_columns(line=pl.lit("metro_line"))
    out = gt.g2(s, pl.concat([placebo, metro]), rolls).filter(
        (pl.col("line") == "valley_line_se") & (pl.col("ring") == "0-800"))
    got = {(r["group"], r["variant"], r["roll"]): (r["beta"], r["judged"]) for r in out.iter_rows(named=True)}
    assert len(got) == 4 * len(gt.GROUPS) * 2
    for (_, _, roll), (beta, judged) in got.items():
        assert beta == pytest.approx(0.05 if roll in (2015, 2016) else 0.0, abs=1e-9)
        assert judged is (roll in (2012, 2013))


def test_g2_reads_only_placebo_rows_on_its_own_reference(monkeypatch):
    rolls = {l: {"reference": 2016, "g2_reference": 2014, "judged": [2012], "after_funding": []} for l in pp.LINES}
    placebo = pl.DataFrame([{"line": l, "group": g, "variant": v, "ring": "0-800", "draw": d, "roll": 2012,
                             "reference": ref, "beta": b}
                            for l in pp.LINES for g in gt.GROUPS for v in ("all", "no_flag") for d in range(10)
                            for ref, b in ((2014, 0.01), (2016, 0.9))])
    _g2_fixed_betas(monkeypatch, lambda y: 0.02)
    out = gt.g2(None, placebo, rolls).filter(pl.col("ring") == "joint")
    assert out["pass"].to_list() == [False] * 6 and out["band_high"].to_list() == pytest.approx([0.01] * 6)


def test_the_metro_line_is_compared_only_with_airport_side_accounts(sample):
    s, _, rolls = sample
    near = pl.col("d_airport") <= 1600
    metro = s.filter(pl.col("ring_metro_line") == "comparison")
    out = s.filter(pl.col("ring_metro_line") == "not_airport_side")
    assert metro.height > 0 and metro.select(near.fill_null(False).all()).item()
    assert out.height > 0 and not out.select(near.fill_null(False).any()).item()
    assert "not_airport_side" not in s["ring_valley_line_se"]
    # Accounts away from the airport move; no Metro Line estimate may follow them.
    t = _shifted(_flat(s), pl.col("ring_metro_line") == "not_airport_side", 2014, 1.0)
    for g in gt.GROUPS:
        gs, comp = gt._real(t, "metro_line", g, "all")
        b = gt.betas(gs.filter(pl.col("ring_metro_line").is_in(gt.TREATED)), comp, [2012, 2013], 2016, gt.MA_CELLS)
        assert b["beta"].to_list() == pytest.approx([0.0, 0.0])


def test_the_moved_zone_keeps_its_place_beside_the_stations():
    real, edges = [(0.0, 0.0), (0.0, 1000.0)], [(500.0, 0.0, 500.0, 1000.0)]
    assert gt.move_zone((real, edges), real)[0] == pytest.approx(edges[0])
    # The pretend pair points east instead of north: a zone to the real pair's right is now to the south.
    moved = gt.move_zone((real, edges), [(5000.0, 0.0), (6000.0, 0.0)])
    assert moved[0] == pytest.approx((5000.0, -500.0, 6000.0, -500.0))


def test_metro_placebo_sets_are_compared_only_inside_their_own_moved_zone(sample):
    s, _, rolls = sample
    pts = [(-5000 + _OX, 5000 + _OY), (-5000 + _OX, 3500 + _OY)]  # the real pair moved 2 km each way
    draws = pl.DataFrame([{"draw": 0, "x": x, "y": y} for x, y in pts])
    d = pl.min_horizontal([pp.dist_m(pl.col("x"), pl.col("y"), pl.lit(x), pl.lit(y)) for x, y in pts])
    box = (pl.col("x") - _OX).is_between(-6500 - 1600, -5500 + 1600) & (
        pl.col("y") - _OY).is_between(-500 - 1600, 500 + 1600)
    t = _shifted(_flat(s), (d > 1600) & ~box, 2014, 1.0)
    b = gt.placebo_stats(t, draws, "metro_line", rolls, ZONE).filter(pl.col("ring") == "0-800")["beta"].drop_nulls()
    assert b.len() > 0 and b.abs().max() < 1e-9


def test_metro_placebo_bands_hold_no_airport_effect_on_any_ring(sample):
    s, _, rolls = sample
    near = (pl.col("d_airport") <= 1600).fill_null(False)
    pts = [(-3000 + _OX, 0 + _OY), (-3000 + _OX, 1500 + _OY)]  # the first is inside the airport zone
    draws = pl.DataFrame([{"draw": 0, "x": x, "y": y} for x, y in pts])
    b = gt.placebo_stats(_shifted(_flat(s), near, 2014, 1.0), draws, "metro_line", rolls, ZONE)["beta"].drop_nulls()
    assert b.len() > 0 and b.abs().max() < 1e-9


def test_thin_cells_counts_ring_accounts_compared_with_few_points():
    def rows(ring, yband, n, points):
        return [{"status": "sample", "downtown": False, "group_fixed": "res_condo_unit", "yband": yband, "v2012": 10.0,
                 "x": float(i % points), "y": 0.0, **{f"ring_{l}": ring for l in pp.LINES}} for i in range(n)]
    s = pl.DataFrame(rows("0-400", "old", 3, 3) + rows("comparison", "old", 90, 9)
                     + rows("0-400", "new", 5, 5) + rows("comparison", "new", 10, 10) + rows("0-400", "none", 2, 2))
    out = gt.thin_cells(s, ("yband",)).filter(pl.col("group") == "res_condo_unit")
    assert out["ring_accounts"].to_list() == [10, 10]
    assert out["thin"].to_list() == [3, 3] and out["unmatched"].to_list() == [2, 2]


def test_no_metro_gate_or_placebo_draw_uses_condos_and_valley_line_se_keeps_them(city, tmp_path):
    tables = _run(city, tmp_path, draws=5)
    for name in ("g1_precision", "g2_before_years", "g3_granularity", "g5_composition"):
        got = tables[name].group_by("line").agg(pl.col("group").unique())
        groups = {r["line"]: set(r["group"]) - {"pooled"} for r in got.iter_rows(named=True)}
        assert groups == {"metro_line": {"res_house_like"}, "valley_line_se": set(gt.GROUPS)}, name
    assert set(tables["g4_airport"]["group"]) == {"res_house_like"}
    draws = pl.read_parquet(tmp_path / "placebo_draws.parquet").filter(pl.col("line") == "metro_line")
    assert set(draws["group"]) == {"res_house_like"}
    at = pl.read_parquet(tmp_path / "placebo_stations.parquet").filter(pl.col("line") == "metro_line")
    s, _, _ = gt.load_sample(city / "processed", city / "raw", city / "stations.csv")
    on = at.join(s.select("x", "y", "group_fixed"), on=["x", "y"], how="left")
    assert on.height == at.height and set(on["group_fixed"]) == {"res_house_like"}
    # Metro's pooled G3 row is its houses alone; the dropped condos stay counted.
    g3 = tables["g3_granularity"].filter((pl.col("line") == "metro_line") & (pl.col("variant") == "all"))
    assert g3["changes"].n_unique() == 1
    acc = tables["accounting"].filter(pl.col("line") == "metro_line")
    assert acc.filter(pl.col("group_fixed") == "res_condo_unit")["accounts"].sum() > 0


# ---------------------------------------------------------------- G4 airport

def test_g4_fails_on_an_airport_effect_that_only_shows_by_the_headline_rolls(sample):
    s, stations, rolls = sample
    draws = gt.draw_stations(s, gt.station_kinds(s, stations, "metro_line"), 1500.001, 20, 1)
    near = (pl.col("d_airport") <= 1600).fill_null(False)
    # The fixture's airport is beyond the Metro comparison zone's market area rows only if this is empty.
    assert gt._estimable(s).filter(near).height > 0
    for size, want in ((0.0, True), (0.2, False)):
        t = _shifted(_flat(s), near, 2018, size)
        out = gt.g4(t, gt.placebo_stats(t, draws, "metro_line", rolls, ZONE), rolls)
        early = out.filter(pl.col("window") == "2015-2016")
        late = out.filter(pl.col("window") == "headline")
        assert early.height == 2 * 2 and early["pass"].all()
        assert late.height == 2 and late["pass"].to_list() == [want] * late.height
        assert late["beta"].to_list() == pytest.approx([size] * late.height)
        assert set(late["reference"]) == {2016}


def test_g4_says_when_it_could_not_measure_rather_than_that_it_found_an_effect(sample):
    s, stations, rolls = sample
    draws = gt.draw_stations(s, gt.station_kinds(s, stations, "metro_line"), 1500.001, 20, 1)
    s = _flat(s)
    placebo = gt.placebo_stats(s, draws, "metro_line", rolls, ZONE)
    assert gt.g4(s, placebo, rolls)["estimable"].all()
    # The airport side in a market area of its own: no cell matches, so there is no estimate.
    apart = s.with_columns(market_area=pl.when(gt.AIRPORT_SIDE).then(pl.lit("Z")).otherwise(pl.col("market_area")))
    out = gt.g4(apart, placebo, rolls)
    assert out["beta"].null_count() == out.height
    assert not out["estimable"].any() and not out["pass"].any()
    none = placebo.with_columns(beta=pl.lit(None, dtype=pl.Float64))
    assert not gt.g4(s, none, rolls)["estimable"].any()


def test_g4_band_holds_no_airport_effect(sample):
    s, _, rolls = sample
    near = (pl.col("d_airport") <= 1600).fill_null(False)
    # Every set has a station inside the airport zone, the worst case for the band.
    at = s.filter(pl.col("d_airport") == 0).sort("id").select("x", "y").row(0)
    draws = pl.DataFrame([{"draw": d, "x": x, "y": y} for d in range(3) for x, y in (at, (at[0] + 1200, at[1]))])
    b = gt.placebo_stats(_shifted(_flat(s), near, 2015, 1.0), draws, "metro_line", rolls, ZONE).filter(
        pl.col("ring") == "0-1600")["beta"].drop_nulls()
    assert b.len() > 0 and b.abs().max() < 1e-9


def test_g4_leaves_out_airport_accounts_near_any_real_station(sample):
    s, stations, rolls = sample
    draws = gt.draw_stations(s, gt.station_kinds(s, stations, "metro_line"), 1500.001, 20, 1)
    airport = (pl.col("d_airport") <= 1600).fill_null(False)
    # Give half the airport side another line's station nearby, and move only that half.
    other = airport & (pl.col("x") < s.filter(airport)["x"].median())
    t = s.with_columns(d_real=pl.when(other).then(500.0).otherwise(pl.col("d_real")))
    t = _shifted(_flat(t), other, 2017, 1.0)
    out = gt.g4(t, gt.placebo_stats(t, draws, "metro_line", rolls, ZONE), rolls)
    assert out["beta"].null_count() == 0 and out["beta"].abs().max() < 1e-9


def test_g4_pretend_ring_leaves_out_accounts_near_real_stations(sample):
    s, stations, rolls = sample
    draws = gt.draw_stations(s, gt.station_kinds(s, stations, "metro_line"), 1500.001, 20, 1)
    # Accounts near a real station jump; a pretend 0-1,600 m ring that kept them would move.
    t = _shifted(_flat(s), pl.col("d_real") <= 1600, 2015, 1.0)
    b = gt.placebo_stats(t, draws, "metro_line", rolls, ZONE).filter(pl.col("ring") == "0-1600")["beta"]
    assert b.drop_nulls().len() > 0 and b.drop_nulls().abs().max() < 1e-9


# ---------------------------------------------------------------- geometry and reconciliation

def test_segment_distance_and_point_in_polygon():
    segs = pl.DataFrame({"x1": [0.0], "y1": [0.0], "x2": [100.0], "y2": [0.0]})
    pts = pl.DataFrame({"id": ["a", "b", "c", "d"], "x": [50.0, -30.0, 50.0, 50.0], "y": [40.0, 40.0, 500.0, 0.0]})
    assert gt.distance_to_segments(pts, segs, 80).to_list() == [pytest.approx(40), pytest.approx(50), None,
                                                                 pytest.approx(0)]
    sq = pl.DataFrame({"x1": [0.0, 10, 10, 0], "y1": [0.0, 0, 10, 10], "x2": [10.0, 10, 0, 0], "y2": [0.0, 10, 10, 0]})
    pts = pl.DataFrame({"id": ["in", "out"], "x": [5.0, 15.0], "y": [5.0, 5.0]})
    assert gt.inside(pts, sq).to_list() == [True, False]


def test_every_account_is_counted_once_per_line(sample):
    s, _, _ = sample
    t = gt.accounting(s)
    for line in pp.LINES:
        assert t.filter(pl.col("line") == line)["accounts"].sum() == s.height
    assert {"0-400", "400-800", "comparison", "beside_tracks"} <= set(t["category"])


# ---------------------------------------------------------------- gate thresholds (spec §4, §3.4, A-3)

def _placebo(betas_by_draw, line="metro_line", group="res_house_like", variant="all"):
    return pl.DataFrame([{"line": line, "group": group, "variant": variant, "ring": "0-800", "draw": d, "roll": t,
                          "beta": b} for d, b in enumerate(betas_by_draw) for t in gt.HEADLINE_ROLLS])


def test_g1_band_is_the_middle_95_percent_and_passes_within_3_points():
    # 1,001 draws from −0.05 to 0.05 by 0.0001: the linear 2.5th and 97.5th percentiles are ∓0.0475.
    out = gt.g1(_placebo([(d - 500) / 10_000 for d in range(1001)])).row(0, named=True)
    assert (out["draws"], out["band_low"], out["band_high"]) == (1001, pytest.approx(-0.0475),
                                                                 pytest.approx(0.0475))
    assert out["pass"] is False
    for b, want in ((0.03, True), (-0.03, True), (0.0301, False), (-0.0301, False)):
        assert gt.g1(_placebo([b] * 10))["pass"].to_list() == [want]


def _g3_city(spread):
    # One before-year pair; neighbourhood A changes by 2 ± spread, B by −2 ± spread.
    # Within-cell share = spread² / (spread² + 4): exactly 0.2 at spread 1.
    x = [2 - spread, 2 + spread, -2 - spread, -2 + spread]
    return pl.DataFrame({"status": ["sample"] * 4, "downtown": [False] * 4, "flagged": [False] * 4,
                         "group_fixed": ["res_house_like"] * 4, "neighbourhood_fixed": ["A", "A", "B", "B"],
                         "x": [0.0] * 4, "y": [0.0] * 4,
                         **{f"ring_{l}": ["0-400"] * 4 for l in pp.LINES}, "v2012": [0.0] * 4, "v2013": x})


def test_g3_merges_rings_only_below_a_20_percent_within_share():
    rolls = {l: {"reference": 2013} for l in pp.LINES}
    for spread, share, merge in ((1.0, 0.2, False), (0.9, 0.81 / 4.81, True)):
        out = gt.g3(_g3_city(spread), rolls).filter(pl.col("group") == "pooled")
        assert out["within_share"].to_list() == pytest.approx([share] * out.height)
        assert out["merge_rings"].to_list() == [merge] * out.height


def test_g3_block_similarity_is_one_for_shared_block_moves_and_low_for_account_noise():
    rng = random.Random(3)
    rolls = {l: {"reference": 2013} for l in pp.LINES}
    n, per = 200, 10  # 200 m blocks, accounts in each, all in one neighbourhood
    move = [rng.gauss(0, 1) for _ in range(n)]
    for shared, check in ((True, lambda v: v > 0.95), (False, lambda v: abs(v) < 0.1)):
        s = pl.DataFrame({"status": "sample", "downtown": False, "flagged": False, "group_fixed": "res_house_like",
                          "neighbourhood_fixed": "A", "x": 200.0 * b + 10 * k, "y": 10.0,
                          **{f"ring_{l}": "0-400" for l in pp.LINES}, "v2012": 0.0,
                          "v2013": move[b] if shared else rng.gauss(0, 1)} for b in range(n) for k in range(per))
        out = gt.g3(s, rolls).filter(pl.col("group") == "res_house_like")
        assert out.height and all(check(v) for v in out["block_similarity"])


def _within(rows):
    return pl.DataFrame(rows, schema=["neighbourhood_fixed", "px", "py", "x"], orient="row").with_columns(
        group_fixed=pl.lit("res_condo_unit"), pair=pl.lit("2012-2013"))


def test_block_similarity_never_passes_one_when_dense_blocks_move_most():
    dense = [("A", 200.0 * b + k, 1.0, 1.0 if b else -1.0) for b in (0, 1) for k in range(100)]
    lone = [("B", 200.0 * b, 1.0, 0.0) for b in range(5000)]
    assert gt.block_similarity(_within(dense + lone)) == pytest.approx(1.0)


def test_block_similarity_ignores_pairs_at_one_point():
    # Two buildings in one block, moving opposite ways: units agree within a building, not across.
    rows = [("A", 10.0 + 50 * b, 1.0, 1.0 if b else -1.0) for b in (0, 1) for _ in range(20)]
    assert gt.block_similarity(_within(rows)) == pytest.approx(-1.0)
    assert gt.block_similarity(_within(rows[:20])) is None  # one building: no pair at different points


def test_g5_passes_at_15_percent_flagged_and_fails_above():
    for n, flagged, want in ((20, 3, True), (25, 4, False)):
        s = pl.DataFrame({"status": ["sample"] * n, "downtown": [False] * n, "group_fixed": ["res_house_like"] * n,
                          "neighbourhood_fixed": ["A"] * n, "flagged": [i < flagged for i in range(n)],
                          **{f"ring_{l}": ["0-400"] * n for l in pp.LINES}})
        out = gt.g5(s).filter((pl.col("group") == "res_house_like") & (pl.col("ring") == "0-800"))
        assert out["pass"].to_list() == [want] * len(pp.LINES)


def test_settings_equal_the_spec(sample):
    # Settings with no pass/fail logic to test: A-3's tracks distance and spec §3.4's draw count.
    assert (gt.TRACKS_M, gt.PLACEBO_DRAWS) == (60, 1000)
    s, _, _ = sample
    want = ((pl.col("group_fixed") == "res_house_like") & (pl.col("d_tracks") <= 60)).fill_null(False)
    assert s.select((pl.col("beside_tracks") == want).all()).item()
    assert s["beside_tracks"].any()
