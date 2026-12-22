"""One page rebuilt from the day's readings of two sites, titled with the question it answers:
/rakuten-vs-capital-one-shopping-rates-today/. It also publishes research/capital-one-shopping-rates.csv as
data/capital-one-shopping-rates.csv, the way build.py publishes the other rate files.

build.py calls two things here:
  write_pages()        in build(), next to extras_thresholds.write_pages(); returns the paths built, for the sitemap
  llms_line(SITE)      one line for the "Live daily data" part of llms.txt

Rakuten's figures are research/rakuten-rates.csv (rates.py) and Capital One Shopping's are
research/capital-one-shopping-rates.csv (cos_rates.py). A store is listed only when both files have a reading for it on
the newest day both were read. Only percentages are compared: "None" counts as zero, and a store where either site
showed a dollar amount is listed and not ranked. Store names link to this site's own pages (build.py's page_slug) and no
rate is a link. The join boxes and their disclosure are build.py's mini_cta() and cta_html() for the "rakuten" and
"capitaloneshopping" entries of links.json. What each site pays in is worded as links.json and the hand-written page
/rakuten-vs-capital-one-shopping/ word it; that page is linked and never written here.

No page is built when the newest common reading is over 2 days old, the same limit the other daily pages use.

Owner 2026-12-14: this site stops reading Capital One Shopping after 2026-12-14. publish.sh runs cos_rates.py only while
the file research/cos-reader-on exists. While that file is absent and the newest reading in the file is from a day before
today (stopped() below), the page keeps being built at the same address from the last common reading, with no 2-day
limit, and its title, heading, description and answers say these are the last readings, taken on that day, and that the
site no longer reads them: never "today". On a day the readings are today's, nothing here changes."""
import csv
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
RK = ROOT / "research" / "rakuten-rates.csv"
COS = ROOT / "research" / "capital-one-shopping-rates.csv"
FILE = "capital-one-shopping-rates.csv"
PATH = "rakuten-vs-capital-one-shopping-rates-today/"
GUIDE = "rakuten-vs-capital-one-shopping/"   # the hand-written page on how the two differ
Q = "Rakuten vs Capital One Shopping: which pays more at each store today?"
PUBLISHED = "2026-12-02"
KEYS = ["rakuten", "capitaloneshopping"]
PATHS = []   # filled by write_pages(): the path of the page when it was built this time
_BUILT = []  # (title, description, path) when the page was built this time, for llms_line()
PAID_RK = "Rakuten pays cash back by check or PayPal, or as Amex or Bilt points."
PAID_COS = "Capital One Shopping pays Shopping Rewards, which have no cash value and are redeemed for e-gift cards."
PAID_IN = PAID_RK + " " + PAID_COS
SWITCH = ROOT / "research" / "cos-reader-on"   # publish.sh reads Capital One Shopping only while this file exists (owner 2026-12-14)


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


def _by_day(path):
    """{day: {store: rate}} from a date,store,rate file; empty when it is missing or cannot be read."""
    out = {}
    try:
        for r in csv.DictReader(path.open()):
            out.setdefault(r["date"], {})[r["store"]] = r["rate"]
    except Exception:
        return {}
    return out


def _say(rate, nothing):
    return nothing if rate == "None" else rate[0].lower() + rate[1:]


def _cell(rate, nothing):
    return nothing[0].upper() + nothing[1:] if rate == "None" else rate


def stopped():
    """Owner 2026-12-14: the last day Capital One Shopping was read ('2026-12-14') once the reader is switched off (no
    research/cos-reader-on) and that day is before today; '' while the reader is on or today's reading is in the file.
    Every "last readings" wording here, in extras_streaks.py and in build.py's home line hangs on this."""
    if SWITCH.exists():
        return ""
    last = max(_by_day(COS), default="")
    return last if last and last < str(date.today()) else ""


def stopped_note(last):
    """The one plain sentence, with no reason given (owner 2026-12-14); the day is the day after the last reading."""
    return (f"This site stopped reading Capital One Shopping's pages on {_long(str(date.fromisoformat(last) + timedelta(days=1)))}; "
            f"its last readings are in the file below.")


def link_label(fresh, stale):
    """The words of a link to this page from another page: `fresh` while the readings are today's, else `stale` with
    {long} filled with the day of the last common reading (owner 2026-12-14)."""
    if not stopped():
        return fresh
    days = sorted(set(_by_day(RK)) & set(_by_day(COS)))
    return stale.format(long=_long(days[-1])) if days else fresh


