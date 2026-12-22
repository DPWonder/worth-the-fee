"""Guard for the pages that earn: no publish may hide, retitle or strip the button from a page people arrive on.

research/private/protected.json holds, per protected page: its title with every number replaced by # (daily
readings may change numbers, nothing else), its canonical address and how many referral buttons (/go/ links) it had.

  guard.py            check the freshly built docs/ against it; exit 1 on any breach (publish.sh stops there)
  guard.py --live     also fetch each protected page from the live site and check it the same way
  guard.py --add S..  protect more pages (slugs), recording how they look now
  guard.py --accept S records page S as it is now (only after a deliberate, logged change)
"""
import json, re, sys, urllib.request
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
    import next_terms
    return bool((ROOT / "content-next" / f"{slug}.md").exists() and next_terms.state())


def look(htmltext):
    title = re.search(r"<title>(.*?)</title>", htmltext, re.S)
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', htmltext)
    return {
        "title": plain(title.group(1).strip()) if title else "",
        "canonical": canon.group(1) if canon else "",
        "buttons": len(re.findall(r'href="/go/[a-z]+/"', htmltext)),
        "hidden": bool(re.search(r'<meta name="(robots|googlebot|bingbot)" content="[^"]*noindex', htmltext)),
    }


def built(slug):
    f = ROOT / "docs" / slug / "index.html" if slug else ROOT / "docs" / "index.html"   # "" is the home page
    return f.read_text() if f.exists() else None


def breaches(slug, want, htmltext, where):
    if htmltext is None:
        return [f"{slug}: page missing ({where})"]
    now, out = look(htmltext), []
    if now["hidden"]:
        out.append(f"{slug}: now carries noindex ({where})")
    if now["title"] != plain(want["title"]) and not new_edition(slug):
        out.append(f"{slug}: title changed ({where}): {want['title']!r} -> {now['title']!r}")
    if want["canonical"] and now["canonical"] != want["canonical"]:
        out.append(f"{slug}: address changed ({where})")
    if now["buttons"] < want["buttons"]:
        out.append(f"{slug}: referral buttons {want['buttons']} -> {now['buttons']} ({where})")
    return out


def main():
    prot = json.loads(FILE.read_text()) if FILE.exists() else {}
    args = sys.argv[1:]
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
    problems = []
    for s, want in prot.items():
        problems += breaches(s, want, built(s), "built")
        if "--live" in args:
            try:
                h = urllib.request.urlopen(urllib.request.Request(BASE + (s + "/" if s else ""), headers={"User-Agent": "guard"}), timeout=20).read().decode()
            except Exception as e:
                problems.append(f"{s}: live page not readable ({e})"); continue
            problems += breaches(s, want, h, "live")
    if problems:
        print(f"GUARD: {len(problems)} problem(s) on protected pages; nothing published.")
        print("\n".join(" - " + p for p in problems))
        print("Fix the page, or if the change was deliberate and logged in research/owner-log.md: .venv/bin/python guard.py --accept <slug>")
        sys.exit(1)
    print(f"Guard: {len(prot)} protected pages unchanged" + (" (built and live)." if "--live" in args else "."))


if __name__ == "__main__":
    main()
