#!/bin/sh
# Checks every page, rebuilds, publishes to itsworththefee.com and, once it is live, tells Bing.
set -e
cd "$(dirname "$0")"
# One publish at a time: the desks now run every hour, so two may finish together. Wait up to 30 minutes for the other.
L=/tmp/worth-the-fee-publish.lock; n=0
until mkdir "$L" 2>/dev/null; do
  n=$((n+1)); if [ $n -gt 120 ]; then echo "Another publish held the lock 30 minutes; taking it."; rm -rf "$L"; mkdir "$L"; break; fi
  /bin/sleep 15
done
trap 'rm -rf "$L"' EXIT
# Take in anything the cloud backup run pushed (it runs only on days this Mac did not publish).
git pull -q --rebase --autostash origin main 2>/dev/null || echo "Could not pull first; continuing."
# WTF_QUICK=1 (the January switch, 12:04 AM): the day's long readings are left to the 6:13 AM refresh.
if [ "${WTF_QUICK:-}" != 1 ]; then
# Once a day, read today's Rakuten store rates into the tracker page (skipped quietly if Rakuten cannot be read).
grep -q "^$(date +%F)," research/rakuten-rates.csv 2>/dev/null || .venv/bin/python rates.py >/dev/null 2>&1 || echo "Rate tracker not refreshed today."
# Stores that did not answer the day's first reading are asked again, one at a time, on every publish until they answer.
.venv/bin/python rates.py --missing 2>/dev/null | head -1
grep -q "^$(date +%F)," research/card-offers.csv 2>/dev/null || .venv/bin/python offers.py >/dev/null 2>&1 || echo "Card offers not refreshed today."
.venv/bin/python program_offers.py --daily >/dev/null 2>&1 || echo "Program offers not read today."
# Owner chat 2026-12-21: what Rakuten pays for opening a card, one request a day; the pages carry the day of the last reading.
.venv/bin/python rakuten_cards.py 2>/dev/null || echo "Rakuten card offers not read today."
# Owner 2026-12-23: American Express's terms of service bar programs from its pages, the public ones too. Its card pages were opened here on December 22 and 23; no more.
# The pages keep the day of the last reading.
# Owner 2026-12-19: the Rakuten bonus pages carry today's date once today's readings still say what the page says (dates only; asks rakuten.com at most once a day).
.venv/bin/python redate_bonus.py 2>/dev/null || echo "Bonus pages not re-dated today."
grep -q "^$(date +%F)," research/rakuten-events.csv 2>/dev/null || .venv/bin/python events.py >/dev/null 2>&1 || echo "Rakuten promotions page not read today."
# BeFrugal's store pages, one at a time (about 8 minutes, once a day); the publish goes on without them if they cannot be read.
grep -q "^$(date +%F)," research/befrugal-rates.csv 2>/dev/null || .venv/bin/python befrugal_rates.py >/dev/null 2>&1 || echo "BeFrugal rates not read today."
[ ! -f research/cos-reader-on ] || grep -q "^$(date +%F)," research/capital-one-shopping-rates.csv 2>/dev/null || .venv/bin/python cos_rates.py >/dev/null 2>&1 || echo "Capital One Shopping rates not read today."   # owner 2026-12-14: Capital One Shopping is read only while the file research/cos-reader-on exists; without it this line does nothing and the pages show its last readings, dated
fi
# 2026-12-23: the page on Rakuten's bonus in January 2027 goes live once, with the first reading that names a new last day (at the latest January 4). It takes the
# first of the day's places, ahead of the drafts: people ask for it on that day.
[ ! -f extras_joined.py ] || .venv/bin/python extras_joined.py --release || true
# Owner chat 2026-12-21: a finished draft goes live on its day, ahead of the store pages, inside the same limit (never stops a publish).
[ ! -d research/private/drafts ] || .venv/bin/python release_draft.py || true
# New pages a day are limited across every desk (Google cut the site's views after it grew too fast in November).
[ -f research/private/pages_today.py ] && { .venv/bin/python research/private/pages_today.py || { echo "PAGE LIMIT: today's new pages are over the limit. Move the unpublished new page(s) out of content/ to research/private/held-pages/, add a line to research/private/queue.md to release them tomorrow, and publish again. Fixes and links to existing pages are not limited."; exit 1; }; }
# Owner chat 2026-12-20: store pages release by themselves, as many as the day's new-page limit has room for (never stops a publish).
[ -f release_terms.py ] && { .venv/bin/python release_terms.py || true; }
.venv/bin/python check.py
.venv/bin/python build.py
# Owner 2026-12-14: one page must not give the same item a rate and "earns nothing"; the publish stops here if a built page does.
.venv/bin/python two_answers.py || { echo "TWO ANSWERS ON ONE PAGE: fix the page named above (or add a line to ALLOW in two_answers.py with the reason) and publish again."; exit 1; }
# One table of facts per program, every page (owner 2026-12-26). It stops a publish by a person (out.sh sets WTF_FACTS); a run by itself only notes it, so the day's rates are never held up.
.venv/bin/python facts_same.py || { [ -z "$WTF_FACTS" ] && echo "NOTE facts_same.py: a page says something else than research/program-facts.json (see above)"; } || { echo "A PAGE SAYS SOMETHING ELSE THAN research/program-facts.json: mend the page named above, or add the figure to the table with its reason, and publish again."; exit 1; }
# The same limit again now that the generators have run: a page a script wrote straight into docs/ counts too.
[ -f research/private/pages_today.py ] && { .venv/bin/python research/private/pages_today.py >/dev/null || { .venv/bin/python research/private/pages_today.py | tail -1; echo "PAGE LIMIT: with the generated pages, today's new pages are over the limit; nothing published. Hold the generator's new pages for tomorrow (or move unpublished content/ pages to research/private/held-pages/) and publish again. A fix to an existing page adds no page and is never blocked by this."; exit 1; }; }
# Pages people arrive on must keep their title, address, buttons and place in search (research/private/protected.json).
[ -f research/private/protected.json ] && .venv/bin/python guard.py
# Owner chat 2026-12-20: the day's stale facts, worst first, for the morning run (research/private/stale-today.md; never stops a publish).
[ -f stale.py ] && { .venv/bin/python stale.py || true; }
# Owner 2026-12-21: every page read as on January 1, in seconds; a sentence that would be wrong then goes to the top of that same list (silent from January on, never stops a publish).
[ -f research/private/january-2027/quick.py ] && { .venv/bin/python -B research/private/january-2027/quick.py --short || true; }
# Owner chat 2026-12-22: "0 problems" counts only when everything was there to be looked at. No live address may lose its page, every page of content/ must be
# built and whole, and the guard's own lists must be complete; otherwise nothing is published.
.venv/bin/python all_ran.py --note || { echo "Mend what is named above (a page that ends on purpose: one line in research/retired-pages.json) and publish again."; exit 1; }
git add -A
git commit -q -m "${1:-Update site}" || echo "Nothing new to commit."
git push -q origin main
# Owner 2026-12-22: the list of pages whose title, heading and first paragraph may not be reworded follows the visits (guard.py, THE LOCK).
# Only after a push that went through; never stops a publish.
[ -f research/private/lock.json ] && { .venv/bin/python guard.py --renew || true; }
./private-sync.sh "${1:-Update site}" || true
# GitHub's deploy sometimes fails with a server error (seen 2026-11-25). Wait for it and ask again, up to 6 times.
R=DPWonder/worth-the-fee; sha=$(git rev-parse HEAD); tries=0; i=0; live=no
# GitHub can file a deploy under the commit before it (seen 2026-12-21, 3:47 PM), so the page itself is asked too: the first changed page, as built.
same_live() {
  u=$(head -1 changed-urls.txt 2>/dev/null); [ -n "$u" ] || return 1
  f="docs/${u#https://itsworththefee.com/}index.html"; [ -f "$f" ] && curl -sL --max-time 20 "$u" 2>/dev/null | cmp -s - "$f"
}
while [ $i -lt 40 ]; do
  if [ $i -ge 2 ] && same_live; then live=yes; break; fi
  st=$(gh run list -R $R -w pages-build-deployment -L 1 --json headSha,status,conclusion -q '.[0].headSha+" "+.[0].status+" "+.[0].conclusion' 2>/dev/null || true)
  case "$st" in
    "$sha completed success") live=yes; break;;
    *"completed failure"|*"completed cancelled")
      [ $tries -ge 6 ] && break
      tries=$((tries+1)); gh api -X POST repos/$R/pages/builds >/dev/null 2>&1 || true;;
  esac
  /bin/sleep 15; i=$((i+1))
