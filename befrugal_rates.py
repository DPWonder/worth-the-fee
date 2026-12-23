#!/usr/bin/env python3
"""Reads today's headline cash back rate for each store from BeFrugal's own public store pages and keeps a daily
history in research/befrugal-rates.csv (date, store, rate), next to Rakuten's in research/rakuten-rates.csv.
Run once a day, after rates.py and before build.py. It writes no page.

The stores are the ones in rates.STORES that BeFrugal lists under the same name. Each entry below was found in
BeFrugal's own A to Z store directory (befrugal.com/coupons/stores/<letter>/) on 2026-12-01, and every reading
checks again that the page title starts with that store's name; a page whose title names anything else is not
recorded. Stores BeFrugal does not list, or lists only as a different shop (an outlet, a Canadian site, one
product line), are left out.

BeFrugal's robots.txt allows /store/ pages (read 2026-12-01). One request at a time, at least a second apart.

The rate is the figure in the page title ("Walmart 18.0% Cash Back + 64 Coupons ..."). The title leaves out the
words "up to" even when the page's own rate box says "up to 18%", so the rate box is read too and "Up to" is
recorded whenever the page says it. "None" is recorded only when the page says "Cash Back is currently not available
for" the store; a page that gives no figure and does not say that is left unread."""
import csv
import datetime
import html
import re
import time
import urllib.request
from pathlib import Path

import befrugal_terms
import tiers
from rates import UA

ROOT = Path(__file__).parent
HIST = ROOT / "research" / "befrugal-rates.csv"
LOOK = ROOT / "research" / "befrugal-second-look.txt"   # the day and hour of a reading that was not believed, see main()
GAP = 1.1  # seconds between requests
NO_CASH_BACK = "Cash Back is currently not available for"  # the sentence BeFrugal shows on a store it pays nothing at

