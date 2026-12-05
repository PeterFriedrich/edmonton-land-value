"""Link the assessment rolls into one panel: docs/SPEC_panel_linker.md.

Reads the downloader's parquet files in data/raw/ (2012–2025, the current roll
and dkk9-cj3x) and writes five files to data/processed/: panel.parquet,
accounts.parquet, lineage.parquet, renames.parquet and build_report.md.

The rules, each from the spec:
  - Links are by account number, then by an identical legal description that
    appears exactly once in each of two consecutive year rolls, on an account
    that vanished and one that appeared (§2.1). Address and position never link.
    The current roll joins by account number only (§2.6).
  - Splits and merges end a series; every vanished and appeared account gets one
    lineage row saying what happened to it (§2.3, §4).
  - Change flags compare consecutive present rolls from 2012 to 2023 only, and a
    null on either side is not a change (§2.3, §2.7). No flag uses assessed value.
  - The group is the account's first roll's; the fixed point is the 2015 point,
    else the nearest roll's, earlier on a tie (§2.4, §2.5).

Guards (spec §5) stop the run with LinkError: rows per roll equal the manifest,
(panel_id, roll) is unique, every pair reconciles, and every vanished and
appeared account has exactly one lineage row.

Usage:
    .venv/bin/python -m src.build_panel
    .venv/bin/python -m src.build_panel --raw-dir data/raw --out-dir data/processed
"""

import argparse
import json
import logging
import sys
from pathlib import Path

import polars as pl

from src import profile_panel as pp

log = logging.getLogger("build_panel")

DEFAULT_RAW = pp.ROOT / "data" / "raw"
DEFAULT_OUT = pp.ROOT / "data" / "processed"
CURRENT = "current"
CURRENT_SLICES = {"current": "q7d6-ambg", "property_info": "dkk9-cj3x"}
# The current roll's assessment year is unsourced (spec §2.6); it only ranks after
# 2025 when choosing the point nearest the position year.
CURRENT_RANK = 9999
POSITION_YEAR = pp.POSITION_YEAR
LAST_FLAG_YEAR = pp.LAST_SOUND_YEAR
MOVED_M = pp.WORKING_RADIUS_M
LOT_TOLERANCE = 0.05

KEEP = ["account_number", "n_assessment_year", "n_assessed_value", "group", "mill_class_1",
        "neighbourhood_name", "zoning", "n_year_built", "n_lot_size", "garage", "suite_norm", "house",
        "street_name", "legal", "legal_kind", "address", "n_latitude", "n_longitude", "x", "y",
        "has_coords", "accounts_at_coord"]
FLAGS = ["year_built_changed", "legal_changed", "lot_changed_5pct", "zoning_changed", "moved_25m",
         "group_changed"]


class LinkError(RuntimeError):
    """A guard of spec §5 failed."""


def guard(label, lhs, rhs):
    if lhs != rhs:
        raise LinkError(f"{label}: {lhs} != {rhs}")


def rank(roll):
    return CURRENT_RANK if roll == CURRENT else int(roll)


# ---------------------------------------------------------------- loading

def slim(df):
    plan = pl.when(pl.col("legal_kind") == "unit").then(pl.col("legal").str.extract(r"^Plan: (\S+)", 1))
    return df.select(KEEP).with_columns(
        units_in_plan=pl.when(plan.is_not_null()).then(pl.len().over(plan)).cast(pl.UInt32))


def load_rolls(raw_dir):
    """{roll: typed frame} in roll order, years then the current roll, and the manifest."""
    manifest = pp.load_manifest(raw_dir)
    years = pp.historical_years(manifest)
    frames = {str(y): slim(pp.typed(pl.read_parquet(Path(raw_dir) / f"assessments_{y}.parquet")))
              for y in years}
    pp.self_test_manifest(raw_dir, manifest, {y: frames[str(y)] for y in years}, current=CURRENT_SLICES)
    cur, facts = pp.current_typed(raw_dir)
    frames[CURRENT] = slim(cur)
    return frames, manifest, facts


# ---------------------------------------------------------------- links and lineage

