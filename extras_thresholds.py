"""Three pages rebuilt from the morning's Rakuten readings, each titled with the question it answers:
/rakuten-stores-at-10-percent-cash-back-today/, /rakuten-stores-at-15-percent-cash-back-today/ and
/rakuten-travel-sites-10-percent-or-more-today/.

build.py calls two things here:
  write_pages()        in build(), next to extras_chase.write_pages(); returns the paths built, for the sitemap
  llms_line(SITE)      one line per page for the "Live daily data" part of llms.txt

Every rate, store name and date is build.py's own: STORE_INDEX and STORE_HISTORY (research/rakuten-rates.csv), _pct() for
the number in a rate, page_slug() for a store's page on this site, read_time() for the time of the reading. The travel
stores are the rows of research/store-categories.csv whose category is travel. Only percentage rates count: "None" and
dollar amounts are never at or above a threshold. The join box and its disclosure are build.py's mini_cta() and cta_html()
for the "rakuten" entry of links.json; store names link to this site's own pages and no rate in a table is a referral link.

The pages stay when a reading is missing: they show the newest one there is and name its day (owner 2026-12-22; until then no page was built when it was
over 2 days old, and an address assistants send people to would have answered 404)."""
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
CATS = ROOT / "research" / "store-categories.csv"
PUBLISHED = "2026-12-02"
TRAVEL_TODAY = "rakuten-travel-cash-back-today/"   # build.py's page for every travel store; linked when it was built
PAGES = [
    {"id": "10", "min": 10, "travel": False, "path": "rakuten-stores-at-10-percent-cash-back-today/",
     "q": "Which stores are 10% cash back on Rakuten today?", "link": "Stores at 10% or more on Rakuten today"},
    {"id": "15", "min": 15, "travel": False, "path": "rakuten-stores-at-15-percent-cash-back-today/",
     "q": "Which stores are 15% cash back on Rakuten today?", "link": "Stores at 15% or more on Rakuten today"},
    {"id": "travel", "min": 10, "travel": True, "path": "rakuten-travel-sites-10-percent-or-more-today/",
     "q": "Which Rakuten travel sites pay 10% or more today?", "link": "Travel sites at 10% or more on Rakuten today"},
]
OLD_READINGS = True   # False = the rule until 2026-12-22: no page when the newest reading is over 2 days old
PATHS = []   # filled by write_pages(): the path of each page built this time
_BUILT = []  # (title, description, path) of each page built this time, for llms_line()
UP_TO_NOTE = ('"Up to" in a rate means the top rate applies to some items or categories at that store only, and other items '
              'earn less. A headline rate can also carry conditions, such as new customers only or certain plans or items, '
              "and Rakuten's own page for the store states them.")


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_HISTORY") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _listing(items):
    items = list(items)
    if not items:
        return ""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _stores(n):
    return f"{n} store" + ("" if n == 1 else "s")


def _travel_names():
    try:
        return {r["store"] for r in csv.DictReader(CATS.open()) if (r.get("category") or "").strip().lower() == "travel"}
    except Exception:
        return set()


def readings(b):
    """(day, [(store, rate, number or None)]) for every tracked store read on the newest day, highest percentage first;
    a rate that is not a percentage sorts last. (None, []) when there is no reading."""
    days = [h[-1][0] for h in b.STORE_HISTORY.values() if h]
    if not days:
        return None, []
    last = max(days)
    if not OLD_READINGS and (date.today() - date.fromisoformat(last)).days > 2:
        return None, []
    rows = []
    for name, (_, key, _) in b.STORE_INDEX.items():
        h = b.STORE_HISTORY.get(key, [])
        if h and h[-1][0] == last:
            rows.append((name, h[-1][1], b._pct(h[-1][1])))
    rows.sort(key=lambda r: (r[2] is None, -(r[2] or 0), r[0].lower()))
    return last, rows


