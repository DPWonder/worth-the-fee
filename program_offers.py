"""Reads, once a day, the public page where each program this site links states its sign-up or referral bonus, and
writes one line per program to research/program-offers.csv: the bonus in the page's own words ("$10", "2,000 points",
"as high as 175,000"), the condition in the page's own words, and the sentence the figure was taken from.

One plain request per page: no sign-in, no form, no referral link, no second try. If a page cannot be read, or reads
without the sentence looked for, no line is written for that program that day. A field that is not found is left
empty. Nothing is guessed, converted or carried over from another day."""
import csv, html, re, sys, urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "research" / "program-offers.csv"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
FIELDS = ["date", "program", "source_url", "bonus_as_stated", "condition_as_stated", "note"]

AMEX = "https://www.americanexpress.com/us/credit-cards/card/platinum/"
COS = "https://capitaloneshopping.com/help"
BEFRUGAL = "https://www.befrugal.com/refer-a-friend/"
TOPCASHBACK = "https://www.topcashback.com/getting-started/"
FETCH = "https://fetch.com/referral"          # fetch.com/the-ultimate-fetch-referral-guide redirects here
RAKUTEN = "https://www.rakuten.com/referral"  # Rakuten's own public refer-a-friend page, not a member's link


def text(url):
    """The page's visible words on one line, list items closed with "; ". "" when the page cannot be read."""
    if "rakuten.com" in url and (ROOT / "research" / "rakuten-reader-stopped.txt").exists():
        return ""  # owner 2026-12-18: Rakuten refused the store reader; nothing reads rakuten.com until the owner clears it
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            t = r.read(8_000_000).decode("utf-8", "ignore")
    except Exception:
        return ""
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    t = re.sub(r"</li\s*>", "; ", t, flags=re.I)
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    return re.sub(r"\s+;", ";", t).replace(" ", " ")


def _c(s):
    return re.sub(r"\s+", " ", s).strip(" ;")


def amex(t):
    """The welcome offer headline in the page's visible words, with the spend and months only if the same sentence
    gives them. The page fills its offer in with a script, so a plain reading often has no such sentence."""
    m = re.search(r"\b((?:as high as|up to) \d{2,3},000) Membership Rewards\s?® points"
                  r"(?: after you spend (\$[\d,]+) (?:in|on) (?:eligible )?purchases[^.]{0,80}?"
                  r"(?:in|within) (?:your|the) first (\d+ months))?", t, re.I)
    if not m:
        m = re.search(r"\b[Ee]arn (\d{2,3},000) Membership Rewards\s?® points"
                      r" after you spend (\$[\d,]+) (?:in|on) (?:eligible )?purchases[^.]{0,80}?"
                      r"(?:in|within) (?:your|the) first (\d+ months)", t)
    if not m:
        return None
    cond = f"after you spend {m.group(2)} in the first {m.group(3)}" if m.group(2) else ""
    return m.group(1), cond, _c(m.group(0))


def cos(t):
    """Capital One Shopping's help center: the referral steps as listed. The amount is taken only from a sentence in
    the same answer that gives dollars for a referral; the help center usually gives none, and it then stays empty."""
    m = re.search(r"In order for you both to receive a referral bonus, your referred customer must complete the "
                  r"following steps:\s*(.{40,700}?)\s*Bonuses will be automatically applied", t)
    if not m:
        return None
    steps = _c(m.group(1))
    near = t[max(0, m.start() - 900):m.end() + 300]
    a = re.search(r"(\$\d{1,3})(?: in (?:Shopping )?[Rr]ewards)? (?:referral bonus|for (?:each|every) (?:friend|referral))", near)
    return (a.group(1) if a else ""), steps, ("" if a else "The help center lists the steps and gives no amount.")


def befrugal(t):
    m = re.search(r"They get a (\$\d+) sign-up bonus (once they earn \$\d+ in Cash Back)", t)
    return (m.group(1), m.group(2), _c(m.group(0))) if m else None


def topcashback(t):
    m = re.search(r"(\$\d+) (?:sign[- ]up|new member|welcome) bonus", t, re.I)
    return (m.group(1), "", _c(m.group(0))) if m else None


def fetch(t):
    """Points for a referral, with the page's own "Typically" kept in front when the sentence opens with it."""
    m = re.search(r"(Typically, )?you and your friends will get ([\d,]+ points) for a referral", t, re.I)
    if not m:
        return None
    c = re.search(r"[Ww]hen other people (use your link or enter your unique code before they snap their first receipt)", t)
    return ("typically " if m.group(1) else "") + m.group(2), (c.group(1) if c else ""), _c(m.group(0))


def rakuten(t):
    """Rakuten's public refer-a-friend page: the bonus in its headline and the steps under it."""
    m = re.search(r"Give and get unlimited (\$\d+) bonuses", t)
    if not m:
        return None
    c = re.search(r"They join and spend \$\d+\. Qualifying purchases must be made within \d+ days of joining and total \$\d+\.", t)
    return m.group(1), (c.group(0) if c else ""), _c(m.group(0))


