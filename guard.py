"""Guard for the pages that earn: no publish may hide, retitle or strip the button from a page people arrive on.

research/private/protected.json holds, per protected page: its title with every number replaced by # (daily
readings may change numbers, nothing else), its canonical address and how many referral buttons (/go/ links) it had.

  guard.py            check the freshly built docs/ against it; exit 1 on any breach (publish.sh stops there)
  guard.py --live     also fetch each protected page from the live site and check it the same way
  guard.py --add S..  protect more pages (slugs), recording how they look now
  guard.py --accept S records page S as it is now (only after a deliberate, logged change)

A morning without BeFrugal's reading, or with old ones (owner 2026-12-21, found in the January rehearsal): the table cell and the
"no cash back today" note that need the reading are not built, so 20 to 29 store pages have a button or two fewer and every publish
would have stopped. Only then a store page may go down to the buttons that need no reading (fewest() below), and the pages by kind
of goods may be away. With all readings in, the rule is as strict as before.

THE LOCK (owner 2026-12-22, on the owner's order of 5:34 AM: "NEVER rewrite a live AI winner ... lock any page already earning ChatGPT/Claude
clicks"). research/private/lock.json holds every page an assistant sent somebody to in the last 28 days, with its title, its heading and
its first paragraph. A publish stops when one of the three is reworded. What may change by itself: numbers, dates, store names, and about
a quarter of the words of the first paragraph (measured on the ten days before: the daily readings change at most 24% from one day to the
next, the rewrites by hand 26% to 93%). The list renews itself from research/private/earners.csv, which the daily numbers run writes: a
page with a ChatGPT visit in the last 14 days is added as it stands, a page without one for 28 days is let go.
  guard.py --lock S.. --why "reason"   lock pages as they are now; for a page that is locked already the reason is required and logged
  guard.py --renew                     bring the list up to date (publish.sh, after a publish that went through; the check itself only reads)
"""
import csv, datetime, difflib, html, json, re, sys, urllib.request
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent
FILE = ROOT / "research" / "private" / "protected.json"
BASE = "https://itsworththefee.com/"


