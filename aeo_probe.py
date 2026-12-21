"""Daily visibility probe: where does this site show for the questions people ask?

Bing is where ChatGPT and Copilot look pages up. For each question in research/private/probe-queries.txt (one per line,
# for notes) this writes our average position in Bing's own report for site owners (Webmaster API, newest week) to
research/private/probe.csv, one row per question per day, blank when Bing's report does not name the question.

Owner 2026-12-21: no scripted searches any more. This script used to open bing.com/search for 64 questions and
search.brave.com/search for 5 a day; both sites' robots.txt bar automated visits to those pages (read that day). Whether
Claude finds a page is checked with Claude's own web search instead (RUNBOOK, "Which pages each search holds").
SCRIPTED_SEARCH stays False; the old readers are kept only so the past rows can be understood.

Run:  .venv/bin/python aeo_probe.py          (skips if today is already recorded)
      .venv/bin/python aeo_probe.py --force  (reads again)
Read only: one request to Bing's own API with the project's key.
"""
import csv, html, random, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
PRIV = ROOT / "research" / "private"
QUERIES = PRIV / "probe-queries.txt"
OUT = PRIV / "probe.csv"
SITE = "itsworththefee.com"
SCRIPTED_SEARCH = False   # owner 2026-12-21: bing.com/search and search.brave.com/search bar automated visits; do not turn on
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SKIP = ("bing.com", "microsoft.com", "brave.com", "bravesoftware", "imgs.search", "cdn.search", "w3.org", "schema.org")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    return urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")


def domains_in_order(urls):
    seen, out = set(), []
    for u in urls:
        u = html.unescape(u)
        host = urllib.parse.urlparse(u if "//" in u else "https://" + u).netloc.lower().removeprefix("www.")
        if not host or any(s in host for s in SKIP) or (host, u) in seen:
            continue
        seen.add((host, u))
        if not out or out[-1][0] != host:
            out.append((host, u))
    return out


_PW = {}


def _page():
    """One headless Chromium page for the run. A plain fetch is served a degraded Bing page (dictionary sites for a
    cash back question, site: ignored; found 2026-12-03), so Bing is read the way a browser sees it. The page first
    visits Bing's front page, so the search arrives with Bing's own cookies like a person's would."""
    if "page" not in _PW:
        import glob
        from playwright.sync_api import sync_playwright
        exe = sorted(glob.glob(str(Path.home() / "Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")))
        if "pw" not in _PW:
            _PW["pw"] = sync_playwright().start()
        _PW["b"] = _PW["pw"].chromium.launch(**({"executable_path": exe[-1]} if exe else {}))
        _PW["page"] = _PW["b"].new_page(locale="en-US", user_agent=UA)
        try:
            _PW["page"].goto("https://www.bing.com/?setlang=en-US&cc=US", timeout=30000)
            _PW["page"].wait_for_timeout(2000)
        except Exception:
            pass
    return _PW["page"]


def _fresh_browser():
    """Close the browser so the next read starts a new one (new cookies, new session)."""
    try:
        _PW["b"].close()
    except Exception:
        pass
    _PW.pop("b", None); _PW.pop("page", None)


def controls(rows, today):
    """Questions Bing showed us for on the newest earlier day with any: if none of them shows the site now,
    Bing is serving this browser a blind page and nothing it says today is a real 'not shown' (2026-12-04:
    two runs wrote 0 of 49 while a person's browser showed the site first for two of the questions)."""
    days = sorted({r["date"] for r in rows if r["engine"] == "bing" and r["position"] not in ("", "0") and r["date"] <= today}, reverse=True)
    out = []
    for d in days[:3]:
        for r in rows:
            if r["date"] == d and r["engine"] == "bing" and r["position"] not in ("", "0") and r["query"] not in out:
                out.append(r["query"])
    return out[:3]


def bing_sees_us(ctrl):
    """Which try (1, 2 or 3) Bing showed the site for a control question on; 0 if never. Each later try uses a
    new browser after a longer wait. With no control questions yet (a new site) there is nothing to check: 1."""
    if not ctrl:
        return 1
    for attempt, wait in enumerate((0, 30, 90), 1):
        if wait:
            _fresh_browser(); time.sleep(wait)
        for q in ctrl:
            try:
                res, n = bing(q)
                if n and position(res)[0] > 0:
                    return attempt
            except Exception:
                pass
            time.sleep(random.uniform(2.5, 4))
    return 0


