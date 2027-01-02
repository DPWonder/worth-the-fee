"""Rakuten's New Year's sale: buy now or wait? The look-up and the numbers of /rakuten-new-years-sale-2027/ (owner 2026-12-26).

People ask a few days before a date whether Rakuten will have a sale then. The page about the day after Christmas, written before the day, got people from ChatGPT; for New Year there
was no page anywhere. What only a daily reader can say: whether a store's rate this morning is as high as it has been since December 1, or was higher, and when. No forecast.
  tokens(text, where)   {{ny:...}} in the page: what Rakuten's promotions page is headed, the counts, the two tables
  place()               after the pages are written: the box above the answer, and one sentence on the home page
Undo: HOME_ON = False takes the sentence, ON = False the box; the whole page: delete content/rakuten-new-years-sale-2027.md."""
import csv
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus

import extras_code
import extras_order as order
import extras_tools as x

ROOT = Path(__file__).parent
SLUG, SINCE = "rakuten-new-years-sale-2027", "2026-12-01"
ON = HOME_ON = True
FIRST = ("Dyson", "iHerb", "Sleep Number", "Nike")
GROUPS = (("Mattresses", ("Saatva", "Nectar", "Sleep Number", "Casper", "Tempur-Pedic", "Purple", "Avocado Green Mattress")),
          ("Vitamins and fitness", ("iHerb", "GNC", "Peloton", "Garmin", "Brooks Running", "Hoka")),
          ("Sportswear", ("Nike", "Adidas", "Under Armour", "Athleta", "Gymshark")),
          ("Vacuums and kitchen", ("Dyson", "SharkNinja", "iRobot", "KitchenAid")),
          ("Travel", ("Expedia", "Hotels.com", "Booking.com", "Vrbo")),
          ("Taxes and office", ("TurboTax", "Staples", "Office Depot")),
          ("Meal kits", ("Blue Apron",)))


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _short(d):
    return date.fromisoformat(d).strftime("%B %-d") + ("" if d < "2027" else ", 2027")


def stores(b):
    """{store: what the box and the tables say}: only stores with a percentage this morning and ten earlier mornings since December 1."""
    out = {}
    for s, h in b.RATE_HIST.items():
        now = x._rate(h.get(b.RATE_DAY))
        if not now:
            continue
        had = [(d, r, h[d]) for d in sorted(h) if SINCE <= d < b.RATE_DAY and (r := x._rate(h[d]))]
        if len(had) < 10:
            continue
        up = [t for t in had if t[1][0] > now[0]]
        top = max(had, key=lambda t: (t[1][0], t[0]))
        out[s] = {"now": b._say(h[b.RATE_DAY]), "pct": now[0], "upto": bool(now[1]), "n": len(had), "up": len(up), "top": b._say(top[2]), "topday": top[0], "toppct": top[1][0],
                  "last": up[-1][0] if up else "", "same": sum(1 for t in had if t[1][0] == now[0]), "u": b.page_slug(s) or ""}
    return out


def others(b, got):
    """{store: [today's reading or "", mornings read, the last other reading, its day, our page]}: stores without a percentage this morning (nothing, or dollars), so nobody who types
    Walmart is told that we do not know (owner 2026-12-26)."""
    out = {}
    for s, h in b.RATE_HIST.items():
        if s in got or b.RATE_DAY not in h or x._rate(h[b.RATE_DAY]):
            continue
        now = h[b.RATE_DAY]
        paid = [d for d in sorted(h) if d < b.RATE_DAY and h[d] not in ("None", "", now)]
        out[s] = ["" if now == "None" else b._say(now), len(h), b._say(h[paid[-1]]) if paid else "", paid[-1] if paid else "", b.page_slug(s) or ""]
    return out


def say_other(b, s, v):
    e = html.escape(s, False)
    h = f"Rakuten shows {v[0]}, not a percentage." if v[0] else "No cash back at Rakuten today."
    p = f"Read {_long(b.RATE_DAY)}, {e} " + (f"showed {v[0]}" if v[0] else "showed no cash back rate") + "."
    p += f" The last different reading was {v[2]} on {_short(v[3])}." if v[2] else f" It was the same on all {v[1]} mornings we read it."
    return f'<p class="coch"><strong>{h}</strong></p><p>{p}' + (f' <a href="{b.BASE}{v[4]}/">What we know about {e}</a>.' if v[4] else "") + "</p>"


