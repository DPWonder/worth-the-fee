"""Two small tools a visitor can use, added to pages build.py has already written.

build.py calls one thing here and nothing else:
  write_pages()            in build(), after the hand-written pages and the generated store pages are written

1. The order calculator on a store page: what the newest headline rate is worth in dollars on an order. It is put on
   every page about one store whose newest Rakuten reading is a percentage ("N%" or "Up to N%"). The rates come from the
   same readings the page's first sentence uses (store_reading, STORE_HISTORY, bf_reading). Amex points are shown only
   where the page already carries build.py's amex_clause wording, with that clause's one conversion (1 point per cent of
   cash back). With JavaScript off the block shows a worked example for $100 written here.
   Since 2026-12-22 it also says what the same order brings somebody who is new, on each site with its new-member bonus, and
   carries the join button of the site that brings more for the amount typed (NEW_ON below).
2. /rakuten-payout-dates.ics: Rakuten's payment dates as a calendar file, taken only from the table in the content page
   about when Rakuten pays, with one plain link to it under that page's table. If the page no longer lists fixed dates
   the file and the link are left out.

No cookie and no outside request is added by any of it."""
import csv
import hashlib
import html
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
JS_FILE = ROOT / "extras_tools.js"
JS_OUT = "tools.js"
PAYOUT_SLUG = "rakuten-when-do-you-get-paid"
ICS_OUT = "rakuten-payout-dates.ics"
ICS_PRESS = """ onclick="try{gtag('event','calendar_add',{page_path:location.pathname})}catch(e){}\""""
ICS_LINK = "Add Rakuten's payout dates to your calendar (.ics)"
QUICK = (50, 100, 250, 500)
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December"]
PCT = re.compile(r"(Up to )?([\d.]+)%")


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_INDEX") and hasattr(m, "layout"):
        return m
    import build
    return build


# ---- 1. The order calculator on store pages ----

# Owner 2026-12-22, idea of the conversion specialist (its own words: "the calculator leaves the newcomer's $50 out"): for a $100 order at Macy's it said $4 at Rakuten
# and $8 at BeFrugal, and somebody new to both gets $54 and $8. The bonus and what it asks for come from the day's reading (build.py _bonus, _ASKS, _DAYS); no reading or
# no open offer, no line. Not at travel sites: a stay or rental is confirmed after the trip, and the terms do not say whether one confirmed after the 90 days still
# counts; nor at NOT_FIRST. NO_BF_BONUS: BeFrugal's own $10 leaves these stores out. Pages held for a test get it on the day build.py TIP_FROM names, with the tip and the store answer. Undo: NEW_ON = False.
NEW_ON = True
NOT_FIRST = {"StubHub", "TurboTax", "Casper",   # their terms: cash back after the event, after the return is filed, after the 100-night trial (read 2026-12-02 and 12-08)
             "Apple"}   # and what most people buy there (iPhone, iPad, Mac, Apple Watch, AirPods) earns nothing
ONCE = {"NordVPN", "Norton", "Blue Apron", "McAfee"}   # Rakuten's terms: one per member, or the first enrollment only, so "the next ones at BeFrugal" would be no advice
# above these amounts Rakuten's terms pay nothing or name no cash back: the result line says that in place of Rakuten's sum, and Rakuten's button stays away
LIMIT = {"Temu": (250, "Rakuten's terms name a cart of up to $250 at Temu. Above that, neither the cash back nor the bonus is confirmed."),
         "Skechers": (500, "An order over $500 earns nothing at Skechers through Rakuten, and what earns nothing does not bring the bonus either."),
         "1-800-Flowers": (899.99, "An order of $900 or more earns nothing at 1-800-Flowers through Rakuten, and what earns nothing does not bring the bonus either.")}
NO_BF_BONUS = {"Instacart", "NordVPN", "Norton", "Stitch Fix", "HelloFresh", "Thrive Market", "Visible", "DoorDash"}   # of our stores, those on befrugal.com/bonus-exclusions/ (109 names, read 2026-12-29; again once a month, RUNBOOK "The buttons")
BF_PLUS, BF_FROM = 10, 10   # BeFrugal: $10 once $10 of cash back is earned (its own terms, read each morning into links.json; checked in _new)


def _new(b, slug, store):
    """{"bonus": 50, "asks": 50, "days": "90 days", "by": "December 31, 2026", "rk"/"bf": the two buttons' words} or None when the line has to stay away."""
    if not NEW_ON or b.TIP_FROM.get(slug, "") > date.today().isoformat() or store in b.NEVER_FOR_BONUS or store in NOT_FIRST or _kind(store) in ("travel", ""):
        return None
    amt, asks = b._bonus("rakuten", r"\$(\d+) bonus after you join"), re.search(r"\$(\d+)", b._ASKS or "")
    iso, by, _, over = b.bonus_last_day()
    if not amt or not asks or over or iso < date.today().isoformat():
        return None
    bf = "befrugal" in b.LINKS and re.search(r"\$10\b", b.LINKS["befrugal"].get("offer", ""))
    return {"bonus": int(amt), "asks": int(asks.group(1)), "days": b._DAYS, "by": by, "rk": b.LINKS["rakuten"]["button"],
            "bf": b.LINKS["befrugal"]["button"] if bf else "", "bfno": store in NO_BF_BONUS, "store": store, "once": store in ONCE or b.bf_only(store, b.RATE_DAY), "note": b.earns_nothing(store)}   # only: after one order there nobody is a new customer any more


