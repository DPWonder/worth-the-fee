"""On a store's own page the join box speaks to the order somebody has in hand (owner 2026-12-29).

In the two weeks to December 28 about half of the people assistants sent here who stayed landed on a page about one store: they were about to buy there. Far fewer of them
pressed the join button than on the pages about joining: it stood 950 to 1,400 pixels down a phone and spoke of a bonus, not of their order. An order is also what a new member
needs for the bonus, so this is where joining and buying belong together. In the browser only, the short box that build.py's quick_join puts under the answer moves above it and
names the store, the rate read there this morning and what one order can bring. The page's own text stays word for word, so what assistants and search engines read is unchanged.
A press there is counted as position "order". Rate, bonus, purchases and last day come from the readings; a page whose own answer to "does a first order there count
toward the bonus?" is not a plain yes (Walmart, trips, Apple, no cash back today) and any page once the offer's last day has passed keep the old box. After the press the next step names the store as well (extras_firstorder.py). Undo: ON = False.

Second words since December 30 (SUM, position "sum"; a helper read 23 pages as somebody about to buy): the box never said why to join HERE. An assistant often hands over a link straight to Rakuten
as well, and there a new member finds $10, not $50. The box now gives both sums for $100 of qualifying items, says what waiting for the best rate we have read would add, and that a cart filled before
joining may not count. The $10 stands only while redate_bonus.py read it on the day of the rates; without that reading, and on the pages of SUM_NOT (the comparison), the first words stay. Undo: SUM = False."""
import csv
import html
import json
import re
from datetime import date

import extras_tools as x
import next_terms

ON = True
SUM = True
SUM_NOT = {"rakuten-best-buy-cash-back-how-it-works", "rakuten-target-cash-back-how-it-works", "rakuten-neiman-marcus-cash-back-how-it-works"}   # E133 is read on these three
ASK = False   # the second try, ready since December 29: the box asks who already has Rakuten. The join button stays one press; "I have it" says what to do on this order instead
COUNTS = re.compile(r"count toward Rakuten's \$\d+ bonus\? Yes, and one order is enough")   # the page's own answer on a first order (build.py); any other answer keeps the old box
BOX = re.compile(r'(<div class="answer">.*?</div>)(<p class="minicta quickjoin">(?:(?!</p>).)*</p>)', re.S)
JS = ("<script>(function(){var q=document.querySelector('.quickjoin'),a=document.querySelector('.answer'),s=q&&q.querySelector('span'),b=q&&q.querySelector('a[data-go=\"rakuten\"]'),t;"
      "if(!a||!s||!b)return;window.wtfStore=%s;s.innerHTML=%s;t=document.createElement('span');t.innerHTML=%s;t.style.cssText='flex-basis:100%%;font-size:.86em';q.appendChild(t);"
      "a.parentNode.insertBefore(q,a);q.style.margin='0 0 18px';b.setAttribute('data-pos',%s)})()</script>")


# after JS, only with ASK: a second button; its press is counted (have_rakuten), and the box then speaks to a member. The page's own BeFrugal box moves up when it has one.
ASK_JS = ("<script>(function(){var q=document.querySelector('.quickjoin'),b=q&&q.querySelector('a[data-pos=\"order\"]');if(!b)return;var s=q.querySelector('span'),h=document.createElement('button');"
          "b.setAttribute('data-pos','ask');b.textContent=%s;h.type='button';h.textContent='I have it already';"
          "h.style.cssText='padding:10px 14px;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;font:inherit;font-weight:600;cursor:pointer';b.insertAdjacentElement('afterend',h);"
          "h.addEventListener('click',function(){if(window.gtag)gtag('event','have_rakuten',{store:window.wtfStore||'product'});s.innerHTML=%s;q.setAttribute('aria-live','polite');q.lastElementChild.innerHTML=%s;b.remove();h.remove();"
          "var f=document.querySelector('.minicta.nopay a[data-go=\"befrugal\"]');if(f)q.insertAdjacentElement('afterend',f.closest('.minicta'))})})()</script>")


