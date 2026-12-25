"""Amex cards with no annual fee: the sum and the tables of /amex-cards-with-no-annual-fee/ (content/amex-cards-with-no-annual-fee.md), owner 2026-12-23, finished 2026-12-24.

People ask assistants which American Express card has no annual fee and a welcome offer, and are told of cards that closed years ago. What nobody shows is the sum for one's own month:
type what you pay by card online, at supermarkets, for gas, at restaurants and for the rest, and see what each of six cards gives back in a year and, with its welcome offer, in the
first one. A card with 2% on everything stands beside them, because it beats them once half of the money goes elsewhere. The box names the card that pays most, ours or not. Only Blue
Cash Everyday stands at the button: on December 8, 2026 the list behind our link had no other card without a fee.

build.py calls three things here:
  own(...)                the page's button, its words and the box at the end are those of the Blue Cash Everyday page, word for word (AMEX_CARD, AMEX_BOX, AMEX_WORDS)
  tokens(text, where)     {{nofee:...}} in the page: the cards with their offers, the two tables, where they were read, the day
  place()                 after the pages are written: the box at the top, with the page's own join line in it, behind the answer; then the sentence on the home page

Typed by hand, one row a card: research/no-fee-amex.csv. ONLY what AwardWallet or Doctor of Credit says goes in there (the owner's rule for public offers: Amex's own pages are closed to
programs), with the day it was read and, for a post, the post's own day; what neither of them says is left out of the sum and named on the page (Bread Rewards, Schwab's offer of today).
A newer offer typed in research/amex-cards.csv is on this page with the next build. An offer with a last day (ends, for the words in offer) leaves by itself, on the page and in the sum.
extras_nofee.js does the sums; answer() writes the same words for the month the page opens with, so that they stand there without JavaScript. An address can hold a month:
?online=250&supermarkets=350&gas=100&restaurants=100&other=200. A press on the button in the box is referral_click with the position "nofee"; the sum's use is calculator_use, card "no-fee".
When stale.py names the page: read the sources in the CSV again, type what changed with its day, then the day at the top of the page. Doctor of Credit's $250 for Blue Cash Everyday, with the
day of that list, stands in _higher() (and in build.py, in the words of the Blue Cash link page, which this page repeats).
Undo: delete content/amex-cards-with-no-annual-fee.md (the sentence on the home page leaves with it) and the sentence that links to it on /amex-blue-cash-preferred-vs-everyday/. ON takes
only the box away, HOME_ON only the sentence on the home page."""
import csv
import html
import json
import re
from datetime import date
from pathlib import Path

import extras_tools as x

ROOT = Path(__file__).parent
SLUG = "amex-cards-with-no-annual-fee"
ON = True
HOME_ON = True   # one sentence on the home page, behind the one about the Platinum Card
JS = ROOT / "extras_nofee.js"
CARDS = ROOT / "research" / "no-fee-amex.csv"
FIELDS = (("online", "Online orders"), ("supermarkets", "Supermarkets"), ("gas", "Gas"), ("restaurants", "Restaurants"), ("other", "Everything else"))   # the order of the rates in the CSV, too
MONTH = (250, 350, 100, 100, 200)   # the month the page opens with: an example, $1,000 in all
# What a card pays more under a condition the five fields do not ask for: {card: (field, rate, up to how much a year, 0 for no limit read)}. Rakuten's: its terms, read December 21, 2026, and
# Doctor of Credit, November 12, 2026; past the limit 1%. Albertsons': Doctor of Credit, October 14, 2026.
IF = {"rakuten": (0, 4, 10000), "albertsons": (1, 3, 0)}
FLAT = 2                          # the card beside them: 2% on everything
OFFER = re.compile(r"(As high as )?(\$)?([\d,]+)(?: (?:points|miles))?(?: and (one hotel night))? after \$([\d,]+) in ((\d+) (months|days))")


def _long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def _num(v):
    v = float(v)
    return int(v) if v == int(v) else v


