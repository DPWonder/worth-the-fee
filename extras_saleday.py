"""The last day of a cash back sale that Rakuten's own promotions page names (owner 2026-12-26: the after-Christmas sale stood on none of the pages people land on).
place() puts one dated line on the home page, on today's rates by store and on every store page whose rate that morning is at the sale's percentage or more. It needs a row of
research/rakuten-events.csv read this morning whose end is this same day and whose headline names a percentage, so it comes and goes by itself. Undo: ON = False."""
import csv
import html
import re
from datetime import date
from pathlib import Path

import extras_tools as x

ROOT = Path(__file__).parent
ON = True
SALE = "is-rakuten-having-a-sale-today"
AFTER = {"2026-12-26": "rakuten-christmas-cash-back-2026"}   # a page of its own for the day, where there is one


def sale(b):
    """(percent, day in words, page) when this morning's reading names today as the last day, else None."""
    rows = [r for r in csv.DictReader((ROOT / "research" / "rakuten-events.csv").open()) if r.get("headline")]
    if not ON or not rows or rows[-1]["date"] != b.RATE_DAY or rows[-1]["ends"] != b.RATE_DAY:
        return None
    m = re.search(r"(\d+)% Cash Back", rows[-1]["headline"])
    slug = AFTER.get(b.RATE_DAY, SALE)
    return (int(m[1]), date.fromisoformat(b.RATE_DAY).strftime("%B %-d, %Y"), slug if (b.OUT / slug / "index.html").exists() else SALE) if m else None


def at_sale(b, pct):
    return {s: h[b.RATE_DAY] for s, h in b.RATE_HIST.items() if b.RATE_DAY in h and _pct(h[b.RATE_DAY]) >= pct}


def _row(day):
    rows = [r for r in csv.DictReader((ROOT / "research" / "rakuten-events.csv").open()) if r.get("headline") and r["date"] == day]
    return rows[-1] if rows else None


def _pct(v):
    return float((re.search(r"([\d.]+)%", v or "") or [0, 0])[1])


def on(b, day, pct=10):
    return {s: h[day] for s, h in b.RATE_HIST.items() if _pct(h.get(day)) >= pct}


