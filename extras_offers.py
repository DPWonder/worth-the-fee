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

Every figure is a string from one of the two files. No referral link is added by any of it."""
import csv
import html
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
PROGRAMS = ROOT / "research" / "program-offers.csv"
CARDS = ROOT / "research" / "card-offers.csv"
DATA_NAME = "program-offers.csv"
COMPARE_SLUG = "cash-back-sign-up-bonuses-compared"
CARD = "Chase Sapphire Preferred"
MIN_PROGRAMS = 2
ANSWER = re.compile(r'<div class="answer">.*?</div>', re.S)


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


def _compare(b):
    f = b.OUT / COMPARE_SLUG / "index.html"
    block = read_today_html()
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


# ---- for build() ----

def write_pages(build=None):
    """Everything this module adds to the built site. Returns (programs in the comparison page's table, the Sapphire
    sentence or '')."""
    b = build or _b()
    if PROGRAMS.exists():
        b.write("data/" + DATA_NAME, PROGRAMS.read_text())
    return _compare(b), _sapphire(b)


def llms_line(site):
    """The line for llms.txt's live data list, with the newest day's figures; '' when the file has no figure."""
    day, got = newest()
    if not got:
        return ""
    said = "; ".join(f'{r["program"]}: {r["bonus_as_stated"]}' for r in got)
    return (f"- [Sign-up and referral bonuses as each program's own page states them, read daily (CSV)]({site}data/{DATA_NAME}): "
            f"columns date, program, source_url, bonus_as_stated, condition_as_stated, note. Read {day}: {said}.\n")
