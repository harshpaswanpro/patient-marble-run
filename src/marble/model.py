"""The marble run: patients move day by day from booking to doctor, medicine and treatment.

One set of rules serves two uses. With no random generator it follows averages, so many plans are compared exactly.
With one, every visit and every stop is drawn at random, which shows how much a real month could differ.
"""

from dataclasses import dataclass

import numpy as np

from .evidence import Evidence


@dataclass(frozen=True)
class Plan:
    doctors: int
    packers: int
    coaches: int
    reminders: bool = False
    fill_gaps: bool = False  # book extra visits to cover the share who missed the day before


def fixed_cost(plan: Plan, config: dict) -> float:
    c = config["monthly_cost_rs"]
    return plan.doctors * c["doctor"] + plan.packers * c["packer"] + plan.coaches * c["coach"]


def simulate(plans: list[Plan], ev: Evidence, config: dict, rng: np.random.Generator | None = None) -> dict:
    prog, team = config["programme"], config["team"]
    days, cycle = prog["days"], prog["review_every_days"]
    n = len(plans)

    def draw(count: np.ndarray, chance) -> np.ndarray:
        return count * chance if rng is None else rng.binomial(count.astype(np.int64), np.broadcast_to(chance, count.shape)).astype(float)

    def col(name: str) -> np.ndarray:
        return np.array([getattr(p, name) for p in plans], dtype=float)

    slots, packs = col("doctors") * team["slots_per_doctor"], col("packers") * team["packs_per_packer"]
    calls = col("coaches") * team["patients_per_coach"]
    miss = np.stack([ev.miss(p.reminders) for p in plans])
    fill = col("fill_gaps")
    risk = 1 - np.exp((np.arange(days + 1) / ev.scale) ** ev.shape - (np.arange(1, days + 2) / ev.scale) ** ev.shape)

    # Queue for the doctor: one column a booking day, reviews ahead of new patients booked the same day.
    queue = np.zeros((n, 2 * days))
    medicine = np.zeros(n)  # approved, waiting for the first pack
    late = np.zeros(n)  # refills waiting to be packed
    on = np.zeros((n, days + 1))  # on treatment, by days since the first pack
    missed_share = np.zeros(n)
    keys = ["seen_new", "seen_review", "wait", "missed", "lost_visit", "unsuitable", "started", "stopped", "active", "queue", "medicine", "late", "coached", "texts", "overtime"]
    log = {k: np.zeros((n, days)) for k in keys}

    for t in range(days):
        arriving = np.full(n, float(prog["bookings_per_day"])) if rng is None else rng.poisson(prog["bookings_per_day"], n).astype(float)

        # 1. Doctors see whoever has waited longest. The earliest visit is the day after booking.
        room = np.floor(slots / (1 - fill * missed_share)) if rng is not None else slots / (1 - fill * missed_share)
        ahead = np.cumsum(queue, axis=1) - queue
        booked = np.clip(room[:, None] - ahead, 0, queue)
        queue -= booked
        waits = np.repeat(t - np.arange(days), 2)
        chance = np.where(waits > 0, miss[:, np.clip(waits, 0, days)], 0)
        absent = draw(booked, chance)
        came = booked - absent
        total = booked.sum(1)
        missed_share = np.divide(absent.sum(1), total, out=np.zeros(n), where=total > 0)
        back = draw(absent, ev.rebooked)
        new_seen, review_seen = came[:, 1::2].sum(1), came[:, 0::2].sum(1)
        approved = draw(new_seen, prog["approved"])

        # 2. Packers send refills first, then first packs.
        due = on[:, cycle : days + 1 : cycle].sum(1)
        late += due
        sent = np.minimum(late, packs)
        late -= sent
        first = np.minimum(medicine, packs - sent)
        medicine += approved - first

        # 3. Some patients stop each day. Coaches look after the newest patients, who are the likeliest to stop.
        before = np.cumsum(on, axis=1) - on
        cared = np.clip(calls[:, None] - before, 0, on)
        share = np.divide(cared, on, out=np.zeros_like(on), where=on > 0)
        gone = draw(on, risk * (1 - team["coach_effect"] * share))
        on -= gone
        coached = cared.sum(1)
        on[:, 1:] = on[:, :-1].copy()
        on[:, 0] = first

        # 4. New bookings, and visits booked again.
        queue[:, 2 * t] += back[:, 0::2].sum(1) + on[:, cycle : days + 1 : cycle].sum(1)
        queue[:, 2 * t + 1] += back[:, 1::2].sum(1) + arriving

        lost = (absent - back)[:, 1::2].sum(1)
        texts = np.where(col("reminders") > 0, np.where(waits >= 3, booked, 0).sum(1), 0)
        wait = np.divide((booked * waits).sum(1), total, out=np.zeros(n), where=total > 0)
        for k, v in zip(
            keys,
            [
                new_seen,
                review_seen,
                wait,
                absent.sum(1),
                lost,
                new_seen - approved,
                first,
                gone.sum(1),
                on.sum(1),
                queue.sum(1),
                medicine,
                late,
                coached,
                texts,
                np.maximum(came.sum(1) - slots, 0),
            ],
            strict=True,
        ):
            log[k][:, t] = v
        log.setdefault("arrived", np.zeros((n, days)))[:, t] = arriving
        log.setdefault("queue_new", np.zeros((n, days)))[:, t] = queue[:, 1::2].sum(1)
    return log


def monthly_cost(plans: list[Plan], log: dict, config: dict) -> np.ndarray:
    months = config["programme"]["days"] / 30.4
    return np.array([fixed_cost(p, config) for p in plans]) + log["texts"].sum(1) * config["monthly_cost_rs"]["text"] / months
