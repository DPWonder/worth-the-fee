"""The pages about joining Rakuten show the offer and its button on the first phone screen (owner 2026-12-29).

Measured that morning on a phone 390 by 664: the first button ended 995 to 1,222 pixels down, behind the whole short answer. On the Amex page, where it stands at 612 since
December 23, more people pressed in the week after than in the week before. The short offer box ("New here?") that build.py's quick_join puts under the answer moves above it, in the
browser only: in the page's own text it stays where it was, so what assistants and search engines read first is unchanged, and no word is new. A press there is counted as
position "first". Nothing moves while the box names a paused link. Undo: ON = False (the January page then loses its short box as well)."""
import re

import extras_storeorder
import extras_tools as x

ON = True
# only pages whose reader came for this bonus; the comparing page is left out: there the answer names a larger bonus than ours, so the answer comes first
PAGES = ("rakuten-referral-link-december-2026", "rakuten-sign-up-bonus-december-2026", "rakuten-sign-up-bonus-january-2027", "is-the-rakuten-50-bonus-real",
         "rakuten-50-bonus-how-it-works", "when-does-the-rakuten-50-bonus-offer-end", "rakuten-refer-a-friend-what-both-people-get")
LATER = {"does-topcashback-have-a-sign-up-bonus": "2027-01-01", "rakuten-rate-history": "2027-01-04"}   # their tests (E127, E128) count until the day before; from then on the box stands above the answer there too
DUE = tuple(p for p, d in LATER.items() if x.date.today().isoformat() >= d) if ON else ()
NEEDS_BOX = DUE + (("rakuten-sign-up-bonus-january-2027",) if ON else ()) + (tuple(extras_storeorder.PRODUCTS) if extras_storeorder.ON else ())   # its own button is near enough to the answer for quick_join, but 1,379 pixels down a phone
MOVE = ("<script>(function(){var q=document.querySelector('.quickjoin'),a=document.querySelector('.answer');if(!q||!a)return;a.parentNode.insertBefore(q,a);"
        "q.style.margin='0 0 18px';var b=q.querySelector('a[data-go]');if(b)b.setAttribute('data-pos','first')})()</script>")
# owner 2026-12-29, 6:35 PM: the same for BeFrugal, on the three pages for somebody who wants to join it (its button ended 1,010 to 1,164 pixels down). Its own box moves up, no word
# is new. Not on befrugal-vs-rakuten: in a test until January 4. Undo: BEFRUGAL = ()
BEFRUGAL = ("befrugal-referral-link-december-2026", "befrugal-sign-up-bonus-how-it-works", "befrugal-referral-link-vs-signing-up-directly")
MOVE_BF = ("<script>(function(){var a=document.querySelector('.answer'),b=document.querySelector('.minicta a[data-go=\"befrugal\"][data-pos=\"top\"]');if(!a||!b)return;"
           "var q=b.parentNode;a.parentNode.insertBefore(q,a);q.style.margin='0 0 18px';b.setAttribute('data-pos','first')})()</script>")
BF_BOX = re.compile(r'<p class="minicta"><span>Referral link: we earn if you sign up\. BeFrugal (?:(?!</p>).)*data-go="befrugal" data-pos="top"(?:(?!</p>).)*</p>', re.S)
BOX = re.compile(r'(<div class="answer">.*?</div>)(<p class="minicta quickjoin">(?:(?!</p>).)*</p>)', re.S)


def place():
    if not ON:
        return "off"
    b, n, left = x._b(), 0, []
    for slug in PAGES + DUE:
        f = b.OUT / slug / "index.html"
        page = f.read_text() if f.exists() else ""
        m = BOX.search(page)
        if not m or MOVE in page or re.findall(r'data-go="([a-z]+)"', m.group(2)) != ["rakuten"]:
            left.append(slug)
            continue
        f.write_text(page[:m.end()] + MOVE + page[m.end():])
        n += 1
    for slug in BEFRUGAL:
        f = b.OUT / slug / "index.html"
        page = f.read_text() if f.exists() else ""
        m = BF_BOX.search(page)
        if not m or MOVE_BF in page or 'class="answer"' not in page[:m.start()]:
            left.append(slug)
            continue
        f.write_text(page[:m.end()] + MOVE_BF + page[m.end():])
        n += 1
    return f"{n} pages" + (f", not found on {', '.join(left)}" if left else "")
