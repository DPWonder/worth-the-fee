"""While one of our links is paused (PAUSED in build.py), no page sends a reader to it unwarned (owner 2026-12-28).

Two kinds of page:
- about the paused program only: a short line says that the link is off, and the box with the open offer (Rakuten, until its last day) follows, with a first sentence that
  says why it stands there. The short line "New here?" with the button nobody can use now makes way for the two; the box with the program's own terms stays.
- pages that offer several programs: the boxes at the top lead with the offers that are open. The paused program's sentence and button come out of them (noon: the
  line "paused" had stood right above the Rakuten button there, and half the box was an offer nobody could take). Its own box at the foot of the page keeps its terms,
  with the line above its button. A page whose heading or short answer names the paused program says it under the first open button too.
Since 1 PM the same day no page carries a button to the paused link at all (142 on 127 pages had led to a notice; found by the conversion specialist): the terms stay, the
sentences about "the button on this page" name the link that is there, and on pages about the paused program alone Rakuten's button stands right under the reason.
links.json stays as it is. How many buttons were taken out stands in the page as <!--paused:N-->, and guard.py counts them as there.
Take the entry out of PAUSED and all of it comes back by itself. Undo of parts: LEAD_OPEN = False; NO_BUTTONS = False."""
import datetime
import html
import json
import re

import extras_tools as x
import next_terms

LEAD_OPEN = True
NO_BUTTONS = True
# The store pages whose Rakuten box is copied, first one that has it (2027-01-01: it was Nike's page alone; Nike showed no cash back that morning, its box went, and twelve pages about
# the paused program stood without any button from 5:37 AM to the evening). After these every other store page; none at all stops the build.
LIKES = ("rakuten-target-cash-back-how-it-works", "rakuten-best-buy-cash-back-how-it-works", "rakuten-lowes-cash-back-how-it-works", "rakuten-ulta-cash-back-how-it-works")
OWNERS = {"rakuten-referral-link-if-you-already-have-an-account"}   # its readers have Rakuten already
SAID = {"capitaloneshopping": {   # the words of build.py that offer the program in a shared box
    "quick": r"Capital One Shopping: \$\d+ in rewards[^()]*\([^()]*\)",
    "top": r" ?Capital One Shopping is free and does not need a Capital One card\..*?names one for Android phones\.",
    "member": (re.compile(r"BeFrugal and Capital One Shopping are separate cash back sites you can still join and compare before you buy: (<a [^>]*>Join BeFrugal</a>) or "
                          r"<a [^>]*>Join Capital One Shopping</a>\. Those are our referral links too;"),
               r"BeFrugal is a separate cash back site you can still join and compare before you buy: \1. That is our referral link too;")}}
# Which one first: said on pages that compare sites, while Rakuten's last day is ahead and that day is December 31 (since the evening of 12-28 it is March 31, 2027: no order presses any more). Each stands only while the page itself still says the other site's part (the second item).
KNOWN = " Whether Rakuten's goes on in January <a href=\"{base}when-does-the-rakuten-50-bonus-offer-end/\">is not confirmed</a>."
FIRST = {
    "does-topcashback-have-a-sign-up-bonus": ("Take Rakuten's $50 first: December 31 is the last day to join for it. TopCashback's $25 pages run to December 31, 2027.", "December 31, 2027"),
    "rakuten-vs-topcashback": ("Joining both? Rakuten first: December 31 is the last day to join for its $50. TopCashback's $25 pages run to December 31, 2027.", "December 31, 2027"),
    "befrugal-vs-rakuten": ("Joining both? Rakuten first: December 31 is the last day to join for its $50. BeFrugal's $10 names no last day.", "None stated"),
    "best-cash-back-site-2026": ("Joining more than one? Rakuten first: December 31 is the last day to join for its $50.", ""),
    "are-cash-back-sites-worth-it": ("Joining more than one? Rakuten first: December 31 is the last day to join for its $50.", ""),
}


