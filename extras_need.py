"""A sign-up bonus without a bank account or a credit check: the box of /sign-up-bonus-no-bank-account-no-credit-check/ (owner 2026-12-28).

People ask assistants which bonus they can get without giving a bank account, a card or a credit check, and are told of offers that ended years ago. The box holds the five programs this
site follows. A visitor ticks what they will not give, and sees which bonuses are left, which we could not confirm and which fall away, each with the reason.
Everything a visitor can see is written here, once: the page holds every reason, and the script only sorts the five and shows the reasons that belong to the ticks. Without JavaScript the
answer for the three ticks the page opens with stands there.
  tokens(text, where)   {{need:sum}} in the page: the three bonuses paid in money, added up
  place()               after the pages are written: the box above the answer, and one sentence on the home page
OFFERS is typed by hand from each program's own terms, with the day they were read; Rakuten's amount, spending and window come from the morning's reading.
A press on the button in the box is referral_click with the position "need"; the first tick is calculator_use, card "need".
Undo: HOME_ON = False takes the sentence, ON = False the box; the whole page: delete content/sign-up-bonus-no-bank-account-no-credit-check.md."""
import html
import re
from pathlib import Path

import extras_code
import extras_tools as x

ROOT = Path(__file__).parent
SLUG = "sign-up-bonus-no-bank-account-no-credit-check"
ON = HOME_ON = True
ASKS = (("bank", "Bank account"), ("card", "Card number"), ("credit", "Credit check"), ("phone", "Phone number"), ("home", "Home address"), ("app", "App or extension"), ("buy", "An extra purchase"))
OPEN = ("bank", "card", "credit")   # the ticks the page opens with: its own question
# {key: (name, amount, money?, our page, what to do, when it pays, {what is asked: (y left, a not confirmed, n falls away; the reason)})}. Largest first.
OFFERS = {
    "cos": ("Capital One Shopping", "$80 in gift cards", 0, "capital-one-shopping-sign-up-bonus", "Join through a member's link, install its extension within 7 days and order for $10 or more within 30 days (21 on an iPhone).",
            "Added within 30 days after the last step.", {
                "bank": ("n", "Before you redeem, it may ask you to connect a card or a bank account."), "card": ("n", "Before you redeem, it may ask you to connect a card or a bank account."),
                "credit": ("y", "Its terms mention no credit check."), "phone": ("n", "It wants a U.S. phone number that no other account uses."),
                "home": ("y", "Its terms do not ask for a home address."), "app": ("n", "The bonus is for installing its extension."), "buy": ("n", "It asks for an order of $10 or more.")}),
    "rk": ("Rakuten", "", 50, "how-to-sign-up-for-rakuten", "", "", {
                "bank": ("y", "It pays by check or PayPal, not to a bank account."), "card": ("y", "It asks for a card only if you link one for offers in stores."),
                "credit": ("y", "Its terms mention no credit check."), "phone": ("a", "Its terms ask for an email address and a password; whether the join form wants a phone number is not confirmed."),
                "home": ("n", "Its terms ask for a mailing address before it pays; its help page asks for none if you take Amex or Bilt points."), "app": ("y", "This bonus needs no app and no extension."), "buy": ("n", "")}),
    "tcb": ("TopCashback", "$25", 25, "does-topcashback-have-a-sign-up-bonus", "Join from one of its two partner pages, not through a member's link, and earn $10 in cash back within 180 days: about $200 of orders at a store that pays 5%.",
            "Its bonus terms do not say when it is paid.", {
                "bank": ("y", "It also pays by PayPal, Venmo or gift card."), "card": ("a", "Whether it asks for a card is not confirmed."),
                "credit": ("a", "Whether its terms mention a credit check is not confirmed."), "phone": ("a", "Whether it asks for a phone number is not confirmed."),
                "home": ("a", "Whether it asks for a home address is not confirmed."), "app": ("y", "Its website works without the app."), "buy": ("n", "The cash back has to come from purchases.")}),
    "bf": ("BeFrugal", "$10", 10, "befrugal-sign-up-bonus-how-it-works", "Join through a member's link and earn $10 in cash back within 365 days: about $200 of orders at a store that pays 5%.",
           "Can be withdrawn 30 to 90 days after the purchase.", {
                "bank": ("y", "It also pays by PayPal, from one cent."), "card": ("y", "Its terms ask for no card."), "credit": ("y", "Its terms mention no credit check."),
                "phone": ("y", "It asks for a phone number only if you want Venmo or Zelle."), "home": ("y", "Its terms ask for an email address, not a home address; do not pick the check."),
                "app": ("y", "Its website works without the extension."), "buy": ("n", "The cash back has to come from purchases.")}),
    "fetch": ("Fetch", "1,000 to 2,000 points", 0, "does-fetch-have-a-sign-up-bonus", "Enter a member's code in the app before your first receipt, then photograph one.",
              "The points come with the receipt. Most rewards need 3,000.", {
                "bank": ("y", "Its points turn into gift cards."), "card": ("y", "Its FAQ says that no credit card is needed."), "credit": ("a", "Whether its terms mention a credit check is not confirmed."),
                "phone": ("a", "Whether it asks for a phone number is not confirmed."), "home": ("a", "Whether it asks for a home address is not confirmed."),
                "app": ("n", "It works only as an app on a phone."), "buy": ("y", "A receipt for something you bought anyway will do.")}),
}


