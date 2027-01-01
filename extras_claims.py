"""The page on missing cash back: how long each store gives a member to report it, and a look-up for one order.

Owner 2026-12-22. Assistants quote that page often and few people open it: the answer already stood in the
chat. It named one store with a shorter time than Rakuten's 90 days. The stores' own terms name more, and the morning reader opens those pages anyway (claims.py). What
no chat has in one place: the store's time, the rate on the morning of the order, and what earns nothing there, for the reader's own store and day.

  {{claim:less}}    "30 days at Best Buy, 45 at Lenovo and 60 at Nike, ..."     {{claim:few}}   the same for FEW alone, short enough for a description
  {{claim:list}}    a line for each length with all its stores                 {{claim:count}} {{claim:day}}   stores whose terms were read, newest day
  {{claim:season}}  a section of its own: the last day to report an order of Black Friday and of Cyber Monday, store by store (demand specialist, 2026-12-23: people
                    look for a missing order weeks later, and Best Buy's last day is December 27); a line goes when its days are over, the section with the last line
  write_data(b)     data/rakuten-claims.json                                    place(b)   the look-up, straight under the short answer

The look-up's words are written twice, here (lines()) and in extras_claim.js; research/private/claim_same.py types every store and compares them.
Title, heading and first paragraph of the page are locked and stay. Undo: ON = False (the list and the sentences stay), or git revert."""
import csv
import html
import json
import re
from datetime import date, timedelta
from pathlib import Path

import claims

ON = True
ROOT = Path(__file__).parent
PAGE, DATA, JS = "rakuten-missing-cash-back-what-to-do", "data/rakuten-claims.json", ROOT / "extras_claim.js"
GENERAL = 90            # Rakuten's terms, section 10.4, read again 2026-12-22 (terms updated December 10, 2026): report it within ninety days of the transaction
SEASON = date(2026, 11, 27)   # Black Friday: the list works that order out as an example until its last day has passed
MONDAY = SEASON + timedelta(days=3)   # Cyber Monday
LISTED = 12             # names in a line of the list; the look-up has them all, and a page may have 2,000 words
FEW = ["Best Buy", "Lenovo", "Nike", "Lowe's"]


def _long(day):
    return (day if isinstance(day, date) else date.fromisoformat(day)).strftime("%B %-d, %Y")


def _esc(s):
    return html.escape(s, quote=False)