def facts(b, page, day=None, rows=None):
    """Everything one page states. None when there is no usable reading, or (travel page) no travel store was read."""
    if day is None:
        day, rows = readings(b)
    if not day or not rows:
        return None
    m = page["min"]
    if page["travel"]:
        travel = _travel_names()
        pool = [r for r in rows if r[0] in travel]
        if not pool:
            return None
        kind = "travel sites"
    else:
        pool, kind = rows, "stores"
    hit = [r for r in pool if r[2] is not None and r[2] >= m]
    n, k = len(pool), len(hit)
    when = f"On {_long(day)}{b.read_time(day)}"
    named = lambda g: _listing(f"{r[0]} ({b._say(r[1])})" for r in g)
    if page["travel"]:
        of = f"the {n} travel sites this site reads on Rakuten each day"
        if k == 0:
            pct = [r for r in pool if r[2]]
            s1 = (f"{when}, none of {of} showed a headline rate of {m}% or more"
                  + (f"; the highest read {'was' if len(pct[:3]) == 1 else 'were'} {named(pct[:3])}." if pct else "."))
        else:
            s1 = (f"{when}, {k} of {of} showed a headline rate of {m}% or more: {named(hit[:3])}"
                  + (f", with {k - 3} more in the table below." if k > 3 else "."))
    else:
        of = f"the {n} stores this site reads on Rakuten each day"
        if k == 0:
            s1 = f"{when}, none of {of} showed a headline rate of {m}% or more."
        elif k <= 3:
            s1 = f"{when}, {k} of {of} showed a headline rate of {m}% or more: {named(hit)}."
        else:
            s1 = f"{when}, {k} of {of} showed a headline rate of {m}% or more; the first three by rate were {named(hit[:3])}."
    short = lambda g: ", ".join(f"{r[0]} ({b._say(r[1])})" for r in g)
    head = f"Read {_long(day)}: {k} of {n} {'Rakuten travel sites' if page['travel'] else 'tracked stores'} showed {m}% or more{'' if page['travel'] else ' on Rakuten'}"
    desc = head + "."
    for cut in (3, 2, 1):
        top = hit[:cut] if hit else ([r for r in pool if r[2]][:cut] if page["travel"] else [])
        if not top:
            break
        cand = f"{head}. {'Top' if hit else 'Highest read'}: {short(top)}."
        if len(cand) <= 158:
            desc = cand
            break
    upto = sum(1 for r in hit if r[1].startswith("Up to"))
    return {"page": page, "day": day, "pool": pool, "hit": hit, "n": n, "k": k, "min": m, "kind": kind, "s1": s1,
            "desc": desc, "upto": upto, "all": rows}