done
if [ $live = yes ]; then echo "Published and live."
# Tell Bing (ChatGPT's lookup) only once the pages are live, so it never fetches a 404 or an old copy (audit 2026-12-03).
.venv/bin/python - <<'PY'
import json, os, urllib.request
# Only the pages whose built HTML changed (build.py writes the list); every page if the list is missing.
urls = [l.strip() for l in open("changed-urls.txt" if os.path.exists("changed-urls.txt") else "urls.txt") if l.strip()]
# Pages closed to Google only are open to Bing and the assistants: IndexNow hears of their changes too (owner 2026-12-22).
if os.path.exists("changed-closed.txt"):
    urls += [l.strip() for l in open("changed-closed.txt") if l.strip() and l.strip() not in urls]
if not urls:
    print("No page changed; search engines not notified.")
    raise SystemExit
key = "7c1e5b0a9d4f4e3aa6b2c8d91f0e4a57"
body = json.dumps({"host": "itsworththefee.com", "key": key,
                   "keyLocation": f"https://itsworththefee.com/{key}.txt", "urlList": urls}).encode()
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                             headers={"Content-Type": "application/json; charset=utf-8"})
print("Search engines notified:", urllib.request.urlopen(req).status, f"({len(urls)} pages)")
PY
# Bing URL Submission API (the owner's yes, 2026-12-07): queue the changed pages, then send what today's 100 allow.
# Key only in the keychain; the script touches only this site. Never fails the publish.
if [ -f changed-urls.txt ] && [ -f research/private/bing-submit.py ]; then
  .venv/bin/python - <<'PY'