# (store name as in rates.STORES, BeFrugal store address, the store's name as BeFrugal's title gives it)
STORES = [
    ("Adidas", "adidas", "adidas"), ("Apple", "applestore", "Apple Store"), ("Best Buy", "bestbuy", "Best Buy"), ("Chewy", "chewy", "Chewy"),
    ("Dick's Sporting Goods", "dicks", "Dick's Sporting Goods"), ("eBay", "ebay", "ebay"), ("Home Depot", "homedepot", "Home Depot"),
    ("Kohl's", "kohls", "Kohl's"), ("Lowe's", "lowes", "Lowe's"), ("Macy's", "macys", "Macy's"), ("Nike", "nike", "Nike"),
    ("Nordstrom", "nordstrom", "Nordstrom"), ("Old Navy", "oldnavy", "Old Navy"), ("Samsung", "samsung", "Samsung"),
    ("Sephora", "sephora", "Sephora"), ("Target", "target", "Target"), ("Ulta", "ulta", "Ulta Beauty"), ("Walmart", "walmart", "Walmart"),
    ("Wayfair", "wayfair", "Wayfair"), ("Expedia", "expedia", "Expedia"), ("Booking.com", "booking", "Booking.com"), ("HP", "hp", "HP"),
    ("Lenovo", "lenovo", "Lenovo"), ("Gap", "gap", "Gap"), ("Lululemon", "lululemonathletica", "Lululemon"), ("Etsy", "etsy", "Etsy"),
    ("Temu", "temu", "Temu"), ("Shein", "shein", "SHEIN"), ("Petco", "petco", "PETCO"), ("PetSmart", "petsmart", "PetSmart"),
    ("Staples", "staples", "Staples"), ("Priceline", "priceline", "Priceline"), ("Hotels.com", "hotels", "Hotels.com"), ("Vrbo", "vrbo", "Vrbo"),
    ("Viator", "viator", "Viator"), ("CVS", "cvs", "CVS"), ("Walgreens", "walgreens", "Walgreens"), ("JCPenney", "jcpenney", "JCPenney"),
    ("Bloomingdale's", "bloomingdales", "Bloomingdale's"), ("Saks Fifth Avenue", "saks", "Saks Fifth Avenue"),
    ("Neiman Marcus", "neimanmarcus", "Neiman Marcus"), ("Dyson", "dyson", "Dyson"), ("Crocs", "crocs", "Crocs"),
    ("Under Armour", "underarmour", "Under Armour"), ("The North Face", "northface", "The North Face"),
    ("Columbia", "columbia", "Columbia Sportswear"), ("Academy Sports", "academysports", "Academy Sports + Outdoors"),
    ("StubHub", "stubhub", "StubHub US"), ("Sam's Club", "samsclub", "Sam's Club"), ("Costco", "costcowholesale", "Costco Wholesale"),
    ("Instacart", "instacart", "Instacart"), ("DoorDash", "doordashcustomer", "DoorDash Customer"),
    ("Uber", "uber", "Uber"), ("Banana Republic", "bananarepublic", "Banana Republic"), ("J.Crew", "jcrew", "J.Crew"),
    ("Anthropologie", "anthropologie", "Anthropologie"), ("Bath & Body Works", "bathandbodyworks", "Bath & Body Works"),
    ("Victoria's Secret", "victoriassecret", "Victoria's Secret"), ("Williams Sonoma", "williamssonoma", "Williams-Sonoma"),
    ("Pottery Barn", "potterybarn", "Pottery Barn"), ("Ace Hardware", "acehardware", "Ace Hardware"),
    ("Office Depot", "officedepot", "Office Depot and OfficeMax"), ("GameStop", "gamestop", "GameStop"), ("Newegg", "newegg", "Newegg"),
    ("Zappos", "zappos", "Zappos"), ("DSW", "dswshoes", "DSW"), ("Foot Locker", "footlocker", "Foot Locker"),
    ("New Balance", "newbalance", "New Balance"), ("Skechers", "skechers", "Skechers"), ("Carter's", "carters", "Carter's"), ("H&M", "handm", "H&M"),
    ("Levi's", "levi", "Levi's"), ("Ray-Ban", "rayban", "Ray-Ban"), ("Sonos", "sonos", "Sonos"), ("Bose", "bose", "Bose"),
    ("Tractor Supply", "tractorsupply", "Tractor Supply Company"), ("Michaels", "michaels", "Michaels"), ("Marriott", "marriott", "Marriott"),
    ("IHG", "ihghotelsandresorts", "IHG Hotels & Resorts"), ("Hertz", "hertz", "Hertz"), ("Avis", "avis", "Avis"),
    ("TurboTax", "turbotax", "TurboTax"), ("Verizon", "verizonwireless", "Verizon"), ("Hollister", "hollister", "Hollister"),
    ("Madewell", "madewell", "Madewell"), ("Coach", "coach", "Coach"), ("Kate Spade", "katespade", "kate spade"),
    ("Michael Kors", "michaelkors", "Michael Kors"), ("Tory Burch", "toryburch", "Tory Burch"), ("Calvin Klein", "calvinklein", "Calvin Klein"),
    ("Puma", "puma", "PUMA"), ("Reebok", "reebok", "Reebok"), ("Vans", "vans", "Vans"), ("Converse", "converse", "Converse"),
    ("UGG", "uggaustralia", "UGG"), ("Timberland", "timberland", "Timberland"), ("REI", "rei", "REI"), ("Backcountry", "backcountry", "Backcountry"),
    ("Fanatics", "fanatics", "Fanatics"), ("Finish Line", "finishline", "Finish Line"), ("JD Sports", "jdsports", "JD Sports"),
    ("Champs Sports", "champs", "Champs Sports"), ("Nordstrom Rack", "nordstromrack", "Nordstrom Rack"),
    ("Saks Off 5th", "saksoff5th", "Saks Off 5TH"), ("Athleta", "athleta", "Athleta"), ("Express", "express", "Express"), ("Loft", "loft", "LOFT"),
    ("Ann Taylor", "anntaylor", "Ann Taylor"), ("Torrid", "torrid", "Torrid"), ("Lane Bryant", "lanebryant", "Lane Bryant"), ("ASOS", "asos", "ASOS"),
    ("Lands' End", "landsend", "Lands' End"), ("L.L.Bean", "llbean", "L.L. Bean"), ("Eddie Bauer", "eddiebauer", "Eddie Bauer"),
    ("Belk", "belk", "Belk"), ("Dillard's", "dillards", "Dillard's"), ("QVC", "qvc", "QVC"), ("HSN", "hsn", "HSN"),
    ("Crate & Barrel", "crateandbarrel", "Crate & Barrel"), ("Ashley", "ashleyfurniture", "Ashley HomeStore"),
    ("World Market", "worldmarket", "Cost Plus World Market"), ("Logitech", "logitech", "Logitech"), ("Garmin", "garmin", "Garmin"),
    ("Clinique", "clinique", "Clinique"), ("Estee Lauder", "esteelauder", "Estee Lauder"), ("MAC Cosmetics", "maccosmetics", "MAC Cosmetics"),
    ("Kiehl's", "kiehls", "Kiehl's"), ("Dermstore", "dermstore", "Dermstore"), ("Bluemercury", "bluemercury", "Bluemercury"),
    ("Tarte", "tartecosmetics", "tarte cosmetics"), ("iHerb", "iherb", "iHerb"), ("GNC", "gnc", "GNC"),
    ("The Vitamin Shoppe", "thevitaminshoppe", "The Vitamin Shoppe"), ("Shutterfly", "shutterfly", "Shutterfly"),
    ("Vistaprint", "vistaprint", "VistaPrint"), ("1-800-Flowers", "1800flowers", "1-800-FLOWERS"), ("LEGO", "lego", "Lego"),
    ("Disney Store", "disneystore", "Disney Store"), ("Hanna Andersson", "hannaandersson", "Hanna Andersson"), ("Journeys", "journeys", "Journeys"),
    ("Famous Footwear", "famousfootwear", "Famous Footwear"), ("Cole Haan", "colehaan", "Cole Haan"), ("Steve Madden", "stevemadden", "Steve Madden"),
    ("Sunglass Hut", "sunglasseshut", "Sunglass Hut"), ("LensCrafters", "lenscrafters", "LensCrafters"),
    ("1-800 Contacts", "1800contacts", "1-800 CONTACTS"), ("Advance Auto Parts", "advanceautoparts", "Advance Auto Parts"),
    ("AutoZone", "autozone", "AutoZone"), ("Cabela's", "cabelas", "Cabela's"), ("Travelocity", "travelocity", "Travelocity"),
    ("Orbitz", "orbitz", "Orbitz"), ("Hotwire", "hotwire", "Hotwire"), ("Tripadvisor", "tripadvisor", "Tripadvisor"),
    ("Budget", "budget", "Budget Rent-A-Car"), ("Wyndham", "wyndhamhotelgroup", "Wyndham Hotel Group"),
    ("Best Western", "bestwestern", "Best Western"), ("Groupon", "groupon", "Groupon"), ("Ticketmaster", "ticketmaster", "TicketMaster"),
    ("Vivid Seats", "vividseats", "Vivid Seats"), ("Acer", "acer", "Acer"), ("Overstock", "overstock", "Overstock"),
    ("Bed Bath & Beyond", "bedbathandbeyond", "Bed Bath & Beyond"), ("Zales", "zales", "Zales"),
    ("Brooks Brothers", "brooksbrothers", "Brooks Brothers"), ("Men's Wearhouse", "menswearhouse", "Men's Wearhouse"), ("Oakley", "oakley", "Oakley"),
    ("Hoka", "hokaoneone", "HOKA"), ("Abercrombie & Fitch", "abercrombieandfitch", "Abercrombie & Fitch"),
    ("American Eagle", "americaneagle", "American Eagle Outfitters"), ("Aerie", "aerie", "Aerie by American Eagle"), ("Uniqlo", "uniqlo", "Uniqlo"),
    ("J.Crew Factory", "jcrewfactory", "J.Crew Factory"), ("Gap Factory", "gapfactory", "Gap Factory"), ("Chico's", "chicos", "Chico's"),
    ("White House Black Market", "whitehouseblackmarket", "White House Black Market"), ("Soma", "soma", "Soma Intimates"),
    ("Talbots", "talbots", "Talbots"), ("J.Jill", "jjill", "J.Jill"), ("Tommy Hilfiger", "tommyhilfiger", "Tommy Hilfiger"),
    ("Tommy Bahama", "tommybahamaretail", "Tommy Bahama"), ("Guess", "guess", "Guess"), ("Lucky Brand", "luckybrand", "Lucky Brand"),
    ("PacSun", "pacsun", "PacSun"), ("Zumiez", "zumiez", "Zumiez"), ("Revolve", "revolve", "Revolve"), ("Shopbop", "shopbop", "ShopBop"),
    ("Farfetch", "farfetch", "Farfetch"), ("Vineyard Vines", "vineyardvines", "Vineyard Vines"), ("Bonobos", "bonobos", "Bonobos"),
    ("Carhartt", "carhartt", "Carhartt"), ("Dickies", "dickies", "Dickies"), ("Wrangler", "wrangler", "Wrangler"),
    ("Alo Yoga", "aloyoga", "Alo Yoga"), ("Maurices", "maurices", "Maurices"), ("Jos. A. Bank", "josabank", "Jos. A. Bank"),
    ("Tillys", "tillys", "Tillys"), ("Bombas", "bombas", "Bombas"), ("Clarks", "clarks", "Clarks"), ("Merrell", "merrell", "Merrell"),
    ("Sperry", "sperry", "Sperry"), ("Saucony", "saucony", "Saucony"), ("Brooks Running", "brooksrunning", "Brooks Running"),
    ("Asics", "asics", "ASICS"), ("Sam Edelman", "samedelman", "Sam Edelman"), ("Aldo", "aldoshoes", "Aldo"), ("Rothy's", "rothys", "Rothy's"),
    ("Hey Dude", "heydudeshoesusa", "Hey Dude Shoes"), ("Lancome", "lancome", "Lancome"), ("NARS", "narscosmetics", "Nars Cosmetics"),
    ("Bobbi Brown", "bobbibrowncosmetics", "Bobbi Brown Cosmetics"), ("Origins", "origins", "Origins"),
    ("Benefit Cosmetics", "benefitcosmetics", "Benefit Cosmetics"), ("Fenty Beauty", "fentybeauty", "Fenty Beauty"),
    ("Charlotte Tilbury", "charlottetilbury", "Charlotte Tilbury"), ("Sally Beauty", "sallybeauty", "Sally Beauty"),
    ("e.l.f. Cosmetics", "elf", "e.l.f. Cosmetics"), ("L'Occitane", "loccitane", "L'Occitane"), ("The Body Shop", "bodyshop", "The Body Shop"),
    ("IT Cosmetics", "itcosmetics", "IT Cosmetics"), ("Yankee Candle", "yankeecandle", "Yankee Candle"),
    ("NYX Cosmetics", "nyxcosmetics", "NYX Professional Makeup"), ("Adorama", "adorama", "Adorama"), ("JBL", "jblbyharman", "JBL"),
    ("Sony", "sony", "Sony"), ("LG", "lgelectronics", "LG Electronics"), ("Canon", "canon", "Canon"), ("OtterBox", "otterbox", "OtterBox"),
    ("T-Mobile", "tmobile", "T-Mobile"), ("Mint Mobile", "mintmobile", "Mint Mobile"), ("Visible", "visible", "Visible"),
    ("NordVPN", "nordvpn", "NordVPN"), ("Norton", "norton", "Norton"), ("McAfee", "mcafee", "McAfee"), ("H&R Block", "hrblock", "H&R Block"),
    ("Adobe", "adobe", "Adobe"), ("Disney+", "disneyplus", "Disney+"), ("Paramount+", "paramountplus", "Paramount+"),
    ("West Elm", "westelm", "West Elm"), ("CB2", "cb2", "CB2"), ("Kirkland's", "kirklandshome", "Kirkland's Home"),
    ("Sur La Table", "surlatable", "Sur La Table"), ("The Container Store", "containerstore", "The Container Store"),
    ("La-Z-Boy", "lazboy", "La-Z-Boy"), ("At Home", "athome", "At Home"), ("Harbor Freight", "harborfreighttools", "Harbor Freight Tools"),
    ("iRobot", "irobot", "iRobot"), ("SharkNinja", "sharkninja", "Shark | Ninja"), ("KitchenAid", "shopkitchenaid", "KitchenAid"),
    ("Vitamix", "vitamix", "Vitamix"), ("Keurig", "keurig", "Keurig"), ("Casper", "casper", "Casper"), ("Purple", "purple", "Purple"),
    ("Tempur-Pedic", "tempurpedic", "Tempur-Pedic"), ("Saatva", "saatva", "Saatva"), ("Nectar", "nectarsleepmattresses", "Nectar Sleep Mattresses"),
    ("Mattress Firm", "mattressfirm", "MattressFirm"), ("1-800-PetMeds", "1800petmeds", "PetMeds"), ("Quill", "quill", "Quill"),
    ("Snapfish", "snapfish", "SnapFish"), ("Zazzle", "zazzle", "Zazzle"), ("Minted", "minted", "Minted"), ("Mixbook", "mixbook", "Mixbook"),
    ("Shipt", "shipt", "Shipt"), ("Thrive Market", "thrivemarket", "Thrive Market"), ("HelloFresh", "hellofresh", "HelloFresh"),
    ("Blue Apron", "blueapron", "Blue Apron"), ("Grubhub", "grubhub", "GrubHub"), ("Omaha Steaks", "omahasteaks", "Omaha Steaks"),
    ("Harry & David", "harryanddavid", "Harry & David"), ("Edible Arrangements", "ediblearrangements", "Edible Arrangements"),
    ("Shari's Berries", "sharisberries", "Shari's Berries"), ("Godiva", "godiva", "Godiva"), ("Agoda", "agoda", "Agoda"),
    ("Trip.com", "tripcom", "Trip.com"), ("CheapOair", "cheapoair", "CheapOAir"), ("Enterprise", "enterprise", "Enterprise Rent-A-Car"),
    ("National Car Rental", "nationalcarrental", "National Car Rental"), ("Alamo", "alamorental", "Alamo Car Rental"),
    ("Sixt", "sixt.com", "Sixt.com"), ("Southwest Airlines", "southwestair", "Southwest Airlines"),
    ("JetBlue Vacations", "jetbluegetaways", "JetBlue Vacations"), ("GetYourGuide", "getyourguideus", "GetYourGuide US"),
    ("Samsonite", "samsonite", "Samsonite"), ("Tumi", "tumi", "Tumi"), ("SeaWorld", "seaworld", "Sea World Parks"), ("Airbnb", "airbnb", "Airbnb"),
    ("FTD", "ftd", "FTD Flowers"), ("ProFlowers", "proflowers", "ProFlowers"), ("Teleflora", "teleflora", "Teleflora Flowers"),
    ("The Bouqs", "thebouqs", "The Bouqs"), ("Warby Parker", "warbyparker", "Warby Parker"), ("GlassesUSA", "glassesusa", "Glasses USA"),
    ("EyeBuyDirect", "eyebuydirect", "EyeBuyDirect"), ("Kay Jewelers", "kayjewelers", "Kay Jewelers"),
    ("Jared", "jaredjewelers", "Jared the Galleria of Jewelry"), ("Blue Nile", "bluenile", "Blue Nile"), ("Pandora", "pandora", "PANDORA Jewelry"),
    ("Swarovski", "swarovski", "Swarovski"), ("Kendra Scott", "kendrascott", "Kendra Scott"),
    ("The Children's Place", "thechildrensplace", "The Children's Place"), ("Janie and Jack", "janieandjack", "Janie and Jack"),
    ("Build-A-Bear", "buildabear", "Build A Bear"), ("Callaway Golf", "callawaygolf", "Callaway Golf"), ("Golf Galaxy", "golfgalaxy", "Golf Galaxy"),
    ("PGA Tour Superstore", "pgatoursuperstore", "PGA Tour Superstore"), ("Sierra", "sierratradingpost", "Sierra"),
    ("Hydro Flask", "hydroflask", "HydroFlask"), ("Stanley", "stanley", "Stanley 1913"), ("NFL Shop", "nflshop", "NFL Shop"),
    ("NBA Store", "nbastore", "NBA Store"), ("Lids", "lids", "Lids"), ("Books-A-Million", "booksamillion", "Booksamillion"),
    ("ThriftBooks", "thriftbooks", "ThriftBooks"), ("Udemy", "udemy", "uDemy"), ("Rosetta Stone", "rosettastone", "Rosetta Stone"),
    ("Spirit Halloween", "spirithalloween", "Spirit Halloween"), ("Oriental Trading", "orientaltrading", "Oriental Trading Company"),
    ("Hobby Lobby", "hobbylobby", "Hobby Lobby"), ("Cricut", "cricut", "Cricut"), ("Hallmark", "hallmark", "Hallmark"),
    ("Sweetwater", "sweetwater", "Sweetwater"), ("Tire Rack", "tirerack", "The Tire Rack"), ("AliExpress", "aliexpress", "AliExpress"),
    ("Stitch Fix", "stitchfix", "Stitch Fix"), ("Harry's", "harrys", "Harry's"),
]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("&", "and"))


