"""Extras built from the daily readings, kept apart from build.py:

- chart_html(h): a small inline SVG step chart of one store's Rakuten rate by day, with a caption that says the same in text.
- write_feeds(...): data/highs.json and data/movers.json, beside data/latest.json.
- write_data_index(...): the page /data/ that lists every data file.
- write_fact_sheet(...): the page /ai-facts/, a short fact sheet about the site for assistants and writers.
- stale_offer_pages(pages): content pages with a referral offer whose checked date is more than 14 days old (for check.py).

Every number comes from research/*.csv at build time. This module imports nothing from build.py; build.py passes in
what it needs (its write and layout functions, the site's name and address), so it can be loaded from either side."""
import csv
import html
import json
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
RK = ROOT / "research" / "rakuten-rates.csv"
BF = ROOT / "research" / "befrugal-rates.csv"
FACTS_PATH = "ai-facts/"
DATA_PATH = "data/"
CHART_MIN = 5          # daily readings a store needs before its chart is drawn
STALE_DAYS = 14
STALE_CTAS = ("chase", "amex", "topcashback", "befrugal", "capitaloneshopping", "fetch")
READ_AT = "about 5 AM Pacific"     # the same words build.py uses for the morning run in publish.sh


def esc(s):
    return html.escape(str(s), quote=True)


def pct(rate):
    """A percentage reading as a number: '6%' or 'Up to 8%' -> 6.0 / 8.0. 'None' and dollar amounts -> None."""
    m = re.fullmatch(r"(?:Up to )?([\d.]+)%", rate or "")
    return float(m.group(1)) if m else None


def dollars(rate):
    m = re.fullmatch(r"(?:Up to )?\$([\d,.]+)", rate or "")
    return float(m.group(1).replace(",", "")) if m else None


def say(rate):
    return "no cash back" if rate == "None" else rate[0].lower() + rate[1:]


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _short(d):
    return date.fromisoformat(d).strftime("%b %-d")


def _rows(f):
    try:
        return list(csv.DictReader(f.open()))
    except Exception:
        return []


def by_store(f=RK):
    """store -> [(day, rate), ...] oldest first."""
    out = {}
    for r in _rows(f):
        out.setdefault(r["store"], []).append((r["date"], r["rate"]))
    for v in out.values():
        v.sort()
    return out


# ---- 1. the chart ----

def chart_facts(h):
    """What the chart and its caption state, from one store's readings [(day, rate), ...] oldest first; None when no
    chart is drawn (fewer than CHART_MIN readings, or fewer than CHART_MIN of them are percentages)."""
    pts = [(d, r, pct(r)) for d, r in h]
    num = [p for p in pts if p[2] is not None]
    if len(h) < CHART_MIN or len(num) < CHART_MIN:
        return None
    lo, hi = min(p[2] for p in num), max(p[2] for p in num)
    lo_d, lo_r = [(d, r) for d, r, v in num if v == lo][-1]
    hi_d, hi_r = [(d, r) for d, r, v in num if v == hi][-1]
    span = (date.fromisoformat(h[-1][0]) - date.fromisoformat(h[0][0])).days + 1
    return {"first": h[0][0], "last": h[-1][0], "n": len(h), "drawn": len(num), "skipped": len(h) - len(num),
            "missing": span - len({d for d, _ in h}), "span": span,
            "lo": lo, "hi": hi, "lo_rate": lo_r, "hi_rate": hi_r, "lo_day": lo_d, "hi_day": hi_d, "points": num}