def legal_links(prev, cur, van, app):
    """One-to-one renumberings between consecutive year rolls (spec §2.1). The legal description
    appears exactly once in each whole roll, on an account that vanished and one that appeared, and
    both sit in a one-to-one component once address matches are counted too (D3's view): a split
    whose sibling shares the address ends its series."""
    def once(df):
        return df.filter(pl.col("legal_kind") != "none").group_by("legal").len().filter(pl.col("len") == 1)
    v = van.join(once(prev), on="legal", how="semi").select(v_acct="account_number", legal="legal")
    a = app.join(once(cur), on="legal", how="semi").select(a_acct="account_number", legal="legal")
    cand = v.join(a, on="legal").select("v_acct", "a_acct")
    if not cand.height:
        return cand
    known = pl.col("legal_kind") != "none"
    edges = pl.concat([pp.key_edges(van.filter(known), app.filter(known), "legal"),
                       pp.key_edges(van, app, "address")]).unique()
    cls_v, cls_a = pp.classify(van["account_number"].to_list(), app["account_number"].to_list(), edges.rows())
    return cand.filter(pl.col("v_acct").replace_strict(cls_v, default=None) == "one_to_one",
                       pl.col("a_acct").replace_strict(cls_a, default=None) == "one_to_one")


def lineage_edges(van, app):
    """The profile's view (D1): legal description, address, and position within 25 m."""
    known = pl.col("legal_kind") != "none"
    parts = [pp.key_edges(van.filter(known), app.filter(known), "legal").with_columns(key=pl.lit("legal")),
             pp.key_edges(van, app, "address").with_columns(key=pl.lit("address")),
             pp.candidate_pairs(van, app, max_r=pp.WORKING_RADIUS_M).select("v_acct", "a_acct")
             .with_columns(key=pl.lit(f"position_{pp.WORKING_RADIUS_M}m"))]
    return pl.concat(parts).unique()


def lineage_rows(a, b, van, app, linked):
    """One row per vanished and per appeared account of the pair a→b."""
    edges = lineage_edges(van, app)
    vids, aids = van["account_number"].to_list(), app["account_number"].to_list()
    cls_v, cls_a = pp.classify(vids, aids, edges.select("v_acct", "a_acct").unique().rows())
    lv, la = set(linked["v_acct"]), set(linked["a_acct"])
    out = []
    for side, ids, cls, me, other, lset in (("vanished", vids, cls_v, "v_acct", "a_acct", lv),
                                             ("appeared", aids, cls_a, "a_acct", "v_acct", la)):
        partners = edges.group_by(me).agg(partners=pl.col(other).unique().sort(),
                                          keys=pl.col("key").unique().sort()).rename({me: "account_number"})
        base = pl.DataFrame({"account_number": ids, "class": [cls[i] for i in ids]},
                            schema={"account_number": pl.String, "class": pl.String})
        out.append(base.join(partners, on="account_number", how="left").with_columns(
            pair=pl.lit(f"{a}-{b}"), roll_from=pl.lit(a), roll_to=pl.lit(b), side=pl.lit(side),
            linked=pl.col("account_number").is_in(pl.Series(list(lset), dtype=pl.String).implode())))
    rows = pl.concat(out).select("pair", "roll_from", "roll_to", "side", "account_number", "class",
                                 "partners", "keys", "linked")
    guard(f"lineage {a}-{b} rows", rows.height, van.height + app.height)
    guard(f"lineage {a}-{b} one row per account and side", rows.select("side", "account_number").n_unique(),
          rows.height)
    return rows


class _Ids:
    """Union of linked account numbers, refusing a link whose two series share a roll."""

    def __init__(self, presence):
        self.presence = presence      # account -> set of roll ranks
        self.uf = pp._UF()
        self.rolls = {}               # root -> set of roll ranks

    def _root(self, acct):
        r = self.uf.find(acct)
        self.rolls.setdefault(r, set(self.presence[acct]))
        return r

    def link(self, v, a):
        """True when linked; False when the two series share a roll; None when already one series."""
        rv, ra = self._root(v), self._root(a)
        if rv == ra:
            return None
        if self.rolls[rv] & self.rolls[ra]:
            return False
        merged = self.rolls[rv] | self.rolls[ra]
        self.uf.union(v, a)
        self.rolls[self.uf.find(v)] = merged
        return True

    def panel_ids(self):
        """account -> panel_id for linked accounts: the member present in the earliest roll."""
        comps = {}
        for acct in list(self.uf.p):
            comps.setdefault(self.uf.find(acct), []).append(acct)
        out = {}
        for members in comps.values():
            if len(members) == 1:
                continue
            first = min(members, key=lambda m: (min(self.presence[m]), m))
            out.update({m: first for m in members})
        return out


