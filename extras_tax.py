"""Tax programs at Rakuten, one line each, from the newest reading (owner 2027-01-01).

The opening sentence and the first table of /rakuten-turbotax-cash-back-how-it-works/. The rates come from the morning reading (rates.py); H&R Block's two lines (filing online, software
download) from research/rate-tiers.json. research/tax-second-look.csv holds a later reading of the same day: H&R Block stood at 2% in the morning of January 1 and at up to 5% at 2:07 PM, and
three programs were read for the first time. It counts only until the next morning's reading.
  {{tax:lead}}   the sentence with every program's rate      {{tax:table}}   the table      {{tax:hr}}   H&R Block's two lines in words, {{tax:hrday}} with their day
Undo: git revert the publish; nothing else uses this file."""
import csv
import json
import re
from datetime import date
from pathlib import Path

import extras_tools as x

ROOT = Path(__file__).parent
WHAT = {   # program: (what earns by Rakuten's terms, what earns nothing); terms read January 1, 2027, TurboTax's December 28, 2026
    "TaxSlayer": ("The fee for a federal return filed online", "State returns, free returns, signing up without paying"),
    "TurboTax": ("The fee for a federal return filed online within 7 days of the click", "State returns, free returns, downloads and CDs"),
    "H&R Block": ("", "Free products, returns for earlier years, appointments and products at an office, Tax Pro, audit support"),
    "TaxAct": ("The fee for a federal return", "State, free, amended, late and rejected returns, downloads; any order with another discount"),
    "FreeTaxUSA": ("Nothing", "Everything"),
}
long = lambda iso: date.fromisoformat(iso).strftime("%B %-d, %Y")
pct = lambda r: float((re.search(r"[\d.]+", r) or ["0"])[0])


def now(b, store):
    """(day, rate) of the newest reading, or None when the store has none."""
    got = [(d, r) for d, r in (b.RATE_HIST.get(store) or {}).items()]
    got += [(r["date"], r["rate"]) for r in csv.DictReader((ROOT / "research" / "tax-second-look.csv").open()) if r["store"] == store]   # same day: the later reading stands last
    return max(reversed(got), key=lambda g: g[0]) if got else None


def lines(store, day):
    """{item: rate} of a store whose page lists more than one rate, when that list is of the same day; else {}."""
    got = json.loads((ROOT / "research" / "rate-tiers.json").read_text()).get("rakuten", {}).get(store) or {}
    return {i: r for r, items in got.get("tiers", []) for i in items} if got.get("day", "") >= day else {}


def _all(b):
    got = [(s, *n) for s in WHAT if (n := now(b, s))]
    return sorted(got, key=lambda g: (-pct(g[2]) if g[2] != "None" else 1))


def _say(rate):
    return "no cash back" if rate == "None" else rate[0].lower() + rate[1:]


def _lead(b):
    got = _all(b)
    day = max(g[1] for g in got)
    paid = [f"{_say(r)} at {s}" for s, d, r in got if r != "None" and d == day]
    none = [s for s, d, r in got if r == "None" and d == day]
    if not paid:
        return f"On {long(day)} Rakuten showed no cash back at any tax program this site reads."
    said = ", ".join(paid[:-1]) + " and " + paid[-1] if len(paid) > 1 else paid[0]
    return f"On {long(day)} Rakuten paid {said}" + (f", and nothing at {' or '.join(none)}." if none else ".")


def _hr(b):
    n = now(b, "H&R Block")
    it = lines("H&R Block", n[0])
    if it.get("DIY") and it.get("Software Downloads"):
        return f"{it['DIY']} on DIY filing, {it['Software Downloads']} on software downloads"
    return "No cash back shown" if n[1] == "None" else f"{n[1]} on paid products bought online"


def _hrday(b):
    return f"On {long(now(b, 'H&R Block')[0])}: {_hr(b)[0].lower() + _hr(b)[1:]}. In December 2026 Rakuten showed none."


def _table(b):
    out = ["| Program | Rakuten's rate | What earns | What earns nothing |", "|---|---|---|---|"]
    for s, d, r in _all(b):
        yes, no = WHAT[s]
        yes = yes or _hr(b)
        out.append(f"| {s} | {'No cash back' if r == 'None' else r} | {yes if r != 'None' or s == 'FreeTaxUSA' else 'Nothing while no rate is shown'} | {no} |")
    days = sorted({d for _, d, _ in _all(b)})
    return "\n".join(out) + f"\n\nRates read {' and '.join(long(d) for d in days)}, signed out. They change, sometimes within a day."


def tokens(text, where=""):
    if "{{tax:" not in text:
        return text
    b, made = x._b(), {"lead": _lead, "table": _table, "hr": _hr, "hrday": _hrday}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)](b)
    return re.sub(r"\{\{tax:([a-z]+)\}\}", one, text)
