#!/usr/bin/env python3
"""Reads today's headline cash back rate for each store from Rakuten's own store pages,
keeps a daily history in research/rakuten-rates.csv, and writes the tracker page
content/rakuten-cash-back-rates-today-by-store.md. Run once a day before build.py."""
import csv
import datetime
import html
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

import claims
import giftcards
import terms_seen
import tiers
try:
    import coderules   # what the store's terms say about promo codes, from the pages opened anyway (owner 2026-12-23). In a try of its own, here and below: a fault there never stops the rates
except Exception as e:
    coderules = print("code rules are not read today:", type(e).__name__)   # None

ROOT = Path(__file__).parent
# Owner 2026-12-18: read like a careful visitor, one page at a time, and never work around a refusal. Three refusals
# in a row (HTTP 401/403/429 or a block page) write this file; while it exists nothing reads rakuten.com, here, in the
# cloud or in events.py and program_offers.py. No new User-Agent, headers, address or timing to get past it; the owner
# looks, logs why, and deletes the file only when it was a one-off. The pages keep showing the last dated reading.
STOP = ROOT / "research" / "rakuten-reader-stopped.txt"
GAP = 1.0  # seconds between two store pages
_refused = 0


TERMS_RAW = ROOT / "research" / "private" / "terms-raw"


def _keep_terms(name, page):
    """Owner chat 2026-12-20 (the owner: "make sure this is fully automated to compound traffic"): the store page this reader
    already opens each morning carries the store's Terms & Exclusions in its page data. Keep that text, privately, with the
    day it was read, so the morning run can restate three stores a day in this site's own words (research/private/
    store-terms-queue.csv -> release_terms.py -> a new store page) without one more request to Rakuten. The text is raw
    material: it is never published as it is, and the folder is not in the public repository. Never stops a reading."""
    try:
        m = re.search(r'"terms_body_text":"((?:[^"\\]|\\.)*)"', page)
        text = json.loads('"' + m.group(1) + '"').strip() if m else ""
        if not text:
            return
        TERMS_RAW.mkdir(parents=True, exist_ok=True)
        f = TERMS_RAW / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".txt")
        f.write_text(f"{name}\nread {datetime.date.today()}\n{html.unescape(text)}\n")
    except Exception:
        pass


class Blocked(Exception):
    pass


def _refusal(why):
    """Count a refusal; slow right down after one, stop the whole reading after three in a row."""
    global _refused
    _refused += 1
    if _refused >= 3:
        raise Blocked(why)
    time.sleep(60)
HIST = ROOT / "research" / "rakuten-rates.csv"
TIMES = ROOT / "research" / "read-times.json"
PAGE = ROOT / "content" / "rakuten-cash-back-rates-today-by-store.md"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")

