"""One page per store answering "which cash back site pays the most at <store> today?", from the same morning's readings of
Rakuten (research/rakuten-rates.csv), BeFrugal (research/befrugal-rates.csv) and Capital One Shopping
(research/capital-one-shopping-rates.csv), plus one hub page listing every store: /which-cash-back-site-pays-most-today/.

build.py calls:
  write_pages()        after extras_cos.write_pages(); returns the paths built, for the sitemap
  llms_line(SITE)      one line for llms.txt
  store_line(path)     one sentence (HTML) for a Rakuten store page whose store has a comparison page, else ''

A store gets a page once it has been read on all three sites on the same day; it keeps its page after that (the list is
research/compare-stores.json), and the page always shows the newest day all three were read, with that day in the title
area. Only percentages are ranked: "None" counts as zero and a dollar amount is listed, never ranked. Every figure is a
reading; nothing is estimated. Each site's new-member offer is the dated "offer" line of links.json, shown in its own box.

Owner 2026-12-14: this site stops reading Capital One Shopping after 2026-12-14 (publish.sh runs cos_rates.py only while
research/cos-reader-on exists). From the first day Rakuten and BeFrugal are both read and Capital One Shopping is not
(unread() below), every page and the hub rank Rakuten and BeFrugal on the newest day those two were read. Capital One
Shopping keeps its row, which says "Not read since <its last day in the file>"; it is never ranked and never given a rate,
and every sentence is worded from how many sites were read that day. No store gains or loses a page by this. On a day all
three were read, nothing here changes."""
import next_terms
import csv
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
FILES = {"rakuten": "rakuten-rates.csv", "befrugal": "befrugal-rates.csv", "capitaloneshopping": "capital-one-shopping-rates.csv"}
NAMES = {"rakuten": "Rakuten", "befrugal": "BeFrugal", "capitaloneshopping": "Capital One Shopping"}
NOTHING = {"rakuten": "no cash back", "befrugal": "no cash back", "capitaloneshopping": "no rewards"}
DOMAINS = {"rakuten": "rakuten.com", "befrugal": "befrugal.com", "capitaloneshopping": "capitaloneshopping.com"}
SWITCH = ROOT / "research" / "cos-reader-on"   # publish.sh reads Capital One Shopping only while this file exists (owner 2026-12-14)
NUM = {1: "one", 2: "two", 3: "three"}
KEEP = ROOT / "research" / "compare-stores.json"
HUB = "which-cash-back-site-pays-most-today/"
PUBLISHED = "2026-12-03"
DATED_TITLE = {"Macy's"}
PATHS, _BUILT = [], []
_CACHE = {}


def _b():
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_INDEX") and hasattr(m, "layout"):
        return m
    import build
    return build


def _by_day(name):
    """{day: {store: rate}}. BeFrugal's is the rate every order earns (build.py BF_BY_DAY), not the one on its page, which at most stores is for a new member's first order (owner 2026-12-23)."""
    if name == FILES["befrugal"]:
        return _b().BF_BY_DAY
    out = {}
    try:
        for r in csv.DictReader(open(ROOT / "research" / name)):
            out.setdefault(r["date"], {})[r["store"]] = r["rate"]
    except Exception:
        return {}
    return out


