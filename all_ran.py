"""Did every part of this publish really run? (owner chat 2026-12-22, on a hint of the operators': "green means all of them ran".)

check.py, two_answers.py and guard.py judge whatever they are given: with half the pages missing they would say "0 problems" just the same.
This is the last step before the commit. It compares what was built with what the last commit holds and exits 1, so that nothing is published, when

  1. an address that is live has no page any more. A page that ends on purpose gets a line in research/retired-pages.json; build.py then writes a
     forward at the old address, so nothing is missing (this rule would have stopped the one that vanished on December 21);
  2. a page of content/ was not built;
  3. a built page is cut off (it does not end with </html>) or is empty;
  4. the lists guard.py reads (protected pages, locked openings) lost more than a tenth since the last run (private lists, on the Mac only);
  5. a finished page or file holds our own numbers or a word that is not for the public (public_words.py);
  6. a page that is live with a join button has none any more (2027-01-01: twelve pages lost theirs in a reading nobody watched, and guard.py counts the buttons of a
     paused link as there). Tried on the 277 publishes since December 20: it stops that one and one page that gave its button up on purpose. A page that shall have
     none gets a line in research/no-button.txt.

It says, without stopping, when the newest reading holds fewer than nine tenths of the stores of the reading before, and when the times stores give to report
missing cash back (claims.py) have not been read for three days or hold sentences a person has to look at.

  all_ran.py            against the last commit (HEAD); publish.sh and the cloud runs call it after the build
  all_ran.py --note     also remember the lengths of the private lists (publish.sh, once everything else has passed)
Undo: take its line out of publish.sh and the two workflow files.
"""
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import public_words

ROOT = Path(__file__).resolve().parent
DOCS, PRIVATE = ROOT / "docs", ROOT / "research" / "private"
NOTE = PRIVATE / "all-ran.json"


