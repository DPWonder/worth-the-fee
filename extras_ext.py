"""Which shopping extensions pay a new member, and which of them run where: the look-up and the numbers of /browser-extensions-that-pay-new-users/ (owner 2026-12-24).

An assistant can retell "$80 and $50". What it cannot see is the reader's own device, and that decides it: on Android none of these extensions is named, on an iPhone they run in
Safari only. So the page opens with two choices, device and browser, set by the page itself to what the reader holds, and says for these which extension runs there, what it pays a
new member, the last day, what has to be done for it and what it reads.

build.py calls two things here:
  tokens(text, where)   {{ext:...}} in the page: every amount and day, the three tables, the finished link
  place()               after the pages are written: the box at the top of the page, behind the answer in the file, with the two order tips under its buttons

No amount is typed into the page. Capital One Shopping's, TopCashback's and BeFrugal's and Rakuten's offer through a member's link are the site's own readings, wherever the join
buttons take them from; the offer on Rakuten's own page is the one redate_bonus.py looks for every morning. What a person read once stands below with its day: RUNS, READS, SEEN.
A join button stands only where the bonus can be had: Capital One Shopping's needs the extension, so where the page does not know that it runs there is a sentence and no button.
All words are written here, extras_ext.js only puts them in place, so the box, the tables and the sentence for each device cannot say different things.
Undo: ON = False takes the box away and leaves text and tables. The whole page: delete content/browser-extensions-that-pay-new-users.md."""
import csv
import html
import json
import re
from datetime import date, datetime
from pathlib import Path

import extras_tools as x
import next_terms
import redate_bonus

ROOT = Path(__file__).parent
SLUG = "browser-extensions-that-pay-new-users"
ON = True
HOME_ON = False   # the sentence on the home page, behind the one about promo codes (extras_code.py); off since 2026-12-30 (owner): it brought no reader in five days
JS = ROOT / "extras_ext.js"
NAMES = {"cos": "Capital One Shopping", "rk": "Rakuten", "sb": "ShopBack", "tcb": "TopCashback", "bf": "BeFrugal"}
DEVICES = (("computer", "Computer"), ("iphone", "iPhone"), ("ipad", "iPad"), ("android", "Android"))
_IOS = (("safari", "Safari"), ("other", "Another one"))
BROWSERS = {"computer": (("chrome", "Chrome"), ("safari", "Safari"), ("edge", "Edge"), ("firefox", "Firefox"), ("opera", "Opera"), ("samsung", "Samsung Internet"), ("other", "Another one")),
            "iphone": _IOS, "ipad": _IOS, "android": (("any", "Any browser"),)}
FIRST = ("computer", "chrome")   # what stands there without JavaScript

