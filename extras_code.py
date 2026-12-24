"""Promo code or cash back? The look-up and the numbers of /promo-code-or-cash-back/ (content/promo-code-or-cash-back.md), owner 2026-12-23.

People ask assistants which of the two to take, and what nobody says is at which stores a code costs the cash back. So the page is there for MY store, MY code and MY order: the box
says in dollars which is more, and what the store's terms on Rakuten say about codes. It says "take the code" where that is so, and where we have not read the terms it says that.

build.py calls two things here, extras_exclusions.py a third, elsewhere():
  tokens(text, where)   {{code:...}} in the page: the counts, the lists, the table of the day, the sentence with a finished link
  place()               after the pages are written: the box at the top of the page, with the page's own join line in it, behind the answer; and the sentence on the home page

Nothing about a store is decided here. The class of its terms is research/code-rules.csv (coderules.py), its rate the newest reading, the bonus for somebody new and its last day are
the site's own. extras_code.js finds the store, does the sums and writes the words; example() writes the same words for the order the page opens with, so that they stand there without
JavaScript. How a store's name is found is the way of extras_order.js, and so is the address: ?store=Target&amount=100&percent=10, or dollars=15.
Undo: ON = False takes the box away and leaves the text; HOME_ON = False only the sentence on the home page. The whole page: delete content/promo-code-or-cash-back.md and the two
sentences that link to it (exclusions, stacking); the home page and /rakuten-exclusions-by-store/ let go of it by themselves."""
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus

import coderules
import extras_gift
import extras_order as order
import extras_tools as x

ROOT = Path(__file__).parent
SLUG = "promo-code-or-cash-back"
ON = True
HOME_ON = True   # the sentence on the home page, behind the one that leads to the calculator (extras_order.py)
JS = ROOT / "extras_code.js"
# the box opens with the first of these whose terms cancel the cash back and whose rate that morning is one firm percentage below PERCENT
FIRST = ("Target", "Gap", "Kate Spade", "Neiman Marcus", "Under Armour", "Dyson", "Banana Republic", "Athleta", "Carter's", "Zales")
AMOUNT, PERCENT = 100, 10
HELP = "December 1, 2026"   # Rakuten's general terms on codes it did not provide, read by a person that day (rakuten-stack-with-credit-card-rewards.md)
LETTER = {"any": "a", "cancels": "c", "may": "m", "some": "s", "none": "n"}   # "?" has none: nobody has sorted those terms yet
# Terms that name certain codes, in our own words, with the day a person read them (the store's terms on Rakuten). ONLY: these are all they name. ALSO: beside the class.
ONLY = {"Vrbo": ("2026-12-23", "a friend's code that starts with RAF"), "J.Crew": ("2026-12-23", "a code of six digits")}
_GROUPON = "said that a code bought on Groupon does cancel it"
ALSO = {"Dell": ("2026-12-23", "counted the code Dell sends for joining its emails among them"), "iHerb": ("2026-12-22", "ruled out another customer's referral code as well"),
        "Newegg": ("2026-12-23", "ruled out codes that begin with EMC, EMP, NAF, DYN, MBLN, B2BEMC or BTE"), "Pandora": ("2026-12-23", "ruled out codes with UNI, STUB or MIL in them"),
        "1-800-Flowers": ("2026-12-23", _GROUPON), "FTD": ("2026-12-23", _GROUPON), "The Bouqs": ("2026-12-21", _GROUPON)}


def _long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def _num(v):
    return int(v) if v == int(v) else v


# ---- the numbers and lists in the text ----
def _classes(rows):
    """{"cancel": [stores], "may": [...], "none": [...]}: the three classes on the page. A store that names only certain codes says nothing about an ordinary one."""
    of = lambda *rules: sorted((s for s, r in rows.items() if r["rule"] in rules), key=str.lower)
    return {"cancel": of("any", "cancels"), "may": of("may"), "none": of("none", "some")}


def _percent(b):
    """{store: (highest percentage, "up to"?)} for every store that paid a percentage at Rakuten on the newest day."""
    return {s: r for s, h in b.RATE_HIST.items() if (r := x._rate(h.get(b.RATE_DAY)))}


