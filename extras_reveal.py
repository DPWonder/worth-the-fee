"""One page rebuilt from the morning's Rakuten readings: /rakuten-big-deal-reveal-today/.

build.py calls two things here:
  write_pages()        in build(), next to extras_streaks.write_pages(); returns the paths built, for the sitemap
  llms_line(SITE)      one line for the "Live daily data" part of llms.txt

Every store, rate and date is build.py's own. BIG_DEAL holds what Rakuten's blog post "2026 Holiday Big Deal Reveal,
Part 2" announced: one store a day, with a rate. STORE_INDEX and STORE_HISTORY (research/rakuten-rates.csv) hold the rate
this site read on Rakuten's page for each store each morning, STORE_TERMS what Rakuten's page says does not earn, and
research/rakuten-named-events.csv the day the blog post was read. Nothing is estimated and no hour is given for a rate.

"Today" is the day of the newest reading, never the clock, so the page states only readings it has:
  newest reading on a day the blog names    the page is about that day's store, with the rate read that morning
  newest reading after the last named day   the page says the event ended and what each store showed on its day
  more than 14 days after the last day      no page
  newest reading over 2 days old during the event, or before its first day, or the day's store was not read: no page
When the clock is one day ahead of the newest reading, one sentence names the store announced for the clock's day as
announced and not yet read.

Store names link to this site's own pages (page_slug) and no rate in the table is a referral link. The join box and its
disclosure are build.py's mini_cta() and cta_html() for the "rakuten" entry of links.json."""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
NAMED = ROOT / "research" / "rakuten-named-events.csv"
PATH = "rakuten-big-deal-reveal-today/"
PUBLISHED = "2026-12-02"
EVENT = "Holiday Big Deal Reveal, Part 2"
BLOG = "https://www.rakuten.com/blog/holiday-big-deal-reveal-2026-part-2/"
EVENT_PAGE = "rakuten-holiday-big-deal-reveal-part-2-2026/"
KEEP_DAYS = 14   # the page is built for this many days after the last named day, then no longer
PATHS = []   # filled by write_pages(): the path of the page when it was built
_BUILT = []  # (title, description, path) when the page was built, for llms_line()


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_HISTORY") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _md(d):
    return date.fromisoformat(d).strftime("%B %-d")


def _listing(items):
    items = list(items)
    if not items:
        return ""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _cap(s):
    return s[:1].upper() + s[1:]


def _blog_read():
    """The day this site read the blog post, from research/rakuten-named-events.csv."""
    try:
        for r in csv.DictReader(NAMED.open()):
            if r.get("source", "").strip() == BLOG:
                return r["read"].strip()
    except Exception:
        pass
    return "2026-12-01"


def newest(b):
    """The day of the newest reading of any store, or None."""
    return max((h[-1][0] for h in b.STORE_HISTORY.values() if h), default=None)


def reading(b, store, day):
    """The rate read on Rakuten's page for a store on a day, or None when there is no reading for that day."""
    key = b.STORE_INDEX.get(store, ("", None, ""))[1]
    for d, r in b.STORE_HISTORY.get(key, []):
        if d == day:
            return r
    return None