def offers(b):
    """OFFERS with Rakuten's row filled from the newest reading of its refer-a-friend page."""
    now, spend, window = b.live_tokens("{{rkbonus:now}}|{{rkbonus:spend}}|{{rkbonus:window}}", SLUG).split("|")
    iso, last, _, over = b.bonus_last_day()
    name, _, _, page, _, pays, asks = OFFERS["rk"]
    do = f"Join through a member's link{f' by {last}' if last and not over else ''} and spend {spend} on qualifying purchases within {window}."
    if over:
        do += f" The last day we have read for this offer was {last}; no new one is posted yet."
    days = re.findall(r"by ([A-Z][a-z]+ \d+, \d{4})", b.payday_tokens("{{payday}}"))[:2]   # an order of today, confirmed in 3 weeks and in 14
    pays = f"For an order made today the money comes by {days[0]}" + (f", or by {days[1]} if the store takes long to confirm it." if len(set(days)) > 1 else ".")
    got = {**OFFERS, "rk": (name, now, int(re.sub(r"\D", "", now)), page, do, pays, {**asks, "buy": ("n", f"It asks for {spend} of purchases.")})}
    if (b.OUT / "go" / "capitaloneshopping" / "index.html").exists() and "link is paused" in (b.OUT / "go" / "capitaloneshopping" / "index.html").read_text():
        cos = got.pop("cos")   # no bonus without a member's link, and ours is paused: it stands last and never leads (a second reader, 2026-12-28)
        got["cos"] = (*cos[:5], cos[5] + " Our own link to it is paused.", cos[6])
    return got


def tokens(text, where=""):
    if "{{need:" not in text:
        return text
    got = offers(x._b())
    text = text.replace("{{need:sum}}", f"${sum(v[2] for v in got.values())}")
    if "{{need:" in text:
        raise SystemExit(f"a {{{{need:...}}}} token is not known ({where})")
    return text


def sort(row, ticks):
    """y left, a not confirmed, n falls away: the worst of the ticks counts, as in the script."""
    kinds = {row[6][t][0] for t in ticks}
    return "n" if "n" in kinds else "a" if "a" in kinds else "y"


def head(got, ticks):
    """The line above the list, the same words as in the script."""
    left = [v for v in got.values() if sort(v, ticks) == "y"]
    if not left:
        return "None that we can confirm."
    open_ = any(sort(v, ticks) == "a" for v in got.values())
    return f"{left[0][1]} at {left[0][0]}" + (f", and {len(left) - 1} more." if len(left) > 1 else ". No other that we can confirm." if open_ else ". No other.")


def _item(b, at, key, row, ticks, join=""):
    kind, e = sort(row, ticks), html.escape
    why = "".join(f'<span data-w="{t}" data-k="{row[6][t][0]}"{"" if t in ticks and row[6][t][0] == kind else " hidden"}> {e(row[6][t][1], False)}</span>' for t, _ in ASKS)
    return (f'<li data-p="{key}" data-o="{at}"><strong>{e(row[1])}</strong> at <a href="{b.BASE}{row[3]}/">{e(row[0])}</a>.<span class="ndd"{" hidden" if kind == "n" else ""}> {e(row[4], False)}</span>'
            f'<span class="ndw">{why}</span><span class="ndd"{" hidden" if kind == "n" else ""}> {e(row[5], False)}</span>{join.replace("<p ", "<p hidden ", 1) if kind == "n" else join}</li>')


STYLE = ("<style>.nd fieldset{margin:0 0 12px;padding:0;border:0;min-width:0}.nd legend{padding:0;margin:0 0 8px;font-weight:700}.ndt{display:flex;flex-wrap:wrap;gap:8px}.ndt label{position:relative;cursor:pointer}"
         ".ndt input{position:absolute;opacity:0;width:1px;height:1px}.ndt span{display:flex;align-items:center;box-sizing:border-box;min-height:44px;padding:8px 14px;border:1px solid var(--line);border-radius:999px;"
         "background:var(--bg);font-size:16px}.ndt input:checked+span{background:var(--ink);color:#fff;font-weight:600}.ndt input:checked+span::before{content:\"\\2713\";margin-right:7px}"
         ".ndt input:focus-visible+span{outline:2px solid var(--link);outline-offset:2px}.nd .ndg{margin:12px 0 2px;font-size:15px;font-weight:700}.nd ul{list-style:none;margin:0 0 12px;padding:0}"
         ".nd li{margin:0;padding:9px 0;border-top:1px solid var(--line);font-size:16px;line-height:1.45}.nd li strong{font-size:17px}.nd li .minicta{margin:10px 0 4px!important}.nd .minicta[hidden]{display:none!important}</style>")

