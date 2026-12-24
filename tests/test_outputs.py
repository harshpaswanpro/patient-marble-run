import json
import re

from openpyxl import load_workbook

from marble import checks, reports, site


def test_every_check_passes(ev, config, result):
    assert len(checks.run(ev, config, result)) == 13


def test_same_money_better_result(config, result):
    t = result["teams"]
    assert t["chosen"]["plan"]["doctors"] > t["usual"]["plan"]["doctors"]
    assert t["chosen"]["active"] > 1.5 * t["usual"]["active"]
    assert all(r["chosen"] > 0.99 * r["best"] for r in result["robust"])


def test_readme_quotes_this_run(root, ev, result):
    text = (root / "README.md").read_text(encoding="utf-8")
    t, last = result["teams"], result["teams"]["chosen"]["review_share_by_month"][-1]
    for name in ("usual", "chosen", "plain", "reminded", "filled"):
        assert f"{t[name]['active']:,.0f}" in text, name
    worst = min(r["chosen"] / r["best"] for r in result["robust"])
    quoted = [
        f"{last:.0%}",
        f"{ev.raw_with:.0%}",
        f"{ev.raw_without:.0%}",
        f"{1 - ev.reminder_ratio:.0%}",
        f"{result['pilot']['people_each']:,}",
        f"day {t['usual']['wait_over_week_from_day']}",
        f"within {1 - worst:.1%}",
    ]
    for q in quoted:
        assert q in text, q
    for row in result["safe"]:
        assert f"| {row['doctors']} | {row['plain']} | {row['with_fixes']} |" in text


def test_page_holds_this_run(tmp_path, ev, config, result):
    out = tmp_path / "docs" / "index.html"
    site.build(result, ev, config, out)
    page = out.read_text(encoding="utf-8")
    data = json.loads(re.search(r"const D=(.*?);\n", page).group(1))
    assert data["teams"]["chosen"]["active"] == round(result["teams"]["chosen"]["active"], 6)
    assert len(data["proof"]["usual"]["wait"]) == config["programme"]["days"] // 7
    assert not re.search(r"<(script|link|img)[^>]+(src|href)=", page)  # nothing is loaded from elsewhere


def test_published_page_is_up_to_date(root):
    template = (root / "src" / "marble" / "site.html").read_text(encoding="utf-8")
    before, after = template.split("/*DATA*/null")
    page = (root / "docs" / "index.html").read_text(encoding="utf-8")
    assert page.startswith(before) and page.endswith(after)


def test_workbook_is_ready_to_use(tmp_path, ev, config, result):
    path = tmp_path / "pack.xlsx"
    reports.workbook(result, ev, config, path)
    wb = load_workbook(path)
    assert wb.sheetnames == ["Doctors needed", "Weekly scorecard", "Routines", "Reminder test", "Why they stopped"]
    assert wb["Weekly scorecard"]["P6"].value.startswith("=IF(")
    first = path.read_bytes()
    reports.workbook(result, ev, config, path)
    assert path.read_bytes() == first