def guard_jump(road, url):
    """The first lines of a /go/ page in GUARDED (build.py): it sends on a person who comes from a page of ours. Somebody who opens the address by itself reads
    guard_page() first; a browser that hides where it comes from is let through at the second press, for ten minutes, so no reader goes round in a circle."""
    own = r"""var own=false;try{own=/(^|\.)itsworththefee\.com$/.test(new URL(document.referrer).hostname)}catch(z){}try{var t=+localStorage.getItem("wtf_guard")||0;if(Date.now()-t<6e5)own=true;else if(!own)localStorage.setItem("wtf_guard",Date.now())}catch(z){}"""
    return f"<script>{road}{own}if(own)location.replace({json.dumps(url)});else document.documentElement.className='stay'</script>\n"


def guard_page(page, name, base):
    """What an opening from outside sees: no address of the programme, only the way to our page with the terms and the button."""
    body = (f'<div class="go"><h1>Read what {html.escape(name)} asks for first</h1><p>This address works only from our page, which lists what a new member gets, what to do and by when.</p>'
            f'<a class="btn" href="{base}capital-one-shopping-sign-up-bonus/">Go to the offer</a></div>')
    page = re.sub(r'(?s)<div class="go">.*?</div>', lambda m: body, page, count=1)
    return page.replace("</style>", ".stay .go{opacity:1;animation:none}</style>", 1)


def _terms():
    """(amount, purchases, days) as Rakuten's page was last read: December's until January is read."""
    s = next_terms.state()
    return (s["now"], s["spend"], s["days"]) if s else ("$50", "$50", 90)


_BOX = re.compile(r'<p class="minicta"><span>(Referral link: we earn if you sign up\.) ((?:(?!</p>).)*?)</span> (<a [^>]*data-go="rakuten" data-pos="top"[^>]*>[^<]*</a>)</p>', re.S)


def _like(b):
    """The finished page whose Rakuten box and tip are copied: a store that shows cash back today, so that nothing in them speaks of a store without."""
    for slug in (*LIKES, *sorted(p.parent.name for p in b.OUT.glob("rakuten-*-cash-back-how-it-works/index.html"))):
        f = b.OUT / slug / "index.html"
        page = f.read_text() if f.exists() else ""
        if _BOX.search(page) and "Not with an order at" not in page:
            return page
    raise SystemExit("extras_paused.py: no store page has Rakuten's box to copy; the pages about the paused program would stand without a button. Nothing is built.")


def _open_box(b):
    """Rakuten's own box from a store page: first why it stands here, then the button, then the dated terms. In January too, without a last day until Rakuten names one."""
    m = _BOX.search(_like(b))
    (now, spend, days), last = _terms(), next_terms.join_by()
    why = (f"<strong>What you can start here today: Rakuten's {now}.{f' The last day to join for it is {last}.' if last else ''}</strong> Rakuten is another free cash back site. It pays by check "
           f"or PayPal, not in gift cards, and needs no browser extension. It asks for more: {spend} of qualifying orders within {days} days, not $10.")
    return (f'<p class="minicta"><span>{why} {m.group(1)}</span> {m.group(3).replace(chr(34) + "top" + chr(34), chr(34) + "paused" + chr(34))} '
            f'<span style="flex-basis:100%">{m.group(2)}</span></p>')


def _open_tip(b):
    """What brings Rakuten's $50, word for word as it stands under its button on that store page."""
    m = re.search(r'<p class="fine firstorder">.*?</p>', _like(b), re.S)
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


def _who(page):
    """Who the buttons belong to: only Rakuten's are left (12-28, a reader's remark). The text copies for assistants (index.md, llms-full.txt) said it wrong until December 29."""
    page = page.replace("this site's own referral links for Rakuten, BeFrugal and Capital One Shopping", "this site's own referral links for Rakuten and BeFrugal")   # the Honey page, 12-30
    return re.sub(r"The buttons on this page are this site's own referral links for (?:Rakuten and Capital One Shopping|Capital One Shopping and Rakuten)(?:, the two programs compared with TopCashback below)?(?=[:;])",
                  "The Rakuten buttons on this page are this site's own referral links", page)


