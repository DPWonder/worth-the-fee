"""Store search on every page, and "My stores": a private list a visitor keeps in their own browser.

build.py calls three things here and nothing else:
  header_html(path)        in layout(): the search box in the site header and the script tag
  watch_hook(content)      in store_page(): the place for the "Watch this store" button on a generated store page
  write_pages(build)       in build(): data/search.json, find.js, the /my-stores/ page and the search box on the home page

Everything is built from the readings build.py already holds (STORE_INDEX, STORE_HISTORY, page_slug, bf_reading).
No referral link, no cookie and no outside request is added by any of it."""
import hashlib
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
JS_FILE = ROOT / "extras_search.js"
MY_PATH = "my-stores/"
ICON = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
        'stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.6-3.6"/></svg>')
# The first script on /my-stores/: the saved list arrives in the address after "#". It is taken out of the address before
# the analytics script further down the page counts the visit, so the list is never part of what that script sends.
# find.js puts it back once analytics is switched off for the rest of that page view.
HASH_FIRST = ("<script>window.wtfHash=location.hash;try{if(location.hash)history.replaceState(null,'',location.pathname)}"
              "catch(e){}</script>")
_cache = {}


def _b():
    """build.py as it is running: the script itself when it was started as `python build.py`, else the imported module."""
    m = sys.modules.get("__main__")
    if m is not None and hasattr(m, "STORE_INDEX") and hasattr(m, "layout"):
        return m
    import build
    return build


def store_id(name):
    """'Best Buy' -> 'best-buy', 'Dick's Sporting Goods' -> 'dicks-sporting-goods': the short name used in the saved list."""
    t = name.lower().replace("&", " and ").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def stores():
    """[[id, store name, page address, Rakuten rate today or '', BeFrugal rate today or ''], ...] sorted by name, and the
    day of the newest reading. A store's Rakuten rate is given only when it was read on that newest day."""
    if "stores" in _cache:
        return _cache["stores"]
    b = _b()
    days = [h[-1][0] for h in b.STORE_HISTORY.values() if h]
    newest = max(days) if days else ""
    rows, used = [], set()
    for name in sorted(b.STORE_INDEX, key=str.lower):
        _slug, key, _addr = b.STORE_INDEX[name]
        h = b.STORE_HISTORY.get(key) or []
        if not h:
            continue
        sid = store_id(name)
        if not sid or sid in used:
            continue
        used.add(sid)
        sl = b.page_slug(name)
        rows.append([sid, name, b.BASE + (sl + "/" if sl else b.RATES_TODAY),
                     h[-1][1] if h[-1][0] == newest else "", b.bf_reading(name, newest) or ""])
    _cache["stores"] = (rows, newest)
    return _cache["stores"]


def _watchable():
    """page slug -> (id, store name) for every page that is about exactly one store."""
    if "watch" not in _cache:
        b = _b()
        count = {}
        for sid, name, addr, _rk, _bf in stores()[0]:
            sl = b.page_slug(name)
            if sl:
                count.setdefault(sl, []).append((sid, name))
        _cache["watch"] = {sl: v[0] for sl, v in count.items() if len(v) == 1}
    return _cache["watch"]


def _js_tag():
    if "tag" not in _cache:
        v = hashlib.sha1(_b().served(JS_FILE.read_text()).encode()).hexdigest()[:8] if JS_FILE.exists() else "0"
        _cache["tag"] = f'<script defer src="{_b().BASE}find.js?v={v}"></script>'
    return _cache["tag"]


def box_html(uid, label, placeholder, big=False, add=False):
    """One search box. The list of stores is fetched by find.js the first time the box is used."""
    e = html.escape
    # the search list ends with a link to My stores, except on that page's own box
    mine = "" if add else f'<a class="findmy" href="{_b().BASE}{MY_PATH}">My stores: keep a list of stores</a>'
    opener = "" if big else (f'<button type="button" class="findopen" aria-label="{e(label)}" aria-expanded="false" '
                             f'aria-controls="{uid}">{ICON}</button>')
    return (f'<div class="find{" big" if big else ""}"{" data-add" if add else ""}>{opener}<div class="findbox">'
            f'<label class="{"findlabel" if big else "vh"}" for="{uid}">{e(label)}</label>'
            f'<input id="{uid}" type="text" inputmode="search" enterkeyhint="go" autocomplete="off" autocapitalize="off" '
            f'spellcheck="false" placeholder="{e(placeholder)}" role="combobox" aria-expanded="false" '
            f'aria-controls="{uid}-l" aria-autocomplete="list">'
            f'<div class="findpanel" hidden><ul id="{uid}-l" role="listbox" aria-label="Stores"></ul>'
            f'<p class="findmsg" role="status"></p>{mine}</div></div></div>')


