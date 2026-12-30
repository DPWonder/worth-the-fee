"""On a store's own page the join box speaks to the order somebody has in hand (owner 2026-12-29).

In the two weeks to December 28 about half of the people assistants sent here who stayed landed on a page about one store: they were about to buy there. Far fewer of them
pressed the join button than on the pages about joining: it stood 950 to 1,400 pixels down a phone and spoke of a bonus, not of their order. An order is also what a new member
needs for the bonus, so this is where joining and buying belong together. In the browser only, the short box that build.py's quick_join puts under the answer moves above it and
names the store, the rate read there this morning and what one order can bring. The page's own text stays word for word, so what assistants and search engines read is unchanged.
A press there is counted as position "order". Rate, bonus, purchases and last day come from the readings; a page whose own answer to "does a first order there count
toward the bonus?" is not a plain yes (Walmart, trips, Apple, no cash back today) and any page once the offer's last day has passed keep the old box. After the press the next step names the store as well (extras_firstorder.py). Undo: ON = False."""
import csv
import html
import json
import re
from datetime import date

import extras_tools as x
import next_terms

ON = True
ASK = False   # the second try, ready since December 29: the box asks who already has Rakuten. The join button stays one press; "I have it" says what to do on this order instead
COUNTS = re.compile(r"count toward Rakuten's \$\d+ bonus\? Yes, and one order is enough")   # the page's own answer on a first order (build.py); any other answer keeps the old box
BOX = re.compile(r'(<div class="answer">.*?</div>)(<p class="minicta quickjoin">(?:(?!</p>).)*</p>)', re.S)
JS = ("<script>(function(){var q=document.querySelector('.quickjoin'),a=document.querySelector('.answer'),s=q&&q.querySelector('span'),b=q&&q.querySelector('a[data-go=\"rakuten\"]'),t;"
      "if(!a||!s||!b)return;window.wtfStore=%s;s.innerHTML=%s;t=document.createElement('span');t.innerHTML=%s;t.style.cssText='flex-basis:100%%;font-size:.86em';q.appendChild(t);"
      "a.parentNode.insertBefore(q,a);q.style.margin='0 0 18px';b.setAttribute('data-pos','order')})()</script>")


# after JS, only with ASK: a second button; its press is counted (have_rakuten), and the box then speaks to a member. The page's own BeFrugal box moves up when it has one.
ASK_JS = ("<script>(function(){var q=document.querySelector('.quickjoin'),b=q&&q.querySelector('a[data-pos=\"order\"]');if(!b)return;var s=q.querySelector('span'),h=document.createElement('button');"
          "b.setAttribute('data-pos','ask');b.textContent=%s;h.type='button';h.textContent='I have it already';"
          "h.style.cssText='padding:10px 14px;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;font:inherit;font-weight:600;cursor:pointer';b.insertAdjacentElement('afterend',h);"
          "h.addEventListener('click',function(){if(window.gtag)gtag('event','have_rakuten',{store:window.wtfStore||'product'});s.innerHTML=%s;q.setAttribute('aria-live','polite');q.lastElementChild.innerHTML=%s;b.remove();h.remove();"
          "var f=document.querySelector('.minicta.nopay a[data-go=\"befrugal\"]');if(f)q.insertAdjacentElement('afterend',f.closest('.minicta'))})})()</script>")


def _js(v):
    return json.dumps(v, ensure_ascii=False).replace("</", "<\\/")


FIRST = {"Blue Apron", "NordVPN", "McAfee", "Norton"}   # cash back only on a customer's first order there
SAY = {"Best Buy": "Apple products and game consoles earn nothing, and laptops may not (Rakuten's page says both)"}   # shorter than the stored terms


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
            f"{nots} Join by {s['last']}, then open {name} from Rakuten. The bonus is paid later, not at checkout.")


def ask(s, has, nots, name="the store"):
    """The second try's three texts: the join button, and what the box says to somebody who has Rakuten."""
    return ASK_JS % (_js(f"I'm new: join with the {s['now']}"),
                     _js(f"<strong>Then start this order at Rakuten.</strong> Open {name} from Rakuten first, then fill the cart{has}. The bonus is for new members only."), _js(nots))


def product(what, nots, s):
    """The same box on a page about one product, which more than one store sells: no store's name and no rate."""
    return (f"<strong>Buying {what} and new to Rakuten?</strong> Join through this link and Rakuten pays a {s['now']} bonus on top of the cash back; you need {s['spend']} of qualifying purchases within {s['window']}, and one order can be enough. "
            "Referral link: we earn if you sign up.",
            f"{nots} Join by {s['last']}, then open the store from Rakuten. The bonus is paid later, not at checkout.")


def place():
    s = next_terms.state()
    if not (ON and s and s["open"]):
        return "off"
    b, n, none = x._b(), 0, []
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
        two = ask(s, f": {html.escape(re.sub('^Up', 'up', rate))} cash back there on {day}", nots, html.escape(store)) if ASK else ""
        f.write_text(page[:m.end()] + JS % (_js(store), *map(_js, words(store, rate, s, nots, day))) + two + page[m.end():])
        n += 1
    some = 0
    for slug, (what, nots) in PRODUCTS.items():
        f = b.OUT / slug / "index.html"
        page = f.read_text() if f.exists() else ""
        m = BOX.search(page)
        if m and "a.parentNode.insertBefore(q,a)" not in page and re.findall(r'data-go="([a-z]+)"', m.group(2)) == ["rakuten"]:
            f.write_text(page[:m.end()] + JS % ('""', *map(_js, product(what, nots, s))) + (ask(s, "", nots) if ASK else "") + page[m.end():])
            some += 1
    return f"{n} store pages, {some} of {len(PRODUCTS)} product pages" + (f", the old box stays on {len(none)} (a first order there does not count for sure, or no cash back today)" if none else "")
