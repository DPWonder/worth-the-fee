#!/usr/bin/env python3
"""How long a store gives a Rakuten member to report missing cash back. A store page on Rakuten carries the store's Terms & Exclusions in its page data, and the
morning reader (rates.py) opens that page anyway: it hands each one to see() and calls save() once at the end. Not one request more.

  research/claim-windows.csv   store,days,from,kind,read,since
      days    60; "" when the store's terms name no time (Rakuten's general 90 days hold); "?" when they name one that is not a plain number of days for every order;
              "look" when a sentence may be about it and nobody has looked yet (the page then says only that the store is not on the list yet)
      from    "order" (counted from the order date) or "month" (from the end of the month of the order)
      kind    "report": the order has to be reported by then; "research": it can only be looked into until then, so the report has to come earlier
      read    the newest day the terms were read; since: the first day they said this

Owner 2026-12-22: the page on missing cash back named Best Buy alone, while Nike, Lowe's, HP, Lenovo, iHerb and Backcountry set shorter times too. Only the number
goes out, never the store's wording. Nothing here can stop a reading: every step is wrapped, and a page without terms leaves the store as it was.

  claims.py                 what is known: how many stores, which give less than 90 days, which need a person's look
  claims.py <text file>...  the same reading of a kept text (research/private/terms-raw/), with the sentence each number was taken from"""
import csv
import datetime
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "claim-windows.csv"
COLS = ["store", "days", "from", "kind", "read", "since"]
_new = {}
_CLAIM = re.compile(r"missing[\s-]+cash[\s-]*back|\bresearch(ed)?\b|investigat|inquir", re.I)
_MAYBE = re.compile(r"\bmissing\b|\bclaim(s|ed)?\b|\breport(ed|ing)?\b|\bsubmit(ted)?\b|\bdisput|\brequest(s|ed)?\b|\bappeal|\bcontact|\bnotif|\bsupport\b|not (post|track|credit|appear)|\b(can ?not|can't|unable)\b", re.I)
_WORDS = "one|two|three|four|five|six|seven|ten|fourteen|fifteen|twenty|thirty|forty|forty-five|sixty|ninety"
_TIME = re.compile(rf"\b(\d{{1,3}}|{_WORDS})\)?\s*-?\s*((?:calendar\s+)?days?|(?:business|working)\s+days?|nights?|weeks?|months?|hours?)\b", re.I)
_NO = r"\b(can ?not|can't|not|unable|no longer)\b"
_LIMIT = re.compile(r"\b(must|only|please|have to|need to)\b.*\b(within|no(t)? later than)\b|\b(research|investigat)\w*\b.*\bfor up to\b|\bpast the order month\b|"
                    rf"\b(over|older than|more than)\b.*{_NO}|{_NO}.*\b(over|older than|more than)\b", re.I)   # a last day, never a waiting time
_WAIT = re.compile(r"\ballow|\bwait|\btakes?\b|\bbefore\b|\bafter\b|\bprocess|(can ?not|not) be (reported|submitted|requested|made)|\b(post|appear|pending|answered|resolved|completed|credited)\b", re.I)
_NOT_THE_ORDER = re.compile(r"night|trial|travel|stay|check-?out|deliver|ship|arriv|receipt|invoice|return|\btrip|flight|depart|rental|event|pick(ed|ing)?[ -]?up|install|fulfil|complet|activat", re.I)   # counted from something else
_LATE = re.compile(r"\b(not|n't)\s+(appear|post|track|show|be (added|credited|visible))\b.{0,80}\b(until|for)\b", re.I)   # "may not appear until up to 10 days after the purchase": it shows late, no last day
_NO_NUMBER = re.compile(r"\bby the (end|last day)\b|\bsame (calendar )?month\b|\bwithin (a|an|the)\b", re.I)   # a time without a number: a person looks