def cards():
    """The six rows with their offers. An offer typed in research/amex-cards.csv on a later day counts before the one here, with its own day and source."""
    typed, out = {r["card"]: r for r in csv.DictReader((ROOT / "research" / "amex-cards.csv").open())}, []
    for r in csv.DictReader(CARDS.open()):
        t = typed.get(r["card"])
        said, read, at, link, dated = (t["offer"], t["read"], t["read_at"], t.get("link", ""), "") if t and t["read"] > r["read"] else (r["offer"], r["read"], r["source"], r["link"], r["dated"])
        ends = r["ends"] if r["ends"] and said == r["offer"] and read <= r["ends"] else ""   # a last day belongs to one offer: other words, or the same ones read after that day, have none
        m = OFFER.fullmatch(said) if said else None   # words it cannot read stay in the table and out of the sum; place() names the card in the build's output
        num = lambda s: int(s.replace(",", ""))
        over = bool(ends) and ends < date.today().isoformat()
        out.append({**r, "rates": [_num(r[k]) for k in ("online", "groceries", "gas", "restaurants", "other")], "limit": int(r["limit"] or 0), "cents": _num(r["cents"]), "said": said, "offer_read": read, "offer_at": at,
                    "offer_link": link, "offer_dated": dated, "ends": ends, "over": over, "unread": bool(said) and not m,
                    "counts": {"n": num(m.group(3)), "spend": num(m.group(5)), "time": m.group(6), "months": int(m.group(7)) // (30 if m.group(8) == "days" else 1), "most": bool(m.group(1)),
                               "night": bool(m.group(4))} if m and not over else None})
    return out


# ---- the words beside the button ----
def own(like, card, name, words):
    """The page is about six cards and our link leads to one of them: its button and the box at its end say what that card's own page (like) says, word for word."""
    card[SLUG], name[SLUG], words[SLUG] = card[like], name[like], words[like]


# ---- the numbers and tables in the text ----
def _offer(c, first=str):
    """"As high as $200 after $2,000 in 6 months, through January 13, 2027"; an offer that has ended is named as ended, one that nobody could confirm as not confirmed."""
    if not c["said"]:
        return first(c["none"] or "none found")
    if c["over"]:
        return first(f"no offer read since the last one ended on {_long(c['ends'])}")
    return first(c["said"]) + (f", through {_long(c['ends'])}" if c["ends"] else "") + (f", {c['but']}" if c["but"] else "")


def _amex(running=False):
    """The three cards on AwardWallet's list, in one sentence; running: only those with an offer today."""
    low = lambda s: s[:1].lower() + s[1:]
    return _and([f"{c['short']} ({_offer(c, low)})" for c in cards() if c["key"] in ("bce", "hilton", "delta") and (c["counts"] or not running)])


def _span(days):
    """"on December 24, 2026"; "between December 24, 2026 and January 7, 2027" when not all was read on one day."""
    a, b = min(days), max(days)
    return f"on {_long(a)}" if a == b else f"between {_long(a)} and {_long(b)}"


def _read(rows):
    return _span([d for c in rows for d in (c["read"], c["offer_read"])])


def _ours():
    """(amount, day) of Blue Cash Everyday behind our own link, as a person last read it (research/amex-link-offers.csv)."""
    n, _, day = x._b().amex_link_offers()["Blue Cash Everyday Card"]
    return n, day


def _higher():
    """The public offer of Blue Cash Everyday that Doctor of Credit names, beside what our own link showed."""
    n, day = _ours()
    more = int(re.sub(r"\D", "", n) or 0) < 250
    return (f"- **{'A higher public offer than ours is on record.' if more else 'Another public offer.'}** Doctor of Credit's list, updated December 16, 2026, names $250 for Blue Cash Everyday after $2,000 in 6 months, "
            f"or $200 and 10% back on dining, up to $150. That is one source, and we earn nothing from it. Our own link showed as high as {n} when it was last read, on {_long(day)}.\n")


def _hilton():
    """The one line about Hilton's offer; it leaves with the offer."""
    c = next(c for c in cards() if c["key"] == "hilton")
    k = c["counts"]
    if not (k and k["night"]):
        return ""
    return (f"- **Hilton's is the largest for somebody who stays at Hilton hotels.** {k['n']:,} points are about {_usd(k['n'] * c['cents'] / 100)} at {c['cents']} cents, "
            "and the free night comes on top. To anybody else it is worth less.\n")


