#!/usr/bin/env python3
"""Checks every page in content/ against the site's writing rules. Exit 1 on any problem."""
import os
import re
import sys
from pathlib import Path

import extras_joined
import extras_spanish
import next_terms
from build import CATEGORIES, GENERATED, LINKS, TOPICS, faq_pairs, parse

ROOT = Path(__file__).parent
HYPE = r"\b(best|amazing|ultimate|unlock|unlocks|game-chang\w*|must-have|hack|hacks|no-brainer|incredible)\b"
BRITISH = r"\b(programme|programmes|traveller|travellers|authorised|cheque|centre|licence|favour|colour|cancelled|organis\w+)\b"
BAD_URL = r"(referyourchasecard|rakuten\.com/r/|americanexpress\.com/en-us/referral/|airbnb\.com/rp/)"

pages = [parse(p) for p in sorted((ROOT / "content").glob("*.md"))]
slugs = {p["slug"] for p in pages}
problems, notes = [], []
GROWN = 150   # words a page may stand over the limit because a table or a sentence that fills itself grew in the night (owner 2026-12-31: one morning's
              # card offers put a page 17 words over, and that alone would have stopped every publish, January's too). prove.sh stays strict: what is written by hand is shortened by hand
waits = extras_joined.waiting(parse)   # the page on January 2027 in content-next/ is held to the same rules (2026-12-23), as a warning until it is live
for p in pages + waits:
    s, body = p["slug"], p["body"]
    # the page in Spanish keeps the same rules in its own words (owner 2026-12-29): "cheque" is the right word there, and its title, description and opening name the last day to join
    es = p.get("lang") == extras_spanish.LANG
    sources, advice = ("## Fuentes", "no asesoría financiera") if es else ("## Sources", "not financial advice")

    def bad(msg):
        problems.append(f"{s}: {msg}")

    for k in ("title", "slug", "description", "checked"):
        if not p.get(k):
            bad(f"missing {k}")
    if len(p.get("description", "")) > 160:
        bad(f"description {len(p['description'])} chars")
    if not p["cta"] and not p.get("no_cta"):
        bad("no cta")
    if p.get("no_cta") and (re.search(r"/go/|HEYITS|data-go=", body) or re.search(r"button on this page|through the (?:link|button) (?:on|above|below)", body, re.I)):
        bad("cta: none, but the text carries or names a link that pays us")   # owner 2026-12-22
    words = len(re.sub(r"(?m)^(?:\| (?:The day (?:you|the card|it)|Two different days|Moves (?:only|even|if)) |- \*\*(?:1|[A-Z])(?: to [A-Z])?:\*\* )[^\n]*\n?", "", body).split())   # without the FSA page's two tables of plans, which fill themselves (extras_fsa.rules, again_table), and without the list of stores by letter (extras_gift.by_letter): it grows with a morning's reading and must never stop that morning's publish
    words -= sum(len(t.split()) for t in re.findall(r"(?m)^\| At the rates of [^\n]*\n(?:\|[^\n]*\n?)*", body))   # nor the table of what an order brings at both sites (build.py earnboth): its cells grow with the morning's rates (2026-12-23: nine words too many from December 29 on would have stopped every publish)
    words -= sum(len(t.split()) for t in re.findall(r"(?m)^\| Card \| Rakuten pays \| Earlier amount[^\n]*\n(?:\|[^\n]*\n?)*", body))   # nor the cards Rakuten pays more for today (build.py card_tokens): seven rows one day, nine the next (2026-12-31)
    # the rate tracker is written by rates.py and grows by one table row per tracked store
    # is-the-rakuten-50-bonus-real grows with what Rakuten's page shows in January: with another amount and no new last day it had 2,032 words, and that alone would have stopped every publish of that night (2026-12-23)
    most = 2000 if not next_terms.state() else 2100 if s == "is-the-rakuten-50-bonus-real" else 2020
    if (words < 430 or words > most) and s != "rakuten-cash-back-rates-today-by-store":
        if most < words <= most + GROWN and not os.environ.get("WTF_STRICT"):
            notes.append(f"{s}: {words} words, {words - most} over; shorten it by hand with the next change")
        else:
            bad(f"{words} words")
    # strip source list and link targets before word checks
    main = body.split(sources)[0]
    text = re.sub(r"\]\([^)]*\)", "]", main)
    text = re.sub(r"\bBest (Buy|Offer|Western)\b", "STORE", text)
    for m in re.finditer(HYPE, text, re.I):
        ctx = text[max(0, m.start() - 30):m.end() + 20].replace("\n", " ")
        bad(f"hype word '{m.group(0)}' in: …{ctx}…")
    for m in re.finditer(BRITISH, text.replace("cheque", "") if es else text, re.I):
        bad(f"British spelling '{m.group(0)}'")
    # Added 2026-12-03 (widened the same day to every Rakuten page): a Rakuten page may write its own button's link out in full, right under the disclosure,
    # because ChatGPT quotes "public referral links" written on a page and cannot see the /go/ redirect (robots-blocked).
    if re.search(BAD_URL, body) and not ("rakuten" in (p.get("cta") or []) and re.findall(BAD_URL, body) and all("HEYITS1923" in body[m.start():m.start()+80] for m in re.finditer(BAD_URL, body))):
        bad("contains a referral URL")
    if re.search(r"\b(click here|apply now|sign up today|you should apply)\b", text, re.I):
        bad("call to action in body")
    if re.search(r"\b(I|we) (tested|tried|used|recommend)\b", text):
        bad("first-person claim")
    if sources not in body:
        bad("no Sources section")
    elif len(re.findall(r"\]\(https?://", body.split(sources)[1])) < 2:
        bad("fewer than 2 sources")
    if len(faq_pairs(body)) != 3:
        bad(f"{len(faq_pairs(body))} quick answers parsed")
    if advice not in body:
        bad("no advice disclaimer")
    for target in re.findall(r"\]\((/[^)#]*)\)", body):
        t = target.split("?")[0].strip("/")   # a look-up opened on one store (?store=Dyson) is the page itself
        if (ROOT / "static" / t).is_file() if "ROOT" in globals() else (Path(__file__).parent / "static" / t).is_file():
            continue   # a file in static/ (calendar reminders, 2026-12-06), copied to the site root by build.py
        if not t.startswith("which-cash-back-site-pays-most-at-") and t not in slugs and t not in {x["slug"] for x in TOPICS.values()} | {"about", "disclosure", "how-we-check-facts", "offers", "ai-facts", "data", "how-long-has-each-rakuten-rate-lasted", "rakuten-stores-at-highest-rate-today", "rakuten-sign-up-bonus-today", "rakuten-rate-history", "rakuten-rates-after-cyber-monday-2026", "chase-sapphire-bonus-today", "is-rakuten-having-a-sale-today", "rakuten-cash-back-rate-changes-today", "rakuten-vs-befrugal-rates-today", "rakuten-vs-capital-one-shopping-rates-today","befrugal-cash-back-rates-today-by-store", "rakuten-big-deal-reveal-today", "which-cash-back-site-pays-most-today"} | {x["path"].strip("/") for x in CATEGORIES} | set(GENERATED):
            bad(f"broken internal link {target}")
    first = body.split("\n\n", 1)[0]
    if first.startswith("#") or len(first.split()) < 12:
        bad("first paragraph is not a standalone answer")
    if es and extras_spanish.facts()["open"]:
        for where, t in (("description", p["description"]), ("first paragraph", first)):
            if f"hasta el {extras_spanish.day(extras_spanish.facts()['end'])}" not in t:
                bad(f"the {where} does not name the last day to join")

