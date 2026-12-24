"""Command line: marble extract | run | try"""

import argparse
import csv
import json
import logging
from pathlib import Path

import yaml

from . import charts, checks, evidence, extract, reports, site, study
from .model import Plan, monthly_cost, simulate

log = logging.getLogger("marble")


def load_config(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def write_teams(result: dict, path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["team", "doctors", "packers", "coaches", "reminders", "fill_gaps", "cost_rs_a_month", "on_treatment", "wait_days_at_the_end", "lost_before_a_doctor", "stopped"]
        )
        for name, t in result["teams"].items():
            p = t["plan"]
            numbers = [round(t[k], 1) for k in ("active", "wait_last", "lost_visit", "stopped")]
            w.writerow([name, p["doctors"], p["packers"], p["coaches"], int(p["reminders"]), int(p["fill_gaps"]), round(t["cost_rs"]), *numbers])


def build(root: Path, config: dict) -> dict:
    ev = evidence.load(root / "data", config)
    log.info("evidence: %s adult visits, reminders cut misses by %.0f%% at the same wait", f"{ev.adult_visits:,}", (1 - ev.reminder_ratio) * 100)
    result = study.run(ev, config)
    passed = checks.run(ev, config, result)
    log.info("checks: %d passed", len(passed))
    for folder in ("reports", "assets", "docs"):
        (root / folder).mkdir(exist_ok=True)
    (root / "reports" / "results.json").write_text(json.dumps(site._short({k: v for k, v in result.items() if k != "series"}), indent=1) + "\n", encoding="utf-8", newline="\n")
    write_teams(result, root / "reports" / "teams.csv")
    reports.workbook(result, ev, config, root / "reports" / "operations_pack.xlsx")
    charts.patients(result, root / "assets" / "patients.png")
    charts.reminders(ev, root / "assets" / "reminders.png")
    site.build(result, ev, config, root / "docs" / "index.html")
    a, b = result["teams"]["usual"], result["teams"]["chosen"]
    log.info("same budget: %.0f patients on treatment with the usual team, %.0f with the chosen one", a["active"], b["active"])
    return result


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="marble", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="project folder")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("extract", help="make the summary tables from the raw appointment file").add_argument("csv", type=Path)
    sub.add_parser("run", help="run the study and write the reports and the page")
    one = sub.add_parser("try", help="what one team would achieve")
    for name in ("doctors", "packers", "coaches"):
        one.add_argument(name, type=int)
    one.add_argument("--reminders", action="store_true")
    one.add_argument("--fill-gaps", action="store_true")
    args = parser.parse_args()

    if args.command == "extract":
        print(extract.extract(args.csv, args.root / "data"))
        return
    config = load_config(args.root / "config.yml")
    if args.command == "run":
        build(args.root, config)
        return
    if min(args.doctors, args.packers) < 1 or args.coaches < 0:
        parser.error("a team needs at least one doctor and one packer")
    plan = Plan(args.doctors, args.packers, args.coaches, args.reminders, args.fill_gaps)
    ev = evidence.load(args.root / "data", config)
    out = simulate([plan], ev, config)
    print(
        f"Rs {monthly_cost([plan], out, config)[0]:,.0f} a month: {out['active'][0, -1]:,.0f} on treatment after {config['programme']['days']} days, wait {out['wait'][0, -1]:.1f} days"
    )


if __name__ == "__main__":
    main()