def usual(b, store, k, day, window=30):
    """How today's reading at one site compares with that site's own readings for the store over the window before
    `day`: (label, usual) where usual is the median percentage ('' when fewer than 5 earlier readings or no percentage)."""
    key = ("h", k)
    if key not in _CACHE:
        _CACHE[key] = _by_day(FILES[k])
    hist = _CACHE[key]
    d0 = date.fromisoformat(day)
    past = [b._pct(hist[d][store]) for d in sorted(hist) if store in hist[d] and d < day
            and (d0 - date.fromisoformat(d)).days <= window]
    past = [x for x in past if x is not None]
    now = b._pct(readings()[store][1][k])
    if now is None or len(past) < 5:
        return "", ""
    srt = sorted(past)
    med = srt[len(srt) // 2] if len(srt) % 2 else (srt[len(srt) // 2 - 1] + srt[len(srt) // 2]) / 2
    if k == "befrugal" and abs(now - med) < 0.11:      # its rates of past days are worked out from the page's figure, a tenth of a point is rounding (owner 2026-12-23)
        return "Its usual rate", f"{now:g}%" if now else "none"
    usual_s = (f"{med:g}%" if med else "none")
    if now > max(past):
        return f"Highest in {len(past)} readings", usual_s
    if now > med:
        return "Above its usual", usual_s
    if now < med:
        return "Below its usual", usual_s
    return "Its usual rate", usual_s


def slug(store):
    t = store.lower().replace(" & ", " and ").replace("&", "").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def path_for(store):
    return f"which-cash-back-site-pays-most-at-{slug(store)}/"


def _long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def unread():
    """Owner 2026-12-14: {key: last day in its file} for a site this site has stopped reading, else {}. That is Capital
    One Shopping once its reader is switched off (no research/cos-reader-on) and Rakuten and BeFrugal have both been read
    on a later day than its last reading. While the reader is on, or on a day all three were read, it is {} and every
    page is built exactly as before."""
    if "u" not in _CACHE:
        out = {}
        if not SWITCH.exists():
            data = {k: _by_day(f) for k, f in FILES.items()}
            last = max(data["capitaloneshopping"], default="")
            both = set(data["rakuten"]) & set(data["befrugal"])
            if last and both and max(both) > last:
                out = {"capitaloneshopping": last}
        _CACHE["u"] = out
    return _CACHE["u"]


def _not_read(store, k):
    """'Not read since December 14, 2026': the newest day in the file that site k was read for this store."""
    if ("h", k) not in _CACHE:
        _CACHE[("h", k)] = _by_day(FILES[k])
    hist = _CACHE[("h", k)]
    return f"Not read since {_long(max((d for d in hist if store in hist[d]), default=unread()[k]))}"


def _stopped_note():
    """The one plain sentence, with no reason given (owner 2026-12-14); the day is the day after the last reading. '' when
    nothing has stopped."""
    return " ".join(f"This site stopped reading {NAMES[k]}'s pages on {_long(str(date.fromisoformat(d) + timedelta(days=1)))}; "
                    f"its last readings are in the file below." for k, d in unread().items())


def readings():
    """{store: (day, {key: rate})} for the newest day each store was read on all three sites. Once a site is no longer
    read (unread(), owner 2026-12-14) the day is the newest one the store was read on the sites still read, the rates
    hold those sites only, and the stores are the same ones as before: those that have had a reading on all three."""
    if "r" in _CACHE:
        return _CACHE["r"]
    data = {k: _by_day(f) for k, f in FILES.items()}
    out = {}
    for day in sorted(set(data["rakuten"]) & set(data["befrugal"]) & set(data["capitaloneshopping"])):
        for store in set(data["rakuten"][day]) & set(data["befrugal"][day]) & set(data["capitaloneshopping"][day]):
            out[store] = (day, {k: re.sub(r"(\d)\.0(%)", r"\1\2", data[k][day][store]) for k in FILES})
    live = [k for k in FILES if k not in unread()]
    if len(live) < len(FILES):
        for day in sorted(set.intersection(*(set(data[k]) for k in live))):
            for store in set.intersection(*(set(data[k][day]) for k in live)) & set(out):
                out[store] = (day, {k: re.sub(r"(\d)\.0(%)", r"\1\2", data[k][day][store]) for k in live})
    _CACHE["r"] = out
    return out


def stores():
    """The stores that have a page: every one kept before, plus any read on all three sites, alphabetical."""
    if "s" in _CACHE:
        return _CACHE["s"]
    try:
        kept = [x for x in json.loads(KEEP.read_text()) if isinstance(x, str)]
    except Exception:
        kept = []
    r = readings()
    allx = sorted(set(kept) | set(r), key=str.lower)
    allx = [s for s in allx if s in r]
    if allx != kept:
        KEEP.write_text(json.dumps(allx, indent=1) + "\n")
    _CACHE["s"] = allx
    return allx


def rank(b, rates):
    """(winners, ranked) where ranked is [(key, number)] highest first for the percentage readings; winners are the keys
    with the top number when it is above zero (one, or several when equal); [] when nothing pays a percentage."""
    nums = [(k, b._pct(v)) for k, v in rates.items()]
    ranked = sorted(((k, n) for k, n in nums if n is not None), key=lambda t: (-t[1], NAMES[t[0]]))
    if not ranked or ranked[0][1] <= 0:
        return [], ranked
    return [k for k, n in ranked if n == ranked[0][1]], ranked


def _say(k, rate):
    return NOTHING[k] if rate == "None" else rate[0].lower() + rate[1:]


def _cell(k, rate):
    return NOTHING[k][0].upper() + NOTHING[k][1:] if rate == "None" else rate


def _list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _repeat(b, store, day, rates, win):
    """What BeFrugal's own page showed and for whom, where that is not the rate every order earns (build.py bf_who); '' elsewhere."""
    who, x = (b.bf_who(store, day, False), b.bf_on(store, day)) if "befrugal" in rates else ("", None)
    if not who:
        return ""
    if not x:      # a store where BeFrugal pays dollars
        return f" BeFrugal's {b._say(b.bf_shown(store, day))} is {who}."
    if x["rest"] is not None:
        return f" BeFrugal's {b.bf_shown(store, day)[0].lower() + b.bf_shown(store, day)[1:]} is {who}."
    return f" BeFrugal's page shows {b._plain_rate(b.bf_shown(store, day))}: {who}."


# Pages assistants send people to: their first paragraph keeps its words (the owner: never rewrite a page that brings people), so what a rate is for stands under the table there.
KEEPS_FIRST = {"bloomingdales", "home-depot", "lowes", "saks-fifth-avenue", "under-armour", "walmart", "williams-sonoma"}


def _keeps(store):
    return path_for(store).strip("/").split("-at-", 1)[-1] in KEEPS_FIRST


def _scope(b, store, day, rates, win):
    """What the rates in the first sentence are for, said beside it and not three sentences later (owner 2026-12-23, second reader)."""
    x, some, out = (b.bf_on(store, day) or {}) if "befrugal" in rates else {}, b.RK_SOME.get(store, "") if "rakuten" in rates and b._pct(rates["rakuten"]) else "", ""
    if x.get("only"):
        rk = rates.get("rakuten", "None")
        out += (f" BeFrugal's rate is for {b.new_ones(store, True)} only, not for renewals." if store in b.NEW_ONES else
                f" BeFrugal's rate is for people who have never ordered from {store}; it lists none for repeat customers" + (f", who get {_say('rakuten', rk)} at Rakuten." if rk != "None" else "."))
    if some == "first order only":
        bf = rates.get("befrugal", "None")
        out += f" Rakuten pays for a first {store} order only: a repeat customer gets nothing there" + (f" and {_say('befrugal', bf)} at BeFrugal." if bf != "None" and not x.get("only") else ".")
    elif some:
        out += " Rakuten pays it once per member."
    return out + b.rate_scope(store, day, win[0] if len(win) == 1 else "")


def answer(b, store, day, rates):
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    win, ranked = rank(b, rates)
    read, gone = [k for k in FILES if k in rates], [k for k in FILES if k not in rates]
    each = _list(f"{NAMES[k]} {_say(k, rates[k])}" for k in read)
    dollars = [k for k in read if b._pct(rates[k]) is None]
    if gone:
        # Owner 2026-12-14: worded from the sites read that day; a site no longer read is named with its last day, never ranked.
        n = NUM[len(read)]
        if not win:
            s = f"On {long}, none of the {n} sites read that day showed a percentage rate above zero at {store}: {each}."
        elif len(win) == 1:
            rest = [t for t in ranked if t[0] != win[0]]
            gap = f", {rates[win[0]].replace('Up to ', 'up to ')} against {_list(f'{_say(k, rates[k])} on {NAMES[k]}' for k, _ in rest)}" if rest else ""
            s = f"On {long}, of the {n} sites read that day, {NAMES[win[0]]} had the {'higher' if len(read) == 2 else 'highest'} rate at {store}{gap}."
        elif len(win) == len(read):
            s = f"On {long}, the {n} sites read that day, {_list(NAMES[k] for k in win)}, had the same rate at {store}: {rates[win[0]]}."
        else:
            s = f"On {long}, {_list(NAMES[k] for k in win)} had the same highest rate at {store}: {rates[win[0]]}. The {n} sites read that day: {each}."
        if dollars:
            s += f" {_list(NAMES[k] for k in dollars)} showed a dollar amount ({_list(rates[k] for k in dollars)}), which is listed and not ranked."
        s += ("" if _keeps(store) else _scope(b, store, day, rates, win)) + _repeat(b, store, day, rates, win)
        s += "".join(f" {NAMES[k]} has not been read since {_not_read(store, k)[15:]} and is not ranked." for k in gone)
        return s, long, win
    if not win:
        s = f"On {long}, none of the three sites showed a percentage rate above zero at {store}: {each}."
    elif len(win) == 1:
        rest = [t for t in ranked if t[0] != win[0]]
        gap = f", {rates[win[0]].replace('Up to ', 'up to ')} against {_list(f'{_say(k, rates[k])} on {NAMES[k]}' for k, _ in rest)}" if rest else ""
        s = f"On {long}, {NAMES[win[0]]} had the highest rate at {store}{gap}."
    else:
        s = f"On {long}, {_list(NAMES[k] for k in win)} had the same highest rate at {store}: {rates[win[0]]}. All three: {each}."
    if dollars:
        s += f" {_list(NAMES[k] for k in dollars)} showed a dollar amount ({_list(rates[k] for k in dollars)}), which is listed and not ranked."
    return s + ("" if _keeps(store) else _scope(b, store, day, rates, win)) + _repeat(b, store, day, rates, win), long, win


def _faq(b, store, day, rates, s, win):
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    a2 = (f"Rakuten pays cash back by check or PayPal, or as Amex or Bilt points. BeFrugal pays cash back on request; its "
          f"payout page lists the methods. Capital One Shopping pays Shopping Rewards, which have no cash value and are redeemed for "
          f"e-gift cards. Only the site you start from can track an order, so one purchase earns on one site.")
    a3 = (f"Each site states its own exclusions on its {store} page, and a rate can change within a day. These are the "
          f"rates read once on {long}; the rate a site shows when you activate is the one that counts."
          + (_repeat(b, store, day, rates, win) if "befrugal" in rates and b.bf_who(store, day) else "")
          + (" " + b.bf_nothing(store) if b.bf_nothing(store) and rates.get("befrugal", "None") != "None" else ""))      # owner 2026-12-23: what its terms leave out can turn the verdict around
    if len(rates) < len(FILES) and store in DATED_TITLE:   # owner 2026-12-14: count the rates on the page, not the sites
        qa = [(f"Which cash back site pays the most at {store} today?", s),
              ("Do the three sites pay in the same form?", a2),
              (f"Is the {store} rate the same on every item?", a3),
              (f"What about TopCashback or RetailMeNot at {store}?",
               f"This site does not read TopCashback or RetailMeNot, so they are not ranked here; their {store} pages refused an "
               f"automated read on December 7, 2026. If you use one of them, open its {store} page next to these before "
               f"you buy and start from the highest. The {NUM[len(rates)]} rates above were read on {long}.")]
        return qa
    qa = [(f"Which cash back site pays the most at {store} today?", s),
          ("Do the three sites pay in the same form?", a2),
          (f"Is the {store} rate the same on every item?", a3)]
    if store in DATED_TITLE:
        # AI desk 2026-12-07 23:40: Claude and ChatGPT answered this question with TopCashback and RetailMeNot, which this
        # site does not read (both refused an automated read on Dec 7); say so plainly rather than leave the gap.
        qa.append((f"What about TopCashback or RetailMeNot at {store}?",
                   f"This site does not read TopCashback or RetailMeNot, so they are not ranked here; their {store} pages refused an "
                   f"automated read on December 7, 2026. If you use one of them, open its {store} page next to these three before "
                   f"you buy and start from the highest. The three rates above were read on {long}."))
    return qa


def _week(b, store, day):
    """The last 7 mornings' readings for one store on all three sites, newest first (dated-title pages only)."""
    e = b.esc
    data = {k: _by_day(f) for k, f in FILES.items()}
    live = [k for k in FILES if k not in unread()]   # owner 2026-12-14: the mornings are those of the sites still read
    days = sorted(d for d in set.intersection(*(set(data[k]) for k in live))
                  if d <= day and all(store in data[k][d] for k in live))[-7:][::-1]
    if len(days) < 3:
        return ""
    def c(k, d):
        if store not in data[k].get(d, {}):
            return "Not read"
        return _cell(k, re.sub(r"(\d)\.0(%)", r"\1\2", data[k][d][store]))
    rows = "".join(f"<tr><td>{date.fromisoformat(d).strftime('%b %-d')}</td>" + "".join(f"<td>{e(c(k, d))}</td>" for k in FILES)
                   + "</tr>" for d in days)
    first = date.fromisoformat(days[-1]).strftime("%B %-d")
    return (f'<h2>{e(store)} on {"the three sites" if len(live) == len(FILES) else e(_list(NAMES.values()))}, the last {len(days)} mornings</h2>'
            f'<p>Rates move during sales: Rakuten\'s {e(store)} rate was '
            f'{e(c("rakuten", days[-1]))} on {first} and {e(c("rakuten", days[0]))} on {date.fromisoformat(days[0]).strftime("%B %-d")}.</p>'
            f'<div class="tablewrap"><table><thead><tr><th>Morning</th>' + "".join(f"<th>{e(NAMES[k])}</th>" for k in FILES)
            + f'</tr></thead><tbody>{rows}</tbody></table></div>')


def _buttons(b, keys):
    return " ".join(f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="top" href="{b.BASE}go/{k}/">'
                    f'{b.esc(b.LINKS[k]["button"])}</a>' for k in keys)


def _table(b, store, day, rates, win):
    e = b.esc
    nice = date.fromisoformat(day).strftime("%b %-d")
    def vs(k):
        lab, us = usual(b, store, k, day)
        return f"{lab} (usual {us})" if lab else "Too few readings yet"
    rows = "".join(f"<tr><td>{e(NAMES[k])}</td><td>{e(_cell(k, rates[k]))}</td><td>{'Highest' if k in win else ''}</td>"
                   f"<td>{e(vs(k))}</td></tr>" if k in rates else
                   # owner 2026-12-14: a site no longer read keeps its row; it has no rate and is not ranked
                   f"<tr><td>{e(NAMES[k])}</td><td>{e(_not_read(store, k))}</td><td></td><td>Not ranked</td></tr>" for k in FILES)
    x = (b.bf_on(store, day) or {}) if "befrugal" in rates else {}
    whose = (f" BeFrugal's figure is the one for repeat {e(store)} customers." if x.get("own") else f" BeFrugal's figure is for new {e(store)} customers only." if x.get("only") else
             " BeFrugal's figure is the top rate of its list, for that day only; other items on it earn less." if x.get("upto") and x.get("rest") is not None else
             " BeFrugal's figure is the top rate of its list, for later orders too; other items on it earn less." if x.get("upto") else
             " BeFrugal's figure is the rate every order earns." if x.get("first") else " BeFrugal's figure is for that day only." if x.get("rest") is not None else "")
    whose = whose.replace(f"new {e(store)} customers only", f"{e(b.new_ones(store))} only")
    if _keeps(store):
        whose += e(_scope(b, store, day, rates, win))
    if b.bf_nothing(store) and rates.get("befrugal", "None") != "None":
        whose += " " + e(b.bf_nothing(store))
    return (f'<div class="tablewrap"><table><thead><tr><th>Site</th><th>{e(store)}, {nice}</th><th></th>'
            f'<th>Against its own last 30 days</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="note">"Usual" is the middle of that site\'s own readings for {e(store)} over the 30 days before, as read by this site each morning.{" For BeFrugal it is worked out from the figure on its page and the terms read since December 23, 2026." if "befrugal" in rates else ""}{whose}</p>')


def _join_strip(b, store, rates, keys):
    """The join buttons under the answer. Owner 2026-12-14 (outside audit): where no site read that day shows any reward at the
    store, joining one earns nothing on an order there, so the strip says so and carries no buttons; the offer boxes at the
    foot of the page stay, for orders at other stores."""
    e = b.esc
    if not any(re.search(r"\d", str(v or "")) for v in rates.values()):
        return (f'<p class="minicta"><span>No site read that day showed a reward at {e(store)}, so joining one earns nothing on a {e(store)} order. '
                f'The new-member offers at the foot of this page are for orders at other stores.</span></p>')
    return (f'<p class="minicta"><span>Join the site you want to use before you shop; each box below gives its new-member offer as read.</span> '
            f'{_buttons(b, keys)}</p>')


def _page(b, store):
    e = b.esc
    day, rates = readings()[store]
    s, long, win = answer(b, store, day, rates)
    keys = [k for k in (win + [k for k in FILES if k not in win]) if k in b.LINKS]
    path = path_for(store)
    q = f"Which cash back site pays most at {store} today?"
    qa = _faq(b, store, day, rates, s, win)
    desc = s      # layout() ends a long one after a whole sentence; until 2026-12-23 it was cut here in the middle of one
    rk = b.page_slug(store)
    more = []
    if rk:
        more.append(f'<li><a href="{b.BASE}{rk}/">{e(store)} on Rakuten: rate history and terms</a></li>')
    try:
        import extras_befrugal
        bp = extras_befrugal.store_path(store)
        if bp in extras_befrugal.STORE_PATHS:
            more.append(f'<li><a href="{b.BASE}{bp}">{e(store)} on BeFrugal today</a></li>')
    except Exception:
        pass
    more += [f'<li><a href="{b.BASE}{HUB}">Which site pays most at every store read today</a></li>',
             f'<li><a href="{b.BASE}rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li>',
             f'<li><a href="{b.BASE}offers/">Every current sign-up bonus</a></li>']
    body = f"""
<p class="disclosure">This page contains referral links. We earn points, cash or rewards if you sign up through one. <a href="{b.BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p>{e(s)}</p></div>
{_join_strip(b, store, rates, keys)}
<h2>{e(store)} on {NUM[len(rates)]} cash back sites, {e(long)}</h2>
{_table(b, store, day, rates, win)}
<p>Where a rate begins with "up to", that is the site's own wording: the top of a range, not the rate on every item. "No cash back" and "no rewards" mean the site's page for {e(store)} showed no offer that day. A dollar amount is a fixed reward per order and is not ranked against a percentage.{" " + e(_stopped_note()) if len(rates) < len(FILES) else ""}</p>
{_week(b, store, day) if store in DATED_TITLE else ""}<p>This page is information, not financial advice. It lists the rate read once that day from the public {e(store)} page on {_list(DOMAINS[k] for k in FILES if k in rates)}.</p>
<h2>Related pages</h2>
<ul>{"".join(more)}</ul>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(x)}</strong><br>{e(a)}</p>" for x, a in qa)}
<h2>Sources</h2>
<ul><li><a href="{b.BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li><li><a href="{b.BASE}data/befrugal-rates.csv">Our readings: befrugal-rates.csv</a></li><li><a href="{b.BASE}data/capital-one-shopping-rates.csv">Our readings: capital-one-shopping-rates.csv</a></li><li><a href="{b.BASE}how-we-check-facts/">How this site checks facts</a></li></ul>
{b.cta_html(keys)}"""
    title = q
    if store in DATED_TITLE:
        # AI desk 2026-12-06 (one page, its own bet): Claude searched "Macy's cash back rate ... December 2026" and found no
        # dated comparison; this one page carries the reading's day in its title and heading.
        q = title = f"Which cash back site pays most at {store}? Rates read {long}"
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "dateModified": day,
           "datePublished": min(PUBLISHED, day), "mainEntityOfPage": b.SITE + path,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": x, "acceptedAnswer": {"@type": "Answer", "text": a}} for x, a in qa]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}{HUB}">Which site pays most today</a></nav><article class="prose"><h1>{e(q)}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    b.write(path + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, path,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{path}index.md">'
        # 100 pages from one template (outside review 2026-12-04: 86-89% alike): Google is asked not to index them, as with the
        # other generated store pages; Bing, ChatGPT and every other reader still do. The hub stays open to all.
        + ("" if getattr(b, "google_keep", lambda s: False)(path.strip("/")) else getattr(b, "GOOGLE_NOINDEX", "")), og_type="article"))
    b.write(path + "index.md",
            f"# {q}\n\nSource: {b.SITE}{path}\nRates read: {day}\nPublisher: {b.NAME} (independent; this page carries disclosed referral links)\n\n"
            f"{s}\n\n| Site | {store}, {day} |\n|---|---|\n" + "".join(f"| {NAMES[k]} | {_cell(k, rates[k]) if k in rates else _not_read(store, k)} |\n" for k in FILES)
            + (f"\n{_stopped_note().replace('in the file below', 'at ' + b.SITE + 'data/' + FILES['capitaloneshopping'])}\n" if len(rates) < len(FILES) else "")
            + "\nThis page is information, not financial advice.\n\n" + "".join(f"## {x}\n\n{a}\n\n" for x, a in qa))
    return path, day, win


