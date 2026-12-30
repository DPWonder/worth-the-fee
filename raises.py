"""How long Rakuten's raised rates last, counted from this site's own morning readings (research/rakuten-rates.csv). Owner, 2026-12-21.
A page writes {{raise:gone1}} and the like; build.py fills them on every build, so the page moves with each morning's reading.

A raise   = the headline rate is higher than on the morning before (both read; dollar amounts are left out, "none" counts as 0).
Gone      = the first later morning on which the rate is at or below the rate before the raise.
Came back = after it was gone, the same store was raised again on one of the next seven mornings; "high" = and the rate got at least as high as the one missed.
A share after n mornings counts only raises made at least n mornings before the last reading, and "came back" only those that had been over for a full week
(12-21, after a second reader's recount: counting the quick ones of the last days without the slow ones made 59% look like 66%, and 91% like 92%).

  python raises.py     prints every figure"""
import collections, csv, datetime as dt, re, statistics
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).parent / "research" / "rakuten-rates.csv"


def number(s):
    s = (s or "").strip()
    if "$" in s:
        return None
    if s.lower() in ("none", "no cash back"):
        return 0.0
    m = re.search(r"\d+(\.\d+)?", s)
    return float(m.group(0)) if m else None


def long(d):
    return dt.date.fromisoformat(d).strftime("%B %-d, %Y")


@lru_cache(None)
def tokens():
    rate = collections.defaultdict(dict)
    for r in csv.DictReader(open(FILE)):
        rate[r["store"]][r["date"]] = number(r["rate"])
    days = sorted({d for m in rate.values() for d in m})
    raises, per_day = [], {}
    for i in range(1, len(days)):
        if (dt.date.fromisoformat(days[i]) - dt.date.fromisoformat(days[i - 1])).days != 1:
            continue        # a morning without a reading in between: nothing can be said about "the next morning"
        both = [(s, m[days[i - 1]], m[days[i]]) for s, m in rate.items() if m.get(days[i - 1]) is not None and m.get(days[i]) is not None]
        up = [(s, a, b) for s, a, b in both if b > a]
        per_day[days[i]] = (len(both), len(up))
        for s, a, b in up:
            life, k = None, i + 1
            while k < len(days) and rate[s].get(days[k]) is not None:
                if rate[s][days[k]] <= a:
                    life = k - i
                    break
                k += 1
            raises.append({"day": days[i], "store": s, "from": a, "to": b, "life": life, "seen": k - i, "i": i})

    def gone(rows, n):
        known = [r for r in rows if r["i"] + n < len(days) and (r["life"] or r["seen"] > n)]
        out = sum(1 for r in known if r["life"] and r["life"] <= n)
        return out, len(known), round(100 * out / max(1, len(known)))

    rose = {(r["store"], r["i"]) for r in raises}
    back = high = known = 0
    for r in raises:
        if not r["life"]:
            continue
        e = r["i"] + r["life"]
        if e + 7 >= len(days):
            continue
        known += 1
        back += any((r["store"], k) in rose for k in range(e + 1, e + 8))
        high += any((rate[r["store"]].get(days[k]) or 0) >= r["to"] for k in range(e + 1, e + 8))
    big = [r for r in raises if r["to"] >= 10]
    g1, g3, g7, b1 = gone(raises, 1), gone(raises, 3), gone(raises, 7), gone(big, 1)
    monday = lambda r: dt.date.fromisoformat(r["day"]).weekday() == 0
    m1, o1 = gone([r for r in raises if monday(r)], 1), gone([r for r in raises if not monday(r)], 1)
    week = collections.Counter(dt.date.fromisoformat(r["day"]).strftime("%A") for r in raises)
    top_day, top_n = week.most_common(1)[0]
    share = lambda n: f"{round(100 * n / max(1, known))}%"
    plain = lambda v: f"{v:g}%"
    near = lambda p, lo, hi, w: w if lo <= p <= hi else f"{p}%"
    half = near(g1[2], 45, 55, "about half")
    cap = lambda s: s[0].upper() + s[1:]
    waves = [d for d, _ in sorted(per_day.items(), key=lambda kv: -kv[1][1])[:6]]
    t = ["| Morning | Stores read | Went up | Down again a day later |", "|---|---|---|---|"]
    for d in sorted(waves):
        g = gone([r for r in raises if r["day"] == d], 1)
        t.append(f"| {dt.date.fromisoformat(d).strftime('%a, %b %-d')} | {per_day[d][0]} | {per_day[d][1]} | {g[0] if g[1] else 'not known yet'} |")
    often = collections.Counter(r["store"] for r in raises).most_common(10)
    return {
        "total": f"{len(raises):,}", "stores": str(len({r["store"] for r in raises})), "tracked": str(len(rate)), "since": long(days[0]), "day": long(days[-1]),
        "mornings": str(len(days)), "read_now": str(per_day[days[-1]][0]) if days[-1] in per_day else str(len(rate)),
        "half": half, "Half": cap(half), "gone1": f"{g1[2]}%", "gone1_n": f"{g1[0]} of {g1[1]}", "gone3": f"{g3[2]}%", "gone3_n": f"{g3[0]} of {g3[1]}",
        "gone7": f"{g7[2]}%", "gone7_n": f"{g7[0]} of {g7[1]}", "big1": f"{b1[2]}%", "big1_n": f"{b1[0]} of {b1[1]}",
        "back_of": str(known), "back_pct": share(back), "back_n": f"{back} of {known}", "high_pct": share(high), "high_n": f"{high} of {known}",
        "from": plain(statistics.median(r["from"] for r in raises)), "to": plain(statistics.median(r["to"] for r in raises)),
        "mon1": f"{m1[2]}%", "mon1_n": f"{m1[0]} of {m1[1]}", "other1": f"{o1[2]}%", "other1_n": f"{o1[0]} of {o1[1]}", "other_stay": f"{100 - o1[2]}%",
        "mon_total": str(sum(map(monday, raises))), "mondays": str(sum(1 for d in days if dt.date.fromisoformat(d).weekday() == 0)),
        "weekday": top_day, "weekday_n": f"{top_n} of {len(raises)}", "weekday_pct": f"{round(100 * top_n / len(raises))}%",
        "waves": "\n".join(t), "often": ", ".join(f"{s} ({n})" for s, n in often),
    }