q = "research/private/bing-submit-next.txt"
old = [l.strip() for l in open(q) if l.strip()] if __import__("os").path.exists(q) else []
# Newest changes go first, so a page changed today reaches Bing at the next reset, ahead of the backlog.
new = [l.strip() for l in open("changed-urls.txt") if l.strip()]
# Owner 2026-12-08 (huddle): new, protected and re-checked pages first, then protected pages already waiting, then the rest.
import json, os
first = [l.strip() for l in open("changed-first.txt") if l.strip()] if os.path.exists("changed-first.txt") else []
try:
    prot = {"https://itsworththefee.com/" + k + "/" for k in json.load(open("research/private/protected.json")) if k}
except Exception:
    prot = set()
seen = set()
open(q, "w").write("".join(u + "\n" for u in first + [u for u in new + old if u in prot] + new + old if not (u in seen or seen.add(u))))
PY
  python3 research/private/bing-submit.py next 2>&1 | tail -1 || true
fi
# Hand Bing the full text of the pages people join from and arrive on, when it changed (owner 2026-12-21: two of our ten main pages had been
# sent as addresses for weeks and Bing held no copy; handed over with their text, it held both within a minute). Never fails the publish.
if [ -f research/private/bing-content.py ]; then python3 research/private/bing-content.py daily 2>&1 | tail -3 || true; fi
else echo "PUSHED BUT NOT LIVE: GitHub's deploy did not succeed ($st). Run ./publish.sh again later."; fi