_KIND = {}


def _kind(store):
    """The store's category in research/store-categories.csv; "" when the file does not know it, and then no sum is given."""
    if not _KIND:
        with (ROOT / "research" / "store-categories.csv").open() as fh:
            _KIND.update({r["store"]: r["category"] for r in csv.DictReader(fh)})
    return _KIND.get(store, "")


# How the sums call BeFrugal's rate. Owner 2026-12-23: its pages mostly show what a new member's first order earns (on up to $120 of it); the terms behind them give the standard rate.
SAYS = ("headline rate", "standard rate", "repeat-customer rate", "one-day rate", "new-customer rate")


def bf_for(b, store, day, reading=None):
    """BeFrugal at the store as the sums use it: (percent every order earns, "up to"?, what to call it (SAYS), percent of a new member's first order or None, dollars of an order
    that this first-order rate or a one-day rate holds for (0: all of it), percent above them on a one-day rate or None, dollars of cash back that the higher rate adds at most
    (0: no such limit)); None where it showed no percentage. At a store whose list
    has a rate for people who have never ordered there (build.py bf_split) the sums hold for everybody else, and first_line() tells the others."""
    x = b.bf_on(store, day)
    if not x or not _rate(b.bf_reading(store, day)):
        return None
    k = 2 if x["own"] else 4 if x["only"] else 3 if x["rest"] is not None else 1 if x["first"] else 0
    return x["base"], x["upto"], SAYS[k], x["first"], x["cap"], x["rest"], x["extra"]


def bf_cents(amount, bf, first=False):
    """What an order brings at BeFrugal, in cents; first: the first one a new member places there."""
    base, _, _, new, cap, rest, extra = bf
    hi, lo = (new, base) if first and new else (base, rest)
    if lo is None:
        return _round(amount * base)
    if extra:      # "Maximum $6 extra Cash Back can be earned": the terms of the stores with several lines
        return _round(amount * lo + min(amount * (hi - lo), extra * 100))
    on = min(amount, cap or amount)
    return _round(on * hi + (amount - on) * lo)


def first_words(bf):
    """"7% on up to $120 of a first order" or "up to 7% on a first order, at most $6 extra"; "" where a first order earns what every other does."""
    return f"{'up to ' if bf[1] else ''}{bf[3]:g}% on {f'up to ${bf[4]:,} of ' if bf[4] else ''}a first order{f', at most ${bf[6]:g} extra' if bf[6] else ''}" if bf[3] else ""


def first_line(b, store, day, rk):
    """For somebody's first order ever at such a store; '' elsewhere. rk: Rakuten's percentage."""
    x = b.bf_split(store, day)
    if not x:
        if not b.bf_only(store, day):
            return ""
        if not b.bf_on(store, day):
            return f"BeFrugal pays {b._say(b.bf_shown(store, day))} here, {b.bf_who(store, day, False)}."
        return (f"BeFrugal's rate here is for {b.new_ones(store, True)}, not for renewals." if store in b.NEW_ONES else
                f"BeFrugal's rate here is for new {store} customers; it lists none for repeat ones.")
    late = b.bf_on(store, day)["own"][1]   # what a new customer of the store earns who has used BeFrugal before
    return (f"First {store} order ever? BeFrugal showed {x[0]} for new {store} customers{f' on their first BeFrugal order ({late:g}% on a later one)' if late < float(x[0][:-1]) else ''}, so compare both sites before you buy." if float(x[0][:-1]) > rk
            else f"BeFrugal's top rate, {x[0]}, is for new {store} customers; the sum here uses the one for repeat customers.")


def _first(amount, rate, plus, needs):
    """(cents a new member's first order brings, whether the bonus is in it): plus dollars once `needs(cents)` holds."""
    c = _cents(amount, rate[0])
    return (c + plus * 100, True) if needs(c) else (c, False)


def _usd(amount):
    return f"${amount:,.2f}".removesuffix(".00")


def not_html(store, note, more="", first=""):
    """What earns nothing at the store, under the sums; first: BeFrugal's rate for the store's new customers."""
    whose = "" if "Rakuten" in note else "by Rakuten's terms, "      # the sums above hold both sites (owner 2026-12-23)
    said = " ".join(x for x in (f"At {html.escape(store)}, {whose}{html.escape(note)}.{more}" if note else "", html.escape(first)) if x)
    return f'<p class="ocnot">{said}</p>' if said else ""


