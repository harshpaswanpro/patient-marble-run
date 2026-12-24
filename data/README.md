# Data

| File | What it is |
|---|---|
| `missed_visits.csv` | Visits and missed visits by days waited, reminder and age band |
| `rebooked.csv` | Missed visits, and how many of those people booked again within 14 days |

Both are totals made from [Medical Appointment No Shows](https://www.kaggle.com/datasets/joniarroba/noshowappointments) by Joni Hoppen and Aquarela Analytics: 110,527 appointments at public clinics in Vitoria, Brazil, in 2016. Children, and five rows where the visit comes before the booking, are left out. No patient row is stored here.

The source is shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), so these two files are too. They are for non-commercial use.

To make them again, download the file from Kaggle and run `marble extract KaggleV2-May-2016.csv`.

The stopping rates in `config.yml` are two published figures from Rodriguez et al., [JAMA Network Open 2025;8(1):e2457349](https://jamanetwork.com/journals/jamanetworkopen/fullarticle/2829779) (CC BY).