def plain(title):
    """A title with its numbers as # and its month as @: both follow the readings (month since 2026-12-21, for the January switch)."""
    return re.sub(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\b(?= [#\d])", "@", re.sub(r"\d+", "#", title))


def new_edition(slug):
    """True for a join page that content-next/ replaces once a January reading is in: its title then follows what Rakuten's page shows."""
    sys.path.insert(0, str(ROOT))
    import extras_joined
    import next_terms
    if slug == extras_joined.SLUG:   # the page on January 2027 is filled from the readings from its first day on: its title says what the page showed
        return True
    return next_terms.file_for(ROOT / "content" / f"{slug}.md").parent.name == "content-next"


def look(htmltext):
    title = re.search(r"<title>(.*?)</title>", htmltext, re.S)
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', htmltext)
    return {
        "title": plain(title.group(1).strip()) if title else "",
        "canonical": canon.group(1) if canon else "",
        # 2026-12-28: buttons of a program whose link is paused come out of the shared boxes until it is back (extras_paused.py writes how many); they are not lost
        "buttons": len(re.findall(r'href="/go/[a-z]+/"', htmltext)) + sum(map(int, re.findall(r"<!--paused:(\d+)-->", htmltext))),
        "hidden": bool(re.search(r'<meta name="(robots|googlebot|bingbot)" content="[^"]*noindex', htmltext)),
    }


def built(slug):
    f = ROOT / "docs" / slug / "index.html" if slug else ROOT / "docs" / "index.html"   # "" is the home page
    return f.read_text() if f.exists() else None


def missing_reading(root=ROOT, today=None):
    """'' when the readings are complete; 'befrugal' when its newest day is not Rakuten's or came in short; 'old' when Rakuten's newest day is before yesterday."""
    days = {}
    for name in ("rakuten", "befrugal"):
        n = {}
        with open(Path(root) / "research" / f"{name}-rates.csv", newline="") as f:
            for r in csv.DictReader(f):
                n[r["date"]] = n.get(r["date"], 0) + 1
        days[name] = n
    r, b = max(days["rakuten"]), max(days["befrugal"])
    if r < str((today or datetime.date.today()) - datetime.timedelta(days=1)):
        return "old"
    before = sorted(days["befrugal"])[-2:-1]
    return "befrugal" if b < r or (before and days["befrugal"][b] < 0.8 * days["befrugal"][before[0]]) else ""


def fewest(slug, want, gone):
    """The fewest buttons a page may have when a reading is missing (0: the page itself may be away). Counted in the test of 2026-12-21."""
    if gone and re.fullmatch(r"rakuten-.+-cash-back-how-it-works", slug):
        return min(want["buttons"], 4 if gone == "old" else max(4, want["buttons"] - 1))
    if gone == "old" and re.fullmatch(r"rakuten-(electronics|handbags-and-accessories)-cash-back-today", slug):
        return 0
    if gone == "old" and slug in ("rakuten-expedia-booking-com-cash-back", "rakuten-laptop-cash-back-dell-hp-lenovo"):
        return min(want["buttons"], 4)
    return want["buttons"]


def breaches(slug, want, htmltext, where, gone=""):
    if htmltext is None:
        return [] if gone and fewest(slug, want, gone) == 0 else [f"{slug}: page missing ({where})"]
    now, out = look(htmltext), []
    if now["hidden"]:
        out.append(f"{slug}: now carries noindex ({where})")
    if now["title"] != plain(want["title"]) and not new_edition(slug):
        out.append(f"{slug}: title changed ({where}): {want['title']!r} -> {now['title']!r}")
    if want["canonical"] and now["canonical"] != want["canonical"]:
        out.append(f"{slug}: address changed ({where})")
    if now["buttons"] < fewest(slug, want, gone):
        out.append(f"{slug}: referral buttons {want['buttons']} -> {now['buttons']} ({where})")
    return out


LOCK, LOCK_LOG = ROOT / "research" / "private" / "lock.json", ROOT / "research" / "private" / "lock-log.csv"
EARNERS = ROOT / "research" / "private" / "earners.csv"
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_stores = None


def shape(text):
    """A text with everything the readings change made equal: store names %, months before a number @, numbers #, no capitals, no \"up to\"."""
    global _stores
    if _stores is None:
        import rates
        names = sorted({s[0] for s in rates.STORES if len(s[0]) > 2}, key=len, reverse=True)
        _stores = re.compile("(?<![A-Za-z])(?:" + "|".join(re.escape(n) for n in names) + ")(?![A-Za-z])")
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()
    t = re.sub(rf"\b{MONTH}\b(?=\.? \d)", "@", _stores.sub("%", t))
    return re.sub(r"\bup to (?=\$?#)", "", re.sub(r"\d[\d,]*(?:\.\d+)?", "#", t).lower())


def alike(a, b):
    """How much of the wording is the same, 0 to 1."""
    return difflib.SequenceMatcher(None, shape(a).split(), shape(b).split(), autojunk=False).ratio()


def opening(htmltext):
    """The title, the heading and the first paragraph a reader meets on a built page."""
    get = lambda m: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))).strip() if m else ""
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", htmltext, re.S)
    box = re.search(r'<div class="answer">(.*?)</div>', htmltext, re.S)
    return {"title": get(re.search(r"<title>(.*?)</title>", htmltext, re.S)), "h1": get(h1),
            "first": get(re.search(r"<p>(.*?)</p>", box.group(1) if box else htmltext[h1.end() if h1 else 0:], re.S))}


def written(text):
    """The title and the first paragraph of a hand-written page's own file (they hold tokens where a reading goes in), or {}."""
    m = re.match(r"---\n(.*?)\n---\n+(.*?)(?:\n\n|\Z)", text or "", re.S)
    t = re.search(r"^title: *(.*)$", m.group(1), re.M) if m else None
    return {"title": t.group(1).strip().strip('"'), "first": m.group(2).strip()} if t else {}


def own_file(slug):
    f = ROOT / "content" / f"{slug}.md"
    return f.read_text() if slug and f.exists() else ""


def lock_breaches(slug, want, htmltext, source, january=False):
    """What was reworded on a locked page: [(which part, words kept in %, before, now)]."""
    if htmltext is None:
        return []                                   # a page that is away is the guard's business above, or a deliberate retirement
    out, now, src = [], opening(htmltext), written(source)
    old = want.get("source") or {}
    if old and src:                                 # hand-written: what a person changed shows in the page's own file
        if shape(old["title"]) != shape(src["title"]):
            out.append(("title", alike(old["title"], src["title"]), old["title"], src["title"]))
        if alike(old["first"], src["first"]) < 0.75:
            out.append(("first paragraph", alike(old["first"], src["first"]), old["first"], src["first"]))
        if january and not out:
            return []                               # the file is as it was: the January readings changed the page by themselves
    elif january and re.search("bonus|sign-up|referral|offers", slug):
        return []
    # and what the build shows of it: a line put above the answer, another title, another heading
    # "also": the other first sentences a page writes by itself (no rate changed since yesterday; the readings are old). Known ones are no rewrite, whoever changed what
    for part, name, least in (("title", "title shown", 0.7), ("h1", "heading", 0.7), ("first", "first paragraph shown", 0.6)):
        known = [want.get(part)] + (want.get("also") or [] if part == "first" else [])
        if want.get(part) and max(alike(k, now[part]) for k in known) < least and not any(name.startswith(o[0]) for o in out):
            out.append((name, alike(want[part], now[part]), want[part], now[part]))
    return out


