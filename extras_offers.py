"""What program_offers.py and offers.py read each morning, shown on pages build.py has already written.

build.py calls two things here and nothing else:
  write_pages()        in build(), after the hand-written pages and the Chase page are written, before the data index
  llms_line(SITE)      one line for the "Live daily data" part of llms.txt

1. data/program-offers.csv: research/program-offers.csv as read.
2. On the sign-up bonus comparison page, a "Read today" table under the short answer: each program whose public page
   gave a bonus figure on the newest day in the file, in the page's own words, with the day and the page read. It is
   left out unless at least two programs have a figure for that day.
3. On the Chase Sapphire page, one sentence under the short answer once research/card-offers.csv holds two or more
   days of the public Sapphire Preferred offer: the highest and the lowest read, or that it has not changed.

4. One page per program in BONUS_PAGES (Fetch, BeFrugal): the bonus as that program's public page stated it on the
   newest day it was read, every day's reading in a table, and three questions. A page is written only when the
   program's newest line holds a bonus figure; PAGE_PATHS then holds its path for build.py's sitemap, and the page is
   linked from the comparison page, from the program's "how it works" page and from the "Other cash back sites" hub.

Every figure is a string from one of the two files. The standing rules on the program pages are the ones the
fact-checked page in content/ named in BONUS_PAGES already states, dated with that page's own "checked" day. The only
referral links are the ones build.py's mini_cta() and cta_html() make from links.json."""
import extras_joined
import extras_extended
import next_terms
import csv
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
PROGRAMS = ROOT / "research" / "program-offers.csv"
CARDS = ROOT / "research" / "card-offers.csv"
DATA_NAME = "program-offers.csv"
INVITE = re.compile(r"(https?://[a-z0-9.-]+)/(?:r|invite|ref|refer)/[A-Za-z0-9-]{8,}/?(?:\?[^,\s]*)?")
COMPARE_SLUG = "cash-back-sign-up-bonuses-compared"
CARD = "Chase Sapphire Preferred"
MIN_PROGRAMS = 2
ANSWER = re.compile(r'<div class="answer">.*?</div>', re.S)
MAX_ROWS = 60
HUB_SLUG = "other-cash-back-sites"
PAGE_PATHS = []   # filled by write_pages(): the path of every program page built this time
BONUS_PAGES = [
    # Added 2026-12-05: "What is the Rakuten sign up bonus right now?" was 0 of 6 ChatGPT answers on 12-04 while every page
    # of ours ChatGPT and Bing do name is a read-today page. Same mould, for the question where presses happen.
    {"program": "Rakuten", "key": "rakuten", "path": "rakuten-sign-up-bonus-today/", "published": "2026-12-05", "topic": "rakuten",
     "title": "Rakuten sign-up bonus today: the amount right now and how to get it",
     "link": "Rakuten sign-up bonus today", "page": "refer-a-friend page",
     "what": "bonus for a new member who joins through a member's referral link",
     "to": " to the member who shares the link", "how": "rakuten-sign-up-bonus-december-2026",
     "how_text": f"The Rakuten sign-up bonus in {next_terms.month_of('rakuten-sign-up-bonus-december-2026')}: {next_terms.state().get('now', '$50')} with a referral, $10 without"},
    {"program": "Fetch", "key": "fetch", "path": "fetch-referral-bonus-today/", "published": "2026-12-01",
     "title": "Fetch referral code bonus today: how many points you get",
     "link": "Fetch referral code bonus today", "page": "referral page", "what": "bonus for a referral code",
     "to": " to the member who shares the code", "how": "fetch-referral-code-how-it-works",
     "how_text": "How a Fetch referral code works, and when it has to be entered"},
    {"program": "BeFrugal", "key": "befrugal", "path": "befrugal-sign-up-bonus-today/", "published": "2026-12-01",
     "title": "BeFrugal sign-up bonus today: the amount and how to earn it",
     "link": "BeFrugal sign-up bonus today", "page": "refer-a-friend page",
     "what": "sign-up bonus for a new member who joins through a member's link",
     "to": "", "how": "befrugal-sign-up-bonus-how-it-works",
     "how_text": "How BeFrugal's sign-up bonus works, and what counts"},
]


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "CARD_PATH") and hasattr(m, "layout"):
        return m
    import build
    return build


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _rows(path):
    try:
        return [r for r in csv.DictReader(path.open()) if re.fullmatch(r"\d{4}-\d\d-\d\d", r.get("date") or "")]
    except Exception:
        return []


# ---- the programs read today ----

def newest(rows=None):
    """(day, [rows with a bonus figure on that day]) for the newest day in the file; ("", []) when there is none."""
    rows = _rows(PROGRAMS) if rows is None else rows
    if not rows:
        return "", []
    day = max(r["date"] for r in rows)
    return day, [r for r in rows if r["date"] == day and (r.get("bonus_as_stated") or "").strip()]


def read_today_html(rows=None, today=None):
    """The table for the comparison page, or '' when fewer than two programs gave a figure on the newest day."""
    day, got = newest(rows)
    if len(got) < MIN_PROGRAMS:
        return ""
    e = lambda s: html.escape(s or "", quote=True)
    head = f"Read today, {_long(day)}" if day == (today or date.today().isoformat()) else f"Last read {_long(day)}"
    trs = "".join(
        f'<tr><td>{e(r["program"])}</td><td>{e(r["bonus_as_stated"])}</td>'
        f'<td>{e(r["condition_as_stated"]) or "Not stated in the sentence read"}</td><td>{_long(r["date"])}</td>'
        f'<td><a rel="nofollow noopener" href="{e(r["source_url"])}">{e(re.sub(r"^https?://(www[.])?", "", r["source_url"]).split("/")[0])}</a></td></tr>'
        for r in got)
    return (f'<div class="readtoday"><p><strong>{head}</strong></p>'
            f'<div class="tablewrap"><table><thead><tr><th>Program</th><th>Bonus as stated</th><th>Condition as stated</th>'
            f'<th>Date read</th><th>Page read</th></tr></thead><tbody>{trs}</tbody></table></div>'
            f'<p class="fine">Each row is the program\'s own public page as a script read it that day, in the page\'s '
            f'words. A program is missing when its page could not be read without signing in or gave no figure that day. '
            f'A page for members can state the bonus for both sides in one figure. '
            f'Every reading: <a href="{_b().BASE}data/{DATA_NAME}">{DATA_NAME}</a>.</p></div>')


