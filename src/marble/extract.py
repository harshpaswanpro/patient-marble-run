"""Turn the raw appointment file into small summary tables. No patient row leaves this step."""

from pathlib import Path

import duckdb

CLEAN = """
create or replace table visits as
select PatientId as patient,
       ScheduledDay::timestamp as booked_at,
       AppointmentDay::timestamp::date as visit_day,
       date_diff('day', ScheduledDay::timestamp::date, AppointmentDay::timestamp::date) as wait,
       try_cast(Age as int) as age,
       SMS_received::int as reminder,
       ("No-show" = 'Yes')::int as missed
from raw
"""

COUNTS = """
select least(wait, 60) as wait, reminder,
       case when age < 30 then '18-29' when age < 45 then '30-44' when age < 60 then '45-59' else '60+' end as age_band,
       count(*) as visits, sum(missed)::int as missed
from visits where wait >= 0 and age >= 18
group by 1, 2, 3 order by 1, 2, 3
"""

# A missed visit counts as rebooked when the same person books again within 14 days.
# Only misses with 14 full days left before the last booking in the file are counted.
REBOOKED = """
with misses as (
    select distinct patient, visit_day from visits
    where missed = 1 and wait >= 0 and age >= 18
      and visit_day <= (select max(booked_at)::date - 14 from visits)
)
select count(*) as misses,
       count(*) filter (where exists (
           select 1 from visits v where v.patient = m.patient
             and v.booked_at::date between m.visit_day and m.visit_day + 14)) as rebooked
from misses m
"""


def extract(csv: Path, out: Path) -> dict:
    con = duckdb.connect()
    con.execute("create table raw as select * from read_csv(?, all_varchar = true)", [str(csv)])
    con.execute(CLEAN)
    out.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy ({COUNTS}) to '{(out / 'missed_visits.csv').as_posix()}' (header)")
    con.execute(f"copy ({REBOOKED}) to '{(out / 'rebooked.csv').as_posix()}' (header)")
    kept = con.execute("select count(*) filter (where wait >= 0 and age >= 18), count(*) from visits").fetchone()
    return {"adult_visits": kept[0], "raw_rows": kept[1]}
