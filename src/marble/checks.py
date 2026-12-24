"""Stop the run when the data or the result does not add up."""

import numpy as np

from .evidence import Evidence
from .model import Plan, simulate


class CheckFailed(Exception):
    pass


def run(ev: Evidence, config: dict, result: dict) -> list[str]:
    passed = []

    def check(name: str, ok: bool) -> None:
        if not ok:
            raise CheckFailed(name)
        passed.append(name)

    published = config["published"]
    check("adult visits match the source file", ev.adult_visits == 83143)
    check("the stopping curve goes through the one-year figure", abs(ev.stopped_by(365) - published["stopped_1_year"]) < 1e-9)
    check("the stopping curve goes through the two-year figure", abs(ev.stopped_by(730) - published["stopped_2_years"]) < 1e-9)
    check("a longer wait never lowers the chance of a miss", bool(np.all(np.diff(ev.miss_by_wait) >= 0)))
    check("the reminder effect is clear of chance", ev.reminder_low < ev.reminder_ratio < ev.reminder_high < 1)
    check("the raw comparison points the wrong way", ev.raw_with > ev.raw_without)

    plans = [Plan(2, 2, 15), Plan(4, 2, 4, True, True), Plan(1, 1, 0), Plan(6, 1, 0, True, False)]
    for label, rng in (("on average", None), ("at random", np.random.default_rng(1))):
        log = simulate(plans, ev, config, rng)
        waiting = log["queue_new"][:, -1] + log["medicine"][:, -1]
        booked = log["arrived"].sum(1)
        placed = log["lost_visit"].sum(1) + log["unsuitable"].sum(1) + log["stopped"].sum(1) + log["active"][:, -1] + waiting
        check(f"every patient is accounted for ({label})", bool(np.allclose(booked, placed, atol=1e-6)))
        check(f"nothing goes below zero ({label})", all(bool(np.all(v >= -1e-9)) for v in log.values()))

    t = result["teams"]
    check("both teams cost no more than the budget", max(t["usual"]["cost_rs"], t["chosen"]["cost_rs"]) <= config["study"]["budget_rs"])
    check("the chosen team is the best of its own parts", t["chosen"]["active"] >= max(v["active"] for v in t.values()) - 1e-9)
    check("random runs agree with the averages", all(abs(c["mean"] / t[n]["active"] - 1) < 0.02 for c, n in zip(result["chance"], ("usual", "chosen"), strict=True)))
    return passed