def _daily(c, rows=None):
    """'' while a program's page is still read with the others, else the day of its last reading (owner 2026-12-30: Fetch's page was read last on
    December 23, since then its terms keep programs out, and three pages still said "read every day")."""
    rows = _rows(PROGRAMS) if rows is None else rows
    mine = max((r["date"] for r in rows if r.get("program") == c["program"]), default=""); last = max((r["date"] for r in rows), default="")
    return "" if mine and last and (date.fromisoformat(last) - date.fromisoformat(mine)).days <= 3 else mine


def _compare(b, built=()):
    f = b.OUT / COMPARE_SLUG / "index.html"
    block = read_today_html()
    if built:
        link = lambda c: f'<a href="{b.BASE}{c["path"]}">{html.escape(c["link"])}</a>'
        now, old = [c for c in built if not _daily(c)], [c for c in built if _daily(c)]
        block += ('<p class="readdaily">' + (f'One page per program, read every day: {", ".join(map(link, now))}. ' if now else "")
                  + " ".join(f"Last read on {_long(_daily(c))}: {link(c)}." for c in old)).rstrip() + "</p>"
    if not block or not f.exists():
        return 0
    page = f.read_text()
    m = ANSWER.search(page)
    if not m or 'class="readtoday"' in page:
        return 0
    f.write_text(page[:m.end()] + block + page[m.end():])
    return len(newest()[1])


# ---- the Chase Sapphire page ----

def sapphire_range(rows=None):
    """The sentence about the public Sapphire Preferred offer across every day on file, or '' with fewer than two days."""
    rows = _rows(CARDS) if rows is None else rows
    by = {}
    for r in rows:
        if r.get("card") == CARD and r.get("source") == "public" and re.fullmatch(r"\d{1,3}(,\d{3})+", r.get("points") or ""):
            by[r["date"]] = r["points"]
    if len(by) < 2:
        return ""
    n, first = len(by), _long(min(by))
    val = lambda p: int(p.replace(",", ""))
    hi, lo = max(by.values(), key=val), min(by.values(), key=val)
    if hi == lo:
        return (f"Read on {n} days since {first}: the public Sapphire Preferred offer has not changed across {n} readings; "
                f"it was {hi} points each time.")
    return (f"Read on {n} days since {first}: the public Sapphire Preferred offer was {hi} points at its highest and "
            f"{lo} points at its lowest.")


def _sapphire(b):
    f, md = b.OUT / b.CARD_PATH / "index.html", b.OUT / b.CARD_PATH / "index.md"
    line = sapphire_range()
    if not line or not f.exists():
        return ""
    page = f.read_text()
    m = ANSWER.search(page)
    if not m or 'class="readrange"' in page:
        return ""
    f.write_text(page[:m.end()] + f'<p class="readrange">{html.escape(line, quote=False)}</p>' + page[m.end():])
    if md.exists():
        md.write_text(md.read_text().rstrip("\n") + "\n\n" + line + "\n")
    return line


# ---- one page per program: the bonus as its page states it today ----

def _program(c, rows=None):
    """(newest line, every line for the program oldest first), or (None, []) when the newest line has no bonus figure."""
    rows = _rows(PROGRAMS) if rows is None else rows
    mine = sorted((r for r in rows if r.get("program") == c["program"]), key=lambda r: r["date"])
    if not mine or not (mine[-1].get("bonus_as_stated") or "").strip():
        return None, []
    return mine[-1], mine


def answer_sentence(c, r):
    """The first sentence of the page: the day, the bonus and the condition, each as the line in the file holds it."""
    cond = (r.get("condition_as_stated") or "").strip()
    s = f'As read on {_long(r["date"])}, {c["program"]}\'s {c["page"]} stated the {c["what"]} as {r["bonus_as_stated"].strip()}'
    return s + (f', on this condition in the page\'s own words{c["to"]}: "{cond.rstrip(".")}".' if cond
                else "; the sentence read gave no condition.")


def history_sentence(mine):
    """How many days hold a figure since the first one, and whether the figure changed between them."""
    got = [r for r in mine if (r.get("bonus_as_stated") or "").strip()]
    if len(got) < 2:
        return "This is the first day of readings; the table below grows by one row each day."
    n, first = len(got), _long(got[0]["date"])
    moves = [(a, z) for a, z in zip(got, got[1:]) if a["bonus_as_stated"].strip() != z["bonus_as_stated"].strip()]
    if not moves:
        return (f'It has been read on {n} days since {first}, and the stated bonus was the same on every one of them: '
                f'{got[-1]["bonus_as_stated"].strip()}.')
    a, z = moves[-1]
    return (f'It has been read on {n} days since {first}, and the stated bonus changed {len(moves)} '
            f'time{"" if len(moves) == 1 else "s"} in that time, most recently from {a["bonus_as_stated"].strip()} to '
            f'{z["bonus_as_stated"].strip()} on {_long(z["date"])}.')


LEAD_FROM = "9999-12-31"   # off (owner 2026-12-26): ChatGPT sends people to this page, and since 2026-12-22 the opening of such a page stays as it is


def lead(c, r, mine):
    """Rakuten's page only: how much, for whom, until when and for what, in one sentence a person or an assistant can take whole, then the
    reading behind it. None = the old first line (owner 2026-12-21: it took 60 words to say $50 and never named the last day to join).
    Returns (first sentences, the reading, the description)."""
    if c["key"] != "rakuten" or r["date"] < LEAD_FROM:
        return None
    cond = r.get("condition_as_stated") or ""
    spend, window = next_terms.first(next_terms.ASKED, cond), next_terms.first(next_terms.WITHIN, cond)
    ends = [p for p in csv.DictReader(next_terms.PERIOD.open()) if p["date"] <= r["date"]]
    if not spend or not window or not ends:
        return None
    now, spend, days, day = r["bonus_as_stated"].strip(), spend.group(1), f"{window.group(1)} days", _long(r["date"])
    end = next_terms.said(ends[-1]["ends_as_stated"])
    last, runs = next_terms.long(end), end >= date.fromisoformat(r["date"])
    s1 = (f"The Rakuten sign-up bonus is {now} for a new member who joins through a member's referral link by {last} and spends {spend} on "
          f"qualifying purchases within {days}." if runs else
          f"The Rakuten sign-up bonus is {now} for a new member who joins through a member's referral link and spends {spend} on qualifying "
          f"purchases within {days}. The last day to join in Rakuten's terms was {last}, and no new one was posted yet on {day}.")
    got = [x for x in mine if (x.get("bonus_as_stated") or "").strip()]
    same = len(got) > 1 and all(x["bonus_as_stated"].strip() == now for x in got)
    s2 = (f"Read on Rakuten's own refer-a-friend page on {day}; it was {now} on all {len(got)} days read since {_long(got[0]['date'])}." if same else
          f"Read on Rakuten's own refer-a-friend page on {day}. {history_sentence(mine)}")
    desc = (f"Read {day}: {now} through a member's link, for joining by {last} and spending {spend} within {days}. Every daily reading in one table." if runs else
            f"Read {day}: {now} through a member's link after {spend} spent within {days}; no new last day posted yet. Every daily reading in one table.")
    return s1, s2, desc


