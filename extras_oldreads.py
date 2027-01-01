"""Old readings folded away under today's rate, for a person's eye only (owner 2027-01-01).

On about twenty store pages the second box of the short answer still told the rates of December 14 to 23, one dated sentence after the other ("On Wednesday, December 23, 2026 ... 7%"): at Macy's
a phone screen and a half of them, between the join button and what earns nothing there. Those words are the opening assistants read, so not one of them is changed, moved or taken out: each
sentence that only tells an old rate gets a mark (span class="oldread"), and a few lines of script fold the marked ones in the visitor's browser behind "Show earlier readings". Without a script
everything stands there as before. Kept in sight: every sentence about what earns nothing, and today's own count of mornings. A sentence between two old ones that hangs on them ("On a $400
machine that is $40") folds with them. Undo: ON = False."""
import re
from datetime import date, datetime, timedelta

import extras_tools as x

ON, LEAST = True, 180   # letters of old readings a page must have before anything is folded
# pages in a test that still runs: folded by themselves the day after it is read, so nothing else changes on them before
LATER = {"rakuten-neiman-marcus-cash-back-how-it-works": "2027-01-06", "rakuten-hotels-com-cash-back-how-it-works": "2027-01-13",
         "rakuten-macys-cash-back-how-it-works": "2027-01-14", "rakuten-sams-club-cash-back-how-it-works": "2027-01-14"}
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DAY = re.compile(rf"\b({MONTHS}) (\d{{1,2}})(?:, (\d{{4}}))?")
RULE = re.compile(r"\bearns? nothing|exclu|left out|void|\bonly on\b|not available|pays cash back at|^Yes\b|no cash back|earned \d|not confirmed", re.I)
TELLS = re.compile(r"\bshowed\b|\brates? was\b|\bread \d|\bwas \d|\btiers read\b|\bstood at\b")
BOX = re.compile(r'(<div class="answer">)(.*?)(</div>)', re.S)
SCRIPT = ("<script>(function(){var s=[].slice.call(document.querySelectorAll('.oldread'));if(!s.length)return;var b=document.createElement('button'),o=false;b.type='button';"
          "b.style.cssText='display:block;margin:10px 0 0;padding:10px 0;min-height:44px;border:0;background:none;color:inherit;font:inherit;font-size:.95rem;text-decoration:underline;cursor:pointer;text-align:left';"
          "function d(){s.forEach(function(e){e.hidden=!o});b.textContent=o?'Hide earlier readings':'Show earlier readings';b.setAttribute('aria-expanded',String(o))}"
          "b.onclick=function(){o=!o;d()};s[s.length-1].closest('.answer').appendChild(b);d()})()</script>")


def _old(text, today):
    """True for a sentence that only tells a rate read three or more days ago."""
    plain = re.sub(r"<[^>]+>", "", text)
    days = [date(int(y or (today.year if MONTHS.split("|").index(m) < 6 else today.year - (today.month < 7))), MONTHS.split("|").index(m) + 1, int(d)) for m, d, y in DAY.findall(plain)]
    return bool(days) and max(days) <= today - timedelta(days=3) and "%" in plain and bool(TELLS.search(plain)) and not RULE.search(plain)


def fold(inner, today):
    """(the paragraph with its old sentences marked, letters marked). The words stay exactly as they are."""
    parts = re.split(r"(?<=[.!?])( )(?=[A-Z\"&“])", inner)
    said, gaps = parts[::2], parts[1::2] + [""]
    old = [_old(s, today) for s in said]
    if any(old):
        a, z = old.index(True), len(old) - 1 - old[::-1].index(True)
        old = [o or (a < i < z and not RULE.search(re.sub(r"<[^>]+>", "", s))) for i, (s, o) in enumerate(zip(said, old))]
    even = lambda s: len(re.findall(r"<[a-z]", s)) == len(re.findall(r"</[a-z]", s))
    old = [o and even(s) for s, o in zip(said, old)]
    done = "".join((f'<span class="oldread">{s}{g}</span>' if o else s + g) for s, g, o in zip(said, gaps, old))
    return done, sum(len(s) for s, o in zip(said, old) if o)


def place():
    b, n = x._b(), []
    if not ON:
        return n
    today = datetime.fromisoformat(str(b.RATE_DAY)).date()
    for f in sorted(b.OUT.glob("rakuten-*-how-it-works/index.html")):
        page, got, seen = f.read_text(), 0, []
        if "oldread" in page or today.isoformat() < LATER.get(f.parent.name, ""):
            continue

        def box(m):
            def para(p):
                nonlocal got
                if "%" not in p[2]:
                    return p[0]
                text, k = fold(p[2], today)
                got += k
                if k:
                    seen.append(re.sub(r'<span class="oldread">.*?</span>', "", text, flags=re.S).strip())
                return p[1] + text + p[3]
            return m[1] + re.sub(r"(<p(?: [^>]*)?>)(.*?)(</p>)", para, m[2], flags=re.S) + m[3]
        new = BOX.sub(box, page, count=2)
        if got < LEAST or not all(t.startswith("Yes") for t in seen):   # what stays must still answer the heading; /rakuten-in-store-cash-back-how-it-works/ tells how it works, no store's rate
            continue
        ends = [m.end() for m in BOX.finditer(new) if "oldread" in m[2]][-1]
        f.write_text(new[:ends] + SCRIPT + new[ends:])
        n.append(f.parent.name)
    return n
