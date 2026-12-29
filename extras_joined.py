"""The page on Rakuten's sign-up bonus in January 2027 and its look-up "I joined on ..." (2026-12-23, after the owner's plan of that day: one new address for January,
live with the first reading that names a new last day, at the latest on January 4).

While it waits, the page is content-next/rakuten-sign-up-bonus-january-2027.md: nothing on the site shows it or links to it. It goes live by itself, once, with the first
publish on which all three hold (release(), called by publish.sh ahead of the page limit and by the cloud workflows ahead of check.py):
  1. the newest reading of Rakuten's refer-a-friend page names a last day to join after December 31, 2026, or it is January 4, 2027 or later and January has been read;
  2. the page's own line "second_reader:" holds the day somebody who did not write it read it. While it is empty the page never goes live;
  3. the day still has room for a new page (research/private/pages_today.py, on the Mac only).
Then the file moves to content/ and is a page like any other. Nothing is typed on that day: amount, purchases, days, last day and hours come from the readings
(research/program-offers.csv, rakuten-offer-period.csv, rakuten-page-read-at.csv), and so do its title, its short answer and the sentences on other pages that lead to it.
Everything it says names the day it was read, so a page built on December 31 is still right for somebody who opens it on January 1.

  python extras_joined.py             what has been read, and whether the page would go live now
  python extras_joined.py --release   the step itself (never stops a publish)
Undo before it is live: empty "second_reader:". After: take the file out of content/ and give its address a line in research/retired-pages.json."""
import csv
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import next_terms

ROOT = Path(__file__).parent
SLUG = "rakuten-sign-up-bonus-january-2027"
WAITS, LIVE = ROOT / "content-next" / f"{SLUG}.md", ROOT / "content" / f"{SLUG}.md"
HOURS = ROOT / "research" / "rakuten-page-read-at.csv"   # every reading of Rakuten's page that said something new, with its hour (program_offers.py)
OLD_END = date(2026, 12, 31)      # the last day to join that the page named in December
OLD_WORDS = "11:59 PM PT December 31, 2026"
FIRST_DAY = date(2026, 10, 1)     # the first day of that period, as Rakuten's terms name it (read December 23, 2026)
AT_LATEST = date(2027, 1, 4)      # from this day on the page also goes live without a new last day
YEAR, FEBRUARY = date(2027, 1, 1), date(2027, 2, 1)
long, plus = next_terms.long, lambda d, n: d + timedelta(days=n)
short = lambda d: f"{d:%B} {d.day}"


def live():
    return LIVE.exists()


def pacific():
    """Today at Rakuten and at this site, whatever zone the machine is set to."""
    return datetime.now(ZoneInfo("America/Los_Angeles")).date()


def readings(offers=None, period=None, hours=None):
    """Every full reading of Rakuten's refer-a-friend page, oldest first: day, hour ("" when it was not kept), amount, purchases, days, last day to join and its hour.
    From January 1 on a reading counts only with the last day that was read with it: none is carried over from December, because a page whose last day this site could
    not read would then pass for one that names no new one. missed() says so when a day has no full reading."""
    offers, period, hours = offers or next_terms.OFFERS, period or next_terms.PERIOD, hours or HOURS
    ends = [(p["date"], p["ends_as_stated"]) for p in csv.DictReader(period.open())]
    kept, out = {}, []
    for h in csv.DictReader(hours.open()) if hours.exists() else []:
        kept.setdefault(h["read_at"][:10], []).append(h)
    for r in csv.DictReader(offers.open()):
        if r["program"] != "Rakuten" or not r["bonus_as_stated"].strip():
            continue
        day, early = r["date"], r["date"] < YEAR.isoformat()
        end = next((e for d, e in reversed(ends) if d == day or early and d < day), OLD_WORDS if early else "")
        said = [(h["read_at"][11:16], h["bonus_as_stated"], h["condition_as_stated"], h["ends_as_stated"] or (end if early else "")) for h in kept.get(day, [])]
        now = (r["bonus_as_stated"], r["condition_as_stated"], end)
        # the day's row says something its last kept hour does not: read later without an hour, or written in by hand. Not when that last look found no last day
        # and the row still holds the one of an earlier hour.
        if end and (not said or said[-1][1:] != now) and not (said and not said[-1][3] and end in [s[3] for s in said]):
            said.append(("", *now))
        out += [_values(day, *s) for s in said if s[3]]
    return [x for x in out if x]


def _values(day, at, bonus, condition, ends):
    spend, within = next_terms.first(next_terms.ASKED, condition), next_terms.first(next_terms.WITHIN, condition)
    if not spend or not within:   # a page of another shape is for a person to read (next_terms.py says so and stops); never filled in from December
        return None
    try:
        end = next_terms.said(ends)
    except (AttributeError, ValueError):
        return None
    by = re.match(r"\d{1,2}:\d\d [AP]M(?= PT)", ends)
    return {"day": date.fromisoformat(day), "at": at, "now": bonus.strip(), "spend": spend.group(1), "days": int(within.group(1)), "end": end, "by": by.group(0) if by else ""}


