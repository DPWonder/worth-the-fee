"""The cash back button for any browser: /cash-back-button/ (owner 2026-12-27).

A bookmark a shopper presses while standing in a shop. It opens our page in a new tab with that shop's Rakuten rate of the morning, BeFrugal's
beside it, and the join box. No extension, no account; the shop's host name stands
behind a # and never leaves the browser; it is wiped from the address before Analytics starts (an unknown site is counted as "not read"). People who lose Honey in Firefox on December 30 are the
first who may want it. The same look-up answers a typed store name, so it works on a phone.
  place()   after the pages are written: the box above the answer, one sentence on the home page
Undo: HOME_ON = False takes the sentence, ON = False the box; the whole page: delete content/cash-back-button.md."""
import html
import json
import re

import extras_code
import extras_tools as x

SLUG = "cash-back-button"
ON = HOME_ON = True
FIRST = "nike"
HOME_WORDS = "In a shop right now?"

# The rates are those of the shops' US sites: an address that ends in another country's letters gets no answer.
# Host names that are not the store's name. The key is the part before .com (two parts where a store lives on another's domain).
HOSTS = {
    "abercrombie": "abercrombie-and-fitch", "academy": "academy-sports", "ae": "american-eagle", "att": "at-and-t", "basspro": "bass-pro-shops",
    "blinds": "blinds-com", "booking": "booking-com", "bobbibrowncosmetics": "bobbi-brown", "hotels": "hotels-com", "giftcards": "giftcards-com", "trip": "trip-com",
    "hm": "h-and-m", "hrblock": "h-and-r-block", "elfcosmetics": "e-l-f-cosmetics", "nationalcar": "national-car-rental", "pcrichard": "p-c-richard-and-son",
    "childrensplace": "the-childrens-place", "containerstore": "the-container-store", "vitaminshoppe": "the-vitamin-shoppe", "whbm": "white-house-black-market",
    "levi": "levis", "awaytravel": "away", "stanley1913": "stanley", "parachutehome": "parachute", "windsorstore": "windsor", "nectarsleep": "nectar",
    "dreamcloudsleep": "dreamcloud", "carawayhome": "caraway", "ashleyfurniture": "ashley", "bodenusa": "boden", "lancomeusa": "lancome", "paramountplus": "paramount",
    "peacocktv": "peacock", "wyndhamhotels": "wyndham", "disneystore": "disney-store", "shopdisney": "disney-store", "keenfootwear": "keen", "clarksusa": "clarks",
    "kiplingusa": "kipling", "tartecosmetics": "tarte", "narscosmetics": "nars", "vionicshoes": "vionic", "dickssportinggoods": "dicks-sporting-goods",
    "raymourflanigan": "raymour-and-flanigan", "southwest": "southwest-airlines", "gapfactory": "gap-factory",
    "bananarepublic.gap": "banana-republic", "oldnavy.gap": "old-navy", "athleta.gap": "athleta", "bananarepublicfactory.gapfactory": "banana-republic-factory",
    "factory.jcrew": "j-crew-factory", "store.nba": "nba-store", "direct.playstation": "playstation-direct", "turbotax.intuit": "turbotax", "gifts.harryanddavid": "harry-and-david",
    "vacations.jetblue": "jetblue-vacations", "jetbluevacations": "jetblue-vacations"}

MARK = "javascript:(()=>{window.open('%s%s/#shop='+encodeURIComponent(location.hostname),'_blank','noopener,noreferrer')})()"

