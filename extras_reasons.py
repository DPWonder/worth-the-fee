"""One reason to join for each kind of reader who had none on the first phone screen (owner 2026-12-29).

This morning's box (extras_storeorder.py) speaks to the order somebody has in hand on a store's own page. These speak to the other readers, each counted by its own position:
  kind     a page listing the stores of one group (shoes, beauty ...), or the stores at one rate
  compare  "which site pays most at X": the higher rate, and what a new member's bonus changes about it
  nopay    a store where Rakuten pays nothing today: the order that does bring the bonus stands elsewhere
  trip     a trip: joining before booking brings the cash back, another order brings the bonus
  asking   the questions people ask before they join (who can, is it free, is a card needed)
  over     a sale that has ended: the bonus for new members has not
  rates    the average rate, and how long rates last (never the page with every store's rate: NEVER)
  terms    what is excluded, gift cards, a return, an order placed without Rakuten: what to do on the next order
  second   somebody who has Rakuten already (when it pays, where an order shows up, how the money comes): BeFrugal as a second site, with how often it pays more today
  points   somebody who holds an Amex card: Rakuten can pay the cash back as points
  sofi     the page on the one-day SoFi offer, through December 30: an account at Rakuten comes first
  sister   six pages with the question or the reader of the pages that brought the sign-ups of December 29: the offer above the answer
  credits  the same on the pages about one credit of the Platinum; on the page about the Reserve's StubHub credit: the ticket can earn cash back too
  asked    "BeFrugal's rate at X" where BeFrugal's standard rate is the higher one: its button under the answer (it stood 6,000 points down)
  beside   a new Apple device earns nothing: the part of the same purchase that does (accessories, AppleCare+ paid up front, Beats)
and one line of plain text, counted as checklist_open: the pages about one card credit lead to the 2027 checklist.
The boxes are built in the browser only: title, heading, short answer and every other word of the page stay as they are. A page that has this morning's box, a paused link or its own
first-screen box is left alone. Rates, bonus, purchases and last day come from the morning's readings; once the offer's last day has passed nothing is shown. Undo: ON = False, or one name out of USE."""
import csv
import datetime
import html
import json
import re

import extras_storeorder as so
import extras_tools as x
import next_terms

ON = True
USE = {"kind", "compare", "nopay", "trip", "asking", "over", "rates", "terms", "second", "points", "credits", "checklist", "asked", "beside", "sister", "sofi"}
SINCE = {"asked": "2026-12-30", "beside": "2026-12-30"}   # a try built the evening before comes up with the 5 AM build of its day
ANSWER = re.compile(r'<div class="answer">.*?</div>', re.S)
QUICK = re.compile(r'<p class="minicta quickjoin">(?:(?!</p>).)*</p>', re.S)
CTA = re.compile(r'<p class="minicta[^"]*">(?:(?!</p>).)*</p>(?:\s*<p class="(?:fine pairnote|calclink)">(?:(?!</p>).)*</p>)*', re.S)   # the card button with its small print, which stays with it
# %s: above the answer?, position, program, button text, words above the button, words below it
JS = ("<script>(function(){var a=document.querySelector('.answer'),q=document.querySelector('.quickjoin'),up=%s,n=!q,b,t;if(!a)return;if(n){q=document.createElement('p');q.className='minicta quickjoin'}"
      "q.innerHTML='<span></span> <a class=\"btn small\" rel=\"sponsored nofollow\"></a><span style=\"flex-basis:100%%;font-size:.86em\"></span>';b=q.querySelector('a');b.setAttribute('data-pos',%s);b.setAttribute('data-go',%s);b.href=%s;b.textContent=%s;"
      "q.firstElementChild.innerHTML=%s;q.lastElementChild.innerHTML=%s;t=document.currentScript;"
      "if(up){a.parentNode.insertBefore(q,a);q.style.margin='0 0 18px'}else if(n)t.parentNode.insertBefore(q,t)})()</script>")