def faq(b, f, others):
    """Three questions in a shopper's words, each answered only from the day's readings. others: {page id: facts}."""
    page, m, day, k, n = f["page"], f["min"], _long(f["day"]), f["k"], f["n"]
    named = lambda g: _listing(f"{r[0]} ({b._say(r[1])})" for r in g)
    if k > 10:
        a1 = f["s1"] + f" The first ten by rate: {named(f['hit'][:10])}. The table on this page lists all {k}."
    elif k > 3:
        a1 = f["s1"] + f" All {k}: {named(f['hit'])}."
    else:
        a1 = f["s1"]
    if k == 1:
        a2 = (f"\"Up to\" means the top rate applies to some items or categories at that store only, and other items earn less. "
              f"The one {f['kind'][:-1]} at {m}% or more on {day}, {f['hit'][0][0]}, was stated "
              f"{'with' if f['upto'] else 'without'} \"up to\".")
    elif k:
        a2 = (f"\"Up to\" means the top rate applies to some items or categories at that store only, and other items earn less. "
              f"Of the {k} {f['kind'] if k != 1 else f['kind'][:-1]} at {m}% or more on {day}, {f['upto']} "
              f"{'was' if f['upto'] == 1 else 'were'} stated with \"up to\" and {k - f['upto']} without it.")
    else:
        a2 = ("\"Up to\" means the top rate applies to some items or categories at that store only, and other items earn less. "
              f"No {f['kind'][:-1]} read on {day} showed {m}% or more, with or without \"up to\".")
    q2 = (f"What does \"up to {m}%\" cash back mean on Rakuten?", a2)
    if page["travel"]:
        pct = [r for r in f["pool"] if r[2]]
        if pct:
            top = [r for r in pct if r[2] == pct[0][2]]
            a3 = (f"On {day}, the highest headline rate among the {n} travel sites read was {pct[0][2]:g}%, shown by "
                  f"{_listing(r[0] for r in top)}.")
        else:
            a3 = f"On {day}, none of the {n} travel sites read showed a percentage rate."
        q3 = ("Which Rakuten travel site has the highest cash back today?", a3)
    else:
        o = others.get("15" if page["id"] == "10" else "10")
        if o:
            a3 = (f"On {day}, {o['k'] if o['k'] else 'none'} of the {o['n']} stores read showed a headline rate of {o['min']}% or more"
                  + (f", among them {named(o['hit'][:5])}." if o["k"] else "."))
        else:
            a3 = f"There is no reading for {day} to count."
        q3 = (f"How many Rakuten stores are at {'15' if page['id'] == '10' else '10'}% or more today?", a3)
    return [(page["q"], a1), q2, q3]


def _how(rate, store=None, terms=None):
    t = (terms or {}).get(store)
    if t:
        up = "Top rate; some items earn less. " if rate.startswith("Up to") else ""
        return f"{up}Rakuten's terms, read {date.fromisoformat(t[0]).strftime('%b %-d')}: {t[1]}."
    return 'Stated with "up to"' if rate.startswith("Up to") else ('Stated without "up to"' if rate.endswith("%") else "Not a percentage")


def _table(b, rows, day):
    e = b.esc

    def name(store):
        sl = b.page_slug(store)
        return f'<a href="{b.BASE}{sl}/">{e(store)}</a>' if sl else e(store)

    terms = getattr(b, "STORE_TERMS", {})
    trs = "".join(f"<tr><td>{name(s)}</td><td>{e(r)}</td><td>{e(_how(r, s, terms))}</td></tr>" for s, r, _ in rows)
    return (f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rate on {date.fromisoformat(day).strftime("%b %-d")}</th>'
            f'<th>Conditions we have read</th></tr></thead><tbody>{trs}</tbody></table></div>')


def _md_table(rows):
    return ("| Store | Rate | \"Up to\" or not |\n|---|---|---|\n"
            + "\n".join(f"| {s} | {r} | {_how(r)} |" for s, r, _ in rows) + "\n")