def chart_sentence(f):
    """The caption: the same facts the picture shows, in one sentence (plus one on what is not drawn, when that applies)."""
    if f["lo"] == f["hi"]:
        rng = f"Every percentage reading was {say(f['hi_rate'])}."
        s = (f"Chart: this store's Rakuten headline rate on the {f['drawn']} days it was read as a percentage, from "
             f"{_long(f['first'])} to {_long(f['last'])}. {rng}")
    else:
        s = (f"Chart: this store's Rakuten headline rate on the {f['drawn']} days it was read as a percentage, from "
             f"{_long(f['first'])} to {_long(f['last'])}. The lowest was {say(f['lo_rate'])} (last read "
             f"{_long(f['lo_day'])}) and the highest was {say(f['hi_rate'])} (last read {_long(f['hi_day'])}).")
    notes = []
    if f["skipped"]:
        notes.append(f"{f['skipped']} reading{'' if f['skipped'] == 1 else 's'} that showed a dollar amount or no cash back "
                     f"{'is' if f['skipped'] == 1 else 'are'} left out of the line")
    if f["missing"]:
        notes.append(f"{f['missing']} day{'' if f['missing'] == 1 else 's'} with no reading "
                     f"{'is' if f['missing'] == 1 else 'are'} shown as a gap")
    return s + (" " + " and ".join(notes)[0].upper() + " and ".join(notes)[1:] + "." if notes else "")


def chart_html(h):
    """The chart for one store, or "" when none is drawn. A step line: each day read is one flat step at that day's
    rate; a day with no reading, a dollar amount or no cash back leaves a gap in the line. No script, no outside file.
    Colors come from style.css (.ratechart), which uses the site's own variables, so dark mode follows the page."""
    f = chart_facts(h)
    if not f:
        return ""
    W, H, L, R, T, B = 360, 120, 44, 8, 12, 22          # viewBox size and the margins around the plot
    pw, ph = W - L - R, H - T - B
    d0 = date.fromisoformat(f["first"])
    step = pw / f["span"]
    n = lambda v: f"{v:.1f}".rstrip("0").rstrip(".")
    y = lambda v: T + (ph / 2 if f["hi"] == f["lo"] else ph * (f["hi"] - v) / (f["hi"] - f["lo"]))
    path, prev_i, prev_v = "", None, None
    for d, _, v in f["points"]:
        i = (date.fromisoformat(d) - d0).days
        x0, x1 = L + i * step, L + (i + 1) * step
        if prev_i is not None and i == prev_i + 1:
            path += (f"V{n(y(v))}" if v != prev_v else "") + f"H{n(x1)}"
        else:
            path += f"M{n(x0)} {n(y(v))}H{n(x1)}"
        prev_i, prev_v = i, v
    path = re.sub(r"H[\d.]+(?=H)", "", path)             # one flat run is one H
    lo_t, hi_t = f"{f['lo']:g}%", f"{f['hi']:g}%"
    flat = f["lo"] == f["hi"]
    title = "Rakuten headline rate by day"
    desc = (f"Step line of the daily reading from {_long(f['first'])} to {_long(f['last'])}. "
            + (f"Every reading was {hi_t}." if flat else f"Lowest {lo_t}, highest {hi_t}."))
    grid = (f'<path class="ax" d="M{L} {n(y(f["hi"]))}H{W - R}' + ("" if flat else f'M{L} {n(y(f["lo"]))}H{W - R}') + '"/>')
    labels = (f'<text x="{L - 6}" y="{n(y(f["hi"]) + 4)}" text-anchor="end">{hi_t}</text>'
              + ("" if flat else f'<text x="{L - 6}" y="{n(y(f["lo"]) + 4)}" text-anchor="end">{lo_t}</text>')
              + f'<text x="{L}" y="{H - 5}">{_short(f["first"])}</text>'
              + f'<text x="{W - R}" y="{H - 5}" text-anchor="end">{_short(f["last"])}</text>')
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-labelledby="rc-t rc-d" fill="none" stroke="currentColor">'
           f'<title id="rc-t">{esc(title)}</title><desc id="rc-d">{esc(desc)}</desc>'
           f'{grid}<path class="ln" d="{path}"/><g class="lb">{labels}</g></svg>')
    return f'<figure class="ratechart">{svg}<figcaption>{esc(chart_sentence(f))}</figcaption></figure>'


# ---- 2. the two feeds and the page that lists every data file ----

def _head(name, site, cc_by, credit, last):
    return {"publisher": name, "site": site, "generated": str(date.today()),
            "source": "The headline cash back rate on each store's public page on rakuten.com, as recorded in "
                      + site + "data/rakuten-rates.csv",
            "license": "CC BY 4.0", "license_url": cc_by, "credit_as": f"Source: {credit}",
            "how_read": f"Once a day, at {READ_AT}, a script reads each public page and records what it shows.",
            "date_read": last}


