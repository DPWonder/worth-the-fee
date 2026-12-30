"""The sentence on the home page that leads to /paypal-honey-firefox-december-30-2026/ (owner 2026-12-26).

PayPal's Honey extension leaves Firefox on December 30, 2026. The sentence stands from December 26 to UNTIL and then goes by itself.
The page also carries our own bookmark button on a computer (since 12-29): somebody who lost an extension gets something that runs in Firefox at once. It stands under the first join button.
Undo: HOME_ON = False (home page), BUTTON_ON = False (bookmark button); the whole page: delete content/paypal-honey-firefox-december-30-2026.md."""
import html
import re

import extras_button

SLUG, UNTIL = "paypal-honey-firefox-december-30-2026", "2027-01-09"
HOME_ON = BUTTON_ON = True


def button(b):
    f = b.OUT / SLUG / "index.html"
    if not (BUTTON_ON and extras_button.ON and f.exists()):
        return "off"
    page = f.read_text()
    m = re.search(r'<p class="minicta quickjoin">.*?</p>', page, re.S)
    if not m or 'id="hb"' in page:
        return "LEFT OUT: no place for it"
    mark = html.escape(extras_button.MARK % (b.CANON if hasattr(b, "CANON") else "https://itsworththefee.com/", extras_button.SLUG), True)
    box = ('<style>#hb{margin:18px 0;padding:14px 16px;border:1px solid var(--line);border-radius:14px}#hb p{margin:0 0 10px}#hb p:last-child{margin:0}#hb .btn{background:var(--bg);color:var(--text);border:1px solid var(--text)}@media (max-width:760px),(hover:none) and (pointer:coarse){#hb{display:none}}</style>'
           '<div id="hb"><p><strong>Want a button in Firefox without another extension?</strong> Drag this one up to your bookmarks toolbar. Press it in a shop, and our page opens with what Rakuten and BeFrugal pay there today, for about 500 shops. It does not look for coupon codes. Some shops block it; then <a href="/cash-back-button/">look the shop up here</a>.</p>'
           f'<p><a class="btn small" id="hb-mark" href="{mark}" draggable="true" rel="nofollow" style="cursor:grab">Cash back here?</a></p>'
           '<p id="hb-how" role="status" hidden>Drag it instead of pressing it here. No bookmarks toolbar in sight? Press Ctrl+Shift+B, or Cmd+Shift+B on a Mac.</p></div>'
           '<script>(function(){var m=document.getElementById("hb-mark");m.addEventListener("click",function(e){e.preventDefault();document.getElementById("hb-how").hidden=false});'
           'm.addEventListener("dragend",function(){if(window.gtag)gtag("event","button_drag",{place:"honey"})})})()</script>')
    f.write_text(page[:m.end()] + box + page[m.end():])
    return "on the page"


def place(b):
    f, words = b.OUT / "index.html", "Used Honey in Firefox?"
    if not (HOME_ON and b.RATE_DAY <= UNTIL and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return "no"
    page = f.read_text()
    if words not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*Promo code in hand\?(?:(?!</p>).)*(?=</p>)', page, re.S)):
        f.write_text(page[:m.end()] + f' {words} <a href="{b.BASE}{SLUG}/" style="color:inherit">{"It ends there December 30" if b.RATE_DAY <= "2026-12-30" else "It ended there on December 30"}: what works instead</a>.' + page[m.end():])
        page = f.read_text()
    return "yes" if words in page else "no"