def _lead(b):
    """The first words of the answer, by what the rates of the newest day say against a code of 10%, the most common one."""
    paid = _percent(b)
    low = sum(1 for r in paid.values() if r[0] < 10)
    said = (f"On {_long(b.RATE_DAY)} the cash back at Rakuten, a free cash back site, was under 10% at {low} of the {len(paid)} stores where we read a percentage, "
            "so a 10% code took more off there.")
    return ("Usually the code" if low * 3 >= len(paid) * 2 else "It depends on the store") + ": take whichever is more dollars. " + said


def _high(b, rows, most=12):
    """The stores where the cash back was more than a 10% code on the newest day, on everything that earns: the exceptions, for whoever thinks that a code always wins."""
    got = sorted(((r[0], s) for s, r in _percent(b).items() if r[0] > 10 and not r[1]), key=lambda t: (-t[0], t[1].lower()))
    day = date.fromisoformat(b.RATE_DAY).strftime("%B %-d")
    if not got:
        return f"On {_long(b.RATE_DAY)} no store we read had one rate above 10% for everything that earns."
    lead = (f"On {_long(b.RATE_DAY)}, {f'these {len(got)}' if 1 < len(got) <= most else len(got)} of the stores we read had one rate above 10% for everything that earns"
            + (f". The {most} highest:" if len(got) > most else ":"))
    said = {"any": "Any code cancels it", "cancels": "Cancels it", "may": "May cancel it", "some": "Only certain codes are named", "none": "Not in the store's terms"}
    out = [lead, "", f"| Store | Cash back, {day} | A code from elsewhere |", "|---|---|---|"]
    for pct, s in got[:most]:
        small, sl = b.rk_small(s, b.RATE_DAY), b.page_slug(s)
        out.append(f"| {f'[{s}](/{sl}/)' if sl else s} | {_num(pct)}%{f', {small}' if small else ''} | {said.get(rows.get(s, {}).get('rule'), 'Terms not read')} |")
    return "\n".join(out)


def _only(rows):
    """The stores counted under "nothing about codes" whose terms do name one special kind, in one sentence; "" when there is none."""
    got = [(s, w) for s, (_, w) in sorted(ONLY.items()) if rows.get(s, {}).get("rule") == "some"]
    return "Counted here, too: terms that name only one special kind of code. " + ", ".join(f"{s} {'' if i else 'names '}{w}" for i, (s, w) in enumerate(got)) + "." if got else ""


def link(store, amount=AMOUNT, percent=PERCENT):
    """The end of the finished address (extras_code.js writes the same)."""
    return f"?store={quote_plus(store)}&amount={amount}&percent={percent}"


def tokens(text, where=""):
    if "{{code:" not in text:
        return text
    b, rows = x._b(), coderules.load()
    if not rows:
        raise SystemExit(f"{{{{code:...}}}} is used but research/code-rules.csv is empty ({where})")
    by, days = _classes(rows), sorted(r["read"] for r in rows.values() if r["rule"] in LETTER)
    n, first = {k: len(v) for k, v in by.items()}, _first(b, rows)
    shown = f"{b.DOMAIN}/{SLUG}/{link(first)}"
    made = {"cancel": lambda: str(n["cancel"]), "may": lambda: str(n["may"]), "none": lambda: str(n["none"]), "of": lambda: str(sum(n.values())), "day": lambda: _long(days[-1]), "lead": lambda: _lead(b),
            "span": lambda: f"read {_long(days[-1])}" if days[0] == days[-1] else f"read between {date.fromisoformat(days[0]):%B %-d} and {_long(days[-1])}",
            "any": lambda: extras_gift._and(sorted((s for s, r in rows.items() if r["rule"] == "any"), key=str.lower)),
            "only": lambda: _only(rows),
            "cancellist": lambda: extras_gift.by_letter(by["cancel"]), "maylist": lambda: extras_gift.by_letter(by["may"]), "nonelist": lambda: extras_gift.by_letter(by["none"]),
            "high": lambda: _high(b, rows), "rateday": lambda: _long(b.RATE_DAY), "help": lambda: HELP,
            "link": lambda: f"[{shown}](/{SLUG}/{link(first)}#coc) opens with a {PERCENT}% code on ${AMOUNT} at {first}"}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)]()
    return re.sub(r"\{\{code:([a-z]+)\}\}", one, text)


