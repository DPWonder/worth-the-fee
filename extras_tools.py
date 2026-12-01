"""Two small tools a visitor can use, added to pages build.py has already written.

build.py calls one thing here and nothing else:
  write_pages()            in build(), after the hand-written pages and the generated store pages are written

1. The order calculator on a store page: what the newest headline rate is worth in dollars on an order. It is put on
   every page about one store whose newest Rakuten reading is a percentage ("N%" or "Up to N%"). The rates come from the
   same readings the page's first sentence uses (store_reading, STORE_HISTORY, bf_reading). Amex points are shown only
   where the page already carries build.py's amex_clause wording, with that clause's one conversion (1 point per cent of
   cash back). With JavaScript off the block shows a worked example for $100 written here.
2. /rakuten-payout-dates.ics: Rakuten's payment dates as a calendar file, taken only from the table in the content page
   about when Rakuten pays, with one plain link to it under that page's table. If the page no longer lists fixed dates
   the file and the link are left out.

No referral link, no cookie and no outside request is added by any of it."""
import hashlib
import html
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
JS_FILE = ROOT / "extras_tools.js"
JS_OUT = "tools.js"
PAYOUT_SLUG = "rakuten-when-do-you-get-paid"
ICS_OUT = "rakuten-payout-dates.ics"
ICS_PRESS = """ onclick="try{gtag('event','calendar_add',{page_path:location.pathname})}catch(e){}\""""
ICS_LINK = "Add Rakuten's payout dates to your calendar (.ics)"
QUICK = (50, 100, 250, 500)
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December"]
PCT = re.compile(r"(Up to )?([\d.]+)%")


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_INDEX") and hasattr(m, "layout"):
        return m
    import build
    return build


# ---- 1. The order calculator on store pages ----

def _rate(reading):
    """'10%' -> (10.0, False), 'Up to 8%' -> (8.0, True); None for "None", a dollar amount, 0% or no reading."""
    m = PCT.fullmatch(reading or "")
    if not m or float(m.group(2)) <= 0:
        return None
    return float(m.group(2)), bool(m.group(1))


def _money(cents):
    return f"${cents / 100:,.2f}"


def _cents(amount, pct):
    """Cash back in cents on an order of `amount` dollars at `pct` percent, rounded half up (tools.js does the same)."""
    return int(amount * pct + 0.5)


def result_html(store, amount, rk, bf, amex):
    """The result sentence for a whole-dollar order. tools.js writes the same sentence for the amount typed."""
    e = html.escape
    n, upto = rk
    up = "up to " if upto else ""
    c = _cents(amount, n)
    out = (f"A ${amount:,} order at {e(store)}: <strong>{up}{_money(c)}</strong> cash back at Rakuten's headline rate of "
           f"{up}{n:g}%")
    if amex:
        # 1 Membership Rewards point per cent of cash back: the conversion amex_clause in build.py is built on
        out += (f", or <strong>{up}{c:,}</strong> Membership Rewards point{'' if c == 1 else 's'} if your Rakuten account "
                f"is set to Amex points")
    out += "."
    if bf:
        m, bupto = bf
        bup = "up to " if bupto else ""
        out += f" At BeFrugal's headline rate of {bup}{m:g}%: <strong>{bup}{_money(_cents(amount, m))}</strong>."
    return out


def calc_html(store, reading, day, bf_reading, amex):
    """The block for one store page, or '' when the Rakuten reading is not a percentage."""
    rk, bf = _rate(reading), _rate(bf_reading)
    if not rk:
        return ""
    e = html.escape
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    data = f' data-store="{e(store)}" data-rk="{rk[0]:g}"' + (" data-rk-upto" if rk[1] else "")
    if amex:
        data += " data-amex"
    if bf:
        data += f' data-bf="{bf[0]:g}"' + (" data-bf-upto" if bf[1] else "")
    quick = "".join(f'<button type="button" data-v="{v}" aria-pressed="{"true" if v == 100 else "false"}">${v}</button>'
                    for v in QUICK)
    read = (f"Headline rates read {long} from each site's public page for {e(store)}." if bf
            else f"Headline rate read {long} from Rakuten's public page for {e(store)}.")
    upto = (' "Up to" means the top rate applies to some items only and most earn less.'
            if rk[1] or (bf and bf[1]) else "")
    return (f'<div class="ordercalc"{data}>'
            f'<p class="ochead"><strong>What that is worth on your order</strong></p>'
            f'<div class="ocrow" hidden><label for="oc-amt">Order amount, in dollars</label>'
            f'<span class="ocin"><span aria-hidden="true">$</span><input id="oc-amt" type="text" inputmode="decimal" '
            f'autocomplete="off" value="100" maxlength="9" aria-describedby="oc-res"></span>'
            f'<span class="ocquick" role="group" aria-label="Quick amounts">{quick}</span></div>'
            f'<p class="ocres" id="oc-res" role="status">{result_html(store, 100, rk, bf, amex)}</p>'
            f'<p class="fine">{read}{upto} A rate can change within a day, so the store\'s page on '
            f'{"each site" if bf else "Rakuten"} is the one that counts.</p></div>{_js_tag()}')


def _js_tag():
    v = hashlib.sha1(JS_FILE.read_bytes()).hexdigest()[:8] if JS_FILE.exists() else "0"
    return f'<script defer src="{_b().BASE}{JS_OUT}?v={v}"></script>'