def new_html(amount, rk, bf, new, base):
    """What the same order brings somebody new, what to do with it, and the join button of the site that brings more. tools.js (fresh) writes the same for the
    amount typed; research/private/calc_same.py compares the two. The words are the conversion specialist's, 2026-12-22 ("First order at Rakuten, the next ones at BeFrugal")."""
    e = html.escape
    both = bool(bf and new["bf"])
    c = _cents(amount, rk[0])
    r, rin = _first(amount, rk, new["bonus"], lambda x: x > 0 and amount >= new["asks"])
    d = bf_cents(amount, bf, True) if both else 0
    sin = both and d >= BF_FROM * 100 and not new["bfno"]
    s = d + BF_PLUS * 100 if sin else d
    later = (bf[0] if bf[5] is None else bf[5]) if both else 0      # what the orders after the first one earn, on another day
    more = "" if not both else "order" if (bf[3] or 0) > rk[0] else "day" if bf[0] > rk[0] else ""
    up, bup = "up to " if rk[1] else "", "up to " if both and bf[1] else ""
    than = " as BeFrugal's for repeat customers" if both and bf[2] == SAYS[2] else ""   # a new customer of the store gets more there (owner 2027-01-01)
    win = both and rin and s > r   # under the amount the bonus asks for, the bonus is still ahead
    # an "up to" rate holds for some items only: where the sums of a low item could stand the other way round, nobody is named and both buttons stand there, the reader knows what is in the
    # basket (2027-01-01: for a $700 dishwasher, 1% at Rakuten, the box named BeFrugal because of its rate for monitors)
    unsure = bool(both and rin and (bf[1] if win else s > (new["bonus"] * 100 if rk[1] else r)))
    show = {"rk": not win or unsure, "bf": win or unsure}
    if not both:
        do = ""
    elif unsure:
        do = " Which one brings more depends on the item."
    elif win:
        do = " At this size BeFrugal can bring more."
    elif new["once"]:
        do = " Rakuten can bring more on this order." if rin else ""
    elif later <= rk[0]:
        do = (f" Rakuten first: its bonus is bigger, and BeFrugal's higher rate holds for one {more} only." if more else
              f" Rakuten first: its {'top ' if rk[1] else 'headline ' if bf[2] == SAYS[0] else ''}rate here is at least as high{than}, and its bonus is bigger.")
    elif bf[1]:
        do = (" First order at Rakuten." if rin else f" The first ${new['asks']} at Rakuten.") + " BeFrugal's top rate here is higher, so compare before the next one."
    else:
        do = (" First order at Rakuten, the next ones" if rin else f" The first ${new['asks']} at Rakuten, the orders after that") + " at BeFrugal while its rate is higher."
    at = "at Rakuten" if both else "there"
    row = f"<strong>{up}{_money(r)}</strong> {at}" + (f" ({up}{_money(c)} and its ${new['bonus']} new-member bonus)" if rin else
          f", and its ${new['bonus']} new-member bonus once your orders through Rakuten reach ${new['asks']} within {new['days']}")
    if both:
        w = first_words(bf)
        row += (" or " if rin else "; or ") + f"<strong>{bup}{_money(s)}</strong> at BeFrugal" + (
            f" ({bup}{_money(d)}{', ' + w + ',' if w else ''} and its ${BF_PLUS} bonus)" if sin else (f" ({w})" if w else "") + (
            f", whose ${BF_PLUS} bonus does not count orders at {e(new['store'])}" if new["bfno"] else f", which adds ${BF_PLUS} once you have earned ${BF_FROM} there"))
    btn = lambda k, key, words: (f'<a class="btn small" rel="sponsored nofollow" data-go="{key}" data-pos="calc{"" if k == "rk" else "-bf"}" data-side="{k}" href="{base}go/{key}/"'
                                 + ("" if show[k] else " hidden") + f'>{e(words)}</a>')
    line = f'<strong>New to {"both sites" if both else "Rakuten"}?{do}</strong> If every item earns cash back, this {_usd(amount)} order brings {row}.' + (f" An item with a low rate at both sites usually brings more at Rakuten, because of its ${new['bonus']}." if unsure else "")
    hide = ""
    if new["store"] in LIMIT and amount > LIMIT[new["store"]][0]:   # the result line has said it already
        line, hide, show = "", " hidden", {"rk": False, "bf": both}
    return (f'<p class="ocnew" id="oc-new"{hide}>{line}</p>' + not_html(new["store"], new["note"], " What earns nothing does not bring the bonus either.", new.get("first", "")) +
            f'<p class="occta">{btn("rk", "rakuten", new["rk"])}{btn("bf", "befrugal", new["bf"]) if both else ""}'
            f'<span class="fine">Referral link: we earn if you sign up. Rakuten\'s ${new["bonus"]} is for people who join through a member\'s link by {e(new["by"])} and spend ${new["asks"]} '
            f'within {new["days"]} on items that earn cash back and are kept. Open the store from {"the site you joined" if both else "Rakuten"}. '
            f'The money comes weeks or months later, not at checkout.</span></p>')


def _rate(reading):
    """'10%' -> (10.0, False), 'Up to 8%' -> (8.0, True); None for "None", a dollar amount, 0% or no reading."""
    m = PCT.fullmatch(reading or "")
    if not m or float(m.group(2)) <= 0:
        return None
    return float(m.group(2)), bool(m.group(1))


def _money(cents):
    return f"${cents / 100:,.2f}"


def _cents(amount, pct):
    """Cash back in cents on an order of `amount` dollars at `pct` percent, rounded half up (tools.js does the same)."""
    return _round(amount * pct)


def _round(cents):
    return int(cents + 0.5 + 1e-9)