def fetch(slug):
    """(page title, text of the page's rate box or "", whether the page says cash back is not available) for one
    BeFrugal store page, or None if it could not be read."""
    try:
        req = urllib.request.Request(f"https://www.befrugal.com/store/{slug}/", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=40) as r:
            page = r.read(3_000_000).decode("utf-8", "ignore")
    except Exception:
        return None
    name = next((s[0] for s in STORES if s[1] == slug), slug)
    tiers.see("befrugal", name, page)   # its "Cash Back Categories" (owner 2026-12-22)
    befrugal_terms.see(name, page, lambda url: tiers._get(url, UA))   # what every order earns, behind the rate of a new member's first one (owner 2026-12-23)
    m = re.search(r"<title>([^<]*)</title>", page)
    if not m:
        return None
    title = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip()
    b = re.search(r'class="[^"]*\bpCashback\b[^"]*">(.*?)</div>', page, re.S)
    box = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b.group(1)))).strip() if b else ""
    return title, box, NO_CASH_BACK in re.sub(r"\s+", " ", page)


def parse(bf_name, title, box, no_cash_back=False):
    """The rate a page states, or None when the title does not name the store or cannot be understood.
    "18.0%" or "$5.00" as the title gives it, with "Up to" in front when the page's rate box says so; "None" only when
    the title names the store, gives no figure, and the page itself says cash back is not available there."""
    words = title.split(" ")
    rest = next((" ".join(words[i:]) for i in range(1, len(words) + 1) if norm(" ".join(words[:i])) == norm(bf_name)), None)
    if rest is None:
        return None
    m = re.match(r"((?:Up to )?(?:[\d.]+%|\$[\d.,]+)) Cash Back\b", rest, re.I)
    if not m:
        return "None" if no_cash_back else None
    rate = m.group(1)
    rate = "Up to " + rate[6:] if rate.lower().startswith("up to ") else rate
    if not rate.startswith("Up to ") and re.match(r"up to\b", box, re.I):
        # only when the box carries the same figure as the title, so the two cannot be about different offers
        if re.sub(r"\.0+(?=%|$)", "", rate) in re.sub(r"\.0+(?=%|$)", "", box).replace(" ", ""):
            rate = "Up to " + rate
    return rate


