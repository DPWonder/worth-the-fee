"""One page per store answering "which cash back site pays the most at <store> today?", from the same morning's readings of
Rakuten (research/rakuten-rates.csv), BeFrugal (research/befrugal-rates.csv) and Capital One Shopping
(research/capital-one-shopping-rates.csv), plus one hub page listing every store: /which-cash-back-site-pays-most-today/.

build.py calls:
  write_pages()        after extras_cos.write_pages(); returns the paths built, for the sitemap
  llms_line(SITE)      one line for llms.txt
  store_line(path)     one sentence (HTML) for a Rakuten store page whose store has a comparison page, else ''

A store gets a page once it has been read on all three sites on the same day; it keeps its page after that (the list is
research/compare-stores.json), and the page always shows the newest day all three were read, with that day in the title
area. Only percentages are ranked: "None" counts as zero and a dollar amount is listed, never ranked. Every figure is a
reading; nothing is estimated. Each site's new-member offer is the dated "offer" line of links.json, shown in its own box."""
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
FILES = {"rakuten": "rakuten-rates.csv", "befrugal": "befrugal-rates.csv", "capitaloneshopping": "capital-one-shopping-rates.csv"}
NAMES = {"rakuten": "Rakuten", "befrugal": "BeFrugal", "capitaloneshopping": "Capital One Shopping"}
NOTHING = {"rakuten": "no cash back", "befrugal": "no cash back", "capitaloneshopping": "no rewards"}
KEEP = ROOT / "research" / "compare-stores.json"
HUB = "which-cash-back-site-pays-most-today/"
PUBLISHED = "2026-12-03"
DATED_TITLE = {"Macy's"}
PATHS, _BUILT = [], []
_CACHE = {}


def _b():
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_INDEX") and hasattr(m, "layout"):
        return m
    import build
    return build


def _by_day(name):
    out = {}
    try:
        for r in csv.DictReader(open(ROOT / "research" / name)):
            out.setdefault(r["date"], {})[r["store"]] = r["rate"]
    except Exception:
        return {}
    return out


