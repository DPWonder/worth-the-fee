#!/usr/bin/env python3
"""One page, two answers about the same item (owner 2026-12-14, after the Best Buy page gave a Dell laptop 6% in its item
table and "laptops earn nothing" in its quick answer). Reads the built pages in docs/ and lists every page where an item
named in a flat "earn nothing" sentence is also given a percentage in a table row or a "N% for <item>" sentence of the
same page. A sentence that says the conflict itself ("not confirmed", "excluded list", "yet") is not a flat statement.
Run by check.py; exit 1 on any hit. A true exception gets one line in ALLOW with its reason."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
# The things a shopper buys. Only these words are compared, so dates, store names and filler never match.
ITEMS = set("""laptop desktop computer tablet ipad iphone macbook airpod console playstation xbox switch television printer
headphone earbud speaker soundbar camera drone monitor phone smartphone smartwatch watch appliance refrigerator washer dryer
dishwasher vacuum mattress furniture sofa rug jewelry fragrance perfume makeup skincare sneaker shoe boot handbag sunglass
tire battery grocery alcohol wine prescription contact glasses ticket flight hotel cruise rental membership subscription
textbook toy lego bike grill tool""".split())
HEDGE = re.compile(r"not confirmed|excluded list|\byet\b|unless|except|other than|apart from", re.I)
ALLOW = {}   # (page slug, item): reason


def stem(w):
    w = w.lower()
    w = w[:-2] if w.endswith(("ches", "sses")) else w[:-1] if w.endswith("s") and not w.endswith("ss") else w
    return {"tv": "television", "tvs": "television", "glasse": "glasses"}.get(w, w)


def nouns(text):
    return {stem(w) for w in re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", text)} & ITEMS


def problems(root=ROOT / "docs"):
    out = []
    for f in sorted(root.glob("*/index.html")):
        h = f.read_text()
        m = re.search(r"<main.*?</main>", h, re.S)
        body = re.sub(r"<script.*?</script>|<style.*?</style>|<form.*?</form>", " ", m.group(0) if m else h, flags=re.S)
        rated = {}                                  # item -> where it is given a percentage
        for row in re.findall(r"<tr>(.*?)</tr>", body, re.S):
            cells = [re.sub(r"<[^>]+>", " ", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if len(cells) >= 2 and re.fullmatch(r"(up to )?\d+(\.\d+)?%( cash back)?", cells[1].strip(), re.I) and not HEDGE.search(" ".join(cells)):
                for n in nouns(cells[0]):
                    rated.setdefault(n, f'table row "{cells[0][:50]}: {cells[1][:20]}"')
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<table.*?</table>", " ", body, flags=re.S)))
        sents = re.split(r"(?<=[.?!])\s+", text)
        for s in sents:
            for mm in re.finditer(r"\d+(?:\.\d+)?% (?:for|on) ((?:[A-Z]?[a-z0-9\-]+ ){0,2}[a-z\-]+)", s):
                if not HEDGE.search(s):
                    for n in nouns(mm.group(1)):
                        rated.setdefault(n, f'sentence "{s[:70]}"')
        for s in sents:
            mm = re.search(r"([^.;:]*?)\s(?:all )?earns? (?:nothing|no cash back)\b", s)
            if not mm or HEDGE.search(s) or s.startswith("By BeFrugal") and not f.parent.name.startswith("befrugal-"):      # another site's rule beside Rakuten's rates is no contradiction (owner 2026-12-23)
                continue
            # Only an item named bare in the list ("Laptops, desktops, ... earn nothing") is a flat statement about it;
            # "Beats headphones" or "hotels in Asia" is a narrower thing and is not compared.
            bare = [x.strip() for x in re.split(r",| and | or ", mm.group(1)) if len(x.split()) == 1]
            for n in nouns(" ".join(bare)):
                if n in rated and (f.parent.name, n) not in ALLOW:
                    out.append(f'{f.parent.name}: "{n}" earns nothing in "{s[:90]}" but is given a rate in {rated[n]}')
    return out


def join_lines(root=ROOT / "docs"):
    """The short line beside the first join button says what its bonus asks for (owner 2026-12-22: for weeks it offered Capital One Shopping's $80 without the
    browser extension, the step nobody can leave out, on 22 pages; a helper reading every button as a stranger found it)."""
    out = []
    for f in sorted(root.glob("*/index.html")):
        m = re.search(r'<p class="minicta quickjoin">.*?</p>', f.read_text(), re.S)
        line = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0))) if m else ""
        if re.search(r"Capital One Shopping: \$\d+ in rewards", line) and not re.search(r"\bbrowser extension\b", line):
            out.append(f"{f.parent.name}: the short join line offers Capital One Shopping's reward without naming its browser extension")
        if "{" in line:
            out.append(f"{f.parent.name}: an unfilled mark in the short join line")
    return out


if __name__ == "__main__":
    p = problems() + join_lines()
    for x in p:
        print(" -", x)
    print(f"two answers on one page: {len(p)}")
    sys.exit(1 if p else 0)
