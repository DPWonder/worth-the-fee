"""What the site says about Rakuten's referral offer once the December 2026 period is over (owner 2026-12-21, for January 1, 2027).

Nothing here acts before a reading of Rakuten's refer-a-friend page dated START or later is in research/program-offers.csv. From that
build on: (1) a page with a file of the same name in content-next/ is built from that file; (2) the sentences below, which name December 31
on other pages, take their January wording; (3) the text beside the join button follows the reading. All of it is filled from the reading,
so it is right whether the page shows the same amount with a new last day, another amount, or still the period that ended.
2026-12-23: a December reading counts as well once it says something else than DECEMBER, a later last day above all. Until then every join button, the
home page and 30 sentences would have gone on naming December 31 as the last day, up to a week after Rakuten had posted a later one.

  python next_terms.py    lists any sentence below that is no longer found exactly once on its page (check.py runs this too)
"""
import csv, re, sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
START = "2027-01-01"
DECEMBER = ("$50", "$50", "90", date(2026, 12, 31))   # the offer as Rakuten's page stated it all December: amount, purchases, days, last day to join
NOT_YET = ("rakuten-refer-a-friend-what-both-people-get", "fsa-deadline-last-day-to-order")   # their January words speak of December 31 as over: never before START
NEXT = ROOT / "content-next"
OFFERS = ROOT / "research" / "program-offers.csv"
PERIOD = ROOT / "research" / "rakuten-offer-period.csv"
OTHERS = ROOT / "research" / "rakuten-other-bonuses-read.txt"   # the last day the $10 and rakuten.com/50 were both read as the pages state them
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_STATE = {}


def long(d):
    return f"{d:%B} {d.day}, {d.year}"


def amount(t):
    return int(re.sub(r"\D", "", t) or 0)


def said(t):
    return datetime.strptime(re.search(rf"(?:{MONTHS}) \d{{1,2}}, \d{{4}}", t).group(0), "%B %d, %Y").date()


# the ways a page can word the purchases and the days (the first is Rakuten's in December 2026)
ASKED = (r"spend(?:s|ing)? (?:at least |a total of )?(\$\d+)", r"purchases? (?:that )?(?:of|totaling|total) (?:at least )?(\$\d+)", r"total(?:s|ing)? (?:at least )?(\$\d+)")
WITHIN = (r"within (?:the |your |their )?(?:first )?(\d+) days", r"in (?:the |your |their )?first (\d+) days", r"(\d+) days (?:of|from|after) (?:joining|signing)")


def first(patterns, words):
    return next((m for m in (re.search(p, words) for p in patterns) if m), None)


def counts(r, periods):
    """Is this a reading the site follows from here on: one from START on, or a December one that says something else than December's offer (2026-12-23)."""
    if r["date"] >= START:
        return True
    p = [q for q in periods if q["date"] <= r["date"]]
    spend, window = first(ASKED, r["condition_as_stated"]), first(WITHIN, r["condition_as_stated"])
    return bool(p and spend and window) and (r["bonus_as_stated"].strip(), spend.group(1), window.group(1), said(p[-1]["ends_as_stated"])) != DECEMBER


def state():
    """The newest reading of Rakuten's page in plain values, or {} while it still says what every December reading said."""
    if _STATE:
        return _STATE
    rows = [r for r in csv.DictReader(OFFERS.open()) if r["program"] == "Rakuten" and r["bonus_as_stated"].strip()]
    every = list(csv.DictReader(PERIOD.open()))
    if not rows or not counts(rows[-1], every):
        return {}
    r = rows[-1]
    spend, window = first(ASKED, r["condition_as_stated"]), first(WITHIN, r["condition_as_stated"])
    if not spend or not window:   # never filled in from December: a page of another shape is for the owner to read
        raise SystemExit("Rakuten's page no longer states the purchases or the days in the words this site reads; "
                         "read https://www.rakuten.com/referral by hand and write the January pages from it (january-2027/MIDNIGHT.md).")
    periods = [p for p in every if p["date"] <= r["date"]]
    read, end = date.fromisoformat(r["date"]), said(periods[-1]["ends_as_stated"])
    same = [r]   # the readings since START that say the same thing: the first of them dates the sentences on other pages, so they do not change daily
    for x in reversed(rows[:-1]):
        p = [q for q in periods if q["date"] <= x["date"]]
        if not counts(x, every) or not p or (x["bonus_as_stated"], x["condition_as_stated"], said(p[-1]["ends_as_stated"])) != (
                r["bonus_as_stated"], r["condition_as_stated"], end) or (said(p[-1]["ends_as_stated"]) >= date.fromisoformat(x["date"])) != (end >= read):
            break
        same.append(x)
    old = [x for x in rows if (x["bonus_as_stated"]) != r["bonus_as_stated"]]
    _STATE.update(now=r["bonus_as_stated"].strip(), spend=spend.group(1), window=f"{window.group(1)} days", days=int(window.group(1)), read=read,
                  day=long(read), since=long(date.fromisoformat(same[-1]["date"])), end=end, last=long(end), open=end >= read,
                  before=(old[-1]["bonus_as_stated"].strip(), long(date.fromisoformat(old[-1]["date"]))) if old else None)
    return _STATE