PAYS = {"bce": "3% on U.S. online retail, at U.S. supermarkets and at U.S. gas stations, on up to $6,000 a year each", "hilton": "5 points per dollar at U.S. supermarkets, restaurants and gas stations, 7 at Hilton",
        "delta": "2 miles per dollar at restaurants and with Delta", "schwab": "The same on everything",
        "rakuten": f"{IF['rakuten'][1]}% on orders that start at Rakuten, on top of the store's rate there, on up to ${IF['rakuten'][2]:,} a year; 2% at grocery stores and restaurants",
        "albertsons": f"3% on gas, restaurants, streaming and utilities; {IF['albertsons'][1]}% in the stores of Albertsons, Safeway, Vons, Jewel-Osco, ACME and their sisters, 5% on orders at their websites"}
REST = {"": "{}%", "points": "{} points", "miles": "{} mile"}


def _rates():
    out = ["| Card | Pays more on | The rest |", "|---|---|---|"]
    return "\n".join(out + [f"| {c['short']} | {PAYS[c['key']]} | {REST[c['unit']].format(c['rates'][4])} |" for c in cards()])


def _offers():
    out = ["| Card | Public welcome offer | A month, to reach it |", "|---|---|---|"]
    for c in cards():
        k = c["counts"]
        need = f"${-(-k['spend'] // k['months']):,}" if k else ""
        out.append(f"| {c['short']} | {_offer(c, lambda s: s[:1].upper() + s[1:])} | {need} |")
    return "\n".join(out)


def _list():
    """(day, number of cards, {short name: amount}): the whole list behind our own link when a person last read it, and which of the six stood on it. research/amex-link-offers.csv has a
    row for each reading; one with four amounts or more is a whole list. On December 8, 2026 it had four cards, and one of them was among the six."""
    amounts = [(r["read"], {k: v for k, v in r.items() if k != "read" and v}) for r in x._b().amex_link_rows()]
    day, got = [a for a in amounts if len(a[1]) >= 4][-1]
    return max(day, "2026-12-08"), len(got), {c["short"]: got[c["card"]].split(" after ")[0] for c in cards() if c["card"] in got}


def _behind():
    """What our button is good for. It follows the list: a whole one typed after December 8 is named with its day and its cards."""
    day, n, mine = _list()
    said = "Our button opens on the Platinum Card, which costs $895 a year; another card has to be chosen from the list behind it. "
    if day == "2026-12-08":   # the readings of December 5, 6 and 8, as on /amex-gold-referral-link-december-2026/ and /amex-referral-offer-how-it-works/
        said += (f"On {_long(day)} that list had four: Platinum, Gold, Blue Cash Preferred and Blue Cash Everyday. Three days before it had [shown 13](/amex-referral-offer-how-it-works/), most of which we did not "
                 "write down. So do not count on it for Hilton Honors, Delta SkyMiles Blue or the Schwab card. Rakuten's own and Albertsons forU come from another bank; for those it is of no use.")
    elif not mine:
        return said + f"On {_long(day)} that list had {n}, and none of the six on this page. So it is of no use for them."
    else:
        said += (f"On {_long(day)} that list had {n}. Without an annual fee: {_and([f'{k} (as high as {v})' for k, v in mine.items()])}. "
                 f"For the other{'' if len(mine) == 5 else ' ' + NUMBER[6 - len(mine)]} on this page it is of no use.")
    return said + f" Amex shows the offer attached to you before you accept the card. If it is lower than {_ours()[0]} for Blue Cash Everyday, compare it with Amex's own page first."


def _earn():
    """Which of the six the button is for. It stands behind the site's own sentences about its link, which are in the page's text, word for word as on the other Amex pages."""
    day, _, mine = _list()
    if day == "2026-12-08" or len(mine) == 1:
        return f"Of the six cards here it is for one, {next(iter(mine)) if day != '2026-12-08' else 'Blue Cash Everyday'}."
    return f"Of the six cards here the list behind it had {_and(list(mine)) if mine else 'none'} on {_long(day)}."


NUMBER = ["none", "one", "two", "three", "four", "five", "six"]