def bonuses(b):
    """Both new-member bonuses for the page of the last readings, each with the day it was read (owner 2026-12-21: people ask which of the two
    pays more AND what a new member gets; the rates are from December 14, the bonuses are read again and again). Rakuten's is each morning's
    reading; Capital One Shopping's is build.py's join text, whose day moves only when its offer terms were read again by hand.
    {} when either cannot be read: the page then says nothing about bonuses."""
    try:
        now, spend, day = b.live_tokens("{{rkbonus:now}}|{{rkbonus:spend}}|{{rkbonus:day}}").split("|")
        m = re.search(r"When checked on (\w+ \d+, \d{4}), its offer terms gave (\$\d+) in rewards .*?spends at least (\$\d+)", b.LINKS["capitaloneshopping"]["offer"])
        cday, camt, cask = m.groups()
        iso = lambda s: datetime.strptime(s, "%B %d, %Y").date().isoformat()
        return {"both": f"For a new member, Rakuten's referral bonus was {now} in cash or points after {spend} of purchases when read on {day}; "
                        f"Capital One Shopping's was {camt} in rewards, redeemed for e-gift cards, after installing its browser extension and "
                        f"spending {cask}, when read on {cday}.",
                "short": f"New member bonus, last read: {now} cash or {camt} for gift cards.", "day": max(iso(day), iso(cday))}
    except Exception:
        return {}


def span(b):
    """One sentence on every day both sites were read, for the page of the last readings (owner 2026-12-21: the last day was a Monday, when
    Rakuten raises many rates, so that day alone makes Rakuten look better than it usually was). '' with fewer than 5 days."""
    rk, cos, got = _by_day(RK), _by_day(COS), []
    for d in sorted(set(rk) & set(cos)):
        pairs = [(b._pct(rk[d][s]), b._pct(c)) for s, c in cos[d].items() if rk[d].get(s)]
        pairs = [p for p in pairs if None not in p]
        got.append((d, sum(x > y for x, y in pairs), sum(y > x for x, y in pairs)))
    if len(got) < 5:
        return ""
    r, c, a, z = [x[1] for x in got], [x[2] for x in got], date.fromisoformat(got[0][0]), date.fromisoformat(got[-1][0])
    days = f"{a:%B} {a.day} to {z.day}" if a.month == z.month else f"{a:%B} {a.day} to {z:%B} {z.day}"
    return (f"Over the {len(got)} days both were read, {days}, Rakuten was higher at {min(r)} to {max(r)} stores a day and Capital One Shopping at "
            f"{min(c)} to {max(c)}.")


def readings(b):
    """(day, [(store, Rakuten rate, Capital One Shopping rate, 'rakuten' | 'cos' | 'equal' | None, gap in points or None)])
    for the newest day both sites were read, alphabetical. The last two are None where either rate is a dollar amount.
    (None, []) when there is no common day or it is over 2 days old; once the reader is switched off (stopped()) the last
    common day is kept however old it is, so the page's address never goes missing (owner 2026-12-14)."""
    rk, cos = _by_day(RK), _by_day(COS)
    days = sorted(set(rk) & set(cos))
    if not days or ((date.today() - date.fromisoformat(days[-1])).days > 2 and not stopped()):
        return None, []
    day, rows = days[-1], []
    for store, c in cos[day].items():
        r = rk[day].get(store)
        if not r:
            continue
        x, y = b._pct(r), b._pct(c)
        if x is None or y is None:
            rows.append((store, r, c, None, None))
        else:
            rows.append((store, r, c, "rakuten" if x > y else "cos" if y > x else "equal", abs(x - y)))
    rows.sort(key=lambda t: t[0].lower())
    return day, rows


