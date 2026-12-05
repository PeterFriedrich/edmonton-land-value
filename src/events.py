"""Read and check data/events.csv, and derive the assessment rolls an event touches.

The file stores dates only; rolls are computed here, never typed
(docs/SPEC_events_table.md §2). Assessment year Y values the market at 1 July
of Y-1 from sales in the five years ending 30 June of Y-1, so an event on or
before 30 June of year T first touches roll T+1, and from 1 July on, T+2.

A row stores the earliest and latest day the event could have happened. When
the two ends give different rolls the row is "roll ambiguous" and cannot be a
study's event date.

The file is refused, with every problem listed, when a row lacks a source or a
``read_on``, has ``date_earliest`` after ``date_latest``, repeats an
``event_id``, uses a value outside its column's list, or is a study ``event``
that is secondary-sourced or roll-ambiguous.

Usage:
    .venv/bin/python -m src.events                  # check the file, print each row's rolls
    .venv/bin/python -m src.events --path other.csv
"""

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

EVENTS_PATH = Path(__file__).resolve().parent.parent / "data" / "events.csv"

COLUMNS = ["event_id", "subject", "kind", "role", "date_earliest", "date_latest",
           "what", "source", "source_tier", "read_on", "note"]
ALLOWED = {
    "subject": {"metro_line", "valley_line_se", "valley_line_west", "capital_line_south",
                "city_centre_airport"},
    "kind": {"plan_approval", "funding", "procurement", "construction_start",
             "construction_milestone", "opening", "service_change", "closure",
             "regulation"},
    "role": {"event", "anticipation", "confound", "context"},
    "source_tier": {"primary", "secondary"},
}
WINDOW_YEARS = 5


def window(roll):
    """First and last day of the sales window behind assessment year ``roll``."""
    return dt.date(roll - 1 - WINDOW_YEARS, 7, 1), dt.date(roll - 1, 6, 30)


def first_affected_roll(day):
    # The first roll whose window ends on or after the event. Written from the
    # window rather than as a month test so the two rules can't drift apart.
    roll = day.year
    while window(roll)[1] < day:
        roll += 1
    return roll


def first_fully_affected_roll(day):
    """The first roll whose whole sales window is after the event."""
    roll = first_affected_roll(day)
    while window(roll)[0] <= day:
        roll += 1
    return roll


def window_share(day, roll):
    """Share of ``roll``'s sales-window days that fall after ``day``."""
    start, end = window(roll)
    days = (end - start).days + 1
    after = (end - max(day, start - dt.timedelta(days=1))).days
    return min(max(after / days, 0.0), 1.0)


def rolls(row):
    """First affected and first fully affected roll from both ends of the date range."""
    lo, hi = row["date_earliest"], row["date_latest"]
    first = (first_affected_roll(lo), first_affected_roll(hi))
    ambiguous = first[0] != first[1]
    return {
        "first_affected_roll": None if ambiguous else first[0],
        "first_affected_range": list(first),
        "first_fully_affected_roll": None if ambiguous else first_fully_affected_roll(lo),
        "roll_ambiguous": ambiguous,
    }


def _date(text, where, problems):
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        problems.append(f"{where}: {text!r} is not a YYYY-MM-DD date")
        return None


def load_events(path=EVENTS_PATH):
    """Rows of the events file with dates parsed; raises ValueError listing every problem."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path}: columns are {reader.fieldnames}, expected {COLUMNS}")
        raw = list(reader)

    problems, rows, seen = [], [], set()
    for n, r in enumerate(raw, start=2):  # line 1 is the header
        where = f"{path}:{n} ({r['event_id'] or 'no event_id'})"
        if None in r or any(v is None for v in r.values()):
            problems.append(f"{where}: wrong number of fields")
            continue
        if not r["event_id"]:
            problems.append(f"{where}: event_id is empty")
        elif r["event_id"] in seen:
            problems.append(f"{where}: event_id repeats")
        seen.add(r["event_id"])
        for col, allowed in ALLOWED.items():
            if r[col] not in allowed:
                problems.append(f"{where}: {col} {r[col]!r} is not one of {sorted(allowed)}")
        for col in ("what", "source"):
            if not r[col].strip():
                problems.append(f"{where}: {col} is empty")
        if not r["read_on"].strip():
            problems.append(f"{where}: read_on is empty")
            read_on = None
        else:
            read_on = _date(r["read_on"], where, problems)
        lo = _date(r["date_earliest"], where, problems)
        hi = _date(r["date_latest"], where, problems)
        if lo is None or hi is None:
            continue
        if lo > hi:
            problems.append(f"{where}: date_earliest {lo} is after date_latest {hi}")
            continue
        row = dict(r, date_earliest=lo, date_latest=hi, read_on=read_on)
        if r["role"] == "event":
            if r["source_tier"] != "primary":
                problems.append(f"{where}: an event row needs a primary source")
            if rolls(row)["roll_ambiguous"]:
                problems.append(f"{where}: an event row cannot be roll ambiguous")
        rows.append(row)

    if problems:
        raise ValueError(f"{len(problems)} problem(s) in {path}:\n  " + "\n  ".join(problems))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--path", type=Path, default=EVENTS_PATH)
    args = ap.parse_args(argv)
    try:
        rows = load_events(args.path)
    except (OSError, ValueError) as e:
        print(json.dumps({"level": "error", "msg": str(e)}), file=sys.stderr)
        return 1
    for r in rows:
        print(json.dumps({"event_id": r["event_id"], "role": r["role"],
                          "date_earliest": str(r["date_earliest"]),
                          "date_latest": str(r["date_latest"]), **rolls(r)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