# ---- the box ----
def _first(b, rows):
    """The store the box opens with, see FIRST; any other store of the same kind when none of them fits."""
    paid = _percent(b)
    fits = lambda s: rows.get(s, {}).get("rule") == "cancels" and s in paid and not paid[s][1] and paid[s][0] < PERCENT
    return next((s for s in (*FIRST, *sorted(rows, key=str.lower)) if fits(s)), "Target")


def facts(b, rows):
    """What the script has to know, {store: {...}}. r: [percentage at Rakuten, "up to"?]; w: why there is none ("n" nothing paid, "d" a dollar amount, "o" last read too long ago),
    h: that rate in words; d: the day of the rate when it is not the newest one; s: small print of the rate ("first order only"); x: [lowest, highest] on Rakuten's own list where the
    rate is an "up to"; k, t: the class of the terms (LETTER) and the day they were read, as a number in the list of days; q: what they say about certain codes; e: what earns
    nothing; u: our page on the store; z: this order can not bring the bonus for somebody new."""
    offer, out, days = order._offer(b), {}, sorted({r["read"] for r in rows.values()})
    for s in sorted(set(b.RATE_HIST) | set(rows), key=str.lower):
        o, readings, r = {}, b.RATE_HIST.get(s) or {}, rows.get(s, {})
        last = max(readings) if readings else ""
        rk = readings.get(last, "")
        rate = x._rate(rk)
        if rate and (date.fromisoformat(b.RATE_DAY) - date.fromisoformat(last)).days <= order.KEEP_DAYS:
            o["r"] = [_num(rate[0]), int(rate[1])]
            span = order._range(b, s, last) if rate[1] else None
            if span:
                o["x"] = [_num(v) for v in span]
        elif rk:
            o["w"], o["h"] = "n" if rk == "None" else "o" if rate else "d", b._say(rk)
        if last and last != b.RATE_DAY:
            o["d"] = _long(last)
        small = b.rk_small(s, last) if last else ""
        if small:
            o["s"] = small
        if r.get("rule") in LETTER:
            o["k"], o["t"] = LETTER[r["rule"]], days.index(r["read"])
        if r.get("rule") == "some":
            o["q"] = ONLY[s][1] if s in ONLY else ""
        elif s in ALSO and r.get("rule") in LETTER:
            o["q"] = f"On {_long(ALSO[s][0])} they {ALSO[s][1]}."
        note = b.earns_nothing(s)
        if note:
            o["e"] = note
        if b.page_slug(s):
            o["u"] = b.page_slug(s)
        if offer and not x._new(b, SLUG, s):
            o["z"] = 1
        out[s] = o
    return out, days, offer


def _usd(cents):
    return f"${cents / 100:,.2f}"


def example(b, s, f, day):
    """The answer for the order the page opens with: the words extras_code.js writes for a store whose terms cancel the cash back and a code that is more."""
    e, (pct, _) = html.escape, f["r"]
    code, back = AMOUNT * PERCENT, x._cents(AMOUNT, pct)
    small = f", {f['s']}" if f.get("s") else ""
    return (f'<p class="coch"><strong>Take the code: {_usd(code)} off today.</strong></p>'
            f"<p>The cash back would be {_usd(back)} ({pct}%{small}, read {_long(b.RATE_DAY)}), paid weeks or months later, and you cannot have both.</p>"
            f'<dl class="cocr"><div class="win"><dt>With the code, no cash back</dt><dd>{_usd(code)}</dd></div><div><dt>Cash back, no code</dt><dd>{_usd(back)}</dd></div></dl>'
            f"<p>By Rakuten&#x27;s terms for {e(s)}, read {day}, a code that Rakuten does not list cancels the cash back. That does not go for the codes on Rakuten&#x27;s own page for {e(s)}.</p>")


