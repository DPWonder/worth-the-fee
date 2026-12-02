"""One page per Chase Sapphire card, rebuilt from the morning's readings: /chase-sapphire-preferred-bonus-today/ and
/chase-sapphire-reserve-bonus-today/.

build.py calls two things here and uses PATHS for the sitemap:
  write_pages()        in build(), after the combined Chase page and the topic hubs are written
  llms_line(SITE)      one line per page for the "Live daily data" part of llms.txt

Every figure and date is a string from research/card-offers.csv (date, card, source, points, spend, months). The referral
button, its dated offer line and its disclosure are build.py's own mini_cta() and cta_html() for the "chase" entry of
links.json, which names that link "Chase Sapphire cards"; no referral address is written here.

write_pages() also adds a link to both pages on the combined page (CARD_PATH) and on the Chase topic hub, next to the
link the hub already carries to the combined page."""
import csv
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
CARDS = ROOT / "research" / "card-offers.csv"
MAX_ROWS = 60
PAGES = {
    "Chase Sapphire Preferred": {"path": "chase-sapphire-preferred-bonus-today/",
                                 "title": "Chase Sapphire Preferred bonus today: public vs referral offer",
                                 "link": "Sapphire Preferred bonus today"},
    "Chase Sapphire Reserve": {"path": "chase-sapphire-reserve-bonus-today/",
                               "title": "Chase Sapphire Reserve bonus today: points and spend required",
                               "link": "Sapphire Reserve bonus today"},
}
PATHS = []   # filled by write_pages(): the path of each page built this time
_BUILT = []  # (title, description, path) of each page built this time, for llms_line()
SOURCE_NAME = {"public": "Chase's public page", "referral": "Refer-a-friend page"}


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "CARD_PATH") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _val(points):
    return int(points.replace(",", ""))


def _rows(card, rows=None):
    """Every reading of one card that has a date and a point figure, newest first, public before referral on a day."""
    if rows is None:
        try:
            rows = list(csv.DictReader(CARDS.open()))
        except Exception:
            rows = []
    got = [r for r in rows if r.get("card") == card and r.get("source") in SOURCE_NAME
           and re.fullmatch(r"\d{4}-\d\d-\d\d", r.get("date") or "") and re.fullmatch(r"\d{1,3}(,\d{3})+", r.get("points") or "")]
    return sorted(sorted(got, key=lambda r: r["source"]), key=lambda r: r["date"], reverse=True)


def _terms(r):
    """' after $5,000 of purchases in the first 3 months', or '' when the reading has no spending figure."""
    if not r.get("spend"):
        return ""
    return f' after {r["spend"]} of purchases' + (f' in the first {r["months"]} months' if r.get("months") else "")


def _days(n):
    return f"{n} day" + ("" if n == 1 else "s")


def facts(card, rows=None):
    """Everything one page states, worked out from the file. None when the card has no public or referral reading."""
    rows = _rows(card, rows)
    if not rows:
        return None
    last = rows[0]["date"]
    now = {r["source"]: r for r in rows if r["date"] == last}
    pub, ref = now.get("public"), now.get("referral")
    lead_src = "public" if pub else "referral"
    lead = now[lead_src]
    owner = "Chase's public page" if pub else "the refer-a-friend page this site links to"
    answer = f"As read on {_long(last)}, {owner} offered {lead['points']} points for the {card}{_terms(lead)}."
    compare = ""
    if pub and ref:
        x, y = _val(pub["points"]), _val(ref["points"])
        how = ("the same number of points as the public page" if x == y else
               f"{y - x:,} more points than the public page" if y > x else f"{x - y:,} fewer points than the public page")
        no_spend = "" if ref.get("spend") else "; no spending figure was recorded from that page"
        compare = (f"The refer-a-friend page this site links to showed {ref['points']} points{_terms(ref)} that day, "
                   f"{how}{no_spend}.")
    elif pub:
        compare = "The refer-a-friend page this site links to was not read that day."
    # the history sentence: the same source as the answer, across every day on file
    series = {}
    for r in rows:
        if r["source"] == lead_src:
            series[r["date"]] = r["points"]
    n, first = len(series), min(series)
    hi, lo = max(series.values(), key=_val), min(series.values(), key=_val)
    hi_day = max(d for d, p in series.items() if p == hi)
    page_name = "Chase's public page" if pub else "the refer-a-friend page"
    if n == 1:
        history = "This is the first day of readings; the table below grows by one row each day."
    elif hi == lo:
        history = (f"This site has read {page_name} for this card on {n} days since {_long(first)}; "
                   f"every reading was {hi} points.")
    else:
        history = (f"This site has read {page_name} for this card on {n} days since {_long(first)}; "
                   f"the highest offer recorded was {hi} points and the lowest was {lo}.")
    return {"card": card, "rows": rows, "last": last, "first": min(r["date"] for r in rows), "pub": pub, "ref": ref,
            "lead": lead, "page_name": page_name, "answer": answer, "compare": compare, "history": history,
            "n": n, "series_first": first, "hi": hi, "lo": lo, "hi_day": hi_day}


