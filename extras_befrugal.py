"""BeFrugal cash back rates today, by store: one page rebuilt from the morning's readings (2026-12-01).

Everything on the page is worked out from research/befrugal-rates.csv (date, store, rate) and, for the Rakuten column and
the comparison, research/rakuten-rates.csv, on every build. Nothing is carried over from an earlier day and nothing is
typed in by hand. build.py calls write_pages() and uses PATH, LINK_TEXT, ready() and footer_li() for its links.

It also writes one page per store for up to STORE_MAX stores (befrugal-<store>-cash-back-today/): BeFrugal's headline rate
at that one store today, next to Rakuten's. The stores are chosen by chosen_stores() and kept in befrugal-store-pages.json,
so a store keeps its page from day to day. build.py adds STORE_PATHS to the sitemap and llms_line() to llms.txt.
"""
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
PATH = "befrugal-cash-back-rates-today-by-store/"
TITLE = "BeFrugal cash back rates today, by store"
LINK_TEXT = "BeFrugal's rate at every store today"
PUBLISHED = "2026-12-01"
TOP_GAPS = 15
TOP_RATES = 10
STORE_MAX = 30
CHOSEN_FILE = ROOT / "befrugal-store-pages.json"   # the stores that have a page of their own, in the order they were chosen
STORE_PATHS = []   # filled by write_pages(): the path of every single-store page built this time
# Well-known names come first when the stores are chosen; after them, the highest rate that day.
PRIORITY = ["Nike", "Home Depot", "Walmart", "Best Buy", "Macy's", "Target", "Kohl's", "Ulta", "Sephora", "Lowe's", "Apple",
            "Adidas", "Old Navy", "Gap", "Nordstrom", "Expedia", "Booking.com", "Priceline", "Wayfair", "Dell", "HP", "Lenovo",
            "Samsung", "Sam's Club", "Petco", "PetSmart", "Chewy", "CVS", "Walgreens", "eBay"]
UP_TO = 'An "up to" rate is a ceiling: it applies to some items or categories only, and most earn less.'


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_INDEX") and hasattr(m, "layout"):
        return m
    import build
    return build


def _csv_by_day(name):
    """{day: {store: rate}} from a file in research/; empty when it is missing or cannot be read."""
    out = {}
    try:
        for r in csv.DictReader(open(ROOT / "research" / name)):
            out.setdefault(r["date"], {})[r["store"]] = r["rate"]
    except Exception:
        return {}
    return out


def ready():
    """True when research/befrugal-rates.csv has at least one reading, so the page will be built and may be linked."""
    return bool(_csv_by_day("befrugal-rates.csv"))


def footer_li(base):
    """The one footer link to the page, or '' on a day the page is not built."""
    return f'<li><a href="{base}{PATH}">BeFrugal rates today</a></li>\n' if ready() else ""


def _dollars(rate):
    """'Up to $25' -> 25.0; None for anything that is not a dollar amount."""
    r = rate.replace("Up to ", "")
    try:
        return float(r[1:]) if r.startswith("$") else None
    except ValueError:
        return None


def facts(b=None):
    """Every figure the page states, from the two files. None when BeFrugal's file has no reading.
    day: the newest day in BeFrugal's file. rows: (store, BeFrugal rate, rate at the reading before or None, Rakuten rate
    the same day or None), percentages first from the highest, then dollar amounts, then "None", each by name."""
    b = b or _b()
    bf = b.BF_BY_DAY      # what every order earns (owner 2026-12-23); the figure on BeFrugal's page is b.bf_shown()
    if not bf:
        return None
    days = sorted(bf)
    day = days[-1]
    before_day = days[-2] if len(days) > 1 else None
    rk = _csv_by_day("rakuten-rates.csv").get(day, {})
    rows = []
    for store, rate in bf[day].items():
        prev = bf[before_day].get(store) if before_day else None
        rows.append((store, b._trim(rate), b._trim(prev) if prev else None, rk.get(store)))

    def order(r):
        p, d = b._pct(r[1]), _dollars(r[1])
        if r[1] == "None":
            return (2, 0, r[0].lower())
        if p is not None:
            return (0, -p, r[0].lower())
        return (1, -(d or 0), r[0].lower())

    rows.sort(key=order)
    pct_rows = [r for r in rows if r[1] != "None" and b._pct(r[1]) is not None and not b.bf_only(r[0], day)]   # a rate for the store's new customers only is no rate for every order
    top = [r for r in pct_rows if b._pct(r[1]) == b._pct(pct_rows[0][1])] if pct_rows else []
    # the comparison is the one the comparison page makes: a percentage against a percentage, anything beats "None",
    # and a dollar amount is never ranked against a percentage
    both = [(r[0], r[3], r[1], b.bf_higher(r[3], r[1])) for r in rows if r[3]]
    gaps = []
    for store, a, c, who in both:
        if who != "befrugal":
            continue
        gaps.append((store, a, c, b._pct(c) - b._pct(a) if b._pct(a) is not None and b._pct(c) is not None else None))
    gaps.sort(key=lambda g: (g[3] is None, -(g[3] or 0), g[0].lower()))
    return {"day": day, "before_day": before_day, "rows": rows, "top": top,
            "paying": sum(1 for r in rows if r[1] != "None"), "both": both, "gaps": gaps,
            "rk_wins": sum(1 for x in both if x[3] == "rakuten"), "ties": sum(1 for x in both if x[3] == "tie")}


