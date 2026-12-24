import math

import duckdb
import numpy as np
import pytest

from marble import evidence
from marble.extract import extract


def cell(wait, reminder, visits, missed, age="30-44"):
    return {"wait": wait, "reminder": reminder, "age": age, "visits": visits, "missed": missed}


def test_same_wait_comparison_undoes_the_trap():
    """Texts go to long waits. They cut misses by a fifth in both groups, yet look harmful when pooled."""
    rows = [cell(3, 0, 1000, 100), cell(3, 1, 100, 8), cell(30, 0, 100, 40), cell(30, 1, 1000, 320)]
    share = [sum(r["missed"] for r in rows if r["reminder"] == k) / 1100 for k in (0, 1)]
    assert share[1] > share[0]
    ratio, low, high = evidence.matched_ratio(rows)
    assert ratio == pytest.approx(0.8)
    assert low < ratio < high


def test_visits_too_soon_for_a_text_do_not_count():
    rows = [cell(5, 0, 100, 30), cell(5, 1, 100, 15)]
    assert evidence.matched_ratio(rows + [cell(1, 0, 9999, 1), cell(1, 1, 9, 9)]) == evidence.matched_ratio(rows)


def test_stopping_curve_goes_through_both_points():
    shape, scale = evidence.stopping_curve(0.648, 0.844)
    assert [1 - math.exp(-((d / scale) ** shape)) for d in (365, 730)] == pytest.approx([0.648, 0.844])
    assert shape < 1  # the risk is highest at the start


def test_reminders_only_help_from_the_third_day(ev):
    off, on = ev.miss(False), ev.miss(True)
    assert np.array_equal(off[:3], on[:3])
    assert np.all(on[3:] < off[3:])


def test_extract_leaves_out_children_and_impossible_rows(tmp_path):
    raw = tmp_path / "raw.csv"
    head = "PatientId,AppointmentID,Gender,ScheduledDay,AppointmentDay,Age,Neighbourhood,Scholarship,Hipertension,Diabetes,Alcoholism,Handcap,SMS_received,No-show"
    line = "{},{},F,2016-05-{:02d}T08:00:00Z,2016-05-{:02d}T00:00:00Z,{},X,0,0,0,0,0,{},{}"
    rows = [
        (1, 1, 2, 9, 40, 1, "Yes"),  # missed, then booked again two days later
        (1, 2, 11, 12, 40, 0, "No"),
        (2, 3, 2, 9, 40, 1, "Yes"),  # missed and never came back
        (3, 4, 2, 9, 9, 1, "Yes"),  # a child
        (4, 5, 9, 2, 50, 0, "Yes"),  # visit before booking
        (5, 6, 30, 31, 50, 0, "No"),
    ]
    raw.write_text("\n".join([head, *(line.format(*r) for r in rows)]) + "\n", encoding="utf-8")
    assert extract(raw, tmp_path / "out") == {"adult_visits": 4, "raw_rows": 6}
    assert (tmp_path / "out" / "rebooked.csv").read_text().split() == ["misses,rebooked", "2,1"]
    columns = duckdb.sql(f"describe select * from '{(tmp_path / 'out' / 'missed_visits.csv').as_posix()}'").fetchall()
    assert [c[0] for c in columns] == ["wait", "reminder", "age_band", "visits", "missed"]
