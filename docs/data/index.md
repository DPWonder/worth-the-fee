# Data files

Source: https://itsworththefee.com/data/
Publisher: Worth the Fee
License: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Credit as: Source: Worth the Fee (itsworththefee.com)

Updated: each morning, after the reading at about 5 AM Pacific; capital-one-shopping-rates.csv by hand, now and then.

| File | What it holds | Columns or fields | Newest reading |
|---|---|---|---|
| https://itsworththefee.com/data/befrugal-rates.csv | Every daily reading of the rate on BeFrugal's store pages. At most stores that is the rate for a new member's first order, usually on up to $120 of it; latest.json also gives the rate that every order earns. | date, store, rate | 2026-12-26 |
| https://itsworththefee.com/data/capital-one-shopping-rates.csv | Every daily reading of Capital One Shopping's headline rewards rate at the stores read there. | date, store, rate | 2026-12-14 |
| https://itsworththefee.com/data/card-offers.csv | Chase Sapphire welcome offers, by day. | date, card, source, points, spend, months | 2026-12-26 |
| https://itsworththefee.com/data/fsa-plans.json | For each FSA plan or plan company: which day counts for an online order by its own page, until when the money can be spent and claimed, for whom the rest moves into the next year; for each store, when it charges the card. | plans (which day, grace period, carryover, claims, page, day read), stores (charged, card, last day, page, day read) |  |
| https://itsworththefee.com/data/highs.json | Stores whose Rakuten rate today equals the highest recorded for them (at least 5 readings, and the rate has varied). | store, rate, days_read, first_seen, at_this_rate_since, page | 2026-12-26 |
| https://itsworththefee.com/data/latest.json | The newest reading of everything in one file. | rakuten_store_rates, rakuten_promotions, chase_sapphire_welcome_offers, befrugal_store_rates | 2026-12-26 |
| https://itsworththefee.com/data/movers.json | Stores whose Rakuten rate today differs from the reading before it. | store, from, to, direction, previous_reading, page | 2026-12-26 |
| https://itsworththefee.com/data/program-offers.csv | Sign-up and referral bonuses as each program's own public page states them, by day. | date, program, source_url, bonus_as_stated, condition_as_stated, note | 2026-12-26 |
| https://itsworththefee.com/data/rakuten-claims.json | For each store: how many days its Rakuten terms give to report missing cash back, what earns nothing there in our words, and its rate on each morning. | date_read, general_days, days, stores (rates, days, from, terms_read, not_earning, travel, page, same_morning) | 2026-12-26 |
| https://itsworththefee.com/data/rakuten-events.csv | The headline on Rakuten's promotions page, by day. | date, page, headline, stores_stated, ends, at10, at15, tracked | 2026-12-26 |
| https://itsworththefee.com/data/rakuten-rates.csv | Every daily reading of Rakuten's headline rate at every store. | date, store, rate | 2026-12-26 |
| https://itsworththefee.com/data/search.json |  | day, read, stores |  |
| https://itsworththefee.com/data/which-cash-back-site-pays-most-today.csv |  | store, read_on, rakuten, befrugal, capitaloneshopping, highest, page |  |
| https://itsworththefee.com/data/which-cash-back-site-pays-most-today.json |  | title, publisher, source, license, credit, read_on, note, stores |  |
