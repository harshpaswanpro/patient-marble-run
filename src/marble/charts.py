"""Two still charts for the README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, SOFT, GRID = "#2b2621", "#6f665c", "#e8e1d6"
TEAL, CORAL, BLUE = "#0f8a80", "#d9573b", "#3a68c4"


def _clean(ax) -> None:
    ax.set_facecolor("white")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0, colors=SOFT, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def patients(result: dict, path: Path) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4), dpi=150)
    weeks = [d / 7 for d in range(1, len(result["series"]["usual"]["active"]) + 1)]
    for name, colour, label in (("chosen", TEAL, "4 doctors, 4 coaches"), ("usual", CORAL, "2 doctors, 15 coaches")):
        for ax, key in ((a, "active"), (b, "wait")):
            line = result["series"][name][key]
            ax.plot(weeks, line, color=colour, linewidth=2)
            ax.annotate(label, (weeks[-1], line[-1]), xytext=(-6, 8), textcoords="offset points", ha="right", color=INK, fontsize=9)
    a.set_title("Patients on treatment", loc="left", color=INK, fontsize=11, fontweight="bold")
    b.set_title("Average wait to see a doctor, days", loc="left", color=INK, fontsize=11, fontweight="bold")
    for ax in (a, b):
        _clean(ax)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Weeks since opening", color=SOFT, fontsize=9)
    fig.text(0.01, 0.01, "Simulated. Both teams cost under Rs 10 lakh a month.", color=SOFT, fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def reminders(ev, path: Path) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.8), dpi=150, width_ratios=[1, 2.4], sharey=True)
    bars = a.bar(["No text", "Text"], [ev.raw_without * 100, ev.raw_with * 100], color=[CORAL, BLUE], width=0.5)
    a.bar_label(bars, fmt="%.0f%%", color=INK, fontsize=9, padding=3)
    a.set_title("Everyone together", loc="left", color=INK, fontsize=11, fontweight="bold")
    rows = [g for g in ev.groups if g["missed_reminded"] is not None]
    x = range(len(rows))
    b.bar([i - 0.19 for i in x], [g["missed"] * 100 for g in rows], 0.34, color=CORAL, label="No text")
    b.bar([i + 0.19 for i in x], [g["missed_reminded"] * 100 for g in rows], 0.34, color=BLUE, label="Text")
    b.set_xticks(list(x), [f"{g['from']} to {g['to']} days" for g in rows])
    b.set_title("People who waited equally long", loc="left", color=INK, fontsize=11, fontweight="bold")
    b.legend(frameon=False, fontsize=9, labelcolor=SOFT, loc="upper left", ncols=2)
    b.set_ylim(0, 44)
    for ax in (a, b):
        _clean(ax)
    a.set_ylabel("Visits missed, %", color=SOFT, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, facecolor="white", metadata={"Software": None})
    plt.close(fig)
