"""The box after the press: what brings the $50 (owner 2026-12-28).

Without $50 of orders there is no bonus. Somebody who pressed a Rakuten
button and still has (or comes back to) our page reads what counts, their own last day, and three stores for things people buy anyway.
The button and its jump stay as they are. On a computer the program opens in a new tab, except on the pages in SAME_TAB: there, and on every phone,
the box is there when the person comes back. Since the evening of December 28 also on the join pages, and in fewer words: nobody had seen it by then.
A press in the phone bar puts it under the page's own Rakuten button nearest to where the reader was, and the page moves there, up or down (2027-01-01: since the bar comes only
once the first button is out of sight, the box under that first button stood unseen far above). What is kept of a press is the place of the button on the page, not its
number: a look-up adds a button, it is gone when a phone loads the page anew, and the box then stood under another one. The page moves just far enough to show all of it. Where a phone bar
exists, 104 px stay free for it (its height at 320 px) even while it is hidden: it comes as soon as the button is out of sight.
Rates come from the morning's reading, what earns nothing from research/store-terms.csv; a store without both is left out, and without a store there is no question.
A phone can keep the last day too since December 29 (extras_lastday.py): counted joined_send and joined_calendar with where = box.
Counted: joined_panel (only once it is on the screen), joined_pick (store "another" = the list of all stores), joined_calendar, joined_whatcounts.
First look January 4, verdict January 11: of the first 20 boxes seen, kept at 3 people who choose something, dropped at 0. Undo: ON = False."""
import csv
import json
import re

import extras_lastday
import extras_tools as x

ON = True
FILE = "first-order.js"
SKIP = set()   # pages without the box
SAME_TAB = set("""home how-to-sign-up-for-rakuten is-rakuten-free is-the-rakuten-50-bonus-real is-there-a-rakuten-referral-code offers rakuten rakuten-50-bonus-how-it-works
rakuten-amex-points-instead-of-cash rakuten-apple-cash-back-how-it-works rakuten-banana-republic-cash-back-how-it-works rakuten-best-buy-cash-back-how-it-works
rakuten-black-friday-cash-back-2026 rakuten-bloomingdales-cash-back-how-it-works rakuten-bose-cash-back-how-it-works rakuten-cash-back-rate-changes-today
rakuten-cash-back-rates-today-by-store rakuten-chewy-cash-back-how-it-works rakuten-columbia-cash-back-how-it-works rakuten-costco-cash-back-how-it-works
rakuten-cyber-monday-cash-back-2026 rakuten-dicks-sporting-goods-cash-back-how-it-works rakuten-dyson-cash-back-how-it-works rakuten-electronics-cash-back-today
rakuten-expedia-booking-com-cash-back rakuten-forgot-to-activate-cash-back rakuten-gap-cash-back-how-it-works rakuten-gift-cards-cash-back
rakuten-handbags-and-accessories-cash-back-today rakuten-holiday-big-deal-reveal-part-2-2026 rakuten-home-depot-cash-back-how-it-works
rakuten-in-store-cash-back-how-it-works rakuten-jcpenney-cash-back-how-it-works rakuten-kohls-cash-back-how-it-works rakuten-laptop-cash-back-dell-hp-lenovo
rakuten-lululemon-cash-back-how-it-works rakuten-macys-cash-back-how-it-works rakuten-michaels-cash-back-how-it-works rakuten-missing-cash-back-what-to-do
rakuten-neiman-marcus-cash-back-how-it-works rakuten-newegg-cash-back-how-it-works rakuten-nordstrom-cash-back-how-it-works rakuten-office-depot-cash-back-how-it-works
rakuten-patagonia-cash-back-how-it-works rakuten-pet-store-rates-chewy-petco-petsmart-this-week rakuten-petsmart-cash-back-how-it-works
rakuten-pottery-barn-cash-back-how-it-works rakuten-rate-history rakuten-rates-after-cyber-monday-2026 rakuten-ray-ban-cash-back-how-it-works
rakuten-ray-ban-oakley-meta-glasses-cash-back rakuten-saks-fifth-avenue-cash-back-how-it-works rakuten-sams-club-cash-back-how-it-works
rakuten-samsung-cash-back-how-it-works rakuten-shoe-store-rates-cyber-monday-2026 rakuten-sign-up-bonus-as-amex-points rakuten-stack-with-credit-card-rewards
rakuten-staples-cash-back-how-it-works rakuten-target-cash-back-how-it-works rakuten-travel-site-rates-thanksgiving-week-2026 rakuten-ulta-cash-back-how-it-works
rakuten-victorias-secret-cash-back-how-it-works rakuten-vs-befrugal-rates-today rakuten-vs-capital-one-shopping rakuten-vs-paypal-honey
rakuten-walmart-cash-back-how-it-works when-does-the-rakuten-50-bonus-offer-end""".split())   # pages where a Rakuten button never opens a new tab
PICKS = [("Contact lenses", "1-800 Contacts"), ("Pet food", "Chewy"), ("Vitamins", "iHerb")]