def _events():
    with open(ROOT / "research" / "rakuten-events.csv") as f:
        return {r["date"]: r for r in csv.DictReader(f) if r.get("headline")}


def _lead(b):
    """Yes or not named, from the first heading of Rakuten's own promotions page on the newest day it was read."""
    ev = _events()
    d = max(ev)
    named = [k for k in sorted(ev) if k >= "2026-12-26" and re.search(r"new year", ev[k]["headline"], re.I)]
    e, ends = ev[d], ev[d].get("ends") or ""
    until = f", with an end date of {_long(ends)}" if ends else ""
    if d in named:
        return f"Yes: on {_long(d)} Rakuten's own promotions page is headed \"{e['headline']}\"{until}."
    if named:
        return f"There was one: on {_long(named[-1])} Rakuten's own promotions page was headed \"{ev[named[-1]]['headline']}\". On {_long(d)} its heading is \"{e['headline']}\"{until}."
    if d >= "2027-01-03":
        return f"Rakuten's promotions page named none: on no morning from December 26, 2026 to {_long(d)} did its first heading speak of a New Year's sale."
    return f"Rakuten's promotions page does not name a New Year's sale yet: on {_long(d)} its first heading reads \"{e['headline']}\"{until}."


def _count(b, got):
    high = sum(1 for v in got.values() if not v["up"])
    best = sorted((v["toppct"] - v["pct"], s) for s, v in got.items() if s in {n for _, g in GROUPS for n in g} and v["up"])[-3:][::-1]
    said = "; ".join(f"{s} shows {got[s]['now']} and showed {got[s]['top']} on {_short(got[s]['topday'])}" for _, s in best)
    return (f"Waiting is a guess, so look at your store: of {len(got)} stores read on {_long(b.RATE_DAY)}, {len(got) - high} had paid more on at least one morning since December 1, "
            f"and {high} had not." + (f" {said}." if said else ""))


def _name(s, v):
    return f"[{s}](/{v['u']}/)" if v["u"] else s


def _groups(b, got):
    out = [f"| Store | {_short(b.RATE_DAY)} | Highest since December 1 | Mornings with a higher rate |", "|---|---|---|---|"]
    for head, names in GROUPS:
        for s in names:
            if v := got.get(s):
                hi = f"{v['top']}, {date.fromisoformat(v['topday']):%b %-d}" if v["up"] else "Today's"
                out.append(f"| {_name(s, v)} | {v['now']} | {hi} | {v['up']} of {v['n']} |")
    return "\n".join(out)


def _tops(b, got, most=15):
    """Stores at their highest this morning that did not stand there all month: the ones a sale has lifted now."""
    rows = sorted(((v["pct"], s) for s, v in got.items() if not v["up"] and v["same"] * 2 < v["n"] and v["pct"] >= 5), key=lambda t: (-t[0], t[1].lower()))
    if not rows:
        return f"On {_long(b.RATE_DAY)} no store showed a rate of 5% or more that was new for it since December 1."
    out = [f"{len(rows)} store{'' if len(rows) == 1 else 's'} showed 5% or more on {_long(b.RATE_DAY)}, had not paid more since December 1, and had stood at that rate on fewer than half of the mornings."
           + (f" The {most} highest:" if len(rows) > most else ""), "", f"| Store | {_short(b.RATE_DAY)} | Mornings at this rate before |", "|---|---|---|"]
    return "\n".join(out + [f"| {_name(s, got[s])} | {got[s]['now']} | {got[s]['same']} of {got[s]['n']} |" for _, s in rows[:most]])


LINK_UNTIL = "2027-01-02"   # the last reading day on which other pages lead here


def store_line(b, got, s):
    """One sentence for a store's own page, with the look-up opened on that store; "" after New Year or when the store shows no percentage."""
    v = got.get(s)
    if not v or b.RATE_DAY > LINK_UNTIL or not b._has_content(SLUG):
        return ""
    said = (f"{s} showed {v['top']} on {_short(v['topday'])} and {v['now']} on {_short(b.RATE_DAY)}" if v["up"] else
            f"{s} showed {v['now']} on {_short(b.RATE_DAY)} and no higher rate on any morning since December 1")
    return f"**Buy now, or wait for a New Year's sale?** {said}: [see how today's rate compares](/{SLUG}/?store={quote_plus(s)})."


def list_line(b):
    return "" if b.RATE_DAY > LINK_UNTIL or not b._has_content(SLUG) else (
        f"**Waiting for a New Year's sale?** [Buy now or wait, store by store](/{SLUG}/): whether a store's rate today is its highest since December 1.")


