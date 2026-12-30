"""Home page: "What do you want to do?" (owner 2026-12-28 for the 29th).

Ten sentences, each leading to a small tool, had grown into one block of running text under the three buttons. The same links now stand in three groups, one line each, big enough for a thumb.
Nothing is added and nothing is lost: the lines are made from the sentences the other modules put there, after all of them have run, so a sentence that leaves by its date leaves here too.
A link this file does not know stands in a fourth group with its own words. Undo: ON = False."""
import html
import re
from datetime import date, datetime

import extras_tools as x
from extras_joined import pacific

ON = True
GROUPS = ("Get a sign-up bonus", "Buy something online", "Choose an Amex card", "More")
# address: (group, words); {usd} is the first dollar amount of the old sentence, so no amount is typed here
WAYS = {
    "rakuten-bonus-qualifying-purchase-what-counts": (0, "Is what you buy anyway enough for Rakuten's {usd}?"),
    "sign-up-bonus-no-bank-account-no-credit-check": (0, "Without a bank account or a credit check"),
    "browser-extensions-that-pay-new-users": (0, "Browser extensions that pay new users"),
    "cash-back-calculator": (1, "Cash back calculator: your store, your amount"),
    "promo-code-or-cash-back": (1, "Promo code or cash back: which is more?"),
    "rakuten-new-years-sale-2027": (1, "Rakuten's New Year's sale: buy now or wait?"),
    "cash-back-button": (1, "On a store's website now? See its cash back"),
    "paypal-honey-firefox-december-30-2026": (1, "Honey and Firefox, December 30: what works instead"),
    "amex-platinum-referral-link-december-2026": (2, "Platinum referral link: the offer, the {usd} fee, who should wait"),
    "amex-cards-with-no-annual-fee": (2, "No annual fee: what six cards give back"),
}
STYLE = ("<style>.ways{display:grid;gap:18px 28px;margin:0 0 4px;font-size:17px;line-height:1.35}.wayt{font-weight:700}.ways small{display:block;font-size:14px;opacity:.85}.ways ul{list-style:none;margin:4px 0 0;padding:0}"
         ".ways li{margin:0;border-top:1px solid rgba(255,255,255,.22)}.ways a{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:46px;padding:6px 0;box-sizing:border-box;color:inherit;text-decoration:none}"
         ".ways a::after{content:\"\\203A\";font-size:22px;line-height:1}.ways a:hover,.ways a:focus-visible{text-decoration:underline}@media(min-width:760px){.herocta{display:flex;flex-wrap:wrap;gap:10px}.ways{grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}}</style>")


# pages that no other module leads to: (group, address, words); each stands at the end of its group for as long as the page exists
OWN = ((2, "card-credits-checklist-2027", "2027 card credits: last days, to tick off"),)
# the same link in other words up to and including a day, the first day that is not over counts: (last day, words, place on the page) (owner 2026-12-30)
BEFORE = {"card-credits-checklist-2027": ((date(2026, 12, 31), "Card credits that end December 31: what still uses them up", "#by-december-31"),
                                          (date(2027, 1, 10), "Card credits that started again on January 1, to tick off", ""))}


def _until(b):
    """The last day to join, as last read on Rakuten's page; nothing once that day is over."""
    m = re.match(r"([A-Z][a-z]+ \d+), (\d{4})(, .+)", b.live_tokens("{{rkbonus:last}}", "home"))
    return f"<small>Last day to join: {m[1]}{m[3]}</small>" if m and datetime.strptime(f"{m[1]} {m[2]}", "%B %d %Y").date() >= pacific() else ""


def place():
    b = x._b()
    f = b.OUT / "index.html"
    page = f.read_text() if ON and f.exists() else ""
    block = re.search(r'(<p class="herocta">.*?</p>)((?:<p class="lede"[^>]*>(?:(?!</p>).)*</p>)+)', page, re.S)
    if not block or 'class="ways"' in page:
        return "off"
    got, seen = {}, set()
    for m in re.finditer(r'((?:(?!<a |</a>).)*)<a href="([^"]+)"[^>]*>(.*?)</a>', re.sub(r"</?p[^>]*>", " ", block[2]), re.S):
        before, href, words = m.groups()
        slug = href.strip("/").split("/")[-1]
        if href in seen:
            continue
        seen.add(href)
        at, line = WAYS.get(slug, (3, ""))
        usd = re.search(r"\$[\d,]+", words)
        if "{usd}" in line and not usd:
            line = ""   # the sentence says it in other words now: those stand
        line = html.escape(line.replace("{usd}", usd[0] if usd else ""), False) if line else words
        line = f"<span>{line}{_until(b)}</span>" if slug == next(iter(WAYS)) else line
        got.setdefault(at, []).append((list(WAYS).index(slug) if slug in WAYS else 99, f'<li><a href="{href}">{line}</a></li>'))
    n = len(re.findall(r"<a ", block[2]))
    if len(seen) != n or n < 4:
        return f"NOT PLACED: {n} links in the old block, {len(seen)} understood"
    for at, slug, words in OWN:
        words, spot = next(((w, s) for day, w, s in BEFORE.get(slug, ()) if pacific() <= day), (words, ""))
        if (b.OUT / slug / "index.html").exists():
            got.setdefault(at, []).append((98, f'<li><a href="{b.BASE}{slug}/{spot}">{html.escape(words, False)}</a></li>'))
            n += 1
    out = "".join(f'<div><div class="wayt">{GROUPS[k]}</div><ul>{"".join(l for _, l in sorted(got[k]))}</ul></div>' for k in sorted(got))
    f.write_text(page[:block.start(2)] + f'{STYLE}<div class="ways">{out}</div>' + page[block.end(2):])
    return f"{n} links in {len(got)} groups"
