"""Raised-rate days at Rakuten that another site has reported and Rakuten itself has not confirmed on a page of its own.

research/rakuten-reported-days.csv holds one row per day: the day, the rate, the stores as the report names them, who
reported it, where, the day of that report and the day this site read it. build.py uses four things here:
  note(store)     one sentence for a named store's page, until the day has passed
  line(BASE)      one sentence with a link, for the page of every store's rate
  block()         (html, md, [(question, answer)]) for /is-rakuten-having-a-sale-today/, until the day has passed
  source_html()   the report as a line of that page's list of sources
  tokens(text)    {{reported:2026-12-26:now}} and the like on a hand-written page, before, on and after the day (owner 2026-12-23; see there)
Nothing is predicted: a day is there because somebody else names it, and it says who. Beside it stands what this site read
at the stores of the same report's earlier days (counted from research/rakuten-rates.csv, never typed), so a reader can
judge the report. On the day itself research/private/later_reading.py reads the named stores a second time (on December 10 only
5 of 15 showed their rate at 2:39 AM); that reading, with its hour, then stands here in place of the early one.
After the day everything here disappears by itself; an empty or missing file means the same."""
import csv
import html
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "rakuten-reported-days.csv"
LATER = ROOT / "research" / "rakuten-later-readings.csv"   # day,time,store,rate: the second reading, taken on the day itself
AHEAD = 14          # a day is shown from this many days before it
SALE = "is-rakuten-having-a-sale-today/"
OWN = {"2026-12-26": ("rakuten-christmas-cash-back-2026", "What earns nothing at these stores, BeFrugal's rates beside Rakuten's, and the other sales after Christmas")}   # a reported day with a page of its own


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "RATE_HIST") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _md(d):
    return date.fromisoformat(d).strftime("%B %-d")


def _list(items):
    items = list(items)
    return "".join(items) if len(items) < 2 else ", ".join(items[:-1]) + " and " + items[-1]


def rows():
    """Every complete row, oldest first. A row with a missing field is left out."""
    out = []
    try:
        for r in csv.DictReader(FILE.open()):
            if all((r.get(k) or "").strip() for k in ("day", "rate", "stores", "who", "source", "updated", "read")):
                r["names"] = [s.strip() for s in r["stores"].split("|") if s.strip()]
                out.append(r)
    except Exception:
        return []
    return sorted(out, key=lambda r: r["day"])


def coming(today=None):
    """The next reported day (today counts), at most AHEAD days away, or None."""
    t = today or _b().date.today().isoformat()
    lim = (date.fromisoformat(t) + timedelta(days=AHEAD)).isoformat()
    return next((r for r in rows() if t <= r["day"] <= lim), None)


def _seen(b, r):
    """(stores of that row at its rate or more that morning, stores of it read that morning)."""
    want = b._pct(r["rate"]) or 10.0
    got = [b.RATE_HIST[s][r["day"]] for s in r["names"] if b.RATE_HIST.get(s, {}).get(r["day"])]
    return sum((b._pct(x) or 0) >= want for x in got), len(got)


def later(day):
    """({store: rate}, "9:40 AM"): the second reading of that day, or ({}, "")."""
    try:
        got = [r for r in csv.DictReader(LATER.open()) if r["day"] == day and (r["rate"] or "").strip()]
    except Exception:
        return {}, ""
    return {r["store"]: r["rate"].strip() for r in got}, (got[0]["time"].strip() if got else "")


def _now(b, r):
    """[(store, newest rate or None)] in the row's order."""
    again = later(r["day"])[0] if r["day"] == b.RATE_DAY else {}
    return [(s, again.get(s) or b.RATE_HIST.get(s, {}).get(b.RATE_DAY)) for s in r["names"]]


def note(store, today=None):
    """One sentence for a named store's page, or '': only while the store's own rate is below the reported one."""
    b, r = _b(), coming(today)
    if not r or store not in r["names"]:
        return ""
    now = b.RATE_HIST.get(store, {}).get(b.RATE_DAY)
    again, at = later(r["day"]) if r["day"] == b.RATE_DAY else ({}, "")
    if again.get(store) and again[store] != now:
        return f" Read again at {at} Pacific time the same day, it showed {b._say(again[store])}."
    if now is None or (b._pct(now) or 0) >= (b._pct(r["rate"]) or 0):
        return ""
    return (f" For {_long(r['day'])}, {r['who']} lists {store} among {len(r['names'])} stores at {r['rate']} cash back on Rakuten; "
            f"this site looked on {_md(r['read'])} and found no page of Rakuten's own about it.")


