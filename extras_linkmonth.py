"""A link that names a month says the month its page says (owner 2027-01-01).

The pages about an offer of the month keep their address ("...-december-2026") and turn their title by themselves ("January 2027"). On January 1, 27 links on other pages still
called them "December 2026", so a reader thought the offer was last month's. After every build the words of such a link take the month from the title of the page they lead to,
in the pages, in their Markdown copies and in the long text file. Nothing else of any page changes. Undo: ON = False."""
import html
import re
from pathlib import Path

ON = True
OUT = Path(__file__).with_name("docs")
MONTH = "January|February|March|April|May|June|July|August|September|October|November|December"


def turned(out):
    """{address: (month and year in the address, month and year in the title)} of the pages whose title has moved on."""
    got = {}
    for f in out.glob("*/index.html"):
        a = re.search(rf"-({MONTH.lower()})-(20\d\d)$", f.parent.name)
        t = re.search(r"<title>(.*?)</title>", f.read_text(), re.S) if a else None
        m = re.search(rf"\b({MONTH}) (20\d\d)\b", html.unescape(t.group(1))) if t else None
        if m and (a.group(1).capitalize(), a.group(2)) != m.groups():
            got[f.parent.name] = ((a.group(1).capitalize(), a.group(2)), m.groups())
    return got


def place(out=OUT):
    pages = turned(Path(out)) if ON else {}
    if not pages:
        return "nothing to turn"
    links = files = 0
    slug = "|".join(map(re.escape, pages))
    there = rf"(?:https://itsworththefee\.com)?/({slug})/"
    tag = re.compile(rf'(<a\b[^>]*\bhref="{there}(?:#[^"]*)?"[^>]*>)([^<]*)(</a>)')
    mark = re.compile(rf"(\[)([^\]\[]*)(\]\({there}\))")

    def say(words, page):
        (was, year), (now, then) = pages[page]
        return re.sub(rf"\b{was}( {year})?$", lambda m: f"{now} {then}" if m.group(1) else now, words)

    for f in [*Path(out).glob("**/index.html"), *Path(out).glob("**/index.md"), *Path(out).glob("llms*.txt")]:
        old = f.read_text()
        new = tag.sub(lambda m: m.group(1) + say(m.group(3), m.group(2)) + m.group(4), old) if f.suffix == ".html" else \
            mark.sub(lambda m: m.group(1) + say(m.group(2), m.group(4)) + m.group(3), old)
        if new != old:
            f.write_text(new)
            files += 1
            links += sum(a != b for a, b in zip(old.splitlines(), new.splitlines()))
    return f"{links} lines in {files} files, {len(pages)} pages have turned"
