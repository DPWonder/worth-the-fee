#!/usr/bin/env python3
"""What earns the "up to" rate. A store page on Rakuten or BeFrugal that says "up to 9%" also lists which kinds of item earn which rate. The morning readers
(rates.py, befrugal_rates.py) already open those pages, so they hand each page to see() and call save() once at the end: not one request more.

  research/rate-tiers.json         {site: {store: {"day": "2026-12-22", "tiers": [["9%", ["HP Printers"]], ...]}}}, the newest list of every store, highest first
  research/rate-tier-changes.csv   day,site,store,item,rate,before: one row each time an item's rate is new, different or gone ("gone")

Owner 2026-12-22: a person asked ChatGPT about a laptop at Best Buy; "up to 9%" said nothing about laptops, which stood at 1% that morning. The lists are the
sites' own labels, read signed out. Nothing here can stop a reading: every step is wrapped, and a page without a list leaves the store as it was.

BeFrugal hides some items behind a line such as "Select Categories 2%**": which items these are, and what earns nothing at the store, stands only in the "Cash Back
Terms" box its page opens on a press. For a store with such a line (Best Buy alone on 2026-12-22, where the 2% line is Dell and LG laptops) named() opens that one
box too (its robots.txt allows the address) and puts the names in place of the line; "not" in the json is then the store's list of what earns nothing.

  tiers.py read [--only <store>, ...]   read the lists now, for the stores whose newest headline is "up to" (one page a second; a refusal stops it)"""
import csv
import datetime
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "rate-tiers.json"
LOG = ROOT / "research" / "rate-tier-changes.csv"
_new, _not = {}, {}


def _clean(s):
    return re.sub(r"\s+", " ", html.unescape(html.unescape(s))).strip(" *\u00a0")


def rakuten(page):
    """[[rate, [item, ...]], ...] from the page data of a Rakuten store page; [] when it has no list."""
    m = re.search(r'"tier_cash_back_dynamic_text":("(?:[^"\\]|\\.)*")', page)
    if not m:
        return []
    text = json.loads(m.group(1)).strip()
    if not text:
        return []
    try:
        groups = json.loads(text)
    except ValueError:
        groups = json.loads(html.unescape(text))
    out = []
    for g in groups:
        rate = re.sub(r"\.0+%", "%", _clean(g.get("cashBack", "")).replace(" Cash Back", ""))
        items = [_clean(t.get("tierName", "")) for t in g.get("tiers", [])]
        items = [i for i in dict.fromkeys(items) if i]
        if re.fullmatch(r"\$?[\d.,]+%?", rate) and items:
            out.append([rate, items])
    return out


def befrugal(page):
    """The same from a BeFrugal store page: its "Cash Back Categories" box."""
    out = {}
    for rate, item in re.findall(r'cash-back-departments-value">\s*([^<]+?)\s*</div>\s*<div class="cash-back-departments-department">\s*(.*?)\s*</div>', page, re.S):
        rate, item = re.sub(r"\.0+%", "%", _clean(rate)), _clean(re.sub(r"<[^>]+>", " ", item))
        if re.fullmatch(r"\$?[\d.,]+%?", rate) and item:
            out.setdefault(rate, []).append(item)
    return [[r, list(dict.fromkeys(i))] for r, i in out.items()]


def footnotes(box):
    """({"Select Categories 2%": ["Dell Laptops", ...]}, [what earns nothing]) from BeFrugal's "Cash Back Terms" box."""
    lines = [_clean(re.sub(r"<[^>]+>", " ", x)).rstrip(".") for x in re.findall(r"<li[^>]*>(.*?)</li>", box, re.S)]
    names, nothing = {}, []
    for x in lines:
        m = re.match(r"\**\s*(Select Categories [\d.]+%)\s*:\s*(.+)", x)
        if m:
            names[m.group(1)] = [_clean(i) for i in m.group(2).split(";") if _clean(i)]
        m = re.match(r"Cash Back is not available on\s*:\s*(.+)", x, re.I)
        if m:
            nothing = [_clean(i) for i in m.group(1).split(";") if _clean(i)]
    return names, nothing


