"""Two pages rebuilt from the morning's readings, each titled with the question it answers:
/how-long-has-each-rakuten-rate-lasted/ and /stores-where-rakuten-beats-befrugal-today/.

build.py calls two things here:
  write_pages()        in build(), next to extras_cos.write_pages(); returns the paths built, for the sitemap
  llms_line(SITE)      one line per page for the "Live daily data" part of llms.txt

Every rate, store name and date is build.py's own. The first page reads STORE_INDEX and STORE_HISTORY
(research/rakuten-rates.csv): for each store read on the newest day, the run is the unbroken row of readings, counted back
from the newest, that all show the same rate. A run that reaches the store's first reading has no known start, so its
length is stated as "at least", never as an exact figure. Nothing here says when a rate will end. An end date is stated
only when research/rakuten-named-events.csv or research/rakuten-events.csv holds one Rakuten itself announced, with its
source, and it is the end of the event, not of any one store's rate.

The second page reads build.py's _both_sites(), the same pairing /rakuten-vs-befrugal-rates-today/ is built from, and
counts the stores the same way that page does. Its table keeps only the stores where both sites showed a percentage and
Rakuten's was the higher number.

Store names link to this site's own pages (page_slug) and no rate in a table is a referral link. The join boxes and their
disclosure are build.py's mini_cta() and cta_html().

Both pages stay when a reading is missing: they show the newest one there is and name its day (owner 2026-12-22; until then neither was built when it was
over 2 days old, and an address assistants send people to would have answered 404)."""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
NAMED = ROOT / "research" / "rakuten-named-events.csv"
EVENTS = ROOT / "research" / "rakuten-events.csv"
PUBLISHED = "2026-12-02"
LASTED_PATH = "how-long-has-each-rakuten-rate-lasted/"
LASTED_Q = "How long has each Rakuten cash back rate lasted?"
BEATS_PATH = "stores-where-rakuten-beats-befrugal-today/"
BEATS_Q = "Which stores have higher cash back on Rakuten than BeFrugal today?"
CHANGES = "rakuten-cash-back-rate-changes-today/"
BY_STORE = "rakuten-cash-back-rates-today-by-store/"
BF_FULL = "rakuten-vs-befrugal-rates-today/"
COS_FULL = "rakuten-vs-capital-one-shopping-rates-today/"
MIN_RATE = 10     # the first table lists percentage rates at or above this
RECENT = 25       # the second table lists this many of the newest changes
OLD_READINGS = True   # False = the rule until 2026-12-22: no page when the newest reading is over 2 days old
PATHS = []   # filled by write_pages(): the path of each page built this time
_BUILT = []  # (title, description, path, data file) of each page built this time, for llms_line()
UP_TO_NOTE = ('"Up to" in a rate means the top rate applies to some items or categories at that store only, and other items '
              'earn less. A headline rate can also carry conditions, such as new customers only or certain plans or items, '
              "and each site's own page for the store states them.")


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_HISTORY") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _nice(d):
    return date.fromisoformat(d).strftime("%b %-d, %Y")


def _listing(items):
    items = list(items)
    if not items:
        return ""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _days(n):
    return f"{n} day" + ("" if n == 1 else "s")


def _fresh(day):
    return bool(day) and (OLD_READINGS or (date.today() - date.fromisoformat(day)).days <= 2)


def _rate_head(day):
    """The heading of the rate column: 'Rate today', or the day itself once the newest reading is older than yesterday's."""
    return "Rate today" if (date.today() - date.fromisoformat(day)).days <= 1 else f"Rate on {date.fromisoformat(day).strftime('%b %-d')}"


# ---------------------------------------------------------------- page 1: how long each rate has lasted