def facts(b, day=None, rows=None):
    """Everything the page states, or None when there is no usable reading."""
    if day is None:
        day, rows = readings(b)
    if not day or not rows:
        return None
    long = _long(day)
    rkw = sorted((t for t in rows if t[3] == "rakuten"), key=lambda t: (-t[4], t[0].lower()))
    cow = sorted((t for t in rows if t[3] == "cos"), key=lambda t: (-t[4], t[0].lower()))
    eq = [t for t in rows if t[3] == "equal"]
    skip = [t for t in rows if t[3] is None]
    neither = [t for t in eq if t[1] == "None"]
    n = len(rows)
    both = lambda t: f"{t[0]} ({_say(t[1], 'no cash back')} on Rakuten, {_say(t[2], 'no rewards')} on Capital One Shopping)"
    counts = (f"On {long}, of the {n} stores read on both sites that day, Rakuten's headline rate was higher at {len(rkw)}, "
              f"Capital One Shopping's was higher at {len(cow)}, and they were equal at {len(eq)}.")
    if skip:
        counts += (f" The other {len(skip)} showed a dollar amount on one of the two sites and "
                   f"{'is' if len(skip) == 1 else 'are'} listed without being ranked.")
    gaps_rk = (f"The largest gap{'s' if len(rkw[:3]) > 1 else ''} where Rakuten's rate was higher: {_listing(both(t) for t in rkw[:3])}."
               if rkw else "")
    gaps_co = (f"The largest gap{'s' if len(cow[:3]) > 1 else ''} where Capital One Shopping's rate was higher: "
               f"{_listing(both(t) for t in cow[:3])}." if cow else "")
    desc = (f"Read {long}: {n} stores at both sites. Higher headline rate: Rakuten at {len(rkw)}, "
            f"Capital One Shopping at {len(cow)}; {len(eq)} equal" + (f", {len(skip)} not ranked." if skip else "."))
    # Owner 2026-12-14: once the reader is off these are the last readings, and the page says so before anything else.
    # Owner 2026-12-21: said first, that made the page call itself finished in the two lines a search engine or an assistant sees, and ChatGPT,
    # which had named it for "Rakuten vs Capital One Shopping, which is better?" in 11 of 42 readings from December 6 to 14, did so in none of the
    # 5 since. The answer comes first now, with its day; that these are the last readings and not today's rates follows in the next sentence.
    last = stopped()
    note = stopped_note(last) if last else ""
    new = bonuses(b) if last else {}
    s1 = " ".join(x for x in (counts, gaps_rk, gaps_co) if x)
    if last:
        desc = f"{long}: Rakuten's rate was higher at {len(rkw)} of {n} stores, Capital One Shopping's at {len(cow)}. {new.get('short', '')}".strip()   # 160 at most
        rest = (f"; the other {len(skip)} showed a dollar amount on one of the two and {'is' if len(skip) == 1 else 'are'} not ranked" if skip else "")
        s1 = " ".join(x for x in (
            f"Rakuten showed the higher rate at {len(rkw)} of the {n} stores read on both sites on {long}, Capital One Shopping at {len(cow)}, and they were "
            f"equal at {len(eq)}{rest}.", span(b), "These are the last readings of the two side by side, not today's rates.", new.get("both", "")) if x)
    return {"day": day, "long": long, "rows": rows, "n": n, "rkw": rkw, "cow": cow, "eq": eq, "skip": skip, "neither": neither,
            "counts": counts, "gaps_rk": gaps_rk, "gaps_co": gaps_co, "desc": desc, "last": last, "note": note,
            "s1": s1, "both": new.get("both", ""), "modified": max(day, new.get("day", day)),
            "gaps": " ".join(x for x in (gaps_rk, gaps_co) if x) if last else ""}   # below the box: on a phone the button would sink with them in it


def lead_counts():
    """Owner 2026-12-08 (D2): the day's two-site count for the hand-written comparison page's first paragraph, filled in
    at build time ({{cos_counts}} in content/rakuten-vs-capital-one-shopping.md) so it never goes stale."""
    try:
        f = facts(_b())
    except Exception:
        f = None
    if not f:
        return "Which of the two pays the higher rate depends on the store"
    # Owner 2026-12-14: the count is dated already; once the reader is off it also says this was the last day read.
    return (f"Of {f['n']} stores read on both sites on {f['long']}{', the last day this site read Capital One Shopping' if f['last'] else ''}, Rakuten's headline rate was higher at "
            f"{len(f['rkw'])}, Capital One Shopping's at {len(f['cow'])}")


def faq(f):
    """Three questions in a shopper's words, each answered only from the day's readings and the two sites' stated terms."""
    a1 = f["counts"] + " Neither site showed the higher rate at every store."
    if f["neither"]:
        a1 += (f" At {len(f['neither'])} of the {len(f['eq'])} equal stores, neither site's page showed a rate.")
    a2 = " ".join(x for x in (f"These are the readings of {f['long']}.", f["gaps_rk"], f["gaps_co"]) if x)
    if not (f["gaps_rk"] or f["gaps_co"]):
        a2 = f"On {f['long']}, no store read on both sites showed a different percentage on one than on the other."
    if f["last"]:
        # Owner 2026-12-14: the questions carry the day of the last readings, never "today", once the reader is off.
        # Owner 2026-12-21: the first two are the questions people ask, answered with the day of each reading.
        stop = f["note"].split(";")[0] + "."
        return [("Which is better, Rakuten or Capital One Shopping?", f"It depends on what you want to be paid. {PAID_IN} {a1} {stop}")] + (
               [("What is the new member bonus at Rakuten and at Capital One Shopping?",
                 f["both"] + " They are separate programs, and only one of the two can track a given order.")] if f["both"] else []) + [
                (f"Where was the gap between Rakuten and Capital One Shopping largest on {f['long']}?", a2 + " " + stop),
                ("Does Capital One Shopping pay cash like Rakuten?", "No. " + PAID_COS + " " + PAID_RK)]
    return [("Which pays more today, Rakuten or Capital One Shopping?", a1),
            ("Where is the gap between Rakuten and Capital One Shopping largest today?", a2),
            ("Does Capital One Shopping pay cash like Rakuten?", "No. " + PAID_COS + " " + PAID_RK)]