def _where():
    """Where the rates were read, and the offers with them, each source with its day and, for a post, with the post's own day."""
    rows, by = cards(), {}
    one = len({c["read"] for c in rows}) == 1
    for c in rows:
        by.setdefault((c["source"], c["link"], c["dated"], c["read"]), []).append(c["short"])
    said = [f"{_and(names)} at [{at}]({link})" + (f" (post of {_long(dated)})" if dated else "") + ("" if one else f", read {_long(day)}") for (at, link, dated, day), names in by.items()]
    return (f"Read on {_long(rows[0]['read'])}: " if one else "") + "; ".join(said) + "."


def _later():
    """An offer typed later in research/amex-cards.csv is named with its own place and day."""
    by = {}
    for c in cards():
        if c["said"] and (c["offer_at"], c["offer_read"]) != (c["source"], c["read"]):
            by.setdefault((c["offer_at"], c["offer_link"], c["offer_read"]), []).append(c["short"])
    return "".join(f" The offer{'s' if len(names) > 1 else ''} of {_and(names)} {'were' if len(names) > 1 else 'was'} read again on {_long(day)}, at {f'[{at}]({link})' if link else at}."
                   for (at, link, day), names in by.items())


def _and(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def tokens(text, where=""):
    if "{{nofee:" not in text:
        return text
    rows = cards()
    made = {"day": lambda: _long(min(c["offer_read"] for c in rows if c["key"] in ("bce", "hilton", "delta"))),   # AwardWallet's list: the oldest of its three days
            "amex": _amex, "open": lambda: _amex(True), "higher": _higher, "hilton": _hilton, "rates": _rates, "offers": _offers, "where": _where, "later": _later, "behind": _behind, "earn": _earn,
            "link": lambda: f"/{SLUG}/?online=600&supermarkets=0&gas=0&restaurants=0&other=0#ncs"}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)]()
    return re.sub(r"\{\{nofee:([a-z]+)\}\}", one, text)


# ---- the sum, as extras_nofee.js does it ----
def _usd(v):
    return f"${int(v + 0.5 + 1e-9):,}"


def _full(v):
    return f"${v:,.2f}" if v % 1 else f"${int(v):,}"


def _back(c, month, better=False):
    """What a year of such months brings, in the card's own unit: dollars, points or miles. better: under the card's own condition (IF), so that every online order starts at Rakuten, or all
    groceries come from Albertsons' stores."""
    got, (field, high_if, limit_if) = 0, IF[c["key"]] if better else (None, 0, 0)
    for i, rate in enumerate(c["rates"]):
        year, high, limit = month[i] * 12, high_if if i == field else rate, limit_if if i == field else c["limit"]
        top = min(year, limit) if limit and high > 1 else year
        got += top * high + (year - top)
    return got if c["unit"] else got / 100


def _worth(c, units):
    return units * c["cents"] / 100 if c["unit"] else units


def sums(month):
    """[{card, a year, first year, ...}], the one that pays most first; what extras_nofee.js shows."""
    out, total = [], sum(month)
    for i, c in enumerate(cards()):
        back, k = _back(c, month), c["counts"]
        reach = bool(k) and total * k["months"] >= k["spend"]
        out.append({"c": c, "back": back, "y": int(_worth(c, back) + 0.5 + 1e-9), "f": int(_worth(c, back + (k["n"] if reach else 0)) + 0.5 + 1e-9), "reach": reach, "at": i})
    return sorted(out, key=lambda r: (-r["y"], -r["f"], r["at"]))