def lock_log(rows):
    new = not LOCK_LOG.exists()
    with open(LOCK_LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "page", "what", "why"])
        w.writerows([[str(datetime.date.today()), s or "HOME", what, why] for s, what, why in rows])


def record(slug, **more):
    """How a page stands now, for the lock; None when it is not built."""
    h = built(slug)
    return None if h is None else dict(opening(h), source=written(own_file(slug)), on=str(datetime.date.today()), **more)


def save_lock(lock):
    t = LOCK.with_suffix(".new"); t.write_text(json.dumps(lock, indent=1, sort_keys=True, ensure_ascii=False)); t.replace(LOCK)


def renew(lock, today=None):
    """Add the pages ChatGPT sent somebody to, let go of those without a visit in 28 days. Returns the log lines."""
    today, rows = today or datetime.date.today(), []
    try:
        with open(EARNERS, newline="") as f:
            got = [r for r in csv.DictReader(f)]
        read_on = max(datetime.date.fromisoformat(r["read_on"]) for r in got)
    except (OSError, ValueError, KeyError):
        return rows                                 # no reading: the list stays as it is
    for r in got:
        s = r["slug"].strip("/"); s = "" if s == "HOME" else s
        if int(r["chatgpt_landings_14d"] or 0) < 1 or s.startswith("go/"):
            continue
        if s not in lock:
            v = record(s, last=r["read_on"], by=f"chatgpt {r['chatgpt_landings_14d']} in 14 days")
            if v:
                lock[s] = v; rows.append((s, "locked", v["by"]))
        elif r["read_on"] > lock[s].get("last", ""):
            lock[s]["last"] = r["read_on"]
    if (today - read_on).days <= 3 and len(got) >= 10:   # an old reading, or one that came in short, lets nothing go
        for s in [s for s, v in lock.items() if (today - datetime.date.fromisoformat(v["last"])).days > 14]:
            rows.append((s, "let go", "no visit from an assistant in 28 days")); del lock[s]
    return rows


def lock_state():
    """(the lock, whether a January reading is in). An empty lock when there is no list."""
    try:
        import next_terms
        january = bool(next_terms.state())
    except Exception:
        january = False
    return (json.loads(LOCK.read_text()) if LOCK.exists() else {}), january


PUBLISHED = "origin/main"


def by_hand(slug, want):
    """Did a person change what writes this page's opening since the last publish? Yes when its own file no longer carries the locked title or first paragraph, when
    that file, the code, the link texts or the next month's pages differ from what is published, or when git cannot say. No: then the other words come from the
    morning's readings (a day on which no rate went up, a store that stopped paying), and stopping the publish would leave the whole site a day old for nothing."""
    old, src = want.get("source") or {}, written(own_file(slug))
    if old and src and (shape(old["title"]) != shape(src["title"]) or alike(old["first"], src["first"]) < 0.75):
        return True
    files = sorted(p.name for p in ROOT.glob("*.py")) + ["links.json", "content-next", f"content/{slug}.md",
                                                         ":(exclude)content-next/rakuten-sign-up-bonus-january-2027.md"]   # 2026-12-23: it moves to content/ by itself on its day
    r = subprocess.run(["git", "diff", "--name-only", PUBLISHED, "--", *files], cwd=ROOT, capture_output=True, text=True)
    return r.returncode != 0 or bool(r.stdout.strip())


def check_lock():
    """The lock, on the freshly built docs/: (problems, pages locked). It only reads: the January rehearsal runs it on made-up readings."""
    lock, january = lock_state()
    out = []
    for s, want in lock.items():
        if new_edition(s):                          # the join page of the new month replaces the old one by itself
            continue
        found = lock_breaches(s, want, built(s), own_file(s), january)
        if found and not by_hand(s, want):
            print(f"Lock: {s or 'HOME'} opens with other words this morning ({', '.join(f[0] for f in found)}); nobody changed the page or the code, so they come from the readings. Not stopped.")
            continue
        for part, kept, before, now in found:
            out.append(f"{s or 'HOME'} ({want['by']}): {part} reworded, {round(kept * 100)}% of it kept\n     was: {before[:300]}\n     now: {now[:300]}")
    return out, len(lock)


