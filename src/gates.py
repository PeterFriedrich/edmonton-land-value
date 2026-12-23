"""Feasibility gates for the LRT event studies (docs/SPEC_gates.md, T-6).

Reads the linked panel, the stations and events tables and the three gate
datasets in data/raw/, and writes per-gate CSVs, the placebo draws and
``gates_report.md`` to output/gates/. It computes no treated-ring estimate for
any roll after the reference roll: those values are blanked on load (§2).

G1, G2 and G4 need T-1's neighbourhood -> market-area table. While it is
missing they stop with ``MarketAreasMissing``; G3 and G5 run without it.

Usage:
    .venv/bin/python -m src.gates --gates G3 G5
    .venv/bin/python -m src.gates                  # all five, once data/market_areas.csv exists
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import polars as pl

from src import events as ev
from src import profile_panel as pp

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROCESSED = ROOT / "data" / "processed"
DEFAULT_RAW = ROOT / "data" / "raw"
DEFAULT_OUT = ROOT / "output" / "gates"
DEFAULT_MARKET_AREAS = ROOT / "data" / "market_areas.csv"
MARKET_AREA_COLUMNS = ["neighbourhood", "market_area", "submarket"]

GROUPS = ("res_house_like", "res_condo_unit")
# The Metro Line is judged and estimated on houses only: over half its treated condos would be compared
# with fewer than THIN_POINTS points (docs/DECISIONS.md 2026-12-23). They stay in the accounting.
LINE_GROUPS = {"metro_line": ("res_house_like",), "valley_line_se": GROUPS}
ROLLS = list(range(2012, pp.LAST_SOUND_YEAR + 1))
ALL_GATES = ("G1", "G2", "G3", "G4", "G5")
NEEDS_MARKET_AREAS = ("G1", "G2", "G4")
TREATED = ("0-400", "400-800")

# Timing comes from data/events.csv (spec §3); only the event ids are typed here.
STUDY_EVENT = {"metro_line": "metro_open_restricted", "valley_line_se": "vlse_groundbreaking"}
# G2 is measured against the last roll before this event and judges the rolls before that one. For
# Valley Line SE that is 2014: 2015 and 2016 are after funding was complete, so an effect of the
# funding would sit in a 2016 reference and show up, reversed, in the judged years.
G2_CUTOFF_EVENT = {"metro_line": "metro_open_restricted", "valley_line_se": "vlse_alberta_commitment"}
AIRPORT_EVENT = "airport_closes"
AIRPORT_ROLLS = 2  # G4 reads the first two rolls after the closure (spec §7)
HEADLINE_ROLLS = (2022, 2023)
AIRPORT_NAMES = ("Blatchford Area",)  # xu6q-xcmj `descriptiv`; the 2019 set has no other airport polygon

YEAR_BREAKS = [1946, 1961, 1976, 1991]
YEAR_LABELS = ["<1946", "1946-1960", "1961-1975", "1976-1990", "1991+"]
VALUE_BANDS = 5
TRACKS_M = 60                  # docs/ASSUMPTIONS.md A-3
TRACKS_REPORTED_M = (40, 80)
G1_MAX = 0.03                  # log points; ±3 percentage points
BAND = (0.025, 0.975)
G2_QUANTILE = 0.95
G3_MIN_SHARE = 0.20
G3_BLOCK_M = 200
G3_CLIP = (0.01, 0.99)
G5_MAX_FLAGGED = 0.15
PLACEBO_DRAWS = 1000
PLACEBO_SEED = 20261208
PLACEBO_MIN_FROM_REAL_M = 1600
PLACEBO_MIN_APART_M = 800
MAX_TRIES = 10_000
GRID_M = 250
THIN_POINTS = 10  # a weight cell with fewer comparison points is reported as thin
NOT_AIRPORT_SIDE = "not_airport_side"  # ring_metro_line: would be comparison, but away from the airport
AIRPORT_SIDE = (pl.col("d_airport") <= pp.SPILLOVER_M).fill_null(False)


class GateError(RuntimeError):
    pass


class MarketAreasMissing(GateError):
    """G1, G2 and G4 need T-1's table; there is no fallback comparison group."""


# ---------------------------------------------------------------- timing

def study_rolls(rows):
    """Per line: reference roll, G2's own reference, judged and after-funding years. And G4's rolls."""
    by_id = {r["event_id"]: ev.rolls(r)["first_affected_roll"] for r in rows}
    for e in {*STUDY_EVENT.values(), *G2_CUTOFF_EVENT.values(), AIRPORT_EVENT}:
        if by_id.get(e) is None:
            raise GateError(f"data/events.csv: {e} is missing or its date range spans two rolls")
    out = {}
    for line, event_id in STUDY_EVENT.items():
        ref = by_id[event_id] - 1
        cutoff = by_id[G2_CUTOFF_EVENT[line]]
        g2_ref = min(ref, cutoff - 1)
        out[line] = {"reference": ref, "g2_reference": g2_ref, "judged": [y for y in ROLLS if y < g2_ref],
                     "after_funding": [y for y in ROLLS if g2_ref < y <= ref]}
    first = by_id[AIRPORT_EVENT]
    out["airport"] = {"reference": first - 1, "rolls": list(range(first, first + AIRPORT_ROLLS))}
    return out


# ---------------------------------------------------------------- geometry