def bing(q):
    try:
        pg = _page()
        pg.goto("https://www.bing.com/search?" + urllib.parse.urlencode({"q": q, "setlang": "en-US", "cc": "US"}), timeout=30000)
        pg.wait_for_selector("li.b_algo", timeout=10000)
        cites = pg.eval_on_selector_all("li.b_algo cite", "e => e.map(x => x.textContent)")
        cites = [c.replace(" › ", "/").strip() for c in cites if c.strip()]
        if cites:
            return domains_in_order(cites), len(cites)
    except ImportError:
        pass
    page = fetch("https://www.bing.com/search?" + urllib.parse.urlencode({"q": q, "setlang": "en-US", "cc": "US", "count": "10"}))
    blocks = re.findall(r'<li class="b_algo".*?</cite>', page, re.S)
    cites = [re.sub(r"<[^>]+>", "", re.search(r"<cite>(.*?)</cite>", b, re.S).group(1)).replace(" › ", "/").strip()
             for b in blocks if "<cite>" in b]
    return domains_in_order(cites), len(blocks)


def bing_api_week():
    """Bing's own report, through the Webmaster API key the project keeps in its keychain (the private
    bing-submit.py reads it): the newest week of queries Bing showed the site for, with average positions.
    Used when the headless browser is served a blind page (12-04 to 12-11), so the probe still has a sanctioned
    Bing read. Returns ({query: avg position}, week, totals) or ({}, "", {}) when the key or API is missing.
    Writes the whole week to research/private/bing-query-stats.csv."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("bing_submit", PRIV / "bing-submit.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        d = m.call("GetQueryStats", siteUrl="https://itsworththefee.com/")
        d = d.get("d", d) if isinstance(d, dict) else d
    except (Exception, SystemExit) as e:
        print("bing api: unreadable (" + type(e).__name__ + ")"); return {}, "", {}
    from datetime import datetime, timezone
    day = lambda x: datetime.fromtimestamp(int(re.search(r"\d+", x["Date"]).group()) // 1000, timezone.utc).date().isoformat()
    week = max((day(x) for x in d), default="")
    rows = [x for x in d if day(x) == week]
    out = PRIV / "bing-query-stats.csv"
    old = [r for r in csv.DictReader(open(out))] if out.exists() else []
    old = [r for r in old if r["week"] != week]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, ["week", "query", "impressions", "clicks", "avg_position"]); w.writeheader(); w.writerows(old)
        for x in sorted(rows, key=lambda x: -x["Impressions"]):
            w.writerow({"week": week, "query": x["Query"], "impressions": x["Impressions"], "clicks": x["Clicks"],
                        "avg_position": x["AvgImpressionPosition"]})
    tot = {"queries": len(rows), "impressions": sum(x["Impressions"] for x in rows), "clicks": sum(x["Clicks"] for x in rows)}
    return {x["Query"].strip().lower(): x["AvgImpressionPosition"] for x in rows if x["AvgImpressionPosition"] > 0}, week, tot


BRAVE_MAX = 5  # Brave answers this Mac for about 6 questions, then 429 (engine desk, 2026-12-07): ask 5 a run, rotating


def brave(q):
    """Brave's results live in the page's data as type:"search_result" ... meta_url:{... hostname:"..."}. The old reader
    took <a href> links, which on Brave are mostly the footer (hackerone.com, status.brave.app), so it missed real
    results (found 2026-12-07: it saw 1 of our 4 first-page results)."""
    # 2026-12-12: Brave answers 429 to Python's own fetch on the first question and 200 to curl from the same Mac,
    # so this one read goes through curl. Undo: put fetch(url) back.
    import subprocess
    url = "https://search.brave.com/search?" + urllib.parse.urlencode({"q": q, "source": "web"})
    got = subprocess.run(["curl", "-s", "--max-time", "25", "-A", UA, "-H", "Accept-Language: en-US,en;q=0.9",
                          "-w", "\n%{http_code}", url], capture_output=True, text=True).stdout
    page, _, code = got.rpartition("\n")
    if code != "200":
        raise urllib.error.HTTPError(url, int(code or 0), "brave " + code, None, None)
    res = []
    for m in re.finditer(r'type:"search_result",subtype:"[^"]*".{0,200}?meta_url:\{[^}]*?hostname:"([^"]+)"', page, re.S):
        host = m.group(1).lower().removeprefix("www.")
        block = page[max(0, m.start() - 3000):m.end() + 3000]
        found = [x for x in re.findall(r'https://(?:www\.)?' + re.escape(host) + r'/[^"\\\s]*', block)
                 if "/og/" not in x and not re.search(r'\.(png|jpe?g|webp|gif|svg|ico)$', x)]
        res.append((host, found[0] if found else "https://" + host + "/"))
    return res[:20], len(res)


def position(results):
    for i, (host, u) in enumerate(results, 1):
        if host.endswith(SITE):
            return i, u
    return 0, ""


def main():
    today = date.today().isoformat()
    PRIV.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(OUT))) if OUT.exists() else []
    if any(r["date"] == today for r in rows) and "--force" not in sys.argv:
        print("Probe already read today."); return
    rows_all = rows  # today's hand reads, if any, still count as control questions
    rows = [r for r in rows if r["date"] != today or "manual" in r["url"]]
    qs = [l.strip() for l in open(QUERIES) if l.strip() and not l.startswith("#")]
    ctrl = controls(rows_all, today)
    new, brave_fails = [], 0
    start = date.today().toordinal() * BRAVE_MAX % max(1, len(qs))  # a different 5 questions each day
    brave_today = {qs[(start + k) % len(qs)] for k in range(min(BRAVE_MAX, len(qs)))}
    bing_ok = bing_sees_us(ctrl) if SCRIPTED_SEARCH else False
    api, api_week = {}, ""
    if not bing_ok:
        if SCRIPTED_SEARCH:
            print("bing: BLIND (control questions " + "; ".join(ctrl) + " not shown after 3 tries); Bing rows left blank, not 0")
        api, api_week, tot = bing_api_week()
        if api_week:
            print(f"bing api (week of {api_week}): shown for {tot['queries']} queries, {tot['impressions']} impressions, "
                  f"{tot['clicks']} clicks; probe questions in it: {sum(q.lower() in api for q in qs)} of {len(qs)}")
    since_check = []  # Bing rows read since the controls last passed
    for i, q in enumerate(qs):
        for name, fn in (("bing", bing), ("brave", brave)):
            if name == "bing" and not bing_ok and q.lower() in api:
                new.append({"date": today, "engine": name, "query": q, "position": round(api[q.lower()]),
                            "url": f"bing api: avg position, week of {api_week}"}); continue
            if name == "bing" and not bing_ok:
                new.append({"date": today, "engine": name, "query": q, "position": "", "url": "not in Bing's own report this week" if not SCRIPTED_SEARCH else "unreadable: bing blind (controls not shown)"}); continue
            if name == "brave" and not SCRIPTED_SEARCH:
                continue   # no Brave rows: its results page is not for scripts
            if name == "brave" and q not in brave_today:
                new.append({"date": today, "engine": name, "query": q, "position": "", "url": "not asked today (5 a day, rotating)"}); continue
            if name == "brave" and brave_fails >= 1:  # one 429 and Brave is refusing for the rest of the run
                new.append({"date": today, "engine": name, "query": q, "position": "", "url": "skipped: brave refusing"}); continue
            try:
                res, n = fn(q)
                pos, url = position(res) if n else ("", "")
            except Exception as e:  # a blocked or failed read is recorded as blank, never as "not shown"
                pos, url = "", f"error: {type(e).__name__}"
                brave_fails += name == "brave"
            if name == "brave" and pos != "":
                brave_fails = 0
            row = {"date": today, "engine": name, "query": q, "position": pos, "url": url}
            new.append(row)
            if name == "bing":
                since_check.append((row, q))
            time.sleep(random.uniform(40, 65) if name == "brave" else random.uniform(2.5, 5))
        if bing_ok and ctrl and since_check and (len(since_check) >= 12 or i == len(qs) - 1):
            seen = 1 if any(r["position"] not in ("", 0) for r, _ in since_check) else bing_sees_us(ctrl)
            if seen != 1:  # Bing was blind for this stretch: read it again if it came back, else leave it blank
                bing_ok = seen > 0
                if not bing_ok:
                    print("bing: went BLIND mid-run; the rest of today's Bing rows are left blank, not 0")
                for r, rq in since_check:
                    r["position"], r["url"] = "", "unreadable: bing went blind mid-run"
                    if bing_ok:
                        try:
                            res, n = bing(rq)
                            r["position"], r["url"] = position(res) if n else ("", "")
                        except Exception as e:
                            r["url"] = f"error: {type(e).__name__}"
                        time.sleep(random.uniform(2.5, 5))
            since_check = []
    if bing_ok:  # a real read replaces today's hand reads; a blind one keeps them
        rows = [r for r in rows if r["date"] != today]
    rows += new
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, ["date", "engine", "query", "position", "url"]); w.writeheader(); w.writerows(rows)
    prev_day = max((r["date"] for r in rows if r["date"] < today), default=None)
    prev = {(r["engine"], r["query"]): r["position"] for r in rows if r["date"] == prev_day}
    for eng in ("bing", "brave") if SCRIPTED_SEARCH else ("bing",):
        mine = [r for r in new if r["engine"] == eng]
        read = [r for r in mine if r["position"] != ""]
        shown = [r for r in read if int(r["position"]) > 0]
        top3 = [r for r in shown if int(r["position"]) <= 3]
        print(f"{eng}: shown for {len(shown)} of {len(read)} questions read ({len(mine) - len(read)} unreadable), top 3 for {len(top3)}")
        for r in mine:
            was = prev.get((eng, r["query"]))
            if was in (None, "") or r["position"] == "":
                continue
            a, b = int(was), int(r["position"])
            if a == 0 and b > 0: print(f"  WON  {r['query']} (now {b})")
            if a > 0 and b == 0: print(f"  LOST {r['query']} (was {a})")


if __name__ == "__main__":
    main()
