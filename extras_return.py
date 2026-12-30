"""Sent something back? What is left of the cash back and of the new-member bonus: the box of /rakuten-cash-back-if-you-return-a-gift/ (owner 2026-12-30).

People type "partial refund ... affect my rakuten" and "clawed back cashback after partial return" into Bing (weeks to December 18 and 25), and the first weeks of January are the
weeks of returns. The page told the rules; the reader's own sum was left to the reader. Three fields: the order, what goes back, the rate the order earned.
Rules as read at Rakuten on December 30, 2026: rewards are paid on the net purchase, returns left out (terms, 7.1); "Full returns or partial returns may void Cash Back" (help page
on cash back that was not earned). So both ends are said, never one sum as a promise. The bonus line only with the tick; the spend comes from {{rkbonus:spend}}.
Nothing is sent or stored; counted once as calculator_use, card "return". Hidden without JavaScript: the page's own table has two worked orders. Undo: ON = False."""
import json
import re

import extras_code
import extras_tools as x

SLUG = "rakuten-cash-back-if-you-return-a-gift"
ON = True

JS = r"""(function(){var O=__DATA__,d=document,b=d.getElementById("rt"),g=function(i){return d.getElementById("rt-"+i)},o=g("o"),r=g("r"),p=g("p"),n=g("n"),h=g("h"),s=g("s"),w=g("w"),seen;
function num(e){var t=e.value.replace(/[$%,\s]/g,"");return /^\d*\.?\d+$|^\d+\.$/.test(t)?parseFloat(t):NaN}
function usd(c){return"$"+(c%100?(c/100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g,","):(c/100).toLocaleString("en-US"))}
function put(a,c,e){if(h.textContent!==a)h.textContent=a;s.textContent=c||"";w.textContent=e||"";w.hidden=!e}
function go(){var a=num(o),c=num(r),q=num(p);if(!(a>0&&a<1e6)||!(c>=0)||!(q>0&&q<=100))return put("Fill in the three fields.","Use the price of the items, without tax and shipping.");
a=Math.round(a*100);c=Math.round(c*100);if(c>a)return put("The part you send back cannot cost more than the order.");
var k=a-c,all=Math.round(a*q/100),left=Math.round(k*q/100),e="";
if(n.checked&&c)e=k>=O.spend*100?"The "+O.now+" bonus: "+usd(k)+" is left, which is not under $"+O.spend+". Whether Rakuten still counts an order after a return is not confirmed.":"The "+O.now+" bonus: "+(k?"with "+usd(k)+" left, this order alone is "+usd(O.spend*100-k)+" short of the $"+O.spend+".":"this order no longer counts toward the $"+O.spend+".")+" Smaller orders within your "+O.window+" add up, but whether a later one makes up for a return is not confirmed.";
if(!c)put(usd(all)+" of cash back, if nothing goes back.","",e);
else if(!k)put("$0: the "+usd(all)+" of cash back goes with the order.","Rakuten's help page says returned orders don't earn cash back.",e);
else put(usd(left)+" is left of "+usd(all)+", or nothing.","Rakuten's terms pay on what you keep. Its help page also says a partial return may void the cash back, and at some stores (Nike and HP) one returned item voids the whole order's. Check the store's terms on Rakuten before you send it back.",e);
if(!seen){seen=1;if(window.gtag)gtag("event","calculator_use",{card:"return",page_path:location.pathname})}}
b.hidden=false;[o,r,p].forEach(function(e){e.addEventListener("input",go)});n.addEventListener("change",go);go()})();"""

STYLE = ("<style>.rt{margin:18px 0}.rt[hidden]{display:none!important}.rtf{display:grid;grid-template-columns:repeat(auto-fit,minmax(8.5em,1fr));gap:12px;margin:10px 0 12px;align-items:end}.rt .rtn{display:flex;gap:10px;align-items:flex-start;min-height:44px;font-size:16px;line-height:1.4}"
         ".rt .rtn input{width:22px;height:22px;flex:0 0 22px;margin:0}#rt-w[hidden]{display:none}</style>")


def box(b):
    spend, window, now = b.live_tokens("{{rkbonus:spend}}|{{rkbonus:window}}|{{rkbonus:now}}", SLUG).split("|")
    data = {"spend": int(re.sub(r"\D", "", spend)), "window": window, "now": now}
    field = lambda i, label, before, after, hint: (
        f'<div><label class="coclab" for="rt-{i}">{label}</label><span class="cocf">{before}<input id="rt-{i}" type="text" inputmode="decimal" autocomplete="off" maxlength="9" placeholder="{hint}">{after}</span></div>')
    return (f'{extras_code.STYLE}{STYLE}<div class="coc rt" id="rt" role="group" aria-labelledby="rt-t" hidden><p id="rt-t"><strong>Sending something back? See what is left of your cash back</strong></p>'
            f'<div class="rtf">{field("o", "The whole order", "$", "", "120")}{field("r", "The part going back", "$", "", "40")}{field("p", "Rate the order earned", "", "%", "4")}</div>'
            f'<label class="rtn"><input id="rt-n" type="checkbox"><span>I joined Rakuten lately, and this order is for the {now} new-member bonus</span></label>'
            '<div class="cocout" aria-live="polite"><p class="coch"><strong id="rt-h"></strong></p><p id="rt-s"></p><p id="rt-w" hidden></p></div></div>'
            f'<script>{b.served(JS.replace("__DATA__", json.dumps(data))).strip()}</script>')


def place():
    b = x._b()
    f = b.OUT / SLUG / "index.html"
    if not (ON and f.exists()):
        return "off"
    page = f.read_text()
    m = re.search(r'<div class="answer">.*?</div>(?:<script>.*?</script>)*', page, re.S)
    if not m or 'id="rt"' in page:
        return "NOT PLACED: the top of the page is not as expected"
    f.write_text(page[:m.end()] + box(b) + page[m.end():])
    return "box under the short answer"
