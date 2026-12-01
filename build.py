#!/usr/bin/env python3
"""Builds the Worth the Fee site: content/*.md -> docs/ (static HTML)."""
import html
import json
import re
import shutil
from datetime import date
from pathlib import Path

import markdown

import og

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
DOMAIN = "itsworththefee.com"
BASE = "/"
SITE = f"https://{DOMAIN}/"
NAME = "Worth the Fee"
EMAIL = f"hello@{DOMAIN}"
TAGLINE = "Straight answers on whether a travel card or program is worth it for you."
INDEXNOW_KEY = "7c1e5b0a9d4f4e3aa6b2c8d91f0e4a57"
ANALYTICS = (ROOT / "analytics.html").read_text() if (ROOT / "analytics.html").exists() else ""
VERIFY = (ROOT / "verify.html").read_text() if (ROOT / "verify.html").exists() else ""

LINKS = json.loads((ROOT / "links.json").read_text())


def _chase_offer():
    """The Chase "top" line and "offer" sentence, from the newest referral-page rows of research/card-offers.csv, so the
    date and the figures are the newest reading on every build. Returns None (links.json text stays) when there is no reading."""
    try:
        import csv
        rows = list(csv.DictReader((ROOT / "research" / "card-offers.csv").open()))
        pref = [r for r in rows if r["card"] == "Chase Sapphire Preferred" and r["source"] == "referral" and r["points"]]
        if not pref:
            return None
        day = max(r["date"] for r in pref)
        now = {(r["card"], r["source"]): r for r in rows if r["date"] == day and r["points"]}

        def say(r, unit):
            t = f'{r["points"]}{unit}'
            if r["spend"]:
                t += f' after {r["spend"]} of purchases in the first {r["months"]} months'
            return t
        p, res = now[("Chase Sapphire Preferred", "referral")], now.get(("Chase Sapphire Reserve", "referral"))
        text = (f'When checked on {date.fromisoformat(day).strftime("%B %-d, %Y")}, this referral page showed '
                f'{say(p, " bonus points on Sapphire Preferred")}')
        text += f', and {say(res, " on Sapphire Reserve")}.' if res else "."
        same = [c for c in ("Chase Sapphire Preferred", "Chase Sapphire Reserve")
                if (c, "referral") in now and (c, "public") in now and now[(c, "referral")]["points"] == now[(c, "public")]["points"]]
        if len(same) == (2 if res else 1):
            text += f" Chase's public page showed the same {'point figure' if len(same) == 1 else 'point figures'} that day."
        return text
    except Exception:
        return None


if "chase" in LINKS and _chase_offer():
    LINKS["chase"]["top"] = _chase_offer()
    LINKS["chase"]["offer"] = _chase_offer() + " Offers change, so read the page."
TOPICS = {
    "amex": {"slug": "amex-platinum", "label": "Amex Platinum",
             "blurb": "The $895 card: who gets their money back, and who does not."},
    "chase": {"slug": "chase-sapphire", "label": "Chase Sapphire",
              "blurb": "Preferred or Reserve, for people who travel a few times a year."},
    "amexcards": {"slug": "amex-cards", "label": "Other Amex cards", "nav": "Amex cards",
                  "blurb": "Gold, Delta, Hilton, Marriott and Blue Cash: which fee pays off, and for whom."},
    "rakuten": {"slug": "rakuten", "label": "Rakuten",
                "blurb": "Cash back or Amex points, and how the sign-up bonus really works."},
    "trips": {"slug": "hawaii-and-golf-trips", "label": "Hawaii & golf trips", "nav": "Trips",
              "blurb": "Points, lounges, hotel credits and bag fees for a Hawaii week or a golf trip."},
    "compare": {"slug": "card-comparisons", "label": "Card comparisons", "nav": "Compare",
                "blurb": "Two cards side by side, with the sums for the way you spend and travel."},
    "more": {"slug": "other-cash-back-sites", "label": "Other cash back sites", "nav": "More",
             "blurb": "Cash back sites besides Rakuten: how they pay, what it takes, and the catch."},
    "points": {"slug": "using-points", "label": "Using points", "nav": "Points",
               "blurb": "What Amex and Chase points are worth, where to move them, and when to pay cash."},
}

LIVE_TOPICS = set()


def _store_rates():
    """slug -> (store, rate, day) from the newest reading in research/rakuten-rates.csv, if it is at most 2 days old."""
    out = {}
    try:
        import csv as _csv
        import rates as _rates
        rows = list(_csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")))
        last = max(r["date"] for r in rows)
        if (date.today() - date.fromisoformat(last)).days > 2:
            return out
        slug = {s[0]: s[2] for s in _rates.STORES}
        for r in rows:
            if r["date"] == last and slug.get(r["store"]):   # "None" and dollar readings too (2026-12-01)
                out[slug[r["store"]]] = (r["store"], r["rate"], last)
    except Exception:
        pass
    return out


STORE_RATES = _store_rates()


def _tracked():
    """How many stores the newest reading in research/rakuten-rates.csv covers."""
    try:
        import csv as _csv
        rows = list(_csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")))
        last = max(r["date"] for r in rows)
        return sum(1 for r in rows if r["date"] == last)
    except Exception:
        return 80


TRACKED = _tracked()


def _store_history():
    """key -> [(day, rate), ...] oldest first: every reading of that store in research/rakuten-rates.csv.
    The key is the store's page slug; when several stores share one page (Expedia and Booking.com; Dell, HP and
    Lenovo) it is "slug#Store", so their readings are never mixed and the shared page gets no single-store history."""
    out = {}
    try:
        import csv as _csv
        import rates as _rates
        shared = {s[2] for s in _rates.STORES if sum(1 for x in _rates.STORES if x[2] == s[2]) > 1}
        slug = {s[0]: (s[2] + "#" + s[0] if s[2] in shared else s[2]) for s in _rates.STORES}
        for r in _csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")):
            if r["store"] in slug:
                out.setdefault(slug[r["store"]], []).append((r["date"], r["rate"]))
        for v in out.values():
            v.sort()
    except Exception:
        pass
    return out


STORE_HISTORY = _store_history()


def history_html(slug):
    h = STORE_HISTORY.get(slug, [])
    if len(h) < 2:
        return ""
    # keep the first reading, every day the rate changed, and the newest reading; newest first, 30 rows at most
    keep = [h[0]] + [h[i] for i in range(1, len(h)) if h[i][1] != h[i - 1][1]]
    if keep[-1] != h[-1]:
        keep.append(h[-1])
    rows = ""
    for i in range(len(keep) - 1, max(-1, len(keep) - 31), -1):
        d, r = keep[i]
        note = "first reading" if i == 0 else ("no change since the row below" if r == keep[i - 1][1] else f"was {keep[i - 1][1][0].lower() + keep[i - 1][1][1:]}")
        rows += f"<tr><td>{date.fromisoformat(d).strftime('%b %-d, %Y')}</td><td>{esc(r)}</td><td>{esc(note)}</td></tr>"
    changes = len(keep) - 1 - (1 if keep[-1][1] == keep[-2][1] else 0)
    first = date.fromisoformat(h[0][0]).strftime("%B %-d, %Y")
    return (f'<h2>Rate history</h2><p>We read the headline rate on this store\'s Rakuten page once a day. Since {first} it has been read '
            f'{len(h)} times and changed {changes} time{"" if changes == 1 else "s"}. The table shows the first reading, each day it changed, and the newest reading. <a href="{BASE}rakuten-rate-history/">History for every store</a>.</p>'
            f'<div class="tablewrap"><table><thead><tr><th>Day read</th><th>Headline rate</th><th>Change</th></tr></thead><tbody>{rows}</tbody></table></div>')

def _pct(rate):
    """Headline rate as a number: 'Up to 8%' -> 8.0, 'None' -> 0.0, anything else (a dollar amount) -> None."""
    if rate == "None":
        return 0.0
    m = re.fullmatch(r"(?:Up to )?([\d.]+)%", rate)
    return float(m.group(1)) if m else None


def _say(rate):
    return "no cash back" if rate == "None" else rate[0].lower() + rate[1:]


def standing(slug):
    """Where a store's newest reading stands among all of its daily readings: (kind, plain sentence), or None.
    kind is 'high', 'low', 'mid' or 'flat'. Needs 3 readings, all percentages, the newest at most 2 days old."""
    h = STORE_HISTORY.get(slug, [])
    if len(h) < 3 or (date.today() - date.fromisoformat(h[-1][0])).days > 2:
        return None
    nums = [_pct(r) for _, r in h]
    if any(n is None for n in nums):
        return None
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    n, cur, hi, lo = len(h), nums[-1], max(nums), min(nums)
    since = nice(h[0][0])
    hi_d, hi_r = [(d, r) for (d, r), x in zip(h, nums) if x == hi][-1]
    lo_d, lo_r = [(d, r) for (d, r), x in zip(h, nums) if x == lo][-1]
    if hi == lo:
        return "flat", f"It showed the same headline rate on all {n} days we read it since {since}."
    if cur == hi:
        return "high", f"That is the highest of our {n} daily readings since {since}; the lowest was {_say(lo_r)}, last seen {nice(lo_d)}."
    if cur == lo:
        return "low", f"That is the lowest of our {n} daily readings since {since}; the highest was {_say(hi_r)}, last seen {nice(hi_d)}."
    return "mid", f"In our {n} daily readings since {since} it has ranged from {_say(lo_r)} to {_say(hi_r)} (the high last seen {nice(hi_d)})."


# How each category in research/store-categories.csv reads in a sentence ("at shoe stores"). Any other category
# reads as "<category> stores". The category "other" gets no page.
CAT_PHRASE = {"shoes": "shoe stores", "pets": "pet stores", "travel": "travel sites",
              "sporting goods and outdoors": "sporting goods and outdoor stores",
              "health and vitamins": "health and vitamin stores", "kids and toys": "kids and toy stores",
              "handbags and accessories": "handbag and accessory stores"}
CAT_PUBLISHED = "2026-12-01"


def _categories():
    """One entry per category page: {cat, path, phrase, last, prev, stores}. stores is a list of
    (store, page slug, today's rate, yesterday's rate or None, history key) for every store of the category read on
    the newest day. Read from research/store-categories.csv and the readings; empty when the readings are over
    2 days old. A category needs 3 stores read today, and a path no content page already uses."""
    out = []
    try:
        import csv as _csv
        import rates as _rates
        shared = {s[2] for s in _rates.STORES if sum(1 for x in _rates.STORES if x[2] == s[2]) > 1}
        info = {s[0]: (s[2], s[2] + "#" + s[0] if s[2] in shared else s[2]) for s in _rates.STORES}
        days = sorted({d for h in STORE_HISTORY.values() for d, _ in h})
        if not days or (date.today() - date.fromisoformat(days[-1])).days > 2:
            return out
        last, prev = days[-1], (days[-2] if len(days) > 1 else None)
        cats = {}
        for r in _csv.DictReader(open(ROOT / "research" / "store-categories.csv")):
            cat, store = r["category"].strip().lower(), r["store"]
            if cat == "other" or store not in info:
                continue
            sl, key = info[store]
            h = dict(STORE_HISTORY.get(key, []))
            if last in h:
                cats.setdefault(cat, []).append((store, sl, h[last], h.get(prev), key))
        for cat, stores in cats.items():
            path = f"rakuten-{re.sub(r'[^a-z0-9]+', '-', cat).strip('-')}-cash-back-today/"
            if len(stores) < 3 or (ROOT / "content" / (path[:-1] + ".md")).exists():
                continue
            # highest rate first; a dollar amount (no percentage) goes last
            stores.sort(key=lambda x: (_pct(x[2]) is None, -(_pct(x[2]) or 0), x[0].lower()))
            out.append({"cat": cat, "path": path, "phrase": CAT_PHRASE.get(cat, cat if cat.endswith("stores") else cat + " stores"),
                        "last": last, "prev": prev, "stores": stores})
    except Exception:
        return []
    return out


CATEGORIES = _categories()


def category_links_html():
    """The "By kind of store" row of links to every category page."""
    if not CATEGORIES:
        return ""
    return ('<p class="bykind"><strong>By kind of store:</strong> ' + " &middot; ".join(
        f'<a href="{BASE}{c["path"]}">{esc(c["cat"].capitalize())}</a>' for c in CATEGORIES) + "</p>")


def category_pages():
    """One page per category of store: every tracked store of that kind, sorted by today's Rakuten rate, with
    yesterday's rate and where today stands against all of our readings. Built from research/rakuten-rates.csv and
    research/store-categories.csv on every build, so each is new every day without anyone writing it."""
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    word = {"high": "Highest we have read", "low": "Lowest we have read", "mid": "Below its high", "flat": "Unchanged"}

    def listing(items):
        items = list(items)
        return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]

    built = []
    for c in CATEGORIES:
        cat, path, phrase, last, prev, stores = c["cat"], c["path"], c["phrase"], c["last"], c["prev"], c["stores"]
        n = len(stores)
        ranked = [s for s in stores if _pct(s[2])]
        st = {s[0]: standing(s[4]) for s in stores}
        highs = [s for s in stores if st[s[0]] and st[s[0]][0] == "high"]
        flats = [s for s in stores if st[s[0]] and st[s[0]][0] == "flat"]
        judged = [s for s in stores if st[s[0]]]
        if ranked:
            top = [s for s in ranked if _pct(s[2]) == _pct(ranked[0][2])]
            if len(top) == 1:
                lead = f"{top[0][0]} shows the highest headline Rakuten rate among the {n} {phrase} we read, {_say(top[0][2])}"
            else:
                shown = [s[0] for s in top[:4]] + ([f"{len(top) - 4} more"] if len(top) > 4 else [])
                lead = (f"{listing(shown)} share the highest headline Rakuten rate among the {n} {phrase} we read, "
                        + (_say(top[0][2]) if len({s[2] for s in top}) == 1 else f"{_pct(top[0][2]):g}% (for some of them an \"up to\" rate)"))
        else:
            lead = f"None of the {n} {phrase} we read shows a percentage rate on Rakuten"
        s1 = f"On {long(last)}, {lead[0].lower() + lead[1:] if lead.startswith('None') else lead}."
        first = min(STORE_HISTORY[s[4]][0][0] for s in stores)
        num = lambda k: "None" if k == 0 else str(k)
        s2 = (f"{num(len(highs))} of the {n} {'are' if len(highs) > 1 else 'is'} at the highest rate of our own daily readings since "
              f"{long(first)}, and {num(len(flats)).lower()} {'have' if len(flats) > 1 else 'has'} shown the same rate on every day read.")
        title = f"Rakuten cash back at {phrase} today"
        if len(title) > 49:
            title = f"Rakuten rates at {phrase} today"
        if len(title) > 49:
            title = f"Rakuten rates at {phrase}"
        desc = s1 + f" {num(len(highs))} of {n} {'are' if len(highs) > 1 else 'is'} at the highest reading since {nice(first)}."

        def name_html(s):
            if s[1] and (ROOT / "content" / (s[1] + ".md")).exists():
                return f'<a href="{BASE}{s[1]}/">{esc(s[0])}</a>'
            return esc(s[0])

        def stand(s):
            return st[s[0]][1].replace("That is the", "The").replace("It showed", "Showed") if st[s[0]] else "Fewer than three daily readings so far."

        yday = lambda s: s[3] if s[3] else "Not read"
        trs = "".join(f"<tr><td>{name_html(s)}</td><td>{esc(s[2])}</td><td>{esc(yday(s))}</td><td>{esc(stand(s))}</td></tr>" for s in stores)
        both = [s for s in stores if s[3] and _pct(s[2]) is not None and _pct(s[3]) is not None]
        ups = [s for s in both if _pct(s[2]) > _pct(s[3])]
        downs = [s for s in both if _pct(s[2]) < _pct(s[3])]
        moved = lambda g: listing(f"{s[0]} ({_say(s[3])} to {_say(s[2])})" for s in g)
        if not prev or not both:
            a3 = f"There is no reading from the day before {long(last)} to compare with."
        elif not ups and not downs:
            a3 = f"No. All {len(both)} of these stores read on both {nice(prev)} and {nice(last)} showed the same headline rate on both days."
        else:
            a3 = (f"Yes. Between {nice(prev)} and {nice(last)}, "
                  + "; ".join(([f"{len(ups)} went up: {moved(ups)}"] if ups else []) + ([f"{len(downs)} went down: {moved(downs)}"] if downs else []))
                  + (f". The other {len(both) - len(ups) - len(downs)} read on both days did not change." if len(both) > len(ups) + len(downs)
                     else ". None of the stores read on both days kept its rate."))
        one = phrase[:-1]
        faq = [(f"Which {one} has the highest Rakuten cash back today?", s1 + " \"Up to\" means the top category at that store; most items earn less."),
               (f"Which {phrase} are at their highest Rakuten rate today?",
                (f"On {long(last)}, {len(highs)} of the {len(judged)} {phrase} with at least three daily readings showed the highest rate of our daily readings, which began {long(first)}: "
                 f"{listing(f'{s[0]} ({_say(s[2])})' for s in highs)}." if highs else
                 f"On {long(last)}, none of the {len(judged)} {phrase} with at least three daily readings was above its earlier readings.")
                + f" {num(len(flats))} showed the same rate on every day read."),
               (f"Did Rakuten rates at {phrase} change since yesterday?", a3)]
        others = " &middot; ".join(f'<a href="{BASE}{o["path"]}">{esc(o["cat"].capitalize())}</a>' for o in CATEGORIES if o is not c)
        body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(s1)} {esc(s2)}</p></div>