def line(BASE, today=None):
    """One paragraph for the page of every store's rate, or ''."""
    r = coming(today)
    if not r:
        return ""
    return (f'<p>Reported for {_long(r["day"])}: {html.escape(r["rate"])} cash back at {len(r["names"])} stores, among them '
            f'{html.escape(_list(r["names"][:4]))}. <a href="{BASE}{SALE}#reported">Who reports it, and each store\'s rate now</a>.</p>')


def _hour(day):
    """When our early reading was taken on that day: the hour at which research/rakuten-rates.csv was saved. Until 12-22 every day was called "about 5 AM"."""
    return "2:30 AM" if "2026-12-05" <= day <= "2026-12-16" else "6:30 AM" if day in ("2026-12-17", "2026-12-18") else "5 AM"


def _record(b, r):
    """What this site's early readings showed on the earlier days of the same report, and what follows from it; '' without such a day."""
    past = [(x, *_seen(b, x)) for x in rows() if x["day"] < r["day"] and x["source"] == r["source"]]
    past = [(x, k, m) for x, k, m in past if m]
    if not past:
        return ""
    def fresh(x):
        """How many of them had been below the rate the morning before (a second reader, 12-23: on December 10 four of the five had shown it already)."""
        eve, want = (date.fromisoformat(x["day"]) - timedelta(days=1)).isoformat(), b._pct(x["rate"]) or 10.0
        h = [b.RATE_HIST.get(s, {}) for s in x["names"]]
        return sum((b._pct(v.get(x["day"]) or "") or 0) >= want and v.get(eve) is not None and (b._pct(v[eve]) or 0) < want for v in h)
    parts = [f"on {_md(x['day'])} at about {_hour(x['day'])} Pacific, {k if k < m else 'all'} of the {m} stores it named that this site reads showed {x['rate']} or more, "
             f"{fresh(x) or 'none'} of them raised since the morning before" for x, k, m in sorted(past, key=lambda p: -p[1] / p[2])]
    s = f"The same article named {'two earlier days' if len(past) == 2 else 'an earlier day' if len(past) == 1 else str(len(past)) + ' earlier days'}, and this site's early readings show how they went: " + "; ".join(parts) + "."
    if any(k < m / 2 for _, k, m in past):
        s += " So a one-day rate can start later in the day than that, or not come at every store: look at the store's page on Rakuten right before you order."
    return s


def _newcomer(b, r):
    """What a first order at the reported rate brings somebody new to Rakuten; '' when the offer or its last day is not known."""
    bon = b.live_tokens("{{rkbonus:now}}|{{rkbonus:spend}}|{{rkbonus:window}}", "extras_reported").split("|") + [b.bonus_last_day()[1]]
    amt, need = (float(re.sub(r"[^\d.]", "", x) or 0) for x in bon[:2])
    back = need * (b._pct(r["rate"]) or 10.0) / 100
    if not (amt and need and all(bon)):
        return ""
    import giftcards
    paid = [s for s in r["names"] if (giftcards.rule(s) or ("",))[0] == "pay"]   # people hold gift cards in these days: say where paying with one earns nothing
    paid = f", and at {', '.join(paid[:-1]) + ' and ' + paid[-1] if len(paid) > 1 else paid[0]} what you pay for with a gift card earns nothing" if paid else ""
    return (f"For somebody new to Rakuten: a {bon[1]} order at {r['rate']} earns ${back:.2f}, and because it earns cash back it also counts toward the {bon[0]} joining bonus "
            f"({bon[1]} of qualifying purchases within {bon[2]}, for those who join through a member's link, by {bon[3]} and before they order). Together that is ${amt + back:.2f} back on {bon[1]} spent, "
            f"before tax and shipping, once Rakuten confirms the order. Most gift cards and returned orders do not count{paid}.")


def _own_words(r):
    """The heading of Rakuten's promotions page on the reported day, when it names the reported rate itself; '' otherwise."""
    with open(Path(__file__).resolve().parent / "research" / "rakuten-events.csv", newline="", encoding="utf-8") as f:
        heads = [x["headline"] for x in csv.DictReader(f) if x["date"] == r["day"]]
    return heads[-1] if heads and re.search(rf"(?<!\d){re.escape(r['rate'])}", heads[-1]) else ""


