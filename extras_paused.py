"""While one of our links is paused (PAUSED in build.py), no page sends a reader to it unwarned (owner 2026-12-28).

Two kinds of page:
- about the paused program only: a short line says that the link is off, and the box with the open offer (Rakuten, until its last day) follows, with a first sentence that
  says why it stands there. The short line "New here?" with the button nobody can use now makes way for the two; the box with the program's own terms stays.
- pages that offer several programs: the boxes at the top lead with the offers that are open. The paused program's sentence and button come out of them (noon: the
  line "paused" had stood right above the Rakuten button there, and half the box was an offer nobody could take). Its own box at the foot of the page keeps its terms,
  with the line above its button. A page whose heading or short answer names the paused program says it under the first open button too.
links.json stays as it is. How many buttons were taken out stands in the page as <!--paused:N-->, and guard.py counts them as there.
Take the entry out of PAUSED and all of it comes back by itself. Undo of the second part alone: LEAD_OPEN = False."""
import datetime
import re

import extras_tools as x

LEAD_OPEN = True
LIKE = "rakuten-nike-cash-back-how-it-works"
WHY = "<strong>Open until December 31: Rakuten's $50.</strong> Rakuten is another free cash back site; it pays by check or PayPal. "
OWNERS = {"rakuten-referral-link-if-you-already-have-an-account"}   # its readers have Rakuten already
SAID = {"capitaloneshopping": {   # the words of build.py that offer the program in a shared box
    "quick": r"Capital One Shopping: \$\d+ in rewards[^()]*\([^()]*\)",
    "top": r" ?Capital One Shopping is free and does not need a Capital One card\..*?names one for Android phones\.",
    "member": (re.compile(r"BeFrugal and Capital One Shopping are separate cash back sites you can still join and compare before you buy: (<a [^>]*>Join BeFrugal</a>) or "
                          r"<a [^>]*>Join Capital One Shopping</a>\. Those are our referral links too;"),
               r"BeFrugal is a separate cash back site you can still join and compare before you buy: \1. That is our referral link too;")}}
# Which one first: said on pages that compare sites, while Rakuten's last day is ahead. Each stands only while the page itself still says the other site's part (the second item).
KNOWN = " Whether Rakuten's goes on in January <a href=\"{base}when-does-the-rakuten-50-bonus-offer-end/\">is not confirmed</a>."
FIRST = {
    "does-topcashback-have-a-sign-up-bonus": ("Take Rakuten's $50 first: December 31 is the last day to join for it. TopCashback's $25 pages run to December 31, 2027.", "December 31, 2027"),
    "rakuten-vs-topcashback": ("Joining both? Rakuten first: December 31 is the last day to join for its $50. TopCashback's $25 pages run to December 31, 2027.", "December 31, 2027"),
    "befrugal-vs-rakuten": ("Joining both? Rakuten first: December 31 is the last day to join for its $50. BeFrugal's $10 names no last day.", "None stated"),
    "best-cash-back-site-2026": ("Joining more than one? Rakuten first: December 31 is the last day to join for its $50.", ""),
    "are-cash-back-sites-worth-it": ("Joining more than one? Rakuten first: December 31 is the last day to join for its $50.", ""),
}


def _open_box(b):
    like = b.OUT / LIKE / "index.html"
    m = re.search(r'<p class="minicta"><span>(?:(?!</p>).)*data-go="rakuten" data-pos="top"(?:(?!</p>).)*</p>', like.read_text(), re.S) if like.exists() else None
    return m.group(0).replace('data-pos="top"', 'data-pos="paused"').replace("<span>", "<span>" + WHY, 1) if m and "December 31, 2026" in m.group(0) else ""


def _open_tip(b):
    """What brings Rakuten's $50, word for word as it stands under its button on the page LIKE."""
    like = b.OUT / LIKE / "index.html"
    m = re.search(r'<p class="fine firstorder">.*?</p>', like.read_text(), re.S) if like.exists() else None
    return m.group(0) if m and "Rakuten" in m.group(0) else ""