def window(text):
    """(days, from, kind, sentence) of a store's terms, see above. Two different times, a time not in days, a waiting time or one counted from something else than
    the order: "?". (Second reader, 2026-12-22: "allow 30 days before reporting" had been taken for a last day.)"""
    found, maybe = [], []
    for s in re.split(r"(?<=[.!;])\s+|<br\s*/?>|</?(?:p|li|ul|ol|div)[^>]*>|[\r\n\u2022|]+", re.sub(r"[ \t\u00a0]+", " ", text), flags=re.I):
        s = re.sub(r"<[^>]+>|\s+", " ", s or "").strip()
        s = re.sub(r"\s+", " ", s)
        times = _TIME.findall(s)
        if _LATE.search(s) and not _CLAIM.search(s):
            continue
        if not times or not _CLAIM.search(s):
            maybe += [s] if (times and _MAYBE.search(s)) or (_CLAIM.search(s) and _NO_NUMBER.search(s)) else []
            continue
        kind = "research" if re.search(r"research|investigat", s, re.I) and not re.search(r"report|submit|must be made", s, re.I) else "report"
        plain = re.sub(r"(within (?:\w+ )?\(?\d+\)? (?:calendar )?days?) after\b", r"\1 of", s, flags=re.I)
        for n, unit in times:
            start = "month" if re.search(r"order\s+month|month\s+of\s+(the\s+|your\s+)?(order|purchase)", s, re.I) else "order" if re.search(r"\border|\bpurchase|\btransaction", s, re.I) else ""
            sure = (n.isdigit() and 7 <= int(n) <= 180 and re.search(r"^(calendar )?days?$", unit, re.I) and start and _LIMIT.search(plain)
                    and not _WAIT.search(plain) and not _NOT_THE_ORDER.search(s))
            found.append((str(int(n)) if sure else "?", start, kind, s))
    if not found:
        return ("look", "", "", " / ".join(maybe)) if maybe else ("", "", "", "")
    if len({f[:2] for f in found}) > 1 or found[0][0] == "?":
        return "?", "", "", " / ".join(f[3] for f in found)
    return found[0]


def see(store, page):
    """Keep what one store page says. Called by rates.fetch()."""
    try:
        m = re.search(r'"terms_body_text":"((?:[^"\\]|\\.)*)"', page)
        text = html.unescape(json.loads('"' + m.group(1) + '"')).strip() if m else ""
        if text:
            _new[store] = window(text)[:3]
    except Exception:
        pass


def load():
    """{store: row} of what is written down."""
    return {r["store"]: r for r in csv.DictReader(FILE.open(newline=""))} if FILE.exists() else {}


def save(day=None):
    """Write what see() has gathered. Never raises; returns how many stores were read."""
    try:
        day, all_, n = str(day or datetime.date.today()), load(), len(_new)
        for store, (days, start, kind) in _new.items():
            old = all_.get(store)
            same = old and (old["days"], old["from"]) == (days, start)
            all_[store] = {"store": store, "days": days, "from": start, "kind": kind, "read": day, "since": old["since"] if same else day}
        if n:
            tmp = FILE.with_suffix(".new")
            with tmp.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
                w.writeheader()
                w.writerows(all_[s] for s in sorted(all_, key=str.lower))
            tmp.replace(FILE)
        _new.clear()
        return n
    except Exception as e:
        print("claim windows not saved:", type(e).__name__)
        return 0


def main():
    if sys.argv[1:]:
        for f in sys.argv[1:]:
            d, start, kind, s = window(Path(f).read_text())
            print(f"{Path(f).stem:24} {d or '-':>4} {start:6} {kind:9} {s[:200]}")
        return
    rows = list(load().values())
    less = sorted((r for r in rows if r["days"].isdigit() and int(r["days"]) < 90), key=lambda r: (int(r["days"]), r["store"].lower()))
    print(f"{len(rows)} stores' terms read; less than 90 days at {len(less)}; to be looked at by a person: {', '.join(r['store'] + ' (' + r['days'] + ')' for r in rows if r['days'] in ('?', 'look')) or 'none'}")
    for r in less:
        print(f"  {r['days']:>3} days after the {'order month' if r['from'] == 'month' else 'order'}  {r['store']}  (read {r['read']}, so since {r['since']})")


if __name__ == "__main__":
    main()
