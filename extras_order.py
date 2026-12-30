"""The calculator for every store, with the store and the amount in its address: /cash-back-calculator/?store=Best+Buy&amount=649

Owner 2026-12-23. A page that only states a rate gives its answer away in the chat, and nobody comes; a sum for MY store and MY amount has to be opened. And where a page
shows how such a link is built, an assistant hands over the finished one: 11 of 11 answers, 0 of 11 without the sentence (measured with a model, not yet with people).

build.py calls three things here:
  write_pages()   next to extras_exclusions.write_pages(); returns the path for the sitemap
  llms_line(SITE) one line for llms.txt
  place()         after every other page is written: the text link on the home page, and one sentence with a finished link low on the pages in LINES

Nothing about rates or sums is decided here. The rates are the morning's readings; the sums and their words are the store pages' calculator (extras_tools.py, tools.js); what a
store leaves out is build.py earns_nothing(). extras_order.js reads the address, finds the store that is meant and draws the box again. The look-up on
/rakuten-vs-befrugal-rates-today/ does a part of the same, for the stores read at both sites only; that page has a test until January 5, 2027, so it was left alone.
Undo: ON = False takes the page and every link to it away; LINES_ON = False only the sentences on the other pages; HOME_ON = False only the link on the home page."""
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus

import extras_tools as x

ROOT = Path(__file__).parent
ON = True
LINES_ON = True
HOME_ON = True
PATH = "cash-back-calculator/"
SLUG = PATH.strip("/")
JS_FILE = ROOT / "extras_order.js"
KEEP_DAYS = 7   # a store that could not be read keeps its last reading in the sums for so many days, named with its day; after that there is no sum
# the order the page opens with when its address names none: the first of these with one firm rate at both sites and a sum for somebody new
FIRST = ("Old Navy", "Nike", "Gap", "Sephora", "Kohl's", "Macy's", "Neiman Marcus", "Ulta")
FIRST_AMOUNT = 120
# What people and assistants call a store when it is not our name for it and no rule in the script finds it (key: small letters and digits only).
CALLED = {"dicks": "Dick's Sporting Goods", "northface": "The North Face", "tnf": "The North Face", "bbw": "Bath & Body Works", "jcp": "JCPenney", "jcpenny": "JCPenney", "pennys": "JCPenney",
          "saks": "Saks Fifth Avenue", "neimans": "Neiman Marcus", "levistrauss": "Levi's", "attwireless": "AT&T", "aeo": "American Eagle", "americaneagleoutfitters": "American Eagle",
          "vs": "Victoria's Secret", "anf": "Abercrombie & Fitch", "nordstromsrack": "Nordstrom Rack", "ua": "Under Armour", "ulta3": "Ulta", "sams": "Sam's Club",
          "loweshomeimprovement": "Lowe's", "costcowholesale": "Costco", "saksofffifth": "Saks Off 5th"}
# words after a store's name that do not make it another store: "Ulta Beauty", "Macy's department store". "Outlet", "Factory" and "Rack" are other stores and not in here.
SAME = ("beauty cosmetics cosmetic store stores shop online website site us usa america com inc llc co corp company official department pharmacy shoes clothing apparel sneakers "
        "electronics supply app order purchase brand technologies technology retail retailer in the at and").split()