STYLE = ("<style>.cocfirst{display:flex;flex-direction:column}.cocfirst .coc{order:1}.cocfirst .answer{order:2;margin-top:0}"
         ".coc{margin:0 0 20px;padding:14px 16px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card)}.coc [hidden]{display:none!important}.coc p{margin:0 0 10px}"
         ".cocrow{display:flex;gap:10px;margin:0 0 10px}.cocrow>*{flex:1 1 auto;min-width:0}.cocrow>.cocn{flex:0 0 6.4em}.coc .coclab{display:block;margin:0 0 4px;font-size:14px;font-weight:600}"
         ".cocf{display:flex;align-items:center;box-sizing:border-box;height:46px;padding:0 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg)}.cocf:focus-within{outline:2px solid var(--link)}"
         ".cocf input{box-sizing:border-box;width:100%;min-width:0;height:42px;padding:0;border:0;outline:0;background:none;color:var(--text);font:inherit;font-size:17px}"
         "#coc-q::-webkit-calendar-picker-indicator{display:none!important}.cocu{display:flex;margin:0;padding:0;border:0;min-width:0}.cocu label{flex:1 1 0;cursor:pointer}"
         ".cocu input{position:absolute;opacity:0;width:1px;height:1px}.cocu span{display:flex;align-items:center;justify-content:center;box-sizing:border-box;height:46px;border:1px solid var(--line);font-size:16px}"
         ".cocu label:first-of-type span{border-radius:10px 0 0 10px}.cocu label:last-of-type span{border-radius:0 10px 10px 0;border-left:0}.cocu input:checked+span{background:var(--ink);color:#fff;font-weight:600}"
         ".cocu input:focus-visible+span{outline:2px solid var(--link);outline-offset:1px}.coc.wait .cocout{visibility:hidden}.cocout{overflow-wrap:anywhere}.cocout .coch{margin:14px 0 6px;font-size:21px;line-height:1.3}"
         ".cocr{margin:0 0 12px}.cocr div{display:flex;justify-content:space-between;gap:12px;padding:6px 0;border-top:1px solid var(--line)}.cocr div:last-child{border-bottom:1px solid var(--line)}"
         ".cocr dt,.cocr dd{margin:0}.cocr dd{flex:none;text-align:right;font-variant-numeric:tabular-nums;max-width:55%}.cocr .win{font-weight:700}"
         ".cocpick{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}.cocpick p{flex:1 0 100%;margin:0}.cocpick button{min-height:44px;padding:8px 14px;border:1px solid var(--line);border-radius:999px;background:var(--bg);color:var(--text);font:inherit;font-size:15px;cursor:pointer}"
         ".coc .minicta{margin:4px 0 0!important}.coc .minicta .btn{display:inline-flex;align-items:center;min-height:44px;box-sizing:border-box}.coc-more summary{cursor:pointer;padding:10px 0;font-weight:600}</style>")


def box(b, join):
    """The look-up. Its fields are hidden until the script has run; without it the example and the lists below stand there."""
    e, rows = html.escape, coderules.load()
    data, days, offer = facts(b, rows)
    s = _first(b, rows)
    f = data[s]
    out = {"s": data, "a": {k: v for k, v in order.CALLED.items() if v in data}, "g": order.SAME, "t": [_long(d) for d in days], "day": _long(b.RATE_DAY), "help": HELP, "first": s, "base": b.BASE,
           "path": f"{SLUG}/", "site": f"{b.DOMAIN}/"}
    if offer:
        out["n"] = {"bonus": offer["bonus"], "asks": offer["asks"], "days": offer["days"], "by": offer["by"], "end": int(b.bonus_last_day()[0].replace("-", ""))}
    # an address with a store in it shows nothing until the script has read it, for four seconds at most (extras_order.py)
    wait = '<script>/[?&](store|amount|percent|dollars|code)=/i.test(location.search)&&(document.getElementById("coc").className+=" wait",setTimeout(function(){document.getElementById("coc").className="coc"},4000))</script>'
    return (f'{STYLE}<div class="coc" id="coc">{wait}<div id="coc-in" role="group" aria-label="Your order and your code" hidden>'
            '<div class="cocrow"><div><label class="coclab" for="coc-q">Store</label><span class="cocf"><input id="coc-q" type="text" list="coc-names" autocomplete="off" autocapitalize="off" spellcheck="false" '
            f'enterkeyhint="done" placeholder="Type a store" value="{e(s)}"></span></div>'
            f'<div class="cocn"><label class="coclab" for="coc-a">Order</label><span class="cocf"><span aria-hidden="true">$</span><input id="coc-a" type="text" inputmode="decimal" autocomplete="off" maxlength="12" value="{AMOUNT}"></span></div></div>'
            '<label class="coclab" for="coc-c">Your code takes off</label>'
            f'<div class="cocrow"><div class="cocn"><span class="cocf"><input id="coc-c" type="text" inputmode="decimal" autocomplete="off" maxlength="12" value="{PERCENT}"></span></div>'
            '<fieldset class="cocu" aria-label="The code takes off"><label><input type="radio" name="coc-u" value="p" checked><span>percent</span></label><label><input type="radio" name="coc-u" value="d"><span>dollars</span></label></fieldset></div></div>'
            f'<datalist id="coc-names"></datalist><noscript><p>An example: a {PERCENT}% code on ${AMOUNT} at {e(s)}. Your own store and code need JavaScript here; the lists further down name every store.</p></noscript>'
            f'<p id="coc-msg" role="status" hidden></p><div class="cocout" id="coc-out" aria-live="polite">{example(b, s, f, out["t"][f["t"]])}</div><div class="cocpick" id="coc-pick" hidden></div>{join}</div>'
            f'<script type="application/json" id="coc-f">{json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'
            f'<script>document.addEventListener("DOMContentLoaded",function(){{{b.served(JS.read_text()).strip()}}});</script>')