# Where each one runs: (device, browsers, how, more words, the day it was read). The first line that fits counts, "*" is any. how: "yes" the company's own help page or its listing in the
# browser's store names it; "safari" on this device, but in Safari only; "no" the company says that it does not; "open" no page we read says so. Read by a person, except the listings.
RUNS = {
    "cos": (("computer", "chrome safari edge", "yes", "", "2026-12-21"),   # its help center: Chrome, Firefox, Edge, Safari
            ("computer", "firefox", "yes", "Mozilla's listing shows no update since August 22, 2024.", "2026-12-24"),
            ("computer", "*", "open", "Its help center names Chrome, Safari, Edge and Firefox.", "2026-12-21"),
            ("iphone", "safari", "yes", "It comes with the app, and the app alone does not count.", "2026-12-23"),
            ("iphone", "*", "safari", "Open this page in Safari and join from there.", "2026-12-23"),
            ("ipad", "*", "open", "The App Store lists its app for the iPad, but the pages on the bonus name computers and the iPhone.", "2026-12-24"),
            ("android", "*", "open", "No page of theirs we read names an extension for it. The bonus counts if you add it on a computer.", "2026-12-23")),
    "rk": (("computer", "chrome safari edge firefox opera samsung", "yes", "", "2026-11-21"),   # its help pages
           ("computer", "*", "open", "Its help pages name Chrome, Safari, Firefox, Edge, Opera and Samsung Internet.", "2026-11-21"),
           ("iphone", "safari", "yes", "It comes with Rakuten's app.", "2026-11-21"),
           ("iphone", "*", "safari", "It comes with Rakuten's app.", "2026-11-21"),
           ("ipad", "*", "open", "The App Store lists the app for the iPad; Rakuten's page on the extension names the iPhone.", "2026-12-24"),
           ("android", "*", "no", "Rakuten's help pages send Android users to its app.", "2026-11-21")),
    "sb": (("computer", "chrome", "yes", "", "2026-12-24"),   # its listing in the Chrome Web Store; its help center answered our reader with 403
           ("computer", "firefox", "open", "Mozilla's directory showed none under its name.", "2026-12-24"),
           ("*", "*", "open", "Its Chrome listing is all we could read.", "2026-12-24")),
    "tcb": (("computer", "chrome edge firefox", "yes", "", "2026-11-25"),
            ("computer", "safari", "open", "Its help page names Safari, its page on the extension does not.", "2026-11-25"),
            ("computer", "*", "open", "Its help page names Chrome, Firefox, Safari and Edge.", "2026-11-25"),
            ("*", "*", "no", "Its help page says computers only.", "2026-11-25")),
    "bf": (("computer", "chrome safari edge firefox", "yes", "", "2026-12-24"),   # its help page has the steps to remove it from these four
           ("computer", "*", "open", "Its help page names Chrome, Firefox, Edge and Safari.", "2026-12-24"),
           ("*", "*", "open", "Its help page names no phone and no tablet.", "2026-12-24"))}

# What each one reads: (what its maker declares in the Chrome Web Store, read on LISTED; what its own terms say, with the day; the same for the box)
LISTED = "2026-12-24"
READS = {
    "cos": ("personal details, location, user activity, website content", "The pages you view, prices, what you buy and pay, coupons, your general location (privacy policy, December 4, 2026)"),
    "rk": ("web history, user activity, website content", "The addresses of the pages you visit, searches, cart items and orders, whether you use it at that moment or not (its terms, November 29, 2026)"),
    "sb": ("web history, user activity", "Browsing history and cookies, to credit your orders (its listing, December 24, 2026)"),
    "tcb": ("user activity", "The address of every site you open, to look for its stores; by its privacy notice no searches are recorded (November 25, 2026)"),
    "bf": ("web history, user activity, website content", "Its help page says that it collects nothing that identifies you (December 24, 2026)")}
# Reported by others or read once: the day stands beside every one of them on the page
SEEN = {"shopback": "$5", "shopbackjoin": "$30", "shopbackask": "$10", "shopbackday": "December 14, 2026",   # Doctor of Credit, changed that day; "typically", and "vary"
        "rkterms": "45 days", "hundred": "$100", "hundredbuys": "three purchases of $35 or more within 45 days", "hundredday": "December 23, 2026",   # /is-there-a-100-rakuten-sign-up-bonus/
        "miles": "1,000 to 1,500", "milesbuy": "$25", "milesend": "December 14, 2026"}   # Doctor of Credit, December 8, 2026, marked as over on December 15
STATE = {"yes": "The extension runs {in_}.", "safari": "Not in this browser: on an iPhone the extension runs in Safari only.", "open": "Extension not confirmed {in_}.", "no": "The extension does not run {in_}."}
# What belongs behind that where the bonus, or the larger part of it, is not for the extension
APART = {"sb": "{shopbackjoin} is for joining through a member's link, {shopback} for the extension.", "tcb": "The bonus does not need it.", "bf": "The bonus does not need it."}


def _long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def _and(names):
    return names[0] if len(names) < 2 else ", ".join(names[:-1]) + " and " + names[-1]


