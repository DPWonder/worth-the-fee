#!/usr/bin/env python3
"""January 2027, in the morning: the comparing page and BeFrugal's referral page say January, from that day's readings only.

  python january_morning.py [--day 2027-01-01] [--content <folder>] [--offers <csv>] [--cos YYYY-MM-DD]

The cloud run of 5:05 AM calls it after the day's program_offers.py (.github/workflows/early-rates.yml; until December 30 only a run on the Mac did, owner). It takes
  BeFrugal: from the row of the day in research/program-offers.csv; another amount or rule than $10 after $10 = nothing is touched.
  Capital One Shopping: --cos is the day a person read its page; without it the day that already stands on the page stays in words.
Fetch and TopCashback keep their December days. Titles turn by themselves with `checked:`. Once both pages say January it does nothing.
"""
import csv, datetime, os, re, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
day = datetime.date.fromisoformat(arg("--day", datetime.date.today().isoformat())); C = arg("--content", os.path.join(ROOT, "content"))
long = lambda d: f"{d:%B} {d.day}, {d.year}"
if day.isoformat() < "2027-01-01": sys.exit("not January yet: nothing touched")
offers = arg("--offers", os.path.join(ROOT, "research", "program-offers.csv"))
bf = [r for r in csv.reader(open(offers)) if r[0] == day.isoformat() and r[1] == "BeFrugal"]
if not bf or bf[-1][3] != "$10" or "once they earn $10 in Cash Back" not in bf[-1][4]:
    sys.exit(f"BeFrugal on {day}: {bf[-1][3:5] if bf else 'no reading of the day'}. Nothing touched: read its page and mend both pages by hand.")


def was(slug):
    """The day the page says it was checked: the daily run re-reads BeFrugal's page and moves it (it did on December 29, one hour after the first rehearsal), so no day is typed here."""
    return datetime.date.fromisoformat(re.search(r"^checked: (\d{4}-\d\d-\d\d)$", open(os.path.join(C, slug + ".md"), encoding="utf-8").read(), re.M).group(1))


OLD, B = was("cash-back-sign-up-bonuses-compared"), was("befrugal-referral-link-december-2026")
if min(OLD, B).isoformat() >= "2027-01-01": sys.exit("both pages say January already: nothing to do")
OLDD, OLD, BD, B = OLD, long(OLD), B, long(B)
cos = datetime.date.fromisoformat(arg("--cos", OLDD.isoformat())); T, K = long(day), long(cos)


bad = []


def edit(slug, pairs):
    f = os.path.join(C, slug + ".md"); s = open(f, encoding="utf-8").read()
    if was(slug).isoformat() >= "2027-01-01": return print(slug, "says January already")
    for a, b in pairs:
        if s.count(a) != 1: return bad.append(f"{slug}: stands {s.count(a)} times, not once: {a[:90]!r}. Nothing written in this file.")
        s = s.replace(a, b)
    open(f + ".new", "w", encoding="utf-8").write(s); os.replace(f + ".new", f); print("turned to", T + ":", slug)


short = f"{day:%B} {day.day}"
both = (f"{{{{until:{day}|Fetch on December 23, 2026|Capital One Shopping and BeFrugal on {short}, Fetch on December 23, 2026}}}}" if cos == day else
        f"{{{{until:{day}|Capital One Shopping on {K}, Fetch on December 23, 2026|BeFrugal on {short}, Capital One Shopping on {K}, Fetch on December 23, 2026}}}}")
edit("cash-back-sign-up-bonuses-compared", [
    (f"description: Last read December 21 to {OLDD.day}, 2026:", f"description: Last read December 21 to {day:%B} {day.day}:"),
    (f"checked: {OLDD}", f"checked: {day}"),
    ("({{until:2026-12-28|Fetch on December 23|Capital One Shopping and BeFrugal on December 28, Fetch on December 23, 2026}})", f"({both})"),
    ("last read on December 21, stated no bonus", "last read on December 21, 2026, stated no bonus"),
    (f"- **Capital One Shopping, {OLD}:**", f"- **Capital One Shopping, {K}:**"),
    (f"- **BeFrugal, {OLD}:**", f"- **BeFrugal, {T}:**"),
    (f"As last read, {OLD}, Capital One Shopping's referral offer", f"As last read, {K}, Capital One Shopping's referral offer")])
edit("befrugal-referral-link-december-2026", [
    (f"checked: {BD}", f"checked: {day}"),
    (f"description: Read {B}:", f"description: Read {T}:"),
    (f"refer-a-friend page, read on {B} (unchanged from December 1), said", f"refer-a-friend page, read on {T} (unchanged from December 1, 2026), said"),
    (f"(its refer-a-friend page, read {B}; on December 4 it said $15)", f"(its refer-a-friend page, read {B}; on December 4, 2026 it said $15)"),
    ("**How much is the BeFrugal referral bonus in December 2026?**", f"**How much is the BeFrugal referral bonus in {day:%B} {day.year}?**"),
    (f"per the refer-a-friend page read on {B}, once they earn", f"per the refer-a-friend page read on {T}, once they earn")])
if bad: sys.exit("\n".join(bad))