def elsewhere(b):
    """For /rakuten-exclusions-by-store/, which restates the terms of fewer stores than are sorted here: one sentence, as (HTML, Markdown)."""
    n = sum(1 for r in coderules.load().values() if r["rule"] in LETTER)
    if not n or not b._has_content(SLUG):
        return "", ""
    said = f" What the terms of {n} stores say about promo codes is on a page of its own: "
    return said + f'<a href="{b.BASE}{SLUG}/">promo code or cash back?</a>', said + f"promo code or cash back? {b.SITE}{SLUG}/"


def _home(b):
    """The sentence on the home page: behind the calculator's in the small paragraph under the buttons, or in one of its own. True when it stands there."""
    f = b.OUT / "index.html"
    if not (HOME_ON and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return False
    page, words = f.read_text(), "Promo code in hand? "
    if words not in page:
        said = f'{words}<a href="{b.BASE}{SLUG}/" style="color:inherit">See whether the code or the cash back is more</a>.'
        if m := re.search(rf'<p class="lede"[^>]*>(?:(?!</p>).)*href="{re.escape(b.BASE + order.PATH)}"(?:(?!</p>).)*(?=</p>)', page, re.S):
            page = page[:m.end()] + " " + said + page[m.end():]
        elif m := re.search(r'<p class="herocta">.*?</p>', page, re.S):
            page = page[:m.end()] + f'<p class="lede" style="margin:-8px 0 0;font-size:17px">{said}</p>' + page[m.end():]
        f.write_text(page)
    return words in page


def place():
    """The box above the short answer on the screen and behind it in the file (what a program reads first is the answer), the join line inside it, and the two long lists behind a press.
    Then the sentence on the home page. Returns what was done, in words."""
    b = x._b()
    return f"look-up on {_box_on_page(b)} page, sentence on the home page: {'yes' if _home(b) else 'no'}"


def _box_on_page(b):
    f = b.OUT / SLUG / "index.html"
    if not (ON and f.exists() and JS.exists()):
        return 0
    page = f.read_text()
    line = r'(<p class="disclosure">.*?</p>)?'   # stands before the answer or behind it
    top = re.search(r'(<p class="meta">.*?</p>)' + line + r'(<div class="answer">.*?</div>)' + line + r'(<p class="minicta[^"]*">.*?</p>)?', page, re.S)
    if not top or 'id="coc"' in page:
        return 0
    meta, before, answer, behind, join = (g or "" for g in top.groups())
    join = join.replace('data-pos="top"', 'data-pos="code"')   # presses in the box are counted apart (referral_click)
    page = page[:top.start()] + f'<div class="cocfirst">{meta}{answer}{box(b, join)}</div>{before}{behind}' + page[top.end():]
    for start in ("The code may cancel it", "Nothing about codes"):   # the page's own headings; 40 lines of names each
        page = re.sub(rf"(<h3[^>]*>{start}[^<]*</h3>)(.*?)(<ul>.*?</ul>)", r'\1\2<details class="coc-more"><summary>Show the stores</summary>\3</details>', page, count=1, flags=re.S)
    f.write_text(page)
    return 1