KINDS = {   # the group a page lists: what somebody is buying, and what to mind there
    "rakuten-beauty-cash-back-today": "beauty products", "rakuten-clothing-cash-back-today": "clothes", "rakuten-department-stores-cash-back-today": "at a department store",
    "rakuten-electronics-cash-back-today": "electronics", "rakuten-handbags-and-accessories-cash-back-today": "a bag", "rakuten-health-and-vitamins-cash-back-today": "vitamins",
    "rakuten-home-and-furniture-cash-back-today": "something for your home", "rakuten-kids-and-toys-cash-back-today": "something for the kids", "rakuten-pets-cash-back-today": "pet supplies",
    "rakuten-shoes-cash-back-today": "shoes", "rakuten-sporting-goods-and-outdoors-cash-back-today": "sports gear",
    "rakuten-stores-at-10-percent-cash-back-today": "at one of these stores", "rakuten-stores-at-15-percent-cash-back-today": "at one of these stores",
    "rakuten-stores-at-highest-rate-today": "at one of these stores", "rakuten-cash-back-rate-changes-today": "at one of these stores",
}
EXAMPLE = {   # the store whose order the box works out on a list of one kind (owner 2026-12-30: the main bet, the two sums of the store pages); rakuten-shoes keeps its words until January 5 (E136)
    "rakuten-beauty-cash-back-today": "Sephora", "rakuten-clothing-cash-back-today": "Old Navy", "rakuten-department-stores-cash-back-today": "Macy's", "rakuten-electronics-cash-back-today": "Dell",
    "rakuten-handbags-and-accessories-cash-back-today": "Michael Kors", "rakuten-health-and-vitamins-cash-back-today": "Walgreens", "rakuten-home-and-furniture-cash-back-today": "Lowe's",
    "rakuten-kids-and-toys-cash-back-today": "Carter's", "rakuten-pets-cash-back-today": "Chewy", "rakuten-sporting-goods-and-outdoors-cash-back-today": "L.L.Bean",
}
OLD_WORDS = {"rakuten-shoes-cash-back-today", "which-cash-back-site-pays-the-most-at-best-buy"}   # E136 and E137 are read on these two
MIND = {
    "rakuten-electronics-cash-back-today": "Apple products and game consoles usually earn nothing. ", "rakuten-home-and-furniture-cash-back-today": "A Casper mattress may not count. ",
    "rakuten-stores-at-highest-rate-today": "Whether a trip counts is not confirmed. ", "rakuten-stores-at-10-percent-cash-back-today": "Whether a trip counts is not confirmed. ",
    "rakuten-stores-at-15-percent-cash-back-today": "Whether a trip counts is not confirmed. ",
}
TRIPS = {"rakuten-travel-cash-back-today", "rakuten-travel-sites-10-percent-or-more-today",
         "rakuten-hotels-flights-cash-back", "rakuten-expedia-booking-com-cash-back"}   # the second line since 2026-12-30: Bing showed the hotel page for the week's most typed question, its button stood below the first phone screen