def _names(stores, k=3):
    """'A', 'A and B', 'A, B and C', or the first k and a count of the rest."""
    if len(stores) > k:
        return ", ".join(stores[:k]) + f" and {len(stores) - k} more"
    return stores[0] if len(stores) == 1 else ", ".join(stores[:-1]) + " and " + stores[-1]


def _low(rate):
    return rate[0].lower() + rate[1:]


def store_path(store):
    """'Macy's' -> 'befrugal-macys-cash-back-today/': the store's name slugged the way build.py slugs a store name."""
    t = store.lower().replace(" & ", " and ").replace("&", "").replace("'", "")
    return "befrugal-" + re.sub(r"[^a-z0-9]+", "-", t).strip("-") + "-cash-back-today/"


def chosen_stores(b, f):
    """The stores that get a page of their own, at most STORE_MAX. A store is added when today's reading shows a percentage
    rate for it and the site already has a Rakuten page for it: the names in PRIORITY first, then the highest rate. A store
    stays once chosen, whatever its rate on a later day; the list is kept in befrugal-store-pages.json."""
    try:
        kept = [x for x in json.loads(CHOSEN_FILE.read_text()) if isinstance(x, str)]
    except Exception:
        kept = []
    room = STORE_MAX - len(kept)
    if room > 0:
        first = {name.lower(): i for i, name in enumerate(PRIORITY)}
        cand = [r for r in f["rows"] if r[0] not in kept and r[1] != "None" and b._pct(r[1]) and b.page_slug(r[0])]
        cand.sort(key=lambda r: (first.get(r[0].lower(), len(first)), -b._pct(r[1]), r[0].lower()))
        new = [r[0] for r in cand[:room]]
        if new:
            kept += new
            CHOSEN_FILE.write_text(json.dumps(kept, indent=1) + "\n")
    return kept[:STORE_MAX]


def llms_line(site):
    """The one line in llms.txt for the single-store pages, or '' when none was built."""
    if not STORE_PATHS:
        return ""
    return f"- BeFrugal's rate today at {len(STORE_PATHS)} single stores: {site}{PATH} links each\n"


def _points(n):
    n = round(n, 2)
    return f"{n:g} percentage point{'' if n == 1 else 's'}"


def _bf_address(store):
    """The address of BeFrugal's own page for a store, formed the way befrugal_rates.py forms it; '' when it is not known."""
    try:
        import befrugal_rates
        slug = {s[0]: s[1] for s in befrugal_rates.STORES}.get(store)
        return f"https://www.befrugal.com/store/{slug}/" if slug else ""
    except Exception:
        return ""