JS = r"""(function(){
var O=__DATA__,D=document,W=window,K="wtf_joinpress";
function last(t){var d=new Date(t);d.setDate(d.getDate()+O.days-1);return d}
function ymd(d){return ""+d.getFullYear()+("0"+(d.getMonth()+1)).slice(-2)+("0"+d.getDate()).slice(-2)}
function count(n,v){if(W.gtag)W.gtag("event",n,v||{})}
function add(d,n){var r=new Date(d);r.setDate(r.getDate()+n);return r}
function ics(d){function ev(i,a,s){return["BEGIN:VEVENT","UID:"+i+ymd(d)+"@itsworththefee.com","DTSTAMP:"+ymd(new Date())+"T000000Z","DTSTART;VALUE=DATE:"+ymd(a),"DTEND;VALUE=DATE:"+ymd(add(a,1)),"SUMMARY:"+s,"END:VEVENT"]}
return["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Worth the Fee//First order//EN"].concat(ev("warn",add(d,-14),"Rakuten: 14 days left for "+O.spend+" of orders"),ev("last",d,"Rakuten: last day for "+O.spend+" of orders"),["END:VCALENDAR",""]).join("\r\n")}
function el(t,s){var e=D.createElement(t);if(s)e.textContent=s;return e}
function fine(){return W.matchMedia&&W.matchMedia("(hover:hover) and (pointer:fine)").matches}
function near(y,a){var k=[].filter.call(D.querySelectorAll('main a[data-go="rakuten"]'),function(k){return k.offsetWidth}),f=function(k){return Math.abs(k.getBoundingClientRect().top+W.pageYOffset-y)};return k.sort(function(i,j){return f(i)-f(j)})[0]||a}
function spot(a){return W.pageYOffset+(a.closest("main")?a.getBoundingClientRect().top:W.innerHeight/2)}
function show(a,t){if(D.getElementById("firstorder-next"))return;
var d=last(t),day=d.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"}),b=el("section"),l=el("ol");
b.id="firstorder-next";b.setAttribute("aria-label","After you join Rakuten");b.style.cssText="border:2px solid var(--line);border-radius:12px;padding:14px 16px;margin:14px 0;font-size:16px;line-height:1.5;text-align:left";
var now=new Date(),same=ymd(now)===ymd(new Date(t)),on=same?"today":"on "+new Date(t).toLocaleDateString("en-US",{month:"long",day:"numeric"});
b.appendChild(el("strong","Joined Rakuten? Your "+O.bonus+" still needs "+O.spend+" of orders. If you joined "+on+", your last day is "+day+"."));
["Find "+(W.wtfStore||"the store")+" on Rakuten, open it from there, then fill the cart.",
"Only items that earn cash back count. To be safe, reach "+O.spend+" without tax and shipping. Smaller orders add up; returned ones do not count."].forEach(function(s){l.appendChild(el("li",s))});b.appendChild(l);
if(O.picks.length){var q=el("p","What do you need to buy anyway? "),o=el("p");o.setAttribute("aria-live","polite");O.picks.forEach(function(p){var k=el("button",p[0]);k.type="button";k.style.cssText="margin:4px 6px 4px 0;padding:10px 14px;font:inherit;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;cursor:pointer";
k.addEventListener("click",function(){o.textContent="On Rakuten, search for "+p[1]+" and open it from there. Rakuten showed "+p[2]+" there on "+O.read+". Not everything counts: "+p[3]+".";count("joined_pick",{store:p[1]})});q.appendChild(k)});
var h=el("a","Another store");h.href=O.base+"rakuten-cash-back-rates-today-by-store/";h.style.cssText="display:inline-block;margin:4px 6px 4px 0;padding:10px 0";h.addEventListener("click",function(){count("joined_pick",{store:"another"})});q.appendChild(h);b.appendChild(q);b.appendChild(o)}
var w=el("a","What counts, in full");w.href=O.base+"rakuten-bonus-qualifying-purchase-what-counts/";w.addEventListener("click",function(){count("joined_whatcounts")});
if(fine()){var c=el("a","Put the last day in my calendar");c.href=URL.createObjectURL(new Blob([ics(d)],{type:"text/calendar"}));c.download="rakuten-last-day.ics";c.addEventListener("click",function(){count("joined_calendar")});b.appendChild(c);b.appendChild(D.createTextNode(" \u00b7 "))}else if(O.keep){var kp=wtfKeep(O.keep,d,new Date(t),"box");if(kp)b.appendChild(kp)}
b.appendChild(w);
if(!O.by||ymd(now)<=O.by){var z=el("p","Not finished joining? Press the button above again."+(O.by?" The last day for this offer is "+O.last+".":""));z.style.margin="12px 0 0";b.appendChild(z)}
var m=a,p=m.closest("p,div")||m,tip=p.nextElementSibling;
p.insertAdjacentElement("afterend",b);if(tip&&tip.matches("p.fine.firstorder"))tip.style.display="none";
setTimeout(function(){var r=b.getBoundingClientRect(),jb=D.querySelector(".joinbar"),d=Math.min(r.bottom-W.innerHeight+16+(jb?104:0),r.top-80);if(d>0||r.top<80)W.scrollBy({top:d,behavior:"instant"})},80);
if(W.IntersectionObserver){var io=new IntersectionObserver(function(v){if(v.some(function(q){return q.isIntersecting})){io.disconnect();count("joined_panel")}},{threshold:.4});io.observe(b)}else count("joined_panel")}
D.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[data-go="rakuten"]');if(!a)return;var t=Date.now(),y=spot(a);
try{sessionStorage.setItem(K,JSON.stringify([t,location.pathname,y]))}catch(z){}
if(fine()&&!D.querySelector("script[data-same-tab]")){a.target="_blank";a.rel="sponsored nofollow noopener";setTimeout(function(){show(near(y,a),t)},400)}},true);
var tz="";try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||""}catch(z){}
if(/^America\/(Toronto|Montreal|Vancouver|Edmonton|Winnipeg|Halifax|Regina|St_Johns|Moncton|Glace_Bay|Goose_Bay|Thunder_Bay|Swift_Current|Creston|Dawson_Creek|Fort_Nelson|Whitehorse|Yellowknife|Iqaluit)$/.test(tz)&&/rakuten|cash-back/.test(location.pathname)){var h1=D.querySelector("main h1");
if(h1){var ca=el("p");ca.id="from-canada";ca.style.cssText="border:2px solid var(--line);border-radius:12px;padding:12px 16px;margin:14px 0;font-size:16px;line-height:1.5";ca.appendChild(el("strong","Reading from Canada? "));
ca.appendChild(D.createTextNode("The rates on this page are read on the US sites, and Rakuten's "+O.bonus+" bonus is for people in the 50 states or D.C. Canada has a Rakuten site of its own, rakuten.ca. We do not read its rates and have no link there."));
var mt=h1.nextElementSibling;(mt&&mt.matches("p.meta")?mt:h1).insertAdjacentElement("afterend",ca)}}
W.addEventListener("pageshow",function(){var v;try{v=JSON.parse(sessionStorage.getItem(K))}catch(z){}if(!v||v[1]!==location.pathname)return;var a=near(v[2]);if(a)show(a,v[0])});
})();
"""


