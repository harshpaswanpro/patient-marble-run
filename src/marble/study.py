"""Ask the marble run the questions an operations team would ask."""

import copy
import math
from itertools import product

import numpy as np

from .evidence import Evidence
from .model import Plan, fixed_cost, monthly_cost, simulate

WAIT_LIMIT = 3  # days


def teams(budget: float, config: dict) -> list[Plan]:
    """Every mix of doctors and packers, with what is left spent on coaches. Coaches never make the result worse."""
    c = config["monthly_cost_rs"]
    room = budget - 0.005 * budget  # keeps half a percent for text messages
    out = []
    for doctors in range(1, int(room // c["doctor"]) + 1):
        for packers in range(1, 6):
            left = room - doctors * c["doctor"] - packers * c["packer"]
            if left >= 0:
                out += [Plan(doctors, packers, int(left // c["coach"]), r, f) for r, f in product((False, True), repeat=2)]
    return out


def on_treatment(plans: list[Plan], ev: Evidence, config: dict) -> np.ndarray:
    return simulate(plans, ev, config)["active"][:, -1]


def best_team(ev: Evidence, config: dict, budget: float) -> tuple[Plan, float]:
    plans = teams(budget, config)
    score = on_treatment(plans, ev, config)
    i = int(np.argmax(score))
    return plans[i], float(score[i])


def signup_team(config: dict, budget: float) -> Plan:
    """The easy mistake: enough doctors for the people signing up, and the rest of the money on coaches."""
    c = config["monthly_cost_rs"]
    doctors = math.ceil(config["programme"]["bookings_per_day"] / config["team"]["slots_per_doctor"])
    left = budget * 0.995 - doctors * c["doctor"] - 2 * c["packer"]
    return Plan(doctors, 2, int(left // c["coach"]))


def summary(plan: Plan, log: dict, i: int, config: dict) -> dict:
    days = config["programme"]["days"]
    wait = log["wait"][i]
    over = np.flatnonzero(wait > 7)
    seen = log["seen_new"][i] + log["seen_review"][i]
    months = [(m * 28, min((m + 1) * 28, days)) for m in range(6)]
    return {
        "plan": plan.__dict__,
        "cost_rs": float(monthly_cost([plan], {"texts": log["texts"][i : i + 1]}, config)[0]),
        "booked": float(log["arrived"][i].sum()),
        "active": float(log["active"][i, -1]),
        "started": float(log["started"][i].sum()),
        "stopped": float(log["stopped"][i].sum()),
        "lost_visit": float(log["lost_visit"][i].sum()),
        "unsuitable": float(log["unsuitable"][i].sum()),
        "queue": float(log["queue"][i, -1]),
        "queue_new": float(log["queue_new"][i, -1]),
        "medicine": float(log["medicine"][i, -1]),
        "wait_last": float(wait[-1]),
        "wait_over_week_from_day": int(over[0]) + 1 if len(over) else None,
        "review_share_by_month": [float(log["seen_review"][i, a:b].sum() / seen[a:b].sum()) for a, b in months],
    }


def changed(config: dict, **changes) -> dict:
    out = copy.deepcopy(config)
    for key, value in changes.items():
        section, name = key.split("__")
        out[section][name] = value
    return out


def softer_misses(ev: Evidence, factor: float) -> Evidence:
    return Evidence(**{**ev.__dict__, "miss_by_wait": ev.miss_by_wait * factor})


def robustness(chosen: Plan, usual: Plan, ev: Evidence, config: dict, budget: float) -> list[dict]:
    """Does the chosen team still do well if the assumptions are wrong?"""
    rows = []
    for signups, effect, misses in product((15, 20, 25), (0.05, 0.15, 0.25), (0.5, 1.0)):
        c = changed(config, programme__bookings_per_day=signups, team__coach_effect=effect)
        e = softer_misses(ev, misses)
        plans = teams(budget, c)
        score = on_treatment(plans + [chosen, usual], e, c)
        i = int(np.argmax(score[:-2]))
        rows.append(
            {
                "signups": signups,
                "coach_effect": effect,
                "misses": misses,
                "best_doctors": plans[i].doctors,
                "best": float(score[i]),
                "chosen": float(score[-2]),
                "usual": float(score[-1]),
            }
        )
    return rows


def safe_signups(ev: Evidence, config: dict, packers: int, coaches: int) -> list[dict]:
    """For each number of doctors, the most sign-ups a day that keeps the wait at three days or less for the whole half-year."""
    rows = []
    for doctors in range(1, 7):
        row = {"doctors": doctors}
        for fixes in (False, True):
            low, high = 1, 80
            while low < high:
                mid = (low + high + 1) // 2
                log = simulate([Plan(doctors, packers, coaches, fixes, fixes)], ev, changed(config, programme__bookings_per_day=mid))
                low, high = (mid, high) if log["wait"].max() <= WAIT_LIMIT else (low, mid - 1)
            row["with_fixes" if fixes else "plain"] = low
        rows.append(row)
    return rows


def next_money(chosen: Plan, ev: Evidence, config: dict) -> dict:
    """What the next Rs 2 lakh a month buys: one more doctor or that much coaching, for weak and strong coaching."""
    extra = config["monthly_cost_rs"]["doctor"]
    coaches = int(extra // config["monthly_cost_rs"]["coach"])
    doctor = Plan(chosen.doctors + 1, chosen.packers, chosen.coaches, chosen.reminders, chosen.fill_gaps)
    coach = Plan(chosen.doctors, chosen.packers, chosen.coaches + coaches, chosen.reminders, chosen.fill_gaps)
    rows = []
    for e in range(0, 41, 5):
        s = on_treatment([chosen, doctor, coach], ev, changed(config, team__coach_effect=e / 100))
        rows.append({"coach_effect": e / 100, "doctor": float(s[1] - s[0]), "coaches": float(s[2] - s[0])})
    return {"extra_coaches": coaches, "rows": rows}


def chance(plans: list[Plan], ev: Evidence, config: dict) -> list[dict]:
    """Play the half-year many times with every visit and every stop drawn at random."""
    runs, rng = config["study"]["runs"], np.random.default_rng(config["study"]["seed"])
    log = simulate([p for p in plans for _ in range(runs)], ev, config, rng)
    out = []
    for i in range(len(plans)):
        a = log["active"][i * runs : (i + 1) * runs, -1]
        out.append({"mean": float(a.mean()), "low": float(np.quantile(a, 0.05)), "high": float(np.quantile(a, 0.95))})
    first, last = (log["active"][i * runs : (i + 1) * runs, -1] for i in (0, len(plans) - 1))
    out[-1]["beats_first"] = float((last > first).mean())
    return out


def pilot(ev: Evidence, wait: int = 7) -> dict:
    """People needed in each half of a fair test of reminders: 5% two-sided, 80% power."""
    p0 = float(ev.miss_by_wait[wait])
    p1 = p0 * ev.reminder_ratio
    n = (1.959964 + 0.841621) ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / (p0 - p1) ** 2
    return {"wait": wait, "missed_without": p0, "missed_with": p1, "people_each": math.ceil(n)}


def run(ev: Evidence, config: dict) -> dict:
    budget = config["study"]["budget_rs"]
    chosen, _ = best_team(ev, config, budget)
    usual = signup_team(config, budget)
    usual_fixed = Plan(usual.doctors, usual.packers, usual.coaches, True, True)
    plain = Plan(chosen.doctors, chosen.packers, chosen.coaches)
    reminded = Plan(chosen.doctors, chosen.packers, chosen.coaches, True, False)
    filled = Plan(chosen.doctors, chosen.packers, chosen.coaches, False, True)
    plans = [usual, usual_fixed, plain, reminded, filled, chosen]
    log = simulate(plans, ev, config)
    names = ["usual", "usual_fixed", "plain", "reminded", "filled", "chosen"]
    by_budget = []
    for b in range(600_000, 1_600_001, 100_000):
        p, s = best_team(ev, config, b)
        by_budget.append({"budget": b, "plan": p.__dict__, "active": s, "cost": fixed_cost(p, config)})
    return {
        "teams": {n: summary(p, log, i, config) for i, (n, p) in enumerate(zip(names, plans, strict=True))},
        "series": {n: {k: log[k][i].tolist() for k in ("active", "wait", "queue", "seen_new", "seen_review")} for i, n in enumerate(names) if n in ("usual", "chosen")},
        "chance": chance([usual, chosen], ev, config),
        "robust": robustness(chosen, usual, ev, config, budget),
        "safe": safe_signups(ev, config, 4, 4),
        "next_money": next_money(chosen, ev, config),
        "budget": by_budget,
        "pilot": pilot(ev),
        "teams_compared": len(teams(budget, config)),
    }