def tokens(text, where=""):
    if "{{ny:" not in text:
        return text
    b = x._b()
    got = stores(b)
    text = re.sub(r"\{\{ny:store:([^}]+)\}\}", lambda m: store_line(b, got, m.group(1)), text).replace("{{ny:list}}", list_line(b))
    if len(got) < 100:
        raise SystemExit(f"{{{{ny:...}}}}: only {len(got)} stores with a rate and ten earlier mornings ({where})")
    made = {"lead": lambda: _lead(b), "count": lambda: _count(b, got), "groups": lambda: _groups(b, got), "tops": lambda: _tops(b, got), "n": lambda: str(len(got)), "day": lambda: _long(b.RATE_DAY)}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)]()
    return re.sub(r"\{\{ny:([a-z]+)\}\}", one, text)


def _first(got):
    return next((s for s in (*FIRST, *sorted(got)) if s in got and got[s]["up"]), sorted(got)[0])


# the same words in both languages; research/private/newyear_same.py compares them store by store
JS = r"""(function(){var d=document,F=JSON.parse(d.getElementById("nyb-f").textContent),q=d.getElementById("nyb-q"),o=d.getElementById("nyb-out"),m=d.getElementById("nyb-msg"),N=Object.keys(F.s).concat(Object.keys(F.w)).sort(function(a,b){return a.toLowerCase()<b.toLowerCase()?-1:1}),L={};
function k(t){return t.toLowerCase().replace(/&/g,"and").replace(/[^a-z0-9]/g,"")}
function e(t){return t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/"/g,"&quot;")}
N.forEach(function(n){L[k(n)]=n});Object.keys(F.a).forEach(function(a){L[k(a)]=L[k(a)]||F.a[a]});
function say(n){var v=F.s[n],up=v[2],h,p;
if(up){h="It has been higher: "+v[3]+" on "+F.d[v[4]]+".";p=e(n)+" shows "+v[0]+" today, read "+F.day+". The rate was higher on "+up+" of "+v[1]+" mornings since December 1, the last time on "+F.d[v[5]]+". Rakuten names no day for the next rise, so wait only if the order can."}
else{h="As high as it has been since December 1.";p=e(n)+" shows "+v[0]+" today, read "+F.day+", and showed no higher rate on any of "+v[1]+" mornings before. Waiting has not paid here."}
if(v[6])p+=" It is an \u201cup to\u201d rate: some items pay less.";
return '<p class="coch"><strong>'+h+"</strong></p><p>"+p+(v[7]?' <a href="'+F.base+v[7]+'/">What earns nothing at '+e(n)+"</a>.":"")+"</p>"}
function other(n){var v=F.w[n],p="Read "+F.day+", "+e(n)+" "+(v[0]?"showed "+v[0]:"showed no cash back rate")+".";
p+=v[2]?" The last different reading was "+v[2]+" on "+v[3]+".":" It was the same on all "+v[1]+" mornings we read it.";
return '<p class="coch"><strong>'+(v[0]?"Rakuten shows "+v[0]+", not a percentage.":"No cash back at Rakuten today.")+"</strong></p><p>"+p+(v[4]?' <a href="'+F.base+v[4]+'/">What we know about '+e(n)+"</a>.":"")+"</p>"}
window.nybSay=function(n){return F.w[n]?other(n):say(n)};
var was=null;
function go(){var t=k(q.value),n=L[t],c;if(!t)return;if(n&&n===was&&!o.hidden)return;if(!n){c=N.filter(function(s){return k(s).indexOf(t)===0});if(!c.length&&t.length>3)c=N.filter(function(s){return k(s).indexOf(t)>-1});n=c.length===1?c[0]:null}
m.hidden=!!n;was=n;if(n){o.innerHTML=nybSay(n);o.hidden=false;if(window.gtag&&n!==F.first)gtag("event","store_lookup",{store:n,where:"newyear"})}else{o.hidden=true;m.textContent=c&&c.length>1?"More than one store fits: "+c.slice(0,6).join(", ")+".":"We do not read that store at Rakuten, or not for long enough to compare. Look for it on Rakuten itself."}}
var l=d.getElementById("nyb-names");N.forEach(function(n){var p=d.createElement("option");p.value=n;l.appendChild(p)});
d.getElementById("nyb-in").hidden=false;var u=/[?&]store=([^&#]*)/.exec(location.search);if(u){try{q.value=decodeURIComponent(u[1].replace(/\+/g," "));go()}catch(z){}}q.addEventListener("change",go);q.addEventListener("input",function(){if(L[k(q.value)])go();else{o.hidden=true;m.hidden=true}});q.addEventListener("focus",function(){q.select()});q.addEventListener("keydown",function(ev){if(ev.key==="Enter"){ev.preventDefault();go();q.blur()}})})();"""