def last_day(order, days, start):
    """The last day to report an order: so many days after it, or after the end of its month."""
    if start == "month":
        order = (order.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return order + timedelta(days=days)


def _groups():
    """[(days, start, [stores, the best-known first])] of the stores that give less than Rakuten's general time, shortest first."""
    import rates
    known, out = [s[0] for s in rates.STORES], {}
    for r in claims.load().values():
        if r["days"].isdigit() and int(r["days"]) < GENERAL and r["store"] in known:
            out.setdefault((int(r["days"]), r["from"]), []).append(r["store"])
    return [(d, start, sorted(v, key=known.index)) for (d, start), v in sorted(out.items(), key=lambda x: (x[0][0], x[0][1] != "order"))]


def _and(x):
    return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " and " + x[-1]


def _said(most):
    """"30 days at Best Buy, 45 at Lenovo and 60 at Nike, Lowe's and 5 more stores": at most `most` names for each length."""
    parts = []
    groups = [g for g in _groups() if g[1] == "order"]
    most = most if len(groups) < 4 else min(most, 2)
    for days, start, stores in groups:
        if start == "order":
            more = len(stores) - most
            parts.append(f"{days}{'' if parts else ' days'} at {_and(stores[:most] + ([f'{more} more stores'] if more > 1 else stores[most:]))}")
    late = [f"{days} at {_and(stores)}" for days, start, stores in _groups() if start == "month"]      # owner 2026-12-23: these two count from the end of the order's month and were left out
    if not late:
        return _and(parts) if parts else ""
    return (", ".join(parts) + ", and " if parts else "days: ") + f"from the end of the month of the order {_and(late)}"


def tokens(text, where=""):
    if "{{claim:" not in text:
        return text
    rows = claims.load()
    if not rows or not _said(5):
        raise SystemExit(f"{{{{claim:...}}}} is used but research/claim-windows.csv names no store ({where})")

    def listed():
        out = []
        for days, start, stores in _groups():
            out.append(f"- **{days} days " + ("from the order" if start == "order" else "after the end of the order's month") + f":** {', '.join(stores[:LISTED] if len(stores) > LISTED + 1 else stores)}{f' and {len(stores) - LISTED} more' if len(stores) > LISTED + 1 else ''}.")
        return "\n".join(out)

    def season():
        def cell(end):
            return f"{end:%B %-d}" + (f", {end:%Y}" if end.year != SEASON.year else "") if date.today() <= end else "over"
        out = []
        for days, start, stores in _groups() + [(GENERAL, "order", ["Stores that name no time of their own"])]:
            ends = [last_day(d, days, start) for d in (SEASON, MONDAY)]
            if date.today() <= ends[1]:
                out.append(f"| {', '.join(stores)} | {cell(ends[0])} | {cell(ends[1])} |")
        if not out:
            return ""
        gone = [s for d, start, x in _groups() for s in x if last_day(MONDAY, d, start) < date.today()]
        over = f" At {_and(gone)} that time is over for both days." if gone else ""
        looked = [s for s in (x for _, _, g in _groups() for x in g) if rows[s]["kind"] == "research"]   # their terms limit how long an order can be looked into, not the report
        late = f" At {_and(looked)} it is the last day on which the order can still be looked into, so report it well before." if looked else ""
        return ("\n".join(["## Black Friday and Cyber Monday orders: the last day to report one", "",
                           f"An order from that weekend that your Rakuten account still does not show is long past the 24 to 48 hours. By each store's own time, or Rakuten's {GENERAL} days where a store names none, these are the last days to report it:", "",
                           f"| Store | Ordered on Black Friday, {SEASON:%B %-d} | Ordered on Cyber Monday, {MONDAY:%B %-d} |", "|---|---|---|"] + out)
                + "\n\nThe day itself still counts, but do not wait for it." + over + late + " Two kinds of order can take longer to show: a trip may appear only after you have traveled, and a preorder earns when it ships. For any other day, type it into the box at the top of this page.")

    def few():
        by = {s: (d, start) for d, start, x in _groups() for s in x}
        have = [(d, [s for s in FEW if by.get(s) == (d, "order")]) for d in sorted({v[0] for v in by.values()})]
        return _and([f"{d} at {_and(x)}" for d, x in have if x]) or "less at some stores"

    made = {"less": lambda: _said(5), "few": few, "list": listed, "season": season, "count": lambda: str(sum(r["days"] != "look" for r in rows.values())), "day": lambda: _long(max(r["read"] for r in rows.values()))}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)]()
    return re.sub(r"\{\{claim:([a-z]+)\}\}", one, text)


def data(b):
    """What the look-up knows of every store read this morning, as the published file has it."""
    days = sorted({d for h in b.RATE_HIST.values() for d in h})
    rows, both, out = claims.load(), b._both_sites(), {}
    try:
        travel = {r["store"] for r in csv.DictReader((ROOT / "research" / "store-categories.csv").open()) if r["category"] == "travel"}
    except Exception:
        travel = set()
    bf = {r[0]: (r[1], r[2], r[3]) for r in both[1]} if both else {}
    for store, h in b.RATE_HIST.items():
        if days[-1] not in h:
            continue
        c, runs = rows.get(store), []
        c = c if c and c["days"] != "look" else None      # nobody has looked at that sentence yet: the store is not on the list
        for n, d in enumerate(days):
            v = h.get(d, "")
            if not runs or runs[-1][1] != v:
                runs.append([n, v])
        x = {"rates": runs}
        if c:
            x.update({"days": int(c["days"]) if c["days"].isdigit() else c["days"] or None, "from": c["from"] or None, "kind": c["kind"] or None, "terms_read": c["read"]})
        note, read = b.earns_nothing(store), b.STORE_TERMS.get(store, ("",))[0]
        if note:
            x.update({"not_earning": note, **({"not_earning_read": read} if read else {})})
        if store in travel:
            x["travel"] = "within 5 days of booking" if store == "Expedia" else "after the trip"
        if b.page_slug(store):
            x["page"] = b.page_slug(store)
        rk, bfr, who = bf.get(store, ("", "", ""))
        if who in ("rakuten", "befrugal"):
            x["same_morning"] = {"rakuten": rk, "befrugal": bfr, "higher": who}
        out[store] = x
    return {"date_read": days[-1], "befrugal_read": both[0] if both else None, "general_days": GENERAL, "days": days, "stores": dict(sorted(out.items(), key=lambda s: s[0].lower()))}


FORM = "rakuten.com/help/missing-cash-back"