OVER = {
    "rakuten-black-friday-cash-back-2026": "Black Friday", "rakuten-cyber-monday-cash-back-2026": "Cyber Monday", "rakuten-green-monday-cash-back-2026": "Green Monday",
    "rakuten-free-shipping-day-2026": "Free Shipping Day", "rakuten-triple-cash-back-december-2026": "Triple Cash Back", "rakuten-holiday-big-deal-reveal-part-2-2026": "The Holiday Big Deal Reveal",
    "rakuten-lego-cash-back-december-4-2026": "LEGO's December 4 rate",
    "rakuten-sofi-400-december-30-2026": "Rakuten's $400 for SoFi",   # $75 again when read on December 31, 4:48 PM
}
NEVER = {"", "rakuten-cash-back-rates-today-by-store"}   # the founder, December 11: no line for new members on the page with every store's rate, no bonus box on the home page
RATES = {
    "average-rakuten-cash-back-rate-today": "Buying at a store that pays today, and new to Rakuten?",
    "how-long-has-each-rakuten-rate-lasted": "Buying while the rate holds, and new to Rakuten?", "how-long-do-rakuten-raised-rates-last": "Buying while a rate is up, and new to Rakuten?",
}
TERMS = {
    "rakuten-exclusions-by-store": ("Your order is not on a store's excluded list, and you are new to Rakuten?", "What earns nothing does not count toward the bonus. "),
    "rakuten-gift-cards-cash-back": ("Buying something else as well, and new to Rakuten?", "Most gift cards earn nothing, and what earns nothing does not count toward the bonus. "),
    "rakuten-cash-back-if-you-return-a-gift": ("Sent it back and buying something else, and new to Rakuten?", "An order you return does not count toward the bonus. "),
    "rakuten-forgot-to-activate-cash-back": ("Not a member yet? Join before the next order.", "An order placed before joining does not count. "),
}
MEMBERS = """rakuten-when-do-you-get-paid rakuten-how-long-until-purchase-shows-up does-rakuten-cash-back-expire rakuten-app-vs-browser-extension
rakuten-big-fat-check-vs-paypal rakuten-link-card-for-in-store-cash-back is-rakuten-cash-back-taxable""".split()
LONGER = {"Samsung", "Shein", "Temu", "Kate Spade"} | so.FIRST   # their comparison pages give a rate for some items or some customers only: no box in one sentence says that rightly
ASKING = {   # the page's own answer in a few words, then the offer
    "rakuten-who-can-join-age-and-country-rules": "18 or older, living in the 50 states or Washington D.C. and new to Rakuten? You can join today.",
    "does-rakuten-need-a-credit-card-to-join": "You can join without a credit card.",
    "is-rakuten-free": "Joining costs nothing.",
    "how-does-rakuten-work-step-by-step": "New to Rakuten? Joining comes first, then the order.",
    "is-rakuten-worth-it-if-you-rarely-shop-online": "Only a few orders a year? The first one can bring the most.",
    "is-ebates-now-rakuten": "Never had an Ebates or Rakuten account?",
    "join-rakuten-today-earn-cash-back-same-day": "Buying something today? Join first.",
}
# owner 2026-12-29, 7:35 PM: every sign-up of the day that could be traced to a page came from a page where the offer stands before the answer or where somebody leaves another tool;
# these five have the same question or the same reader, and their button stood 1,160 to 1,430 pixels down a phone. In the browser only: no page text changes
SISTER = {
    "is-there-a-rakuten-referral-code": "There is no code to type: this link is the referral.",
    "rakuten-welcome-bonus-vs-referral-bonus": "This link gives the referral bonus, not the welcome bonus.",
    "rakuten-referral-link-vs-signing-up-directly": "This is a member's referral link.",
    "rakuten-sign-up-bonus-without-the-extension": "This bonus does not ask for the extension.",
    "rakuten-vs-paypal-honey": "New to both? Honey's pages name no joining bonus.",
    "rakuten-sign-up-bonus-today": "This is the offer as last read.",   # 8:20 PM: its button ended 1,296 pixels down. Not the page on the larger $100 offer: there the answer comes first
}
# 2027-01-01: a test reader could not tell at the button how to see that the $50 is attached; the text says it far below. All pages of SISTER since 6:40 AM; the first-screen
# boxes after their own tests. Undo: LOOK_FOR = set()
LOOK_FOR = set(SISTER)
# not amex-platinum-downgrade-or-cancel-options: points need an open card
HOLDERS = """amex-gold-cell-phone-protection amex-gold-purchase-protection-vs-platinum amex-membership-rewards-points-value amex-platinum-annual-fee-when-charged-and-refund
amex-platinum-authorized-user-worth-195 amex-platinum-cell-phone-protection amex-platinum-centurion-lounge-guest-rules amex-platinum-delta-sky-club-visits
amex-platinum-for-golfers amex-platinum-foreign-transaction-fees-abroad amex-platinum-purchase-protection-return-protection amex-platinum-rental-car-status-and-insurance
amex-transfer-partners-which-are-worth-it""".split()   # read by people who hold the card, not by people who choose one
# owner 2026-12-29, 7:30 PM, a try for December 30: somebody who uses up a credit of the Platinum has the card already, so its own button does nothing for him; Rakuten pays in the same
# points. Under the card button and the line to the checklist. Not on amex-platinum-credits-real-value: read by people who choose the card
CREDITS = """amex-platinum-airline-fee-credit-what-counts amex-platinum-digital-entertainment-credit-what-counts amex-platinum-global-entry-clear-credit
amex-platinum-hotel-credit-how-it-works amex-platinum-lululemon-credit-how-it-works amex-platinum-oura-and-equinox-credits amex-platinum-resy-credit-how-it-works
amex-platinum-uber-credit-worth-it amex-platinum-walmart-plus-credit-how-it-works""".split()
BESIDE = {
    "rakuten-apple-cash-back-how-it-works": "The new device earns nothing. What you buy with it can.",
    "rakuten-cash-back-on-airpods-ipad-apple-gifts": "The new device earns nothing. What you buy with it can.",
    "rakuten-smartwatch-cash-back-apple-watch-garmin-samsung": "A new Apple Watch earns nothing. What you buy with it can.",
}
EVERYDAY = ["Macy's", "Target", "Lowe's", "Kohl's", "Old Navy", "Sephora", "Ulta", "PetSmart", "Nike", "Ashley"]   # where people buy anyway; the two shown first are of the page's own group when there are any
OURS = "Referral link: we earn if you sign up."
CHECK = ('<p class="tocal"><a href="/card-credits-checklist-2027/">Your 2027 card credits: tick them off and put each last day in your calendar</a> (free, no account).</p>'
         "<script>(function(){var a=document.querySelector('.tocal a');if(a)a.addEventListener('click',function(){if(window.gtag)gtag('event','checklist_open')})})()</script>")