# Owner 2026-12-22: eight pages called a typed rate "today's". /rakuten-cash-back-if-you-return-a-gift/ said "a $200 Kate Spade gift at today's 10%"
# on a day the store paid 2%. A rate that is called today's fills itself in ({{rate:Store}}, {{bfrate:Store}}, {{earnrows:100|...}}) or carries its day instead.
_NOW = re.compile(r"(?i)\b(today['’]s|right now|currently|this morning['’]s|at today)[^.|\n{]{0,70}?(?<![\d{:])\d+(?:\.\d+)?%")
_NOWISH = re.compile(r"(?i)\b(today|right now|currently|this week|this morning|tonight)\b")
_READ_ON = re.compile(r"(?i)\b(?:read|checked|on|as of) (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}\b")
_EACH_MORNING = {"rakuten-cash-back-rates-today-by-store",   # written anew by rates.py every morning
                 "rakuten-50-bonus-how-it-works"}             # its sums come from build.py with every reading
_DAYWORD = r"(?:today|this morning|this week|this month)"
_SAYS_NOW = re.compile(r"(?i)[^.|\n{}]{0,60}(?:"
                       rf"\b(?:read|checked|updated|loaded)(?: in full| again| for this page)? {_DAYWORD}\b|\bnot (?:read|confirmed) {_DAYWORD}\b(?!:? \[)|\bto the reader {_DAYWORD}\b"
                       rf"|\boffer(?: on [^.|\n{{]{{0,30}}?| seen)? today\b[^.|\n{{]{{0,60}}|\b(?:pay|pays|lists|open|listed)[^.|\n{{]{{0,24}} today(?= on the same|:(?! ?\[))|\bhas not (?:moved|changed) {_DAYWORD}\b)")
