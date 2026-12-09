"""Download Edmonton assessment rolls into data/raw/, one parquet file per year.

Pulls the historical panel ``qi6a-xuwt`` one assessment year at a time, plus
six current-only datasets: the current roll ``q7d6-ambg``, the current
property information ``dkk9-cj3x`` (legal description, floor area), the LRT
station platforms ``fhxi-cnhe``, and three the gates need
(docs/SPEC_gates.md §6): the LRT track geometry ``8r95-rjy4``, the Mature
Neighbourhoods list ``gnzw-67i5`` and the 2019 neighbourhood boundaries
``xu6q-xcmj``. Writes ``manifest.json`` beside them.

Every value is kept as the text the API returned (SODA2 JSON sends numbers as
strings); typing is the profile's and the linker's job, so nothing is coerced
or dropped here. Each row keeps its Socrata ``:id``.

A slice is written only when all of these hold, otherwise the run fails:
  - the rows fetched equal the server's ``count(*)`` for the slice, taken
    before and again after paging (Socrata truncates silently at ``$limit``);
  - every ``:id`` is unique (paging overlap would hide a drop behind an equal
    count);
  - every row belongs to the requested year;
  - no row carries a field the server did not list;
  - the publisher's ``Last-Modified`` stamp did not change mid-slice.

2024 and 2025 are kept but flagged ``incomplete`` in the manifest
(``docs/DATA_ISSUES.md``: whole buildings are missing from those slices).

Usage:
    .venv/bin/python -m src.download_assessments            # every year + current-only sets
    .venv/bin/python -m src.download_assessments --years 2012 2013 --no-current
    .venv/bin/python -m src.download_assessments --no-history --only property_info lrt_stations
"""

import argparse
import gzip
import hashlib
import http.client
import json
import logging
import os
import shutil
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import certifi

BASE_URL = "https://data.edmonton.ca/resource"
HISTORICAL = "qi6a-xuwt"
CURRENT = "q7d6-ambg"
# Manifest key -> (dataset, file). Each is one slice with no year.
CURRENT_ONLY = {"current": (CURRENT, "current_roll.parquet"),
                "property_info": ("dkk9-cj3x", "property_info.parquet"),
                "lrt_stations": ("fhxi-cnhe", "lrt_stations.parquet"),
                "lrt_tracks": ("8r95-rjy4", "lrt_tracks.parquet"),
                "mature_neighbourhoods": ("gnzw-67i5", "mature_neighbourhoods.parquet"),
                "neighbourhoods_2019": ("xu6q-xcmj", "neighbourhoods_2019.parquet")}
# The server caps a request at 50,000 rows.
PAGE_SIZE = 50_000
# docs/DATA_ISSUES.md, row dated 2026-11-14.
INCOMPLETE_YEARS = {2024, 2025}
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "data" / "raw"
USER_AGENT = "edmonton-land-value-downloader/1.0"
# Shared 36 GB disk: refuse to start below this (/home/opc/CLAUDE.md).
MIN_FREE_BYTES = 2 * 1024**3

log = logging.getLogger("download_assessments")


class SliceError(RuntimeError):
    """A downloaded slice failed a completeness or consistency check."""


def fetch(dataset, params, retries=3):
    """GET one SODA2 JSON query. Returns (rows, fields, last_modified)."""
    url = f"{BASE_URL}/{dataset}.json?" + urllib.parse.urlencode(params)
    ctx = ssl.create_default_context(cafile=certifi.where())
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, context=ctx, timeout=300) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                fields = json.loads(resp.headers.get("X-SODA2-Fields", "null"))
                return json.loads(body), fields, resp.headers.get("Last-Modified")
        # OSError covers URLError, timeouts, resets and a truncated gzip body;
        # ValueError covers JSON cut off mid-body.
        except (OSError, http.client.HTTPException, EOFError, ValueError) as exc:
            wait = 5 * attempt
            if isinstance(exc, urllib.error.HTTPError):
                # Other 4xx are malformed queries; retrying cannot fix them.
                if exc.code < 500 and exc.code != 429:
                    raise
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                if retry_after and retry_after.isdigit():
                    wait = max(wait, int(retry_after))
            if attempt == retries:
                raise
            log.warning(json.dumps({"event": "retry", "url": url,
                                    "attempt": attempt, "error": str(exc)}))
            time.sleep(wait)


def server_count(fetch_fn, dataset, where=None):
    params = {"$select": "count(*)"}
    if where:
        params["$where"] = where
    rows, _, _ = fetch_fn(dataset, params)
    return int(rows[0]["count"])


def server_years(fetch_fn):
    """Year -> count. Refuses rows the year slices would never fetch."""
    rows, _, _ = fetch_fn(HISTORICAL, {"$select": "assessment_year, count(*)",
                                       "$group": "assessment_year",
                                       "$order": "assessment_year"})
    # Socrata omits the key for a null group.
    unyeared = sum(int(r["count"]) for r in rows if r.get("assessment_year") is None)
    if unyeared:
        raise SliceError(f"{HISTORICAL}: {unyeared} rows have no assessment_year")
    years = {int(r["assessment_year"]): int(r["count"]) for r in rows}
    total = server_count(fetch_fn, HISTORICAL)
    if sum(years.values()) != total:
        raise SliceError(f"{HISTORICAL}: year counts sum to {sum(years.values())}, dataset count is {total}")
    return years


