# Worth the Fee

The site https://itsworththefee.com: cash back rates, sign-up bonuses and card fees, each with its source and the day it was read.

## Open data: daily cash back rates (CC BY 4.0)

Headline cash back rates read each morning on each site's own store pages, free to reuse with the credit "Source: Worth the Fee (itsworththefee.com)". No referral links in the files. Updated daily; the files below are always the newest.

| File | What | Since |
|---|---|---|
| [`docs/data/rakuten-rates.csv`](docs/data/rakuten-rates.csv) | Rakuten rate per store per day (`date,store,rate`) | 2026-11-24 |
| [`docs/data/befrugal-rates.csv`](docs/data/befrugal-rates.csv) | BeFrugal rate per store per day | 2026-12-01 |
| [`docs/data/capital-one-shopping-rates.csv`](docs/data/capital-one-shopping-rates.csv) | Capital One Shopping rate per store per day | 2026-12-02 |
| [`docs/data/which-cash-back-site-pays-most-today.csv`](docs/data/which-cash-back-site-pays-most-today.csv) ([JSON](docs/data/which-cash-back-site-pays-most-today.json)) | 100 stores read on all three the same day, and which pays most | daily |
| [`docs/data/rakuten-events.csv`](docs/data/rakuten-events.csv) | Rakuten sale events: headline, stores stated, end date | 2026-12-01 |

Read on the site: [which cash back site pays most at each store today](https://itsworththefee.com/which-cash-back-site-pays-most-today/), [Rakuten rate history](https://itsworththefee.com/rakuten-rate-history/). Rates are as shown on each site that morning; "Up to" rates are kept as written. Capital One Shopping pays Shopping Rewards, not cash.

- Build: `python3 -m venv .venv && .venv/bin/pip install markdown && .venv/bin/python build.py` (writes `docs/`, served by GitHub Pages).
- Pages: `content/*.md` (frontmatter: title, slug, description, cta, checked). Referral links: `links.json` (a link's optional `top` line is shown beside the first button on each page; when an offer check changes `offer`, re-check and re-date `top` too).
- Unpublished drafts: `drafts/`. Fact sheets behind the pages: `research/`.
- Visit counting: `analytics.html` (Google Analytics 4). Events: `referral_click` (button on a page), `referral_redirect` (the /go/ page).
- After adding pages: build, push, then ping IndexNow with the list in `urls.txt`.

Rules the referral programs set:
- Chase: fewer than 10 applications a month through the link, or Chase may pay nothing that month.
- Rakuten: link only on pages we own; no paid ads to it; nothing disparaging about Rakuten.
- Airbnb: referral links must not be published on commercial websites. Keep it off this site.
- Amex: sharing by email must use Amex's own "Refer by Email" form.
- Amex, public posting (read 2026-12-09): the US terms sit behind the cardmember login and were not read. Amex's UK terms forbid promoting the referral offer "to the public at large", naming blogs, search engines and sponsored ads ([UK terms](https://www.americanexpress.com/uk/legal/refer-a-friend/terms-and-conditions.html)); [NerdWallet](https://www.nerdwallet.com/article/credit-cards/american-express-refer-a-friend) describes the US program as sharing through Amex's own tools; [The Points Guy](https://thepointsguy.com/credit-cards/refer-friends-american-express-cards/) and [Finder](https://www.finder.com.au/credit-cards/american-express-credit-cards/your-guide-to-the-american-express-referral-program) say public sharing may break the terms. Until the US terms are read in the account, Amex is not listed in llms.txt's "Referral links" block and gets no new public placements; existing pages stay as they are.

## Add a referral link

1. `.venv/bin/python add_link.py` and answer five questions (key, name, link, what the reader gets, what you get).
2. To show it at the end of pages, add its key to the `cta:` line of those pages in `content/`.
3. `./publish.sh "Add <name> link"` checks every page, rebuilds, publishes and notifies search engines.

The link appears on `/offers/` and "How we earn" without step 2. Read the program's terms first: some (Airbnb) do not allow links on public websites.

## Program rules found 2026-11-24

- **TopCashback** (referral terms, section 7): a link on our own website needs a cookie notice, a Cookies page and a Privacy page (all in place: `analytics.html`, `/cookies/`, `/privacy/`); say we are in the Refer a Friend program and get a reward; no paid ads; never show the link beside any other TopCashback new-member incentive. Its general terms cap bonuses "earned through commercial means" at $5 per referral without written consent, so expect $5, not the advertised amount.
- **Chase checking refer-a-friend: back on the site 2026-12-03** on the owner's yes, after Chase's offer page stopped greeting visitors with the referrer's name. If a name ever shows on it again, move the entry back to `links.paused.json` the same day. ($50 per account opened, up to $500 a year.)
- **Ibotta: NOT on the site.** Its Terms of Use (section 6 and the conduct rules) bar publishing a referral code on a public website and any commercial use of the referral program; breach can close the account. Dom's code is for people he knows only.