def usual(b, store, k, day, window=30):
    """How today's reading at one site compares with that site's own readings for the store over the window before
    `day`: (label, usual) where usual is the median percentage ('' when fewer than 5 earlier readings or no percentage)."""
    key = ("h", k)
    if key not in _CACHE:
        _CACHE[key] = _by_day(FILES[k])
    hist = _CACHE[key]
    d0 = date.fromisoformat(day)
    past = [b._pct(hist[d][store]) for d in sorted(hist) if store in hist[d] and d < day
            and (d0 - date.fromisoformat(d)).days <= window]
    past = [x for x in past if x is not None]
    now = b._pct(readings()[store][1][k])
    if now is None or len(past) < 5:
        return "", ""
    srt = sorted(past)
    med = srt[len(srt) // 2] if len(srt) % 2 else (srt[len(srt) // 2 - 1] + srt[len(srt) // 2]) / 2
    usual_s = (f"{med:g}%" if med else "none")
    if now > max(past):
        return f"Highest in {len(past)} readings", usual_s
    if now > med:
        return "Above its usual", usual_s
    if now < med:
        return "Below its usual", usual_s
    return "Its usual rate", usual_s


def slug(store):
    t = store.lower().replace(" & ", " and ").replace("&", "").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def path_for(store):
    return f"which-cash-back-site-pays-most-at-{slug(store)}/"


def readings():
    """{store: (day, {key: rate})} for the newest day each store was read on all three sites."""
    if "r" in _CACHE:
        return _CACHE["r"]
    data = {k: _by_day(f) for k, f in FILES.items()}
    out = {}
    for day in sorted(set(data["rakuten"]) & set(data["befrugal"]) & set(data["capitaloneshopping"])):
        for store in set(data["rakuten"][day]) & set(data["befrugal"][day]) & set(data["capitaloneshopping"][day]):
            out[store] = (day, {k: re.sub(r"(\d)\.0(%)", r"\1\2", data[k][day][store]) for k in FILES})
    _CACHE["r"] = out
    return out


def stores():
    """The stores that have a page: every one kept before, plus any read on all three sites, alphabetical."""
    if "s" in _CACHE:
        return _CACHE["s"]
    try:
        kept = [x for x in json.loads(KEEP.read_text()) if isinstance(x, str)]
    except Exception:
        kept = []
    r = readings()
    allx = sorted(set(kept) | set(r), key=str.lower)
    allx = [s for s in allx if s in r]
    if allx != kept:
        KEEP.write_text(json.dumps(allx, indent=1) + "\n")
    _CACHE["s"] = allx
    return allx


def rank(b, rates):
    """(winners, ranked) where ranked is [(key, number)] highest first for the percentage readings; winners are the keys
    with the top number when it is above zero (one, or several when equal); [] when nothing pays a percentage."""
    nums = [(k, b._pct(v)) for k, v in rates.items()]
    ranked = sorted(((k, n) for k, n in nums if n is not None), key=lambda t: (-t[1], NAMES[t[0]]))
    if not ranked or ranked[0][1] <= 0:
        return [], ranked
    return [k for k, n in ranked if n == ranked[0][1]], ranked


def _say(k, rate):
    return NOTHING[k] if rate == "None" else rate[0].lower() + rate[1:]


def _cell(k, rate):
    return NOTHING[k][0].upper() + NOTHING[k][1:] if rate == "None" else rate


def _list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def answer(b, store, day, rates):
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    win, ranked = rank(b, rates)
    each = _list(f"{NAMES[k]} {_say(k, rates[k])}" for k in FILES)
    dollars = [k for k in FILES if b._pct(rates[k]) is None]
    if not win:
        s = f"On {long}, none of the three sites showed a percentage rate above zero at {store}: {each}."
    elif len(win) == 1:
        rest = [t for t in ranked if t[0] != win[0]]
        gap = f", {rates[win[0]].replace('Up to ', 'up to ')} against {_list(f'{_say(k, rates[k])} on {NAMES[k]}' for k, _ in rest)}" if rest else ""
        s = f"On {long}, {NAMES[win[0]]} showed the highest headline rate at {store}{gap}."
    else:
        s = f"On {long}, {_list(NAMES[k] for k in win)} showed the same highest headline rate at {store}: {rates[win[0]]}. All three: {each}."
    if dollars:
        s += f" {_list(NAMES[k] for k in dollars)} showed a dollar amount ({_list(rates[k] for k in dollars)}), which is listed and not ranked."
    return s, long, win


def _faq(b, store, day, rates, s, win):
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    a2 = (f"Rakuten pays cash back by check or PayPal, or as Amex or Bilt points. BeFrugal pays cash back on request; its "
          f"payout page lists the methods. Capital One Shopping pays Shopping Rewards, which have no cash value and are redeemed for "
          f"e-gift cards. Only the site you start from can track an order, so one purchase earns on one site.")
    a3 = (f"Each site states its own exclusions on its {store} page, and a rate can change within a day. These are the headline "
          f"rates read once on {long}; the rate a site shows when you activate is the one that counts.")
    qa = [(f"Which cash back site pays the most at {store} today?", s),
          ("Do the three sites pay in the same form?", a2),
          (f"Is the {store} rate the same on every item?", a3)]
    if store in DATED_TITLE:
        # AI desk 2026-12-07 23:40: Claude and ChatGPT answered this question with TopCashback and RetailMeNot, which this
        # site does not read (both refused an automated read on Dec 7); say so plainly rather than leave the gap.
        qa.append((f"What about TopCashback or RetailMeNot at {store}?",
                   f"This site does not read TopCashback or RetailMeNot, so they are not ranked here; their {store} pages refused an "
                   f"automated read on December 7, 2026. If you use one of them, open its {store} page next to these three before "
                   f"you buy and start from the highest. The three rates above were read on {long}."))
    return qa


def _week(b, store, day):
    """The last 7 mornings' readings for one store on all three sites, newest first (dated-title pages only)."""
    e = b.esc
    data = {k: _by_day(f) for k, f in FILES.items()}
    days = sorted(d for d in set(data["rakuten"]) & set(data["befrugal"]) & set(data["capitaloneshopping"])
                  if d <= day and all(store in data[k][d] for k in FILES))[-7:][::-1]
    if len(days) < 3:
        return ""
    def c(k, d):
        return _cell(k, re.sub(r"(\d)\.0(%)", r"\1\2", data[k][d][store]))
    rows = "".join(f"<tr><td>{date.fromisoformat(d).strftime('%b %-d')}</td>" + "".join(f"<td>{e(c(k, d))}</td>" for k in FILES)
                   + "</tr>" for d in days)
    first = date.fromisoformat(days[-1]).strftime("%B %-d")
    return (f'<h2>{e(store)} on the three sites, the last {len(days)} mornings</h2>'
            f'<p>Rates move during sales: Rakuten\'s {e(store)} rate was '
            f'{e(c("rakuten", days[-1]))} on {first} and {e(c("rakuten", days[0]))} on {date.fromisoformat(days[0]).strftime("%B %-d")}.</p>'
            f'<div class="tablewrap"><table><thead><tr><th>Morning</th>' + "".join(f"<th>{e(NAMES[k])}</th>" for k in FILES)
            + f'</tr></thead><tbody>{rows}</tbody></table></div>')


def _buttons(b, keys):
    return " ".join(f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="top" href="{b.BASE}go/{k}/">'
                    f'{b.esc(b.LINKS[k]["button"])}</a>' for k in keys)


def _table(b, store, day, rates, win):
    e = b.esc
    nice = date.fromisoformat(day).strftime("%b %-d")
    def vs(k):
        lab, us = usual(b, store, k, day)
        return f"{lab} (usual {us})" if lab else "Too few readings yet"
    rows = "".join(f"<tr><td>{e(NAMES[k])}</td><td>{e(_cell(k, rates[k]))}</td><td>{'Highest' if k in win else ''}</td>"
                   f"<td>{e(vs(k))}</td></tr>" for k in FILES)
    return (f'<div class="tablewrap"><table><thead><tr><th>Site</th><th>{e(store)}, {nice}</th><th></th>'
            f'<th>Against its own last 30 days</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="note">"Usual" is the middle of that site\'s own readings for {e(store)} over the 30 days before, as read by this site each morning.</p>')


def _page(b, store):
    e = b.esc
    day, rates = readings()[store]
    s, long, win = answer(b, store, day, rates)
    keys = [k for k in (win + [k for k in FILES if k not in win]) if k in b.LINKS]
    path = path_for(store)
    q = f"Which cash back site pays most at {store} today?"
    qa = _faq(b, store, day, rates, s, win)
    desc = (s if len(s) <= 155 else s[:152].rsplit(" ", 1)[0] + "...")
    rk = b.page_slug(store)
    more = []
    if rk:
        more.append(f'<li><a href="{b.BASE}{rk}/">{e(store)} on Rakuten: rate history and terms</a></li>')
    try:
        import extras_befrugal
        bp = extras_befrugal.store_path(store)
        if bp in extras_befrugal.STORE_PATHS:
            more.append(f'<li><a href="{b.BASE}{bp}">{e(store)} on BeFrugal today</a></li>')
    except Exception:
        pass
    more += [f'<li><a href="{b.BASE}{HUB}">Which site pays most at every store read today</a></li>',
             f'<li><a href="{b.BASE}rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li>',
             f'<li><a href="{b.BASE}offers/">Every current sign-up bonus</a></li>']
    body = f"""
<p class="disclosure">This page contains referral links. We earn points, cash or rewards if you sign up through one. <a href="{b.BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p>{e(s)}</p></div>
<p class="minicta"><span>Join the site you want to use before you shop; each box below gives its new-member offer as read.</span> {_buttons(b, keys)}</p>
<h2>{e(store)} on three cash back sites, {e(long)}</h2>
{_table(b, store, day, rates, win)}
<p>Where a rate begins with "up to", that is the site's own wording: the top of a range, not the rate on every item. "No cash back" and "no rewards" mean the site's page for {e(store)} showed no offer that day. A dollar amount is a fixed reward per order and is not ranked against a percentage.</p>
{_week(b, store, day) if store in DATED_TITLE else ""}<p>This page is information, not financial advice. It lists the headline rate read once that day from the public {e(store)} page on rakuten.com, befrugal.com and capitaloneshopping.com.</p>
<h2>Related pages</h2>
<ul>{"".join(more)}</ul>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(x)}</strong><br>{e(a)}</p>" for x, a in qa)}
<h2>Sources</h2>
<ul><li><a href="{b.BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li><li><a href="{b.BASE}data/befrugal-rates.csv">Our readings: befrugal-rates.csv</a></li><li><a href="{b.BASE}data/capital-one-shopping-rates.csv">Our readings: capital-one-shopping-rates.csv</a></li><li><a href="{b.BASE}how-we-check-facts/">How this site checks facts</a></li></ul>
{b.cta_html(keys)}"""
    title = q
    if store in DATED_TITLE:
        # AI desk 2026-12-06 (one page, its own bet): Claude searched "Macy's cash back rate ... December 2026" and found no
        # dated comparison; this one page carries the reading's day in its title and heading.
        q = title = f"Which cash back site pays most at {store}? Rates read {long}"
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "dateModified": day,
           "datePublished": min(PUBLISHED, day), "mainEntityOfPage": b.SITE + path,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": x, "acceptedAnswer": {"@type": "Answer", "text": a}} for x, a in qa]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}{HUB}">Which site pays most today</a></nav><article class="prose"><h1>{e(q)}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    b.write(path + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, path,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{path}index.md">'
        # 100 pages from one template (outside review 2026-12-04: 86-89% alike): Google is asked not to index them, as with the
        # other generated store pages; Bing, ChatGPT and every other reader still do. The hub stays open to all.
        + ("" if getattr(b, "google_keep", lambda s: False)(path.strip("/")) else getattr(b, "GOOGLE_NOINDEX", "")), og_type="article"))
    b.write(path + "index.md",
            f"# {q}\n\nSource: {b.SITE}{path}\nRates read: {day}\nPublisher: {b.NAME} (independent; this page carries disclosed referral links)\n\n"
            f"{s}\n\n| Site | {store}, {day} |\n|---|---|\n" + "".join(f"| {NAMES[k]} | {_cell(k, rates[k])} |\n" for k in FILES)
            + "\nThis page is information, not financial advice.\n\n" + "".join(f"## {x}\n\n{a}\n\n" for x, a in qa))
    return path, day, win