def result_html(store, amount, rk, bf, amex):
    """The result sentence for a whole-dollar order. tools.js writes the same sentence for the amount typed."""
    e = html.escape
    n, upto = rk
    up = "up to " if upto else ""
    c = _cents(amount, n)
    over = store in LIMIT and amount > LIMIT[store][0]
    out = (f"<strong>{e(LIMIT[store][1])}</strong>" if over else f"A ${amount:,} order at {e(store)}: <strong>{up}{_money(c)}</strong> cash back at Rakuten's headline rate of "
           f"{up}{n:g}%")
    if amex and not over:
        # 1 Membership Rewards point per cent of cash back: the conversion amex_clause in build.py is built on
        out += (f", or <strong>{up}{c:,}</strong> Membership Rewards point{'' if c == 1 else 's'} if your Rakuten account "
                f"is set to Amex points")
    out += "" if over else "."
    if bf:
        m, bupto, say, _, cap, rest, extra = bf
        bup = "up to " if bupto else ""
        out += f" At BeFrugal's {say} of {bup}{m:g}%{f' ({rest:g}% above ${cap:,})' if rest is not None and cap and amount > cap else f' (at most ${extra:g} more than at {rest:g}%)' if rest is not None and extra and amount * (m - rest) > extra * 100 else ''}: <strong>{bup}{_money(bf_cents(amount, bf))}</strong>."
    return out


def calc_html(store, reading, day, bf_reading, amex, new=None, note="", first=""):
    """The block for one store page, or '' when the Rakuten reading is not a percentage. bf_reading: what bf_for() gives. note: what earns nothing there,
    for the stores of NOT_FIRST, which get no new-member line. first: first_line()."""
    rk, bf = _rate(reading), bf_reading
    if not rk:
        return ""
    e = html.escape
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    data = f' data-store="{e(store)}" data-rk="{rk[0]:g}"' + (" data-rk-upto" if rk[1] else "")
    if amex:
        data += " data-amex"
    if bf:
        data += (f' data-bf="{bf[0]:g}"' + (" data-bf-upto" if bf[1] else "") + (f' data-bf-say="{bf[2]}"' if bf[2] != SAYS[0] else "") + (f' data-bf-first="{bf[3]:g}"' if bf[3] else "")
                 + (f' data-bf-cap="{bf[4]}"' if bf[4] else "") + (f' data-bf-rest="{bf[5]:g}"' if bf[5] is not None else "") + (f' data-bf-extra="{bf[6]:g}"' if bf[6] else ""))
    if new:
        data += f' data-plus="{new["bonus"]}" data-asks="{new["asks"]}" data-days="{e(new["days"])}"' + (f' data-bfplus="{BF_PLUS}" data-bffrom="{BF_FROM}"' + (" data-bfno" if new["bfno"] else "") if bf and new["bf"] else "")
        data += " data-once" if new["once"] else ""
    if store in LIMIT:
        data += f' data-limit="{LIMIT[store][0]:g}" data-over="{e(LIMIT[store][1])}"'
    quick = "".join(f'<button type="button" data-v="{v}" aria-pressed="{"true" if v == 100 else "false"}">${v}</button>'
                    for v in QUICK)
    read = (f"{'Rates' if bf[2] != SAYS[0] else 'Headline rates'} read {long} from each site's public page for {e(store)}." if bf
            else f"Headline rate read {long} from Rakuten's public page for {e(store)}.")
    upto = (' "Up to" means the top rate applies to some items only and most earn less.'
            if rk[1] or (bf and bf[1]) else "")
    return (f'<div class="ordercalc"{data}>'
            f'<p class="ochead"><strong>What that is worth on your order</strong></p>'
            f'<div class="ocrow" hidden><label for="oc-amt">What you pay for the items, without tax and shipping</label>'
            f'<span class="ocin"><span aria-hidden="true">$</span><input id="oc-amt" type="text" inputmode="decimal" '
            f'autocomplete="off" value="100" maxlength="9" aria-describedby="oc-res"></span>'
            f'<span class="ocquick" role="group" aria-label="Quick amounts">{quick}</span></div>'
            f'<p class="ocres" id="oc-res" role="status">{result_html(store, 100, rk, bf, amex)}</p>'
            f'{new_html(100, rk, bf, dict(new, first=first), _b().BASE) if new else not_html(store, note, "", first)}'
            f'<p class="fine">{read}{upto} A rate can change within a day, so the store\'s page on '
            f'{"each site" if bf else "Rakuten"} is the one that counts.</p></div>{_js_tag()}')


def _js_tag():
    v = hashlib.sha1(JS_FILE.read_bytes()).hexdigest()[:8] if JS_FILE.exists() else "0"
    return f'<script defer src="{_b().BASE}{JS_OUT}?v={v}"></script>'


def _store_pages(b):
    """[(page slug, store name, Rakuten reading, day)] for every built page about one store whose reading is from the
    newest day: the hand-written ones build.py puts today's reading on, and the generated ones."""
    out = []
    for f in sorted((ROOT / "content").glob("*.md")):
        rd = b.store_reading(f.stem)
        if rd:
            out.append((f.stem, *rd))
    days = [h[-1][0] for h in b.STORE_HISTORY.values() if h]
    newest = max(days) if days else ""
    for sl, g in sorted(b.GENERATED.items()):
        h = b.STORE_HISTORY.get(g["key"]) or []
        if h and h[-1][0] == newest:
            out.append((sl, g["store"], h[-1][1], newest))
    return out