def blind(offers=None, period=None, hours=None):
    """Day and hour of the newest look at Rakuten's page when it found no last day to join in words this site knows, else "". One written in by hand counts as read."""
    offers, period, hours = offers or next_terms.OFFERS, period or next_terms.PERIOD, hours or HOURS
    looks = list(csv.DictReader(hours.open())) if hours.exists() else []
    day = max([r["date"] for r in csv.DictReader(offers.open()) if r["program"] == "Rakuten" and r["bonus_as_stated"].strip()][-1:] + [h["read_at"][:10] for h in looks[-1:]], default="")
    ends = [p["ends_as_stated"] for p in csv.DictReader(period.open()) if p["date"] == day]
    said = [h for h in looks if h["read_at"][:10] == day]
    lost = bool(said) and not said[-1]["ends_as_stated"]      # the day's last kept hour names none; the day's row may still hold the one of an earlier hour
    if not day or ends and not (lost and ends[-1] in [h["ends_as_stated"] for h in said]):
        return ""
    return long(date.fromisoformat(day)) + (hour({"at": said[-1]["read_at"][11:16]}) if said else "")


terms = lambda r: (r["now"], r["spend"], r["days"])


def hour(r):
    """", 5:06 AM" for a reading whose hour was kept, else nothing."""
    if not r["at"]:
        return ""
    h, m = map(int, r["at"].split(":"))
    return f", {h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def due(today=None, rows=None, look=None):
    """(does the page belong on the site now, why). look: what blind() says."""
    today, rows, look = today or pacific(), rows if rows is not None else readings(), blind() if look is None else look
    if not rows:
        return False, "Rakuten's page has not been read"
    r = rows[-1]
    if r["end"] > OLD_END and r["end"] >= r["day"]:
        return True, f"Rakuten's page, read {long(r['day'])}, names {long(r['end'])} as the last day to join"
    if look:      # "no new last day" is never said on a look that could not read one
        return False, f"the newest look at Rakuten's page ({look}) found no last day to join in words this site knows; the last one read is {long(r['end'])}, on {long(r['day'])}"
    if today >= AT_LATEST and r["day"] == today:      # and only on a reading of that same day
        return True, f"it is {long(today)}, and Rakuten's page, read {long(r['day'])}, still names no new last day"
    if today >= AT_LATEST:
        return False, f"it is {long(today)}, but the last full reading of Rakuten's page is of {long(r['day'])}"
    return False, f"Rakuten's page, read {long(r['day'])}, still names {long(r['end'])}; without a new last day the page goes live on {long(AT_LATEST)}"


def missed(now=None, rows=None, look=None):
    """A line for the publish log when the newest look at Rakuten's page found no last day in words this site knows, or when a day in January has no full reading at all:
    its words may have changed, and then a new last day may stand there unread."""
    now, rows, look = now or datetime.now(ZoneInfo("America/Los_Angeles")), rows if rows is not None else readings(), blind() if look is None else look
    ask = 'and a new one may stand there unread. Read https://www.rakuten.com/referral by eye, then MIDNIGHT.md, "If Rakuten has reworded its page"'
    if now.date() >= FEBRUARY:
        return ""
    if look:
        return f"NO LAST DAY COULD BE READ ON RAKUTEN'S PAGE ({look}): its words have changed, {ask}"
    if now.date() < YEAR or rows and (now.date() - rows[-1]["day"]).days <= (0 if now.hour >= 6 else 1):
        return ""
    return f"NO FULL READING OF RAKUTEN'S PAGE TODAY ({long(now.date())}; the last one is of {long(rows[-1]['day']) if rows else 'no day'}): its words may have changed, {ask}"


def second_reader(path=WAITS):
    m = re.search(r"(?m)^second_reader: *(\d{4}-\d\d-\d\d)\b", path.read_text().split("---", 2)[1]) if path.exists() else None
    return m.group(1) if m else ""


def room():
    """New pages the day still has room for; the cloud has no list and no limit of its own."""
    f = ROOT / "research" / "private" / "pages_today.py"
    if not f.exists():
        return 1
    m = re.search(r"(\d+) left of", subprocess.run([sys.executable, str(f)], capture_output=True, text=True, cwd=ROOT).stdout)
    return int(m.group(1)) if m else 0


def keeps_a_place():
    """1 while the page waits in January, else 0. Until the new last day is up Rakuten's page is also looked at in the middle of the day, when the morning's drafts have already
    taken the places for new pages: release_draft.py leaves this one free."""
    return int(YEAR <= pacific() < FEBRUARY and WAITS.exists() and not live() and bool(second_reader()))