def runs(b):
    """(day, [run]) for every tracked store read on the newest day. A run is a dict: store, rate, num (the percentage or
    None), since (first day of the unbroken row of readings showing today's rate), days (since to the newest day, both
    counted), open (True when the row reaches the store's first reading, so the real start is not known), before (the
    rate read just before the run, or None). (None, []) when there is no reading."""
    days = [h[-1][0] for h in b.STORE_HISTORY.values() if h]
    if not days:
        return None, []
    last = max(days)
    if not _fresh(last):
        return None, []
    out = []
    for name, (_, key, _) in b.STORE_INDEX.items():
        h = b.STORE_HISTORY.get(key, [])
        if not h or h[-1][0] != last:
            continue
        rate, i = h[-1][1], len(h) - 1
        while i > 0 and h[i - 1][1] == rate:
            i -= 1
        out.append({"store": name, "rate": rate, "num": b._pct(rate), "since": h[i][0],
                    "days": (date.fromisoformat(last) - date.fromisoformat(h[i][0])).days + 1,
                    "open": i == 0, "before": h[i - 1][1] if i > 0 else None, "first": h[0][0]})
    out.sort(key=lambda r: r["store"].lower())
    return last, out


def _announced(day):
    """[(sentence, source address)] for each end date Rakuten itself announced that covers the day read, from the two
    events files. Only what the files hold; [] when neither holds one."""
    out = []
    try:
        for r in csv.DictReader(NAMED.open()):
            if r.get("starts") and r.get("ends") and r["starts"] <= day <= r["ends"] and r.get("source"):
                out.append((f"Rakuten's own post for \"{r['event']}\" gives the dates {_long(r['starts'])} to {_long(r['ends'])}. "
                            f"Our note of what the post states: {r['stated']}", r["source"]))
    except Exception:
        pass
    try:
        for r in csv.DictReader(EVENTS.open()):
            if r.get("date") == day and (r.get("ends") or "").strip() and r.get("page"):
                out.append((f"Rakuten's promotions page, read {_long(day)}, showed the headline \"{r['headline']}\" "
                            f"with the end date {r['ends'].strip()}.", r["page"]))
    except Exception:
        pass
    return out


def lasted_facts(b):
    """Everything the first page states, or None when there is no usable reading."""
    day, rows = runs(b)
    if not day or not rows:
        return None
    long, n = _long(day), len(rows)
    week = (date.fromisoformat(day) - timedelta(days=6)).isoformat()   # the newest 7 days, the day read included
    changed = [r for r in rows if not r["open"]]
    recent = [r for r in changed if r["since"] >= week]
    opened = [r for r in rows if r["open"]]
    new = [r for r in opened if r["first"] >= week]
    s1 = (f"On {long}{b.read_time(day)}, of the {n} stores this site reads on Rakuten, {len(recent)} "
          f"{'was' if len(recent) == 1 else 'were'} showing a rate that changed in the last 7 days and {len(opened)} had shown "
          f"the same rate since our first reading.")
    s2 = (f"Of those {len(opened)}, {len(new)} {'was' if len(new) == 1 else 'were'} first read in the last 7 days, so "
          f"{'its' if len(new) == 1 else 'their'} run is short because our readings are, not because the rate is new."
          if new and opened else "")
    high = sorted((r for r in rows if r["num"] is not None and r["num"] >= MIN_RATE and r["rate"] != "None"),
                  key=lambda r: (-r["num"], r["store"].lower()))
    newest = sorted(changed, key=lambda r: (r["since"], r["store"].lower()))
    newest.sort(key=lambda r: r["since"], reverse=True)
    newest = newest[:RECENT]
    pct = sorted((r for r in rows if r["num"]), key=lambda r: (-r["num"], r["store"].lower()))
    top = pct[0] if pct else None
    desc = (f"Read {long}: {n} stores on Rakuten. {len(recent)} show a rate that changed in the last 7 days; {len(opened)} "
            f"have shown one rate since our first reading.")
    return {"day": day, "long": long, "rows": rows, "n": n, "recent": recent, "opened": opened, "new": new, "high": high,
            "newest": newest, "top": top, "s1": s1, "s2": s2, "desc": desc, "announced": _announced(day),
            "first": min(r["first"] for r in rows)}


def _since(r):
    return f"{_nice(r['since'])} (our first reading)" if r["open"] else _nice(r["since"])


def _len(r):
    return f"At least {r['days']}" if r["open"] else str(r["days"])


def _before(r):
    return "No earlier reading" if r["before"] is None else ("No cash back" if r["before"] == "None" else r["before"])


def _run_words(b, r):
    """One store's run in a sentence part: 'at least 3 days (since our first reading on ...)' or '3 days, since ...'."""
    if r["open"]:
        return f"at least {_days(r['days'])} (since our first reading on {_long(r['since'])})"
    return f"{_days(r['days'])}, since {_long(r['since'])}, when it changed from {b._say(r['before'])}"