def join_by():
    """Rakuten's last day to join while it is ahead or today, as a visitor reads it ("December 31", or "March 31, 2027" in another year); "" once it is over (12-28)."""
    s, today = state(), date.today()
    end = s["end"] if s else DECEMBER[3]
    return "" if end < today else f"{end:%B} {end.day}" + (f", {end.year}" if end.year != today.year else "")


ROLL = ("amex-blue-cash-referral-link", "amex-gold-referral-link", "amex-platinum-referral-link", "befrugal-referral-link", "capital-one-shopping-referral-link",
        "chase-checking-referral-link", "chase-sapphire-preferred-referral-link", "chase-sapphire-reserve-referral-link", "fetch-referral-code",
        "rakuten-referral-link", "rakuten-sign-up-bonus")   # the pages whose address says december-2026 and that go on being read


def month_of(slug):
    """The month such a page speaks about: December 2026 until its own newest reading is from January or later."""
    slug = slug.strip("/")
    if (NEXT / f"{slug}.md").exists():
        s = state()
        return f"{s['read']:%B} {s['read'].year}" if s else "December 2026"
    f = ROOT / "content" / f"{slug}.md"
    m = re.search(r"^checked: (\d{4}-\d\d-\d\d)$", f.read_text(), re.M) if f.exists() else None
    d = date.fromisoformat(m.group(1)) if m else date(2026, 12, 31)
    return f"{d:%B} {d.year}" if d.isoformat() >= START else "December 2026"


FOLLOW = tuple(f"{r}-december-2026" for r in ROLL) + (
    "cash-back-sign-up-bonuses-compared", "capital-one-shopping-sign-up-bonus", "does-topcashback-have-a-sign-up-bonus", "does-fetch-have-a-sign-up-bonus",
    "rakuten-vs-topcashback")   # their titles name the month the terms were last read in; a title that names the month of a count is not here


def title_for(slug, title, checked):
    """The month in such a title follows the page's own reading day (checked:), so nobody has to retype it in January."""
    if slug not in FOLLOW or str(checked or "") < START:
        return title
    d = date.fromisoformat(str(checked))
    return title.replace("December 2026", f"{d:%B} {d.year}")


def asks():
    """(purchases asked for, days to make them), as last read; December's until January is read."""
    s = state()
    return (s["spend"], s["window"]) if s else ("$50", "90 days")


def period_words(checked):
    """The sentence on /rakuten-sign-up-bonus-today/ about the period for joining: December's words until January is read."""
    s = state()
    if not s:
        return "give 11:59 PM Pacific on December 31, 2026 as the end of the period for joining."
    return (f"give 11:59 PM Pacific on {s['last']} as the last moment to join." if s["open"] else
            f"named {s['last']} as the last day to join, which has passed; no new last day was posted when the page was read on {s['day']}.")


def file_for(path):
    """The January edition of a page once a January reading is in; until then, and for every other page, the page itself."""
    n = NEXT / path.name
    s = state() if n.exists() else {}
    return n if s and (s["read"].isoformat() >= START or path.stem not in NOT_YET) else path


def others_read():
    """The day the $10 welcome bonus and rakuten.com/50 were last read as the pages state them."""
    if OTHERS.exists():
        return long(date.fromisoformat(OTHERS.read_text().strip()))
    m = re.search(r"^checked: (\d{4}-\d\d-\d\d)$", (ROOT / "content" / "rakuten-sign-up-bonus-december-2026.md").read_text(), re.M)
    return long(date.fromisoformat(m.group(1)))


