"""Each morning, moves the reading date on the Rakuten bonus pages to today, and only when today's readings still say
exactly what the page says (owner, 2026-12-19: in the weeks ChatGPT sent people to these pages they carried a reading
one or two days old; when the date went stale the visits stopped).

What is read: the refer-a-friend offer comes from today's row in research/program-offers.csv (program_offers.py reads
rakuten.com/referral once a day). The page that also states Rakuten's own $50 offer and the $10 welcome bonus needs two
more plain requests, one each: rakuten.com/50 and one Rakuten store page as a non-member sees it. No sign-in, no
referral link, no second try. If a reading is missing, different or refused, nothing changes and the page keeps the
date of its last reading. Nothing is read while research/rakuten-reader-stopped.txt exists.

What changes: the date in the description, the date in the dated sentence, and `checked:`. No other word, no title,
no button, no link. A page is changed only when every one of its dated places is found exactly once.

  python redate_bonus.py          -> re-dates what today's readings support; prints one line per page
  python redate_bonus.py --test   -> prints what it would do and writes nothing
"""
import csv, re, sys, urllib.request
from datetime import date
from pathlib import Path

import next_terms
import program_offers as po
import rates

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
STOP = ROOT / "research" / "rakuten-reader-stopped.txt"
OFFERS = ROOT / "research" / "program-offers.csv"
TRIED = ROOT / "research" / "bonus-redate-tried.txt"  # the day rakuten.com was last asked by this script
DATE =r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}"

REFER_BONUS = "$50"
REFER_CONDITION = "They join and spend $50. Qualifying purchases must be made within 90 days of joining and total $50."
OWN_50 = "Make 3 purchases of $25 or more within your first 30 days to qualify for a $50 bonus"
WELCOME_10 = re.compile(r"\$10 Welcome Bonus|a \$10 bonus today", re.I)
STORE_PAGE = "https://www.rakuten.com/bestbuy.com"

