"""Puts a finished page live on its day, inside the day's new-page limit (owner chat 2026-12-21). A draft in
research/private/drafts/ whose first line is "release: YYYY-MM-DD" moves into content/ on the first publish on or after that
day, when research/private/pages_today.py still has room; it runs before release_terms.py, so it takes its place ahead of the
day's store pages. `checked:` stays the day the draft names: the day its facts were read. Write the release day there
only when every figure on the page is filled from that morning's reading (the page says "Facts checked" with that day).
As many as the day still has room for (one per publish until 2026-12-21). It never replaces a page that exists and never stops a publish.
Since 2026-12-21 the first line also names the day somebody who did not write the page read it against its sources: "release: YYYY-MM-DD, second reader
YYYY-MM-DD". Without it the draft waits. (That day three pages out of three had faults only a second reader saw: a wrong share, a limit told for one side
only, "readers reported" for one reader.)"""
import re, subprocess, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DRAFTS = ROOT / "research" / "private" / "drafts"


def main():
    import extras_joined
    today, keep = date.today().isoformat(), extras_joined.keeps_a_place()   # 2026-12-23: in January one place stays free until the page on January's bonus is live
    for f in sorted(DRAFTS.glob("*.md")) if DRAFTS.exists() else []:
        first, _, body = f.read_text().partition("\n")
        m = re.fullmatch(r"release: (\d{4}-\d\d-\d\d)(?:, second reader (\d{4}-\d\d-\d\d))?", first.strip())
        to = ROOT / "content" / f.name
        if not m or m.group(1) > today or to.exists():
            continue
        if not m.group(2):
            print(f"release_draft.py: {f.stem} waits for a second reader (first line: release: {m.group(1)}, second reader <day>)")
            continue
        out = subprocess.run([sys.executable, str(ROOT / "research" / "private" / "pages_today.py")], capture_output=True, text=True, cwd=ROOT).stdout
        room = re.search(r"(\d+) left of", out)
        if not room or int(room.group(1)) < 1 + keep:
            print(f"release_draft.py: {f.stem} waits, no new-page room today" + (" (one place is kept for the page on Rakuten's bonus in January 2027)" if keep else ""))
            return
        to.write_text(body)   # its "checked:" day stays the day the facts were read (until 2026-12-21 it became the release day)
        f.rename(f.with_suffix(".released"))
        print(f"release_draft.py: {f.stem} goes live today")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:   # never stops a publish
        print("release_draft.py did not run:", e)
