"""Which pages Google is shown, decided by one rule from three readings (research/google-keep.txt; build.py does the rest).

A page stays open to Google when any of these is true:
  1. a person opened it in the last 28 days (Google Analytics). A page made from a template needs 3 openings to come in; one keeps it in.
  2. Google itself holds it (Search Console, "Indexed pages"): never hide a page Google chose to keep.
  3. Google showed it 50 times or more in 28 days (Search Console, "Performance"). While Google shows the whole site almost nowhere, "not shown"
     says nothing about one page: then the last reading with 1,000 showings or more stays in force (owner, 2026-12-22; the launch days leave the
     28-day window on December 28, and 17 pages would have shut that morning for no reason of their own).
  4. an assistant named it in our own readings (this keeps a page, it does not open one).
  5. people ask its question 100 times a month or more (research/private/google-asked.csv, from bought and Bing readings). Added 2026-12-22:
     without it the rule went in a circle. A page was closed because nobody opened it, and nobody from Google could open it because it was
     closed; "is rakuten worth it" (390 a month) and "is topcashback legit" (320) were shut that way.
Joining pages, hubs, trust pages, protected pages and pages under a week old are open whatever this list says (build.py).
A page listed in research/google-close.txt stays out until a person opens it or an assistant names it, whatever rules 2 and 3 say (prepared 2026-12-22; no such file, no effect).

Why (owner, 2026-12-21): the list had stood still since Dec 10, and the trim built on it looked at our visitors only, so it had closed pages
Google holds and pages Google often shows. The three readings are private files the numbers run saves on Mondays:
research/private/ga-pages-28d.csv, google-held.csv, google-shown-28d.csv.

Run:  .venv/bin/python refresh_keep.py          prints what would open and close
      .venv/bin/python refresh_keep.py --write  writes research/google-keep.txt
Undo: git checkout research/google-keep.txt (or git revert the day's commit).
"""
import csv, glob, json, os, re, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
PRIV = ROOT / "research" / "private"
KEEP = ROOT / "research" / "google-keep.txt"
SHOWN_MIN, TEMPLATE_MIN, ASKED_MIN, SAYS_SOMETHING = 50, 3, 100, 1000


def rows(name):
    f = PRIV / name
    return list(csv.DictReader(open(f))) if f.exists() else []


def template(s):
    """Pages a script writes from one pattern: BeFrugal and "which site pays most" pages, and the generated store pages."""
    if re.match(r"befrugal-.+-cash-back-today$|which-cash-back-site-pays-(the-)?most-at-", s):
        return True
    return s.endswith("-cash-back-how-it-works") and not (ROOT / "content" / f"{s}.md").exists()


def named():
    out = set()
    for f in glob.glob(str(PRIV / "ai-answers" / "**" / "*"), recursive=True) + [str(PRIV / "ai_detail.csv")]:
        if os.path.isfile(f):
            t = open(f, errors="ignore").read()
            if f.endswith("gpt-search.jsonl"):   # gpt_search.py: a search for a page's own title is no mention; only answers to a question count
                t = json.dumps([r.get("answer") for r in map(json.loads, t.splitlines()) if r.get("kind") == "ask"])
            if f.endswith("-app-raw.json"):   # ChatGPT's whole reply also lists pages it found and did not use: only the used ones count
                t = json.dumps([[a.get("sources"), a.get("markdown")] for a in json.loads(t)])
            out |= set(re.findall(r"itsworththefee\.com/([a-z0-9\-]+)/", t))
    return out


def shown_rows():
    """The newest reading of what Google showed, or the last one that said something (see rule 3)."""
    new, good = rows("google-shown-28d.csv"), PRIV / "google-shown-last-good.csv"
    if sum(int(r["impressions"]) for r in new) >= SAYS_SOMETHING:
        good.write_text((PRIV / "google-shown-28d.csv").read_text()); return new
    old = rows(good.name)
    if old: print(f"google-keep: Google showed the whole site under {SAYS_SOMETHING:,} times in 28 days; rule 3 keeps to the reading of {old[0]['read']}")
    return old or new


def main():
    ga, held, shown = rows("ga-pages-28d.csv"), rows("google-held.csv"), shown_rows()
    if len(ga) < 40 or len(held) < 5:
        print("refresh_keep.py: a reading is missing or too short to trust; the list stays as it is."); return 1
    old = {l.strip().strip("/") for l in KEEP.read_text().splitlines() if l.strip() and not l.startswith("#")}
    def exists(s):      # a page of ours, not one of the small files that only lead an old address on (12-21: three of those had come in)
        f = ROOT / "docs" / s / "index.html"
        return (ROOT / "content" / f"{s}.md").exists() or (f.exists() and 'http-equiv="refresh"' not in f.read_text()[:3000])

    why = {}
    for r in ga:
        if int(r["views"]) >= (TEMPLATE_MIN if template(r["page"]) and r["page"] not in old else 1):
            why[r["page"]] = f"opened {r['views']}x"
    for r in shown:
        if int(r["impressions"]) >= SHOWN_MIN:
            why.setdefault(r["page"], f"shown {r['impressions']}x")
    for r in held:
        why.setdefault(r["page"], "Google holds it")
    for r in rows("google-asked.csv"):
        if int(r["a_month"]) >= ASKED_MIN:
            why.setdefault(r["page"], f"asked {r['a_month']}x a month")
    for s in named() & old:   # an assistant's mention keeps a page, it does not open one
        why.setdefault(s, "named by an assistant")
    shut = ROOT / "research" / "google-close.txt"
    if shut.exists():
        back = {r["page"] for r in ga if int(r["views"])} | named()
        for s in {l.strip() for l in shut.read_text().splitlines() if l.strip() and not l.startswith("#")} - back:
            why.pop(s, None)
    new = {s for s in why if s != "HOME" and exists(s)}
    print(f"google-keep: {len(old)} before, {len(new)} now; opened {len(new - old)}, taken out {len(old - new)}")
    print("  in :", ", ".join(f"{s} ({why[s]})" for s in sorted(new - old)))
    print("  out:", ", ".join(sorted(old - new)))
    if "--write" in sys.argv:
        KEEP.write_text(f"# Pages open to Google, written by refresh_keep.py on {date.today()} from readings of {ga[0]['read']}: opened by a person in 28 days\n"
                        f"# ({ga[0]['from']} to {ga[0]['to']}; 3 openings to let a template page in), held by Google, shown {SHOWN_MIN}+ times in 28 days, asked for {ASKED_MIN}+ times a month, or named by an assistant.\n"
                        "# build.py adds joining pages, hubs, trust pages, protected pages and pages under 7 days old. Do not edit by hand: run the script.\n"
                        + "\n".join(sorted(new)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