# slug, last day the page's offer period lets it be re-dated, the readings it states, and its dated places
# (each: text before the date, text after the date; found exactly once or the page is left alone).
PAGES = [
    ("rakuten-referral-link-december-2026", date(2026, 12, 31), ("refer",), [
        ("description: Yes. Re-read ", ": a Rakuten referral link gives a new member a $50 bonus after $50 of purchases in 90 days."),
        ("and the offer was read again on ", ": Rakuten's refer-a-friend page still stated a $50 bonus for a friend who joins and spends $50"),
        ("\nAs read on ", ", a Rakuten referral link gives a new member a $50 bonus after qualifying purchases totaling at least $50 within 90 days of joining."),
    ]),
    ("rakuten-sign-up-bonus-december-2026", date(2026, 12, 31), ("refer", "own50", "welcome10"), [
        ("description: Read ", ": $50 via a member's referral link after $50 spent in 90 days"),
        ("\nOn ", ", Rakuten's sign-up bonus was $50 for a new member who joined through a member's referral link"),
    ]),
    # owner 2026-12-21: the page about the last day to join carried its December 6 reading for 15 days, in the weeks the
    # question matters most. Its date moves only when today's reading still gives the $50 offer and December 31 as the end.
    ("is-the-rakuten-50-bonus-real", date(2026, 12, 31), ("refer", "period"), [
        ("description: Yes, and open: re-read ", ", Rakuten pays a new member $50 after $50 of purchases in 90 days, for referral sign-ups by December 31."),
        ("**Is it open today? Yes, read ", ".** Rakuten's refer-a-friend page still states $50 for a new member who signs up through a member's referral link"),
        ("it is not paid for joining alone. As read on ", ", a new member who joins through a member's referral link gets $50 after qualifying purchases totaling at least $50 within 90 days,"),
        ("Yes, and still open: Rakuten's referral terms, re-read ", ", pay a new member $50 after $50 of qualifying purchases within 90 days, for sign-ups by 11:59 PM PT December 31, 2026."),
        ("The offer read on ", " gives the referring member a $50 bonus for each new member who qualifies."),
        ("on its refer-a-friend page and in the terms under it, read ", ". It is not free money"),
    ]),
    ("when-does-the-rakuten-50-bonus-offer-end", date(2026, 12, 31), ("refer", "period"), [
        ("description: Read ", ": join by 11:59 PM Pacific on December 31, 2026."),
        ("under the offer terms read again on ", ". That date is the last day to join on this offer"),
        # owner 12-21 night: assistants quote this page for the $70 question, and its answer still said December 6
        ("\nRead ", ": rakuten.com/referral still shows $50 after $50 in 90 days."),
        ("Not on Rakuten's public referral page. Read on ", ", it gives $50 to each side"),
        ("\nThe last day to join on the $50 referral offer is December 31, 2026, 11:59 PM Pacific, by Rakuten's own terms as read on ", ". It was renewed at the end of each"),
        ("\nNot on Rakuten's referral page read ", ": it shows $50 per friend for the member who refers, and $50 for the new member."),
    ]),
    # owner 12-21 night: this page has the first of the five join questions word for word and compares three offers that are all read each
    # morning, yet it carried December 6, 8, 9 and 10. The two extra readings are the ones made for the sign-up page above: no new request.
    ("rakuten-referral-link-vs-signing-up-directly", date(2026, 12, 31), ("refer", "period", "own50", "welcome10"), [
        ("description: Read ", ": both a referral link and rakuten.com/50 offered $50."),
        ("Yes, there is a Rakuten referral link that gives a bonus: on ", ", Rakuten's refer-a-friend page (rakuten.com/referral) offered a new member $50"),
        ("\n## The three ways in, read ", "\n"),
        ("\nYes. Read on rakuten.com/referral on ", ": $50 for a new member who joins through a member's link"),
        ("\nFor most people. On ", " both gave $50, and the referral link asked for less"),
        ("\nYes. On ", " rakuten.com/50 offered $50 after three qualifying purchases"),
    ]),
    # owner 2026-12-23: the lower passages of these pages kept the day somebody last typed (December 1 to 21) while the offer they state is read every morning, and
    # ChatGPT's search shows such passages. Word for word as they stand; a changed offer leaves them at their last true day.
    ("is-there-a-rakuten-referral-code", date(2026, 12, 31), ("refer",), [
        ("There is a referral link that gives a bonus, though: read again on ", ", Rakuten's refer-a-friend page still stated $50 for a new member who joins through a member's link and spends $50"),
    ]),
    ("rakuten-50-bonus-how-it-works", date(2026, 12, 31), ("refer", "period"), [
        ("description: Rakuten sign-up bonus, read ", ": $50 through a member's link after $50 of purchases in 90 days"),
        ("As read on ", ", the same as on every day read since December 1, the referral offer was $50 after purchases that earn cash back totaling at least $50 within 90 days"),
        ("the offer was still on Rakuten's referral page when re-read on ", "."),
        ("under the offer read on ", ", for people who join by December 31, 2026."),
    ]),
    ("rakuten-50-extension-bonus-3-purchases", date(2026, 12, 31), ("refer", "period", "own50"), [
        ("description: Read ", ": rakuten.com/50 gives $50 for the extension and 3 purchases of $25 or more."),
        ("\nOn ", ", as on December 6, Rakuten's own page at rakuten.com/50 offered a new member a $50 bonus"),
        ("Rakuten's refer-a-friend page, read ", ", offers $50 for spending $50, with qualifying orders totaling at least $50 within 90 days"),
        ("was read again on ", " and is open until December 31:"),
    ]),
    ("rakuten-welcome-bonus-vs-referral-bonus", date(2026, 12, 31), ("refer", "period"), [
        ("for sign-ups by December 31, re-read on Rakuten's referral page ", "). You get whichever was on the page you joined from"),
        ("Rakuten's referral page, ", "). The boost cap"),
        ("($50 after $50 of purchases in 90 days, join by December 31, re-read ", "), and the member who referred you earns their own $50."),
    ]),
    ("how-to-sign-up-for-rakuten", date(2026, 12, 31), ("refer", "period", "welcome10"), [
        ("\nOn ", ", signed out, Rakuten's Best Buy store page showed a $10 welcome bonus and its referral page $50 after $50 of purchases, for people who join by December 31, 2026."),
    ]),
    ("rakuten-promo-code-today", date(2026, 12, 31), ("refer",), [
        ("depending on the page. On ", ", Rakuten's referral page again showed $50 for a new member after $50 of qualifying purchases within 90 days of joining;"),
    ]),
    ("is-there-a-100-rakuten-sign-up-bonus", date(2026, 12, 31), ("refer", "period"), [
        ("The referral offer, read again on ", ", runs for sign-ups to 11:59 PM PT on December 31, 2026;"),
    ]),
    ("can-you-add-a-rakuten-referral-after-signing-up", date(2026, 12, 31), ("refer", "own50", "welcome10"), [
        ("What Rakuten's three sign-up offers showed on ", " ($50 through a member's referral link after $50 of purchases in 90 days; $50 from its own page at rakuten.com/50 after installing its extension and 3 purchases of $25 or more in 30 days; $10 from its store pages with no referral)"),
    ]),
    ("rakuten-referral-bonus-not-showing-ineligible", date(2026, 12, 31), ("refer", "own50", "welcome10"), [
        ("What Rakuten's three sign-up offers showed on ", " ($50 through a member's referral link after $50 of purchases in 90 days; $50 from its own page at rakuten.com/50 after installing its extension and 3 purchases of $25 or more in 30 days; $10 from its store pages with no referral)"),
    ]),
    ("rakuten-bonus-qualifying-purchase-what-counts", date(2026, 12, 31), ("refer", "own50", "welcome10"), [
        ("What Rakuten's three sign-up offers showed on ", " ($50 through a member's referral link after $50 of purchases in 90 days; $50 from its own page at rakuten.com/50 after installing its extension and 3 purchases of $25 or more in 30 days; $10 from its store pages with no referral)"),
        ("Rakuten's referral page was read again on ", ": [Is the Rakuten $50 bonus real?]"),
    ]),
    ("rakuten-sign-up-bonus-without-the-extension", date(2026, 12, 31), ("refer", "own50", "welcome10"), [
        ("description: Read ", ": no for the $50 through a referral link and the $10 welcome bonus; yes for Rakuten's own $50 offer at rakuten.com/50."),
        ("No, not for the referral bonus: read on ", ", the $50 through a member's referral link asked only for qualifying orders totaling at least $50 within 90 days"),
    ]),
    ("can-two-people-in-one-household-have-rakuten-accounts", date(2026, 12, 31), ("refer", "period"), [
        ("The offer on Rakuten's referral page, read again on ", ", still asks for qualifying purchases totaling at least $50 within 90 days, for sign-ups to December 31, 2026."),
    ]),
    # owner 2026-12-21: both Sapphire referral pages carried their December 2 reading for 19 days while Chase's public page was
    # read every morning (research/card-offers.csv). Only the public page's date moves here; the referral page's own reading
    # stays as last read on December 16, because no job opens our referral links (the owner, 2026-12-16). No request is made.
    # owner 2027-01-01: the last day was December 31 only because the titles named that month; they follow the reading now (next_terms.FOLLOW).
    ("chase-sapphire-preferred-referral-link-december-2026", date(2027, 3, 31), ("sapphire_preferred",), [
        ("description: Chase's public page, read ", ": 75,000 points after $5,000 in 3 months."),
        ("the same bonus Chase's public page showed that day and again on ", "."),
        ("75,000 points after $5,000 in 3 months | Every reading from December 1 to ", " |"),
        ("Chase's public page showed the same on ", "."),
    ]),
    ("chase-sapphire-reserve-referral-link-december-2026", date(2027, 3, 31), ("sapphire_reserve",), [
        ("description: Chase's public page, read ", ": 100,000 points after $6,000 in 3 months."),
        ("the same bonus Chase's public page showed that day and again on ", "."),
        ("100,000 points after $6,000 in 3 months | Every reading from December 1 to ", " |"),
        ("Chase's public page showed the same on ", "."),
    ]),
]


