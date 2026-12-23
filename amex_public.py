"""Reads, once a day, the welcome offer on American Express's two PUBLIC card pages (Platinum, Gold) and writes one line per card to
research/amex-public-offers.csv (owner review 2026-12-22: seven answers to "what is the offer right now?" were 6 to 17 days old).

A plain fetch does not see the offer, a script on the page fills it in, so our own headless browser opens each page once, signed out.
Never the referral page, never an account, no second try. A page that cannot be read, or reads oddly, writes no line, and the answers
keep the day of the last reading. build.py amex_tokens fills {{amexpub:day}}, {{amexpub:platinum}} and {{amexpub:gold}} from the newest line."""
import csv, glob, os, re, sys
from datetime import date
from pathlib import Path

OUT = Path(__file__).parent / "research" / "amex-public-offers.csv"
FIELDS = ["date", "card", "points", "spend", "months", "fee"]
PAGES = {"platinum": "https://www.americanexpress.com/us/credit-cards/card/platinum/",
         "gold": "https://www.americanexpress.com/us/credit-cards/card/gold-card/"}


def parse(t):
    t = re.sub(r"\s+", " ", t)
    fee = re.search(r"Annual Fee: \$([\d,]+)", t)
    m = re.search(r"welcome offer as high as ([\d,]{6,7}) Membership Rewards\W{0,3} ?points after you spend \$([\d,]+) in purchases "
                  r"on your new Card within the first (\d+) months", t, re.I)
    if not (fee and m):
        return None
    points, spend, months = m.group(1), m.group(2), m.group(3)
    ok = 10000 <= int(points.replace(",", "")) <= 500000 and int(spend.replace(",", "")) <= 50000 and int(months) <= 12
    return [points, spend, months, fee.group(1)] if ok else None


# The offer that sentences typed by hand carry (titles and first paragraphs, which no token may stand in). Changed only together with those pages.
TYPED = {"platinum": ["175,000", "12,000", "6", "895"], "gold": ["100,000", "8,000", "6", "325"]}


def moved():
    """[(card, typed, read, day, pages)] for each card whose newest public reading is no longer the typed offer: pages are the ones whose text still holds the old number of points
    beside the card's name. all_ran.py prints it at every publish (second reader, 2026-12-23)."""
    new = {}
    if OUT.exists():
        for r in csv.DictReader(OUT.open()):
            new[r["card"]] = r
    say = lambda x: f"{x[0]} points after ${x[1]} in {x[2]} months, ${x[3]} fee"
    out = []
    for card, was in TYPED.items():
        r = new.get(card)
        now = [str(r[k]) for k in ("points", "spend", "months", "fee")] if r else was
        if now != was:
            pages = [p.stem for p in sorted((Path(__file__).parent / "content").glob("*.md")) if was[0] in (x := p.read_text(encoding="utf-8")) and card in x.lower() and "amex" in p.stem]
            out.append((card, say(was), say(now), r["date"], pages))
    return out


def main():
    today = date.today().isoformat()
    have = {(r["date"], r["card"]) for r in csv.DictReader(OUT.open())} if OUT.exists() else set()
    todo = {c: u for c, u in PAGES.items() if (today, c) not in have}
    if not todo:
        print("Amex public offers: already read today")
        return 0
    from playwright.sync_api import sync_playwright
    exe = sorted(glob.glob(os.path.expanduser("~/Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))
    rows = []
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": exe[-1]} if exe else {}))
        for card, url in todo.items():
            pg = b.new_page()
            try:
                pg.goto(url, timeout=25000, wait_until="domcontentloaded")
                got = None
                for _ in range(12):   # the offer arrives a few seconds after the page
                    pg.wait_for_timeout(1000)
                    got = parse(pg.inner_text("body"))
                    if got:
                        break
                if got:
                    rows.append([today, card, *got])
            except Exception:
                pass
            pg.close()
        b.close()
    if rows:
        new = not OUT.exists()
        with OUT.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(FIELDS)
            w.writerows(rows)
    print(f"Amex public offers: {len(rows)} of {len(todo)} read")
    return 0 if len(rows) == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
