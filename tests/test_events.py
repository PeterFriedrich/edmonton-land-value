"""The roll rule and the row guards in src/events.py (docs/SPEC_events_table.md §2, §3)."""

import csv
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import events as ev  # noqa: E402

D = dt.date.fromisoformat


# --- the roll rule -----------------------------------------------------------

@pytest.mark.parametrize("day,roll", [
    # The five worked cases in the spec's §2.
    ("2015-09-06", 2017), ("2016-04-22", 2017), ("2013-11-30", 2015),
    ("2023-11-04", 2025), ("2014-06-24", 2015),
])
def test_first_affected_roll_worked_cases(day, roll):
    assert ev.first_affected_roll(D(day)) == roll


@pytest.mark.parametrize("day,roll", [
    # 30 June is inside roll T+1's window; 1 July counts as after its valuation date.
    ("2014-06-30", 2015), ("2014-07-01", 2016), ("2014-01-01", 2015), ("2014-12-31", 2016),
])
def test_first_affected_roll_boundary(day, roll):
    assert ev.first_affected_roll(D(day)) == roll


def test_window_is_five_years_ending_30_june_before_the_roll():
    assert ev.window(2017) == (D("2011-07-01"), D("2016-06-30"))


@pytest.mark.parametrize("day,roll", [
    ("2015-09-06", 2022),  # the spec's example
    ("2014-06-30", 2020),  # roll 2020's window opens 2014-07-01, the day after
    ("2014-07-01", 2021),  # on the window's first day is not wholly before it
])
def test_first_fully_affected_roll(day, roll):
    assert ev.first_fully_affected_roll(D(day)) == roll


def test_window_share():
    assert ev.window_share(D("2015-09-06"), 2017) == pytest.approx(298 / 1827)
    assert round(ev.window_share(D("2015-09-06"), 2017), 2) == 0.16  # the spec's 16%
    assert ev.window_share(D("2015-09-06"), 2016) == 0.0
    assert ev.window_share(D("2015-09-06"), 2022) == 1.0
    assert ev.window_share(D("2016-06-29"), 2017) == pytest.approx(1 / 1827)


def test_a_range_that_spans_rolls_is_ambiguous():
    r = ev.rolls({"date_earliest": D("2010-01-01"), "date_latest": D("2011-12-31")})
    assert r["roll_ambiguous"] and r["first_affected_roll"] is None
    assert r["first_affected_range"] == [2011, 2013]
    r = ev.rolls({"date_earliest": D("2014-03-01"), "date_latest": D("2014-05-31")})
    assert not r["roll_ambiguous"] and r["first_affected_roll"] == 2015


# --- the committed file ------------------------------------------------------

def test_committed_file_passes_its_guards():
    rows = ev.load_events()
    assert len(rows) == 34
    by_id = {r["event_id"]: r for r in rows}
    assert {i for i, r in by_id.items() if ev.rolls(r)["roll_ambiguous"]} == {
        "metro_row_preparation", "vlw_construction_start", "cls_early_works"}
    assert {i for i, r in by_id.items() if r["role"] == "event"} == {
        "metro_open_restricted", "vlse_groundbreaking", "vlse_opening"}


def test_main_exits_0_on_the_committed_file(capsys):
    assert ev.main([]) == 0
    assert '"event_id": "metro_open_restricted"' in capsys.readouterr().out


# --- the row guards, each broken on purpose ----------------------------------

GOOD = {
    "event_id": "x_open", "subject": "metro_line", "kind": "opening", "role": "event",
    "date_earliest": "2015-09-06", "date_latest": "2015-09-06", "what": "Opens.",
    "source": "https://example.org", "source_tier": "primary", "read_on": "2026-11-16", "note": "",
}


def _write(tmp_path, *rows, columns=ev.COLUMNS):
    p = tmp_path / "events.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return p


def test_good_row_loads(tmp_path):
    rows = ev.load_events(_write(tmp_path, GOOD))
    assert rows[0]["date_earliest"] == D("2015-09-06") and rows[0]["read_on"] == D("2026-11-16")


@pytest.mark.parametrize("change,message", [
    ({"source": ""}, "source is empty"),
    ({"source": "   "}, "source is empty"),
    ({"read_on": ""}, "read_on is empty"),
    ({"read_on": "16 Nov"}, "not a YYYY-MM-DD date"),
    ({"date_earliest": "2015-09-07"}, "is after date_latest"),
    ({"date_latest": "Sept 2015"}, "not a YYYY-MM-DD date"),
    ({"source_tier": "secondary"}, "an event row needs a primary source"),
    ({"date_earliest": "2015-06-01"}, "an event row cannot be roll ambiguous"),
    ({"role": "Event"}, "role 'Event' is not one of"),
    ({"kind": "groundbreaking"}, "kind 'groundbreaking' is not one of"),
    ({"subject": "capital_line"}, "subject 'capital_line' is not one of"),
    ({"source_tier": "Primary"}, "source_tier 'Primary' is not one of"),
    ({"event_id": ""}, "event_id is empty"),
    ({"what": ""}, "what is empty"),
])
def test_a_bad_row_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        ev.load_events(_write(tmp_path, dict(GOOD, **change)))


def test_secondary_and_ambiguous_rows_are_fine_when_not_an_event(tmp_path):
    row = dict(GOOD, role="anticipation", source_tier="secondary", date_earliest="2010-01-01")
    assert len(ev.load_events(_write(tmp_path, row))) == 1


def test_a_repeated_event_id_is_refused(tmp_path):
    with pytest.raises(ValueError, match="event_id repeats"):
        ev.load_events(_write(tmp_path, GOOD, dict(GOOD, what="Again.")))


def test_every_problem_is_listed_not_just_the_first(tmp_path):
    bad = [dict(GOOD, event_id="a", source=""), dict(GOOD, event_id="b", read_on="")]
    with pytest.raises(ValueError, match="2 problem") as e:
        ev.load_events(_write(tmp_path, *bad))
    assert "(a)" in str(e.value) and "(b)" in str(e.value)


def test_wrong_columns_are_refused(tmp_path):
    with pytest.raises(ValueError, match="columns are"):
        ev.load_events(_write(tmp_path, GOOD, columns=[c for c in ev.COLUMNS if c != "note"]))


def test_a_short_line_is_refused(tmp_path):
    p = _write(tmp_path, GOOD)
    p.write_text(p.read_text() + "y_open,metro_line,opening\n")
    with pytest.raises(ValueError, match="wrong number of fields"):
        ev.load_events(p)


def test_main_exits_1_on_a_bad_file(tmp_path, capsys):
    assert ev.main(["--path", str(_write(tmp_path, dict(GOOD, source="")))]) == 1
    assert "source is empty" in capsys.readouterr().err