def tokens():
    """The {{rkbonus:...}} words only the January editions use. {} before START."""
    s = state()
    if not s:
        return {}
    now, spend, window, day, last = s["now"], s["spend"], s["window"], s["day"], s["last"]
    was = f" It was {s['before'][0]} when last read on {s['before'][1]}." if s["before"] and s["before"][1].endswith("2026") else ""
    up = s["open"]
    words = {
        "month": f"{s['read']:%B} {s['read'].year}", "others": others_read(), "buyby": long(s["read"] + timedelta(days=s["days"] - 1)),   # the day of joining is the first of the 90, as in both calculators
        "offer": f"{now} after {spend} of purchases" if up else f"{now} still shown, no new last day yet",
        "first": (f"As read on {day}, a Rakuten referral link gives a new member a {now} bonus after qualifying purchases totaling at least {spend} within "
                  f"{window} of joining, for people who join by 11:59 PM Pacific on {last}.{was}" if up else
                  f"As read on {day}, Rakuten's refer-a-friend page still shows a {now} bonus for a new member who joins through a member's link and makes "
                  f"qualifying purchases totaling at least {spend} within {window}; the last day to join that it names, {last}, has passed, and no new one was posted yet. "
                  f"The amount on the page a member's link opens, before you give any details, is the one that counts.{was}"),
        "status": (f"Rakuten's refer-a-friend page, read {day}, states {now} for a friend who joins and spends {spend} within {window} of joining, with "
                   f"{last} the last day to join.{was}" if up else
                   f"Rakuten's refer-a-friend page, read {day}, still states {now} for a friend who joins and spends {spend} within {window} of joining; the last "
                   f"day to join that its terms name, {last}, has passed, and no new one was posted yet.{was}"),
        "last": f"{last}, 11:59 PM Pacific" if up else f"Not posted yet; the last one named, {last}, has passed",
        "after": (f"What Rakuten will offer to people who join after {last} is not confirmed." if up else
                  "Which last day Rakuten sets next is not confirmed."
                  + (" After the period that ended September 30, 2026, the extension was reported on October 2, and the new period in Rakuten's terms began on October 1." if now == "$50" else "")),
        "ends": (f"The terms on Rakuten's refer-a-friend page, read {day}, give 11:59 PM Pacific on {last} as the last moment to join." if up else
                 f"The last day to join that Rakuten's terms name, {last}, has passed, and no new one was posted yet; its page still showed the {now} offer when read {day}."),
        # the opening of the page whose title then asks "Did it end?"
        "ended": (f"The terms on Rakuten's refer-a-friend page, read {day}, give 11:59 PM Pacific on {last} as the last moment to join." if up else
                  f"Not by what Rakuten's own page shows: read {day}, it still offered the {now}, although the last day to join that its terms name, {last}, has passed and no new one was posted yet. "
                  f"Before you join, look for {now} on the page the link opens."),
        # the same, for a page whose opening does not speak of the last day at all; nothing while the offer has one
        "passed": "" if up else f" The last day to join that Rakuten's terms name, {last}, has passed and no new one was posted yet; the page still showed the {now} on {day}.",
        "oldday": "" if up else f" On {day} it still named {last}: an old day there does not settle it, the amount on the page the link opens does.",
        "endtitle": f"When does the Rakuten {now} bonus offer end? {last}" if up else f"Did the Rakuten {now} bonus end? Its page still shows it, read {day}",
        "endshort": f"join by 11:59 PM Pacific on {last}." if up else f"{now} still shown; the last day it names, {last}, has passed.",
        "realshort": "Yes, and open." if up else "Yes, and still shown.",
        "two": "two different $50 offers" if now == "$50" else "two different new-member bonuses",
        "least": (f"**Which route asks least{' for the same $50' if now == '$50' else ''}:** the referral link. It needs {spend} of purchases against $75, allows {window} "
                  f"against 30, counts any number of orders against three of $25 or more, and needs no browser extension." if amount(spend) <= 75 and s["days"] >= 30 else
                  f"**Side by side:** the referral link pays {now} for {spend} of purchases within {window}, in any number of orders and with no browser extension; "
                  f"Rakuten's own page pays $50 for three purchases of $25 or more within 30 days, with the extension.")}
    if s["read"].isoformat() < START and last == long(DECEMBER[3]):   # another amount in December, but nothing said about January: the home page keeps "Rakuten has not said yet"
        return words
    return {**words, "newyear": words["status"]}   # the home page's question about January 1 (research/home-answers.csv)


# Where a page names the referral bonus without a day of its own ("how the $50 bonus works"), the amount follows the reading once Rakuten's page shows
# another one than December's $50 after $50. A sentence with its own day, a quote or another offer keeps its words: it says what was read then.
KEEPS = re.compile(rf"\b(?:{MONTHS})\b(?: \d|\w*,? 20\d\d)|\bin (?:{MONTHS})\b|TopCashback|BeFrugal|Capital One Shopping|SoFi|Rakuten\+|"
                   r"rakuten\.com/50|own \$50|extension \$50|\$30|unlimited \$50|\bread \"|since 2020|installs Rakuten's browser extension")