def _js(v):
    return json.dumps(v, ensure_ascii=False).replace("</", "<\\/")


FIRST = {"Blue Apron", "NordVPN", "McAfee", "Norton"}   # cash back only on a customer's first order there
SAY = {"Best Buy": "only select categories earn; Apple products and game consoles earn nothing, and laptops may not (Rakuten's page says both)"}   # shorter than the stored terms


PRODUCTS = {   # pages about one product: what somebody is buying, and what the page itself says earns nothing
    "rakuten-dyson-airwrap-cash-back-which-store": ("a Dyson Airwrap", "Refurbished items, parts and accessories earn nothing at Dyson."),
    "rakuten-ray-ban-oakley-meta-glasses-cash-back": ("Meta glasses", "At Oakley the part paid by vision insurance earns nothing, and a code not listed on Rakuten may void the cash back."),
    "rakuten-laptop-cash-back-dell-hp-lenovo": ("a laptop", "Outlet stores, business stores, warranties and orders with an outside coupon code are mostly excluded."),
    "rakuten-vacuum-cash-back-dyson-irobot-shark": ("a vacuum", "At Dyson, parts, accessories and refurbished machines earn nothing."),
    "rakuten-kitchenaid-mixer-cash-back-kitchen-gifts": ("a stand mixer", "At KitchenAid, major appliances, gift cards and extended warranties earn nothing."),
}


def _not(store, text, terms):
    """What does not count there, in the words the page itself uses: Rakuten's terms as this site stored them, else the page's own sentence when it is short enough."""
    if SAY.get(store) or terms.get(store):
        return f"Mind the terms: {html.escape(SAY.get(store) or terms[store])}."
    m = re.search(r"count toward Rakuten's \$\d+ bonus\?.*?(At " + re.escape(store) + r", (?:(?!\. [A-Z]).){10,300}\.)(?= [A-Z]|$)", text)
    return html.escape(m[1]) if m else f"What earns nothing does not count: check the terms on {html.escape(store)}'s page at Rakuten, and pay with a card, not a gift card."


def words(store, rate, s, nots, day):
    """What the box says at one store: above the button the offer, below it what to mind there. "pays a $50 bonus ... you need $50 of qualifying" is what the phone bar reads its own line from (extras_search.js)."""
    name = html.escape(store)   # day = the day the RATES were read; the offer can be a day younger (January 1, 12:04 AM: a second reader, 2026-12-29)
    has = "the " + html.escape(rate) + " cash back" if not rate.lower().startswith("up") else "cash back of " + html.escape(re.sub(r"^Up", "up", rate))
    return (f"<strong>{'First order' if store in FIRST else 'Buying'} at {name} and new to Rakuten?</strong> Join through this link and Rakuten pays a {s['now']} bonus on top of {has} (read {day}); you need {s['spend']} of qualifying purchases within {s['window']}, and one order can be enough. "
            "Referral link: we earn if you sign up.",
            f"{nots} Join by {s['last']}, then open {name} from Rakuten. The bonus is for new members in the 50 states or D.C. and is paid later, not at checkout.")


def _usd(n):
    return f"${n:.2f}".replace(".00", "")


def waiting(b, store, now):
    """What waiting for the best rate of our own mornings would add to the same $100, or "" with fewer than ten readings."""
    seen = [(d, b._pct(r)) for d, r in sorted(b.RATE_HIST.get(store, {}).items()) if d <= b.RATE_DAY and b._pct(r) is not None]
    if len(seen) < 10:
        return ""
    top = max(p for _, p in seen)
    if top > now:
        day = date.fromisoformat(max(d for d, p in seen if p == top))
        return (f"Waiting for a better rate? The highest of our {len(seen)} mornings, {b._say(b.RATE_HIST[store][day.isoformat()])} on {day:%B} {day.day}, would add at most {_usd(top - now)} to this $100. ")
    if all(p == now for _, p in seen):
        return f"Waiting for a better rate? It was the same on all {len(seen)} mornings we read it. "
    return f"This morning's rate is the highest of our {len(seen)} mornings. "