def facts(b, day=None, clock=None, lookup=None):
    """Everything the page states, or None when no page is to be built.
    day: the newest reading's day (default: from the data). clock: the calendar day (default: date.today()).
    lookup(store, day) -> rate or None (default: the readings in build.py)."""
    deal = getattr(b, "BIG_DEAL", {})
    if not deal:
        return None
    day = day or newest(b)
    if not day:
        return None
    clock = str(clock or date.today())
    look = lookup or (lambda s, d: reading(b, s, d))
    order = sorted(deal.items(), key=lambda kv: kv[1][0])   # [(store, (day, announced))] in date order
    first, last = order[0][1][0], order[-1][1][0]
    if day < first or (date.fromisoformat(day) - date.fromisoformat(last)).days > KEEP_DAYS:
        return None
    rows = []
    for store, (d, ann) in order:
        prev = str(date.fromisoformat(d) - timedelta(days=1))
        rows.append({"store": store, "day": d, "announced": ann,
                     "read": look(store, d) if d <= day else None, "future": d > day,
                     "before": look(store, prev) if prev <= day else None, "before_future": prev > day})
    say = lambda r: b._say(r) + ("" if r == "None" else " cash back")
    by_day = {r["day"]: r for r in rows}
    named = _listing(f"{r['store']} ({r['announced']}, {_md(r['day'])})" for r in rows)
    f = {"day": day, "rows": rows, "first": first, "last": last, "named": named, "blog_read": _blog_read(),
         "store": None, "extra": [], "next": ""}
    if day in by_day:
        if (date.fromisoformat(clock) - date.fromisoformat(day)).days > 2:
            return None
        t = by_day[day]
        store, rate, ann = t["store"], t["read"], t["announced"]
        if rate is None:
            return None
        f.update(store=store, rate=rate, announced=ann, live=True)
        at = f"{store} at {b._say(rate)}" if rate != "None" else f"{store}, no cash back at our reading"
        f["title"] = f"Rakuten Big Deal Reveal today: {at}, {_long(day)}"
        f["s1"] = (f"On {_long(day)}{b.read_time(day)}, Rakuten's page for {store} showed {say(rate)}; Rakuten's blog had "
                   f"announced {ann} for {store} for that day in its {EVENT}.")
        got, want = b._pct(rate), b._pct(_cap(ann))
        if got is not None and want is not None and got < want:
            f["extra"].append(f"The rate this site read is lower than the {ann} the blog announced. The rate may have gone live "
                              f"later in the day than our reading, and this page will show the next reading tomorrow.")
        nxt = by_day.get(clock)
        if nxt and clock == str(date.fromisoformat(day) + timedelta(days=1)):
            f["next"] = (f"For {_long(clock)}, Rakuten's blog names {nxt['store']} at {nxt['announced']}: announced, not yet "
                         f"read by this site.")
        desc = (f"Read {_long(day)}: Rakuten's page for {store} showed {say(rate)}. Rakuten's blog announced {ann} for that "
                f"day's Big Deal Reveal.")
        if len(desc) > 160:
            desc = f"Read {_long(day)}: Rakuten's page for {store} showed {say(rate)}; the blog announced {ann}."
        f["desc"] = desc
        f["a1"] = " ".join([f["s1"]] + f["extra"] + ([f["next"]] if f["next"] else []))
    else:
        f["live"] = False
        f["title"] = f"Rakuten Big Deal Reveal, Part 2 ({_md(first)} to {date.fromisoformat(last).day}, {last[:4]}): what each store showed"
        shown = _listing(f"{r['store']} showed {say(r['read'])} on {_md(r['day'])}" if r["read"] is not None
                         else f"{r['store']} has no reading for {_md(r['day'])}" for r in rows)
        f["s1"] = (f"Rakuten's {EVENT} ended on {_long(last)}. On its announced day, at this site's morning reading of "
                   f"Rakuten's store page, {shown}.")
        short = ", ".join(f"{r['store']} {b._say(r['read'])}" for r in rows if r["read"] is not None)
        desc = f"Rakuten's Big Deal Reveal, Part 2 ended {_long(last)}. Read on each store's day: {short}."
        if len(desc) > 160:
            desc = f"Rakuten's Big Deal Reveal, Part 2 ended {_long(last)}: the rate this site read at each of its {len(rows)} stores on its day."
        f["desc"] = desc
        f["a1"] = (f"Rakuten's {EVENT} ended on {_long(last)}, and the blog post names no store for a later day. The last "
                   f"store named was {rows[-1]['store']}, at {rows[-1]['announced']} for {_long(last)}.")
    f["qa"] = [
        ("What is today's Rakuten Big Deal Reveal store?", f["a1"]),
        ("Does the Big Deal Reveal rate last all day?",
         f"Rakuten's blog post gives the day for each store. This site reads each store's page on rakuten.com once each "
         f"morning, and shows what it read that morning and the next morning. The blog post: {BLOG}"),
        (f"Which stores are in Rakuten's {EVENT}?",
         f"Rakuten's blog post, read {_long(f['blog_read'])}, names {len(rows)} stores, one a day: {named}."),
    ]
    return f


def _cell(rate, future):
    if rate is None:
        return "not yet read" if future else "no reading"
    return "No cash back" if rate == "None" else rate


def _table(b, f):
    e = b.esc

    def name(store):
        sl = b.page_slug(store)
        return f'<a href="{b.BASE}{sl}/">{e(store)}</a>' if sl else e(store)

    trs = "".join(
        f"<tr><td>{e(_md(r['day']))}</td><td>{name(r['store'])}</td><td>{e(_cap(r['announced']))}</td>"
        f"<td>{e(_cell(r['read'], r['future']))}</td><td>{e(_cell(r['before'], r['before_future']))}</td></tr>" for r in f["rows"])
    return ('<div class="tablewrap"><table><thead><tr><th>Day</th><th>Store</th><th>Announced by Rakuten</th>'
            "<th>Read on Rakuten's store page that morning</th><th>Rate the day before</th></tr></thead>"
            f"<tbody>{trs}</tbody></table></div>")


def _md_table(f):
    return ("| Day | Store | Announced by Rakuten | Read on Rakuten's store page that morning | Rate the day before |\n|---|---|---|---|---|\n"
            + "\n".join(f"| {_md(r['day'])} | {r['store']} | {_cap(r['announced'])} | {_cell(r['read'], r['future'])} | "
                        f"{_cell(r['before'], r['before_future'])} |" for r in f["rows"]) + "\n")