def _pct(v):
    m = re.search(r"(\d+(?:\.\d+)?)%", v or "")
    return float(m[1]) if m else 0.0


def _low(v):
    return html.escape(re.sub(r"^Up", "up", v))


def box(pos, lead, below, up=True, go="rakuten", button="Join Rakuten with the bonus"):
    return JS % ("true" if up else "false", *map(so._js, (pos, go, f"/go/{go}/", button, lead, below)))


def place():
    s = next_terms.state()
    if not (ON and s and s["open"]):
        return "off"
    b = x._b()
    down = set(getattr(b, "LINK_DOWN", {}))
    if "rakuten" in down:
        return "off: Rakuten's link is paused"
    offer = f"Join through this link and Rakuten pays a {s['now']} bonus%s; you need {s['spend']} of qualifying purchases within {s['window']}%s. {OURS}"
    end, later = f"Join by {s['last']}", "The bonus is paid later, not at checkout."
    long = lambda iso: f"{datetime.date.fromisoformat(iso):%B %-d}"
    day, bday = long(b.RATE_DAY), long(max(b.BF_SHOWN, default=b.RATE_DAY))   # the days the RATES were read, Rakuten's and BeFrugal's; the offer can be a day younger (January 1, 12:04 AM: a second reader, 2026-12-29)
    stores = {st[1]: st for st in json.loads((b.OUT / "data" / "search.json").read_text())["stores"]}
    group = {r["store"]: r["category"] for r in csv.DictReader((b.ROOT / "research" / "store-categories.csv").open())}
    done = {k: [] for k in ("kind", "compare", "nopay", "trip", "asking", "over", "rates", "terms", "second", "points", "credits", "checklist", "asked", "beside", "sister", "sofi")}

    def read(slug):
        f = b.OUT / slug / "index.html"
        return f.read_text() if f.exists() else ""

    def put(slug, pos, script, after=None):
        if datetime.date.today().isoformat() < SINCE.get(pos, ""):
            return
        if slug.strip("/") in NEVER:
            raise SystemExit(f"extras_reasons: no box may stand on /{slug} (NEVER)")
        page = read(slug)
        m = QUICK.search(page) or ANSWER.search(page)
        if after == "cta":
            a = ANSWER.search(page)
            m = a and CTA.search(page, a.end())
        if pos not in USE or not m or "a.parentNode.insertBefore(q,a)" in page or 'data-go="capitaloneshopping"' in m.group(0):
            return
        (b.OUT / slug / "index.html").write_text(page[:m.end()] + script + page[m.end():])
        done[pos].append(slug)

    bf_same = terms_said(list(csv.DictReader((b.ROOT / "research" / "program-offers.csv").open())))
    own = {n: st[2].strip("/") for n, st in stores.items() if re.fullmatch(r"rakuten-.*-cash-back-how-it-works", st[2].strip("/"))}
    counts = {n for n, slug in own.items() if "window.wtfStore=" in read(slug)}   # a first order there counts toward the bonus (extras_storeorder.py asked the page)
    text = lambda p: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", "", p, flags=re.S))))

    two = so.ready(b, s)
    terms = {r["store"]: r["short"].strip().rstrip(".") for r in csv.DictReader((b.ROOT / "research" / "store-terms.csv").open()) if r["short"].strip()}
    nots = lambda name: so._not(name, text(read(own[name])), terms) if name in own else ""   # what earns nothing there: until January 1, 2027 it stood only on the store's own page
    for slug, what in KINDS.items():
        lead = f"{'Shopping' if what.startswith('at ') else 'Buying'} {what} and new to Rakuten?"
        eg = EXAMPLE.get(slug, "")
        if two and slug not in OLD_WORDS:
            if eg in counts and _pct(stores[eg][3]):
                rate, e = b._pct(stores[eg][3]), html.escape(eg)
                up = "up to " if stores[eg][3].lower().startswith("up") else ""
                put(slug, "kind", box("sum", f"<strong>New to Rakuten? $100 of qualifying items at {e}, for example, brings back:</strong>" + so.LINE % (up + so._usd(50 + rate), "if you join through this link")
                                      + so.LINE % (up + so._usd(10 + rate), so.ALONE) + f"Rakuten pays a $50 bonus on top of {_low(stores[eg][3])} cash back there (read {day}); you need {s['spend']} of qualifying purchases within {s['window']}.{so.up(eg, nots(eg))} {OURS}",
                                      so.then("the store", s, MIND.get(slug, "") + nots(eg))))
            else:
                put(slug, "kind", box("sum", *so.any_store("New to Rakuten?", s, MIND.get(slug, ""))))
            continue
        put(slug, "kind", box("kind", f"<strong>{lead}</strong> " + offer % (" on top of the cash back", ", and one order at a store that pays can be enough"),
                              MIND.get(slug, "") + f"{end}, then open the store from Rakuten. {later}"))

    for name, slug in own.items():
        ans = re.search(r"count toward Rakuten's \$\d+ bonus\? (.{0,60})", text(read(slug)))
        n, rate = html.escape(name), (stores[name][3] or "").strip()
        if not ans or name in counts:
            continue
        if ans[1].startswith("No,"):   # "Not confirmed ..." is another answer
            same = sorted((o for o in EVERYDAY if o in counts and _pct(stores[o][3]) and not (o == "Target" and group.get(name) == "electronics")), key=lambda o: group.get(o) != group.get(name))[:3]   # the same group first, then the list's own order
            bf = f"For an order at {n} itself, BeFrugal showed {_low(stores[name][4])} on {bday}. " if _pct(stores[name][4]) else ""
            never = ans[1].startswith("No, not even")
            if _pct(stores[name][4]) and not re.search(r"\d", rate) and "befrugal" not in down and bf_same:   # the buyer of this store is paid at BeFrugal only: its button first (12-29, 3:40 PM; until then the box sent them to Rakuten)
                put(slug, "nopay", box("nopay", f"<strong>For an order at {n}, BeFrugal is the one that pays today: it showed {_low(stores[name][4])} on {bday}, Rakuten no cash back.</strong> New there? {BF} {OURS}",
                                       f"Join first, then open {n} from BeFrugal. An order elsewhere can still bring the {s['now']} Rakuten pays new members; its button is further down.", go="befrugal", button="Join BeFrugal"))
                continue
            put(slug, "nopay", box("nopay", f"<strong>{'An order at ' + n + ' does not count toward the bonus Rakuten pays new members' if never else 'Rakuten pays nothing at ' + n + ' today, so an order there does not bring its new-member bonus'}. Another order can.</strong> "
                                   + offer % (" once you qualify", " at stores that pay"),
                                   bf + (f"Paying on {day}, for example: " + ", ".join(f"{html.escape(o)} {_low(stores[o][3])}" for o in same) + ". " if same else "") + f"{end}. {later}"))
        elif ans[1].startswith("Not confirmed for a trip") and _pct(rate):
            put(slug, "trip", box("trip", f"<strong>Booking at {n} and new to Rakuten? Join before you book.</strong> The trip can earn {_low(rate)} cash back (read {day}). " + offer % (" once you qualify", ", so add one other order: whether a trip counts is not confirmed"),
                                  f"{end}, then open {n} from Rakuten. Cash back on a trip comes after you have traveled."))
    for slug in sorted(TRIPS):
        put(slug, "trip", box("trip", "<strong>Booking a trip and new to Rakuten? Join before you book.</strong> The trip can earn cash back. " + offer % (" once you qualify", ", so add one other order: whether a trip counts is not confirmed"),
                              f"{end}, then open the travel site from Rakuten. Cash back on a trip comes after you have traveled."))

    for f in sorted(b.OUT.glob("which-cash-back-site-pays-*-at-*/index.html")):
        page = f.read_text()
        h = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
        m = h and re.search(r"pays (?:the )?most at (.*?)(?: today)?\?", html.unescape(h[1]))
        if not m or m[1] not in stores or m[1] in LONGER:
            continue
        name, (rk, bf), n = m[1], [(v or "").strip() for v in stores[m[1]][3:5]], html.escape(m[1])
        if name in counts and _pct(rk) and (_pct(bf) or bf in ("", "None")):   # an amount in dollars at BeFrugal is no "nothing"
            of = x.bf_for(b, name, max(b.BF_SHOWN)) if two and _pct(bf) and not x.first_line(b, name, max(b.BF_SHOWN), _pct(rk)) else None   # the store's own new customers earn another rate: no sum then
            theirs = x.bf_cents(100, of, True) / 100 if of else 0   # a new member's first order there
            theirs += 10 if theirs >= 10 and bf_same else 0
            if two and f.parent.name not in OLD_WORDS and theirs < 50 + _pct(rk):
                up, r = "up to " if rk.lower().startswith("up") else "", _pct(rk)
                put(f.parent.name, "compare", box("sum", f"<strong>New to both sites? $100 of qualifying items at {n} brings back:</strong>".replace("both sites", "both sites" if theirs else "Rakuten")
                    + so.LINE % (up + so._usd(50 + r), "at Rakuten if you join through this link") + so.LINE % (up + so._usd(10 + r), so.ALONE)
                    + (so.LINE % (("up to " if of[1] else "") + so._usd(theirs), "at BeFrugal" + (", its $10 bonus included" if theirs >= 20 else "")) if theirs else "")
                    + f"Rakuten pays a $50 bonus on top of {_low(rk)} cash back (read {day}); you need {s['spend']} of qualifying purchases within {s['window']}.{so.up(name, nots(name))} {OURS}",
                    so.then(n, s, nots(name)) + (f" After that first order compare the rates: today BeFrugal shows {_low(bf)}, Rakuten {_low(rk)}. The BeFrugal button is below." if _pct(bf) > r else "")))
                continue
            if _pct(bf) > _pct(rk):
                lead = f"BeFrugal's rate at {n} is higher today ({_low(bf)} against {_low(rk)}). On a new member's first order Rakuten can still bring more."
                add = "Want the higher rate alone? BeFrugal's button is below. "
            else:
                lead, add = f"New to Rakuten? It pays {'the same everyday rate as BeFrugal' if _pct(bf) == _pct(rk) else "more than BeFrugal's everyday rate" if _pct(bf) else 'and BeFrugal does not'} at {n} today, and a bonus on top.", ""
            put(f.parent.name, "compare", box("compare", f"<strong>{lead}</strong> " + offer % (" on top of " + _low(rk) + " cash back", ", and one order can be enough"), f"{nots(name)} {add}{end}, then open {n} from Rakuten. {later}"))
        elif _pct(bf) > _pct(rk) and "befrugal" not in down and bf_same:
            put(f.parent.name, "compare", box("compare", f"<strong>BeFrugal has the higher rate at {n} today: {_low(bf)}, against {_low(rk) if _pct(rk) else 'no cash back'} at Rakuten.</strong> New there? {BF} {OURS}",
                                              f"Join first, then open {n} from BeFrugal.", go="befrugal", button="Join BeFrugal"))

    for slug, lead in ASKING.items():
        put(slug, "asking", box("asking", f"<strong>{lead}</strong> " + offer % (" once you qualify", ", and one order can be enough"), f"{end}. {later}"))

    for slug, lead in SISTER.items():
        look = f"<strong>On the page that opens, look for the {s['now']} before you type anything.</strong> If it shows less, go back. " if slug in LOOK_FOR else ""
        put(slug, "sister", box("sister", f"<strong>{lead}</strong> " + offer % (" once you qualify", ", and one order can be enough"), f"{look}{end}. {later}"))

    if datetime.date.today().isoformat() <= "2026-12-30":   # $75 again on December 31, then the box of OVER; still $400 after December 30 had ended in the East; the one day of that offer (owner 2026-12-29, 9:10 PM): it is paid into a Rakuten account, so somebody without one starts there
        put("rakuten-sofi-400-december-30-2026", "sofi", box("sofi", "<strong>No Rakuten account yet? That comes first.</strong> Rakuten credits its $400 there. Joining through this link has a bonus of its own: "
            f"{s['now']} after {s['spend']} of qualifying purchases within {s['window']}; whether a bank account counts as one is not confirmed. {OURS}", f"{end}. SoFi pays us nothing."))

    for slug, what in OVER.items():
        put(slug, "over", box("over", f"<strong>{what} is over. The bonus for new members is not.</strong> " + offer % (" on top of today's rates", ", and one order at a store that pays can be enough"),
                              f'{end}. {later} <a href="/rakuten-cash-back-rates-today-by-store/">Today\'s rates by store</a>'))
    for slug, lead in RATES.items():
        put(slug, "rates", box("rates", f"<strong>{lead}</strong> " + offer % (" on top of the cash back", ", and one order at a store that pays can be enough"), f"{end}, then open the store from Rakuten. {later}"))
    for slug, (lead, mind) in TERMS.items():
        put(slug, "terms", box("terms", f"<strong>{lead}</strong> " + offer % (" on top of the cash back", ", and one order can be enough"), mind.replace("{spend}", s["spend"]) + f"{end}. {later}"))

    m = re.search(r"at \d+ of the (\d+) stores this site reads on both; BeFrugal was higher at (\d+)", text(read("stores-where-rakuten-beats-befrugal-today")))
    if m and "befrugal" not in down and bf_same:
        for slug in MEMBERS:
            put(slug, "second", box("second", f"<strong>Have Rakuten already? Look at BeFrugal too: on {bday} it paid the higher rate at {m[2]} of {m[1]} stores.</strong> Joining is free. New there? {BF} {OURS}",
                                    'One order earns at one of the two, so compare before you buy: <a href="/rakuten-vs-befrugal-rates-today/">both rates by store</a>.', up=False, go="befrugal", button="Join BeFrugal"))

    if "befrugal" not in down and bf_same:
        for name, st in stores.items():
            slug = f"befrugal-{st[0]}-cash-back-today"
            if name in LONGER or group.get(name) == "travel" or _pct(st[4]) <= _pct(st[3]) or not (b.OUT / slug / "index.html").exists():
                continue
            n = html.escape(name)
            also = f' New to Rakuten too? On a first order its {s["now"]} for new members can bring more: <a href="/{own[name]}/">{n} on Rakuten</a>.' if name in counts else ""
            put(slug, "asked", box("asked", f"<strong>Buying at {n} and new to BeFrugal? Join before you order.</strong> Joining is free. {BF} {OURS}",
                                   f"Then open {n} from BeFrugal.{also}", up=False, go="befrugal", button="Join BeFrugal"))

    apple = _low((stores.get("Apple") or [""] * 5)[3])
    if _pct(apple) and "Accessories, Apple Refurbished products, AppleCare+ paid up front and Beats earn the rate" in text(read(own.get("Apple", "-"))):   # Rakuten's terms for Apple, as our Apple page says them
        for slug, lead in BESIDE.items():
            put(slug, "beside", box("beside", f"<strong>{lead}</strong> At Apple through Rakuten, accessories, Beats, AppleCare+ paid up front and Apple Refurbished products earn {apple} (read {day}). New to Rakuten? "
                                    + offer % (" on top of that", ""), f"Only worth it for things you would buy anyway. {end}, then open Apple from Rakuten. {later}"))

    for slug in HOLDERS:
        put(slug, "points", box("points", "<strong>Does your Amex card earn Membership Rewards points? Rakuten can pay your cash back in them.</strong> New to Rakuten? " + offer % (" once you qualify", ""),
                                f'Whether the bonus itself can come as points is not confirmed. {end}. <a href="/rakuten-how-to-switch-to-amex-points/">How to switch to points</a>', up=False), after="cta")

    if (b.OUT / "card-credits-checklist-2027" / "index.html").exists():
        for slug in sorted({r["our_page"].strip() for r in csv.DictReader((b.ROOT / "research" / "card-credits-2027.csv").open())} - {""}):
            put(slug, "checklist", CHECK, after="cta")

    stub = _low((stores.get("StubHub") or [""] * 5)[3])
    if _pct(stub):   # the Reserve's $150 for StubHub has to be spent in each half-year; Doctor of Credit (read 2026-12-29) describes the credit and a cash back site on one ticket
        put("chase-sapphire-reserve-stubhub-credit-how-it-works", "credits", box("credits", f"<strong>Buying a ticket to use the credit? It can earn cash back too.</strong> Rakuten showed {stub} at StubHub (read {day}). New to Rakuten? "
                                + offer % (" once you qualify", ""), f'The cash back comes after the event. For an event more than a few weeks away it is not confirmed that the ticket counts toward the bonus. {end}. <a href="/rakuten-stubhub-cash-back-how-it-works/">Rakuten and BeFrugal at StubHub</a>', up=False), after="cta")

    for slug in CREDITS:   # after the line to the checklist: put() leaves a page alone that has a box
        put(slug, "credits", box("credits", "<strong>You already have the Platinum? Rakuten can pay your cash back in the same Membership Rewards points.</strong> New to Rakuten? " + offer % (" once you qualify", ""),
                                 f'Whether the bonus itself can come as points is not confirmed. {end}. <a href="/rakuten-how-to-switch-to-amex-points/">How to switch to points</a>', up=False), after="cta")
    return ", ".join(f"{k} {len(v)}" for k, v in done.items())


BF = "It pays a $10 sign-up bonus once you have earned $10 in cash back."   # the refer-a-friend page's words; terms_said() leaves BeFrugal's box out when they change


def terms_said(rows):
    """True while BeFrugal's newest reading in program-offers.csv says what BF says."""
    r = [r for r in rows if r["program"] == "BeFrugal"]
    return bool(r) and r[-1]["bonus_as_stated"] == "$10" and "earn $10 in Cash Back" in r[-1]["condition_as_stated"]