LABEL = {"rakuten": "Rakuten", "cos": "Capital One Shopping", "equal": "Equal", None: "Not ranked (dollar amount)"}


def _higher(day):
    """The heading of the last column: "Higher today", or "Higher on Dec 14" once the reader is off (owner 2026-12-14)."""
    return f"Higher on {date.fromisoformat(day).strftime('%b %-d')}" if stopped() else "Higher today"


def _table(b, rows, day):
    e = b.esc

    def name(store):
        sl = b.page_slug(store)
        return f'<a href="{b.BASE}{sl}/">{e(store)}</a>' if sl else e(store)

    trs = "".join(f"<tr><td>{name(s)}</td><td>{e(_cell(r, 'no cash back'))}</td><td>{e(_cell(c, 'no rewards'))}</td>"
                  f"<td>{e(LABEL[who])}</td></tr>" for s, r, c, who, _ in rows)
    nice = date.fromisoformat(day).strftime("%b %-d")
    return (f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rakuten, {nice}</th><th>Capital One Shopping, {nice}</th>'
            f'<th>{_higher(day)}</th></tr></thead><tbody>{trs}</tbody></table></div>')


def _md_table(rows, day):
    return (f"| Store | Rakuten | Capital One Shopping | {_higher(day)} |\n|---|---|---|---|\n"
            + "\n".join(f"| {s} | {_cell(r, 'no cash back')} | {_cell(c, 'no rewards')} | {LABEL[who]} |" for s, r, c, who, _ in rows) + "\n")


