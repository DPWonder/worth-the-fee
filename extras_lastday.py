"""The last day for the bonus, kept on the reader's own phone (owner 2026-12-29).

Somebody who joined Rakuten has 90 days for the orders the bonus asks for, and more than half of the people who join have not placed them yet. Until now only a computer
offered the day as a calendar file. Now:
  - on an iPhone or iPad one tap opens the day in the calendar (a real file under /last-day/, because Safari there does not open one made in the page), with a reminder 14 days before;
  - on every phone the day can be sent to oneself through the phone's own share sheet, with what counts behind the link to our page. Never a join link.
Where: in the box after a press on a Rakuten button (extras_firstorder.py uses KEEP), and under the result of the two look-ups that ask for the day somebody joined (LOOKUPS),
there only once the reader has picked a day: until then no page looks different. No word of any page changes, nothing stands above a join button.
Nothing the reader types leaves the page. Counted: joined_send, joined_calendar, both with "where" (box, payday, lookup); people who come back by it carry utm_source later or calendar.
First look January 5, verdict January 12. Undo: ON = False (the box keeps its computer version)."""
import json
import re
from datetime import date, datetime, timedelta

import extras_tools as x

ON = True
FILE, FOLDER = "last-day.js", "last-day"
LOOKUPS = {"pd-j": ("pd-o", "payday"), "jo-j": ("jo-o", "lookup")}   # the field for the day somebody joined: where its result stands, and the name in the count
ALSO = {"pd-p": "pd-j"}   # the second field of the payday look-up changes its result as well
FIRST = date(2026, 12, 30)
COUNTS = "rakuten-bonus-qualifying-purchase-what-counts/"

# keep(O, last day, day joined, where): the paragraph with the one or two ways to keep the day, or nothing where neither works
KEEP = r"""function wtfKeep(O,last,joined,where){var D=document,W=window,N=navigator,p=D.createElement("p"),two=function(n){return("0"+n).slice(-2)},
say=function(d){return d.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"})},n=last.getFullYear()+"-"+two(last.getMonth()+1)+"-"+two(last.getDate()),
ios=/iP(hone|ad|od)/.test(N.userAgent)||N.platform==="MacIntel"&&N.maxTouchPoints>1,fine=!!W.matchMedia&&W.matchMedia("(hover:hover) and (pointer:fine)").matches,
look="display:inline-block;margin:4px 8px 4px 0;padding:11px 14px;font:inherit;line-height:1.3;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;text-decoration:none;cursor:pointer",
count=function(e){if(W.gtag)W.gtag("event",e,{where:where})};
if(last<new Date())return null;
if((ios||fine)&&n>=O.first&&n<=O.newest){var a=D.createElement("a");a.textContent="Put my last day in my calendar";a.href=O.base+"last-day/"+n+".ics";if(!ios)a.download="rakuten-last-day.ics";a.style.cssText=look;
a.addEventListener("click",function(){count("joined_calendar")});p.appendChild(a);p.appendChild(D.createTextNode(" "))}
if(!fine&&N.share){var b=D.createElement("button");b.type="button";b.textContent=p.firstChild?"Send it to myself":"Send my last day to myself";b.style.cssText=look;
b.addEventListener("click",function(){N.share({text:"Rakuten "+O.bonus+" bonus: if I joined on "+say(joined)+", "+say(last)+" is my last day for "+O.spend+" of orders that earn cash back. Open the store from Rakuten each time. What counts: "+O.counts+"?utm_source=later&utm_medium=share"}).then(function(){count("joined_send")},function(){})});p.appendChild(b)}
p.style.margin="10px 0";return p.firstChild?p:null}
"""