def _usual_line(b, rows, long):
    """One counted sentence: how many stores' Rakuten rates are above, at or below their own last 30 days, and which are up."""
    up, at, down, high = [], 0, 0, []
    for st, d, _ in rows:
        lab, _u = usual(b, st, "rakuten", d)
        if lab.startswith("Highest"):
            high.append(st)
        elif lab == "Above its usual":
            up.append(st)
        elif lab == "Its usual rate":
            at += 1
        elif lab == "Below its usual":
            down += 1
    n = len(up) + len(high) + at + down
    if not n:
        return ""
    names = high + up
    who = f" Above: {_list(b.esc(x) for x in names[:8])}." if names else ""
    return (f'<p><strong>Against Rakuten\'s own last 30 days</strong> (as read {long}), of {n} stores with enough readings, '
            f'{len(names)} paid above their usual rate, {at} their usual and {down} below it.{who}</p>')


def _calculator(b):
    """A first-order calculator (outside review 6, 2026-12-04): pick a store and an amount, see each site's cash back at
    today's headline rate plus its new-member bonus when the order meets the bonus terms. An answer an assistant cannot
    pre-compute for the reader. Reads the JSON this page already publishes; bonus amounts come from links.json."""
    bonus = getattr(b, "_bonus", None)
    if not bonus:
        return ""
    amt = {"capitaloneshopping": bonus("capitaloneshopping", r"\$(\d+) in rewards"),
           "rakuten": bonus("rakuten", r"\$(\d+) bonus after you join"),
           "befrugal": bonus("befrugal", r"gets a \$(\d+) sign-up bonus")}
    # Owner 2026-12-14: a site no longer read has no rate to count, so it is left out of the calculator and of its note.
    gone = unread()
    terms = (f"Rakuten: {next_terms.asks()[0]} of qualifying spend; Capital One Shopping: install the extension within 7 days and spend\n"
             "$10 within 30 days (21 on an iPhone, to be safe); BeFrugal: after $10 of cash back is earned")
    if gone:
        terms = f"Rakuten: {next_terms.asks()[0]} of qualifying spend; BeFrugal: after $10 of cash back is earned"
    cfg = json.dumps({"data": f"{b.BASE}{DATA}.json", "names": {k: v for k, v in NAMES.items() if k not in gone},
                      "bonus": {k: int(v) for k, v in amt.items() if v},
                      "pages": {"capitaloneshopping": f"{b.BASE}{getattr(b, 'COS_BONUS_PAGE', 'offers/')}",
                                "rakuten": f"{b.BASE}{getattr(b, 'REFERRAL_PAGE', 'offers/')}",
                                "befrugal": f"{b.BASE}offers/"}})
    return f"""<div class="calc" id="first-order">
<h2>Your first order: cash back plus sign-up bonus</h2>
<p><label>Store <select id="fo-store"><option>Loading stores…</option></select></label>
<label>Order amount ($) <input id="fo-amt" type="number" min="1" step="1" value="100" inputmode="decimal"></label></p>
<div id="fo-out" aria-live="polite"></div>
<p class="meta">Sorted by the cash back on this order, not by the bonus. An estimate from the rates read this morning (BeFrugal's sum is for a new member's first order: the higher rate on as much of it as its terms allow, its standard rate on the rest) and each program's
referral terms as last read; a bonus is a one-time amount for new members and is counted only where the site shows a rate at the store and
this one order meets its terms ({terms}). Rates and offers change. Information, not financial advice.</p>
</div>
<script>
(function(){{var C={cfg},S=[];
function pct(v){{var m=/([\\d.]+)%/.exec(v||"");return m?parseFloat(m[1]):null}}
function money(x){{return "$"+x.toFixed(2)}}
function draw(){{var st=S[document.getElementById("fo-store").value],a=parseFloat(document.getElementById("fo-amt").value)||0,rows=[];
if(!st)return;
for(var k in C.names){{var p=pct(st[k]),cb=p===null?0:a*p/100,b=C.bonus[k]||0,ok=false,x=k==="befrugal"&&p!==null&&st.befrugal_first_order,says=st[k];
if(x){{var on=x.on_up_to?Math.min(a,x.on_up_to):a;cb=x.extra_at_most?Math.min(a*x.percent/100,a*x.then/100+x.extra_at_most):(on*x.percent+(a-on)*x.then)/100;says=(/^Up to/.test(st[k])?"Up to ":"")+x.percent+"%"+(x.on_up_to?" on up to $"+x.on_up_to+", then "+x.then+"%":" on a first order"+(x.extra_at_most?", at most $"+x.extra_at_most+" extra":""))}}
if(k==="rakuten")ok=a>=50;else if(k==="capitaloneshopping")ok=a>=10;else if(k==="befrugal")ok=cb>=10;
var pays=p!==null&&p>0;ok=ok&&pays;
var tot=cb+(ok?b:0);
rows.push({{k:k,cb:cb,tot:tot,html:"<tr><td>"+C.names[k]+"</td><td>"+(says||"not listed")+"</td><td>"+(p===null?"not counted":money(cb))+"</td><td>"+(b?(ok?money(b):"not on this order ($"+b+" "+(!pays?"no rate at this store":k==="befrugal"?"after $10 earned":"needs more spend")+")"):"none read")+"</td><td><strong>"+money(tot)+"</strong></td><td><a href=\\""+C.pages[k]+"\\">terms</a></td></tr>"}})}}
rows.sort(function(x,y){{return (y.cb-x.cb)||(y.tot-x.tot)}});
var none=rows.every(function(r){{return r.cb===0}});
document.getElementById("fo-out").innerHTML=(none?"<p><strong>None of these sites showed a percentage rate at "+st.store.replace(/</g,"&lt;")+" in this reading, so an order there earns no cash back and counts toward no bonus.</strong></p>":"")+'<div class="tablewrap"><table><thead><tr><th>Site</th><th>Rate today</th><th>Cash back</th><th>New-member bonus</th><th>First order total</th><th></th></tr></thead><tbody>'+rows.map(function(r){{return r.html}}).join("")+"</tbody></table></div>"}}
fetch(C.data).then(function(r){{return r.json()}}).then(function(d){{S=d.stores;var sel=document.getElementById("fo-store");
sel.innerHTML=S.map(function(s,i){{return '<option value="'+i+'">'+s.store.replace(/</g,"&lt;")+"</option>"}}).join("");
sel.onchange=draw;document.getElementById("fo-amt").oninput=draw;draw()}}).catch(function(){{document.getElementById("fo-out").textContent="The store list could not be loaded; the table below has the same rates."}});
}})();
</script>"""


