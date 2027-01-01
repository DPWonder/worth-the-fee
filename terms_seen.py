#!/usr/bin/env python3
"""Do a store's terms on Rakuten still say what they said? The morning reader (rates.py) opens every store page anyway and hands it to see(); save() writes, once at the end,
one short mark per store, made from the text of its Terms & Exclusions. The mark says nothing about the words and never shows them: the same mark means the same text.

  research/terms-seen.csv   store,mark,since,last,mornings
      mark      "none": the page carried no terms; percentages and everything between angle brackets are left out of it, because rates move every day and the terms do not
      since     the first morning this text was seen; last: the newest; mornings: on how many it was seen
      A new text gets a new line; the lines before it stay as the record of when a store changed its terms.

  research/terms-read.csv   store,mark,read_on,page: the day a PERSON compared what we say about the store with the text, and the mark of that text
      {{terms:Store}} on a page prints the newest morning on which the terms were still that text. When they change the day stops, and all_ran.py names the page:
      then a person reads the new text, mends the page and runs "terms_seen.py read" again.

Owner 2026-12-23: the store pages say what earns nothing with the day a person read it ("terms read December 2"). That day grew older while the same text was opened again
every morning and nobody wrote down that it was the same. Nothing here can stop a reading, and not one request is added.

  terms_seen.py                          how many stores, which changed their terms on the newest morning, and which pages wait for a person
  terms_seen.py read "<store>" [page]    a person has compared the hand-written page, if there is one, and the store's row in research/store-terms.csv
                                         with the text kept on this Mac (research/private/terms-raw/, by rates.fetch)"""
import csv
import datetime
import hashlib
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "terms-seen.csv"
READ = ROOT / "research" / "terms-read.csv"
COLS = ["store", "mark", "since", "last", "mornings"]
READ_COLS = ["store", "mark", "read_on", "page"]
_new = {}


def mark(text):
    """Twelve characters that stand for a store's terms: spaces, capitals, markup and percentages do not count."""
    t = re.sub(r"<[^>]+>", " ", html.unescape(text))
    t = re.sub(r"\d+(?:\.\d+)?\s*%", "%", t)
    t = re.sub(r"\s+", " ", t).strip().lower()
    return hashlib.sha256(t.encode("utf-8")).hexdigest()[:12] if t else "none"


def see(store, page):
    """Keep the mark of one store page. Called by rates.fetch()."""
    try:
        m = re.search(r'"terms_body_text":"((?:[^"\\]|\\.)*)"', page)
        _new[store] = mark(json.loads('"' + m.group(1) + '"')) if m else "none"
    except Exception:
        pass


def load():
    """Every line written down, oldest first."""
    return list(csv.DictReader(FILE.open(newline=""))) if FILE.exists() else []


def now(rows=None):
    """{store: its newest line}."""
    out = {}
    for r in rows if rows is not None else load():
        if r["store"] not in out or r["since"] >= out[r["store"]]["since"]:
            out[r["store"]] = r
    return out


def save(day=None):
    """Write what see() has gathered. Never raises; returns how many stores were read."""
    try:
        day, rows, n = str(day or datetime.date.today()), load(), len(_new)
        cur = now(rows)
        moved = sum(1 for s, m in _new.items() if s in cur and cur[s]["mark"] != m)
        if moved > max(25, n * 0.3):   # so many at once is a page built differently, not a morning on which the stores rewrote their terms
            print(f"terms marks not saved: {moved} of {n} stores would have changed on one morning")
            _new.clear()
            return 0
        for store, m in _new.items():
            old = cur.get(store)
            if old and old["mark"] == m:
                if day > old["last"]:
                    old["last"], old["mornings"] = day, str(int(old["mornings"]) + 1)
            elif not old or day >= old["last"]:
                rows.append({"store": store, "mark": m, "since": day, "last": day, "mornings": "1"})
        if n:
            tmp = FILE.with_suffix(".new")
            with tmp.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
                w.writeheader()
                w.writerows(sorted(rows, key=lambda r: (r["store"].lower(), r["since"])))
            tmp.replace(FILE)
        _new.clear()
        return n
    except Exception as e:
        print("terms marks not saved:", type(e).__name__)
        return 0


def read():
    """{store: the line a person wrote by comparing}."""
    return {r["store"]: r for r in csv.DictReader(READ.open(newline=""))} if READ.exists() else {}


def day(store):
    """The newest morning on which the store's terms were still the text a person compared with our page."""
    r = read().get(store)
    if not r:
        raise SystemExit(f"{{{{terms:{store}}}}} names a store whose terms nobody has compared with its page (research/terms-read.csv)")
    return datetime.date.fromisoformat(max([r["read_on"]] + [x["last"] for x in load() if x["store"] == store and x["mark"] == r["mark"]]))


def tokens(text):
    """{{terms:Store}} -> December 23, 2026; {{terms:Store|Store|Store}} -> the oldest of their days, for a sentence about several stores"""
    return re.sub(r"\{\{terms:([^}]+)\}\}", lambda m: f"{min(day(s.strip()) for s in m.group(1).split('|')):%B %-d, %Y}", text) if "{{terms:" in text else text


def for_page(page):
    """The same day for a page's date line; None when nobody has compared it."""
    return next((day(s) for s, r in read().items() if r["page"] == page), None)


def pays_nothing():
    """Stores without cash back in Rakuten's newest reading: their pages carry no terms, so there is no new text to compare (owner 2027-01-01, Nike)."""
    try:
        rows = list(csv.DictReader((ROOT / "research" / "rakuten-rates.csv").open(newline="")))
        last = max(r["date"] for r in rows)
        return {r["store"] for r in rows if r["date"] == last and r["rate"] == "None"}
    except Exception:
        return set()


def changed():
    """Pages that wait for a person: the store's terms are no longer the text they were compared with. [(store, page, first morning of the new text)]"""
    cur, off = now(), pays_nothing()
    return [(s, r["page"], cur[s]["since"]) for s, r in sorted(read().items()) if s in cur and cur[s]["mark"] != r["mark"] and cur[s]["last"] >= r["read_on"]
            and not (cur[s]["mark"] == "none" and s in off)]


def compared(store, page=""):
    """A person has read the kept text beside our page and mended what differed."""
    raw = (ROOT / "research" / "private" / "terms-raw" / (re.sub(r"[^a-z0-9]+", "-", store.lower()).strip("-") + ".txt")).read_text().split("\n", 2)
    assert raw[0] == store and raw[1].startswith("read 20"), f"the kept text is not {store}'s"
    assert not page or (ROOT / "content" / f"{page}.md").exists(), f"no page {page}"
    rows = read()
    rows[store] = {"store": store, "mark": mark(raw[2]), "read_on": raw[1][5:].strip(), "page": page}
    tmp = READ.with_suffix(".new")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=READ_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows[s] for s in sorted(rows, key=str.lower))
    tmp.replace(READ)
    return rows[store]


if __name__ == "__main__":
    if sys.argv[1:2] == ["read"]:
        print(compared(*sys.argv[2:4]))
        sys.exit()
    all_ = load()
    cur, last = now(all_), max((r["last"] for r in all_), default="")
    moved = [s for s, r in cur.items() if r["since"] == last and any(x["store"] == s and x is not r for x in all_)]
    print(f"{len(cur)} stores' terms seen, newest morning {last or 'none'}; changed that morning: {', '.join(sorted(moved)) or 'none'}")
    print("compared with our pages: " + str(len(read())) + "; waiting for a person: " + ("; ".join(f"{s} ({'/' + p + '/, ' if p else ''}new text since {d})" for s, p, d in changed()) or "none"))