def _store_pages(b):
    """[(page slug, store name, Rakuten reading, day)] for every built page about one store whose reading is from the
    newest day: the hand-written ones build.py puts today's reading on, and the generated ones."""
    out = []
    for f in sorted((ROOT / "content").glob("*.md")):
        rd = b.store_reading(f.stem)
        if rd:
            out.append((f.stem, *rd))
    days = [h[-1][0] for h in b.STORE_HISTORY.values() if h]
    newest = max(days) if days else ""
    for sl, g in sorted(b.GENERATED.items()):
        h = b.STORE_HISTORY.get(g["key"]) or []
        if h and h[-1][0] == newest:
            out.append((sl, g["store"], h[-1][1], newest))
    return out


def _place(page, block):
    """The page with the block under the dated rate line when it has one, else under the short answer."""
    m = re.search(r'<p class="ratenow">.*?</p>', page, re.S)
    if not m:
        m = re.search(r'<div class="answer">.*?</div>', page, re.S)
    return page[:m.end()] + block + page[m.end():] if m else page


def _calculators(b):
    n = 0
    for sl, store, reading, day in _store_pages(b):
        f = b.OUT / sl / "index.html"
        if not f.exists() or not _rate(reading):
            continue
        page = f.read_text()
        if 'class="ordercalc"' in page:
            continue
        clause = b.amex_clause(reading)
        answer = re.search(r'<div class="answer">.*?</div>', page, re.S)
        amex = bool(clause and answer and clause in html.unescape(answer.group(0)))
        new = _place(page, calc_html(store, reading, day, b.bf_reading(store, day), amex))
        if new != page:
            f.write_text(new)
            n += 1
    return n


# ---- 2. The calendar file of Rakuten's payment dates ----

def payout_dates(body):
    """[(month, day)] from the first column of the table under "## The four dates" in the payout page's own text."""
    m = re.search(r"^## The four dates\s*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    if not m:
        return []
    out = []
    for name, d in re.findall(r"^\| *(" + "|".join(MONTHS) + r") (\d{1,2}) *\|", m.group(1), re.M):
        md = (MONTHS.index(name) + 1, int(d))
        if md not in out:
            out.append(md)
    return out


def _esc(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    """One content line cut into pieces of at most 75 bytes, each later piece starting with a space (RFC 5545)."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > (75 if not out else 74):
            out.append(cur)
            cur = ""
        cur += ch
    out.append(cur)
    return "\r\n ".join(out)


def ics_text(dates, checked, url, domain, name, note):
    """A calendar with one all-day event per payment date, repeating every year. The first one is the next after `checked`."""
    c = date.fromisoformat(checked)
    long = c.strftime("%B %-d, %Y")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{name}//Rakuten payout dates//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:Rakuten payout dates"]
    for mo, d in dates:
        start = date(c.year, mo, d)
        if start <= c:
            start = date(c.year + 1, mo, d)
        desc = (f"Rakuten sends cash back payments on {MONTHS[mo - 1]} {d}. {note}"
                f"Dates are as read on {long} on {url} and can change. Source and details: {url}")
        lines += ["BEGIN:VEVENT", f"UID:rakuten-payout-{mo:02d}-{d:02d}@{domain}", f"DTSTAMP:{c:%Y%m%d}T000000Z",
                  f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{start + timedelta(days=1):%Y%m%d}",
                  "RRULE:FREQ=YEARLY", f"SUMMARY:{_esc('Rakuten payout date')}", f"DESCRIPTION:{_esc(desc)}",
                  f"URL:{url}", "TRANSP:TRANSPARENT", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "".join(_fold(x) + "\r\n" for x in lines)


def _calendar(b):
    """Writes the .ics and the link to it. Returns the number of dates, 0 when the page does not list fixed dates."""
    src, f = ROOT / "content" / (PAYOUT_SLUG + ".md"), b.OUT / PAYOUT_SLUG / "index.html"
    if not src.exists() or not f.exists():
        return 0
    pg = b.parse(src)
    dates, checked = payout_dates(pg["body"]), pg.get("checked", "")
    try:
        date.fromisoformat(checked)
        for mo, d in dates:
            date(2028, mo, d)
    except ValueError:
        return 0
    if not dates:
        return 0
    # the two things the page says about what a payment covers, in its own words, only while it still says them
    note = ""
    for said in ("as long as you have about $5 in confirmed cash back",
                 "each payment includes the cash back confirmed before that date"):
        if said in pg["body"]:
            note += {"as": "Rakuten pays as long as you have about $5 in confirmed cash back. ",
                     "ea": "Rakuten's help page says each payment includes the cash back confirmed before that date. "}[said[:2]]
    page = f.read_text()
    m = re.search(r"<h2[^>]*>The four dates</h2>.*?</table></div>", page, re.S)
    if not m:
        return 0
    with open(b.OUT / ICS_OUT, "w", newline="") as out:   # the line ends are written as they are: CRLF
        out.write(ics_text(dates, checked, b.SITE + PAYOUT_SLUG + "/", b.DOMAIN, b.NAME, note))
    if ICS_OUT not in page:
        link = f'<p class="icslink"><a href="{b.BASE}{ICS_OUT}"{ICS_PRESS}>{html.escape(ICS_LINK, quote=False)}</a></p>'
        f.write_text(page[:m.end()] + "\n" + link + page[m.end():])
    return len(dates)


def write_pages(build=None):
    """For build(): everything this module adds to the built site. Call it after the hand-written pages and the generated
    store pages are written. Returns (store pages given a calculator, dates in the calendar file)."""
    b = build or _b()
    b.write(JS_OUT, JS_FILE.read_text())
    return _calculators(b), _calendar(b)
