#!/usr/bin/env python3
"""Does a promo code cost the cash back at a store? What the store's own Terms & Exclusions on Rakuten say about codes, for every store the morning reader opens anyway
(rates.py hands each page to see() and calls save() once at the end). Not one request more, and only the class goes out, never the store's wording: the way of giftcards.py.

  research/code-rules.csv   store,rule,read,since,how
      rule    "any"      an order with a code earns nothing, and the terms make no exception for the codes Rakuten itself lists
              "cancels"  a code that Rakuten does not list cancels the cash back
              "may"      a code that Rakuten does not list may cancel it
              "some"     only certain codes are named (a friend's code, a code of six digits), nothing about any other
              "none"     the terms say nothing about codes
              "?"        they speak of codes in words no rule here knows: a person has to read them, and until then the store is not counted and the page gives no answer for it
      read    the newest day the terms were read; since: the first day they said this
      how     "" the reader; "ours": from our own restatement (research/store-terms.csv), until the reader has seen the store's text

Why (owner, 2026-12-23): "promo code or cash back?" is asked of assistants, and nobody says at which stores the code costs the cash back. Our own rows knew 112 stores and not
Target, Ulta or Gap, whose pages here quote the rule. The first file was made from the 235 texts kept on this Mac (December 20 to 23) and the rows of 35 more stores; of the 77
stores with both, all agreed but HSN, whose row had left that line out. Nothing here can stop a reading: see() and save() never raise. When many stores change at once, save()
keeps the file as it was and says so.

  coderules.py              how many stores in each class, what changed on the newest morning, and which a person has to read
  coderules.py <text file>  the class of a kept text (research/private/terms-raw/)"""
import csv
import datetime
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "code-rules.csv"
COLS = ["store", "rule", "read", "since", "how"]
RULES = ("any", "cancels", "may", "some", "none", "?")
_new = {}

_WORD = re.compile(r"\b(?:codes?|coupons?|vouchers? codes?)\b|\b(?:promotion|offer),? (?:offer |or )+discount\b", re.I)
# sentences with one of these words that are no rule about a shopper's code
_IDLE = re.compile(r"^to be safe\b|\bone coupon per order\b|\bgift cards? (?:&|and) coupons?\b|\bzip codes?\b", re.I)
_KIND = r"(?:coupons?|promo(?:tional)?|discount)(?:\s?/\s?(?:promo(?:tional)?|coupons?))?(?:,? (?:promo(?:tional)? )?codes?)?"
_OUT = r"(?:not|are not|is not) (?:listed|found|provided) on (?:rakuten|this site)"
_GONE = r"(?:will void|voids\b|being void)"   # never "may void": that is a class of its own
_ANY = re.compile(rf"not available[^.]*\bwhen (?:a |any )?(?:coupon|promo(?:tional)?|discount) codes? (?:is|are) used|not available when combined with (?:coupon|promo(?:tional)?|discount) codes?"
                  rf"|orders placed (?:using|with) an? (?:coupon|promo(?:tional)?) code are not eligible|use of {_KIND} {_GONE}|codes and membership discounts (?:are )?not allowed"
                  r"|not available if [^.]*\bdiscount codes?\b[^.]* are used", re.I)
_CANCELS = re.compile(rf"{_OUT}[^.]*{_GONE}|only {_KIND} found on rakuten are eligible|not (?:available|eligible)[^.]*\bcodes? {_OUT}|additional promotion,? offer or discount", re.I)
_MAY = re.compile(rf"{_OUT}[^.]*\b(?:may|can|could|might) void", re.I)
# certain codes named on their own: a friend's code, codes with certain letters, a code of six digits, what somebody bought at Groupon
_SOME = re.compile(r"refer-?a-?friend coupon codes|referral codes?|\b6-digit numeric|codes? (?:containing|that begin with)|payment codes", re.I)


def plain(text):
    """The terms as sentences, without their markup."""
    t = re.sub(r"<br\s*/?>|</?(?:p|li|ul|ol|div)[^>]*>", " . ", text, flags=re.I)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(t))).replace("\u00a0", " ")
    t = re.sub(r"(?<=back)\.(?=[A-Z])", ". ", t)   # Aerie: "... will void Cash Back.American Eagle purchases ..."
    return [s.strip(" .") for s in re.split(r"\s\.(?=\s)|(?<=[.!?;])\s+(?=[A-Z])", t) if s.strip(" .")]


def classify(text):
    """The class of a store's terms, see above. The strictest rule wins; a sentence about codes that fits none of them, in terms without any other rule, is "?"."""
    said = [s for s in plain(text) if _WORD.search(s) and not _IDLE.search(s)]
    if not said:
        return "none"
    for rule, words in (("any", _ANY), ("cancels", _CANCELS), ("may", _MAY), ("some", _SOME)):
        if any(words.search(s) for s in said):
            return rule
    return "?"


def ours(items):
    """The class of our own restatement (the items of a row in research/store-terms.csv)."""
    said = [s for s in items if re.search(r"\b(?:codes?|coupons?)\b|another promotion or discount", s, re.I)]
    for rule, words in (("any", r"using any coupon code|orders placed with a coupon or promotional code earn nothing|not allowed with cash back|\ba discount code or\b"),
                        ("cancels", r"(?:not listed|not found) on rakuten (?:voids|earns? nothing)|another promotion or discount"),
                        ("may", r"\b(?:may|can) void"), ("some", r"refer-a-friend|referral code")):
        if any(re.search(words, s, re.I) for s in said):
            return rule
    return "?" if said else "none"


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
        known = [s for s in _new if s in all_ and not all_[s]["how"]]
        other = [s for s in known if all_[s]["rule"] != _new[s]]
        if len(other) > max(12, len(known) // 6):   # a store or two changes its terms; many at once is a new wording or a new page at Rakuten, and the counts stand in a page's first paragraph
            print(f"code rules not saved: {len(other)} of {len(known)} stores changed at once, a person has to look: {', '.join(other[:8])} ...")
            _new.clear()
            return 0
        for store, rule in _new.items():
            old = all_.get(store)
            all_[store] = {"store": store, "rule": rule, "read": day, "since": old["since"] if old and old["rule"] == rule else day, "how": ""}
        if n:
            write(all_)
        _new.clear()
        return n
    except Exception as e:
        print("code rules not saved:", type(e).__name__)
        return 0


if __name__ == "__main__":
    if sys.argv[1:]:
        for f in sys.argv[1:]:
            print(f"{Path(f).stem:24}", classify(Path(f).read_text().split("\n", 2)[2]))
        sys.exit()
    rows = load()
    last = max((r["read"] for r in rows.values()), default="")
    print(f"{len(rows)} stores, newest reading {last or 'none'}: " + ", ".join(f"{k} {sum(r['rule'] == k for r in rows.values())}" for k in RULES))
    print("new or changed that morning:", ", ".join(f"{s} ({r['rule']})" for s, r in rows.items() if r["since"] == last and r["read"] == last and not r["how"])[:1500] or "none")
    print("a person has to read:", ", ".join(s for s, r in rows.items() if r["rule"] == "?") or "none")