def _words(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def tokens(text, where=""):
    """{{saleday:<day>:said}} Rakuten's own words of that morning; {{saleday:<day>:stores}} every store at 10% or more then, by rate, with its page; both dated, so they stay true."""
    if "{{saleday:" not in text:
        return text
    b = x._b()

    def one(m):
        day, what = m.group(1), m.group(2)
        row, got = _row(day), on(b, day)
        if not row or not got:
            raise SystemExit(f"{where}: no sale reading for {day}")
        if what == "n":
            return str(len(got))
        if what == "said":
            return (f"Rakuten's own promotions page, read {_words(day)}, says \"{row['headline']}\"" + (" and gives that day as the last" if row["ends"] == day else "") +
                    f"; [all {len(got)} stores that showed 10% or more that morning](#all-stores-of-the-day) are listed below")
        name = lambda s: f"[{s}](/{b.page_slug(s)}/)" if b.page_slug(s) and b._has_content(b.page_slug(s)) else s
        groups = {}
        for s, v in got.items():
            groups.setdefault((-_pct(v), v.lower().startswith("up to")), []).append(s)
        exact = [s for (p, up), l in groups.items() if p == -10 and not up for s in l]
        upto = [s for (p, up), l in groups.items() if p == -10 and up for s in l]
        more = sorted((s for s, v in got.items() if _pct(v) > 10), key=lambda s: (-_pct(got[s]), s.lower()))
        out = [f"- **10% ({len(exact)} stores):** " + ", ".join(map(name, sorted(exact, key=str.lower)))]
        if upto:
            out.append(f"- **Up to 10%, so some items earn less ({len(upto)}):** " + ", ".join(map(name, sorted(upto, key=str.lower))))
        if more:
            out.append(f"- **More than 10% ({len(more)}):** " + ", ".join(f"{name(s)} ({got[s][0].lower() + got[s][1:]})" for s in more))
        now = ""
        if b.RATE_DAY > day:
            left = [s for s in got if _pct(b.RATE_HIST[s].get(b.RATE_DAY)) >= 10]
            now = f"**On {_words(b.RATE_DAY)}, {len(left)} of these {len(got)} still showed 10% or more" + (": " + ", ".join(map(name, sorted(left, key=str.lower))) if left else "") + ".**\n\n"
        return now + "\n".join(out)
    return re.sub(r"\{\{saleday:(\d{4}-\d\d-\d\d):(n|said|stores)\}\}", one, text)


def after(b):
    """The first two mornings after a sale that ended: how many of its stores still pay, on the home page and on today's rates by store."""
    for day, slug in AFTER.items():
        row, gone = _row(day), (date.fromisoformat(b.RATE_DAY) - date.fromisoformat(day)).days
        if row and gone in (1, 2) and (b.OUT / slug / "index.html").exists():
            got = on(b, day)
            left = sum(_pct(b.RATE_HIST[s].get(b.RATE_DAY)) >= 10 for s in got)
            line = (f'<p class="saleday"><strong>Rakuten&#x27;s 10% cash back sale gave {_words(day)} as its last day.</strong> On {_words(b.RATE_DAY)}, {left} of the {len(got)} stores '
                    f'at 10% or more that day still showed it: <a href="{b.BASE}{slug}/#all-stores-of-the-day" style="color:inherit">which ones</a>.</p>')
            done = 0
            for f, pat in ((b.OUT / "index.html", r'<p class="lede"[^>]*>.*?</p>'), (b.OUT / "rakuten-cash-back-rates-today-by-store" / "index.html", r'<div class="answer">.*?</div>')):
                page = f.read_text()
                if "saleday" not in page and (m := re.search(pat, page, re.S)):
                    f.write_text(page[:m.end()] + line + page[m.end():])
                    done += 1
            return f"the day after, on {done} pages: {left} of {len(got)} stores left"
    return "no sale ends today"


def place():
    b = x._b()
    for slug in AFTER.values():   # the address the lines lead to
        f = b.OUT / slug / "index.html"
        if f.exists():
            f.write_text(re.sub(r"<h2>(All \d+ stores that showed)", r'<h2 id="all-stores-of-the-day">\1', f.read_text(), count=1))
    v = sale(b)
    if not v:
        return after(b) if ON else "off"
    pct, day, slug = v
    stores, done = at_sale(b, pct), 0
    link = f'<a href="{b.BASE}{slug}/' + ("#all-stores-of-the-day" if b.RATE_DAY in AFTER and slug == AFTER[b.RATE_DAY] else "") + '">'
    head = f"<strong>{day} is the last day of Rakuten&#x27;s {pct}% cash back sale</strong>, says its promotions page."
    count = f"{len(stores)} of the {sum(b.RATE_DAY in h for h in b.RATE_HIST.values())} stores we read showed {pct}% or more that morning"
    f = b.OUT / "index.html"
    page = f.read_text()
    if "saleday" not in page and (m := re.search(r'<p class="lede"[^>]*>.*?</p>', page, re.S)):
        f.write_text(page[:m.end()] + f'<p class="saleday">{head} {count}: {link}which stores</a>.</p>' + page[m.end():])
        done += 1
    f = b.OUT / "rakuten-cash-back-rates-today-by-store" / "index.html"
    page = re.sub(r'<p>Reported for [A-Z][a-z]+ \d+, \d{4}: (?:(?!</p>).)*</p>', "", f.read_text(), count=1, flags=re.S)   # the reported list says less than Rakuten's own page
    if "saleday" not in page and (m := re.search(r'<div class="answer">.*?</div>', page, re.S)):
        f.write_text(page[:m.end()] + f'<p class="saleday">{head} {count}: {link}the sale, store by store</a>.</p>' + page[m.end():])
        done += 1
    for s, rate in sorted(stores.items()):
        p = b.page_slug(s)
        f = b.OUT / p / "index.html" if p else None
        if not f or not f.exists():
            continue
        page = f.read_text()
        m = re.search(r'<div class="answer">.*?</div>', page, re.S)
        if not m or "saleday" in page:
            continue
        up = rate[0].lower() + rate[1:]
        line = (f'<strong class="saleday">{day} is the last day of Rakuten&#x27;s {pct}% cash back sale</strong>, says its promotions page; {html.escape(s)} showed {up} that morning '
                f'({link}all stores</a>).')
        # inside the join box, right above the button: as a paragraph of its own it pushed the button 200 pixels down on a phone (seen 2026-12-26, 8:50 AM)
        box = '<p class="minicta quickjoin"><span><strong>New here?</strong>'
        if box in page:
            page = page.replace(box, f'<p class="minicta quickjoin"><span>{line} <strong>New here? Join first, then open the store from Rakuten.</strong>', 1)
        else:
            page = page[:m.end()] + f'<p>{line}</p>' + page[m.end():]
        f.write_text(page)
        done += 1
    return f"line on {done} pages, {len(stores)} stores at {pct}% or more"


BUTTON_UP, LONG = True, 60   # words in the second paragraph of the short answer


def button_up():
    """Store pages whose short answer goes on for 60 words or more after today's rate: the join box moves up between its first and its second paragraph. No word changes
    (owner 2026-12-26: at Macy's the button stood two phone screens down, below seven dated sentences). Undo: BUTTON_UP = False."""
    b, done = x._b(), []
    for f in sorted(b.OUT.glob("rakuten-*-how-it-works/index.html")) if BUTTON_UP else ():
        page = f.read_text()
        m = re.search(r'(<div class="answer"><p class="eyebrow">[^<]*</p><p>(?:(?!</p>).)*</p>)((?:<p>(?:(?!</p>).)*</p>)+)</div>(<p class="minicta quickjoin">(?:(?!</p>).)*</p>)', page, re.S)
        if m and len(re.sub(r"<[^>]+>", " ", m[2]).split()) >= LONG:
            f.write_text(page[:m.start()] + m[1] + "</div>" + m[3] + '<div class="answer">' + m[2].replace("<p>", '<p style="font-size:1rem;line-height:1.6">') + "</div>" + page[m.end():])
            done.append(f.parent.name)
    # today's rates by store: the join box straight under the first paragraph, above the sale line and the look-up (owner 2026-12-26: about 60 landings in three weeks, the button 1,583 pixels down)
    f = b.OUT / "rakuten-cash-back-rates-today-by-store" / "index.html"
    if BUTTON_UP and f.exists():
        page = f.read_text()
        box = re.search(r'<p class="minicta"><span>(?:(?!</p>).)*?data-pos="top"(?:(?!</p>).)*</p>', page, re.S)
        ans = re.search(r'<div class="answer"><p class="eyebrow">[^<]*</p><p>(?:(?!</p>).)*</p>', page, re.S)
        if box and ans and ans.end() < box.start():
            page = page[:box.start()] + page[box.end():]
            rest = page[ans.end():]
            page = page[:ans.end()] + "</div>" + box[0] + ('<div class="answer">' + rest if rest.startswith("<p") else rest.removeprefix("</div>"))
            f.write_text(page.replace("the dated terms are in the box below", "the dated terms are in the join box above"))
            done.append("rates")
    # Rakuten's rate history: the look-up straight under the first answer, above both join boxes (owner 2026-12-27: 59 landings December 5 to 25, 2 look-ups in a week, the button as high as on
    # the join pages and still no presses: people come for one store, and the box that answers it, with a join button for that store, stood third)
    f = b.OUT / "rakuten-rate-history" / "index.html"
    if BUTTON_UP and f.exists():
        page = f.read_text()
        look = re.search(r'<div id="rh-look" hidden.*?</p></div>', page, re.S)
        ans = re.search(r'<div class="answer">.*?</div>', page, re.S)
        if look and ans and ans.end() < look.start():
            page = page[:look.start()] + page[look.end():]
            page = page[:ans.end()] + look[0] + page[ans.end():]
            f.write_text(page.replace("the dated terms are in the box above", "the dated terms are in the box below"))
            done.append("history")
    return f"join box moved up on {len(done)} pages"