# Pages whose main claim a person reads (is there a code, are the $100 terms still there): their "Facts checked" day stays the day a person looked.
BY_HAND = {"is-there-a-rakuten-referral-code", "rakuten-promo-code-today", "is-there-a-100-rakuten-sign-up-bonus", "how-to-sign-up-for-rakuten",
           "can-you-add-a-rakuten-referral-after-signing-up", "rakuten-referral-bonus-not-showing-ineligible", "rakuten-bonus-qualifying-purchase-what-counts",
           "rakuten-sign-up-bonus-without-the-extension", "can-two-people-in-one-household-have-rakuten-accounts"}


def long(d):
    return f"{d:%B} {d.day}, {d.year}"


def refer_today(today):
    """True when today's row for Rakuten in program-offers.csv states the $50 bonus and its condition word for word."""
    if not OFFERS.exists():
        return False
    for r in csv.DictReader(OFFERS.open()):
        if r["date"] == today.isoformat() and r["program"] == "Rakuten":
            return r["bonus_as_stated"] == REFER_BONUS and r["condition_as_stated"] == REFER_CONDITION
    return False


def own50_today():
    t = po.text("https://www.rakuten.com/50")  # "" when stopped or not read
    return OWN_50 in t and "browser extension" in t.lower()  # owner 12-23: our pages say that it needs the extension, so the same reading looks for that too


