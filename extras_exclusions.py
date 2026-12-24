"""One page rebuilt from research/store-terms.csv, titled with the question it answers:
/rakuten-exclusions-by-store/ ("What is excluded from Rakuten cash back?").

build.py calls two things here:
  write_pages()        in build(), next to extras_thresholds.write_pages(); returns the paths built, for the sitemap
  llms_line(SITE)      one line for the "Live daily data" part of llms.txt

Every store name, date and clause is build.py's own STORE_TERMS (store -> (day read, one-line summary, [items])), which
is this site's plain-word restatement of the Terms & Exclusions on the store's Rakuten page on the day given. The page is
a hub: one line per store, linked to the store's page on this site (page_slug()) where the full list lives. The counts in
the first paragraph come from the keyword tests in TESTS, each run over the sentences of a store's row; a store counts
once per test. The join box and its disclosure are build.py's mini_cta() and cta_html() for the "rakuten" entry of
links.json; store names link to this site's own pages and nothing in the table is a referral link.

No page is built when the file is missing or empty."""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
PATH = "rakuten-exclusions-by-store/"
PUBLISHED = "2026-12-02"
Q = "What is excluded from Rakuten cash back?"
PATHS = []   # filled by write_pages(): the path of the page when it was built
_BUILT = []  # (title, description, path) when built, for llms_line()
RELATED = [   # (slug under content/, link text); a link is shown only when content/<slug>.md exists
    ("rakuten-bonus-qualifying-purchase-what-counts", "What counts as a qualifying purchase for the Rakuten bonus"),
    ("rakuten-missing-cash-back-what-to-do", "Rakuten cash back is missing: what to do"),
    ("rakuten-cash-back-rates-today-by-store", "Rakuten cash back rates today, by store"),
    ("how-does-rakuten-work-step-by-step", "How Rakuten works, step by step"),
]

_COUPON = re.compile(r"\b(coupon|promo)", re.I)
_NOT_ON = re.compile(r"\b(not (listed|found) on|outside) Rakuten\b", re.I)
_VOID = re.compile(r"\bvoids?\b|\bearn nothing\b", re.I)
_GIFT = re.compile(r"\bgift cards?\b", re.I)
_NEW = re.compile(r"\bnew [\w.'-]+ customers only\b|\bfirst-time orders only\b|\bfirst enrollment only\b", re.I)
_APP = re.compile(r"\bin the [\w .&'-]*\bapp\b", re.I)
_NOTHING = re.compile(r"\bearns? nothing\b", re.I)

# (id, how the count is worded after "N of M stores' terms read", test on one sentence). Each test is narrow on purpose:
# a sentence it does not recognise is left out of the count, never guessed in.
TESTS = [
    ("gift", "mention gift cards", lambda s: bool(_GIFT.search(s))),
    ("coupon", "say a coupon code not listed on Rakuten voids or may void the cash back",
     lambda s: bool(_COUPON.search(s) and _NOT_ON.search(s) and _VOID.search(s))),
    ("new", "limit cash back to new customers or to a first order or enrollment", lambda s: bool(_NEW.search(s))),
    ("app", "say purchases made in a named app earn nothing", lambda s: bool(_APP.search(s) and _NOTHING.search(s))),
]


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_TERMS") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _short(d):
    return date.fromisoformat(d).strftime("%b %-d")


def _clause(short):
    """The one-line summary as a sentence: first letter capitalised, one period at the end."""
    s = short.strip().rstrip(".")
    return (s[:1].upper() + s[1:] + ".") if s else ""


def matches(terms, test):
    """The stores whose summary or any item passes a test, in the file's order."""
    return [store for store, (_, short, items) in terms.items() if any(test(x) for x in [short] + list(items))]


def facts(b):
    """Everything the page states, or None when no store's terms have been read."""
    terms = getattr(b, "STORE_TERMS", {}) or {}
    if not terms:
        return None
    n = len(terms)
    day = max(t[0] for t in terms.values())
    counts = [(tid, says, len(matches(terms, test))) for tid, says, test in TESTS]
    counts = [c for c in counts if c[2]]
    rows = sorted(((s, t[0], _clause(t[1])) for s, t in terms.items()), key=lambda r: r[0].lower())
    stated = [f"{k} of {n} stores' terms read {says}" for _, says, k in counts]
    s1 = (f"This site has read the Terms & Exclusions on Rakuten's own page for {n} store{'' if n == 1 else 's'}, "
          f"the newest on {_long(day)}." + (" " + "; ".join(stated) + "." if stated else ""))
    by = {tid: k for tid, _, k in counts}
    head = f"Rakuten's exclusions at {n} stores, newest read {_long(day)}"
    desc = head + ". One line per store."
    extra = []
    if "gift" in by:
        extra.append(f"{by['gift']} of {n} mention gift cards")
    if "coupon" in by:
        extra.append(f"{by['coupon']} a coupon code not listed on Rakuten")
    for cut in (2, 1):
        cand = f"{head}: {', '.join(extra[:cut])}. One line per store."
        if extra[:cut] and len(cand) <= 158:
            desc = cand
            break
    return {"n": n, "day": day, "counts": counts, "by": by, "rows": rows, "s1": s1, "desc": desc}