def _num(v):
    """The first number in some words: 50 for "$50", 90 for "90 days"."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", v)
    return float(m.group(0).replace(",", "")) if m else 0


def _days(*days):
    """Several reading days in a few words: "December 23 and 24, 2026"."""
    d = [datetime.strptime(w, "%B %d, %Y") for w in dict.fromkeys(days)]
    d.sort()
    if len({(x.year, x.month) for x in d}) == 1:
        return f"{d[0]:%B} {_and([str(x.day) for x in d])}, {d[0].year}"
    return _and([f"{x:%B} {x.day}, {x.year}" for x in d])


def _must(pattern, text, what):
    m = re.search(pattern, text)
    if not m:
        raise SystemExit(f"extras_ext.py: {what} is no longer written the way this page reads it; read /{SLUG}/ and change the pattern")
    return m.groups()


_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
_KEPT = {}


def over_now(o):
    """The sentence that the last day has passed, only once it has: hidden words are read as said by programs that take the text of the page (owner 2027-01-01)."""
    return f"The last day we read, {o['last']}, has passed. The amount and the day on the page you join from are the ones that count." if o["over"] else ""


def offers():
    """Every amount and day the page names, as plain words, from where the site already keeps it."""
    if _KEPT:
        return _KEPT
    b = x._b()
    cos, tcb = b.LINKS["capitaloneshopping"]["offer"], b.LINKS["topcashback"]["offer"]
    o = dict(SEEN)
    o["cosday"], = _must(r"When checked on ([A-Z][a-z]+ \d{1,2}, \d{4})", cos, "the day of Capital One Shopping's terms (links.json)")
    o["cos"], = ("$" + v for v in _must(r"\$(\d+) in rewards", cos, "Capital One Shopping's bonus (links.json)"))
    o["cosadd"], = _must(r"installs the browser extension within (\d+ days)", cos, "the days to add Capital One Shopping's extension (links.json)")
    ask, o["coswin"] = _must(r"spends at least \$(\d+) within (\d+ days)", cos, "Capital One Shopping's purchases (links.json)")
    o["cosask"], o["cosuse"] = "$" + ask, _must(r"regular use of the extension for (\d+ days)", cos, "how long the extension is to be used (links.json)")[0]
    n, each, win, amount = _must(r"Make (\d+) purchases of \$(\d+) or more within your first (\d+) days to qualify for a \$(\d+) bonus", redate_bonus.OWN_50, "the offer on Rakuten's own page (redate_bonus.py)")
    o.update(rk="$" + amount, rkbuys=f"{_WORDS.get(int(n), n)} purchases of ${each} or more", rkwin=f"{win} days", rkday=next_terms.others_read(), rkneed=int(n) * int(each))
    o["now"], o["spend"], o["window"], o["linkday"] = b.live_tokens("{{rkbonus:now}}|{{rkbonus:spend}}|{{rkbonus:window}}|{{rkbonus:day}}", SLUG).split("|")
    o["last"], o["lastday"], o["over"] = (b.bonus_last_day()[i] for i in (1, 0, 3))
    o["rkdays"] = _days(o["rkday"], o["linkday"])
    amount, ask, o["tcbwin"] = _must(r"\$(\d+) sign-up bonus for new members after \$(\d+) of cash back earned within (\d+ days)", tcb, "TopCashback's bonus (links.json)")
    o["tcb"], o["tcbask"], o["tcbday"] = "$" + amount, "$" + ask, _must(r"When read on ([A-Z][a-z]+ \d{1,2}, \d{4})", tcb, "the day of TopCashback's pages (links.json)")[0]
    o["tcbend"], = _must(r"with the offer expiring ([A-Z][a-z]+ \d{1,2}, \d{4})", (ROOT / "content" / "does-topcashback-have-a-sign-up-bonus.md").read_text(), "the last day of TopCashback's bonus (its page)")
    # BeFrugal's page is read every morning without a person: its own words are quoted, so a new condition shows here by itself
    row = [r for r in csv.DictReader((ROOT / "research" / "program-offers.csv").open()) if r["program"] == "BeFrugal" and r["bonus_as_stated"].strip()][-1]
    o["bf"], o["bfask"] = (" ".join(re.sub(r"[<>|{}]", " ", row[c]).split()).rstrip(".") for c in ("bonus_as_stated", "condition_as_stated"))
    o["bfday"] = _long(row["date"])
    _KEPT.update(o)
    return _KEPT


# ---- where each one runs ----
def runs(key, device, browser):
    """(how, more words) for one extension on one device in one browser."""
    return next((how, more) for d, bs, how, more, _ in RUNS[key] if d in (device, "*") and (bs == "*" or browser in bs.split()))


def place_words(device, browser):
    """"in Chrome on a computer", the way it stands in every sentence of the box."""
    if device == "android":
        return "on Android"
    name = dict(BROWSERS[device])[browser]
    where = {"computer": "on a Mac" if browser == "safari" else "on a computer", "iphone": "on an iPhone", "ipad": "on an iPad"}[device]
    return where if device == "ipad" else f"in another browser {where}" if browser == "other" else f"in {name} {where}"


def best():
    """The most a new member can get at each of them, in dollars: the order of the tables and of the cards."""
    o = offers()
    return {"cos": _num(o["cos"]), "rk": max(_num(o["rk"]), _num(o["now"])), "sb": max(_num(o["shopback"]), _num(o["shopbackjoin"])), "tcb": _num(o["tcb"]), "bf": _num(o["bf"])}


def ranked():
    return sorted(NAMES, key=lambda k: -best()[k])


def view(device, browser):
    """All the words of the box for one device and browser: h the first sentence, s the second, a what Rakuten pays there, o the order of the cards, c for every extension how it
    runs there and the same in words. The order: what pays there first, then the larger amount. Only Capital One Shopping's bonus cannot be had without the extension."""
    o, in_ = offers(), place_words(device, browser)
    how = {k: runs(k, device, browser) for k in NAMES}
    cards = {k: [h, " ".join(w for w in (STATE[h].format(in_=in_), more, APART.get(k, "").format(**o)) if w)] for k, (h, more) in how.items()}
    here = [NAMES[k] for k in ranked() if how[k][0] == "yes"]
    cos_here, rk_here, gift = how["cos"][0] == "yes", how["rk"][0] == "yes", f"{o['cos']} in gift cards at Capital One Shopping"
    rk = max((o["rk"], o["now"]), key=_num) if rk_here else o["now"]   # the $50 on Rakuten's own page asks for the extension, the one through a member's link does not
    parts = sorted([(-_num(rk), f"{rk} at Rakuten" + ("" if rk_here else ", without an extension"))] + ([(-_num(o["cos"]), gift)] if cos_here else []))
    head = f"{in_[0].upper()}{in_[1:]}: {', '.join(p for _, p in parts)}."
    named = [n for br, n in BROWSERS[device] if runs("cos", device, br)[0] == "yes"]   # where the larger one can be had, for somebody who holds something else
    more = "" if cos_here else f" {'In ' + ', '.join(named[:-1]) + (' or ' if named[:-1] else '') + named[-1] if named else x._b().COS_WHERE[0].upper() + x._b().COS_WHERE[1:]}, also {gift}."
    sub = (f"All {len(NAMES)} extensions on this page run there." if len(here) == len(NAMES) else
           f"Of the {len(NAMES)} on this page, {_and(here)} {'runs' if len(here) == 1 else 'run'} there." if here else
           "On an iPhone these extensions run in Safari only." if how["cos"][0] == "safari" else
           f"None of the {len(NAMES)} on this page is confirmed there.")
    pays = {**best(), "rk": _num(rk)}
    return {"h": head, "s": sub + more, "a": rk, "o": sorted(NAMES, key=lambda k: (k == "cos" and not cos_here, -pays[k])), "c": cards}