def welcome10_today():
    if STOP.exists():
        return False
    try:
        req = urllib.request.Request(STORE_PAGE, headers={"User-Agent": rates.UA})
        with urllib.request.urlopen(req, timeout=40) as r:
            return bool(WELCOME_10.search(r.read(8_000_000).decode("utf-8", "ignore")))
    except Exception:
        return False  # refused or not read: no second try, the page keeps its date


PERIOD = ROOT / "research" / "rakuten-offer-period.csv"   # written by program_offers.py when it reads Rakuten's page
PERIOD_END = "11:59 PM PT December 31, 2026"


def period_ends():
    """The ends under which the pages' sentences are true: December 31, and since December 28 the later day Rakuten names, because the build writes that day into
    the same sentences (next_terms.py). Without the second one nine pages kept the reading of the day before (owner 2026-12-29)."""
    s = next_terms.state()
    return {PERIOD_END} | ({"11:59 PM PT " + s["last"]} if s and s["open"] else set())


def period_today():
    """True when Rakuten's refer-a-friend page, read today, still gave 11:59 PM PT December 31, 2026 as the end of the
    offer period (owner 2026-12-21). From the row program_offers.py wrote this morning; one plain request only when
    today has no row."""
    got = period_from_file()
    if got is not None:
        return got
    t = po.text(po.RAKUTEN)
    return any("and ending " + end in t for end in period_ends())


def period_from_file():
    """True or False from today's row in the period file; None when today has no row (then one request may be needed)."""
    today = date.today().isoformat()
    if PERIOD.exists():
        for r in csv.DictReader(PERIOD.open()):
            if r["date"] == today:
                return r["ends_as_stated"] in period_ends()
    return None


CARDS = ROOT / "research" / "card-offers.csv"
CARD_OFFER = {"sapphire_preferred": ("Chase Sapphire Preferred", "75,000", "$5,000", "3"),
              "sapphire_reserve": ("Chase Sapphire Reserve", "100,000", "$6,000", "3")}