def lines(d, store, order, today):
    """The look-up's answer as plain lines: the same words extras_claim.js writes. store: a name of the list; order and today: dates (order may be None).
    A firm last day only where the store's terms were read and name one, or name none; everywhere else Rakuten's general limit and where to look (second reader, 2026-12-22)."""
    x, g, out = d["stores"][store], d["general_days"], []
    own, start, trip = x.get("days"), x.get("from"), x.get("travel")
    sure = isinstance(own, int)
    known = sure or ("terms_read" in x and own != "?")
    at = f"the terms for {store} on Rakuten, read {_long(x['terms_read'])}" if "terms_read" in x else ""
    over = False
    if order:
        if order > today:
            return ["That day is still to come."]
        general = last_day(order, g, "order")
        last = last_day(order, own, start) if sure else general
        end = min(general, last)   # never later than Rakuten's general terms allow
        left = (end - today).days
        early = trip == "after the trip" or (today - order).days < (5 if trip else 2)   # too soon to call it missing
        if left >= 0 and known:
            out.append(f"Report it today, {_long(end)}: it is the last day." if left == 0 else f"Report it by {_long(end)}: {left} day{'' if left == 1 else 's'} left.")
        elif left >= 0:
            out.append(("If the trip is over, report it now. " if trip == "after the trip" else "" if early else "Report it now. ") + f"Rakuten's general limit is {_long(general)}; {store} " + ("sets a time of its own." if own == "?" else "may set an earlier one."))
        elif sure and last >= today:
            out.append(f"Report it today. Rakuten's general limit was {_long(general)}, but the terms for {store} run until {_long(last)}.")
        elif trip == "after the trip" and general >= today:   # the store's shorter time is over, Rakuten's own is not
            out.append(f"Ask Rakuten today. The terms for {store} gave until {_long(end)}, but Rakuten's general limit is {_long(general)}, and a booking may not show until the trip is over.")
        elif trip == "after the trip":
            out.append(f"Ask Rakuten today. Its general limit, {g} days from the booking, was {_long(general)}, but a booking may not show until the trip is over.")
        elif not known:
            out.append(f"Report it today. Rakuten's general limit was {_long(general)}, but this order may have longer.")
        else:
            out.append(f"The last day was {_long(end)}. A late report may be refused, but asking costs nothing.")
        over = left < 0
        out.append(f"Where: the Missing Cash Back form, {FORM}, signed in.")
        if left >= 0 and early and not trip:
            out.append(f"Wait until {_long(order + timedelta(days=2))} first: Rakuten says a new order shows as processing for 24 to 48 hours.")
    if sure:
        since = "after the end of the order's month" if start == "month" else "from the order date"
        looked = x.get("kind") == "research"   # the terms limit how long an order can be looked into, not the report
        out.append(f"{at[0].upper()}{at[1:]}, " + (f"say an order can be looked into only for {own} days {since}" + ("" if over else ", so report it well before the last day") if looked else f"give {own} days {since}")
                   + (f"; Rakuten's general terms give {g} from the purchase." if own != g else "."))
    elif own == "?":
        out.append(f"Rakuten's general terms give {g} days from the purchase. {at[0].upper()}{at[1:]}, set a time of their own: look there first.")
    elif known:
        out.append(f"Rakuten's general terms give {g} days from the purchase; no other time was found in {at}.")
    else:
        out.append(f"Rakuten's general terms give {g} days from the purchase. Whether {store} sets a shorter time is not on this list yet: look under Terms & Exclusions on its Rakuten page.")
    if trip == "after the trip" and not over:
        out.append("Rakuten says a booking may not show as pending until the trip is over. If your trip ends after the last day, contact Rakuten before that day.")
    elif trip and trip != "after the trip":
        out.append(f"Rakuten says a booking at {store} shows as pending {trip}.")
    if order and str(order) in d["days"]:
        n = d["days"].index(str(order))
        r = [v for k, v in x["rates"] if k <= n][-1]
        if r:
            out.append(f"On the morning of {_long(order)}, Rakuten's page for {store} showed " + ("no cash back. If it showed a rate when you ordered, still report it." if r == "None" else f"{r[0].lower() + r[1:]} cash back."))
    if "not_earning" in x:
        read = f", read {_long(x['not_earning_read'])}" if "not_earning_read" in x else ""
        out.append(f"Through Rakuten, {x['not_earning']} (terms for {store}{read}). If your order is one that earns nothing, there may be nothing to claim.")
    return out


