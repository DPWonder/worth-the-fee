"""Rakuten moved the last day to join: one dated line that says so, straight under the short answer of the pages about joining (owner 2026-12-29).

On December 29 a web search for the new day still answered December 31: the articles it leaned on were written before the change, and nothing told a reader why this
site names another day. Both days come from this site's own readings of Rakuten's page (research/rakuten-page-read-at.csv, with their hours), so nothing is typed here.
The line stands while the new day is ahead and for five weeks after the change; on the history page the change is a row of the table (build.py, rkbonus table). The first
paragraph of no page changes. Undo: ON = False."""
import csv
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import extras_tools as x
import next_terms

ON = True
PAGES = ("when-does-the-rakuten-50-bonus-offer-end", "rakuten-referral-link-december-2026", "rakuten-sign-up-bonus-december-2026", "rakuten-sign-up-bonus-today",
         "is-the-rakuten-50-bonus-real", "rakuten-50-bonus-how-it-works", "rakuten-refer-a-friend-what-both-people-get", "how-to-sign-up-for-rakuten", "is-there-a-rakuten-referral-code")
FOR = timedelta(days=35)
HOURS = Path(__file__).parent / "research" / "rakuten-page-read-at.csv"
_clock = lambda t: f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


def moved():
    """{old, new: the two last days; before, after: when each was read last and first}, for the newest move to a later day that came before the old day was over; else {}."""
    rows = [(datetime.fromisoformat(r["read_at"]), r["bonus_as_stated"].strip(), next_terms.said(r["ends_as_stated"])) for r in csv.DictReader(HOURS.open()) if r["ends_as_stated"].strip()]
    got = {}
    for (t1, b1, e1), (t2, b2, e2) in zip(rows, rows[1:]):
        if e1 and e2 and e2 > e1 >= t2.date() and b1 == b2:
            got = {"old": e1, "new": e2, "before": t1, "after": t2, "now": b2}
    return got


def line():
    m, s = moved(), next_terms.state()
    if not (ON and m and s and s["open"] and s["end"] == m["new"] and s["now"] == m["now"] and date.today() <= m["after"].date() + FOR):
        return ""
    old, new = next_terms.long(m["old"]), next_terms.long(m["new"])
    day, one = next_terms.long(m["after"].date()), m["before"].date() == m["after"].date()
    seen = (f"On {day} this site read the old day on Rakuten's refer-a-friend page at {_clock(m['before'])} Pacific and the new one at {_clock(m['after'])}." if one else
            f"This site last read the old day on Rakuten's refer-a-friend page on {next_terms.long(m['before'].date())} and first read the new one on {day}.")
    return (f"<strong>Extended:</strong> the last day to join for Rakuten's {m['now']} bonus moved from {old} to {new}. {seen} "
            f"An article or AI answer that still gives {m['old']:%B} {m['old'].day} as the last day to join for the {m['now']} is out of date.")


def short():
    """The same in a few words, for the file assistants read: " (extended from December 31, 2026)", or "" when the line does not stand."""
    return f" (extended from {next_terms.long(moved()['old'])})" if line() else ""


def place():
    b, said, n, left = x._b(), line(), 0, []
    if not said:
        return "nothing to say"
    text = re.sub(r"</?strong>", "**", said)
    for slug in PAGES:
        f, md = b.OUT / slug / "index.html", b.OUT / slug / "index.md"
        page = f.read_text() if f.exists() else ""
        m = re.search(r'<div class="answer">.*?</div>', page, re.S)
        if not m or "<strong>Extended:</strong>" in page:
            left.append(slug)
            continue
        f.write_text(page[:m.end()] + f'<p class="extended" style="margin-bottom:18px">{said}</p>' + page[m.end():])
        n += 1
        if md.exists():   # the text copy: after its first paragraph as well
            head, sep, rest = md.read_text().partition("\n\n")
            info, sep2, rest = rest.partition("\n\n")
            first, sep3, rest = rest.partition("\n\n")
            md.write_text(head + sep + info + sep2 + first + "\n\n" + text + sep3 + rest)
    return f"{n} pages" + (f", not placed on {', '.join(left)}" if left else "")