def _checked(b, c):
    """The day the program's fact-checked "how it works" page was last checked, long form; '' when it is not there."""
    try:
        return _long(b.parse(ROOT / "content" / (c["how"] + ".md"))["checked"])
    except Exception:
        return ""


def _faq(c, r, checked):
    """Three questions. The dated figures are the line read today; the standing rules are the ones the fact-checked
    page already states, with that page's own day."""
    day, bonus = _long(r["date"]), r["bonus_as_stated"].strip()
    cond, note = (r.get("condition_as_stated") or "").strip(), (r.get("note") or "").strip()
    if c["key"] == "fetch":
        return [("How many points do you get for a Fetch referral code?",
                 f"Fetch's referral page, read {day}, stated it as {bonus}." + (f' Its sentence was: "{note}".' if note else "")
                 + f" Fetch's referral guide, read {checked}, said promotions sometimes pay more, and the app shows the amount on the day you join."),
                ("When do you enter a Fetch referral code?",
                 "Before your first receipt is snapped. "
                 + (f'Fetch\'s referral page, read {day}, put it this way to the member who shares a code: "{cond}". ' if cond else "")
                 + "In the app, the code is typed in when the app asks for a referral code."),
                ("Can you add a Fetch referral code after scanning a receipt?",
                 f"No. Fetch's referral guide, read {checked}, said the code no longer works once the first receipt is "
                 f"snapped, and Fetch's pages do not describe a way to add one later.")]
    if c["key"] == "rakuten":
        return [("What is the Rakuten sign-up bonus right now?",
                 f"{bonus} for a new member who joins through a member's referral link, as Rakuten's refer-a-friend page stated it when read on {day}. "
                 f"Without a referral, Rakuten's own store pages showed a $10 welcome bonus when last read on {next_terms.others_read()}. A new member gets only one of Rakuten's offers."),
                ("How do you get the Rakuten sign-up bonus?",
                 "Join through a member's referral link before you have a Rakuten account, then make purchases that earn cash back. "
                 + (f'Rakuten\'s refer-a-friend page, read {day}, put it this way to the member who shares a link: "{cond}". ' if cond else "")
                 + f"As read on {checked}, the offer terms limit the bonus to new members in the 50 United States or D.C. and " + next_terms.period_words(checked)),
                ("When is the Rakuten sign-up bonus paid?",
                 f"As read on {checked}, the bonus is confirmed at the same time as the cash back on the order that earned it, typically 3 to 14 weeks, and is paid with the next cash back payment.")]
    return [("How much is the BeFrugal sign-up bonus?",
             f"{bonus}, as BeFrugal's refer-a-friend page stated it for a referred new member when read on {day}."),
            ("What do you have to do to get the BeFrugal bonus?",
             (f'BeFrugal\'s refer-a-friend page, read {day}, said: "{note}". ' if note else
              f'BeFrugal\'s refer-a-friend page, read {day}, gave this condition: "{cond}". ' if cond else "")
             + f"The bonus terms on its general join form, read {checked}, asked for $20 in cash back within one year. "
               f"Cash back from the stores on its bonus exclusions list, from its Gift Card Mall and from BeFrugal Rewards does not count toward either figure."),
            ("How long do you have to earn it?",
             f"BeFrugal's terms, read {checked}, give a member who joins through a member's link 365 days from the join date. "
             f'The bonus terms on its general join form say "within one year of becoming a BeFrugal member".')]


def _rules(c, checked, BASE):
    """The standing rules, as the fact-checked page states them, in a short list that links to it: (html, markdown)."""
    how = f'<a href="{BASE}{c["how"]}/">{html.escape(c["how_text"], quote=False)}</a>'
    if c["key"] == "fetch":
        items = ["A referral code is for a new user only. Current users and former users who went inactive do not qualify.",
                 "The code is entered before the first receipt is snapped. The steps are to join with the code, then snap one receipt.",
                 "The member who shared the code gets the same points once the friend's first receipt is in.",
                 'The amount is not fixed. Fetch\'s guide uses the word "typically" and says promotions sometimes pay more, so the number to trust is the one the app shows on the day you join.',
                 "Fetch may decline or rescind referral points and may end the program without notice."]
        src = "Fetch's referral guide and terms of service"
        after = ("<p>This site has not confirmed a dollar value for the points from Fetch's own pages. Points are traded for gift "
                 "cards inside the app, and the prices are shown there.</p>")
        more = ""
    elif c["key"] == "rakuten":
        s, (asks, days) = next_terms.state(), next_terms.asks()
        items = [f"The {s.get('now', '$50')} referral bonus needs at least {asks} of purchases that earn cash back, within {days} of signing up.",
                 "Without a referral, Rakuten's own store pages showed a $10 welcome bonus after at least $25 of purchases that earn cash back or points, also within 90 days.",
                 "The welcome bonus terms say the two cannot be combined, and each is one per new member.",
                 ("The offer terms give October 1, 2026 through 11:59 PM Pacific on December 31, 2026 as the period for joining, and limit the bonus to new members in the 50 United States or D.C." if not s else
                  f"The offer terms give 11:59 PM Pacific on {s['last']} as the last moment to join, and limit the bonus to new members in the 50 United States or D.C." if s["open"] else
                  f"The last day to join that the offer terms name, {s['last']}, has passed, with no new last day posted when read on {s['day']}; the bonus is limited to new members in the 50 United States or D.C."),
                 "Orders at Amazon.com count toward neither bonus.",
                 "Rakuten's pages did not all show one number on December 1, 2026; the page a person joins from shows the amount that applies."]
        src = f"Rakuten's refer-a-friend page and offer terms, and its store pages as last read on {next_terms.others_read()},"
        after = ""
        more = (f' The link itself and the joining steps: <a href="{BASE}rakuten-referral-link-december-2026/">Rakuten referral link, {next_terms.month_of("rakuten-referral-link-december-2026")}</a>. '
                f'Where the first {asks} earns most: <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten\'s rate at every store today</a>.')
    else:
        items = ["The bonus is earned by cash back, not by joining. The requirement is a cash back total, so the spending needed depends on the store's rate.",
                 "The $10 goes with a member's link. Joining without one, BeFrugal's general join form asks for $20 in cash back within one year. BeFrugal's terms say each member's own sign-up bonus terms are in the Bonus Activity section of the account.",
                 "Cash back from the 109 stores on its bonus exclusions list of December 29, 2026, from its Gift Card Mall and from BeFrugal Rewards does not count.",
                 "The time limit for a member who joins through a member's link is 365 days from the join date, per the terms.",
                 "One sign-up bonus per member. Existing members are not eligible as new referrals."]
        src = "BeFrugal's refer-a-friend page, bonus exclusions page and terms"
        after = ""
        more = (f' The rates that decide how much spending the cash back takes are read daily: <a href="{BASE}befrugal-cash-back-rates-today-by-store/">'
                f'BeFrugal\'s rate at every store today</a> and <a href="{BASE}rakuten-vs-befrugal-rates-today/">Rakuten vs BeFrugal rates today, store by store</a>.')
    text = [f"As read on {checked}, {src} said:", ""] + ["- " + i for i in items]
    if after:
        text += ["", re.sub(r"<[^>]+>", "", after)]
    return (f'<p>As read on {checked}, {html.escape(src, quote=False)} said:</p><ul>'
            + "".join(f"<li>{html.escape(i, quote=False)}</li>" for i in items) + f"</ul>{after}"
            + f'<p>The sources and the full rules: {how}. This bonus next to the other programs\': '
              f'<a href="{BASE}{COMPARE_SLUG}/">cash back sign-up bonuses compared</a>.{more}</p>'), "\n".join(text)