def next_order(d, store):
    """(the line about the next order at that store, whether BeFrugal's button stands under it): the higher of the two sites first, whichever it is."""
    m = d["stores"][store].get("same_morning")
    if not m:
        return "", False
    say = lambda r: "no cash back" if r == "None" else r[0].lower() + r[1:]
    one, two = ("BeFrugal", "Rakuten") if m["higher"] == "befrugal" else ("Rakuten", "BeFrugal")
    return f"Next order at {store}: on {_long(d['befrugal_read'])} the rate was {say(m[one.lower()])} at {one} and {say(m[two.lower()])} at {two}.", m["higher"] == "befrugal"


def box(b):
    """The look-up as it stands in the page. Without JavaScript nothing shows: the list further down says the same."""
    bf = b.LINKS.get("befrugal", {}).get("button", "")
    join = (f'<p id="cl-bf" hidden><a class="btn small" rel="sponsored nofollow" data-go="befrugal" data-pos="claim-bf" href="{b.BASE}go/befrugal/">{html.escape(bf)}</a>'
            '<span class="fine">Referral link: we earn if you join and earn cash back. BeFrugal is a separate cash back site, free to join.</span></p>') if bf else ""
    return ('<style>.claim{scroll-margin-top:84px;margin:0 0 24px;padding:14px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card)}.claim [hidden]{display:none}.claim .clq{margin:0 0 10px}'
            '.claim .clrow{display:flex;flex-wrap:wrap;gap:10px 14px}.claim label{display:block;flex:1 1 12rem;font-size:15px;font-weight:600}.claim input{display:block;width:100%;min-height:46px;margin:6px 0 0;'
            'padding:10px 12px;font:inherit;font-weight:400;box-sizing:border-box;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);color-scheme:light dark}.claim #cl-out p{margin:12px 0 0}'
            '.claim #cl-out p:first-child{font-size:19px;font-weight:600}.claim .clready{margin:12px 0 0}.claim .clnext{margin:16px 0 0;padding:14px 0 0;border-top:1px solid var(--line)}.claim .clnext p{margin:0 0 10px}.claim .clnext p:last-child{margin:0}.claim .clnext .fine{display:block;margin-top:8px}'
            '.claim button{margin:12px 0 0;padding:10px 16px;font:inherit;font-weight:600;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);cursor:pointer}'
            '.clpaper{display:none}@media print{body.clsheet>*{display:none!important}body.clsheet>.clpaper{display:block!important;font-size:15px;line-height:1.6;color:#000}.clpaper p{margin:0 0 10px}.clpaper .clwrite{line-height:2.6}}</style>'
            f'<div class="claim" id="claim"><div id="cl" data-src="{b.BASE}{DATA}" data-base="{b.BASE}" hidden><p class="clq"><strong>What is your last day to claim?</strong> Type the store and pick the day you ordered.</p>'
            '<div class="clrow"><label for="cl-s">Store<input id="cl-s" type="search" list="cl-names" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="e.g. Nike"></label>'
            '<label for="cl-d">Day of the order (travel: the day you booked)<input id="cl-d" type="date"></label></div><datalist id="cl-names"></datalist><div id="cl-out" aria-live="polite"></div>'
            '<div id="cl-more" hidden><p class="clready"><strong>Have ready for the form:</strong> the order number, the day, the items, the total and the confirmation email; for travel, the full itinerary.</p>'
            f'<button type="button" id="cl-print">Print this as a sheet</button></div><div class="clnext" id="cl-nextbox" hidden><p id="cl-next"></p>{join}</div></div></div>'
            f'<script>document.addEventListener("DOMContentLoaded",function(){{{b.served(JS.read_text()).strip()}}});</script>')


def write_data(b):
    """The data file of the look-up, before /data/ lists the files."""
    if ON and JS.exists():
        b.write(DATA, json.dumps(data(b), ensure_ascii=False, separators=(",", ":")) + "\n")


def place(b):
    """The look-up straight under the short answer. Returns 1 when it is there."""
    f = b.OUT / PAGE / "index.html"
    if not ON or not f.exists() or not JS.exists():
        return 0
    page = f.read_text()
    m = re.search(r'<div class="answer">.*?</div>', page, re.S)
    if not m or 'id="claim"' in page:
        return 0
    f.write_text(page[:m.end()] + box(b) + page[m.end():])
    md = f.with_name("index.md")
    if md.exists() and "#claim" not in md.read_text():
        t = md.read_text()
        k = t.find("\n| ")
        if k > 0:
            md.write_text(t[:k] + f"\nFor one store and one order: type the store and the day at {b.SITE}{PAGE}/#claim and the page shows the last day to report it, the rate on that morning and what earns nothing there.\n" + t[k:])
    return 1
