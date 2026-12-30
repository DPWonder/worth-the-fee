"""The tick boxes and the calendar files of /card-credits-checklist-2027/ (owner 2026-12-29).

A card's credits end on different days, and what was not used by then is gone. The page lists them; this module lets the reader tick what is used (the tick clears by itself when the next
period starts), shows how many days are left, and offers each card's last days as a calendar file with a reminder a week before. The ticks stay in the reader's own browser.
  research/card-credits-2027.csv   card, credit, amount_usd, per, ends (days in 2027, separated by |), what_counts, our_page, fact_read, sure
  place()                          after the pages are written: a tick box in the first cell of every row the csv knows, the calendar files, their links
  ends(text)                       {{ends2026}}: the table of what still uses up each credit by December 31, 2026, from research/card-credits-end-2026.csv (owner 2026-12-30). The mark stands
                                   inside {{until:2026-12-31|...}}, so the table leaves by itself; until_tokens() fills it last, because a table holds bars
A row whose last day is not confirmed (sure=no) or runs with the account's anniversary gets a tick box and no date. Counted: credit_tick (card), calendar_add (card).
Undo: ON = False (the page keeps its tables)."""
import csv
import html
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import extras_tools as x

ROOT = Path(__file__).parent
SLUG = "card-credits-checklist-2027"
FILE = ROOT / "research" / "card-credits-2027.csv"
ON = True
PER = {"month": "every month", "quarter": "every quarter", "half": "twice a year", "year": "once a year", "anniversary": "once per account year"}
JS = """<script>(function(){var K='wtfCredits27',D={};try{D=JSON.parse(localStorage.getItem(K)||'{}')||{}}catch(e){}
function iso(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}
var N=iso(new Date()),told={};
document.querySelectorAll('tr[data-credit]').forEach(function(r){var e=(r.dataset.ends||'').split('|').filter(Boolean),n='';for(var i=0;i<e.length;i++)if(e[i]>=N){n=e[i];break}
var k=r.dataset.credit+'|'+(n||'year'),c=r.cells[0],l=document.createElement('label'),b=document.createElement('input');b.type='checkbox';b.checked=!!D[k];b.style.cssText='width:20px;height:20px;margin:0 10px 0 0;vertical-align:-4px;accent-color:currentColor';
l.style.cssText='display:block;cursor:pointer;padding:6px 0';while(c.firstChild)l.appendChild(c.firstChild);l.insertBefore(b,l.firstChild);c.appendChild(l);
var s=document.createElement('small');s.style.cssText='display:block;opacity:.75';function show(){r.style.opacity=b.checked?'.55':'';if(b.checked){s.textContent='Used';return}
if(!n){s.textContent='';return}var d=Math.round((new Date(n+'T12:00')-new Date(N+'T12:00'))/864e5),f=r.dataset.from||'';s.textContent=N<'2027-01-01'?'':d===0?'Ends today':d===1?'1 day left':d+' days left'}show();l.appendChild(s);
b.addEventListener('change',function(){if(b.checked)D[k]=1;else delete D[k];try{localStorage.setItem(K,JSON.stringify(D))}catch(e){}show();var g=r.dataset.credit.split(':')[0];if(b.checked&&!told[g]&&window.gtag){told[g]=1;gtag('event','credit_tick',{card:g})}})});
document.querySelectorAll('a[data-cal]').forEach(function(a){a.addEventListener('click',function(){if(window.gtag)gtag('event','calendar_add',{card:a.dataset.cal})})})})()</script>"""


def rows():
    with open(FILE, newline="") as f:
        return list(csv.DictReader(f))


def ends(text):
    """Credit with its amount and last hour, what still uses it up, what does not count. An hour nobody has confirmed is said once, above the table."""
    if "{{ends2026}}" not in text:
        return text
    with open(ROOT / "research" / "card-credits-end-2026.csv", newline="") as f:
        lines = [f"| [{r['credit']}](/{r['our_page']}/): {r['amount']}" + (f"<br><small>Until {r['hour']}</small>" if r["hour"] else "") + f" | {r['uses']} | {r['not']} |" for r in csv.DictReader(f)]
    return text.replace("{{ends2026}}", "\n".join(["| Credit, up to | What still uses it up | What does not count |", "|---|---|---|"] + lines))