def faq(f):
    """Three questions in a shopper's words, each answered only from the readings on file."""
    card, lead, last = f["card"], f["lead"], _long(f["last"])
    since = _long(f["series_first"])
    q1 = (f"Is the {card} {lead['points']} offer the best right now?",
          f"The highest offer this site has recorded on {f['page_name']} for the {card} is {f['hi']} points, last read on "
          f"{_long(f['hi_day'])}. Readings exist for {_days(f['n'])}, starting {since}; this site has no reading from before "
          f"that day, so it cannot say whether an earlier offer was higher.")
    if lead.get("spend"):
        a2 = (f"On {last}, {f['page_name']} stated {lead['spend']} of purchases"
              + (f" in the first {lead['months']} months" if lead.get("months") else "") + f" to earn {lead['points']} points.")
    else:
        a2 = f"The reading on {last} recorded {lead['points']} points and no spending figure."
    q2 = (f"How much do you have to spend to get the {card} bonus?", a2)
    if f["pub"] and f["ref"]:
        a3 = f"On {last}: {f['compare']} The public page: {f['pub']['points']} points{_terms(f['pub'])}."
    else:
        a3 = f"Only one of the two pages has a reading for {last}, so the two cannot be compared for that day. {f['answer']}"
    q3 = (f"Is the {card} referral bonus higher than the public offer?", a3)
    return [q1, q2, q3]


def _table(f, e):
    trs = "".join(
        f'<tr><td>{_long(r["date"])}</td><td>{e(SOURCE_NAME[r["source"]])}</td><td>{e(r["points"])}</td>'
        f'<td>{e(r.get("spend") or "Not recorded")}</td><td>{e(r.get("months") or "Not recorded")}</td></tr>'
        for r in f["rows"][:MAX_ROWS])
    return ('<div class="tablewrap"><table><thead><tr><th>Read on</th><th>Page read</th><th>Bonus points</th>'
            f'<th>Spending required</th><th>Months to spend it</th></tr></thead><tbody>{trs}</tbody></table></div>')


def _public_url(card):
    try:
        import offers
        return offers.PUBLIC.get(card, "")
    except Exception:
        return ""