# One sentence with a finished link low on the pages that assistants quote most: slug -> (store, dollars, the heading it stands in front of, what comes before the link).
# No rate and no bonus stand in them, so nothing here can go stale. Left out on purpose: pages with an open test and the pages about cards.
STORE_AT = "Does a first order at "
LINES = {
    "rakuten-best-buy-cash-back-how-it-works": ("Best Buy", 649, STORE_AT, "What comes back depends on the item and on the amount."),
    "rakuten-target-cash-back-how-it-works": ("Target", 90, STORE_AT, "For your own order, add up only the items that earn."),
    "rakuten-macys-cash-back-how-it-works": ("Macy's", 150, STORE_AT, "For the order you have in mind, at Rakuten and at BeFrugal:"),
    "rakuten-apple-cash-back-how-it-works": ("Apple", 79, STORE_AT, "For your own order, put in only what earns here, such as accessories."),
    "rakuten-neiman-marcus-cash-back-how-it-works": ("Neiman Marcus", 400, STORE_AT, "What one order brings at Rakuten and at BeFrugal, in dollars:"),
    "rakuten-kohls-cash-back-how-it-works": ("Kohl's", 75, STORE_AT, "For your own order, leave out the part you pay with Kohl's Cash."),
    "rakuten-sams-club-cash-back-how-it-works": ("Sam's Club", 250, STORE_AT, "For your own cart, count only the items that earn."),
    "rakuten-bloomingdales-cash-back-how-it-works": ("Bloomingdale's", 300, STORE_AT, "Rakuten and BeFrugal in dollars, for one order:"),
    "rakuten-cyber-monday-cash-back-2026": ("Old Navy", 120, "Who should skip it", "Those rates ended with the day. For an order at the newest rate we read:"),
    "rakuten-cash-back-rates-today-by-store": ("Nike", 130, "When the money arrives", "A rate in dollars, for your own order:"),
    "rakuten-forgot-to-activate-cash-back": ("Old Navy", 120, "No account when you ordered?", "What your own order would bring if you placed it again at today's rate:"),
    "rakuten-stack-with-credit-card-rewards": ("Sephora", 90, "Who should skip it", "Rakuten's part of the stack in dollars, for your own order:"),
}
_BUILT = []   # (title, description, number of stores in the title) once the page is written, for llms_line() and place()


def _long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def link(store, amount):
    """The end of the finished address: ?store=Macy%27s&amount=150 (extras_order.js writes the same)."""
    return f"?store={quote_plus(store)}&amount={amount}"


def sentence(b, store, amount, before="", ids=False):
    """(html, markdown) of the one sentence that shows a finished link and says what can be changed in it: the same words for people and for programs."""
    e, tail = html.escape, link(store, amount)
    shown, what = f"{b.DOMAIN}/{PATH}{tail}", f"${amount:,} at {store}"
    after = ", and the store and the amount in it can be changed."
    a = f'<a{" id=" + chr(34) + "od-link" + chr(34) if ids else ""} href="{b.BASE}{PATH}{e(tail)}" style="overflow-wrap:anywhere">{e(shown)}</a>'
    said = f'<span id="od-what">{e(what)}</span>' if ids else e(what)
    lead = before + " " if before else ""
    return f"{e(lead, False)}{a} opens with {said}{after}", f"{lead}[{shown}]({b.SITE}{PATH}{tail}) opens with {what}{after}"


def _offer(b):
    """The bonus for somebody new as the calculators use it, or None between two offers (extras_tools._new)."""
    return next((n for n in (x._new(b, SLUG, s) for s in x.PICK_FIRST) if n), None)


def _note(b, store, offer, new):
    """What the box says about the store's terms, in pieces the script puts together: {"t": the words with {+} where the bonus is spoken of, "p": number of the reason in REASONS why there
    is no sum for somebody new, "z": the whole note while there is an offer}. The words are extras_tools.pick_note()."""
    quiet = BF_QUIET if b.earns_nothing(store) and b.RATE_DAY in (b.RATE_HIST.get(store) or {}) and x.bf_for(b, store, b.RATE_DAY) and not b.bf_nothing(store) else ""   # Rakuten's limits stood there and nothing on BeFrugal's (a second reader, 2026-12-23); only where the box compares, that is with a Rakuten rate of the same day (LensCrafters, 2026-12-30)
    said = x.pick_note(b, store, None, None) + quiet
    out = {}
    if b.earns_nothing(store) or said != x.pick_note(b, "{s}", None, None).replace("{s}", store):
        out["t"] = said
    if new and offer:
        out["t"] = x.pick_note(b, store, offer, new).replace(PLUS, "{+}", 1) + quiet if PLUS in x.pick_note(b, store, offer, new) else out.get("t", "")
    elif offer and store in x.NOT_FIRST and b.earns_nothing(store):
        out["z"] = x.pick_note(b, store, offer, None) + quiet
    elif offer and store in b.NEVER_FOR_BONUS:
        day, why = b.NEVER_FOR_BONUS[store]
        out["z"] = f"Rakuten's ${offer['bonus']} new-member bonus is not in this sum: {why} (its terms, read {_long(day)}). {said}"
    elif offer:
        out["p"] = 1 if x._kind(store) == "travel" else 2
    return {k: v for k, v in out.items() if v}


PLUS = " What earns nothing does not bring the bonus either."
BF_QUIET = " What BeFrugal leaves out there is not listed here."
FULL = ("every item earns cash back", "every item earns the full rate")   # at a store with lower rates for some items the common words promised too much (Macy's: 7%, furniture 1.5%); not where the rate is an "up to"


