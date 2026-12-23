"""What BeFrugal pays on every order, and not only on a new member's first one (owner 2026-12-23).

BeFrugal's store pages show one rate. The "Cash Back Terms" box behind them often has two: "BeFrugal New Member" (the figure on the page: for the first BeFrugal order, at most
stores on up to $120 of it; where the store has several lines the box says "Maximum $6 extra Cash Back can be earned") and "Standard Rate" (every other order, and the rest of the first one). At some stores a "Plus Rate" holds for one day, for everybody, mostly on up to
$150 of an order. Rakuten's rate holds for every order at most stores (the exceptions in its terms: RK_SOME in build.py), so the two sites are compared by the standard rate, or by the Plus Rate on a day that has one. One of our own readers found
it on December 23, 2026; until then this site had compared the rate of a first order.

research/befrugal-standard.json: {store: {"day": the morning the box was read, "shown": the page's figure then, "kind": "new" | "plus" | "", "cap": 120, "rows": [[item, shown,
standard], ...], "extra": 6, "only": true, "app": true, "mark": "..."}} ("extra" only where the box gives the limit in dollars of cash back; "only": the sentences under the table
say that existing customers of the store earn nothing; "app": orders in the store's own app earn nothing; "mark": a fingerprint of those sentences, so that a change in what earns
nothing shows the same morning, see changed()). befrugal_rates.py calls see() with every store page it opens; the box is opened when the page shows another figure than at the last look, on a day after a Plus
Rate, and once a week. A day's figure that no box was read for is worked out from the last one (the same number of points below the page's figure).
Run by itself it prints what it knows. It never stops a reading."""
import csv
import datetime
import hashlib
import html
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "befrugal-standard.json"
NOT = ROOT / "research" / "befrugal-not.csv"      # what earns nothing at a store by BeFrugal's terms, in our own words: store, read_on, mark, words
BOX = "https://www.befrugal.com/Service/CashBackTermsControl/{}/"
MOST = 120              # boxes opened in one reading, at most
AGAIN = 45              # of these, boxes that are only a week old: they are spread over the days
WEEK = 7                # days after which a box is looked at again, whatever the page shows
PLAIN_DAYS = {"2026-12-02"}   # the one morning on which BeFrugal's pages showed the standard rate itself
OWN = re.compile(r"\bnew\b.*\bcustomer", re.I)      # "New Temu Customer Order": for people who have never ordered at the store
# A second reader, 2026-12-23: ten more stores pay new customers only; at seven of them that stands in the sentences under the table and not in the name of a line.
ONLY = re.compile(r"no cash ?back (?:is offered )?(?:for|from) existing|not (?:available|eligible) for (?:existing|current)|for new subscriptions only|"
                  r"(?:valid|offered)[^.]*\bnew\b[^.]*\b(?:customers? (?:only|on (?:their )?first)|riders? on their first)|valid on the first purchase of new", re.I)
APP = re.compile(r"\bapp will not earn|no cash ?back (?:for|on) sales through the \w+ (?:mobile )?app|including phone bookings, mobile app", re.I)
STANDING = re.compile(r"first BeFrugal order|Plus Rate|on sales up to|extra Cash Back|Learn more|unable to guarantee|not count towards|tracking is enabled|Terms & Exclusions|reviewable by BeFrugal", re.I)
_new, _count = {}, [0, 0]