def _move(a, b):
    """The page changes its folder. In a rehearsal box (january-2027/rehearse.sh) content-next/ is a link to the project's own folder: there the page is copied, never taken away."""
    b.write_text(a.read_text())
    if ROOT.resolve() in a.resolve().parents:
        a.unlink()


def release():
    """The step in publish.sh and in the workflows. Returns what it did, or why not, in one line."""
    if live() or not WAITS.exists():
        return ""
    yes, why = due()
    if not yes:
        return f"the January page waits: {why}"
    if not second_reader():
        return f"THE JANUARY PAGE IS DUE ({why}) BUT NOBODY HAS READ IT: write the day into its line second_reader: ({WAITS.relative_to(ROOT)})"
    if ROOT.resolve() not in LIVE.parent.resolve().parents:
        return "the January page is due, but content/ is a link to another folder here: nothing is written there"
    if room() < 1:
        return f"the January page is due ({why}), but today's places for new pages are taken: it goes with the first publish of tomorrow, or today with a place moved from a later day (research/private/page-moves.csv)"
    _move(WAITS, LIVE)
    r = subprocess.run([sys.executable, "check.py"], capture_output=True, text=True, cwd=ROOT)
    if r.returncode and SLUG in r.stdout + r.stderr:      # words the readings of that day made too long, for example: one page may not stop the whole site
        LIVE.unlink() if WAITS.exists() else _move(LIVE, WAITS)
        return "THE JANUARY PAGE IS DUE BUT WAITS, because check.py says: " + next(l for l in (r.stdout + r.stderr).splitlines() if SLUG in l)[:200]
    return f"the January page goes live: {why}"


# ---- the words ----------------------------------------------------------------------------------------------------------------------------------------------

