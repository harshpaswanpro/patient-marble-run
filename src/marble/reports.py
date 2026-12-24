"""The Excel pack an operations team would use on Monday morning."""

import datetime as dt
import zipfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HEAD = PatternFill("solid", fgColor="0F5F58")
TYPE = PatternFill("solid", fgColor="FFF6DC")
GOOD, BAD = PatternFill("solid", bgColor="CFEBDD"), PatternFill("solid", bgColor="F8CFC4")
STAMP = dt.datetime(2026, 12, 25)

SOPS = [
    (
        "Missed doctor visit",
        "A patient does not join within 10 minutes",
        "Care coordinator",
        [
            "Call once and send one message with a link to rebook",
            "Offer the first free slot, not the same time next week",
            "No answer: message again next morning, then after 3 days",
            "Mark the outcome in the tracker",
        ],
        "Same day",
        "Third miss in a row: ask the patient if they still want the programme",
    ),
    (
        "Fill tomorrow's empty slots",
        "Every day at 4 pm",
        "Scheduler",
        [
            "Read this week's missed share from the scorecard",
            "Book that many extra visits, up to one in three",
            "Put the extra visits next to slots with the longest waits",
            "Keep one doctor on call for the day everyone turns up",
        ],
        "By 6 pm",
        "Doctors run over time on 2 days in a week: book fewer extras",
    ),
    (
        "Refill due",
        "7 days before the last dose of a pack",
        "Pharmacy lead",
        ["Check that the doctor's review is done and the prescription is current", "Confirm the address by message", "Pack refills before first packs", "Send tracking"],
        "Packed 3 days before the last dose",
        "Review not done with 4 days left: ask the doctor for an earlier slot",
    ),
    (
        "First-weeks call",
        "Days 3, 10 and 24 after the first pack",
        "Coach",
        [
            "Ask how the last dose went and what was hard",
            "Go through the doctor's own advice sheet",
            "Book the next review during the call",
            "Note the reason if the patient wants to stop",
        ],
        "Within 24 hours of the due day",
        "Any symptom or medicine question goes to the doctor the same day. Coaches never advise on dose",
    ),
]


def _head(ws, row: int, names: list[str], widths: list[int]) -> None:
    for i, (n, w) in enumerate(zip(names, widths, strict=True), 1):
        c = ws.cell(row, i, n)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[row].height = 34


def _title(ws, text: str, note: str) -> None:
    ws["A1"], ws["A2"] = text, note
    ws["A1"].font, ws["A2"].font = Font(bold=True, size=15), Font(color="6F665C")
    ws.sheet_view.showGridLines = False


def _planner(ws, result: dict, ev, config: dict) -> None:
    _title(ws, "How many doctors do we need?", "Change the yellow cells. The simulator gives the full answer; this is the quick one.")
    t, chosen = config["team"], result["teams"]["chosen"]
    rows = [
        ("Sign-ups a day", config["programme"]["bookings_per_day"], True, "0"),
        ("Patients on treatment today", round(chosen["active"]), True, "#,##0"),
        ("Days between reviews", config["programme"]["review_every_days"], True, "0"),
        ("Share of visits missed", round(float(ev.miss_by_wait[3]), 2), True, "0%"),
        ("Share of missed visits booked again", round(ev.rebooked, 2), True, "0%"),
        ("Visits one doctor can hold a day", t["slots_per_doctor"], True, "0"),
        ("New-patient visits to book a day", "=B4/(1-B7*B8)", False, "0.0"),
        ("Reviews to book a day", "=B5/B6/(1-B7*B8)", False, "0.0"),
        ("Share of doctor time spent on reviews", "=B11/(B10+B11)", False, "0%"),
        ("Doctors needed if missed slots stay empty", "=ROUNDUP((B10+B11)/B9,0)", False, "0"),
        ("Doctors needed if missed slots are filled", "=ROUNDUP((B10+B11)*(1-B7)/B9,0)", False, "0"),
    ]
    for i, (label, value, typed, fmt) in enumerate(rows, 4):
        ws.cell(i, 1, label)
        c = ws.cell(i, 2, value)
        c.number_format = fmt
        if typed:
            c.fill = TYPE
        else:
            c.font = Font(bold=True)
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 46, 14


