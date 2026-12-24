"""Put the numbers into the page. One file, no libraries, works offline."""

import json
from importlib.resources import files
from pathlib import Path


def _short(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: _short(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_short(v) for v in value]
    return value


def build(result: dict, ev, config: dict, path: Path) -> None:
    data = {
        "miss": ev.miss_by_wait.tolist(),
        "ratio": ev.reminder_ratio,
        "ratioRange": [ev.reminder_low, ev.reminder_high],
        "raw": [_short(ev.raw_without), _short(ev.raw_with)],
        "rebooked": ev.rebooked,
        "shape": ev.shape,
        "scale": ev.scale,
        "groups": _short(ev.groups),
        "visits": ev.adult_visits,
        "programme": config["programme"],
        "team": config["team"],
        "cost": config["monthly_cost_rs"],
        "budget": config["study"]["budget_rs"],
        "teams": _short(result["teams"]),
        "chance": _short(result["chance"]),
        "safe": result["safe"],
        "teamsCompared": result["teams_compared"],
        # Kept in the page so it can prove its own copy of the model agrees with Python.
        "proof": {n: _short({k: s[k][6::7] for k in ("active", "wait", "queue")}) for n, s in result["series"].items()},
    }
    page = files("marble").joinpath("site.html").read_text(encoding="utf-8")
    mark = "/*DATA*/null"
    if page.count(mark) != 1:
        raise ValueError("the page template has lost its data mark")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page.replace(mark, json.dumps(data, separators=(",", ":")).replace("</", "<\\/")), encoding="utf-8", newline="\n")