def quarter(d):
    """The payment that takes in what a store confirms on this day, by Rakuten's blog: counted by calendar quarter."""
    return date(d.year + (d.month > 9), (d.month - 1) // 3 * 3 % 12 + 5 if d.month < 10 else 2, 15)


def pay_days(d):
    """The two payment days next after this day, by Rakuten's blog, each with the last day on which a store can confirm for it."""
    ends = [date(y, m, n) for y in range(d.year - 1, d.year + 2) for m, n in ((3, 31), (6, 30), (9, 30), (12, 31))]
    return [(e, quarter(e)) for e in ends if quarter(e) >= d][:2]


def december(rows):
    """The last reading that still said what Rakuten's page said all December: the offer of everybody who joined in December."""
    first = next((r for r in rows if r["end"] <= OLD_END), rows[0])
    return [r for r in rows if terms(r) == terms(first) and r["end"] <= OLD_END and r["day"] < YEAR or r is first][-1]


def of_day(rows, d):
    """The terms that hold for somebody who joined on this day: those of the last reading made by then (the first one stands for the days before it, back to October 1)."""
    return next((r for r in reversed(rows) if r["day"] <= d), rows[0])


def unread(rows, d):
    """The other offer somebody may have got who joined on this day, because the page changed after the last reading before it and before the next one; None when that is clear.
    December's offer ran, in its own terms, to the end of December 31, so another amount first read in January leaves no such day."""
    r = of_day(rows, d)
    n = next((x for x in rows if x["day"] > d), None)
    return n if n and terms(n) != terms(r) and r["day"] < d and not (d <= OLD_END and n["day"] >= YEAR) else None


def words(rows=None):
    """The {{joined:...}} marks of the page, for whatever the newest reading says. Every sentence about the offer carries the day it was read."""
    rows = rows if rows is not None else readings()
    dec, r = december(rows), rows[-1]
    day, end, window = long(r["day"]), long(r["end"]), f"{r['days']} days"
    named, up = r["end"] > OLD_END, r["end"] > OLD_END and r["end"] >= r["day"]
    old = next((x for x in reversed(rows) if terms(x) != terms(r)), None)      # the last reading that said another amount, purchases or days
    jan = next((x for x in reversed(rows) if YEAR <= x["day"] < FEBRUARY), r)
    later = r["day"] >= FEBRUARY and jan["now"] != r["now"]      # from February on the title tells what January's offer was
    apart = terms(r) != terms(dec)
    yet = "" if old else "still "
    who = "for a new member who joins through a member's link"
    head, now = "Rakuten sign-up bonus January 2027: ", ("now " if old and old["now"] != r["now"] else "") + r["now"]
    fit = lambda n, *ways: next((w for w in ways if len(w) <= n), ways[-1][:n])      # the first wording that is short enough
    within = f" within {old['days']} days" if old and old["days"] != r["days"] else ""
    was = f" It was {old['now']} after {old['spend']}{within} when last read on {long(old['day'])}." if old else ""
    # The first paragraph stays under about 135 characters, four lines on a phone, so that the two lines below it are still in the first screen (390 x 664): what changed is said there
    shown = (f"On {day}, Rakuten {yet}showed {r['now']}: join by a member's link, spend {r['spend']} in {window}. "
             f"Its last day, {short(r['end'])}, has passed.")
    if up:
        lead = (f"As read on {day}, Rakuten's sign-up bonus is {r['now']}: join through a member's link by {end} and spend {r['spend']} in {window}."
                + (" No need to wait for January." if pacific() < YEAR else ""))
        if not old and dec["end"] < r["end"]:   # 2026-12-29: assistants told people the offer was over on December 31, so the page says first that it is not
            lead = (f"As read on {day}, Rakuten's {r['now']} sign-up bonus goes on in January 2027: the last day to join moved from {short(dec['end'])} to {end}. "
                    f"Join through a member's link and spend {r['spend']} in {window}." + (" No need to wait for January." if pacific() < YEAR else ""))
        # what this page alone answers: the December page's title says "Rakuten sign-up bonus, January 2027: $50 with a referral, $10 without" from January on (12-28)
        title = fit(65, *([f"Rakuten {now} bonus in January 2027: extended to {end}"] if not old and dec["end"] < r["end"] else []), f"Rakuten {now} bonus, January 2027: last day to buy, and when paid", f"{head}{now}, join by {short(r['end'])}", f"{head}{r['now']}")
        desc = f"Read {day}: {r['now']} after {r['spend']} of purchases, join by {end}. Joined in December? Enter your day: last day to buy, first payment."
    elif named:
        title = fit(65, f"{head}{r['now']} for joining by {short(r['end'])}", f"{head}{r['now']}")
        desc = f"Read {day}: {yet}{r['now']} after {r['spend']} of purchases, but the last day it named was {end}. Enter the day you joined: last day to buy, payment."
        lead = shown
    elif r["end"] >= r["day"]:      # December's last day is still ahead and nothing is said about January: only if somebody puts the page live by hand
        title = fit(65, f"{head}not posted yet ({short(r['day'])})", f"{head}not posted yet")
        desc = f"Read {day}: Rakuten names no offer for January yet; {r['now']} until {end}. Joined in December? Enter your day: last day to buy, first payment."
        lead = f"Rakuten has not said what its sign-up bonus is from January 1, 2027. Its page, read on {day}, gives {r['now']} to a new member who joins through a member's link by {end} and spends {r['spend']} within {window}.{was}"
    else:
        title = fit(65, f"{head}{now} shown, no last day yet", f"{head}{now}, no last day yet", f"{head}{r['now']}")
        desc = f"Read {day}: {r['now']} after {r['spend']} of purchases {yet}shown, no new last day. Joined in December? Enter your day: last day to buy, first payment."
        lead = shown
    if later:
        title = fit(65, f"{head}was {jan['now']}, now {r['now']}" + (f", join by {short(r['end'])}" if up else ""), f"{head}was {jan['now']}, now {r['now']}")
        desc = f"What Rakuten's page showed in January 2027 and shows now, read {day}. Enter the day you joined: last day to buy, first payment."
    # Rakuten may change December's offer before the month is over: then two offers stand for people who joined in December
    split = next((x for x in rows if x["day"] >= dec["day"] and terms(x) != terms(dec) and x["day"] < YEAR), None)
    until = [x for x in rows if x["day"] < YEAR and terms(x) == terms(dec) and (not split or x["day"] <= split["day"])][-1]      # the last December reading of December's offer
    say = lambda x: f"{x['now']} after {x['spend']} of purchases within {x['days']} days of joining"
    buys = lambda d: plus(d, min(x["days"] for x in (of_day(rows, d), unread(rows, d)) if x) - 1)      # the last day to buy, by the shorter offer where two may stand
    dec30 = date(2026, 12, 30)
    d30 = min(dec30, r["day"])      # the example in the box is December 30; a page that goes live before that day takes the day it was read
    of30, not30, buy = of_day(rows, d30), unread(rows, d30), buys(d30)
    over = r["day"] > plus(OLD_END, of_day(rows, OLD_END)["days"] - 1)      # nobody who joined in December can still buy for the bonus
    kept = lambda x, y: f"the {x['now']} offer" if x["now"] != y["now"] or terms(x) == terms(y) else f"{x['now']} after {x['spend']}" if x["spend"] != y["spend"] else f"your {x['days']} days"
    nth = f"{d30.day}{ {21: 'st', 22: 'nd', 23: 'rd'}.get(d30.day, 'th')}"
    on30 = f"joined on the {nth}, spend {of30['spend']} by {short(buy)}"
    if over:
        keep = f"<strong>Joined in December?</strong> Your last day to buy has passed; for the {nth} it was {short(buy)}."
    elif split:
        oneday = until["day"] == split["day"]      # both were read on the same day
        keep = f"<strong>Joined through a member's link before {short(until['day'])}?</strong> You keep {kept(until, split)}"      # on that day itself the change may have come after the reading
        if split["day"] > d30 and not not30:      # the change was read on December 31
            to = split["now"] if split["now"] != until["now"] else f"{split['now']} after {split['spend']} in {split['days']} days"
            keep += f"; {on30}. " + (f"On the 31st: {until['now']}, then {to}." if oneday else f"On December 31 it was {to}.")
        else:
            other = (f"The amount you saw: buy by {short(buy)}" if not30 else f"The {of30['now']} offer: spend {of30['spend']} by {short(buy)}" if of30["now"] != until["now"] else
                     f"{of30['now']} after {of30['spend']}, by {short(buy)}" if of30["spend"] != until["spend"] else f"{of30['days']} days: spend {of30['spend']} by {short(buy)}")
            keep += f". <strong>On {short(d30)}?</strong> {other}."
    elif later and terms(jan) == terms(dec):      # the offer changed after January: everybody who joined in January keeps the old one as well
        keep = f"<strong>Joined through a member's link in December or January?</strong> You keep {kept(dec, r)}; {on30.replace(f'the {nth}', short(d30))}."
    else:
        keep = f"<strong>Joined in December through a member's link?</strong> You keep {kept(dec, r)}; {on30}."
    (e1, p1), (e2, p2) = pay_days(r["day"])
    from_ = lambda e: short(date(e.year, e.month - 2, 1))      # the first day of the quarter: what was confirmed before it was due on an earlier payment day
    pays = f"<strong>Not paid yet?</strong> Orders confirmed {from_(e1)} to {short(e1)} are paid by {short(p1)}; {from_(e2)} to {short(e2)}, by {short(p2)}."
    ahead = r["end"] >= r["day"]      # the last day it names was still ahead when the page was read
    page = f"Rakuten's refer-a-friend page, read {day}, {'states' if ahead else yet + 'shows'} {r['now']} {who} and makes qualifying purchases totaling at least {r['spend']} within {window} of joining."
    joining = page + ((f" The last moment to join is {r['by']} Pacific on {end}" if r["by"] else f" The last day to join is {end}") + f"; somebody who joins on that day has until {long(plus(r['end'], r['days'] - 1))} to buy." if ahead else
                      f" The last day to join that it names, {end}, has passed, and no new last day was posted.") + ("" if up or not ahead else " What Rakuten offers after that is not posted yet.") + was
    gap = [x for x in rows if x["day"] >= YEAR and x["end"] <= OLD_END]
    if up and gap:
        opened = (f"- What Rakuten counts for somebody who joined after {long(OLD_END)} and before its page named the new last day; read on {long(gap[-1]['day'])}{hour(gap[-1])}, it still named the old one. "
                  "In October 2026 the new period was dated back to the first of the month. The amount on the page you joined from is the one to go by.")
    elif up:
        opened = f"- Whether the offer stays as it is until {end}. Rakuten's terms say it may be changed or ended at any time."
    else:
        opened = ("- Which last day Rakuten names next, and whether the amount stays. After the period that ended on September 30, 2026, its page still showed the old last day on "
                  "October 1; the new period was reported on October 2 and dated from October 1."
                  + ("" if ahead else f"\n- What Rakuten counts for somebody who joins while its page names no new last day. The amount on the page you join from is the one to go by."))
    qa = (f"As read on {day}, {r['now']} after {r['spend']} of qualifying purchases within {window}, for a new member who joins through a member's link" + (f" by {end}." + ("" if up else " What Rakuten offers after that is not posted yet.") if ahead else
          f". The last day to join that Rakuten's page names, {end}, had passed, and no new last day was posted when it was read.") + was)
    if later or r["day"] >= FEBRUARY:
        qa = f"{jan['now']} after {jan['spend']} of purchases within {jan['days']} days, as last read in that month on {long(jan['day'])}. {qa.replace(was, '')}"
    desc = fit(160, desc, desc.replace("Enter your day: last day to buy, first payment.", "Your last day to buy, by day."), f"Read {day}: {r['now']} after {r['spend']} of purchases. Your last day to buy and first payment, by the day you joined.")
    at = lambda x: long(x["day"]) + (hour(x) if split and split["day"] == until["day"] else "")
    need = dec["spend"] + (f" ({split['spend']} if you joined from {long(split['day'])} on)" if split and split["spend"] != dec["spend"] else "")
    return {"title": title, "desc": desc, "answer": lead, "keep": keep, "pays": pays, "joining": joining, "open": opened, "qa": qa, "now": r["now"], "day": day,
            "yours": (f"In December 2026 Rakuten's page showed {say(until)} when read on {at(until)}, and {say(split)} when read on {at(split)}." if split else
                      f"Rakuten's page has shown {say(dec)} on every day it was read in December, last on {long(until['day'])}." if pacific() < YEAR else
                      f"In December 2026 Rakuten's page showed {say(dec)}, last read then on {long(until['day'])}."),
            "left": (f"For everybody who joined in December the last day to buy has passed. What counted was orders with at least {need} of items that earn cash back:" if over else
                     f"What is left is one order, or several, with at least {need} of items that earn cash back:"),
            "joinhead": "I want to join now" if r["day"] >= FEBRUARY else "I want to join now, or in January 2027" if pacific() < YEAR else "I want to join in January 2027", "passed": " That day has passed." if over else "",
            "stepa": ("Orders for which the member had opened the store from Rakuten's site, app or browser extension." if over else
                      "Start at Rakuten's site, app or browser extension each time, and open the store from there."),
            "stepb": ("Orders the member paid for. Amazon.com orders, most gift cards, and orders that were returned, canceled or exchanged did not count:" if over else
                      "Pay for it yourself. Amazon.com orders, most gift cards, and orders that are returned, canceled or exchanged do not count:"),
            "wait": "" if over else "3. Do not wait for the last day. An order that falls through leaves no time for another one.",
            "changes": ("A change after the day you joined is for people who join later." if split else
                        f"The {r['now']} after {r['spend']}{f' within {window}' if r['days'] != dec['days'] else ''} that the page shows now is for people who joined later." if apart else
                        "A new last day or another amount is for people who join later."),
            "buyby": long(buys(dec30)), "buyfor": of_day(rows, dec30)["spend"], "table": join_table(rows), "buys": buy_table(), "shown": shown_table(rows)}


def join_table(rows):
    """| joined on | last day to buy | for the days around New Year; only the number of days is needed for it."""
    days = [date(2026, 12, d) for d in (1, 5, 10, 15, 20)] + [plus(date(2026, 12, 24), n) for n in range(13)] + [date(2027, 1, d) for d in (10, 15, 20, 31)]
    return "\n".join(["| You joined on | Last day to buy |", "|---|---|"] + [f"| {long(d)} | {long(plus(d, of_day(rows, d)['days'] - 1))} |" for d in days])


def span(a, b):
    """September 10 to 24, 2026; September 25 to December 10, 2026; December 24, 2026 to March 10, 2027."""
    return f"{short(a)} to {b.day}, {b.year}" if (a.year, a.month) == (b.year, b.month) else f"{short(a)} to {long(b)}" if a.year == b.year else f"{long(a)} to {long(b)}"


def buy_table():
    """| you bought | paid if the store confirms in 3 weeks | if it takes 14 | : the days on which the answer is the same, joined to one line."""
    out, d = [], date(2026, 9, 10)
    while d <= date(2027, 6, 9):
        pay = quarter(plus(d, 21)), quarter(plus(d, 98))
        if out and out[-1][2] == pay:
            out[-1][1] = d
        else:
            out.append([d, d, pay])
        d = plus(d, 1)
    return "\n".join(["| You bought | Paid by, if the store confirms in 3 weeks | Paid by, if it takes 14 weeks |", "|---|---|---|"]
                     + [f"| {span(a, b)} | {long(p)} | {long(q)} |" for a, b, (p, q) in out])


def shown_table(rows):
    """What Rakuten's page showed, reading by reading: the last one of December's offer, the first of January, every one that said something new, the newest."""
    dec, new = december(rows), rows[-1]
    keep = [dec]
    for r in rows[next(i for i, x in enumerate(rows) if x is dec) + 1:]:
        if (terms(r), r["end"]) != (terms(keep[-1]), keep[-1]["end"]) or r["day"] >= YEAR > keep[-1]["day"] or r is new:
            keep.append(r)
    keep = keep[:1] + keep[1:][-7:]
    cell = lambda r: long(r["end"]) + (" (passed)" if r["end"] < r["day"] else "")
    return "\n".join(["| Read (Pacific time) | Bonus | Purchases asked for | Last day to join |", "|---|---|---|---|"]
                     + [f"| {long(r['day'])}{hour(r)} | {r['now']} | {r['spend']} within {r['days']} days | {cell(r)} |" for r in keep])


_WORDS = {}
_IF_LIVE = re.compile(r"(\s*)\{\{january(?::(\d{4}-\d\d-\d\d))?\|((?:[^{}|]|\{\{[^{}|]*\}\})*)\}\}")


def tokens(text, where=""):
    """{{joined:<word>}}: the words of the page above. {{january|<sentence>}}: a sentence on another page that leads to the January page; it stands there only while that page
    exists. {{january:2026-12-30|<sentence>}}: and not before that day (a page held still for a test). Why a sentence: ChatGPT's robot opens an address it has never seen within
    seconds of reading an old page that links to it in its text, and hardly ever from a menu or a footer (270 of 273 first openings, measured 2026-12-23)."""
    if "{{january" in text:
        text = _IF_LIVE.sub(lambda m: m.group(1) + aged(m.group(3)) if live() and (m.group(2) or "") <= pacific().isoformat() else "", text)   # a waiting sentence leaves nothing behind, not even its space
        if "{{january" in text:
            raise SystemExit(f"a {{{{january|sentence}}}} mark is not written right ({where})")
    if "{{joined:" not in text:
        return text
    if not _WORDS:
        _WORDS.update(words())

    def one(m):
        if m.group(1) not in _WORDS:
            raise SystemExit(f"{{{{joined:{m.group(1)}}}}} is not a known mark ({where})")
        return _WORDS[m.group(1)]
    return re.sub(r"\{\{joined:([a-z]+)\}\}", one, text)


def aged(s):
    """From February on nobody is joining in January any more."""
    return s if pacific() < FEBRUARY else s.replace("in December, or joining in January", "in December or January")


def waiting(parse):
    """The page while it waits, for check.py: a fault is seen before the day it goes live, not on it."""
    try:
        return [parse(WAITS)] if WAITS.exists() and not live() else []
    except SystemExit as e:
        print("warning: the page that waits for January cannot be read:", e)
        return []


def line(base):
    """The same sentence for the pages that are written in code; nothing while the page waits."""
    return aged(f'<p>Joined Rakuten in December, or joining in January? <a href="{base}{SLUG}/">Which sign-up bonus is yours, the last day to buy and the payment date</a>, by the day you joined.</p>'
                if live() else "")


def home_link(base):
    """The link in the line under the home page's table of rates; nothing while the page waits."""
    return f'<a href="{base}{SLUG}/">Rakuten sign-up bonus in January 2027, by the day you joined</a>' if live() else ""


# ---- the look-up: "I joined on ..." ------------------------------------------------------------------------------------------------------------------------

def data(rows):
    """What the look-up needs from the readings. s: each offer with the first and the last day it was read (the first one stands back to October 1), amount, purchases, days.
    end: the last day to join, once one after December 31 was named. gap: the last January day on which none was named yet."""
    spells = []
    for r in rows:
        if spells and terms(r) == terms(spells[-1][1]):
            spells[-1][1] = r
        else:
            spells.append([r, r])
    new, last = rows[-1], {r["day"]: r for r in rows}      # last: each day's last reading
    gap = [d for d, r in last.items() if d >= YEAR and r["end"] <= OLD_END]
    return {"s": [{"a": (FIRST_DAY if i == 0 else x["day"]).isoformat(), "z": z["day"].isoformat(), "n": z["now"], "p": z["spend"], "d": z["days"]} for i, (x, z) in enumerate(spells)],
            "end": new["end"].isoformat() if new["end"] > OLD_END else "", "gap": max(gap).isoformat() if gap else ""}


JS = r"""(function(){var b=document.getElementById('jo');if(!b)return;
var D=@DATA@,S=D.s,j=document.getElementById('jo-j'),o=document.getElementById('jo-o'),sent=0,W=864e5;
function mk(s){var a=s.split('-');return Date.UTC(+a[0],a[1]-1,+a[2]);}
function say(t){return '<strong>'+new Date(t).toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric',timeZone:'UTC'})+'</strong>';}
function now(){try{var p={};new Intl.DateTimeFormat('en-US',{timeZone:'America/Los_Angeles',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).forEach(function(x){p[x.type]=x.value;});
return p.year+'-'+p.month+'-'+p.day;}catch(e){var t=new Date();return t.getFullYear()+'-'+('0'+(t.getMonth()+1)).slice(-2)+'-'+('0'+t.getDate()).slice(-2);}}
function quarter(t){var d=new Date(t);return Date.UTC(d.getUTCFullYear(),Math.floor(d.getUTCMonth()/3)*3+4,15);}
function paid(t){var a=quarter(t+21*W),z=quarter(t+98*W);return 'by '+say(a)+(a===z?'':' if the store confirms it in 3 weeks, by '+say(z)+' if it takes 14');}
function offer(x){return '<strong>'+x.n+' after '+x.p+' of purchases</strong>';}
function go(u){if(!j.value){o.innerHTML='';return;}
var J=mk(j.value),T=mk(now()),E=D.end?mk(D.end):0,G=D.gap?mk(D.gap):0,Y=mk('2027-01-01'),old=J<mk(S[0].a),m=[],i=0,k,s,n,q,z,L,e,two=0;
for(k=0;k<S.length;k++)if(J>=mk(S[k].a))i=k;
s=S[i];n=S[i+1];q=S[i-1];z=mk(s.z);
if(q&&mk(q.z)===J)two=[q,s];else if(n&&J>z&&!(J<Y&&mk(n.a)>=Y))two=[s,n];
var by=offer(s)+' through a member\'s link'+(J<z?'':(J===z?', as read on ':', as last read on ')+say(z))+'.';L=J+((two?Math.min(two[0].d,two[1].d):s.d)-1)*W;
if(E&&J>E&&mk(S[S.length-1].z)<=E)m=['Your offer: not known here. The last day to join that Rakuten\'s page named, read '+say(mk(S[S.length-1].z))+', is '+say(E)+'. <a href="/rakuten-sign-up-bonus-today/">The bonus as last read</a>'];
else{m.push('Your offer: '+(old?'the one shown on the day you joined. This page starts with October 1, 2026; <a href="/rakuten-sign-up-bonus-history/">the earlier amounts</a>.':
two?'the amount on the page you joined from. Rakuten\'s page showed '+offer(two[0])+(two[0]===q?' and later that day ':' when read on '+say(z)+', ')+offer(two[1])+(two[0]===q?'.':' on '+say(mk(n.a))+'.'):
J<Y?by+' What Rakuten offers later does not change it.':E&&J<=E&&!(G&&J<=G)?by:
'the amount on the page you join from. Rakuten\'s page showed '+offer(s)+' when read on '+say(G&&J<=G?Math.min(G,z):z)+', with no new last day.'));
if(L>=T){m.push('Last day to buy: '+say(L)+'.');m.push('Paid: an order '+(J>T?'on the day you join':'today')+' '+paid(Math.max(J,T))+'.');
if(J<T&&paid(J)!==paid(T))m.push('Bought on the day you joined: '+paid(J)+'.');}
else{e=quarter(L+98*W);m.push('Last day to buy: it was '+say(L)+(old?', if your offer gave '+s.d+' days':'')+'.');
m.push('Paid: '+(e<T?'every usual payment day for orders made by then has passed. <a href="/rakuten-referral-bonus-not-showing-ineligible/">Why a bonus is missing, and what to do</a>':
'an order made by then is paid between '+say(quarter(J+21*W))+' and '+say(e)+', depending on when the store confirms it.'));}}
o.innerHTML=m.map(function(x){return '<span style="display:block;margin:8px 0 0">'+x+'</span>';}).join('');
if(u&&!sent){sent=1;try{if(window.gtag)gtag('event','joined_lookup',{page_path:location.pathname});}catch(x){}}}
j.value=now();b.hidden=false;j.addEventListener('change',function(){go(1);});go(0);})();"""


def box():
    """What stands in the box of the short answer below its first paragraph: a line for people who joined in December, one for people who wait for the money, and the look-up
    (hidden without JavaScript: the tables by day say the same)."""
    rows = readings()
    w = words(rows)
    out = "".join(f'<p style="margin:{gap}px 0 0;font-size:16px;line-height:1.45">{w[k]}</p>' for k, gap in (("keep", -6), ("pays", 6))) + ('<section id="jo" hidden style="border-top:1px solid var(--line);margin-top:14px;padding-top:12px;font-size:16px;line-height:1.45">'
           '<label for="jo-j" style="font-weight:600">The day I joined, or will join (Pacific time)</label> '
           '<input id="jo-j" type="date" min="2026-01-01" max="2027-12-31" style="font:inherit;color:var(--text);background:var(--bg);border:1px solid var(--muted);border-radius:8px;'
           'padding:6px 10px;color-scheme:light dark"><span id="jo-o" aria-live="polite" style="display:block"></span></section>')
    return out + "<script>" + JS.replace("@DATA@", json.dumps(data(rows), separators=(",", ":"))) + "</script>"


if __name__ == "__main__":
    if "--release" in sys.argv:
        try:
            for said in (missed(), release()):
                if said:
                    print("extras_joined.py:", said)
        except Exception as e:   # never stops a publish
            print("extras_joined.py did not run:", type(e).__name__, e)
        sys.exit(0)
    all_ = readings()
    d_, r_ = december(all_), all_[-1]
    print(f"December's offer, last read {long(d_['day'])}{hour(d_)}: {d_['now']} after {d_['spend']} within {d_['days']} days, join by {long(d_['end'])}")
    print(f"Newest reading, {long(r_['day'])}{hour(r_)}: {r_['now']} after {r_['spend']} within {r_['days']} days, join by {long(r_['end'])}")
    print(f"Second reader: {second_reader(LIVE if live() else WAITS) or 'nobody yet'}")
    print("The page is live." if live() else "Goes live now: " + ("yes, " if due()[0] else "no, ") + due()[1])