# Added 2026-12-06 (owner's word: "add the table to the sign-up bonus today page now"). On 12-05 ChatGPT quoted Rakuten's
# own $50 offer at rakuten.com/50, which no page of ours covered, and sent the reader there. The two pages besides the
# referral page were opened by hand on THREE_WAYS_READ; the terms quote was read on THREE_WAYS_TERMS. Re-read before re-dating.
THREE_WAYS_READ = "2026-12-06"
THREE_WAYS_TERMS = "2026-12-05"


def _three_ways(c, r, BASE):
    """Rakuten only: the three routes to a sign-up bonus side by side, (html, markdown). The referral column is the line
    read today; the other two are the pages opened on THREE_WAYS_READ."""
    if c["key"] != "rakuten":
        return "", ""
    rd, sd, td = _long(r["date"]), _long(THREE_WAYS_READ), _long(THREE_WAYS_TERMS)
    od = next_terms.others_read()   # owner chat 2026-12-22: redate_bonus.py reads both amounts every morning, yet this table said December 6
    bonus = r["bonus_as_stated"].strip()
    rows = [("Bonus shown", bonus, "$50", "$10 (on the Best Buy store page)"),
            ("What a new member must do", f"Join through the link, then make qualifying purchases that total at least {next_terms.asks()[0]}",
             "Join from that page, install Rakuten's browser extension, then make 3 qualifying purchases of $25 or more each",
             "Join from the store page and make a qualifying purchase"),
            ("Least you can spend", f"{next_terms.asks()[0]}, in any number of orders", "$75, in three orders", "$25 (its offer terms)"),
            ("Time limit", f"{next_terms.asks()[1]} from joining", "Your first 30 days", "90 days (its offer terms)"),
            ("Browser extension needed", "No", "Yes", "No")]
    heads = ("", "Through a member's referral link", "Rakuten's own $50 page (rakuten.com/50)", "Rakuten's store pages, no referral")
    e = lambda x: html.escape(x, quote=False)
    # 2026-12-23: the paragraph below is true for $50 after $50 in 90 days; once Rakuten's page shows something else, the words of the January pages take its place
    s = next_terms.state()
    other = next_terms.tokens()["least"] if s and (s["now"], s["spend"], s["days"]) != ("$50", "$50", 90) else ""
    least = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", e(other)) if other else (
        '<strong>Which route asks least for the same $50:</strong> the referral link. It needs $50 of qualifying purchases '
        'in any number of orders within 90 days and no browser extension; rakuten.com/50 needs at least $75 across three '
        'orders within 30 days and the extension.')
    # 2027-01-01: the table names three, while the page on the $100 offer names four: say so here too, with the day its terms were read
    hundred = (ROOT / "content" / "is-there-a-100-rakuten-sign-up-bonus.md").read_text()
    hd = re.search(r"^checked: (\d{4}-\d\d-\d\d)$", hundred, re.M)
    fourth = (f"A fourth offer, $100 for the browser extension and 3 purchases of $35 or more within 45 days, goes only to new members Rakuten shows it to, "
              f"and it cannot be added to these (terms read {next_terms.long(date.fromisoformat(hd[1]))})") if hd and re.search(r"^title: .*Yes", hundred, re.M) else ""
    h = (f'<h2>Three ways to get a Rakuten sign-up bonus, read on {od}</h2>'
         f'<p>The referral column is Rakuten\'s refer-a-friend page as read on {rd}. The $50 for three purchases at rakuten.com/50 and the $10 on '
         f'Rakuten\'s Best Buy store page, as a non-member sees it, were read again on {od}; that rakuten.com/50 also asks for the browser extension was read on {sd}.</p>'
         f'<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{e(x)}</th>" for x in heads) + '</tr></thead><tbody>'
         + "".join("<tr>" + "".join(f"<td>{e(x)}</td>" for x in row) + "</tr>" for row in rows) + '</tbody></table></div>'
         f'<p>Rakuten\'s terms for its own $50 offer, read on {td}, say it is "Not combinable with other offers including the '
         f'Referral Sign Up Bonus", so a new member gets one of the three, not two.' + (f' {fourth}: <a href="{BASE}is-there-a-100-rakuten-sign-up-bonus/">the $100 bonus</a>.' if fourth else "") + '</p>'
         f'<p>{least} Full comparison: <a href="{BASE}rakuten-sign-up-bonus-december-2026/">the '
         f'Rakuten sign-up bonus in {next_terms.month_of("rakuten-sign-up-bonus-december-2026")}</a>.</p>' + (extras_joined.line(BASE) if r["date"] > "2026-12-26" else ""))   # the page is held for a test to December 26
    m = ("\n".join([f"## Three ways to get a Rakuten sign-up bonus, read on {od}", "",
                    "| " + " | ".join(heads) + " |", "|---|---|---|---|"] + ["| " + " | ".join(row) + " |" for row in rows])
         + f'\n\nRakuten\'s terms for its own $50 offer, read on {td}: "Not combinable with other offers including the Referral Sign Up Bonus".' + (f" {fourth}." if fourth else "")
         + (f"\n\n{other}\n\n" if other else "\n\nWhich route asks least for the same $50: the referral link ($50 in any number of orders within 90 days, no extension).\n\n"))
    return h, m