LINE = "<span style='display:block'><strong>%s</strong> %s</span>"
# 2027-01-01, evening: two test readers in a row would not have pressed but gone to Rakuten alone the next day. The line with the smaller sum said "on its store page", which one of them took for the
# shop's page; the other way to $50 stood in brackets and was read as OUR terms. Now the line says whose case it is, and the other way stands in the small print under the same words.
ALONE = "if you go to Rakuten by yourself"
CART = ("then fill the cart and order online: a cart filled before, or an order placed in the store, may not count. The bonus is for new members in the 50 states or D.C. and is paid later, not at checkout. "
        "If you go by yourself, without a member's link, the bonus is $10; $50 then takes three orders of $25 or more in your first 30 days and Rakuten's browser extension. "   # an outside skeptic, December 30: $10 is not all Rakuten offers without a link; read every morning (redate_bonus.py)
        "No payment card is needed to join. <a href='/is-rakuten-legit-how-it-makes-money/'>Is Rakuten legit?</a> <a href='/rakuten-referral-link-vs-signing-up-directly/'>Ways to join, compared</a>.")


def then(name, s, mind=""):
    """Straight under the button. Joining is one thing, ordering another (the second reader: it sounded like one job for the moment she buys). mind = what earns nothing there."""
    return f"You can join now and order another day, within {s['window']}. {mind.strip() + ' ' if mind.strip() else ''}For the order, open {name} from Rakuten first, {CART}"


# What people often buy at a store and what earns nothing there: it stands ABOVE the button, because whoever joins for such an order gets no bonus. Short, taken from the store's stored terms
# (STORE_TERMS or SHORT_HERE in build.py); the full sentence stands under the button. When a word here is no longer in those terms, the line is left out until somebody has read them (up()).
# Stores without an entry exclude gift cards, resale and the like: that stays under the button.
NOT_PAID = {
    "1-800 Contacts": "glasses and eye exams", "1-800-PetMeds": "prescription items", "Academy Sports": "sale and clearance items, firearms and ammunition", "Backcountry": "bikes and frames",
    "Bass Pro Shops": "firearms and ammunition", "Belk": "PlayStation 5 consoles", "Best Buy": "only select categories earn; Apple products and game consoles", "CVS": "prescriptions and orders placed in the CVS app",
    "Cabela's": "firearms and ammunition", "Champs Sports": "several Nike, Jordan and New Balance lines", "Chewy": "pet prescriptions, flea and tick products and Autoship orders after the first",
    "Dyson": "refurbished items, spare parts and accessories", "Finish Line": "Jordans, Dunks and white Air Force 1s", "Foot Locker": "Jordan Retro, New Balance 550 and several Nike lines", "Groupon": "goods and Market Picks",
    "H&M": "sale items", "Instacart": "orders placed in the Instacart app", "JD Sports": "Jordan, Dunk and new releases", "Jared": "Pandora, Alex and Ani and John Hardy items",
    "Journeys": "popular shoes, including UGG Tasman and PUMA Speedcat styles,", "Kate Spade": "orders with 3 or more items", "Kids Foot Locker": "Jordan Retro, New Balance 550 and several Nike lines",
    "Kohl's": "Apple and Google products", "LG": "projectors, air conditioners and soundbars", "Lowe's": "lumber, decking and installation orders", "Men's Wearhouse": "clearance items and tuxedo rentals",
    "Neiman Marcus": "jewelry, watches, Prada and app orders", "New Balance": "the models 327, 530, 574 and 9060", "Petco": "pharmacy items, grooming and every repeat delivery after the first", "PetSmart": "pharmacy items, vet care and Autoship orders after the first",
    "Puma": "new launches such as Speedcat, FENTY and Nitro", "Saks Fifth Avenue": "jewelry", "Sam's Club": "groceries, cell phones and tires", "Samsung": "memory and Samsung Care+",
    "Shipt": "orders placed in the Shipt mobile app", "Staples": "computers, tablets and HP printers", "Sunglass Hut": "several Meta smart glasses models", "Target": "groceries, household essentials, electronics, toys, small appliances and Drive Up orders",
    "Teleflora": "funeral and sympathy flowers", "Temu": "phones, tablets, laptops and orders placed in the Temu app", "The North Face": "products such as the Nuptse and Denali", "Ulta": "Dior products and Marketplace items",
    "Vitamix": "commercial blenders, containers and accessories", "Walgreens": "pharmacy items and prescription drugs", "Zappos": "Birkenstock items", "eBay": "only select departments earn; electronics, phones, computers and video games",
    "iHerb": "orders placed in the iHerb app",
}


