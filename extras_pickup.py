"""Orders bought online and picked up in the store (owner 2026-12-23).

On the last day before Christmas a parcel comes too late, and some forty store pages said "Pickup: not confirmed". What the readings say:
- The rate list on a store's own Rakuten page can have a line for pickup (Ulta on December 23: 10% picked up, 2% on everything else). That is
  the only place where Rakuten promises it. It comes from research/rate-tiers.json at every build, so a line that has gone is gone here too.
- Rakuten's page on pickup orders names six stores (URL and NAMED below, read by a person on the day in READ), and its guide to shopping with an
  AI assistant tells the shopper to "ship rather than pick up in store". The two do not agree: at these stores it may earn, and we say so.
  (The first text of 10:47 AM said that it earns there. A second reader found the guide's sentence told wrongly; corrected the same morning.)
  {{pickup:lead}}    a whole sentence on the stores with a line of their own, or nothing
  {{pickup:desc}}    the same for a description: "10% at Ulta on orders you pick up in the store, ", or nothing
  {{pickup:answer}}  "At Ulta, yes: ... Elsewhere it may, but Rakuten does not promise it, and its own pages do not agree."
  {{pickup:table}}   store, rate, "Is pickup promised?"
  {{pickup:Ulta}}    one store's list as a sentence with its day; it stays true when the line has gone
  {{pickup:day}}     the day Rakuten's page on pickup orders was read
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


def short():
    return " and ".join(f"{r} at {s}" for s, r, _ in own())


def dated(today):
    """True while a gift can still be picked up before Christmas and a store's own list pays well for it."""
    return today <= LAST and any(_b()._pct(r) >= 3 for _, r, _ in own())


def _page(b, store):
    slug = b.page_slug(store)
    return f"[{store}](/{slug}/)" if slug else store


def table():
    b, mine = _b(), {s: (r, o) for s, r, o in own()}
    rows = [f"| {_page(b, s)} | {r} picked up, {o} shipped | Yes: its rate list names it |" for s, (r, o) in mine.items()]
    rest = []
    for s in NAMED:
        rate = b.RATE_HIST.get(s, {}).get(b.RATE_DAY, "")
        if s in mine or s == "Verizon" or rate in ("", "None"):   # Verizon: a sum for a new phone line, no gift
            continue
        got = b.item_list("rakuten", s)
        most = next((r for r, items in got[1] if any(re.match(r"(?i)all other", i) for i in items)), "") if got and got[0] == b.RATE_DAY else ""
        said = f"{most} on most items, {b._shown(rate).replace(' cash back', '')} on a few" if most and most.lower() != rate.lower() else rate[0].lower() + rate[1:]
        rest.append((-b._pct(most or rate), s, f"| {_page(b, s)} | {said} | No: only named on its page about pickup |"))
    rows += [x[2] for x in sorted(rest)]
    return "\n".join([f"| Store | Rakuten rate, {_said(b.RATE_DAY)} | Does Rakuten promise it for pickup? |", "|---|---|---|", *rows])


def tokens(text, where=""):
    if "{{pickup:" not in text:
        return text
    b = _b()

    def say(m):
        what = m.group(1)
        if what == "day":
            return _said(READ)
        if what == "lead":
            return "".join(f"An order at {s} that you place online and pick up in the store showed {r} on {_said(b.RATE_DAY)} ({o} when it is shipped). " for s, r, o in own())
        if what == "desc":
            return f"{short()} on orders you pick up in the store, " if own() else ""
        if what == "answer":
            if not own():
                return f"It may, but Rakuten does not promise it: its own pages do not agree, and on {_said(b.RATE_DAY)} no store's rate list had a line for pickup."
            return "At " + " and ".join(f"{s}, yes: on {_said(b.RATE_DAY)} Rakuten's rate list for {s} had two lines, {r} on orders picked up in the store and {o} on everything else that earns" for s, r, o in own()) \
                + ". Elsewhere it may, but Rakuten does not promise it, and its own pages do not agree."
        if what == "table":
            return table()
        if what not in b.RATE_HIST:
            raise SystemExit(f"{{{{pickup:{what}}}}} names a store that is not in the readings ({where})")
        for s, r, o in own():
            if s == what:
                return f"On {_said(b.RATE_DAY)} Rakuten's rate list for {s} had two lines: {r} on orders picked up in the store and {o} on everything else that earns."
        day = max(b.RATE_HIST[what])
        return f"On {_said(day)} Rakuten's page for {what} had no line of its own for pickup orders."
    return re.sub(r"\{\{pickup:([^{}|]+)\}\}", say, text)
