# ab-test-checkout

[![ci](https://github.com/ikodxd67/ab-test-checkout/actions/workflows/ci.yml/badge.svg)](https://github.com/ikodxd67/ab-test-checkout/actions/workflows/ci.yml)
· [Русская версия](README.ru.md)

An A/B test analysed end to end: raw event logs → SQL cleaning → statistics → a decision.
An online store replaces its three-step checkout (**A**) with a single page (**B**). Ship it?

**All data is synthetic**; the store does not exist. That is used on purpose: the true effect is known,
so the project can also check whether the analysis itself can be trusted.

## Answer

**Ship B.** Conversion rose from 40.9 % to 44.2 %.

| Metric | A | B | Difference | 95 % CI | p-value |
|---|---|---|---|---|---|
| **Conversion** (primary) | 40.9 % | 44.2 % | **+3.3 pp** | +1.9 … +4.6 | 0.000003 |
| Revenue per user, KZT | 5 162 | 5 555 | +393 | +109 … +677 | 0.007 |
| Cancellations among buyers (guardrail) | 6.0 % | 6.9 % | +0.9 pp | −0.1 … +1.97 | 0.08 |

The guardrail allowed at most +2 pp more cancellations. It passes, but barely, so cancellations need watching after the release.

![Funnel](docs/funnel.png)
![Effect by platform](docs/platforms.png)

The full reasoning is in [`analysis.ipynb`](analysis.ipynb) (in Russian, as are the chart labels).

## What is inside

- **A plan written before the data** — [`docs/design.md`](docs/design.md): hypothesis, metrics, sample size (9 490 per group), decision rule.
- **Dirty raw data.** Repeated assignment records, staff test accounts, users seen in both groups, duplicate events.
  Without cleaning, revenue would look **122 %** higher in B instead of 8 %. Tests check that the SQL recovers exactly what the generator put in.
- **Statistics written out by hand and tested against scipy** — z-test, Welch's t-test, SRM, CUPED, bootstrap, Holm correction.
- **The method checked by simulation.** 1 000 repeated experiments:

| Check | Expected | Got |
|---|---|---|
| False wins when there is no effect (A/A) | 5 % | 5.1 % |
| 95 % interval covers the true conversion effect | 95 % | 94.2 % |
| Power for conversion | — | 89.8 % |
| Power for revenue | — | 33.5 % |
| False wins when peeking every day for 14 days | — | 23.3 % |

- **An honest negative result.** CUPED narrowed the revenue interval by only 2.5 %: past spending is weakly correlated with future spending here (0.22).
- **Excel report** with live formulas and a sample-size calculator — [`reports/ab_report.xlsx`](reports/ab_report.xlsx).

## Run

Python 3.12, no Docker (Git Bash or Linux):

```bash
python -m venv .venv && source .venv/Scripts/activate   # Linux: .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
python -m abtest.generate      # data/*.csv, always the same (seed 42)
python -m pytest -q
jupyter nbconvert --to notebook --execute --inplace analysis.ipynb   # about 1.5 minutes
python -m abtest.excel
```

## Limits

- Real users are messier: here the effect does not change over time and people do not influence each other.
- Customers are followed for 7 days, so long-term effects are unknown.
- The platform split is exploratory: the test was not sized for it.