def _store_page(b, f, store, bf_days, rk_days):
    """Writes one store's page and its Markdown copy; returns its path."""
    esc, BASE, SITE, NAME = b.esc, b.BASE, b.SITE, b.NAME
    path = store_path(store)
    day, before_day = f["day"], f["before_day"]
    d = date.fromisoformat(day)
    long, nice = d.strftime("%B %-d, %Y"), d.strftime("%b %-d")
    raw = bf_days[day].get(store)
    bf = b._trim(raw) if raw else None          # None: BeFrugal's page for the store was not read today; this is the page's own figure
    every, cond = b.bf_reading(store, day), b.bf_who(store, day, False)   # what every order earns, and whom the page's figure is for
    rk = rk_days.get(day, {}).get(store)        # None: Rakuten's page was not read today
    hist = [(x, b._trim(bf_days[x][store])) for x in sorted(bf_days) if store in bf_days[x]]
    say = lambda r: "no cash back" if r == "None" else _low(r)
    upto = any(r and r.startswith("Up to") for r in (bf, rk))

    if bf is None:
        bf_part = "could not be read, so there is no BeFrugal rate for that day"
    elif bf == "None":
        bf_part = "showed no cash back"
    else:
        bf_part = f"showed a headline rate of {_low(bf)}"
    rk_part = ("Rakuten's page for the store was not read that morning" if rk is None
               else f"Rakuten's showed {say(rk)} the same morning")
    s1 = f"On {long}, BeFrugal's {store} page {bf_part}; {rk_part}."

    who = b.bf_higher(rk, every) if bf and rk else None
    pa, pb = (b._pct(rk), b._pct(every)) if bf and rk else (None, None)
    # owner 2026-12-23, second reader: "for every order" stood beside top rates that hold for a few items, and beside a rate for the store's new customers only
    alone, top, rk_top = b.bf_only(store, day), (every or "").startswith("Up to"), (rk or "").startswith("Up to")
    row = f"BeFrugal, {b.new_ones(store)} only" if alone else "BeFrugal, top rate (some orders only)" if top else "BeFrugal, every order"
    mine = "BeFrugal's top rate" if top else "BeFrugal's rate for every order" if every != bf else "BeFrugal's headline rate"
    if not bf or not rk:
        versus = "Only one of the two sites was read for this store that morning, so they are not compared."
    elif bf == "None" and rk == "None":
        versus = f"Neither site showed cash back at {store} that morning."
    elif alone and pa is not None and pb is not None:
        versus = (f"For people who have never ordered from {store}, " + ("BeFrugal's rate was the higher one" if pb > pa else "Rakuten's rate was the higher one" if pa > pb else "the two rates were the same")
                  + f": {_low(every)} at BeFrugal, {say(rk)} at Rakuten. BeFrugal lists no rate for anyone else, so a repeat customer "
                  + (f"gets more at Rakuten, {_low(rk)}." if rk != "None" else "gets no cash back at either site."))
    elif who == "befrugal":
        versus = (f"{mine} was the higher of the two that morning, by {_points(pb - pa)}"
                  + (", because Rakuten showed no cash back." if rk == "None" else ".")
                  if pa is not None and pb is not None
                  else f"BeFrugal showed {_low(every)} and Rakuten showed no cash back, so BeFrugal showed more that morning.")
    elif who == "rakuten":
        versus = (f"Rakuten's {'top rate' if rk_top else 'rate'} was the higher of the two that morning{', for every order,' if every != bf and not rk_top and store not in b.RK_SOME else ','} by {_points(pa - pb)}"
                  + (", because BeFrugal showed no cash back." if bf == "None" else ".")
                  if pa is not None and pb is not None
                  else f"Rakuten showed {_low(rk)} and BeFrugal showed no cash back, so Rakuten showed more that morning.")
    elif who == "tie":
        versus = (f"The two top rates were the same that morning, {_low(every)}." if top and rk_top and pa == pb else
                  f"For every order the two sites paid the same rate that morning, {_low(every)}." if every == rk
                  else f"The two sites' rates were the same number that morning: BeFrugal {_low(every)}, Rakuten {_low(rk)}." if top or rk_top
                  else f"The two rates for every order were the same that morning: BeFrugal {_low(every)}, Rakuten {_low(rk)}.")
    else:
        versus = "One site showed a dollar amount and the other a percentage, so the two are not ranked against each other."
    if upto and who in ("befrugal", "rakuten", "tie") and not (bf == "None" and rk == "None"):
        versus += b.rate_scope(store, day, who if who != "tie" else "") or " A gap between two top rates is not the gap on a given item."
    ceiling = (f"BeFrugal's figure is {cond}." if cond else "") + (" " if cond and upto and not b.bf_split(store, day) else "") + (UP_TO if upto and not b.bf_split(store, day) else "")   # owner 2026-12-23
    if every != bf and pa is not None and b._pct(bf) is not None and who != "befrugal" and b._pct(bf) > pa:
        versus += f" On {'an order of a new ' + store + ' customer' if b.bf_split(store, day) else chr(97) + ' new member' + chr(39) + 's first BeFrugal order'} BeFrugal showed more, {_low(bf)}."
    nothing = b.bf_nothing(store)      # owner 2026-12-23: twenty of these thirty pages said nothing about what BeFrugal's terms leave out
    none_note = (f" With no cash back shown, there was no BeFrugal rate to earn at {store} at the time of the reading."
                 if bf == "None" else "")

    rate_t = "not read" if bf is None else "no cash back" if bf == "None" else bf
    title = f"BeFrugal cash back at {store} today: {rate_t}"
    if len(title) >= 60:
        title = f"BeFrugal at {store} today: {rate_t}"
    head_title = title + f" | {NAME}" if len(title) + len(f" | {NAME}") < 60 else title
    h1 = f"What is BeFrugal's cash back rate at {store} today?"
    desc = f"Read {long}: BeFrugal's {store} page {bf_part}; {rk_part}."
    if len(desc) > 160:
        desc = f"Read {long}: BeFrugal's {store} page {bf_part}."

    has_before = bool(before_day)
    cell = lambda v: esc(v) if v else "Not read"
    bf_before = bf_days[before_day].get(store) if has_before else None
    bf_before = b._trim(bf_before) if bf_before else None
    rk_before = rk_days.get(before_day, {}).get(store) if has_before else None
    before_nice = date.fromisoformat(before_day).strftime("%b %-d") if has_before else ""
    table = ('<div class="tablewrap"><table class="twosites"><thead><tr><th>Site</th>' + f"<th>Rate on {nice}</th>"
             + (f"<th>Rate on {before_nice}</th>" if has_before else "") + "</tr></thead><tbody>"
             + f"<tr><td>{'BeFrugal, the figure on its page' if cond else 'BeFrugal'}</td><td>{cell(bf)}</td>" + (f"<td>{cell(bf_before)}</td>" if has_before else "") + "</tr>"
             + (f"<tr><td>{esc(row)}</td><td>{cell(every)}</td>" + (f"<td>{cell(b.bf_reading(store, before_day))}</td>" if has_before else "") + "</tr>" if every != bf else "")
             + f"<tr><td>Rakuten</td><td>{cell(rk)}</td>" + (f"<td>{cell(rk_before)}</td>" if has_before else "") + "</tr>"
             + "</tbody></table></div>")
    fmt = lambda x: date.fromisoformat(x).strftime("%B %-d, %Y")
    hist_html = ""
    if len(hist) > 1:
        hist_html = (f"<h2>Every BeFrugal reading on file for {esc(store)}</h2><p>One reading a day, newest first. "
                     f'"None" means the page showed no cash back that day.</p>'
                     '<div class="tablewrap"><table><thead><tr><th>Day read</th><th>Headline rate</th></tr></thead><tbody>'
                     + "".join(f"<tr><td>{fmt(x)}</td><td>{esc(r)}</td></tr>" for x, r in reversed(hist)) + "</tbody></table></div>")

    a1 = s1 + (" " + ceiling if ceiling else "") + " A rate can change within a day, so the rate BeFrugal shows when you activate is the one that counts."
    a2 = (f"On {long}, BeFrugal's {store} page showed {say(bf) if bf else 'no reading'} and Rakuten's showed "
          f"{say(rk) if rk else 'no reading'}. {versus}")
    if len(hist) < 2:
        a3 = (f"One BeFrugal reading is on file for {store}, from {fmt(hist[0][0])}, so there is no earlier day to compare it with."
              if hist else f"No BeFrugal reading is on file for {store}.")
    else:
        (d0, r0), (d1, r1) = hist[-2], hist[-1]
        p0, p1 = b._pct(r0), b._pct(r1)
        if r0 == r1:
            moved = "It did not change between those two readings."
        elif p0 is not None and p1 is not None and p0 != p1:
            moved = f"That is {'up' if p1 > p0 else 'down'} {_points(abs(p1 - p0))}."
        else:
            moved = "The wording of the rate changed between those two readings."
        a3 = (f"BeFrugal's headline rate at {store} was {say(r0)} on {fmt(d0)} and {say(r1)} on {fmt(d1)}. {moved} "
              f"{len(hist)} daily readings are on file for this store.")
    faq = [(f"How much cash back does BeFrugal show at {store} today?", a1),
           (f"Does BeFrugal or Rakuten show more cash back at {store} today?", a2),
           (f"Has BeFrugal's rate at {store} changed since the reading before?", a3)]

    keys = [k for k in (["befrugal"] + (["rakuten"] if who == "rakuten" else [])) if k in b.LINKS]
    one = len(keys) == 1
    disclosure = ("" if not keys else
                  f'<p class="disclosure">This page contains {"a referral link" if one else "referral links"}. We earn points or cash '
                  f'if you sign up through {"it" if one else "them"}. <a href="{BASE}disclosure/">How we earn</a>.</p>')
    rk_slug = b.page_slug(store)
    links = [f'BeFrugal\'s rate at every store read that morning: <a href="{BASE}{PATH}">{esc(TITLE)}</a>.',
             f'Every store read at both sites, with the higher rate marked: <a href="{BASE}{b.BF_PATH}">Rakuten vs BeFrugal rates today, store by store</a>.']
    if rk_slug:
        links.append(f'Rakuten\'s rate at {esc(store)} and how its cash back works there: <a href="{BASE}{rk_slug}/">Rakuten at {esc(store)}</a>.')
    links.append(f'What a new member has to do for BeFrugal\'s bonus: <a href="{BASE}befrugal-sign-up-bonus-how-it-works/">how BeFrugal\'s sign-up bonus works</a>.')
    bf_url = _bf_address(store)
    sources = ((f'<li><a rel="noopener" target="_blank" href="{esc(bf_url)}">BeFrugal: {esc(store)} store page (read daily)</a></li>' if bf_url else "")
               + f'<li><a href="{BASE}data/befrugal-rates.csv">Our readings: befrugal-rates.csv</a></li>'
               + (f'<li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li>' if rk else ""))
    not_read = bf is None or rk is None or (has_before and (bf_before is None or rk_before is None))
    body = f"""
{disclosure}
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(s1)}{(" " + esc(ceiling)) if ceiling else ""}{esc(none_note)}</p></div>
<p>This page is information, not financial advice. It gives rates as each site's public pages stated them and says nothing about how reliably a purchase tracks or how soon it pays. A rate can change within a day, and the rate BeFrugal shows when you activate is the one that counts.</p>
<h2>BeFrugal and Rakuten at {esc(store)} on {long}</h2>
{table}
<p>{esc(versus)}{' "Not read" means there was no reading for that site on that day.' if not_read else ''}</p>
{f"<p>{esc(nothing)}</p>" if nothing else ""}
{hist_html}
<h2>Where to go from here</h2>
<ul>{"".join(f"<li>{x}</li>" for x in links)}</ul>
<h2>How the reading is taken</h2>
<p>Once a day, in the morning Pacific time, a script opens the store's public page on befrugal.com and records the headline rate the page states. BeFrugal's page title gives the figure, its rate box says whether that figure is an "up to" rate, and the terms behind the page say whom it is for and what every other order earns. The Rakuten figure is the headline rate on Rakuten's page for the same store, read the same morning. One cash back site is credited per order: the store credits the last cash back link you came through.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
{b.data_note_html("befrugal-rates.csv", "date, store, rate")}
<h2>Sources</h2>
<ul>{sources}</ul>
{b.cta_html(keys)}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": day, "datePublished": hist[0][0] if hist else day, "mainEntityOfPage": SITE + path,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE},
              {"@type": "ListItem", "position": 2, "name": TITLE, "item": SITE + PATH},
              {"@type": "ListItem", "position": 3, "name": title, "item": SITE + path}]},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}{PATH}">BeFrugal rates today</a></nav><article class="prose"><h1>{esc(h1)}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    b.write(path + "index.html", b.layout(head_title, desc, content, path,
                                          "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                          + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">'
                                          + ("" if getattr(b, "google_keep", lambda s: False)(path.strip("/")) else getattr(b, "GOOGLE_NOINDEX", "")), og_type="article"))
    md_table = ("| Site | Rate on " + nice + " |" + (f" Rate on {before_nice} |" if has_before else "") + "\n|---|---|" + ("---|" if has_before else "")
                + f"\n| BeFrugal{', the figure on its page' if cond else ''} | {bf or 'Not read'} |" + (f" {bf_before or 'Not read'} |" if has_before else "")
                + (f"\n| {row} | {every} |" + (f" {b.bf_reading(store, before_day) or 'Not read'} |" if has_before else "") if every != bf else "")
                + f"\n| Rakuten | {rk or 'Not read'} |" + (f" {rk_before or 'Not read'} |" if has_before else ""))
    md_hist = (f"\n\n## Every BeFrugal reading on file for {store}\n\n" + "\n".join(f"- {x}: {r}" for x, r in reversed(hist))
               if len(hist) > 1 else "")
    b.write(path + "index.md",
            f"# {h1}\n\nSource: {SITE}{path}\nRates read: {day}\nPublisher: {NAME} (independent; this page carries {'a disclosed referral link' if one else 'disclosed referral links'})\n\n"
            f"{s1}{' ' + ceiling if ceiling else ''}{none_note}\n\n## BeFrugal and Rakuten at {store} on {long}\n\n{md_table}\n\n{versus}{chr(10) * 2 + nothing if nothing else ''}{md_hist}"
            f"\n\nBeFrugal's rate at every store: {SITE}{PATH}\nEvery store read at both sites: {SITE}{b.BF_PATH}"
            + (f"\nRakuten at {store}: {SITE}{rk_slug}/" if rk_slug else "")
            + f"\nHow BeFrugal's sign-up bonus works: {SITE}befrugal-sign-up-bonus-how-it-works/"
            + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq)
            + "\n\n## Sources\n\n" + (f"- BeFrugal's {store} store page: {bf_url}\n" if bf_url else "")
            + f"- Our readings: {SITE}data/befrugal-rates.csv" + (f" and {SITE}data/rakuten-rates.csv" if rk else "") + "\n")
    return path


def write_pages(build=None):
    """For build(): writes the page, one page per chosen store, and their Markdown copies. Returns (title, one-line
    summary) for llms.txt, or False. STORE_PATHS then holds the single-store pages' paths."""
    b = build or _b()
    f = facts(b)
    del STORE_PATHS[:]
    if not f:
        return False
    bf_days, rk_days = _csv_by_day("befrugal-rates.csv"), _csv_by_day("rakuten-rates.csv")
    own = {s: store_path(s) for s in chosen_stores(b, f)}
    STORE_PATHS.extend(_store_page(b, f, s, bf_days, rk_days) for s in own)
    esc, BASE, SITE, NAME = b.esc, b.BASE, b.SITE, b.NAME
    day, rows, top, both, gaps = f["day"], f["rows"], f["top"], f["both"], f["gaps"]
    d = date.fromisoformat(day)
    long, nice = d.strftime("%B %-d, %Y"), d.strftime("%b %-d")
    n = len(rows)
    stores = b._stores
    was = lambda k: "was" if k == 1 else "were"
    top_rate = _low(top[0][1]) if top else ""
    top_names = _names([r[0] for r in top]) if top else ""
    high = f"The highest rate for orders after a new member's first was {top_rate} at {top_names}." if top else "None of them showed a percentage rate."
    first = b.first_order_facts(day, [(s, a, c, w) for s, a, c, w in both]) if both else {}
    if both:
        versus = (f"BeFrugal's rate for such later orders was higher than Rakuten's rate at {len(gaps)} of the {stores(len(both))} "
                  f"read at both sites that morning.")
    else:
        versus = "Rakuten's rates were not read that day, so the two sites are not compared here."
    s1 = (f"On {long}, BeFrugal's own store pages showed cash back at {f['paying']} of the {stores(n)} "
          f"read that morning. {high} {versus}")
    more = b.first_order_facts(day, [(r[0], r[3] or "None", r[1], None) for r in rows])   # among all stores of this page, not only those read at both sites
    s2 = ((f"At {more['n']} of the {stores(n)} its page shows a higher figure, mostly {more['gap']} points more: that is for a new member's first order, where it adds {more['most']}. " if more else "")
          + 'An "up to" rate is a ceiling: it applies to some items or categories only, and most earn less.')
    summary = (f"Read {long}: BeFrugal's rate for later orders at {stores(n)}, and what a first order earns. "
               + (f"Highest: {top_rate} at {top_names}. " if top else "")
               + (f"Higher than Rakuten's at {len(gaps)} of {len(both)} read at both." if both else ""))
    desc = summary.strip()
    if len(desc) > 160:
        desc = (f"Read {long}: BeFrugal's rate for later orders at {stores(n)}, and what a first order earns. "
                + (f"Highest: {top_rate} at {top[0][0]}." if top else "")).strip()

    def link(store):
        # the store's own BeFrugal page when it has one, else our Rakuten page for the store, else plain text
        if store in own:
            return f'<a href="{BASE}{own[store]}">{esc(store)}</a>'
        s = b.page_slug(store)
        return f'<a href="{BASE}{s}/">{esc(store)}</a>' if s else esc(store)

    has_before = bool(f["before_day"])
    before_nice = date.fromisoformat(f["before_day"]).strftime("%b %-d") if has_before else ""
    cell = lambda v: esc(v) if v else "Not read"

    def page_fig(store):
        """The third column: what BeFrugal's page shows where that is not the rate of every order, and whom it is for."""
        x, r = b.bf_on(store, day), b.bf_shown(store, day)
        if not x or not b.bf_who(store, day) or x["only"] and not x["first"]:
            return "the same"
        most = f", at most ${x['extra']:g} extra" if x["extra"] else ""
        return (f"{x['own'][0]:g}%, new customers" if x["own"] else r + (f", up to ${x['cap']:,}" if x["cap"] else most) if x["first"] else
                f"{r}, that day" + (f", up to ${x['cap']:,}" if x["cap"] else most) + f"; standard {x['rest']:g}%" if x["rest"] is not None else r)

    new_only = lambda store: f", {b.new_ones(store, True)} only" if b.bf_only(store, day) else ""      # beside the rate itself: a repeat customer earns nothing there

    trs = "".join(
        f'<tr><td>{link(r[0])}</td><td>{esc(r[1])}{new_only(r[0])}</td>'
        + f"<td>{esc(page_fig(r[0]))}</td>"
        + f"<td>{cell(r[3])}</td></tr>" for r in rows)
    plus = sorted((r[0] for r in rows if (b.bf_on(r[0], day) or {}).get("rest") is not None), key=str.lower)
    raised = f", or at {', '.join(plus[:-1]) + ' and ' + plus[-1] if len(plus) > 1 else plus[0]} the raised rate of that day" if plus else ""
    head = f"<th>Store</th><th>BeFrugal, later orders</th><th>New member's first order</th><th>Rakuten on {nice}</th>"

    pct_rows = [r for r in rows if r[1] != "None" and b._pct(r[1]) and not b.bf_only(r[0], day)]
    highest = pct_rows[:TOP_RATES]
    more_tied = sum(1 for r in pct_rows[TOP_RATES:] if b._pct(r[1]) == b._pct(highest[-1][1])) if highest else 0
    high_note = ((f"The {len(highest)} highest rates for later orders among the {stores(n)} read on {long}, by rate and then by name. Stores where BeFrugal pays new customers only are left out."
                  if len(pct_rows) > len(highest) else f"Every percentage rate read on {long}, highest first.")
                 + (f" {more_tied} more store{'' if more_tied == 1 else 's'} showed the same figure as the last one listed; the full table below has them."
                    if more_tied else "")
                 + (' "Up to" means the rate applies to some items or categories only.' if any(r[1].startswith("Up to") for r in highest) else ""))
    high_block = ((f'<h2>Highest BeFrugal cash back rates today</h2><p>{esc(high_note)}</p><ol>'
                   + "".join(f"<li>{link(r[0])}: {esc(_low(r[1]))}</li>" for r in highest) + "</ol>") if highest else "")
    shown = gaps[:TOP_GAPS]
    if shown:
        gap_trs = "".join(f'<tr><td>{link(g[0])}</td><td>{b.go_rate("befrugal", g[2])}{new_only(g[0])}</td><td>{esc(g[1])}</td></tr>' for g in shown)
        gap_block = (f'<p>By the rates for later orders read on {long}, BeFrugal paid more than Rakuten at {stores(len(gaps))}. '
                     + (f'These are the {len(shown)} with the widest gap between the two figures.' if len(gaps) > len(shown)
                        else 'They are listed by the gap between the two figures, widest first.')
                     + ' Where Rakuten showed "None", any rate on BeFrugal counts as more. A gap between two top rates is not the gap on a given item.</p>'
                     f'{b.TABLE_NOTE}<div class="tablewrap"><table class="twosites"><thead><tr><th>Store</th><th>BeFrugal on {nice}</th>'
                     f'<th>Rakuten on {nice}</th></tr></thead><tbody>{gap_trs}</tbody></table></div>')
    elif both:
        gap_block = f"<p>On {long}, no store read at both sites had a higher rate on BeFrugal than on Rakuten.</p>"
    else:
        gap_block = f"<p>Rakuten's rates were not read on {long}, so there is nothing to compare for that day.</p>"

    a1 = ((f"On {long}, BeFrugal's highest rate for later orders, not only for a new member's first, was {top_rate}, at {top_names}. Stores where it pays new customers only are left out."
           if top else f"On {long}, no BeFrugal store page we read showed a percentage rate.")
          + (' "Up to" means that rate applies to some items only.' if top and top[0][1].startswith("Up to") else "")
          + f" BeFrugal showed a rate at {f['paying']} of the {stores(n)} read; the rest showed no cash back.")
    a2 = ((f"On {long}, BeFrugal's rate for later orders was higher than Rakuten's rate at {len(gaps)} of the {stores(len(both))} read at both sites. "
           f"Rakuten's was higher at {f['rk_wins']}, and {f['ties']} {was(f['ties'])} the same"
           + (f"; the other {len(both) - len(gaps) - f['rk_wins'] - f['ties']} showed a dollar amount and were not compared."
              if len(both) - len(gaps) - f['rk_wins'] - f['ties'] else ".")
           + (f" By the figure on BeFrugal's pages, which is mostly for a new member's first order, it would be {first['ahead']}." if first else "")
           + ' Many of these are "up to" rates, which apply to some items only.') if both
          else f"Rakuten's rates were not read on {long}, so the two sites are not compared for that day.")
    a3 = (f"Once a day, in the morning Pacific time. A script opens each store's public page on befrugal.com, one page at a time, "
          f"and records the rate it states; the terms behind the page give the standard rate. The newest reading is from {long}. A rate can change within a day, "
          f"so the rate BeFrugal shows when you activate is the one that counts.")
    faq = [("Which store has the highest BeFrugal cash back rate today?", a1),
           ("At how many stores does BeFrugal show more cash back than Rakuten today?", a2),
           ("How often are BeFrugal's rates read for this page?", a3)]

    body = f"""
<p class="disclosure">This page contains referral links. We earn points or cash if you sign up through them. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(s1)} {esc(s2)}</p></div>
{b.mini_cta(["befrugal"])}
<p>This page is information, not financial advice. It lists rates as BeFrugal's pages stated them and says nothing about how reliably a purchase tracks or how soon it pays. A rate can change within a day, and the rate BeFrugal shows when you activate is the one that counts.</p>
{high_block}
<h2>BeFrugal's rate at every store read on {long}</h2>
<p>Sorted by what later orders earn at BeFrugal, highest first, then by name: that is its standard rate{raised}. "New customers only" beside it means that people who have ordered at the store before earn nothing there. The third column is what a new member's first order earns, as the store's page on BeFrugal shows it, on how much of that order, and for whom ("new customers" are people who have never ordered at the store). "Up to" means the top rate applies to some items or categories only; most earn less. "None" means the store's page showed no cash back. Dollar amounts come after the percentages because the two are not ranked against each other.{' "Not read" means there was no reading for that store on that day.' if any(r[3] is None for r in rows) else ''}{f" A store name links to that store's own BeFrugal page where there is one ({len(own)} of them)." if own else ""}</p>
<div class="tablewrap"><table class="twosites"><thead><tr>{head}</tr></thead><tbody>{trs}</tbody></table></div>
<h2>Stores where BeFrugal shows more than Rakuten today</h2>
{gap_block}
<p>Every store read at both sites, with the higher rate marked: <a href="{BASE}{b.BF_PATH}">Rakuten vs BeFrugal rates today, store by store</a>. How the two sites differ on payouts and bonuses: <a href="{BASE}befrugal-vs-rakuten/">BeFrugal vs Rakuten</a>. What a new member has to do for BeFrugal's bonus: <a href="{BASE}befrugal-sign-up-bonus-how-it-works/">how BeFrugal's sign-up bonus works</a>.</p>
<h2>How to use these rates</h2>
<ul><li><strong>The first order is a case of its own.</strong> The higher "New Member" rate holds for the first order you place through BeFrugal and adds {more['most'] if more else 'at most $6'} to it: at most stores it stops at $120 of the order, at the others the terms cap the extra. The rest of that order and every later one earn the "Standard Rate", the second column here.</li>
<li><strong>A rate is a ceiling when it says "up to".</strong> BeFrugal lists a rate for each category on its own store page, and the one for your item can be far below the top one.</li>
<li><strong>One cash back site per order.</strong> The store credits the last cash back link you came through, so pick one before you check out.</li>
<li><strong>BeFrugal is free to join.</strong> It is a separate site from Rakuten, with its own account and its own payout.</li></ul>
<h2>How the readings are taken</h2>
<p>Once a day, in the morning Pacific time, a script opens each store's public page on befrugal.com, one page at a time, and records the rate the page states. BeFrugal's page title gives the figure, its rate box says whether that figure is an "up to" rate, and the terms behind the page give the standard rate; those are opened again when the page's figure changes, and at least once a week. The Rakuten column is the headline rate on Rakuten's page for the same store, read the same morning; every Rakuten reading is on <a href="{BASE}{b.RATES_TODAY}">Rakuten rates today, by store</a>.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
{b.data_note_html("befrugal-rates.csv", "date, store, rate")}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.befrugal.com/coupons/stores/">BeFrugal: store pages (read daily)</a></li><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/befrugal-rates.csv">Our readings: befrugal-rates.csv</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{b.cta_html(["befrugal"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": TITLE, "description": desc,
           "dateModified": day, "datePublished": min(PUBLISHED, day), "mainEntityOfPage": SITE + PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
          b.dataset_ld("BeFrugal headline cash back rates by store, read daily",
                       "The cash back rate on each store's public page on befrugal.com, one row per store per day. At most stores that is the rate for a new member's first order.",
                       PATH, "befrugal-rates.csv", min(_csv_by_day("befrugal-rates.csv")), day)]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(TITLE)}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    b.write(PATH + "index.html", b.layout(f"{TITLE} | {NAME}", desc, content, PATH,
                                          "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                          + f'<link rel="alternate" type="text/markdown" href="{BASE}{PATH}index.md">', og_type="article"))
    md_head = "| Store | BeFrugal, later orders | A new member's first order | Rakuten |\n|---|---|---|---|\n"
    md_rows = "\n".join(f"| {r[0]} | {r[1]}{new_only(r[0])} | {page_fig(r[0])} | {r[3] or 'Not read'} |" for r in rows)
    md_gaps = ("\n".join(f"- {g[0]}: BeFrugal {_low(g[2])}{new_only(g[0])}, Rakuten {_low(g[1])}" for g in shown) if shown
               else "No store read at both sites had a higher rate on BeFrugal.")
    b.write(PATH + "index.md",
            f"# {TITLE}\n\nSource: {SITE}{PATH}\nRates read: {day}\nPublisher: {NAME} (independent; this page carries disclosed referral links)\n\n"
            f"{s1} {s2}\n\n"
            + (f"## Highest BeFrugal cash back rates today\n\n{high_note}\n\n"
               + "\n".join(f"{i}. {r[0]}: {_low(r[1])}" for i, r in enumerate(highest, 1)) + "\n\n" if highest else "")
            + f"## BeFrugal's rate at every store read on {long}\n\n{md_head}{md_rows}"
            + ("\n\n## One page per store\n\n" + "\n".join(f"- {s}: {SITE}{own[s]}" for s in own) if own else "")
            +
            f"\n\n## Stores where BeFrugal shows more than Rakuten today\n\n{md_gaps}"
            f"\n\nEvery store read at both sites: {SITE}{b.BF_PATH}"
            + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq)
            + f"\n\n## Sources\n\n- BeFrugal store pages: https://www.befrugal.com/coupons/stores/\n- Rakuten store pages: https://www.rakuten.com/stores\n"
              f"- Our readings: {SITE}data/befrugal-rates.csv and {SITE}data/rakuten-rates.csv\n")
    return TITLE, summary.strip()