def _data(b):
    m = re.search(r"offered \$(\d+) to a new member who joins through a member's link and spends \$(\d+) on qualifying purchases within (\d+) days", b.LINKS.get("rakuten", {}).get("top", ""))
    if not m:
        return None
    import datetime as dt
    import extras_newyear as ny
    last = re.search(r"last day to join on this offer is ([A-Z][a-z]+ \d+), (\d{4})", b.LINKS["rakuten"]["top"])
    by = f"{dt.datetime.strptime(' '.join(last.groups()), '%B %d %Y'):%Y%m%d}" if last else ""
    rates = {s[0]: s for s in json.loads((b.OUT / "data" / "search.json").read_text())["stores"]}
    by_name = {s[1]: s[3] for s in rates.values()}
    terms = {r["store"]: r["short"] for r in csv.DictReader(open(b.ROOT / "research" / "store-terms.csv"))}
    picks = [[what, s, re.sub(r"^Up", "up", by_name[s]), terms[s]] for what, s in PICKS if by_name.get(s) not in (None, "", "None") and terms.get(s)]
    return {"bonus": "$" + m[1], "spend": "$" + m[2], "days": int(m[3]), "read": ny._long(b.RATE_DAY), "base": b.BASE, "picks": picks, "by": by, "last": last[1] if last else "",
            "keep": extras_lastday.data(b)}   # on a phone: the day in the calendar, or sent to oneself (2026-12-29)


def place():
    b = x._b()
    d = _data(b) if ON else None
    if not d:
        return "off"
    (b.OUT / FILE).write_text(b.served((extras_lastday.KEEP if d["keep"] else "") + JS.replace("__DATA__", json.dumps(d, ensure_ascii=False))))
    n = same = 0
    for f in [b.OUT / "index.html", *b.OUT.glob("*/index.html")]:
        slug = "" if f.parent == b.OUT else f.parent.name
        page = f.read_text()
        # 2027-01-01: on 23 card pages the Rakuten button comes from a script (extras_reasons.py); the box after a press never came there
        if slug in SKIP or not re.search(r'data-go="rakuten"|\'data-go\', ?"rakuten"', page) or "</body>" not in page:
            continue
        keep = (slug or "home") in SAME_TAB
        page = page[:page.rindex("</body>")] + f'<script defer src="{b.BASE}{FILE}"{" data-same-tab" if keep else ""}></script>' + page[page.rindex("</body>"):]
        f.write_text(page)
        n, same = n + 1, same + keep
    return f"box after the press on {n} pages ({same} of them only when the person comes back), {len(d['picks'])} stores named"
