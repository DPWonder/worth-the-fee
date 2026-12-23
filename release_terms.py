"""Releases store pages by themselves, a few a day (owner chat 2026-12-20, the owner: "make sure this is fully automated to
compound traffic").

A store gets a page here once Rakuten's own exclusions for it have been read and restated in this site's words
(research/store-terms.csv; build.py release_store_pages()). On 12-20, 344 of the 512 stores read every morning had no page,
13 stores' restated terms sat in private "held" files from before the Dec 11 to 18 page freeze, and nothing had released a
store page since Dec 11. Store pages brought 211 landings in the 29 days to Dec 20 (18% of all visits), from 55 pages.

This script runs in publish.sh before the build. It keeps one private queue (research/private/store-terms-queue.csv,
columns store,read,short,items), filled the first time from the held files and after that by the morning run, and on each
publish moves rows from the queue into research/store-terms.csv, the highest rate in today's reading first, only as many as
the day's new-page limit still has room for (research/private/pages_today.py, 3 a day). Only a row that makes a new page is
moved: a store that already has a page here stays in the queue for the owner. It never stops a publish.
Undo: delete the moved rows from research/store-terms.csv and their slugs from research/store-page-release.json."""
import csv
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
PRIV = ROOT / "research" / "private"
QUEUE = PRIV / "store-terms-queue.csv"
TERMS = ROOT / "research" / "store-terms.csv"
COLS = ["store", "read", "short", "items"]


def rows_of(path):
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.reader(f):
            if len(r) >= 4 and r[0] != "store" and re.fullmatch(r"\d{4}-\d\d-\d\d", r[1].strip()):
                out.append([c.strip() for c in r[:4]])
    return out


def _read_more(known, b):
    """Owner review 2026-12-21: the day's rates are read by the cloud run, which has no private folder, so terms-raw/ stayed
    empty and the queue was running dry. Once a day, on this Mac, the reader opens the 3 highest-rate store pages that have
    no page, no queue row and no saved terms, one at a time, and keeps their terms text for the morning run to restate.
    Nothing is asked while the reader is stopped."""
    import time
    from datetime import date
    raw = PRIV / "terms-raw"
    mark = raw / ".read-on"
    if (ROOT / "research" / "rakuten-reader-stopped.txt").exists() or (mark.exists() and mark.read_text() == str(date.today())):
        return
    import rates
    want = []
    for s in rates.STORES:
        idx, rate = b.STORE_INDEX.get(s[0]), b.RATE_HIST.get(s[0], {}).get(b.RATE_DAY)
        slug = re.sub(r"[^a-z0-9]+", "-", s[0].lower()).strip("-")
        if s[2] or not idx or not rate or s[0] in known or idx[0] in known or b._has_content(idx[0]) or (raw / f"{slug}.txt").exists():
            continue
        n = b._pct(rate)
        if n:
            want.append((-n, s[0], s))
    raw.mkdir(parents=True, exist_ok=True)
    mark.write_text(str(date.today()))
    got = []
    for _, name, s in sorted(want)[:3]:
        if rates.fetch(s):
            got.append(name)
        time.sleep(3)
    print(f"release_terms.py: terms read for {', '.join(got) or 'no store'} (research/private/terms-raw/)")


def main():
    if not PRIV.exists() or not TERMS.exists():
        return
    if not QUEUE.exists():
        first = {}
        for f in sorted(glob.glob(str(PRIV / "held-store-terms-*.csv"))):
            for r in rows_of(f):
                first[r[0]] = r   # a later reading of the same store replaces the earlier one
        with QUEUE.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(COLS)
            w.writerows(first.values())
        print(f"release_terms.py: queue started with {len(first)} stores from the held files")
    # Owner 2026-12-21: stopped. In the 28 days to Dec 19 ChatGPT sent 113 visits to store pages: 106 to 34 pages written by hand, 5 to
    # the 85 this script and its template made. Another copy of the template brings nobody; the day's places go to pages holding a fact
    # nobody else has in one place. Undo: delete research/private/store-pages-stopped.txt.
    if (PRIV / "store-pages-stopped.txt").exists():
        print("release_terms.py: no new store pages (stopped 2026-12-21, see research/private/store-pages-stopped.txt)")
        return
    queue = rows_of(QUEUE)
    if not queue:
        print("release_terms.py: the queue is empty (the morning run adds three stores a day)")
        return
    out = subprocess.run([sys.executable, str(PRIV / "pages_today.py")], capture_output=True, text=True, cwd=ROOT).stdout
    m = re.search(r"(\d+) left of (\d+)", out)
    room = int(m.group(1)) if m else 0
    sys.path.insert(0, str(ROOT))
    import build as b
    have = {r[0] for r in rows_of(TERMS)}
    try:
        released = json.loads((ROOT / "research" / "store-page-release.json").read_text())
    except Exception:
        released = {}
    ready = []
    for r in queue:
        idx = b.STORE_INDEX.get(r[0])
        hist = b.RATE_HIST.get(r[0], {})
        if not idx or r[0] in have or idx[0] in released or b._has_content(idx[0]) or b.RATE_DAY not in hist:
            continue   # not tracked, already has terms or a page, or not read today
        n = b._pct(hist[b.RATE_DAY])
        ready.append((-(0.5 if n is None else n), r[0].lower(), r))
    if len(ready) < 9:
        _read_more({r[0] for r in queue} | have | set(released), b)
    move = [r for _, _, r in sorted(ready)[:max(0, room)]]
    if not move:
        print(f"release_terms.py: nothing released ({len(ready)} ready, room for {room} new pages today)")
        return
    with TERMS.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(move)
    moved = {r[0] for r in move}
    with QUEUE.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        w.writerows(r for r in queue if r[0] not in moved)
    print(f"release_terms.py: released {', '.join(sorted(moved))} ({len(ready) - len(move)} more ready, {len(queue) - len(move)} in the queue)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # never stops a publish
        print("release_terms.py did not run:", e)