def _usual_line(b, rows, long):
    """One counted sentence: how many stores' Rakuten rates are above, at or below their own last 30 days, and which are up."""
    up, at, down, high = [], 0, 0, []
    for st, d, _ in rows:
        lab, _u = usual(b, st, "rakuten", d)
        if lab.startswith("Highest"):
            high.append(st)
        elif lab == "Above its usual":
            up.append(st)
        elif lab == "Its usual rate":
            at += 1
        elif lab == "Below its usual":
            down += 1
    n = len(up) + len(high) + at + down
    if not n:
        return ""
    names = high + up
    who = f" Above: {_list(b.esc(x) for x in names[:8])}." if names else ""
    return (f'<p><strong>Against Rakuten\'s own last 30 days</strong> (as read {long}), of {n} stores with enough readings, '
            f'{len(names)} paid above their usual rate, {at} their usual and {down} below it.{who}</p>')


def _calculator(b):
    """A first-order calculator (outside review 6, 2026-12-04): pick a store and an amount, see each site's cash back at
    today's headline rate plus its new-member bonus when the order meets the bonus terms. An answer an assistant cannot
    pre-compute for the reader. Reads the JSON this page already publishes; bonus amounts come from links.json."""
    bonus = getattr(b, "_bonus", None)
    if not bonus:
        return ""
    amt = {"capitaloneshopping": bonus("capitaloneshopping", r"\$(\d+) in rewards"),
           "rakuten": bonus("rakuten", r"\$(\d+) bonus after you join"),
           "befrugal": bonus("befrugal", r"gets a \$(\d+) sign-up bonus")}
    cfg = json.dumps({"data": f"{b.BASE}{DATA}.json", "names": NAMES,
                      "bonus": {k: int(v) for k, v in amt.items() if v},
                      "pages": {"capitaloneshopping": f"{b.BASE}{getattr(b, 'COS_BONUS_PAGE', 'offers/')}",
                                "rakuten": f"{b.BASE}{getattr(b, 'REFERRAL_PAGE', 'offers/')}",
                                "befrugal": f"{b.BASE}offers/"}})
    return f"""<div class="calc" id="first-order">
<h2>Your first order: cash back plus sign-up bonus</h2>
<p><label>Store <select id="fo-store"><option>Loading stores…</option></select></label>
<label>Order amount ($) <input id="fo-amt" type="number" min="1" step="1" value="100" inputmode="decimal"></label></p>
<div id="fo-out" aria-live="polite"></div>
<p class="meta">An estimate from the headline rates read this morning and each program's referral terms as last read; a bonus is counted only
when this one order meets its terms (Rakuten: $50 of qualifying spend; Capital One Shopping: install the extension within 7 days and spend
$10 within 30 days; BeFrugal: after $10 of cash back is earned). Rates and offers change. Information, not financial advice.</p>
</div>
<script>
(function(){{var C={cfg},S=[];
function pct(v){{var m=/([\\d.]+)%/.exec(v||"");return m?parseFloat(m[1]):null}}
function money(x){{return "$"+x.toFixed(2)}}
function draw(){{var st=S[document.getElementById("fo-store").value],a=parseFloat(document.getElementById("fo-amt").value)||0,rows=[];
if(!st)return;
for(var k in C.names){{var p=pct(st[k]),cb=p===null?0:a*p/100,b=C.bonus[k]||0,ok=false;
if(k==="rakuten")ok=a>=50;else if(k==="capitaloneshopping")ok=a>=10;else if(k==="befrugal")ok=cb>=10;
var tot=cb+(ok?b:0);
rows.push({{k:k,tot:tot,html:"<tr><td>"+C.names[k]+"</td><td>"+(st[k]||"not listed")+"</td><td>"+(p===null?"not counted":money(cb))+"</td><td>"+(b?(ok?money(b):"not on this order ($"+b+" "+(k==="befrugal"?"after $10 earned":"needs more spend")+")"):"none read")+"</td><td><strong>"+money(tot)+"</strong></td><td><a href=\\""+C.pages[k]+"\\">terms</a></td></tr>"}})}}
rows.sort(function(x,y){{return y.tot-x.tot}});
document.getElementById("fo-out").innerHTML='<div class="tablewrap"><table><thead><tr><th>Site</th><th>Rate today</th><th>Cash back</th><th>New-member bonus</th><th>First order total</th><th></th></tr></thead><tbody>'+rows.map(function(r){{return r.html}}).join("")+"</tbody></table></div>"}}
fetch(C.data).then(function(r){{return r.json()}}).then(function(d){{S=d.stores;var sel=document.getElementById("fo-store");
sel.innerHTML=S.map(function(s,i){{return '<option value="'+i+'">'+s.store.replace(/</g,"&lt;")+"</option>"}}).join("");
sel.onchange=draw;document.getElementById("fo-amt").oninput=draw;draw()}}).catch(function(){{document.getElementById("fo-out").textContent="The store list could not be loaded; the table below has the same rates."}});
}})();
</script>"""