def faq(f):
    """Three questions in a shopper's words, each answered only from the counts and from where Rakuten shows the terms."""
    n, day, by = f["n"], _long(f["day"]), f["by"]
    a1 = ("It depends on the store, and the store's page on Rakuten states it under Terms & Exclusions. "
          f"As of {day}, {by.get('gift', 0)} of {n} stores' terms read mention gift cards.")
    a2 = ("It depends on the store, and the store's page on Rakuten states it under Terms & Exclusions. "
          f"As of {day}, {by.get('coupon', 0)} of {n} stores' terms read say a coupon code not listed on Rakuten voids or may "
          "void the cash back.")
    a3 = ("On the store's own page on rakuten.com, under Terms & Exclusions. The list shown there when the shopping trip is "
          "activated is the one that applies.")
    return [("Do gift cards earn Rakuten cash back?", a1),
            ("Does using a coupon code void Rakuten cash back?", a2),
            ("Where does Rakuten list a store's exclusions?", a3)]


def _table(b, rows):
    e = b.esc

    def name(store):
        sl = b.page_slug(store)
        return f'<a href="{b.BASE}{sl}/">{e(store)}</a>' if sl else e(store)

    def hist(store):
        """(rate today, 'highest X in N daily readings') from build.py's own readings, or ('', '') when there are none."""
        idx = b.STORE_INDEX.get(store)
        h = b.STORE_HISTORY.get(idx[1], []) if idx else []
        if not h:
            return "", ""
        nums = [(b._pct(r), r) for _, r in h if b._pct(r) is not None]
        top = max(nums)[1] if nums else ""
        n = len(h)
        return h[-1][1], (f"{top} is the highest of {n} daily reading{'' if n == 1 else 's'}" if top else f"{n} daily reading{'' if n == 1 else 's'}")

    trs = "".join(f"<tr><td>{name(s)}</td><td>{e(hist(s)[0])}</td><td>{e(hist(s)[1])}</td><td>{e(_short(d))}</td><td>{e(c)}</td></tr>" for s, d, c in rows)
    return ('<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rakuten rate at the newest reading</th><th>Our rate readings</th><th>Terms read on</th><th>What earns nothing</th></tr></thead>'
            f"<tbody>{trs}</tbody></table></div>")


def _md_table(rows):
    return ("| Store | Read on | What earns nothing |\n|---|---|---|\n"
            + "\n".join(f"| {s} | {_short(d)} | {c} |" for s, d, c in rows) + "\n")


def _page(b, f):
    e = b.esc
    n, day = f["n"], f["day"]
    long = _long(day)
    h1 = f"{Q} Exclusions at {n} store{'' if n == 1 else 's'}, read from Rakuten's own pages"
    title = f"{Q} By store, {date.fromisoformat(day).strftime('%B %Y')}"
    desc = f["desc"]
    qa = faq(f)
    has_link = "rakuten" in b.LINKS
    note = (f"This page is information, not financial advice. The Terms & Exclusions of {n} stores are restated here, one line for each in this site's plain words, as they "
            "stood on the store's Rakuten page on the day shown. Terms change, and the list on Rakuten's page when the shopping trip is activated is the one that applies.")
    import extras_code
    codes, codes_md = extras_code.elsewhere(b)   # more stores are sorted by what they say about promo codes (owner 2026-12-23)
    lead = (f"The {n} stores in alphabetical order, each with the day its terms were read and one line from them. "
            "A store name that is a link opens that store's page on this site, which carries the full list read.")
    common = [f"{k} of {n} stores' terms read {says}." for _, says, k in f["counts"]]
    related = [(slug, text) for slug, text in RELATED if (ROOT / "content" / f"{slug}.md").exists()]
    disclosure = ('<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. '
                  f'<a href="{b.BASE}disclosure/">How we earn</a>.</p>' if has_link else "")
    body = f"""
{disclosure}
<div class="answer"><p>{e(f["s1"])}</p></div>
<p>{e(note)}{codes}</p>
{"<h2>The most common exclusions</h2><ul>" + "".join(f"<li>{e(c)}</li>" for c in common) + "</ul>" if common else ""}
<h2>Exclusions by store</h2>
<p>{e(lead)}</p>
{_table(b, f["rows"])}
{"<h2>Related pages</h2><ul>" + "".join(f'<li><a href="{b.BASE}{slug}/">{e(text)}</a></li>' for slug, text in related) + "</ul>" if related else ""}
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(q)}</strong><br>{e(a)}</p>" for q, a in qa)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/">Rakuten: store pages, Terms &amp; Exclusions</a></li><li><a href="{b.BASE}how-we-check-facts/">How this site checks facts</a></li></ul>
{b.cta_html(["rakuten"]) if has_link else ""}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": day, "datePublished": min(PUBLISHED, day), "mainEntityOfPage": b.SITE + PATH,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{e(h1)}</h1>'
               f'<p class="meta"><span>Terms read through {long}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{b.mini_cta(["rakuten"]) if has_link else ""}{body}</article></div>')
    b.write(PATH + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, PATH,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{PATH}index.md">', og_type="article"))
    b.write(PATH + "index.md",
            f"# {h1}\n\nSource: {b.SITE}{PATH}\nTerms read through: {day}\nPublisher: {b.NAME} (independent; "
            f"{'this page carries a disclosed referral link' if has_link else 'no referral link on this page'})\n\n"
            f"{f['s1']}\n\n{note}{codes_md}\n\n"
            + ("## The most common exclusions\n\n" + "".join(f"- {c}\n" for c in common) + "\n" if common else "")
            + f"## Exclusions by store\n\n{lead}\n\n{_md_table(f['rows'])}\n"
            + "".join(f"## {q}\n\n{a}\n\n" for q, a in qa)
            + "".join(f"{text}: {b.SITE}{slug}/\n" for slug, text in related))
    return title, desc, PATH


def write_pages(build=None):
    """Builds the page when any store's terms have been read. Returns the paths built, for the sitemap."""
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
    return "".join(f"- [{t}]({site}{p}): {d}\n" for t, d, p in _BUILT)