def _reasons(b, offer):
    """Why the bonus is not in a sum: a trip, and a store nobody has sorted yet."""
    if not offer:
        return []
    trip = x.pick_note(b, "{s}", offer, None).removesuffix(x.pick_note(b, "{s}", None, None))
    return [trip, f"Rakuten's ${offer['bonus']} new-member bonus is not in this sum. "]


def _range(b, store, day):
    """[lowest, highest] percentage on Rakuten's own list for the store that morning, or None: where the headline says "up to", most items earn less."""
    got = b.item_list("rakuten", store)
    rates = [p for r, _ in (got[1] if got and got[0] == day else []) if r.endswith("%") and (p := b._pct(r))]
    return [min(rates), max(rates)] if len(set(rates)) > 1 else None


def store(b, name, offer):
    """All the page has to know about one store, as extras_order.js reads it; {} when nothing is known.
    h: both sites' rates in words; r: [Rakuten's percentage, "up to"]; b: BeFrugal's (extras_tools._short); d: the day of the reading when it is not the newest one; k: why there is no
    sum at Rakuten ("n" nothing paid, "d" a dollar amount, "o" the reading is too old, "t" never read there: our page about the store tells); u: that page; m: stores beside it that paid;
    n: no sum for somebody new; f, o, l: BeFrugal's bonus leaves the store out, the rate holds once, an amount above which nothing is paid; x, y: the span and the words of the list;
    v: BeFrugal pays something there; t, p, z: _note(); e: everything noted from Rakuten's terms for the store; w: what has to stand right under the sum; a: said behind t while there is an offer."""
    day, readings = b.RATE_DAY, b.RATE_HIST.get(name) or {}
    last = max(readings) if readings else ""
    rk = readings.get(last, "")
    now = last == day or not last
    rate, bf = x._rate(rk), b.bf_reading(name, day) if now else None   # a rate of another morning is not set against today's
    out, page = {}, b.page_slug(name)
    if page:
        out["u"] = page
    if last and not now:
        out["d"] = _long(last)
    small, small2 = b.rk_small(name, last) if last else "", b.bf_small(name, day) if bf else ""
    out["h"] = ", ".join(([f"{b._say(rk)} at Rakuten" + (f" ({small})" if small else "")] if rk else []) + ([f"{b._say(bf)} at BeFrugal" + (f" ({small2})" if small2 else "")] if bf else []))
    c = x.bf_for(b, name, day) if bf else None
    if c:
        out["b"] = x._short(c)
    if bf and bf != "None":
        out["v"] = 1
    if rate and (date.fromisoformat(day) - date.fromisoformat(last)).days <= KEEP_DAYS:
        new = x._new(b, SLUG, name) if offer else None
        out["r"] = [int(rate[0]) if rate[0] == int(rate[0]) else rate[0], int(rate[1])]
        out.update({k: 1 for k, on in (("n", offer and not new), ("f", name in x.NO_BF_BONUS), ("o", new and new["once"])) if on})
        if name in x.LIMIT:
            out["l"] = x.LIMIT[name]
        span = _range(b, name, last) if rate[1] and now else None
        if span:
            out["x"] = span
        scope = b.rate_scope(name, day, b.bf_higher(rk, bf or "None") or "") if now else ""
        if scope:
            out["y"] = scope.strip()
        out.update(_note(b, name, offer, new))
        few, late = b.FEW_FOR_BONUS.get(name), b.LATE_FOR_BONUS.get(name)
        if few or late and "{" not in late[1]:   # words that speak of the cash back itself and not only of the bonus: a new iPhone, a return filed too late
            out["w"] = few[0] if few else late[1]
        if name in b.STORE_TERMS:
            out["e"] = b.STORE_TERMS[name][2]
        return out
    if rk == "None":
        out["k"] = "n"
        near = [s for _, s, _ in b._paying_like(name)] if now else []
        if near:
            out["m"] = near
    elif rate:
        out["k"] = "o"
    elif rk:
        out["k"] = "d"
        out.update({k: v for k, v in _note(b, name, None, None).items() if k == "t"})
        if name in b.STORE_TERMS:
            out["e"] = b.STORE_TERMS[name][2]
    else:
        tells = ROOT / "content" / f"{page}.md"   # out of the text itself: docs/ is empty while a build runs
        told = re.search(r"(?m)^description:\s*(.+)$", b.live_tokens(tells.read_text(), tells.name)) if page and tells.exists() else None
        if not told:
            return {}
        out["k"], out["t"] = "t", told.group(1).strip().strip('"')
        if offer and name == "Amazon":   # rakuten-bonus-qualifying-purchase-what-counts.md, out of the terms of the referral program; music.amazon.com is the one exception
            out["a"] = f" Amazon.com orders do not count toward Rakuten's ${offer['bonus']} new-member bonus."
    return out