def _place(page, block):
    """The page with the block under the dated rate line when it has one, else under the short answer."""
    m = re.search(r'<p class="ratenow">.*?</p>', page, re.S)
    if not m:
        m = re.search(r'<div class="answer">.*?</div>', page, re.S)
    return page[:m.end()] + block + page[m.end():] if m else page


NEXT_ONES = re.compile(r'(<p class="minicta nopay"><span>)(Referral link: we earn if you sign up\. [^<]*</span> <a class="btn small" rel="sponsored nofollow" data-go="befrugal")')


def _calculators(b):
    n = 0
    for sl, store, reading, day in _store_pages(b):
        f = b.OUT / sl / "index.html"
        if not f.exists() or not _rate(reading):
            continue
        page = f.read_text()
        if 'class="ordercalc"' in page:
            continue
        clause = b.amex_clause(reading)
        answer = re.search(r'<div class="answer">.*?</div>', page, re.S)
        amex = bool(clause and answer and clause in html.unescape(answer.group(0)))
        offer = _new(b, sl, store)
        note = b.earns_nothing(store) if NEW_ON and store in NOT_FIRST and b.TIP_FROM.get(sl, "") <= date.today().isoformat() else ""
        new = _place(page, calc_html(store, reading, day, bf_for(b, store, day), amex, offer, note, " ".join(x for x in (b.bf_nothing(store) if bf_for(b, store, day) else "", first_line(b, store, day, _rate(reading)[0])) if x)))
        picked = next((x for x in b.extras_pickup.own() if x[0] == store), None)
        if picked:   # said here and not in calc_html(): the look-up on the page about both sites is compared with that word for word
            new = new.replace(' "Up to" means the top rate applies to some items only and most earn less.', f" The {picked[1]} is for orders you pick up in the store; orders shipped to you earn {picked[2]}.", 1)
        if offer and new != page:   # the box right below leads with BeFrugal where its rate is higher: it says whom it is for, beside "First order at Rakuten"
            x, n0 = b.bf_on(store, day) or {}, _rate(reading)[0]
            more = ("BeFrugal showed the higher rate here." if not x or (x["base"] if x["rest"] is None else x["rest"]) > n0 else
                    f"BeFrugal showed more only for new {html.escape(store)} customers." if x["own"] or x["only"] else
                    "BeFrugal showed more for that day only." if x["rest"] is not None else "BeFrugal showed more only for a new member's first order.")
            new = NEXT_ONES.sub(lambda m: f"{m.group(1)}<strong>Already use Rakuten? {more}</strong> {m.group(2)}", new, count=1)
        if new != page:
            f.write_text(new)
            n += 1
    return n


# ---- 1b. The look-up on the page that sets both sites side by side ----

# Owner 2026-12-22, from the demand specialist's reading: in 43 of 138 test answers to "Rakuten vs BeFrugal, which pays more?" an assistant linked /rakuten-vs-befrugal-rates-today/,
# and three people came in 28 days, because the answer was in the chat already. What no chat can say is what the reader's own order brings today: the page now asks for the store and the
# amount, and its description says so (build.py befrugal_page). The sums and their words are the store pages' calculator (tools.js); extras_pick.js only puts the chosen store into it.
# The title, the heading and the first paragraph stay as they are (guard.py's lock). Undo: PICK_ON = False.
PICK_ON = True
PICK_JS = ROOT / "extras_pick.js"
PICK_FIRST = ("Macy's", "Nike", "Sephora", "Kohl's", "Old Navy", "Ulta", "Gap", "Adidas")   # the example the box opens with: the first of these with a percentage at both sites and a sum for somebody new


def _long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def pick_note(b, store, offer, new):
    """What the box says about the store's terms. They are Rakuten's, and the box names both sites, so the line says whose they are and when they were read (a second reader, 2026-12-22:
    "At Macy's, mattresses earn 1.5%" read as both sites' rule of today). offer: is there a bonus for somebody new at all; new: this store's sum for somebody new, None where it is left out."""
    note, read = b.earns_nothing(store), b.STORE_TERMS.get(store, ("",))[0]
    terms = f" (its terms for {store}, read {_long(read)})" if read else f" (its terms for {store})"
    out = ""
    if offer and not new:
        out = f"Rakuten's ${offer['bonus']} new-member bonus is not in this sum"
        if store in NOT_FIRST and note:
            first = " ".join(x for x in (b.bf_nothing(store) if bf_for(b, store, b.RATE_DAY) else "", first_line(b, store, b.RATE_DAY, (_rate(b.RATE_HIST.get(store, {}).get(b.RATE_DAY)) or (0,))[0])) if x)
            return f"{out}, because through Rakuten {note}{terms}." + (" " + first if first else "")
        out += f": a booking is confirmed only after the trip, and its terms do not say whether one confirmed after the {offer['days']} still counts. "
    first = b.RATE_HIST.get(store, {}).get(b.RATE_DAY) and _rate(b.RATE_HIST[store][b.RATE_DAY])
    first = first_line(b, store, b.RATE_DAY, first[0]) if first else ""
    first = "".join(" " + x for x in (b.bf_nothing(store) if bf_for(b, store, b.RATE_DAY) else "", first) if x)
    if not note:
        return out + f"What earns nothing at {store} is not listed here. Each site's store page says so, so read it before you buy." + first
    return out + f"Through Rakuten, {note}{terms}." + (" What earns nothing does not bring the bonus either." if new else "") + first


