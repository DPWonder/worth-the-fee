"""Offers nobody has read for a while say so beside the button (owner chat 2026-12-30).

A cash back rate is read by a program every morning; most card and sign-up offers are read by a person, and some of them only now and then. Until
now the words beside such a button kept their amount and their day for as long as nobody came back. From now on the build adds one sentence once the
reading is older than LIMIT days, and takes it away by itself when a newer reading is written down. No amount, title, button or link changes.
The day is the one the text itself names first ("When checked on ...", "When read on ...", "On ... this referral page said"). A text without a day is left alone.
The one line on the Chase pages that gives figures without a day (build.chase_line_html) drops the figures after LINE_DAYS days.
Undo: ON = False."""
import re
from datetime import date, datetime

ON = True
LINE_DAYS = 7
# key in links.json: (days, whose page)
LIMIT = {"amex": (30, "Amex's"), "chase": (30, "Chase's"), "chasechecking": (30, "Chase's"), "fetch": (30, "Fetch's"), "topcashback": (30, "TopCashback's"),
         "capitaloneshopping": (30, "Capital One Shopping's"), "rakuten": (14, "Rakuten's"), "befrugal": (14, "BeFrugal's")}
DAY = re.compile(r"\b(?:checked on|read on|read|On) ((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4})\b")


def note(key, day, today=None):
    """The sentence for an offer last read on `day` (a date), or "" while the reading is young enough."""
    if not ON or key not in LIMIT or ((today or date.today()) - day).days <= LIMIT[key][0]:
        return ""
    n, whose = LIMIT[key]
    return f" That was more than {n} days ago, and offers change: go by the amount on {whose} own page."


def said(key, text, today=None):
    """`text` with the sentence behind it when the first day it names is too long ago."""
    m = DAY.search(text or "")
    return text + note(key, datetime.strptime(m[1], "%B %d, %Y").date(), today) if m else text


def mark(links):
    """The words beside every button, "top" and "offer", in memory only: links.json is not written and no address is touched."""
    for key in LIMIT:
        for part in ("top", "offer"):
            if links.get(key, {}).get(part):
                links[key][part] = said(key, links[key][part].rstrip())
