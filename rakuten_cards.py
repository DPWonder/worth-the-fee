"""Reads, once a day, Rakuten's public list of credit cards it pays cash back on for a new, approved account, and writes one
line per card to research/rakuten-card-offers.csv (owner chat 2026-12-21: Citi Double Cash stood at $255 against $50 before,
Bank of America Travel Rewards at $305 against $75; a person needs a Rakuten account to get it, and no page here said so).

One plain request: no sign-in, no referral link, no second try. Nothing is read while research/rakuten-reader-stopped.txt
exists (program_offers.text sees to that). If the list cannot be read, or reads oddly, no line is written that day and the
pages keep the date of the last reading. build.py card_tokens fills the pages from the newest day in the file."""
import csv, re, sys
from datetime import date
from pathlib import Path

import program_offers as po

OUT = Path(__file__).parent / "research" / "rakuten-card-offers.csv"
URL = "https://www.rakuten.com/banking-finance/credit-cards"
FIELDS = ["date", "card", "up_to", "amount", "was"]


def name(s):
    s = re.sub(r"[®™]", "", s)
    return re.sub(r"\s+", " ", re.sub(r"\s+(?:Credit )?Card$", "", s.strip())).strip()


def parse(t):
    a, z = t.find("Featured Cash Back on Credit Cards"), t.find("Top credit card offers")
    if a < 0 or z < a:
        return []
    part = t[a + len("Featured Cash Back on Credit Cards"):z]
    rows = re.findall(r"([A-Z][^$]*?) (Up to )?\$([\d,.]+) Cash Back(?: was \$([\d,.]+))?", part)
    got = [(name(n), "yes" if u else "", amt.replace(",", ""), was.replace(",", "")) for n, u, amt, was in rows]
    sane = all(3 < len(n) < 70 and 0 < float(amt) <= 1000 for n, _, amt, _ in got)
    return got if len(got) >= 5 and sane and len({g[0] for g in got}) == len(got) else []


def main():
    today = date.today().isoformat()
    if OUT.exists() and any(r["date"] == today for r in csv.DictReader(OUT.open())):
        print("Rakuten card offers: already read today")
        return 0
    got = parse(po.text(URL))
    if not got:
        print("Rakuten card offers: not read today")
        return 1
    new = not OUT.exists()
    with OUT.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(FIELDS)
        w.writerows([today, *g] for g in got)
    print(f"Rakuten card offers: {len(got)} cards read, {sum(1 for g in got if g[3])} with an earlier amount shown")
    return 0


if __name__ == "__main__":
    sys.exit(main())
