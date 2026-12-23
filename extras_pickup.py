"""Orders bought online and picked up in the store (owner 2026-12-23).

On the last day before Christmas a parcel comes too late, and some forty store pages said "Pickup: not confirmed". Two readings say more:
Rakuten's own page on pickup orders names six stores (URL and NAMED below, read by a person on the day in READ), and the rate list on a store's
own Rakuten page can have a line for pickup (Ulta on December 23: 10% picked up, 2% on everything else). The second comes from
research/rate-tiers.json at every build, so a line that has gone from the store's page is gone here the same morning.
  {{pickup:own}}     "Ulta showed 10% on orders picked up in the store and 2% on all others", for a sentence that has named the day
  {{pickup:short}}   "10% at Ulta and 7% at Macy's": the two highest firm rates for such orders
  {{pickup:Ulta}}    the same about one store as a sentence with its day; it stays true when the line has gone
  {{pickup:day}}     the day Rakuten's page was read
Until the evening of December 24 the note under the Rakuten buttons and the line of dates on the most visited pages say it too (LAST)."""
import re
import sys
from datetime import date

URL = "https://www.rakuten.com/buy-online-pickup-in-store"
READ = "2026-12-23"
NAMED = ("Best Buy", "Dick's Sporting Goods", "Kohl's", "Macy's", "PetSmart", "Verizon")
LAST = "2026-12-24"   # undo of the two dated places: an earlier day
PAGE = "rakuten-cash-back-last-minute-gifts-december-2026"
_LINE = re.compile(r"(?i)\bin[- ]store pick[- ]?up\b|\bpick(?:ed)?[- ]?up in[- ]store\b|\bbuy online,? pick")


def _b():
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "RATE_HIST") and hasattr(m, "layout"):
        return m
    import build
    return build


def _said(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def own():
    """[(store, rate for pickup orders, rate for all others)] at the stores whose list of this morning has a line for pickup."""
    b, out = _b(), []
    b.item_list("rakuten", "Ulta")   # fills the lists
    for store in sorted(b._LISTS.get("rakuten", {})):
        got = b.item_list("rakuten", store)
        if not got or got[0] != b.RATE_DAY:
            continue
        mine = next((r for r, items in got[1] if any(_LINE.search(i) for i in items)), "")
        rest = next((r for r, items in got[1] if any(re.match(r"(?i)all other", i) for i in items)), "")
        if mine and rest and mine != rest:
            out.append((store, mine, rest))
    return out


def rates():
    """[(number, store, rate)] of firm percentages on pickup orders this morning, highest first."""
    b, mine = _b(), {s: r for s, r, _ in own()}
    for s in NAMED:
        r = b.RATE_HIST.get(s, {}).get(b.RATE_DAY, "")
        if s not in mine and re.fullmatch(r"[\d.]+%", r):
            mine[s] = r
    return sorted(((b._pct(r), s, r) for s, r in mine.items()), key=lambda x: (-x[0], x[1]))


def short():
    top = rates()[:2]
    return " and ".join(f"{r} at {s}" for _, s, r in top)


def dated(today):
    """True while a gift can still be picked up before Christmas and one of the rates is worth the way."""
    return today <= LAST and bool(rates()) and rates()[0][0] >= 3


def tokens(text, where=""):
    if "{{pickup:" not in text:
        return text
    b = _b()

    def say(m):
        what = m.group(1)
        if what == "day":
            return _said(READ)
        if what == "short":
            return short()
        if what == "own":
            got = [f"{s} showed {r} on orders picked up in the store and {o} on all others" for s, r, o in own()]
            return " and ".join(got) or "no store's own rate list had a line for pickup orders"
        if what not in b.RATE_HIST:
            raise SystemExit(f"{{{{pickup:{what}}}}} names a store that is not in the readings ({where})")
        for s, r, o in own():
            if s == what:
                return f"On {_said(b.RATE_DAY)} Rakuten's rate list for {s} had two lines: {r} on orders picked up in the store and {o} on everything else that earns."
        day = max(b.RATE_HIST[what])
        return f"On {_said(day)} Rakuten's page for {what} had no line of its own for pickup orders."
    return re.sub(r"\{\{pickup:([^{}|]+)\}\}", say, text)
