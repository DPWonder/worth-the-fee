# Worth the Fee

The site https://itsworththefee.com: cash back rates, sign-up bonuses and card fees, each with its source and the day it was read. Small and independent; not affiliated with Rakuten, BeFrugal, Capital One, American Express or Chase. Most pages have referral links that pay us, and each of them says so. The data files below hold none.

## Open data (CC BY 4.0)

Free to reuse with the credit "Source: Worth the Fee (itsworththefee.com)".

| File | What it holds | Since | Read |
|---|---|---|---|
| [`docs/data/rakuten-rates.csv`](docs/data/rakuten-rates.csv) | Rakuten's headline rate per store and day (`date,store,rate`) | 2026-11-24, about 500 stores since 2026-12-03 | every morning |
| [`docs/data/befrugal-rates.csv`](docs/data/befrugal-rates.csv) | BeFrugal's headline rate per store and day | 2026-12-01 | every morning |
| [`docs/data/capital-one-shopping-rates.csv`](docs/data/capital-one-shopping-rates.csv) | Capital One Shopping's headline rate per store and day | 2026-12-02 | by hand, now and then; the last day in the file is the newest |
| [`docs/data/which-cash-back-site-pays-most-today.csv`](docs/data/which-cash-back-site-pays-most-today.csv) ([JSON](docs/data/which-cash-back-site-pays-most-today.json)) | 100 stores side by side, and which site showed the highest rate | | rebuilt every morning; a site that was not read that day is marked in the row |
| [`docs/data/program-offers.csv`](docs/data/program-offers.csv) | Sign-up and referral bonuses as each program's own public page states them | 2026-12-01 | every morning; Capital One Shopping's by hand |
| [`docs/data/rakuten-events.csv`](docs/data/rakuten-events.csv) | The headline on Rakuten's promotions page, stores stated, end date | 2026-12-01 | every morning |
| [`docs/data/card-offers.csv`](docs/data/card-offers.csv) | Chase Sapphire welcome offers | 2026-12-01 | every morning |

- Rates are the headline rates a visitor who is not signed in sees at that hour. "Up to" is kept as written. A member's own rate can differ.
- Rakuten and BeFrugal pay cash; Capital One Shopping pays rewards that turn into gift cards.
- A store that is missing on a day was not on the list yet, or could not be read that day. "Highest" means highest since the first reading.
- The Rakuten file alone, for people who want just that: [DPWonder/rakuten-cash-back-rates](https://github.com/DPWonder/rakuten-cash-back-rates).

The same readings as pages: [which cash back site pays most today](https://itsworththefee.com/which-cash-back-site-pays-most-today/), [Rakuten's rate history](https://itsworththefee.com/rakuten-rate-history/), [all data files](https://itsworththefee.com/data/).

## A mistake? A question?

team@itsworththefee.com. How a fact gets onto a page, and how it is corrected: [how we check facts](https://itsworththefee.com/how-we-check-facts/).

## How it is built

`python3 -m venv .venv && .venv/bin/pip install markdown && .venv/bin/python build.py` writes the site into `docs/`, which GitHub Pages serves. Pages: `content/*.md`. Readings: `research/*.csv`. `check.py`, `two_answers.py`, `guard.py` and `all_ran.py` have to pass before anything is published.