def first_orders(b, slug, rows, amount):
    """(stores where somebody new to both sites gets more at Rakuten, stores where both sums can be worked out) for a first order of `amount` dollars at the day's rates, BeFrugal's
    first-order rate included."""
    more = n = 0
    for store, rk, *_ in rows:
        a, c = _rate(rk), bf_for(b, store, b.RATE_DAY)
        new = _new(b, slug, store) if a and c else None
        if not new or not new["bf"] or (store in LIMIT and amount > LIMIT[store][0]):
            continue
        n += 1
        d = bf_cents(amount, c, True)
        more += _first(amount, a, new["bonus"], lambda x: x > 0 and amount >= new["asks"])[0] > d + (BF_PLUS * 100 if d >= BF_FROM * 100 and not new["bfno"] else 0)
    return more, n


def new_there(b, slug, rows, amount):
    """Stores where somebody who has never ordered there, and is new to both sites, gets more at BeFrugal: [(store, cents at BeFrugal, cents at Rakuten)]."""
    out = []
    for store, rk, *_ in rows:
        a, x = _rate(rk), b.bf_on(store, b.RATE_DAY)
        new = _new(b, slug, store) if a and x and x["own"] else None
        if new and new["bf"]:
            d = _round(amount * x["own"][1] + min(amount * (x["own"][0] - x["own"][1]), x["extra"] * 100)) if x["extra"] else _round(amount * x["own"][0])
            d += BF_PLUS * 100 if d >= BF_FROM * 100 and not new["bfno"] else 0
            r = _first(amount, a, new["bonus"], lambda c: c > 0 and amount >= new["asks"])[0]
            if d > r:
                out.append((store, d, r))
    return sorted(out, key=lambda t: t[2] - t[1])


def newcomer(b):
    """{"p": the sentence for somebody who is new to both sites, "a": the answer to the quick question}, or {} between two offers or when too few stores can be compared.
    The conversion specialist, 2026-12-22: the page said that BeFrugal pays more at most stores and left out that a first order brings more at Rakuten nearly everywhere."""
    both, slug = b._both_sites() if PICK_ON else None, b.BF_PATH.strip("/")
    if not both:
        return {}
    (m1, n1), (m5, n5) = (first_orders(b, slug, both[1], v) for v in (100, 500))
    offer = next((x for x in (_new(b, slug, s) for s in PICK_FIRST) if x), None)
    if not offer or n1 < 50 or m1 * 2 < n1:
        return {}
    at = lambda m, n: f"all {n}" if m == n else f"{m} of the {n}"
    # owner 2026-12-23: the $100 sum stood right after the $500 one and was read as its own; Shein turns only at the larger order
    other = [(v, x) for v in (100, 500) for x in new_there(b, slug, both[1], v)[:3] if v == 100 or x[0] not in LIMIT]
    other = [(v, x) for i, (v, x) in enumerate(other) if x[0] not in {y[0] for _, y in other[:i]}][:3]
    says = [f"at {x[0]} on a ${v} order (${x[1] / 100:,.0f} against ${x[2] / 100:,.0f})" for v, x in other]
    never = f" For somebody who has never ordered from the store, BeFrugal brings more {', '.join(says[:-1]) + ' and ' + says[-1] if len(says) > 1 else says[0]}." if says else ""
    how = f"${offer['bonus']} bonus for people who join through a member's link and spend ${offer['asks']} within {offer['days']}"
    return {"p": f"A first $100 order brings more at Rakuten at {at(m1, n1)} stores where both sums can be worked out, because of its ${offer['bonus']} bonus for joining through a member's link, "
                 f"if every item earns cash back. BeFrugal's higher first-order rate is counted in. On a first $500 order it is {m5} of {n5}.{never}",
            "a": f"By the rates read on {_long(both[0])}, BeFrugal's higher first-order rate included, a first $100 order brings somebody new more at Rakuten at {at(m1, n1)} stores where both sums can be worked out, and a first $500 order at {m5} of {n5}.{never} Rakuten adds a {how}; "
                 f"BeFrugal, by its refer-a-friend page, adds ${BF_PLUS} once you have earned ${BF_FROM} there. The sums hold only if every item earns cash back. After the first order, compare the two rates store by store."}


def _short(x):
    """bf_for() as the page's script reads it: [every order, "up to", number in SAYS, first order, dollars it holds for, what holds above them, dollars it adds at most], the empty end cut off."""
    v = [round(x[0], 2), int(x[1]), SAYS.index(x[2]), x[3] or 0, x[4], x[5] or 0, x[6]]
    v = [int(n) if n == int(n) else n for n in v]
    while len(v) > 3 and not v[-1]:
        v.pop()
    return v