def views():
    return {d: {br: view(d, br) for br, _ in BROWSERS[d]} for d, _ in DEVICES}


# ---- the tables and the words in the text ----
def _where():
    """One line for each extension: where it runs, where nobody says so, where it does not. "Another one" on a computer is the same for all five and stands under the table."""
    out = ["| Extension | Runs in | Not confirmed, or not at all |", "|---|---|---|"]
    for k in ranked():
        got = {"yes": [], "open": [], "no": [], "safari": []}
        for d, label in DEVICES:
            by = {}
            for br, name in BROWSERS[d]:
                if (d, br) != ("computer", "other"):
                    by.setdefault(runs(k, d, br)[0], []).append(name)
            for how, names in by.items():
                got[how].append(_and(names) + " on a computer" if d == "computer" else "Safari on an iPhone" if d == "iphone" and how == "yes" else label)
        rest = " ".join(f"{word}: {'; '.join(got[how])}." for how, word in (("open", "Not confirmed"), ("no", "Not at all")) if got[how])
        out.append(f"| {NAMES[k]} | {'; '.join(got['yes'])} | {rest} |")
    return "\n".join(out)


def _pays():
    o = offers()
    link = f"Joining through a member's link and {o['spend']} of purchases within {o['window']}; no extension. " + (
        f"The last day to join that we read, {o['last']}, has passed" if o["over"] else f"Last day to join: {o['last']}") + f" (read {o['linkday']})"
    rows = {"cos": [("Capital One Shopping", f"{o['cos']} in rewards for gift cards, never cash", f"Joining through a member's link, adding the extension within {o['cosadd']}, and {o['cosask']} of purchases within {o['coswin']} of adding it. No last day stated (read {o['cosday']})")],
            "rk": [("Rakuten, for the extension", o["rk"], f"Joining on Rakuten's own page, keeping the extension on, and {o['rkbuys']} within {o['rkwin']}. No last day stated (read {o['rkday']})"),
                   ("Rakuten, through a member's link", o["now"], link)],
            "sb": [("ShopBack, through a member's link", f"{o['shopbackjoin']}, as reported", f"{o['shopbackask']} of confirmed cash back; the report names no extension and no last day (Doctor of Credit, {o['shopbackday']})"),
                   ("ShopBack, for the extension", f"{o['shopback']}, as reported", f"Adding it and using it once, where the account shows that offer (Doctor of Credit, {o['shopbackday']})")],
            "tcb": [("TopCashback", o["tcb"], f"{o['tcbask']} of cash back within {o['tcbwin']}, joining from one of two partner pages; no extension. Until {o['tcbend']} (read {o['tcbday']})")],
            "bf": [("BeFrugal", o["bf"], f"Joining through a member's link; those who join get it \"{o['bfask']}\"; no extension. No last day stated (read {o['bfday']})")]}
    return "\n".join(["| Extension | A new member gets | For what |", "|---|---|---|"] + [f"| {a} | {g} | {w} |" for k in ranked() for a, g, w in rows[k]])