def _page(b, f):
    e = b.esc
    day, title, desc, qa, store = f["day"], f["title"], f["desc"], f["qa"], f["store"]
    long = _long(day)
    has_link = "rakuten" in b.LINKS
    terms = getattr(b, "STORE_TERMS", {}).get(store) if store else None
    addr = b.STORE_INDEX.get(store, ("", "", ""))[2] if store else ""
    src = f"https://www.rakuten.com/{addr}" if addr else "https://www.rakuten.com/stores"
    src_label = f"Rakuten: {store} store page (read daily)" if addr else "Rakuten: store pages (read daily)"
    more = "".join(f"<p>{e(x)}</p>" for x in f["extra"] + ([f["next"]] if f["next"] else []))
    terms_html = terms_md = ""
    if terms:
        h = f"What does not earn cash back at {store}"
        intro = f"As read on {_long(terms[0])} from the terms on Rakuten's page for {store}, restated in this site's words:"
        terms_html = f"<h2>{e(h)}</h2><p>{e(intro)}</p><ul>{''.join(f'<li>{e(x)}</li>' for x in terms[2])}</ul>"
        terms_md = f"## {h}\n\n{intro}\n\n" + "".join(f"- {x}\n" for x in terms[2]) + "\n"
    lead = (f"One row for each day in Rakuten's blog post, read {_long(f['blog_read'])}. \"Announced\" is the rate the post "
            f"states. The two readings are the headline rate on Rakuten's own page for the store, read once that morning and "
            f"once the morning before.")
    related = (f'<li><a href="{b.BASE}{EVENT_PAGE}">Rakuten\'s Holiday Big Deal Reveal, Part 2: the event as announced</a></li>'
               f'<li><a href="{b.BASE}rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li>'
               f'<li><a href="{b.BASE}rakuten-stores-at-15-percent-cash-back-today/">Stores at 15% or more on Rakuten today</a></li>')
    disclosure = ('<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. '
                  f'<a href="{b.BASE}disclosure/">How we earn</a>.</p>' if has_link else "")

    def answer(q, a):
        if BLOG in a:
            return e(a.replace(" The blog post: " + BLOG, "")) + f' <a rel="noopener" target="_blank" href="{BLOG}">Rakuten\'s blog post</a>.'
        return e(a)

    body = f"""
{disclosure}
<div class="answer"><p>{e(f["s1"])}</p></div>
{more}
<p>This page is information, not financial advice. It states what Rakuten's blog post announced and the headline rate read from the store's public page on rakuten.com once that morning. A rate can change within a day, and the rate shown when you activate is the one that counts.</p>
<h2>All five days</h2>
<p>{e(lead)}</p>
{_table(b, f)}
{terms_html}
<h2>Related pages</h2>
<ul>{related}</ul>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(q)}</strong><br>{answer(q, a)}</p>" for q, a in qa)}
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title. Nothing is typed in or estimated, and this page is rebuilt from that day's readings after every reading.</p>
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="{BLOG}">Rakuten blog: 2026 Holiday Big Deal Reveal, Part 2 (read {e(_long(f["blog_read"]))})</a></li><li><a rel="noopener" target="_blank" href="{e(src)}">{e(src_label)}</a></li><li><a href="{b.BASE}data/rakuten-rates.csv">Every reading as a file: rakuten-rates.csv</a></li></ul>
{b.cta_html(["rakuten"]) if has_link else ""}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": day, "datePublished": min(PUBLISHED, day), "mainEntityOfPage": b.SITE + PATH,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{e(title)}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{b.mini_cta(["rakuten"]) if has_link else ""}{body}</article></div>')
    b.write(PATH + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, PATH,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{PATH}index.md">', og_type="article"))
    b.write(PATH + "index.md",
            f"# {title}\n\nSource: {b.SITE}{PATH}\nRates read: {day}\nPublisher: {b.NAME} (independent; "
            f"{'this page carries a disclosed referral link' if has_link else 'no referral link on this page'})\n\n"
            f"{f['s1']}\n\n" + "".join(f"{x}\n\n" for x in f["extra"] + ([f["next"]] if f["next"] else []))
            + f"## All five days\n\n{lead}\n\n{_md_table(f)}\n{terms_md}"
            + "".join(f"## {q}\n\n{a}\n\n" for q, a in qa)
            + f"## Sources\n\n- Rakuten's blog post: {BLOG}\n- {src_label}: {src}\n- Every reading as a file: {b.SITE}data/rakuten-rates.csv\n\n"
            + f"The event as announced: {b.SITE}{EVENT_PAGE}\nToday's rate at every store: {b.SITE}rakuten-cash-back-rates-today-by-store/\n"
            + f"Stores at 15% or more today: {b.SITE}rakuten-stores-at-15-percent-cash-back-today/\n")
    return title, desc, PATH


def write_pages(build=None):
    """Builds the page when the day's readings allow. Returns the paths built, for the sitemap."""
    b = build or _b()
    PATHS.clear()
    _BUILT.clear()
    f = facts(b)
    if f:
        title, desc, path = _page(b, f)
        PATHS.append(path)
        _BUILT.append((title, desc, path))
    return list(PATHS)


def llms_line(site):
    """One line for the page when it was built; '' when it was not."""
    return "".join(f"- [{t}]({site}{p}): {d} Readings as CSV: {site}data/rakuten-rates.csv\n" for t, d, p in _BUILT)