def live_before():
    """Every address the last commit answers at."""
    out = subprocess.run(["git", "ls-tree", "-r", "--name-only", "-z", "HEAD", "docs"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return {p[len("docs/"):] for p in out.split("\0") if p.endswith("index.html")}


def buttons_lost(now):
    """Pages of the last commit with a button to one of our links whose new page has none; a link that is only named in a comment or in a count is none."""
    out = subprocess.run(["git", "grep", "-l", "-E", 'href="/go/[a-z]+/"', "HEAD", "--", "docs/index.html", "docs/*/index.html"], cwd=ROOT, capture_output=True, text=True).stdout
    had = {l.split(":docs/", 1)[1] for l in out.splitlines() if ":docs/" in l and ":docs/go/" not in l}
    f = ROOT / "research" / "no-button.txt"
    fine = {l.split("#")[0].strip() for l in f.read_text().splitlines()} if f.exists() else set()
    return [p for p in sorted(had & now) if p[:-len("/index.html")] not in fine and not re.search(rb'href="/go/[a-z]+/"', (DOCS / p).read_bytes())]


def lists():
    n = {}
    for name in ("protected", "lock"):
        f = PRIVATE / f"{name}.json"
        if f.exists():
            n[name] = len(json.loads(f.read_text()))
    return n


def stores_read():
    """How many stores the last two readings hold: [(day, stores), ...], newest first."""
    f = ROOT / "research" / "rakuten-rates.csv"
    if not f.exists():
        return []
    days = Counter(r[0] for r in csv.reader(f.open()) if r and r[0][:2] == "20")
    return sorted(days.items(), reverse=True)[:2]


def moved():
    """[(site, stores with another rate than on the day before in the file, stores in both)] for the newest day of each reading"""
    out = []
    for site, name in (("Rakuten", "rakuten-rates.csv"), ("BeFrugal", "befrugal-rates.csv")):
        by = {}
        for r in csv.DictReader((ROOT / "research" / name).open()):
            by.setdefault(r["date"], {})[r["store"]] = r["rate"]
        days = sorted(by)[-2:]
        if len(days) == 2:
            old, new = by[days[0]], by[days[1]]
            both = [s for s in new if s in old]
            out.append((site, sum(old[s] != new[s] for s in both), len(both)))
    return out


def main():
    before = live_before()
    now = {str(p.relative_to(DOCS)) for p in DOCS.rglob("index.html")}
    bad = [f"no page any more at /{p[:-len('index.html')]}" for p in sorted(before - now)]
    sources = [p.stem for p in (ROOT / "content").glob("*.md")]
    bad += [f"content/{s}.md was not built" for s in sorted(sources) if f"{s}/index.html" not in now]
    for p in sorted(now):
        t = (DOCS / p).read_bytes()
        if not t.rstrip().endswith(b"</html>") or b"<title>" not in t:
            bad.append(f"cut off or empty: /{p[:-len('index.html')]} ({len(t)} bytes)")
    n, old = lists(), json.loads(NOTE.read_text()) if NOTE.exists() else {}
    bad += [f"the list {k}.json holds {n.get(k, 0)} pages, {old[k]} at the last publish" for k in old if n.get(k, 0) < 0.9 * old[k]]
    bad += public_words.find("docs")
    bad += [f"no join button any more on /{p[:-len('index.html')]} (on purpose? one line in research/no-button.txt)" for p in buttons_lost(now)]
    if bad:
        print(f"NOT ALL OF IT RAN, or something is not for the public: {len(bad)} thing(s); nothing published.")
        print("\n".join(" - " + b for b in bad[:20]) + (f"\n   and {len(bad) - 20} more" if len(bad) > 20 else ""))
        sys.exit(1)
    if "--note" in sys.argv and n:
        NOTE.write_text(json.dumps(n) + "\n")
    print(f"All of it ran: {len(before)} addresses live, {len(now)} built, none lost; all {len(sources)} pages of content/ built and whole"
          + (f"; {n.get('protected', 0)} protected and {n.get('lock', 0)} locked pages on the lists" if n else "") + ".")
    r = stores_read()
    if len(r) == 2 and r[0][1] < 0.9 * r[1][1]:
        print(f"NOTE: the reading of {r[0][0]} holds {r[0][1]} stores, the one before {r[1][1]}; the missing stores show their last reading.")
    try:   # owner 2026-12-23: a reading can be complete and wrong (BeFrugal, 5:20 AM: 236 of 324 stores too low for less than an hour)
        for site, n_, of in moved():
            if of and n_ > 0.2 * of:
                print(f"NOTE: {n_} of {of} stores have another rate at {site} than on the day before (an ordinary night: under 65). A sale, or a wrong reading? Open three of them by hand before anything is built on it.")
    except Exception as e:
        print("NOTE: the overnight moves could not be counted:", type(e).__name__)
    try:
        import claims
        from datetime import date, timedelta
        rows = list(claims.load().values())
        fresh, look = sum(x["read"] >= str(date.today() - timedelta(days=3)) for x in rows), [x["store"] for x in rows if x["days"] == "look"]
        if fresh < 0.9 * len(rows):
            print(f"NOTE: the time to report missing cash back was read in the last three days at {fresh} of {len(rows)} stores (claims.py; did Rakuten's page change?).")
        if look:
            print(f"NOTE: {len(look)} store(s) have a sentence about a time that nobody has looked at yet (claims.py): {', '.join(look[:8])}.")
    except Exception as e:
        print("NOTE: the times to report missing cash back could not be looked at:", type(e).__name__)
    try:
        import terms_seen
        wait = terms_seen.changed()
        if wait:
            print(f"NOTE: {len(wait)} store(s) changed their terms since a person compared our page with them (terms_seen.py): "
                  + "; ".join(f"{s} {'/' + p + '/ ' if p else ''}since {d}" for s, p, d in wait[:8]) + ". Read the new text, mend the page, then: terms_seen.py read \"<store>\" <page>")
    except Exception as e:
        print("NOTE: the stores' terms could not be compared:", type(e).__name__)
    try:
        import befrugal_terms
        new = befrugal_terms.changed()
        if new:
            print(f"NOTE: BeFrugal's terms are no longer the text our words were written from at {len(new)} store(s): " + ", ".join(f"{s} (since {d})" for s, d in new[:8])
                  + ". Read the box (befrugal_terms.py), mend the row in research/befrugal-not.csv: words, read_on and mark.")
    except Exception as e:
        print("NOTE: BeFrugal's terms could not be compared:", type(e).__name__)
    try:   # owner 2026-12-23: a page that tells what works instead of cash back must be read again on the day the store has some
        import extras_seen
        for store, page, was, now_ in extras_seen.turned():
            print(f"NOTE: {store} went from {was} to {now_} at Rakuten overnight: read /{page}/ as a visitor, its text was written for the other case.")
    except Exception as e:
        print("NOTE: stores that gained or lost their cash back could not be listed:", type(e).__name__)
    try:
        import amex_public
        for card, was, now, day, pages in amex_public.moved():
            print(f"NOTE: Amex's public page gave another {card} offer on {day}: {now}. Sentences typed by hand still say {was}, on {len(pages)} page(s), first: {', '.join(pages[:8])}. "
                  "Lines that fill themselves in are right already; mend the others, then change TYPED in amex_public.py.")
    except Exception as e:
        print("NOTE: the typed Amex offers could not be compared:", type(e).__name__)


if __name__ == "__main__":
    main()