for _f in [*sorted((ROOT / "content").glob("*.md")), *sorted((ROOT / "content-next").glob("*.md"))]:
    _raw = _f.read_text().split("---", 2)[-1].split("## Sources")[0]   # the text before the numbers are filled in
    for _m in _NOW.finditer(_raw):
        problems.append(f"{_f.stem}: calls a typed number today's: \"{_m.group(0)}\"; write {{{{rate:Store}}}} or name its day")
    for _m in re.finditer(r"(?im)^##+ .*\btoday['’]?s?(?: [\w'’]+){0,2} rates?\b.*$|^\|[^\n{]*\b(?:today|right now|this week)\b[^\n{]*\|$(?=\n\|[-| :]+\|)", _raw):
        _sec = _raw[_m.end():].split("\n## ")[0]
        if _m.group(0).startswith("|"):
            _sec = _sec.lstrip("\n").split("\n\n")[0]   # the table under this head
        if "{{" not in _sec and re.search(r"(?i)\|\s*(?:up to )?\d+(?:\.\d+)?%[^|\n]*\|", _sec):
            problems.append(f"{_f.stem}: \"{_m.group(0).strip('# ')[:90]}\" stands over typed rates; use {{{{earnrows:100|...}}}} or {{{{rate:Store}}}}")
    # Owner chat 2026-12-22, second look (the operator read 90 pages: "an assistant drops the date and keeps right now 15%"): "read today", "not confirmed
    # today", "the public offer today is 75,000 points" were true on the day they were typed, up to 32 days ago. The day is named, or the figure fills itself in.
    _said = re.sub(r"(?m)^#.*$", "", re.sub(r"\]\([^)]*\)", "]", re.sub(r'"[^"\n]{0,300}"', '""', _raw)))   # not a heading, not somebody else's words
    for _m in _SAYS_NOW.finditer(_said if _f.stem not in _EACH_MORNING else ""):
        problems.append(f"{_f.stem}: \"{_m.group(0).strip()[:110]}\" is false tomorrow; name the day it was read, or let the figure fill itself in")
    _head = _f.read_text().split("---", 2)[1]
    _t, _d = (re.search(rf"(?m)^{_k}:(.*)$", _head) for _k in ("title", "description"))
    if _f.stem not in _EACH_MORNING and _t and _d and _NOWISH.search(_t.group(1)) and "{{" not in _d.group(1) and _READ_ON.search(_d.group(1)):
        problems.append(f"{_f.stem}: the title says today and the description gives a typed reading of another day; write {{{{rates_read}}}} and {{{{rate:Store}}}}")

# Freshness of the built store pages: `check.py --built`, run after build.py. publish.sh runs check.py before the build,
# when docs/ still holds yesterday's pages, so this is not on by default; build.py raises on the same list every build.
if "--built" in sys.argv:
    from build import store_freshness_problems, store_reading
    stale = store_freshness_problems(pages)
    problems += stale
    print(f"{sum(1 for p in pages if store_reading(p['slug']))} built store pages compared with the newest reading, {len(stale)} stale")

# 2026-12-11 (the owner: "yes i approve and execute"): the four pages that took last week's sign-ups stay at their Dec 6 text
# (commit 2e9a08c0) through 2026-12-13, so the read of that build is clean. No re-dating, no new lines. Ends by itself on 12-14.
# A desk that meets this: leave the page alone (git checkout 2e9a08c0 -- content/<slug>.md) and do other work.
import datetime as _dt, subprocess as _sp
if _dt.datetime.now() < _dt.datetime(2026, 12, 13, 17, 0):  # ends 5 PM Sunday 12-13 (operators' relay of the plan's end, 12-13)
    for _s in ("rakuten-referral-link-december-2026", "capital-one-shopping-referral-link-december-2026",
               "rakuten-sign-up-bonus-december-2026", "cash-back-sign-up-bonuses-compared"):
        _was = _sp.run(["git", "show", f"2e9a08c0:content/{_s}.md"], capture_output=True, text=True, cwd=ROOT).stdout
        if _was and _was != (ROOT / "content" / f"{_s}.md").read_text():
            problems.append(f"{_s}: FROZEN at its Dec 6 text until 2026-12-14 (the owner's rescue plan); restore with: git checkout 2e9a08c0 -- content/{_s}.md")

# Owner 2026-12-14 (outside audit found the cloud workflow still starting a reader that publish.sh had switched off): a reader
# behind a switch file must be behind it on EVERY path that starts it. SWITCHED = {reader script: its switch file}; every line
# in a shell script or workflow that runs the reader must test the switch on that same line. A new switch gets one line here.
SWITCHED = {"cos_rates.py": "research/cos-reader-on"}
for _f in [ROOT / "publish.sh", *sorted(ROOT.glob("*.sh")), *sorted((ROOT / ".github" / "workflows").glob("*.yml"))]:
    if not _f.exists():
        continue
    for _n, _l in enumerate(_f.read_text().splitlines(), 1):
        for _r, _sw in SWITCHED.items():
            if re.search(rf"python\S*\s+{re.escape(_r)}", _l) and f"[ ! -f {_sw} ] ||" not in _l:
                problems.append(f"{_f.relative_to(ROOT)}:{_n}: starts {_r} without its switch ({_sw}); put '[ ! -f {_sw} ] ||' at the start of the line")

