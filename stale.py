"""Stale facts, found every publish (owner chat 2026-12-20, the owner: "there's a lot of stale data every day, does this hurt us
... make sure this is fully automated").

Run by publish.sh after the build; it changes no page and never stops a publish. It reads every hand-written page the way
build.py reads it (so a {{rate:Store}} token counts as today's number) and writes two private files:

  research/private/stale-today.md   the pages to fix, worst first, for the morning run and the owner review
  research/private/stale-log.csv    one row a day: how many pages are in each state, so the trend can be read

What counts as stale, in the order it is listed:
  0. DEAD LINK   a link on this site's own pages to an address of this site that the build no longer writes (added
                 2026-12-21, after /rakuten-big-deal-reveal-today/ ended and 11 pages still pointed at it).
                 Fix: one line in research/retired-pages.json (build.py retired_pages) forwards the address.
  1. WRONG NOW   the title states a store's Rakuten rate with no date, and the newest reading shows another rate.
                 Fix: write the number as {{rate:Store}} (build.py live_tokens) so it follows the reading from then on.
  2. SAYS TODAY  the title says today, right now, this week or tonight and the page was last checked over 2 days ago.
                 Also (2026-12-22): a typed percentage in the text is called today's and the page was last checked over a day ago (two gift
                 pages still said "at 10% (Dyson or iRobot today)" two weeks later). Fix: {{rate:Store}}, or the date it was read.
                 Also: a question about today, or a sentence that says today, beside a typed day more than two days old (asks_today, day_beside_now).
  2b. DAY OVER   a sentence still announces a day that has passed: a reminder for it, "this page is read again until ...", or "Black Friday is
                 November 27" (added 2026-12-22, after a helper found calendar reminders for December 14 and 19 still on offer).
                 Fix: say what was read on that day (build.py RATE_HIST has it) and drop the reminder.
  3. EARNER      a page ChatGPT sent people to, or that people pressed a join button from, whose facts were last checked
                 more than 3 days ago and whose top is not today's reading by itself (added 2026-12-21: when the desks
                 that re-read these pages daily stopped on Dec 16, their dates went 5 to 15 days old and ChatGPT's visits
                 to them stopped). The list of earners is research/private/earners.csv, refreshed by the 5 PM numbers run.
                 Fix: re-read the page at its source the same day (dated facts), most-visited first.
                 Also (2026-12-22): a card of the fee calculator whose amounts were last compared with the bank's page more than 30 days ago.
                 Fix: read the bank's own card page, correct build.py CALC, and only then change its "read" day.
  4. OLD NUMBER  the description states a rate the newest reading no longer shows (a dated description is history, but it
                 is the line shown under the title in a search result). A finished event's own page (HOLIDAY_SLUGS, FINISHED) is a record and is not listed
                 (owner review 2026-12-24: four of them stood first every morning, so nobody reached the OLD pages).
  5. OLD         last checked more than 14 days ago, most-opened first (research/private/ga-pages-28d.csv), then oldest.

A page that build.py opens with the automatic "Headline rates in the reading of ..." line (multi_today) is marked AUTO: its
top is already today's reading, so it comes after the pages that have nothing fresh on them.
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

import build as b

ROOT = Path(__file__).parent
OUT = ROOT / "research" / "private" / "stale-today.md"
LOG = ROOT / "research" / "private" / "stale-log.csv"
DATED = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}\b|"
                   r"Cyber Monday|Black Friday|Thanksgiving|Super Saturday|Free Shipping Day|Green Monday|Big Deal Reveal", re.I)
TODAYISH = re.compile(r"\b(today|right now|this week|tonight|this morning)\b", re.I)
OTHER_SITE = re.compile(r"BeFrugal|Capital One|TopCashback", re.I)


_MON = "January February March April May June July August September October November December".split()
_DAY = rf"({'|'.join(_MON)}) (\d{{1,2}})(?:, (20\d\d))?"
_FEAST = r"(?:Black Friday|Cyber Monday|Green Monday|Free Shipping Day|Super Saturday|Thanksgiving|Christmas Eve|Christmas Day|Presidents'? Day|Valentine's Day|Memorial Day|Prime Day|Labor Day)"
AHEAD = [re.compile(x, re.I) for x in (rf"\bremind me (?:on|before)[^.\n]{{0,60}}?\b{_DAY}",
                                       rf"\b(?:is|are) (?:re-?read|read again|checked again)[^.\n]{{0,40}}?\b(?:until|before|through) {_DAY}",
                                       rf"\b{_FEAST}(?: 20\d\d)? (?:is|falls on|is listed for|is today,?)(?: \w+day,)? {_DAY}")]


_ENDS = re.compile(rf"\b(?:through|until|till|ends(?: on)?|expires(?: on)?|valid to) {_DAY}\b(?!\d)", re.I)
_RUNS = re.compile(r"\b(?:lists?|runs?|running|valid|offers?|gives?|pays?|takes?|recommends?|earns?|open|lasts?|continues?|available)\b", re.I)
_RAN = re.compile(r"\b(?:ran|was|were|ended|over|lasted|had|gave|showed|said|closed|listed|stood|paid|passed|did|earned|asked|offered|read|carried|recommended|counted|still count)\b", re.I)


def still_running(text, today):
    """The first sentence that tells an offer as running although its own last day has passed, or "" (owner chat 2026-12-22: a page listed
    transfer bonuses "now" that had ended on December 1 and 3). A sentence with a word of the past in it is a record and is left alone."""
    for line in re.sub(r"\]\([^)]*\)", "]", text).split("\n"):
        for s in re.split(r"(?<=[.!?]) (?=[A-Z\"*\[])", line):
            if not _RUNS.search(s) or _RAN.search(s):
                continue
            for m in _ENDS.finditer(s):
                try:
                    days = [date(y, _MON.index(m.group(1).capitalize()) + 1, int(m.group(2))) for y in ([int(m.group(3))] if m.group(3) else [today.year - 1, today.year, today.year + 1])]
                except ValueError:
                    continue
                d = min(days, key=lambda x: abs((x - today).days))
                if d < today and (today - d).days < 200:
                    return "still told as running: " + re.sub(r"\s+", " ", s).strip()[:110]
    return ""


def day_over(text, today):
    """The first sentence that still announces a day that has passed, or "". A day without a year is the one nearest to today."""
    for rx in AHEAD:
        for m in rx.finditer(text):
            days = []
            for y in ([int(m.group(3))] if m.group(3) else [today.year - 1, today.year, today.year + 1]):
                try:
                    days.append(date(y, _MON.index(m.group(1).capitalize()) + 1, int(m.group(2))))
                except ValueError:
                    pass
            if days and min(days, key=lambda d: abs((d - today).days)) < today:
                return re.sub(r"\s+", " ", m.group(0))[:90]
    return ""


def num(rate):
    if rate == "None":
        return 0.0
    m = re.search(r"([\d.]+)%", rate or "")
    return float(m.group(1)) if m else None


def wrong_rates(text):
    """[(store, number stated, newest reading)] for each store rate stated in text that the newest reading does not show."""
    out = []
    for name, hist in b.RATE_HIST.items():
        if len(name) < 4 or b.RATE_DAY not in hist or name not in text:
            continue
        now = num(hist[b.RATE_DAY])
        if now is None:
            continue
        n = re.escape(name)
        for m in re.finditer(rf"(?<![\w.]){n}(?:'s)?(?: is| at| pays| shows| showed| was)?:? (?:up to )?([\d.]+)%|([\d.]+)% at {n}(?![\w])", text):
            if OTHER_SITE.search(text[max(0, m.start() - 40):m.start()]):
                continue   # another cash back site's rate for the same store
            said = float(m.group(1) or m.group(2))
            if abs(said - now) > 0.01:
                out.append((name, said, hist[b.RATE_DAY]))
                break
    return out


EARN = ROOT / "research" / "private" / "earners.csv"
EARN_DAYS = 3   # an earner's facts are re-read at least this often


def earners():
    """slug -> (ChatGPT landings in the last 14 days, join presses in the last 30 days). {} when the file is missing."""
    out = {}
    if EARN.exists():
        for r in csv.DictReader(EARN.open()):
            try:
                out[r["slug"]] = (int(r["chatgpt_landings_14d"] or 0), int(r["join_presses_30d"] or 0))
            except Exception:
                pass
    return out


def opened():
    """slug -> people who opened the page in the newest 28-day reading (ga-pages-28d.csv, Mondays). {} when the file is missing."""
    out, f = {}, ROOT / "research" / "private" / "ga-pages-28d.csv"
    if f.exists():
        for r in csv.DictReader(f.open()):
            try:
                out[r["page"]] = int(r["users"] or 0)   # later rows are newer
            except Exception:
                pass
    return out


def typed_today(text):
    """The first sentence or table cell that calls a typed percentage today's, or "". A date, a token or a link beside it makes it fine."""
    for line in text.split("---", 2)[-1].split("\n"):
        for c in (line.split("|") if line.startswith("|") else re.split(r"(?<=[.!?]) ", line)):
            if (re.search(r"\b(today|right now|this morning)\b(?!'s)", c) and re.search(r"\d(\.\d+)?%", c) and "{{" not in c and "](/" not in c
                    and not re.search(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}\b|\b20\d\d\b", c)):
                return c.strip()[:120]
    return ""


ASKS = re.compile(r"(?im)^(?:\*\*|#{2,3} )([^*\n]*\b(?:today|right now|this week)\b[^*\n]*\?)(?:\*\*)?[ \t]*\n*([^\n]{0,260})")


def asks_today(text, today):
    """The first question about today that is answered with a day more than two days old, or "" (owner 2026-12-22: "What is Rakuten's Kate Spade rate
    today?" was still answered with the 15% of December 14 when the store paid 2%). A token in the answer makes it fine: it fills itself in."""
    for m in ASKS.finditer(text.split("---", 2)[-1].split("## Sources")[0]):
        if "{{" in m.group(2) or re.search(r"\b(ended|is over|are over)\b", m.group(2)):
            continue   # it fills itself in, or it says that the event is over
        days = []
        for d in re.finditer(r"\b(" + "|".join(_MON) + r") (\d{1,2})\b(?:, (20\d\d))?", m.group(2)):
            for y in ([int(d.group(3))] if d.group(3) else [today.year - 1, today.year]):
                try:
                    days.append(date(y, _MON.index(d.group(1)) + 1, int(d.group(2))))
                except ValueError:
                    pass
        days = [d for d in days if d <= today]
        if days and (today - max(days)).days > 2:
            return f"{m.group(1).strip()[:70]} -> {max(days).strftime('%B %-d')}"
    return ""


def day_beside_now(text, today):
    """A sentence that says today, right now or this week and names a day more than two days old, or "" (owner chat 2026-12-22, the operator's point: an
    assistant drops the date and keeps "right now 15%"). Somebody else's words, a link's name and a line that only points to today's list do not count."""
    body = re.sub(r'"[^"\n]{0,300}"', '""', re.sub(r"\[[^\]]*\]\([^)]*\)", "[]", text.split("---", 2)[-1].split("## Sources")[0]))
    for line in body.split("\n"):
        for c in (line.split("|") if line.startswith("|") else re.split(r"(?<=[.!?]) |; ", line)):
            c = c.replace("National Today", "")   # a calendar site's name
            if "{{" in c or "[]" in c or "not confirmed for today" in c or not re.search(r"\b(today|right now|currently|this week|tonight|this morning)\b", c, re.I):
                continue
            days = []
            for d in re.finditer(r"\b(" + "|".join(_MON) + r") (\d{1,2})\b(?:, (20\d\d))?", c):
                for y in ([int(d.group(3))] if d.group(3) else [today.year - 1, today.year]):
                    try:
                        days.append(date(y, _MON.index(d.group(1)) + 1, int(d.group(2))))
                    except ValueError:
                        pass
            if days and (today - max(days)).days > 2:
                return c.strip()[:120]
    return ""


def dated_by_itself(path):
    """True when the page's title, description or opening takes today's reading through a token (build.py live_tokens)."""
    head = path.read_text()[:2500]
    return "{{rates_read}}" in head or "{{bf:" in head or "{{avg:" in head or "{{offer_read}}" in head


def dead_links():
    """{address: [pages linking to it]} for every link in the built site to an address of this site that has no file."""
    docs, out = ROOT / "docs", {}
    for f in docs.rglob("*.html"):
        for h in set(re.findall(r'href="(/[^"#?]*)', f.read_text(errors="ignore"))):
            if h.startswith("//") or any(c in h for c in "'+{"):
                continue   # another host, or an address a script puts together
            p = docs / h.lstrip("/")
            if not (p.is_file() or (p / "index.html").is_file()):
                out.setdefault(h, []).append(str(f.parent.relative_to(docs)))
    return out


CALC_DAYS = 30
FINISHED = {"rakuten-holiday-big-deal-reveal-part-2-2026", "rakuten-shoe-store-rates-cyber-monday-2026", "rakuten-super-saturday-cash-back-2026"}   # sales that are over and not in HOLIDAY_SLUGS: the page keeps their numbers with their day
KINDS = ["WRONG NOW", "SAYS TODAY", "DAY OVER", "EARNER", "OLD NUMBER", "OLD"]


def main():
    if not b.RATE_DAY:
        print("stale.py: no reading, nothing written")
        return
    today = date.today()
    pages = [b.parse(p) for p in sorted((ROOT / "content").glob("*.md"))]
    earn, seen = earners(), opened()
    rows, bands = [], {"0-1": 0, "2-7": 0, "8-14": 0, "15+": 0}
    for pg in pages:
        try:
            age = (today - date.fromisoformat(str(pg.get("checked")))).days
        except Exception:
            age = 999
        bands["0-1" if age <= 1 else "2-7" if age <= 7 else "8-14" if age <= 14 else "15+"] += 1
        fresh_top = bool(b.multi_today(pg) or b.store_today(pg))
        title_wrong = [] if DATED.search(pg["title"]) else wrong_rates(pg["title"])
        # a description that takes its day from the morning's reading answers the title by itself (12-22: the Cyber Monday shoe page would have been called every day)
        fills = bool(re.search(r"\{\{(?:rates_read|rkbonus:day|bf:day)\}\}", (ROOT / "content" / f"{pg['slug']}.md").read_text().split("---", 2)[1]))
        says_today = bool(TODAYISH.search(pg["title"])) and age > 2 and not fresh_top and not fills
        desc_wrong = wrong_rates(pg.get("description", "")) if not b.store_today(pg) and pg["slug"] not in FINISHED and pg["slug"] not in getattr(b, "HOLIDAY_SLUGS", ()) else []
        e = earn.get(pg["slug"], (0, 0))
        earner = ((e[0] >= 2 or e[1] >= 1) and age > EARN_DAYS and not fresh_top
                  and pg["slug"] not in getattr(b, "HOLIDAY_SLUGS", ())   # an event that is over is history, not re-read
                  and not dated_by_itself(ROOT / "content" / f"{pg['slug']}.md"))
        text = b.until_tokens((ROOT / "content" / f"{pg['slug']}.md").read_text(), pg["slug"])   # a sentence with {{until:day|...|...}} is read in the wording that stands on the page today
        over, typed, asked = day_over(text, today) or still_running(text, today), typed_today(text) if age > 1 else "", asks_today(text, today)
        beside = day_beside_now(text, today) if pg["slug"] not in getattr(b, "HOLIDAY_SLUGS", ()) else ""   # an event's own record keeps its words
        kind = ("WRONG NOW" if title_wrong else "SAYS TODAY" if says_today or typed or asked or beside else "DAY OVER" if over else "EARNER" if earner else "OLD NUMBER" if desc_wrong
                else "OLD" if age > 14 else "")
        if kind:
            why = "; ".join(f"{s} says {v:g}%, reading {r}" for s, v, r in (title_wrong or desc_wrong)[:4])
            if kind == "SAYS TODAY" and typed:
                why = f'a typed rate is called today\'s: "{typed}"'
            elif kind == "SAYS TODAY" and asked:
                why = f'asks about today, answers with an older day: "{asked}"'
            elif kind == "SAYS TODAY" and beside:
                why = f'says today beside an older day: "{beside}"'
            if kind == "DAY OVER":
                why = f'still says "{over}"'
            if kind == "EARNER":
                why = f"ChatGPT landings in 14 days {e[0]}, join presses in 30 days {e[1]}" + (f"; {why}" if why else "")
            rows.append((KINDS.index(kind), fresh_top, -(e[0] + 3 * e[1]) if kind == "EARNER" else -1000 * seen.get(pg["slug"], 0) - age if kind == "OLD" else -age, pg["slug"], kind, age, why))
    for v in b.CALC.values():   # owner 2026-12-22: the calculator's amounts live in build.py, so no page's check day covers them
        age = (today - date.fromisoformat(v["read"])).days
        if age > CALC_DAYS:
            rows.append((KINDS.index("EARNER"), False, -age, "fee-calculator", "EARNER", age, f'{v["card"]}: compare every amount with the bank\'s own card page, correct build.py CALC, then its "read" day'))
    rows.sort()
    count = lambda k: sum(1 for r in rows if r[4] == k)
    auto = sum(1 for pg in pages if b.multi_today(pg))
    dead = dead_links()
    lines = [f"# Stale facts, {today} (reading of {b.RATE_DAY})", "",
             f"{len(pages)} hand-written pages. Last checked: {bands['0-1']} in the last day, {bands['2-7']} in 2 to 7 days, "
             f"{bands['8-14']} in 8 to 14 days, {bands['15+']} more than 14 days ago.",
             f"DEAD LINK {len(dead)}, WRONG NOW {count('WRONG NOW')}, SAYS TODAY {count('SAYS TODAY')}, DAY OVER {count('DAY OVER')}, EARNER {count('EARNER')}, OLD NUMBER {count('OLD NUMBER')}, OLD {count('OLD')}. "
             f"{auto} older pages open with today's reading by themselves (AUTO).", "",
             "Fix from the top. DEAD LINK, WRONG NOW, SAYS TODAY, DAY OVER and EARNER are fixed the day they appear (an EARNER is "
             "re-read at its source, most-visited first); a rate in a title or "
             "description is written as {{rate:Store}} so it cannot go stale again; a dead address gets one line in "
             "research/retired-pages.json naming the page that has its facts now.", ""]
    for h, fs in sorted(dead.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"- DEAD LINK | {h} | linked from {len(fs)} pages (first: {sorted(fs)[0]})")
    for _, fresh_top, _, slug, kind, age, why in rows:
        lines.append(f"- {kind}{' (AUTO)' if fresh_top else ''} | {slug} | checked {age} days ago" + (f" | {why}" if why else ""))
    OUT.write_text("\n".join(lines) + "\n")
    new = not LOG.exists()
    kept = [r for r in csv.reader(LOG.open())][1:] if not new else []
    kept = [r for r in kept if r and r[0] != str(today)]
    with LOG.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "pages", "checked_0_1", "checked_2_7", "checked_8_14", "checked_15_plus", "wrong_now", "says_today",
                    "old_number", "old", "auto_today_line", "dead_links", "earners_stale", "day_over"])
        w.writerows(r + [""] * (14 - len(r)) for r in kept)
        w.writerow([today, len(pages), bands["0-1"], bands["2-7"], bands["8-14"], bands["15+"], count("WRONG NOW"),
                    count("SAYS TODAY"), count("OLD NUMBER"), count("OLD"), auto, len(dead), count("EARNER"), count("DAY OVER")])
    print(f"stale.py: DEAD LINK {len(dead)}, WRONG NOW {count('WRONG NOW')}, SAYS TODAY {count('SAYS TODAY')}, DAY OVER {count('DAY OVER')}, EARNER {count('EARNER')}, OLD NUMBER {count('OLD NUMBER')}, "
          f"OLD {count('OLD')}; {auto} pages carry today's reading by themselves -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # never stops a publish
        print("stale.py did not run:", e)
        sys.exit(0)