# (store name, Rakuten store address, our page slug or "")
STORES = [
    ("Adidas", "adidas.com", "rakuten-adidas-cash-back-how-it-works"),
    ("Apple", "apple.com", "rakuten-apple-cash-back-how-it-works"),
    ("Best Buy", "bestbuy.com", "rakuten-best-buy-cash-back-how-it-works"),
    ("Chewy", "chewy.com", "rakuten-chewy-cash-back-how-it-works"),
    ("Dick's Sporting Goods", "dickssportinggoods.com", "rakuten-dicks-sporting-goods-cash-back-how-it-works"),
    ("eBay", "ebay.com", "rakuten-ebay-cash-back-how-it-works"),
    ("Home Depot", "homedepot.com", "rakuten-home-depot-cash-back-how-it-works"),
    ("Kohl's", "kohls.com", "rakuten-kohls-cash-back-how-it-works"),
    ("Lowe's", "lowes.com", "rakuten-lowes-cash-back-how-it-works"),
    ("Macy's", "macys.com", "rakuten-macys-cash-back-how-it-works"),
    ("Nike", "nike.com", "rakuten-nike-cash-back-how-it-works"),
    ("Nordstrom", "nordstrom.com", "rakuten-nordstrom-cash-back-how-it-works"),
    ("Old Navy", "oldnavy.com", "rakuten-old-navy-cash-back-how-it-works"),
    ("Samsung", "samsung.com", "rakuten-samsung-cash-back-how-it-works"),
    ("Sephora", "sephora.com", "rakuten-sephora-cash-back-how-it-works"),
    ("Target", "target.com", "rakuten-target-cash-back-how-it-works"),
    ("Ulta", "ulta.com", "rakuten-ulta-cash-back-how-it-works"),
    ("Walmart", "walmart.com", "rakuten-walmart-cash-back-how-it-works"),
    ("Wayfair", "wayfair.com", "rakuten-wayfair-cash-back-how-it-works"),
    ("Expedia", "expedia.com", "rakuten-expedia-booking-com-cash-back"),
    ("Booking.com", "booking.com", "rakuten-expedia-booking-com-cash-back"),
    ("Dell", "delltechnologies.com", "rakuten-laptop-cash-back-dell-hp-lenovo"),
    ("HP", "hp.com", "rakuten-laptop-cash-back-dell-hp-lenovo"),
    ("Lenovo", "lenovo.com", "rakuten-laptop-cash-back-dell-hp-lenovo"),
    # Owner 2026-12-20: the two gift card sellers with their own Rakuten listing, read each morning with the other stores so
    # the gift-cards page can state the day's rate. They share that page, as Dell, HP and Lenovo share the laptop page.
    ("Giftcards.com", "shop/giftcards", "rakuten-gift-cards-cash-back"),
    ("CardCash", "shop/cardcash", "rakuten-gift-cards-cash-back"),
    ("Gap", "gap.com", "rakuten-gap-cash-back-how-it-works"), ("Lululemon", "lululemon.com", "rakuten-lululemon-cash-back-how-it-works"), ("Etsy", "etsy.com", "rakuten-etsy-cash-back-how-it-works"),
    ("Temu", "temu.com", "rakuten-temu-cash-back-how-it-works"), ("Shein", "shop/sheinside", "rakuten-shein-cash-back-how-it-works"), ("Petco", "petco.com", "rakuten-petco-cash-back-how-it-works"),
    ("PetSmart", "petsmart.com", "rakuten-petsmart-cash-back-how-it-works"), ("Staples", "staples.com", "rakuten-staples-cash-back-how-it-works"),
    ("Priceline", "priceline.com", "rakuten-priceline-cash-back-how-it-works"), ("Hotels.com", "shop/hotels", "rakuten-hotels-com-cash-back-how-it-works"),
    ("Vrbo", "vrbo.com", "rakuten-vrbo-cash-back-how-it-works"), ("Viator", "viator.com", "rakuten-viator-cash-back-how-it-works"), ("CVS", "cvs.com", "rakuten-cvs-cash-back-how-it-works"),
    ("Walgreens", "walgreens.com", "rakuten-walgreens-cash-back-how-it-works"), ("JCPenney", "jcpenney.com", "rakuten-jcpenney-cash-back-how-it-works"),
    ("Bloomingdale's", "bloomingdales.com", "rakuten-bloomingdales-cash-back-how-it-works"), ("Saks Fifth Avenue", "saksfifthavenue.com", "rakuten-saks-fifth-avenue-cash-back-how-it-works"),
    ("Neiman Marcus", "neimanmarcus.com", "rakuten-neiman-marcus-cash-back-how-it-works"), ("Dyson", "dyson.com", "rakuten-dyson-cash-back-how-it-works"),
    ("Crocs", "crocs.com", "rakuten-crocs-cash-back-how-it-works"), ("Under Armour", "underarmour.com", "rakuten-under-armour-cash-back-how-it-works"),
    ("The North Face", "thenorthface.com", "rakuten-the-north-face-cash-back-how-it-works"), ("Columbia", "columbiasportswear.com", "rakuten-columbia-cash-back-how-it-works"),
    ("Academy Sports", "shop/academysportsoutdoors", "rakuten-academy-sports-cash-back-how-it-works"), ("StubHub", "stubhub.com", "rakuten-stubhub-cash-back-how-it-works"),
    ("Sam's Club", "samsclub.com", "rakuten-sams-club-cash-back-how-it-works"), ("Costco", "costco.com", "rakuten-costco-cash-back-how-it-works"),
    ("Amazon", "amazon.com", "does-rakuten-work-on-amazon"),
    ("Instacart", "instacart.com", "rakuten-instacart-cash-back-how-it-works"), ("DoorDash", "doordash.com", "rakuten-doordash-cash-back-how-it-works"),
    ("Uber", "uber.com", "rakuten-uber-cash-back-how-it-works"), ("Banana Republic", "bananarepublic.com", "rakuten-banana-republic-cash-back-how-it-works"),
    ("J.Crew", "jcrew.com", "rakuten-j-crew-cash-back-how-it-works"), ("Anthropologie", "anthropologie.com", "rakuten-anthropologie-cash-back-how-it-works"),
    ("Bath & Body Works", "bathandbodyworks.com", "rakuten-bath-and-body-works-cash-back-how-it-works"), ("Victoria's Secret", "victoriassecret.com", "rakuten-victorias-secret-cash-back-how-it-works"),
    ("Williams Sonoma", "williams-sonoma.com", "rakuten-williams-sonoma-cash-back-how-it-works"), ("Pottery Barn", "potterybarn.com", "rakuten-pottery-barn-cash-back-how-it-works"),
    ("Ace Hardware", "acehardware.com", "rakuten-ace-hardware-cash-back-how-it-works"), ("Office Depot", "officedepot.com", "rakuten-office-depot-cash-back-how-it-works"),
    ("GameStop", "gamestop.com", "rakuten-gamestop-cash-back-how-it-works"), ("Newegg", "newegg.com", "rakuten-newegg-cash-back-how-it-works"),
    ("Zappos", "zappos.com", "rakuten-zappos-cash-back-how-it-works"), ("DSW", "dsw.com", "rakuten-dsw-cash-back-how-it-works"), ("Foot Locker", "footlocker.com", "rakuten-foot-locker-cash-back-how-it-works"),
    ("New Balance", "newbalance.com", "rakuten-new-balance-cash-back-how-it-works"), ("Skechers", "skechers.com", "rakuten-skechers-cash-back-how-it-works"),
    ("Carter's", "carters.com", "rakuten-carters-cash-back-how-it-works"), ("H&M", "hm.com", "rakuten-hm-cash-back-how-it-works"), ("Levi's", "shop/levis", "rakuten-levis-cash-back-how-it-works"),
    ("Ray-Ban", "ray-ban.com", "rakuten-ray-ban-cash-back-how-it-works"), ("Sonos", "sonos.com", "rakuten-sonos-cash-back-how-it-works"), ("Bose", "bose.com", "rakuten-bose-cash-back-how-it-works"),
    ("Tractor Supply", "shop/tractorsupplycompany", "rakuten-tractor-supply-cash-back-how-it-works"), ("Michaels", "michaels.com", "rakuten-michaels-cash-back-how-it-works"),
    ("JOANN", "joann.com", ""), ("Hilton", "hilton.com", "rakuten-hilton-cash-back-how-it-works"), ("Marriott", "shop/marriotthotelsandresorts", "rakuten-marriott-cash-back-how-it-works"),
    ("IHG", "ihg.com", "rakuten-ihg-cash-back-how-it-works"), ("Hertz", "hertz.com", "rakuten-hertz-cash-back-how-it-works"), ("Avis", "avis.com", "rakuten-avis-cash-back-how-it-works"),
    ("TurboTax", "turbotax.com", "rakuten-turbotax-cash-back-how-it-works"), ("Verizon", "verizon.com", "rakuten-verizon-cash-back-how-it-works"), ("AT&T", "att.com", "rakuten-att-cash-back-how-it-works"),
    # Added 2026-11-29: read daily for the rates-today page and the history file; no page of their own yet.
    ("Hollister", "shop/hollisterco", ""), ("Madewell", "shop/madewell", ""), ("Coach", "shop/coach", ""), ("Coach Outlet", "shop/coachoutlet", ""),
    ("Kate Spade", "shop/katespade", "rakuten-kate-spade-cash-back-how-it-works"), ("Michael Kors", "shop/michaelkors", ""), ("Tory Burch", "shop/toryburch", ""), ("Ralph Lauren", "shop/ralphlauren", ""),
    ("Calvin Klein", "shop/calvinklein", ""), ("Puma", "shop/puma", ""), ("Reebok", "shop/reebok", ""), ("Vans", "shop/vans", ""),
    ("Converse", "shop/converse", ""), ("UGG", "shop/ugg", ""), ("Timberland", "shop/timberland", ""), ("REI", "shop/rei", ""),
    ("Backcountry", "shop/backcountry", ""), ("Fanatics", "shop/fanatics", ""), ("Finish Line", "shop/finishline", "rakuten-finish-line-cash-back-how-it-works"), ("JD Sports", "shop/jdsports", ""),
    ("Champs Sports", "shop/champssports", ""), ("Nordstrom Rack", "shop/nordstromrack", ""), ("Saks Off 5th", "shop/saksoff5th", ""), ("Athleta", "shop/athleta", ""),
    ("Express", "shop/express", ""), ("Loft", "shop/loft", ""), ("Ann Taylor", "shop/anntaylor", ""), ("Torrid", "shop/torrid", ""),
    ("Lane Bryant", "shop/lanebryant", ""), ("ASOS", "shop/asos", ""), ("Lands' End", "shop/landsend", ""), ("L.L.Bean", "shop/llbean", ""),
    ("Eddie Bauer", "shop/eddiebauer", ""), ("Belk", "shop/belk", ""), ("Dillard's", "shop/dillards", ""), ("QVC", "shop/qvc", ""),
    ("HSN", "shop/hsn", ""), ("Crate & Barrel", "shop/crateandbarrel", ""), ("Ashley", "shop/ashleyfurniture", ""), ("World Market", "shop/worldmarket", ""),
    ("Logitech", "shop/logitech", ""), ("Garmin", "shop/garmin", ""), ("Clinique", "shop/clinique", ""), ("Estee Lauder", "shop/esteelauder", ""),
    ("MAC Cosmetics", "shop/maccosmetics", ""), ("Kiehl's", "shop/kiehls", ""), ("Dermstore", "shop/dermstore", ""), ("Bluemercury", "shop/bluemercury", ""),
    ("Tarte", "shop/tartecosmetics", ""), ("iHerb", "shop/iherb", ""), ("GNC", "shop/gnc", ""), ("The Vitamin Shoppe", "shop/vitaminshoppe", ""),
    ("Shutterfly", "shop/shutterfly", ""), ("Vistaprint", "shop/vistaprint", ""), ("1-800-Flowers", "shop/1800flowers", ""), ("LEGO", "shop/lego", ""),
    ("Disney Store", "shop/shopdisney", ""), ("Hanna Andersson", "shop/hannaandersson", ""), ("Journeys", "shop/journeys", ""), ("Famous Footwear", "shop/famousfootwear", ""),
    ("Cole Haan", "shop/colehaan", ""), ("Steve Madden", "shop/stevemadden", ""), ("Sunglass Hut", "shop/sunglasshut", ""), ("LensCrafters", "shop/lenscrafters", ""),
    ("1-800 Contacts", "shop/1800contacts", ""), ("Advance Auto Parts", "shop/advanceautoparts", ""), ("AutoZone", "shop/autozone", ""), ("Cabela's", "shop/cabelas", ""),
    ("Travelocity", "shop/travelocity", ""), ("Orbitz", "shop/orbitz", ""), ("Hotwire", "shop/hotwire", ""), ("Tripadvisor", "shop/tripadvisor", ""),
    ("Budget", "shop/budget", "rakuten-budget-cash-back-how-it-works"), ("Wyndham", "shop/wyndhamhotels", ""), ("Best Western", "shop/bestwestern", ""), ("Groupon", "shop/groupon", ""),
    ("Ticketmaster", "shop/ticketmaster", ""), ("Vivid Seats", "shop/vividseats", ""), ("Acer", "shop/acer", ""), ("Overstock", "shop/overstock", ""),
    ("Bed Bath & Beyond", "shop/bedbathandbeyond", ""), ("Patagonia", "shop/patagonia", ""), ("Glossier", "shop/glossier", ""), ("Zales", "shop/zales", ""),
    ("Brooks Brothers", "shop/brooksbrothers", ""), ("Men's Wearhouse", "shop/menswearhouse", ""), ("Oakley", "shop/oakley", ""), ("Hoka", "shop/hoka", ""),
    ("Guitar Center", "shop/guitarcenter", ""),
    # Added 2026-12-01: read daily for the rates-today page and the history file; no page of their own yet.
    ("Abercrombie & Fitch", "shop/abercrombie", ""), ("American Eagle", "shop/americaneagle", ""), ("Aerie", "shop/aerieforamericaneagle", ""), ("Uniqlo", "shop/uniqlo", ""),
    ("J.Crew Factory", "shop/jcrewfactory", ""), ("Gap Factory", "shop/gapfactory", ""), ("Chico's", "shop/chicos", ""), ("White House Black Market", "shop/whitehouseblackmarket", ""),
    ("Soma", "shop/soma", ""), ("Talbots", "shop/talbots", ""), ("J.Jill", "shop/jjill", ""), ("Tommy Hilfiger", "shop/tommyhilfiger", ""),
    ("Tommy Bahama", "shop/tommybahama", ""), ("Guess", "shop/guess", ""), ("Lucky Brand", "shop/luckybrand", ""), ("PacSun", "shop/pacsun", ""),
    ("Zumiez", "shop/zumiez", ""), ("Revolve", "shop/revolve", ""), ("Shopbop", "shop/shopbop", ""), ("Farfetch", "shop/farfetch", ""),
    ("Vineyard Vines", "shop/vineyardvines", ""), ("Bonobos", "shop/bonobos", ""), ("Carhartt", "shop/carhartt", ""), ("Dickies", "shop/dickies", ""),
    ("Wrangler", "shop/wrangler", ""), ("Spanx", "shop/spanx", ""), ("Skims", "shop/skims", ""), ("Alo Yoga", "shop/aloyoga", ""),
    ("Vuori", "shop/vuoriclothing", ""), ("Maurices", "shop/maurices", ""), ("Jos. A. Bank", "shop/josabank", ""), ("Tillys", "shop/tillys", ""),
    ("Bombas", "shop/bombas", ""), ("Birkenstock", "shop/birkenstock", ""), ("Dr. Martens", "shop/drmartens", ""), ("Clarks", "shop/clarks", ""),
    ("Merrell", "shop/merrell", ""), ("Keen", "shop/keenfootwear", ""), ("Sperry", "shop/sperrytopsider", ""), ("Saucony", "shop/saucony", ""),
    ("Brooks Running", "shop/brooksrunning", ""), ("Asics", "shop/asics", ""), ("Stuart Weitzman", "shop/stuartweitzman", ""), ("Sam Edelman", "shop/samedelman", ""),
    ("Aldo", "shop/aldoshoes", ""), ("Rothy's", "shop/rothys", ""), ("Hey Dude", "shop/heydudeshoesusa", ""), ("Lancome", "shop/lancome", ""),
    ("NARS", "shop/narscosmetics", ""), ("Bobbi Brown", "shop/bobbibrowncosmetics", ""), ("Origins", "shop/origins", ""), ("Benefit Cosmetics", "shop/benefitcosmetics", ""),
    ("Fenty Beauty", "shop/fentybeauty", ""), ("Charlotte Tilbury", "shop/charlottetilbury", ""), ("Sally Beauty", "shop/sallybeautysupply", ""), ("e.l.f. Cosmetics", "shop/elfcosmetics", ""),
    ("L'Occitane", "shop/loccitane", ""), ("The Body Shop", "shop/thebodyshop", ""), ("IT Cosmetics", "shop/itcosmetics", ""), ("Yankee Candle", "shop/yankeecandle", ""),
    ("NYX Cosmetics", "shop/nyxcosmetics", ""), ("Adorama", "shop/adorama", ""), ("JBL", "shop/jbl", ""), ("Sony", "shop/sonyelectronics", ""),
    ("LG", "shop/lg", ""), ("Canon", "shop/canon", ""), ("OtterBox", "shop/otterbox", ""), ("T-Mobile", "shop/tmobile", ""),
    ("Mint Mobile", "shop/mintmobile", ""), ("Visible", "shop/visible", ""), ("Xfinity", "shop/xfinity", ""), ("NordVPN", "shop/nordvpn", ""),
    ("Norton", "shop/norton", ""), ("McAfee", "shop/mcafee", ""), ("H&R Block", "shop/hrblock", ""), ("TaxSlayer", "shop/taxslayer", ""), ("TaxAct", "shop/taxact", ""), ("FreeTaxUSA", "shop/freetaxusa", ""), ("Adobe", "shop/adobe", ""),
    ("Disney+", "shop/disneyplus", ""), ("Paramount+", "shop/paramountplus", ""), ("Peacock", "shop/peacocktv", ""), ("Audible", "shop/audible-com", ""),
    ("West Elm", "shop/west-elm", ""), ("CB2", "shop/cb2", ""), ("Kirkland's", "shop/kirklands", ""), ("Sur La Table", "shop/surlatable", ""),
    ("The Container Store", "shop/thecontainerstore", ""), ("Brooklinen", "shop/brooklinen", ""), ("Ruggable", "shop/ruggable", ""), ("La-Z-Boy", "shop/la-z-boy", ""),
    ("At Home", "shop/athome", ""), ("Harbor Freight", "shop/harbor-freight-tools", ""), ("iRobot", "shop/irobot", ""), ("SharkNinja", "shop/sharkninja", ""),
    ("KitchenAid", "shop/kitchenaid", ""), ("Vitamix", "shop/vitamix", ""), ("Keurig", "shop/keurig", ""), ("Nespresso", "shop/nespresso", ""),
    ("Casper", "shop/casper", ""), ("Purple", "shop/purple", ""), ("Tempur-Pedic", "shop/tempurpedic", ""), ("Saatva", "shop/saatva", ""),
    ("Nectar", "shop/nectarsleep", ""), ("Mattress Firm", "shop/mattressfirm", ""), ("Sleep Number", "shop/sleepnumber", ""), ("1-800-PetMeds", "shop/1800petmeds", ""),
    ("Quill", "shop/quill", ""), ("Snapfish", "shop/snapfish", ""), ("Zazzle", "shop/zazzle", ""), ("Minted", "shop/minted", ""),
    ("Mixbook", "shop/mixbook", ""), ("Shipt", "shop/shipt", ""), ("Thrive Market", "shop/thrivemarket", ""), ("HelloFresh", "shop/hellofresh", ""),
    ("Blue Apron", "shop/blueapron", ""), ("Grubhub", "shop/grubhub", ""), ("Omaha Steaks", "shop/omahasteaks", "rakuten-omaha-steaks-cash-back-how-it-works"), ("Harry & David", "shop/harryanddavid", ""),
    ("Edible Arrangements", "shop/ediblearrangements", ""), ("Shari's Berries", "shop/sharisberries", ""), ("Godiva", "shop/godiva", ""), ("Agoda", "shop/agoda", ""),
    ("Trip.com", "shop/trip", ""), ("Kayak", "shop/kayak", ""), ("CheapOair", "shop/cheapoair", ""), ("Enterprise", "shop/enterpriserentacar", ""),
    ("National Car Rental", "shop/nationalcarrental", ""), ("Alamo", "shop/alamorentacar", ""), ("Sixt", "shop/sixt", ""), ("Southwest Airlines", "shop/southwest", ""),
    ("JetBlue Vacations", "shop/jetbluevacations", ""), ("GetYourGuide", "shop/getyourguide", ""), ("Samsonite", "shop/samsonite", ""), ("Tumi", "shop/tumiluggage", ""),
    ("Away", "shop/awaytravel", ""), ("SeaWorld", "shop/seaworldparks", ""), ("Airbnb", "shop/airbnb", ""), ("FTD", "shop/ftd", ""),
    ("ProFlowers", "shop/proflowers", ""), ("Teleflora", "shop/teleflora", ""), ("The Bouqs", "shop/thebouqs", ""), ("Warby Parker", "shop/warbyparker", ""),
    ("Zenni Optical", "shop/zennioptical", ""), ("GlassesUSA", "shop/glassesusa", ""), ("EyeBuyDirect", "shop/eyebuydirect", ""), ("Kay Jewelers", "shop/kayjewelers", ""),
    ("Jared", "shop/jared", ""), ("Blue Nile", "shop/bluenile", ""), ("Brilliant Earth", "shop/brilliantearth", ""), ("Pandora", "shop/pandora-jewelry", ""),
    ("Swarovski", "shop/swarovski", ""), ("Kendra Scott", "shop/kendrascott", ""), ("The Children's Place", "shop/thechildrensplace", ""), ("Janie and Jack", "shop/janieandjack", ""),
    ("Build-A-Bear", "shop/buildabearworkshop", ""), ("Toys R Us", "shop/toysrus", ""), ("Callaway Golf", "shop/callawaygolf", ""), ("TaylorMade", "shop/taylormadegolf", ""),
    ("Golf Galaxy", "shop/golfgalaxy", ""), ("PGA Tour Superstore", "shop/pgatoursuperstore", ""), ("Sierra", "shop/sierra", ""), ("Peloton", "shop/peloton", ""),
    ("Yeti", "shop/yeti", ""), ("Hydro Flask", "shop/hydroflask", ""), ("Stanley", "shop/stanley1913", ""), ("Arc'teryx", "shop/arcteryx", ""),
    ("NFL Shop", "shop/nflshop", ""), ("NBA Store", "shop/nbastore", ""), ("Lids", "shop/lids", ""), ("Books-A-Million", "shop/booksamillion", ""),
    ("ThriftBooks", "shop/thriftbooks", ""), ("Udemy", "shop/udemy", ""), ("Rosetta Stone", "shop/rosettastone", ""), ("Spirit Halloween", "shop/spirithalloween", ""),
    ("Oriental Trading", "shop/orientaltradingcompany", ""), ("Hobby Lobby", "shop/hobbylobby", ""), ("Cricut", "shop/cricut", ""), ("Hallmark", "shop/hallmark", ""),
    ("Sweetwater", "shop/sweetwater", ""), ("Tire Rack", "shop/tirerack", ""), ("AliExpress", "shop/aliexpress", ""), ("Stitch Fix", "shop/stitchfix", ""),
    ("Dollar Shave Club", "shop/dollarshaveclub", ""), ("Harry's", "shop/harrys", ""),
    ("Lovevery", "shop/lovevery", ""),
    # Added 2026-12-02: each address checked one by one on Rakuten that day; read daily from the next reading on; no page of their own yet.
    ("Bass Pro Shops", "shop/bassproshops", ""), ("IKEA", "shop/ikea", ""), ("Zara", "shop/zara", ""), ("Everlane", "shop/everlane", ""),
    ("Reformation", "shop/reformation", ""), ("Lulus", "shop/lulus", ""), ("Boden", "shop/boden", ""), ("ModCloth", "shop/modcloth", ""),
    ("Hanes", "shop/hanes", ""), ("Jockey", "shop/jockey", ""), ("Lacoste", "shop/lacoste", ""), ("Hugo Boss", "shop/hugoboss", ""),
    ("True Religion", "shop/truereligion", ""), ("Buckle", "shop/buckle", ""), ("Duluth Trading", "shop/duluthtrading", ""), ("Gymshark", "shop/gymshark", ""),
    ("Boohoo", "shop/boohoo", ""), ("PrettyLittleThing", "shop/prettylittlething", ""), ("Princess Polly", "shop/princesspolly", ""), ("Mango", "shop/mango", ""),
    ("Cotton On", "shop/cottonon", ""), ("Lee", "shop/lee", ""), ("Nautica", "shop/nautica", "rakuten-nautica-cash-back-how-it-works"), ("Perry Ellis", "shop/perryellis", ""),
    ("Kenneth Cole", "shop/kennethcole", ""), ("Theory", "shop/theory", ""), ("Vince", "shop/vince", ""), ("Eileen Fisher", "shop/eileenfisher", ""),
    ("Diesel", "shop/diesel", ""), ("DKNY", "shop/dkny", ""), ("Quiksilver", "shop/quiksilver", ""), ("Billabong", "shop/billabong", ""),
    ("Volcom", "shop/volcom", ""), ("Life is Good", "shop/lifeisgood", ""), ("UNTUCKit", "shop/untuckit", ""), ("Rent the Runway", "shop/renttherunway", ""),
    ("David's Bridal", "shop/davidsbridal", ""), ("Windsor", "shop/windsorstore", ""), ("MeUndies", "shop/meundies", ""), ("Tommy John", "shop/tommyjohn", ""),
    ("ThirdLove", "shop/thirdlove", ""), ("Cupshe", "shop/cupshe", ""), ("Marmot", "shop/marmot", ""), ("Mountain Hardwear", "shop/mountainhardwear", ""),
    ("Helly Hansen", "shop/hellyhansen", ""), ("prAna", "shop/prana", ""), ("Travis Mathew", "shop/travismathew", ""), ("Banana Republic Factory", "shop/bananarepublicfactory", ""),
    ("Aeropostale", "shop/aero", ""), ("DXL", "shop/dxl", ""), ("Superdry", "shop/superdry", ""), ("Allen Edmonds", "shop/allenedmonds", ""),
    ("Johnston & Murphy", "shop/johnstonmurphy", ""), ("Florsheim", "shop/florsheim", ""), ("Naturalizer", "shop/naturalizer", ""), ("Nine West", "shop/ninewest", ""),
    ("Keds", "shop/keds", ""), ("Teva", "shop/teva", ""), ("Chaco", "shop/chaco", ""), ("Sorel", "shop/sorel", ""),
    ("Hunter Boots", "shop/hunterboots", ""), ("Vionic", "shop/vionicshoes", ""), ("Rack Room Shoes", "shop/rackroomshoes", ""), ("Hibbett", "shop/hibbettsports", ""),
    ("Kids Foot Locker", "shop/kidsfootlocker", ""), ("Rockport", "shop/rockport", ""), ("Ecco", "shop/ecco", ""), ("Dansko", "shop/dansko", ""),
    ("Oofos", "shop/oofos", ""), ("Salomon", "shop/salomon", ""), ("Altra", "shop/altrarunning", ""), ("Stadium Goods", "shop/stadiumgoods", ""),
    ("Road Runner Sports", "shop/roadrunnersports", ""), ("Tecovas", "shop/tecovas", ""), ("Ariat", "shop/ariat", ""), ("Vince Camuto", "shop/vincecamuto", ""),
    ("Vera Bradley", "shop/verabradley", ""), ("Dooney & Bourke", "shop/dooneybourke", ""), ("Rebecca Minkoff", "shop/rebeccaminkoff", ""), ("Marc Jacobs", "shop/marcjacobs", ""),
    ("Kipling", "shop/kipling", ""), ("Herschel", "shop/herschel", ""), ("Movado", "shop/movado", ""), ("Mejuri", "shop/mejuri", ""),
    ("BaubleBar", "shop/baublebar", ""), ("Helzberg Diamonds", "shop/helzberg", ""), ("Ross-Simons", "shop/ross-simons", ""), ("Maui Jim", "shop/mauijim", ""),
    ("Michael Kors Outlet", "shop/michaelkorsoutlet", ""), ("Burberry", "shop/burberry", ""), ("Gucci", "shop/gucci", ""), ("Calpak", "shop/calpaktravel", ""),
    ("Boscov's", "shop/boscovs", ""), ("Bergdorf Goodman", "shop/bergdorfgoodman", ""), ("Net-a-Porter", "shop/net-a-porter", ""), ("SSENSE", "shop/ssense", ""),
    ("Rue La La", "shop/ruelala", ""), ("Zulily", "shop/zulily", ""), ("Woot", "shop/woot", ""), ("Sears", "shop/sears", ""),
    ("Kmart", "shop/kmart", ""), ("Dollar Tree", "shop/dollartree", ""), ("TikTok Shop", "shop/tiktokshop", ""), ("Sharper Image", "shop/sharperimage", ""),
    ("Ballard Designs", "shop/ballarddesigns", ""), ("Garnet Hill", "shop/garnethill", ""), ("The Company Store", "shop/the-company-store", ""), ("Parachute", "shop/parachutehome", ""),
    ("Rooms To Go", "shop/roomstogo", ""), ("Raymour & Flanigan", "shop/raymourflanigan", ""), ("Design Within Reach", "shop/designwithinreach", ""), ("Herman Miller", "shop/hermanmiller", ""),
    ("Rugs USA", "shop/rugsusa", ""), ("Le Creuset", "shop/lecreuset", ""), ("All-Clad", "shop/all-clad", ""), ("Caraway", "shop/carawayhome", ""),
    ("Zwilling", "shop/zwilling", ""), ("Cuisinart", "shop/cuisinart", ""), ("Bissell", "shop/bissell", ""), ("Whirlpool", "shop/whirlpool", ""),
    ("Kohler", "shop/kohler", ""), ("Blinds.com", "shop/blinds", ""), ("Leesa", "shop/leesa", ""), ("Avocado Green Mattress", "shop/avocadogreenmattress", ""),
    ("DreamCloud", "shop/dreamcloudsleep", ""), ("Solo Stove", "shop/solostove", ""), ("Uncommon Goods", "shop/uncommongoods", ""), ("Asus", "shop/asus", ""),
    ("MSI", "shop/msi", ""), ("Motorola", "shop/motorola", ""), ("Philips Home Appliances", "shop/philips", ""), ("Panasonic", "shop/panasonic", ""),
    ("Netgear", "shop/netgear", ""), ("Anker", "shop/anker", ""), ("Belkin", "shop/belkin", ""), ("Corsair", "shop/corsair", ""),
    ("SanDisk", "shop/sandisk", ""), ("Epson", "shop/epsonstore", ""), ("DJI", "shop/djiusa", ""), ("Skullcandy", "shop/skullcandy", ""),
    ("Sennheiser", "shop/sennheiser", ""), ("Arlo", "shop/arlo", ""), ("Alienware", "shop/alienware", ""), ("Dell Outlet", "shop/delloutlet", ""),
    ("Monoprice", "shop/monoprice", ""), ("Abt", "shop/abtelectronics", ""), ("P.C. Richard & Son", "shop/pcrichardson", ""), ("PlayStation Direct", "shop/playstationdirect", ""),
    ("Meta", "shop/meta", ""), ("Boost Mobile", "shop/boostmobile", ""),
]