JS = r"""(function(){var U=/[?&#]shop=([^&#]*)/.exec(location.search+location.hash);if(U)try{history.replaceState(null,"",location.pathname)}catch(z){}
var d=document,F=JSON.parse(d.getElementById("cbb-f").textContent),q=d.getElementById("cbb-q"),o=d.getElementById("cbb-out"),m=d.getElementById("cbb-msg"),I={},NM=[];
function k(t){return t.toLowerCase().replace(/&/g,"and").replace(/[^a-z0-9]/g,"")}
function e(t){return t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/"/g,"&quot;")}
function put(a,s){a=k(a);if(a&&!I[a])I[a]=s}
Object.keys(F.s).forEach(function(s){var n=F.s[s][0];put(s,s);put(n,s);put(s.replace(/-and-/g,"-"),s);put(s.replace(/^the-/,""),s);NM.push(n)});
window.cbbHost=function(h){h=h.toLowerCase().replace(/^https?:\/\//,"").split(/[\/?#:]/)[0].replace(/^www\d?\./,"");var p=h.split(".");if(p.length<2)return null;var z=p.pop();if(z.length===2&&!/^(co|us|io|me|tv|ai)$/.test(z)||p[p.length-1]==="com")return null;
var b=p[p.length-1].replace(/-/g,""),t=p.length>1?p[p.length-2].replace(/-/g,"")+"."+b:"";return F.h[t]||F.h[b]||I[k(b)]||null};
function find(t){return /\.[a-z]{2,}/i.test(t)&&!I[k(t)]?cbbHost(t.trim()):I[k(t)]||null}
window.cbbSay=function(s){var v=F.s[s],r=v[2],f=v[3],h,p;
if(!r)h="We have no Rakuten rate for "+e(v[0])+" from this morning.";
else if(r==="None")h="Rakuten shows no cash back at "+e(v[0])+" today.";
else h="Rakuten pays "+e(r.replace(/^Up/,"up"))+" at "+e(v[0])+" today.";
p="Read "+F.day+".";if(/^up/i.test(r))p+=" With \u201cup to\u201d, some items pay less.";
if(f&&f!=="None")p+=" BeFrugal showed "+e(f.replace(/^Up/,"up"))+".";
if(r&&r!=="None")p+=" Start the order at Rakuten: this page does not switch cash back on.";
return '<p class="coch"><strong>'+h+"</strong></p><p>"+p+' <a href="'+F.base+v[1]+'">'+(v[1]===F.all?"All stores today":"What earns nothing at "+e(v[0]))+"</a>.</p>"};
function tell(n,v){function f(){if(window.gtag)gtag("event",n,v)}if(window.gtag)f();else d.addEventListener("DOMContentLoaded",f)}
var was=null;
function draw(s){if(s===was&&!o.hidden)return;was=s;o.innerHTML=cbbSay(s);o.hidden=false;m.hidden=true}
function go(how){var s=find(q.value);if(!q.value.trim())return;if(s)draw(s);else{was=null;o.hidden=true;m.hidden=false}if(s){if(how)tell("button_use",{store:F.s[s][0],how:how})}
else{m.textContent="We do not read that shop. Look for it at Rakuten itself, or type another name.";if(how)tell("button_use",{store:"not read",how:how})}}
var l=d.getElementById("cbb-names");NM.sort().forEach(function(n){var p=d.createElement("option");p.value=n;l.appendChild(p)});
d.getElementById("cbb-in").hidden=false;
if(U){try{var h=decodeURIComponent(U[1]).slice(0,120),s=cbbHost(h);q.value=s?F.s[s][0]:h.replace(/^www\./,"").replace(/[^\w.\-]/g,"");go("press")}catch(z){}}
q.addEventListener("input",function(){var s=find(q.value);if(s)draw(s)});q.addEventListener("change",function(){go("typed")});q.addEventListener("focus",function(){q.select()});q.addEventListener("keydown",function(ev){if(ev.key==="Enter"){ev.preventDefault();q.blur()}});
var b=d.getElementById("cbb-mark");b.addEventListener("click",function(ev){ev.preventDefault();d.getElementById("cbb-how").hidden=false});b.addEventListener("dragend",function(){if(window.gtag)gtag("event","button_drag",{})});
})();"""


def _stores(b):
    f = b.OUT / "data" / "search.json"
    return {s[0]: [s[1], s[2].lstrip("/"), s[3], s[4]] for s in json.loads(f.read_text())["stores"]}