def key(s):
    return re.sub(r"[^a-z0-9]+", "-", html.unescape(re.sub(r"<[^>]+>", "", s)).lower()).strip("-")


def ics(card, mine, b):
    """One event for every last day of the card: what ends then, with a reminder a week before."""
    days = {}
    for r in mine:
        if r["sure"] == "yes":
            for d in filter(None, r["ends"].split("|")):
                days.setdefault(date.fromisoformat(d), []).append(r)
    url, stamp = b.SITE + SLUG + "/?utm_source=cal2027", datetime.now().strftime("%Y%m%dT000000Z")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{b.NAME}//Card credits 2027//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{x._esc(card + ' credits 2027')}"]
    for d in sorted(days):
        what = ", ".join(f"{r['credit']} ${(re.search(r'[$]([0-9]+) in December', r['what_counts']) or [0, r['amount_usd']])[1] if d.month == 12 else r['amount_usd']}" for r in days[d])
        out += ["BEGIN:VEVENT", f"UID:{key(card)}-{d:%Y%m%d}@{b.DOMAIN}", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
                f"SUMMARY:{x._esc(f'{card}: last day for {len(days[d])} credit' + ('s' if len(days[d]) > 1 else ''))}",
                f"DESCRIPTION:{x._esc(what + '. Buy a few days earlier: a late posting can move a purchase into the next period. Amounts can change, so check the benefits page of your card. ' + url)}", f"URL:{url}", "TRANSP:TRANSPARENT",
                "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P7D", f"DESCRIPTION:{x._esc(card + ' credits end in a week')}", "END:VALARM", "END:VEVENT"]
    return "".join(x._fold(line) + "\r\n" for line in out + ["END:VCALENDAR"]), len(days)


def place():
    b = x._b()
    f = b.OUT / SLUG / "index.html"
    if not ON or not f.exists():
        return "off"
    page, all_rows, ticks, files = f.read_text(), rows(), 0, []
    for card in dict.fromkeys(r["card"] for r in all_rows):
        mine = [r for r in all_rows if r["card"] == card]
        m = re.search(r"(<h2[^>]*>[^<]*" + re.escape(html.escape(card, quote=False)) + r"[^<]*</h2>.*?)(</table></div>)", page, re.S)
        if not m:
            raise SystemExit(f"extras_credits: no table under a heading that names {card}")
        part = m.group(1)
        for r in mine:
            k = f"{key(card)}:{key(r['credit'])}"
            new, n = re.subn(r"<tr>(\s*<td>(?:<[^>]+>)*" + re.escape(html.escape(r["credit"], quote=False)) + r"\b)", f'<tr data-credit="{k}" data-ends="{r["ends"] if r["sure"] == "yes" else ""}">\\1', part, count=1)
            if n != 1:
                raise SystemExit(f"extras_credits: the table of {card} has no row {r['credit']}")
            part, ticks = new, ticks + 1
        text, days = ics(card, mine, b)
        name = f"{key(card)}-credits-2027.ics"
        with open(b.OUT / name, "w", newline="") as out:
            out.write(text)
        files.append(name)
        link = f'<p><a href="{b.BASE}{name}" data-cal="{key(card)}">Put these {days} deadlines in my calendar</a> <small>(calendar file; reminds you a week before each)</small></p>'
        page = page[:m.start()] + part + m.group(2) + "\n" + link + page[m.end():]
    page = page.replace("<h2>What can you still use by Thursday", '<h2 id="by-december-31">What can you still use by Thursday', 1)   # home's link leads here until December 31 (extras_ways.BEFORE)
    i = page.rindex("</main>")
    f.write_text(page[:i] + JS + page[i:])
    return f"{ticks} credits, {len(files)} calendar files"