NAMED = re.compile(r"(?<![\w$])\$50(?= (?:(?:new-member|new member|referral|sign-up) )*(?:bonus|offer)\b)|(?<=[Tt]he )\$50(?= (?:is|itself|through a referral link|takes to arrive)\b)")
NEEDED = re.compile(r"((?:at least|totaling|spend|reach the|toward the|bonus's|under|the first|needs|counts|buy|buying|follows|order of) )\$50\b(?![.,]\d)(?! (?:is|gift|order|item))")
SENTENCE = re.compile(r"[^.?!|]+(?:\.(?=\S)[^.?!|]*)*[.?!|]?")
SUMS = (   # the worked sums, word for word; {now} {spend} are the amounts, {a} {b} {c} what they come to
 ("would have $5.00 in cash back plus the $50 bonus, $55.00 in all. At Target the same $50 would be $0.50 plus $50, or $50.50. A store at no cash back that day does not count toward the $50,",
  "would have $5.00 in cash back plus the {now} bonus, ${a}.00 in all. At Target the same $50 would be $0.50 plus {now}, or ${b}.50. A store at no cash back that day does not count toward the {spend},"),
 ("Rakuten's $50 equals the cash back on about $1,667 of orders at 3%", "Rakuten's {now} equals the cash back on about ${c} of orders at 3%"),
 ("asks for $50 and pays $50 on its own", "asks for {spend} and pays {now} on its own"))


def other_amount(text):
    """The undated mentions of the $50 bonus, in the amounts the page read shows now. Unchanged while that is still $50 after $50 (owner 2026-12-21)."""
    s = state()
    if not s or (s["now"], s["spend"]) == ("$50", "$50"):
        return text
    now, spend, n = s["now"], s["spend"], amount(s["now"])
    for old, new in SUMS:
        text = text.replace(old, new.format(now=now, spend=spend, a=5 + n, b=n, c=f"{round(n / 0.03):,}"))
    lines, head, own = text.split("\n"), 0, re.search(r"(?m)^slug: .*rakuten", text)
    for i, line in enumerate(lines):
        head += line.strip() == "---"
        if (head < 2 and not line.startswith(("title:", "description:"))) or re.match(r"\s*- \[[^\]]*\]\(https?:", line) or "would have $5.00 in cash back" in line:
            continue
        table, dated = line.startswith("|"), KEEPS.search(line)
        if table and dated or not (own or "akuten" in line):
            continue
        plain = not table and not dated   # a table, or a paragraph with a day in it, states what was asked for on that day

        def follow(m):
            x = m.group(0)
            if KEEPS.search(x):
                return x
            x = NAMED.sub(now, x)
            return NEEDED.sub(lambda k: k.group(1) + spend, x) if plain else x
        lines[i] = SENTENCE.sub(follow, line)
    return "\n".join(lines)


def named(text):
    """A short text outside the pages (a question on the home page) in the amount the page read shows now; one with a day of its own keeps its words."""
    s = state()
    return NAMED.sub(s["now"], text) if s and s["now"] != "$50" and not KEEPS.search(text) else text


def ours(text):
    """What this site earns when someone joins. The $50 is Rakuten's December amount; once a reading states another one, no amount is named."""
    s = state()
    if s and s["now"] != "$50":
        text = text.replace("also gets a $50 bonus from Rakuten", "also gets a bonus from Rakuten").replace("also gets a $50 Referral Bonus from Rakuten", "also gets a referral bonus from Rakuten")
    return other_amount(text)


def join_text(top, offer, we_get=""):
    """The two texts beside the join button (links.json), once January is read. The phrases build.py looks for stay as they are."""
    s = state()
    if not s:
        return {}
    welcome = f" Without a referral, Rakuten's store pages showed a $10 welcome bonus on {others_read()}."
    end = (f"; the last day to join on this offer is {s['last']}." if s["open"] else
           f"; the last day to join that its terms name, {s['last']}, has passed, and no new one was posted yet.")
    return {"we_get": ours(we_get),
            "top": f"New to Rakuten? When checked on {s['day']}, Rakuten's refer-a-friend page offered {s['now']} to a new member who joins through a member's link "
                   f"and spends {s['spend']} on qualifying purchases within {s['window']}{end}{welcome}",
            "offer": f"When checked on {s['day']}, Rakuten's refer-a-friend page offered a {s['now']} bonus after you join through a member's link and spend {s['spend']} "
                     f"on qualifying purchases within {s['window']}."
                     + (f" Rakuten's terms give {s['last']} as the last day to join on this offer." if s["open"] else
                        f" The last day to join in Rakuten's terms, {s['last']}, has passed, and no new one was posted yet; the page the link opens shows the amount that applies.")}


STANDARD = re.compile(rf"(?P<w>[Ww]hen|[Aa]s) checked on (?:{MONTHS}) \d+, 2026, Rakuten's referral offer was a \$50 bonus after "
                      r"(?P<who>you join and spend|joining and spending|a new member joins and spends) \$50 on qualifying purchases within 90 days"
                      rf"(?:[;,]) (?:and )?(?:Rakuten's|its) terms give December 31, 2026 as the last day to join on (?P<t>this|that) offer")