def link(frames):
    """(account -> panel_id for linked accounts, lineage, renames, per-pair reconciliation)."""
    rolls = list(frames)
    presence_df = pl.concat([frames[r].select("account_number", rk=pl.lit(rank(r))) for r in rolls])
    links, lineage, renames, recon = [], [], [], []
    for a, b in zip(rolls, rolls[1:]):
        cont, van, app = pp.turnover(frames[a], frames[b])
        cand = (legal_links(frames[a], frames[b], van, app) if b != CURRENT
                else pl.DataFrame(schema={"v_acct": pl.String, "a_acct": pl.String}))
        links.append(cand.with_columns(roll_from=pl.lit(a), roll_to=pl.lit(b)))
        lineage.append((a, b, van, app))
        _, ren = pp.neighbourhood_renames(cont)
        renames.append(ren.select(pair=pl.lit(f"{a}-{b}"), old_name="neighbourhood_name",
                                  new_name="neighbourhood_name_t", accounts_moved="len",
                                  old_accounts="old_accounts"))
        recon.append({"pair": f"{a}-{b}", "last_roll_rows": frames[a].height, "continuing": cont.height,
                      "vanished": van.height, "appeared": app.height, "this_roll_rows": frames[b].height,
                      "legal_candidates": cand.height})
    cands = pl.concat(links)
    involved = set(cands["v_acct"]) | set(cands["a_acct"])
    pres = {}
    for acct, rk in presence_df.filter(pl.col("account_number").is_in(pl.Series(list(involved), dtype=pl.String).implode())).iter_rows():
        pres.setdefault(acct, set()).add(rk)
    ids = _Ids(pres)
    outcome = [(v, a, ids.link(v, a)) for v, a in cands.select("v_acct", "a_acct").iter_rows()]
    acc = pl.DataFrame([(v, a) for v, a, ok in outcome if ok],
                       schema={"v_acct": pl.String, "a_acct": pl.String}, orient="row")
    same = pl.DataFrame([(v, a) for v, a, ok in outcome if ok is None],
                        schema={"v_acct": pl.String, "a_acct": pl.String}, orient="row")
    lin = []
    for (a, b, van, app), r in zip(lineage, recon):
        here = cands.filter((pl.col("roll_from") == a) & (pl.col("roll_to") == b)).select("v_acct", "a_acct")
        ok = acc.join(here, on=["v_acct", "a_acct"], how="semi")
        already = same.join(here, on=["v_acct", "a_acct"], how="semi").height
        r["legal_links"] = ok.height
        r["legal_already_one_series"] = already
        r["legal_refused_shared_roll"] = r["legal_candidates"] - ok.height - already
        lin.append(lineage_rows(a, b, van, app, ok))
    return (ids.panel_ids(), pl.concat(lin).sort("pair", "side", "account_number"),
            pl.concat(renames).sort("pair", "old_name", "new_name"), pl.DataFrame(recon))


# ---------------------------------------------------------------- panel and accounts

def build_panel(frames, panel_ids, manifest):
    parts = []
    for r, df in frames.items():
        parts.append(df.select(
            "account_number", roll=pl.lit(r), rk=pl.lit(rank(r)),
            assessment_year=pl.col("n_assessment_year").cast(pl.Int32),
            roll_incomplete=pl.lit(r != CURRENT and int(r) in pp.INCOMPLETE_YEARS),
            assessed_value="n_assessed_value", group="group", mill_class_1="mill_class_1",
            neighbourhood_name="neighbourhood_name", zoning="zoning", year_built="n_year_built",
            lot_size="n_lot_size", garage="garage", suite="suite_norm", house="house",
            street_name="street_name", legal="legal", latitude="n_latitude", longitude="n_longitude",
            x="x", y="y", accounts_at_coord="accounts_at_coord", units_in_plan="units_in_plan"))
    ids = pl.DataFrame({"account_number": list(panel_ids), "panel_id": list(panel_ids.values())},
                       schema={"account_number": pl.String, "panel_id": pl.String})
    panel = (pl.concat(parts).join(ids, on="account_number", how="left")
             .with_columns(panel_id=pl.coalesce("panel_id", "account_number")))
    for r in frames:
        guard(f"panel rows in roll {r} against the manifest",
              panel.filter(pl.col("roll") == r).height, manifest["slices"][r]["rows"])
    guard("(panel_id, roll) unique", panel.select("panel_id", "roll").n_unique(), panel.height)
    return panel.sort("panel_id", "rk")