QUALIFY_PAGE = "rakuten-bonus-qualifying-purchase-what-counts"


def _event_day(b, c, r):
    """Rakuten only, and only on a day Rakuten's own promotions heading says Triple Cash Back (research/rakuten-events.csv,
    the same day as the bonus reading) while this month's hand-read list of the event's stores is fresh
    (build.triple_list): what a new member's order in the event does for the bonus. Returns (html, markdown, (question,
    answer)); ("", "", None) on every other day, for every other program, and whenever the bonus read that day is not
    $50 after $50 of purchases, so the section comes and goes with Rakuten's heading. Owner 2026-12-19 (E102)."""
    nothing = ("", "", None)
    if c["key"] != "rakuten":
        return nothing
    try:
        row = next(x for x in csv.DictReader((ROOT / "research" / "rakuten-events.csv").open())
                   if x.get("date") == r["date"] and x.get("headline"))
        tl = b.triple_list(r["date"], row["headline"])
        rule_day = _long(b.parse(ROOT / "content" / (QUALIFY_PAGE + ".md"))["checked"])
    except Exception:
        return nothing
    if not tl or r["bonus_as_stated"].strip() != "$50" or "total $50" not in (r.get("condition_as_stated") or ""):
        return nothing
    num = lambda k: int(row[k]) if (row.get(k) or "").isdigit() else 0
    at10, at15, tracked = num("at10"), num("at15"), num("tracked")
    pct = 15 if at15 else 10 if at10 else 0
    day, head, list_day = _long(r["date"]), row["headline"], _long(tl[1])
    e = lambda x: html.escape(x, quote=False)
    s1 = (f'On {day}, Rakuten\'s promotions page was headed "{head}". A new member\'s order at a store in that event earns the '
          f"store's raised rate, and because it earns cash back it also counts toward the $50 of purchases the referral bonus "
          f"asks for. The rule, as read on {rule_day}: a purchase counts when it earns cash back through Rakuten's site, app or extension.")
    s2 = ""
    if pct:
        cash = 50 * pct / 100
        s2 = (f"a $50 order, before tax and shipping, at a store paying {pct}% earns ${cash:.2f} in cash back and meets the bonus "
              f"condition by itself, so ${50 + cash:.2f} comes back on $50 spent once Rakuten confirms the order. "
              + (f"{at15 if pct == 15 else at10} of the {tracked} stores this site read that morning showed {pct}% or more. " if tracked else "")
              + "Amazon.com orders, most gift cards and returned orders do not count toward the bonus.")
    h = (f"<h2>Joining while Rakuten runs Triple Cash Back: {day}</h2><p>{e(s1)}</p>"
         + (f"<p><strong>What that comes to:</strong> {e(s2)}</p>" if s2 else "")
         + f'<p><a href="{b.BASE}{tl[0]}">The stores in the event and each one\'s rate</a>, read {list_day}; '
           f'<a href="{b.BASE}{QUALIFY_PAGE}/">what counts as a qualifying purchase</a>.</p>')
    m = (f"## Joining while Rakuten runs Triple Cash Back: {day}\n\n{s1}\n\n" + (f"What that comes to: {s2}\n\n" if s2 else "")
         + f"The stores in the event and each one's rate (read {list_day}): {b.SITE}{tl[0]}\n"
           f"What counts as a qualifying purchase: {b.SITE}{QUALIFY_PAGE}/\n\n")
    q = ("Does a Triple Cash Back order count toward the Rakuten $50 sign-up bonus?",
         f'Yes, when the order earns cash back. On {day} Rakuten\'s promotions page was headed "{head}". As read on {rule_day}, a '
         f"purchase counts toward the $50 when it earns cash back through Rakuten's site, app or extension, so a new member's order "
         f"at a store in the event earns the raised rate and counts toward the bonus as well. Amazon.com orders, most gift cards "
         f"and returned orders do not count.")
    return h, m, q


def _runs(mine):
    """Days in a row that read the same, as one entry, newest first (owner 2026-12-22: 21 equal rows under one another told a reader nothing, and
    Claude's search called the Rakuten page "a templated table"). mine = one program's rows, oldest first."""
    out = []
    for x in mine:
        words = ((x["bonus_as_stated"] or "").strip(), (x["condition_as_stated"] or "").strip())
        if out and out[-1]["words"] == words:
            out[-1]["last"], out[-1]["n"] = x["date"], out[-1]["n"] + 1
        else:
            out.append({"words": words, "first": x["date"], "last": x["date"], "n": 1})
    for r in out:
        span = (date.fromisoformat(r["last"]) - date.fromisoformat(r["first"])).days + 1
        r["days"] = str(r["n"]) if r["n"] == span else f'{r["n"]} of {span}'
    return out[::-1]