def lasted_faq(b, f):
    """Three questions in a shopper's words, each answered only from the readings and the two events files."""
    long = f["long"]
    a1 = (f"{f['s1']} Rakuten's store pages usually state no end date, so this counts only how long each rate has lasted in "
          f"this site's own daily readings, which began on {_long(f['first'])}.")
    top = f["top"]
    if top:
        q2 = f"When does Rakuten's {top['store']} cash back rate end?"
        a2 = (f"This site has no end date from Rakuten for it. On {long}, Rakuten's page for {top['store']} showed "
              f"{b._say(top['rate'])}, the highest percentage among the {f['n']} stores read that day, and our readings have "
              f"shown that rate for {_run_words(b, top)}. A rate can change on any day.")
    else:
        q2 = "When does a Rakuten cash back rate end?"
        a2 = (f"This site has no end date from Rakuten for any store's rate. On {long}, none of the {f['n']} stores read showed "
              f"a percentage rate. A rate can change on any day.")
    if f["newest"]:
        d = f["newest"][0]["since"]
        same = [r for r in f["newest"] if r["since"] == d]
        all_d = [r for r in f["rows"] if not r["open"] and r["since"] == d]
        a3 = (f"The newest change in our readings is dated {_long(d)}, when {len(all_d)} "
              f"{'store was' if len(all_d) == 1 else 'stores were'} read at a rate different from the reading before"
              f"{': ' if len(all_d) <= 5 else ', among them '}"
              + _listing(f"{r['store']} ({b._say(r['rate'])}, was {b._say(r['before'])})" for r in same[:5]) + ".")
    else:
        a3 = f"No store read on {long} has shown more than one rate in our readings, so there is no change to list yet."
    return [("How long do Rakuten cash back rates last?", a1), (q2, a2),
            ("Which Rakuten cash back rates changed most recently?", a3)]


def _name(b, store):
    sl = b.page_slug(store)
    return f'<a href="{b.BASE}{sl}/">{b.esc(store)}</a>' if sl else b.esc(store)


