#!/usr/bin/env python3
"""Reads today's headline rewards rate for each store from Capital One Shopping's own public store pages
(capitaloneshopping.com/s/<store's domain>/coupon) and keeps a daily history in
research/capital-one-shopping-rates.csv (date, store, rate), next to Rakuten's in research/rakuten-rates.csv and
BeFrugal's in research/befrugal-rates.csv. Run once a day, after rates.py and before build.py. It writes no page.

Capital One Shopping's robots.txt allows /s/<domain>/coupon pages for every agent (read 2026-12-02). It disallows
/s/*/coupon/code*, ?force_link=true, /api* and /sign-in*, and nothing here asks for those. One request at a time, at
least 2 seconds apart, no sign-in.

The rate is the figure in the page's rewards offer, the sentence "Get 5% back on purchases when you shop on Nike."
When the sentence says "Get up to 2% back", "Up to 2%" is recorded; a dollar figure ("Get up to $2.50 back") is recorded
as it stands. Tiles worded any other way (a deal such as "2% Back in Rewards ... for Plus and Total Members") are not
the general offer and are ignored. The same sentence is carried once more in the page's own data (its "rewardTitle"),
and a page whose two copies disagree is left unread.

"None" is recorded only when all of these hold: the page has no rewards offer sentence and no "Rewards Offers" heading,
its title starts with the store's name, and its own data gives the reward as "Get $0 back on purchases when you shop on
<the store>." That pattern was confirmed by reading the pages of Costco and Nordstrom on 2026-12-02. A page that shows
no offer and does not say that is left unread. (oldnavy.com is such a page: its data names "oldnavy.com", not Old Navy,
and Old Navy's offer is on the page for oldnavy.gap.com.)

The stores are the ones in rates.STORES with a hand-written page on this site, plus the 40 highest by Rakuten's rate on
2026-12-02, wherever Capital One Shopping's page for the store's own domain named that store that day. Every reading
checks again that the name in "when you shop on <Name>" (or, with no rewards sentence, the name the title starts with)
is the store's name once case, punctuation, "&" and "and", and spaces are set aside; a page naming anything else is not
recorded. Where Capital One Shopping uses the store's fuller trade name, COS_NAME gives it. AT&T is left out: the page
for att.com names "AT&T Internet", one product line."""
import csv
import datetime
import html
import re
import time
import urllib.request
from pathlib import Path

from rates import UA

ROOT = Path(__file__).parent
HIST = ROOT / "research" / "capital-one-shopping-rates.csv"
GAP = 2.2  # seconds between requests
# The general rewards offer, as the page words it: an optional "up to", a percentage or a dollar figure, the store's name.
OFFER = re.compile(r"Get (up to )?(\d[\d.]*%|\$\d[\d.,]*) back on purchases when you shop on (.+)\.", re.I)