# Capital One Shopping is left out since 2026-12-21: this site's rule is that no script asks capitaloneshopping.com (its terms, 4.5, reserve the
# right to block automated services, and our member account sits there). Its help center and invite page are read by hand; its last row stays.
# American Express, TopCashback and Fetch are left out since 2026-12-23: Amex's terms of service bar programs from its public pages, TopCashback's name automatic scripts as
# a reason to close an account, Fetch's bar robots that gather data. Their last rows and days stay.
PROGRAMS = [("BeFrugal", BEFRUGAL, befrugal),
            ("Rakuten", RAKUTEN, rakuten)]


PERIOD = ROOT / "research" / "rakuten-offer-period.csv"   # date,ends_as_stated: the end of the offer period on Rakuten's page


def last_day(t):
    """"11:59 PM PT March 31, 2027": the end of the offer period on Rakuten's page, always in this form, or "" when the page does not name it in words this site knows.
    2026-12-23: small changes of the wording count as well (ending at ..., PST, p.m., "on March 31", "Mar 31", the day before the hour), because on January 1 a last day
    that is missed reads as "none posted"."""
    hour, day = r"(?P<h>\d{1,2}:\d\d) ?(?P<ap>[AaPp])\.?[Mm]\.?,? ?P[SD]?T", r"(?P<m>[A-Z][a-z]{2})(?P<rest>[a-z]*)\.? (?P<d>\d{1,2}), (?P<y>\d{4})"
    m = re.search(rf"\bending (?:at )?{hour},? (?:on )?{day}", t) or re.search(rf"\bending (?:on )?{day},? (?:at )?{hour}", t)
    month = m and next((n for n in MONTHS if n[:3] == m["m"] and (n[3:].startswith(m["rest"]) or n + m["rest"] == "Septembert")), "")
    try:
        end = datetime.strptime(f"{month} {m['d']} {m['y']}", "%B %d %Y") if month else None
    except ValueError:      # February 31
        end = None
    return f"{m['h']} {m['ap'].upper()}M PT {month} {end.day}, {end.year}" if end else ""


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def keep_period(t, today):
    """Owner 2026-12-21: the day Rakuten's refer-a-friend page was read and the end of the offer period it stated, so the
    page about the last day to join can be re-dated each morning from a reading already made (redate_bonus.py), with no
    extra request. Never stops a reading."""
    try:
        end = last_day(t)
        if end:
            old = list(csv.reader(PERIOD.open())) if PERIOD.exists() else [["date", "ends_as_stated"]]
            old = [r for r in old if r and r[0] != today]
            with PERIOD.open("w", newline="") as f:
                csv.writer(f).writerows(old + [[today, end]])
    except Exception:
        pass
    keep_hour(t, today)


HOURS = ROOT / "research" / "rakuten-page-read-at.csv"   # read_at,bonus_as_stated,condition_as_stated,ends_as_stated


def keep_hour(t, today):
    """2026-12-23, for the page on January 2027 (extras_joined.py): program-offers.csv keeps one line a day, and a later reading takes the place of an earlier one. Around
    New Year the hour matters, because the offer turns at midnight. So the first reading of Rakuten's page each day, and every one that says something new, keep their
    hour here, whoever makes them (this script, or gap_look.py through keep_period). Never stops a reading."""
    try:
        got = rakuten(t)
        if not got:
            return
        old = list(csv.reader(HOURS.open())) if HOURS.exists() else [["read_at", "bonus_as_stated", "condition_as_stated", "ends_as_stated"]]
        new = [datetime.now().isoformat(timespec="minutes"), got[0], got[1], last_day(t)]
        if old[-1][0][:10] == today and old[-1][1:] == new[1:]:
            return
        with HOURS.open("w", newline="") as f:
            csv.writer(f).writerows(old + [new])
    except Exception:
        pass


def read():
    rows, today = [], date.today().isoformat()
    for name, url, find in PROGRAMS:
        t = text(url)
        if name == "Rakuten" and t:
            keep_period(t, today)
        got = find(t) if t else None
        if got:
            rows.append([today, name, url, *got])
    return rows


READ_AT = ROOT / "research" / "program-offers-read-at.txt"   # the moment of the newest reading


def fresh():
    """--daily: today's rows are there and were read at 5 AM or later. A reading made just after midnight (January 1, when Rakuten's offer
    period turns) is made once more by the first publish of the morning, because the page may have changed since (owner 2026-12-21)."""
    today = date.today().isoformat()
    if not OUT.exists() or not any(l.startswith(today + ",") for l in OUT.open()):
        return False
    at = READ_AT.read_text().strip() if READ_AT.exists() else ""
    now = datetime.now()
    return not (at.startswith(today) and at[11:13] < "05" and now.hour >= 5)


if __name__ == "__main__":
    if "--daily" in sys.argv and fresh():
        sys.exit(0)
    rows = read()
    if "--test" in sys.argv:
        for r in rows:
            print(r)
        sys.exit(0)
    if not rows:
        sys.exit("Program offers not read today.")
    old = list(csv.reader(OUT.open())) if OUT.exists() else [FIELDS]
    today, again = date.today().isoformat(), {r[1] for r in rows}      # 2026-12-23: a program that does not answer this time keeps the line it has of today
    old = [r for r in old if r and not (r[0] == today and r[1] in again)]      # (January 1 is read up to eight times, from two places)
    with OUT.open("w", newline="") as f:
        csv.writer(f).writerows(old + rows)
    READ_AT.write_text(datetime.now().isoformat(timespec="minutes") + "\n")
    print(f"{len(rows)} program offers read: " + ", ".join(r[1] for r in rows))
