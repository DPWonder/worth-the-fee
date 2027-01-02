"""Example sums on store pages say the day's rate when they use another one (owner 2027-01-01).

"What it comes to" works an order through at the rate seen when the page was written. At Lowe's, Ace Hardware, Adidas and Priceline no day stood beside it, so on January 1 the page said 1% at
the top and "$150 drill kit, 2%, $3.00" further down. The sums stay; one line under the heading gives the rate of the day, renewed every morning, and it is there only while that rate differs
from the highest one in the sums. A section that names its own day is left alone. Undo: ON = False."""
import re
from datetime import datetime

import extras_tools as x

ON = True
SKIP = {"rakuten-doordash-cash-back-how-it-works"}   # its sums are about Grubhub and Instacart
PART = re.compile(r"(?m)^(## What it comes to\n)(.*?)(?=^## |\Z)", re.S | re.M)
DATED = re.compile(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d|\{\{")


def _top(rate):
    n = re.search(r"([\d.]+)%", rate or "")
    return float(n[1]) if n else 0.0


def line(text, slug):
    if not ON or slug in SKIP or not re.fullmatch(r"rakuten-.+-cash-back-how-it-works", slug) or not (m := PART.search(text)):
        return text
    b = x._b()
    mine = [s for s in b.RATE_HIST if b.page_slug(s) == slug and b.RATE_HIST[s].get(str(b.RATE_DAY))]
    used = [float(p) for row in re.findall(r"(?m)^\|.*\|$", m[2]) for p in re.findall(r"\| *([\d.]+)% *\|", row)]
    if len(mine) != 1 or not used or DATED.search(m[2]):
        return text
    rate = b.RATE_HIST[mine[0]][str(b.RATE_DAY)]
    if _top(rate) == max(used):
        return text
    day = datetime.fromisoformat(str(b.RATE_DAY))
    said = "no cash back" if _top(rate) == 0 else rate[0].lower() + rate[1:] + " cash back"
    add = f"\nThese sums use rates from an earlier reading. On {day:%B} {day.day}, {day.year}, Rakuten's page for {mine[0]} showed {said}.\n"
    return text[:m.end(1)] + add + text[m.end(1):]
