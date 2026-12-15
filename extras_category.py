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
readers ask for it. Sign read on 2026-12-17: 2 category choices sent with an alert request. Undo: SLUGS = {}."""
from datetime import date

SLUGS = {"which-cash-back-site-pays-the-most-at-best-buy": "Best Buy"}
READ = {"Best Buy": "2026-12-12"}
# (what you are buying, what Rakuten's Best Buy page listed for it on READ, value recorded with an alert request)
ROWS = {"Best Buy": [
    ("Sonos headphones, an HP printer or a Sony sound bar", "7.5%", "sonos-hp-sony-soundbar"),
    ("A Dell laptop", "6% on the rate list; laptops are also on the excluded list, so not confirmed", "dell-laptop"),
    ("Blink home security", "6%", "blink"),
    ("An Acer laptop or a Dyson appliance", "5% on the rate list; for a laptop not confirmed (laptops are also on the excluded list)", "acer-dyson"),
    ("Ring", "3%", "ring"),
    ("A TCL TV", "2%", "tcl-tv"),
    ("Ninja or Shark", "2%", "ninja-shark"),
    ("A GE or GE Profile appliance", "1.5%", "ge-appliance"),
    ("Most other categories", "1%", "other-category"),
    ("An Apple product, a game console, a gift card, a service or a warranty", "Nothing", "apple-console-giftcard"),
]}
MORE = {"Best Buy": ("rakuten-best-buy-cash-back-how-it-works/", "Rakuten at Best Buy: every reading and the full exclusions")}


def _long(d):
    return date.fromisoformat(d).strftime("%B %-d, %Y")


def block(b, store):
    if store not in ROWS:
        return ""
    e, day = b.esc, _long(READ[store])
    rows = "".join(f"<tr><td>{e(what)}</td><td>{e(rate)}</td></tr>" for what, rate, _ in ROWS[store])
    more = (f' <a href="{b.BASE}{MORE[store][0]}">{e(MORE[store][1])}</a>.' if store in MORE else "")
    form = ""
    url = getattr(b, "ALERTS_URL", "")
    if url:
        opts = "".join(f'<option value="cat:{e(v)}">{e(what)}</option>' for what, _, v in ROWS[store])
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
                f'<p class="note">The alert is for the headline rate. Your answer to "what are you buying" is kept with your request, '
                f'and a line gets its own daily reading when readers ask for it.</p>')
    return (f'<h2>What your item earns at {e(store)}, and what earns nothing</h2>'
            f'<p>A headline that begins with "up to" is the top line of a list. This is the list on Rakuten\'s {e(store)} page as this site '
            f'read it in full on {e(day)}, when the headline was up to 7.5%:</p>'
            f'<div class="tablewrap"><table><thead><tr><th>What you are buying</th><th>Rakuten at {e(store)}, read {e(date.fromisoformat(READ[store]).strftime("%b %-d"))}</th>'
            f'</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p>BeFrugal and Capital One Shopping publish their own lists for {e(store)}; this site has not read them, so their headline '
            f'may not be the rate on your item either. Laptops and desktops are on Rakuten\'s excluded list as well as its rate list, so a laptop\'s rate is not confirmed until the cash back posts. The list a site shows on the day you buy is the one that counts.{more}</p>'
            f'{form}')


def md(store):
    if store not in ROWS:
        return ""
    return (f"## What your item earns at {store}, and what earns nothing\n\nRakuten's {store} page as read in full on {READ[store]} "
            f"(headline up to 7.5% that day):\n\n| What you are buying | Rakuten at {store} |\n|---|---|\n"
            + "".join(f"| {what} | {rate} |\n" for what, rate, _ in ROWS[store])
            + f"\nBeFrugal's and Capital One Shopping's category lists for {store} have not been read by this site.\n\n")