def _xy(lon, lat):
    return lon * pp.M_PER_DEG_LON, lat * pp.M_PER_DEG_LAT


def segments(geojson_texts):
    """Line segments (x1, y1, x2, y2) in metres from GeoJSON LineString/MultiLineString/Polygon text."""
    rows = []
    for text in geojson_texts:
        g = json.loads(text)
        parts = {"LineString": [g["coordinates"]], "MultiLineString": g["coordinates"],
                 "Polygon": g["coordinates"], "MultiPolygon": [r for p in g["coordinates"] for r in p]}
        if g["type"] not in parts:
            raise GateError(f"unsupported geometry {g['type']}")
        for line in parts[g["type"]]:
            pts = [_xy(lon, lat) for lon, lat, *_ in line]
            rows += [(*a, *b) for a, b in zip(pts, pts[1:]) if a != b]
    return pl.DataFrame(rows, schema=["x1", "y1", "x2", "y2"], orient="row")


def distance_to_segments(points, segs, max_m):
    """Per ``id``: distance in metres to the nearest segment, null when beyond ``max_m``."""
    cells = []
    for x1, y1, x2, y2 in segs.iter_rows():
        for ix in range(int((min(x1, x2) - max_m) // GRID_M), int((max(x1, x2) + max_m) // GRID_M) + 1):
            for iy in range(int((min(y1, y2) - max_m) // GRID_M), int((max(y1, y2) + max_m) // GRID_M) + 1):
                cells.append((ix, iy, x1, y1, x2, y2))
    grid = pl.DataFrame(cells, schema=["ix", "iy", "x1", "y1", "x2", "y2"], orient="row")
    dx, dy = pl.col("x2") - pl.col("x1"), pl.col("y2") - pl.col("y1")
    t = (((pl.col("x") - pl.col("x1")) * dx + (pl.col("y") - pl.col("y1")) * dy)
         / (dx * dx + dy * dy)).clip(0, 1)
    near = (points.select("id", "x", "y")
            .with_columns(ix=(pl.col("x") // GRID_M).cast(pl.Int64), iy=(pl.col("y") // GRID_M).cast(pl.Int64))
            .join(grid, on=["ix", "iy"])
            .with_columns(d=pp.dist_m(pl.col("x"), pl.col("y"), pl.col("x1") + t * dx, pl.col("y1") + t * dy))
            .group_by("id").agg(pl.col("d").min()).filter(pl.col("d") <= max_m))
    return points.select("id").join(near, on="id", how="left", maintain_order="left")["d"]


def inside(points, segs):
    """Per point: inside the polygon whose edges are ``segs`` (ray casting, even-odd)."""
    x, y = pl.col("x"), pl.col("y")
    cross = (((pl.col("y1") > y) != (pl.col("y2") > y))
             & (x < (pl.col("x2") - pl.col("x1")) * (y - pl.col("y1")) / (pl.col("y2") - pl.col("y1")) + pl.col("x1")))
    hits = (points.select("id", "x", "y").join(segs, how="cross")
            .group_by("id").agg(cross.sum().alias("n")))
    return points.select("id").join(hits, on="id", how="left", maintain_order="left")["n"].fill_null(0) % 2 == 1


# ---------------------------------------------------------------- sample

def load_market_areas(path):
    if not Path(path).exists():
        raise MarketAreasMissing(f"{path} is missing: G1, G2 and G4 need T-1's neighbourhood -> "
                                 "market-area table (docs/SPEC_gates.md §6)")
    t = pl.read_csv(path, infer_schema_length=0)
    if t.columns != MARKET_AREA_COLUMNS:
        raise GateError(f"{path}: columns {t.columns}, expected {MARKET_AREA_COLUMNS}")
    if t["neighbourhood"].is_duplicated().any():
        raise GateError(f"{path}: a neighbourhood is listed twice")
    return t.rename({"neighbourhood": "neighbourhood_fixed"})


def load_airport_edges(raw):
    nb = pl.read_parquet(Path(raw) / "neighbourhoods_2019.parquet")
    airport = nb.filter(pl.col("descriptiv").is_in(AIRPORT_NAMES))
    if airport.height != len(AIRPORT_NAMES):
        raise GateError(f"xu6q-xcmj: expected polygons {AIRPORT_NAMES}, found {airport['descriptiv'].to_list()}")
    return segments(airport["the_geom"])


def load_sample(processed, raw, stations_path, market_areas=None):
    """(base accounts with every column the gates read, stations, mature names, blanked count)."""
    stations = pp.load_stations(raw, stations_path)
    acc = pl.read_parquet(Path(processed) / "accounts.parquet").filter(pl.col("group_fixed").is_in(GROUPS))
    wide = (pl.scan_parquet(Path(processed) / "panel.parquet")
            .filter(pl.col("assessment_year").is_between(ROLLS[0], ROLLS[-1])
                    & pl.col("panel_id").is_in(acc["panel_id"].implode()))
            .select("panel_id", "assessment_year", "assessed_value", "year_built").collect())
    if wide.select("panel_id", "assessment_year").is_duplicated().any():
        raise GateError("panel.parquet has two rows for one panel_id and roll")
    yb = wide.filter(pl.col("assessment_year") == ROLLS[0]).select("panel_id", yb2012="year_built")
    values = (wide.with_columns(v=pl.when(pl.col("assessed_value") > 0).then(pl.col("assessed_value").log()))
              .pivot(on="assessment_year", index="panel_id", values="v", sort_columns=True)
              .rename({str(y): f"v{y}" for y in ROLLS}, strict=False))
    for y in ROLLS:
        if f"v{y}" not in values.columns:
            values = values.with_columns(pl.lit(None, dtype=pl.Float64).alias(f"v{y}"))

    names = pl.read_parquet(Path(raw) / "mature_neighbourhoods.parquet")["neighbourh"]
    if names.null_count():
        raise GateError(f"gnzw-67i5: {names.null_count()} mature neighbourhood rows have no name")
    mature = {n.upper() for n in names}
    tracks = segments(pl.read_parquet(Path(raw) / "lrt_tracks.parquet")["the_geom"])
    airport_edges = load_airport_edges(raw)

    x, y = _xy(pl.col("longitude"), pl.col("latitude"))
    s = (acc.sort("panel_id")
         .join(values, on="panel_id", how="left").join(yb, on="panel_id", how="left")
         .with_columns(id=pl.col("panel_id"), x=x, y=y, in_2012=pl.col("first_roll") == str(ROLLS[0]),
                       flagged=~pl.col("present_2012_2023") | pl.col("gap") | pl.col("linked_by_legal")
                       | pl.col("year_built_changed"),
                       mature=pl.col("neighbourhood_fixed").is_in(list(mature)),
                       downtown=(pl.col("neighbourhood_fixed") == pp.DOWNTOWN).fill_null(False),
                       yband=pl.col("yb2012").cut(YEAR_BREAKS, labels=YEAR_LABELS, left_closed=True)
                       .cast(pl.String).fill_null("unknown")))
    placed = s.filter(~pl.col("unplaced"))
    event, every = stations
    allpts = pl.concat([event.select("x", "y"), every.select("x", "y")])
    placed = placed.with_columns(
        d_tracks=distance_to_segments(placed, tracks, max(TRACKS_REPORTED_M + (TRACKS_M,))),
        d_real=pp._nearest(allpts, pl.col("x"), pl.col("y")),
        d_airport=pl.when(inside(placed, airport_edges)).then(0.0)
        .otherwise(distance_to_segments(placed, airport_edges, pp.SPILLOVER_M)),
        *[pp.ring_expr(stations, line, x=pl.col("x"), y=pl.col("y"), nbhd=pl.col("neighbourhood_fixed"))
          .cast(pl.String) for line in pp.LINES])
    # Nearly every treated Metro account is beside the former airport, so its comparison accounts are too:
    # both sides then share the closure (docs/DECISIONS.md 2026-12-23).
    placed = placed.with_columns(ring_metro_line=pl.when((pl.col("ring_metro_line") == "comparison") & ~AIRPORT_SIDE)
                                 .then(pl.lit(NOT_AIRPORT_SIDE)).otherwise(pl.col("ring_metro_line")))
    s = s.join(placed.select("id", "d_tracks", "d_real", "d_airport",
                             *[f"ring_{l}" for l in pp.LINES]), on="id", how="left")
    house = pl.col("group_fixed") == "res_house_like"
    s = s.with_columns(beside_tracks=(house & (pl.col("d_tracks") <= TRACKS_M)).fill_null(False),
                       **{f"beside_tracks_{m}m": (house & (pl.col("d_tracks") <= m)).fill_null(False)
                          for m in TRACKS_REPORTED_M})
    if market_areas is not None:
        s = s.join(market_areas, on="neighbourhood_fixed", how="left")
    s = s.with_columns(status=pl.when(~pl.col("in_2012")).then(pl.lit("not_in_2012"))
                       .when(pl.col("unplaced")).then(pl.lit("unplaced"))
                       .when(pl.col(f"v{ROLLS[0]}").is_null()).then(pl.lit("no_2012_value"))
                       .when(pl.col("beside_tracks")).then(pl.lit("beside_tracks"))
                       .otherwise(pl.lit("sample")))
    return s, stations, mature


def blind(s, rolls):
    """Blank treated-ring values after each line's reference roll (§2). Returns (frame, cells blanked)."""
    blanked = 0
    for line in pp.LINES:
        treated = pl.col(f"ring_{line}").is_in(TREATED).fill_null(False)
        after = [f"v{y}" for y in ROLLS if y > rolls[line]["reference"]]
        blanked += s.filter(treated).select(pl.sum_horizontal(pl.col(after).is_not_null())).sum().item()
        s = s.with_columns([pl.when(treated).then(None).otherwise(pl.col(c)).alias(c) for c in after])
    return s, blanked


def accounting(s):
    """Every base account once per line: an exclusion or its ring (§7 reconciliation)."""
    out = []
    for line in pp.LINES:
        cat = pl.when(pl.col("status") == "sample").then(pl.col(f"ring_{line}")).otherwise(pl.col("status"))
        t = s.group_by("group_fixed", cat.alias("category")).len("accounts").with_columns(line=pl.lit(line))
        pp.reconcile(f"accounting {line}", t["accounts"].sum(), s.height)
        out.append(t)
    return pl.concat(out).select("line", "group_fixed", "category", "accounts").sort(pl.all())


# ---------------------------------------------------------------- estimator

def value_band(ring, other):
    """Quintile band of 2012 log value, with edges from ``ring`` (§3.3)."""
    qs = [ring[f"v{ROLLS[0]}"].quantile(q / VALUE_BANDS, "linear") for q in range(1, VALUE_BANDS)]
    if any(q is None for q in qs):
        return pl.lit("none")
    return pl.col(f"v{ROLLS[0]}").cut(sorted(set(qs)), left_closed=True).cast(pl.String)


def betas(ring, comp, years, ref, cells=("yband",)):
    """β(t) = Σ_c n_ring,c (mean ring d_c − mean comparison d_c) / Σ_c n_ring,c over cells with both.

    Equal to the ring's mean log change against ``ref`` minus the comparison mean weighted by
    ring share ÷ comparison share (§3.2–3.3). Ring accounts in a cell with no comparison account
    are counted as ``n_unmatched``; an account missing in ``t`` or ``ref`` is in neither count.
    """
    band = value_band(ring, comp)
    keys = ["vband", *cells]
    d = [(pl.col(f"v{t}") - pl.col(f"v{ref}")).alias(f"d{t}") for t in years]
    agg = [x for t in years for x in (pl.col(f"d{t}").count().alias(f"n{t}"), pl.col(f"d{t}").mean().alias(f"m{t}"))]
    r = ring.with_columns(band.alias("vband"), *d).group_by(keys).agg(agg)
    c = comp.with_columns(band.alias("vband"), *d).group_by(keys).agg(agg)
    # Sorted so the Σ over cells runs in a fixed order: group_by's order is random, and the
    # float sum would otherwise differ in the last bits between identical runs.
    j = r.join(c, on=keys, how="left", suffix="_c").sort(keys)
    rows = []
    for t in years:
        ok = j.filter((pl.col(f"n{t}") > 0) & (pl.col(f"n{t}_c") > 0))
        n = ok[f"n{t}"].sum()
        beta = (ok[f"n{t}"] * (ok[f"m{t}"] - ok[f"m{t}_c"])).sum() / n if n else None
        rows.append({"roll": t, "reference": ref, "beta": beta, "n_ring": n,
                     "n_unmatched": j.filter(pl.col(f"n{t}_c").fill_null(0) == 0)[f"n{t}"].sum(),
                     "n_comparison": ok[f"n{t}_c"].sum()})
    return pl.DataFrame(rows, schema={"roll": pl.Int64, "reference": pl.Int64, "beta": pl.Float64,
                                      "n_ring": pl.Int64, "n_unmatched": pl.Int64, "n_comparison": pl.Int64})


MA_CELLS = ("market_area", "submarket", "yband")


def _estimable(s):
    return s.filter((pl.col("status") == "sample") & ~pl.col("downtown"))


def _with_ma(s):
    return s.filter(pl.col("market_area").is_not_null())


# ---------------------------------------------------------------- placebo

def station_kinds(s, stations, line):
    """Each core station of ``line`` with its kind: mature when at least half the sample accounts within 800 m are."""
    event, _ = stations
    core = event.filter((pl.col("line") == line) & ~pl.col("downtown_edge")).sort("station")
    pool = _estimable(s)
    rows = []
    for st in core.iter_rows(named=True):
        near = pool.filter(pp.dist_m(pl.col("x"), pl.col("y"), pl.lit(st["x"]), pl.lit(st["y"])) <= pp.RING_OUTER_M)
        if near.height == 0:
            raise GateError(f"{line} {st['station']}: no sample account within 800 m to set its kind")
        share = near["mature"].mean()
        rows.append({"station": st["station"], "mature_share": share, "mature": share >= 0.5})
    return pl.DataFrame(rows)


def line_span(stations, line):
    """Largest distance in metres between two core stations of ``line``."""
    pts = stations[0].filter((pl.col("line") == line) & ~pl.col("downtown_edge")).select("x", "y").rows()
    return max(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a in pts for b in pts)


def draw_stations(s, kinds, span, n_draws, seed):
    """``n_draws`` sets of pretend stations, one per real core station, of its kind (§3.4).

    A set is no wider than ``span``, the real line's: stations scattered over the city would average
    out local shocks that a real line's neighbouring stations share, and the band would be too narrow.
    """
    # Market-area accounts only: a pretend ring is estimated against its own market area.
    pool = _with_ma(_estimable(s)).filter(pl.col("d_real") > PLACEBO_MIN_FROM_REAL_M).sort("id")
    pools = {k: pool.filter(pl.col("mature") == k).select("x", "y") for k in (True, False)}
    need = kinds["mature"].to_list()
    for k in set(need):
        if not pools[k].height:
            raise GateError(f"no placebo pool for mature={k}")
    rng = random.Random(seed)
    rows = []
    for draw in range(n_draws):
        for tries in range(1, MAX_TRIES + 1):
            pts = [None] * len(need)
            # Random order, so no one station's kind always anchors the set.
            for i in rng.sample(range(len(need)), len(need)):
                near = pools[need[i]]
                placed = [p for p in pts if p]
                if placed:
                    ds = [pp.dist_m(pl.col("x"), pl.col("y"), pl.lit(a), pl.lit(b)) for a, b in placed]
                    near = near.filter(pl.all_horizontal(
                        [(d >= PLACEBO_MIN_APART_M) & (d <= span) for d in ds]))
                if not near.height:
                    break
                pts[i] = near.row(rng.randrange(near.height))
            if all(pts):
                break
        else:
            raise GateError(f"draw {draw}: no valid set of pretend stations in {MAX_TRIES} tries")
        rows += [{"draw": draw, "station": st, "mature": k, "x": p[0], "y": p[1], "tries": tries}
                 for st, k, p in zip(kinds["station"], need, pts)]
    return pl.DataFrame(rows)


def g2_years(r):
    """The rolls G2 reports: judged and after funding, each against ``g2_reference``."""
    return r["judged"] + r["after_funding"]


def core_points(stations, line):
    return (stations[0].filter((pl.col("line") == line) & ~pl.col("downtown_edge")).sort("station")
            .select("x", "y").rows())


def move_zone(zone, pts):
    """The airport's edges carried along with the stations: ``zone`` is (real station points, edges), and
    the result lies beside ``pts`` as the airport lies beside the real line."""
    real, edges = zone
    (ax, ay), (bx, by), (px, py), (qx, qy) = real[0], real[-1], pts[0], pts[-1]
    turn = math.atan2(qy - py, qx - px) - math.atan2(by - ay, bx - ax)
    cos, sin = math.cos(turn), math.sin(turn)
    mx, my, nx, ny = (ax + bx) / 2, (ay + by) / 2, (px + qx) / 2, (py + qy) / 2

    def move(x, y):
        return nx + (x - mx) * cos - (y - my) * sin, ny + (x - mx) * sin + (y - my) * cos
    return [(*move(x1, y1), *move(x2, y2)) for x1, y1, x2, y2 in edges]


def near_edges(edges, max_m):
    """Within ``max_m`` of any edge. With 1,600 m this holds the airport's whole inside too."""
    x, y, ds = pl.col("x"), pl.col("y"), []
    for x1, y1, x2, y2 in edges:
        dx, dy = x2 - x1, y2 - y1
        t = (((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)).clip(0, 1)
        ds.append(pp.dist_m(x, y, x1 + t * dx, y1 + t * dy))
    return pl.min_horizontal(ds) <= max_m


def placebo_stats(s, draws, line, rolls, zone=None, variants=("all", "no_flag")):
    """β per draw, group, variant, ring and roll around pretend stations (§3.4).

    The Metro Line needs ``zone`` (real station points, airport edges): its real comparison group is one
    airport-side area, so each pretend set is compared inside the same shape moved beside it. Real
    airport-side accounts are in no Metro draw: the real estimate cancels the closure, so its band must
    not hold it.
    """
    if (line == "metro_line") != (zone is not None):
        raise GateError(f"{line}: placebo draws need the airport zone for the Metro Line, and only for it")
    ref, g2_ref = rolls[line]["reference"], rolls[line]["g2_reference"]
    years = [y for y in ROLLS if y != ref]
    before = g2_years(rolls[line])
    base = _with_ma(_estimable(s))
    if zone:
        base = base.filter(~AIRPORT_SIDE)
    out = []
    for draw, st in draws.group_by("draw", maintain_order=True):
        dmin = pl.min_horizontal([pp.dist_m(pl.col("x"), pl.col("y"), pl.lit(a), pl.lit(b))
                                  for a, b in st.select("x", "y").rows()])
        dd = base.with_columns(dp=dmin).filter(pl.col("dp") <= pp.COMPARISON_MAX_M)
        dd = dd.with_columns(in_zone=near_edges(move_zone(zone, st.select("x", "y").rows()), pp.SPILLOVER_M)
                             if zone else pl.lit(True))
        for g in LINE_GROUPS[line]:
            for v in variants:
                gs = dd.filter((pl.col("group_fixed") == g) & ((v == "all") | ~pl.col("flagged")))
                comp = gs.filter((pl.col("dp") > pp.SPILLOVER_M) & (pl.col("d_real") > PLACEBO_MIN_FROM_REAL_M))
                specs = [("0-800", pl.col("dp") <= pp.RING_OUTER_M, years, ref),
                         ("0-400", pl.col("dp") <= pp.RING_INNER_M, before, g2_ref),
                         ("400-800", pl.col("dp").is_between(pp.RING_INNER_M, pp.RING_OUTER_M, "right"), before,
                          g2_ref)]
                if g2_ref != ref:
                    specs.append(("0-800", pl.col("dp") <= pp.RING_OUTER_M, before, g2_ref))
                if line == "metro_line":
                    # This ring can reach a real station's; those accounts carry LRT effects, not noise.
                    wide = (pl.col("dp") <= pp.SPILLOVER_M) & (pl.col("d_real") > PLACEBO_MIN_FROM_REAL_M)
                    specs += [("0-1600", wide, rolls["airport"]["rolls"], rolls["airport"]["reference"]),
                              ("0-1600", wide, list(HEADLINE_ROLLS), ref)]
                for ring_name, cond, ys, r in specs:
                    b = betas(gs.filter(cond), comp if ring_name == "0-1600" else comp.filter("in_zone"),
                              ys, r, MA_CELLS)
                    out.append(b.with_columns(draw=pl.lit(draw[0]), group=pl.lit(g), variant=pl.lit(v),
                                              ring=pl.lit(ring_name)))
    return pl.concat(out).with_columns(line=pl.lit(line)).select(
        "line", "draw", "group", "variant", "ring", "roll", "reference", "beta", "n_ring", "n_unmatched",
        "n_comparison")


# ---------------------------------------------------------------- gates

def _real(s, line, g, v):
    gs = _with_ma(_estimable(s)).filter((pl.col("group_fixed") == g) & ((v == "all") | ~pl.col("flagged")))
    return gs, gs.filter(pl.col(f"ring_{line}") == "comparison")


def _headline(placebo, ring):
    """Per draw: mean β of HEADLINE_ROLLS on ``ring``; a draw missing either roll is left out."""
    h = (placebo.filter((pl.col("ring") == ring) & pl.col("roll").is_in(HEADLINE_ROLLS))
         .group_by("line", "group", "variant", "draw").agg(pl.col("beta").mean(), n=pl.col("beta").count()))
    return h.filter(pl.col("n") == len(HEADLINE_ROLLS))


def g1(placebo):
    """Placebo band of the headline on the 0-800 m ring (§4)."""
    h = _headline(placebo, "0-800")
    rows = []
    for (line, g, v), t in h.sort("draw").group_by("line", "group", "variant", maintain_order=True):
        lo, hi = (t["beta"].quantile(q, "linear") for q in BAND)
        lo5, hi5 = (t.head(500)["beta"].quantile(q, "linear") for q in BAND)
        rows.append({"line": line, "group": g, "variant": v, "draws": t.height, "band_low": lo, "band_high": hi,
                     "band_low_first_500": lo5, "band_high_first_500": hi5,
                     "pass": lo >= -G1_MAX and hi <= G1_MAX})
    return pl.DataFrame(rows).sort("line", "group", "variant")


def g2(s, placebo, rolls):
    """One joint test per line and group: max |β| over judged before-years against placebo p95 (§4)."""
    rows = []
    for line in pp.LINES:
        ref, judged, before = rolls[line]["g2_reference"], rolls[line]["judged"], g2_years(rolls[line])
        for g in LINE_GROUPS[line]:
            for v in ("all", "no_flag"):
                gs, comp = _real(s, line, g, v)
                p = placebo.filter((pl.col("line") == line) & (pl.col("group") == g) & (pl.col("variant") == v)
                                   & (pl.col("reference") == ref))
                for ring_name, rings in (("0-800", TREATED), ("0-400", ("0-400",)), ("400-800", ("400-800",))):
                    real = betas(gs.filter(pl.col(f"ring_{line}").is_in(rings)), comp, before, ref, MA_CELLS)
                    pr = p.filter(pl.col("ring") == ring_name)
                    for row in real.iter_rows(named=True):
                        py = pr.filter(pl.col("roll") == row["roll"])["beta"]
                        rows.append({"line": line, "group": g, "variant": v, "ring": ring_name, **row,
                                     "judged": row["roll"] in judged,
                                     "band_low": py.quantile(BAND[0], "linear"),
                                     "band_high": py.quantile(BAND[1], "linear")})
                    if ring_name == "0-800":
                        jb = real.filter(pl.col("roll").is_in(judged))["beta"]
                        stat = jb.abs().max()
                        pstat = (pr.filter(pl.col("roll").is_in(judged)).group_by("draw")
                                 .agg(pl.col("beta").abs().max())["beta"])
                        p95 = pstat.quantile(G2_QUANTILE, "linear")
                        # A judged year with no β fails the joint test rather than dropping out of the max.
                        estimable = len(jb) - jb.null_count()
                        rows.append({"line": line, "group": g, "variant": v, "ring": "joint",
                                     "roll": None, "reference": ref, "beta": stat, "band_high": p95,
                                     "judged_estimable": estimable,
                                     "pass": (estimable == len(judged) and stat is not None and p95 is not None
                                              and stat <= p95)})
    return pl.DataFrame(rows, infer_schema_length=None).sort("line", "group", "variant", "ring", "roll",
                                                             nulls_last=True)


def block_similarity(within):
    """How alike (−1 to 1) two accounts at different points in one G3_BLOCK_M block are, in how far each
    one's log change ``x`` is from its neighbourhood × group × pair mean. ``x`` is clipped at G3_CLIP.

    Σ r_i r_j over those pairs ÷ Σ (r_i² + r_j²) / 2 over the same pairs. Units at one point are not
    paired: a condo building's units are reassessed together, which says nothing about location.
    """
    cell = ["neighbourhood_fixed", "group_fixed", "pair"]
    lo, hi = (within["x"].quantile(q, "linear") for q in G3_CLIP)
    t = within.with_columns(c=pl.col("x").clip(lo, hi), bx=pl.col("px") // G3_BLOCK_M, by=pl.col("py") // G3_BLOCK_M)
    t = t.with_columns(r=pl.col("c") - pl.col("c").mean().over(cell)).sort(*cell, "bx", "by", "px", "py", "r")
    p = (t.group_by(*cell, "bx", "by", "px", "py", maintain_order=True)
         .agg(n=pl.len().cast(pl.Float64), sm=pl.col("r").sum(), sq=(pl.col("r") ** 2).sum()))
    b = (p.group_by(*cell, "bx", "by", maintain_order=True)
         .agg(cross=pl.col("sm").sum() ** 2 - (pl.col("sm") ** 2).sum(),
              own=(pl.col("sq") * (pl.col("n").sum() - pl.col("n"))).sum()))
    return b["cross"].sum() / b["own"].sum() if b["own"].sum() > 0 else None


def g3(s, rolls):
    """Share of before-year log-change variance within neighbourhood × group × pair cells (§4).

    ``block_similarity`` is reported beside it: a high share with a low similarity is account-level
    movement, not location, and is no support for a distance gradient.
    """
    rows = []
    for line in pp.LINES:
        ref = rolls[line]["reference"]
        pairs = [(a, a + 1) for a in ROLLS if a + 1 <= ref]
        keep = pl.col(f"ring_{line}").is_in(pp.STUDY_RINGS) & pl.col("group_fixed").is_in(LINE_GROUPS[line])
        base = _estimable(s).filter(keep)
        long = pl.concat([base.select("group_fixed", "neighbourhood_fixed", "flagged", px="x", py="y",
                                      x=pl.col(f"v{b}") - pl.col(f"v{a}"), pair=pl.lit(f"{a}-{b}"))
                          for a, b in pairs]).drop_nulls("x")
        for v in ("all", "no_flag"):
            lv = long if v == "all" else long.filter(~pl.col("flagged"))
            for g in ("pooled", *LINE_GROUPS[line]):
                t = lv if g == "pooled" else lv.filter(pl.col("group_fixed") == g)
                within = t.with_columns(m=pl.col("x").mean().over("neighbourhood_fixed", "group_fixed", "pair"))
                ss_w = ((within["x"] - within["m"]) ** 2).sum()
                ss_t = ((t["x"] - t["x"].mean()) ** 2).sum()
                share = ss_w / ss_t if ss_t else None
                rows.append({"line": line, "group": g, "variant": v, "changes": t.height,
                             "cells": t.select("neighbourhood_fixed", "group_fixed", "pair").n_unique(),
                             "within_share": share, "block_similarity": block_similarity(within),
                             "merge_rings": share is not None and share < G3_MIN_SHARE})
    return pl.DataFrame(rows)


def g4(s, placebo, rolls):
    """Airport-side accounts against the Metro Line's accounts away from the airport (§4), which its own
    comparison group leaves out. Two windows: the closure's first rolls, and the headline rolls, which
    carry an effect the first rolls can barely show."""
    a, ref = rolls["airport"], rolls["metro_line"]["reference"]
    placebo = placebo.filter((pl.col("line") == "metro_line") & (pl.col("ring") == "0-1600"))
    head = _headline(placebo, "0-1600")
    rows = []
    for g in LINE_GROUPS["metro_line"]:
        for v in ("all", "no_flag"):
            gs, _ = _real(s, "metro_line", g, v)
            away = gs.filter(pl.col("ring_metro_line") == NOT_AIRPORT_SIDE)
            # Away from every line's stations, not only the Metro Line's: another line is not the airport.
            near = AIRPORT_SIDE & (pl.col("d_real") > PLACEBO_MIN_FROM_REAL_M)
            mine = (pl.col("group") == g) & (pl.col("variant") == v)

            def row(window, b, band):
                lo, hi = (band.quantile(q, "linear") for q in BAND)
                # Not estimable is no evidence of an airport effect, so it is told apart from a failure.
                known = b["beta"] is not None and lo is not None
                rows.append({"group": g, "variant": v, "window": window, **b, "band_low": lo, "band_high": hi,
                             "estimable": known, "pass": known and lo <= b["beta"] <= hi})

            p = placebo.filter(mine & (pl.col("reference") == a["reference"]))
            for b in betas(gs.filter(near), away, a["rolls"], a["reference"], MA_CELLS).iter_rows(named=True):
                row(f"{a['rolls'][0]}-{a['rolls'][-1]}", b, p.filter(pl.col("roll") == b["roll"])["beta"])
            h = betas(gs.filter(near), away, list(HEADLINE_ROLLS), ref, MA_CELLS)
            whole = h["beta"].null_count() == 0
            row("headline", {"roll": None, "reference": ref, "beta": h["beta"].mean() if whole else None,
                             **{c: h[c].min() for c in ("n_ring", "n_unmatched", "n_comparison")}},
                head.filter(mine)["beta"])
    return pl.DataFrame(rows, infer_schema_length=None)


def g5(s):
    """Share of flagged accounts in the treated rings (§4)."""
    rows = []
    for line in pp.LINES:
        for g in LINE_GROUPS[line]:
            base = _estimable(s).filter(pl.col("group_fixed") == g)
            for ring_name, rings in (("0-800", TREATED), ("0-400", ("0-400",)), ("400-800", ("400-800",))):
                t = base.filter(pl.col(f"ring_{line}").is_in(rings))
                share = t["flagged"].mean() if t.height else None
                rows.append({"line": line, "group": g, "ring": ring_name, "accounts": t.height,
                             "flagged": t["flagged"].sum(), "flagged_share": share,
                             "neighbourhoods": t["neighbourhood_fixed"].n_unique(),
                             "pass": share is not None and share <= G5_MAX_FLAGGED})
    return pl.DataFrame(rows)


def thin_cells(s, cells):
    """Per line and group, how many 0-800 m ring accounts are compared with fewer than THIN_POINTS
    distinct points: one building's reassessment could then move the estimate."""
    keys, rows = ["vband", *cells], []
    for line in pp.LINES:
        for g in GROUPS:
            t = _estimable(s).filter(pl.col("group_fixed") == g)
            ring, comp = t.filter(pl.col(f"ring_{line}").is_in(TREATED)), t.filter(pl.col(f"ring_{line}") == "comparison")
            band = value_band(ring, comp).alias("vband")
            c = comp.with_columns(band).group_by(keys).agg(points=pl.struct("x", "y").n_unique())
            j = ring.with_columns(band).join(c, on=keys, how="left")["points"]
            thin, none = (j < THIN_POINTS).sum(), j.null_count()
            rows.append({"line": line, "group": g, "ring_accounts": len(j), "thin": thin, "unmatched": none,
                         "thin_share": thin / len(j) if len(j) else None})
    return pl.DataFrame(rows)


def tracks_counts(s):
    rows = []
    for m in (*TRACKS_REPORTED_M[:1], TRACKS_M, *TRACKS_REPORTED_M[1:]):
        col = "beside_tracks" if m == TRACKS_M else f"beside_tracks_{m}m"
        for line in pp.LINES:
            t = s.filter(pl.col("in_2012") & ~pl.col("unplaced") & pl.col(col))
            rows.append({"within_m": m, "line": line,
                         **{r: t.filter(pl.col(f"ring_{line}") == r).height for r in pp.STUDY_RINGS}})
    return pl.DataFrame(rows)


# ---------------------------------------------------------------- run

def run(processed=DEFAULT_PROCESSED, raw=DEFAULT_RAW, stations_path=pp.DEFAULT_STATIONS, out_dir=DEFAULT_OUT,
        market_areas_path=DEFAULT_MARKET_AREAS, gates=ALL_GATES, draws=PLACEBO_DRAWS, seed=PLACEBO_SEED,
        events_path=ev.EVENTS_PATH):
    unknown = set(gates) - set(ALL_GATES)
    if unknown:
        raise GateError(f"unknown gates {sorted(unknown)}")
    need_ma = [g for g in gates if g in NEEDS_MARKET_AREAS]
    ma = load_market_areas(market_areas_path) if need_ma else None
    rolls = study_rolls(ev.load_events(events_path))
    s, stations, mature = load_sample(processed, raw, stations_path, ma)
    s, blanked = blind(s, rolls)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tables = {"accounting": accounting(s), "beside_tracks": tracks_counts(s),
              "thin_cells": thin_cells(s, MA_CELLS if need_ma else ("yband",))}
    if need_ma:
        tables["no_market_area"] = (_estimable(s).filter(pl.col("market_area").is_null())
                                    .group_by("group_fixed", "neighbourhood_fixed").len("accounts")
                                    .sort("group_fixed", "neighbourhood_fixed"))
        placebo, kinds, all_draws = [], [], []
        for i, line in enumerate(pp.LINES):
            own = s.filter(pl.col("group_fixed").is_in(LINE_GROUPS[line]))
            k = station_kinds(own, stations, line)
            span = line_span(stations, line)
            zone = (core_points(stations, line), load_airport_edges(raw).rows()) if line == "metro_line" else None
            d = draw_stations(own.filter(~AIRPORT_SIDE) if zone else own, k, span, draws, seed + i)
            kinds.append(k.with_columns(line=pl.lit(line), span_m=pl.lit(span)))
            all_draws.append(d.with_columns(line=pl.lit(line)))
            placebo.append(placebo_stats(s, d, line, rolls, zone))
        placebo = pl.concat(placebo)
        tables["station_kinds"] = pl.concat(kinds)
        placebo.sort(pl.all()).write_parquet(out / "placebo_draws.parquet")
        pl.concat(all_draws).write_parquet(out / "placebo_stations.parquet")
    if "G1" in gates:
        tables["g1_precision"] = g1(placebo)
    if "G2" in gates:
        tables["g2_before_years"] = g2(s, placebo, rolls)
    if "G3" in gates:
        tables["g3_granularity"] = g3(s, rolls)
    if "G4" in gates:
        tables["g4_airport"] = g4(s, placebo, rolls)
    if "G5" in gates:
        tables["g5_composition"] = g5(s)
    for name, t in tables.items():
        t.write_csv(out / f"{name}.csv", float_precision=6)
    report = [f"# Gates report\n\nGates run: {', '.join(gates)}. Not run: "
              f"{', '.join(g for g in ALL_GATES if g not in gates) or 'none'}. Spec: docs/SPEC_gates.md.\n",
              f"Rolls: {json.dumps(rolls, sort_keys=True)}\n",
              f"Treated-ring values blanked after the reference roll: {blanked:,}. "
              f"Mature names: {len(mature)}, of which {s.filter('mature')['neighbourhood_fixed'].n_unique()} "
              "hold a house-like or condo account.\n"]
    for name, t in tables.items():
        report.append(f"## {name}\n\n{pp.md_table(t, max_rows=80)}\n")
    (out / "gates_report.md").write_text("\n".join(report))
    return tables


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gates", nargs="+", default=list(ALL_GATES), choices=ALL_GATES)
    ap.add_argument("--draws", type=int, default=PLACEBO_DRAWS)
    ap.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED)
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stations", type=Path, default=pp.DEFAULT_STATIONS)
    ap.add_argument("--market-areas", type=Path, default=DEFAULT_MARKET_AREAS)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    try:
        run(args.processed_dir, args.raw_dir, args.stations, args.out_dir, args.market_areas,
            tuple(args.gates), args.draws)
    except (GateError, pp.ProfileError, ValueError, OSError) as e:
        print(json.dumps({"level": "error", "error": type(e).__name__, "msg": str(e)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