LAST_TIME = True     # False = the paragraph under "Stores that went up" on the page of today's changes goes (owner 2026-12-30)


def last_time(day, stores):
    """Under the table of the stores that went up today: how long raised rates stayed in our readings, and the last time each of these
    stores (three at most) stood at least as high as today. Only what the readings show; nothing says when today's rate ends."""
    if not LAST_TIME or not stores:
        return ""
    t, rate = tokens(), collections.defaultdict(dict)
    for r in csv.DictReader(open(FILE)):
        rate[r["store"]][r["date"]] = number(r["rate"])
    mon = dt.date.fromisoformat(day).weekday() == 0
    share, of = (t["mon1"], t["mon1_n"]) if mon else (t["other1"], t["other1_n"])
    words = [f"Of the rates raised on {'a Monday' if mon else 'a day other than Monday'}, {share} were back down the next morning ({of}, in readings since {t['since']})."]
    short = lambda d: dt.date.fromisoformat(d).strftime("%B %-d")
    for s in stores[:3]:
        m = rate.get(s) or {}
        ds = sorted(d for d in m if d <= day)
        if not ds or ds[-1] != day or not m[day]:
            continue
        high = [d for d in ds[:-1] if m[d] is not None and m[d] >= m[day]]
        if not high or high[-1] == ds[-2]:
            continue
        k = e = ds.index(high[-1])
        while k and m[ds[k - 1]] is not None and m[ds[k - 1]] >= m[day]:
            k -= 1
        n = e - k + 1
        words.append(f"{s} last showed {m[day]:g}% or more on " + (f"{short(ds[e])}, for one morning." if n == 1 else f"{n} mornings in a row, {short(ds[k])} to {short(ds[e])}."))
    return " ".join(words)


def fill(text, where=""):
    if "{{raise:" not in text:
        return text
    t = tokens()
    if not (int(t["mon1"][:-1]) >= 60 and int(t["other1"][:-1]) <= 40):      # the page's title says "On Mondays, one day"
        print(f"WARNING: {where}: Monday raises gone in a day {t['mon1']}, other days {t['other1']}; the title no longer fits, rewrite it")

    def one(m):
        if m.group(1) not in t:
            raise SystemExit(f"{{{{raise:{m.group(1)}}}}} is not a figure raises.py knows ({where})")
        return t[m.group(1)]
    return re.sub(r"\{\{raise:([A-Za-z0-9_]+)\}\}", one, text)


if __name__ == "__main__":
    for k, v in tokens().items():
        print(f"{k:12s}", v)