def _own_words(page, name, rakuten):
    """Two sentences about "the button on this page": on the screen since December 28, in the text copies since December 30 (assistants read there of a button that is off)."""
    if rakuten:
        now = _terms()[0]
        page = re.sub(rf"The button on this page is this site's own referral link[;.] [Ii]f you join through it and qualify, the person who runs this site also gets (?:\$\d+ in )?{name} rewards\."
                      r"(?: The offer is for first-time users(?: only|; it does nothing for anyone who has had an account before)\.)?",
                      f"The button on this page is this site's own Rakuten referral link. If you join through it and qualify, the person who runs this site also gets a {now} bonus from Rakuten. "
                      f"Our {name} link is off.", page)
    page = page.replace("On this page that link is the \"Join Capital One Shopping\" button under the short answer and again at the end; it opens Capital One Shopping's own offer page, where the account is created.",
                        "Our own link is off since December 28, 2026, so use the link of a member you know. It opens Capital One Shopping's own offer page, where the account is created.")
    return page


def _copies(b, slugs, name, day):
    """The text copies of the pages whose button went off: the same words as on the page, and one line at the end that the link is paused."""
    n, swaps = 0, []
    for slug in slugs:
        f = b.OUT / slug / "index.md"
        old = f.read_text() if slug and f.exists() else ""
        if name not in old:
            continue
        page = b.OUT / slug / "index.html"
        new = _own_words(_who(old), name, page.exists() and 'data-go="rakuten"' in page.read_text())
        swaps += [(x, y) for x, y in zip(_who(old).split("\n"), new.split("\n")) if x != y]
        f.write_text(new.rstrip("\n") + f"\n\nThis site's own {name} link is off since {day}.\n")
        n += 1
    f = b.OUT / "llms-full.txt"
    if n and f.exists():
        full = _who(f.read_text())
        for x, y in swaps:
            full = full.replace(x, y) if len(x) > 60 else full
        f.write_text(full)
    return n


def _no_buttons(page, key, name, slug):
    """No button to the paused link: its boxes keep the program's terms, and sentences about the button name the link that is there."""
    button = re.compile(rf' ?<a class="btn[^"]*"[^>]*data-go="{key}"[^>]*>[^<]*</a>')

    def card(m):      # the program's own box at the foot
        c = re.sub(rf'<p>{button.pattern}</p>(?:<p class="fine">This is our referral link\.(?:(?!</p>).)*</p>)?', "", m.group(0), flags=re.S)
        return c.replace('<p class="eyebrow">Referral link</p>', '<p class="eyebrow">Paused</p>', 1) if c != m.group(0) else c

    def small(m):
        p, gos = m.group(0), re.findall(r'data-go="([a-z]+)"', m.group(0))
        if key not in gos:
            return p
        if "needs" in m.group(1) or "quickjoin" in m.group(1):
            return "" if set(gos) == {key} else p
        if set(gos) != {key}:
            p = re.sub(SAID[key]["top"], "", p, flags=re.S)
        p = button.sub("", p)
        left = len(re.findall("data-go=", p))
        return p.replace("Referral links: we earn", "Referral link: we earn") if left == 1 else p if left else p.replace("Referral link: we earn if you sign up. ", "")

    page = re.sub(rf'<div class="cta">(?:(?!</div>).)*<h3>{name}</h3>(?:(?!</div>).)*</div>', card, page, flags=re.S)
    page = re.sub(r'<p class="((?:minicta|needs)[^"]*)">(?:(?!</p>).)*</p>', small, page, flags=re.S)
    if slug in OWNERS or slug == "other-cash-back-sites":      # its steps make no sense without the button
        page = re.sub(r'<p class="fine firstorder costip">.*?</p>', "", page, count=1, flags=re.S)
    if slug in OWNERS:
        page = re.sub(r'(</div>)<p class="offnow"[^>]*>(?:(?!</p>).)*</p>', r"\1", page, count=1, flags=re.S)
        page = page.replace("The buttons on this page are this site's own referral links for two other cash back programs, Capital One Shopping and BeFrugal, which a Rakuten member can still join as a new member; "
                            "what each pays the person who runs this site is stated beside the button.",
                            "The button on this page is this site's own referral link for another cash back site, BeFrugal, which a Rakuten member can still join as a new member; "
                            "what it pays the person who runs this site is stated beside the button.")
    return _own_words(_who(page), name, 'data-go="rakuten"' in page)