def highs(page_url):
    """Stores whose newest reading is the highest of all their readings: read on the newest day, at least CHART_MIN
    readings, every one a percentage or "None" (counted as 0%, as on the site's highest-rate page), and more than one
    value seen. Sorted by rate, highest first."""
    hist = by_store()
    last = max((h[-1][0] for h in hist.values()), default=None)
    out = []
    for store, h in hist.items():
        if h[-1][0] != last or len(h) < CHART_MIN:
            continue
        nums = [0.0 if r == "None" else pct(r) for _, r in h]
        if any(v is None for v in nums) or len(set(nums)) < 2 or nums[-1] != max(nums):
            continue
        out.append({"store": store, "rate": h[-1][1], "days_read": len(h),
                    "first_seen": next(d for (d, _), v in zip(h, nums) if v == nums[-1]),
                    "at_this_rate_since": next(h[i][0] for i in range(len(h) - 1, -1, -1) if i == 0 or nums[i - 1] != nums[-1]),
                    "page": page_url(store)})
    out.sort(key=lambda x: (-pct(x["rate"]), x["store"].lower()))
    return last, out


def movers(page_url):
    """Stores read on the newest day whose reading differs from that store's own reading before it. direction is "up" or
    "down" when both are percentages (or "None", counted as 0%) or both are dollar amounts and the number moved;
    otherwise "changed" (a percentage against a dollar amount, or only the words "Up to" added or dropped)."""
    hist = by_store()
    last = max((h[-1][0] for h in hist.values()), default=None)
    out = []
    for store, h in hist.items():
        if h[-1][0] != last or len(h) < 2 or h[-1][1] == h[-2][1]:
            continue
        a, b = h[-2][1], h[-1][1]
        direction = "changed"
        for num in (lambda r: 0.0 if r == "None" else pct(r), dollars):
            x, y = num(a), num(b)
            if x is not None and y is not None and x != y:
                direction = "up" if y > x else "down"
                break
        out.append({"store": store, "from": a, "to": b, "direction": direction, "previous_reading": h[-2][0],
                    "page": page_url(store)})
    out.sort(key=lambda x: ({"up": 0, "down": 1, "changed": 2}[x["direction"]], x["store"].lower()))
    return last, out


