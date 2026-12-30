"""The bonuses at a glance, on the screen of the page that compares them (owner 2026-12-29).

Somebody who comes to compare met one paragraph of twelve lines on a phone; the table that compares stood seven screens down and nobody pressed anything. This puts five short rows,
largest first, above the short answer: bonus, what it takes, last day, and a button where we have a link that works. In the browser only: title, heading, short answer and every other
word of the page's own text stay as they are, so what assistants and search engines read first is unchanged.
Every row is checked against the page's own table: when a figure there changes and the row here does not say the same, the whole thing is left out and the build says so.
Button position "glance". Undo: ON = False."""
import html
import json
import re

import extras_tools as x
import next_terms

ON = True
PAGE = "cash-back-sign-up-bonuses-compared"
OFFERS = True
STYLE = ('<style>#glance{margin:0 0 20px;padding:4px 16px 10px;border:1px solid var(--line);border-radius:14px;font-size:.95rem;line-height:1.45}#glance ul{list-style:none;margin:0;padding:0}'
           '#glance li{margin:0;padding:10px 0;border-bottom:1px solid var(--line)}#glance span{display:block}#glance .btn{margin:8px 0 2px}#glance p{margin:10px 0 0;font-size:.86em}</style>')


def rows(b, s):
    """(program, what must stand in its row of the page's table, bonus, what it takes, button)"""
    down = getattr(b, "LINK_DOWN", {})
    paused = " Our link is paused: a member can send you theirs." if "capitaloneshopping" in down else ""
    return [
        ("Capital One Shopping", ("$80 in Shopping Rewards", "within 7 days", "$10 spent within 30 days"), "$80 for gift cards", f"Install its browser extension within 7 days, on a device that never had it, and spend $10 within 30.{paused}", ""),
        ("Rakuten", (s["now"], f"spend {s['spend']} on qualifying", s["window"], s["last"]), f"{s['now']} in cash", f"Spend {s['spend']} on orders that earn cash back within {s['window']} of joining. Last day to join: {s['last']}.", "" if "rakuten" in down else "rakuten"),
        ("TopCashback", ("$25 on two of its own partner join pages", "earn $10 in cash back"), "$25, not through a member", "Only from a TopCashback page that shows it, after $10 of cash back. We have no link there.", ""),
        ("BeFrugal", ("$10", "earn $10 in cash back", "the general join form says $20"), "$10", "After you have earned $10 in cash back. Its general join form says $20.", "" if "befrugal" in down else "befrugal"),
        ("Fetch", ("2,000 points", "before your first receipt", "3,000-point minimum"), "about 2,000 points", "For a first receipt with a member's code. Most rewards start at 3,000 points.", ""),
    ]


def offers_page(b, s):
    """/offers/, the yellow word in the menu of every page: 12 people opened it in 38 days, ten did not scroll, and its first button ended 1,015 pixels down a phone behind two paragraphs of
    links (owner 2026-12-29, a try for December 30). The two cash back offers stand in short above those paragraphs, on the screen only; the boxes further down stay as they are and
    every figure here must stand in them. Position "offers". Undo: OFFERS = False."""
    f, down = b.OUT / "offers/index.html", getattr(b, "LINK_DOWN", {})
    page = f.read_text() if OFFERS and f.exists() else ""
    m = re.search(r'<p class="disclosure">.*?</p>', page, re.S)
    if not m:
        return "none on /offers/"
    said = {h: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))) for h, t in re.findall(r'<div class="cta"><p class="eyebrow">Referral link</p><h3>([^<]+)</h3>(.*?)</div>', page, re.S)}
    out = ""
    for name, go, need, bonus, takes in (
            ("Rakuten", "rakuten", (f"a {s['now']} bonus", f"spend {s['spend']} on qualifying", s["window"], s["last"]), f"{s['now']} in cash",
             f"Spend {s['spend']} on orders that earn cash back within {s['window']} of joining. Last day to join: {s['last']}."),
            ("BeFrugal", "befrugal", ("$10 sign-up bonus once they earn $10 in cash back",), "$10", "After you have earned $10 in cash back.")):
        missing = [n for n in need if n not in said.get(name, "")]
        if missing:
            return f"LEFT OUT on /offers/: the box of {name} says something else ({missing[0]})"
        if go not in down:
            out += (f'<li><strong>{name}: {html.escape(bonus)}</strong><span>{html.escape(takes)}</span>'
                    f'<a class="btn small" rel="sponsored nofollow" data-go="{go}" data-pos="offers" href="{b.BASE}go/{go}/">Join {name}</a></li>')
    if not out:
        return "none on /offers/"
    box = STYLE + f"<ul>{out}</ul><p>Both are free to join. Card and bank offers, and every condition, are further down.</p>"
    script = ("<script>(function(){var a=document.querySelector('main .disclosure');if(!a)return;var g=document.createElement('div');g.id='glance';g.innerHTML=" + json.dumps(box).replace("</", "<\\/")
              + ";a.parentNode.insertBefore(g,a.nextSibling)})()</script>")
    f.write_text(page[:m.end()] + script + page[m.end():])
    return "2 on /offers/"


def place():
    return f"{compare_page()}, {offers_page(x._b(), next_terms.state()) if next_terms.state() and next_terms.state()['open'] else 'none on /offers/'}"


def compare_page():
    b, s = x._b(), next_terms.state()
    f = b.OUT / PAGE / "index.html"
    if not (ON and s and s["open"] and f.exists()):
        return "off"
    page = f.read_text()
    said = {}
    for tr in re.findall(r"<tr.*?</tr>", page, re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<t[hd].*?</t[hd]>", tr, re.S)]
        if len(cells) == 5 and cells[4] and "What you have to do" not in cells and not re.fullmatch(r"[\w.]+\.com", cells[4]):
            said[cells[0]] = " | ".join(cells[1:])
    out = ""
    for name, need, bonus, takes, go in rows(b, s):
        missing = [n for n in need if n not in said.get(name, "")]
        if missing:
            return f"LEFT OUT: the page's table says something else about {name} ({missing[0]})"
        button = f'<a class="btn small" rel="sponsored nofollow" data-go="{go}" data-pos="glance" href="/go/{go}/">Join {name}</a>' if go else ""
        out += f'<li><strong>{name}: {html.escape(bonus)}</strong><span>{html.escape(takes)}</span>{button}</li>'
    box = (STYLE +
           f"<ul>{out}</ul><p>Largest first. The table below has every condition and the day each was read. Referral links: we earn if you sign up.</p>")
    script = ("<script>(function(){var a=document.querySelector('.answer');if(!a)return;var g=document.createElement('div');g.id='glance';g.innerHTML=" + json.dumps(box).replace("</", "<\\/")
              + ";a.parentNode.insertBefore(g,a)})()</script>")
    m = re.search(r'<div class="answer">.*?</div>', page, re.S)
    if not m:
        return "LEFT OUT: no short answer on the page"
    f.write_text(page[:m.end()] + script + page[m.end():])
    return "5 rows on the comparing page"