def pick_html(b, slug, day, rows):
    """The box: a field for the store, and under it the calculator with one store as the example. rows: build.py _both_sites(). '' when no store can be the example."""
    by, e = {r[0]: (r[1], r[2]) for r in rows}, html.escape
    long = _long(day)
    pays = [s for s in PICK_FIRST if s in by and _rate(by[s][0]) and _rate(by[s][1])]
    first = next((s for s in pays if _new(b, slug, s)), pays[0] if pays else None)
    if not first or not PICK_JS.exists():
        return ""
    offer = _new(b, slug, first)
    paid = [s for s in by if _rate(by[s][0])]
    new = {s: _new(b, slug, s) for s in paid if offer}   # between two offers there is no sum for somebody new, and the rest stays
    flags = {"n": [s for s, x in new.items() if not x], "b": [s for s, x in new.items() if x and x["bfno"]], "o": [s for s, x in new.items() if x and x["once"]],
             "l": {s: LIMIT[s] for s in paid if s in LIMIT}, "t": {s: pick_note(b, s, offer, new.get(s)) for s in paid if b.earns_nothing(s) or b.bf_split(s, day) or b.bf_only(s, day) or b.bf_nothing(s) and bf_for(b, s, day)},
             "c": {s: _short(x) for s in by if (x := bf_for(b, s, day)) and x[2] != SAYS[0]},   # BeFrugal's rates where one does not hold for every order
             "w": SAYS,
             # beside the buttons where the order may not bring Rakuten's bonus (a trip, a tax return, an amount in dollars), and beside BeFrugal's alone
             "j": ["Referral link: we earn if you sign up." + (f" Rakuten's ${offer['bonus']} is for new members who spend ${offer['asks']} within {offer['days']} on items that earn cash back. Whether this order counts "
                   "toward it is not certain, so plan another one for it." if offer else "") + " Open the store from the site you joined.",
                   "Referral link: we earn if you join and earn cash back. BeFrugal is free to join; open the store from its site or extension."],
             "r": pick_note(b, "{s}", offer, None), "u": pick_note(b, "{s}", None, None), "all": b.BASE + b.RATES_TODAY}   # t: a store's own note; r: a travel site without one; u: any other store without one
    calc, tag = calc_html(first, by[first][0], day, bf_for(b, first, day), False, offer), _js_tag()
    calc = re.sub(r'<p class="ocnot">.*?</p>', "", calc.removesuffix(tag), flags=re.S).replace("What that is worth on your order", f"Example: an order at {e(first)}", 1)
    calc = calc.replace('data-pos="calc', 'data-pos="pick')   # presses here are counted apart from the store pages' (referral_click: pick, pick-bf)
    at = calc.index('<p class="occta">') if '<p class="occta">' in calc else calc.rindex('<p class="fine">')
    calc = calc[:at] + f'<p class="ocnot">{e(pick_note(b, first, offer, offer))}</p>' + calc[at:]
    bf = b.LINKS.get("befrugal", {}).get("button", "")
    only = (f'<p class="occta" id="pk-bf" hidden><a class="btn small" rel="sponsored nofollow" data-go="rakuten" data-pos="pick" href="{b.BASE}go/rakuten/" hidden>{e(b.LINKS["rakuten"]["button"])}</a>'
            f'<a class="btn small" rel="sponsored nofollow" data-go="befrugal" data-pos="pick-bf" href="{b.BASE}go/befrugal/">{e(bf)}</a>'
            f'<span class="fine">Referral link: we earn if you join and earn cash back. BeFrugal is free to join; open the store from its site or extension.</span></p>') if bf else '<p id="pk-bf" hidden></p>'
    return ('<style>.pick{scroll-margin-top:84px;margin:0 0 24px;padding:14px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card)}.pick .ordercalc{margin:14px 0 0;padding:14px 0 0;border:0;'
            'border-top:1px solid var(--line);border-radius:0;background:none}.pick label{display:block}.pick #pk-q{display:block;width:100%;max-width:24rem;margin:8px 0 0;padding:10px 12px;font:inherit;'
            'box-sizing:border-box;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text)}.pick #pk-out{margin:10px 0 0}.pick #pk-out:empty{display:none}.pick>.occta{margin:12px 0 0}'
            '.pick .occta .fine{display:block;margin-top:8px}.pick [hidden]{display:none}</style>'
            f'<div class="pick" id="look-up"><div id="pick" data-day="{long}" hidden><label for="pk-q"><strong>What would your order bring at each site?</strong> '
            f'Type the store, then the amount.</label><input id="pk-q" type="search" list="pk-names" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Store name, e.g. Nike">'
            f'<datalist id="pk-names"></datalist><p id="pk-out" aria-live="polite"></p></div>{only}<div id="pk-calc">{calc}</div></div>'
            f'<script type="application/json" id="pk-f">{json.dumps(flags, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>{tag}'
            f'<script>document.addEventListener("DOMContentLoaded",function(){{{b.served(PICK_JS.read_text()).strip()}}});</script>')