def download_slice(fetch_fn, dataset, where=None, year=None, page_size=PAGE_SIZE):
    """Page one slice by ``:id`` and check it. Returns (rows, fields, meta)."""
    before = server_count(fetch_fn, dataset, where)
    rows, fields, stamps = [], None, set()
    offset = 0
    while True:
        params = {"$select": "*, :id", "$order": ":id",
                  "$limit": page_size, "$offset": offset}
        if where:
            params["$where"] = where
        page, page_fields, stamp = fetch_fn(dataset, params)
        stamps.add(stamp)
        if fields is None:
            fields = page_fields
        elif page_fields != fields:
            raise SliceError(f"{dataset} {where}: field list changed mid-slice")
        rows.extend(page)
        log.info(json.dumps({"event": "page", "dataset": dataset, "year": year,
                             "offset": offset, "rows": len(page)}))
        if len(page) < page_size:
            break
        offset += page_size
    after = server_count(fetch_fn, dataset, where)
    check_slice(rows, fields, before, after, stamps, year, label=f"{dataset} {where or ''}")
    return rows, fields, {"server_count": before, "last_modified": stamps.pop()}


def check_slice(rows, fields, before, after, stamps, year, label):
    if before != after:
        raise SliceError(f"{label}: server count moved during download ({before} -> {after})")
    if len(stamps) != 1 or None in stamps:
        raise SliceError(f"{label}: Last-Modified missing or changed mid-slice: {sorted(map(str, stamps))}")
    if len(rows) != before:
        raise SliceError(f"{label}: fetched {len(rows)} rows, server count is {before}")
    ids = {r.get(":id") for r in rows}
    if None in ids or len(ids) != len(rows):
        raise SliceError(f"{label}: {len(rows) - len(ids - {None})} duplicate or missing :id values")
    if not fields:
        raise SliceError(f"{label}: server sent no field list")
    extra = set().union(*(r.keys() for r in rows)) - set(fields) if rows else set()
    if extra:
        raise SliceError(f"{label}: rows carry fields the server did not list: {sorted(extra)}")
    if year is not None:
        wrong = sum(1 for r in rows if r.get("assessment_year") != str(year))
        if wrong:
            raise SliceError(f"{label}: {wrong} rows are not assessment year {year}")


def _cell(value):
    # point_location arrives as a GeoJSON object, a checkbox as a bool: keep
    # anything that is not already text whole, as JSON text.
    return value if value is None or isinstance(value, str) else json.dumps(value)


def write_parquet(rows, fields, path):
    """Write all fields as nullable text. A missing key is null, never ''."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    table = pa.table({f: pa.array([_cell(r.get(f)) for r in rows], type=pa.string())
                      for f in fields})
    tmp = path.with_suffix(".parquet.tmp")
    try:
        pq.write_table(table, tmp, compression="zstd")
        if pq.read_metadata(tmp).num_rows != len(rows):
            raise SliceError(f"{path.name}: parquet row count differs from rows fetched")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_manifest(path):
    return json.loads(path.read_text()) if path.exists() else {"slices": {}}


def save_manifest(manifest, path):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


def run(out_dir, years=None, current=tuple(CURRENT_ONLY), fetch_fn=fetch, page_size=PAGE_SIZE,
        history=True):
    """``current`` names the current-only slices to fetch (keys of CURRENT_ONLY)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(out_dir).free
    if free < MIN_FREE_BYTES:
        raise SliceError(f"only {free / 1024**3:.1f} GB free at {out_dir}; need 2 GB")
    manifest_path = out_dir / "manifest.json"
    manifest = load_manifest(manifest_path)

    unknown = sorted(set(current) - set(CURRENT_ONLY))
    if unknown:
        raise SliceError(f"unknown current-only slices: {unknown}")
    jobs = []
    if history:
        available = server_years(fetch_fn)
        if years is None:
            years = sorted(available)
        missing = sorted(set(years) - set(available))
        if missing:
            raise SliceError(f"years not on the server: {missing}")
        jobs = [(HISTORICAL, f"assessment_year={y}", y, f"assessments_{y}.parquet", str(y))
                for y in years]
    jobs += [(dataset, None, None, name, k) for k, (dataset, name) in CURRENT_ONLY.items()
             if k in current]

    for dataset, where, year, name, key in jobs:
        rows, fields, meta = download_slice(fetch_fn, dataset, where, year, page_size)
        path = out_dir / name
        write_parquet(rows, fields, path)
        manifest["slices"][key] = {
            "dataset": dataset,
            "year": year,
            "file": name,
            "rows": len(rows),
            "server_count": meta["server_count"],
            "publisher_last_modified": meta["last_modified"],
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "incomplete": year in INCOMPLETE_YEARS,
            "fields": fields,
            "sha256": _sha256(path),
        }
        save_manifest(manifest, manifest_path)
        log.info(json.dumps({"event": "slice_written", "file": name, "rows": len(rows),
                             "incomplete": year in INCOMPLETE_YEARS}))
    return manifest


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    p.add_argument("--years", type=int, nargs="+", help="default: every year the server has")
    p.add_argument("--no-current", action="store_true", help="skip every current-only slice")
    p.add_argument("--only", nargs="+", choices=list(CURRENT_ONLY), help="current-only slices to fetch "
                   "(default: all)")
    p.add_argument("--no-history", action="store_true", help=f"skip the {HISTORICAL} years")
    args = p.parse_args(argv)
    if args.no_current and args.only:
        p.error("--only names current-only slices; it cannot go with --no-current")
    if args.no_history and args.years:
        p.error("--years names historical years; it cannot go with --no-history")
    if args.no_history and args.no_current:
        p.error("--no-history with --no-current downloads nothing")
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    current = () if args.no_current else tuple(args.only or CURRENT_ONLY)
    try:
        run(args.out_dir, args.years, current, history=not args.no_history)
    except (SliceError, OSError, http.client.HTTPException, ValueError, KeyError) as exc:
        log.error(json.dumps({"event": "failed", "error": f"{type(exc).__name__}: {exc}"}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