# page, the words on it now, the words when the page read gives a last day still ahead, the words when it does not
P = [
 ("are-cash-back-sites-worth-it", "| Rakuten | $50 | $50 of qualifying purchases within 90 days of joining; join by December 31, 2026 |",
  "| Rakuten | {now} | {spend} of qualifying purchases within {window} of joining; join by {last} |",
  "| Rakuten | {now} | {spend} of qualifying purchases within {window} of joining; no last day posted when read {day} |"),
 ("are-cash-back-sites-worth-it", "Rakuten's refer-a-friend page was read again on December 6, 2026 and still showed $50 for the new member, offer period to December 31, 2026.",
  "Rakuten's refer-a-friend page was read again on {day} and showed {now} for the new member, for people who join by {last}.",
  "Rakuten's refer-a-friend page was read again on {day} and still showed {now} for the new member, with no new last day posted."),
 ("befrugal-vs-rakuten", "| Last day to join on this offer | December 31, 2026 | None stated |",
  "| Last day to join on this offer | {last} | None stated |", "| Last day to join on this offer | Not posted when read {day} | None stated |"),
 ("can-two-people-in-one-household-have-rakuten-accounts", "The offer on Rakuten's referral page, read again on December 6, 2026, still asks for qualifying purchases totaling at least $50 within 90 days, for sign-ups to December 31, 2026.",
  "The offer on Rakuten's referral page, read again on {day}, asks for qualifying purchases totaling at least {spend} within {window}, for sign-ups by {last}.",
  "The offer on Rakuten's referral page, read again on {day}, still asks for qualifying purchases totaling at least {spend} within {window}; no new last day to join was posted."),
 ("cash-back-sign-up-bonuses-compared", "| Rakuten | $50 | Join through a member's link and spend $50 on qualifying purchases | 90 days from joining; December 31, 2026 is the last day to join on this offer |",
  "| Rakuten | {now} | Join through a member's link and spend {spend} on qualifying purchases | {window} from joining; {last} is the last day to join on this offer |",
  "| Rakuten | {now} | Join through a member's link and spend {spend} on qualifying purchases | {window} from joining; the last day to join it names, {last}, has passed, and no new one was posted when read {day} |"),
 ("does-topcashback-have-a-sign-up-bonus", "| Rakuten, member's link | $50 | Spend $50 on qualifying purchases | 90 days; December 31, 2026 is the last day to join on this offer |",
  "| Rakuten, member's link | {now} | Spend {spend} on qualifying purchases | {window}; {last} is the last day to join on this offer |",
  "| Rakuten, member's link | {now} | Spend {spend} on qualifying purchases | {window}; no last day posted when read {day} |"),
 ("how-to-sign-up-for-rakuten", "its referral page $50 after $50 of purchases, for people who join by December 31, 2026. Its home page",
  "its referral page $50 after $50 of purchases (read again {day}: {now} after {spend}, join by {last}). Its home page",
  "its referral page $50 after $50 of purchases (read again {day}: still {now} after {spend}, no new last day posted). Its home page"),
 ("is-rakuten-free", "on December 21, its terms gave December 31, 2026 as the last day to join on that offer.",
  "on {day} it read {now} after {spend} of purchases, with {last} the last day to join.",
  "on {day} it still read {now} after {spend} of purchases, with no new last day posted."),
 ("is-rakuten-free", "The referral page showed $50 after $50 of purchases, for members who join by 11:59 PM Pacific on December 31, 2026.",
  "The referral page, read {day}, showed {now} after {spend} of purchases, for members who join by 11:59 PM Pacific on {last}.",
  "The referral page, read {day}, still showed {now} after {spend} of purchases, with no new last day posted."),
 ("is-rakuten-free", "A member who joins on December 12, 2026 has to March 12, 2027 to reach the total; one who joins on December 31 has to March 31, 2027 (March 30 to be safe).",
  "A member who joins on {day} has to {until} to reach the total; one who joins on {last} has to {lastuntil}.",
  "A member who joins on {day} has to {until} to reach the total."),
 ("is-there-a-100-rakuten-sign-up-bonus", "The referral offer, read again on December 21, 2026, runs for sign-ups to 11:59 PM PT on December 31, 2026;",
  "The referral offer, read again on {day}, runs for sign-ups to 11:59 PM PT on {last};",
  "Rakuten's referral page, read again on {day}, still shows {now}, with no new last day posted;"),
 ("rakuten-50-bonus-how-it-works", "The referral offer shown runs from October 1 to December 31, 2026, and may be changed.",
  "The referral offer, read {day}, runs to {last} and may be changed.",
  "The referral offer, read {day}, is still {now}, with no new last day posted, and may be changed."),
 ("rakuten-50-bonus-how-it-works", "At least $50 in purchases that earn cash back, within 90 days of joining, under the offer read on December 21, 2026, for people who join by December 31, 2026.",
  "At least {spend} in purchases that earn cash back, within {window} of joining, under the offer read on {day}, for people who join by {last}.",
  "At least {spend} in purchases that earn cash back, within {window} of joining, under the offer read on {day}, which names no new last day to join."),
 ("rakuten-50-bonus-how-it-works", "A member who joins on December 23, 2026 has until about March 23, 2027 to reach the $50; one who joins on the offer's last day, December 31, 2026, has until about March 31, 2027 (March 30 if the day you join counts as the first of the 90, which is not confirmed).",
  "A member who joins on {day} has until about {until} to reach the {spend}; one who joins on the offer's last day, {last}, has until about {lastuntil}.",
  "A member who joins on {day} has until about {until} to reach the {spend}."),
 ("rakuten-50-extension-bonus-3-purchases", "| Last day to join | Not stated | December 31, 2026, per the referral terms |",
  "| Last day to join | Not stated | {last}, per the referral terms |", "| Last day to join | Not stated | Not posted when read {day} |"),
 ("rakuten-50-extension-bonus-3-purchases", "Rakuten's referral $50 (join through a member's link, $50 of purchases within 90 days) was read again on December 14, 2026 and is open until December 31:",
  "Rakuten's referral {now} (join through a member's link, {spend} of purchases within {window}) was read again on {day} and is open until {last}:",
  "Rakuten's referral {now} (join through a member's link, {spend} of purchases within {window}) was still shown on {day}, with no new last day posted:"),
 ("rakuten-promo-code-today", "The referral offer shown runs from 12:00 AM PT October 1 to 11:59 PM PT December 31, 2026.",
  "The referral offer, read {day}, runs to 11:59 PM PT {last}.", "The referral offer was still shown on {day}, with no new last day posted."),
 ("rakuten-refer-a-friend-what-both-people-get", "title: \"Rakuten referral bonus, {{rkbonus:month}}: {{rkbonus:now}} each, $70 for some\"",
  "title: \"Rakuten referral bonus, {{rkbonus:month}}: {{rkbonus:now}} each\"",
  "title: \"Rakuten referral bonus, {{rkbonus:month}}: {{rkbonus:now}} each\""),
 ("rakuten-refer-a-friend-what-both-people-get", "gives {{rkbonus:now}} to each side. $70 is a targeted offer for some members who refer.",
  "gives {{rkbonus:now}} to each side. A targeted $70 for some members was reported only until December 31.",
  "gives {{rkbonus:now}} to each side. A targeted $70 for some members was reported only until December 31."),
 ("rakuten-refer-a-friend-what-both-people-get", "The $70 is a targeted offer for some members who refer, reported through December 31, 2026; the friend still gets $50.",
  "A targeted $70 for some members who refer was reported through December 31, 2026; the friend got $50 in that offer too.",
  "A targeted $70 for some members who refer was reported through December 31, 2026; the friend got $50 in that offer too."),
 ("rakuten-refer-a-friend-what-both-people-get", "For some members who refer, yes. For the person who joins, no. Two dated reports name it:",
  "Not now, by the two reports that name it: it was for some members who refer and ended December 31, 2026. The person who joined got $50.",
  "Not now, by the two reports that name it: it was for some members who refer and ended December 31, 2026. The person who joined got $50."),
 ("rakuten-refer-a-friend-what-both-people-get", "For some members who refer, yes. Upgraded Points (updated November 30, 2026) reports",
  "For some members who refer there was one. Upgraded Points (updated November 30, 2026) reported",
  "For some members who refer there was one. Upgraded Points (updated November 30, 2026) reported"),
 ("rakuten-referral-bonus-not-showing-ineligible", "| Offer dates | Sign-ups from October 1 to December 31, 2026 |",
  "| Offer dates | Sign-ups up to {last}, as read on {day} (the offer before it: October 1 to December 31, 2026) |",
  "| Offer dates | Sign-ups from October 1 to December 31, 2026; still shown on {day}, with no new last day posted |"),
 ("rakuten-referral-link-vs-signing-up-directly", "offered a new member $50 after $50 of qualifying purchases within 90 days, shown through December 31.",
  "offered a new member $50 after $50 of qualifying purchases within 90 days; read again {day}, it gives {now} after {spend}, join by {last}.",
  "offered a new member $50 after $50 of qualifying purchases within 90 days; read again {day}, it still gives {now} after {spend}, with no new last day posted."),
 ("rakuten-referral-link-vs-signing-up-directly", "$50 for a new member who joins through a member's link and spends $50 on qualifying purchases within 90 days, shown through December 31.",
  "$50 for a new member who joins through a member's link and spends $50 on qualifying purchases within 90 days; read again {day}: {now} after {spend}, join by {last}.",
  "$50 for a new member who joins through a member's link and spends $50 on qualifying purchases within 90 days; read again {day}: still {now} after {spend}, no new last day posted."),
 ("rakuten-sign-up-bonus-as-amex-points", "Referral page, December 12: a friend joins and spends $50 within 90 days; sign-ups October 1 to December 31, 2026 |",
  "Referral page, {day}: a friend joins and spends {spend} within {window}; sign-ups to {last} |",
  "Referral page, {day}: a friend joins and spends {spend} within {window}; no new last day posted |"),
 ("rakuten-sign-up-bonus-without-the-extension", "- The referral terms give December 31, 2026 as the last day to join on this offer.",
  "- The referral terms, read {day}, give {last} as the last day to join on this offer.",
  "- The referral page, read {day}, still shows {now}; no new last day to join was posted."),
 ("rakuten-vs-capital-one-shopping", "| Last day to join on this offer | December 31, 2026 | Not stated |",
  "| Last day to join on this offer | {last} | Not stated |", "| Last day to join on this offer | Not posted when read {day} | Not stated |"),
 ("rakuten-vs-capital-one-shopping", "$50 after you join and spend $50 on qualifying purchases within 90 days; December 31, 2026 is the last day to join on this offer |",
  "{now} after you join and spend {spend} on qualifying purchases within {window}; {last} is the last day to join on this offer |",
  "{now} after you join and spend {spend} on qualifying purchases within {window}; no last day posted when read {day} |"),
 ("rakuten-vs-topcashback", "| Offer end date on the page | December 31, 2026 | December 31, 2027 (read December 21, 2026; it said 2026 on December 1) |",
  "| Offer end date on the page | {last} | December 31, 2027 (read December 21, 2026) |", "| Offer end date on the page | Not posted when read {day} | December 31, 2027 (read December 21, 2026) |"),
 ("rakuten-welcome-bonus-vs-referral-bonus", "($50 after $50 of purchases within 90 days, for sign-ups by December 31, re-read on Rakuten's referral page December 9, 2026)",
  "({now} after {spend} of purchases within {window}, for sign-ups by {last}, read on Rakuten's referral page {day})",
  "({now} after {spend} of purchases within {window}, still shown on Rakuten's referral page {day}, with no new last day posted)"),
 ("rakuten-welcome-bonus-vs-referral-bonus", "| $50 | $50 of qualifying purchases within 90 days (join by December 31, 2026) |",
  "| {now} | {spend} of qualifying purchases within {window} (join by {last}) |", "| {now} | {spend} of qualifying purchases within {window} (no last day posted when read {day}) |"),
 ("rakuten-welcome-bonus-vs-referral-bonus", "The current one runs from October 1 to December 31, 2026 and asks for qualifying purchases of at least $50 within 90 days.",
  "The current one, read {day}, runs to {last} and asks for qualifying purchases of at least {spend} within {window}.",
  "The one shown on {day} asks for qualifying purchases of at least {spend} within {window}; no new last day was posted."),
 ("rakuten-welcome-bonus-vs-referral-bonus", "($50 after $50 of purchases in 90 days, join by December 31, re-read December 9, 2026)",
  "({now} after {spend} of purchases in {window}, join by {last}, read {day})", "({now} after {spend} of purchases in {window}, still shown {day}, no new last day posted)"),
 ("which-cash-back-site-pays-the-most-at-best-buy", "Rakuten's refer-a-friend page offered $50 after you join through a member's link and spend $50 on qualifying purchases within 90 days, for sign-ups to December 31, 2026.",
  "Rakuten's refer-a-friend page offered $50 after you join through a member's link and spend $50 on qualifying purchases within 90 days; read again {day}: {now} after {spend}, join by {last}.",
  "Rakuten's refer-a-friend page offered $50 after you join through a member's link and spend $50 on qualifying purchases within 90 days; read again {day}: still {now} after {spend}, no new last day posted."),
 ("which-cash-back-site-pays-the-most-at-best-buy", "Rakuten's refer-a-friend page offered a $50 bonus after you join and spend $50 on qualifying purchases within 90 days, with December 31, 2026 the last day to join on this offer;",
  "Rakuten's refer-a-friend page offered a $50 bonus after you join and spend $50 on qualifying purchases within 90 days (read again {day}: {now} after {spend}, {last} the last day to join);",
  "Rakuten's refer-a-friend page offered a $50 bonus after you join and spend $50 on qualifying purchases within 90 days (read again {day}: still {now} after {spend}, no new last day posted);"),
 ("which-cash-back-site-pays-the-most-at-macys", "Rakuten's referral offer was $50 after you join and spend $50 on qualifying purchases within 90 days, for sign-ups to December 31, 2026.",
  "Rakuten's referral offer was $50 after you join and spend $50 on qualifying purchases within 90 days; read again {day}: {now} after {spend}, join by {last}.",
  "Rakuten's referral offer was $50 after you join and spend $50 on qualifying purchases within 90 days; read again {day}: still {now} after {spend}, no new last day posted."),
]