def _less():
    """Which of Rakuten's two offers asks for less: said only while both pay the same and one asks for less in every point."""
    o = offers()
    link, own = f"{o['spend']} of purchases within {o['window']}", f"{o['rkbuys']} within {o['rkwin']} and the extension"
    if o["now"] == o["rk"] and _num(o["spend"]) <= o["rkneed"] and _num(o["window"]) >= _num(o["rkwin"]):
        return f"For the same {o['rk']}, the one through a member's link asks for less: {link}, against {own}."
    return f"The one through a member's link pays {o['now']} for {link}, the one on Rakuten's own page {o['rk']} for {own}."


def _reads():
    return "\n".join([f"| Extension | Its maker's list in the Chrome Web Store | What its own pages say |", "|---|---|---|"]
                     + [f"| {NAMES[k]} | {READS[k][0][0].upper() + READS[k][0][1:]} | {READS[k][1]} |" for k in ranked()])


def tokens(text, where=""):
    if "{{ext:" not in text:
        return text
    b, o = x._b(), offers()
    made = {**{k: (lambda v=v: v) for k, v in o.items() if isinstance(v, str)}, "where": _where, "pays": _pays, "reads": _reads, "less": _less, "count": lambda: _WORDS[len(NAMES)], "listed": lambda: _long(LISTED),
            "link": lambda: f"[{b.DOMAIN}/{SLUG}/?device=iphone&browser=safari](/{SLUG}/?device=iphone&browser=safari#bex)"}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)]()
    return re.sub(r"\{\{ext:([a-z]+)\}\}", one, text)