def _scorecard(ws) -> None:
    _title(ws, "Weekly scorecard", "Type the yellow columns every Monday. The rest fills itself. Limits are in row 4 and can be changed.")
    names = [
        "Week starting",
        "New sign-ups",
        "Visits booked",
        "Visits missed",
        "Reviews due",
        "Reviews done",
        "Average wait, days",
        "Packs due",
        "Packs late",
        "Patients at start of week",
        "Patients who stopped",
        "Missed share",
        "Reviews done, share",
        "Packs late, share",
        "Stopped, share",
        "Look at first",
    ]
    _head(ws, 5, names, [14, 10, 10, 10, 10, 10, 11, 10, 10, 13, 12, 10, 12, 11, 10, 30])
    ws["A4"] = "Limit"
    for col, v, f in (("G", 3, "0"), ("L", 0.25, "0%"), ("M", 0.9, "0%"), ("N", 0.05, "0%"), ("O", 0.035, "0.0%")):
        ws[f"{col}4"], ws[f"{col}4"].number_format, ws[f"{col}4"].fill = v, f, TYPE
    for r in range(6, 32):
        for c in range(1, 12):
            ws.cell(r, c).fill = TYPE
        ws.cell(r, 1).number_format = "d mmm yyyy"
        for col, top, low in (("L", "D", "C"), ("M", "F", "E"), ("N", "I", "H"), ("O", "K", "J")):
            ws[f"{col}{r}"] = f'=IF(N({low}{r})=0,"",{top}{r}/{low}{r})'
            ws[f"{col}{r}"].number_format = "0.0%" if col == "O" else "0%"
        ws[f"P{r}"] = (
            f'=IF(C{r}="","",IF(AND(G{r}<>"",G{r}>G$4),"Wait too long: fill gaps, add slots",'
            f'IF(AND(M{r}<>"",M{r}<M$4),"Reviews slipping",IF(AND(N{r}<>"",N{r}>N$4),"Packs late",'
            f'IF(AND(O{r}<>"",O{r}>O$4),"More people stopping than usual",IF(L{r}>L$4,"Too many missed visits","On track"))))))'
        )
    rng = "P6:P31"
    ws.conditional_formatting.add(rng, FormulaRule(formula=['$P6="On track"'], fill=GOOD))
    ws.conditional_formatting.add(rng, FormulaRule(formula=['AND($P6<>"",$P6<>"On track")'], fill=BAD))
    ws.freeze_panes = "B6"


def _sops(ws) -> None:
    _title(ws, "Four routines", "Drafts to try for two weeks, then correct with the people who do the work. Medical decisions always stay with the doctor.")
    _head(ws, 4, ["Routine", "Starts when", "Who", "Steps", "Time limit", "When to raise it"], [24, 30, 18, 62, 24, 46])
    for i, (name, when, who, steps, limit, raise_it) in enumerate(SOPS, 5):
        for c, v in enumerate((name, when, who, "\n".join(f"{n}. {s}" for n, s in enumerate(steps, 1)), limit, raise_it), 1):
            ws.cell(i, c, v).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(i, 1).font = Font(bold=True)
        ws.row_dimensions[i].height = 78


