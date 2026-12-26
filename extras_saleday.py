"""The last day of a cash back sale that Rakuten's own promotions page names (owner 2026-12-26: the after-Christmas sale stood on none of the pages people land on).
place() puts one dated line on the home page, on today's rates by store and on every store page whose rate that morning is at the sale's percentage or more. It needs a row of
research/rakuten-events.csv read this morning whose end is this same day and whose headline names a percentage, so it comes and goes by itself. Undo: ON = False."""
import csv
import html
import re
from datetime import date
from pathlib import Path

import extras_tools as x

ROOT = Path(__file__).parent
ON = True
SALE = "is-rakuten-having-a-sale-today"
AFTER = {"2026-12-26": "rakuten-christmas-cash-back-2026"}   # a page of its own for the day, where there is one


def sale(b):
    """(percent, day in words, page) when this morning's reading names today as the last day, else None."""
    rows = [r for r in csv.DictReader((ROOT / "research" / "rakuten-events.csv").open()) if r.get("headline")]
    if not ON or not rows or rows[-1]["date"] != b.RATE_DAY or rows[-1]["ends"] != b.RATE_DAY:
        return None
    m = re.search(r"(\d+)% Cash Back", rows[-1]["headline"])
    slug = AFTER.get(b.RATE_DAY, SALE)
    return (int(m[1]), date.fromisoformat(b.RATE_DAY).strftime("%B %-d, %Y"), slug if (b.OUT / slug / "index.html").exists() else SALE) if m else None


def at_sale(b, pct):
    return {s: h[b.RATE_DAY] for s, h in b.RATE_HIST.items() if b.RATE_DAY in h and float((re.search(r"([\d.]+)%", h[b.RATE_DAY] or "") or [0, 0])[1]) >= pct}


def place():
    b = x._b()
    v = sale(b)
    if not v:
        return "no sale ends today"
    pct, day, slug = v
    stores, done = at_sale(b, pct), 0
    link = f'<a href="{b.BASE}{slug}/">'
    head = f"<strong>{day} is the last day of Rakuten&#x27;s {pct}% cash back sale</strong>, says its promotions page."
    count = f"{len(stores)} of the {sum(b.RATE_DAY in h for h in b.RATE_HIST.values())} stores we read showed {pct}% or more that morning"
    f = b.OUT / "index.html"
    page = f.read_text()
    if "saleday" not in page and (m := re.search(r'<p class="lede"[^>]*>.*?</p>', page, re.S)):
        f.write_text(page[:m.end()] + f'<p class="saleday">{head} {count}: {link}which stores, and what earns nothing</a>.</p>' + page[m.end():])
        done += 1
    f = b.OUT / "rakuten-cash-back-rates-today-by-store" / "index.html"
    page = f.read_text()
    if "saleday" not in page and (m := re.search(r'<div class="answer">.*?</div>', page, re.S)):
        f.write_text(page[:m.end()] + f'<p class="saleday">{head} {count}: {link}the sale, store by store</a>.</p>' + page[m.end():])
        done += 1
    for s, rate in sorted(stores.items()):
        p = b.page_slug(s)
        f = b.OUT / p / "index.html" if p else None
        if not f or not f.exists():
            continue
        page = f.read_text()
        m = re.search(r'<div class="answer">.*?</div>', page, re.S)
        if not m or "saleday" in page:
            continue
        up = rate[0].lower() + rate[1:]
        f.write_text(page[:m.end()] + f'<p class="saleday">{head} {html.escape(s)} showed {up} that morning. New to Rakuten? Join first, then open the store from Rakuten: '
                     f'an order placed before you join earns nothing. {link}The sale, store by store</a>.</p>' + page[m.end():])
        done += 1
    return f"line on {done} pages, {len(stores)} stores at {pct}% or more"