# Where the store's terms name what DOES earn, that half stands first (2027-01-01, 10:36 PM: a reader with bedding, curtains and a bath mat read only "household essentials ... earn nothing" and left)
EARNS = {"Target": "clothing, beauty, baby gear, furniture, kitchen, bath and home decor"}


def up(store, nots):
    """The line above the button, or "" where nothing ordinary is excluded or the stored terms no longer say it. nots = the full sentence under the button."""
    what, good, said = NOT_PAID.get(store, ""), EARNS.get(store, ""), html.unescape(nots).lower()
    if not what or not all(w in said for w in re.findall(r"[a-z0-9&+-]{3,}", (what + " " + good).lower()) if w not in ("and", "the", "such")):
        return ""
    return (f" <strong>At {html.escape(store)}, {html.escape(good) + ' earn; ' if good else ''}{html.escape(what)} "
            f"{'earns nothing and brings' if what == 'jewelry' else 'earn nothing and bring'} no bonus.</strong>")


def ready(b, s):
    """The two bonuses may stand side by side: $50 by a member's link, and $10 read on Rakuten's store pages on the day of the rates."""
    other = b.ROOT / "research" / "rakuten-other-bonuses-read.txt"
    return SUM and s["now"] == "$50" and other.exists() and other.read_text().strip() == b.RATE_DAY


def any_store(lead, s, nots):
    """The two sums where no single store is meant (a list of stores, one product that several sell): the bonus alone, without a rate."""
    return (f"<strong>{lead} On top of the store's cash back you get:</strong>" + LINE % ("$50", "if you join through this link") + LINE % ("$10", ALONE)
            + f"Rakuten pays a $50 bonus to people who join by a member's link; you need {s['spend']} of qualifying purchases within {s['window']}, and one order can be enough. Referral link: we earn if you sign up.",
            then("the store", s, nots))


def sums(b, store, rate, s, nots, day):
    """The same box with the two sums. None when a sum cannot be stated: then words() stays. "pays a $50 bonus ... you need $50 of qualifying" is what the phone bar reads its line from."""
    now = b._pct(rate)
    if now is None or not ready(b, s):
        return None
    name, upto = html.escape(store), "up to " if rate.lower().startswith("up") else ""
    return (f"<strong>New to Rakuten? {'A first order with $100' if store in FIRST else '$100'} of qualifying items at {name} brings back:</strong>"
            + LINE % (upto + _usd(50 + now), "if you join through this link") + LINE % (upto + _usd(10 + now), ALONE)
            + f"Rakuten pays a $50 bonus on top of {'cash back of ' if upto else 'the '}{html.escape(b._say(rate))}{'' if upto else ' cash back'} (read {day}); you need {s['spend']} of qualifying purchases within {s['window']}.{up(store, nots)} Referral link: we earn if you sign up.",
            f"{then(name, s, (lambda t: html.escape(t) + ' ' if t else '')(b.top_for(store, rate, b.RATE_DAY)) + nots)} {waiting(b, store, now)}".rstrip())