def _pilot(ws, pilot: dict) -> None:
    _title(ws, "Small test: do reminders work for our patients?", "The clinic records only suggest it. A fair test gives an answer.")
    plan = [
        ("Question", "Does a text the day before cut missed first visits?"),
        ("Who", f"New patients whose visit is 3 days or more away. The numbers below assume a wait of about {pilot['wait']} days"),
        ("How to split", "By computer at booking: half get the text, half do not"),
        ("Expected without a text", pilot["missed_without"]),
        ("Expected with a text", pilot["missed_with"]),
        ("People needed in each half", pilot["people_each"]),
        ("Stop early if", "Complaints about the texts, or doctors running over time"),
    ]
    for i, (a, b) in enumerate(plan, 4):
        ws.cell(i, 1, a).font = Font(bold=True)
        c = ws.cell(i, 2, b)
        c.alignment = Alignment(wrap_text=True, horizontal="left")
        if isinstance(b, float):
            c.number_format = "0%"
    ws["A13"] = "Result"
    ws["A13"].font = Font(bold=True, size=12)
    for i, h in enumerate(["", "People", "Missed", "Share"], 1):
        ws.cell(14, i, h).font = Font(bold=True)
    for r, name in ((15, "No text"), (16, "Text")):
        ws.cell(r, 1, name)
        ws.cell(r, 2).fill = ws.cell(r, 3).fill = TYPE
        ws[f"D{r}"] = f'=IF(N(B{r})=0,"",C{r}/B{r})'
        ws[f"D{r}"].number_format = "0.0%"
    ws["A17"] = "Answer"
    ws["B17"] = (
        '=IF(OR(N(B15)=0,N(B16)=0),"Fill in both rows",IF(C15+C16=0,"No misses yet",'
        "IF(ABS(D15-D16)/SQRT((C15+C16)/(B15+B16)*(1-(C15+C16)/(B15+B16))*(1/B15+1/B16))>=1.96,"
        'IF(D16<D15,"The text works: send it to everyone","The text makes it worse: stop"),"Not clear yet")))'
    )
    ws["B17"].font = Font(bold=True)
    for col, w in (("A", 30), ("B", 62), ("C", 12), ("D", 12)):
        ws.column_dimensions[col].width = w


def _reasons(ws) -> None:
    _title(ws, "Why did they stop?", "One line per patient who stops. Use a patient number, never a name.")
    _head(ws, 4, ["Date", "Patient number", "Week of treatment", "Main reason", "What would have kept them", "Passed to"], [14, 16, 14, 26, 50, 18])
    lists = {"D": "Cost,Side effects,Reached their goal,No visible result,Late medicine,Missed reviews,Other", "F": "Doctor,Coach,Pharmacy,Scheduler,Nobody"}
    for col, items in lists.items():
        dv = DataValidation(type="list", formula1=f'"{items}"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{col}5:{col}304")
    ws["H4"], ws["I4"] = "Reason", "Patients"
    for c in ("H4", "I4"):
        ws[c].font, ws[c].fill = Font(bold=True, color="FFFFFF"), HEAD
    for i, name in enumerate(lists["D"].split(","), 5):
        ws[f"H{i}"], ws[f"I{i}"] = name, f"=COUNTIF(D$5:D$304,H{i})"
    ws.column_dimensions["H"].width = 22
    ws.freeze_panes = "A5"


def workbook(result: dict, ev, config: dict, path: Path) -> None:
    wb = Workbook()
    _planner(wb.active, result, ev, config)
    wb.active.title = "Doctors needed"
    _scorecard(wb.create_sheet("Weekly scorecard"))
    _sops(wb.create_sheet("Routines"))
    _pilot(wb.create_sheet("Reminder test"), result["pilot"])
    _reasons(wb.create_sheet("Why they stopped"))
    wb.properties.creator, wb.properties.created, wb.properties.modified = "Harsh Paswan", STAMP, STAMP
    wb.save(path)
    _same_bytes(path)


def _same_bytes(path: Path) -> None:
    """Rewrite the archive with fixed dates, so the same input always gives the same file."""
    with zipfile.ZipFile(path) as z:
        parts = [(n, z.read(n)) for n in z.namelist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts:
            if name == "docProps/core.xml":
                head, _, tail = body.partition(b"<dcterms:modified")
                body = head + b'<dcterms:modified xsi:type="dcterms:W3CDTF">2026-12-25T00:00:00Z</dcterms:modified>' + tail.partition(b"</dcterms:modified>")[2]
            z.writestr(zipfile.ZipInfo(name, (2026, 12, 25, 0, 0, 0)), body, zipfile.ZIP_DEFLATED)