def _lasted_page(b, f):
    e = b.esc
    day, long, n = f["day"], f["long"], f["n"]
    path = LASTED_PATH
    title = f"{LASTED_Q} Read {long}"
    desc = f["desc"]
    qa = lasted_faq(b, f)
    has_link = "rakuten" in b.LINKS
    high, newest = f["high"], f["newest"]
    h2a = f"Stores at {MIN_RATE}% or more on {long}, and how long each rate has lasted"
    lead_a = (f"The {len(high)} of the {n} stores read that showed a percentage rate of {MIN_RATE}% or more, highest first. "
              f"\"Days\" counts from the first day of the run to {long}, both included. \"At least\" means the run reaches "
              f"our first reading of that store, so the rate may be older than our readings."
              if high else f"No store read that day showed a percentage rate of {MIN_RATE}% or more, so there is nothing to list.")
    h2b = f"The {len(newest)} most recent rate changes in our readings" if len(newest) != 1 else "The most recent rate change in our readings"
    lead_b = ("Each row is a store whose newest rate differs from an earlier reading, newest change first. A store appears once, "
              "with its latest change. The date is the first morning we read the new rate; the change itself may have come "
              "any time after the reading before."
              if newest else "No store read that day has shown more than one rate in our readings yet.")
    t1 = ("" if not high else
          '<div class="tablewrap"><table><thead><tr><th>Store</th><th>' + _rate_head(day) + '</th><th>Same rate since</th><th>Days</th>'
          '<th>Rate before</th></tr></thead><tbody>'
          + "".join(f"<tr><td>{_name(b, r['store'])}</td><td>{e(r['rate'])}</td><td>{e(_since(r))}</td><td>{e(_len(r))}</td>"
                    f"<td>{e(_before(r))}</td></tr>" for r in high) + "</tbody></table></div>")
    t2 = ("" if not newest else
          '<div class="tablewrap"><table><thead><tr><th>Store</th><th>' + _rate_head(day) + '</th><th>First read at this rate</th>'
          '<th>Rate before</th></tr></thead><tbody>'
          + "".join(f"<tr><td>{_name(b, r['store'])}</td><td>{e('No cash back' if r['rate'] == 'None' else r['rate'])}</td>"
                    f"<td>{e(_nice(r['since']))}</td><td>{e(_before(r))}</td></tr>" for r in newest) + "</tbody></table></div>")
    ends = (f"Rakuten's store pages usually state no end date for a rate. This page shows only how long each rate has lasted in "
            f"this site's own morning readings, which began on {_long(f['first'])} and started later for many stores. A rate can "
            f"change on any day, and nothing here says when one will.")
    ann_html = "".join(f' {e(s)} (<a rel="noopener" target="_blank" href="{e(u)}">Rakuten\'s post</a>.) That is the end of the '
                       f'event as Rakuten announced it, not an end date for any one store\'s rate in these tables.'
                       for s, u in f["announced"])
    ann_md = "".join(f" {s} Source: {u} That is the end of the event as Rakuten announced it, not an end date for any one "
                     f"store's rate in these tables." for s, u in f["announced"])
    skip = ("Who can skip this page: anyone not buying from one of these stores soon. How long a rate has lasted does not "
            "say how long it will stay, and the rate Rakuten shows when you activate is the one that counts.")
    gaps = ("Readings are taken once a morning. If a morning's reading of a store is missing, the run is counted across the "
            "gap when the readings on both sides show the same rate.")
    disclosure = ('<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. '
                  f'<a href="{b.BASE}disclosure/">How we earn</a>.</p>' if has_link else "")
    body = f"""
{disclosure}
<div class="answer"><p>{e(f["s1"])}{" " + e(f["s2"]) if f["s2"] else ""}</p></div>
<p>This page is information, not financial advice. It counts the mornings on which this site read the same headline rate on a store's public page on rakuten.com. {e(skip)}</p>
<h2>{e(h2a)}</h2>
<p>{e(lead_a)}</p>
{t1}
<p>{e(UP_TO_NOTE)}</p>
<h2>{e(h2b)}</h2>
<p>{e(lead_b)}</p>
{t2}
<h2>When does a Rakuten rate end?</h2>
<p>{e(ends)}{ann_html}</p>
<h2>Related pages</h2>
<ul><li><a href="{b.BASE}{CHANGES}">Rakuten cash back rate changes today, by store</a></li><li><a href="{b.BASE}{BY_STORE}">Rakuten cash back rates today, by store</a></li></ul>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(q)}</strong><br>{e(a)}</p>" for q, a in qa)}
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title. Nothing is typed in or estimated, and this page is rebuilt from the readings after every reading. {e(gaps)}</p>
{b.data_note_html("rakuten-rates.csv", "date, store, rate")}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li>{"".join(f'<li><a rel="noopener" target="_blank" href="{e(u)}">Rakuten: the post that states the event dates</a></li>' for _, u in f["announced"])}<li><a href="{b.BASE}how-we-check-facts/">How this site checks facts</a></li><li><a href="{b.BASE}data/">Every data file this site publishes</a></li><li><a href="{b.BASE}data/rakuten-rates.csv">Every reading as a file: rakuten-rates.csv</a></li></ul>
{b.cta_html(["rakuten"]) if has_link else ""}"""
    md_t1 = ("" if not high else f"| Store | {_rate_head(day)} | Same rate since | Days | Rate before |\n|---|---|---|---|---|\n"
             + "\n".join(f"| {r['store']} | {r['rate']} | {_since(r)} | {_len(r)} | {_before(r)} |" for r in high) + "\n\n")
    md_t2 = ("" if not newest else f"| Store | {_rate_head(day)} | First read at this rate | Rate before |\n|---|---|---|---|\n"
             + "\n".join(f"| {r['store']} | {'No cash back' if r['rate'] == 'None' else r['rate']} | {_nice(r['since'])} | {_before(r)} |"
                         for r in newest) + "\n\n")
    md = (f"# {title}\n\nSource: {b.SITE}{path}\nRates read: {day}\nPublisher: {b.NAME} (independent; "
          f"{'this page carries a disclosed referral link' if has_link else 'no referral link on this page'})\n\n"
          f"{f['s1']}{' ' + f['s2'] if f['s2'] else ''}\n\nThis page is information, not financial advice. {skip}\n\n"
          f"## {h2a}\n\n{lead_a}\n\n{md_t1}{UP_TO_NOTE}\n\n## {h2b}\n\n{lead_b}\n\n{md_t2}"
          f"## When does a Rakuten rate end?\n\n{ends}{ann_md}\n\n"
          + "".join(f"## {q}\n\n{a}\n\n" for q, a in qa)
          + f"## Sources\n\n- Rakuten store pages: https://www.rakuten.com/stores\n"
          + "".join(f"- Rakuten's post with the event dates: {u}\n" for _, u in f["announced"])
          + f"- Our readings: {b.SITE}data/rakuten-rates.csv\n- Rate changes today: {b.SITE}{CHANGES}\n"
            f"- Today's rate at every store: {b.SITE}{BY_STORE}\n")
    _write(b, path, title, LASTED_Q, desc, long, day, qa, body, md, ["rakuten"] if has_link else [])
    return title, desc, path, "rakuten-rates.csv"


