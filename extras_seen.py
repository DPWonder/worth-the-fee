"""What this site's own readings say about one store's rate, as sentences that fill themselves in (owner 2026-12-23).

Until December 23, 2026 the morning job put a new dated sentence in front of the old ones on a store's page whenever its rate had moved.
Ten days later 46 pages told five or six old rates before the one thing a shopper needs, what earns nothing there. The newest rate has
stood at the top of every store page by itself since November (build.store_today), so the typed history goes and one sentence stays that is
counted from research/rakuten-rates.csv at every build:
  {{seen:Carter's}}     "On 25 of 30 mornings read since November 24, the rate was higher than on December 23, 2026 (2%): at most 20% (November 30), most recently 4% (December 18)."
  {{since:Carter's}}    the same behind a sentence that has just named the rate and its day: "It was higher on 25 of 30 mornings read since November 24: at most 20% (November 30), most recently 4% (December 18)."
  {{Rate:Carter's}}     "2%", "Up to 4%" or "No cash back", to begin a sentence with
  {{rateday:Carter's}}  the day of that store's newest reading, written out
  {{yes:Carter's}}      "Yes" while the newest reading shows a rate, else "No"
Only a store that was never read (a typing error) stops the build; a store missing from one morning's reading keeps its last day, named."""
import re
import sys
from datetime import date

LAST = 60   # mornings that are counted, the newest ones


def _b():
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "RATE_HIST") and hasattr(m, "layout"):
        return m
    import build
    return build


def _val(rate):
    """(unit, number): 'Up to 8%' -> ('%', 8.0), '$5' -> ('$', 5.0), 'None' -> ('', 0.0), anything else -> None."""
    if rate == "None":
        return "", 0.0
    m = re.fullmatch(r"(?:[Uu]p to )?(\$?)([\d,]+(?:\.\d+)?)(%?)", rate.strip())
    return (m.group(1) or m.group(3), float(m.group(2).replace(",", ""))) if m and (m.group(1) or m.group(3)) else None


def _bare(rate):
    return re.sub(r"^[Uu]p to ", "", rate)


def _low(rate):
    return rate[0].lower() + rate[1:]


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _day(d, last):
    """A day in the year of the newest reading goes without its year."""
    return date.fromisoformat(d).strftime("%B %-d") if d[:4] == last[:4] else _long(d)


def history(store, where=""):
    h = _b().RATE_HIST.get(store)
    if not h:
        raise SystemExit(f"{{{{seen:{store}}}}} names a store that is not in the readings ({where})")
    return [(d, h[d]) for d in sorted(h)][-LAST:]


def sentence(rows, short=False):
    """One sentence about [(day, rate), ...], oldest first. short: it follows a sentence that has named the newest rate and its day."""
    n, (last, now) = len(rows), rows[-1]
    first, to = _day(rows[0][0], last), _long(last)
    if n == 1:
        return "That is this site's first reading of the store." if short else f"This site has read the rate once, on {to}."
    if len({r for _, r in rows}) == 1:
        if short:
            return f"There was none on any of {n} mornings read since {first}." if now == "None" else f"It was the same on all {n} mornings read since {first}."
        return (f"No cash back on any of {n} mornings read from {first} to {to}." if now == "None" else
                f"The rate was the same, {_low(now)}, on all {n} mornings read from {first} to {to}.")
    vals = [_val(r) for _, r in rows]
    units = {v[0] for v in vals if v and v[0]}
    if None in vals or len(units) > 1:          # a dollar amount is never set against a percentage
        moves = sum(1 for a, b in zip(rows, rows[1:]) if a[1] != b[1])
        return f"{'It' if short else 'The rate'} changed {'once' if moves == 1 else str(moves) + ' times'} over {n} mornings read from {first} to {to}."
    cur, top = vals[-1][1], max(v[1] for v in vals)
    above, below = sum(v[1] > cur for v in vals), sum(v[1] < cur for v in vals)
    peak = [(d, r) for (d, r), v in zip(rows, vals) if v[1] == top][-1]
    again = [(d, r) for (d, r), v in zip(rows, vals) if v[1] > cur][-1:]
    best = (f"at most {_bare(peak[1])}, last on {_day(peak[0], last)}" if not again or again[0][0] == peak[0] else
            f"at most {_bare(peak[1])} ({_day(peak[0], last)}), most recently {_bare(again[0][1])} ({_day(again[0][0], last)})")
    if "Up to" in peak[1] or (again and "Up to" in again[0][1]):   # the words "up to" belong to the reading: most items never earned it (owner 2026-12-23, second reader)
        best = (f"the highest was {_low(peak[1])}, last on {_day(peak[0], last)}" if not again or again[0][0] == peak[0] else
                f"the highest was {_low(peak[1])} ({_day(peak[0], last)}), the most recent {_low(again[0][1])} ({_day(again[0][0], last)})")
    if short:
        return (f"On {above} of {n} mornings read since {first} there was some: {best}." if now == "None" else
                f"It was higher on {above} of {n} mornings read since {first}: {best}." if above else
                f"It was lower on {below} of {n} mornings read since {first} and never higher.")
    if now == "None":
        return f"No cash back on {to}; on {above} of {n} mornings read since {first} there was some: {best}."
    if above:
        return f"On {above} of {n} mornings read since {first}, the rate was higher than on {to} ({_low(now)}): {best}."
    return f"On none of {n} mornings read since {first} was the rate higher than on {to} ({_low(now)}); on {below} it was lower."


def tokens(text, where=""):
    if not re.search(r"\{\{(?:seen|since|Rate|rateday|yes):", text):
        return text

    def one(m):
        rows = history(m.group(2).strip(), where)
        now = rows[-1][1]
        return {"seen": lambda: sentence(rows), "since": lambda: sentence(rows, True), "Rate": lambda: "No cash back" if now == "None" else now[0].upper() + now[1:],
                "rateday": lambda: _long(rows[-1][0]), "yes": lambda: "No" if now == "None" else "Yes"}[m.group(1)]()

    return re.sub(r"\{\{(seen|since|Rate|rateday|yes):([^{}|]+)\}\}", one, text)


def turned():
    """[(store, page, before, now)]: a store with a page of its own that had no cash back on the reading before the newest and has some now, or the
    other way round. Such a page says more than a figure can mend by itself ("what does work instead"), so all_ran.py names it."""
    b, out = _b(), []
    for store, h in b.RATE_HIST.items():
        days = sorted(h)
        if len(days) > 1 and (h[days[-1]] == "None") != (h[days[-2]] == "None") and b.page_slug(store) and (b.ROOT / "content" / (b.page_slug(store) + ".md")).exists():
            out.append((store, b.page_slug(store), h[days[-2]], h[days[-1]]))
    return sorted(out)