def fetch(store):
    global _refused
    name, addr, slug = store
    url = f"https://www.rakuten.com/{addr}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=40) as r:
            head = r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):
            _refusal(f"HTTP {e.code} three times in a row, last at {url}")
        else:
            _refused = 0
        return None
    except Exception:
        return None
    m = re.search(r"<title[^>]*>([^<]*)</title>", head)
    title = html.unescape(m.group(1)) if m else ""
    if title.strip().lower() in ("access denied", "just a moment...", "attention required! | cloudflare", "pardon our interruption"):
        _refusal(f"block page ({title.strip()}) three times in a row, last at {url}")
        return None
    _refused = 0
    _keep_terms(name, head)
    claims.see(name, head)   # how long the store lets a member report missing cash back, from the same page (owner 2026-12-22)
    tiers.see("rakuten", name, head)   # which kinds of item earn the "up to" rate, from the page just opened (owner 2026-12-22)
    giftcards.see(name, head)   # whether an order paid with a gift card earns, from the same page (owner 2026-12-23)
    terms_seen.see(name, head)   # whether the store's terms are the text they were, from the same page (owner 2026-12-23)
    try:
        coderules.see(name, head)
    except Exception:
        pass
    # 2026-12-18: Rakuten's store-page title became the generic "Rakuten: Shop. Get Cash Back. Repeat.";
    # the store's headline rate is now in the page data, once per page, as the store's own tile.
    if not re.search(r"Cash Back|Coupons Only", title, re.I) or title.startswith("Rakuten:"):
        # Stores with an in-store offer write it as "10% Online"; use it only when every tile agrees.
        tiles = {re.sub(r"\s+(Online|Cash Back)$", "", html.unescape(t)).strip()
                 for t in re.findall(r'"onlinecashback_text":"([^"]*)"', head)}
        if len(tiles) != 1:
            return None
        title = "& " + tiles.pop() + " Cash Back"
    r = re.search(r"&\s+((?:Up to\s+)?[\d.]+%\s+Cash Back|No Cash Back|Coupons Only|(?:Up to\s+)?\$[\d.]+\s+Cash Back)", title, re.I)
    if not r:
        return None
    rate = re.sub(r"\s+", " ", r.group(1))
    rate = rate[0].upper() + rate[1:]
    rate = re.sub(r"\.0+%", "%", rate).replace(" Cash Back", "")
    rate = "None" if rate.lower() in ("no", "coupons only") else rate
    return name, addr, slug, rate