# ---- the box ----
STYLE = ("<style>.bexfirst{display:flex;flex-direction:column}.bexfirst .bex{order:1}.bexfirst .answer{order:2;margin-top:0}"
         ".bex{margin:0 0 20px;padding:14px 16px 4px;border:1px solid var(--line);border-radius:14px;background:var(--card)}.bex [hidden]{display:none!important}.bex p{margin:0 0 10px}"
         ".bexrow{display:flex;gap:10px;margin:0 0 12px}.bexrow label{flex:1 1 0;min-width:0;font-size:14px;font-weight:600}"
         ".bexrow span{display:block;position:relative;margin-top:4px}.bexrow span:after{content:\"\";position:absolute;right:14px;top:17px;width:8px;height:8px;border:solid var(--muted);border-width:0 2px 2px 0;transform:rotate(45deg);pointer-events:none}"
         ".bexrow select{-webkit-appearance:none;appearance:none;box-sizing:border-box;width:100%;height:46px;padding:0 32px 0 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);font:inherit;font-size:17px;font-weight:400;text-overflow:ellipsis}"
         ".bexrow select:focus-visible{outline:2px solid var(--link);outline-offset:1px}.bex .bexh{margin:0 0 6px;font-size:20px;line-height:1.3}.bex .bexn{font-size:14px;line-height:1.45;color:var(--muted)}"
         ".bexc{padding:12px 0;border-top:1px solid var(--line)}.bex .bext{display:flex;justify-content:space-between;gap:12px;margin:0 0 2px;font-size:18px;font-weight:700}.bext b{flex:none}"
         ".bex .bexs{font-size:15px;line-height:1.4;color:var(--muted)}.bexs:before{font-weight:700;content:\"\\2713\\00a0\"}.open>.bexs:before,.open>summary .bexs:before{content:\"?\\00a0\"}.no>.bexs:before,.no>summary .bexs:before,.safari>.bexs:before{content:\"\\2715\\00a0\"}"
         ".yes>.bexs{color:var(--text)}.bexw{font-size:16px;line-height:1.5}.bexc .btn{display:inline-flex;align-items:center;min-height:46px;box-sizing:border-box}"
         ".bexc:not(.yes) .needs{display:none}.bexd{margin:0 0 8px;font-size:15px;line-height:1.45}.bexd div{padding:7px 0;border-top:1px solid var(--line)}.bexd dt{font-weight:600}.bexd dd{margin:0}"
         ".bexc summary{cursor:pointer;list-style:none}.bexc summary::-webkit-details-marker{display:none}.bexc summary .bexs{display:block}.bexc[open] summary{margin-bottom:8px}.bexc summary .bext>span{flex:1}"
         ".bexc summary .bext:after{content:\"\";flex:none;align-self:center;width:8px;height:8px;margin:-5px 4px 0 0;border:solid var(--muted);border-width:0 2px 2px 0;transform:rotate(45deg)}.bexc[open] summary .bext:after{margin-top:5px;transform:rotate(-135deg)}"
         ".bex .fine.firstorder{margin:0 0 12px!important;padding:0}</style>")


def _btn(b, key):
    return f'<a class="btn small" rel="sponsored nofollow" data-go="{key}" data-pos="ext" href="{b.BASE}go/{key}/">{html.escape(b.LINKS[key]["button"])}</a>'


def _card(key, amount, body, seen, small=False):
    """One extension. The two that ask for it with $50 and more stand open, the smaller ones behind a press; all of them answer the same questions."""
    e, (how, said) = html.escape, seen["c"][key]
    top = f'<{"span" if small else "p"} class="bext"><span>{NAMES[key]}</span><b>{amount}</b></{"span" if small else "p"}><{"span" if small else "p"} class="bexs">{e(said)}</{"span" if small else "p"}>'
    return (f'<details class="bexc {how}" id="bex-{key}"><summary>{top}</summary>{body}</details>' if small else f'<div class="bexc {how}" id="bex-{key}">{top}{body}</div>')