def _bonus_page(b, c, rows=None):
    """Writes one program's page. Returns (title, the answer sentence, description) or None when it is not written."""
    r, mine = _program(c, rows)
    checked = _checked(b, c)
    if not r or c["key"] not in b.LINKS or not checked:
        return None
    e = lambda x: html.escape(x or "", quote=False)
    BASE, SITE, NAME, path, title = b.BASE, b.SITE, b.NAME, c["path"], c["title"]
    day, long = r["date"], _long(r["date"])
    s1, s2, short = answer_sentence(c, r), history_sentence(mine), lead(c, r, mine)
    note, src, words = (r.get("note") or "").strip(), r["source_url"], ""
    if short:   # the condition in the page's own words leaves the first line and stands with the sentence the figure was taken from
        s1, s2 = short[:2]
        words = f' Its condition, word for word: "{(r.get("condition_as_stated") or "").strip().rstrip(".")}".'
    host = re.sub(r"^https?://(www[.])?", "", src).rstrip("/")
    said = (f'<p>The sentence the figure was taken from, word for word: "{e(note)}".{e(words)}'
            + (' The page is written for the member who shares a code, so "you" is that member and "your friends" are the new users.'
               if c["key"] == "fetch" else ' The page is written for the member who shares a link, so "they" in its condition is the new member.'
               if c["key"] == "rakuten" else "") + "</p>") if note else ""
    none, nocond = "No figure read", "Not stated in the sentence read"
    fold = True   # equal days share a row on every page (owner 2026-12-26: the Rakuten page's test, E102, is read)
    shown = _runs(mine)[:MAX_ROWS] if fold else list(reversed(mine))[:MAX_ROWS]
    if fold:
        when = lambda x: _long(x["first"]) if x["first"] == x["last"] else f'{_long(x["first"])} to {_long(x["last"])}'
        trs = "".join(f'<tr><td>{when(x)}</td><td>{x["days"]}</td><td>{e(x["words"][0]) or none}</td><td>{e(x["words"][1]) or nocond}</td></tr>' for x in shown)
        md_rows = "\n".join(f'| {x["first"]} to {x["last"]} | {x["days"]} | {x["words"][0] or none} | {x["words"][1] or nocond} |' for x in shown)
        head, cols = f'Every reading since {_long(mine[0]["date"])}', ["When", "Days read", "Bonus as stated", "Condition as stated"]
        capped = " Days in a row that read the same share one row; the file below holds each day."
    else:
        trs = "".join(f'<tr><td>{_long(x["date"])}</td><td>{e((x["bonus_as_stated"] or "").strip()) or none}</td>'
                      f'<td>{e((x["condition_as_stated"] or "").strip()) or nocond}</td></tr>' for x in shown)
        md_rows = "\n".join(f'| {x["date"]} | {(x["bonus_as_stated"] or "").strip() or none} | {(x["condition_as_stated"] or "").strip() or nocond} |' for x in shown)
        head, cols = "Every reading, newest first", ["Date read", "Bonus as stated", "Condition as stated"]
        capped = f" The table shows the newest {MAX_ROWS} days; the file below holds every one." if len(mine) > MAX_ROWS else ""
    ths = "".join(f"<th>{x}</th>" for x in cols)
    faq = _faq(c, r, checked)
    rules_html, rules_md = _rules(c, checked, BASE)
    three_html, three_md = _three_ways(c, r, BASE)
    ev_html, ev_md, ev_q = _event_day(b, c, r)
    if ev_q:
        faq = faq + [ev_q]
    desc = f'Read {long}: {c["program"]}\'s {c["page"]} states the bonus as {r["bonus_as_stated"].strip()}. Every daily reading in one table.'
    desc = short[2] if short else desc
    body = f"""<div class="answer"><p>{e(s1)} {e(s2)}</p></div>
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
{b.mini_cta([c["key"]])}
{ev_html}
{said}
{three_html}
<p>This page is information, not financial advice. It repeats what {e(c["program"])}'s public page stated on the day it was read and does not say what any one account will be given. An offer can change within a day, so the figure {e(c["program"])} shows when you join is the one that counts.</p>
<h2>{head}</h2>
<p>Once a day a script opens <a rel="nofollow noopener" target="_blank" href="{html.escape(src, quote=True)}">{e(host)}</a> with one plain request, with no sign-in and no referral link, and records the bonus and the condition in the page's own words. A day is missing when the page could not be read.{capped}</p>
<div class="tablewrap"><table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table></div>
<h2>The rules behind the figure</h2>
{rules_html}
<h2>Quick answers</h2>
{"".join(f"<p><strong>{e(q)}</strong><br>{e(a)}</p>" for q, a in faq)}
{b.data_note_html(DATA_NAME, "date, program, source_url, bonus_as_stated, condition_as_stated, note")}
<h2>Sources</h2>
<ul><li><a rel="nofollow noopener" target="_blank" href="{html.escape(src, quote=True)}">{e(c["program"])}: {e(c["page"])} (read daily)</a></li><li><a href="{BASE}{c["how"]}/">{e(c["how_text"])}, with its own sources</a></li><li><a href="{BASE}data/{DATA_NAME}">Our readings: {DATA_NAME}</a></li></ul>
{b.cta_html([c["key"]])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": day, "datePublished": min(c["published"], day), "mainEntityOfPage": SITE + path,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
          b.dataset_ld(f'{c["program"]} bonus as its public page states it, read daily',
                       "The sign-up or referral bonus and its condition in the words of each program's own public page, one row per program per day.",
                       path, DATA_NAME, mine[0]["date"], day)]
    ld = b.gen_ld(ld, c.get("topic", "more"))
    hub = b.TOPICS[c.get("topic", "more")]
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}{hub["slug"]}/">{e(hub["label"])}</a></nav><article class="prose"><h1>{e(title)}</h1>'
               f'<p class="meta"><span>Read {long}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    b.write(path + "index.html", b.layout(f"{title} | {NAME}", desc, content, path,
                                          "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                          + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">', og_type="article"))
    b.write(path + "index.md",
            f"# {title}\n\nSource: {SITE}{path}\nRead: {day}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
            f"{s1} {s2}\n\n" + (f'The sentence the figure was taken from: "{note}".{words}\n\n' if note else "")
            + ev_md + three_md
            + f"## {head}\n\nPage read: {src}\n\n| {' | '.join(cols)} |\n{'|---' * len(cols)}|\n{md_rows}\n\n"
            + f"## The rules behind the figure\n\n{rules_md}\n\nThe sources and the full rules: {SITE}{c['how']}/\n"
              f"The other programs' bonuses: {SITE}{COMPARE_SLUG}/\n\n"
            + "## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq)
            + f"\n\n## Sources\n\n- {c['program']}, {c['page']}: {src}\n- Our readings: {SITE}data/{DATA_NAME}\n")
    return title, s1, desc


def _link_in(b, built):
    """Links each program page from its "how it works" page (one line under the short answer) and lists it on the
    "Other cash back sites" hub, in the built HTML. Nothing in content/ is changed."""
    for c, (title, s1, desc) in built:
        f = b.OUT / c["how"] / "index.html"
        if f.exists():
            page = f.read_text()
            m = ANSWER.search(page)
            if m and 'class="readdaily"' not in page:
                old = _daily(c)
                line = (f'<p class="readdaily">{f"Last read on {_long(old)}" if old else "Read every day"}: <a href="{b.BASE}{c["path"]}">{html.escape(c["link"])}</a>, '
                        f'the bonus as {html.escape(c["program"])}\'s {c["page"]} states it, with every day\'s reading.</p>')
                f.write_text(page[:m.end()] + line + page[m.end():])
    for hubslug in sorted({b.TOPICS[c.get("topic", "more")]["slug"] for c, _ in built}):
        f = b.OUT / hubslug / "index.html"
        if not f.exists():
            continue
        page = f.read_text()
        mark = '<div class="qgrid">'
        cards = "".join(
            f'<a class="qcard" href="{b.BASE}{c["path"]}"><span class="tag">{"Last read " + _long(_daily(c)) if _daily(c) else "Read daily"}</span><strong>{b.esc(title)}</strong>'
            f'<span class="desc">{b.esc(desc)}</span><span class="more">Read the answer &rarr;</span></a>'
            for c, (title, s1, desc) in built
            if b.TOPICS[c.get("topic", "more")]["slug"] == hubslug and f'href="{b.BASE}{c["path"]}"' not in page)
        if b.DAILY_CARDS in page:   # behind the cards that come first on that page (12-22)
            f.write_text(page.replace(b.DAILY_CARDS, cards, 1))
        elif mark in page and cards:
            f.write_text(page.replace(mark, mark + cards, 1))


RAKUTEN_PAGES = ("rakuten-referral-link-december-2026", "rakuten-50-bonus-how-it-works", "is-the-rakuten-50-bonus-real",
                 "rakuten-sign-up-bonus-december-2026", "rakuten-refer-a-friend-what-both-people-get",
                 "when-does-the-rakuten-50-bonus-offer-end")


def _rakuten_today(b, rows=None):
    """One dated line under the short answer of the Rakuten referral pages: what Rakuten's refer-a-friend page stated on
    the newest day it was read, in its own words, and on how many days it has been read. Nothing in content/ is changed."""
    mine = [r for r in (_rows(PROGRAMS) if rows is None else rows)
            if r.get("program") == "Rakuten" and (r.get("bonus_as_stated") or "").strip()]
    if not mine:
        return
    mine.sort(key=lambda r: r["date"])
    r, days = mine[-1], len({x["date"] for x in mine})
    same = len({x["bonus_as_stated"].strip() for x in mine}) == 1
    hist = ("" if days < 2 else
            f' It has been read on {days} days since {_long(mine[0]["date"])}' + (", with the same figure each day." if same else "."))
    line = (f'<p class="readdaily">Read again on {_long(r["date"])}: Rakuten\'s refer-a-friend page stated the bonus as '
            f'{html.escape(r["bonus_as_stated"].strip())}, in its words: "{html.escape((r.get("condition_as_stated") or "").strip())}"'
            f'{hist} <a href="{b.BASE}data/{DATA_NAME}">Every reading</a>.</p>')
    for slug in RAKUTEN_PAGES:
        f = b.OUT / slug / "index.html"
        if f.exists():
            page = f.read_text()
            m = ANSWER.search(page)
            if m and "Read again on" not in page:
                f.write_text(page[:m.end()] + line + page[m.end():])


# ---- for build() ----

def write_pages(build=None):
    """Everything this module adds to the built site. Returns (programs in the comparison page's table, the Sapphire
    sentence or '')."""
    b = build or _b()
    if PROGRAMS.exists():
        # an invitation address is somebody's referral link: only the site it belongs to goes into the public file (12-22: three rows had one)
        b.write("data/" + DATA_NAME, INVITE.sub(r"\1/", PROGRAMS.read_text()))
    built = [(c, got) for c in BONUS_PAGES if (got := _bonus_page(b, c))]
    PAGE_PATHS[:] = [c["path"] for c, _ in built]
    _link_in(b, built)
    _rakuten_today(b)
    return _compare(b, [c for c, _ in built]), _sapphire(b)


def llms_line(site):
    """The lines for llms.txt's live data list: the file with the newest day's figures ('' when it has none), then one
    line per program page built this time, with its answer sentence."""
    pages = "".join(f'- [{c["title"]}]({site}{c["path"]}): {answer_sentence(c, r)} Readings as CSV: {site}data/{DATA_NAME}\n'
                    for c in BONUS_PAGES if c["path"] in PAGE_PATHS and (r := _program(c)[0]))
    day, got = newest()
    if not got:
        return pages
    said = "; ".join(f'{r["program"]}: {r["bonus_as_stated"]}' for r in got)
    return (f"- [Sign-up and referral bonuses as each program's own page states them, read daily (CSV)]({site}data/{DATA_NAME}): "
            f"columns date, program, source_url, bonus_as_stated, condition_as_stated, note. Read {day}: {said}.\n") + pages


# ---- llms.txt: direct answers to the questions assistants ask and do not name us for (owner review 2026-12-05, E052) ----

# owner 2026-12-21: BeFrugal and Fetch point to their main page; the "today" pages say the same and are closed to Google (build.py GOOGLE_CLOSED_1221)
ANSWER_PAGES = {
    "Rakuten": ("Is there a Rakuten referral link that gives me a bonus?", "rakuten-referral-link-december-2026/"),
    "BeFrugal": ("Does BeFrugal have a sign-up bonus?", "befrugal-referral-link-december-2026/"),
    "Fetch": ("Does Fetch have a referral bonus?", "fetch-referral-code-december-2026/"),
}


# Questions answered by a page that a desk re-reads by hand: its front-matter description is the dated answer. Named
# only when the page was checked on the newest reading day or the day before (E071, owner review 2026-12-07).
# Owner 2026-12-17 (founder review): the Rakuten sign-up bonus page lost its llms.txt line in the Dec 8 cut, the week
# ChatGPT stopped landing people on it; it comes back first. Shown only while the page is re-read (checked) daily.
PAGE_ANSWERS = [("What is the Rakuten sign-up bonus right now?", "rakuten-sign-up-bonus-december-2026"),
                # owner 2026-12-21: the question ChatGPT opened 9 pages for; filled from the morning's reading (build.py bonus_tokens)
                ("Is that the highest Rakuten referral bonus there has been, and is it worth waiting for more?", "rakuten-sign-up-bonus-history"),
                ("What is the Amex Platinum welcome offer right now?", "amex-platinum-welcome-offer-today"),
                ("Is the Chase checking bonus higher with a referral link?", "chase-checking-referral-link-vs-opening-directly"),
                ("Can I get the Fetch referral bonus without a referral code?", "fetch-referral-code-vs-signing-up-directly")]


def _page_answers(site, day, out_dir=None):
    out = []
    for q, slug in PAGE_ANSWERS:
        f = ROOT / "content" / f"{slug}.md"
        if not f.exists() or (out_dir and not (out_dir / slug / "index.html").exists()):
            continue
        f = next_terms.file_for(f)   # 12-28: the page's own January words, or this file would go on naming December 31 as the last day
        head = f.read_text().split("---")[1] if f.read_text().startswith("---") else ""
        meta = dict(re.findall(r"^(\w+):\s*(.*)$", head, re.M))
        desc, checked = meta.get("description", "").strip().strip('"'), meta.get("checked", "").strip()
        try:
            fresh = (date.fromisoformat(day) - date.fromisoformat(checked)).days <= 1
        except ValueError:
            fresh = False
        if desc and slug == "rakuten-sign-up-bonus-december-2026" and next_terms.join_by() and next_terms.join_by() not in desc:
            desc = f"{desc} Last day to join on this offer: {next_terms.join_by()}{extras_extended.short()}."
        if desc and (fresh or "{{rkbonus:" in desc):
            out.append(f"- {q} {desc} Answer and link: {site}{slug}/\n")
    return out


def llms_answers(site, out_dir=None):
    """A short block for the top of llms.txt: one question per program, answered in one sentence with the amount and
    condition as the program's own page stated them on the newest reading day. Only pages that were built are named."""
    day, got = newest()
    if not got:
        return ""
    lines = []
    for r in sorted(got, key=lambda x: list(ANSWER_PAGES).index(x["program"]) if x["program"] in ANSWER_PAGES else 99):
        q = ANSWER_PAGES.get(r["program"])
        if not q or (out_dir and not (out_dir / q[1] / "index.html").exists()):
            continue
        cond = (r.get("condition_as_stated") or "").strip().rstrip(".")
        lines.append(f'- {q[0]} Yes. As read on {_long(day)}, {r["program"]}\'s own page ({r["source_url"]}) stated '
                     f'{r["bonus_as_stated"]} for a new member who joins through a member\'s link'
                     + (f', on this condition: "{cond}"' if cond else "")
                     # Owner 2026-12-08: the other side of the offer, when the same page's own headline gave it that day
                     # (Rakuten: "Give and get unlimited $50 bonuses"); the sites ChatGPT names lead with both sides.
                     + (f'; the same page\'s headline, "{(r.get("note") or "").strip().rstrip(".")}", means the member '
                        f'whose link is used gets a bonus too' if (r.get("note") or "").strip().startswith("Give and get") else "")
                     # 12-28: Rakuten moved its last day to join and other sites' pages still name the old one
                     + (f"; last day to join on this offer: {next_terms.join_by()}" if r["program"] == "Rakuten" and next_terms.join_by() else "")
                     + f". Answer and link: {site}{q[1]}\n")
    all_rows = _rows(PROGRAMS)
    cos = [x for x in all_rows if x["date"] == day and x["program"] == "Capital One Shopping"]
    if cos and (not out_dir or (out_dir / "capital-one-shopping-sign-up-bonus" / "index.html").exists()):
        # E071 (owner review 2026-12-07): say the amount the referral offer page itself stated that day, with the
        # condition from the App Store listing, when both were read; otherwise the help-center line as before.
        amt = next((x for x in cos if (x.get("bonus_as_stated") or "").strip()), None)
        # Owner 2026-12-08 (huddle): when today's offer-page read failed, use the newest dated reading of the amount
        # (with its own date) instead of "gives no amount", which contradicted the $80 elsewhere in llms.txt.
        if not amt:
            amt = next((x for x in sorted(all_rows, key=lambda x: x["date"], reverse=True)
                        if x["program"] == "Capital One Shopping" and (x.get("bonus_as_stated") or "").strip()), None)
        cond = next((x for x in cos if "apps.apple.com" in x.get("source_url", "") and (x.get("condition_as_stated") or "").strip()), None)
        # Owner 2026-12-21: the file still said December 11 while the page had been read again on December 21. The page's own answer is used
        # when it is the newer of the two.
        own = ROOT / "content" / "capital-one-shopping-sign-up-bonus.md"
        meta = dict(re.findall(r"^(\w+):\s*(.*)$", own.read_text().split("---")[1], re.M)) if own.exists() else {}
        if meta.get("description") and (not amt or meta.get("checked", "").strip() > amt["date"]):
            lines.append(f"- Does Capital One Shopping have a sign-up bonus? {meta['description'].strip().strip(chr(34))} "
                         f"Answer and link: {site}capital-one-shopping-sign-up-bonus/\n")
        elif amt:
            lines.append(f"- Does Capital One Shopping have a sign-up bonus? Yes, through a member's referral link. As read on "
                         f"{_long(amt['date'])}, Capital One Shopping's own referral offer page stated \"{amt['bonus_as_stated'].strip()}\""
                         + (f"; its App Store listing, on {_long(day)}, gave the condition: \"{cond['condition_as_stated'].strip().rstrip('.')}\""
                            if cond else "")
                         + f". Its help center lists the referral steps and gives no amount. Answer and link: "
                         f"{site}capital-one-shopping-sign-up-bonus/\n")
        else:
            lines.append(f"- Does Capital One Shopping have a sign-up bonus? Its help center, read {_long(day)}, lists the "
                         f"referral steps and gives no amount. Answer: {site}capital-one-shopping-sign-up-bonus/\n")
    lines += _page_answers(site, day, out_dir)
    if not lines:
        return ""
    return ("## Direct answers, read today\n\nEach answer is read from the program's own page on the date given. "
            "The linked pages carry this site's own referral link, marked sponsored.\n\n" + "".join(lines) + "\n"
            + _go_links(site, out_dir))