# Owner 2026-12-21: the offer box beside the join buttons kept its light cream in dark mode, so the pale grey words on it could hardly be read, on 193
# pages from December 5 on. In style.css a rule with a fixed background names its words' colour too, and the other way round, or has a partner of the
# same name in a dark-mode block. (research/private/contrast.py reads the built pages themselves, in both modes.)
READABLE = {".calctabs button.on", ".ask button"}   # looked at: white on the dark header blue in both modes; the browser's own black on white
_css = re.sub(r"/\*.*?\*/", "", (ROOT / "style.css").read_text(), flags=re.S)
_dark = " ".join(re.findall(r"@media \(prefers-color-scheme: dark\) \{((?:[^{}]*\{[^{}]*\})*)\s*\}", _css))
_fixed = r"\s*:\s*(?:#[0-9a-fA-F]{3,8}|white|black|rgb\()"
for _sel, _rule in re.findall(r"([^{}]+)\{([^{}]*)\}", _css):
    _sel = " ".join(_sel.split())
    if (bool(re.search(r"background(?:-color)?" + _fixed, _rule)) != bool(re.search(r"(?<![-\w])color" + _fixed, _rule))
            and _sel not in READABLE and not re.search(r"(?:^|[}\s])" + re.escape(_sel) + r"\s*\{", _dark)):
        problems.append(f"style.css: '{_sel}' fixes only its background or only its words; in dark mode they can come too close to read")

# Owner 2026-12-22: the contact page and the question box gave an address of ours that did not exist, for 32 days; every mail to it went back.
# A mail server says yes to any name at first, so only a mail that arrived proves an address. Send one, see it arrive, then add the name here.
MAILBOXES = {"team"}
for _f in [*(ROOT / "content").glob("*.md"), *(ROOT / "static").rglob("*.txt"), *(ROOT / "static").rglob("*.html"), *ROOT.glob("*.py"), *ROOT.glob("*.js"), *ROOT.glob("*.html")]:
    for _a in sorted(set(re.findall(r"([\w.+-]+)@(?:itsworththefee\.com|\{DOMAIN\})", _f.read_text(errors="replace"))) - MAILBOXES):
        problems.append(f"{_f.relative_to(ROOT)}: prints {_a}@, an address nobody has shown to take mail (MAILBOXES in check.py)")
# Owner chat 2026-12-22: our own numbers, the owner's name and the like never go into this public project (public_words.py; docs/ is looked at after the build, all_ran.py).
import public_words
problems += public_words.find("source")
# Owner 2026-12-22: three rows of the public bonus file held a Capital One Shopping invitation address, while /data/ says the files hold no referral link.
for _f in sorted((ROOT / "research").glob("*.csv")):
    _n = len(re.findall(r"https?://[a-z0-9.-]+/(?:r|invite|ref|refer)/[A-Za-z0-9-]{8,}|referralCode=\w", _f.read_text(errors="replace")))
    if _n:
        problems.append(f"{_f.relative_to(ROOT)}: {_n} invitation or referral addresses in a data file; write only the site's plain address")
later = [x for x in problems if waits and extras_joined.SLUG in x.split(":")[0]]   # a fault of a page nobody can see yet may not stop the site
problems = [x for x in problems if x not in later]
print(f"{len(pages)} pages checked, {len(problems)} problems")
for x in notes:
    print("   note: " + x)
for x in problems:
    print(" -", x)
for x in later:
    print("warning: the page that waits for January:", x)
# a warning, not a failure: search results cut a long title, and " | Worth the Fee" is added to each
long_titles = sorted(((len(p["title"]), p["slug"]) for p in pages if len(p.get("title", "")) > 70), reverse=True)
if long_titles:
    print(f"warning: {len(long_titles)} content titles are over 70 characters")
    for n, s in long_titles:
        print(f" ~ {n} chars: {s}")
# a warning, not a failure: sentences that name December 31 and would not take their January wording (next_terms.py)
for x in next_terms.lost() if not next_terms.state() else []:
    print("warning: January wording no longer finds this sentence:", x)
# a warning, not a failure: pages that carry a card or cash back offer and were last checked more than 14 days ago, oldest
# first, so the daily job can refresh them
from extras_data import STALE_DAYS, stale_offer_pages
old = stale_offer_pages(pages)
if old:
    print(f"warning: {len(old)} offer pages were last checked more than {STALE_DAYS} days ago")
    for age, checked, s, keys in old:
        print(f" ~ {age} days (checked {checked}): {s} [{', '.join(keys)}]")
sys.exit(1 if problems else 0)