MONTH_LINK = re.compile(r"(\[[^\]\n]*?)December 2026([^\]\n]*\]\(/(" + "|".join(ROLL) + r")-december-2026/)")


THREE = re.compile(rf"What Rakuten's three sign-up offers showed on ((?:{MONTHS}) \d+, 20\d\d) \(([^()]*)\) is on \[")


def reword(slug, text):
    """The text of a page outside content-next/, with its December 31 sentences in their January wording. Unchanged before START."""
    text = MONTH_LINK.sub(lambda m: m.group(1) + month_of(m.group(3) + "-december-2026") + m.group(2), text)
    if slug.endswith("-december-2026") and slug[:-14] in ROLL and month_of(slug) != "December 2026":
        text = re.sub(r"(?m)^(title: .*|\*\*.*\?\*\*)$", lambda m: m.group(0).replace("December 2026", month_of(slug)), text)
    s = state()
    if not s:
        return text
    v = {**s, "day": s["since"]}   # the first day this was read, so a page changes when the offer does and not every morning
    if s["day"] in text and s["read"].isoformat() >= START:
        v["day"] = s["day"]   # a page whose own sentences carry this morning's date (redate_bonus.py) names one day, not two (owner 2027-01-02)
    v.update(until=long(said(v["day"]) + timedelta(days=s["days"] - 1)), lastuntil=long(s["end"] + timedelta(days=s["days"] - 1)))   # the last day to make the purchases, the day of joining counted as the first
    fill = lambda t: re.sub(r"\{(now|spend|window|last|day|until|lastuntil)\}", lambda m: str(v[m.group(1)]), t)
    for page, old, ahead, none in P if s["read"].isoformat() >= START or slug not in NOT_YET else []:
        if page == slug and len(finder(old).findall(text)) == 1:
            text = finder(old).sub(lambda m: fill(ahead if s["open"] else none), text)

    def std(m):
        return (f"{m['w']} checked on {v['day']}, Rakuten's referral offer was a {v['now']} bonus after {m['who']} {v['spend']} on qualifying purchases within "
                f"{v['window']}" + (f", with {v['last']} the last day to join on {m['t']} offer" if s["open"] else ", with no new last day to join posted yet"))
    # a page read in the morning of the very day the new last day was found: one day, said once (12-28)
    if v["day"] == s["since"]:
        text = re.sub(rf"({re.escape(v['day'])}\b[^\n]*?read again )(?:on )?{re.escape(v['day'])}", r"\1later that day", text)
    text = AGAIN.sub(lambda m: f"{m[1]}{m[2]}, for people who join by {m[4]}{'' if m[3] == '(' else '.'}" if when(m[1]) >= when(v["day"]) else m[0], text)
    text = THREE.sub(r"What Rakuten's three sign-up offers showed on \1 (\2) and show now is on [", text)
    return STANDARD.sub(std, text)