JS = r"""(function(){var d=document,r=d.getElementById("nd"),i=d.getElementById("nd-in"),b=[].slice.call(i.querySelectorAll("input")),L=[].slice.call(r.querySelectorAll("li")).sort(function(a,b){return a.getAttribute("data-o")-b.getAttribute("data-o")}),j=r.querySelector(".minicta"),seen;
function go(){var t=b.filter(function(c){return c.checked}).map(function(c){return c.value}),left=[];
L.forEach(function(l){var k="y",w=[].slice.call(l.querySelectorAll("[data-w]"));
w.forEach(function(s){var v=s.getAttribute("data-k");if(t.indexOf(s.getAttribute("data-w"))>-1&&(v==="n"||v==="a"&&k==="y"))k=v});
w.forEach(function(s){s.hidden=t.indexOf(s.getAttribute("data-w"))<0||s.getAttribute("data-k")!==k||w.some(function(o){return o!==s&&!o.hidden&&o.textContent===s.textContent&&w.indexOf(o)<w.indexOf(s)})});
[].forEach.call(l.querySelectorAll(".ndd"),function(s){s.hidden=k==="n"});d.getElementById("nd-"+k).appendChild(l);if(k==="y")left.push(l)});
["y","a","n"].forEach(function(k){var u=d.getElementById("nd-"+k),e=!u.children.length;u.hidden=e;var h=d.getElementById("nd-g"+k);if(h)h.hidden=e});
d.getElementById("nd-h").textContent=left.length?left[0].querySelector("strong").textContent+" at "+left[0].querySelector("a").textContent+(left.length>1?", and "+(left.length-1)+" more.":d.getElementById("nd-a").children.length?". No other that we can confirm.":". No other."):"None that we can confirm.";
if(j)j.hidden=d.getElementById("nd-n").contains(j)}
i.hidden=false;b.forEach(function(c){c.addEventListener("change",function(){go();if(!seen&&window.gtag){seen=1;gtag("event","calculator_use",{card:"need",page_path:location.pathname})}})});go()})();"""


def box(b, join):
    got = offers(b)
    by = {k: [_item(b, at, key, v, OPEN, join if key == "rk" else "") for at, (key, v) in enumerate(got.items()) if sort(v, OPEN) == k] for k in "yan"}
    ticks = "".join(f'<label><input type="checkbox" value="{k}"{" checked" if k in OPEN else ""}><span>{html.escape(w)}</span></label>' for k, w in ASKS)
    group = lambda k, words: f'<p class="ndg" id="nd-g{k}"{"" if by[k] else " hidden"}>{words}</p><ul id="nd-{k}"{"" if by[k] else " hidden"}>{"".join(by[k])}</ul>'
    return (f'{extras_code.STYLE}{STYLE}<div class="coc nd" id="nd"><fieldset id="nd-in" hidden><legend>Tick what you do not want</legend><div class="ndt">{ticks}</div></fieldset>'
            f'<div class="cocout" aria-live="polite"><p class="coch"><strong id="nd-h">{html.escape(head(got, OPEN))}</strong></p><ul id="nd-y"{"" if by["y"] else " hidden"}>{"".join(by["y"])}</ul></div>'
            f'{group("a", "Not confirmed")}{group("n", "Not for you")}</div><script>{b.served(JS).strip()}</script>')


def _home(b):
    f, words = b.OUT / "index.html", "No bank account, no credit check?"
    if not (HOME_ON and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return False
    page = f.read_text()
    if words not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*Adding a shopping extension\?(?:(?!</p>).)*?</a>\.', page, re.S)):
        page = page[:m.end()] + f' {words} <a href="{b.BASE}{SLUG}/" style="color:inherit">See which sign-up bonuses are left</a>.' + page[m.end():]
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
    if ON and top and 'id="nd"' not in page:
        meta, before, answer, behind, join = (g or "" for g in top.groups())
        join = join.replace('data-pos="top"', 'data-pos="need"')   # presses in the box are counted apart (referral_click)
        f.write_text(page[:top.start()] + f'<div class="cocfirst">{meta}{answer}{box(b, join)}</div>{before}{behind}' + page[top.end():])
        done = 1
    return f"box on {done} page, sentence on the home page: {'yes' if _home(b) else 'no'}"
