"""CLOSED since December 23, 2026: American Express's terms of service (section 16) bar programs from its pages, the public ones too. Nothing here opens a page any more.

It read the welcome offer on Amex's two public card pages (Platinum, Gold) on December 22 and 23 into research/amex-public-offers.csv. build.py amex_tokens still fills
{{amexpub:day}}, {{amexpub:platinum}} and {{amexpub:gold}} from the newest line there, so every page names the day of the last reading. A newer line comes only from a
person who looked, or from a source whose terms allow reading, and then the page names that source."""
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
    print("Amex: not opened. Its terms of service bar programs; the pages keep the day of the last reading.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