# ---------------------------------------------------------------- page 2: where Rakuten's rate is the higher one

def beats_facts(b):
    """Everything the second page states, or None when there is no usable reading of both sites. The counts are those of
    build.py's own comparison page: 'None' counts as zero, and a dollar amount is not compared."""
    both = b._both_sites()
    if not both or not _fresh(both[0]):
        return None
    day, rows = both
    long, n = _long(day), len(rows)
    rkw = [r for r in rows if r[3] == "rakuten"]
    bfw = [r for r in rows if r[3] == "befrugal"]
    ties = [r for r in rows if r[3] == "tie"]
    skipped = [r for r in rows if r[3] is None]
    # the table: both sites showed a percentage (not "None", not dollars) and Rakuten's number is the higher one
    lead = sorted((r for r in rkw if r[1] != "None" and r[2] != "None" and b._pct(r[1]) is not None and b._pct(r[2]) is not None),
                  key=lambda r: (-r[4], r[0].lower()))
    nobf = [r for r in rkw if r[2] == "None"]
    s1 = (f"On {long}, Rakuten paid a higher rate than BeFrugal at {len(rkw)} of the {n} stores this site reads on both; "
          f"BeFrugal was higher at {len(bfw)} and {len(ties)} {'was' if len(ties) == 1 else 'were'} equal.")
    if skipped:
        s1 += (f" The other {len(skipped)} showed a dollar amount on one site or both and "
               f"{'was' if len(skipped) == 1 else 'were'} not compared.")
    s2 = (f"At {len(lead)} of those {len(rkw)}, both sites showed a percentage, and they are listed below by the size of "
          f"Rakuten's lead; at the other {len(nobf)}, BeFrugal's page showed no cash back."
          if nobf else f"All {len(lead)} are listed below by the size of Rakuten's lead." if lead else "")
    desc = (f"Read {long}: Rakuten's rate was higher than BeFrugal's for every order at {len(rkw)} of {n} stores read on both; "
            f"BeFrugal higher at {len(bfw)}, {len(ties)} equal.")
    first = b.first_order_facts(day, rows)   # owner 2026-12-23: BeFrugal's pages mostly show what a new member's first order earns
    s2 += (f" BeFrugal is counted at the rate every order earns; at {first['n']} of the {n} stores its page shows more, for a new member's first order only." if first else "")
    return {"day": day, "long": long, "n": n, "rkw": rkw, "bfw": bfw, "ties": ties, "skipped": skipped, "lead": lead,
            "nobf": nobf, "s1": s1, "s2": s2, "desc": desc}


def _pts(x):
    return f"{x:g} point" + ("" if x == 1 else "s")


