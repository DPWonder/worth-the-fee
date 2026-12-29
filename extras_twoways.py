"""The two pages people open to join Capital One Shopping, while our link there is off: the choice first (owner 2026-12-28).

A reader comes for that link and reads 900 pixels before the page says what they can do now. Above the short answer, in the browser only, stand two ways: ask a member you know,
or start with Rakuten. In the page's own text it stands after the short answer, so what assistants read first stays as it is. Amounts and days come from the page itself and from
Rakuten's last reading; when one is missing, nothing is added. It leaves with the pause, and on the day Rakuten's offer has no known last day ahead. Undo: ON = False."""
import re

import extras_paused
import extras_tools as x
import next_terms

ON = True
SLUGS = ("capital-one-shopping-referral-link-december-2026", "capital-one-shopping-sign-up-bonus")
STYLE = ('<style>.two{margin:0 0 18px;padding:14px 16px;border:1px solid #cfd6e4;border-radius:12px;background:#fff}.two p{margin:0 0 10px;font-size:16px;line-height:1.45}'
         '.two .btn{display:block;text-align:center;margin:0}@media(min-width:760px){.two .btn{display:inline-block}}</style>')
MOVE = "<script>(function(){var t=document.querySelector('.two'),a=document.querySelector('.answer');if(t&&a)a.parentNode.insertBefore(t,a)})()</script>"


def _last():
    """Rakuten's last day to join while it is ahead or today, else ''."""
    return next_terms.join_by()


def place(paused):
    b, n, last = x._b(), 0, _last()
    if not (ON and last and "capitaloneshopping" in paused):
        return "off"
    now, spend, days = extras_paused._terms()
    for slug in SLUGS:
        f = b.OUT / slug / "index.html"
        page = f.read_text() if f.exists() else ""
        usd = re.search(r'<p class="offnow">.*?The (\$\d+) comes through a member\'s link', page, re.S)
        buy = re.search(r"spends at least (\$\d+) within (\d+) days of installing it", page)
        go = re.search(r'<a class="btn small"[^>]*data-go="rakuten" data-pos="paused"[^>]*>[^<]*</a>', page)
        end = re.search(r'<div class="answer">.*?</div>', page, re.S)
        if not (usd and buy and go and end) or 'class="two"' in page:
            continue
        box = (f'<div class="two"><p><strong>You know a Capital One Shopping member?</strong> Ask for their link. It brings {usd.group(1)} in rewards that you exchange for gift cards, once you add the browser extension and spend {buy.group(1)}. '
               f"Our own link is off for now.</p><p><strong>You don't?</strong> Rakuten, another free cash back site, pays a {now} bonus by check or PayPal. For it you need {spend} of qualifying orders within {days} days of joining. "
               f"Last day to join for it: {last}. Referral link: we earn if you sign up.</p>{go.group(0).replace('btn small', 'btn').replace('paused', 'two')}</div>")
        # the box further down says the same again: there only Rakuten's terms stay (12-28, a reader's remark)
        low = re.sub(r"<strong>What you can start here today: Rakuten's.*?</strong> Rakuten is another free cash back site\..*?not \$10\.", f"<strong>Rakuten's {now}, the terms in full.</strong>", page[end.end():], count=1, flags=re.S)
        f.write_text(page[:end.end()] + STYLE + box + MOVE + low)
        n += 1
    return f"{n} pages"