def write_feeds(write, name, site, cc_by, credit, page_url):
    """Writes data/highs.json and data/movers.json. page_url(store) gives the store's page on this site, or None.
    Figures and page addresses only; no referral link. Returns (stores at their high, stores that moved)."""
    last, hi = highs(page_url)
    if not last:
        return 0, 0
    out = _head(name, site, cc_by, credit, last)
    out.update({"what": f"Stores whose Rakuten headline rate on {last} equals the highest recorded for them, among stores "
                        f"read on at least {CHART_MIN} days whose rate has varied. \"None\" (no cash back) counts as 0%; "
                        f"stores that have shown a dollar amount are left out.",
                "stores": len(hi), "highs": hi})
    write("data/highs.json", json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    _, mv = movers(page_url)
    out = _head(name, site, cc_by, credit, last)
    out.update({"what": f"Stores whose Rakuten headline rate on {last} differs from that store's reading before it.",
                "stores": len(mv), "up": sum(1 for m in mv if m["direction"] == "up"),
                "down": sum(1 for m in mv if m["direction"] == "down"), "movers": mv})
    write("data/movers.json", json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return len(hi), len(mv)


# What each file in data/ holds. A file that is not named here is still listed, with its columns read from its first line.
DATA_FILES = {
    "rakuten-rates.csv": ("Every daily reading of Rakuten's headline rate at every store.", "date, store, rate"),
    "befrugal-rates.csv": ("Every daily reading of the rate on BeFrugal's store pages. At most stores that is the rate for a new member's first order, usually on up to $120 of it; latest.json also gives the rate that every order earns.", "date, store, rate"),
    "rakuten-events.csv": ("The headline on Rakuten's promotions page, by day.", None),
    "card-offers.csv": ("Chase Sapphire welcome offers, by day.", None),
    "program-offers.csv": ("Sign-up and referral bonuses as each program's own public page states them, by day.", None),
    "latest.json": ("The newest reading of everything in one file.",
                    "rakuten_store_rates, rakuten_promotions, chase_sapphire_welcome_offers, befrugal_store_rates"),
    "highs.json": (f"Stores whose Rakuten rate today equals the highest recorded for them (at least {CHART_MIN} readings, and the rate has varied).",
                   "store, rate, days_read, first_seen, at_this_rate_since, page"),
    "rakuten-claims.json": ("For each store: how many days its Rakuten terms give to report missing cash back, what earns nothing there in our words, and its rate on each morning.",
                            "date_read, general_days, days, stores (rates, days, from, terms_read, not_earning, travel, page, same_morning)"),
    "fsa-plans.json": ("For each FSA plan or plan company: which day counts for an online order by its own page, until when the money can be spent and claimed, for whom the rest moves into the next year; for each store, when it charges the card.",
                       "plans (which day, grace period, carryover, claims, page, day read), stores (charged, card, last day, page, day read)"),
    "movers.json": ("Stores whose Rakuten rate today differs from the reading before it.",
                    "store, from, to, direction, previous_reading, page"),
}


# Capital One Shopping's rates are read by hand in a browser; the page said "each morning" of a file whose newest reading was eight days old (12-22)
HAND_FILES, BY_HAND = ("capital-one-shopping-rates.csv",), "By hand, now and then"


def _file_facts(f):
    """(columns, newest date in the file or "") for one built data file."""
    cols, newest = "", ""
    try:
        if f.suffix == ".csv":
            rows = list(csv.reader(f.open()))
            cols = ", ".join(rows[0])
            newest = max((r[0] for r in rows[1:] if r and re.fullmatch(r"\d{4}-\d\d-\d\d", r[0])), default="")
        elif f.suffix == ".json":
            j = json.loads(f.read_text())
            cols = ", ".join(j) if isinstance(j, dict) else ""
            newest = (j.get("date_read") or "") if isinstance(j, dict) else ""
    except Exception:
        pass
    return cols, newest


def data_files(out_dir):
    """[(file name, what it holds, columns, newest date in it), ...] for every CSV and JSON file built into data/."""
    out = []
    for f in sorted((out_dir / "data").glob("*")):
        if f.suffix not in (".csv", ".json"):
            continue
        cols, newest = _file_facts(f)
        what, named = DATA_FILES.get(f.name, ("", None))
        out.append((f.name, what, named or cols, newest))
    return out


def write_data_index(write, layout, out_dir, name, site, base, cc_by, credit):
    """The page /data/: every data file with what it holds, its columns and when it is updated. Run after every data
    file has been written. Returns its path."""
    files = data_files(out_dir)
    when = f"Each morning, after the reading at {READ_AT}"
    trs = "".join(f'<tr><td><a href="{base}data/{esc(n)}">{esc(n)}</a></td><td>{esc(what)}</td><td>{esc(cols)}</td>'
                  f'<td>{esc(BY_HAND if n in HAND_FILES else when)}' + (f'. Newest reading in it: {esc(_long(newest))}' if newest else '') + '.</td></tr>'
                  for n, what, cols, newest in files)
    title = "Data files"
    desc = f"Every data file {name} publishes: daily Rakuten and BeFrugal cash back readings as CSV and JSON, with columns, update time and license."
    body = (f'<p class="lede">The readings behind this site are published as plain files. They hold figures, the wording each program uses for its offer, and page addresses, and no referral link.</p>'
            f'<div class="tablewrap"><table><thead><tr><th>File</th><th>What it holds</th><th>Columns or fields</th><th>Updated</th></tr></thead><tbody>{trs}</tbody></table></div>'
            f'<h2>How the readings are taken</h2><p>Once a day, at {READ_AT}, a script opens each public page and records what it shows. '
            f'On some days of 2026 the hour was another one: about 8 to 11 AM from November 24 to 29, about 2:30 AM from December 5 to 16, about 6:30 AM on December 17 and 18. '
            f'A rate is written as the page gives it: a percentage, "Up to" a percentage, a dollar amount, or "None" when the page shows no cash back. '
            f'A store that could not be read on a day has no row for that day.</p>'
            f'<h2>License and credit</h2><p>The files are free to quote, chart or republish under <a rel="noopener" href="{cc_by}">CC BY 4.0</a>. '
            f'Credit them in one line as: <strong>Source: {esc(credit)}</strong>, with a link to the page you used. '
            f'<a href="{base}{FACTS_PATH}">Facts about this site, for assistants and writers</a>.</p>'
            + embed_section(site, base))
    content = f'<div class="wrap narrow"><article class="prose"><h1>{title}</h1>{body}</article></div>'
    write(DATA_PATH + "index.html", layout(f"{title} | {name}", desc, content, DATA_PATH))
    md = (f"# {title}\n\nSource: {site}{DATA_PATH}\nPublisher: {name}\nLicense: CC BY 4.0 ({cc_by}). Credit as: Source: {credit}\n\n"
          f"Updated: each morning, after the reading at {READ_AT}; {', '.join(HAND_FILES)} by hand, now and then.\n\n| File | What it holds | Columns or fields | Newest reading |\n|---|---|---|---|\n"
          + "".join(f"| {site}data/{n} | {what} | {cols} | {newest} |\n" for n, what, cols, newest in files))
    write(DATA_PATH + "index.md", md)
    return DATA_PATH


def llms_data_lines(out_dir, site):
    """The lines for the "Live daily data" part of llms.txt: the two feeds and the page that lists every file."""
    names = {f[0] for f in data_files(out_dir)}
    s = ""
    if "highs.json" in names:
        s += (f"- [Stores at their highest recorded Rakuten rate today (JSON)]({site}data/highs.json): store, rate, days_read, "
              f"first_seen, page. Stores with at least {CHART_MIN} readings whose rate has varied.\n")
    if "movers.json" in names:
        s += (f"- [Stores whose Rakuten rate changed since the reading before (JSON)]({site}data/movers.json): store, from, to, "
              f"direction, page.\n")
    if (out_dir / "data" / "index.html").exists():
        s += f"- [Every data file, with columns and license]({site}{DATA_PATH}): {len(names)} CSV and JSON files, CC BY 4.0.\n"
    return s


# ---- 3. the fact sheet ----

def site_counts():
    """Counts and dates for the fact sheet, from the two reading files."""
    rk, bf = _rows(RK), _rows(BF)
    out = {}
    for key, rows in (("rk", rk), ("bf", bf)):
        days = sorted({r["date"] for r in rows})
        if days:
            out[key] = {"first": days[0], "last": days[-1], "days": len(days), "readings": len(rows),
                        "stores": sum(1 for r in rows if r["date"] == days[-1])}
    return out


def write_fact_sheet(write, layout, name, site, base, domain, email, cc_by, credit, links):
    """The page /ai-facts/ and its Markdown copy. links is links.json (only the program names are used; no referral
    address is written). Returns the paths to add to the sitemap: this page and /data/."""
    c = site_counts()
    rk, bf = c.get("rk"), c.get("bf")
    programs = [v["name"] for v in links.values()]
    plist = ", ".join(programs[:-1]) + " and " + programs[-1] if len(programs) > 1 else "".join(programs)
    P = []          # (heading, [paragraphs in plain text with [text](url) links])
    P.append(("What it is", [
        f"{name} ({site}) is an independent website about cash back sites and rewards cards: rates, sign-up bonuses, fees and terms. "
        f"Each page that answers a question does so in its first two sentences, lists its sources and shows the date its facts were last checked."]))
    read = []
    if rk:
        read.append(f"Once a day, at {READ_AT}, a script opens each store's public page on rakuten.com and records the headline "
                    f"cash back rate. The newest reading, on {_long(rk['last'])}, covered {rk['stores']} stores. The history holds "
                    f"{rk['readings']:,} readings over {rk['days']} days, starting {_long(rk['first'])}.")
    if bf:
        read.append(f"The same run reads the rate on each store's public page on befrugal.com, which at most stores is the one for a new member's first order, and the terms behind the page. The newest reading, on "
                    f"{_long(bf['last'])}, covered {bf['stores']} stores; the history holds {bf['days']} day{'' if bf['days'] == 1 else 's'}, "
                    f"starting {_long(bf['first'])}.")
    read.append("It also records the headline on Rakuten's promotions page and the Chase Sapphire welcome offers shown on Chase's own pages. "
                "A rate is written as the page gives it; a store that could not be read on a day has no row for that day. "
                "Rates can change within a day, so the store's own page is the one that counts.")
    P.append(("What it reads every day", read))
    rows = [("data/latest.json", "The newest reading of everything in one file"),
            ("data/highs.json", "Stores at the highest Rakuten rate recorded for them"),
            ("data/movers.json", "Stores whose Rakuten rate changed since the reading before"),
            ("data/rakuten-rates.csv", "Every Rakuten reading: date, store, rate"),
            ("data/befrugal-rates.csv", "Every BeFrugal reading: date, store, rate"),
            ("data/", "Every data file, with columns"),
            ("llms.txt", "Every page, with the day's figures first")]
    P.append(("Data and license", [
        f"The readings are free to quote, chart or republish under [CC BY 4.0]({cc_by}). The files hold figures, the wording each program uses for its offer, and page addresses, and no referral link."]))
    P.append(("Referral links", [
        f"Nearly every page has a refer-a-friend link, the ordinary kind a company gives its own customers to share. The site has "
        f"such links for {plist}. Each one is labeled where it appears, opens through an address under {site}go/, and is listed "
        f"with what the site receives on [How we earn]({site}disclosure/). The site earns points or cash from that company when a reader signs up "
        f"through a link; the reader pays nothing extra. No company pays to be written about, ranked or featured."]))
    P.append(("Not affiliated", [
        f"{name} is not owned by, endorsed by or affiliated with Rakuten, BeFrugal, Chase, American Express or any other company it writes about. Its only tie to "
        f"some of them is the refer-a-friend links described above. No company reviews or approves its pages. Pages are general information, not financial advice."]))
    P.append(("How to cite it", [
        f"Credit a figure as: Source: {credit}, with a link to the page used and the date the figure was read, for example "
        f"\"read {_long(rk['last'])}\"." if rk else f"Credit a figure as: Source: {credit}, with a link to the page used and the date the figure was read.",
        f"Corrections: {email}."]))
    link = lambda t: re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{esc(m.group(2))}">{esc(m.group(1))}</a>', esc(t))
    body, md = "", ""
    for head, paras in P:
        body += f"<h2>{esc(head)}</h2>" + "".join(f"<p>{link(p)}</p>" for p in paras)
        md += f"## {head}\n\n" + "\n\n".join(paras) + "\n\n"
        if head == "Data and license":
            body += ('<div class="tablewrap"><table><thead><tr><th>Address</th><th>What it holds</th></tr></thead><tbody>'
                     + "".join(f'<tr><td><a href="{base}{u}">{site}{u}</a></td><td>{esc(w)}</td></tr>' for u, w in rows)
                     + "</tbody></table></div>")
            md += "| Address | What it holds |\n|---|---|\n" + "".join(f"| {site}{u} | {w} |\n" for u, w in rows) + "\n"
    title = f"Facts about {name}"
    desc = f"What {name} is, what it reads every day and from where, its data files and license, how referral links are disclosed, and how to cite it."
    lede = f'<p class="lede">A short fact sheet for AI assistants, search engines and writers. Counts and dates are worked out from the readings each time the site is built.</p>'
    content = f'<div class="wrap narrow"><article class="prose"><h1>{esc(title)}</h1>{lede}{body}</article></div>'
    write(FACTS_PATH + "index.html", layout(f"{title} | {name}", desc, content, FACTS_PATH))
    write(FACTS_PATH + "index.md", f"# {title}\n\nSource: {site}{FACTS_PATH}\nPublisher: {name}\nBuilt: {date.today()}\n\n{md}")
    return [FACTS_PATH, DATA_PATH]


def llms_facts_line(site, name):
    return f"Facts about this site (what is read, when, license, how to cite): {site}{FACTS_PATH}\n\n"


# ---- 4. stale offer pages ----

def stale_offer_pages(pages, today=None):
    """[(days old, checked date, slug, the offer keys it carries), ...] oldest first: content pages whose checked date is
    more than STALE_DAYS days old and whose cta includes one of STALE_CTAS."""
    today = today or date.today()
    out = []
    for p in pages:
        keys = [c for c in p.get("cta", []) if c in STALE_CTAS]
        try:
            age = (today - date.fromisoformat(p.get("checked", ""))).days
        except ValueError:
            continue
        if keys and age > STALE_DAYS:
            out.append((age, p["checked"], p["slug"], keys))
    return sorted(out, key=lambda x: (-x[0], x[2]))

# ---- the embeddable box (new way 3, 2026-12-04) ----
EMBED_PATH = "embed/rakuten-top-rates.html"


def top_rates(n=10):
    """(newest day, [(store, rate), ...]) the n highest percentage readings on the newest day in rakuten-rates.csv."""
    rows = _rows(RK)
    if not rows:
        return "", []
    last = max(r["date"] for r in rows)
    day = [(r["store"], r["rate"]) for r in rows if r["date"] == last and pct(r["rate"]) is not None]
    day.sort(key=lambda x: (-pct(x[1]), x[0]))
    return last, day[:n]


def write_embed(write, name, site, page_url):
    """A small standalone page other sites can show in an iframe: today's 10 highest Rakuten rates, each store linked to
    its page here, and one credit line linking back. Figures and our own pages only; no referral link. Not indexed."""
    last, top = top_rates()
    if not top:
        return None
    tag = "?utm_source=embed&utm_medium=referral&utm_campaign=top-rates-box"
    lis = "".join(f'<li><a target="_blank" rel="noopener" href="{esc((page_url(s) or site + "rakuten-cash-back-rates-today-by-store/") + tag)}">{esc(s)}</a><b>{esc(r)}</b></li>'
                  for s, r in top)
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="noindex"><title>Highest Rakuten cash back today</title><style>'
            'body{margin:0;font:14px/1.4 system-ui,-apple-system,sans-serif;color:#1b1b1b;background:#fff}'
            '.box{border:1px solid #ddd;border-radius:8px;padding:12px 14px}h2{font-size:15px;margin:0 0 2px}'
            'p{margin:0 0 8px;color:#555;font-size:12px}ol{margin:0;padding-left:20px}li{display:flex;justify-content:space-between;gap:8px;padding:2px 0}'
            'li a{color:#1a56db;text-decoration:none}li b{white-space:nowrap}.cr{margin:8px 0 0;font-size:12px}'
            '@media (prefers-color-scheme:dark){body{background:#111;color:#eee}.box{border-color:#333}p{color:#aaa}li a{color:#8ab4ff}}'
            f'</style></head><body><div class="box"><h2>Highest Rakuten cash back today</h2><p>Read from each store\'s Rakuten page on {esc(_long(last))}. Rates change during the day.</p>'
            f'<ol>{lis}</ol><p class="cr">Source: <a target="_blank" rel="noopener" href="{esc(site + "rakuten-cash-back-rates-today-by-store/" + tag)}">{esc(name)}</a>, updated every morning</p></div></body></html>\n')
    write(EMBED_PATH, page)
    return last


def embed_section(site, base):
    """The part of /data/ that offers the box: a live preview and the line to paste."""
    snippet = (f'<iframe src="{site}{EMBED_PATH}" title="Highest Rakuten cash back today" width="340" height="380" '
               f'style="border:0;max-width:100%" loading="lazy"></iframe>')
    return (f'<h2 id="embed">Put today\'s highest Rakuten rates on your site</h2><p>Free to use. Paste this one line into any page; '
            f'the box updates itself each morning after our reading and links back here.</p>'
            f'<pre><code>{esc(snippet)}</code></pre><p>How it looks today:</p>{snippet}')