# "On <day> ... $50 after $50 of purchases (read again <a day not later>: $50 after $50, join by <last day>)": the second half says nothing new, only the last day is kept
AGAIN = re.compile(rf"((?:{MONTHS}) \d{{1,2}}, 20\d\d)((?:(?!(?:{MONTHS}) \d{{1,2}}, 20\d\d)[^\n])*?)(?: (\()|; )read again (?:{MONTHS}) \d{{1,2}}, 20\d\d(?::|, it gives) "
                   rf"\$50 after \$50, join by ((?:{MONTHS}) \d{{1,2}}, 20\d\d)[).]")


def when(day):
    return datetime.strptime(day, "%B %d, %Y").date()


def finder(old):
    """The sentence as a pattern: a reading day before December 31 may have been moved forward by hand, everything else is literal."""
    return re.compile(re.sub(r"December\\ (?!31\b)\d{1,2}(,\\ 2026|(?=:))", lambda m: rf"(?:{MONTHS})\ \d{{1,2}}" + (r",\ 20\d\d" if m.group(1) else ""), re.escape(old)))


def lost():
    """Sentences above that are not found exactly once on their page any more: they would stay in December's words."""
    page = lambda p: (ROOT / "content" / f"{p}.md").read_text() if (ROOT / "content" / f"{p}.md").exists() else ""
    return [f"{p}: {o[:90]}" for p, o, *_ in P if len(finder(o).findall(page(p))) != 1]


if __name__ == "__main__":
    gone = lost()
    print("\n".join(gone) if gone else f"All {len(P)} January sentences are in place.")
    sys.exit(1 if gone else 0)