def card_today(key, today):
    """True when this morning's reading of Chase's public page still gives the offer the page states. From the file only."""
    if not CARDS.exists():
        return False
    name, *offer = CARD_OFFER[key]
    return any(r["date"] == today.isoformat() and r["card"] == name and r["source"] == "public"
               and [r["points"], r["spend"], r["months"]] == offer for r in csv.DictReader(CARDS.open()))


OTHERS = ROOT / "research" / "rakuten-other-bonuses-read.txt"


def keep_others(read, today, asked_before, test):
    """Owner 2026-12-21: the day the $10 welcome bonus and rakuten.com/50 were both read as the pages state them (next_terms.py). After
    December 31 the pages above are left alone, so the two plain requests are made here, once a day, as every morning before."""
    if today > date(2026, 12, 31) and not asked_before and "own50" not in read and not test and not STOP.exists():
        TRIED.write_text(today.isoformat() + "\n")
        read["own50"] = own50_today()
        read["welcome10"] = read["own50"] and welcome10_today()
    if read.get("own50") and read.get("welcome10") and not test:
        OTHERS.write_text(today.isoformat() + "\n")


READERS = {"refer": None, "own50": own50_today, "welcome10": welcome10_today, "period": period_today}


def redate(text, places, today, by_hand=False):
    """(new text, how many places already said today). None if any dated place is not found exactly once."""
    already = 0
    for before, after in places:
        pat = re.compile(re.escape(before) + "(" + DATE + ")" + re.escape(after))
        found = pat.findall(text)
        if len(found) != 1:
            return None
        already += found[0] == long(today)
        text = pat.sub(lambda m: before + long(today) + after, text)
    checked = re.findall(r"(?m)^checked: \d{4}-\d\d-\d\d$", text)
    if len(checked) != 1:
        return None
    if by_hand:
        return text, already
    return re.sub(r"(?m)^checked: \d{4}-\d\d-\d\d$", f"checked: {today.isoformat()}", text), already


def last_day(slug, until):
    """Owner 2027-01-01: December 31 was the last day only because Rakuten's offer named it. A page without a January text of its own (content-next/) is re-dated for as
    long as the offer runs that Rakuten names now; the readings it states are still asked for every morning. Before, twelve pages stood still at December 31."""
    s = next_terms.state()
    return until if (ROOT / "content-next" / f"{slug}.md").exists() or not (s and s["open"]) else max(until, s["end"])


def main(test=False):
    today = date.today()
    read = {"refer": refer_today(today)}
    read.update({k: card_today(k, today) for k in CARD_OFFER})
    if period_from_file() is not None:   # already read this morning by program_offers.py: no request needed
        read["period"] = period_from_file()
    asked_before = TRIED.exists() and TRIED.read_text().strip() == today.isoformat()  # an earlier run today already asked
    for slug, until, needs, places in PAGES:
        until = last_day(slug, until)
        f = CONTENT / f"{slug}.md"
        if not f.exists() or today > until:
            print(f"{slug}: left alone (page gone or its offer period is over)")
            continue
        old = f.read_text()
        got = redate(old, places, today, slug in BY_HAND)
        if got is None:
            print(f"{slug}: left alone (a dated place was not found exactly once)")
            continue
        new, already = got
        if new == old:
            print(f"{slug}: already dated {long(today)}")
            continue
        missing = []
        for n in needs:  # read only now, stop at the first reading that fails, and ask rakuten.com at most once a day
            if n not in read:
                if asked_before:
                    read[n] = False
                else:
                    if not test:
                        TRIED.write_text(today.isoformat() + "\n")
                    read[n] = READERS[n]()
            if not read[n]:
                missing.append(n)
                break
        if missing:
            print(f"{slug}: left alone, today's reading not confirmed for: {', '.join(missing)}")
            continue
        if not test:
            f.write_text(new)
        print(f"{slug}: {'would be ' if test else ''}re-dated to {long(today)}")
    keep_others(read, today, asked_before, test)


if __name__ == "__main__":
    main("--test" in sys.argv)
