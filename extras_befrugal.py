"""BeFrugal cash back rates today, by store: one page rebuilt from the morning's readings (2026-12-01).

Everything on the page is worked out from research/befrugal-rates.csv (date, store, rate) and, for the Rakuten column and
the comparison, research/rakuten-rates.csv, on every build. Nothing is carried over from an earlier day and nothing is
typed in by hand. build.py calls write_pages() and uses PATH, LINK_TEXT, ready() and footer_li() for its links.
"""
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
PATH = "befrugal-cash-back-rates-today-by-store/"
TITLE = "BeFrugal cash back rates today, by store"
LINK_TEXT = "BeFrugal's rate at every store today"
PUBLISHED = "2026-12-01"
TOP_GAPS = 15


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
    bf = _csv_by_day("befrugal-rates.csv")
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
    pct_rows = [r for r in rows if r[1] != "None" and b._pct(r[1]) is not None]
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


def write_pages(build=None):
    """For build(): writes the page and its Markdown copy. Returns (title, one-line summary) for llms.txt, or False."""
    b = build or _b()
    f = facts(b)
    if not f:
        return False
    esc, BASE, SITE, NAME = b.esc, b.BASE, b.SITE, b.NAME
    day, rows, top, both, gaps = f["day"], f["rows"], f["top"], f["both"], f["gaps"]
    d = date.fromisoformat(day)
    long, nice = d.strftime("%B %-d, %Y"), d.strftime("%b %-d")
    n = len(rows)
    stores = b._stores
    was = lambda k: "was" if k == 1 else "were"
    top_rate = _low(top[0][1]) if top else ""
    top_names = _names([r[0] for r in top]) if top else ""
    high = f"The highest was {top_rate} at {top_names}." if top else "None of them showed a percentage rate."
    if both:
        versus = (f"BeFrugal's headline rate was higher than Rakuten's at {len(gaps)} of the {stores(len(both))} "
                  f"read at both sites that morning.")
    else:
        versus = "Rakuten's rates were not read that day, so the two sites are not compared here."
    s1 = (f"On {long}, BeFrugal's own store pages showed a headline cash back rate at {f['paying']} of the {stores(n)} "
          f"read that morning. {high} {versus}")
    s2 = ('An "up to" rate is a ceiling: it applies to some items or categories only, and most earn less.')
    summary = (f"Read {long}: BeFrugal's headline rate at {stores(n)}. "
               + (f"Highest: {top_rate} at {top_names}. " if top else "")
               + (f"Higher than Rakuten's at {len(gaps)} of {len(both)} read at both." if both else ""))
    desc = summary.strip()
    if len(desc) > 160:
        desc = (f"Read {long}: BeFrugal's headline rate at {stores(n)}. "
                + (f"Highest: {top_rate} at {top[0][0]}." if top else "")).strip()

    def link(store):
        s = b.page_slug(store)
        return f'<a href="{BASE}{s}/">{esc(store)}</a>' if s else esc(store)

    has_before = bool(f["before_day"])
    before_nice = date.fromisoformat(f["before_day"]).strftime("%b %-d") if has_before else ""
    cell = lambda v: esc(v) if v else "Not read"
    trs = "".join(
        f'<tr><td>{link(r[0])}</td><td>{b.go_rate("befrugal", r[1])}</td>'
        + (f"<td>{cell(r[2])}</td>" if has_before else "")
        + f"<td>{cell(r[3])}</td></tr>" for r in rows)
    head = ("<th>Store</th>" + f"<th>BeFrugal on {nice}</th>"
            + (f"<th>BeFrugal on {before_nice}</th>" if has_before else "") + f"<th>Rakuten on {nice}</th>")

    shown = gaps[:TOP_GAPS]
    if shown:
        gap_trs = "".join(f'<tr><td>{link(g[0])}</td><td>{b.go_rate("befrugal", g[2])}</td><td>{esc(g[1])}</td></tr>' for g in shown)
        gap_block = (f'<p>By headline rate on {long}, BeFrugal showed more than Rakuten at {stores(len(gaps))}. '
                     + (f'These are the {len(shown)} with the widest gap between the two figures.' if len(gaps) > len(shown)
                        else 'They are listed by the gap between the two figures, widest first.')
                     + ' Where Rakuten showed "None", any rate on BeFrugal counts as more. A headline gap is not the gap on a given item.</p>'
                     f'{b.TABLE_NOTE}<div class="tablewrap"><table class="twosites"><thead><tr><th>Store</th><th>BeFrugal on {nice}</th>'
                     f'<th>Rakuten on {nice}</th></tr></thead><tbody>{gap_trs}</tbody></table></div>')
    elif both:
        gap_block = f"<p>On {long}, no store read at both sites showed a higher headline rate on BeFrugal than on Rakuten.</p>"
    else:
        gap_block = f"<p>Rakuten's rates were not read on {long}, so there is nothing to compare for that day.</p>"

    a1 = ((f"On {long}, the highest headline rate read on BeFrugal's store pages was {top_rate}, at {top_names}."
           if top else f"On {long}, no BeFrugal store page we read showed a percentage rate.")
          + (' "Up to" means that rate applies to some items only.' if top and top[0][1].startswith("Up to") else "")
          + f" BeFrugal showed a rate at {f['paying']} of the {stores(n)} read; the rest showed no cash back.")
    a2 = ((f"On {long}, BeFrugal's headline rate was higher than Rakuten's at {len(gaps)} of the {stores(len(both))} read at both sites. "
           f"Rakuten's was higher at {f['rk_wins']}, and {f['ties']} {was(f['ties'])} the same"
           + (f"; the other {len(both) - len(gaps) - f['rk_wins'] - f['ties']} showed a dollar amount and were not compared."
              if len(both) - len(gaps) - f['rk_wins'] - f['ties'] else ".")
           + ' Many of these are "up to" rates, which apply to some items only.') if both
          else f"Rakuten's rates were not read on {long}, so the two sites are not compared for that day.")
    a3 = (f"Once a day, in the morning Pacific time. A script opens each store's public page on befrugal.com, one page at a time, "
          f"and records the headline rate it states. The newest reading is from {long}. A rate can change within a day, "
          f"so the rate BeFrugal shows when you activate is the one that counts.")
    faq = [("Which store has the highest BeFrugal cash back rate today?", a1),
           ("At how many stores does BeFrugal show more cash back than Rakuten today?", a2),
           ("How often are BeFrugal's rates read for this page?", a3)]

    body = f"""
<p class="disclosure">This page contains referral links. We earn points or cash if you sign up through them. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(s1)} {esc(s2)}</p></div>
{b.mini_cta(["befrugal"])}
<p>This page is information, not financial advice. It lists headline rates as BeFrugal's pages stated them and says nothing about how reliably a purchase tracks or how soon it pays. A rate can change within a day, and the rate BeFrugal shows when you activate is the one that counts.</p>
<h2>BeFrugal's rate at every store read on {long}</h2>
<p>Sorted by BeFrugal's headline rate, highest first, then by name. "Up to" means the top rate applies to some items or categories only; most earn less. "None" means the store's page showed no cash back. Dollar amounts come after the percentages because the two are not ranked against each other.{' "Not read" means there was no reading for that store on that day.' if any(r[3] is None or (has_before and r[2] is None) for r in rows) else ''}</p>
{b.TABLE_NOTE}
<div class="tablewrap"><table class="twosites"><thead><tr>{head}</tr></thead><tbody>{trs}</tbody></table></div>
<h2>Stores where BeFrugal shows more than Rakuten today</h2>
{gap_block}
<p>Every store read at both sites, with the higher headline marked: <a href="{BASE}{b.BF_PATH}">Rakuten vs BeFrugal rates today, store by store</a>. How the two sites differ on payouts and bonuses: <a href="{BASE}befrugal-vs-rakuten/">BeFrugal vs Rakuten</a>. What a new member has to do for BeFrugal's bonus: <a href="{BASE}befrugal-sign-up-bonus-how-it-works/">how BeFrugal's sign-up bonus works</a>.</p>
<h2>How to use these rates</h2>
<ul><li><strong>The headline is a ceiling when it says "up to".</strong> BeFrugal lists a rate for each category on its own store page, and the one for your item can be far below the headline.</li>
<li><strong>One cash back site per order.</strong> The store credits the last cash back link you came through, so pick one before you check out.</li>
<li><strong>BeFrugal is free to join.</strong> It is a separate site from Rakuten, with its own account and its own payout.</li></ul>
<h2>How the readings are taken</h2>
<p>Once a day, in the morning Pacific time, a script opens each store's public page on befrugal.com, one page at a time, and records the headline rate the page states. BeFrugal's page title gives the figure, and its rate box says whether that figure is an "up to" rate. The Rakuten column is the headline rate on Rakuten's page for the same store, read the same morning; every Rakuten reading is on <a href="{BASE}{b.RATES_TODAY}">Rakuten rates today, by store</a>.</p>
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
                       "The headline cash back rate on each store's public page on befrugal.com, one row per store per day.",
                       PATH, "befrugal-rates.csv", min(_csv_by_day("befrugal-rates.csv")), day)]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(TITLE)}</h1>'
               f'<p class="meta"><span>Rates read {long}{b.read_time(day)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    b.write(PATH + "index.html", b.layout(f"{TITLE} | {NAME}", desc, content, PATH,
                                          "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                          + f'<link rel="alternate" type="text/markdown" href="{BASE}{PATH}index.md">', og_type="article"))
    md_head = ("| Store | BeFrugal | " + ("BeFrugal, reading before | " if has_before else "") + "Rakuten |\n|---|---|"
               + ("---|" if has_before else "") + "---|\n")
    md_rows = "\n".join(f"| {r[0]} | {r[1]} | " + (f"{r[2] or 'Not read'} | " if has_before else "") + f"{r[3] or 'Not read'} |" for r in rows)
    md_gaps = ("\n".join(f"- {g[0]}: BeFrugal {_low(g[2])}, Rakuten {_low(g[1])}" for g in shown) if shown
               else "No store read at both sites showed a higher headline rate on BeFrugal.")
    b.write(PATH + "index.md",
            f"# {TITLE}\n\nSource: {SITE}{PATH}\nRates read: {day}\nPublisher: {NAME} (independent; this page carries disclosed referral links)\n\n"
            f"{s1} {s2}\n\n## BeFrugal's rate at every store read on {long}\n\n{md_head}{md_rows}"
            f"\n\n## Stores where BeFrugal shows more than Rakuten today\n\n{md_gaps}"
            f"\n\nEvery store read at both sites: {SITE}{b.BF_PATH}"
            + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq)
            + f"\n\n## Sources\n\n- BeFrugal store pages: https://www.befrugal.com/coupons/stores/\n- Rakuten store pages: https://www.rakuten.com/stores\n"
              f"- Our readings: {SITE}data/befrugal-rates.csv and {SITE}data/rakuten-rates.csv\n")
    return TITLE, summary.strip()
