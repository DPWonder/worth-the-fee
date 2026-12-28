"""While one of our links is paused (PAUSED in build.py), the pages say so beside the button, before the press (owner 2026-12-28, 9:50 AM).

The link was paused at 7:51 AM and the buttons still promised the reward: a visitor learned of it only after the press. Now a short line stands above the first
button of that program and above its box with the terms. The button, its address and every sentence of the page stay as they are; the bar at the
foot of a phone leaves the paused program out (extras_search.js looks for .offnow). Take the entry out of PAUSED and all of it is gone."""
import datetime
import re

import extras_tools as x


LIKE = "rakuten-nike-cash-back-how-it-works"
OWNERS = {"rakuten-referral-link-if-you-already-have-an-account"}   # its readers have Rakuten already


def place(paused):
    b, n = x._b(), 0
    today = datetime.date.today().isoformat()
    # 2026-12-28, 11:05 AM: a page of the paused program that has no Rakuten button gets the box other pages carry, word for word, so the offer that is open
    # is one press away. Presses arrive in Analytics with the position "paused". Undo: box = "" after the block below.
    box = ""
    if today <= "2026-12-31":
        like = (b.OUT / LIKE / "index.html").read_text()
        m = re.search(r'<p class="minicta"><span>(?:(?!</p>).)*data-go="rakuten" data-pos="top"(?:(?!</p>).)*</p>', like, re.S)
        if m and "December 31, 2026" in m.group(0):
            box = m.group(0).replace('data-pos="top"', 'data-pos="paused"')
    for key, day in paused.items():
        name = b.LINKS[key]["name"]
        for f in [b.OUT / "index.html", *b.OUT.glob("*/index.html")]:
            page = f.read_text()
            hits = list(re.finditer(rf'<a [^>]*data-go="{key}"[^>]*>', page))
            if not hits:
                continue
            note = f'<p class="offnow" style="font-weight:600">Paused since {day}: our {b.esc(name)} link is off while we check a problem with sign-ups, so its new-member reward cannot be started here now.'
            other = box
            if 'data-go="rakuten"' in page or f.parent.name in OWNERS:
                other = ""
            at = {}
            for i, m in enumerate(hits):
                if i == 0 or "data-pos=" not in m.group(0):
                    p = page.rfind("<p", 0, m.start())
                    if p >= 0 and "</p>" not in page[p:m.start()]:
                        at.setdefault(p, other if i == 0 else "")
            for p in sorted(at, reverse=True):
                page = page[:p] + note + "</p>" + at[p] + page[p:]
            page = page.replace("This one is still open to you.", "This one is for you too, once our link is back.")
            if at:
                f.write_text(page)
                n += 1
    return f"{n} pages say it before the press" if paused else "nothing is paused"