def named(page, tiers, get=None):
    """(tiers with the names in place of "Select Categories N%", what earns nothing); the list as it was when the box cannot be read."""
    n = re.search(r'data-retailerterms="(\d+)"', page)
    if not n or not any(i.startswith("Select Categories") for _, items in tiers for i in items):
        return tiers, []
    if get is None:
        import befrugal_rates
        time.sleep(1.0)
        get = lambda url: _get(url, befrugal_rates.UA)
    names, nothing = footnotes(get(f"https://www.befrugal.com/Service/CashBackTermsControl/{n.group(1)}/"))
    return [[r, [x for i in items for x in names.get(i, [i])]] for r, items in tiers], nothing


def see(site, store, page):
    """Called by the readers with every store page they open. Never raises."""
    try:
        got = {"rakuten": rakuten, "befrugal": befrugal}[site](page)
        _new.setdefault(site, {})[store] = got
        if site == "befrugal":
            _new[site][store], _not[store] = named(page, got)
    except Exception:
        pass


def load():
    try:
        return json.loads(FILE.read_text())
    except Exception:
        return {}


def save(day=None):
    """Write what see() has gathered and log every item whose rate changed. Never raises; returns how many stores were written."""
    try:
        day, all_ = str(day or datetime.date.today()), load()
        rows, n = [], 0
        for site, stores in _new.items():
            for store, tiers in stores.items():
                old = {i: r for r, items in all_.get(site, {}).get(store, {}).get("tiers", []) for i in items}
                now = {i: r for r, items in tiers for i in items}
                if old:
                    rows += [[day, site, store, i, r, old.get(i, "")] for i, r in now.items() if old.get(i) != r]
                    rows += [[day, site, store, i, "gone", r] for i, r in old.items() if i not in now]
                if len(tiers) < 2:   # one rate for everything, or no list on the page today: nothing to tell apart
                    all_.setdefault(site, {}).pop(store, None)
                    continue
                all_.setdefault(site, {})[store] = {"day": day, "tiers": tiers, **({"not": _not[store]} if site == "befrugal" and _not.get(store) else {})}
                n += 1
        if n:
            tmp = FILE.with_suffix(".new")
            tmp.write_text(json.dumps(all_, indent=0, sort_keys=True, ensure_ascii=False) + "\n")
            tmp.replace(FILE)
        if rows:
            first = not LOG.exists()
            with LOG.open("a", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                if first:
                    w.writerow(["day", "site", "store", "item", "rate", "before"])
                w.writerows(rows)
        _new.clear(); _not.clear()
        return n
    except Exception as e:
        print("tier lists not saved:", type(e).__name__)
        return 0


def _get(url, ua):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=40) as r:
        return r.read().decode("utf-8", "ignore")


def read(only=()):
    import befrugal_rates
    import rates
    if rates.STOP.exists():
        raise SystemExit("Rakuten reader stopped: " + rates.STOP.read_text().strip())
    def newest(f):
        rows = list(csv.DictReader(open(ROOT / "research" / f)))
        day = max(r["date"] for r in rows)
        return {r["store"]: r["rate"] for r in rows if r["date"] == day}
    rk, bf = newest("rakuten-rates.csv"), newest("befrugal-rates.csv")
    want = {s for d in (rk, bf) for s, r in d.items() if r.startswith("Up to")} if not only else set(only)
    jobs = [("rakuten", s[0], f"https://www.rakuten.com/{s[1]}", rates.UA) for s in rates.STORES if s[0] in want and (only or rk.get(s[0], "").startswith("Up to"))]
    jobs += [("befrugal", s[0], f"https://www.befrugal.com/store/{s[1]}/", befrugal_rates.UA) for s in befrugal_rates.STORES
             if s[0] in want and s[0] in rk and (only or rk.get(s[0], "").startswith("Up to"))]
    ok = 0
    for site, store, url, ua in jobs:
        try:
            see(site, store, _get(url, ua)); ok += 1
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                print(f"{site} refused ({e.code}) at {store}: stopped"); break
        except Exception:
            pass
        time.sleep(1.0)
    print(f"{ok} of {len(jobs)} pages opened; lists found: " + ", ".join(f"{k} {sum(len(x) > 1 for x in v.values())}" for k, v in _new.items()) + f"; stores written: {save()}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["read"]:
        read([x.strip() for x in " ".join(sys.argv[3:]).split(",") if x.strip()] if "--only" in sys.argv else ())
    else:
        print(__doc__)
