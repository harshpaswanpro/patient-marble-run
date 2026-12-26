# Patient Marble Run

> **How should a clinic spend ₹10 lakh a month on its team?** Four doctors and no empty slots keep 2,069 patients. Two doctors and many coaches keep 1,312.

A weight-loss clinic has Rs 10 lakh a month for its team. How should it spend it, so that the most patients are still on treatment after 26 weeks?

**[Play it in 3D](https://harshpaswanpro.github.io/patient-marble-run/)**: the clinic is a wooden marble machine. Every marble is five patients. Hire doctors, packers and coaches, watch the queue fill up or spill over the table, ride along with a marble, and try to beat the planner.

![A tour of the page](assets/tour.gif)

## The problem

Subscription clinics lose patients in two places: before the first doctor visit, and in the first weeks of treatment. The easy plan is to hire enough doctors for the new sign-ups and spend the rest on support. It looks fine for two months. Then every patient comes back for a review every four weeks, and the reviews fill the doctors' day.

## What it found

| Team, both under Rs 10 lakh a month | On treatment after 26 weeks | Wait at the end |
|---|---|---|
| 2 doctors, 2 packers, 15 coaches | 1,312 | 54 days |
| **4 doctors, 2 packers, 4 coaches, slots filled, texts sent** | **2,069** | **4 days** |

- **Reviews take over.** They are 75% of the doctors' visits by the sixth month, even with the better team. With two doctors, the wait passes a week on day 70.
- **Filling missed slots is the best cheap fix.** With four doctors, 1,874 patients stay. Texts alone make it 1,904. Booking extra visits to cover absences makes it 2,061.
- **The choice holds up.** With 25% more or fewer sign-ups, weaker or stronger coaching, and half as many missed visits, the chosen team stayed within 0.3% of the best one in all 18 cases.

![Patients and waits for both teams](assets/patients.png)

The most sign-ups a day that keep the wait at three days or less for all 26 weeks:

| Doctors | As usual | With texts and filled slots |
|---|---|---|
| 1 | 3 | 4 |
| 2 | 7 | 9 |
| 3 | 11 | 14 |
| 4 | 15 | 19 |
| 5 | 19 | 24 |
| 6 | 22 | 29 |

## A trap in the data

In 83,143 real clinic visits by adults, people who got a text reminder missed 27% of their visits. People without one missed 16%. Stopping the texts looks like the right call.

It is not. The clinics only sent texts for visits booked days ahead, and long waits are what people miss. Among people of the same age who waited equally long, those with a text missed 17% fewer.

![Reminders, before and after comparing like with like](assets/reminders.png)

These are records, not an experiment, so the Excel pack includes a plan for a fair test: 1,384 people in each half.

## The operations pack

[`reports/operations_pack.xlsx`](reports/operations_pack.xlsx) opens in Excel or Google Sheets:

- **Doctors needed**: type today's numbers and get the answer
- **Weekly scorecard**: eleven numbers every Monday. It works out the rates and says what to look at first
- **Routines**: drafts for a missed visit, empty slots, refills and first-weeks calls, each with an owner, a time limit and when to raise it
- **Reminder test**: the plan, and a calculator for the result
- **Why they stopped**: a log that counts its own reasons

## How it works

1. **Evidence.** The chance of missing a visit comes from the clinic records, by days waited. The chance of stopping comes from a study of 125,474 US adults: 64.8% of those without type 2 diabetes stopped within a year and 84.4% within two. A smooth curve goes through both points.
2. **Simulate.** Every day, doctors see whoever has waited longest, packers send refills before first packs, coaches look after the newest patients, and some patients stop.
3. **Choose.** 80 teams that spend the whole budget are compared.
4. **Test.** The same rules run 300 times with every visit and every stop drawn at random. The better team won every time.
5. **Check.** 13 checks stop the run if anything does not add up, such as a patient who disappears. The page runs its own copy of the model, and it matches Python to six decimal places.

## What it does not show

- **It is a simulation, not a forecast for any company.** Pay, visits per doctor, packs per day and the effect of coaching are my assumptions, all in [`config.yml`](config.yml).
- The missed visits come from free public clinics in Brazil in 2016. People who pay for a video visit may miss fewer, which is why the test above also halves them.
- The stopping rates are from the United States, where insurance changes things. I found no such figures for India.
- A missed review does not make a patient stop in this model, and a late refill is counted but not punished. Both probably matter in real life.
- It counts who stays, not how well they do. Staying is not always right for a patient, and that decision belongs to them and their doctor.

## Run it

```
pip install -e ".[dev]"
marble run                                  # study, Excel pack, charts and page (about 15 seconds)
marble try 4 2 4 --reminders --fill-gaps    # what one team would achieve
pytest
```

Or `docker build -t marble . && docker run marble`. Tests run on every push with Python 3.11 and 3.13.

| Folder | What is in it |
|---|---|
| `src/marble` | The evidence, the model, the study, the Excel pack and the page |
| `data` | Two small summary tables, with [their source](data/README.md) |
| `reports` | The Excel pack and all results |
| `tests` | Small clinics with answers worked out by hand, and checks that this page quotes the current run |

## Credits

Clinic records by Joni Hoppen and Aquarela Analytics (CC BY-NC-SA 4.0). Stopping rates from Rodriguez et al., JAMA Network Open 2025 (CC BY). Code under the MIT licence.

Built by Harsh Paswan with AI assistance, as an independent project. It is not connected with any clinic or health company, and nothing here is medical advice.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.