def _rows(*rows):
    """Question and answer; a third value is the class of a line that stands only where the extension runs."""
    return '<dl class="bexd">' + "".join(f"<div{''.join(f' class={chr(34)}{c}{chr(34)}' for c in more)}><dt>{q}</dt><dd>{a}</dd></div>" for q, a, *more in rows) + "</dl>"


def box(b, tips):
    """The look-up. Its two fields are hidden until the script has run; without it the answer for Chrome on a computer and the tables below stand there."""
    e, o, all_ = html.escape, offers(), views()
    seen = all_[FIRST[0]][FIRST[1]]
    page = lambda slug, words: f'<a href="{b.BASE}{slug}/">{words}</a>'
    reads = lambda k: e(READS[k][1]) + "."
    cards = {
        "cos": _card("cos", o["cos"],
                     f'<p class="bexw">Join through a member\'s link, add it within {o["cosadd"]} and buy for {o["cosask"]} or more in the {o["coswin"]} after. Paid in gift-card rewards.</p>'
                     f'<p class="needs">{_btn(b, "capitaloneshopping")}</p>{tips.get("costip", "")}'
                     + _rows(("Last day to join", f"None stated in its offer terms, read {o['cosday']}."), ("What it reads", reads("cos") + " " + page("is-capital-one-shopping-safe", "Is it safe?")),
                             ("When you may remove it", f"Once the rewards are there. Removing it or changing its permissions during the trial period ends the bonus, and its help center asks for regular use for {o['cosuse']}.")), seen),
        "rk": _card("rk", seen["a"],
                    f'<p class="bexw needs"><strong>With the extension: {o["rk"]}.</strong> On Rakuten\'s own page: add it and make {o["rkbuys"]} within {o["rkwin"]}. One or the other, not both: {page("rakuten-50-extension-bonus-3-purchases", "how the two differ")}.</p>'
                    f'<p class="bexw"><strong>Without the extension: {o["now"]}.</strong> Join through a member\'s link and buy for {o["spend"]} within {o["window"]}. The button opens this offer.</p>'
                    f'<p>{_btn(b, "rakuten")}</p>{tips.get("tip", "")}'
                    + _rows(("Last day to join", f'<span id="bex-last"{" hidden" if o["over"] else ""}>{o["last"]}, 11:59 PM Pacific, through a member\'s link (read {o["linkday"]}).</span>'
                                                 f'<span id="bex-over"{"" if o["over"] else " hidden"} data-over="The last day we read, {o["last"]}, has passed. The amount and the day on the page you join from are the ones that count.">{over_now(o)}</span>'
                                                 f' <span class="needs">None stated on Rakuten\'s own page (read {o["rkday"]}).</span>'),
                            ("What it reads", reads("rk") + f" {page('rakuten-browser-extension-safe-privacy', 'What it collects, in full')}", "needs"),
                            ("When you may remove it", "Any time, if you joined through a member's link. From Rakuten's own page: only once the bonus is there.", "needs")), seen),
        "sb": _card("sb", f"up to ${best()['sb']:g}", _rows(("What it asks for", f"{o['shopbackjoin']}: join through a member's link and earn {o['shopbackask']} of confirmed cash back. {o['shopback']}: add the extension and use it once, where that offer stands among the Quests in your account."),
                                               ("Who says so", f"Doctor of Credit, {o['shopbackday']}; such offers vary, it says. ShopBack's own terms did not open for us."),
                                               ("Last day", "Not confirmed."), ("What it reads", reads("sb")), ("When you may remove it", "Not confirmed.")), seen, True),
        "tcb": _card("tcb", o["tcb"], _rows(("What it asks for", f"Joining from one of two partner pages ({page('does-topcashback-have-a-sign-up-bonus', 'which ones')}) and {o['tcbask']} of cash back within {o['tcbwin']}. It does not ask for the extension."),
                                            ("Last day", f"{o['tcbend']} (read {o['tcbday']})."), ("What it reads", reads("tcb")), ("When you may remove it", "Any time: the bonus does not ask for it.")), seen, True),
        "bf": _card("bf", o["bf"], _rows(("What it asks for", f"Joining through a member's link. By BeFrugal's page, those who join get it \"{e(o['bfask'])}\": {page('befrugal-sign-up-bonus-how-it-works', 'what counts')}. It does not ask for the extension."),
                                         ("Last day", f"None stated (read {o['bfday']})."), ("What it reads", reads("bf")), ("When you may remove it", "Any time: the bonus does not ask for it.")), seen, True)}
    options = lambda pairs, on: "".join(f'<option value="{v}"{" selected" if v == on else ""}>{n}</option>' for v, n in pairs)
    data = {"v": all_, "b": BROWSERS, "end": int(o["lastday"].replace("-", "")), "first": FIRST}
    return (f'{STYLE}<div class="bex" id="bex"><div class="bexrow" id="bex-in" hidden><label>Your device<span><select id="bex-d" autocomplete="off">{options(DEVICES, FIRST[0])}</select></span></label>'
            f'<label>Your browser<span><select id="bex-b" autocomplete="off">{options(BROWSERS[FIRST[0]], FIRST[1])}</select></span></label></div>'
            f'<div aria-live="polite"><p class="bexh"><strong id="bex-h">{e(seen["h"])}</strong></p><p class="bexn"><span id="bex-s">{e(seen["s"])}</span> Offers read {_days(o["cosday"], o["rkday"], o["linkday"])}. Referral links: we earn if you sign up.</p></div>'
            f'<noscript><p class="bexn">Choosing your own device needs JavaScript. The table further down has them all.</p></noscript>'
            f'<div id="bex-all">{"".join(cards[k] for k in seen["o"])}</div></div>'
            f'<script type="application/json" id="bex-f">{json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script>'
            f"<script>{b.served(JS.read_text()).strip()}</script>")