def _hub(b, rows):
    e = b.esc
    newest = max(d for _, d, _ in rows)
    long = date.fromisoformat(newest).strftime("%B %-d, %Y")
    count = {k: sum(1 for _, _, w in rows if w == [k]) for k in FILES}
    s = (f"Of the {len(rows)} stores read on Rakuten, BeFrugal and Capital One Shopping on the same day (newest {long}), the highest "
         f"headline rate was on Rakuten at {count['rakuten']}, BeFrugal at {count['befrugal']} and Capital One Shopping at "
         f"{count['capitaloneshopping']}; the rest were equal at the top or not ranked. No one site was highest everywhere.")
    trs = "".join(f'<tr><td><a href="{b.BASE}{path_for(st)}">{e(st)}</a></td>'
                  + "".join(f"<td>{e(_cell(k, readings()[st][1][k]))}</td>" for k in FILES)
                  + f"<td>{e(_list(NAMES[k] for k in w) if w else 'None above zero')}</td></tr>" for st, d, w in rows)
    body = f"""
<p class="disclosure">This page contains referral links. We earn points, cash or rewards if you sign up through one. <a href="{b.BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p>{e(s)}</p></div>
{_usual_line(b, rows, long)}
{getattr(b, "first_order_line", lambda: "")()}
{_calculator(b)}
<p>Each store links to its own page with the day it was read and each site's new-member offer. Only percentages are ranked; a dollar amount is listed, never ranked. This page is information, not financial advice.</p>
<p>The same readings are free to reuse as <a href="{b.BASE}{DATA}.json">JSON</a> or <a href="{b.BASE}{DATA}.csv">CSV</a> (CC BY 4.0; credit "Source: Worth the Fee (itsworththefee.com)").</p>
<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rakuten</th><th>BeFrugal</th><th>Capital One Shopping</th><th>Highest</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2>Related pages</h2>
<ul><li><a href="{b.BASE}rakuten-vs-capital-one-shopping-rates-today/">Rakuten vs Capital One Shopping at each store today</a></li><li><a href="{b.BASE}rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li><li><a href="{b.BASE}offers/">Every current sign-up bonus</a></li></ul>
{b.cta_html([k for k in FILES if k in b.LINKS])}"""
    q = "Which cash back site pays most at each store today?"
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a></nav>'
               f'<article class="prose"><h1>{e(q)}</h1><p class="meta"><span>Rates read {long}</span></p>{body}</article></div>')
    ld = b.gen_ld([{"@context": "https://schema.org", "@type": "Article", "headline": q, "description": s[:155], "dateModified": newest,
                    "datePublished": min(PUBLISHED, newest), "mainEntityOfPage": b.SITE + HUB,
                    "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
                    "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}}], "rakuten")
    b.write(HUB + "index.html", b.layout(f"{q} | {b.NAME}", s[:152].rsplit(" ", 1)[0] + "...", content, HUB,
                                        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld),
                                        og_type="article"))
    return q, s


def write_pages(build=None):
    b = build or _b()
    PATHS.clear(); _BUILT.clear(); _CACHE.clear()
    rows = []
    for st in stores():
        path, day, win = _page(b, st)
        PATHS.append(path)
        rows.append((st, day, win))
    if rows:
        q, s = _hub(b, rows)
        PATHS.insert(0, HUB)
        _BUILT.append((q, s, HUB))
        _data(b)
    return list(PATHS)


DATA = "data/which-cash-back-site-pays-most-today"


def _data(b):
    """The same readings as free data (CC BY 4.0), as JSON and CSV, so assistants and other sites can quote and credit them."""
    r = readings()
    items = []
    for st in stores():
        day, rates = r[st]
        win, _ = rank(b, rates)
        items.append({"store": st, "read_on": day, **{k: rates[k] for k in FILES},
                      "highest": [NAMES[k] for k in win], "page": b.SITE + path_for(st),
                      "against_usual": {k: " / usual ".join(x for x in usual(b, st, k, day) if x) for k in FILES}})
    newest = max((i["read_on"] for i in items), default="")
    b.write(DATA + ".json", json.dumps({
        "title": "Which cash back site pays most at each store today", "publisher": b.NAME, "source": b.SITE + HUB,
        "license": "CC BY 4.0", "credit": "Source: Worth the Fee (itsworththefee.com)", "read_on": newest,
        "note": "Headline rates as shown on each site that morning. Only percentages are ranked; a dollar amount is listed, "
                "not ranked. Capital One Shopping pays Shopping Rewards, not cash.",
        "stores": items}, indent=1) + "\n")
    cols = ["store", "read_on", *FILES, "highest", "page"]
    b.write(DATA + ".csv", ",".join(cols) + "\n" + "".join(
        ",".join('"' + str("; ".join(i[c]) if isinstance(i[c], list) else i[c]).replace('"', '""') + '"' for c in cols) + "\n"
        for i in items))


def llms_line(site):
    return ("".join(f"- [{t}]({site}{p}): {d} One page per store, each linked from it.\n" for t, d, p in _BUILT)
            + (f"- [Free data: which site pays most at each store today (JSON)]({site}{DATA}.json): the same morning readings "
               f"for every store, with the highest site named; also as [CSV]({site}{DATA}.csv). CC BY 4.0; credit "
               f"\"Source: Worth the Fee (itsworththefee.com)\".\n" if _BUILT else ""))


def store_line(path):
    """For a Rakuten store page: a link to the three-site comparison for that store, or ''."""
    try:
        b = _b()
        if "map" not in _CACHE:
            _CACHE["map"] = {b.page_slug(st) + "/": st for st in stores() if b.page_slug(st)}
        st = _CACHE["map"].get(path)
    except Exception:
        return ""
    if not st:
        return ""
    return (f'<div class="wrap narrow"><p class="bridge">Rakuten, BeFrugal and Capital One Shopping side by side at {b.esc(st)}, '
            f'as read the same morning: <a href="{b.BASE}{path_for(st)}">which cash back site pays most at {b.esc(st)} today</a>.</p></div>')