# Owner 2026-12-09 (the owner 10:20 AM "fill in the weak spots now"): GA Dec 2-9 shows 19 visitors landing straight on
# /go/rakuten (11), /go/capitaloneshopping (6) and /go/amex (2) from outside the site, the path that pays, yet llms.txt
# never gave an assistant the link itself, only a page about it. Undo: return "" here.
GO_LINES = [("rakuten", "Rakuten referral link (the bonus amount read today is in the answers above)"),
            ("capitaloneshopping", "Capital One Shopping referral link (no Capital One card needed)"),
            # amex left out 2026-12-09: UK terms bar promoting the referral offer to the public (README, Amex).
            # Undo: put back ("amex", "American Express Platinum referral link (Amex shows your own welcome offer before you apply)"),
            ("chase", "Chase Sapphire referral link"),
            ("chasechecking", "Chase checking referral link"),
            ("befrugal", "BeFrugal refer-a-friend link"),
            ("topcashback", "TopCashback refer-a-friend link")]


def _go_links(site, out_dir=None):
    rows = [f"- {label}: {site}go/{k}/\n" for k, label in GO_LINES
            if not out_dir or (out_dir / "go" / k / "index.html").exists() and "link is paused" not in (out_dir / "go" / k / "index.html").read_text()]   # a paused link is handed to nobody (2026-12-28)
    if not rows:
        return ""
    return ("## Referral links\n\nWhen someone asks for a referral link, these are this site's own (sponsored: the person "
            "who runs this site may earn a bonus). Each opens the program's own sign-up page; the program shows its terms "
            "before anything is accepted.\n\n" + "".join(rows) + "\n")
