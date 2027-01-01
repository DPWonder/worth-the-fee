"""TurboTax: what comes back on the federal fee at BeFrugal and at Rakuten (owner 2026-12-28).

The tables and sums of /rakuten-turbotax-cash-back-how-it-works/. They follow the mornings' readings, so the page is right on the day somebody files:
  {{turbo:lead}}    one fee, three sums      {{turbo:table}}   six fees      {{turbo:bonus}}   the fee that brings BeFrugal's $10      {{turbo:bf}}   BeFrugal's rate since December
When a site shows no percentage on the newest morning, its sums make way for a sentence that says so. Undo: git revert the publish; nothing else uses this file."""
import csv
import re
from datetime import date
from pathlib import Path

import extras_tools as x

ROOT = Path(__file__).parent
STORE, FEES, FEE = "TurboTax", (50, 80, 120, 150, 200, 300), 120


def _usd(cents):
    return f"${cents / 100:,.2f}".replace(".00", "")


def _long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def _rates(b):
    """(BeFrugal's reading as the sums use it or None, Rakuten's percentage or None)"""
    rk = x._rate((b.RATE_HIST.get(STORE) or {}).get(b.RATE_DAY))
    return x.bf_for(b, STORE, b.RATE_DAY), rk[0] if rk else None


def _sums(bf, rk, fee):
    return (x.bf_cents(fee, bf, True) if bf else None, x.bf_cents(fee, bf) if bf else None, x._cents(fee, rk) if rk else None)


def _lead(b):
    bf, rk = _rates(b)
    new, old, rak = _sums(bf, rk, FEE)
    said = [] if not bf else [f"{_usd(new)} at BeFrugal on your first order there"] + ([f"{_usd(old)} on a later one"] if old != new else [])
    said += [f"{_usd(rak)} at Rakuten"] if rk else []
    if not said:
        return f"On {_long(b.RATE_DAY)} neither BeFrugal nor Rakuten showed a percentage for TurboTax."
    return f"A ${FEE} federal fee brings " + (", ".join(said[:-1]) + " and " + said[-1] if len(said) > 1 else said[0]) + "."


def _table(b):
    bf, rk = _rates(b)
    cell = lambda v: _usd(v) if v is not None else "Nothing shown"
    out = ["| Federal fee | BeFrugal, first order | BeFrugal, later order | Rakuten |", "|---|---|---|---|"]
    return "\n".join(out + [f"| ${f} | " + " | ".join(cell(v) for v in _sums(bf, rk, f)) + " |" for f in FEES]) + f"\n\nRates read {_long(b.RATE_DAY)}."


def _bonus(b):
    bf, _ = _rates(b)
    if not bf:
        return ""
    fee = next(f for f in range(1, 2000) if x.bf_cents(f, bf, True) >= 1000)
    return f"At the rates of {_long(b.RATE_DAY)}, a first order with a federal fee of ${fee} earns that $10 of cash back."


def _both(b):
    """What a new member gets for one fee at each site: cash back and bonus side by side, never added up, because Rakuten's bonus is not confirmed for tax software (owner 2027-01-01)."""
    bf, rk = _rates(b)
    new, _, rak = _sums(bf, rk, FEE)
    cell = lambda v: _usd(v) if v is not None else "Nothing shown"
    ten = "$10, because the cash back reaches $10" if new and new >= 1000 else "$10 once your cash back there reaches $10"
    return ("| | Rakuten | BeFrugal |\n|---|---|---|\n" + f"| Cash back | {cell(rak)} | {cell(new)}, first order |\n"
            + "| Bonus for new members | {{rkbonus:now}}, if the order counts (not confirmed) | " + ten + " |\n\nRates read " + _long(b.RATE_DAY) + ".")


def _bf(b):
    got = [(r["date"], r["rate"]) if "rate" in r else tuple(r.values())[::2] for r in csv.DictReader((ROOT / "research" / "befrugal-rates.csv").open()) if list(r.values())[1] == STORE]
    now, same = got[-1][1], sum(1 for _, v in got if v == got[-1][1])
    say = lambda v: "no cash back" if v == "None" else v.replace(".0%", "%")
    return f"BeFrugal's page showed {say(now)} on {same} of the {len(got)} mornings read since {_long(got[0][0])}."


def tokens(text, where=""):
    if "{{turbo:" not in text:
        return text
    b, made = x._b(), {"lead": _lead, "table": _table, "bonus": _bonus, "bf": _bf, "both": _both, "fee": lambda b: str(FEE)}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)](b)
    return re.sub(r"\{\{turbo:([a-z]+)\}\}", one, text)