def ask(s, has, nots, name="the store"):
    """The second try's three texts: the join button, and what the box says to somebody who has Rakuten."""
    return ASK_JS % (_js(f"I'm new: join with the {s['now']}"),
                     _js(f"<strong>Then start this order at Rakuten.</strong> Open {name} from Rakuten first, then fill the cart{has}. The bonus is for new members only."), _js(nots))


def product(what, nots, s):
    """The same box on a page about one product, which more than one store sells: no store's name and no rate."""
    return (f"<strong>Buying {what} and new to Rakuten?</strong> Join through this link and Rakuten pays a {s['now']} bonus on top of the cash back; you need {s['spend']} of qualifying purchases within {s['window']}, and one order can be enough. "
            "Referral link: we earn if you sign up.",
            f"{nots} Join by {s['last']}, then open the store from Rakuten. The bonus is for new members in the 50 states or D.C. and is paid later, not at checkout.")


def place():
    s = next_terms.state()
    if not (ON and s and s["open"]):
        return "off"
    b, n, given, none, gone = x._b(), 0, 0, [], []
    stores = json.loads((b.OUT / "data" / "search.json").read_text())["stores"]
    terms = {r["store"]: r["short"].strip().rstrip(".") for r in csv.DictReader((b.ROOT / "research" / "store-terms.csv").open()) if r["short"].strip()}
    day = f"{date.fromisoformat(b.RATE_DAY):%B %-d}"
    pages = {}
    for st in stores:
        pages.setdefault(st[2].strip("/"), []).append(st)
    for slug, of in sorted(pages.items()):
        if len(of) != 1 or not re.fullmatch(r"rakuten-.*-cash-back-how-it-works", slug):
            continue
        store, rate = of[0][1], (of[0][3] or "").strip()
        f = b.OUT / slug / "index.html"
        page = f.read_text() if f.exists() else ""
        m = BOX.search(page)
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", "", page, flags=re.S))))
        if not m or not COUNTS.search(text) or not re.search(r"\d%", rate) or re.findall(r'data-go="([a-z]+)"', m.group(2)) != ["rakuten"] or "window.wtfStore" in page:
            none.append(slug)
            continue
        nots = _not(store, text, terms)
        if store in NOT_PAID and not up(store, nots):
            gone.append(store)
        two = ask(s, f": {html.escape(re.sub('^Up', 'up', rate))} cash back there on {day}", nots, html.escape(store)) if ASK else ""
        new = sums(b, store, rate, s, nots, day) if SUM and slug not in SUM_NOT else None
        f.write_text(page[:m.end()] + JS % (_js(store), *map(_js, new or words(store, rate, s, nots, day)), "'sum'" if new else "'order'") + two + page[m.end():])
        n, given = n + 1, given + bool(new)
    some = 0
    for slug, (what, nots) in PRODUCTS.items():
        f = b.OUT / slug / "index.html"
        page = f.read_text() if f.exists() else ""
        m = BOX.search(page)
        if m and "a.parentNode.insertBefore(q,a)" not in page and re.findall(r'data-go="([a-z]+)"', m.group(2)) == ["rakuten"]:
            new = any_store(f"Buying {what} and new to Rakuten?", s, nots + " ") if ready(b, s) else None
            f.write_text(page[:m.end()] + JS % ('""', *map(_js, new or product(what, nots, s)), "'sum'" if new else "'order'") + (ask(s, "", nots) if ASK else "") + page[m.end():])
            some += 1
    return f"{n} store pages ({given} with the two sums), {some} of {len(PRODUCTS)} product pages" + (f", the old box stays on {len(none)} (a first order there does not count for sure, or no cash back today)" if none else "") + (f"; READ THE TERMS: the line on what earns nothing is off at {', '.join(gone)}, its words are not in the stored terms any more (NOT_PAID)" if gone else "")