# (store name as in rates.STORES, the store's domain as Capital One Shopping files it)
STORES = [
    ("Adidas", "adidas.com"), ("Apple", "apple.com"), ("Best Buy", "bestbuy.com"), ("Chewy", "chewy.com"),
    ("Dick's Sporting Goods", "dickssportinggoods.com"), ("eBay", "ebay.com"), ("Home Depot", "homedepot.com"),
    ("Kohl's", "kohls.com"), ("Lowe's", "lowes.com"), ("Macy's", "macys.com"), ("Nike", "nike.com"),
    ("Nordstrom", "nordstrom.com"), ("Old Navy", "oldnavy.gap.com"), ("Samsung", "samsung.com"), ("Sephora", "sephora.com"),
    ("Target", "target.com"), ("Ulta", "ulta.com"), ("Walmart", "walmart.com"), ("Wayfair", "wayfair.com"), ("Gap", "gap.com"),
    ("Lululemon", "lululemon.com"), ("Etsy", "etsy.com"), ("Temu", "temu.com"), ("Shein", "shein.com"), ("Petco", "petco.com"),
    ("PetSmart", "petsmart.com"), ("Staples", "staples.com"), ("Priceline", "priceline.com"), ("Hotels.com", "hotels.com"),
    ("Vrbo", "vrbo.com"), ("Viator", "viator.com"), ("CVS", "cvs.com"), ("Walgreens", "walgreens.com"),
    ("JCPenney", "jcpenney.com"), ("Bloomingdale's", "bloomingdales.com"), ("Saks Fifth Avenue", "saksfifthavenue.com"),
    ("Neiman Marcus", "neimanmarcus.com"), ("Dyson", "dyson.com"), ("Crocs", "crocs.com"), ("Under Armour", "underarmour.com"),
    ("The North Face", "thenorthface.com"), ("Columbia", "columbia.com"), ("Academy Sports", "academy.com"),
    ("StubHub", "stubhub.com"), ("Sam's Club", "samsclub.com"), ("Costco", "costco.com"), ("Instacart", "instacart.com"),
    ("DoorDash", "doordash.com"), ("Uber", "uber.com"), ("Banana Republic", "bananarepublic.gap.com"), ("J.Crew", "jcrew.com"),
    ("Anthropologie", "anthropologie.com"), ("Bath & Body Works", "bathandbodyworks.com"),
    ("Victoria's Secret", "victoriassecret.com"), ("Williams Sonoma", "williams-sonoma.com"), ("Pottery Barn", "potterybarn.com"),
    ("Ace Hardware", "acehardware.com"), ("Office Depot", "officedepot.com"), ("GameStop", "gamestop.com"),
    ("Newegg", "newegg.com"), ("Zappos", "zappos.com"), ("DSW", "dsw.com"), ("Foot Locker", "footlocker.com"),
    ("New Balance", "newbalance.com"), ("Skechers", "skechers.com"), ("Carter's", "carters.com"), ("H&M", "hm.com"),
    ("Levi's", "levi.com"), ("Ray-Ban", "ray-ban.com"), ("Sonos", "sonos.com"), ("Bose", "bose.com"),
    ("Tractor Supply", "tractorsupply.com"), ("Michaels", "michaels.com"), ("Hilton", "hilton.com"), ("Marriott", "marriott.com"),
    ("IHG", "ihg.com"), ("Hertz", "hertz.com"), ("Avis", "avis.com"), ("TurboTax", "turbotax.intuit.com"),
    ("Verizon", "verizonwireless.com"), ("Kate Spade", "katespade.com"),
    # the rest of the 40 highest by Rakuten's rate on 2026-12-02
    ("NordVPN", "nordvpn.com"), ("McAfee", "mcafee.com"), ("Teleflora", "teleflora.com"), ("Stuart Weitzman", "stuartweitzman.com"),
    ("Norton", "norton.com"), ("Blue Apron", "blueapron.com"), ("AliExpress", "aliexpress.us"), ("ProFlowers", "proflowers.com"),
    ("FTD", "ftd.com"), ("e.l.f. Cosmetics", "elfcosmetics.com"), ("Michael Kors", "michaelkors.com"), ("LG", "lg.com"),
    ("Golf Galaxy", "golfgalaxy.com"), ("Godiva", "godiva.com"), ("Brilliant Earth", "brilliantearth.com"),
    ("Bobbi Brown", "bobbibrowncosmetics.com"), ("Origins", "origins.com"), ("MAC Cosmetics", "maccosmetics.com"),
    ("LensCrafters", "lenscrafters.com"), ("Finish Line", "finishline.com"), ("Clinique", "clinique.com"),
    ("Steve Madden", "stevemadden.com"), ("Hey Dude", "heydude.com"), ("Dermstore", "dermstore.com"),
    ("1-800-PetMeds", "1800petmeds.com"), ("Udemy", "udemy.com"),
]

# The store's name as Capital One Shopping gives it, where that is the same store under a fuller or shorter trade name.
COS_NAME = {
    "Home Depot": "The Home Depot", "Ulta": "Ulta Beauty", "Academy Sports": "Academy Sports + Outdoors",
    "Viator": "Viator, a Tripadvisor company", "LG": "LG Electronics", "FTD": "FTD Flowers",
    "Bobbi Brown": "Bobbi Brown Cosmetics", "Norton": "Norton US", "1-800-PetMeds": "PetMeds",
}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("&", "and"))