def stores(b):
    """{name: store()} for every store ever read at Rakuten, read at BeFrugal that morning, or with a page of its own here."""
    import rates as _rates
    offer = _offer(b)
    names = set(b.RATE_HIST) | set(b.BF_SHOWN.get(b.RATE_DAY, {})) | {r[0] for r in _rates.STORES if b.page_slug(r[0])}
    return {s: o for s in sorted(names, key=str.lower) if (o := store(b, s, offer))}


JOIN = "Join Rakuten"   # on the button while there is no offer: the usual words speak of the bonus
TERMS = "All we noted from Rakuten's terms for "   # + the store: the whole list behind one press; the line above it holds the main points only


def _buttons(b, offer):
    """The two buttons and the words under them, as extras_tools.new_html() writes them, for either site: (html, words, the sentence about the $50 in them)."""
    some = offer or {"bonus": 50, "asks": 50, "days": "90 days", "by": "-", "rk": JOIN, "bf": b.LINKS.get("befrugal", {}).get("button", ""), "bfno": False,
                     "store": "", "once": False, "note": ""}
    made = x.new_html(100, (5.0, False), (1.0, False, x.SAYS[0], None, 0, None, 0), some, b.BASE)
    row = re.search(r'<p class="occta">.*?</p>', made, re.S).group(0).replace('data-pos="calc', 'data-pos="order')   # presses here are counted apart (referral_click: order, order-bf)
    fifty = re.search(r" Rakuten's \$\d+ is for people who join .*? and are kept\.", row).group(0)
    return (row if offer else row.replace(fifty, "")), fifty


def _everyday(b):
    """Four stores for somebody whose store we do not read: those that pay most for things people buy anyway, and the first large one."""
    out = []
    for _, names in b.EVERYDAY:
        paid = [(b._pct(r), -i, s) for i, s in enumerate(names) if re.fullmatch(r"[\d.]+%", r := b.RATE_HIST.get(s, {}).get(b.RATE_DAY, "")) and b._pct(r)]
        out += [max(paid)[2]] if paid else []
    return list(dict.fromkeys(out[:3] + [s for s in x.PICK_FIRST if x._rate(b.RATE_HIST.get(s, {}).get(b.RATE_DAY))]))[:4]


def _counts(b, offer):
    """[(what the bonus asks for, in the words of our page on qualifying purchases)]: its own sentence while it says the same numbers as the newest reading, else the numbers alone."""
    src = ROOT / "content" / "rakuten-bonus-qualifying-purchase-what-counts.md"
    body = b.live_tokens(src.read_text(), src.name) if src.exists() else ""
    said = re.search(rf"For the \${offer['bonus']} referral bonus a new member needs qualifying purchases totaling at least \${offer['asks']} within {offer['days']} of joining, and .*? do not count\.", body)
    return said.group(0) if said else (f"For the ${offer['bonus']} referral bonus a new member needs qualifying purchases totaling at least ${offer['asks']} within {offer['days']} of joining. "
                                       "What earns no cash back does not count.")


def _list(b, facts):
    """Every store ever read at Rakuten with its newest rate and what $100 brings: the calculator for a browser without JavaScript. (table rows in html, the same in markdown)"""
    rows, md = "", ""
    for s, o in facts.items():
        readings = b.RATE_HIST.get(s) or {}
        if not readings:
            continue
        day, rk = max(readings), readings[max(readings)]
        r = x._rate(rk)
        was = f" ({date.fromisoformat(day).strftime('%B %-d')})" if day != b.RATE_DAY else ""
        brings = ("up to " if r[1] else "") + x._money(x._cents(100, r[0])) if r else "nothing" if rk == "None" else "a dollar amount with its own conditions"
        name = f'<a href="{b.BASE}{o["u"]}/">{html.escape(s)}</a>' if o.get("u") else html.escape(s)
        rows += f"<tr><td>{name}</td><td>{html.escape(b._say(rk))}{was}</td><td>{brings}</td></tr>"
        md += f"| {s} | {b._say(rk)}{was} | {brings} |\n"
    return rows, md


