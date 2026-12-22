"""What a shopper's own item earns, in the same view as the headline rate, on ONE comparison page (owner 2026-12-14).

Why: assistants already send people to /which-cash-back-site-pays-the-most-at-best-buy/ (Perplexity cited it on Dec 11, 12 and
13; ChatGPT landed 2 people on it on Dec 12, 17 seconds, no press; it came first for "which cash back site pays the most at
Best Buy today" in the council's live searches on 12-14), but its first screen held only the three headline rates; what a
Dell laptop, a TV or an iPad actually earns was lower down or one click away on the Rakuten Best Buy page. The shopper's
question is "I am buying THIS today, which site pays me", so the category lines and the items that earn nothing now sit
directly under the rate table, with the rate-alert box and one optional question: what are you buying.

build.py's article loop calls block(b, store) for the pages in SLUGS only (one page: this is one bet, read on its own) and
puts it at the top of the page body, directly under the short answer and the join buttons. md(store) gives the same facts
as markdown and is not wired in (the page's own text already lists the exclusions lower down).

Every figure is this site's own full reading of Rakuten's Best Buy page on the day in READ (the same reading as the table on
/rakuten-best-buy-cash-back-how-it-works/); nothing here is read by a machine each morning, so the block says its day plainly
and is re-dated by hand when that page is read again. BeFrugal's and Capital One Shopping's category lists have not been
read by this site and the block says so.

The alert is the site's existing one (build.alert_box's form, same Apps Script, double opt-in): one email when Rakuten's
HEADLINE rate at the store rises. The category question is optional and is recorded with the request (the form's "src"
field, e.g. "cat:dell-laptop"; the site script's own "src", the referrer, comes second and is ignored by the Apps Script)
and as a GA event "alert_category". It promises nothing more than that: a category gets its own daily reading only when
readers ask for it. Sign read on 2026-12-17: 2 category choices sent with an alert request. Undo: SLUGS = {}.

Owner 2026-12-22: the table still gave the reading typed by hand on December 12 (a Dell laptop 6%; it stood at 1% ten days later). Both sites' own lists are now read
with the morning's rates (tiers.py), so the rows below name the lines and build.item_list() fills them, with BeFrugal's beside them. A line gone from a list says so."""
from datetime import date

SLUGS = {"which-cash-back-site-pays-the-most-at-best-buy": "Best Buy"}
# (what you are buying, the line on Rakuten's list, BeFrugal's: a line of its list, "+" for its line of all other items, "-Laptops" for nothing while
# "Laptops" stands on its list of what earns nothing; the value recorded with an alert request)
ROWS = {"Best Buy": [
    ("HP printers, except laser", "HP Printers", "HP Printers", "hp-printer"),
    ("HP laser printers", "HP Laser Printers", "HP Printers", ""),
    ("Amazon tablets", "Amazon Tablets", "Amazon Tablets", "amazon-tablet"),
    ("Sonos headphones", "Sonos Headphones", "Sonos Headphones", "sonos"),
    ("Sony sound bars", "Sony Sound Bars", "Sony Sound Bars", "sony-soundbar"),
    ("Blink home security*", "Blink Home Security and Video", "Blink Home Security & Monitoring", "blink"),
    ("Dyson appliances", "Dyson Appliances", "Dyson Small Appliances, Health, Wellness & Personal Care", "dyson"),
    ("Ninja or Shark appliances", "Ninja Appliances", "Shark | Ninja Brand Small Appliances, Health, Wellness & Personal Care", "ninja-shark"),
    ("Dell laptops*", "Dell Laptops", "Dell Laptops", "dell-laptop"),
    ("LG laptops*", "LG Laptops", "LG Laptops", "lg-laptop"),
    ("Select Lenovo laptops*", "Select Lenovo Laptops", "-Laptops", "lenovo-laptop"),
    ("Acer laptops*", "Acer Laptops", "-Laptops", "acer-laptop"),
    ("LG TVs", "LG TVs", "+", "lg-tv"),
    ("Roku TVs", "Roku Brand TVs", "Roku Flat-Screen TVs", "roku-tv"),
    ("Samsung TVs", "Samsung TVs", "+", "samsung-tv"),
    ("Items neither list names, if not excluded", "All other items that are not excluded", "+", "other-category"),
]}
NOTHING = {"Best Buy": ("Apple products, game consoles, gift cards, services", "apple-console-giftcard", ("Apple", "Consoles", "Gift Cards", "Services"))}
STAR = {"Best Buy": "Both sites also name laptops in general among the items that earn nothing there, and Rakuten names security products, so these rates are not confirmed until the cash back posts."}
MORE = {"Best Buy": ("rakuten-best-buy-cash-back-how-it-works/", "Rakuten at Best Buy: every reading and the full exclusions")}


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def _table(b, store):
    """(day the lists were read, [(what, Rakuten's rate, BeFrugal's rate)]) or None when Rakuten's list was never read."""
    rk, bf = b.item_list("rakuten", store), b.item_list("befrugal", store)
    if store not in ROWS or not rk:
        return None
    gone = b.item_nothing(store)
    line = lambda got, hit: next((r for r, items in (got[1] if got else []) if any(hit(i) for i in items)), "not on its list")

    def befrugal(z):
        if z.startswith("-") and z[1:] in gone:
            return "nothing"
        return line(bf, lambda i: i.startswith("All other items")) if z[:1] in "+-" else line(bf, lambda i: i == z)
    rows = [(what, line(rk, lambda i: i == a), befrugal(z)) for what, a, z, _ in ROWS[store]]
    if store in NOTHING:
        rows.append((NOTHING[store][0], "nothing", "nothing" if all(x in gone for x in NOTHING[store][2]) else "see its terms"))
    return _long(rk[0]), rows