def place(paused):
    b, n, led, first, gone = x._b(), 0, 0, 0, 0
    today = datetime.date.today().isoformat()
    box = _open_box(b) if paused else ""
    tip = _open_tip(b) if box else ""
    for key, day in paused.items():
        name = b.LINKS[key]["name"]
        # 2027-01-01: on pages about other sites the words "a problem with sign-ups", in bold, sent a careful first reader away from the two whose buttons work. The reason stands on this program's own pages (below)
        note = (f'<p class="offnow">{b.esc(name)}: our own link is off since {day}, so there is no button for it here. '
                'Its new-member reward comes through a member\'s link: if you know a member, ask for theirs before you open an account.</p>')   # 12-28: a reader was left without a next step

        def own(page):      # on a page about this program alone: what is off, and how a reader still gets the reward
            r = re.search(r"When checked on ([A-Z][a-z]+ \d+, \d{4}), its offer terms gave (\$\d+)", page)
            return (f'<p class="offnow"><strong>Our {b.esc(name)} link is off since {day}</strong>, while we check a problem with sign-ups. The {r.group(2)} comes through a member\'s link, as read on '
                    f"{r.group(1)}. If you know a member, ask for theirs before you open an account: the offer is for first accounts only, and we found no amount stated for joining without a link.</p>") if r else note
        off = []
        for f in [b.OUT / "index.html", *b.OUT.glob("*/index.html")]:
            page = f.read_text()
            if f'data-go="{key}"' not in page:
                continue
            off.append(f.parent.name if f.parent != b.OUT else "")
            slug, out, had = f.parent.name, 0, page.count(f'href="{b.BASE}go/{key}/"')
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
                    page, out, done = page[:quick.start()] + (own(page) if NO_BUTTONS else note) + box + rest, 1, True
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
            if shared:   # both tips stand under the button that is there, so the steps for that one come first (12-28)
                page = re.sub(r'(<p class="fine firstorder costip">(?:(?!</p>).)*</p>(?:<script>(?:(?!</script>).)*</script>)?)(\s*)(<p class="fine firstorder">(?:(?!</p>).)*</p>(?:<script>(?:(?!</script>).)*</script>)?)', r"\3\2\1", page, count=1, flags=re.S)
            page = page.replace("This one is still open to you.", "This one is for you too, once our link is back.")
            if NO_BUTTONS:
                page = _no_buttons(page, key, name, slug)
                out = had - page.count(f'href="{b.BASE}go/{key}/"')
                gone += out
            if out:
                page = page.replace("</body>", f"<!--paused:{out}--></body>", 1)
            f.write_text(page)
            n += 1
        if NO_BUTTONS:
            _copies(b, off, name, day)
    if paused and box and next_terms.join_by() == "December 31":
        for slug, (words, holds) in FIRST.items():
            f = b.OUT / slug / "index.html"
            page = f.read_text() if f.exists() else ""
            m = re.search(r'(<p class="minicta quickjoin"><span>)<strong>[^<]*</strong>(?=[^<]*Rakuten: \$50 after)', page)
            if m and holds in page:
                rest = page[m.end():].replace(" (Rakuten's terms give December 31 as the last day to join on it)", "", 1)   # the words in front say it already
                f.write_text(page[:m.start()] + m.group(1) + f"<strong>{b.esc(words)}</strong>{KNOWN.format(base=b.BASE)}" + rest)
                first += 1
    return f"{n} pages say it before the press, {led} of them lead with the open offers alone; which one first on {first} comparing pages; {gone} buttons to it taken out" if paused else "nothing is paused"
