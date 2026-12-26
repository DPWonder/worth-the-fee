#!/usr/bin/env python3
"""One table of facts, every page (owner 2026-12-26). research/program-facts.json holds what each program's new-member offer pays and asks;
this reads every built page and lists each amount or deadline that is not in the table, and each sentence that names one deadline without
the other that has to stand beside it. two_answers.py compares inside one page; this compares all pages with one table.
  python facts_same.py [docs folder]     exit 1 on any difference. publish.sh stops on it when a person publishes; the daily run only notes it."""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
NAMES = re.compile(r"Capital One Shopping|BeFrugal|TopCashback|Rakuten|Fetch|Honey|Amex|American Express|Swagbucks|Ibotta|Chase|Walmart|Kohl's|Upside")
SAID = (("bonus", re.compile(r"\$(\d+(?:,\d{3})*) (?:(?:sign-up|referral|welcome|new-member|new member|new-user) )?bonus\b")),
        ("bonus", re.compile(r"\$(\d+(?:,\d{3})*) in (?:Shopping )?[Rr]ewards")),
        ("extension within", re.compile(r"extension(?:(?!bonus|days)[^.$|]){0,50}?within (\d+) days")),
        ("spend within", re.compile(r"\$(\d+(?:,\d{3})*)(?!\S*%)(?:(?!extension|added|install|claimed)[^.$|]){0,90}?\b(?:within|in|has|have|gives?|first) (?:the first |your first |about )?(\d+) days")))


def blocks(page):
    """The visible text, one paragraph, list item or table row at a time."""
    m = re.search(r"<main.*?</main>", page, re.S)
    b = re.sub(r"<(script|style)\b.*?</\1>", " ", m.group(0) if m else page, flags=re.S)
    b = re.sub(r"</t[dh]>", " | ", b)
    b = re.sub(r"</(?:p|li|tr|h\d|summary|details|caption|div|figcaption|label|option|a)>(?=\s*<(?:a|p|li|tr|h\d|div)\b)|</(?:p|li|tr|h\d|summary|details|caption|div|figcaption)>|<br ?/?>", "\n", b)
    for line in html.unescape(re.sub(r"<[^>]+>", "", b)).split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        if len(line) > 12:
            yield line


def problems(docs=ROOT / "docs"):
    table = json.loads((ROOT / "research" / "program-facts.json").read_text())
    facts = {p: {k: set(v) for k, v in f.items()} for p, f in table["facts"].items()}
    try:                                            # the bonus Rakuten's page states today, whatever it is
        import next_terms
        spend, days = next_terms.asks()
        facts["Rakuten"]["spend within"].add(f"{spend}/{days.split()[0]}")
        facts["Rakuten"]["bonus"].add(next_terms.amount(next_terms.state()["now"]) if isinstance(next_terms.state(), dict) and next_terms.state().get("now") else "$50")
    except Exception as e:
        print(f"facts_same.py NOTE: the day's Rakuten terms could not be asked ({type(e).__name__})")
    out, said, pages = [], 0, sorted(Path(docs).glob("*/index.html")) + [Path(docs) / "index.html"]
    for f in pages:
        slug = f.parent.name if f.parent != Path(docs) else "home"
        for line in blocks(f.read_text()):
            for kind, rx in SAID:
                for m in rx.finditer(line):
                    before = [x.group(0) for x in NAMES.finditer(line[:m.start()])]
                    who = before[-1] if before else None
                    if who not in facts or kind not in facts[who]:
                        continue                    # no program named before the figure, or one the table does not hold
                    v = m.group(1) if kind == "extension within" else "$" + "/".join(m.groups())
                    said += 1
                    if v not in facts[who][kind]:
                        out.append(f'{slug}: {who}, {kind}: {v} is not in the table: "…{line[max(0, m.start() - 60):m.end() + 40]}…"')
            for rule in table["beside"]:
                m = re.search(rule["has"], line)
                if m and not any(e["page"] == slug and e["text"] in line for e in rule["except"]) and not re.search(rule["needs"], line):
                    near = [x.group(0) for x in NAMES.finditer(line)]
                    if rule["program"] in near or (not near and rule["program"].lower().replace(" ", "-") in slug):
                        out.append(f'{slug}: {rule["program"]}: one time without the other ({rule["why"]}): "…{line[max(0, m.start() - 60):m.end() + 40]}…"')
    return out, said, len(pages)


if __name__ == "__main__":
    bad, said, n = problems(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs")
    for b in bad:
        print(" -", b[:330])
    print(f"facts_same: {n} pages, {said} figures compared, different from the table: {len(bad)}")
    sys.exit(1 if bad or said < 500 else 0)
