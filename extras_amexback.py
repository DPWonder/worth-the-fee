"""The box after a press on an Amex button (owner 2026-12-29).

The button opens on the Platinum Card, $895 a year. Somebody who comes back from there without applying reads, under the button they pressed, what
the same link also leads to: the Gold Card and Blue Cash Everyday, with what each asks for, what it showed when a person last read it, and who should
leave it. Nothing changes before the press: no word, no button and no first screen of any page. Beside a cash back button, also one
that a box of the page draws in the browser, it never shows.
The amounts and days come from research/amex-link-offers.csv; without a reading of a card its line is left out, without any line there is no box.
Counted: amex_back (once, when it is on the screen), amex_back_card (which card's page was opened from it), and referral_click at position "back".
First look January 5, verdict January 12: kept at 2 presses or card pages opened, dropped at 0 with 10 boxes seen. Undo: ON = False."""
import json

import extras_tools as x

ON = True
FILE = "amex-back.js"
GOLD, EVERYDAY = "Gold Card", "Blue Cash Everyday Card"
ELSEWHERE = ("$200", "$250", "2026-12-29")   # Doctor of Credit's list, by hand: beside our $200 it names $250 for the same $2,000 of purchases

JS = r"""(function(){
var O=__DATA__,D=document,W=window,K="wtf_amexback";
function count(n,v){if(W.gtag)W.gtag("event",n,v||{})}
function el(t,s){var e=D.createElement(t);if(s)e.textContent=s;return e}
function all(){return[].slice.call(D.querySelectorAll('a[data-go="amex"]'))}
function show(a){if(D.getElementById("amex-back")||D.querySelector('a[data-go="rakuten"],a[data-go="befrugal"]'))return;
var b=el("section"),l=el("ul");b.id="amex-back";b.setAttribute("aria-label","Other cards behind the same link");
b.style.cssText="border:2px solid var(--line);border-radius:12px;padding:14px 16px;margin:14px 0;font-size:16px;line-height:1.5;text-align:left";
b.appendChild(el("strong",O.head));l.style.margin="10px 0";
O.cards.forEach(function(c){var i=el("li");i.appendChild(el("b",c[0]+": "));i.appendChild(D.createTextNode(c[1]+" "));var k=el("a",c[2]);k.href=c[3];
k.addEventListener("click",function(){count("amex_back_card",{card:c[0]})});if(k.pathname!==location.pathname)i.appendChild(k);l.appendChild(i)});b.appendChild(l);
b.appendChild(el("p",O.how));
var p=el("p"),g=el("a",O.button);g.className="btn small";g.style.padding="12px 18px";g.rel="sponsored nofollow";g.href=a.getAttribute("href");g.setAttribute("data-go","amex");g.setAttribute("data-pos","back");p.appendChild(g);b.appendChild(p);
var f=el("p",O.fine);f.className="fine";b.appendChild(f);
var m=a.closest("main")?a:[].filter.call(D.querySelectorAll('main a[data-go="amex"]'),function(k){return k.offsetWidth})[0]||a,q=m.closest(".amexjoin")||m.closest("p,div")||m;
q.insertAdjacentElement("afterend",b);
setTimeout(function(){var r=b.getBoundingClientRect(),d=Math.min(r.bottom-W.innerHeight+16,r.top-80);if(d>0)W.scrollBy({top:d,behavior:"instant"})},80);
if(W.IntersectionObserver){var io=new IntersectionObserver(function(v){if(v.some(function(z){return z.isIntersecting})){io.disconnect();count("amex_back")}},{threshold:.4});io.observe(b)}else count("amex_back")}
D.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[data-go="amex"]');if(!a||a.closest("#amex-back"))return;
try{sessionStorage.setItem(K,JSON.stringify([location.pathname,all().indexOf(a)]))}catch(z){}},true);
W.addEventListener("pageshow",function(){var v;try{v=JSON.parse(sessionStorage.getItem(K))}catch(z){}if(!v||v[0]!==location.pathname)return;var a=all()[v[1]]||all()[0];if(a)show(a)});
})();
"""


def _data(b):
    seen = b.amex_link_offers()
    cards = []
    if GOLD in seen and seen[GOLD][1]:
        n, need, day = seen[GOLD]
        cards.append([GOLD, f"$325 a year. As high as {n} points after {need}, read {b.amex_day(day)}. Leave it if you would not keep a card at that fee.",
                      "The Gold offer, in full", f"{b.BASE}{b.AMEX_GOLD}/"])
    if EVERYDAY in seen and seen[EVERYDAY][1]:
        n, need, day = seen[EVERYDAY]
        more = f" Doctor of Credit's list named {ELSEWHERE[1]} elsewhere for the same spending on {b.amex_day(ELSEWHERE[2])}." if n == ELSEWHERE[0] else ""
        cards.append(["Blue Cash Everyday", f"no annual fee. As high as {n} back after {need}, read {b.amex_day(day)}.{more} Leave it if you carry a balance.",
                      "What it pays, and on what", f"{b.BASE}{b.AMEX_NO_FEE}/"])
    if not cards:
        return None
    return {"head": "Not the Platinum? The same link also leads to cards that cost less.", "cards": cards,
            "how": "At Amex, press \u201cView Cards with Referral Offers\u201d and choose the card there. Amex shows your own number before you accept; it can be lower, or none if you had that card before.",
            "button": "See the other cards at Amex", "fine": "Referral link: we earn points if you are approved, for any of these cards. This is information, not financial advice."}


def place():
    b = x._b()
    d = _data(b) if ON and "amex" in b.LINKS and "amex" not in getattr(b, "LINK_DOWN", {}) else None
    if not d:
        return "off"
    (b.OUT / FILE).write_text(b.served(JS.replace("__DATA__", json.dumps(d, ensure_ascii=False))))
    n = left = 0
    for f in sorted(b.OUT.glob("*/index.html")):
        page = f.read_text()
        if 'data-go="amex"' not in page or "</body>" not in page:
            continue
        if 'data-go="rakuten"' in page or 'data-go="befrugal"' in page:
            left += 1
            continue
        i = page.rindex("</body>")
        f.write_text(page[:i] + f'<script defer src="{b.BASE}{FILE}"></script>' + page[i:])
        n += 1
    return f"box after the press on {n} card pages (not where a box of the page draws a cash back button); {left} with such a button left as they are"