def header_html(path):
    """For layout(): the search box in the header, the link to My stores (shown by find.js once the visitor has saved a
    store), and the script. On a page about one store it also names that store for the "Watch this store" button."""
    try:
        b = _b()
        w = _watchable().get(path.strip("/"))
        watch = f' data-watch="{html.escape(w[0])}" data-name="{html.escape(w[1])}"' if w else ""
        return (f'<div class="findwrap"{watch}>{box_html("find-h", "Find a store's cash back rate", "Find a store")}'
                f'<a class="mylink" href="{b.BASE}{MY_PATH}" hidden><span aria-hidden="true">&#9733;</span>'
                f'<span class="myt"> My stores</span></a></div>{_js_tag()}')
    except Exception:
        return ""


def watch_hook(content):
    """For store_page(): put the empty place for the "Watch this store" button at the end of the page's first "meta" line.
    find.js fills it. The content comes back unchanged if the line is not there."""
    try:
        m = re.search(r'<p class="meta">.*?</p>', content, re.S)
        if not m:
            return content
        return content[:m.end() - 4] + '<span class="watch"></span>' + content[m.end() - 4:]
    except Exception:
        return content


def _my_page(b):
    rows, _newest = stores()
    n = len(rows)
    body = f"""
<p class="lede">Keep a short list of the stores you shop at and see today's Rakuten and BeFrugal cash back rates for all of them in one place.</p>
<p class="mynote"><strong>This list is kept only in your own browser.</strong> Nothing is sent to us: there is no account, and we cannot see which stores you saved. Clearing your browser's site data removes the list.</p>
{box_html("find-b", "Add a store", "Store name, e.g. Nike", big=True, add=True)}
<div id="myempty" hidden><p>You have no stores saved yet. Type a store name in the box above and pick it to add it, or press "Watch this store" on any store page.</p></div>
<div id="mylist" class="tablewrap" hidden></div>
<noscript><p>This page needs JavaScript to show your list. Every store's rate today is on <a href="{b.BASE}{b.RATES_TODAY}">Rakuten rates today, by store</a>.</p></noscript>
<h2>How it works</h2>
<ul>
<li>We read the headline cash back rate on each of {n} stores' public pages once a day. The rates above are from the newest reading.</li>
<li>When a store's Rakuten rate is higher than it was the last day you opened this page, it is marked "Up since your last visit".</li>
<li>The address of this page holds your list after the "#" sign. Bookmark it, or open the same address on another device to see the same stores there. That part of an address stays in the browser and is not sent to a website.</li>
</ul>
<p>Every store we read is on <a href="{b.BASE}{b.RATES_TODAY}">Rakuten rates today, by store</a>. A rate can change within a day, so the store's own page on Rakuten or BeFrugal is the one that counts.</p>"""
    content = f'<div class="wrap narrow"><article class="prose mystores"><h1>My stores</h1>{body}</article></div>'
    b.write(MY_PATH + "index.html", b.layout(f"My stores | {b.NAME}",
                                              "Your own list of stores with today's cash back rates, kept only in your browser.",
                                              content, MY_PATH, extra_head=HASH_FIRST, noindex=True))


def _home_box(b):
    """Put the large search box at the top of the home page: above the two buttons in the first section, or as the first
    thing in the page when that section has changed."""
    f = b.OUT / "index.html"
    if not f.exists():
        return
    page = f.read_text()
    if 'id="find-b"' in page:
        return
    box = box_html("find-b", "Look up a store's cash back rate today", "Store name, e.g. Nike", big=True)
    for mark, wrap in (('<p class="herocta">', "{}"), ('<main id="main">\n', '<div class="wrap homefind">{}</div>')):
        if mark in page:
            at = page.index(mark) + (0 if mark.startswith("<p") else len(mark))
            f.write_text(page[:at] + wrap.format(box) + "\n" + page[at:])
            return


def write_pages(build=None):
    """For build(): everything this module adds to the built site. Call it after the home page and the store pages are written."""
    b = build or _b()
    rows, newest = stores()
    read = date.fromisoformat(newest).strftime("%B %-d, %Y") if newest else ""
    b.write("data/search.json", json.dumps({"day": newest, "read": read, "stores": rows}, ensure_ascii=False, separators=(",", ":")) + "\n")
    b.write("find.js", b.served(JS_FILE.read_text()))
    _my_page(b)
    _home_box(b)