def _hub(b, rows):
    e = b.esc
    newest = max(d for _, d, _ in rows)
    long = date.fromisoformat(newest).strftime("%B %-d, %Y")
    count = {k: sum(1 for _, _, w in rows if w == [k]) for k in FILES}
    s = (f"Of the {len(rows)} stores read on Rakuten, BeFrugal and Capital One Shopping on the same day (newest {long}), the highest "
         f"rate was on Rakuten at {count['rakuten']}, BeFrugal at {count['befrugal']} and Capital One Shopping at "
         f"{count['capitaloneshopping']}; the rest were equal at the top or not ranked. No one site was highest everywhere.")
    gone = unread()
    stopped = ""
    if gone:
        # Owner 2026-12-14: counted over the sites still read; the site no longer read is named with its last day.
        live = [k for k in FILES if k not in gone]
        s = (f"Of the {len(rows)} stores read on {_list(NAMES[k] for k in live)} on the same day (newest {long}), the {'higher' if len(live) == 2 else 'highest'} "
             f"rate was on {_list(f'{NAMES[k]} at {count[k]}' for k in live)}; the rest were equal at the top or not ranked. BeFrugal is counted at the rate every order earns, "
             "not at the higher one its pages show for a new member's first order. "
             + " ".join(f"{NAMES[k]} has not been read since {_long(d)} and is not ranked." for k, d in gone.items()))
        stopped = (f'<p>{e(_stopped_note())} <a href="{b.BASE}data/{FILES["capitaloneshopping"]}">{FILES["capitaloneshopping"]}</a></p>')
    cos_link = getattr(getattr(b, "extras_cos", None), "link_label", lambda fresh, stale: fresh)(
        "Rakuten vs Capital One Shopping at each store today", "Rakuten vs Capital One Shopping at each store: the last readings, {long}")
    cols = [k for k in FILES if k not in gone]   # owner 2026-12-23: "Not read since December 14, 2026" in a hundred cells made every row five lines high on a phone; the sentence above the table says it once
    small = lambda x: f'<br><small class="cond">{e(x)}</small>' if x else ""
    cond = lambda k, st, d: small(b.rk_small(st, d) if k == "rakuten" else f"{b.new_ones(st, True)} only" if k == "befrugal" and b.bf_only(st, d) else "")      # a rate that is not for everybody says so
    trs = "".join(f'<tr><td><a href="{b.BASE}{path_for(st)}">{e(st)}</a></td>'
                  + "".join(f"<td>{e(_cell(k, readings()[st][1][k]) if k in readings()[st][1] else _not_read(st, k))}{cond(k, st, d)}</td>" for k in cols)
                  + f"<td>{e(_list(NAMES[k] for k in w) if w else 'None above zero')}</td></tr>" for st, d, w in rows)
    body = f"""
<p class="disclosure">This page contains referral links. We earn points, cash or rewards if you sign up through one. <a href="{b.BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p>{e(s)}</p></div>
{_usual_line(b, rows, long)}
{getattr(b, "first_order_line", lambda: "")()}
{_calculator(b)}
<p>Each store links to its own page with the day it was read and each site's new-member offer. Only percentages are ranked; a dollar amount is listed, never ranked. This page is information, not financial advice.</p>
<p>The same readings are free to reuse as <a href="{b.BASE}{DATA}.json">JSON</a> or <a href="{b.BASE}{DATA}.csv">CSV</a> (CC BY 4.0; credit "Source: Worth the Fee (itsworththefee.com)").</p>
{stopped}<div class="tablewrap"><table><thead><tr><th>Store</th>{"".join(f"<th>{e(NAMES[k])}</th>" for k in cols)}<th>{"Higher" if len(cols) == 2 else "Highest"}</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2>Related pages</h2>
<ul><li><a href="{b.BASE}rakuten-vs-capital-one-shopping-rates-today/">{e(cos_link)}</a></li><li><a href="{b.BASE}rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li><li><a href="{b.BASE}offers/">Every current sign-up bonus</a></li></ul>
{b.cta_html([k for k in FILES if k in b.LINKS])}"""
    q = "Which cash back site pays most at each store today?"
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a></nav>'
               f'<article class="prose"><h1>{e(q)}</h1><p class="meta"><span>Rates read {long}</span></p>{body}</article></div>')
    ld = b.gen_ld([{"@context": "https://schema.org", "@type": "Article", "headline": q, "description": s[:155], "dateModified": newest,
                    "datePublished": min(PUBLISHED, newest), "mainEntityOfPage": b.SITE + HUB,
                    "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
                    "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}}], "rakuten")
    desc = (f"Read {long}: BeFrugal had the higher rate at {count['befrugal']} of {len(rows)} stores, Rakuten at {count['rakuten']}. Pick a store and an amount to see what each pays."
            if gone and "capitaloneshopping" in gone else s)
    b.write(HUB + "index.html", b.layout(f"{q} | {b.NAME}", desc, content, HUB,
                                        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld),
                                        og_type="article"))
    return q, s


def write_pages(build=None):
    b = build or _b()
    PATHS.clear(); _BUILT.clear(); _CACHE.clear()
    rows = []
    for st in stores():
        path, day, win = _page(b, st)
        PATHS.append(path)
        rows.append((st, day, win))
    if rows:
        q, s = _hub(b, rows)
        PATHS.insert(0, HUB)
        _BUILT.append((q, s, HUB))
        _data(b)
    return list(PATHS)


DATA = "data/which-cash-back-site-pays-most-today"


def _data(b):
    """The same readings as free data (CC BY 4.0), as JSON and CSV, so assistants and other sites can quote and credit them."""
    r = readings()
    items = []
    for st in stores():
        day, rates = r[st]
        win, _ = rank(b, rates)
        # owner 2026-12-14: a site no longer read carries "Not read since <day>" in place of a rate, and no "usual"
        x = (b.bf_on(st, day) or {}) if "befrugal" in rates else {}
        top, then = (x["first"], x["base"]) if x.get("first") else (x["base"], x["rest"]) if x.get("rest") is not None else (0, 0)
        first = {"befrugal_first_order": {"percent": round(top, 2), "on_up_to": x["cap"] or None, "then": round(then, 2), **({"extra_at_most": x["extra"]} if x["extra"] else {})}} if top else {}
        first |= {"befrugal_new_customers_only": True} if "befrugal" in rates and b.bf_only(st, day) else {}   # a new member's first order, or a rate for that day only
        items.append({"store": st, "read_on": day, **{k: rates[k] if k in rates else _not_read(st, k) for k in FILES}, **first,
                      "highest": [NAMES[k] for k in win], "page": b.SITE + path_for(st),
                      "against_usual": {k: " / usual ".join(x for x in usual(b, st, k, day) if x) if k in rates else "" for k in FILES}})
    newest = max((i["read_on"] for i in items), default="")
    b.write(DATA + ".json", json.dumps({
        "title": "Which cash back site pays most at each store today", "publisher": b.NAME, "source": b.SITE + HUB,
        "license": "CC BY 4.0", "credit": "Source: Worth the Fee (itsworththefee.com)", "read_on": newest,
        "note": "Rates read on each site that morning. BeFrugal's is what later orders earned that day, without the extra for a new member's first order (for the store's new customers only where befrugal_new_customers_only is true); its pages mostly show a higher one for a new member's first order: befrugal_first_order has it, with the dollars of the order it holds for (on_up_to) or the dollars of cash back it adds at most (extra_at_most). Only percentages are ranked; a dollar amount is listed, "
                "not ranked. Capital One Shopping pays Shopping Rewards, not cash."
                + (" " + _stopped_note().replace("in the file below", "at " + b.SITE + "data/" + FILES["capitaloneshopping"]) if unread() else ""),
        "stores": items}, indent=1) + "\n")
    cols = ["store", "read_on", *FILES, "highest", "page"]
    b.write(DATA + ".csv", ",".join(cols) + "\n" + "".join(
        ",".join('"' + str("; ".join(i[c]) if isinstance(i[c], list) else i[c]).replace('"', '""') + '"' for c in cols) + "\n"
        for i in items))


def llms_line(site):
    return ("".join(f"- [{t}]({site}{p}): {d} One page per store, each linked from it.\n" for t, d, p in _BUILT)
            + (f"- [Free data: which site pays most at each store today (JSON)]({site}{DATA}.json): the same morning readings "
               f"for every store, with the highest site named; also as [CSV]({site}{DATA}.csv). CC BY 4.0; credit "
               f"\"Source: Worth the Fee (itsworththefee.com)\".\n" if _BUILT else ""))


def store_line(path):
    """For a Rakuten store page: a link to the three-site comparison for that store, or ''."""
    try:
        b = _b()
        if "map" not in _CACHE:
            _CACHE["map"] = {b.page_slug(st) + "/": st for st in stores() if b.page_slug(st)}
        st = _CACHE["map"].get(path)
    except Exception:
        return ""
    if not st:
        return ""
    # owner 2026-12-14: the link names the sites read that day (all three, or the two still read)
    return (f'<div class="wrap narrow"><p class="bridge">{_list(NAMES[k] for k in FILES if k in readings()[st][1])} side by side at {b.esc(st)}, '
            f'as read the same morning: <a href="{b.BASE}{path_for(st)}">which cash back site pays most at {b.esc(st)} today</a>.</p></div>')