STYLE = ("<style>.order{margin:0 0 20px;padding:14px 16px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card)}.order [hidden]{display:none!important}.order.wait #od-calc{visibility:hidden}"
         ".order .ordercalc{margin:0;padding:0;border:0;border-radius:0;background:none}.order .ocrow{display:none}.order p{margin:0 0 10px}"
         ".odin{display:flex;gap:10px;margin:0 0 6px}.odin>div{flex:1 1 auto;min-width:0}.odin>.amt{flex:0 0 7em}.odin label{display:block;margin:0 0 4px;font-size:14px;font-weight:600}"
         ".odin .ocin{display:flex}.odin input{box-sizing:border-box;width:100%;min-width:0;height:44px;font:inherit;font-size:17px;color:var(--text)}"
         "#od-q{padding:0 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg)}#od-q::-webkit-calendar-picker-indicator{display:none!important}#od-a{height:42px;padding:0}"
         ".order .odhint{padding:0 0 12px}.order .ocres strong,.order .ocnew strong+strong,.order #od-say p:first-child strong{font-size:1.12em}.order .odrest{font-size:15px;line-height:1.5}"
         ".order .ocnot{margin:0 0 12px}.order #od-join{margin:0 0 6px}.order #od-join .btn{margin:0 8px 8px 0}.order #od-join .fine{display:block}.odlink{font-size:15px}#od-say,#od-msg{overflow-wrap:anywhere}"
         ".odall summary{cursor:pointer;padding:10px 0;font-weight:600}.odterms{margin:0 0 12px;font-size:15px}.odterms summary{cursor:pointer;padding:8px 0;font-weight:600}.odterms ul{margin:0;padding:0 0 4px 1.2em}</style>")