def block(today=None):
    """(html, markdown, [(question, answer)]) for the sale page, or ('', '', [])."""
    b, r = _b(), coming(today)
    if not r:
        return "", "", []
    e, day, n = b.esc, r["day"], len(r["names"])
    wd = date.fromisoformat(day).strftime("%A")
    here = day == b.RATE_DAY          # this morning's reading is the reading of the day itself
    q = f"Is there a Rakuten sale on {_long(day)}?"
    when = f"{later(day)[1]} on {_md(day)}" if here and later(day)[0] else _md(b.RATE_DAY)   # the hour of the second reading, once there is one
    s1 = (f"Reported, but not confirmed by Rakuten: {r['who']}, in an article updated {_long(r['updated'])}, lists {n} stores at {r['rate']} cash back, "
          f"or 10 points per dollar, on {wd}, {_md(day)}: {_list(r['names'])}. This site looked on {_long(r['read'])} and found no page of Rakuten's own about it.")
    said = _own_words(r) if here else ""
    if said:   # owner 2026-12-26: Rakuten's own heading named the rate that day, and the page still called the sale unconfirmed
        s1 = (f"Yes: Rakuten's own promotions page, read on {_long(day)}, is headed \"{said}\". {r['who']}, in an article updated {_long(r['updated'])}, had named "
              f"{n} stores at {r['rate']} cash back, or 10 points per dollar, for {wd}, {_md(day)}: {_list(r['names'])}.")
    if here:
        k, m = _seen(b, r)
        again, at = later(day)
        n2 = sum((b._pct(x) or 0) >= (b._pct(r["rate"]) or 10.0) for x in again.values())
        s1 += (f" Read by this site at {at} Pacific time that day, {n2} of {len(again)} of them showed {r['rate']} or more; at its early morning reading it was {k} of {m}." if again else
               f" At this site's reading that morning, {k} of the {m} it reads showed {r['rate']} or more.")
    s2 = _record(b, r)
    now = _now(b, r)
    pct = lambda x: (b._pct(x) if x else None)
    want = pct(r["rate"]) or 10.0
    read = sorted([(s, x) for s, x in now if x], key=lambda t: (pct(t[1]) if pct(t[1]) is not None else 999, t[0].lower()))
    unread = [s for s, x in now if not x]
    low = [s for s, x in read if (pct(x) or 0) <= 3]
    high = [s for s, x in read if (pct(x) or 0) >= want]
    s3 = ""
    if not here:
        if low:
            s3 = f"The difference would be largest at {_list(low)}, which showed {'3% or less' if any((pct(x) or 0) > 2 for s, x in read if s in low) else '2% or less'} on {_md(b.RATE_DAY)}."
        if high:
            s3 += f" {_list(high)} already showed {_list(b._say(x) for s, x in read if s in high)}, so there the day adds nothing."
    s4 = _newcomer(b, r)
    link = lambda s: (f'<a href="{b.BASE}{b.page_slug(s)}/">{e(s)}</a>' if b.page_slug(s) else e(s))
    own = OWN.get(day) if b._has_content(OWN.get(day, ("",))[0]) else None
    trs = "".join(f"<tr><td>{link(s)}</td><td>{e(x)}</td><td>{e(r['rate'])}</td></tr>" for s, x in read)
    trs += "".join(f"<tr><td>{e(s)}</td><td>not read by this site</td><td>{e(r['rate'])}</td></tr>" for s in unread)
    counts = (f' <a href="{b.BASE}rakuten-bonus-qualifying-purchase-what-counts/">What counts as a qualifying purchase</a>.' if b._has_content("rakuten-bonus-qualifying-purchase-what-counts") else "")
    out = (f'<h2 id="reported">{e(q)}</h2><p>{e(s1).replace(e(r["who"]), chr(60) + "a rel=" + chr(34) + "nofollow noopener" + chr(34) + " target=" + chr(34) + "_blank" + chr(34) + " href=" + chr(34) + e(r["source"]) + chr(34) + ">" + e(r["who"]) + "</a>", 1)}</p>'
           + (f"<p>{e(s2)}</p>" if s2 else "") + (f"<p>{e(s3.strip())}</p>" if s3 else "")
           + f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rakuten\'s rate read {when}</th><th>Reported for {_md(day)}</th></tr></thead><tbody>{trs}</tbody></table></div>'
           + (f'<p><a href="{b.BASE}{own[0]}/">{e(own[1])}</a>.</p>' if own else "")
           + (f"<p>{e(s4)}{counts}</p>" if s4 else ""))
    md = (f"## {q}\n\n{s1}\n\n" + (f"{s2}\n\n" if s2 else "") + (f"{s3.strip()}\n\n" if s3 else "")
          + f"| Store | Rate read {when} | Reported for {_md(day)} |\n|---|---|---|\n"
          + "\n".join(f"| {s} | {x} | {r['rate']} |" for s, x in read) + "".join(f"\n| {s} | not read by this site | {r['rate']} |" for s in unread)
          + f"\n\nThe report: {r['source']}\n\n" + (f"{own[1]}: {b.SITE}{own[0]}/\n\n" if own else "") + (f"{s4}\n\n" if s4 else ""))
    return out, md, [(q, s1 + (" " + s2 if s2 else ""))]