def _page(b, f):
    e = b.esc
    card, meta = f["card"], PAGES[f["card"]]
    path, title = meta["path"], meta["title"]
    other = next(c for c in PAGES if c != card)
    short = card.replace("Chase ", "")
    lead = f["lead"]
    desc = (f"Read {_long(f['last'])}: {f['page_name']} showed {lead['points']} points for the {short}{_terms(lead)}. "
            f"Every daily reading in one table.")
    if len(desc) > 160:
        desc = f"Read {_long(f['last'])}: {f['page_name']} showed {lead['points']} points for the {short}{_terms(lead)}."
    qa = faq(f)
    has_link = "chase" in b.LINKS
    answer = f["answer"] + (" " + f["compare"] if f["compare"] else "")
    shown = min(len(f["rows"]), MAX_ROWS)
    table_note = ("One row for each page read on each day, newest first"
                  + (f", the newest {MAX_ROWS} rows" if len(f["rows"]) > MAX_ROWS else "")
                  + ". A day or a page is missing when it could not be read, and a cell says \"Not recorded\" when the "
                    "sentence read gave no figure for it.")
    disclosure = ("This page is information, not financial advice. Chase can show a different offer to different people, in a "
                  "branch or after you sign in; the page you apply on is the one that counts."
                  + (" The button is this site's refer-a-friend link, and the person who runs this site earns Chase points if "
                     "you are approved through it." if has_link else ""))
    pub_url = _public_url(card)
    sources = ((f'<li><a rel="nofollow" href="{e(pub_url)}">Chase: {e(short)}</a></li>' if pub_url else "")
               + ("<li>Chase refer-a-friend page (the button above)</li>" if has_link else "")
               + f'<li><a href="{b.BASE}data/card-offers.csv">Every reading as a file (CSV)</a></li>')
    body = f"""
<div class="answer"><p>{e(answer)}</p></div>
<p class="readrange">{e(f["history"])}</p>
{b.mini_cta(["chase"]) if has_link else ""}
<p>{e(disclosure)}</p>
<h2>Every reading of the {e(short)} offer</h2>
{_table(f, e)}
<p>{e(table_note)}</p>
<h2>Questions</h2>
{"".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in qa)}
<h2>How this is read</h2>
<p>Once a day a script opens Chase's public page for the card and the refer-a-friend page this site links to, and records the welcome offer sentence from each. Nothing is typed in or estimated.</p>
<h2>Related pages</h2>
<ul><li><a href="{b.BASE}{PAGES[other]["path"]}">{e(other)} bonus today</a>: the same table for the other card</li>
<li><a href="{b.BASE}{b.CARD_PATH}">Chase Sapphire bonus today</a>: both cards side by side, public page against referral page</li>
<li><a href="{b.BASE}chase-sapphire-referral-vs-public-offer/">Chase Sapphire referral offer against the public offer</a></li>
<li><a href="{b.BASE}chase-sapphire-welcome-bonus-spending-requirement/">The welcome bonus spending requirement</a>: what counts as spending</li></ul>
{b.data_note_html("card-offers.csv", "date, card, source, points, spend, months")}<h2>Sources</h2>
<ul>{sources}</ul>
{b.cta_html(["chase"]) if has_link else ""}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": f["last"], "datePublished": f["first"], "mainEntityOfPage": b.SITE + path,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}]
    ld = b.gen_ld(ld, "chase") + [b.dataset_ld(f"{card} welcome offer, read daily", desc, path, "card-offers.csv",
                                               f["first"], f["last"])]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}chase-sapphire/">Chase Sapphire</a></nav><article class="prose"><h1>{e(title)}</h1>'
               f'<p class="meta"><span>Offer read {_long(f["last"])}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    b.write(path + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, path,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{path}index.md">', og_type="article"))
    md_rows = "\n".join(f'| {r["date"]} | {SOURCE_NAME[r["source"]]} | {r["points"]} | {r.get("spend") or "Not recorded"} | '
                        f'{r.get("months") or "Not recorded"} |' for r in f["rows"][:MAX_ROWS])
    b.write(path + "index.md",
            f"# {title}\n\nSource: {b.SITE}{path}\nOffer read: {f['last']}\nPublisher: {b.NAME} (independent; "
            f"{'this page carries a disclosed referral link' if has_link else 'no referral link on this page'})\n\n"
            f"{answer}\n\n{f['history']}\n\n"
            f"| Read on | Page read | Bonus points | Spending required | Months to spend it |\n|---|---|---|---|---|\n{md_rows}\n\n"
            + "".join(f"## {q}\n\n{a}\n\n" for q, a in qa)
            + f"Both cards side by side: {b.SITE}{b.CARD_PATH}\n")
    return title, desc, path, shown


def _link_from(b):
    """A link to each built page on the combined page and on the Chase hub. Each is added once, and only where the page
    already carries the words it is placed next to."""
    if not PATHS:
        return
    built = [(m["path"], c, m["link"]) for c, m in PAGES.items() if m["path"] in PATHS]
    f = b.OUT / b.CARD_PATH / "index.html"
    if f.exists():
        page, mark = f.read_text(), "<h2>Every reading</h2>"
        if mark in page and 'class="percard"' not in page:
            links = " and ".join(f'<a href="{b.BASE}{p}">{html.escape(c)} bonus today</a>' for p, c, _ in built)
            f.write_text(page.replace(mark, f'<p class="percard">One card at a time, with every reading and the spending '
                                            f'required: {links}.</p>' + mark, 1))
        md = b.OUT / b.CARD_PATH / "index.md"
        if md.exists() and PATHS[0] not in md.read_text():
            md.write_text(md.read_text().rstrip("\n") + "\n\n"
                          + "\n".join(f"{c} alone, every reading: {b.SITE}{p}" for p, c, _ in built) + "\n")
    hub = b.OUT / b.TOPICS["chase"]["slug"] / "index.html"
    if hub.exists():
        page = hub.read_text()
        mark = f'<a href="{b.BASE}{b.CARD_PATH}">Chase Sapphire bonus today</a>'
        if mark in page and f'href="{b.BASE}{built[0][0]}"' not in page:
            hub.write_text(page.replace(mark, mark + "".join(
                f' &middot; <a href="{b.BASE}{p}">{html.escape(t)}</a>' for p, _, t in built), 1))


def write_pages(build=None):
    """Builds each card's page when the file has a reading for it, then links them. Returns the paths built, for the sitemap."""
    b = build or _b()
    PATHS.clear()
    _BUILT.clear()
    for card in PAGES:
        f = facts(card)
        if not f:
            continue
        title, desc, path, _ = _page(b, f)
        PATHS.append(path)
        _BUILT.append((title, desc, path))
    _link_from(b)
    return list(PATHS)


def llms_line(site):
    """One line per page built, with the day's figure; '' when none was built."""
    return "".join(f"- [{t}]({site}{p}): {d} Readings as CSV: {site}data/card-offers.csv\n" for t, d, p in _BUILT)