def write_pages():
    """Builds the page and its Markdown copy. Returns [PATH] for the sitemap, or [] when it is switched off or no store can be the example."""
    _BUILT.clear()
    b = x._b()
    e, day = html.escape, b.RATE_DAY
    if not ON or not JS_FILE.exists() or not day or "rakuten" not in b.LINKS:
        return []
    offer, facts = _offer(b), stores(b)
    firm = [s for s in FIRST if s in facts and facts[s].get("r") and not facts[s].get("d")]
    first = next((s for s in firm if not facts[s]["r"][1] and facts[s].get("b") and not facts[s].get("n")), firm[0] if firm else None)
    if not first:
        return []
    long, read = _long(day), sum(1 for h in b.RATE_HIST.values() if day in h)
    noted = sum(1 for s, h in b.RATE_HIST.items() if day in h and b.earns_nothing(s))
    both = sum(1 for s, h in b.RATE_HIST.items() if day in h and b.bf_reading(s, day))
    row, fifty = _buttons(b, offer)
    # the store pages' box with the example in it, its lines in this page's order: the rate and its day, the sum, what a first order brings, what earns nothing, the button
    new = x._new(b, SLUG, first) if offer else None
    calc = x.calc_html(first, b.RATE_HIST[first][day], day, x.bf_for(b, first, day), False, new).removesuffix(x._js_tag())
    calc = re.sub(r'<p class="ocnot">.*?</p>|<p class="occta">.*?</p>', "", calc, flags=re.S)
    calc = re.sub(r'<p class="ochead">.*?</p>', f'<p class="ochead"><strong>{e(first)}</strong>, read {long}: {e(facts[first]["h"])}.</p>', calc, count=1, flags=re.S)
    amount = FIRST_AMOUNT
    a, c = x._rate(b.RATE_HIST[first][day]), x.bf_for(b, first, day)
    calc = re.sub(r'(<p class="ocres"[^>]*>).*?</p>', lambda m: f'{m.group(1)}{x.result_html(first, amount, a, c, False)}</p><p class="odrest" id="od-rest" hidden></p>', calc, count=1, flags=re.S)
    if new:
        line = re.search(r'<p class="ocnew" id="oc-new"[^>]*>.*?</p>', x.new_html(amount, a, c, new, b.BASE), re.S).group(0)
        line = line if a[1] else line.replace(*FULL)
        calc = re.sub(r'<p class="ocnew" id="oc-new"[^>]*>.*?</p>', lambda m: line, calc, count=1, flags=re.S)
    at = calc.rindex('<p class="fine">')
    note = _note(b, first, offer, new)
    words = (note.get("t") or x.pick_note(b, first, None, None)).replace("{+}", PLUS if new else "")
    own = f' <a href="{b.BASE}{facts[first]["u"]}/">More on cash back at {e(first)}</a>.' if facts[first].get("u") else ""
    fold = f'<details class="odterms"><summary>{TERMS}{e(first)}</summary><ul>{"".join(f"<li>{e(i)}</li>" for i in facts[first]["e"])}</ul></details>' if facts[first].get("e") else ""
    calc = calc[:at] + f'<p class="ocnot">{e(words)}{own}</p>{fold}{row}' + calc[at:]
    # tools.js reads the amount from the box; the field people type in stands beside the store's, above it
    calc = re.sub(r'<div class="ocrow" hidden>.*?</div>', f'<div class="ocrow" hidden><input id="oc-amt" type="hidden" value="{amount}"></div>', calc, count=1, flags=re.S)
    data = {"s": facts, "a": {k: v for k, v in CALLED.items() if v in facts}, "g": SAME, "say": x.SAYS, "first": first, "day": long, "n": read, "m": _everyday(b), "u": x.pick_note(b, "{s}", None, None),
            "p": _reasons(b, offer), "q": PLUS, "w50": html.unescape(fifty) if offer else "", "wbf": "Referral link: we earn if you join and earn cash back. BeFrugal is free to join; open the store from its site or extension.",
            "base": b.BASE, "path": PATH, "site": f"{b.DOMAIN}/", "join": JOIN, "terms": TERMS, "full": FULL, "bp": x.BF_PLUS if offer and offer["bf"] else 0}
    if offer:
        data["end"] = int(b.bonus_last_day()[0].replace("-", ""))
    said, said_md = sentence(b, first, amount, "Your own order can stand in the address of this page:", ids=True)
    rows, rows_md = _list(b, facts)
    n = sum(1 for h in b.RATE_HIST.values() if (date.fromisoformat(day) - date.fromisoformat(max(h))).days <= KEEP_DAYS) // 50 * 50   # not the morning's own number: one short reading would change the title
    title = f"Rakuten cash back calculator for {n} stores"
    # at most 160 characters; the last day stands in it, because a search page can show it for days
    desc = (f"Type a store and an amount: the cash back at Rakuten's rate of {long}, " + (f"the sum for a new member who joins by {offer['by'].split(',')[0]}, " if offer else "in dollars, ")
            + "and what earns nothing.")
    # ---- the text under the calculator: (heading, [paragraphs in html]); the Markdown copy is made from the same words
    B = b.BASE
    has = lambda sl: (ROOT / "content" / f"{sl}.md").exists() or (b.OUT / sl / "index.html").exists()
    a_ = lambda sl, t: f'<a href="{B}{sl}/">{t}</a>' if has(sl) else t
    parts = [("How the sum is made", [
        f"The rate is the one on Rakuten's public page for the store. We open these pages once a day, signed out, and the box names the day; the newest reading is of {long}. Your amount times that rate is the cash back, "
        "rounded to the cent. Put in what you pay for the items of an online order: taxes and shipping earn nothing.",
        "\"Up to\" is the highest rate on the store's list, and most items earn less. Where we have read that list, the box gives the lowest and the highest sum."]
        + [f"BeFrugal is a second cash back site, and we read {both} of the stores there too. Where it brings more, the box says so and shows its button. {a_('rakuten-vs-befrugal-rates-today', 'Both sites, store by store')}."] * bool(both))]
    if offer:
        parts.append((f"What it takes to get the ${offer['bonus']}", [
            f'<span class="odoffer">The ${offer["bonus"]} is for somebody who has never had a Rakuten account and joins through a member\'s link by {offer["by"]}. {e(_counts(b, offer), False)} '
            f'Joining alone does not bring it, so the box adds it only to an order of ${offer["asks"]} or more at a store that pays. {a_("rakuten-bonus-qualifying-purchase-what-counts", "What counts, in full")}.</span>']
            # the days and the stores that do not count: BeFrugal's terms and its list of exclusions (read December 1, extras_offers.py); the amounts are checked every morning in extras_tools._new
            + [f"BeFrugal has a bonus too: ${x.BF_PLUS} for a new member who joins through a member's link and has earned ${x.BF_FROM} in cash back there within 365 days. Orders at some stores do not count toward it. "
               f"{a_('befrugal-sign-up-bonus-how-it-works', 'Its terms, and when we read them')}."] * bool(offer["bf"])))
        # said by the script once the last day has passed; not in the page itself, where a program would read "ended" beside a running offer
        data["over"] = f'The offer we read ended on {offer["by"]}, so it is not in the sums any more. {a_("when-does-the-rakuten-50-bonus-offer-end", "What we last read about it")}.'
    parts += [("What earns nothing", [
        f"Many stores leave something out, often gift cards, one brand or one department. We have written that down for {noted} of the {read} stores read that day: the box shows the main points under the sum, and where we have the whole list, "
        f"that too. For the others it says that we have no list, so read the store's page on Rakuten before you buy. {a_('rakuten-exclusions-by-store', 'What each store leaves out, on one page')}.",
        "A coupon code that is not listed on Rakuten may void the cash back, by its help page."]),
        ("If your store is not among them", [
            f"We read {read} stores that morning, and Rakuten has more. For a store we do not read, the box says so and gives no sum. Look for it on Rakuten's own site: if it is not there, an order there earns nothing through Rakuten."
            + f" Amazon pays no percentage: {a_('does-rakuten-work-on-amazon', 'what Rakuten pays on Amazon orders')}."]),
        ("When the money comes", [
            f"Not at checkout. The cash back is pending until the store confirms the order, and it is paid weeks or months later. {a_('how-does-rakuten-work-step-by-step', 'How Rakuten works, step by step')}."])]
    text = "".join(f"<h2>{e(h, False)}</h2>" + "".join(f"<p>{p}</p>" for p in ps) for h, ps in parts)
    def md(p):
        return html.unescape(re.sub(r"<[^>]+>", "", re.sub(rf'<a href="{re.escape(B)}([^"]*)">(.*?)</a>', lambda m: f"[{m.group(2)}]({b.SITE}{m.group(1)})", p)))
    info = "This page is information, not financial advice."
    head = f"| Store | Rakuten's rate, {date.fromisoformat(day).strftime('%B %-d')} | What $100 brings |"
    body = f"""<p class="meta"><span>Rates read {long}</span><span>{read} stores</span></p>{STYLE}
<div class="order" id="order"><script>/[?&]store=/i.test(location.search)&&(document.getElementById("order").className+=" wait",setTimeout(function(){{document.getElementById("order").className="order"}},4000))</script>
<div class="odin" id="od-in" role="group" aria-label="Your order" hidden><div><label for="od-q">Store</label><input id="od-q" type="text" list="od-names" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done" placeholder="Type a store"></div><div class="amt"><label for="od-a">Amount</label><span class="ocin"><span aria-hidden="true">$</span><input id="od-a" type="text" inputmode="decimal" autocomplete="off" maxlength="12" value="{amount}" aria-describedby="od-hint"></span></div></div>
<datalist id="od-names"></datalist>
<p class="fine odhint" id="od-hint">Items only, without tax and shipping.</p>
<noscript><p>Your own sum needs JavaScript. Without it, <a href="#all-stores">the list of every store</a> says what $100 brings; the sum below is an example.</p></noscript>
<p id="od-msg" role="status" hidden></p>
<div id="od-calc">{calc}</div><div id="od-say" aria-live="polite" hidden></div><div id="od-pick" hidden></div></div>
<p class="odlink">{said}</p>
{text}
<h2 id="all-stores">Every store, and what $100 brings</h2>
<details class="odall"><summary>Open the list of {sum(1 for s in facts if b.RATE_HIST.get(s))} stores</summary>
<p>Rakuten's rate as read on {long}; where a day stands beside it, the store was last read then. The sum is for a member. "Up to" means that most items earn less.</p>
<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rakuten's rate</th><th>What $100 brings</th></tr></thead><tbody>{rows}</tbody></table></div></details>
<p>{info}</p>
<p class="disclosure">Worth the Fee earns from referral links on its site. <a href="{B}disclosure/">How we earn</a>.</p>"""
    ld = [{"@context": "https://schema.org", "@type": "WebApplication", "name": title, "description": desc, "url": b.SITE + PATH, "applicationCategory": "FinanceApplication", "operatingSystem": "Any",
           "isAccessibleForFree": True, "dateModified": day, "publisher": b.PUBLISHER},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": b.SITE},
              {"@type": "ListItem", "position": 2, "name": b.TOPICS["rakuten"]["label"], "item": b.SITE + b.TOPICS["rakuten"]["slug"] + "/"},
              {"@type": "ListItem", "position": 3, "name": title, "item": b.SITE + PATH}]}]
    script = (f'<script type="application/json" id="od-f">{json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>{x._js_tag()}'
              f'<script>document.addEventListener("DOMContentLoaded",function(){{{b.served(JS_FILE.read_text()).strip()}}});</script>')
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{B}">Home</a> <span>/</span> <a href="{B}{b.TOPICS["rakuten"]["slug"]}/">{e(b.TOPICS["rakuten"]["label"])}</a></nav>'
               f'<article class="prose"><h1>{e(title)}</h1>{body}</article></div>{script}')
    b.write(PATH + "index.html", b.layout(f"{title} | {b.NAME}", desc, content, PATH, "".join(f'<script type="application/ld+json">{json.dumps(d)}</script>' for d in ld)))
    b.write(PATH + "index.md", f"# {title}\n\nSource: {b.SITE}{PATH}\nRates read: {day}\nPublisher: {b.NAME} (independent; the page has disclosed referral links)\n\n{desc}\n\n{said_md}\n\n"
            + "\n\n".join(f"## {h}\n\n" + "\n\n".join(md(p) for p in ps) for h, ps in parts)
            + f"\n\n{info}\n\n## Every store, and what $100 brings\n\nThe sum is for a member. \"Up to\" means that most items earn less.\n\n{head}\n|---|---|---|\n{rows_md}")
    _BUILT.append((title, desc, n))
    return [PATH]


