"""Will your own shopping reach the $50? The box of /rakuten-bonus-qualifying-purchase-what-counts/ (owner 2026-12-28).

Joining alone brings no bonus, and somebody who has not joined cannot see beforehand whether what they buy anyway will do. A visitor ticks what they will buy in the next 90 days, taps or types the amounts (two taps to an answer; the field is never opened for them, the keyboard would hide it), and reads what of it counts, what is still missing and by which day; "no" is said as
plainly as "yes", and then the join button goes.
Rates come from the morning's reading, what earns nothing from research/store-terms.csv; a store without both is left out, one that shows no cash back that day counts nothing.
The HTML keeps the page's answer first; on the screen the box stands above it (a tool nobody sees is not used: the look-up stood 2,200 points down a phone).
Counted: calculator_use, card "reach" (first tick), reach_result (first sum: yes, short, no); presses of the button in the box have the position "reach".
Two sentences lead to it: home page and Rakuten hub (HOME_ON).
January 5, in people: a second one of its kind at 3 presses at "reach"; stays at 5 results; goes with 10 openers and no result; under 10 openers the home sentence goes. Undo: ON = False."""
import csv
import html
import json
import re

import extras_code
import extras_tools as x

SLUG = "rakuten-bonus-qualifying-purchase-what-counts"
ON = HOME_ON = True
STORES = (("Contact lenses", "1-800 Contacts"), ("Pet food", "Chewy"), ("Vitamins", "iHerb"), ("Makeup", "Sephora"), ("Drugstore things", "CVS"),
          ("Clothes", "Macy's"), ("Sportswear", "Nike"), ("Electronics", "Best Buy"))
# (what, kind: n counts nothing, a not confirmed; the verdict beside it; the reason). Typed from Rakuten's referral terms and help pages as the page itself quotes them (read December 23, 2026).
OTHER = (("An Amazon order", "n", "does not count", "Rakuten's referral terms leave out Amazon.com orders."),
         ("A gift card", "a", "mostly no", "Most stores pay no cash back on gift cards, and what earns none does not count. A few sellers do, such as Giftcards.com; no Rakuten page we read confirms the bonus on one, so it is not added."),
         ("A hotel or trip", "a", "not confirmed", "It earns only after the trip is over. Whether a trip that ends after your {window} still counts is not confirmed, so it is not added."))

AMAZON = "does-rakuten-work-on-amazon"
STYLE = ("<style>.rh ul{list-style:none;margin:0 0 4px;padding:0}.rh li{margin:0;padding:9px 0;border-top:1px solid var(--line);font-size:16px;line-height:1.45}.rh li label{display:flex;align-items:center;justify-content:space-between;gap:12px;font-weight:600}"
         ".rh li .cocf{flex:0 0 6.4em}.rhq{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}.rhq button{min-height:44px;padding:8px 14px;border:1px solid var(--line);border-radius:999px;background:var(--bg);color:var(--text);font:inherit;font-size:16px;cursor:pointer}"
         ".rhq button[aria-pressed=true]{background:var(--ink);color:#fff;font-weight:600}.rh .minicta[hidden]{display:none!important}.rh fieldset .fine{margin:0 0 12px}</style>")