def _text(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def told(box):
    """The sentences of a box outside its table of rates, without the ones BeFrugal has at every store: what earns nothing here, and for whom the rate is."""
    t = re.sub(r"(?is)<(script|style).*?</\1>|<table.*?</table>", " ", box)
    t = re.sub(r"(?i)</(?:tr|li|p|div|h\d)>|<br\s*/?>", "\n", t)
    lines = (re.sub(r"https?://\S+", "", _text(x)).strip(" |\u00d7") for x in t.split("\n"))
    return [x for x in lines if x and not STANDING.search(x)]


def pct(v):
    m = re.search(r"([\d.]+)\s*%", v or "")
    return float(m.group(1)) if m else None


def parse(box):
    """(kind, cap, [[item, rate shown on the page, standard rate], ...], extra) of one box; None when it has no table of rates. cap: dollars of the order the higher rate holds for;
    extra: dollars of cash back it adds at most (one of the two, or 0 and 0)."""
    box = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", box, flags=re.S)
    rows = [[_text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", box, re.S)]
    rows = [r for r in rows if len(r) >= 2]
    if not rows:
        return None
    head = " ".join(rows[0])
    kind = "new" if re.search(r"new member", head, re.I) else "plus" if re.search(r"plus rate", head, re.I) else ""
    out = []
    for r in rows[1:]:
        v = [c for c in r[1:] if re.search(r"\d", c)]      # a box with one rate for all has an empty cell before it
        if kind and len(v) >= 2:
            out.append([r[0], v[0], v[1]])
        elif v and not kind:
            out.append([r[0], v[-1], v[-1]])
    if not out:
        return None
    m, x = (re.search(p, _text(box)) if kind else None for p in (r"on sales up to \$([\d,]+)", r"Maximum \$([\d,.]*\d) extra Cash Back"))
    x = float(x.group(1).replace(",", "")) if x else 0
    return kind, int(m.group(1).replace(",", "")) if m else 0, out, int(x) if x == int(x) else x


def load():
    try:
        return json.loads(FILE.read_text())
    except Exception:
        return {}


def record(shown, box, day):
    x = parse(box)
    if not x:
        return None
    said = told(box)
    more = {"extra": x[3], "only": any(ONLY.search(s) for s in said), "app": any(APP.search(s) for s in said), "mark": hashlib.sha1(" ".join(sorted(said)).lower().encode()).hexdigest()[:12] if said else ""}
    return dict({"day": day, "shown": shown, "kind": x[0], "cap": x[1], "rows": x[2]}, **{k: v for k, v in more.items() if v})


def see(store, page, get, today=None):
    """Called with every store page the reader opens: opens the terms box when it is due. Never raises."""
    try:
        today = today or str(datetime.date.today())
        n, title = re.search(r'data-retailerterms="(\d+)"', page), re.search(r"<title>([^<]*)</title>", page)
        shown = pct(title.group(1)) if title else None
        if title and not shown:      # a store that pays dollars has a box as well: for whom, and what earns nothing
            shown = (re.search(r"\$[\d.,]*\d", title.group(1)) or [None])[0]
        old = load().get(store)
        if not n or not shown or _count[0] >= MOST:
            return
        age = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(old["day"])).days if old else 99
        if old and old["shown"] == shown and not (old["kind"] == "plus" and age > 0):
            if age < WEEK or _count[1] >= AGAIN:
                return
            _count[1] += 1
        _count[0] += 1
        time.sleep(1.0)
        got = record(shown, get(BOX.format(n.group(1))), today)
        if got:
            _new[store] = got
    except Exception:
        pass


def write(new):
    """Adds the boxes given to the file; returns how many. Never raises."""
    try:
        if new:
            all_ = {**load(), **new}
            tmp = FILE.with_suffix(".new")
            tmp.write_text("{\n" + ",\n".join(json.dumps(k, ensure_ascii=False) + ": " + json.dumps(all_[k], ensure_ascii=False) for k in sorted(all_, key=str.lower)) + "\n}\n")
            tmp.replace(FILE)
        return len(new)
    except Exception:
        return 0


def save():
    """Called when the day's rates are written, never for a reading that was not believed."""
    return write(_new)


def facts(rec):
    """One box in figures: {"kind", "cap", "extra", "base": percent every order earns, "first": percent of a new member's first order (or the one-day Plus Rate), "rest": what holds above
    the cap on a Plus Rate day, "upto": do some items earn less, "own": (first, standard) for people who have never ordered at the store, where that is more, "only": nothing is
    listed for anybody else}. None when no line is a percentage. On a Plus Rate day "base" is the Plus Rate: everybody gets it."""
    rows = [(n, pct(a), pct(b)) for n, a, b in rec["rows"] if pct(a) and pct(b)]
    if not rows:
        return None
    own = [r for r in rows if OWN.search(r[0]) and not re.search(r"existing|repeat|returning", r[0], re.I)]
    rest = [r for r in rows if r not in own]
    only, rest = not rest or bool(rec.get("only")), rest or own
    top = max(own, key=lambda r: r[2]) if own and not only else None
    plus = rec["kind"] == "plus"
    first, std = max(r[1] for r in rest), max(r[2] for r in rest)
    return {"kind": rec["kind"], "cap": rec["cap"], "extra": rec.get("extra", 0), "base": first if plus else std, "first": first, "rest": std if plus else None, "upto": len({r[2] for r in rest}) > 1 or any(not pct(a) for _, a, _ in rec["rows"]),
            "own": (top[1], top[2]) if top and top[2] > std else None, "only": only}


def nothing():
    """{store: (day, words)}: what earns nothing at a store by BeFrugal's terms, in our own words (NOT); the day is the newest one on which the terms were still the text a person read."""
    try:
        have = load()
        with NOT.open() as fh:
            rows = list(csv.DictReader(fh))
        return {r["store"]: (max(r["read_on"], have[r["store"]]["day"]) if have.get(r["store"], {}).get("mark", "") == r["mark"] else r["read_on"], r["words"]) for r in rows}
    except Exception:
        return {}


def changed():
    """[(store, day the new text was read)] where BeFrugal's terms are no longer the text our words in NOT were written from: a person reads them again (all_ran.py says so)."""
    try:
        have = load()
        with NOT.open() as fh:
            return [(r["store"], have[r["store"]]["day"]) for r in csv.DictReader(fh) if r["store"] in have and have[r["store"]].get("mark", "") != r["mark"]]
    except Exception:
        return []


def on(shown, rec, day, after=None):
    """What BeFrugal pays on that day: {"shown": the page's figure, "base": percent of every order, "upto", "first": percent of a new member's first order (None where there is one
    rate for all), "cap", "extra", "rest", "kind", "own", "only"}; None where the page showed no percentage. after: the page's figure one day later, needed for December 2 only."""
    p = pct(shown)
    if not p:
        return None
    f = facts(rec) if rec else None
    if not f:
        return {"shown": p, "base": p, "upto": shown.startswith("Up to"), "first": None, "cap": 0, "extra": 0, "rest": None, "kind": "", "own": None, "only": False}
    top = max(pct(a) or 0 for _, a, _ in rec["rows"])      # what the page showed when the box was read
    std = max(pct(b) or 0 for _, _, b in rec["rows"])
    out = dict(f, shown=p)
    if f["kind"] != "new":
        out["first"] = None
        if p != top:      # another day, another figure: a rate for one day is not known to have held then, and the store's own list may have been another one
            return {"shown": p, "base": p, "upto": shown.startswith("Up to"), "first": None, "cap": 0, "extra": 0, "rest": None, "kind": "", "own": None, "only": False}
        return out
    if p == top:
        return out
    gap = top - std
    if day in PLAIN_DAYS and after and pct(after) and abs(pct(after) - p - gap) < 0.16 or day >= rec["day"] and abs(p - std) < 0.011:
        return dict(out, base=round(p - (std - f["base"]), 2), first=None, shown=p)      # that morning the page showed the standard rate itself
    move = p - top      # the page's top line moves by whole points, the lines under it by the same share
    share = (p - gap) / std if std else 0
    base = round(f["base"] * share, 2) if f["base"] != std else round(p - gap, 2)
    if base <= 0:
        return {"shown": p, "base": p, "upto": shown.startswith("Up to"), "first": None, "cap": 0, "extra": 0, "rest": None, "kind": "", "own": None, "only": False}
    return dict(out, base=base, first=p if f["first"] == top else round(f["first"] * p / top, 2), own=(p, round(p - gap, 2)) if f["own"] else None)


def most(rec):
    """Dollars of cash back that the rate of a new member's first order adds at most at this store; None where the box gives no limit."""
    if rec.get("extra"):
        return float(rec["extra"])
    gaps = [pct(a) - pct(b) for _, a, b in rec["rows"] if pct(a) and pct(b)]
    return round(max(gaps) * rec["cap"] / 100, 2) if rec["cap"] and gaps else None


def standard(shown, rec, day, after=None):
    """BeFrugal's rate for every order on that day, written like the page's figure ("2%", "Up to 12%", "None", "$5.00")."""
    x = on(shown, rec, day, after)
    if not x or (x["first"] is None and not x["own"] and x["base"] == x["shown"]):
        return shown
    return f"{'Up to ' if x['upto'] else ''}{x['base']:g}%"


def _next(d):
    return str(datetime.date.fromisoformat(d) + datetime.timedelta(days=1))


def by_day(shown, boxes):
    """{day: {store: rate for every order}} from {day: {store: rate on the page}}."""
    return {d: {s: standard(r, boxes.get(s), d, shown.get(_next(d), {}).get(s) if d in PLAIN_DAYS else None) for s, r in rows.items()} for d, rows in shown.items()}


if __name__ == "__main__":
    from collections import Counter
    b = load()
    k = Counter(r["kind"] or "one rate for all" for r in b.values())
    print(f"{len(b)} boxes, read {min((r['day'] for r in b.values()), default='never')} to {max((r['day'] for r in b.values()), default='never')}: {dict(k)}")
    gap = Counter()
    for s, r in b.items():
        f = facts(r)
        if f and f["kind"] == "new":
            gap[round(f["first"] - f["base"], 2)] += 1
    print("points between the page's figure and the standard rate:", gap.most_common(8))