def source_html(today=None):
    r = coming(today)
    if not r:
        return ""
    return f'<li><a rel="nofollow noopener" target="_blank" href="{html.escape(r["source"], quote=True)}">{html.escape(r["who"])}: Rakuten\'s December promotions, updated {_long(r["updated"])}</a></li>'


def tokens(text, where=""):
    """{{reported:<day>:<what>}} on a hand-written page (owner 2026-12-23: people ask about the sales after Christmas, and the page about Christmas had no
    line on them). Each one is right before the day, on it and after it, counted from the readings:
      now       how many of the stores on the list showed the reported rate at the newest reading, on the day, and since
      table     every store on the list: Rakuten's and BeFrugal's rate; after the day Rakuten's rate on the day beside the newest one
      befrugal  the stores where BeFrugal already pays as much as the reported rate (before the day) or paid more than Rakuten (on the day); '' after it
      record    how the same report's earlier days went; '' after the day
      new       what a first order at that rate brings somebody new to Rakuten; '' after the day
      stores    the names, as a list;  n  how many;  read  the day this site looked for a page of Rakuten's own"""
    if "{{reported:" not in text:
        return text

    def one(m):
        day, what = m.group(1), m.group(2)
        b, r = _b(), next((x for x in rows() if x["day"] == day), None)
        if not r or what not in SAY:
            raise SystemExit(f"{{{{reported:{day}:{what}}}}} names a day without a report or an unknown word ({where})")
        return SAY[what](b, r)
    return re.sub(r"\{\{reported:(20\d\d-\d\d-\d\d):([a-z]+)\}\}", one, text)


def _rates(b, r, day):
    """{store: rate} of the stores on the list that were read on that day."""
    return {s: b.RATE_HIST[s][day] for s in r["names"] if b.RATE_HIST.get(s, {}).get(day)}


def _count(b, r, got):
    """("none" / "all" / "5", how many were read, the names at the reported rate or more)"""
    want = b._pct(r["rate"]) or 10.0
    top = [s for s, x in got.items() if (b._pct(x) or 0) >= want]
    return ("none" if not top else "all" if len(top) == len(got) else str(len(top))), len(got), top


def _t_now(b, r):
    day, new = r["day"], b.RATE_DAY
    got, now = _rates(b, r, day), _rates(b, r, new)
    if new < day:
        if not now:
            return ""
        k, n, top = _count(b, r, now)
        flat = sorted((b._pct(x), s) for s, x in now.items() if b._pct(x) is not None and not x.startswith("Up to"))
        every = sorted(b._pct(x) for x in now.values() if b._pct(x) is not None)
        pc = lambda v: f"{v:g}%" if v else "no cash back"
        s = f"On the morning of {_long(new)}, {k} of the {n} stores on the list that this site reads showed {r['rate']}{f' or more ({_list(top)})' if top else ''}"
        s += f": the rates ran from {pc(every[0])} to {pc(every[-1])}." if every and every[0] != every[-1] else "."
        want = b._pct(r["rate"]) or 10.0
        if flat and 0 < flat[0][0] < want:
            s += f" At {flat[0][1]}, $100 earned ${flat[0][0]:g} that day; at the reported rate it earns ${want:g}."
        return s
    again, at = later(day)
    k, n, _ = _count(b, r, got)
    k2, n2, _ = _count(b, r, again)
    if not n and not n2:
        return f"This site has no reading of {_long(day)}."
    if new == day:
        if n2:
            return (f"At {at} Pacific time on {_long(day)}, {k2} of the {n2} stores on the list that this site reads showed {r['rate']} or more"
                    + (f"; at its early reading, about {_hour(day)}, it was {k} of {n}." if n else "."))
        return (f"At this site's early reading on {_long(day)}, about {_hour(day)} Pacific time, {k} of the {n} stores on the list that it reads showed {r['rate']} or more. "
                f"A one-day rate can also start later in the day.")
    k3, n3, _ = _count(b, r, now)
    s = f"On {_long(day)}, {k2 if n2 else k} of the {n2 or n} stores on the list that this site reads showed {r['rate']} or more, read at {at if n2 else 'about ' + _hour(day)} Pacific time"
    return s + (f"; on {_long(new)} it was {k3} of {n3}." if n3 else ".")