JS = r"""(function(){var O=__DATA__,d=document,r=d.getElementById("rh"),i=d.getElementById("rh-in"),h=d.getElementById("rh-h"),s=d.getElementById("rh-s"),j=r.querySelector(".minicta"),seen,told;
function ev(n,v){if(window.gtag)gtag("event",n,v)}
function money(n){return"$"+(Math.round(n*100)%100?n.toFixed(2):Math.round(n).toLocaleString("en-US"))}
function go(){var got=0,typed=0,open=0,no=0,maybe=0;[].forEach.call(i.querySelectorAll("input[type=checkbox]"),function(c){var l=d.getElementById("rh-"+c.value),k=l.getAttribute("data-k"),a=l.querySelector("input");l.hidden=!c.checked;if(!c.checked)return;
if(k==="n")no++;else if(k==="a")maybe++;else{var v=Math.min(Math.max(parseFloat(a.value.replace(/[$,\s]/g,""))||0,0),99999);[].forEach.call(l.querySelectorAll("button"),function(q){q.setAttribute("aria-pressed",String(v>0&&+q.getAttribute("data-v")===v))});if(v){typed++;got+=v}else open++}});
var last=new Date;last.setDate(last.getDate()+O.days-1);var by=last.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"}),w="",t="",o="";
if(typed&&got>=O.spend){w="Yes, if at least "+money(O.spend)+" of it earns cash back.";t=money(got)+" planned. One order or several. If you join today, order early, by "+by+" at the latest, and return, exchange or cancel nothing. Whether an order the store confirms after that day still counts is not confirmed.";o="yes"}
else if(typed){w="Not yet: "+money(got)+" of "+money(O.spend)+".";t="Still missing: "+money(O.spend-got)+", by "+by+" if you join today."+(open?" An amount is still open.":" If you would have to buy something you do not need, skip the bonus.");o="short"}
else if(open){w="Now tap or type how much.";t="Over the whole "+O.days+" days."}
else if(maybe){w="Not confirmed.";t="Plan "+money(O.spend)+" of other orders before you count on the bonus.";o="no"}
else if(no){w=O.amazon&&no===1&&r.querySelector("li[data-am]:not([hidden])")?"Not for the "+O.now+" bonus.":"No: none of this counts.";t="Do not join for the bonus alone.";o="no"}
else{w="Tick what you will buy in the next "+O.days+" days.";t="Only things you would buy anyway, ordered online."}
if(h.textContent!==w)h.textContent=w;if(s.textContent!==t)s.textContent=t;if(j)j.hidden=o==="no";
if(o&&!told&&(o==="no"||!open)){told=1;ev("reach_result",{answer:o})}}
i.hidden=false;i.addEventListener("change",function(e){if(e.target.type==="checkbox"){if(!seen){seen=1;ev("calculator_use",{card:"reach",page_path:location.pathname})}
go()}});i.addEventListener("click",function(e){var q=e.target.closest("button[data-v]");if(!q)return;q.closest("li").querySelector("input").value=q.getAttribute("data-v");go()});r.addEventListener("input",go);go()})();"""


def rows(b):
    """[(what, kind, the verdict beside it, the reason)], stores first, as read this morning."""
    import extras_newyear as ny
    today = {s[1]: s[3] for s in json.loads((b.OUT / "data" / "search.json").read_text())["stores"]}
    terms = {r["store"]: r["short"] for r in csv.DictReader(open(b.ROOT / "research" / "store-terms.csv"))}
    day, window = ny._long(b.RATE_DAY), b.live_tokens("{{rkbonus:window}}", SLUG)
    got = []
    for what, store in STORES:
        rate = today.get(store)
        if not terms.get(store) or rate is None:
            continue
        if rate in ("", "None"):
            got.append((what, "n", "does not count today", f"For example at {store}: Rakuten showed no cash back there on {day}, so an order there would not count."))
        else:
            got.append((what, "y", "", f"For example at {store}, {re.sub('^Up', 'up', rate)} on {day}. There, {terms[store]}."))
    return got + [(what, kind, word, why.replace("{window}", window) + (amazon(b) if "Amazon" in what else "")) for what, kind, word, why in OTHER]


def amazon(b):
    """What an Amazon order brings a new member instead, in the words and with the day of our own page on it; nothing when that page says it in other words."""
    page = (b.ROOT / "content" / f"{AMAZON}.md").read_text()
    m = re.search(r"Rakuten pays (\$\d+) on each of a new member's first (\d) eligible Amazon orders, made within (\d+ days) of joining through its browser extension or app", page)
    day = re.search(r"as read on (\w+ \d+, \d{4})", page)
    return f" They can bring something else: {m[1]} on each of a new member's first {m[2]} eligible Amazon orders within {m[3]} of joining, through Rakuten's extension or app, as read on {day[1]}." if m and day else ""