def say(b, s, v):
    e = html.escape
    if v["up"]:
        h = f"It has been higher: {v['top']} on {_short(v['topday'])}."
        p = (f"{e(s, False)} shows {v['now']} today, read {_long(b.RATE_DAY)}. The rate was higher on {v['up']} of {v['n']} mornings since December 1, the last time on {_short(v['last'])}. "
             "Rakuten names no day for the next rise, so wait only if the order can.")
    else:
        h = "As high as it has been since December 1."
        p = f"{e(s, False)} shows {v['now']} today, read {_long(b.RATE_DAY)}, and showed no higher rate on any of {v['n']} mornings before. Waiting has not paid here."
    p += " It is an “up to” rate: some items pay less." if v["upto"] else ""
    return (f'<p class="coch"><strong>{h}</strong></p><p>{p}' + (f' <a href="{b.BASE}{v["u"]}/">What earns nothing at {e(s, False)}</a>.' if v["u"] else "") + "</p>")


def box(b, join):
    got = stores(b)
    days = sorted({v[k] for v in got.values() for k in ("topday", "last") if v[k]})
    at = {d: i for i, d in enumerate(days)}
    data = {s: [v["now"], v["n"], v["up"], v["top"], at[v["topday"]], at.get(v["last"], 0), int(v["upto"]), v["u"]] for s, v in sorted(got.items(), key=lambda t: t[0].lower())}
    s = _first(got)
    out = {"s": data, "a": {k: v for k, v in order.CALLED.items() if v in data or v in others(b, got)}, "w": {k: [*v[:3], _short(v[3]) if v[3] else "", v[4]] for k, v in others(b, got).items()}, "d": [_short(d) for d in days], "day": _long(b.RATE_DAY), "base": b.BASE, "first": s}
    return (f'{extras_code.STYLE}<div class="coc" id="nyb"><div id="nyb-in" hidden><label class="coclab" for="nyb-q">Your store: is today&#x27;s Rakuten rate a good one?</label>'
            '<span class="cocf" style="margin:0 0 10px"><input id="nyb-q" type="text" list="nyb-names" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done" '
            f'placeholder="Type a store" value="{html.escape(s)}"></span></div><datalist id="nyb-names"></datalist><p id="nyb-msg" role="status" hidden></p>'
            f'<div class="cocout" id="nyb-out" aria-live="polite">{say(b, s, got[s])}</div>{join}</div>'
            f'<script type="application/json" id="nyb-f">{json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'
            f'<script>{b.served(JS).strip()}</script>')


def _home(b):
    f, words = b.OUT / "index.html", "Waiting for a New Year"
    if not (HOME_ON and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return False
    page = f.read_text()
    if words not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*Promo code in hand\?(?:(?!</p>).)*(?=</p>)', page, re.S)):
        page = page[:m.end()] + f' {words}&#x27;s sale? <a href="{b.BASE}{SLUG}/" style="color:inherit">See whether your store&#x27;s rate is high today</a>.' + page[m.end():]
        f.write_text(page)
    return words in page


def place():
    b = x._b()
    f = b.OUT / SLUG / "index.html"
    if not f.exists():
        return "no page"
    page, done = f.read_text(), 0
    line = r'(<p class="disclosure">.*?</p>)?'
    top = re.search(r'(<p class="meta">.*?</p>)' + line + r'(<div class="answer">.*?</div>)' + line + r'(<p class="minicta[^"]*">.*?</p>)?', page, re.S)
    if ON and top and 'id="nyb"' not in page:
        meta, before, answer, behind, join = (g or "" for g in top.groups())
        join = join.replace('data-pos="top"', 'data-pos="newyear"')
        f.write_text(page[:top.start()] + f'<div class="cocfirst">{meta}{answer}{box(b, join)}</div>{before}{behind}' + page[top.end():])
        done = 1
    return f"look-up on {done} page, sentence on the home page: {'yes' if _home(b) else 'no'}"