def beats_faq(b, f):
    long, lead = f["long"], f["lead"]
    pair = lambda r: f"{r[0]} ({b._say(r[1])} on Rakuten{', first order only' if b.RK_SOME.get(r[0]) == 'first order only' else ''}, {b._say(r[2])} on BeFrugal)"
    a1 = f["s1"] + (" " + f["s2"] if f["s2"] else "") + ' Many of these are "up to" rates, which apply to some items only.'
    if lead:
        a2 = (f"On {long}, among stores where both sites showed a percentage, Rakuten's lead was largest at "
              f"{_listing(pair(r) for r in lead[:3])}. The lead is between the two rates as read, not between what a given item earns.")
    else:
        a2 = f"On {long}, no store read on both sites showed a percentage on each with Rakuten's the higher number."
    upto = sum(1 for r in lead if r[1].startswith("Up to"))
    a3 = ("No. It means Rakuten's rate was the higher of the two that morning. "
          + (f"Of the {len(lead)} stores in the table, Rakuten's rate was stated with \"up to\" at {upto}, so the top rate applies "
             f"to some items only. " if lead else "")
          + "Each site's own page for the store states its rate for each category and its conditions.")
    return [(BEATS_Q, a1), ("Where is Rakuten's lead over BeFrugal largest today?", a2),
            ("Does a higher rate on Rakuten mean more cash back on my order?", a3)]


def _beats_page(b, f):
    e = b.esc
    day, long, n, lead = f["day"], f["long"], f["n"], f["lead"]
    path = BEATS_PATH
    title = f"{BEATS_Q} {date.fromisoformat(day).strftime('%B %Y')}"
    desc = f["desc"]
    qa = beats_faq(b, f)
    keys = [k for k in ("rakuten", "befrugal") if k in b.LINKS]
    nice = date.fromisoformat(day).strftime("%b %-d")
    h2 = f"Stores where Rakuten's rate was the higher percentage on {long}"
    lead_p = (f"The {len(lead)} stores, of the {n} read on both sites that morning, where each site showed a percentage and "
              f"Rakuten's was the higher number, largest lead first. The lead is in percentage points: 10% against 4% is a "
              f"lead of 6 points. Stores where either site showed no cash back or a dollar amount are left out of this table."
              if lead else "No store read on both sites that morning showed a percentage on each with Rakuten's the higher number.")
    small = lambda s: f'<br><small class="cond">{e(b.rk_small(s, day))}</small>' if b.rk_small(s, day) else ""
    table = ("" if not lead else
             f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rakuten, {nice}</th><th>BeFrugal, {nice}</th>'
             f'<th>Rakuten higher by</th></tr></thead><tbody>'
             + "".join(f"<tr><td>{_name(b, r[0])}</td><td>{e(r[1])}{small(r[0])}</td><td>{e(r[2])}</td><td>{e(_pts(r[4]))}</td></tr>" for r in lead)
             + "</tbody></table></div>")
    cos_built = COS_FULL in getattr(getattr(b, "extras_cos", None), "PATHS", [])
    # owner 2026-12-14: once the Capital One Shopping reader is off that page holds its last readings, and the link says so
    cos_label = getattr(getattr(b, "extras_cos", None), "link_label", lambda fresh, stale: fresh)(
        "Rakuten vs Capital One Shopping, store by store today", "Rakuten vs Capital One Shopping, store by store: the last readings, {long}")
    related = (f'<li><a href="{b.BASE}{BF_FULL}">Rakuten vs BeFrugal, every store read on both today</a>: the full table, '
               f'with the stores where BeFrugal\'s rate was higher</li>'
               + (f'<li><a href="{b.BASE}{COS_FULL}">{cos_label}</a></li>' if cos_built else "")
               + f'<li><a href="{b.BASE}{BY_STORE}">Rakuten cash back rates today, by store</a></li>')
    skip = ("Who can skip this page: anyone not buying from one of these stores soon, and anyone whose item falls outside "
            "the category a headline rate applies to. Only one cash back site can track a given order.")
    disclosure = (f'<p class="disclosure">This page contains referral link{"s" if len(keys) > 1 else ""}. We earn points or cash '
                  f'if you sign up through {"them" if len(keys) > 1 else "it"}. <a href="{b.BASE}disclosure/">How we earn</a>.</p>'
                  if keys else "")
    body = f"""
{disclosure}
<div class="answer"><p>{e(f["s1"])}{" " + e(f["s2"]) if f["s2"] else ""}</p></div>
<p>This page is information, not financial advice. It sets two rates side by side, each read once that morning on rakuten.com and on befrugal.com, and says nothing about which site tracks purchases more reliably or pays sooner. A rate can change within a day, and the rate each site shows when you activate is the one that counts. {e(skip)}</p>
<h2>{e(h2)}</h2>
<p>{e(lead_p)}</p>
<p class="fine tablenote">The rates in this table are plain text, not links.</p>
{table}
<p>{e(UP_TO_NOTE)}</p>
<h2>Related pages</h2>
<ul>{related}</ul>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(q)}</strong><br>{e(a)}</p>" for q, a in qa)}
<h2>How the readings are taken</h2>
<p>Once a day, in the morning Pacific time, a script opens each store's public page on rakuten.com and, one page at a time, on befrugal.com, and records the headline rate each page states. A store is counted only when both pages were read that morning under the same store name; stores that could not be matched are left out, not guessed. Nothing is typed in or estimated.</p>
{b.data_note_html("befrugal-rates.csv", "date, store, rate")}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a rel="noopener" target="_blank" href="https://www.befrugal.com/coupons/stores/">BeFrugal: store pages (read daily)</a></li><li><a href="{b.BASE}how-we-check-facts/">How this site checks facts</a></li><li><a href="{b.BASE}data/">Every data file this site publishes</a></li><li><a href="{b.BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li><li><a href="{b.BASE}data/befrugal-rates.csv">Our readings: befrugal-rates.csv</a></li></ul>
{b.cta_html(keys)}"""
    md = (f"# {title}\n\nSource: {b.SITE}{path}\nRates read: {day}\nPublisher: {b.NAME} (independent; "
          f"{'this page carries disclosed referral links' if keys else 'no referral link on this page'})\n\n"
          f"{f['s1']}{' ' + f['s2'] if f['s2'] else ''}\n\nThis page is information, not financial advice. {skip}\n\n"
          f"## {h2}\n\n{lead_p}\n\n"
          + ("| Store | Rakuten | BeFrugal | Rakuten higher by |\n|---|---|---|---|\n"
             + "\n".join(f"| {r[0]} | {r[1]} | {r[2]} | {_pts(r[4])} |" for r in lead) + "\n\n" if lead else "")
          + f"{UP_TO_NOTE}\n\n" + "".join(f"## {q}\n\n{a}\n\n" for q, a in qa)
          + f"## Sources\n\n- Rakuten store pages: https://www.rakuten.com/stores\n- BeFrugal store pages: https://www.befrugal.com/coupons/stores/\n"
            f"- Our readings: {b.SITE}data/rakuten-rates.csv and {b.SITE}data/befrugal-rates.csv\n"
            f"- Every store read on both sites: {b.SITE}{BF_FULL}\n"
          + (f"- Rakuten and Capital One Shopping, store by store: {b.SITE}{COS_FULL}\n" if cos_built else ""))
    _write(b, path, title, BEATS_Q, desc, long, day, qa, body, md, keys)
    return title, desc, path, "befrugal-rates.csv"