def _picker(b):
    """Puts the look-up under the short answer of the page that lists every store read at both sites, and of the overview "which site pays most today" (2027-01-01: its own older
    calculator had no button and counted Rakuten's bonus at Apple, TurboTax, travel sites and above the limits of LIMIT). Returns the number of pages that have it."""
    both, n = b._both_sites(), 0
    for path in (b.BF_PATH, b.extras_compare.HUB) if PICK_ON and both else ():
        f, (day, rows) = b.OUT / path / "index.html", both
        if not f.exists():
            continue
        page = f.read_text()
        if path != b.BF_PATH:   # only the stores of that page's own table, which the script reads, and only when it was read the same day
            table = re.search(r'<table class="hubrates">.*?</table>', page, re.S)
            if not table or f"Rates read {_long(day)}" not in page:
                continue
            here = {html.unescape(x) for x in re.findall(r"<tr><td><a [^>]*>(.*?)</a></td>", table.group(0))}
            rows = [r for r in rows if r[0] in here]
        block = pick_html(b, path.strip("/"), day, rows)
        m = re.search(r'<div class="answer">.*?</div>', page, re.S)
        if not block or not m or 'id="pick"' in page:
            continue
        page = page[:m.end()] + block + page[m.end():]
        # on a phone the box begins under the first screen (the join line and the tip stand above it), so the line under the heading leads to it
        page = re.sub(r'(<p class="meta"><span>[^<]*</span>)', r'\1<span><a href="#look-up">What your order brings at each site</a></span>', page, count=1)
        f.write_text(page)
        n += 1
    return n


# ---- 2. The calendar file of Rakuten's payment dates ----

def payout_dates(body):
    """[(month, day)] from the first column of the table under "## The four dates" in the payout page's own text."""
    m = re.search(r"^## The four dates\s*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    if not m:
        return []
    out = []
    for name, d in re.findall(r"^\| *(" + "|".join(MONTHS) + r") (\d{1,2}) *\|", m.group(1), re.M):
        md = (MONTHS.index(name) + 1, int(d))
        if md not in out:
            out.append(md)
    return out


def _esc(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    """One content line cut into pieces of at most 75 bytes, each later piece starting with a space (RFC 5545)."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > (75 if not out else 74):
            out.append(cur)
            cur = ""
        cur += ch
    out.append(cur)
    return "\r\n ".join(out)


def ics_text(dates, checked, url, domain, name, note):
    """A calendar with one all-day event per payment date, repeating every year. The first one is the next after `checked`."""
    c = date.fromisoformat(checked)
    long = c.strftime("%B %-d, %Y")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{name}//Rakuten payout dates//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:Rakuten payout dates"]
    for mo, d in dates:
        start = date(c.year, mo, d)
        if start <= c:
            start = date(c.year + 1, mo, d)
        desc = (f"Rakuten sends cash back payments on {MONTHS[mo - 1]} {d}. {note}"
                f"Dates are as read on {long} on {url} and can change. Source and details: {url}")
        lines += ["BEGIN:VEVENT", f"UID:rakuten-payout-{mo:02d}-{d:02d}@{domain}", f"DTSTAMP:{c:%Y%m%d}T000000Z",
                  f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{start + timedelta(days=1):%Y%m%d}",
                  "RRULE:FREQ=YEARLY", f"SUMMARY:{_esc('Rakuten payout date')}", f"DESCRIPTION:{_esc(desc)}",
                  f"URL:{url}", "TRANSP:TRANSPARENT", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "".join(_fold(x) + "\r\n" for x in lines)


def _calendar(b):
    """Writes the .ics and the link to it. Returns the number of dates, 0 when the page does not list fixed dates."""
    src, f = ROOT / "content" / (PAYOUT_SLUG + ".md"), b.OUT / PAYOUT_SLUG / "index.html"
    if not src.exists() or not f.exists():
        return 0
    pg = b.parse(src)
    dates, checked = payout_dates(pg["body"]), pg.get("checked", "")
    try:
        date.fromisoformat(checked)
        for mo, d in dates:
            date(2028, mo, d)
    except ValueError:
        return 0
    if not dates:
        return 0
    # the two things the page says about what a payment covers, in its own words, only while it still says them
    note = ""
    for said in ("as long as you have about $5 in confirmed cash back",
                 "each payment includes the cash back confirmed before that date"):
        if said in pg["body"]:
            note += {"as": "Rakuten pays as long as you have about $5 in confirmed cash back. ",
                     "ea": "Rakuten's help page says each payment includes the cash back confirmed before that date. "}[said[:2]]
    page = f.read_text()
    m = re.search(r"<h2[^>]*>The four dates</h2>.*?</table></div>", page, re.S)
    if not m:
        return 0
    with open(b.OUT / ICS_OUT, "w", newline="") as out:   # the line ends are written as they are: CRLF
        out.write(ics_text(dates, checked, b.SITE + PAYOUT_SLUG + "/", b.DOMAIN, b.NAME, note))
    if ICS_OUT not in page:
        link = f'<p class="icslink"><a href="{b.BASE}{ICS_OUT}"{ICS_PRESS}>{html.escape(ICS_LINK, quote=False)}</a></p>'
        f.write_text(page[:m.end()] + "\n" + link + page[m.end():])
    return len(dates)


def write_pages(build=None):
    """For build(): everything this module adds to the built site. Call it after the hand-written pages and the generated
    store pages are written. Returns (store pages given a calculator, dates in the calendar file)."""
    b = build or _b()
    b.write(JS_OUT, b.served(JS_FILE.read_text()))
    _picker(b)
    return _calculators(b), _calendar(b)