JS = KEEP + r"""(function(){var O=__DATA__,D=document;
D.addEventListener("change",function(e){var f=D.getElementById(O.also[e.target.id]||e.target.id),w=f&&O.at[f.id];if(!w)return;var o=D.getElementById(w[0]),was=D.getElementById("last-day-keep"),v=/^(\d{4})-(\d\d)-(\d\d)$/.exec(f.value);
if(was)was.remove();if(!o||!v)return;var j=new Date(+v[1],v[2]-1,+v[3]),l=new Date(+v[1],v[2]-1,+v[3]+O.days-1);if(j>O.end||o.textContent.indexOf(l.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"}))<0)return;   // only beside the same day in the result itself
var k=wtfKeep(O,l,j,w[1]);if(k){k.id="last-day-keep";o.insertAdjacentElement("afterend",k)}});
var z=O.end.split("-");O.end=new Date(+z[0],z[1]-1,+z[2])})();
"""


def offer(b):
    """{bonus, spend, days, end} as our own reading of Rakuten's page has it, or None: then nothing here is offered."""
    top = b.LINKS.get("rakuten", {}).get("top", "")
    m = re.search(r"offered \$(\d+) to a new member who joins through a member's link and spends \$(\d+) on qualifying purchases within (\d+) days", top)
    e = re.search(r"last day to join on this offer is ([A-Z][a-z]+ \d+, \d{4})", top)
    if not (ON and m and e) or "rakuten" in getattr(b, "LINK_DOWN", {}):
        return None
    end = datetime.strptime(e[1], "%B %d, %Y").date()
    return {"bonus": f"${m[1]}", "spend": f"${m[2]}", "days": int(m[3]), "end": end}


def data(b):
    """What wtfKeep needs, or None."""
    o = offer(b)
    if not o:
        return None
    return {"bonus": o["bonus"], "spend": o["spend"], "days": o["days"], "end": o["end"].isoformat(), "base": b.BASE, "counts": "https://itsworththefee.com/" + COUNTS,
            "first": FIRST.isoformat(), "newest": (o["end"] + timedelta(days=o["days"] - 1)).isoformat()}


def ics(day, o):
    link = f"https://itsworththefee.com/{COUNTS}?utm_source=calendar&utm_medium=reminder"
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Worth the Fee//Last day for the bonus//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for key, on, text in (("early", day - timedelta(days=14), f"{o['bonus']} Rakuten bonus: 14 days left"), ("last", day, f"{o['bonus']} Rakuten bonus: last day")):
        out += ["BEGIN:VEVENT", f"UID:last-day-{key}-{day:%Y%m%d}@itsworththefee.com", "DTSTAMP:20261229T200000Z", f"DTSTART:{on:%Y%m%d}T090000", f"DTEND:{on:%Y%m%d}T091500", f"SUMMARY:{text}",
                f"DESCRIPTION:The bonus needs {o['spend']} of orders by {day:%B} {day.day}. Open the store from Rakuten each time. Only orders that earn cash back count. To be safe\\, reach {o['spend']} without tax and shipping. What counts: {link}", f"URL:{link}",
                "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{text}", "TRIGGER:-PT0M", "END:VALARM", "END:VEVENT"]
    lines = []
    for l in out + ["END:VCALENDAR", ""]:   # no line longer than 75 signs, as the format asks
        while len(l) > 74:
            lines.append(l[:74])
            l = " " + l[74:]
        lines.append(l)
    return "\r\n".join(lines)


def place():
    b = x._b()
    d, o = data(b), offer(b)
    if not d:
        return "off"
    (b.OUT / FOLDER).mkdir(exist_ok=True)
    day, n = FIRST, 0
    while day.isoformat() <= d["newest"]:
        f, text = b.OUT / FOLDER / f"{day.isoformat()}.ics", ics(day, o)
        if not f.exists() or f.read_bytes() != text.encode():
            f.write_bytes(text.encode())
        day, n = day + timedelta(days=1), n + 1
    (b.OUT / FILE).write_text(b.served(JS.replace("__DATA__", json.dumps({**d, "at": LOOKUPS, "also": ALSO}))))
    pages = []
    for f in sorted(b.OUT.glob("*/index.html")):
        page = f.read_text()
        if any(f'id="{i}"' in page for i in LOOKUPS) and "</body>" in page:
            i = page.rindex("</body>")
            f.write_text(page[:i] + f'<script defer src="{b.BASE}{FILE}"></script>' + page[i:])
            pages.append(f.parent.name)
    return f"{n} calendar files, and under the look-up of {len(pages)} pages"