def read_all():
    """[(store, rate)] for every mapped store that could be read, one request at a time, each store tried twice."""
    got, missed = {}, []
    for name, slug, bf in STORES:
        res = fetch(slug)
        rate = parse(bf, *res) if res else None
        if rate:
            got[name] = rate
        else:
            missed.append((name, slug, bf))
        time.sleep(GAP)
    # One second try for any store that did not answer, so a busy moment does not leave a gap in the history.
    for name, slug, bf in missed:
        res = fetch(slug)
        rate = parse(bf, *res) if res else None
        if rate:
            got[name] = rate
        time.sleep(GAP)
    return [(name, got[name]) for name, _, _ in STORES if name in got]


def write_day(rows, today=None):
    """Replaces today's lines in the history with rows; refuses a day with under 80% of the mapped stores."""
    today = today or datetime.date.today().isoformat()
    if len(rows) < 0.8 * len(STORES):
        raise SystemExit(f"only {len(rows)} of {len(STORES)} BeFrugal store pages read; history left as it was")
    hist = [h for h in csv.DictReader(HIST.open())] if HIST.exists() else []
    hist = [h for h in hist if h["date"] != today]
    hist += [{"date": today, "store": name, "rate": rate} for name, rate in rows]
    HIST.parent.mkdir(exist_ok=True)
    with HIST.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "store", "rate"])
        w.writeheader()
        w.writerows(hist)


