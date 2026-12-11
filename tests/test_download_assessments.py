"""Guards in src/download_assessments.py, run against a fake SODA2 server.

The fake answers the same three query shapes the downloader sends (year
groups, count(*), and paged ``*, :id`` selects), so each test breaks one
thing the real server could do and checks the slice is refused.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import download_assessments as da  # noqa: E402

FIELDS = ["account_number", "assessment_year", "assessed_value", "point_location", ":id"]
STAMP = "Mon, 12 Jan 2026 15:09:57 GMT"


def _rows(year, n, start=0):
    return [{"account_number": str(1000 + i), "assessment_year": str(year),
             "assessed_value": str(100_000 + i),
             "point_location": {"type": "Point", "coordinates": [-113.5, 53.5]},
             ":id": f"row-{year}-{i}"} for i in range(start, start + n)]


class FakeServer:
    def __init__(self, data, fields=FIELDS):
        self.data = data  # {dataset: rows}
        self.fields = fields
        self.count_offset = 0      # server claims more rows than it serves
        self.cap = None            # silent $limit truncation, like Socrata
        self.stamps = None         # iterator of Last-Modified values per page
        self.counts_seen = 0
        self.count_after = None    # count returned by the second count query

    def _slice(self, dataset, where):
        rows = self.data[dataset]
        if where:
            year = where.split("=")[1]
            rows = [r for r in rows if r.get("assessment_year") == year]
        return rows

    def __call__(self, dataset, params):
        where = params.get("$where")
        if params.get("$group"):
            years = {}
            for r in self.data[dataset]:
                y = r.get("assessment_year")
                years[y] = years.get(y, 0) + 1
            # Like Socrata, a null group comes back without the key.
            return [({"assessment_year": y} if y is not None else {}) | {"count": str(c)}
                    for y, c in sorted(years.items(), key=lambda kv: str(kv[0]))], None, STAMP
        if params["$select"] == "count(*)":
            self.counts_seen += 1
            n = len(self._slice(dataset, where)) + self.count_offset
            if self.counts_seen % 2 == 0 and self.count_after is not None:
                n = self.count_after
            return [{"count": str(n)}], None, STAMP
        rows = self._slice(dataset, where)
        off, lim = params["$offset"], params["$limit"]
        if self.cap is not None:
            lim = min(lim, self.cap)
            rows = rows[:self.cap]
        page = rows[off:off + lim]
        stamp = next(self.stamps) if self.stamps else STAMP
        return page, self.fields, stamp


@pytest.fixture
def server():
    hist = _rows(2012, 7) + _rows(2013, 5) + _rows(2024, 3)
    cur = [{k: v for k, v in r.items() if k != "assessment_year"} for r in _rows(2026, 4)]
    info = [{k: v for k, v in r.items() if k != "assessment_year"} for r in _rows(2027, 2)]
    stations = [{k: v for k, v in r.items() if k != "assessment_year"} for r in _rows(2028, 1)]
    gates = {d: [{k: v for k, v in r.items() if k != "assessment_year"} for r in _rows(2029, 1)]
             for d in ("8r95-rjy4", "gnzw-67i5", "xu6q-xcmj")}
    return FakeServer({da.HISTORICAL: hist, da.CURRENT: cur, "dkk9-cj3x": info, "fhxi-cnhe": stations, **gates})


def test_happy_path_writes_every_slice_and_manifest(server, tmp_path):
    pq = pytest.importorskip("pyarrow.parquet")
    manifest = da.run(tmp_path, fetch_fn=server, page_size=3)
    assert set(manifest["slices"]) == {"2012", "2013", "2024", "current", "property_info", "lrt_stations",
                                       "lrt_tracks", "mature_neighbourhoods", "neighbourhoods_2019"}
    assert (manifest["slices"]["property_info"]["rows"], manifest["slices"]["lrt_stations"]["dataset"]) == (
        2, "fhxi-cnhe")
    s = manifest["slices"]["2012"]
    assert (s["rows"], s["server_count"], s["incomplete"]) == (7, 7, False)
    assert manifest["slices"]["2024"]["incomplete"] is True
    assert s["publisher_last_modified"] == STAMP
    table = pq.read_table(tmp_path / "assessments_2012.parquet")
    assert table.num_rows == 7 and table.column_names == FIELDS
    # Nested values are kept whole as text, not dropped.
    assert json.loads(table.column("point_location")[0].as_py())["type"] == "Point"
    on_disk = json.loads((tmp_path / "manifest.json").read_text())
    assert on_disk == manifest


def test_page_boundary_exact_multiple(server):
    rows, _, _ = da.download_slice(server, da.HISTORICAL, "assessment_year=2013", 2013, page_size=5)
    assert len(rows) == 5


def test_silent_truncation_is_refused(server, tmp_path):
    server.cap = 4  # the server stops serving at 4 rows and says nothing
    with pytest.raises(da.SliceError, match="fetched 4 rows, server count is 7"):
        da.run(tmp_path, years=[2012], current=(), fetch_fn=server, page_size=3)
    assert not (tmp_path / "assessments_2012.parquet").exists()


def test_count_mismatch_is_refused(server):
    server.count_offset = 1
    with pytest.raises(da.SliceError, match="server count is 8"):
        da.download_slice(server, da.HISTORICAL, "assessment_year=2012", 2012, page_size=3)


def test_count_moving_mid_download_is_refused(server):
    server.count_after = 99
    with pytest.raises(da.SliceError, match="moved during download"):
        da.download_slice(server, da.HISTORICAL, "assessment_year=2012", 2012, page_size=3)


def test_duplicate_ids_with_equal_count_are_refused(server):
    # Overlapping pages: a drop hidden behind a repeat keeps the count equal.
    rows = server.data[da.HISTORICAL]
    rows[1] = dict(rows[0])
    with pytest.raises(da.SliceError, match="duplicate or missing :id"):
        da.download_slice(server, da.HISTORICAL, "assessment_year=2012", 2012, page_size=3)


def test_wrong_year_rows_are_refused(server):
    def leaky(dataset, params):
        page, fields, stamp = server(dataset, params)
        if params.get("$offset") == 0 and "$limit" in params:
            page = [dict(page[0], assessment_year="2013")] + page[1:]
        return page, fields, stamp
    with pytest.raises(da.SliceError, match="not assessment year 2012"):
        da.download_slice(leaky, da.HISTORICAL, "assessment_year=2012", 2012, page_size=3)


def test_unlisted_field_is_refused(server):
    server.fields = [f for f in FIELDS if f != "assessed_value"]
    with pytest.raises(da.SliceError, match="did not list"):
        da.download_slice(server, da.HISTORICAL, "assessment_year=2012", 2012, page_size=3)


def test_publisher_update_mid_slice_is_refused(server):
    server.stamps = iter([STAMP, "Tue, 13 Jan 2026 00:00:00 GMT", STAMP])
    with pytest.raises(da.SliceError, match="Last-Modified"):
        da.download_slice(server, da.HISTORICAL, "assessment_year=2012", 2012, page_size=3)


def test_unknown_year_is_refused(server, tmp_path):
    with pytest.raises(da.SliceError, match="not on the server"):
        da.run(tmp_path, years=[2011], current=(), fetch_fn=server)


def test_missing_key_is_null_not_empty(tmp_path):
    pq = pytest.importorskip("pyarrow.parquet")
    path = tmp_path / "x.parquet"
    da.write_parquet([{"a": "1", ":id": "r1"}, {":id": "r2", "a": ""}], ["a", "b", ":id"], path)
    t = pq.read_table(path).to_pydict()
    assert t["a"] == ["1", ""] and t["b"] == [None, None]


def test_null_year_rows_are_refused(server, tmp_path):
    server.data[da.HISTORICAL].append({":id": "row-null", "account_number": "9"})
    with pytest.raises(da.SliceError, match="1 rows have no assessment_year"):
        da.run(tmp_path, fetch_fn=server)


def test_year_counts_must_sum_to_dataset_count(server, tmp_path):
    server.count_offset = 2  # rows the year groups never show
    with pytest.raises(da.SliceError, match="sum to 15, dataset count is 17"):
        da.run(tmp_path, fetch_fn=server)


def test_low_disk_is_refused(server, tmp_path, monkeypatch):
    monkeypatch.setattr(da, "MIN_FREE_BYTES", 1 << 62)
    with pytest.raises(da.SliceError, match="GB free"):
        da.run(tmp_path, fetch_fn=server)


def test_non_text_scalars_are_kept_as_json_text(tmp_path):
    pq = pytest.importorskip("pyarrow.parquet")
    path = tmp_path / "x.parquet"
    da.write_parquet([{"a": True, ":id": "r1"}, {"a": 3, ":id": "r2"}], ["a", ":id"], path)
    assert pq.read_table(path).to_pydict()["a"] == ["true", "3"]


def test_failed_write_leaves_no_tmp(tmp_path, monkeypatch):
    pq = pytest.importorskip("pyarrow.parquet")
    monkeypatch.setattr(pq, "read_metadata", lambda p: type("M", (), {"num_rows": -1})())
    with pytest.raises(da.SliceError):
        da.write_parquet([{":id": "r1"}], [":id"], tmp_path / "x.parquet")
    assert list(tmp_path.iterdir()) == []


class _Resp:
    def __init__(self, body):
        self.body, self.headers = body, {"X-SODA2-Fields": '["a"]', "Last-Modified": STAMP}

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_error(code, retry_after=None):
    import email.message
    import urllib.error
    h = email.message.Message()
    if retry_after:
        h["Retry-After"] = retry_after
    return urllib.error.HTTPError("u", code, "x", h, None)


@pytest.mark.parametrize("first, waits", [
    (lambda: _http_error(503), [5]),
    (lambda: _http_error(429, "30"), [30]),
    (lambda: ValueError("truncated JSON"), [5]),
])
def test_fetch_retries_transient_failures(monkeypatch, first, waits):
    calls, slept = [], []
    def urlopen(req, context, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise first()
        return _Resp(b'[{"a": "1"}]')
    monkeypatch.setattr(da.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(da.time, "sleep", slept.append)
    assert da.fetch("ds", {}) == ([{"a": "1"}], ["a"], STAMP)
    assert len(calls) == 2 and slept == waits


def test_fetch_does_not_retry_a_bad_query(monkeypatch):
    calls = []
    def urlopen(req, context, timeout):
        calls.append(1)
        raise _http_error(400)
    monkeypatch.setattr(da.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(da.time, "sleep", lambda s: None)
    with pytest.raises(da.urllib.error.HTTPError):
        da.fetch("ds", {})
    assert len(calls) == 1


def test_main_reports_network_failure_as_exit_1(monkeypatch, tmp_path):
    def down(dataset, params):
        raise da.urllib.error.URLError("dns")
    monkeypatch.setattr(da, "fetch", down)
    monkeypatch.setattr(da.run, "__defaults__", (None, tuple(da.CURRENT_ONLY), down, da.PAGE_SIZE, True))
    assert da.main(["--out-dir", str(tmp_path)]) == 1


def test_no_history_fetches_only_the_named_current_slices(server, tmp_path):
    pytest.importorskip("pyarrow.parquet")
    manifest = da.run(tmp_path, current=("property_info",), history=False, fetch_fn=server, page_size=3)
    assert set(manifest["slices"]) == {"property_info"}
    # One count before and one after the slice; with history, server_years adds a dataset count.
    assert server.counts_seen == 2


def test_a_new_slice_keeps_the_slices_already_in_the_manifest(server, tmp_path):
    pytest.importorskip("pyarrow.parquet")
    da.run(tmp_path, years=[2012], current=("current",), fetch_fn=server, page_size=3)
    manifest = da.run(tmp_path, current=("lrt_stations",), history=False, fetch_fn=server, page_size=3)
    assert set(manifest["slices"]) == {"2012", "current", "lrt_stations"}


def test_unknown_current_slice_is_refused(server, tmp_path):
    with pytest.raises(da.SliceError):
        da.run(tmp_path, current=("currnet",), history=False, fetch_fn=server)


@pytest.mark.parametrize("argv,want", [
    ([], (tuple(da.CURRENT_ONLY), True)),
    (["--no-current"], ((), True)),
    (["--no-history", "--only", "lrt_stations"], (("lrt_stations",), False)),
])
def test_main_passes_the_slices_to_run(monkeypatch, tmp_path, argv, want):
    seen = {}
    monkeypatch.setattr(da, "run", lambda out, years, current, history: seen.update(c=current, h=history))
    assert da.main(["--out-dir", str(tmp_path), *argv]) == 0
    assert (seen["c"], seen["h"]) == want


@pytest.mark.parametrize("argv", [["--no-current", "--only", "property_info"],
                                  ["--no-history", "--years", "2015"],
                                  ["--no-history", "--no-current"]])
def test_main_rejects_flags_that_cancel_each_other(tmp_path, argv):
    with pytest.raises(SystemExit) as e:
        da.main(["--out-dir", str(tmp_path), *argv])
    assert e.value.code == 2