def _home(b):
    """The sentence on the home page, at the end of the small paragraph under the buttons that names the promo code page. True when it stands there."""
    f, words = b.OUT / "index.html", "Adding a shopping extension? "
    if not (HOME_ON and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return False
    page = f.read_text()
    if words not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*Promo code in hand\?(?:(?!</p>).)*(?=</p>)', page, re.S)):
        page = page[:m.end()] + f' {words}<a href="{b.BASE}{SLUG}/" style="color:inherit">See which ones pay a new member on your device</a>.' + page[m.end():]
        f.write_text(page)
    return words in page


def place():
    """The box, then the sentence on the home page (owner 2026-12-25). Returns what was done, in words."""
    b = x._b()
    return f"{_box_on_page(b)}, sentence on the home page: {'yes' if _home(b) else 'no'}"


def _box_on_page(b):
    """The box above the short answer on the screen and behind it in the file (what a program reads first is the answer). The build's own join line for the two programs goes, because
    each card has its button; the two order tips that stand under it move under the buttons they belong to. Returns what was done, in words."""
    b = x._b()
    f = b.OUT / SLUG / "index.html"
    if not (ON and f.exists() and JS.exists()):
        return "look-up on 0 pages"
    page = f.read_text()
    meta = re.search(r'<p class="meta">.*?</p>', page, re.S)
    answer = re.compile(r'<div class="answer">.*?</div>', re.S).search(page, meta.end()) if meta else None
    if not answer or 'id="bex"' in page:
        return "look-up on 0 pages"
    line, at = re.compile(r'\s*(<p class="(?:disclosure|minicta|fine)[^"]*">.*?</p>|<script>\[\]\.forEach.*?</script>)', re.S), answer.end()
    behind = []
    while m := line.match(page, at):
        behind.append(m.group(1))
        at = m.end()
    tips = {("costip" if "costip" in p[:40] else "tip"): p.replace('costip"', 'costip needs"', 1) for p in behind if p.startswith('<p class="fine firstorder')}
    kept = "".join(p for p in behind if p.startswith(('<p class="disclosure"', "<script>")))
    page = page[:meta.start()] + f'<div class="bexfirst">{page[meta.start():answer.end()]}{box(b, tips)}</div>{kept}' + page[at:]
    f.write_text(page)
    return f"look-up on 1 page, {len(tips)} of 2 order tips under its buttons"