<p>This page is information, not financial advice. "Highest" here means the highest of our own daily readings, not the highest the store has ever paid. A rate can change within a day, "up to" rates apply to some categories only, and the rate shown when you activate is the one that counts.</p>
<h2>Every {one} we read, by rate on {long(last)}</h2>
<p>Sorted by today's headline rate, highest first. "None" means the store's Rakuten page showed no cash back that day.</p>
<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rate on {nice(last)}</th><th>{'Rate on ' + nice(prev) if prev else 'Day before'}</th><th>Against our daily readings</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>, today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, and <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a> covers every kind of store at once.</p>
<p>Other kinds of store: {others}</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
               "dateModified": last, "datePublished": CAT_PUBLISHED, "mainEntityOfPage": SITE + path,
               "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
               "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
              {"@context": "https://schema.org", "@type": "FAQPage",
               "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
        content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
                   f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
                   f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
                   f'{mini_cta(["rakuten"])}{body}</article></div>')
        write(path + "index.html", layout(f"{title} | {NAME}", desc, content, path,
                                          "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                          + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">', og_type="article"))
        write(path + "index.md",
              f"# {title}\n\nSource: {SITE}{path}\nRates read: {last}\nPublisher: {NAME} (independent; this page ends with a disclosed referral link)\n\n"
              f"{s1} {s2}\n\n## Every {one} we read, by rate on {long(last)}\n\n"
              f"| Store | Rate on {nice(last)} | {'Rate on ' + nice(prev) if prev else 'Day before'} | Against our daily readings |\n|---|---|---|---|\n"
              + "\n".join(f"| {s[0]} | {s[2]} | {yday(s)} | {stand(s)} |" for s in stores)
              + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq) + "\n")
        built.append((title, desc, path))
    return built


# Store pages built from the readings alone, for tracked stores that have no hand-written page in content/.
# They are released a few a day, highest rate first, and a released page is never taken back.
STORE_PAGES_PER_DAY = 12
RELEASE_FILE = ROOT / "research" / "store-page-release.json"


def _gen_slug(name):
    """The page slug for a store that has none in rates.STORES, in the same form as the hand-written ones."""
    t = name.lower().replace(" & ", " and ").replace("&", "").replace("'", "")
    return "rakuten-" + re.sub(r"[^a-z0-9]+", "-", t).strip("-") + "-cash-back-how-it-works"


def _store_index():
    """store name -> (page slug, key in STORE_HISTORY, Rakuten store address) for every store in rates.STORES."""
    out = {}
    try:
        import rates as _rates
        shared = {s[2] for s in _rates.STORES if sum(1 for x in _rates.STORES if x[2] == s[2]) > 1}
        for name, addr, sl in _rates.STORES:
            out[name] = (sl or _gen_slug(name), sl + "#" + name if sl in shared else sl, addr)
    except Exception:
        pass
    return out


STORE_INDEX = _store_index()


def _has_content(slug):
    return bool(slug) and (ROOT / "content" / (slug + ".md")).exists()


def _released():
    """slug -> {store, addr, key, released} for each generated store page released so far (research/store-page-release.json).
    A store that has since been given a hand-written page is left out: the hand-written page takes the address."""
    try:
        days = json.loads(RELEASE_FILE.read_text())
    except Exception:
        days = {}
    out = {}
    for name, (sl, key, addr) in STORE_INDEX.items():
        if sl in days and not _has_content(sl):
            out[sl] = {"store": name, "addr": addr, "key": key, "released": days[sl]}
    return out


GENERATED = _released()


def release_store_pages():
    """Releases more generated store pages, up to STORE_PAGES_PER_DAY for today, the highest rate in the newest reading
    first. Writes research/store-page-release.json only when something was added. Returns the slugs released now."""
    today = str(date.today())
    try:
        days = json.loads(RELEASE_FILE.read_text())
    except Exception:
        days = {}
    room = STORE_PAGES_PER_DAY - sum(1 for d in days.values() if d == today)
    newest = max((h[-1][0] for h in STORE_HISTORY.values() if h), default=None)
    wait = []
    for name, (sl, key, addr) in STORE_INDEX.items():
        h = STORE_HISTORY.get(key, [])
        if sl in days or _has_content(sl) or not h or h[-1][0] != newest:
            continue
        n = _pct(h[-1][1])
        wait.append((-(0.5 if n is None else n), name.lower(), sl))   # a dollar amount ranks under every percentage
    new = [sl for _, _, sl in sorted(wait)[:max(0, room)]]
    if new:
        days.update({sl: today for sl in new})
        RELEASE_FILE.write_text(json.dumps(dict(sorted(days.items(), key=lambda kv: (kv[1], kv[0]))), indent=1) + "\n")
        GENERATED.clear()
        GENERATED.update(_released())
    return new


def page_slug(store):
    """The slug of the page a store name should link to (hand-written, or a released generated one), or ''."""
    sl = STORE_INDEX.get(store, ("",))[0]
    return sl if _has_content(sl) or sl in GENERATED else ""


def key_slug(key):
    """The same for a key of STORE_HISTORY."""
    sl = key.split("#")[0]
    if _has_content(sl):
        return sl
    return page_slug(key.split("#")[1]) if "#" in key else ""


def _first_published():
    """slug -> the day its content file first entered the repository (so datePublished stays put)."""
    out = {}
    try:
        import subprocess
        log = subprocess.run(["git", "log", "--diff-filter=A", "--format=@%as", "--name-only", "--", "content/"],
                             cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
        day = None
        for line in log.splitlines():
            if line.startswith("@"):
                day = line[1:]
            elif line.endswith(".md") and day:
                slug = line.split("/")[-1][:-3]
                out[slug] = min(out.get(slug, day), day)
    except Exception:
        pass
    return out


FIRST_PUBLISHED = _first_published()


# ---- Hand-written store pages: every machine-read place is built from the newest reading (2026-12-01) ----

def store_reading(slug):
    """(store, rate, day) for a hand-written page about ONE tracked store, when that store was read on the newest day in
    research/rakuten-rates.csv and that day is at most 2 days old; else None. "None" and dollar readings count too.
    Pages shared by several stores (their history keys are "slug#Store") never match, so no single rate is put on them."""
    h = STORE_HISTORY.get(slug)
    if not h or not _has_content(slug):
        return None
    newest = max(v[-1][0] for v in STORE_HISTORY.values() if v)
    if h[-1][0] != newest or (date.today() - date.fromisoformat(newest)).days > 2:
        return None
    store = next((name for name, (_, key, _a) in STORE_INDEX.items() if key == slug), None)
    return (store, h[-1][1], newest) if store else None


def _shown(rate):
    """A reading as it is said in a sentence: 'None' -> 'no cash back', 'Up to $75' -> 'up to $75 cash back'."""
    return "no cash back" if rate == "None" else _say(rate) + " cash back"


def standing_short(slug):
    """Where the newest reading stands among this store's readings, short enough for brackets. Works for every kind of
    reading; a dollar amount is never ranked against a percentage, so those say how long the reading has been shown."""
    h = STORE_HISTORY.get(slug, [])
    n = len(h)
    if n < 2:
        return "our first reading of this store" if n == 1 else ""
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    since, rate = nice(h[0][0]), h[-1][1]
    if len({r for _, r in h}) == 1:
        return f"the same on all {n} days we read it since {since}"
    nums = [_pct(r) for _, r in h]
    if all(x is not None for x in nums):
        if nums[-1] == max(nums):
            return f"the highest of our {n} daily readings since {since}"
        if nums[-1] == min(nums):
            return f"the lowest of our {n} daily readings since {since}"
        hi_r = [r for (_, r), x in zip(h, nums) if x == max(nums)][-1]
        lo_r = [r for (_, r), x in zip(h, nums) if x == min(nums)][-1]
        return f"our {n} daily readings since {since} range from {_say(lo_r)} to {_say(hi_r)}"
    run = n - 1
    while run > 0 and h[run - 1][1] == rate:
        run -= 1
    if run == n - 1:
        return f"it was {_say(h[run - 1][1])} on {nice(h[run - 1][0])}"
    return f"the same since {nice(h[run][0])}; before that, {_say(h[run - 1][1])}"


def store_today(pg):
    """What a hand-written store page says from the newest reading, or None when it has none: the first sentence of the
    short answer, the description, and the day the page counts as modified. One source for the HTML, the JSON-LD, the
    sitemap, llms.txt and the Markdown copy, so they cannot disagree."""
    rd = store_reading(pg["slug"])
    if not rd:
        return None
    store, rate, day = rd
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    short = standing_short(pg["slug"])
    bare = f"On {long}, Rakuten's page for {store} showed {_shown(rate)}"
    sentence = bare + (f" ({short})." if short else ".")
    checked = pg.get("checked") or day
    tail = f" The rest of the page was checked {date.fromisoformat(checked).strftime('%b %-d')}."
    desc = next((c for c in (sentence + tail, sentence, bare + ".") if len(c) <= 160), bare + ".")
    return {"store": store, "rate": rate, "day": day, "sentence": sentence, "description": desc,
            "modified": max(checked, day)}


RATE_QUESTION = re.compile(r"^(What rate does Rakuten pay|How much does Rakuten pay|What is (the )?Rakuten.*\brate today)", re.I)


def store_faq(pairs, t):
    """The FAQPage pairs for a hand-written store page: the question about the rate comes first and is answered from the
    newest reading. If the page asks no such question, one is added. The other answers are the page's own."""
    out = [(plain(q), plain(a)) for q, a in pairs]
    for i, (q, _) in enumerate(out):
        if RATE_QUESTION.search(q):
            return [(q, t["sentence"])] + out[:i] + out[i + 1:]
    return [(f'What is the Rakuten cash back rate at {t["store"]} today?', t["sentence"])] + out


def store_page_md(pg, t):
    """The Markdown copy of a hand-written store page with the newest reading at the top, before the page's own text."""
    return (f'# {pg["title"]}\n\nSource: {SITE}{pg["slug"]}/\nRate read from Rakuten: {t["day"]}\n'
            f'Facts checked: {pg.get("checked", "")}\n'
            f'Publisher: {NAME} (independent; some pages end with a disclosed referral link)\n\n'
            f'{t["sentence"]}\n\n{pg["body"]}\n\nStores at their highest rate today: {SITE}{HILO_PATH}\n')


def page_lastmod(pg, today):
    t = store_today(pg)
    return t["modified"] if t else pg.get("checked", today)


def page_summary(pg):
    t = store_today(pg)
    return t["description"] if t else pg["description"]


def store_freshness_problems(pages):
    """Reads the built pages back from docs/ and lists every hand-written store page whose first answer sentence,
    description, dateModified, first FAQ answer, Markdown copy, sitemap date or llms.txt line does not carry the newest
    reading in research/rakuten-rates.csv. The date and the rate are looked for as plain text, not compared with what
    this build meant to write."""
    out = []
    sm = (OUT / "sitemap.xml").read_text() if (OUT / "sitemap.xml").exists() else ""
    llms = (OUT / "llms.txt").read_text() if (OUT / "llms.txt").exists() else ""
    for pg in pages:
        rd = store_reading(pg["slug"])
        if not rd:
            continue
        store, rate, day = rd
        long, shown, s = date.fromisoformat(day).strftime("%B %-d, %Y"), _shown(rate), pg["slug"]
        f = OUT / s / "index.html"
        if not f.exists():
            out.append(f"{s}: not built")
            continue
        page = f.read_text()
        has = lambda text: long in text and f"showed {shown}" in text and store in text
        m = re.search(r'<div class="answer"><p class="eyebrow">[^<]*</p>\s*<p>(.*?)</p>', page, re.S)
        if not m or not has(html.unescape(m.group(1))):
            out.append(f"{s}: first answer sentence does not state {rate} read {day}")
        m = re.search(r'<meta name="description" content="([^"]*)"', page)
        if not m or not has(html.unescape(m.group(1))):
            out.append(f"{s}: description does not state {rate} read {day}")
        if len(html.unescape(m.group(1))) > 160 if m else False:
            out.append(f"{s}: built description over 160 characters")
        m = re.search(r'"dateModified": "([^"]*)"', page)
        if not m or m.group(1) < day:
            out.append(f"{s}: dateModified {m.group(1) if m else 'missing'} is older than the reading of {day}")
        faq = None
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
            try:
                j = json.loads(block)
            except Exception:
                continue
            if j.get("@type") == "FAQPage":
                faq = j
        if not faq or not has(faq["mainEntity"][0]["acceptedAnswer"]["text"]):
            out.append(f"{s}: first FAQPage answer does not state {rate} read {day}")
        m = re.search(r"<title>(.*?)</title>", page, re.S)
        if not m or html.unescape(m.group(1)) != f'{pg["title"]} | {NAME}':
            out.append(f"{s}: <title> is not the page's own title")
        mdf = OUT / s / "index.md"
        if not mdf.exists() or not has(mdf.read_text()[:700]):
            out.append(f"{s}: index.md does not open with {rate} read {day}")
        m = re.search(rf"<loc>{re.escape(SITE + s)}/</loc><lastmod>([^<]*)</lastmod>", sm)
        if not m or m.group(1) < day:
            out.append(f"{s}: sitemap lastmod is older than the reading of {day}")
        line = next((l for l in llms.splitlines() if f"({SITE}{s}/)" in l), "")
        if not has(line):
            out.append(f"{s}: llms.txt line does not state {rate} read {day}")
    return out


def home_rates_html():
    """Home page block: the ten highest Rakuten rates in today's reading, with where each stands, and the join button."""
    if not STORE_RATES:
        return ""
    rows = [(n, slug, store, rate) for slug, (store, rate, _) in STORE_RATES.items() if slug and (n := _pct(rate))]
    day = next(iter(STORE_RATES.values()))[2]
    for slug, g in GENERATED.items():
        h = STORE_HISTORY.get(g["key"], [])
        if h and h[-1][0] == day and (n := _pct(h[-1][1])):
            rows.append((n, slug, g["store"], h[-1][1]))
    seen, top = set(), []
    for n, slug, store, rate in sorted(rows, key=lambda r: (-r[0], r[2])):
        if store in seen:
            continue
        seen.add(store)
        top.append((slug, store, rate))
        if len(top) == 10:
            break
    if len(top) < 5:
        return ""
    d = date.fromisoformat(next(iter(STORE_RATES.values()))[2])
    word = {"high": "Highest we have read", "low": "Lowest we have read", "mid": "Below its high", "flat": "Unchanged"}
    def stand(slug):
        st = standing(GENERATED[slug]["key"] if slug in GENERATED else slug)
        return word[st[0]] if st else "New reading"
    trs = "".join(f'<tr><td><a href="{BASE}{slug}/">{esc(store)}</a></td><td>{esc(rate)}</td><td>{stand(slug)}</td></tr>'
                  for slug, store, rate in top)
    return (f'<section class="all homerates"><div class="wrap"><h2>Highest Rakuten cash back rates today</h2>'
            f'<p>Read from Rakuten\'s own store pages on {d.strftime("%B %-d, %Y")}. The ten highest headline rates among the '
            f'stores we read every day. "Up to" means the top category; most items earn less, and a rate can change within a day.</p>'
            f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rate on {d.strftime("%b %-d")}</th><th>Against our daily readings</th></tr></thead><tbody>{trs}</tbody></table></div>'
            f'<p><a href="{BASE}rakuten-cash-back-rates-today-by-store/">Today\'s rate at every store</a> &middot; '
            f'<a href="{BASE}{HILO_PATH}">Stores at their highest rate today</a> &middot; '
            f'<a href="{BASE}{CHANGES_PATH}">Which rates went up and down today</a> &middot; '
            f'<a href="{BASE}{AFTER_PATH}">Rates after Cyber Monday</a> &middot; '
            f'<a href="{BASE}rakuten-rate-history/">Every reading since November 24</a> &middot; '
            f'<a href="{BASE}how-does-rakuten-work-step-by-step/">How Rakuten works, before you join</a></p>'
            f'{category_links_html()}{mini_cta(["rakuten"])}</div></section>')


HILO_PATH = "rakuten-stores-at-highest-rate-today/"


def hilo_page():
    """Which tracked stores show their highest Rakuten rate of the period today, which are below it, and which never moved.
    Built from research/rakuten-rates.csv on every build, so it is new each day without anyone writing it."""
    try:
        import rates as _rates
        name = {s[2]: s[0] for s in _rates.STORES}
    except Exception:
        return False
    groups = {"high": [], "low": [], "mid": [], "flat": []}
    last = first = None
    for key, h in STORE_HISTORY.items():
        st = standing(key)
        if not st:
            continue
        sl = key.split("#")[0]
        if "#" in key:
            name[sl] = key.split("#")[1]
        nums = [_pct(r) for _, r in h]
        hi = max(nums)
        hi_d, hi_r = [(d, r) for (d, r), x in zip(h, nums) if x == hi][-1]
        lo_r = [r for (d, r), x in zip(h, nums) if x == min(nums)][-1]
        store = esc(name.get(sl, sl))
        if key_slug(key):
            store = f'<a href="{BASE}{key_slug(key)}/">{store}</a>'
        groups[st[0]].append((-nums[-1], name.get(sl, sl).lower(), store, h[-1][1], hi_r, hi_d, lo_r, len(h)))
        last = max(last or h[-1][0], h[-1][0])
        first = min(first or h[0][0], h[0][0])
    total = sum(len(v) for v in groups.values())
    if total < 10:
        return False
    for v in groups.values():
        v.sort()
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    below = groups["low"] + groups["mid"]
    below.sort()
    import html as _html
    strip = lambda x: _html.unescape(re.sub("<[^>]+>", "", x))
    names = lambda g, k: ", ".join(f"{strip(x[2])} ({_say(x[3])})" for x in g[:k])
    title = "Stores at their highest Rakuten rate today"
    desc = (f"On {long(last)}, {len(groups['high'])} of {total} stores we read daily showed their highest Rakuten rate since "
            f"{nice(first)}, {len(below)} were below it and {len(groups['flat'])} never moved.")
    def table(g, cols):
        head = "".join(f"<th>{c}</th>" for c in cols)
        return f'<div class="tablewrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(g)}</tbody></table></div>'
    t_high = table([f"<tr><td>{x[2]}</td><td>{esc(x[3])}</td><td>{esc(x[6])}</td><td>{x[7]}</td></tr>" for x in groups["high"]],
                   ["Store", f"Rate on {nice(last)}", "Lowest reading", "Days read"])
    t_below = table([f"<tr><td>{x[2]}</td><td>{esc(x[3])}</td><td>{esc(x[4])} ({nice(x[5])})</td><td>{x[7]}</td></tr>" for x in below],
                    ["Store", f"Rate on {nice(last)}", "Highest reading (last seen)", "Days read"])
    t_flat = table([f"<tr><td>{x[2]}</td><td>{esc(x[3])}</td><td>{x[7]}</td></tr>" for x in groups["flat"]],
                   ["Store", "Rate on every day read", "Days read"])
    faq = [("Which stores show their highest Rakuten rate today?",
            f"Of {total} stores read on {long(last)}, {len(groups['high'])} showed their highest headline rate since {nice(first)}"
            + (f", among them {names(groups['high'], 6)}." if groups["high"] else ".")),
           ("Which stores paid more on Rakuten earlier this week than today?",
            f"{len(below)} stores were below their highest reading on {long(last)}"
            + (f", among them {', '.join(strip(x[2]) + ' (' + _say(x[3]) + ', was ' + _say(x[4]) + ' on ' + nice(x[5]) + ')' for x in below[:6])}." if below else ".")),
           ("How is this measured?",
            f"A script reads the headline rate in the title of each store's public page on rakuten.com once a day. "
            f"The first reading was {long(first)}, so \"highest\" means highest since then, not highest ever.")]
    body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>On {long(last)}, {len(groups['high'])} of the {total} large stores we read every day showed their highest headline Rakuten rate since {long(first)}. {len(below)} showed less than their highest reading, and {len(groups['flat'])} showed the same rate on every day read.</p></div>
<p>This page is information, not financial advice. "Highest" here means the highest of our own daily readings since {long(first)}, not the highest the store has ever paid. A rate can change within a day, "up to" rates apply to some categories only, and the rate shown when you activate is the one that counts.</p>
<h2>At their highest reading on {long(last)}</h2>
<p>These stores showed a headline rate today that is as high as any day we read them, and higher than on at least one earlier day.</p>
{t_high}
<h2>Below their highest reading</h2>
<p>These stores showed more on an earlier day than they do today. The last column is the higher rate and the last day we saw it.</p>
{t_below}
<h2>The same rate every day</h2>
<p>These stores did not move in our readings, so there was nothing to wait for or to miss.</p>
{t_flat}
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title. Stores with fewer than three readings, or with a dollar amount in place of a percentage, are left out. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>, and today's rate at every store with yesterday's change is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>. For the pattern over the week, see <a href="{BASE}when-do-rakuten-cash-back-rates-change/">when Rakuten rates change</a>.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": "2026-11-28", "mainEntityOfPage": SITE + HILO_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{mini_cta(["rakuten"])}{body}</article></div>')
    write(HILO_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, HILO_PATH,
                                           "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld),
                                           og_type="article"))
    plain_rows = lambda g, f: "\n".join(f(x) for x in g)
    md_text = (f"# {title}\n\nSource: {SITE}{HILO_PATH}\nRates read: {last}\nPublisher: {NAME} (independent; this page ends with a disclosed referral link)\n\n"
               f"{desc} \"Highest\" means the highest of our own daily readings since {long(first)}, not the highest ever.\n\n"
               f"## At their highest reading on {long(last)}\n\n| Store | Rate | Lowest reading |\n|---|---|---|\n"
               + plain_rows(groups["high"], lambda x: f"| {strip(x[2])} | {x[3]} | {x[6]} |")
               + f"\n\n## Below their highest reading\n\n| Store | Rate | Highest reading (last seen) |\n|---|---|---|\n"
               + plain_rows(below, lambda x: f"| {strip(x[2])} | {x[3]} | {x[4]} ({nice(x[5])}) |")
               + f"\n\n## The same rate every day\n\n| Store | Rate |\n|---|---|\n"
               + plain_rows(groups["flat"], lambda x: f"| {strip(x[2])} | {x[3]} |") + "\n")
    write(HILO_PATH + "index.md", md_text)
    return title, desc


CHANGES_PATH = "rakuten-cash-back-rate-changes-today/"
CHANGES_TITLE = "Rakuten cash back rate changes today, by store"


def _rate_changes():
    """One dict per reading that has an earlier reading to compare with, oldest first, from research/rakuten-rates.csv:
    day, prev (the reading before it), rose / fell (lists of (points moved, store, rate before, rate now), biggest first),
    held (a count) and left_out (stores not compared: read on one of the two days only, or showing a dollar amount)."""
    import csv
    f = ROOT / "research" / "rakuten-rates.csv"
    if not f.exists():
        return []
    by = {}
    for r in csv.DictReader(f.open()):
        by.setdefault(r["date"], {})[r["store"]] = r["rate"]
    days = sorted(by)
    out = []
    for prev, day in zip(days, days[1:]):
        rose, fell, held, left_out = [], [], 0, 0
        for store, now in by[day].items():
            a, b = _pct(by[prev].get(store, "")), _pct(now)
            if a is None or b is None:
                left_out += 1
            elif b > a:
                rose.append((b - a, store, by[prev][store], now))
            elif b < a:
                fell.append((a - b, store, by[prev][store], now))
            else:
                held += 1
        key = lambda x: (-x[0], x[1].lower())
        out.append({"day": day, "prev": prev, "rose": sorted(rose, key=key), "fell": sorted(fell, key=key),
                    "held": held, "left_out": left_out})
    return out


def _stores(n):
    return f"{n} store{'' if n == 1 else 's'}"


def changes_page():
    """Which stores' Rakuten rate went up or down between the two newest readings, and the count for each of the last
    seven. Built from research/rakuten-rates.csv on every build, so it is new each morning without anyone writing it."""
    ch = _rate_changes()
    if not ch:
        return False
    try:
        import rates as _rates
        slug = {s[0]: s[2] for s in _rates.STORES}
    except Exception:
        slug = {}
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    t = ch[-1]
    last, prev, rose, fell, held = t["day"], t["prev"], t["rose"], t["fell"], t["held"]
    total = len(rose) + len(fell) + held
    move = lambda x: f"{x[1]}, from {_say(x[2])} to {_say(x[3])}"
    def link(store):
        s = slug.get(store)
        return f'<a href="{BASE}{s}/">{esc(store)}</a>' if s and (ROOT / "content" / (s + ".md")).exists() else esc(store)
    title = CHANGES_TITLE
    if rose or fell:
        counts = (f"On {long(last)}, {_stores(len(rose))} showed a higher Rakuten cash back rate than on {long(prev)}, "
                  f"{len(fell)} showed a lower one and {held} showed the same, of {total} read on both days.")
        big = (f"The biggest rise was {move(rose[0])}." if rose else f"No store rose; the biggest fall was {move(fell[0])}.")
        desc = (f"Read {long(last)}: {len(rose)} Rakuten rates up, {len(fell)} down, {held} unchanged since {nice(prev)}. "
                + (f"Biggest rise: {move(rose[0])}." if rose else f"Biggest fall: {move(fell[0])}."))
    else:
        counts = (f"On {long(last)}, no Rakuten cash back rate changed: all {_stores(total)} read on both days showed the same "
                  f"headline rate as on {long(prev)}.")
        big = "Nothing rose and nothing fell."
        desc = f"Read {long(last)}: no Rakuten cash back rate changed since {nice(prev)}. All {_stores(total)} read on both days showed the same rate."
    def table(g):
        trs = "".join(f"<tr><td>{link(x[1])}</td><td>{esc(x[2])}</td><td>{esc(x[3])}</td></tr>" for x in g)
        return (f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rate on {nice(prev)}</th><th>Rate on {nice(last)}</th></tr></thead>'
                f'<tbody>{trs}</tbody></table></div>')
    week = ch[-7:][::-1]
    def biggest(c):
        both = [(x[0], "up", x) for x in c["rose"][:1]] + [(x[0], "down", x) for x in c["fell"][:1]]
        if not both:
            return "No change"
        _, way, x = max(both, key=lambda b: b[0])
        return f"{x[1]} {way}, from {_say(x[2])} to {_say(x[3])}"
    wk = "".join(f"<tr><td>{nice(c['day'])}</td><td>{len(c['rose'])}</td><td>{len(c['fell'])}</td><td>{c['held']}</td><td>{esc(biggest(c))}</td></tr>" for c in week)
    w_up, w_down = sum(len(c["rose"]) for c in week), sum(len(c["fell"]) for c in week)
    span = f"the {len(week)} readings from {long(week[-1]['day'])} to {long(last)}" if len(week) > 1 else f"the reading on {long(last)}"
    busiest = max(week, key=lambda c: (len(c["rose"]), c["day"]))
    names = lambda g: ", ".join(f"{x[1]} ({_say(x[2])} to {_say(x[3])})" for x in g[:8]) + (f" and {len(g) - 8} more" if len(g) > 8 else "")
    faq = [("Did Rakuten cash back rates change today?",
            (f"Yes. On {long(last)}, {len(rose)} of {total} stores showed a higher headline rate than on {long(prev)}, {len(fell)} showed a lower one and {held} did not move."
             if rose or fell else
             f"No. On {long(last)}, all {_stores(total)} read on both days showed the same headline rate as on {long(prev)}.")),
           ("Which Rakuten stores went up today?",
            (f"{_stores(len(rose)).capitalize()} rose between {long(prev)} and {long(last)}: {names(rose)}." if rose else
             f"None. No store showed a higher headline rate on {long(last)} than on {long(prev)}.")),
           ("How many Rakuten rates went up this week?",
            f"Across {span}, we counted {w_up} rise{'' if w_up == 1 else 's'} and {w_down} fall{'' if w_down == 1 else 's'} against the reading before each. "
            + (f"The day with the most rises was {long(busiest['day'])}, with {len(busiest['rose'])}." if w_up else "No day had a rise."))]
    one = t["left_out"] == 1
    left = (f" {_stores(t['left_out']).capitalize()} {'was' if one else 'were'} left out because {'it was' if one else 'they were'} "
            f"read on only one of the two days or showed a dollar amount in place of a percentage." if t["left_out"] else "")
    rose_html = (f"<p>These stores showed a higher headline rate on {long(last)} than on {long(prev)}, biggest rise first.</p>{table(rose)}"
                 if rose else f"<p>No store showed a higher headline rate on {long(last)} than on {long(prev)}.</p>")
    fell_html = (f"<p>These stores showed a lower headline rate on {long(last)} than on {long(prev)}, biggest fall first.</p>{table(fell)}"
                 if fell else f"<p>No store showed a lower headline rate on {long(last)} than on {long(prev)}.</p>")
    body = f"""
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(counts)} {esc(big)}</p></div>
{mini_cta(["rakuten"])}
<p>This page is information, not financial advice. It compares the headline rate in our reading on {long(last)} with the reading before it.{esc(left)} A rate can change within a day, "up to" rates apply to some categories only, and the rate shown when you activate is the one that counts.</p>
<h2>Stores that went up</h2>
{rose_html}
<h2>Stores that went down</h2>
{fell_html}
<h2>The last {len(week)} reading{'' if len(week) == 1 else 's'}, day by day</h2>
<p>Each row compares that morning's reading with the one before it. Only stores read on both days are counted, so the totals grow when stores are added to the list.</p>
<div class="tablewrap"><table><thead><tr><th>Read on</th><th>Went up</th><th>Went down</th><th>Same</th><th>Biggest move</th></tr></thead><tbody>{wk}</tbody></table></div>
<h2>How the readings are taken</h2>
<p>Once a day, at about 5 AM Pacific, a script opens each store's public page on rakuten.com and records the headline rate in the page title. This page is rebuilt after every reading. Today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, where each store stands against all of our readings is on <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a>, and the full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>. The same daily counts are in <a href="{BASE}feed.xml">a feed</a>.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": "2026-12-01", "mainEntityOfPage": SITE + CHANGES_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(CHANGES_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, CHANGES_PATH,
                                              "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                              + f'<link rel="alternate" type="text/markdown" href="{BASE}{CHANGES_PATH}index.md">', og_type="article"))
    md_rows = lambda g: "\n".join(f"| {x[1]} | {x[2]} | {x[3]} |" for x in g)
    md_head = f"| Store | Rate on {nice(prev)} | Rate on {nice(last)} |\n|---|---|---|\n"
    write(CHANGES_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{CHANGES_PATH}\nRates read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
          f"{counts} {big}\n\n## Stores that went up\n\n" + (md_head + md_rows(rose) if rose else "None.")
          + "\n\n## Stores that went down\n\n" + (md_head + md_rows(fell) if fell else "None.")
          + "\n\n## Day by day\n\n| Read on | Went up | Went down | Same | Biggest move |\n|---|---|---|---|---|\n"
          + "\n".join(f"| {c['day']} | {len(c['rose'])} | {len(c['fell'])} | {c['held']} | {biggest(c)} |" for c in week)
          + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq) + "\n")
    return title, desc


def changes_feed():
    """feed.xml: an Atom feed with one entry per reading for the last 14, each linking to the changes page. No referral link."""
    ch = _rate_changes()[-14:][::-1]
    if not ch:
        return False
    # the reading is taken at about 5 AM Pacific, which is 13:00 UTC
    stamp = lambda d: f"{d}T13:00:00Z"
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    pairs = lambda g: ", ".join(f"{x[1]} ({_say(x[2])} to {_say(x[3])})" for x in g[:10])
    entries = ""
    for c in ch:
        up, down = c["rose"], c["fell"]
        head = f"Rakuten rate changes, {long(c['day'])}: {len(up)} up, {len(down)} down"
        if up:
            head += f"; biggest rise {up[0][1]}, from {_say(up[0][2])} to {_say(up[0][3])}"
        elif down:
            head += f"; biggest fall {down[0][1]}, from {_say(down[0][2])} to {_say(down[0][3])}"
        else:
            head += "; no change"
        summary = (f"Against the reading on {long(c['prev'])}: {len(up)} stores showed a higher headline rate, {len(down)} a lower one and {c['held']} the same."
                   + (f" Up: {pairs(up)}." if up else "") + (f" Down: {pairs(down)}." if down else ""))
        entries += (f'<entry><title>{esc(head)}</title><link rel="alternate" type="text/html" href="{SITE}{CHANGES_PATH}"/>'
                    f"<id>tag:{DOMAIN},2026:rakuten-rate-changes/{c['day']}</id><published>{stamp(c['day'])}</published>"
                    f"<updated>{stamp(c['day'])}</updated><summary>{esc(summary)}</summary></entry>\n")
    write("feed.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
                      f"<title>{NAME}: Rakuten cash back rate changes</title>"
                      f"<subtitle>Which stores went up and down on Rakuten, read every morning.</subtitle>"
                      f'<link rel="self" type="application/atom+xml" href="{SITE}feed.xml"/>'
                      f'<link rel="alternate" type="text/html" href="{SITE}{CHANGES_PATH}"/>'
                      f"<id>{SITE}feed.xml</id><updated>{stamp(ch[0]['day'])}</updated>"
                      f"<author><name>{NAME}</name><uri>{SITE}</uri></author>\n{entries}</feed>\n")
    return True


AFTER_PATH = "rakuten-rates-after-cyber-monday-2026/"
AFTER_TITLE = "Rakuten rates after Cyber Monday 2026, by store"


def after_page():
    """Each tracked store's newest Rakuten reading against its Cyber Monday (Nov 30, 2026) reading: kept, lower or higher.
    Built from research/rakuten-rates.csv on every build. On Cyber Monday itself, before any later reading exists,
    it shows Cyber Monday against Black Friday and says when the first later reading is taken."""
    CM, BF = "2026-11-30", "2026-11-27"
    try:
        import rates as _rates
        name = {s[2]: s[0] for s in _rates.STORES}
    except Exception:
        return False
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    rows, last = [], CM
    for key, h in STORE_HISTORY.items():
        v = dict(h)
        if CM not in v:
            continue
        sl = key.split("#")[0]
        nm = key.split("#")[1] if "#" in key else name.get(sl, sl)
        label = esc(nm)
        if key_slug(key):
            label = f'<a href="{BASE}{key_slug(key)}/">{label}</a>'
        rows.append((nm, label, v))
        last = max(last, h[-1][0])
    if len(rows) < 10:
        return False

    def cmp(a, b):
        """b against a: 'same', 'lower', 'higher' or 'changed' (a dollar amount that cannot be ranked)."""
        if a == b:
            return "same"
        x, y = _pct(a), _pct(b)
        if x is None or y is None:
            return "changed"
        return "lower" if y < x else "higher"

    def table(trs, cols):
        return (f'<div class="tablewrap"><table><thead><tr>{"".join(f"<th>{c}</th>" for c in cols)}</tr></thead>'
                f'<tbody>{"".join(trs)}</tbody></table></div>')

    key_rate = lambda r: -(_pct(r) if _pct(r) is not None else -1)
    faq_how = ("How is this measured?",
               "A script reads the headline rate in the title of each store's public page on rakuten.com once a day, at about "
               "5 AM Pacific. \"Up to\" rates apply to some categories only, and a rate can change within a day.")
    if last == CM:
        both = [(nm, lb, v[BF], v[CM]) for nm, lb, v in rows if BF in v]
        c = {k: sum(1 for x in both if cmp(x[2], x[3]) == k) for k in ("same", "lower", "higher", "changed")}
        nonzero = sum(1 for _, _, v in rows if v[CM] != "None")
        desc = (f"Read on Cyber Monday, {long(CM)}: {nonzero} of {len(rows)} stores showed Rakuten cash back. "
                f"From December 1 this page shows which kept the rate and which dropped.")
        answer = (f"On Cyber Monday, {long(CM)}, {nonzero} of the {len(rows)} stores we read every morning showed cash back on Rakuten. "
                  f"Of the {len(both)} also read on Black Friday, {c['higher']} showed more on Cyber Monday, {c['same']} the same and {c['lower']} less. "
                  f"Whether the rates hold after Monday is not stated by Rakuten. The first reading after Cyber Monday is taken at about 5 AM Pacific on December 1, "
                  f"and from then this page shows, store by store, which kept the rate, which dropped and which rose.")
        rows.sort(key=lambda r: (key_rate(r[2][CM]), r[0].lower()))
        main = (f'<h2>The Cyber Monday rates the later readings will be measured against</h2>'
                f'<p>Headline rate on each store\'s Rakuten page on the morning of {long(CM)}, with the Black Friday reading where we have one. '
                f'A dash means the store was added to the list after Black Friday.</p>'
                + table([f"<tr><td>{lb}</td><td>{esc(v.get(BF, '-'))}</td><td>{esc(v[CM])}</td></tr>" for nm, lb, v in rows],
                        [f"Store", "Nov 27 (Black Friday)", "Nov 30 (Cyber Monday)"]))
        faq = [("Do Rakuten's Cyber Monday rates last after Monday?",
                f"Rakuten's pages do not state an end date; that is not confirmed. This page compares each store's rate each morning from December 1 "
                f"with its Cyber Monday reading of {long(CM)}, so the answer is shown store by store once the first later reading exists."),
               ("Were Rakuten rates higher on Cyber Monday or Black Friday?",
                f"Of {len(both)} stores read on both mornings, {c['higher']} showed a higher headline rate on Cyber Monday, {c['same']} the same and {c['lower']} a lower one."),
               faq_how]
        md_rows = "\n".join(f"| {nm} | {v.get(BF, '-')} | {v[CM]} |" for nm, lb, v in rows)
        md_table = f"| Store | Nov 27 (Black Friday) | Nov 30 (Cyber Monday) |\n|---|---|---|\n{md_rows}\n"
    else:
        cur = []
        for nm, lb, v in rows:
            if last not in v:
                continue
            after = sorted(d for d in v if d > CM)
            moved = next((d for d in after if v[d] != v[CM]), None)
            cur.append((nm, lb, v[CM], v[last], cmp(v[CM], v[last]), moved))
        g = {k: sorted((x for x in cur if x[4] == k), key=lambda x: (key_rate(x[3]), x[0].lower())) for k in ("same", "lower", "higher", "changed")}
        kept_paying = [x for x in g["same"] if x[3] != "None"]
        days = (date.fromisoformat(last) - date.fromisoformat(CM)).days
        ago = "the morning after Cyber Monday" if days == 1 else f"{days} days after Cyber Monday"
        names = lambda xs, k: ", ".join(f"{x[0]} ({_say(x[3])})" for x in xs[:k])
        desc = (f"On {long(last)}, {len(kept_paying)} of {len(cur)} stores still showed their Cyber Monday Rakuten rate, "
                f"{len(g['lower'])} showed less and {len(g['higher'])} more. Store by store.")
        answer = (f"On {long(last)}, {ago}, {len(kept_paying)} of the {len(cur)} stores we read every morning still showed the same Rakuten cash back rate as on Cyber Monday, {long(CM)}. "
                  f"{len(g['lower'])} showed a lower rate and {len(g['higher'])} a higher one"
                  + (f"; {len(g['same']) - len(kept_paying)} showed no cash back on both days." if len(g['same']) > len(kept_paying) else "."))
        tr3 = lambda x: f"<tr><td>{x[1]}</td><td>{esc(x[2])}</td><td>{esc(x[3])}</td><td>{nice(x[5]) if x[5] else ''}</td></tr>"
        cols3 = ["Store", "Nov 30 (Cyber Monday)", f"{nice(last)}", "First day it differed"]
        main = ""
        if g["lower"] or g["changed"]:
            main += (f'<h2>Lower than on Cyber Monday</h2><p>These stores showed a lower headline rate on {long(last)} than on Cyber Monday morning.</p>'
                     + table([tr3(x) for x in g["lower"] + g["changed"]], cols3))
        if kept_paying:
            main += (f'<h2>Still at the Cyber Monday rate</h2><p>These stores showed the same headline rate on {long(last)} as on Cyber Monday morning.</p>'
                     + table([f"<tr><td>{x[1]}</td><td>{esc(x[3])}</td></tr>" for x in kept_paying], ["Store", f"Rate on Nov 30 and on {nice(last)}"]))
        if g["higher"]:
            main += (f'<h2>Higher than on Cyber Monday</h2><p>These stores showed more on {long(last)} than on Cyber Monday morning.</p>'
                     + table([tr3(x) for x in g["higher"]], cols3))
        faq = [("Do Rakuten's Cyber Monday rates last after Monday?",
                f"For some stores. On {long(last)}, {len(kept_paying)} of {len(cur)} stores read still showed their Cyber Monday rate and {len(g['lower'])} showed less"
                + (f", among them {', '.join(x[0] + ' (' + _say(x[3]) + ', was ' + _say(x[2]) + ')' for x in g['lower'][:6])}." if g["lower"] else ".")),
               ("Which stores still pay their Cyber Monday rate on Rakuten?",
                (f"On {long(last)}: {names(kept_paying, 8)}" + (f", and {len(kept_paying) - 8} more in the table." if len(kept_paying) > 8 else ".")) if kept_paying
                else f"None of the {len(cur)} stores read on {long(last)} showed its Cyber Monday rate."),
               faq_how]
        md_rows = "\n".join(f"| {x[0]} | {x[2]} | {x[3]} | {x[4] if x[4] != 'same' else 'same'} |" for k in ("lower", "changed", "same", "higher") for x in g[k])
        md_table = f"| Store | Nov 30 (Cyber Monday) | {nice(last)} | Against Cyber Monday |\n|---|---|---|---|\n{md_rows}\n"
    title = AFTER_TITLE
    body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>
<p>This page is information, not financial advice. The rates are our own once-a-day readings of the headline rate on each store's public Rakuten page. "Up to" rates apply to some categories only, a rate can change within a day, and the rate shown when you activate is the one that counts.</p>
{main}
<h2>How the readings are taken</h2>
<p>Once a day, at about 5 AM Pacific, a script opens each store's public page on rakuten.com and records the headline rate in the page title. This page compares the newest reading with the one taken on the morning of Cyber Monday, {long(CM)}, and is rebuilt after every reading. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>. Today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, the day itself is on <a href="{BASE}rakuten-cyber-monday-cash-back-2026/">Rakuten on Cyber Monday 2026</a>, and <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a> shows where each store stands against all of our readings.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": CM, "mainEntityOfPage": SITE + AFTER_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{mini_cta(["rakuten"])}{body}</article></div>')
    write(AFTER_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, AFTER_PATH,
                                            "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                            + f'<link rel="alternate" type="text/markdown" href="{BASE}{AFTER_PATH}index.md">',
                                            og_type="article"))
    write(AFTER_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{AFTER_PATH}\nRates read: {last}\nPublisher: {NAME} (independent; this page ends with a disclosed referral link)\n\n"
          f"{answer}\n\n{md_table}\n" + "".join(f"**{q}**\n{a}\n\n" for q, a in faq))
    return title, desc


HOLIDAY_SLUGS = {"rakuten-black-friday-cash-back-2026": "<h2>Exclusions</h2>",
                 "rakuten-cyber-monday-cash-back-2026": "<h2>How it differs from Black Friday</h2>"}


def holiday_grid_html():
    """Every tracked store's headline rate on each day from Nov 24 to Nov 30, 2026, with a count of how many
    rose, fell or stayed. Built from research/rakuten-rates.csv, so it grows by itself each day through Cyber Monday."""
    try:
        import rates as _rates
        slug = {s[0]: s[2] for s in _rates.STORES}
    except Exception:
        return ""
    by = {}
    for sl, h in STORE_HISTORY.items():
        w = [(d, r) for d, r in h if "2026-11-24" <= d <= "2026-11-30"]
        if w:
            by[sl] = dict(w)
    days = sorted({d for v in by.values() for d in v})
    if len(days) < 2:
        return ""
    name = {v: k for k, v in slug.items()}

    def num(rate):
        if rate == "None":
            return 0.0
        m = re.fullmatch(r"(?:Up to )?([\d.]+)%", rate)
        return float(m.group(1)) if m else None

    last = days[-1]
    up = down = same = none = 0
    rows = []
    for key, v in by.items():
        if last not in v:
            continue
        sl = key.split("#")[0]
        if "#" in key:
            name[sl] = key.split("#")[1]
        ds = sorted(v)
        a, b = num(v[ds[0]]), num(v[last])
        if v[last] == "None":
            none += 1
        if len(ds) < 2 or a is None or b is None:
            note = "" if len(ds) > 1 else "first reading"
        elif b > a:
            up += 1; note = "higher"
        elif b < a:
            down += 1; note = "lower"
        else:
            same += 1; note = "same"
        store = esc(name.get(sl, sl))
        if key_slug(key):
            store = f'<a href="{BASE}{key_slug(key)}/">{store}</a>'
        cells = "".join(f"<td>{esc(v.get(d, '-'))}</td>" for d in days)
        rows.append((-(b if b is not None else -1), name.get(sl, sl).lower(), f"<tr><td>{store}</td>{cells}<td>{note}</td></tr>"))
    n_first = sum(1 for r in rows if r[2].endswith("<td>first reading</td></tr>"))
    firsts = f" {n_first} were added to the list that day, so they have one reading and nothing to compare yet." if n_first else ""
    rows.sort()
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    labels = {"2026-11-26": " (Thanksgiving)", "2026-11-27": " (Black Friday)", "2026-11-30": " (Cyber Monday)"}
    head = "".join(f"<th>{nice(d)}{labels.get(d, '')}</th>" for d in days)
    return (f'<h2>Every store we track, day by day from November 24</h2>'
            f'<p>We read the headline rate on each store\'s Rakuten page once a day. Of the {len(rows)} stores read on {long(last)}, '
            f'{up} showed a higher headline rate than on their first reading this week, {down} a lower one and {same} the same. '
            f'{none} showed no cash back.{firsts} A new column is added each day through Cyber Monday, November 30. '
            f'"Up to" rates apply to some categories only; each store\'s page lists them. '
            f'<a href="{BASE}rakuten-rate-history/">Full history and download</a>.</p>'
            f'<div class="tablewrap"><table><thead><tr><th>Store</th>{head}<th>Against first reading</th></tr></thead>'
            f'<tbody>{"".join(r[2] for r in rows)}</tbody></table></div>')


# Fee calculator data: (credit, dollars per year at face value, note). Sources: the credit pages in content/.
CALC = {
    "amex": {"card": "Amex Platinum", "fee": 895, "more": "amex-platinum-credits-real-value",
             "extras": "lounges, hotel status, travel protections and points", "credits": [
        ("Hotel credit (prepaid Fine Hotels + Resorts, The Hotel Collection or Airbnb Luxe via Amex Travel)", 600, "$300 each half-year"),
        ("Resy restaurants", 400, "$100 per quarter"),
        ("Digital entertainment (streaming)", 300, "$25 per month"),
        ("lululemon", 300, "$75 per quarter"),
        ("Equinox membership", 300, "yearly"),
        ("CLEAR+ membership", 219, "yearly"),
        ("Airline incidental fees", 200, "one airline you pick; not tickets"),
        ("Uber Cash", 200, "$15 per month, $35 in December"),
        ("Oura ring", 200, "hardware only"),
        ("Walmart+ membership", 155, "$12.95 per month plus tax"),
        ("Uber One membership", 120, "yearly"),
        ("Global Entry or TSA PreCheck", 30, "$120 once every 4 years"),
    ]},
    "reserve": {"card": "Chase Sapphire Reserve", "fee": 795, "cta": "chase", "more": "chase-sapphire-reserve-credits-real-value",
                "extras": "airport lounge access, the higher earning rates and points", "credits": [
        ("Travel credit", 300, "any travel purchase, each account year"),
        ("The Edit hotels", 500, "$250 per prepaid stay of two nights or more"),
        ("Dining (Exclusive Tables restaurants on OpenTable)", 300, "$150 each half-year"),
        ("StubHub and viagogo", 300, "$150 each half-year, through 2027"),
        ("DoorDash promos", 420, "$35 a month in three separate promos"),
        ("DashPass membership", 120, "Chase's stated value"),
        ("Lyft", 120, "$10 a month, through September 2027"),
        ("Peloton membership", 120, "$10 a month, through 2027"),
        ("Apple TV and Apple Music", 324, "Chase's stated value"),
        ("Global Entry, TSA PreCheck or NEXUS", 30, "$120 once every 4 years"),
    ]},
    "preferred": {"card": "Chase Sapphire Preferred", "fee": 95, "cta": "chase", "more": "chase-sapphire-preferred-one-trip-a-year",
                  "extras": "trip and rental car cover, transfers to airline and hotel programs, and the points you earn", "credits": [
        ("Hotel credit (hotel stays bought through Chase Travel)", 100, "each account year"),
        ("DashPass membership", 120, "only if you would pay for it"),
    ]},
}

LOGO = ('<svg class="mark" viewBox="0 0 32 32" width="28" height="28" aria-hidden="true">'
        '<rect width="32" height="32" rx="9" fill="var(--ink)"/>'
        '<path d="M8 17.2l5 5L24.5 10" fill="none" stroke="var(--gold)" stroke-width="3.4" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>')
FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="9" '
           'fill="#12233f"/><path d="M8 17.2l5 5L24.5 10" fill="none" stroke="#f4b740" stroke-width="3.4" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def esc(s):
    return html.escape(s, quote=True)


def parse(path):
    text = path.read_text()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise SystemExit(f"no frontmatter: {path}")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    meta["cta"] = [c.strip() for c in meta.get("cta", "").split(",") if c.strip()]
    body = re.sub(r"^# .*\n+", "", m.group(2).strip())
    meta["body"] = body
    meta["topic"] = meta.get("topic") or (meta["cta"][0] if meta["cta"] else "amex")
    if meta["topic"] not in TOPICS:
        raise SystemExit(f"unknown topic {meta['topic']} in {path}")
    for c in meta["cta"]:
        if c not in LINKS:
            raise SystemExit(f"unknown cta {c} in {path}")
    meta["minutes"] = max(2, round(len(body.split()) / 220))
    return meta


def faq_pairs(body):
    m = re.search(r"^## Quick answers\s*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    if not m:
        return []
    block = m.group(1).strip()
    pairs = [(q.strip(), " ".join(a.split())) for q, a in
             re.findall(r"\*\*(.+?\?)\*\*\s*\n?(.+?)(?=\n\s*\n\*\*|\n\*\*|\Z)", block, re.S)]
    if not pairs:
        pairs = [(q.strip(), " ".join(a.split())) for q, a in
                 re.findall(r"^### (.+?\?)\s*\n(.+?)(?=^### |\Z)", block, re.S | re.M)]
    return pairs


def plain(md_text):
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md_text)
    return re.sub(r"[*_`]", "", t)


def cta_html(keys):
    if not keys:
        return ""
    boxes = []
    for k in keys:
        link = LINKS[k]
        boxes.append(
            f'<div class="cta"><p class="eyebrow">Referral link</p><h3>{esc(link["name"])}</h3>'
            f'<p>{esc(link["offer"])}</p>'
            f'<p><a class="btn" rel="sponsored nofollow" data-go="{k}" href="{BASE}go/{k}/">{esc(link["button"])}</a></p>'
            f'<p class="fine">{esc(link["we_get"])} It costs you nothing extra. '
            f'<a href="{BASE}disclosure/">How we earn</a>.</p></div>'
        )
    return '<section class="ctas" aria-label="Referral links">' + "".join(boxes) + "</section>"


def newest_reading(slug):
    """(store, rate, day) for a store page's newest reading, "None" included (STORE_RATES holds percentage rates only).
    None when the page is not one store's page or the reading is over 2 days old."""
    h = STORE_HISTORY.get(slug)
    try:
        import rates as _rates
        names = [s[0] for s in _rates.STORES if s[2] == slug]
        if not h or len(names) != 1 or (date.today() - date.fromisoformat(h[-1][0])).days > 2:
            return None
        return (names[0], h[-1][1], h[-1][0])
    except Exception:
        return None


def mini_cta(keys, store=None):
    """store is optional: (store name, newest headline rate, day read as YYYY-MM-DD) on a Rakuten store page."""
    if not keys:
        return ""
    others = [k for k in ("topcashback", "befrugal", "capitaloneshopping") if k in LINKS]
    if store and store[1] == "None" and list(keys) == ["rakuten"] and others:
        # Rakuten showed no cash back at this store, so the top line does not lead with joining Rakuten.
        day = date.fromisoformat(store[2]).strftime("%B %-d, %Y")
        names = [LINKS[k]["name"] for k in others]
        btns = " ".join(
            f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="top" href="{BASE}go/{k}/">{esc(LINKS[k]["button"])}</a>'
            for k in others)
        btns += (f' <a class="btn small minor" rel="sponsored nofollow" data-go="rakuten" data-pos="top" href="{BASE}go/rakuten/">'
                 f'{esc(LINKS["rakuten"]["button"])}</a>')
        return (f'<p class="minicta nopay"><span>Rakuten\'s page for {esc(store[0])} showed no cash back on {day}, so a purchase there earns '
                f'nothing through Rakuten and does not count toward its sign-up bonus. '
                f'{esc(", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0])} '
                f'{"are separate cash back sites" if len(names) > 1 else "is a separate cash back site"} you can join and check before you buy; '
                f'we have not read their rates for this store. Referral links: we earn if you sign up.</span> {btns}</p>')
    links = " ".join(
        f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="top" href="{BASE}go/{k}/">{esc(LINKS[k]["button"])}</a>'
        for k in keys)
    # An optional "top" line in links.json states the dated offer next to the first button.
    tops = " ".join(
        esc(LINKS[k]["top"]) + (f' <a href="{BASE}{LINKS[k]["top_link"]["href"]}">{esc(LINKS[k]["top_link"]["text"])}</a>.'
                                if LINKS[k].get("top_link") else "")
        for k in keys if LINKS[k].get("top"))
    lead = tops or "Read the page first."
    member = ""
    if list(keys) == ["rakuten"] and "topcashback" in LINKS and "befrugal" in LINKS and "capitaloneshopping" in LINKS:
        # Most people who land on a rate page already have Rakuten, and its bonus is for new members only.
        member = (f'<p class="fine member">Already a Rakuten member? Its bonus is for new members only. TopCashback, BeFrugal and Capital One Shopping are separate '
                  f'cash back sites you can still join and compare before you buy: '
                  f'<a rel="sponsored nofollow" data-go="topcashback" data-pos="member" href="{BASE}go/topcashback/">'
                  f'{esc(LINKS["topcashback"]["button"])}</a> or <a rel="sponsored nofollow" data-go="befrugal" data-pos="member" href="{BASE}go/befrugal/">{esc(LINKS["befrugal"]["button"])}</a> or <a rel="sponsored nofollow" data-go="capitaloneshopping" data-pos="member" href="{BASE}go/capitaloneshopping/">{esc(LINKS["capitaloneshopping"]["button"])}</a>. Those are our referral links too; we earn if you join and earn cash back. Have an American Express card that earns Membership Rewards? Rakuten can pay you in points in place of cash: <a href="{BASE}rakuten-amex-points-worth-more-than-cash/">are the points worth more than the cash</a>.</p>')
    return (f'<p class="minicta"><span>Referral link{"s" if len(keys) > 1 else ""}: we earn if you sign up. '
            f'{lead}</span> {links}</p>{member}')


# /offers/ related reading: the words that name each product in a slug or title, and pages that always come first
# (a title is given only for a page built from readings, which has no entry in content/).
OFFER_WORDS = {"amex": ["amexplatinum"], "chase": ["chasesapphire", "sapphirepreferred", "sapphirereserve"]}
OFFER_FIRST = {"amex": [("amex-platinum-referral-vs-public-offer", None), ("highest-amex-platinum-welcome-offer-how-to-check", None),
                        ("amex-platinum-credits-real-value", None)],
               "chase": [("chase-sapphire-bonus-today", "Chase Sapphire bonus today: public offer against referral offer"),
                         ("chase-sapphire-referral-vs-public-offer", None), ("chase-sapphire-bonus-eligibility-2026", None)],
               "rakuten": [("rakuten-50-bonus-how-it-works", None), ("how-does-rakuten-work-step-by-step", None),
                           ("rakuten-cash-back-rates-today-by-store", None), ("rakuten-amex-points-worth-more-than-cash", None)],
               "topcashback": [("how-does-topcashback-work-step-by-step", None), ("rakuten-vs-topcashback", None)]}


def calc_link(pg):
    if not ({"amex", "chase"} & set(pg["cta"])):
        return ""
    anchor = "#amex" if pg["cta"][0] == "amex" else "#preferred"
    return (f'<p class="calclink">Not sure the fee pays off? <a href="{BASE}fee-calculator/{anchor}">Run your own numbers in the '
            f'annual fee calculator</a>.</p>')


def layout(title, description, content, path, extra_head="", noindex=False, og_type="website", image="og/default.png"):
    canonical = SITE + path
    if len(description) > 160:
        # pages built from readings: keep the search description to 160 characters, ending on a whole sentence when one fits
        cut = description[:160]
        end = max(cut.rfind(". "), cut.rfind('." '))
        description = cut[:end + 1] if end >= 70 else cut[:157].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    robots = '<meta name="robots" content="noindex">' if noindex else ""
    live = [t for k, t in TOPICS.items() if k in LIVE_TOPICS]
    topic_nav = "".join(f'<a href="{BASE}{t["slug"]}/">{esc(t.get("nav", t["label"]))}</a>' for t in live)
    topic_foot = "".join(f'<li><a href="{BASE}{t["slug"]}/">{esc(t["label"])}</a></li>' for t in live)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}">
{robots}{VERIFY}
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{SITE}{image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE}{image}">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/atom+xml" title="{NAME}: Rakuten cash back rate changes" href="{BASE}feed.xml">
<link rel="alternate" type="application/rss+xml" title="{NAME}: newest pages" href="{BASE}rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{BASE}style.css">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site"><div class="wrap bar">
<a class="brand" href="{BASE}">{LOGO}<span>{NAME}</span></a>
<nav aria-label="Topics">{topic_nav}<a class="navoffers" href="{BASE}offers/">Offers</a></nav>
</div></header>
<main id="main">
{content}
</main>
<footer class="site"><div class="wrap">
<div class="fcols">
<div><a class="brand" href="{BASE}">{LOGO}<span>{NAME}</span></a>
<p>{TAGLINE}</p></div>
<div><h4>Topics</h4><ul>{topic_foot}</ul></div>
<div><h4>The site</h4><ul>
<li><a href="{BASE}about/">About</a></li>
<li><a href="{BASE}offers/">Current referral offers</a></li>
<li><a href="{BASE}fee-calculator/">Annual fee calculator</a></li>
<li><a href="{BASE}how-we-check-facts/">How we check facts</a></li>
<li><a href="{BASE}disclosure/">How we earn</a></li>
<li><a href="{BASE}privacy/">Privacy</a></li>
<li><a href="{BASE}cookies/">Cookies</a></li>
<li><a href="{BASE}contact/">Contact</a></li></ul></div>
</div>
<p class="legal"><strong>Disclosure:</strong> {NAME} is independent and is not a bank or card issuer. Some pages contain referral links. If you sign up through one, we earn points or cash from that company. It does not change what a page says, and it costs you nothing extra.</p>
<p class="legal">The content here is information only and is not financial, tax or legal advice. Offers, fees and rules change. Check the provider's own page before you decide. Opinions are ours alone and have not been reviewed or approved by any company mentioned.</p>
<p class="legal">&copy; {date.today().year} {NAME}</p>
</div></footer>
{ANALYTICS}
</body>
</html>
"""


def write(path, text):
    p = OUT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def page_md(pg):
    return (f'# {pg["title"]}\n\nSource: {SITE}{pg["slug"]}/\nFacts checked: {pg.get("checked", "")}\n'
            f'Publisher: {NAME} (independent; some pages end with a disclosed referral link)\n\n{pg["body"]}\n')


def qcard(p):
    t = TOPICS[p["topic"]]
    return (f'<a class="qcard" href="{BASE}{p["slug"]}/"><span class="tag">{esc(t["label"])}</span>'
            f'<strong>{esc(p["title"])}</strong><span class="desc">{esc(p["description"])}</span>'
            f'<span class="more">Read the answer &rarr;</span></a>')


def simple_page(path, title, description, body_html):
    content = f'<div class="wrap narrow"><article class="prose"><h1>{esc(title)}</h1>{body_html}</article></div>'
    write(path + "index.html", layout(f"{title} | {NAME}", description, content, path))



CARD_PATH = "chase-sapphire-bonus-today/"


def card_offer_page():
    """Chase Sapphire welcome offers as read today by offers.py, public page against this site's referral page, with every
    earlier reading. Built from research/card-offers.csv on every build, so the date and the figures are new each day."""
    import csv
    f = ROOT / "research" / "card-offers.csv"
    if not f.exists():
        return False
    rows = list(csv.DictReader(f.open()))
    if not rows:
        return False
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    last = max(r["date"] for r in rows)
    first = min(r["date"] for r in rows)
    now = {(r["card"], r["source"]): r for r in rows if r["date"] == last}
    def say(r):
        if not r:
            return "not read"
        t = f'{r["points"]} points'
        if r["spend"]:
            t += f' after {r["spend"]} of purchases in the first {r["months"]} months'
        return t
    cards = ["Chase Sapphire Preferred", "Chase Sapphire Reserve"]
    pp, pr = now.get((cards[0], "public")), now.get((cards[0], "referral"))
    if not pp and not pr:
        return False
    def verdict(card):
        a, b = now.get((card, "public")), now.get((card, "referral"))
        if not a or not b:
            return "Only one of the two pages could be read today."
        x, y = int(a["points"].replace(",", "")), int(b["points"].replace(",", ""))
        return "The same on both pages." if x == y else (f"The referral page showed {y - x:,} more points." if y > x else f"The public page showed {x - y:,} more points.")
    lead = pp or pr
    res = now.get((cards[1], "public")) or now.get((cards[1], "referral"))
    # today's figures in the title: Preferred, then Reserve
    title = (f'Chase Sapphire bonus today: {lead["points"]} / {res["points"]} points' if res
             else f'Chase Sapphire Preferred bonus today: {lead["points"]} points')
    desc = (f"Read {long(last)}: Chase Sapphire Preferred showed {say(lead)}. Public page against a referral page, both cards, with every earlier reading.")
    answer = (f"On {long(last)}, Chase's public page for the Sapphire Preferred showed {say(pp)}, and a refer-a-friend page showed {say(pr)}. "
              f"{verdict(cards[0])} For the Sapphire Reserve the public page showed {say(now.get((cards[1], 'public')))} and the referral page showed {say(now.get((cards[1], 'referral')))}.")
    table = "".join(f"<tr><td>{esc(c)}</td><td>{esc(say(now.get((c, 'public'))))}</td><td>{esc(say(now.get((c, 'referral'))))}</td><td>{esc(verdict(c))}</td></tr>" for c in cards)
    days = sorted({r["date"] for r in rows}, reverse=True)
    by = {(r["date"], r["card"], r["source"]): r["points"] for r in rows}
    hist = "".join(f"<tr><td>{long(d)}</td>" + "".join(f"<td>{esc(by.get((d, c, s), 'not read'))}</td>" for c in cards for s in ("public", "referral")) + "</tr>" for d in days[:60])
    changed = [d for i, d in enumerate(days[:-1]) if any(by.get((d, c, s)) != by.get((days[i + 1], c, s)) for c in cards for s in ("public", "referral"))]
    change_line = (f"The figures last changed on {long(changed[0])}." if changed else
                   f"No figure has changed since the first reading on {long(first)}.")
    faq = [("What is the Chase Sapphire Preferred welcome bonus today?", f"On {long(last)}, Chase's public page showed {say(pp)}."),
           ("Is the Chase Sapphire referral bonus higher than the public offer?", f"On {long(last)}: {verdict(cards[0]).lower()} Public: {say(pp)}. Referral: {say(pr)}."),
           ("What is the Chase Sapphire Reserve welcome bonus today?", f"On {long(last)}, Chase's public page showed {say(now.get((cards[1], 'public')))}.")]
    body = f"""
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>
{mini_cta(["chase"])}
<p>This page is information, not financial advice. Chase can show a different offer to different people, in a branch or after you sign in; the page you apply on is the one that counts. The button is this site's refer-a-friend link, and the person who runs this site earns Chase points if you are approved through it.</p>
<h2>Both cards, read {long(last)}</h2>
<div class="tablewrap"><table><thead><tr><th>Card</th><th>Chase's public page</th><th>Refer-a-friend page</th><th>Difference</th></tr></thead><tbody>{table}</tbody></table></div>
<p>{esc(change_line)}</p>
<h2>Every reading</h2>
<div class="tablewrap"><table><thead><tr><th>Read on</th><th>Preferred, public</th><th>Preferred, referral</th><th>Reserve, public</th><th>Reserve, referral</th></tr></thead><tbody>{hist}</tbody></table></div>
<p>Figures are bonus points. A day is missing when a page could not be read.</p>
<h2>How this is read</h2>
<p>Once a day a script opens Chase's public pages for the two cards and the refer-a-friend page this site links to, and records the welcome offer sentence from each. Nothing is typed in or estimated. Annual fees, eligibility and what counts as spending are on these pages: <a href="{BASE}chase-sapphire-referral-vs-public-offer/">referral against public offer</a>, <a href="{BASE}chase-sapphire-bonus-eligibility-2026/">who can get the bonus</a>, <a href="{BASE}chase-sapphire-welcome-bonus-spending-requirement/">the spending requirement</a>.</p>
<h2>Questions</h2>
{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="nofollow" href="https://creditcards.chase.com/rewards-credit-cards/sapphire/preferred">Chase: Sapphire Preferred</a></li><li><a rel="nofollow" href="https://creditcards.chase.com/rewards-credit-cards/sapphire/reserve">Chase: Sapphire Reserve</a></li><li>Chase refer-a-friend page (the button above)</li></ul>
{cta_html(["chase"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": first, "mainEntityOfPage": SITE + CARD_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}chase-sapphire/">Chase Sapphire</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Offers read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(CARD_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, CARD_PATH,
                                           "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                           + f'<link rel="alternate" type="text/markdown" href="{BASE}{CARD_PATH}index.md">', og_type="article"))
    write(CARD_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{CARD_PATH}\nOffers read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
          f"{answer}\n\n{change_line}\n\n" + "\n".join(f"- {c}: public {say(now.get((c, 'public')))}; referral {say(now.get((c, 'referral')))}. {verdict(c)}" for c in cards) + "\n")
    return title, desc


# Generated store pages only: Google is asked not to index them; Bing and every other reader still do.
GOOGLE_NOINDEX = '<meta name="googlebot" content="noindex">'


def store_page(slug):
    """One released store's page, from its readings in research/rakuten-rates.csv and nothing else: today's rate, where it
    stands among our readings, every reading, and three answers worked out from them. Rebuilt on every build."""
    g = GENERATED[slug]
    store, h = g["store"], STORE_HISTORY.get(g["key"], [])
    if not h:
        return False
    path = slug + "/"
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    shown = lambda r: "no cash back" if r == "None" else _say(r) + " cash back"
    (first, _), (last, rate), n = h[0], h[-1], len(h)
    low = "none" if rate == "None" else _say(rate)
    rates_seen = {r for _, r in h}
    st = standing(g["key"])
    if n == 1:
        stand = "That is our first reading of this store."
    elif rates_seen == {"None"}:
        stand = f"It showed no cash back on all {n} days we read it since {nice(first)}."
    elif len(rates_seen) == 1:
        stand = f"It showed the same headline rate on all {n} days we read it since {nice(first)}."
    elif st:
        stand = st[1]
    else:
        stand = f"Our {n} daily readings since {nice(first)} are in the table below."
    run = n - 1
    while run > 0 and h[run - 1][1] == rate:
        run -= 1
    changes = sum(1 for i in range(1, n) if h[i][1] != h[i - 1][1])
    nums = [_pct(r) for _, r in h]
    title = f"Rakuten {store} cash back today: {low}"
    desc = (f"Rakuten's page for {store} showed {shown(rate)} on {long(last)}. Every daily reading since {nice(first)}, "
            f"with the highest and the lowest.")
    answer = f"On {long(last)}, Rakuten's page for {store} showed {shown(rate)}. {stand}"
    trs = ""
    for i in range(n - 1, -1, -1):
        d, r = h[i]
        note = "first reading" if i == 0 else ("same as the day before" if r == h[i - 1][1] else f"was {'none' if h[i - 1][1] == 'None' else _say(h[i - 1][1])}")
        trs += f"<tr><td>{long(d)}</td><td>{esc(r)}</td><td>{esc(note)}</td></tr>"
    if len(rates_seen) == 1:
        a_high = (f"{'Our one reading, on ' + long(first) + ',' if n == 1 else f'Every one of our {n} daily readings since {long(first)}'} "
                  f"showed {shown(rate)}, so there is no higher or lower reading to compare.")
    elif all(x is not None for x in nums):
        hi_d, hi_r = [(d, r) for (d, r), x in zip(h, nums) if x == max(nums)][-1]
        lo_d, lo_r = [(d, r) for (d, r), x in zip(h, nums) if x == min(nums)][-1]
        a_high = (f"The highest of our {n} daily reading{'' if n == 1 else 's'} since {long(first)} is {shown(hi_r)}, last seen {long(hi_d)}. "
                  + (f"The lowest is {shown(lo_r)}, last seen {long(lo_d)}." if max(nums) != min(nums) else "It showed nothing lower in that time."))
    else:
        seen = []
        for _, r in h:
            if r not in seen:
                seen.append(r)
        a_high = (f"Our {n} daily reading{'' if n == 1 else 's'} since {long(first)} showed {', then '.join(shown(r) for r in seen)}. "
                  f"A dollar amount and a percentage cannot be ranked against each other, so no highest is given.")
    a_change = (f"In {n} daily reading{'' if n == 1 else 's'} since {long(first)}, the headline changed {changes} time{'' if changes == 1 else 's'}. "
                + (f"It has shown {shown(rate)} on every reading." if run == 0 else f"It has shown {shown(rate)} since {long(h[run][0])}."))
    faq = [(f"What is the Rakuten cash back rate at {store} today?", answer),
           (f"What is the highest Rakuten rate {store} has shown?", a_high),
           (f"How often does the Rakuten rate at {store} change?", a_change)]
    src = f"https://www.rakuten.com/{g['addr']}"
    if rate == "None":
        how = (f"<p>While Rakuten's page for {esc(store)} shows no cash back, there is nothing to activate there. If a rate appears, it will be in the "
               f"table above after the next morning reading. The store's page on Rakuten is the one that counts, so look at it before you buy.</p>")
    else:
        cat = ('The headline says "up to", so it is the top rate and some categories earn less.' if rate.startswith("Up to")
               else "The headline is a single figure, but Rakuten can list a different rate for some categories.")
        how = (f"<ul><li><strong>Activate first.</strong> Start from {esc(store)}'s page on Rakuten before you buy, then check out in the same visit. "
               f'The steps are on <a href="{BASE}how-does-rakuten-work-step-by-step/">how Rakuten works, step by step</a>.</li>'
               f"<li><strong>The rate can differ by category.</strong> {cat} We record the headline only.</li>"
               f"<li><strong>The store's page on Rakuten is the one that counts.</strong> We read it once a day and a rate can change within a day, "
               f"so the rate shown there when you activate is the one that applies.</li></ul>")
    body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>
{mini_cta(["rakuten"], store=(store, rate, last))}
<p>This page is information, not financial advice. It is built from our own daily readings of the headline rate on Rakuten's page for {esc(store)} and says nothing else about the store. "Highest" and "lowest" mean among those readings, the first of which was {long(first)}.</p>
<h2>Every reading of {esc(store)}</h2>
<div class="tablewrap"><table><thead><tr><th>Day read</th><th>Headline rate</th><th>Change</th></tr></thead><tbody>{trs}</tbody></table></div>
<p>"None" means the page showed no cash back that day. A day is missing when the page could not be read. Today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, and <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a> shows where each one stands. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>.</p>
<h2>How to get it</h2>
{how}
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="{src}">Rakuten: {esc(store)} store page (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": min(g["released"], last), "mainEntityOfPage": SITE + path,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE},
              {"@type": "ListItem", "position": 2, "name": TOPICS["rakuten"]["label"], "item": SITE + TOPICS["rakuten"]["slug"] + "/"},
              {"@type": "ListItem", "position": 3, "name": title, "item": SITE + path}]},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(path + "index.html", layout(f"{title} | {NAME}", desc, content, path,
                                      "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                      + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">'
                                      + GOOGLE_NOINDEX, og_type="article"))
    md_text = (f"# {title}\n\nSource: {SITE}{path}\nRates read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
               f"{answer}\n\n## Every reading of {store}\n\n| Day read | Headline rate |\n|---|---|\n"
               + "\n".join(f"| {d} | {r} |" for d, r in reversed(h))
               + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq)
               + f"\n\n## Sources\n\n- Rakuten: {store} store page (read daily): {src}\n- Our readings: {SITE}data/rakuten-rates.csv\n")
    write(path + "index.md", md_text)
    return title, desc, last, md_text


SALE_PATH = "is-rakuten-having-a-sale-today/"


def sale_today_page():
    """Whether Rakuten states a sitewide event today, as read by events.py from Rakuten's public promotions page, with how
    many tracked stores are at 10% and 15% or more against the previous readings. Built from research/rakuten-events.csv
    and research/rakuten-rates.csv on every build. Only what the readings show; no forecast."""
    import csv
    f = ROOT / "research" / "rakuten-events.csv"
    if not f.exists():
        return False
    ev = {r["date"]: r for r in csv.DictReader(f.open()) if r.get("headline")}
    if not ev:
        return False
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    # tracked stores at 10% or more and at 15% or more, for every day in the rates file
    per = {}
    try:
        for r in csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")):
            c = per.setdefault(r["date"], [0, 0, 0])
            p = _pct(r["rate"]) or 0.0
            c[0] += p >= 10
            c[1] += p >= 15
            c[2] += 1
    except Exception:
        pass
    last, first = max(ev), min(ev)
    e = ev[last]
    head, stores, ends = e["headline"], e.get("stores_stated", ""), e.get("ends", "")
    share = lambda k, n: f"{round(100 * k / n)}%"
    rate_named = re.search(r"\d+(?:\.\d+)?%|\b(?:double|triple)\b", head, re.I)
    if rate_named:
        named_double = re.search(r"\b(?:double|triple)\b", head, re.I)
        s1 = ((f'Yes: on {long(last)}, ' if named_double else f'On {long(last)}, ') + f'Rakuten\'s own promotions page is headed "{head}"'
              + (f' and counts "{stores}"' if stores else "")
              + (f", with an end date of {long(ends)}." if ends else ", with no end date stated.")
              + ("" if named_double else " The heading does not use the words double cash back."))
    else:
        s1 = (f'On {long(last)}, Rakuten\'s own promotions page names no cash back rate in its first heading, which reads "{head}"'
              + (f", with an end date of {long(ends)}." if ends else "."))
    today = per.get(last)
    before = [d for d in sorted(per) if d < last][-7:]
    if today:
        n10, n15, n = today
        s2 = (f"Of the {n} stores this site read that morning, {n10} ({share(n10, n)}) showed 10% cash back or more "
              f"and {n15} ({share(n15, n)}) showed 15% or more")
        if before:
            a10 = sum(per[d][0] / per[d][2] for d in before) / len(before)
            a15 = sum(per[d][1] / per[d][2] for d in before) / len(before)
            k = len(before)
            s2 += (f", against an average of {round(100 * a10)}% and {round(100 * a15)}% of stores read over the previous "
                   f"{k} reading{'' if k == 1 else 's'}.")
        else:
            s2 += "; there is no earlier reading to compare yet."
        count_line = f"{n10} of {n} stores read showed 10% or more and {n15} showed 15% or more."
    else:
        s2 = "Store rates were not read that morning, so there is no count of stores at 10% or 15% for the day."
        count_line = "Store rates were not read that morning."
    answer = s1 + " " + s2
    title = "Is Rakuten having a double cash back sale today?"
    desc = f'Read {long(last)}: Rakuten\'s promotions page is headed "{head}". {count_line}'
    # every day read, newest first
    days = sorted(set(per) | set(ev), reverse=True)
    def cell(d, i):
        return f"{per[d][i]} of {per[d][2]}" if d in per else "not read"
    hist = "".join(
        f"<tr><td>{long(d)}</td><td>{esc(ev[d]['headline']) if d in ev else 'not read'}</td>"
        f"<td>{esc(ev[d].get('stores_stated') or 'none stated') if d in ev else 'not read'}</td>"
        f"<td>{esc(long(ev[d]['ends']) if ev[d].get('ends') else 'none stated') if d in ev else 'not read'}</td>"
        f"<td>{cell(d, 0)}</td><td>{cell(d, 1)}</td></tr>" for d in days[:90])
    # what the readings show so far: the days with the largest share of stores at each level, and headline changes
    def peak(i):
        d = max(per, key=lambda x: (per[x][i] / per[x][2], x))
        return f"{long(d)} ({per[d][i]} of {per[d][2]} stores read)"
    evdays = sorted(ev)
    changes = [d for a, d in zip(evdays, evdays[1:]) if ev[d]["headline"] != ev[a]["headline"]]
    if changes:
        head_line = (f"The promotions page headline last changed on {long(changes[-1])}, "
                     f'from "{ev[evdays[evdays.index(changes[-1]) - 1]]["headline"]}" to "{ev[changes[-1]]["headline"]}".')
    elif len(evdays) > 1:
        head_line = f'The promotions page headline has read "{head}" on every reading since {long(first)}.'
    else:
        head_line = f"The promotions page was first read on {long(first)}, so there is no earlier headline to compare yet."
    if per:
        rfirst = min(per)
        peak_line = (f"In store readings going back to {long(rfirst)}, the day with the largest share of stores at 15% or more was "
                     f"{peak(1)}, and at 10% or more it was {peak(0)}.")
    else:
        peak_line = ""
    next_line = (f"Rakuten's promotions page gave no date for a coming event on {long(last)}, and this page does not forecast one. "
                 + (peak_line or head_line))
    faq = [("Is Rakuten having a double cash back or 15% cash back sale today?", f"{s1} {count_line}"),
           ("How many stores are at 10% cash back or more on Rakuten today?", s2 if today else count_line),
           ("When is the next Rakuten Big Give Week or double cash back sale?", next_line)]
    body = f"""
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>
{mini_cta(["rakuten"])}
<p>This page is information, not financial advice. The headline is quoted as Rakuten states it; the store counts cover only the stores this site reads each morning, not every store on Rakuten. Rates can change during the day, so the rate on the store's Rakuten page when you activate is the one that counts.</p>
<h2>What the readings show so far</h2>
<p>{esc(head_line)} {esc(peak_line)}</p>
<h2>Every day read</h2>
<div class="tablewrap"><table><thead><tr><th>Day read</th><th>Promotions page headline</th><th>Stores stated</th><th>End date stated</th><th>Our stores at 10% or more</th><th>Our stores at 15% or more</th></tr></thead><tbody>{hist}</tbody></table></div>
<p>"Not read" means that source was not read that day; the promotions page has been read since {long(first)}. "None stated" means the page was read and gave no such figure. A rate counts toward 10% or 15% on its headline, including "up to" rates, where most items earn less.</p>
<h2>How this is read</h2>
<p>Once a day a script opens Rakuten's public promotions page and records the heading of its first section word for word, the store count shown beside it and an end date if one is given. It also counts, in that morning's reading of each store's own Rakuten page, how many stores show 10% or more and 15% or more. Nothing is typed in, estimated or forecast: an event name, a date or a count that the page does not state is left blank. See <a href="{BASE}rakuten-cash-back-rates-today-by-store/">today's rate at every store read</a> and the <a href="{BASE}rakuten-rate-history/">rate history for every store</a>.</p>
<h2>Questions</h2>
{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="nofollow" href="{esc(e.get('page') or 'https://www.rakuten.com/f/promotion')}">Rakuten: latest cash back deals and promotions</a></li><li><a rel="nofollow" href="https://www.rakuten.com/stores/all">Rakuten: all stores</a></li><li><a href="{BASE}rakuten-rate-history/">This site's daily store readings</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": first, "mainEntityOfPage": SITE + SALE_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Promotions page read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(SALE_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, SALE_PATH,
                                           "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                           + f'<link rel="alternate" type="text/markdown" href="{BASE}{SALE_PATH}index.md">', og_type="article"))
    md_rows = "\n".join(
        f"- {d}: headline {chr(34) + ev[d]['headline'] + chr(34) if d in ev else 'not read'}; "
        f"stores at 10% or more {cell(d, 0)}; at 15% or more {cell(d, 1)}." for d in days[:90])
    write(SALE_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{SALE_PATH}\nPromotions page read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
          f"{answer}\n\n{head_line} {peak_line}\n\n## Every day read\n\n{md_rows}\n\n## Questions\n\n"
          + "\n\n".join(f"**{q}**\n{a}" for q, a in faq) + "\n")
    return title, desc


def rate_history_page():
    """One page with every store's readings, plus the raw file, so the history can be cited and linked."""
    import csv
    f = ROOT / "research" / "rakuten-rates.csv"
    if not f.exists():
        return False
    rows = list(csv.DictReader(f.open()))
    if not rows:
        return False
    write("data/rakuten-rates.csv", f.read_text())
    import rates as _rates
    slug = {s[0]: s[2] for s in _rates.STORES}
    by = {}
    for r in rows:
        by.setdefault(r["store"], []).append((r["date"], r["rate"]))
    days = sorted({r["date"] for r in rows})
    def num(rate):
        m = re.search(r"([\d.]+)%", rate)
        return float(m.group(1)) if m else -1.0
    def nice(d):
        return date.fromisoformat(d).strftime("%b %-d")
    trs = ""
    for store in sorted(by, key=str.lower):
        h = sorted(by[store])
        changes = sum(1 for i in range(1, len(h)) if h[i][1] != h[i - 1][1])
        hi = max(h, key=lambda x: num(x[1]))
        name = esc(store)
        if page_slug(store):
            name = f'<a href="{BASE}{page_slug(store)}/">{name}</a>'
        trs += (f"<tr><td>{name}</td><td>{esc(h[-1][1])}</td><td>{esc(hi[1])} ({nice(hi[0])})</td>"
                f"<td>{esc(h[0][1])} ({nice(h[0][0])})</td><td>{changes}</td><td>{len(h)}</td></tr>")
    first, last = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
    title = "Rakuten cash back rate history by store"
    desc = (f"Daily readings of Rakuten's headline cash back rate at {len(by)} stores since {first.strftime('%B %-d, %Y')}: "
            f"latest, highest seen and how often each changed. Free to download.")
    body = f"""
<p class="lede">The headline Rakuten cash back rate at {len(by)} large stores, read from each store's page on rakuten.com once a day since {first.strftime('%B %-d, %Y')}. Newest reading: {last.strftime('%B %-d, %Y')}. {len(rows)} readings over {len(days)} days so far.</p>
<p>This page is information, not financial advice. A rate can change within a day, and Rakuten's terms say rates may differ between members, so the rate shown when you activate is the one that counts.</p>
<div class="tablewrap"><table><thead><tr><th>Store</th><th>Latest</th><th>Highest seen</th><th>First reading</th><th>Changes</th><th>Days read</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title, such as "Up to 8%" or "2%". "None" means the page said the store offers no cash back that day. A store is missing for a day when its page could not be read. Category rates and exclusions are not in this file; each store's own page here lists them as read on its checked date.</p>
<h2>Use the data</h2>
<p>The full history is one plain file: <a href="{BASE}data/rakuten-rates.csv">rakuten-rates.csv</a> (columns: date, store, rate), also kept on <a rel="noopener" href="https://github.com/DPWonder/rakuten-cash-back-rates">GitHub</a> and updated there every morning. You may quote or chart it (CC BY 4.0); please link to this page as the source. For today's rates with what changed since yesterday, see <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>.</p>
<p class="disclosure">Worth the Fee earns from referral links on its site. <a href="{BASE}disclosure/">How we earn</a>.</p>"""
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": title, "description": desc,
          "url": SITE + "rakuten-rate-history/", "temporalCoverage": f"{days[0]}/{days[-1]}",
          "creator": {"@type": "Organization", "name": NAME, "url": SITE}, "isAccessibleForFree": True,
          "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "data/rakuten-rates.csv"}],
          "license": "https://creativecommons.org/licenses/by/4.0/", "sameAs": "https://github.com/DPWonder/rakuten-cash-back-rates"}
    content = f'<div class="wrap narrow"><article class="prose"><h1>{esc(title)}</h1>{mini_cta(["rakuten"])}{body}</article></div>'
    write("rakuten-rate-history/index.html", layout(f"{title} | {NAME}", desc, content, "rakuten-rate-history/",
                                                    f'<script type="application/ld+json">{json.dumps(ld)}</script>'))
    return True


def scoreboard(pages):
    """A plain page for the owner to check from a phone: what the automation did each day. Not indexed, not linked."""
    import csv
    import subprocess
    def rows(name):
        f = ROOT / name
        return list(csv.DictReader(f.open())) if f.exists() else []
    added = {}
    try:
        out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%ad", "--date=short", "--name-only", "--", "content"],
                             cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
        day = None
        for ln in out.splitlines():
            ln = ln.strip()
            if re.fullmatch(r"\d{4}-\d\d-\d\d", ln):
                day = ln
            elif ln.endswith(".md") and day:
                added[day] = added.get(day, 0) + 1
    except Exception:
        pass
    posts = {}
    for r in rows("posts/posted.csv"):
        posts.setdefault(r.get("date", ""), []).append(r.get("site", ""))
    nums = {r.get("date_read", ""): r for r in rows("research/numbers.csv")}
    rate_days = set()
    f = ROOT / "research" / "rakuten-rates.csv"
    if f.exists():
        rate_days = {ln.split(",")[0] for ln in f.read_text().splitlines()[1:] if ln}
    days = sorted(set(added) | set(posts) | set(nums) | rate_days, reverse=True)[:30]
    def cell(v):
        return f"<td>{esc(str(v))}</td>"
    trs = ""
    for d in days:
        n = nums.get(d, {})
        trs += ("<tr>" + cell(d) + cell(added.get(d, 0)) + cell(", ".join(sorted(posts.get(d, []))) or "none")
                + cell("yes" if d in rate_days else "no")
                + cell(n.get("search_impressions_7d", "")) + cell(n.get("search_clicks_7d", ""))
                + cell(n.get("ga_engaged_sessions_7d", "")) + cell(n.get("referral_click_7d", "")) + "</tr>")
    today = date.today().isoformat()
    last = days[0] if days else "never"
    body = f"""
<p class="lede">What the automation did each day. Built {today}; last day with work: {last}. {len(pages)} pages live; referral links: {esc(", ".join(LINKS))}.</p>
<p>How to read it: every day should show new pages, posts and "yes" under rates. A day with 0 pages and no posts means the daily run on the Mac did not happen. Search numbers lag two to three days and cover the last 7 days.</p>
<div style="overflow-x:auto"><table><thead><tr><th>Day</th><th>New pages</th><th>Posts</th><th>Rates read</th><th>Search views (7d)</th><th>Search clicks (7d)</th><th>Real visits (7d)</th><th>Referral clicks (7d)</th></tr></thead><tbody>{trs}</tbody></table></div>"""
    simple_page("scoreboard/", "Scoreboard", "What the site's automation did each day.", body)
    f = OUT / "scoreboard" / "index.html"
    f.write_text(f.read_text().replace("<head>", '<head><meta name="robots" content="noindex,nofollow">', 1))

def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copy(ROOT / "style.css", OUT / "style.css")
    (OUT / ".nojekyll").write_text("")
    (OUT / "CNAME").write_text(DOMAIN + "\n")
    (OUT / "favicon.svg").write_text(FAVICON)
    (OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)
    for extra in (ROOT / "static").glob("*") if (ROOT / "static").exists() else []:
        shutil.copy(extra, OUT / extra.name)

    pages = [parse(p) for p in sorted((ROOT / "content").glob("*.md"))]
    release_store_pages()
    for p in pages:
        # rates.py writes this table and links only stores that have a slug of their own; link the released generated pages too
        if p["slug"] == "rakuten-cash-back-rates-today-by-store":
            for sl, g in GENERATED.items():
                p["body"] = p["body"].replace(f'\n| {g["store"]} | ', f'\n| [{g["store"]}](/{sl}/) | ', 1)
    (OUT / "og").mkdir()
    (OUT / "pin").mkdir()
    shutil.copy(og.make("default", "Is that travel card or program worth the fee?", "Independent. Sourced. Dated."), OUT / "og" / "default.png")
    for p in pages:
        shutil.copy(og.make(p["slug"], p["title"], TOPICS[p["topic"]]["label"]), OUT / "og" / (p["slug"] + ".png"))
        shutil.copy(og.make_pin(p["slug"], p["title"], TOPICS[p["topic"]]["label"], p["description"]), OUT / "pin" / (p["slug"] + ".png"))
    slugs = [p["slug"] for p in pages]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        raise SystemExit(f"duplicate slugs: {dupes}")
    LIVE_TOPICS.update(p["topic"] for p in pages)
    md = markdown.Markdown(extensions=["tables", "sane_lists"])
    today = str(date.today())

    # article pages
    for pg in pages:
        md.reset()
        parts = pg["body"].split("\n\n", 1)
        answer_html = md.convert(parts[0])
        md.reset()
        body_html = md.convert(parts[1] if len(parts) > 1 else "")
        body_html = body_html.replace("<table>", '<div class="tablewrap"><table>').replace("</table>", "</table></div>")
        body_html = re.sub(r'<a href="(https?://[^"]+)"', r'<a rel="noopener" target="_blank" href="\1"', body_html)
        hist = history_html(pg["slug"])
        if hist:
            body_html = body_html.replace("<h2>Quick answers</h2>", hist + "<h2>Quick answers</h2>", 1) if "<h2>Quick answers</h2>" in body_html else body_html + hist
        if pg["slug"] in HOLIDAY_SLUGS or pg["slug"] in ("rakuten-cash-back-rates-today-by-store", "when-do-rakuten-cash-back-rates-change"):
            answer_html += (f'<p><a href="{BASE}{HILO_PATH}">Which stores are at their highest Rakuten rate today, '
                            f'and which paid more earlier this week</a>.</p>')
        if pg["slug"] in HOLIDAY_SLUGS or pg["slug"] in ("rakuten-cash-back-rates-today-by-store", "rakuten-rates-that-rose-on-cyber-monday-2026"):
            answer_html += (f'<p><a href="{BASE}{AFTER_PATH}">After Cyber Monday: which stores kept the rate and which dropped, '
                            f'read every morning from December 1</a>.</p>')
        if pg["slug"] in HOLIDAY_SLUGS:
            grid, mark = holiday_grid_html(), HOLIDAY_SLUGS[pg["slug"]]
            if grid and mark in body_html:
                body_html = body_html.replace(mark, grid + mark, 1)
        checked = pg.get("checked", today)
        nice = date.fromisoformat(checked).strftime("%B %-d, %Y")
        path = pg["slug"] + "/"
        topic = TOPICS[pg["topic"]]
        # Store pages: the search title and a line under the answer carry the rate the tracker read most recently.
        seo_title, rate_line = pg["title"], ""
        sr = STORE_RATES.get(pg["slug"])
        if sr:
            store, rate, rday = sr
            d = date.fromisoformat(rday)
            low = _say(rate)
            stand = standing(pg["slug"])
            # The title test of 2026-11-28 (a dated rate in the search title for stores N to Z) ended 2026-12-01:
            # every hand-written page keeps its own title, the same as its <h1> and its Article headline.
            rate_line = (f'<p class="ratenow"><strong>Rate read from Rakuten on {d.strftime("%B %-d, %Y")}: {esc(low)}.</strong> '
                         f'{esc(stand[1]) + " " if stand else ""}It can change within a day. '
                         f'<a href="{BASE}{HILO_PATH}">Which stores are at their highest rate today</a>. '
                         f'<a href="{BASE}rakuten-cash-back-rates-today-by-store/">Today\'s rates at every store we track</a>.</p>')
        td = store_today(pg)
        page_desc, modified = (td["description"], td["modified"]) if td else (pg["description"], checked)
        if td:
            answer_html = f'<p>{esc(td["sentence"])}</p>' + answer_html
        ld = [{
            "@context": "https://schema.org", "@type": "Article",
            "headline": pg["title"], "description": page_desc,
            "dateModified": modified, "datePublished": min(FIRST_PUBLISHED.get(pg["slug"], checked), checked), "image": SITE + "og/" + pg["slug"] + ".png",
            "mainEntityOfPage": SITE + path,
            "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
            "publisher": {"@type": "Organization", "name": NAME, "url": SITE},
        }, {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE},
                {"@type": "ListItem", "position": 2, "name": topic["label"], "item": SITE + topic["slug"] + "/"},
                {"@type": "ListItem", "position": 3, "name": pg["title"], "item": SITE + path},
            ]}]
        pairs = faq_pairs(pg["body"])
        if td:
            pairs = store_faq(pairs, td)
        if pairs:
            ld.append({
                "@context": "https://schema.org", "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": plain(q),
                                "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in pairs],
            })
        head = "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        same = [p for p in pages if p["topic"] == pg["topic"]]
        i = same.index(pg)
        related = (same[i + 1:] + same[:i])[:6]
        rel_html = ""
        if related:
            rel_html = '<section class="related"><h2>Related questions</h2><div class="qgrid">' + "".join(qcard(p) for p in related) + "</div></section>"
        disclosure = ""
        if pg["cta"]:
            disclosure = (f'<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up '
                          f'through it. <a href="{BASE}disclosure/">How we earn</a>.</p>')
        content = (
            f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
            f'<a href="{BASE}{topic["slug"]}/">{esc(topic["label"])}</a></nav>'
            f'<article class="prose"><h1>{esc(pg["title"])}</h1>'
            f'<p class="meta"><span>Facts checked {nice}</span><span>{pg["minutes"]} min read</span>'
            f'<span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
            f'{disclosure}<div class="answer"><p class="eyebrow">The short answer</p>{answer_html}</div>{rate_line}{mini_cta(pg["cta"], store=sr or newest_reading(pg["slug"]))}{calc_link(pg)}'
            f'{body_html}{cta_html(pg["cta"])}'
            f'<figure class="pinimg"><img src="{BASE}pin/{pg["slug"]}.png" width="1000" height="1500" loading="lazy" '
            f'alt="{esc(pg["title"])}" data-pin-description="{esc(pg["description"])} We earn from referral links on our site.">'
            f'<figcaption>Save this answer for later</figcaption></figure></article>{rel_html}</div>'
        )
        write(path + "index.html", layout(f'{seo_title} | {NAME}', page_desc, content, path,
                                          head + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">',
                                          og_type="article", image=f'og/{pg["slug"]}.png'))
        md_copy = store_page_md(pg, td) if td else page_md(pg)
        if sr and not td:
            st = standing(pg["slug"])
            md_copy += (f'\nRate read from Rakuten on {sr[2]}: {sr[1]}. {st[1] + " " if st else ""}'
                        f'Stores at their highest rate today: {SITE}{HILO_PATH}\n')
        write(path + "index.md", md_copy)

    # topic hubs
    for key, t in TOPICS.items():
        items = [p for p in pages if p["topic"] == key]
        if not items:
            continue
        shorts = ""
        for p in items:
            md.reset()
            shorts += (f'<h3><a href="{BASE}{p["slug"]}/">{esc(p["title"])}</a></h3>'
                       + md.convert(p["body"].split("\n\n", 1)[0]))
        ld = {"@context": "https://schema.org", "@type": "ItemList", "name": t["label"],
              "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["title"], "url": SITE + p["slug"] + "/"}
                                  for i, p in enumerate(items)]}
        content = (f'<div class="wrap"><section class="hubhead"><p class="eyebrow">Topic</p><h1>{esc(t["label"])}</h1>'
                   f'<p class="lede">{esc(t["blurb"])}</p></section>'
                   f'<div class="qgrid">{"".join(qcard(p) for p in items)}</div></div>'
                   f'<div class="wrap narrow"><section class="prose shorts"><h2>{esc(t["label"])}: every short answer on one page</h2>'
                   f'<p class="fine">Each answer links to its full page, with sources and the date it was checked. '
                   f'This is information, not financial advice.</p>{shorts}</section></div>')
        write(t["slug"] + "/index.html", layout(f'{t["label"]}: is it worth it? | {NAME}', t["blurb"], content, t["slug"] + "/",
                                                f'<script type="application/ld+json">{json.dumps(ld)}</script>'))

    # home
    newest = sorted(pages, key=lambda p: (p.get("checked", ""), (ROOT / "content" / (p["slug"] + ".md")).stat().st_mtime), reverse=True)
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{SITE}{p['slug']}/</link><guid>{SITE}{p['slug']}/</guid>"
        f"<description>{esc(p['description'])}</description>"
        f"<pubDate>{date.fromisoformat(p.get('checked', today)).strftime('%a, %d %b %Y')} 00:00:00 GMT</pubDate></item>\n"
        for p in newest[:30])
    # the newest-pages RSS feed lives at rss.xml; feed.xml is the Atom feed of daily rate changes (changes_feed)
    write("rss.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{NAME}</title>'
                      f"<link>{SITE}</link><description>{esc(TAGLINE)}</description>\n{items}</channel></rss>\n")
    tcards = "".join(
        f'<a class="tcard" href="{BASE}{t["slug"]}/"><strong>{esc(t["label"])}</strong><span>{esc(t["blurb"])}</span>'
        f'<span class="more">{sum(1 for p in pages if p["topic"] == k)} questions &rarr;</span></a>'
        for k, t in TOPICS.items() if any(p["topic"] == k for p in pages))
    home = f"""<section class="hero"><div class="wrap">
<p class="eyebrow">Independent. Sourced. Dated.</p>
<h1>Is it worth the fee?</h1>
<p class="lede">Travel cards and programs sell a big number. We work out what it is worth for the way <em>you</em> travel, and we say so when the answer is no.</p>
<p class="herocta"><a class="btn" href="{BASE}fee-calculator/">Try the annual fee calculator</a> <a class="btn" href="{BASE}rakuten-cash-back-rates-today-by-store/">Today's Rakuten rates at {TRACKED} stores</a></p>
<div class="tgrid">{tcards}</div>
</div></section>
{home_rates_html()}
<section class="how"><div class="wrap">
<h2>How every page works</h2>
<div class="feats">
<div><span class="num">1</span><h3>One question per page</h3><p>Each page answers a single, narrow question in its first two sentences.</p></div>
<div><span class="num">2</span><h3>Every number has a source</h3><p>Fees, credits and rules link to where we found them, with the date we checked.</p></div>
<div><span class="num">3</span><h3>"No" is an answer</h3><p>Every page says who should skip the card or program. Most people are not the target customer.</p></div>
</div></div></section>
<section class="all newest"><div class="wrap"><h2>Newest answers</h2>
<div class="qgrid">{"".join(qcard(p) for p in newest[:6])}</div></div></section>
<section class="all"><div class="wrap"><h2>All questions</h2>
{"".join(f'<h3 class="grouphead"><a href="{BASE}{t["slug"]}/">{esc(t["label"])}</a></h3><div class="qgrid">' + "".join(qcard(p) for p in pages if p["topic"] == k) + "</div>" for k, t in TOPICS.items() if any(p["topic"] == k for p in pages))}
</div></section>"""
    org = {"@context": "https://schema.org", "@type": "Organization", "name": NAME, "url": SITE,
           "logo": SITE + "favicon.svg", "email": EMAIL}
    web = {"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": SITE}
    write("index.html", layout(f"{NAME}: is that travel card or program worth it?", TAGLINE, home, "",
                               "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in (org, web))))

    # static pages
    rows = "".join(f'<tr><td>{esc(v["name"])}</td><td>{esc(v["we_get"])}</td></tr>' for v in LINKS.values())
    simple_page("about/", "About Worth the Fee",
                "Who runs Worth the Fee, what it covers and how it stays honest.", f"""
<p class="lede">{NAME} answers narrow questions about travel cards and travel programs: the kind where the honest answer depends on how you travel, and is sometimes "no, skip it".</p>
<h2>Who runs it</h2>
<p>{NAME} is a small independent site run by a cardholder who has paid these annual fees and wanted clearer sums than the marketing gives. It is not owned by a bank, a card issuer or a comparison company, and it does not take payment to feature or rank any product.</p>
<h2>How pages are made</h2>
<p>Pages are researched and drafted with the help of AI tools, then checked against the sources listed at the bottom of each page. Every number should trace to a named source. <a href="{BASE}how-we-check-facts/">How we check facts</a> explains the rules.</p>
<h2>How it earns</h2>
<p>Some pages end with an ordinary refer-a-friend link. <a href="{BASE}disclosure/">How we earn</a> lists every one and what we get.</p>
<h2>Get in touch</h2>
<p>Found a mistake or an out-of-date number? Write to <a href="mailto:{EMAIL}">{EMAIL}</a>. Corrections are the most useful mail we get.</p>""")
    simple_page("how-we-check-facts/", "How we check facts",
                "The rules Worth the Fee follows for sources, dates, corrections and what we will not claim.", f"""
<p class="lede">Card terms change several times a year. These are the rules every page follows.</p>
<h2>Sources</h2>
<ul><li>The provider's own page comes first: the card issuer, the program's terms, or its help center.</li>
<li>When the provider's page does not state something, we use established travel and finance publications and name them.</li>
<li>If two sources disagree, the page says so and does not pick one silently.</li>
<li>If we could not confirm something, the page says "not confirmed" or leaves it out.</li></ul>
<h2>Dates</h2>
<p>Every page shows the date its facts were last checked. A page that has not been checked recently may be out of date, so always confirm on the provider's site before you apply or sign up.</p>
<h2>What we will not do</h2>
<ul><li>Promise a welcome offer amount. Issuers set offers per applicant and change them often.</li>
<li>Tell you to apply. We lay out the sums and say who a product does not suit.</li>
<li>Hide a referral link. Every one is labeled where it appears.</li>
<li>Publish invented reviews, ratings or testimonials.</li></ul>
<h2>Corrections</h2>
<p>If you spot an error, write to <a href="mailto:{EMAIL}">{EMAIL}</a>. We fix confirmed errors and update the checked date.</p>
<h2>Not advice</h2>
<p>Pages are general information. They are not financial, tax or legal advice and do not take your circumstances into account.</p>""")
    simple_page("disclosure/", "How we earn",
                "Every referral link on Worth the Fee and what the site receives if you use it.", f"""
<p class="lede">{NAME} earns from refer-a-friend links. These are the ordinary links that companies give their own customers to share.</p>
<div class="tablewrap"><table><thead><tr><th>Link</th><th>What we get if you use it</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>What that means for you</h2>
<ul><li>You pay nothing extra. The company pays the reward.</li>
<li>You can always skip the link and go to the company's own site.</li>
<li>The offer you see through a referral link can be higher or lower than the public one. Compare both.</li>
<li>A referral link never decides what a page says. Several pages tell most readers not to sign up.</li></ul>
<h2>What we do not do</h2>
<p>We are not paid by any company to write about it, and no company reviews or approves our pages. We do not sell placement, rankings or ratings.</p>""")
    def offer_related(k):
        """Up to 4 pages about the product in the box: its own words in the slug or title, never just the first by name."""
        words = OFFER_WORDS.get(k, [re.sub(r"[^a-z0-9]+", "", LINKS[k]["name"].lower())])
        flat = lambda t: re.sub(r"[^a-z0-9]+", "", t.lower())
        by_slug = {p["slug"]: p["title"] for p in pages}
        hits = [p for p in pages if any(w in flat(p["slug"]) or w in flat(p["title"]) for w in words)]
        # pages that carry this link come first, then the ones whose slug starts with the product, comparisons last
        hits.sort(key=lambda p: (k not in p["cta"], not any(flat(p["slug"]).startswith(w) for w in words), "-vs-" in p["slug"], p["slug"]))
        out = [(s, t or by_slug.get(s)) for s, t in OFFER_FIRST.get(k, []) if t or s in by_slug]
        out += [(p["slug"], p["title"]) for p in hits if p["slug"] not in {s for s, _ in out}]
        if not out:
            return ""
        return '<p class="fine">Related reading: ' + ", ".join(f'<a href="{BASE}{s}/">{esc(t)}</a>' for s, t in out[:4]) + "</p>"
    offer_boxes = "".join(cta_html([k]) + offer_related(k) for k in LINKS)
    simple_page("offers/", "Current referral offers",
                "Every referral link on Worth the Fee in one place, with what you get and what we get.", f"""
<p class="lede">Every refer-a-friend link on this site, in one place. Each box says what the offer was when we last checked and what we receive.</p>
<p class="disclosure">These are referral links. We earn points or cash if you sign up through one. Compare with the company's public offer first; it can be higher. <a href="{BASE}disclosure/">How we earn</a>.</p>
{offer_boxes}
<h2>Before you use one</h2>
<ul><li>Offers vary by applicant and change without notice. The company's page is the final word.</li>
<li>Read the page for that card or program first. Several tell most readers to skip it.</li>
<li>Do not apply for a card to earn a bonus you would have to overspend to reach.</li></ul>""")
    calc_js = json.dumps({k: {"card": v["card"], "fee": v["fee"], "cta": v.get("cta", k),
                              "button": LINKS[v.get("cta", k)]["button"], "more": BASE + v["more"] + "/", "extras": v["extras"],
                              "credits": v["credits"]} for k, v in CALC.items()})
    simple_page("fee-calculator/", "Annual fee calculator: is the card worth it for you?",
                "Tick the credits you would really use on the Amex Platinum, Sapphire Reserve or Sapphire Preferred and see what the fee costs you.", f"""
<p class="lede">Pick a card, then score each credit by how much of it you would spend anyway. The calculator shows what the annual fee really costs you.</p>
<p class="disclosure">This page contains referral links. We earn points or cash if you sign up through one. <a href="{BASE}disclosure/">How we earn</a>. Amounts were checked on {date.today().strftime("%B %-d, %Y")}; issuers change them.</p>
<div class="calc" id="calc">
<div class="calctabs" role="tablist">{"".join(f'<button type="button" data-card="{k}">{esc(v["card"])}</button>' for k, v in CALC.items())}</div>
<div id="calcrows"></div>
<div class="calcout" aria-live="polite"><p class="eyebrow">Your number</p><p id="calcsum"></p><p id="calcverdict"></p>
<p id="calccta"></p><p class="fine" id="calcmore"></p></div>
</div>
<noscript><p>The calculator needs JavaScript. The same sums are on <a href="{BASE}amex-platinum-credits-real-value/">the Amex Platinum credits page</a> and <a href="{BASE}chase-sapphire-reserve-credits-real-value/">the Sapphire Reserve credits page</a>.</p></noscript>
<h2>How to score a credit</h2>
<ul><li><strong>All of it:</strong> you already pay for this, in the pieces the credit comes in.</li>
<li><strong>Half:</strong> you would use it sometimes, or would pay less for it yourself.</li>
<li><strong>None:</strong> you would not buy this without the credit.</li></ul>
<h2>What it leaves out</h2>
<p>Lounges and hotel status (on the cards that have them), travel insurance, points earned and any welcome offer are not counted, because their value depends on how you travel. If the result is below zero, the gap is what you would pay each year for those. This page is information, not financial advice.</p>
<script>
(function(){{
var D={calc_js},cur=null,state={{}};
var rows=document.getElementById('calcrows');
function money(n){{return (n<0?'-':'')+'$'+Math.abs(Math.round(n)).toLocaleString('en-US');}}
function draw(k){{cur=k;state={{}};var c=D[k],h='';
 c.credits.forEach(function(r,i){{state[i]=0;
  h+='<div class="calcrow"><div><strong>'+r[0]+'</strong><span>Up to $'+r[1]+' a year. '+r[2]+'</span></div><div class="seg" data-i="'+i+'">'+
   '<button type="button" data-v="0" class="on">None</button><button type="button" data-v="0.5">Half</button><button type="button" data-v="1">All</button></div></div>';}});
 rows.innerHTML=h;
 document.querySelectorAll('.calctabs button').forEach(function(b){{b.classList.toggle('on',b.getAttribute('data-card')===k);}});
 sum();}}
function sum(){{var c=D[cur],tot=0;c.credits.forEach(function(r,i){{tot+=r[1]*state[i];}});
 var net=tot-c.fee;
 document.getElementById('calcsum').innerHTML='Credits you would use: <strong>'+money(tot)+'</strong> a year. Annual fee: <strong>'+money(c.fee)+'</strong>. Net: <strong>'+money(net)+'</strong>.';
 document.getElementById('calcverdict').textContent=net>=0?
  'On your numbers the credits alone cover the fee. Check each one again against what you really spent last year before you rely on it.':
  'On your numbers the '+c.card+' costs you '+money(-net)+' a year after credits. It is worth it only if '+c.extras+' are worth that much to you.';
 document.getElementById('calccta').innerHTML='<a class="btn" rel="sponsored nofollow" data-go="'+c.cta+'" data-pos="calculator" href="{BASE}go/'+c.cta+'/">'+c.button+'</a>';
 document.getElementById('calcmore').innerHTML='Referral link: we earn if you are approved. <a href="'+c.more+'">How these credits work and who should skip the card</a>.';}}
rows.addEventListener('click',function(e){{var b=e.target.closest('button[data-v]');if(!b)return;var s=b.parentNode;
 state[s.getAttribute('data-i')]=parseFloat(b.getAttribute('data-v'));
 s.querySelectorAll('button').forEach(function(x){{x.classList.toggle('on',x===b);}});sum();
 try{{if(window.gtag&&!window._cu){{window._cu=1;gtag('event','calculator_use',{{card:cur}});}}}}catch(err){{}}}});
document.querySelector('.calctabs').addEventListener('click',function(e){{var b=e.target.closest('button[data-card]');if(b){{draw(b.getAttribute('data-card'));history.replaceState(null,'','#'+b.getAttribute('data-card'));}}}});
var h=location.hash.replace('#','');draw(D[h]?h:'amex');
}})();
</script>""")
    analytics_note = ("This site uses Google Analytics to count visits and button clicks. Google sets cookies and processes "
                      "data under its own privacy policy. You can turn it off on the Cookies page, or block it with a browser setting or extension, and the site "
                      "works the same." if ANALYTICS else "This site does not currently use an analytics service.")
    simple_page("privacy/", "Privacy",
                "What Worth the Fee collects about visitors and what it does not.", f"""
<p class="lede">Short version: we do not ask for your name, we do not run ads, and we do not sell data.</p>
<h2>What this site collects</h2>
<ul><li><strong>Visit statistics.</strong> We count page views and clicks on referral buttons so we know which pages are useful. If an analytics service is in use, it is named below.</li>
<li><strong>Email you send us.</strong> If you write to {EMAIL}, we keep your message so we can reply.</li></ul>
<p>We have no accounts, no comment forms and no newsletter.</p>
<h2>Analytics</h2>
<p>{analytics_note}</p>
<h2>When you click a referral link</h2>
<p>You leave this site and go to the company's own website. That company's privacy policy applies from then on. The company can tell that you arrived through our link; we are not told who you are, only (in some programs) that a referral succeeded.</p>
<h2>Other services</h2>
<p>The site is hosted on GitHub Pages and loads its typeface from Google Fonts. Both receive your IP address as part of delivering the page.</p>
<h2>Contact</h2>
<p>Questions about privacy: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>""")
    simple_page("cookies/", "Cookies",
                "Which cookies Worth the Fee sets, which the sites we link to set, and how to turn them off.", f"""
<p class="lede">Short version: this site sets analytics cookies only, you can turn them off here, and the site works the same without them.</p>
<h2>Cookies this site sets</h2>
<ul><li><strong>Google Analytics</strong> (names starting <code>_ga</code>, kept up to two years). They let us count visits and clicks on referral buttons. They do not tell us who you are.</li>
<li><strong>Your choice.</strong> Your answer to the cookie notice is kept in your browser's local storage, not in a cookie, so we do not ask again.</li></ul>
<p>We set no advertising cookies and run no ads.</p>
<h2>Turn analytics off</h2>
<p><button type="button" id="gaoff">Turn analytics off on this device</button> <span id="gastate"></span></p>
<p>If your browser sends the Global Privacy Control signal, analytics is already off and no notice is shown. A browser setting or extension that blocks Google Analytics works too.</p>
<h2>Cookies set by sites we link to</h2>
<p>When you click a referral link, you leave this site. The company you arrive at (for example Rakuten, TopCashback, Chase or American Express) sets its own cookies, including one that records that you came through our referral link so the referral can be credited. Those cookies are covered by that company's own cookie and privacy policies, and you can refuse them there.</p>
<h2>Contact</h2>
<p>Questions: <a href="mailto:{EMAIL}">{EMAIL}</a>. See also <a href="{BASE}privacy/">Privacy</a>.</p>
<script>(function(){{var b=document.getElementById('gaoff'),t=document.getElementById('gastate');function st(){{var o=false;try{{o=!!localStorage.getItem('wtf_noga');}}catch(e){{}}if(o||navigator.globalPrivacyControl){{t.textContent='Analytics is off on this device.';b.disabled=true;}}}}
b.addEventListener('click',function(){{try{{localStorage.setItem('wtf_noga','1');localStorage.setItem('wtf_cookie_seen','1');}}catch(e){{}}window['ga-disable-G-RQB06CSYNM']=true;st();}});st();}})();</script>""")
    scoreboard(pages)
    simple_page("contact/", "Contact",
                "How to reach Worth the Fee about a correction or a question.", f"""
<p class="lede">Write to <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
<p>We read everything, and corrections come first. If a fee, credit or rule on a page is out of date, tell us which page and where you saw the new number.</p>
<p>We cannot give personal financial advice or tell you whether you will be approved for a card.</p>""")

    # redirects
    for k, v in LINKS.items():
        url = esc(v["url"])
        page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="robots" content="noindex,nofollow"><title>Opening {esc(v["name"])}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="{BASE}style.css">
{ANALYTICS}
<script>try{{if(window.gtag)gtag('event','referral_redirect',{{link:'{k}',transport_type:'beacon'}});}}catch(e){{}}</script>
<meta http-equiv="refresh" content="1;url={url}"></head>
<body><main><div class="wrap narrow"><p style="margin-top:80px">Opening {esc(v["name"])}. If nothing happens, <a rel="sponsored nofollow" href="{url}">continue here</a>.</p></div></main></body></html>"""
        write(f"go/{k}/index.html", page)

    write("404.html", layout(f"Page not found | {NAME}", "Page not found.",
                             f'<div class="wrap narrow"><article class="prose"><h1>Page not found</h1><p><a href="{BASE}">See all questions</a>.</p></article></div>',
                             "404.html", noindex=True))

    has_hist = rate_history_page()
    hilo = hilo_page()
    after = after_page()
    card = card_offer_page()
    sale = sale_today_page()
    cats = category_pages()
    changes = changes_page()
    changes_feed()
    stores = sorted((g["store"].lower(), sl, r) for sl, g in GENERATED.items() if (r := store_page(sl)))
    statics = ([SALE_PATH] if sale else []) + ([CHANGES_PATH] if changes else []) + [c[2] for c in cats] + (["rakuten-rate-history/"] if has_hist else []) + ([HILO_PATH] if hilo else []) + ([AFTER_PATH] if after else []) + ([CARD_PATH] if card else []) + ["", "offers/", "fee-calculator/", "about/", "how-we-check-facts/", "disclosure/", "privacy/", "cookies/", "contact/"] + [t["slug"] + "/" for k, t in TOPICS.items() if k in LIVE_TOPICS]
    urls = [(u, today) for u in statics] + [(p["slug"] + "/", page_lastmod(p, today)) for p in pages]
    urls += [(sl + "/", r[2]) for _, sl, r in stores]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"<url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n"
    write("sitemap.xml", sm)
    ai_bots = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-SearchBot', 'Claude-User', 'PerplexityBot', 'Perplexity-User', 'Google-Extended', 'Applebot-Extended', 'bingbot', 'CCBot']
    robots = "User-agent: *\nAllow: /\nDisallow: /go/\n\n" + "".join(
        f"User-agent: {b}\nAllow: /\nDisallow: /go/\n\n" for b in ai_bots) + f"Sitemap: {SITE}sitemap.xml\n"
    write("robots.txt", robots)
    llms = (f"# {NAME}\n\n> {TAGLINE} Each page answers one question in its first two sentences, cites its sources and "
            f"gives the date it was checked. Some pages end with a disclosed referral link.\n\n")
    for k, t in TOPICS.items():
        if k not in LIVE_TOPICS:
            continue
        llms += f"## {t['label']}\n\n" + "".join(
            f'- [{p["title"]}]({SITE}{p["slug"]}/): {page_summary(p)}\n' for p in pages if p["topic"] == k) + "\n"
    llms += f"## Data\n\n- [Rakuten cash back rate history by store, read daily]({SITE}rakuten-rate-history/) (CSV: {SITE}data/rakuten-rates.csv; GitHub: https://github.com/DPWonder/rakuten-cash-back-rates)\n\n"
    if hilo:
        llms += f"- [{hilo[0]}]({SITE}{HILO_PATH}): {hilo[1]} Rebuilt every day from the same readings.\n\n"
    if changes:
        llms += f"- [{changes[0]}]({SITE}{CHANGES_PATH}): {changes[1]} Rebuilt every day from the same readings. Atom feed of the daily counts: {SITE}feed.xml\n\n"
    if after:
        llms += f"- [{after[0]}]({SITE}{AFTER_PATH}): {after[1]} Rebuilt every day from the same readings.\n\n"
    for c in cats:
        llms += f"- [{c[0]}]({SITE}{c[2]}): {c[1]} Rebuilt every day from the same readings.\n"
    if cats:
        llms += "\n"
    if card:
        llms += f"- [{card[0]}]({SITE}{CARD_PATH}): {card[1]} Rebuilt every day from a new reading.\n\n"
    if sale:
        llms += f"- [{sale[0]}]({SITE}{SALE_PATH}): {sale[1]} Rebuilt every day from a new reading.\n\n"
    if stores:
        llms += ("## Rakuten rate today, by store\n\nBuilt every day from the same readings, one store a page.\n\n"
                 + "".join(f"- [{r[0]}]({SITE}{sl}/): {r[1]}\n" for _, sl, r in stores) + "\n")
    llms += f"## About\n\n- [Current referral offers]({SITE}offers/)\n- [Annual fee calculator]({SITE}fee-calculator/)\n- [How we check facts]({SITE}how-we-check-facts/)\n- [How we earn]({SITE}disclosure/)\n"
    llms += f"\nFull text of every page in one file: {SITE}llms-full.txt. Each page also has a Markdown copy at its URL plus index.md.\n"
    write("llms.txt", llms)
    write("llms-full.txt", f"# {NAME}: full text\n\n> {TAGLINE}\n\n" + "\n---\n\n".join([page_md(p) for p in pages] + [r[3] for _, _, r in stores]))
    (ROOT / "urls.txt").write_text("\n".join(SITE + u for u, _ in urls) + "\n")
    stale = store_freshness_problems(pages)
    if stale:
        raise SystemExit("store pages disagree with the newest reading:\n - " + "\n - ".join(stale))
    print(f"built {len(pages)} pages and {len(stores)} store pages from the readings -> {OUT}")


if __name__ == "__main__":
    build()