def _page(b, f, others):
    e = b.esc
    page, day, m, k, n = f["page"], f["day"], f["min"], f["k"], f["n"]
    path = page["path"]
    title = f"{page['q']} {date.fromisoformat(day).strftime('%B %Y')}"
    desc = f["desc"]
    qa = faq(b, f, others)
    has_link = "rakuten" in b.LINKS
    has_travel = any(c["path"] == TRAVEL_TODAY for c in getattr(b, "CATEGORIES", []))
    long = _long(day)
    if page["travel"]:
        if k:
            h2 = f"Travel sites at {m}% or more on {long}"
            lead = ((f"The one travel site of the {n} read that showed a headline rate of {m}% or more. " if k == 1 else
                     f"The {k} of the {n} travel sites read that showed a headline rate of {m}% or more, highest first. ")
                    + f"The other {n - k} showed less, no cash back, or an amount in dollars.")
            shown = f["hit"]
        else:
            h2 = f"The {n} travel sites read on {long}, none at {m}% or more"
            lead = (f"No travel site read that day reached {m}%, so this table lists every travel site read with the rate it "
                    f"showed, highest first. \"None\" means the store's Rakuten page showed no cash back.")
            shown = f["pool"]
    else:
        h2 = f"Stores at {m}% or more on {long}"
        lead = (f"Every one of the {n} stores read that showed a headline rate of {m}% or more, highest first. Stores that "
                f"showed less, no cash back, or an amount in dollars are left out." if k else
                f"No store read that day showed a headline rate of {m}% or more, so there is nothing to list.")
        shown = f["hit"]
    table = _table(b, shown, day) if shown else ""
    sib = [p for p in PAGES if p is not page and p["id"] in others]
    related = "".join(f'<li><a href="{b.BASE}{p["path"]}">{e(p["link"])}</a></li>' for p in sib)
    if has_travel:
        related += (f'<li><a href="{b.BASE}{TRAVEL_TODAY}">Rakuten cash back at travel sites today</a>: every travel site read, '
                    f'with the day before and where each rate stands</li>')
    related += (f'<li><a href="{b.BASE}{b.HILO_PATH}">Stores at their highest Rakuten rate today</a></li>'
                f'<li><a href="{b.BASE}rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li>')
    disclosure = ('<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. '
                  f'<a href="{b.BASE}disclosure/">How we earn</a>.</p>' if has_link else "")
    body = f"""
{disclosure}
<div class="answer"><p>{e(f["s1"])}</p></div>
<p>This page is information, not financial advice. It lists the headline rate read from each store's public page on rakuten.com once that morning and, for the stores where it has been read, a condition from Rakuten's terms on that page with the day it was read. A rate can change within a day, and the rate shown when you activate is the one that counts.</p>
<h2>{e(h2)}</h2>
<p>{e(lead)}</p>
{table}
<p>{e(UP_TO_NOTE)}</p>
<h2>Related pages</h2>
<ul>{related}</ul>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(q)}</strong><br>{e(a)}</p>" for q, a in qa)}
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title. Nothing is typed in or estimated, and this page is rebuilt from that day's readings after every reading.</p>
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{b.BASE}how-we-check-facts/">How this site checks facts</a></li><li><a href="{b.BASE}data/rakuten-rates.csv">Every reading as a file: rakuten-rates.csv</a></li></ul>
{b.cta_html(["rakuten"]) if has_link else ""}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": day, "datePublished": min(PUBLISHED, day), "mainEntityOfPage": b.SITE + path,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{e(page["q"])}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{b.mini_cta(["rakuten"]) if has_link else ""}{body}</article></div>')
    b.write(path + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, path,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{path}index.md">', og_type="article"))
    b.write(path + "index.md",
            f"# {title}\n\nSource: {b.SITE}{path}\nRates read: {day}\nPublisher: {b.NAME} (independent; "
            f"{'this page carries a disclosed referral link' if has_link else 'no referral link on this page'})\n\n"
            f"{f['s1']}\n\n## {h2}\n\n{lead}\n\n" + (_md_table(shown) + "\n" if shown else "") + f"{UP_TO_NOTE}\n\n"
            + "".join(f"## {q}\n\n{a}\n\n" for q, a in qa)
            + f"Today's rate at every store: {b.SITE}rakuten-cash-back-rates-today-by-store/\n")
    return title, desc, path


def write_pages(build=None):
    """Builds each page the day's readings allow. Returns the paths built, for the sitemap."""
    b = build or _b()
    PATHS.clear()
    _BUILT.clear()
    day, rows = readings(b)
    got = {p["id"]: f for p in PAGES if (f := facts(b, p, day, rows))}
    for p in PAGES:
        if p["id"] not in got:
            continue
        title, desc, path = _page(b, got[p["id"]], got)
        PATHS.append(path)
        _BUILT.append((title, desc, path))
    return list(PATHS)


def llms_line(site):
    """One line per page built, with the day's count; '' when none was built."""
    return "".join(f"- [{t}]({site}{p}): {d} Readings as CSV: {site}data/rakuten-rates.csv\n" for t, d, p in _BUILT)