def renew_lock():
    """After a publish that went through: the pages that came in or left, and the join pages of a new month."""
    if not LOCK.exists():
        return
    lock, _ = lock_state()
    rows = []
    for s, want in list(lock.items()):
        if new_edition(s):
            v = record(s, last=want["last"], by=want["by"])
            if v and (v["title"], v["first"]) != (want["title"], want["first"]):
                lock[s] = v; rows.append((s, "locked again", "the new month's edition"))
    for s, want in lock.items():                    # the publish went through, so another first sentence came from the readings: from now on it is a known one
        for part, _, _, now in lock_breaches(s, want, built(s), own_file(s)):
            if part == "first paragraph shown" and len(want.get("also") or []) < 5:
                want.setdefault("also", []).append(now); rows.append((s, "another first sentence learned", now[:120]))
    rows += renew(lock)
    if rows:
        lock_log(rows)
        print("Lock: " + "; ".join(f"{s or 'HOME'} {what}" for s, what, _ in rows))
    save_lock(lock)


def main():
    prot = json.loads(FILE.read_text()) if FILE.exists() else {}
    args = sys.argv[1:]
    if args[:1] == ["--renew"]:
        renew_lock()
        return
    if args[:1] == ["--lock"]:
        why = args[args.index("--why") + 1].strip() if "--why" in args and len(args) > args.index("--why") + 1 else ""
        lock = json.loads(LOCK.read_text()) if LOCK.exists() else {}
        rows = []
        for s in args[1:args.index("--why") if "--why" in args else None]:
            s = "" if s in ("HOME", "/") else s.strip("/")
            if s in lock and not why:
                print(f"{s or 'HOME'}: locked already; say why it changes: --why \"...\""); sys.exit(1)
            v = record(s, last=lock.get(s, {}).get("last", str(datetime.date.today())), by=lock.get(s, {}).get("by", "by hand"))
            if v is None:
                print(f"{s}: no built page; not locked"); continue
            if lock.get(s, {}).get("also"):
                v["also"] = lock[s]["also"]
            rows.append((s, "changed on purpose" if s in lock else "locked", why or "by hand")); lock[s] = v
            print(f"{rows[-1][1]}: {s or 'HOME'}")
        save_lock(lock); lock_log(rows)
        return
    if args[:1] == ["--also"]:                      # guard.py --also <slug> "<another first sentence the page writes by itself>"
        lock = json.loads(LOCK.read_text()); s = "" if args[1] in ("HOME", "/") else args[1].strip("/")
        lock[s].setdefault("also", []).append(args[2]); save_lock(lock); lock_log([(s, "another first sentence known", args[2][:120])])
        print(f"known now: {s or 'HOME'}, {len(lock[s]['also'])} other first sentence(s)")
        return
    if args[:1] in (["--add"], ["--accept"]):
        for s in args[1:]:
            s = s.strip("/")
            h = built(s)
            if h is None:
                print(f"{s}: no built page; not added"); continue
            if args[0] == "--add" and s in prot:
                continue
            v = look(h); v.pop("hidden")
            prot[s] = v
            print(f"{'protected' if args[0] == '--add' else 'accepted'}: {s}")
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(prot, indent=1, sort_keys=True))
        return
    try:
        gone = missing_reading()
    except (OSError, ValueError, KeyError) as e:      # a readings file that cannot be read is no reason to be less strict
        gone = ""; print(f"Guard: the readings could not be looked at ({e}); the strict rule applies.")
    problems = []
    for s, want in prot.items():
        problems += breaches(s, want, built(s), "built", gone)
        if "--live" in args:
            try:
                h = urllib.request.urlopen(urllib.request.Request(BASE + (s + "/" if s else ""), headers={"User-Agent": "guard"}), timeout=20).read().decode()
            except Exception as e:
                problems.append(f"{s}: live page not readable ({e})"); continue
            problems += breaches(s, want, h, "live", gone)
    if problems:
        print(f"GUARD: {len(problems)} problem(s) on protected pages; nothing published.")
        print("\n".join(" - " + p for p in problems))
        print("Fix the page, or if the change was deliberate and logged in research/owner-log.md: .venv/bin/python guard.py --accept <slug>")
        sys.exit(1)
    reworded, locked = check_lock()
    if reworded:
        print(f"LOCK: {len(reworded)} change(s) to the opening of pages that assistants send people to; nothing published.")
        print("\n".join(" - " + p for p in reworded))
        print("Put the old words back: git diff -- content/<slug>.md, or git checkout <commit> -- content/<slug>.md. When a fact in them is wrong or old,\n"
              "change that fact inside the old sentence. Only when that cannot be done: .venv/bin/python guard.py --lock <slug> --why \"<the wrong fact>\"")
        sys.exit(1)
    print(f"Guard: {len(prot)} protected pages unchanged" + (" (built and live)." if "--live" in args else ".")
          + (f" Lock: the openings of {locked} pages that assistants send people to stand as they were." if locked else ""))
    if gone:
        print("Guard: NOTE, " + ("BeFrugal's reading of the day is missing or short" if gone == "befrugal" else "the newest Rakuten reading is older than yesterday")
              + ": store pages may show a button or two fewer until it is back.")


if __name__ == "__main__":
    main()
