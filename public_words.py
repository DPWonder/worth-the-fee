"""What may never stand in this public project (owner chat 2026-12-22). Five files with our own visitors, presses and earnings had stood here since
December 12, and the owner's name in a script every visitor loads. check.py asks for the source files before the build, all_ran.py for the finished pages
after it; a find stops the publish. The words themselves stand in a private list on this Mac; the cloud has no such list and looks only at the numbers."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OWN_NUMBERS = {"visitors", "signups", "presses", "paid_amount", "pending_amount", "from_ai", "engaged"}


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()


def words():
    """The private list, and the rows of the letters' footer that hold a postal code."""
    out, a, b = [], ROOT / "research/private/never-public.txt", ROOT / "research/private/letter-footer.txt"
    if a.exists():
        out += [w.strip() for w in a.read_text().splitlines() if w.strip() and not w.startswith("#")]
        if b.exists():
            out += [w.strip() for w in b.read_text().splitlines() if re.search(r"\b\d{5}(-\d{4})?\b", w)]
    return out


def find(where):
    """Problems, one sentence each. where: "source" (all but docs/) or "docs"."""
    out, paths = [], (["--", "docs"] if where == "docs" else ["--", ".", ":!docs", ":!og-cache"]) + [":!*.csv", ":!*.json"]   # store names are not ours
    for f in _git("ls-files", "-co", "--exclude-standard", "--", "*.csv"):
        if f.startswith("docs/") == (where == "docs") and (ROOT / f).is_file():
            with open(ROOT / f, errors="ignore") as h:
                own = OWN_NUMBERS & {c.strip().strip('"').lower() for c in h.readline().split(",")}
            if own:
                out.append(f"{f}: a public file with our own numbers ({', '.join(sorted(own))}); it belongs in research/private/")
    w = words()
    if w:
        for f in _git("grep", "--untracked", "-I", "-l", "-w", "-F", *[x for one in w for x in ("-e", one)], *paths):
            out.append(f"{f}: holds a word of research/private/never-public.txt; take it out before it is published")
    return out


if __name__ == "__main__":
    for line in find("source") + find("docs"):
        print(line)