def _t_table(b, r):
    day, new = r["day"], b.RATE_DAY
    now, then = _rates(b, r, new), _rates(b, r, day)
    again, at = later(day)
    then.update(again)
    say = lambda x: "not read" if not x else "no cash back" if x == "None" else x
    name = lambda s: f"[{s}](/{b.page_slug(s)}/)" if b.page_slug(s) else s
    pct = lambda x: b._pct(x) if x and b._pct(x) is not None else -1.0
    if new > day:
        order = sorted(r["names"], key=lambda s: (-pct(then.get(s)), s.lower()))
        return (f"| Store | Rakuten, {_md(day)} | Rakuten, {_md(new)} |\n|---|---|---|\n"
                + "\n".join(f"| {name(s)} | {say(then.get(s))} | {say(now.get(s))} |" for s in order))
    rk = then if new == day else now
    def cond(s):   # a rate for that day or for new customers only does not stand there bare (owner 2026-12-23, second reader)
        x = b.bf_on(s, new) or {}
        return f" ({b.bf_small(s, new)}; then {x['rest']:g}%)" if x.get("rest") is not None else " (new customers only)" if x.get("only") else ""
    order = sorted(r["names"], key=lambda s: ((pct(rk.get(s)) if rk.get(s) else 999) if new < day else -pct(rk.get(s)), s.lower()))
    return (f"| Store | Rakuten, {_md(new)}{', ' + at if new == day and at else ''} | BeFrugal, {_md(new)} |\n|---|---|---|\n"
            + "\n".join(f"| {name(s)} | {say(rk.get(s))} | {say(b.bf_reading(s, new))}{cond(s)} |" for s in order))


def _t_befrugal(b, r):
    day, new = r["day"], b.RATE_DAY
    if new > day:
        return ""
    rk = _rates(b, r, new)
    if new == day:
        rk.update(later(day)[0])
    want = b._pct(r["rate"]) or 10.0
    flat = lambda x: b._pct(x) if x and not x.startswith("Up to") and b._pct(x) else None      # a headline "up to" says nothing about one item
    bf = {s: flat(b.bf_reading(s, new)) for s in r["names"] if not (b.bf_on(s, new) or {}).get("only") and (b.bf_on(s, new) or {}).get("rest") is None}   # "on every order"
    if new < day:
        hit = sorted(((v, s) for s, v in bf.items() if v and v >= want), reverse=True)
        return (f"BeFrugal, another cash back site, already paid {_list(f'{v:g}% at {s}' for v, s in hit)} on {_long(new)}, on every order: "
                f"there nobody has to wait for Rakuten's {r['rate']}.") if hit else ""
    hit = sorted(((v, s) for s, v in bf.items() if v and flat(rk.get(s)) is not None and v > flat(rk[s])), reverse=True)
    return f"BeFrugal, another cash back site, paid more than Rakuten that morning at {_list(f'{s} ({v:g}%)' for v, s in hit)}." if hit else ""


def _ahead(b, r):
    """The day is still to come or is today, by the calendar and by the newest reading (a week without a reading must not keep it alive)."""
    return b.RATE_DAY <= r["day"] and b.date.today().isoformat() <= r["day"]


SAY = {"now": _t_now, "table": _t_table, "befrugal": lambda b, r: _t_befrugal(b, r) if _ahead(b, r) else "", "record": lambda b, r: _record(b, r).replace("The same article named", f"{r['who']}' article also named" if r['who'].endswith("s") else f"{r['who']}'s article also named", 1) if _ahead(b, r) else "",
       "new": lambda b, r: _newcomer(b, r) if _ahead(b, r) else "",
       "stores": lambda b, r: _list(sorted(r["names"], key=str.lower)), "n": lambda b, r: str(len(r["names"])), "read": lambda b, r: _long(r["read"])}