def block(b, store):
    got = _table(b, store)
    if not got:
        return ""
    e, (day, rows) = b.esc, got
    trs = "".join(f"<tr><td>{e(what)}</td><td>{e(a)}</td><td>{e(z)}</td></tr>" for what, a, z in rows)
    more = (f' <a href="{b.BASE}{MORE[store][0]}">{e(MORE[store][1])}</a>.' if store in MORE else "")
    form = ""
    url = getattr(b, "ALERTS_URL", "")
    if url:
        opts = "".join(f'<option value="cat:{e(v)}">{e(what.strip("*"))}</option>' for what, _, _, v in ROWS[store] if v)
        if store in NOTHING:
            opts += f'<option value="cat:{e(NOTHING[store][1])}">{e(NOTHING[store][0])}</option>'
        form = (f'<form class="minicta alertbox" data-alert action="{e(url)}" method="post">'
                f'<span><strong>Get one email when Rakuten\'s headline rate at {e(store)} goes up.</strong> '
                f'We read it every morning. One email per rise, nothing else; stop it in one press.</span>'
                f'<input type="hidden" name="store" value="{e(store)}">'
                f'<input type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true" class="hp">'
                f'<select name="src" style="flex:1 1 200px;max-width:100%;font:inherit;padding:8px 10px;border:1px solid var(--line);border-radius:8px" aria-label="What are you buying at {e(store)}? (optional)" '
                f"onchange=\"if(window.gtag&&this.value)gtag('event','alert_category',{{category:this.value,page_path:location.pathname}})\">"
                f'<option value="">What are you buying? (optional)</option>{opts}'
                f'<option value="cat:something-else">Something else</option></select>'
                f'<input type="email" name="email" required placeholder="you@example.com" aria-label="Your email">'
                f'<button class="btn small" type="submit">Email me when it rises</button>'
                f'<span class="alertok" hidden>Check your inbox and press Confirm in our email to start the alert.</span></form>'
                f'<p class="note">The alert is for the headline rate. Your answer to "what are you buying" is kept with your request.</p>')
    return (f'<h2>What your item earns at {e(store)}, and what earns nothing</h2>'
            f'<p>A headline that begins with "up to" is the top line of a list. These are lines from both sites\' own lists for {e(store)}, read {e(day)}:</p>'
            f'<div class="tablewrap"><table><thead><tr><th>What you are buying</th><th>Rakuten</th><th>BeFrugal</th>'
            f'</tr></thead><tbody>{trs}</tbody></table></div>'
            f'<p>* {e(STAR[store])} Capital One Shopping\'s list is not read by this site. The list a site shows on the day you buy is the one that counts.{more}</p>'
            f'{form}')


def md(store):
    import build as b
    got = _table(b, store)
    if not got:
        return ""
    return (f"## What your item earns at {store}, and what earns nothing\n\nLines from both sites' own lists for {store}, read {got[0]}:\n\n"
            f"| What you are buying | Rakuten | BeFrugal |\n|---|---|---|\n" + "".join(f"| {what} | {a} | {z} |\n" for what, a, z in got[1]) + f"\n* {STAR.get(store, '')}\n\n")
