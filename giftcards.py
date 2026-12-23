#!/usr/bin/env python3
"""Does an order paid with a gift card earn cash back at a store? What the store's own Terms & Exclusions on Rakuten say about it, for every store the morning reader opens
anyway (rates.py hands each page to see() and calls save() once at the end). Not one request more, and only the class goes out, never the store's wording.

  research/gift-card-rules.csv   store,rule,part,read,since,how
      rule    "pay"    what is paid with a gift card earns nothing: the terms name redeeming one, purchases made with one, or the part paid with one
              "named"  gift cards stand in the terms, but only as something bought, or in a bare list: what happens to an order paid with one is not said
              "none"   the terms do not mention gift cards
      part    for "pay": "part" (only the part paid with it), "order" (the words name purchases or orders), "" (redeeming is named, not how much)
      read    the newest day the terms were read; since: the first day they said this
      how     "" the reader; "ours": from our own restatement (research/store-terms.csv), until the reader has seen the store's text

Why (owner, 2026-12-23): after Christmas people hold gift cards. A new Rakuten member who pays the first $50 with one can miss the bonus, and 19 of our store pages said "one
order is enough" without a word about it, because our short notes had made one thing of buying a gift card and paying with one. A helper read 74 kept texts and proved the
wording of 80 more by their marks (terms_seen.py); this reader has to agree with every one of the 74 (research/private/gift_same.py). In doubt it says "named", never "pay".

  giftcards.py              how many stores in each class, and what changed on the newest morning
  giftcards.py <text file>  the class of a kept text (research/private/terms-raw/)"""
import csv
import datetime
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "gift-card-rules.csv"
COLS = ["store", "rule", "part", "read", "since", "how"]
# Rakuten's help page "Redeeming Cash Back for Gift Cards FAQ", read December 22, 2026: stores that pay nothing on the part paid with a gift card
HELP, HELP_READ = {"Athleta", "Best Buy", "CVS", "Dick's Sporting Goods", "Fanatics", "H&M", "Lowe's", "Marriott", "Old Navy", "Petco"}, "2026-12-22"
_new = {}
_CARD = r"(?:e-?\s?)?gift\s?(?:cards?|vouchers?|certificates?)"
_ANY = re.compile(_CARD, re.I)
_PART = re.compile(rf"\b(?:portion|part|amount|value)\b[^.;,]{{0,60}}\b(?:paid|covered|purchased)\b(?:\s+for)?\s+(?:with|by|using|via)\s+(?:an?\s+)?(?:[\w®™'’&-]+(?:\s+[\w®™'’&-]+){{0,3}}\s+(?:or|and)\s+)?(?:an?\s+)?{_CARD}", re.I)
_ORDER = re.compile(rf"\b(?:purchases?|orders?|transactions?|items?|bookings?)\s+(?:that\s+(?:are|were)\s+)?(?:made|paid(?:\s+for)?|placed|completed|purchased|bought)\s+(?:with|using|by|via)\s+(?:an?\s+)?{_CARD}|\b(?:customers?|members?|you)\s+(?:uses?|pays?\s+with|redeems?)\s+(?:an?\s+)?{_CARD}", re.I)
_REDEEM = re.compile(rf"\bredemptions?\s+of\s+(?:\w+\s+){{0,2}}{_CARD}|\b{_CARD}\s+redemptions?\b|\b(?:redeeming|redeemed)\s+(?:an?\s+)?{_CARD}|\b{_CARD}\s*(?:\(|,)?\s*(?:both\s+)?(?:purchased|bought)\s+(?:or|and)\s+redeemed", re.I)


def classify(text):
    """(rule, part) of a store's terms, see above."""
    t = re.sub(r"<br\s*/?>|</?(?:p|li|ul|ol|div)[^>]*>", " . ", text, flags=re.I)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(t))).replace("\u00a0", " ")
    if not _ANY.search(t):
        return "none", ""
    if _PART.search(t):
        return "pay", "part"
    if _ORDER.search(t):
        return "pay", "order"
    if _REDEEM.search(t):
        return "pay", ""
    return "named", ""


def see(store, page):
    """Keep what one store page says. Called by rates.fetch()."""
    try:
        m = re.search(r'"terms_body_text":"((?:[^"\\]|\\.)*)"', page)
        text = json.loads('"' + m.group(1) + '"').strip() if m else ""
        if text:
            _new[store] = classify(text)
    except Exception:
        pass


def load():
    return {r["store"]: r for r in csv.DictReader(FILE.open(newline=""))} if FILE.exists() else {}


def write(rows):
    tmp = FILE.with_suffix(".new")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows[s] for s in sorted(rows, key=str.lower))
    tmp.replace(FILE)


def save(day=None):
    """Write what see() has gathered. Never raises; returns how many stores were read."""
    try:
        day, all_, n = str(day or datetime.date.today()), load(), len(_new)
        for store, (rule, part) in _new.items():
            old = all_.get(store)
            same = old and (old["rule"], old["part"]) == (rule, part)
            all_[store] = {"store": store, "rule": rule, "part": part, "read": day, "since": old["since"] if same else day, "how": ""}
        if n:
            write(all_)
        _new.clear()
        return n
    except Exception as e:
        print("gift card rules not saved:", type(e).__name__)
        return 0


def rule(store, rows=None):
    """(rule, part, day read, "terms" | "help" | "both" | "ours"): Rakuten's help page counts where the store's own terms do not name paying. None for a store nobody has read."""
    r = (rows if rows is not None else load()).get(store)
    if store in HELP and not (r and r["rule"] == "pay"):
        return "pay", "part", HELP_READ, "help"
    if r and r["rule"] == "pay" and not r["part"] and store in HELP:
        return "pay", "part", HELP_READ, "both"   # the store's terms say that it earns nothing, the help page that this goes for the part
    return (r["rule"], r["part"], r["read"], r["how"] or "terms") if r else None


if __name__ == "__main__":
    if sys.argv[1:]:
        for f in sys.argv[1:]:
            print(f"{Path(f).stem:24}", *classify(Path(f).read_text().split("\n", 2)[2]))
        sys.exit()
    rows = load()
    last = max((r["read"] for r in rows.values()), default="")
    by = {k: sorted(s for s, r in rows.items() if r["rule"] == k) for k in ("pay", "named", "none")}
    print(f"{len(rows)} stores, newest reading {last or 'none'}: " + ", ".join(f"{k} {len(v)}" for k, v in by.items()))
    print("new or changed that morning:", ", ".join(f"{s} ({r['rule']})" for s, r in rows.items() if r["since"] == last and r["read"] == last and not r["how"])[:1500] or "none")