def answer(month=MONTH):
    """The answer and the table for one month, word for word as extras_nofee.js writes them: they stand in the page for the month it opens with, also without JavaScript. Change both files
    or none, and hold them against each other: on December 24, 2026 they agreed over 7,009 months."""
    rows, total = sums(month), round(sum(month), 2)
    if not total:
        return "<p>Type what you pay by card in a month.</p>"
    flat, by = total * 12 * FLAT / 100, {r["c"]["key"]: r for r in rows}
    plain, top, cash, first = int(flat + 0.5 + 1e-9), rows[0], next(r for r in rows if not r["c"]["unit"]), max(rows, key=lambda r: r["f"])
    own, via = _back(by["albertsons"]["c"], month, True), _back(by["rakuten"]["c"], month, True)
    unit = lambda r, before: before + r["c"]["unit"] if r["c"]["unit"] else ""
    year = lambda r: ("about " if r["c"]["unit"] else "") + _usd(r["y"])

    def one(r, bare=False):
        return ("up to " if r["reach"] and r["c"]["counts"]["most"] else "about " if r["c"]["unit"] and not bare else "") + _usd(r["f"])
    name, a_flat, said = top["c"]["short"], f"card with {FLAT}% on everything", []
    head = (f"A {a_flat} pays more: {_usd(flat)} a year." if plain > top["y"] else f"{name} and a {a_flat} pay the same: {year(top)} a year." if plain == top["y"] else
            f"{name} pays the most: {year(top)} a year{unit(top, ', in ')}.")
    if plain > top["y"]:
        said.append(f"Of the six here {name} pays the most: {year(top)} a year{unit(top, ', in ')}.")
    if top["c"]["unit"]:
        said.append(f"In cash it is {cash['c']['short']}: {_usd(cash['y'])}.")
    if first["f"] > top["f"]:
        said.append(f"In the first year {first['c']['short']} comes out ahead: {one(first)}{unit(first, ' in ')}, with its welcome offer.")
    elif top["reach"]:
        said.append(f"In the first year {one(top)}, with its welcome offer.")
    elif k := top["c"]["counts"]:
        said.append(f"Its welcome offer asks for ${k['spend']:,} in {k['time']}; this comes to {_full(round(total * k['months'], 2))}.")
    both = max(top["y"], plain)
    if int(own + 0.5 + 1e-9) > both:
        said.append(f"If all your groceries come from {'its own stores, it pays' if top['c']['key'] == 'albertsons' else 'Safeway, Vons or a sister store, their card, Albertsons forU, pays more:'} {_usd(own)} a year.")
    if int(via + 0.5 + 1e-9) > both:
        said.append(f"If every online order starts at Rakuten, Rakuten's own card pays more: {_usd(via)} a year.")
    lines = list(rows)
    lines.insert(next((i for i, r in enumerate(rows) if r["y"] < plain or plain > top["y"]), len(rows)), None)
    body = ""
    for i, r in enumerate(lines):
        if r is None:
            body += _row(f"A {FLAT}% card", _usd(flat), _usd(flat), f"{FLAT}% on everything, to compare with: you may have one already.", i == 0)
            continue
        c, k = r["c"], r["c"]["counts"]
        if c["key"] == "bce":
            note = "." + (f" Past ${c['limit']:,} a year its 3% is 1%." if any(v * 12 > c["limit"] for v in month[:3]) else "")
        elif c["key"] == "schwab":
            note = "Only with a Schwab account."
        elif c["key"] == "albertsons":
            note = "Also the card of Safeway, Vons, Jewel-Osco, ACME and others." + (f" {_usd(own)} with all groceries from their stores." if month[1] else "")
        elif c["key"] == "rakuten":
            note = f"{_usd(via)} if every online order starts at Rakuten." if month[0] else "It is made for orders that start at Rakuten."
        else:
            note = f"{int(r['back'] + 0.5 + 1e-9):,} {c['unit']} a year, counted at {c['cents']} cents each." + (" In the first year a free night, too." if r["reach"] and k["night"] else "")
        late = (" Its welcome offer is not confirmed, so none is counted." if c["none"] and not c["said"] else " No welcome offer is counted.") if not k else "" if r["reach"] else f" Its offer asks for ${k['spend']:,} in {k['time']}."
        body += _row(c["short"], _usd(r["y"]), one(r, True), note + late, i == 0, c["key"] == "bce")
    return (f'<p class="ncsh"><strong>{html.escape(head)}</strong></p><p>{html.escape(" ".join(said))}</p>'
            f'<table class="ncstab"><thead><tr><th scope="col">Card</th><th scope="col">A year</th><th scope="col">First year</th></tr></thead><tbody>{body}</tbody></table>')


def _row(name, year, first, note, win, join=False):
    e, way = html.escape, 'Behind our button: <a href="#ncs-join">how to get to it</a>' if join else ""
    return f'<tr{" class=" + chr(34) + "win" + chr(34) if win else ""}><th scope="row">{e(name)}</th><td>{year}</td><td>{first}</td></tr><tr class="ncsn"><td colspan="3">{way}{e(note)}</td></tr>'