def moved(rows, today):
    """(stores with another rate than on the last recorded day before today, stores that can be compared)"""
    hist = [h for h in csv.DictReader(HIST.open())] if HIST.exists() else []
    last = max((h["date"] for h in hist if h["date"] < today), default="")
    before = {h["store"]: h["rate"] for h in hist if h["date"] == last}
    both = [(before[s], r) for s, r in rows if s in before]
    return sum(a != b for a, b in both), len(both)


def main():
    rows, today = read_all(), datetime.date.today().isoformat()
    # owner 2026-12-23: at about 5:20 AM BeFrugal showed 236 of 324 stores lower than the day before, most by exactly 5 points; at 6:09 AM the old rates
    # stood there again. Our pages had told every reader the wrong rates for an hour. On an ordinary day at most 18 stores move. So when more than a fifth
    # move at once, the first reading of the day is not recorded: the next run (the Mac at 6:13 AM, the cloud at 11:05) reads again, and what it finds counts.
    n, of = moved(rows, today)
    if of and n > 0.2 * of and not (LOOK.exists() and LOOK.read_text().startswith(today)):
        LOOK.write_text(f"{today} {datetime.datetime.now():%H:%M} (the machine's own clock): {n} of {of} stores had another rate than on the last day. Not recorded; the next run reads again.\n")
        print(f"BeFrugal: {n} of {of} stores moved at once; not recorded, the next run reads again")
        return
    write_day(rows, today)
    tiers.save()
    print(f"BeFrugal's terms: {befrugal_terms.save()} boxes read")
    none = sum(1 for _, r in rows if r == "None")
    print(f"{len(rows)} of {len(STORES)} BeFrugal store pages read; {none} with no cash back")
    for name, rate in rows:
        print(f"  {name}: {rate}")


if __name__ == "__main__":
    main()
