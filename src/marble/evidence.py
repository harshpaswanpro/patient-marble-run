"""What the two public sources say: who misses a visit, and when people stop treatment."""

import csv
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FIRST_REMINDER_DAY = 3  # the clinics sent no text for visits booked less than three days ahead (two for a few)
EDGES = [1, 2, 4, 8, 15, 31, 61]  # wait groups in days


@dataclass(frozen=True)
class Evidence:
    miss_by_wait: np.ndarray  # chance of missing a visit, by days waited, with no reminder
    reminder_ratio: float
    reminder_low: float
    reminder_high: float
    raw_with: float
    raw_without: float
    rebooked: float
    adult_visits: int
    shape: float
    scale: float
    groups: list

    def miss(self, reminder: bool) -> np.ndarray:
        out = self.miss_by_wait.copy()
        if reminder:
            out[FIRST_REMINDER_DAY:] *= self.reminder_ratio
        return out

    def stopped_by(self, day: float) -> float:
        return 1 - math.exp(-((day / self.scale) ** self.shape))


def read_counts(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [{"wait": int(r["wait"]), "reminder": int(r["reminder"]), "age": r["age_band"], "visits": int(r["visits"]), "missed": int(r["missed"])} for r in csv.DictReader(f)]


def matched_ratio(rows: list[dict]) -> tuple[float, float, float]:
    """Mantel-Haenszel risk ratio: compare people with the same wait and age, then pool. 95% interval by Greenland-Robins."""
    cells: dict = {}
    for r in rows:
        if r["wait"] >= FIRST_REMINDER_DAY:
            cells.setdefault((r["wait"], r["age"]), {})[r["reminder"]] = (r["missed"], r["visits"])
    top = bottom = spread = 0.0
    for c in cells.values():
        if 0 not in c or 1 not in c:
            continue
        (a, n1), (b, n0) = c[1], c[0]
        n = n1 + n0
        top += a * n0 / n
        bottom += b * n1 / n
        spread += ((a + b) * n1 * n0 - a * b * n) / n**2
    ratio = top / bottom
    se = math.sqrt(spread / (top * bottom))
    return ratio, ratio * math.exp(-1.96 * se), ratio * math.exp(1.96 * se)


def miss_curve(rows: list[dict], days: int) -> tuple[np.ndarray, list]:
    """Missed share by wait with no reminder: group the days, never let it fall with a longer wait, join with straight lines."""
    groups = []
    for lo, hi in zip(EDGES, EDGES[1:], strict=False):
        pick = [r for r in rows if lo <= r["wait"] < hi]
        off = [r for r in pick if r["reminder"] == 0]
        on = [r for r in pick if r["reminder"] == 1]
        n = sum(r["visits"] for r in off)
        n_on = sum(r["visits"] for r in on)
        groups.append(
            {
                "from": lo,
                "to": hi - 1,
                "middle": sum(r["wait"] * r["visits"] for r in off) / n,
                "visits": n,
                "missed": sum(r["missed"] for r in off) / n,
                "visits_reminded": n_on,
                "missed_reminded": sum(r["missed"] for r in on) / n_on if n_on else None,
            }
        )
    level = np.maximum.accumulate([g["missed"] for g in groups])
    curve = np.interp(np.arange(days + 1), [g["middle"] for g in groups], level)
    return curve, groups


def stopping_curve(year1: float, year2: float) -> tuple[float, float]:
    """The Weibull curve through both published points. A shape below 1 means the risk is highest early on."""
    h1, h2 = -math.log(1 - year1), -math.log(1 - year2)
    shape = math.log(h2 / h1) / math.log(2)
    return shape, 365 / h1 ** (1 / shape)


def load(data: Path, config: dict) -> Evidence:
    rows = read_counts(data / "missed_visits.csv")
    ratio, low, high = matched_ratio(rows)
    curve, groups = miss_curve(rows, config["programme"]["days"] + 1)
    with (data / "rebooked.csv").open(encoding="utf-8") as f:
        again = next(csv.DictReader(f))
    shape, scale = stopping_curve(config["published"]["stopped_1_year"], config["published"]["stopped_2_years"])

    def raw(flag: int) -> float:
        pick = [r for r in rows if r["reminder"] == flag]
        return sum(r["missed"] for r in pick) / sum(r["visits"] for r in pick)

    return Evidence(curve, ratio, low, high, raw(1), raw(0), int(again["rebooked"]) / int(again["misses"]), sum(r["visits"] for r in rows), shape, scale, groups)