# ---- the box ----
STYLE = ("<style>.ncsfirst{display:flex;flex-direction:column}.ncsfirst .ncs{order:1}.ncsfirst .answer{order:2;margin-top:0}"
         ".ncs{margin:0 0 20px;padding:14px 16px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card)}.ncs [hidden]{display:none!important}.ncs p{margin:0 0 10px}"
         ".ncs .ncst{margin:0 0 8px;font-weight:700}.ncsrow{display:flex;gap:10px;margin:0 0 10px}.ncsrow>*{flex:1 1 0;min-width:0}.ncs label{display:block;margin:0 0 4px;font-size:14px;font-weight:600}"
         ".ncsf{display:flex;align-items:center;box-sizing:border-box;height:46px;padding:0 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg)}.ncsf:focus-within{outline:2px solid var(--link)}"
         ".ncsf input{box-sizing:border-box;width:100%;min-width:0;height:42px;padding:0;border:0;outline:0;background:none;color:var(--text);font:inherit;font-size:17px}"
         ".ncs .ncsall{align-self:flex-end;margin:0 0 11px}.ncs.wait .ncsout{visibility:hidden}.ncsout{overflow-wrap:anywhere}.ncsout .ncsh{margin:14px 0 6px;font-size:21px;line-height:1.3}"
         ".ncstab{width:100%;border-collapse:collapse;margin:0 0 10px;font-size:16px}.ncstab th,.ncstab td{padding:8px 0 0;border:0;background:none;text-align:left;vertical-align:top;font-weight:400;color:var(--text)}"
         ".ncstab td+td,.ncstab th+td,.ncstab thead th+th{padding-left:10px;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.ncstab thead th{padding:0 0 4px;font-size:14px;font-weight:600}"
         ".ncstab tbody tr:not(.ncsn)>*{border-top:1px solid var(--line)}.ncstab .win>*{font-weight:700}.ncstab .ncsn td{padding:0 0 8px;font-size:14px;line-height:1.4;color:var(--muted)}"
         ".ncstab a{color:inherit}#ncs-join{scroll-margin-top:90px}.ncs .ncsfine{font-size:14px;line-height:1.45;color:var(--muted)}.ncs .amexjoin{margin-top:14px}.ncs .amexjoin .amexnot{margin:0!important}"
         ".ncs .minicta .btn{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box}</style>")


def box(b, join):
    """The sum. Its fields are hidden until the script has run; without it the example stands there."""
    e, rows = html.escape, cards()
    out = {"k": [k for k, _ in FIELDS], "flat": FLAT, "c": []}
    for c in rows:
        k = c["counts"]
        out["c"].append({"k": c["key"], "n": c["short"], "r": c["rates"], **({"l": c["limit"]} if c["limit"] else {}), **({"u": c["unit"], "v": c["cents"]} if c["unit"] else {}), **({"a": IF[c["key"]]} if c["key"] in IF else {}),
                         **({"o": [k["n"], k["spend"], k["months"], int(k["most"]), int(k["night"]), k["time"]]} if k else {}), **({"end": int(c["ends"].replace("-", ""))} if k and c["ends"] else {}), **({"x": 1} if c["none"] and not c["said"] else {})})
    field = lambda i: (f'<div><label for="ncs-{i}">{FIELDS[i][1]}</label><span class="ncsf"><span aria-hidden="true">$</span><input id="ncs-{i}" type="text" inputmode="decimal" autocomplete="off" '
                       f'maxlength="12" enterkeyhint="done" value="{MONTH[i]}"></span></div>')
    names = "|".join(["online", "supermarkets", "groceries", "gas", "restaurants", "dining", "other"])
    wait = (f'<script>/[?&]({names})=/i.test(location.search)&&(document.getElementById("ncs").className+=" wait",setTimeout(function(){{document.getElementById("ncs").className="ncs"}},4000))</script>')
    said = f"An example: ${MONTH[0]} a month online, ${MONTH[1]} at supermarkets, ${MONTH[2]} for gas, ${MONTH[3]} at restaurants and ${MONTH[4]} for the rest."
    return (f'{STYLE}<div class="ncs" id="ncs">{wait}<p class="ncst" id="ncs-t">What do you pay by card in a month?</p><div id="ncs-in" role="group" aria-labelledby="ncs-t" hidden>'
            f'<div class="ncsrow">{field(0)}{field(1)}</div><div class="ncsrow">{field(2)}{field(3)}</div><div class="ncsrow">{field(4)}<p class="ncsall" id="ncs-all">In all ${sum(MONTH):,} a month, an example</p></div></div>'
            f'<noscript><p>{said} Your own numbers need JavaScript here; the tables further down show what each card pays.</p></noscript>'
            f'<p id="ncs-msg" role="status" hidden></p><div class="ncsout" id="ncs-out" aria-live="polite">{answer()}</div>'
            f'<p class="ncsfine">Twelve such months on that one card, paid in full. Rates and offers as read {_read(rows)}; sources below.</p>{join}</div>'
            f'<script type="application/json" id="ncs-f">{json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'
            f'<script>document.addEventListener("DOMContentLoaded",function(){{{b.served(JS.read_text()).strip()}}});</script>')