def pct(rate):
    m = re.search(r"([\d.]+)%", rate)
    return float(m.group(1)) if m else 0.0


def main():
    import sys
    if STOP.exists():
        raise SystemExit("Rakuten reader stopped: " + STOP.read_text().strip())
    try:
        read(sys.argv)
    except Blocked as b:
        STOP.write_text(f"{datetime.datetime.now():%Y-%m-%d %H:%M} {b}. Rakuten refused the reader, so it stopped everywhere and "
                        "is not worked around (no new User-Agent, headers, address or timing). The owner looks, logs why in "
                        "research/owner-log.md, and deletes this file only if it was a one-off.\n")
        raise SystemExit(f"STOPPED: {b}; wrote {STOP.name}")


def read(argv):
    today = datetime.date.today()
    only_missing = "--missing" in argv
    old = list(csv.DictReader(HIST.open())) if HIST.exists() else []
    if only_missing:
        # Fill today's gaps only: keep every reading already taken today, and ask again, one store at a time, for stores
        # that answered on the last reading day but not today (2026-12-05: 17 stores did not answer at 2:35 AM, and a
        # protected store page lost its rate link, which stopped the publish).
        have = {h["store"]: h["rate"] for h in old if h["date"] == today.isoformat()}
        if not have:
            raise SystemExit("no reading today yet; run rates.py without --missing")
        last = max((h["date"] for h in old if h["date"] < today.isoformat()), default="")
        before = {h["store"] for h in old if h["date"] == last}
        res, asked, filled = [], 0, 0
        for s in STORES:
            if s[0] in have:
                res.append((s[0], s[1], s[2], have[s[0]]))
            elif s[0] in before:
                asked += 1; g = fetch(s); time.sleep(2)
                filled += bool(g); res.append(g)
            else:
                res.append(None)
        print(f"missing stores asked again: {asked}; answered: {filled}")
        if not filled:
            return
    else:
        # One page at a time with a pause (owner 2026-12-18; it was 8 at once, and Rakuten refused bursts at times).
        res = []
        for s in STORES:
            res.append(fetch(s)); time.sleep(GAP)
        # One slower second try for the few that did not answer, so a busy moment does not leave a gap in the history.
        if sum(1 for g in res if not g) <= 60:
            for i, s in enumerate(STORES):
                if not res[i]:
                    time.sleep(2); res[i] = fetch(s)
    got = [g for g in res if g]
    if len(got) < 0.8 * len(STORES):
        raise SystemExit(f"only {len(got)} stores read; page left as it was")

    hist = []
    if HIST.exists():
        hist = list(csv.DictReader(HIST.open()))
    hist = [h for h in hist if h["date"] != today.isoformat()]
    for name, addr, slug, rate in got:
        hist.append({"date": today.isoformat(), "store": name, "rate": rate})
    HIST.parent.mkdir(exist_ok=True)
    with HIST.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "store", "rate"])
        w.writeheader()
        w.writerows(hist)
    tiers.save(today)
    claims.save(today)
    terms_seen.save(today)
    giftcards.save(today)
    try:
        coderules.save(today)
    except Exception as e:
        print("code rules not saved:", type(e).__name__)
    # The clock time of each day's reading (Pacific), so pages can say when the rates were read, not only the day.
    times = json.loads(TIMES.read_text()) if TIMES.exists() else {}
    now = datetime.datetime.now()
    if only_missing and today.isoformat() in times:  # the day's reading time stays the first reading's
        now = datetime.datetime.combine(today, datetime.time(*map(int, times[today.isoformat()].split(":"))))
    times[today.isoformat()] = now.strftime("%H:%M")
    clock = now.strftime("%-I:%M %p")
    TIMES.write_text(json.dumps(times, indent=0, sort_keys=True) + "\n")

    days = sorted({h["date"] for h in hist})
    prev_day = days[-2] if len(days) > 1 else None
    prev = {h["store"]: h["rate"] for h in hist if h["date"] == prev_day}
    first_day = days[0]
    long_date = f"{today:%B} {today.day}, {today.year}"
    short_date = f"{today:%B} {today.day}"

    got.sort(key=lambda g: (-pct(g[3]), g[0].lower()))
    rows, changes = [], []
    for name, addr, slug, rate in got:
        label = f"[{name}](/{slug}/)" if slug else name
        was = prev.get(name)
        if not was:
            change = "First reading"
        elif was == rate:
            change = "Same"
        else:
            change = f"Was {was.lower()}"
            changes.append(f"- **{name}:** {was.lower()} on {prev_day[5:].replace('-', '/')}, {rate.lower()} today.")
        rows.append(f"| {label} | {rate} | {change} |")

    none = [g[0] for g in got if g[3] == "None"]
    top = [g for g in got if pct(g[3]) > 0][:5]
    top_txt = ", ".join(f"{g[0]} ({g[3].lower()})" for g in top)
    n = len(got)
    if changes:
        change_block = "\n".join(changes)
    elif prev_day:
        change_block = "No store on this list changed its headline rate since the last reading."
    else:
        change_block = "This is the first day of readings, so there is nothing to compare yet. Changes will be listed here from tomorrow."
    none_txt = (", ".join(none) + ".") if none else "None of the stores on this list."

    # New-member line near the top (owner review 2026-12-09): this page is read longest (2 min, 21 people Dec 2-8) but
    # showed the referral offer only at the bottom of a 500-row table. The wording is links.json's dated "top" line.
    # Off 2026-12-11 (the owner: "Keep and fix today"): came in with the Dec 8-10 drop (time on this page 70 s -> 7 s). Undo: NEW_MEMBER_ON = True.
    NEW_MEMBER_ON = False
    try:
        if not NEW_MEMBER_ON:
            raise ValueError("off")
        rk = json.loads((ROOT / "links.json").read_text())["rakuten"]
        new_member = (rk["top"] + " The link and its terms are on [the Rakuten referral link page](/rakuten-referral-link-december-2026/) (if you qualify, the person who runs this site"
                      " also gets $50), or see [where a new member can make the first $50 today](/rakuten-refer-a-friend-what-both-people-get/).\n\n")
    except Exception:
        new_member = ""

    PAGE.write_text(f"""---
title: Rakuten cash back rates today, by store: {n} stores, read every morning
slug: rakuten-cash-back-rates-today-by-store
description: The headline Rakuten cash back rate at {n} large stores, read from Rakuten's store pages on {long_date}, with what changed since the last reading.
topic: rakuten
cta: rakuten
checked: {today.isoformat()}
---

On {long_date}, the highest headline Rakuten rates among {n} large stores read were {top_txt}. The table below lists every store read, the rate shown on its Rakuten page that day, and whether it moved since the last reading. The reading was taken at about {clock} Pacific time.

This page is information, not financial advice. Rates change daily, and sometimes within a day, so the rate on Rakuten at the moment you activate is the one that counts.

{new_member}Whether Rakuten is running a double cash back or site-wide sale today, and which stores it covers, is on [is Rakuten having a sale today](/is-rakuten-having-a-sale-today/). {{{{ny:list}}}} {{{{january|Joined Rakuten in December, or joining in January: [which sign-up bonus is yours, the last day to buy and the payment date](/rakuten-sign-up-bonus-january-2027/), by the day you joined.}}}}

## Rates read on {long_date}

"Up to" means the top rate applies to some categories or brands only; most items usually earn less. "None" means the store has a Rakuten page but it showed no cash back that day.

| Store | Headline rate | Since last reading |
|---|---|---|
{chr(10).join(rows)}

## What changed since the last reading

{change_block}

Readings on this page started on {first_day[5:].replace('-', '/')}/{first_day[:4]}. Each reading is the headline rate in the title of the store's own page on Rakuten, taken once a day, usually early in the morning, Pacific time. A store marked "First reading" was added to the list that day.

## Stores showing no cash back today

{none_txt}

A store can drop to no cash back for a day or a season and come back later. A store that is missing from the table either has no page on Rakuten or its page could not be read today; that is not confirmed either way.

## How to read an "up to" rate

The headline is the ceiling, not the typical rate. A store page on Rakuten lists the rate for each category, and the exclusions sit in the terms below that list. Three things decide what a purchase earns:

- **The category.** Electronics, gift cards and sale items are often set lower than the headline, or at nothing.
- **The exclusions.** Many stores exclude gift cards, some brands, and orders paid with certain coupons.
- **The order of steps.** Cash back is tied to activating first, through a Rakuten link, the app or the browser extension, then buying in the same session.

A worked example: at a store with "up to 10%" where the item's category is set at 2%, a $200 order earns $4.00, not $20.00. Taxes and shipping do not count.

For the full steps, see [how Rakuten works, step by step](/how-does-rakuten-work-step-by-step/). For the days around Thanksgiving, see [Rakuten on Black Friday](/rakuten-black-friday-cash-back-2026/) and [Rakuten on Cyber Monday](/rakuten-cyber-monday-cash-back-2026/). Card rewards come on top; see [stacking with card rewards](/rakuten-stack-with-credit-card-rewards/).

## When the money arrives

A purchase usually shows as pending within days, then is confirmed after the store's return window. Rakuten pays four times a year. See [when Rakuten pays](/rakuten-when-do-you-get-paid/) and, if an order never shows, [what to do when cash back did not track](/rakuten-missing-cash-back-what-to-do/).

## Who should skip it

- You are buying from a store showing "None" today. There is nothing to earn there until the rate returns.
- The item is in an excluded category. The store's Rakuten page lists these.
- Another discount beats the rate. A coupon code not listed on Rakuten can void the cash back, so compare the two before choosing.
- You expect to return the item. Returned orders lose their cash back.

## Quick answers

**Which store has the highest Rakuten rate today?**
Among the stores read on {long_date}, the highest headline rates were {top_txt}. These are ceilings; most items earn less.

**How often do Rakuten rates change?**
Daily, and sometimes during the day. This page is read once each morning, so check the store's Rakuten page before buying.

**Why does a store show no cash back?**
Stores set their own rates and can pause them. Today these showed none: {none_txt}

## Sources

- [Rakuten: all stores](https://www.rakuten.com/stores/all)
- [Rakuten: Why didn't I earn cash back?](https://www.rakuten.com/help/article/why-didnt-i-earn-cash-back-360036367393)
- [Rakuten: When will I get paid?](https://www.rakuten.com/help/article/when-will-i-get-paid-360002117667)
- [Rakuten: Terms and conditions](https://www.rakuten.com/help/article/terms-conditions)
""")
    print(f"{n} stores read; {len(changes)} changed; {len(none)} with no cash back")
    for g in got:
        print(f"  {g[0]}: {g[3]}")


if __name__ == "__main__":
    main()