def _text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def extract(page):
    """(page title, [the text of each offer tile's first line], the reward sentence in the page's own data or "",
    whether the page has a "Rewards Offers" heading) from one store page's HTML; None when it has no title."""
    m = re.search(r"<title[^>]*>([^<]*)</title>", page)
    if not m:
        return None
    title = _text(m.group(1))
    tiles = [_text(t) for t in re.findall(r'data-testid="coupon-content-title"[^>]*>(.*?)</p>', page, re.S)]
    d = re.search(r'rewardTitle\\",\\"(.*?)\\"', page)
    data = ""
    if d:
        data = re.sub(r"\\u([0-9a-fA-F]{4})", lambda u: chr(int(u.group(1), 16)), d.group(1)).replace("\\'", "'")
        data = _text(data)
    heading = bool(re.search(r"<h2[^>]*>\s*Rewards Offers\s*</h2>", page))
    return title, tiles, data, heading


def fetch(domain):
    """extract() of one Capital One Shopping store page, or None if it could not be read."""
    try:
        req = urllib.request.Request(f"https://capitaloneshopping.com/s/{domain}/coupon", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=40) as r:
            page = r.read(3_000_000).decode("utf-8", "ignore")
    except Exception:
        return None
    return extract(page)


def _zero(figure):
    return not re.search(r"[1-9]", figure)


def parse(name, title, tiles, data="", heading=False):
    """The rate a page states for the store, or None when the page does not name the store or cannot be understood.
    "5%", "Up to 2%", "$2.50" or "Up to $2.50" from the rewards offer sentence; "None" only when the page has no
    rewards offer, its title starts with the store's name and its own data gives the reward as $0 at that store."""
    want = norm(COS_NAME.get(name, name))
    shown = [m for t in tiles if (m := OFFER.fullmatch(t))]
    d = OFFER.fullmatch(data)
    if shown:
        m = shown[0]
        same = lambda x: (bool(x.group(1)), x.group(2), norm(x.group(3))) == (bool(m.group(1)), m.group(2), norm(m.group(3)))
        if norm(m.group(3)) != want or _zero(m.group(2)) or not all(same(x) for x in shown) or (d and not same(d)):
            return None
        return ("Up to " if m.group(1) else "") + m.group(2)
    lead = re.match(r"(.+?) (?:Promo Codes|Coupon Codes|Coupons) ", title)
    if heading or not lead or norm(lead.group(1)) != want:
        return None
    return "None" if d and _zero(d.group(2)) and norm(d.group(3)) == want else None


def read_all():
    """[(store, rate)] for every mapped store that could be read, one request at a time, each store tried twice."""
    got, missed = {}, []
    for name, domain in STORES:
        res = fetch(domain)
        rate = parse(name, *res) if res else None
        if rate:
            got[name] = rate
        else:
            missed.append((name, domain))
        time.sleep(GAP)
    # One second try for any store that did not answer, so a busy moment does not leave a gap in the history.
    for name, domain in missed:
        res = fetch(domain)
        rate = parse(name, *res) if res else None
        if rate:
            got[name] = rate
        time.sleep(GAP)
    return [(name, got[name]) for name, _ in STORES if name in got]


def write_day(rows, today=None):
    """Replaces today's lines in the history with rows; refuses a day with under 80% of the mapped stores."""
    today = today or datetime.date.today().isoformat()
    if len(rows) < 0.8 * len(STORES):
        raise SystemExit(f"only {len(rows)} of {len(STORES)} Capital One Shopping store pages read; history left as it was")
    hist = [h for h in csv.DictReader(HIST.open())] if HIST.exists() else []
    hist = [h for h in hist if h["date"] != today]
    hist += [{"date": today, "store": name, "rate": rate} for name, rate in rows]
    HIST.parent.mkdir(exist_ok=True)
    with HIST.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "store", "rate"])
        w.writeheader()
        w.writerows(hist)


def main():
    rows = read_all()
    write_day(rows)
    none = sum(1 for _, r in rows if r == "None")
    print(f"{len(rows)} of {len(STORES)} Capital One Shopping store pages read; {none} with no rewards offer")
    for name, rate in rows:
        print(f"  {name}: {rate}")


if __name__ == "__main__":
    main()