NOT_FOR = "if you carry a balance, or if a card you have already pays 3% online. Too late for an order you place today, unless Amex gives you a card number at once; the card itself comes by mail."
NOT_HERE = "if another card comes out ahead in the sum above, if you carry a balance, or if you have or had this card: then there may be no welcome offer."


def _box_on_page(b):
    f = b.OUT / SLUG / "index.html"
    if not (ON and f.exists() and JS.exists()):
        return 0
    page = f.read_text()
    top = re.search(r'<div class="amexfirst">(<p class="meta">.*?</p>)(<div class="answer">.*?</div>)(<div class="amexjoin">.*?</div>)</div>', page, re.S)
    if not top or 'id="ncs"' in page:
        return 0
    meta, answer, join = top.groups()
    join = join.replace('<div class="amexjoin">', '<div class="amexjoin" id="ncs-join">').replace('data-pos="top"', 'data-pos="nofee"').replace(NOT_FOR, NOT_HERE)   # presses in the box are counted apart (referral_click)
    f.write_text(page[:top.start()] + f'<div class="ncsfirst">{meta}{answer}{box(b, join)}</div>' + page[top.end():])
    return 1


def _home(b):
    """The sentence on the home page: behind the one about the Platinum Card at its top (extras_order.py AMEX_HOME_ON, until December 31, 2026), then under the one in its lower part
    (build.py amex_december_line), and in a section of its own there once that one has left, too."""
    f = b.OUT / "index.html"
    if not (HOME_ON and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return False
    page, link = f.read_text(), lambda style="": f'<a href="{b.BASE}{SLUG}/"{style}>What six of them give back for your own month</a>.'
    if ">What six of them give back for your own month</a>" in page:
        return True
    if m := re.search(r'<p class="lede"[^>]*>Thinking about the Amex Platinum(?:(?!</p>).)*(?=</p>)', page, re.S):
        at, said = m.end(), " Rather an Amex card with no annual fee? " + link(' style="color:inherit"')
    elif (at := page.find('<section class="all homeamex">')) >= 0:
        at, said = page.index("</div></section>", at), f"<p>Rather an Amex card with no annual fee? {link()}</p>"
    elif (at := page.find('<section class="all homemore">')) >= 0:
        said = f'<section class="all homeamex"><div class="wrap narrow"><p>Thinking about an Amex card with no annual fee? {link()}</p></div></section>'
    else:
        return False
    f.write_text(page[:at] + said + page[at:])
    return True


def place():
    """The box above the short answer on the screen and behind it in the file (what a program reads first is the answer). Returns what was done, in words."""
    b, odd = x._b(), [c["short"] for c in cards() if c["unread"]]
    return (f"sum on {_box_on_page(b)} page, sentence on the home page: {'yes' if _home(b) else 'no'}"
            + (f"; NOT COUNTED in it: the offer of {_and(odd)}. Write it like \"$200 after $2,000 in 6 months\" or \"70,000 points and one hotel night after $2,000 in 6 months\"" if odd else ""))