def box(b, join):
    import extras_newyear as ny
    st = _stores(b)
    day, v = ny._long(b.RATE_DAY), st[FIRST]
    allp = "rakuten-cash-back-rates-today-by-store/"
    low = lambda t: re.sub(r"^Up", "up", t)
    e = lambda t: html.escape(t, False)
    h = f"Rakuten pays {e(low(v[2]))} at {e(v[0])} today." if v[2] not in ("", "None") else f"Rakuten shows no cash back at {e(v[0])} today."
    first = (f'<p class="coch"><strong>{h}</strong></p><p>Read {day}. Type another shop to see its rate.</p>')
    data = {"s": st, "h": {k: s for k, s in HOSTS.items() if s in st}, "day": day, "base": b.BASE, "all": allp}
    mark = html.escape(MARK % (b.SITE if hasattr(b, "SITE") and str(b.SITE).startswith("http") else "https://itsworththefee.com/", SLUG), quote=True)
    return (f'{extras_code.STYLE}<style>.cbb-ph{{display:none}}@media (max-width:760px),(hover:none) and (pointer:coarse){{.cbb-pc{{display:none!important}}.cbb-ph{{display:inline}}}}</style><div class="coc" id="cbb"><p class="cbb-pc" style="margin:0 0 6px"><a class="btn" id="cbb-mark" href="{mark}" draggable="true" rel="nofollow" '
            'style="cursor:grab">Cash back here?</a></p><p class="cbb-pc" style="margin:0 0 12px" id="cbb-tip"><strong>On a computer:</strong> drag this button up to your bookmarks bar. Then press it in any shop.</p>'
            '<p class="cbb-pc" id="cbb-how" role="status" hidden>Drag it instead of pressing it here. No bookmarks bar in sight? Press Ctrl+Shift+B, or Cmd+Shift+B on a Mac.</p>'
            '<div id="cbb-in" hidden><label class="coclab" for="cbb-q"><span class="cbb-ph">Which shop are you in? Type its name</span><span class="cbb-pc">Or type the shop</span></label>'
            '<span class="cocf" style="margin:0 0 10px"><input id="cbb-q" type="text" list="cbb-names" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done" '
            f'placeholder="Nike, or nike.com" value="{html.escape(v[0])}"></span></div><datalist id="cbb-names"></datalist><p id="cbb-msg" role="status" hidden></p>'
            f'<div class="cocout" id="cbb-out" aria-live="polite">{first}</div>{join}</div>'
            f'<script type="application/json" id="cbb-f">{json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'
            f'<script>{b.served(JS).strip()}</script>')


def _home(b):
    f = b.OUT / "index.html"
    if not (HOME_ON and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return False
    page = f.read_text()
    if HOME_WORDS not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*Promo code in hand\?(?:(?!</p>).)*(?=</p>)', page, re.S)):
        page = page[:m.end()] + f' {HOME_WORDS} <a href="{b.BASE}{SLUG}/" style="color:inherit">Type its name and see its cash back rate</a>; on a computer, one button does it.' + page[m.end():]
        f.write_text(page)
    return HOME_WORDS in page


def place():
    b = x._b()
    f = b.OUT / SLUG / "index.html"
    if not f.exists():
        return "no page"
    page, done = f.read_text(), 0
    line = r'(<p class="disclosure">.*?</p>)?'
    top = re.search(r'(<p class="meta">.*?</p>)' + line + r'(<div class="answer">.*?</div>)' + line + r'(<p class="minicta[^"]*">.*?</p>)?', page, re.S)
    if ON and top and 'id="cbb"' not in page:
        meta, before, answer, behind, join = (g or "" for g in top.groups())
        join = join.replace('data-pos="top"', 'data-pos="button"')
        f.write_text(page[:top.start()] + f'<div class="cocfirst">{meta}{answer}{box(b, join)}</div>{before}{behind}' + page[top.end():])
        done = 1
    return f"box on {done} page, sentence on the home page: {'yes' if _home(b) else 'no'}"
