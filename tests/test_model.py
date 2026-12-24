import numpy as np
import pytest

from marble import checks, study
from marble.evidence import Evidence
from marble.model import Plan, monthly_cost, simulate


def perfect(ev, **changes):
    """Nobody misses a visit and nobody stops, unless a test says so."""
    return Evidence(**{**ev.__dict__, "miss_by_wait": np.zeros_like(ev.miss_by_wait), "scale": 1e12, "shape": 1.0, **changes})


def test_easy_clinic_can_be_counted_by_hand(ev, config):
    log = simulate([Plan(20, 9, 0)], perfect(ev), config)
    # Booked on day t, seen on t+1, packed on t+2. 20 a day, 90% suitable.
    assert log["active"][0, -1] == pytest.approx(20 * 0.9 * (config["programme"]["days"] - 2))
    assert log["wait"][0, 1:].max() == 1
    assert log["stopped"].sum() < 1e-6


def test_longest_wait_goes_first(ev, config):
    log = simulate([Plan(1, 9, 0)], perfect(ev), config)  # 16 slots for 20 sign-ups
    assert log["seen_new"][0, 1:28].tolist() == pytest.approx([16] * 27)
    assert np.all(np.diff(log["wait"][0, 1:28]) >= 0)


def test_refills_are_packed_before_first_packs(ev, config):
    c = study.changed(config, team__packs_per_packer=10)
    log = simulate([Plan(20, 1, 0)], perfect(ev), c)
    assert log["started"][0, 5] == 10
    assert log["started"][0, 35] == pytest.approx(0, abs=1e-6)  # by now every pack is a refill


def test_missed_visits_are_lost_or_come_back(ev, config):
    e = perfect(ev, miss_by_wait=np.full_like(ev.miss_by_wait, 0.5), rebooked=0.4)
    log = simulate([Plan(20, 9, 0)], e, config)
    assert log["missed"][0, 1] == pytest.approx(10)
    assert log["lost_visit"][0, 1] == pytest.approx(6)


def test_filling_gaps_gets_more_patients_seen(ev, config):
    log = simulate([Plan(2, 2, 0), Plan(2, 2, 0, fill_gaps=True)], ev, config)
    seen = log["seen_new"].sum(1) + log["seen_review"].sum(1)
    assert seen[1] > seen[0] * 1.15


def test_nobody_disappears_even_at_random(ev, config):
    log = simulate([Plan(2, 1, 5, True, True)] * 4, ev, config, np.random.default_rng(3))
    left = log["queue_new"][:, -1] + log["medicine"][:, -1] + log["active"][:, -1]
    gone = log["lost_visit"].sum(1) + log["unsuitable"].sum(1) + log["stopped"].sum(1)
    assert np.array_equal(log["arrived"].sum(1), left + gone)


def test_plans_do_not_affect_each_other(ev, config):
    a, b = Plan(2, 2, 15), Plan(4, 2, 4, True, True)
    together = simulate([a, b], ev, config)["active"]
    assert np.allclose(together[1], simulate([b], ev, config)["active"][0])


def test_cost_adds_up(ev, config):
    plan = Plan(4, 2, 4, True, True)
    log = simulate([plan], ev, config)
    assert monthly_cost([plan], log, config)[0] == pytest.approx(990_000 + log["texts"].sum() * 0.5 / (182 / 30.4))


def test_checks_refuse_a_broken_curve(ev, config, result):
    curve = ev.miss_by_wait.copy()
    curve[50] = 0
    with pytest.raises(checks.CheckFailed, match="longer wait"):
        checks.run(Evidence(**{**ev.__dict__, "miss_by_wait": curve}), config, result)
