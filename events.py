"""Reads Rakuten's public promotions page once a day: the headline of its first section as stated (for example
"10% Cash Back stores"), the store count stated next to it ("600+ Stores") and an end date if the page gives one.
Adds how many of the stores in today's line of research/rakuten-rates.csv are at 10% or more and at 15% or more.
Writes one line a day to research/rakuten-events.csv. If the page cannot be read or has no headline, no line is
written; a field that is not found is left empty. Nothing is guessed."""
import csv, html, json, re, sys, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "research" / "rakuten-events.csv"
RATES = ROOT / "research" / "rakuten-rates.csv"
PAGE = "https://www.rakuten.com/f/promotion"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
FIELDS = ["date", "page", "headline", "stores_stated", "ends", "at10", "at15", "tracked"]


def fetch(url):
    if "rakuten.com" in url and (ROOT / "research" / "rakuten-reader-stopped.txt").exists():
        return ""  # owner 2026-12-18: Rakuten refused the store reader; nothing reads rakuten.com until the owner clears it
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.read(8_000_000).decode("utf-8", "ignore")
    except Exception:
        return ""


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def jstr(s):
    try:
        return re.sub(r"\s+", " ", json.loads('"' + s + '"')).strip()
    except Exception:
        return ""


def event(raw):
    """(headline, stores stated, end date) from the promotions page. The headline is the page's first section heading.
    The store count and the end date are taken only from that same section's own data; otherwise they stay empty."""
    body = re.sub(r"<style.*?</style>", " ", raw, flags=re.S)
    heads = [clean(h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", body, re.S)]
    headline = heads[0] if heads else ""
    if not headline or len(headline) > 120:
        return "", "", ""
    stores, ends = "", ""
    for chunk in raw.split('"__typename":"DesignSystemTopic"')[1:]:
        m = re.search(r'"headline":"((?:[^"\\]|\\.)*)"', chunk)
        if not m or jstr(m.group(1)) != headline:
            continue
        s = re.search(r'"expansionLinkText":"((?:[^"\\]|\\.)*)"', chunk[:m.start()])
        if s and re.fullmatch(r"[\d,]+\+? Stores", jstr(s.group(1))):
            stores = jstr(s.group(1))
        e = re.match(r'.{0,200}?"expiration":(null|\{[^}]*?"expiresAt":"(\d{4}-\d\d-\d\d)T)', chunk, re.S)
        if e and e.group(2):
            ends = e.group(2)
        break
    return headline, stores, ends


def counts(today):
    """(stores at 10% or more, at 15% or more, stores read) from today's line in the rates file; empty if not read today."""
    if not RATES.exists():
        return "", "", ""
    pcts = []
    for r in csv.DictReader(RATES.open()):
        if r["date"] == today:
            m = re.fullmatch(r"(?:Up to )?([\d.]+)%", r["rate"])
            pcts.append(float(m.group(1)) if m else 0.0)
    if not pcts:
        return "", "", ""
    return sum(1 for p in pcts if p >= 10), sum(1 for p in pcts if p >= 15), len(pcts)


def read():
    today = date.today().isoformat()
    headline, stores, ends = event(fetch(PAGE))
    if not headline:
        return None
    return [today, PAGE, headline, stores, ends, *counts(today)]


if __name__ == "__main__":
    row = read()
    if "--test" in sys.argv:
        print(row); sys.exit(0)
    if not row:
        sys.exit("Rakuten promotions page not read today.")
    old = list(csv.reader(OUT.open())) if OUT.exists() else [FIELDS]
    old = [r for r in old if r and r[0] != row[0]]
    with OUT.open("w", newline="") as f:
        csv.writer(f).writerows(old + [row])
    print(f"Rakuten promotions page read: {row[2]}")