def llms_line(SITE):
    b = x._b()
    return f"- [{_BUILT[0][0]}]({SITE}{PATH}): {_BUILT[0][1]} {sentence(b, 'Best Buy', 649)[1]}\n" if _BUILT else ""


AMEX_HOME_ON = True     # the line about the Platinum Card at the top of the home page, until December 31, 2026


def place():
    """The text link on the home page and one sentence with a finished link on the pages in LINES, in the page and in its Markdown copy. Returns on how many pages the sentence stands."""
    b, n = x._b(), 0
    if not _BUILT:
        return 0
    home, today = b.OUT / "index.html", date.today().isoformat()
    if HOME_ON and home.exists():
        page = home.read_text()
        m = re.search(r'<p class="herocta">.*?</p>', page, re.S)
        if m and PATH not in page:
            text = (f'<p class="lede" style="margin:-8px 0 0;font-size:17px">Your own store and amount: <a href="{b.BASE}{PATH}" style="color:inherit">'
                    f"cash back calculator for {_BUILT[0][2]} stores</a>.</p>")
            if AMEX_HOME_ON and today <= "2026-12-31":     # 2026-12-24: the first word about Amex stood two thirds down the page
                text = (f'<p class="lede" style="margin:-8px 0 20px;font-size:17px">Thinking about the Amex Platinum before New Year? <a href="{b.BASE}amex-platinum-referral-link-december-2026/" '
                        f'style="color:inherit">Amex Platinum referral link: the offer, the $895 fee and who should wait</a>.</p>') + text
            home.write_text(page[:m.end()] + text + page[m.end():])
    for slug, (name, amount, before, lead) in LINES.items() if LINES_ON else ():
        f = b.OUT / slug / "index.html"
        if not f.exists() or max(b.TIP_FROM.get(slug, ""), b.MENU_LATER.get(slug, "")) > today or name not in b.RATE_HIST:   # a page whose test is still being read stays as it is
            continue
        page, (said, said_md) = f.read_text(), sentence(b, name, amount, lead)
        m = re.search(rf"<h2[^>]*>{re.escape(html.escape(before, False))}", page)
        if not m or PATH in page:
            continue
        f.write_text(page[:m.start()] + f"<p>{said}</p>\n" + page[m.start():])
        copy = f.with_name("index.md")
        if copy.exists() and (m := re.search(rf"(?m)^## {re.escape(before)}", t := copy.read_text())):
            copy.write_text(t[:m.start()] + said_md + "\n\n" + t[m.start():])
        n += 1
    return n