def _page(b, f):
    e = b.esc
    day, long, n = f["day"], f["long"], f["n"]
    title = f"{Q} {date.fromisoformat(day).strftime('%B %Y')}"
    h1, meta = Q, f"Rates read {long}"
    taken = ("Once a day a script opens each store's public page on rakuten.com and, one page at a time, on capitaloneshopping.com, and records the headline rate each page states. On Capital One Shopping that is the figure in the page's rewards offer, the sentence that begins \"Get\" and ends \"back on purchases when you shop on\" the store, and \"no rewards\" is recorded only when the page shows no rewards offer and its own data gives the reward as $0. A reading is kept only when the page names the store. Nothing is typed in or estimated, and this page is rebuilt from the readings after every reading.")
    src_cos = "Capital One Shopping: store pages (read daily)"
    if f["last"]:
        # Owner 2026-12-14: the reader is off. Same address; the title, heading, date line and method say these are the
        # last readings, taken on that day, and nothing on the page says "today" about them.
        # (the title is kept to 65 characters so build.py's short_title() does not cut the date off at the colon)
        title = f"Rakuten vs Capital One Shopping: {n} stores, {long}"
        h1 = f"Rakuten vs Capital One Shopping at {n} stores, both read {long}"
        meta = f"Both sites last read {long}"
        taken = (f"Until {_long(f['last'])}, once a day a script opened each store's public page on rakuten.com and, one page at a time, on capitaloneshopping.com, and recorded the headline rate each page stated. On Capital One Shopping that was the figure in the page's rewards offer, the sentence that begins \"Get\" and ends \"back on purchases when you shop on\" the store, and \"no rewards\" was recorded only when the page showed no rewards offer and its own data gave the reward as $0. A reading was kept only when the page named the store. Nothing was typed in or estimated. {f['note']} Rakuten is still read every day.")
        src_cos = f"Capital One Shopping: store pages (read daily until {_long(f['last'])})"
    desc = f["desc"]
    qa = faq(f)
    keys = [k for k in KEYS if k in b.LINKS]
    differs = (f"The two sites do not pay in the same form. {PAID_IN} Only one of the two can track a given order. A headline "
               f"rate can carry conditions, such as items that are excluded, and each site's own page for the store states them.")
    upto = ('Where a rate begins with "up to", that is the site\'s own wording: the figure is the top of a range, not the rate on '
            'every item. "No cash back" and "no rewards" mean the site\'s page for the store showed no offer that day.')
    h2 = f"Both sites, store by store, on {long}"
    lead = (f"Every one of the {n} stores read on both sites that day, in alphabetical order. \"{_higher(day)}\" compares the two "
            f"percentages as each page stated them; a store where either site showed a dollar amount is not ranked.")
    disclosure = ('<p class="disclosure">This page contains referral links. We earn points, cash or rewards if you sign up through one. '
                  f'<a href="{b.BASE}disclosure/">How we earn</a>.</p>' if keys else "")
    body = f"""
{disclosure}
<div class="answer"><p>{e(f["s1"])}</p></div>
<p>{e(differs)} <a href="{b.BASE}{GUIDE}">How Rakuten and Capital One Shopping differ, point by point</a>.</p>{f"""
<p>{e(f["gaps"])}</p>""" if f["gaps"] else ""}
<p>This page is information, not financial advice. It lists the headline rate read once that day from each store's public page on rakuten.com and on capitaloneshopping.com. A rate can change within a day, and the rate each site shows when you activate is the one that counts.</p>
<h2>{e(h2)}</h2>
<p>{e(lead)}</p>
{_table(b, f["rows"], day)}
<p>{e(upto)}</p>
<h2>Related pages</h2>
<ul><li><a href="{b.BASE}{GUIDE}">Rakuten vs Capital One Shopping: what differs, and can you use both?</a></li><li><a href="{b.BASE}rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li><li><a href="{b.BASE}capital-one-shopping-referral-link-december-2026/">Capital One Shopping referral link, December 2026: the new-member offer and its steps</a></li></ul>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(q)}</strong><br>{e(a)}</p>" for q, a in qa)}
<h2>How the readings are taken</h2>
<p>{taken}</p>
{b.data_note_html(FILE, "date, store, rate")}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a rel="noopener" target="_blank" href="https://capitaloneshopping.com/">{src_cos}</a></li><li><a href="{b.BASE}how-we-check-facts/">How this site checks facts</a></li><li><a href="{b.BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li><li><a href="{b.BASE}data/{FILE}">Our readings: {FILE}</a></li></ul>
{b.cta_html(keys)}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": f["modified"], "datePublished": min(PUBLISHED, day), "mainEntityOfPage": b.SITE + PATH,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{e(h1)}</h1>'
               f'<p class="meta"><span>{meta}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{b.mini_cta(keys)}{body}</article></div>')
    b.write(PATH + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, PATH,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{PATH}index.md">', og_type="article"))
    b.write(PATH + "index.md",
            f"# {title}\n\nSource: {b.SITE}{PATH}\nRates read: {day}\nPublisher: {b.NAME} (independent; "
            f"{'this page carries disclosed referral links' if keys else 'no referral link on this page'})\n\n"
            f"{f['s1']}\n\n{differs} More: {b.SITE}{GUIDE}\n\n" + (f["gaps"] + "\n\n" if f["gaps"] else "") + f"This page is information, not financial advice.\n\n"
            f"## {h2}\n\n{lead}\n\n" + _md_table(f["rows"], day) + f"\n{upto}\n\n"
            + "".join(f"## {q}\n\n{a}\n\n" for q, a in qa)
            + f"## Sources\n\n- Rakuten store pages: https://www.rakuten.com/stores\n- Capital One Shopping: https://capitaloneshopping.com/\n"
              f"- Our readings: {b.SITE}data/rakuten-rates.csv and {b.SITE}data/{FILE}\n")
    return title, desc, PATH


def write_pages(build=None):
    """Publishes the readings file, and builds the page when both sites have a reading from the last 2 days, or from the
    last common reading however old once the reader is switched off (owner 2026-12-14).
    Returns the paths built, for the sitemap."""
    b = build or _b()
    PATHS.clear()
    _BUILT.clear()
    if COS.exists():
        b.write("data/" + FILE, COS.read_text())
        # the line for this file on /data/ (extras_data lists every file in data/; one it has no words for gets a blank)
        b.extras_data.DATA_FILES.setdefault(FILE, (
            "Every daily reading of Capital One Shopping's headline rewards rate at the stores read there.", "date, store, rate"))
    f = facts(b)
    if f:
        title, desc, path = _page(b, f)
        PATHS.append(path)
        _BUILT.append((title, desc, path))
    return list(PATHS)


def llms_line(site):
    """One line for the page with the day's counts; '' when it was not built."""
    return "".join(f"- [{t}]({site}{p}): {d} Readings as CSV: {site}data/{FILE}\n" for t, d, p in _BUILT)