def _lead_open(page, key):
    """The shared boxes of one page without the paused program: (page, how many of its buttons came out)."""
    said, out = SAID[key], 0
    button = re.compile(rf' ?<a class="btn small[^"]*"[^>]*data-go="{key}"[^>]*>[^<]*</a>')

    def one(m):
        nonlocal out
        p, gos = m.group(0), re.findall(r'data-go="([a-z]+)"', m.group(0))
        if key not in gos or "needs" in m.group(1):
            return p
        if "memberline" in m.group(1) and set(gos) == {key}:
            out += gos.count(key)
            return ""
        if "member" in m.group(1).split():
            new, n = said["member"][0].subn(said["member"][1], p)
            out += n
            return new
        if set(gos) == {key}:
            return p
        new = p
        if "quickjoin" in m.group(1):
            new = re.sub(rf"{said['quick']}; ", "", new)
            new = re.sub(rf"; {said['quick']}", "", new)
        elif "nopay" not in m.group(1):
            new = re.sub(said["top"], "", new, flags=re.S)
        new, n = button.subn("", new)
        out += n
        if len(re.findall(r"data-go=", new)) == 1:
            new = new.replace("Referral links: we earn", "Referral link: we earn")
        return new

    page = re.sub(r'<p class="((?:minicta|fine member|needs)[^"]*)">(?:(?!</p>).)*</p>', one, page, flags=re.S)
    return page, out


def place(paused):
    b, n, led, first = x._b(), 0, 0, 0
    today = datetime.date.today().isoformat()
    box = _open_box(b) if today <= "2026-12-31" else ""
    tip = _open_tip(b) if box else ""
    for key, day in paused.items():
        name = b.LINKS[key]["name"]
        note = f'<p class="offnow" style="font-weight:600">Paused since {day}: our {b.esc(name)} link is off while we check a problem with sign-ups, so its new-member reward cannot be started here now.</p>'
        for f in [b.OUT / "index.html", *b.OUT.glob("*/index.html")]:
            page = f.read_text()
            if f'data-go="{key}"' not in page:
                continue
            slug, out = f.parent.name, 0
            shared = LEAD_OPEN and key in SAID and 'data-go="rakuten"' in page and slug not in OWNERS
            if shared:
                page, out = _lead_open(page, key)
                led += bool(out)
            at, done = {}, False
            if LEAD_OPEN and box and not shared and slug not in OWNERS and 'data-go="rakuten"' not in page:   # a page about the paused program: its short line makes way
                quick = re.search(rf'<p class="minicta quickjoin">(?:(?!</p>).)*data-go="{key}"(?:(?!</p>).)*</p>', page, re.S)
                if quick and len(re.findall(r"data-go=", quick.group(0))) == 1:
                    rest = page[quick.end():]
                    if tip:   # the steps to the paused program's reward stood here: under Rakuten's button the reader gets Rakuten's
                        rest = re.sub(r'^\s*<p class="fine firstorder costip">.*?</p>', lambda m: tip, rest, count=1, flags=re.S)
                    page, out, done = page[:quick.start()] + note + box + rest, 1, True
            for i, m in enumerate(re.finditer(rf'<a [^>]*data-go="{key}"[^>]*>', page)):
                if (i == 0 and not shared and not done) or "data-pos=" not in m.group(0) or 'data-pos="ext"' in m.group(0):
                    p = page.rfind("<p", 0, m.start())
                    if p >= 0 and "</p>" not in page[p:m.start()]:
                        at.setdefault(p, box if i == 0 and 'data-go="rakuten"' not in page and slug not in OWNERS else "")
            for p in sorted(at, reverse=True):
                page = page[:p] + note + at[p] + page[p:]
            if shared:
                head = re.search(r"<h1.*?</h1>", page, re.S), re.search(r'<div class="answer">.*?</div>', page, re.S)
                top = re.search(r'<p class="minicta[^"]*">(?:(?!</p>).)*data-go="rakuten"(?:(?!</p>).)*</p>', page, re.S)
                if top and any(h and name in h.group(0) for h in head):
                    page = page[:top.end()] + note + page[top.end():]
            page = page.replace("This one is still open to you.", "This one is for you too, once our link is back.")
            if out:
                page = page.replace("</body>", f"<!--paused:{out}--></body>", 1)
            f.write_text(page)
            n += 1
    if paused and box:
        for slug, (words, holds) in FIRST.items():
            f = b.OUT / slug / "index.html"
            page = f.read_text() if f.exists() else ""
            m = re.search(r'(<p class="minicta quickjoin"><span>)<strong>[^<]*</strong>(?=[^<]*Rakuten: \$50 after)', page)
            if m and holds in page:
                rest = page[m.end():].replace(" (Rakuten's terms give December 31 as the last day to join on it)", "", 1)   # the words in front say it already
                f.write_text(page[:m.start()] + m.group(1) + f"<strong>{b.esc(words)}</strong>{KNOWN.format(base=b.BASE)}" + rest)
                first += 1
    return f"{n} pages say it before the press, {led} of them lead with the open offers alone; which one first on {first} comparing pages" if paused else "nothing is paused"