def box(b, join):
    e = lambda t: html.escape(t, False)
    got, (spend, window, now) = rows(b), b.live_tokens("{{rkbonus:spend}}|{{rkbonus:window}}|{{rkbonus:now}}", SLUG).split("|")
    data = {"spend": int(re.sub(r"\D", "", spend)), "days": int(re.sub(r"\D", "", window)), "now": now, "amazon": bool(amazon(b))}
    ticks = "".join(f'<label><input type="checkbox" value="{n}"><span>{e(what)}</span></label>' for n, (what, *_) in enumerate(got))
    n50 = data["spend"]
    quick = "".join(f'<button type="button" data-v="{v}" aria-pressed="false">${v}{" or more" if v == n50 else ""}</button>' for v in (10, 25, n50))
    more = f' <a href="{b.BASE}{AMAZON}/">Which Amazon orders are eligible</a>.' if data["amazon"] else ""
    lines = "".join(
        f'<li id="rh-{n}" data-k="{kind}"{" data-am" if "Amazon" in what else ""} hidden>' + (f'<label for="rh-a{n}">{e(what)}<span class="cocf">$<input id="rh-a{n}" type="text" inputmode="decimal" autocomplete="off" maxlength="8" placeholder="0"></span></label><span class="rhq">{quick}</span>' if kind == "y"
                                                      else f"<strong>{e(what)}: {word}</strong>") + f'<span class="fine" style="display:block">{e(why)}{more if "Amazon" in what else ""}</span></li>'
        for n, (what, kind, word, why) in enumerate(got))
    _, last, _, over = b.bonus_last_day()
    late = f'<p class="fine">The last day we have read for joining on this offer was {e(last)}; no new one is posted yet.</p>' if over else ""
    import extras_need
    return (f'{extras_code.STYLE}{extras_need.STYLE}{STYLE}<div class="coc nd rh" id="rh"><div id="rh-in" hidden><fieldset><legend>Spend {spend} in {window}, get {now}: would your own shopping do it?</legend><p class="fine">New members only. Count online orders you would open from Rakuten, before tax and shipping.</p><div class="ndt">{ticks}</div></fieldset><ul>{lines}</ul></div>'
            f'<div class="cocout" aria-live="polite"><p class="coch"><strong id="rh-h"></strong></p><p id="rh-s"></p></div><p class="fine">Joined through a member&#x27;s link a few days ago? Your {window} began that day. With an older account there is no bonus.</p>{late}{join}</div><script>{b.served(JS.replace("__DATA__", json.dumps(data))).strip()}</script>')


def _sentences(b):
    """One sentence on the home page (after the one on a bonus without a bank account) and one on the Rakuten hub (under its first paragraph)."""
    now, done = b.live_tokens("{{rkbonus:now}}", SLUG), 0
    f, words = b.OUT / "index.html", "New to Rakuten? See whether"
    page = f.read_text()
    if words not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*See which sign-up bonuses are left</a>\.', page, re.S)):
        page = page[:m.end()] + f' {words} <a href="{b.BASE}{SLUG}/" style="color:inherit">what you buy anyway is enough for the {now} bonus</a>.' + page[m.end():]
        f.write_text(page)
    done += words in page
    f, words = b.OUT / "rakuten" / "index.html", "Before you join: tick"
    page = f.read_text()
    if words not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*</p>', page, re.S)):
        page = page[:m.end()] + f'<p>{words} what you will buy anyway and see <a href="{b.BASE}{SLUG}/">whether it is enough for the {now} bonus</a>.</p>' + page[m.end():]
        f.write_text(page)
    return done + (words in page)


def place():
    b = x._b()
    f = b.OUT / SLUG / "index.html"
    if not (ON and f.exists()):
        return "off"
    page = f.read_text()
    line = r'(<p class="disclosure">.*?</p>)?'
    top = re.search(r'(<p class="meta">.*?</p>)(<div class="answer">.*?</div>)' + line + r'(<p class="minicta[^"]*">.*?</p>)', page, re.S)
    if not top or 'id="rh"' in page:
        return "NOT PLACED: the top of the page is not as expected"
    meta, answer, how, join = (g or "" for g in top.groups())
    f.write_text(page[:top.start()] + f'<div class="cocfirst">{meta}{answer}{box(b, join.replace(chr(34) + "top" + chr(34), chr(34) + "reach" + chr(34)))}</div>{how}' + page[top.end():])
    return f"box on the page, {len(rows(b))} things to tick, a sentence on {_sentences(b) if HOME_ON else 0} pages that lead to it"