def change_flags(panel, last_flag_year=LAST_FLAG_YEAR):
    """Per panel account, each flag and the first roll it fires in. Consecutive present rolls up to
    ``last_flag_year`` are compared; a null on either side is not a change."""
    s = panel.filter(pl.col("rk") <= last_flag_year)
    prev = {c: pl.col(c).shift(1).over("panel_id") for c in
            ("year_built", "legal", "lot_size", "zoning", "x", "y")}

    def differs(c):
        return pl.col(c).is_not_null() & prev[c].is_not_null() & (pl.col(c) != prev[c])
    lot0, lot1 = prev["lot_size"], pl.col("lot_size")
    s = s.with_columns(
        group_fixed=pl.col("group").first().over("panel_id"),
        year_built_changed=differs("year_built"),
        legal_changed=differs("legal"),
        zoning_changed=differs("zoning"),
        lot_changed_5pct=(lot0.is_not_null() & lot1.is_not_null()
                          & ((lot1 < lot0 * (1 - LOT_TOLERANCE)) | (lot1 > lot0 * (1 + LOT_TOLERANCE)))),
        moved_25m=(pp.dist_m(pl.col("x"), pl.col("y"), prev["x"], prev["y"]) > MOVED_M).fill_null(False),
    ).with_columns(group_changed=pl.col("group") != pl.col("group_fixed"))
    aggs = []
    for f in FLAGS:
        aggs += [pl.col(f).any().alias(f), pl.col("roll").filter(pl.col(f)).first().alias(f"{f}_roll")]
    return s.group_by("panel_id").agg(*aggs)


def fixed_position(panel, position_year=POSITION_YEAR):
    """The position-year point, else the point of the roll nearest it, the earlier on a tie."""
    return (panel.filter(pl.col("latitude").is_not_null() & pl.col("longitude").is_not_null())
            .with_columns(dist=(pl.col("rk") - position_year).abs())
            .sort("panel_id", "dist", "rk")
            .group_by("panel_id", maintain_order=True).first()
            .select("panel_id", "latitude", "longitude", position_year="roll",
                    neighbourhood_fixed="neighbourhood_name", units_at_point="accounts_at_coord",
                    units_in_plan="units_in_plan"))


def build_accounts(panel, rolls, position_year=POSITION_YEAR, last_flag_year=LAST_FLAG_YEAR):
    order = {r: i for i, r in enumerate(rolls)}
    sound = [r for r in rolls if r != CURRENT and int(r) <= last_flag_year]
    p = panel.with_columns(idx=pl.col("roll").replace_strict(order, return_dtype=pl.Int32))
    # Inside the aggregation each expression already sees one panel account's rows, in roll order.
    step = pl.col("idx").diff()
    switch = pl.col("account_number") != pl.col("account_number").shift(1)
    acc = p.group_by("panel_id", maintain_order=True).agg(
        account_numbers=pl.col("account_number").unique(maintain_order=True),
        first_roll=pl.col("roll").first(), last_roll=pl.col("roll").last(),
        present_2012_2023=pl.col("roll").is_in(sound).sum() == len(sound),
        gap=(step > 1).any(), gap_roll=pl.col("roll").filter(step > 1).first(),
        group_fixed=pl.col("group").first(), group_year=pl.col("roll").first(),
        linked_by_legal_roll=pl.col("roll").filter(switch).first(),
        in_current=(pl.col("roll") == CURRENT).any(),
    ).with_columns(link_method=pl.when(pl.col("account_numbers").list.len() > 1)
                   .then(pl.lit("legal")).otherwise(pl.lit("account")))
    acc = acc.with_columns(linked_by_legal=pl.col("link_method") == "legal")
    flags = change_flags(panel, last_flag_year)
    acc = (acc.join(flags, on="panel_id", how="left")
           .with_columns(*[pl.col(f).fill_null(False) for f in FLAGS])
           .join(fixed_position(panel, position_year), on="panel_id", how="left")
           .with_columns(unplaced=pl.col("position_year").is_null()))
    guard("accounts one row per panel_id", acc.height, panel["panel_id"].n_unique())
    return acc.select("panel_id", "account_numbers", "link_method", "first_roll", "last_roll",
                      "present_2012_2023", "gap", "gap_roll", "group_fixed", "group_year", *[
                          c for f in FLAGS for c in (f, f"{f}_roll")],
                      "linked_by_legal", "linked_by_legal_roll", "latitude", "longitude", "position_year",
                      "unplaced", "neighbourhood_fixed", "units_at_point", "units_in_plan", "in_current")


