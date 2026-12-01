"""Reads the Chase Sapphire welcome offers once a day: the public page and this site's refer-a-friend page.
Writes one line per card and source to research/card-offers.csv. If a page cannot be read or the offer
sentence is not found, that line is simply not written; nothing is guessed."""
import csv, html, json, re, sys, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "research" / "card-offers.csv"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
FIELDS = ["date", "card", "source", "points", "spend", "months"]
PUBLIC = {
    "Chase Sapphire Preferred": "https://creditcards.chase.com/rewards-credit-cards/sapphire/preferred",
    "Chase Sapphire Reserve": "https://creditcards.chase.com/rewards-credit-cards/sapphire/reserve",
}
OFFER = re.compile(r"([\d]{2,3},000)\s+(?:bonus\s+)?points\s+after\s+you\s+spend\s+\$([\d,]+)\s+(?:on|in)\s+purchases\s+"
                   r"in\s+the\s+first\s+(\d+)\s+months", re.I)


def text(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            t = r.read(6_000_000).decode("utf-8", "ignore")
    except Exception:
        return ""
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


def first_offer(t, near=None):
    """The first full offer sentence, optionally the first one after the words in `near`."""
    if near:
        i = t.find(near)
        if i < 0:
            return None
        t = t[i:i + 4000]
    m = OFFER.search(t)
    return (m.group(1), "$" + m.group(2), m.group(3)) if m else None


def reserve_terms(t, points):
    """Spend and months for the Sapphire Reserve on the referral page: ("$6,000", "3"), or ("", "") when not found.
    Taken only from a full offer sentence that states the same points as the Reserve headline, has "Sapphire Reserve"
    as the nearest card name in the 250 characters before it, and is not the sentence already read for the Preferred."""
    marks = [i for i in (t.find("You’ve been referred!"), t.find("You've been referred!")) if i >= 0]
    pref = OFFER.search(t, min(marks)) if marks else None
    for m in OFFER.finditer(t):
        if m.group(1) != points or (pref and m.start() == pref.start()):
            continue
        before = t[max(0, m.start() - 250):m.start()]
        if before.rfind("Sapphire Reserve") > before.rfind("Sapphire Preferred"):
            return "$" + m.group(2), m.group(3)
    return "", ""


def read():
    rows, today = [], date.today().isoformat()
    for card, url in PUBLIC.items():
        o = first_offer(text(url))
        if o:
            rows.append([today, card, "public", *o])
    ref = json.load(open(ROOT / "links.json")).get("chase", {}).get("url")
    if ref:
        t = text(ref)
        o = first_offer(t, "You’ve been referred!") or first_offer(t, "You've been referred!")
        if o:
            rows.append([today, "Chase Sapphire Preferred", "referral", *o])
        m = re.search(r"Chase Sapphire Reserve\s+([\d]{2,3},000)\s+bonus points", t)
        if m:
            rows.append([today, "Chase Sapphire Reserve", "referral", m.group(1), *reserve_terms(t, m.group(1))])
    return rows


if __name__ == "__main__":
    rows = read()
    if "--test" in sys.argv:
        print(rows); sys.exit(0)
    if len(rows) < 2:
        sys.exit("Card offers not read today.")
    old = list(csv.reader(OUT.open())) if OUT.exists() else [FIELDS]
    today = date.today().isoformat()
    old = [r for r in old if r and r[0] != today]
    with OUT.open("w", newline="") as f:
        csv.writer(f).writerows(old + rows)
    print(f"{len(rows)} card offers read")
