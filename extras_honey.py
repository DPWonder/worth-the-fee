"""The sentence on the home page that leads to /paypal-honey-firefox-december-30-2026/ (owner 2026-12-26).

PayPal's Honey extension leaves Firefox on December 30, 2026. The sentence stands from December 26 to UNTIL and then goes by itself.
Undo: HOME_ON = False; the whole page: delete content/paypal-honey-firefox-december-30-2026.md."""
import re

SLUG, UNTIL = "paypal-honey-firefox-december-30-2026", "2027-01-09"
HOME_ON = True


def place(b):
    f, words = b.OUT / "index.html", "Used Honey in Firefox?"
    if not (HOME_ON and b.RATE_DAY <= UNTIL and f.exists() and (b.OUT / SLUG / "index.html").exists()):
        return "no"
    page = f.read_text()
    if words not in page and (m := re.search(r'<p class="lede"[^>]*>(?:(?!</p>).)*Promo code in hand\?(?:(?!</p>).)*(?=</p>)', page, re.S)):
        f.write_text(page[:m.end()] + f' {words} <a href="{b.BASE}{SLUG}/" style="color:inherit">{"It ends there December 30" if b.RATE_DAY <= "2026-12-30" else "It ended there on December 30"}: what works instead</a>.' + page[m.end():])
        page = f.read_text()
    return "yes" if words in page else "no"