# ---------------------------------------------------------------- report

def build_report(rolls, manifest, panel, accounts, lineage, renames, recon, facts, sizes):
    rows = panel.group_by("roll").len().join(
        pl.DataFrame({"roll": rolls, "manifest_rows": [manifest["slices"][r]["rows"] for r in rolls]}),
        on="roll", how="right").select("roll", panel_rows="len", manifest_rows="manifest_rows")
    classes = (lineage.group_by("pair", "side", "class").len()
               .pivot(on="class", index=["pair", "side"], values="len").fill_null(0).sort("pair", "side"))
    groups = accounts.group_by("group_fixed").agg(
        pl.len().alias("accounts"), pl.col("present_2012_2023").sum(), pl.col("unplaced").sum(),
        pl.col("linked_by_legal").sum(), *[pl.col(f).sum() for f in FLAGS], pl.col("gap").sum(),
    ).sort("group_fixed")
    gaps = accounts.filter("gap").group_by(returns_in="gap_roll").len().sort("returns_in")
    out = ["# Panel build report", "",
           f"Spec: `docs/SPEC_panel_linker.md`. {len(rolls)} rolls, {panel.height:,} panel rows, "
           f"{accounts.height:,} panel accounts. Change flags compare 2012–{LAST_FLAG_YEAR} only; "
           "a null on either side is not a change. The current roll's assessment year is unsourced "
           "(null).", "",
           "## Rows per roll against the manifest", "", pp.md_table(rows, 30), "",
           "## Reconciliation per pair", "",
           "continuing + vanished = last roll, continuing + appeared = this roll (checked; the run "
           "stops otherwise). A legal candidate is refused when its two series share a roll; one whose two accounts are already one series is counted apart.", "",
           pp.md_table(recon, 30), "",
           "## Lineage classes per pair (legal, address, position within 25 m)", "",
           pp.md_table(classes, 40), "",
           "## Accounts by fixed group: flags, links, gaps", "", pp.md_table(groups, 40), "",
           "## Gaps by the roll the account returns in", "",
           "A return in 2025 or the current roll is mostly the 2024–25 missing buildings.", "",
           pp.md_table(gaps, 30), "",
           f"## Neighbourhood renames detected ({renames.height})", "",
           pp.md_table(renames, 60), "",
           "## Current roll against dkk9-cj3x", "", pp.md_table(pl.DataFrame([facts])), "",
           "## Output files", "", pp.md_table(pl.DataFrame(sizes)), ""]
    return "\n".join(out)


def run(raw_dir=DEFAULT_RAW, out_dir=DEFAULT_OUT, position_year=POSITION_YEAR):
    raw_dir, out_dir = Path(raw_dir), Path(out_dir)
    frames, manifest, facts = load_rolls(raw_dir)
    rolls = list(frames)
    log.info(json.dumps({"event": "loaded", "rolls": rolls, "rows": sum(f.height for f in frames.values())}))
    panel_ids, lineage, renames, recon = link(frames)
    log.info(json.dumps({"event": "linked", "legal_links": int(recon["legal_links"].sum()),
                         "lineage_rows": lineage.height}))
    panel = build_panel(frames, panel_ids, manifest)
    del frames
    accounts = build_accounts(panel, rolls, position_year)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {"panel.parquet": panel.drop("rk", "x", "y", "accounts_at_coord", "units_in_plan"),
             "accounts.parquet": accounts, "lineage.parquet": lineage, "renames.parquet": renames}
    sizes = []
    for name, df in files.items():
        df.write_parquet(out_dir / name)
        sizes.append({"file": name, "rows": df.height, "mb": round((out_dir / name).stat().st_size / 1e6, 1)})
    (out_dir / "build_report.md").write_text(
        build_report(rolls, manifest, panel, accounts, lineage, renames, recon, facts, sizes))
    log.info(json.dumps({"event": "wrote", "dir": str(out_dir), "files": sizes}))
    return files


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    try:
        run(args.raw_dir, args.out_dir)
    except (LinkError, pp.ProfileError, OSError, KeyError, ValueError) as exc:
        log.error(json.dumps({"event": "failed", "error": f"{type(exc).__name__}: {exc}"}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