# ---------------------------------------------------------------- shared

def _write(b, path, title, h1, desc, long, day, qa, body, md, top_keys):
    """Writes index.html (Article and FAQPage JSON-LD, build.py's layout) and index.md for one page."""
    e = b.esc
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": day, "datePublished": min(PUBLISHED, day), "mainEntityOfPage": b.SITE + path,
           "author": {"@type": "Organization", "name": b.NAME, "url": b.SITE + "about/"},
           "publisher": {"@type": "Organization", "name": b.NAME, "url": b.SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}]
    ld = b.gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{b.BASE}">Home</a> <span>/</span> '
               f'<a href="{b.BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{e(h1)}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{b.BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{b.mini_cta(top_keys) if top_keys else ""}{body}</article></div>')
    b.write(path + "index.html", b.layout(
        f"{title} | {b.NAME}", desc, content, path,
        "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{path}index.md">', og_type="article"))
    b.write(path + "index.md", md)


def write_pages(build=None):
    """Builds each page the day's readings allow. Returns the paths built, for the sitemap."""
    b = build or _b()
    PATHS.clear()
    _BUILT.clear()
    for facts, page in ((lasted_facts, _lasted_page), (beats_facts, _beats_page)):
        f = facts(b)
        if f:
            built = page(b, f)
            PATHS.append(built[2])
            _BUILT.append(built)
    return list(PATHS)


def llms_line(site):
    """One line per page built, with the day's counts; '' when none was built."""
    return "".join(f"- [{t}]({site}{p}): {d} Readings as CSV: {site}data/{f}\n" for t, d, p, f in _BUILT)
