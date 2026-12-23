"""Can I pay with a gift card and still get Rakuten cash back? The answer store by store, from research/gift-card-rules.csv (giftcards.py reads it each morning).

  {{gift:n}}        stores with a rate at Rakuten this morning whose own terms say that what is paid with a gift card earns nothing        {{gift:list}}   their names, a line for each few letters
  {{gift:silent}}   stores with a rate whose terms were read and do not say what happens to an order paid with one
  {{gift:out}}      stores with a rate whose terms name gift cards among what earns nothing, bought or used to pay         {{gift:of}}   stores with a rate whose terms were read
  {{gift:help}}     the stores Rakuten's help page adds to them         {{gift:span}}   "read December 24, 2026" or "read between December 2 and December 23, 2026"
  {{gift:rows:Target|Walmart|Nike}}   a table: the card you hold, Rakuten's rate this morning, an order paid with that card

Owner 2026-12-23, from the demand specialist ("visa gift card" 3,685 searches at Bing in the week to December 19) and a helper who read 74 stores' terms word by word."""
import re
import sys
from datetime import date

import giftcards


def _b():
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "RATE_HIST") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _and(x):
    x = list(x)
    return "".join(x) if len(x) < 2 else ", ".join(x[:-1]) + " and " + x[-1]


# what people hold after Christmas besides gift cards, and what the same terms say of it (a helper's table, 2026-12-23)
ALSO = {"Kohl's": "the part paid with Kohl's Cash earns nothing", "Macy's": "the part paid with Star Dollars earns nothing", "Ulta": "the part paid with Ulta rewards earns nothing",
        "Sephora": "the part paid with rewards earns nothing", "Gap": "the part paid with reward points earns nothing", "PetSmart": "the part paid with Treats Rewards earns nothing",
        "Foot Locker": "the part paid with FLX cash earns nothing", "Dermstore": "the part paid with rewards earns nothing", "HP": "the part paid with rewards earns nothing"}


def by_letter(names, most=24):
    """The names as a short list a person can run down: "- **C to D:** Cabela's, ...". A new line begins with a new first letter once a line holds `most` names."""
    lines = []
    for s in names:
        k = s[0].upper() if s[0].isalpha() else "1"
        if not lines or (k != lines[-1][1] and len(lines[-1][2]) + sum(1 for x in names if (x[0].upper() if x[0].isalpha() else "1") == k) > most):
            lines.append([k, k, []])
        lines[-1][1] = k
        lines[-1][2].append(s)
    return "\n".join(f"- **{a if a == z else a + ' to ' + z}:** {', '.join(n)}" for a, z, n in lines)


def paying(b, rows):
    """Stores with a rate this morning whose own terms leave out what is paid with a gift card."""
    return sorted((s for s, r in rows.items() if r["rule"] == "pay" and b.RATE_HIST.get(s, {}).get(b.RATE_DAY, "None") != "None"), key=str.lower)


def order_line(store, rows=None):
    """For a new member's first order at a store: use a card of your own. "" where nothing is known or needed."""
    g = giftcards.rule(store, rows)
    if not g or g[0] == "none":
        return ""
    if g[0] == "named":
        return "Its terms do not say what happens to an order paid with a gift card, so use a card of your own for this one. "
    what = {"part": "the part you pay with a gift card", "order": "an order paid with a gift card"}.get(g[1], "what you pay with a gift card")
    return f"The same goes for {what}" + (f" (Rakuten's help page, read {_long(g[2])})" if g[3] in ("help", "both") else "") + ", so use a card of your own for this order. "


def note(store, text, rows=None):
    """Our short note on a store, with paying by gift card in it where the store's terms leave that out and the note does not say so."""
    g = giftcards.rule(store, rows)
    if not text:
        return "what is paid with a gift card earns nothing" if g and g[0] == "pay" else text
    if not g or g[0] != "pay" or re.search(r"redeem|gift cards? \(bought or used|paid (?:for )?with (?:an? )?gift card|paying with (?:an? )?gift card", text):
        return text
    if re.search(r"\bgift cards\b", text):
        return re.sub(r"\bgift cards\b", "gift cards (bought or used to pay)", text, count=1)
    return text + "; what is paid with a gift card earns nothing"


def tokens(text, where=""):
    if "{{gift:" not in text:
        return text
    b, rows = _b(), giftcards.load()
    if not rows:
        raise SystemExit(f"{{{{gift:...}}}} is used but research/gift-card-rules.csv is empty ({where})")
    pay = paying(b, rows)

    def table(names):
        out = ["| The card you hold | Rakuten's rate, " + date.fromisoformat(b.RATE_DAY).strftime("%B %-d") + " | An order paid with that card |", "|---|---|---|"]
        for s in names:
            if s not in b.RATE_HIST:
                raise SystemExit(f"{{{{gift:rows}}}} names {s}, which is not in the readings ({where})")
            rate, g, slug = b.RATE_HIST[s].get(b.RATE_DAY, "None"), giftcards.rule(s, rows), b.page_slug(s)
            said = ("Rakuten shows no cash back there now" if rate == "None" else "Not read" if not g else
                    {"part": "The part paid with it earns nothing", "order": "Earns nothing"}.get(g[1], "What is paid with it earns nothing") + (", by Rakuten's help page" if g[3] in ("help", "both") else "") if g[0] == "pay" else
                    ("Not said in the store's terms" if g[0] == "named" else "The store's terms do not mention gift cards") + (f"; {ALSO[s]}" if s in ALSO else ""))
            out.append(f"| {f'[{s}](/{slug}/)' if slug else s} | {'None' if rate == 'None' else rate} | {said} |")
        return "\n".join(out)

    def span():
        d = sorted(rows[s]["read"] for s in pay)
        return f"read {_long(d[-1])}" if d[0] == d[-1] else f"read between {date.fromisoformat(d[0]):%B %-d} and {_long(d[-1])}"

    # out of the two counts: shops that sell nothing but gift cards, where some cards earn
    known = lambda rules: str(sum(1 for s, r in rows.items() if r["rule"] in rules and s not in ("Giftcards.com", "CardCash") and b.RATE_HIST.get(s, {}).get(b.RATE_DAY, "None") != "None"))
    silent = lambda: str(sum(1 for s, r in rows.items() if r["rule"] != "pay" and s not in giftcards.HELP and b.RATE_HIST.get(s, {}).get(b.RATE_DAY, "None") != "None"))
    made = {"n": lambda: str(len(pay)), "out": lambda: known(("pay", "named")), "of": lambda: known(("pay", "named", "none")), "silent": silent, "list": lambda: by_letter(pay), "span": span,
            "help": lambda: _and(sorted(s for s in giftcards.HELP if s not in pay))}

    def one(m):
        if m.group(1) == "rows" and m.group(2):
            return table([x.strip() for x in m.group(2)[1:].split("|")])
        if m.group(1) not in made or m.group(2):
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)]()
    return re.sub(r"\{\{gift:([a-z]+)(:[^}]+)?\}\}", one, text)
