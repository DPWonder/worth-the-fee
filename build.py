#!/usr/bin/env python3
"""Builds the Worth the Fee site: content/*.md -> docs/ (static HTML)."""
import csv
import hashlib
import html
import json
import re
import shutil
from datetime import date, timedelta
from pathlib import Path

import markdown

import extras_befrugal
import extras_chase
import extras_claims
import extras_data
import extras_fsa
import extras_gift
import terms_seen
import extras_payday
import extras_spanish
import extras_offers
import extras_oldreads
import extras_sums
import extras_exclusions
import extras_thresholds
import extras_category
import extras_cos
import extras_compare
import extras_streaks
import extras_reveal
import extras_reported
import extras_seen
import extras_pickup
import extras_joined
import extras_search
import extras_tools
import extras_order
import extras_code
import extras_nofee
import extras_ext
import extras_extended
import extras_storeorder
import extras_passon
import extras_reasons
import extras_credits
import extras_newyear
import extras_honey
import extras_need
import extras_reach
import extras_return
import extras_ways
import extras_trip
import extras_tax
import extras_turbo
import extras_button
import extras_amexback
import extras_firstorder
import extras_lastday
import extras_firstscreen
import extras_glance
import extras_old
import extras_paused
import extras_twoways
import extras_saleday
import next_terms
import raises
import og

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
DOMAIN = "itsworththefee.com"
BASE = "/"
SITE = f"https://{DOMAIN}/"
NAME = "Worth the Fee"
EMAIL = f"team@{DOMAIN}"   # owner 2026-12-22: the one mailbox we have. hello@ stood here from 2026-11-20 and never took mail ("Address not found"); test an address by a mail to it before it is printed
TAGLINE = "Cash back rates, sign-up bonuses and card fees, each with its source and the day it was read."   # owner chat 2026-12-22; it was "Straight answers on whether a travel card or program is worth it for you."
INDEXNOW_KEY = "7c1e5b0a9d4f4e3aa6b2c8d91f0e4a57"
ANALYTICS = (ROOT / "analytics.html").read_text() if (ROOT / "analytics.html").exists() else ""
# Owner 2026-12-21: from Dec 14 the operators' checker opened the home page every 4 hours and Google Analytics counted it as 6 new,
# engaged visitors a day, so the count of real people looked steady while it fell. An automated browser is not a visitor: it is left
# out of the count on every ordinary page. The /go/ pages keep the block exactly as it was.
_GPC = "if(navigator.globalPrivacyControl)off=true;"
PAGE_ANALYTICS = ANALYTICS.replace(_GPC, _GPC + "\nif(navigator.webdriver||/FleetQA|HeadlessChrome/.test(navigator.userAgent))off=true;")
VERIFY = (ROOT / "verify.html").read_text() if (ROOT / "verify.html").exists() else ""

LINKS = json.loads((ROOT / "links.json").read_text())
# Owner 2026-12-22 (a helper read all 274 Capital One Shopping buttons as a stranger): nothing beside them said that the extension the $80 asks for cannot
# be added on an Android phone, which our own page on phones does say (/capital-one-shopping-referral-bonus-on-a-phone/, terms read December 21).
COS_WHERE = "on a computer or an iPhone"
COS_ANDROID = f" The extension can be added {COS_WHERE}; no page we read names one for Android phones."


def _chase_offer():
    """The Chase "top" line and "offer" sentence, from the newest referral-page rows of research/card-offers.csv, so the
    date and the figures are the newest reading on every build. Returns None (links.json text stays) when there is no reading."""
    try:
        import csv
        rows = list(csv.DictReader((ROOT / "research" / "card-offers.csv").open()))
        pref = [r for r in rows if r["card"] == "Chase Sapphire Preferred" and r["source"] == "referral" and r["points"]]
        if not pref:
            return None
        day = max(r["date"] for r in pref)
        now = {(r["card"], r["source"]): r for r in rows if r["date"] == day and r["points"]}

        def say(r, unit):
            t = f'{r["points"]}{unit}'
            if r["spend"]:
                t += f' after {r["spend"]} of purchases in the first {r["months"]} months'
            return t
        p, res = now[("Chase Sapphire Preferred", "referral")], now.get(("Chase Sapphire Reserve", "referral"))
        text = (f'When checked on {date.fromisoformat(day).strftime("%B %-d, %Y")}, this referral page showed '
                f'{say(p, " bonus points on Sapphire Preferred")}')
        text += f', and {say(res, " on Sapphire Reserve")}.' if res else "."
        same = [c for c in ("Chase Sapphire Preferred", "Chase Sapphire Reserve")
                if (c, "referral") in now and (c, "public") in now and now[(c, "referral")]["points"] == now[(c, "public")]["points"]]
        if len(same) == (2 if res else 1):
            text += f" Chase's public page showed the same {'point figure' if len(same) == 1 else 'point figures'} that day."
        return text
    except Exception:
        return None


if "chase" in LINKS and _chase_offer():
    LINKS["chase"]["top"] = _chase_offer()
    LINKS["chase"]["offer"] = _chase_offer() + " Offers change, so read the page."


def _rakuten_join_text():
    """Rakuten's join text ("top" and "offer") with its two dates moved forward to the newest confirmed readings, on every
    build (owner 2026-12-20: the text beside the button still said December 17 on pages headed December 20).
    The refer-a-friend date follows research/program-offers.csv, and only when the newest Rakuten row states the bonus and
    condition redate_bonus.py checks. The $10 welcome-bonus date follows `checked:` on the December sign-up bonus page, which
    redate_bonus.py moves only on a morning all three readings held. A date only moves forward, never past the last day to
    join that the text itself names, and a place not found exactly once is left as it is. links.json is not written and its
    url is not touched: only the text held in memory changes. Returns {"top": ..., "offer": ...}, or {} to leave both alone."""
    try:
        import redate_bonus as rb
        from datetime import datetime
        day_re = r"((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4})"
        to_day = lambda s: datetime.strptime(s, "%B %d, %Y").date()
        r = LINKS["rakuten"]
        january = next_terms.join_text(r["top"], r["offer"], r["we_get"])
        if january:
            return january
        rows = [x for x in csv.DictReader((ROOT / "research" / "program-offers.csv").open()) if x["program"] == "Rakuten"]
        newest = max(rows, key=lambda x: x["date"])
        if newest["bonus_as_stated"] != rb.REFER_BONUS or newest["condition_as_stated"] != rb.REFER_CONDITION:
            return {}  # the offer on Rakuten's page changed: the text is the owner's to rewrite, not a date to move
        refer = date.fromisoformat(newest["date"])
        last = re.findall(r"last day to join on this offer is " + day_re, r["top"])
        if len(last) != 1 or refer > to_day(last[0]):
            return {}
        out = {}
        for k in ("top", "offer"):
            t, pat = r[k], re.compile(r"When checked on " + day_re + ",")
            found = pat.findall(t)
            if len(found) != 1:
                return {}
            if refer > to_day(found[0]):
                t = pat.sub(f"When checked on {refer:%B} {refer.day}, {refer.year},", t)
            out[k] = t
        m = re.search(r"^checked: (\d{4}-\d\d-\d\d)$", (ROOT / "content" / "rakuten-sign-up-bonus-december-2026.md").read_text(), re.M)
        pat = re.compile(r"showed a \$10 welcome bonus on ((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2})\.")
        found = pat.findall(out["top"])
        if m and len(found) == 1:
            welcome = date.fromisoformat(m.group(1))
            old = datetime.strptime(f"{found[0]}, {welcome.year}", "%B %d, %Y").date()
            if old < welcome <= to_day(last[0]):
                out["top"] = pat.sub(f"showed a $10 welcome bonus on {welcome:%B} {welcome.day}.", out["top"])
        return out
    except Exception:
        return {}


if "rakuten" in LINKS:
    _url_before = LINKS["rakuten"]["url"]
    LINKS["rakuten"].update(_rakuten_join_text())
    assert LINKS["rakuten"]["url"] == _url_before, "the Rakuten referral link must never change in a build"


def _cos_join_text():
    """Capital One Shopping's join text ("top" and "offer") with the offer terms and the day they were last read (owner 2026-12-21: on 404 pages
    the box beside the button still gave December 16 and December 1, on pages headed December 21). The day is `checked:` on the referral-link
    page, which moves only when all the offer terms were read again and still hold (research/private/cos_terms.py offer, by hand in the browser
    pane, never by script). If the amount or a condition changes, this text is the owner's to rewrite. links.json is not written, its url is
    not touched: only the text held in memory changes. {} leaves both as they are in links.json."""
    try:
        m = re.search(r"^checked: (\d{4}-\d\d-\d\d)$", (ROOT / "content" / "capital-one-shopping-referral-link-december-2026.md").read_text(), re.M)
        if not m or m.group(1) < "2026-12-21":
            return {}
        d = date.fromisoformat(m.group(1))
        said = (f"Capital One Shopping is free and does not need a Capital One card. When checked on {d:%B} {d.day}, {d.year}, its offer terms gave $80 in "
                "rewards to a new user who joins through a member's link, installs the browser extension within 7 days on a device that has never had it and spends at least $10 "
                "within 30 days of installing it (21 on an iPhone, to be safe)")
        return {"top": said + "; its help center also lists regular use of the extension for 90 days." + COS_ANDROID,
                "offer": said + ". Its help center also lists a verified email and regular use of the extension for 90 days."
                                + COS_ANDROID + " Read the terms on the page before you count on it."}
    except Exception:
        return {}


if "capitaloneshopping" in LINKS:
    _url_before = LINKS["capitaloneshopping"]["url"]
    LINKS["capitaloneshopping"].update(_cos_join_text())
    assert LINKS["capitaloneshopping"]["url"] == _url_before, "the Capital One Shopping referral link must never change in a build"


def _tcb_join_text():
    """TopCashback's join text with the day its own pages were last read (owner 2026-12-23: the box still gave December 1, on pages that say December 21).
    The day is taken from two sentences on /does-topcashback-have-a-sign-up-bonus/ that state the same facts, and only while both are there word for
    word with one and the same day; they move only when somebody read those pages again. links.json is not written, its url is not touched."""
    try:
        from datetime import datetime
        t, day = (ROOT / "content" / "does-topcashback-have-a-sign-up-bonus.md").read_text(), r"([A-Z][a-z]+ \d{1,2}, \d{4})"
        a = re.findall(r"TopCashback's refer-a-friend page and terms, read " + day + r", give \$10 to the member who refers and name no bonus for the friend\.", t)
        b = re.findall(r"As read on " + day + r", two TopCashback partner join pages offered new members \$25 after earning \$10 in cash back within 180 days\.", t)
        if len(a) != 1 or a != b:
            return {}
        out, pat, on = {}, re.compile(r"When read on " + day + ", TopCashback's refer-a-friend page and terms stated none"), lambda s: datetime.strptime(s, "%B %d, %Y")
        for k in ("top", "offer"):
            found = pat.findall(LINKS["topcashback"][k])
            if len(found) != 1:
                return {}
            out[k] = LINKS["topcashback"][k].replace(f"When read on {found[0]},", f"When read on {a[0]},") if on(found[0]) < on(a[0]) else LINKS["topcashback"][k]
        return out
    except Exception:
        return {}


if "topcashback" in LINKS:
    _url_before = LINKS["topcashback"]["url"]
    LINKS["topcashback"].update(_tcb_join_text())
    assert LINKS["topcashback"]["url"] == _url_before, "a referral link must never change in a build"


def _follow_reading(key, program, bonus, condition):
    """The join text of a program whose page program_offers.py reads every morning: its "When checked on <day>," follows the newest reading, and
    only while that reading states exactly the bonus and condition the text gives (owner 2026-12-21: BeFrugal's box said December 3 and Fetch's
    December 10 although both pages are read daily). Forward only; a text without exactly one such date is left alone; links.json is not written."""
    try:
        from datetime import datetime
        rows = [x for x in csv.DictReader((ROOT / "research" / "program-offers.csv").open()) if x["program"] == program]
        newest = max(rows, key=lambda x: x["date"])
        if (newest["bonus_as_stated"], newest["condition_as_stated"]) != (bonus, condition):
            return {}
        day, out = date.fromisoformat(newest["date"]), {}
        pat = re.compile(r"When checked on ([A-Z][a-z]+ \d{1,2}, \d{4}),")
        for k in ("top", "offer"):
            t = LINKS[key][k]
            found = pat.findall(t)
            old = datetime.strptime(found[0], "%B %d, %Y").date() if len(found) == 1 else day
            if old < day:   # what the daily reading does not cover keeps the day it was read on
                t = t.replace("on its general join form said", f"on its general join form, read {old:%B} {old.day}, said")
                t = pat.sub(f"When checked on {day:%B} {day.day}, {day.year},", t)
            out[k] = t
        return out
    except Exception:
        return {}


for _key, _program, _bonus, _condition in (("befrugal", "BeFrugal", "$10", "once they earn $10 in Cash Back"),
                                           ("fetch", "Fetch", "typically 2,000 points", "use your link or enter your unique code before they snap their first receipt")):
    if _key in LINKS:
        _url_before = LINKS[_key]["url"]
        LINKS[_key].update(_follow_reading(_key, _program, _bonus, _condition))
        assert LINKS[_key]["url"] == _url_before, "a referral link must never change in a build"
TOPICS = {
    "amex": {"slug": "amex-platinum", "label": "Amex Platinum",
             "blurb": "The $895 card: who gets their money back, and who does not."},
    "chase": {"slug": "chase-sapphire", "label": "Chase Sapphire",
              "blurb": "Preferred or Reserve, for people who travel a few times a year."},
    "amexcards": {"slug": "amex-cards", "label": "Other Amex cards", "nav": "Amex cards",
                  "blurb": "Gold, Delta, Hilton, Marriott and Blue Cash: which fee pays off, and for whom."},
    "rakuten": {"slug": "rakuten", "label": "Rakuten",
                "blurb": "Cash back or Amex points, and how the sign-up bonus really works."},
    "trips": {"slug": "hawaii-and-golf-trips", "label": "Hawaii & golf trips", "nav": "Trips",
              "blurb": "Points, lounges, hotel credits and bag fees for a Hawaii week or a golf trip."},
    "compare": {"slug": "card-comparisons", "label": "Card comparisons", "nav": "Compare",
                "blurb": "Two cards side by side, with the sums for the way you spend and travel."},
    "more": {"slug": "other-cash-back-sites", "label": "Other cash back sites", "nav": "More",
             "blurb": "Cash back sites besides Rakuten: how they pay, what it takes, and the catch."},
    "points": {"slug": "using-points", "label": "Using points", "nav": "Points",
               "blurb": "What Amex and Chase points are worth, where to move them, and when to pay cash."},
}

LIVE_TOPICS = set()
PLAT_HUB_LINK = True  # owner review 2026-12-11


def _store_rates():
    """slug -> (store, rate, day) from the newest reading in research/rakuten-rates.csv, if it is at most 2 days old."""
    out = {}
    try:
        import csv as _csv
        import rates as _rates
        rows = list(_csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")))
        last = max(r["date"] for r in rows)
        if (date.today() - date.fromisoformat(last)).days > 2:
            return out
        slug = {s[0]: s[2] for s in _rates.STORES}
        for r in rows:
            if r["date"] == last and slug.get(r["store"]):   # "None" and dollar readings too (2026-12-01)
                out[slug[r["store"]]] = (r["store"], r["rate"], last)
    except Exception:
        pass
    return out


STORE_RATES = _store_rates()


def _readings_by_name():
    """(store name -> {day: rate}, newest day read) from research/rakuten-rates.csv. ({}, "") when the file cannot be read."""
    hist, last = {}, ""
    try:
        import csv as _csv
        for r in _csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")):
            hist.setdefault(r["store"], {})[r["date"]] = r["rate"]
            last = max(last, r["date"])
    except Exception:
        return {}, ""
    return hist, last


RATE_HIST, RATE_DAY = _readings_by_name()


def _plain_rate(rate):
    """A reading inside a list or a title: 'None' -> 'none', 'Up to 12%' -> 'up to 12%'."""
    return "none" if rate == "None" else rate[0].lower() + rate[1:]


_BF = {}


def bf_tokens(text, where=""):
    """Owner chat 2026-12-21 (the owner: "find out why chatgpt is sending less traffic and fix it today"): /befrugal-vs-rakuten/
    still said "a tie by count" from its December 14 reading while the morning's count was BeFrugal 224, Rakuten 48, and
    ChatGPT had stopped naming it. A page writes these and every build fills them from the same count that
    /rakuten-vs-befrugal-rates-today/ states (extras_befrugal.facts), so the count cannot go stale:
      {{bf:both}} {{bf:higher}} {{bf:rakuten}} {{bf:same}} {{bf:notcompared}}   stores read on both sites and how they split
      {{bf:day}}                                                             the day of that reading, written out
      {{bf:verdict}}                                                         one short sentence: who is higher at more stores
      {{bf:new}}                                                             a paragraph for somebody new to both sites: where a first order brings more (extras_tools.newcomer); empty between two offers
      {{bf:first}} {{bf:firstahead}} {{bf:firstgap}}                           stores whose page shows a new member's first-order rate; where the page's figure is above Rakuten's; the usual gap
      {{bf:most}}                                                            what that rate adds to a first order, by the terms of all these stores: "at most $6"
      {{rkrate:Store}} {{bfrate:Store}} {{bfwho:Store}}                      one store: what every order earns at each site and the higher one
      {{bf:plus}}                                                            a sentence (with a space before it) naming the stores whose rate held for that day only, or nothing
      {{bfcond:Store}}                                                       BeFrugal there in words: "7% for up to $120 of a new member's first order, then 2%", or "4%"
      {{bfstd:Store}}                                                        BeFrugal's standard rate there, also on a day with a rate for that day only
      {{bfday:Store|Store}}                                                  a sentence (with a space before it): at which of these stores the rate held for that day only; or nothing
      {{bfeven:Store}}                                                       the same on such a day: up to which order BeFrugal brings more than Rakuten; or nothing
      {{bfspend:Store|Store}}                                                a table: what a first order at each store has to come to for $10 and for $20 of cash back
      {{bf:bfmid}} {{bf:bfmidn}} {{bf:rkmid}} {{bf:rkmidn}}                  each site's middle rate at those stores, and at how many it shows a percentage
      {{bfearn:100}} {{rkearn:100}}                                          what an order of that many dollars earns at the middle rate
    A store that was never read at both sites stops the build, so a typo is seen the same day. One that is only missing this morning (a page that did not answer, a store that has
    left one of the sites) prints "not read that day" and a NOTE: it must not stop a morning's publish (owner 2026-12-23)."""
    if "{{bf" not in text and "{{rkrate:" not in text and "{{rkearn:" not in text:
        return text
    if not _BF:
        import sys as _sys
        f = extras_befrugal.facts(_sys.modules[__name__])
        if not f:
            raise SystemExit(f"a BeFrugal token is used but BeFrugal's file has no reading ({where})")
        hi, rk, same = len(f["gaps"]), f["rk_wins"], f["ties"]
        import statistics as _st
        top = lambda v: float(re.search(r"([\d.]+)%", v).group(1)) if v and "%" in v else 0.0
        mine = {"bf": [top(c) for _, _, c, _ in f["both"] if top(c)], "rk": [top(a) for _, a, _, _ in f["both"] if top(a)]}
        for k, v in mine.items():
            _BF["_" + k] = _st.median(v)
            _BF.update({k + "mid": f"{_st.median(v):g}%", k + "midn": len(v)})
        _BF.update({"both": len(f["both"]), "higher": hi, "rakuten": rk, "same": same,
                    "notcompared": len(f["both"]) - hi - rk - same,
                    "day": date.fromisoformat(str(f["day"])).strftime("%B %-d, %Y"),
                    "verdict": ("BeFrugal, by count." if hi > rk * 1.1 else "Rakuten, by count." if rk > hi * 1.1
                                else "It is close to a tie by count."),
                    "new": (lambda n: f"**New to both sites?** {n['p']}" if n else "")(extras_tools.newcomer(extras_tools._b())),
                    "stores": {st: (a, c, who) for st, a, c, who in f["both"]}})
        fo = first_order_facts(str(f["day"]), [(st, a, c, who) for st, a, c, who in f["both"]])
        _BF.update({"first": fo.get("n", 0), "firstahead": fo.get("ahead", hi), "firstgap": fo.get("gap", "0"), "most": fo.get("most", ""), "plus": fo.get("plus", "")})

    def count(m):
        if m.group(1) not in _BF or m.group(1) == "stores":  # the raw middle rates begin with an underscore: not reachable from a page
            raise SystemExit(f"{{{{bf:{m.group(1)}}}}} is not a known token ({where})")
        return str(_BF[m.group(1)])

    def gone(st, token):
        if st not in RATE_HIST or not any(st in v for v in BF_SHOWN.values()):
            raise SystemExit(f"{{{{{token}}}}} names {st}, a store that was never read on both sites ({where})")
        print(f"NOTE: {{{{{token}}}}} names {st}, which was not read on both sites this morning ({where})")

    def store(m):
        st = _BF["stores"].get(m.group(2).strip())
        if not st:
            gone(m.group(2).strip(), m.group(1))
            # Owner 2027-01-01: at Nike both sites were read on New Year's Day and neither paid; the table said "not read that day" for both. A page that was opened and gave no rate says so.
            rk = {str(d): r for d, r in (RATE_HIST.get(m.group(2).strip()) or {}).items()}.get(max(BF_SHOWN), "Not read that day")
            return {"bfwho": "Not compared", "bfeven": "", "rkrate": rk, "bfrate": "No rate found"}.get(m.group(1), "no rate found")
        if m.group(1) == "rkrate":
            return st[0]
        if m.group(1) == "bfrate":
            return st[1]
        if m.group(1) == "bflow":   # the same inside a sentence: "up to 15%"
            return _plain_rate(st[1])
        if m.group(1) == "bfcond":
            return bf_who(m.group(2).strip(), max(BF_BY_DAY)) or _plain_rate(st[1])
        if m.group(1) == "bfstd":   # without a rate that holds for one day only
            x = bf_on(m.group(2).strip(), max(BF_BY_DAY)) or {}
            return f"{'Up to ' if x['upto'] else ''}{x['rest']:g}%" if x.get("rest") is not None else st[1]
        if m.group(1) == "bfeven":
            x, r = bf_on(m.group(2).strip(), max(BF_BY_DAY)) or {}, _pct(st[0])
            if x.get("rest") is None or not x["cap"] or x["upto"] or not r or st[0].startswith("Up to") or not x["base"] > r > x["rest"]:
                return ""
            return f" So BeFrugal brings more on an order of up to ${x['cap'] * (x['base'] - x['rest']) / (r - x['rest']):,.0f}, Rakuten on a larger one."
        return {"befrugal": "BeFrugal", "rakuten": "Rakuten", "tie": "Same"}.get(st[2], "Not compared")

    def spend(m):
        """What one first order has to come to for $10 and $20 of BeFrugal's cash back: its first-order rate up to its limit, the standard rate after that."""
        import math
        day_, rows = max(BF_BY_DAY), []
        for st in m.group(1).split("|"):
            if st not in _BF["stores"]:
                gone(st, "bfspend")
                continue
            x = bf_on(st, day_)
            if not x or x["own"] or x["only"] or x["upto"] or not x["base"]:
                continue   # an "up to" rate, a rate for the store's own new customers or a flat amount says nothing about one order
            top, then = x["first"] or x["base"], x["base"] if x["first"] else x["rest"] or x["base"]
            cap = x["cap"] or (int(x["extra"] * 100 / (top - then)) if x["extra"] and top > then else 0)
            need = lambda goal: goal * 100 / top if not cap or cap * top / 100 >= goal else cap + (goal - cap * top / 100) * 100 / then
            says = f"{top:g}% on up to ${cap:,}, then {then:g}%" if cap and then != top else f"{top:g}%"
            rows.append((need(10), f"| {st}: {says} | ${math.ceil(round(need(10), 2)):,} | ${math.ceil(round(need(20), 2)):,} |"))
        return "| Store and rate for a first order | Spend for $10 | Spend for $20 |\n|---|---|---|\n" + "\n".join(r for _, r in sorted(rows)) if rows else "This morning all of these stores show \"up to\" rates."

    def one_day(m):
        """Of the stores named, those whose rate held for that day only, with their standard rates; or nothing."""
        names, rates = [], []
        for st in m.group(1).split("|"):
            if st not in _BF["stores"]:
                gone(st, "bfday")
                continue
            x = bf_on(st, max(BF_BY_DAY)) or {}
            if x.get("rest") is not None:
                names.append(st); rates.append(f"{'up to ' if x['upto'] else ''}{x['rest']:g}%")
        both = lambda v: ", ".join(v[:-1]) + " and " + v[-1] if len(v) > 1 else "".join(v)
        return f" At {both(names)} BeFrugal's rate was for that day only; its standard {'rates there are' if len(names) > 1 else 'rate there is'} {both(rates)}." if names else ""

    text = re.sub(r"\{\{bfspend:([^}]+)\}\}", spend, text)
    text = re.sub(r"\{\{bfday:([^}]+)\}\}", one_day, text)
    text = re.sub(r"\{\{bf:([a-z]+)\}\}", count, text)
    text = re.sub(r"\{\{(bf|rk)earn:(\d+)\}\}", lambda m: f"${int(m.group(2)) * _BF['_' + m.group(1)] / 100:,.2f}", text)
    return re.sub(r"\{\{(rkrate|bfrate|bflow|bfwho|bfcond|bfstd|bfeven):([^}]+)\}\}", store, text)


# Owner 2026-12-22 (a person asked ChatGPT about a laptop at Best Buy; "up to 9%" says nothing about laptops, which stood at 1% that morning, and our own page still typed
# the rates of the day before): what each kind of item earns, from the lists on the two sites' own store pages (tiers.py, read with the morning's rates).
_LISTS, _BFDAYS = {}, {}
ITEM_NAMES = {"All Other Non-Excluded Items": "All other items that are not excluded", "All Other Items": "All other items", "Other": "All other items",
              "Other (Exclusions Apply. See Terms)": "All other items (exclusions apply)", "Select Categories 4%": "Select categories", "Select Categories 2%": "Select categories"}


def item_list(site, store):
    """(day read, [(rate, [items]), ...]) of a store's own list, percentages first and highest first; None when no list with two rates has been read."""
    if not _LISTS:
        try:
            _LISTS.update(json.loads((ROOT / "research" / "rate-tiers.json").read_text()))
        except Exception:
            _LISTS["_"] = {}
    got = _LISTS.get(site, {}).get(store)
    if not got:
        return None
    rows, every = {}, _bf_every(store, got["day"]) if site == "befrugal" else str
    for r, items in got["tiers"]:
        rows.setdefault(every(r), []).extend(ITEM_NAMES.get(i, i) for i in items)
    return got["day"], sorted(rows.items(), key=lambda x: (not x[0].endswith("%"), -float(re.sub(r"[^\d.]", "", x[0]) or 0)))


def _bf_every(store, day):
    """A function that turns a rate of BeFrugal's page into the one every order earns, line by line as its terms give them (owner 2026-12-23)."""
    rec, x = BF_BOXES.get(store), bf_on(store, day)
    if not rec or rec["kind"] != "new" or not x or not x["first"]:
        return str
    pair = {a: b for _, a, b in rec["rows"]}
    top, std = (max((befrugal_terms.pct(r[k]) or 0) for r in rec["rows"]) for k in (1, 2))
    return lambda r: pair.get(r) or (f"{round(float(r[:-1]) * std / top, 2):g}%" if r.endswith("%") and top else r)


def item_nothing(store):
    """What BeFrugal's terms box names as earning nothing at a store ([] when that box was not read)."""
    item_list("befrugal", store)
    return _LISTS.get("befrugal", {}).get(store, {}).get("not", [])


def item_rows(rows):
    """[(rate, what a $100 order of it earns, the items), ...] as text."""
    return [(r, f"${float(r[:-1]):.2f}" if r.endswith("%") else "a flat amount", "; ".join(dict.fromkeys(i)).replace(" | ", " / ").replace("ASUS Snapdragon SKUs", "ASUS Snapdragon laptops (nine, listed by SKU, the store's item number)")) for r, i in rows]


def item_tokens(text, where=""):
    """{{item:rakuten:Best Buy:Dell Laptops}}  one line of a list ("1%"), or "no line of its own"    {{itemsday:rakuten:Best Buy}}  the day the list was read
    {{raterows:Nike=Nike|Best Buy (not on Apple products)=Best Buy}}   those stores and this morning's rates in two columns, highest first
    {{earnrows:1000|LG.com, an LG TV=LG|Best Buy, a Sony TV=Best Buy/Sony TVs}}  where a purchase of that many dollars earns most on Rakuten this morning, highest first,
      with what a new member's first order comes to; "Store" is its headline, "Store/Item" the line of its list
    {{earnboth:1000|LG.com, an LG TV=LG|Best Buy, a Dell laptop=Best Buy/Dell Laptops/Dell Laptops}}  the same on Rakuten and BeFrugal side by side; the third part is
      BeFrugal's line, "+" for its line of all other items, "-Laptops" for nothing while "Laptops" stands on its list of what earns nothing
    {{upweek:travel sites:Sixt|Agoda}}  which of them show more than a week earlier, a whole sentence
    {{nocash:Walmart|Costco}}  "Walmart and Costco showed no cash back", or their rates once they have one
    {{rkmoves:LG|Sony}}  how far the rate of each store named has moved on Rakuten since this site began to read it
    {{bfruns:Best Buy}}  every morning both sites were read, equal mornings folded into one row; {{bfstat:Best Buy:mornings|bfhigher|bfrange|rkrange|first}}
    {{rebuy:Macy's|2026-12-14|100|70}}  a price that fell: the order of that day sent back and the item bought again, at that morning's and at the newest rate"""
    if not re.search(r"\{\{(item|raterows|earnrows|earnboth|nocash|rkmoves|bfruns|bfstat|rebuy)", text):
        return text
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")

    def day(m):
        got = item_list(m.group(1), m.group(2))
        return long(got[0]) if got else "the last reading"

    def days(store):
        if store not in _BFDAYS:
            bf, rk = {d: _trim(v[store]) for d, v in BF_BY_DAY.items() if store in v}, RATE_HIST.get(store, {})
            _BFDAYS[store] = [(d, rk[d], bf[d]) for d in sorted(set(bf) & set(rk)) if d >= "2026-12-03"]
            if not _BFDAYS[store]:
                raise SystemExit(f"{store} was never read on both sites ({where})")
        return _BFDAYS[store]

    def line(site, store, item):
        got, item = item_list(site, store), ITEM_NAMES.get(item, item)   # the store's own name for its line of all other items works too
        return next((r for r, items in (got[1] if got else []) if item in items), "")

    def earn(m):
        dollars, rows = int(m.group(1)), []
        amt = _bonus("rakuten", r"\$(\d+) bonus after you join")
        for part in m.group(2).split("|"):
            label, what = part.rsplit("=", 1)
            store, _, item = what.partition("/")
            if not RATE_HIST.get(store):
                raise SystemExit(f"{{{{earnrows}}}} names {store}, which is not in the readings ({where})")
            day_ = max(RATE_HIST[store])
            rate = line("rakuten", store, item) if item else RATE_HIST[store][day_]
            if day_ != RATE_DAY or not rate:
                continue   # not read this morning, or no longer on the store's list: no row rather than an old one
            n = _pct(rate)
            if n is not None:
                rows.append((n, label, _plain_rate(rate), ("up to " if rate.startswith("Up to") else "") + f"${dollars * n / 100:,.2f}".replace(".00", ""), dollars * n / 100, rate.startswith("Up to")))
        rows.sort(key=lambda x: (-x[0], x[1]))
        both = lambda n, cash, up: "no bonus: nothing earned" if not n else ("up to " if up else "") + f"${cash + int(amt):,.2f}".replace(".00", "")
        what = "Item" if all("/" in part.rsplit("=", 1)[1] for part in m.group(2).split("|")) else "Where"   # lines of one store's list are items, not places
        head = f"| {what} | Rate read {date.fromisoformat(RATE_DAY).strftime('%B %-d')} | Cash back on ${dollars:,} |" + (f" With the ${amt} for a new member |" if amt else "")
        return head + "\n|---|---|---|" + ("---|" if amt else "") + "\n" + "\n".join(
            f"| {label} | {rate} | {cash} |" + (f" {both(n, raw, up)} |" if amt else "") for n, label, rate, cash, raw, up in rows)

    def raterows(m):
        rows = []
        for part in m.group(1).split("|"):
            label, _, store = part.rpartition("=")
            r = (RATE_HIST.get(store) or {}).get(RATE_DAY)
            if store not in RATE_HIST:
                raise SystemExit(f"{{{{raterows}}}} names {store}, which is not in the readings ({where})")
            if r:   # not read this morning: no row rather than an old one
                rows.append((-(_pct(r) or 0), label or store, _plain_rate(r)))
        return (f"| Store | Rakuten's rate, {date.fromisoformat(RATE_DAY).strftime('%B %-d')} |\n|---|---|\n"
                + "\n".join(f"| {label} | {rate} |" for _, label, rate in sorted(rows)))

    def befrugal_for(store, item, line_):
        """BeFrugal's rate for a purchase: its line for the item, or its headline where one rate stands for the whole store; "" when neither says."""
        head = bf_reading(store, RATE_DAY) or ""
        if line_.startswith("-"):
            return "None" if line_[1:] in item_nothing(store) else ""
        if line_ == "+":
            got = item_list("befrugal", store)
            return next((r for r, items in (got[1] if got else []) if any(i.startswith("All other items") for i in items)), "")
        if line_:
            return line("befrugal", store, line_)
        return head if not item or not head.startswith("Up to") else ""

    def earnboth(m):
        dollars, rows = int(m.group(1)), []
        rk50, bf10 = int(_bonus("rakuten", r"\$(\d+) bonus after you join") or 0), 10
        def cell(rate, plus):
            """(what the table says, the amount it is sorted by)"""
            if not rate or _pct(rate) is None:
                return ("not known", 0) if not (rate or "").startswith("None") else ("$0 (no cash back)", 0)
            if rate.startswith("Up to"):   # a headline says nothing about one item
                return f"depends on the item ({_plain_rate(rate)})", 0
            c = dollars * _pct(rate) / 100
            return (f"${c + plus(c):,.2f}".replace(".00", "") + f" (at {rate})", c + plus(c)) if c else ("$0 (no cash back)", 0)
        for part in m.group(2).split("|"):
            label, what = part.rsplit("=", 1)
            store, item, line_ = (what.split("/") + ["", ""])[:3]
            if not RATE_HIST.get(store):
                raise SystemExit(f"{{{{earnboth}}}} names {store}, which is not in the readings ({where})")
            rate = line("rakuten", store, item) if item else RATE_HIST[store].get(RATE_DAY)
            if RATE_DAY not in RATE_HIST[store] or not rate:
                continue   # no reading this morning, or the line has left the store's list: no row rather than an old one
            a, b = cell(rate, lambda c: rk50 if c > 0 else 0), cell(befrugal_for(store, item, line_), lambda c: bf10 if c >= 10 else 0)
            x, said = bf_on(store, RATE_DAY) or {}, befrugal_for(store, item, line_)
            if x.get("first") and not x["own"] and (_pct(said) or 0) > 0 and not said.startswith("Up to"):   # a new member's first order: its own rate, on so much of the order
                f, on_ = round(_pct(said) * x["first"] / x["base"], 2), min(dollars, x["cap"] or dollars)
                c = (on_ * f + (dollars - on_) * _pct(said)) / 100
                over = x["extra"] and c > dollars * _pct(said) / 100 + x["extra"]   # the terms limit what a first order adds, in dollars
                c = dollars * _pct(said) / 100 + x["extra"] if over else c
                c += bf10 if c >= 10 else 0
                b = (f"${c:,.2f}".replace(".00", "") + (f" ({said} and ${x['extra']:g} extra)" if over else f" (at {f:g}%)" if on_ == dollars else f" ({f:g}% on ${on_:,}, then {said})"), c)
            elif x.get("rest") and x["cap"] and dollars > x["cap"] and not said.startswith("Up to"):
                c = (x["cap"] * x["base"] + (dollars - x["cap"]) * x["rest"]) / 100
                c += bf10 if c >= 10 else 0
                b = (f"${c:,.2f}".replace(".00", "") + f" ({x['base']:g}% on ${x['cap']:,}, then {x['rest']:g}%)", c)
            rows.append((max(a[1], b[1]), label, a[0], b[0]))
        rows.sort(key=lambda x: (x[1].endswith("*"), -x[0], x[1]))   # a label with a star is a rate the page calls doubtful: below the others
        return (f"| At the rates of {date.fromisoformat(RATE_DAY).strftime('%B %-d')} | A new Rakuten member gets | A new BeFrugal member gets |\n|---|---|---|\n"
                + "\n".join(f"| {label} | {a} | {b} |" for _, label, a, b in rows))

    def nocash(m):
        got = [(s, (RATE_HIST.get(s) or {}).get(RATE_DAY)) for s in m.group(1).split("|")]
        none = [s for s, r in got if r and _pct(r) in (None, 0)]
        some = [f"{s} showed {_plain_rate(r)}" for s, r in got if r and _pct(r)]
        listed = lambda v: ", ".join(v[:-1]) + " and " + v[-1] if len(v) > 1 else "".join(v)
        return listed(some + ([listed(none) + " showed no cash back"] if none else [])) or "neither was read"

    def moves(m):
        out = []
        for store in m.group(1).split("|"):
            h = RATE_HIST.get(store)
            if not h:
                raise SystemExit(f"{{{{rkmoves}}}} names {store}, which is not in the readings ({where})")
            v = [(_pct(h[d]) or 0.0, d) for d in sorted(h)]
            lo, hi, last = min(v)[0], max(v)[0], v[-1]
            top = [d for x, d in v if x == hi]
            out.append((store, _plain_rate(h[last[1]]) if last[1] == RATE_DAY else "not read", f"{lo:g}%" if lo else "none", f"{hi:g}%", f"{len(top)} of {len(v)}",
                        date.fromisoformat(top[-1]).strftime("%B %-d")))
        first = min(min(RATE_HIST[s]) for s in m.group(1).split("|"))
        return (f"| Store | {date.fromisoformat(RATE_DAY).strftime('%B %-d')} | Lowest read | Highest read | Mornings at the highest | Last seen there |\n"
                "|---|---|---|---|---|---|\n" + "\n".join("| " + " | ".join(r) + " |" for r in out))

    def upweek(m):   # owner 2026-12-30: which of the named stores show more than on the morning a week earlier; a whole sentence, or that none does
        what, stores, was = m.group(1), m.group(2).split("|"), (date.fromisoformat(RATE_DAY) - timedelta(days=7)).isoformat()
        up, both = [], 0
        for s in stores:
            h = RATE_HIST.get(s)
            if not h:
                raise SystemExit(f"{{{{upweek}}}} names {s}, which is not in the readings ({where})")
            now, old = _pct(h.get(RATE_DAY)) if h.get(RATE_DAY) else None, _pct(h.get(was)) if h.get(was) else None
            if now is None or old is None:
                continue
            both += 1
            if now > old:
                up.append((now / (old or 0.5), f"{s} {_plain_rate(h[RATE_DAY])} ({_plain_rate(h[was])})"))
        up = [x for _, x in sorted(up, key=lambda x: -x[0])]
        day_, was_ = (date.fromisoformat(d).strftime("%B %-d") for d in (RATE_DAY, was))
        if not up:
            return f"None of the {both} {what} read on both days showed more on {day_} than on {was_}."
        n = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}.get(len(up), str(len(up)))
        return f"{n.capitalize()} of {both} {what} showed more on {day_} than a week before: " + (", ".join(up[:-1]) + " and " + up[-1] if len(up) > 1 else up[0]) + "."

    higher = lambda a, b: {"befrugal": "BeFrugal", "rakuten": "Rakuten", "tie": "Same"}.get(bf_higher(a, b), "Not compared")

    def runs(m):
        out = []
        for d, a, b in days(m.group(1)):
            if out and out[-1][2:] == [a, b]:
                out[-1][1] = d
            else:
                out.append([d, d, a, b])
        nice = lambda d: date.fromisoformat(d).strftime("%B %-d")
        span = lambda x, y: nice(x) if x == y else f"{nice(x)} to {nice(y) if x[:7] != y[:7] else date.fromisoformat(y).day}"
        return "| Morning read | Rakuten | BeFrugal | Higher |\n|---|---|---|---|\n" + "\n".join(
            f"| {span(x, y)} | {_plain_rate(a)} | {_plain_rate(b)} | {higher(a, b)} |" for x, y, a, b in reversed(out))

    def stat(m):
        h, what = days(m.group(1)), m.group(2)
        rng = lambda k: (lambda v: f"{min(v):g}% and {max(v):g}%" if min(v) != max(v) else f"{v[0]:g}% throughout")([_pct(x[k]) or 0.0 for x in h])
        return {"mornings": str(len(h)), "bfhigher": str(sum(1 for _, a, b in h if higher(a, b) == "BeFrugal")), "bfrange": rng(2), "rkrange": rng(1), "first": long(h[0][0])}[what]

    text = re.sub(r"\{\{itemsday:(rakuten|befrugal):([^}:]+)\}\}", day, text)
    text = re.sub(r"\{\{item:(rakuten|befrugal):([^}:]+):([^}]+)\}\}", lambda m: line(*m.groups()) or "no line of its own", text)
    def rebuy(m):
        store, d0, old, new = m.group(1), m.group(2), float(m.group(3)), float(m.group(4))
        h = RATE_HIST.get(store, {})
        r0, d1 = _pct(h.get(d0) or ""), max(h, default="")
        if not r0 or d1 <= d0:
            raise SystemExit(f"{m.group(0)}: no percentage at {store} on {d0} ({where})")
        r1 = _pct(h[d1]) or 0.0
        up = lambda r: r[0].lower() + r[1:]
        lost, earned = old * r0 / 100, new * r1 / 100
        gain, even = old - new - lost + earned, old * (1 - r0 / 100) / (1 - r1 / 100)
        return "\n".join([f"| Bought at {store} on {long(d0)} for ${old:g}, now ${new:g} | |", "|---|---|",
                          f"| The lower price saves | ${old - new:.2f} |",
                          f"| Cash back lost with the return, at {up(h[d0])} that morning | ${lost:.2f} |",
                          f"| Cash back on the new order, " + (f"at {up(h[d1])}" if r1 else "with no cash back there") + f" on {long(d1)} | ${earned:.2f} |",
                          f"| {'Better' if gain >= 0 else 'Worse'} off by | ${abs(gain):.2f} |", "",
                          "At those two rates " + (f"it pays once the new price is under ${even:.2f}." if even < old else "every lower price pays.")])

    text = re.sub(r"\{\{rebuy:([^|}]+)\|(\d{4}-\d\d-\d\d)\|(\d+)\|(\d+)\}\}", rebuy, text)
    text = re.sub(r"\{\{earnrows:(\d+)\|([^}]+)\}\}", earn, text)
    text = re.sub(r"\{\{earnboth:(\d+)\|([^}]+)\}\}", earnboth, text)
    text = re.sub(r"\{\{raterows:([^}]+)\}\}", raterows, text)
    text = re.sub(r"\{\{nocash:([^}]+)\}\}", nocash, text)
    text = re.sub(r"\{\{rkmoves:([^}]+)\}\}", moves, text)
    text = re.sub(r"\{\{upweek:([^:}]+):([^}]+)\}\}", upweek, text)
    text = re.sub(r"\{\{bfruns:([^}:]+)\}\}", runs, text)
    return re.sub(r"\{\{bfstat:([^}:]+):(mornings|bfhigher|bfrange|rkrange|first)\}\}", stat, text)


_WAIT = {}


def wait_tokens(text, where=""):
    """Owner review 2026-12-21: 'should I wait for a higher Rakuten rate?' answered from this site's own morning readings,
    filled on every build so the count cannot go stale. Window: December 5, 2026 (the first morning about 500 stores were
    read) to the newest reading, stores read on every one of those mornings. A raised spell is a run of mornings at twice
    the store's own middle rate or more that began after the first morning and had ended by the newest.
      {{wait:mornings}} {{wait:stores}} {{wait:never}}          mornings, paying stores read on all of them, stores that never moved
      {{wait:spells}} {{wait:one}} {{wait:onepct}} {{wait:three}}   ended spells, those seen on one morning only (and the share), three or fewer
      {{wait:dec7}} {{wait:dec14}}                               spells that began on Monday December 7 and Monday December 14
      {{wait:highobs}} {{wait:highup}} {{wait:highdown}}         at 10% or more: readings, % higher within 7 mornings, % lower a week on
      {{wait:lowobs}} {{wait:lowup}} {{wait:lowdown}}            the same under 5%
      {{avg:read}} {{avg:pct}} {{avg:median}} {{avg:mean}} {{avg:at2}} {{avg:high}} {{avg:none}}   the newest morning's middle rate"""
    if "{{wait:" not in text and "{{avg:" not in text:
        return text
    if not _WAIT:
        import statistics as _st

        def num(v):
            if v is None:
                return None
            m = re.search(r"([\d.]+)%", v)
            return float(m.group(1)) if m else (0.0 if v == "None" else None)

        days = sorted({d for h in RATE_HIST.values() for d in h if d >= "2026-12-05"})
        if len(days) < 9:
            raise SystemExit(f"a wait token is used but there are too few readings ({where})")
        paying = {}
        for st, h in RATE_HIST.items():
            x = [num(h.get(d)) for d in days]
            if None not in x and max(x) > 0:
                paying[st] = x
        spells = []
        for x in paying.values():
            b, i = _st.median(x), 0
            while b > 0 and i < len(x):
                j = i
                while j < len(x) and x[j] >= 2 * b:
                    j += 1
                if j > i and i > 0 and j < len(x):
                    spells.append((days[i], j - i))
                i = max(j, i + 1)
        w = {"mornings": len(days), "stores": len(paying), "never": sum(len(set(x)) == 1 for x in paying.values()),
             "spells": len(spells), "one": sum(n == 1 for _, n in spells), "three": sum(n <= 3 for _, n in spells),
             "dec7": sum(d == "2026-12-07" for d, _ in spells), "dec14": sum(d == "2026-12-14" for d, _ in spells)}
        w["onepct"] = round(100 * w["one"] / max(1, len(spells)))
        for key, lo, hi in (("high", 10, 1000), ("low", 0.01, 5)):
            obs = up = down = 0
            for x in paying.values():
                for i in range(len(x) - 7):
                    if lo <= x[i] < hi:
                        obs += 1
                        up += max(x[i + 1:i + 8]) > x[i]
                        down += x[i + 7] < x[i]
            w.update({key + "obs": obs, key + "up": round(100 * up / max(1, obs)), key + "down": round(100 * down / max(1, obs))})
        now = [h[days[-1]] for h in RATE_HIST.values() if days[-1] in h]
        pct = [num(v) for v in now if num(v)]
        _WAIT["wait"] = w
        _WAIT["avg"] = {"read": len(now), "pct": len(pct), "median": f"{_st.median(pct):g}%", "mean": f"{_st.mean(pct):.2f}%",
                        "at2": pct.count(2.0), "high": sum(v >= 10 for v in pct), "none": sum(v == "None" for v in now)}

    def fill(m):
        v = _WAIT[m.group(1)].get(m.group(2))
        if v is None:
            raise SystemExit(f"{{{{{m.group(1)}:{m.group(2)}}}}} is not a known token ({where})")
        return f"{v:,}" if isinstance(v, int) else str(v)

    return re.sub(r"\{\{(wait|avg):([a-z0-9]+)\}\}", fill, text)


def card_moves(rows, window=30):
    """Owner review 2027-01-01: on that morning the Citi cards fell from $250 and $300 to $150 and the page's typed sentences still spoke of record highs.
    From our own daily readings: what moved since the reading before, and every card that now pays less than its highest amount in the window."""
    days = sorted({r["date"] for r in rows})
    now, before = days[-1], days[-2] if len(days) > 1 else None
    iso = date.fromisoformat
    say = lambda d, year=True: f"{iso(d):%B} {iso(d).day}" + (f", {iso(d).year}" if year else "")
    amt = lambda r: ("up to " if r["up_to"] else "") + "$" + r["amount"]
    at = lambda d: {r["card"]: r for r in rows if r["date"] == d}
    new, old = at(now), at(before) if before else {}
    down, upw, other = [], [], []
    for c in sorted(set(new) & set(old)):
        a, b = old[c], new[c]
        if amt(a) != amt(b):
            (down if float(b["amount"]) < float(a["amount"]) else upw if float(b["amount"]) > float(a["amount"]) else other).append(f"{c} from {amt(a)} to {amt(b)}")
    parts = [f"{w}: {'; '.join(x)}" for w, x in (("Lower", down), ("Higher", upw), ("Worded differently", other),
             ("No longer listed", [f"{c} ({amt(old[c])} before)" for c in sorted(set(old) - set(new))] if old else []),
             ("New on the list", [f"{c} at {amt(new[c])}" for c in sorted(set(new) - set(old))] if old else [])) if x]
    if not before:
        news = f"This site's first reading of the list is of {say(now)}."
    elif parts:
        news = f"Between this site's readings of {say(before)} and {say(now)}, Rakuten's list changed. " + ". ".join(parts) + "."
    else:
        news = f"No amount on Rakuten's list changed between this site's readings of {say(before)} and {say(now)}."
    inside = [d for d in days if (iso(now) - iso(d)).days <= window]
    top = {}
    for r in rows:
        if r["date"] in inside and (r["card"] not in top or float(r["amount"]) >= float(top[r["card"]]["amount"])):
            top[r["card"]] = r          # >=: the last day at that amount, the rows are in the order of the days
    low = sorted((c for c in top if c not in new or float(new[c]["amount"]) < float(top[c]["amount"])), key=lambda c: (-float(top[c]["amount"]), c))
    since = say(inside[0])
    if low:
        high = (f"Cards that stood below their own highest amount since {since} on {say(now)}:\n\n"
                "| Card | Now | Highest read, last seen |\n|---|---|---|\n" + "\n".join(
                    f"| {c} | {amt(new[c]) if c in new else 'not listed'} | {amt(top[c])}, {say(top[c]['date'])} |" for c in low))
    else:
        high = f"On {say(now)} no card stood below its own highest amount since {since}."
    return {"news": news, "high": high}


_RKCARDS = []


def card_tokens(text, where=""):
    """Owner chat 2026-12-21: what Rakuten pays for opening a credit card changes within days, so a page writes these and every
    build fills them from the newest day in research/rakuten-card-offers.csv (rakuten_cards.py, one reading a day):
      {{rkcards:day}} {{rkcards:listed}} {{rkcards:raised}}   the day read, cards listed, cards above the earlier amount shown
      {{rkcards:top}} {{rkcards:second}} {{rkcards:max}}        the two highest, as "Citi Strata Elite, $325", and the top amount
      {{rkcards:raisedtable}} {{rkcards:table}}               the raised cards (the five highest when none is), and all cards
      {{rkcards:news}} {{rkcards:high}}                         what moved since the reading before, and the cards now below their own
                                                              highest amount in our readings of the last 30 days (card_moves, owner review 2027-01-01)
    No token names a card: Rakuten can drop one any morning, and that must never stop a publish."""
    if "{{rkcards:" not in text:
        return text
    if not _RKCARDS:
        rows = list(csv.DictReader((ROOT / "research" / "rakuten-card-offers.csv").open()))
        last = max(r["date"] for r in rows)
        _RKCARDS.extend(sorted((r for r in rows if r["date"] == last), key=lambda r: (-float(r["amount"]), r["card"])))
    rows = _RKCARDS
    amt = lambda r: ("up to " if r["up_to"] else "") + "$" + r["amount"]
    was = lambda r: "$" + r["was"] if r["was"] else "none shown"
    up = [r for r in rows if r["was"] and float(r["amount"]) > float(r["was"])]
    y, m, d = map(int, rows[0]["date"].split("-"))
    table = lambda rs: "| Card | Rakuten pays | Earlier amount Rakuten shows |\n|---|---|---|\n" + "\n".join(
        f"| {r['card']} | {amt(r)} | {was(r)} |" for r in rs)
    vals = {"day": f"{date(y, m, d):%B} {d}, {y}", "listed": str(len(rows)), "raised": str(len(up)),
            "top": f"{rows[0]['card']}, {amt(rows[0])}", "second": f"{rows[1]['card']}, {amt(rows[1])}", "max": "$" + rows[0]["amount"],
            "raisedtable": table(up or rows[:5]), "table": table(rows)}
    if "{{rkcards:news}}" in text or "{{rkcards:high}}" in text:
        vals.update(card_moves(list(csv.DictReader((ROOT / "research" / "rakuten-card-offers.csv").open()))))

    def one(m):
        if m.group(1) not in vals:
            raise SystemExit(f"{{{{rkcards:{m.group(1)}}}}} is not a known token ({where})")
        return vals[m.group(1)]

    return re.sub(r"\{\{rkcards:([a-z]+)\}\}", one, text)


_RKBONUS = {}


def bonus_tokens(text, where=""):
    """Owner 2026-12-21: /rakuten-sign-up-bonus-history/, filled at every build so it cannot go stale, from three files:
    research/program-offers.csv (this site's own reading of Rakuten's live page, one a day), research/rakuten-offer-period.csv (the
    last day to join as that page states it) and research/rakuten-bonus-reports.csv (what dated public reports said it was, typed once).
      {{rkbonus:now}} {{rkbonus:spend}} {{rkbonus:window}} {{rkbonus:day}} {{rkbonus:by}}   today's amount, the purchases it asks for and in
                                                 how long, the day read, and the last moment to join (or that it has passed)
      {{rkbonus:yes}} {{rkbonus:short}} {{rkbonus:open}} {{rkbonus:wait}}   is today's amount the highest: one word, a phrase, the opening
                                                 sentence, and what the record says about waiting. True both ways round.
      {{rkbonus:days}} {{rkbonus:since}} {{rkbonus:same}}   mornings read, the first of them, and whether the amount moved
      {{rkbonus:month}}   the month and year of the newest reading ("December 2026")
      {{rkbonus:late}}    whether purchases after the last day to join count (owner 12-22: Claude told people they may not)
      {{rkbonus:moved}} {{rkbonus:table}}   the last days the $50 has outlived; every dated amount, newest first
      {{rkbonus:ends}} {{rkbonus:last}} {{rkbonus:others}}   the last moment to join with the day it was read; the same as a table cell; the day the $10 and rakuten.com/50 were read
      {{rkbonus:asktitle}} {{rkbonus:askdesc}} {{rkbonus:next}} {{rkbonus:record}}   owner 12-22: until January's terms are read the history page
                                                 asks and answers "will it go down in January 2027?"; from the first January reading on it is the
                                                 record page it was, by itself. When the page names a later last day in December, it says so."""
    if "{{rkbonus:" not in text:
        return text
    if not _RKBONUS:
        from datetime import datetime
        D = date.fromisoformat
        long = lambda d: f"{d:%B} {d.day}, {d.year}"
        said = lambda t: datetime.strptime(re.search(r"[A-Z][a-z]+ \d{1,2}, \d{4}", t).group(0), "%B %d, %Y").date()
        word = lambda n: ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")[n] if n < 13 else str(n)
        num = lambda v: float(str(v).replace("$", "").replace(",", ""))
        money = lambda v: f"${num(v):g}"
        told = list(csv.DictReader((ROOT / "research" / "rakuten-bonus-reports.csv").open()))
        live = [r for r in csv.DictReader((ROOT / "research" / "program-offers.csv").open())
                if r["program"] == "Rakuten" and r["bonus_as_stated"].strip()]
        period = list(csv.DictReader((ROOT / "research" / "rakuten-offer-period.csv").open()))
        first, last, now = D(live[0]["date"]), D(live[-1]["date"]), money(live[-1]["bonus_as_stated"])
        asks = lambda r: (re.search(r"spend (\$\d+)", r["condition_as_stated"]) or [0, money(r["bonus_as_stated"])])[1]
        spells = []   # the live readings grouped by amount: amount, first day, last day, mornings, what it asked for
        for r in live:
            if spells and spells[-1][0] == money(r["bonus_as_stated"]):
                spells[-1][2], spells[-1][3] = D(r["date"]), spells[-1][3] + 1
            else:
                spells.append([money(r["bonus_as_stated"]), D(r["date"]), D(r["date"]), 1, asks(r)])
        cur = spells[-1]
        top = max([num(r["new_member"]) for r in told] + [num(s[0]) for s in spells])
        high = num(now) >= top
        best = [s for s in spells if num(s[0]) == top]
        n40 = sum(1 for r in told if r["new_member"] == "40")
        seen = sorted({num(r["new_member"]) for r in told} | {num(s[0]) for s in spells})
        # the last days the $50 has outlived: five from dated reports (all read at their source 12-21), then every last day read on the page itself that a later $50 reading passed
        fifty = [D(r["date"]) for r in live if money(r["bonus_as_stated"]) == "$50"]
        gone = [date(2025, 9, 30), date(2025, 12, 31), date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30)]
        # the last day the page still names counts only after a week of $50 readings past it: minutes after midnight the page may just be late
        still = said(period[-1]["ends_as_stated"])
        gone += sorted({d for d in (said(p["ends_as_stated"]) for p in period) if fifty and d < fifty[-1] and (d != still or (fifty[-1] - d).days >= 7)} - set(gone))
        renewed = word(len(set(gone) | {d for d in (said(p["ends_as_stated"]) for p in period) if d < still}))   # 12-28: a last day that was moved before it came was renewed too
        names = [long(d) for d in gone]
        quarterly = all(d.month % 3 == 0 and d.day == (31 if d.month in (3, 12) else 30) for d in gone)
        window = re.search(r"within (\d+ days)", live[-1]["condition_as_stated"])
        ends = period[-1]["ends_as_stated"]
        same = (f"it was {now} on every one of them" if len(spells) == 1 else
                f"the amount moved {word(len(spells) - 1)} time{'' if len(spells) == 2 else 's'}, most recently from {spells[-2][0]} to {now} on {long(cur[1])}")
        table = [(f"| {long(s[1])} to {long(s[2])}: read on {s[3]} mornings" if s[3] > 1 else f"| {long(s[1])}")
                 + f" | {s[0]} | {s[4]} | Rakuten's own page, read by this site |" for s in reversed(spells)]
        mv = extras_extended.moved()
        if mv:   # 2026-12-29: the day the page itself named a later last day, as the older rows name theirs
            table.insert(0, f"| {long(mv['after'].date())}: extended to {long(mv['new'])} | {money(mv['now'])} | {cur[4]} | Rakuten's own page, read by this site |")
        table += [f"| {r['when']} | {money(r['new_member'])} | {money(r['spend']) if re.fullmatch(r'[0-9.]+', r['spend'].strip()) else r['spend'].strip() or 'not stated'} | [{r['by']}]({r['url']}) |" for r in told]
        _RKBONUS.update({
            "now": now, "spend": cur[4], "window": window.group(1) if window else "90 days", "day": long(last),
            "by": (f", and has to join by {ends.replace(' PT ', ' Pacific time on ')}" if said(ends) >= last else
                   f"; the last day to join that Rakuten's terms name, {long(said(ends))}, has passed, and no new last day was posted when the page was read"),
            "late": (f"Purchases made after {long(said(ends))} count too, as long as they fall within the {window.group(1) if window else '90 days'}: "
                     "it is the last day to join, not the last day to shop." if said(ends) >= last else
                     f"The last day to join that Rakuten's terms name, {long(said(ends))}, has passed, and no new last day was posted when its page was read on {long(last)}; "
                     "the amount on the page you join from is the one that counts."),
            "yes": "Yes" if high else "No",
            "short": f"{now} is the highest referral bonus on record" if high else f"{now} now, {money(top)} at its highest",
            "open": (f"Yes. {now} is the highest referral bonus for a new member in this record, which goes back to May 2020: $20 to $30 in 2020 and 2021, "
                     f"$40 {word(n40)} times from May 2021 to April 2025, "
                     + (f"and $50 since September 2025." if now == "$50" else f"$50 from September 2025, and {now} since {long(cur[1])}.") if high else
                     f"No. {now} is not the highest: a new member got {money(top)} through a member's link "
                     + (f"from September 2025 to {long(best[-1][2])}" if top == 50 else f"in this site's readings up to {long(best[-1][2])}")
                     + f". In this record, which goes back to May 2020, the amount has been {', '.join(money(a) for a in seen[:-1])} and {money(seen[-1])}; "
                     f"it has been {now} since {long(cur[1])}."),
            "wait": (f"Nothing in this record has paid a new member more than today's {now}." if high else
                     f"This record does hold a higher amount than today's {now}: {money(top)}, last read on {long(best[-1][2]) if best else 'December 31, 2026'}."),
            "moved": (f"The $50 has outlived {word(len(gone))} last days in a row{', one at the end of each quarter' if quarterly else ''}: "
                      f"{', '.join(names[:-1])} and {names[-1]} all passed, and it was still on offer afterward."
                      + ("" if now == "$50" or not fifty else f" The last morning it was read was {long(fifty[-1])}.")),
            "days": str(len(live)), "since": long(first), "same": same, "iso": last.isoformat(), "month": f"{last:%B} {last.year}",
            "table": "| When | New member got | After spending | Who dated it |\n|---|---|---|---|\n" + "\n".join(table)})
        hundred = " A separate $100 offer, which Rakuten shows to some new visitors only, asks for the browser extension and three purchases of $35 or more."
        ask = last < date(2027, 1, 1)
        kept = (f"The {now} has outlived its last day {word(len(gone))} times in a row" + (", at the end of every quarter since September 2025" if quarterly else "")
                + (", and no referral bonus in this record, which goes back to May 2020, has been higher." if high else ".")) if now == "$50" else ""
        said_next = (f"Rakuten has not said. Its terms name {long(said(ends))} as the last day to join for the {now} and nothing after it. " if said(ends) <= date(2026, 12, 31) else
                     f"Not by Rakuten's own terms: read on {long(last)}, they name {long(said(ends))} as the last day to join for the {now}. ")
        _RKBONUS.update({
            "asktitle": (f"Will the Rakuten {now} sign-up bonus go down in January 2027? History since 2020" if ask else
                         f"Rakuten sign-up bonus history: is {now} the highest it has been?"),
            "askdesc": (f"{'Rakuten has not said' if said(ends) <= date(2026, 12, 31) else 'Not by its own terms'}: the last day to join for the {now} is {long(said(ends))}. "
                        f"It was renewed {renewed} quarters in a row. Every dated amount since May 2020." if ask else
                        f"{'Yes' if high else 'No'}: {_RKBONUS['short']} since May 2020. Every dated amount: $20 to $30, $40 each spring and November, $50 from September 2025."),
            "next": (said_next + kept).strip() if ask else _RKBONUS["open"] + hundred,
            "record": f"## Is {now} the highest it has been?\n\n{_RKBONUS['open']}{hundred}" if ask else ""})
        # owner 12-23: ChatGPT's search showed passages of the join pages that still said "December 5", although the offer is read every morning. Three of the words the
        # January editions use work in December too: the last day to join with the day it was read, and the day the $10 and rakuten.com/50 were last read.
        _RKBONUS.update({"others": next_terms.others_read(), "last": f"{long(said(ends))}, 11:59 PM Pacific",
                         "ends": f"The terms on Rakuten's refer-a-friend page, read {long(D(period[-1]['date']))}, give {ends.replace(' PT ', ' Pacific on ')} as the last moment to join."})
        # owner 12-23: ChatGPT's robot reads a home page twice a day and other pages by a clock of its own, some not for weeks (measured 12-23). So what
        # comes after the last day stands on the home page beforehand, in words that hold on both days: research/home-answers.csv, fourth column.
        _RKBONUS["newyear"] = (f"Rakuten has not said yet. Its page, read {long(last)}, gives the {now} to people who join through {long(said(ends))}. From January 1, 2027 whatever "
                               f"that page then shows counts: it is read that night and printed here." + (f" The {now} has outlived its last day {word(len(gone))} times in a row." if now == "$50" else ""))
        _RKBONUS.update(next_terms.tokens())
        _RKBONUS["_gone"] = tuple(gone)   # for the page in Spanish (extras_spanish.py)
        _RKBONUS["_last"] = (said(ends).isoformat(), long(said(ends)), long(last), said(ends) < last)

    def one(m):
        if m.group(1) not in _RKBONUS:
            raise SystemExit(f"{{{{rkbonus:{m.group(1)}}}}} is not a known token ({where})")
        return _RKBONUS[m.group(1)]

    return re.sub(r"\{\{rkbonus:([a-z]+)\}\}", one, text)


def bonus_last_day():
    """(last day to join as 2026-12-31, the same written out, the day of the newest reading written out, whether it has passed with no new one posted)."""
    bonus_tokens("{{rkbonus:now}}")
    return _RKBONUS["_last"]


def payday_tokens(text):
    """{{payday}}: when an order made on the day of the build is paid, from Rakuten's typical 3 to 14 weeks to confirm and its four dates. Follows the
    calendar, so nobody retypes it. The two rules Rakuten gives do not agree: by its help page (read by hand 2026-12-21) a payment takes in what is confirmed
    before its day, by its blog what is confirmed by the end of the quarter before it. The later date stands first and the earlier one is named as possible
    (owner 2026-12-22; until a second reader found it on 12-23 that held only for orders of a quarter's first weeks, and an order of December 23 "was paid by February 15")."""
    if "{{payday}}" not in text:
        return text
    long = lambda d: f"{d:%B} {d.day}, {d.year}"
    pays = lambda d: next(x for y in (d.year, d.year + 1) for x in (date(y, 2, 15), date(y, 5, 15), date(y, 8, 15), date(y, 11, 15)) if x > d)
    ends = lambda d: date(d.year + (d.month > 9), (d.month - 1) // 3 * 3 % 12 + 5 if d.month < 10 else 2, 15)   # the payment day of the quarter in which it was confirmed: May, August, November, February 15
    t = date.today()
    soon, late, early = ends(t + timedelta(weeks=3)), ends(t + timedelta(weeks=14)), pays(t + timedelta(weeks=3))
    text2 = f"An order made on {long(t)} is paid by {long(soon)}" + (
        f" if the store confirms it in 3 weeks, and by {long(late)} if it takes 14." if soon != late else ", whether the store confirms it in 3 weeks or in 14.")
    if early < soon:
        last = date(early.year, early.month - 1, 1) - timedelta(days=1)
        text2 += f" By Rakuten's help page one confirmed in 3 weeks could be in the payment of {long(early)}; its blog counts only what is confirmed by {last:%B} {last.day} for that one."
    return text.replace("{{payday}}", text2)


def served(text):
    """A script or a style file as a visitor's browser gets it: the same code without our notes (owner chat 2026-12-22: find.js
    carried our working notes to every visitor). Only /* ... */ is taken out; none of our files has these signs inside a string."""
    return re.sub(r"\n(?:[ \t]*\n)+", "\n", re.sub(r"[ \t]*/\*.*?\*/", "", text, flags=re.S)).lstrip("\n")


def period_tokens(text):
    """{{period:month}}, quarter, half, year: the last day of the running period on the day of the build ("February 28"), so that a table of monthly credits never
    names a month that is over. {{period:first}}: "January 31 for the first time", from February 1 only the day. {{period:head}}: the table's heading.
    {{nextpay}}: Rakuten's next payment day. They hold no bar, so they may stand inside {{until:}} (owner chat 2027-01-02: in February nobody may be there to retype them)."""
    if "{{period:" not in text and "{{nextpay}}" not in text:
        return text
    t = date.today()
    last = lambda m: (date(t.year + m // 12, m % 12 + 1, 1) - timedelta(days=1))   # the last day of month m of this year
    say = lambda d: f"{d:%B} {d.day}"
    first = t <= date(2027, 1, 31)
    made = {"month": say(last(t.month)), "quarter": say(last((t.month - 1) // 3 * 3 + 3)), "half": say(last(6 if t.month < 7 else 12)), "year": "December 31",
            "first": say(last(t.month)) + (" for the first time" if first else ""), "head": "First period ends" if first else "This period ends"}
    text = re.sub(r"\{\{period:(\w+)\}\}", lambda m: made[m.group(1)], text)
    pay = next(d for y in (t.year, t.year + 1) for d in (date(y, 2, 15), date(y, 5, 15), date(y, 8, 15), date(y, 11, 15)) if d >= t)
    return text.replace("{{nextpay}}", f"{pay:%B} {pay.day}, {pay.year}")


def until_tokens(text, where=""):
    """{{until:2026-12-28|<words up to the end of that day>|<words from the next day on>}}: a sentence about a last day changes by itself with the first
    build after it (owner chat 2026-12-22: the FSA page gives Walgreens' last day, and nobody should have to retype it on December 29). The calendar
    decides, as with {{payday}}. Either wording may be empty and may hold another mark ({{rate:Store}}), never a bar."""
    if "{{until:" not in text:
        return text
    today, part = date.today().isoformat(), r"((?:[^|{}]|\{\{[^{}|]*\}\})*)"
    text = re.sub(r"\{\{until:(20\d\d-\d\d-\d\d)\|" + part + r"\|" + part + r"\}\}", lambda m: m.group(3 if today > m.group(1) else 2), text)
    if "{{until:" in text:
        raise SystemExit(f"a {{{{until:day|before|after}}}} mark is not written right ({where})")
    return extras_credits.ends(text)   # last: a table holds bars, which no mark may (owner 2026-12-30)


def amex_public_rows():
    """Every reading of the public Platinum and Gold offers (research/amex-public-offers.csv), the newest last. No program reads them (2026-12-23): a new line is typed after somebody has
    read the offer, about once a month or when the news names a change. Read on Amex's own page: source and link stay empty. Read elsewhere: the site's name as it stands in a sentence
    (Doctor of Credit) and the address of the page. 2027-01-15,platinum,"175,000","12,000",6,895,Doctor of Credit,https://..."""
    rows = list(csv.DictReader((ROOT / "research" / "amex-public-offers.csv").open()))
    for r in rows:
        r["source"], r["link"] = ((r.get(k) or "").strip() for k in ("source", "link"))
        if bool(r["source"]) != bool(r["link"]):
            raise SystemExit(f'research/amex-public-offers.csv, {r["date"]} {r["card"]}: an offer read elsewhere needs both, the name (source) and the address (link)')
        r["points"], r["spend"] = (f'{int(r[k].replace(",", "")):,}' for k in ("points", "spend"))
    return rows


def amex_sources(text, read):
    """[(name, day, address)]: a line under a page's sources for each address it does not link yet."""
    for name, day, link in {x[2]: x for x in read if x[2]}.values():
        if "## Sources\n\n" in text and link not in text:
            text = text.replace("## Sources\n\n", f"## Sources\n\n- [{name}: Amex welcome offers, read {amex_long(day)}]({link})\n", 1)
    return text


def amex_new_rows(lines):
    """The table of readings goes on by itself: the newest one, and each one whose place or offer is not the one before it, newest first."""
    what = lambda r: (r["source"], r["points"], r["spend"], r["months"])
    keep = [r for i, r in enumerate(lines) if i == len(lines) - 1 or i == 0 or what(r) != what(lines[i - 1])]
    day = lambda d: f"{date.fromisoformat(d):%B} {int(d[8:])}" + ("" if d < "2027" else f", {d[:4]}")
    asks = lambda r: "" if (r["spend"], r["months"]) == ("12,000", "6") else f' after ${r["spend"]} in {r["months"]} months'
    return "".join(f'| {day(r["date"])} | {r["source"] or "Public page, signed out"} | {r["points"]} points{asks(r)} |\n' for r in reversed(keep))


def amex_tokens(text, where=""):
    """{{amexpub:day}} {{amexpub:platinum}} {{amexpub:gold}}: the public welcome offer in the newest line of research/amex-public-offers.csv, with the day of that reading (owner
    review 2026-12-22). The day is the older one when the two cards were last read on different days. {{amexsrc:platinum|words|other words}}: the first words while the newest line
    was read on Amex's own page, else the second, in which SOURCE becomes the name in that line; its link joins the page's sources. {{amexwhile:platinum:175,000:12,000|words|other
    words}}: the first words as long as the newest public offer is this one, so a typed comparison never outlives the offer it compared. {{amexpub:amexday}}: the last day
    Amex's own page was read; {{amexpub:newrows}}: the readings since December 23, 2026 as table rows."""
    if "{{amexcards}}" in text:
        text = amex_sources(text.replace("{{amexcards}}", amex_cards()), [(r["read_at"], r["read"], r["link"]) for r in csv.DictReader((ROOT / "research" / "amex-cards.csv").open())]
                            + [(r["source"], r["date"], r["link"]) for r in {r["card"]: r for r in amex_public_rows()}.values()])
    if not re.search(r"\{\{amex(pub|src|while):", text):
        return text
    lines = amex_public_rows()
    new = {r["card"]: r for r in lines}
    text = amex_sources(text, [(r["source"], r["date"], r["link"]) for c, r in new.items() if re.search(r"\{\{amex(pub|src|while):(" + c + r"|day\})", text)])
    text = re.sub(r"\{\{amexsrc:(platinum|gold)\|([^|{}]*)\|([^|{}]*)\}\}", lambda m: m.group(3).replace("SOURCE", new[m.group(1)]["source"]) if new[m.group(1)]["source"] else m.group(2), text)
    some = r"((?:[^|{}]|\{\{amexpub:[a-z]+\}\})*)"
    text = re.sub(r"\{\{amexwhile:(platinum|gold):([\d,]+):([\d,]+)\|" + some + r"\|" + some + r"\}\}",
                  lambda m: m.group(4 if (new[m.group(1)]["points"], new[m.group(1)]["spend"]) == (m.group(2), m.group(3)) else 5), text)
    if "{{amexsrc:" in text or "{{amexwhile:" in text:
        raise SystemExit(f"an amexsrc or amexwhile token is not written as amex_tokens reads it ({where})")
    say = {c: (f'as high as {r["points"]} Membership Rewards points after ${r["spend"]} in purchases in the first {r["months"]} months, '
               f'with a{"n" if r["fee"].startswith("8") else ""} ${r["fee"]} annual fee') for c, r in new.items()}
    for c, r in new.items():   # owner chat 2026-12-22: {{amexpub:platinumshort}} for a table cell, {{amexpub:platinumneed}} for the spending alone
        say[c + "short"] = f'As high as {r["points"]} points after ${r["spend"]} in {r["months"]} months'
        say[c + "need"] = f'${r["spend"]} in the first {r["months"]} months'
        say[c + "day"] = date.fromisoformat(r["date"]).strftime("%B %-d, %Y")   # a card's own day (second reader 2026-12-23): "day" is the older of the two
    say["day"] = date.fromisoformat(min(r["date"] for r in new.values())).strftime("%B %-d, %Y")
    say["platinumtop"] = new["platinum"]["points"]
    say["month"] = date.fromisoformat(new["platinum"]["date"]).strftime("%B %Y")
    say["amexday"] = amex_long(max(r["date"] for r in lines if not r["source"]))
    say["newrows"] = amex_new_rows([r for r in lines if r["card"] == "platinum" and r["date"] > "2026-12-22"])

    def one(m):
        if m.group(1) not in say:
            raise SystemExit(f"{{{{amexpub:{m.group(1)}}}}} is not a known token ({where})")
        return say[m.group(1)]
    return re.sub(r"\{\{amexpub:([a-z]+)\}\}", one, text)


def chase_tokens(text, where=""):
    """{{chasepub:day}} {{chasepub:preferred}} {{chasepub:reserve}}: the welcome offer on Chase's own public card pages in the newest reading of
    research/card-offers.csv, one a day; {{chasepub:preferredshort}} for a table cell, {{chasepub:preferredneed}} for the spending alone. Owner chat
    2026-12-22: four pages called the offer of November 20 "today's". The day is the older one when the two cards were last read on different days."""
    if "{{chasepub:" not in text:
        return text
    new = {}
    for r in csv.DictReader((ROOT / "research" / "card-offers.csv").open()):
        if r["source"] == "public" and r["points"]:
            new[r["card"].rsplit(" ", 1)[-1].lower()] = r
    say = {"day": date.fromisoformat(min(r["date"] for r in new.values())).strftime("%B %-d, %Y")}
    for c, r in new.items():
        say[c] = f'{r["points"]} points after {r["spend"]} in purchases in the first {r["months"]} months'
        say[c + "short"] = f'{r["points"]} points after {r["spend"]} in {r["months"]} months'
        say[c + "need"] = f'{r["spend"]} in the first {r["months"]} months'

    def one(m):
        if m.group(1) not in say:
            raise SystemExit(f"{{{{chasepub:{m.group(1)}}}}} is not a known token ({where})")
        return say[m.group(1)]
    return re.sub(r"\{\{chasepub:([a-z]+)\}\}", one, text)


def triple_today(text):
    """{{triple:today}}: whether Rakuten runs Triple Cash Back, by the newest daily reading of its promotions heading (owner 2026-12-25: the answer stood on December 22 for three days)."""
    if "{{triple:today}}" not in text:
        return text
    r = [r for r in csv.DictReader((ROOT / "research" / "rakuten-events.csv").open()) if r.get("headline")][-1]
    d, yes = date.fromisoformat(r["date"]), "triple cash back" in r["headline"].lower()
    said = f'{"Yes," if yes else "No, not"} on {d:%B} {d.day}, {d.year}: the promotions page was headed "{r["headline"]}" that morning.'
    return text.replace("{{triple:today}}", said)


def live_tokens(text, where=""):
    """Owner chat 2026-12-20 (the owner: "there's a lot of stale data every day ... make sure this is fully automated"): a title,
    description or sentence that states a store's Rakuten rate writes {{rate:Store}} in place of the number, and
    {{rates_read}} in place of the day, and every build fills them from the newest reading. A rate written this way
    cannot go stale. A store name that is not in the readings stops the build, so a typo is seen the same day."""
    if "{{" not in text:
        return text
    text = extras_joined.tokens(text, where)   # the page on January 2027, and the sentences that lead to it while it exists (2026-12-23)
    text = extras_reported.tokens(text, where)   # a raised-rate day another site has reported, before, on and after it (owner 2026-12-23); first, because {{until:}} may hold one
    text = extras_claims.tokens(text, where)   # how long each store lets a member report missing cash back (owner 2026-12-22)
    text = extras_pickup.tokens(text, where)   # orders bought online and picked up in the store (owner 2026-12-23)
    text = extras_seen.tokens(text, where)   # a store's own readings as one sentence, in place of the typed history (owner 2026-12-23)
    text = extras_gift.tokens(text, where)   # which stores pay nothing on what is paid with a gift card (owner 2026-12-23)
    text = extras_fsa.tokens(text)   # how many FSA plans name which day (owner 2026-12-23)
    text = extras_code.tokens(text, where)   # what the terms of the stores we have read say about promo codes: counts, lists, the table of the day (owner 2026-12-23)
    text = extras_nofee.tokens(text, where)   # Amex cards with no annual fee: their offers and rates (owner 2026-12-23)
    text = extras_ext.tokens(text, where)   # which shopping extensions pay a new member, and which of them runs where: amounts, days, tables (owner 2026-12-24)
    text = extras_saleday.tokens(text, where)   # the stores of a sale day, by name (owner 2026-12-26)
    text = extras_newyear.tokens(text, where)   # which stores are at their highest rate since December 1, for the days around New Year (owner 2026-12-26)
    text = extras_need.tokens(text, where)   # sign-up bonuses without a bank account or a credit check (owner 2026-12-28)
    text = extras_trip.tokens(text, where)   # which booking site for the hotel, the car, the tours and the flights (owner 2026-12-29)
    text = extras_sums.line(text, Path(where).stem)   # example sums at an old rate say the day's rate under their heading (owner 2027-01-01)
    text = extras_tax.tokens(text, where)   # Rakuten's rates at the tax programs (owner 2027-01-01)
    text = extras_turbo.tokens(text, where)   # TurboTax: what comes back on the federal fee at BeFrugal and at Rakuten (owner 2026-12-28)
    text = triple_today(text)
    text = terms_seen.tokens(text)   # the newest morning on which a store's terms were still the text a person compared with the page (owner 2026-12-23)
    text = item_tokens(chase_tokens(amex_tokens(until_tokens(period_tokens(text), where), where), where), where)
    text = bonus_tokens(card_tokens(wait_tokens(bf_tokens(text, where), where), where), where)
    text = extras_spanish.tokens(text, where)   # the page in Spanish: the offer, its last day and the days of payment in its own words (owner 2026-12-29)
    text = payday_tokens(raises.fill(text, where))   # owner 2026-12-21: how long raised rates last, counted from every morning's reading

    def one(m):
        h = RATE_HIST.get(m.group(1).strip())
        if not h:
            raise SystemExit(f"{{{{rate:{m.group(1)}}}}} names a store that is not in the readings ({where})")
        return _plain_rate(h[max(h)])

    text = re.sub(r"\{\{rate:([^}]+)\}\}", one, text)
    if "{{rates_read}}" in text:
        if not RATE_DAY:
            raise SystemExit(f"{{{{rates_read}}}} used but there is no reading ({where})")
        text = text.replace("{{rates_read}}", date.fromisoformat(RATE_DAY).strftime("%B %-d, %Y"))
    return text


def _open_test_pages():
    """Pages held by a bet with no verdict yet (research/private/experiments.csv). Empty when the file is not there."""
    out = set()
    try:
        import csv as _csv
        for r in _csv.DictReader(open(ROOT / "research" / "private" / "experiments.csv")):
            if (r.get("verdict") or "").strip() in ("", "extended"):
                out.update(x for x in re.split(r"[,;\s]+", r.get("pages") or "") if x)
    except Exception:
        pass
    return out


OPEN_TEST_PAGES = _open_test_pages()


def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _build_lists():
    """What the build needs from the private files: the protected pages with the shape of their titles, and the pages a running test holds.
    The cloud's morning build has no private files. Until 2026-12-22 it therefore shortened no title: on each morning it read first
    (December 19, 21 and 22) about 320 pages showed another title for some 40 minutes, and the search engines were told twice that these
    pages had changed. Now every build on the Mac writes both lists as fingerprints into research/build-lists.json, and a build without
    the private files reads them there; both go through the same comparison. None: no list at all, and no title is shortened."""
    try:
        prot = json.loads((ROOT / "research" / "private" / "protected.json").read_text())
        return {"titles": {fingerprint(k): fingerprint((v or {}).get("title", "")) for k, v in sorted(prot.items())},
                "held": sorted(fingerprint(s) for s in OPEN_TEST_PAGES)}
    except Exception:
        pass
    try:
        got = json.loads(BUILD_LISTS_FILE.read_text())
        return {"titles": dict(got["titles"]), "held": list(got["held"])}
    except Exception:
        return None


BUILD_LISTS_FILE = ROOT / "research" / "build-lists.json"
BUILD_LISTS = _build_lists()
LIVE_ALIASES = {"Kay": "Kay Jewelers"}       # a short name a title uses -> the store as the readings name it
LIVE_SKIP_WORDS = ("bonus", "referral", "sign-up", "join")   # join pages are never touched by this
LIVE_MAX = 8


# 2026-12-30: held by an open test, but the day's rates stood on them before the test began and are not what it tests; without this they would show rates of early December until January 27.
LINE_STAYS = {"rakuten-cash-back-on-airpods-ipad-apple-gifts", "rakuten-smartwatch-cash-back-apple-watch-garmin-samsung"}


# Owner 2026-12-30: a page about one product, where the rate on the front of a store's page is for other goods (Ray-Ban: up to 8% on the front, 2% on Meta glasses, while Meta's own
# store paid 20%). The line under the answer gives the product's own rates, highest first. (what it is, [(words, store, line of its list or None for the whole store)]). Undo: empty this.
OWN_LINE = {"rakuten-ray-ban-oakley-meta-glasses-cash-back": ("Rakuten on Meta glasses", [("Meta's own store", "Meta", None), ("Ray-Ban", "Ray-Ban", "Meta Glasses"), ("Oakley", "Oakley", "Meta Products")])}


# Pages whose answer is "no": the line of headline rates right under it must say that these rates are for other goods (owner 2026-12-30). Facts: the stores' terms at Rakuten, day in the sentence;
# a new reading of the terms (research/private/terms-raw/) changes the sentence by hand. Undo: empty this.
NOT_FOR = {
    "rakuten-cash-back-on-airpods-ipad-apple-gifts": "None of these rates is paid on new AirPods, a new iPad or a new Apple Watch: Apple, Best Buy and Target leave them out by their terms at Rakuten, read December 22 and 23, 2026.",
    "rakuten-cash-back-on-ps5-switch-xbox-consoles": "None of these rates is paid on a console: Best Buy, Target and PlayStation Direct leave consoles out by their terms at Rakuten, read December 22 and 23, 2026.",
    "rakuten-smartwatch-cash-back-apple-watch-garmin-samsung": "Apple's rate is not paid on a new Apple Watch, by its terms at Rakuten, read December 23, 2026.",
}


def own_line(slug, long):
    """(bold words, rest) for a page in OWN_LINE, or None as soon as one of its rates is not from the newest reading: then the line of headline rates stands."""
    what, of = OWN_LINE.get(slug, ("", []))
    got = []
    for words, store, item in of:
        if item:
            li = item_list("rakuten", store)
            r = next((x for x, items in li[1] if item in items), None) if li and li[0] == RATE_DAY else None
        else:
            r = RATE_HIST.get(store, {}).get(RATE_DAY)
        if not re.fullmatch(r"\d+(\.\d+)?%", r or ""):
            return None
        got.append((-float(r[:-1]), words, r))
    return (f"{what}, read {long}:", " " + ", ".join(f"{w} {r}" for _, w, r in sorted(got, key=lambda x: x[0])) + ". What stands below with a day in November is from that day.") if got else None


def multi_today(pg):
    """Owner chat 2026-12-20 (the owner: "there's a lot of stale data every day, does this hurt us ... make sure this is fully
    automated"). On 12-20, 169 of 333 hand-written pages were last checked more than two weeks before, and 23 stated a rate
    in their title or description that the morning's reading no longer showed; three a day were being re-dated by hand.
    This is the same thing store pages already do (store_today), for a page about several stores: when the page is older
    than the newest reading, its short answer opens with one line built from that reading, naming each tracked store in
    the page's title, its rate today, and what it was on the day the page was last checked when that
    differs. The hand-written text under it keeps its own dates. Rebuilt on every build, so it is never older than the
    reading. Not on single-store pages (they have their own line), the holiday pages (their own line), join pages, or a
    page held by an open test. Returns {"html", "text", "day", "long"} or None. Undo: return None here."""
    slug = pg["slug"]
    if not RATE_DAY or pg.get("topic") != "rakuten" or slug in STORE_RATES or (fingerprint(slug) in (BUILD_LISTS or {}).get("held", ()) and slug not in LINE_STAYS):
        return None
    if slug in globals().get("HOLIDAY_SLUGS", {}) or any(w in slug for w in LIVE_SKIP_WORDS) or store_reading(slug):
        return None
    if slug.endswith("-how-it-works"):   # a page about one store, or about Rakuten itself: not a list of stores
        return None
    checked = str(pg.get("bonus_read") or pg.get("checked") or "")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", checked) or checked >= RATE_DAY:
        return None
    if date.fromisoformat(RATE_DAY).strftime("%B %-d, %Y") in pg["title"]:
        return None   # the title already gives today's reading itself ({{rates_read}} and {{rate:Store}} tokens)
    text = pg["title"]   # the title only: a store named in passing in the description is not what the page is about
    found, used = [], text
    for name in sorted((n for n in RATE_HIST if len(n) >= 4 and RATE_DAY in RATE_HIST[n]), key=len, reverse=True):
        m = re.search(r"(?<![\w.])" + re.escape(name) + r"(?![\w])(?! Pay\b)", used)   # "Apple Pay" is not the Apple store
        if m:
            found.append((text.find(name), name))
            used = used.replace(name, " " * len(name))
    for short, name in LIVE_ALIASES.items():
        m = re.search(r"(?<![\w.])" + re.escape(short) + r"(?![\w])", used)
        if m and name in RATE_HIST and RATE_DAY in RATE_HIST[name] and all(n != name for _, n in found):
            found.append((m.start(), name))
    names = [n for _, n in sorted(found)][:LIVE_MAX]
    if not names:
        return None
    then_day = date.fromisoformat(checked)
    parts = []
    for n in names:
        now = RATE_HIST[n][RATE_DAY]
        was = next((RATE_HIST[n][d] for d in (str(then_day - timedelta(days=k)) for k in range(4)) if d in RATE_HIST[n]), None)
        parts.append(f"{n} {_plain_rate(now)}" + (f" ({_plain_rate(was)} on {then_day.strftime('%B %-d')})" if was and was != now else ""))
    long = date.fromisoformat(RATE_DAY).strftime("%B %-d, %Y")
    lead = f"Headline rates in the reading of {long}:"
    rest = f" {', '.join(parts)}. {NOT_FOR[slug] + ' ' if slug in NOT_FOR else ''}The rest of this page is as checked on {then_day.strftime('%B %-d, %Y')}."
    lead, rest = own_line(slug, long) or (lead, rest)
    return {"html": f"<p><strong>{esc(lead)}</strong>{esc(rest)}</p>", "text": lead + rest, "day": RATE_DAY, "long": long}


def _tracked():
    """How many stores the newest reading in research/rakuten-rates.csv covers."""
    try:
        import csv as _csv
        rows = list(_csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")))
        last = max(r["date"] for r in rows)
        return sum(1 for r in rows if r["date"] == last)
    except Exception:
        return 80


TRACKED = _tracked()


def _store_history():
    """key -> [(day, rate), ...] oldest first: every reading of that store in research/rakuten-rates.csv.
    The key is the store's page slug; when several stores share one page (Expedia and Booking.com; Dell, HP and
    Lenovo) it is "slug#Store", so their readings are never mixed and the shared page gets no single-store history."""
    out = {}
    try:
        import csv as _csv
        import rates as _rates
        shared = {s[2] for s in _rates.STORES if sum(1 for x in _rates.STORES if x[2] == s[2]) > 1}
        slug = {s[0]: (s[2] + "#" + s[0] if s[2] in shared else s[2]) for s in _rates.STORES}
        for r in _csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")):
            if r["store"] in slug:
                out.setdefault(slug[r["store"]], []).append((r["date"], r["rate"]))
        for v in out.values():
            v.sort()
    except Exception:
        pass
    return out


STORE_HISTORY = _store_history()


def history_html(slug):
    h = STORE_HISTORY.get(slug, [])
    if len(h) < 2:
        return ""
    # keep the first reading, every day the rate changed, and the newest reading; newest first, 30 rows at most
    keep = [h[0]] + [h[i] for i in range(1, len(h)) if h[i][1] != h[i - 1][1]]
    if keep[-1] != h[-1]:
        keep.append(h[-1])
    rows = ""
    for i in range(len(keep) - 1, max(-1, len(keep) - 31), -1):
        d, r = keep[i]
        note = "first reading" if i == 0 else ("no change since the row below" if r == keep[i - 1][1] else f"was {keep[i - 1][1][0].lower() + keep[i - 1][1][1:]}")
        rows += f"<tr><td>{date.fromisoformat(d).strftime('%b %-d, %Y')}</td><td>{esc(r)}</td><td>{esc(note)}</td></tr>"
    changes = len(keep) - 1 - (1 if keep[-1][1] == keep[-2][1] else 0)
    first = date.fromisoformat(h[0][0]).strftime("%B %-d, %Y")
    return (f'<h2>Rate history</h2><p>We read the headline rate on this store\'s Rakuten page once a day. Since {first} it has been read '
            f'{len(h)} times and changed {changes} time{"" if changes == 1 else "s"}. The table shows the first reading, each day it changed, and the newest reading. <a href="{BASE}rakuten-rate-history/">History for every store</a>.</p>'
            f'{extras_data.chart_html(h)}'
            f'<div class="tablewrap"><table><thead><tr><th>Day read</th><th>Headline rate</th><th>Change</th></tr></thead><tbody>{rows}</tbody></table></div>')

def _pct(rate):
    """Headline rate as a number: 'Up to 8%' -> 8.0, 'None' -> 0.0, anything else (a dollar amount) -> None."""
    if rate == "None":
        return 0.0
    m = re.fullmatch(r"(?:Up to )?([\d.]+)%", rate)
    return float(m.group(1)) if m else None


def _say(rate):
    return "no cash back" if rate == "None" else rate[0].lower() + rate[1:]


OLD_READINGS = True   # False = the rule until 2026-12-22: no category page and no page of highest rates once the newest reading is over 2 days old


def _reading_day():
    """The day the age of a reading is counted from on pages that must stay: today, or the newest reading's own day once every reading is over 2 days
    old. Such a page then shows the last readings there are and names their day, instead of going away (owner 2026-12-22: people and assistants open
    these addresses, and all_ran.py stops a publish that would lose one)."""
    days = [h[-1][0] for h in STORE_HISTORY.values() if h]
    if OLD_READINGS and days and (date.today() - date.fromisoformat(max(days))).days > 2:
        return date.fromisoformat(max(days))
    return date.today()


def standing(slug, on=None, upto=None):
    """Where a store's newest reading stands among all of its daily readings: (kind, plain sentence), or None.
    kind is 'high', 'low', 'mid' or 'flat'. Needs 3 readings, all percentages, the newest at most 2 days old: counted from today, or from the day
    `on` on a page that stays when readings are missing (_reading_day). upto: only the readings up to that day count."""
    h = [x for x in STORE_HISTORY.get(slug, []) if not upto or x[0] <= upto]
    if len(h) < 3 or ((on or date.today()) - date.fromisoformat(h[-1][0])).days > 2:
        return None
    nums = [_pct(r) for _, r in h]
    if any(n is None for n in nums):
        return None
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    n, cur, hi, lo = len(h), nums[-1], max(nums), min(nums)
    since = nice(h[0][0])
    hi_d, hi_r = [(d, r) for (d, r), x in zip(h, nums) if x == hi][-1]
    lo_d, lo_r = [(d, r) for (d, r), x in zip(h, nums) if x == lo][-1]
    if hi == lo:
        return "flat", f"It showed the same headline rate on all {n} days we read it since {since}."
    if cur == hi:
        return "high", f"That is the highest of our {n} daily readings since {since}; the lowest was {_say(lo_r)}, last seen {nice(lo_d)}."
    if cur == lo:
        return "low", f"That is the lowest of our {n} daily readings since {since}; the highest was {_say(hi_r)}, last seen {nice(hi_d)}."
    return "mid", f"In our {n} daily readings since {since} it has ranged from {_say(lo_r)} to {_say(hi_r)} (the high last seen {nice(hi_d)})."


# How each category in research/store-categories.csv reads in a sentence ("at shoe stores"). Any other category
# reads as "<category> stores". The category "other" gets no page.
CAT_PHRASE = {"shoes": "shoe stores", "pets": "pet stores", "travel": "travel sites",
              "sporting goods and outdoors": "sporting goods and outdoor stores",
              "health and vitamins": "health and vitamin stores", "kids and toys": "kids and toy stores",
              "handbags and accessories": "handbag and accessory stores"}
CAT_PUBLISHED = "2026-12-01"


def _categories():
    """One entry per category page: {cat, path, phrase, last, prev, stores}. stores is a list of
    (store, page slug, today's rate, yesterday's rate or None, history key) for every store of the category read on
    the newest day. Read from research/store-categories.csv and the readings. A category needs 3 stores read on one day, and a path no content page
    already uses; when the newest morning read fewer, or none for days, it shows the last day that has 3 and names it (OLD_READINGS)."""
    out = []
    try:
        import csv as _csv
        import rates as _rates
        shared = {s[2] for s in _rates.STORES if sum(1 for x in _rates.STORES if x[2] == s[2]) > 1}
        info = {s[0]: (s[2], s[2] + "#" + s[0] if s[2] in shared else s[2]) for s in _rates.STORES}
        days = sorted({d for h in STORE_HISTORY.values() for d, _ in h})
        if not days or (not OLD_READINGS and (date.today() - date.fromisoformat(days[-1])).days > 2):
            return out
        cats = {}
        for r in _csv.DictReader(open(ROOT / "research" / "store-categories.csv")):
            cat, store = r["category"].strip().lower(), r["store"]
            if cat == "other" or store not in info:
                continue
            sl, key = info[store]
            cats.setdefault(cat, []).append((store, sl, dict(STORE_HISTORY.get(key, [])), key))
        for cat, every in cats.items():
            for i in range(len(days) - 1, -1, -1):
                last, prev = days[i], (days[i - 1] if i else None)
                stores = [(s, sl, h[last], h.get(prev), key) for s, sl, h, key in every if last in h]
                if len(stores) >= 3 or not OLD_READINGS:
                    break
            path = f"rakuten-{re.sub(r'[^a-z0-9]+', '-', cat).strip('-')}-cash-back-today/"
            if len(stores) < 3 or (ROOT / "content" / (path[:-1] + ".md")).exists():
                continue
            # highest rate first; a dollar amount (no percentage) goes last
            stores.sort(key=lambda x: (_pct(x[2]) is None, -(_pct(x[2]) or 0), x[0].lower()))
            out.append({"cat": cat, "path": path, "phrase": CAT_PHRASE.get(cat, cat if cat.endswith("stores") else cat + " stores"),
                        "last": last, "prev": prev, "stores": stores})
    except Exception:
        return []
    return out


CATEGORIES = _categories()


def _category_away():
    """The category addresses that are not built today: none (until 2026-12-22 all of them once the readings were over 2 days old). Text that
    links to them then carries the words without the link, so no reader meets a missing page and a publish is not stopped for it (owner
    2026-12-21, found by the January rehearsal)."""
    try:
        names = {r["category"].strip().lower() for r in csv.DictReader((ROOT / "research" / "store-categories.csv").open())}
    except Exception:
        return set()
    every = {f"rakuten-{re.sub(r'[^a-z0-9]+', '-', c).strip('-')}-cash-back-today" for c in names}
    return {p for p in every - {c["path"].strip("/") for c in CATEGORIES} if not (ROOT / "content" / f"{p}.md").exists()}


CATEGORY_AWAY = _category_away()
CATEGORY_LINK = re.compile(r"\[([^\]\n]+)\]\(/(rakuten-[a-z0-9-]+-cash-back-today)/\)")


def category_links_html():
    """The "By kind of store" row of links to every category page."""
    if not CATEGORIES:
        return ""
    return ('<p class="bykind"><strong>By kind of store:</strong> ' + " &middot; ".join(
        f'<a href="{BASE}{c["path"]}">{esc(c["cat"].capitalize())}</a>' for c in CATEGORIES) + "</p>")


def category_pages():
    """One page per category of store: every tracked store of that kind, sorted by today's Rakuten rate, with
    yesterday's rate and where today stands against all of our readings. Built from research/rakuten-rates.csv and
    research/store-categories.csv on every build, so each is new every day without anyone writing it."""
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    word = {"high": "Highest we have read", "low": "Lowest we have read", "mid": "Below its high", "flat": "Unchanged"}

    def listing(items):
        items = list(items)
        return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]

    built = []
    for c in CATEGORIES:
        cat, path, phrase, last, prev, stores = c["cat"], c["path"], c["phrase"], c["last"], c["prev"], c["stores"]
        n = len(stores)
        ranked = [s for s in stores if _pct(s[2])]
        st = {s[0]: standing(s[4], date.fromisoformat(last), last) for s in stores}   # judged on the day the page shows
        highs = [s for s in stores if st[s[0]] and st[s[0]][0] == "high"]
        flats = [s for s in stores if st[s[0]] and st[s[0]][0] == "flat"]
        judged = [s for s in stores if st[s[0]]]
        if ranked:
            top = [s for s in ranked if _pct(s[2]) == _pct(ranked[0][2])]
            if len(top) == 1:
                lead = f"{top[0][0]} shows the highest headline Rakuten rate among the {n} {phrase} we read, {_say(top[0][2])}"
            else:
                shown = [s[0] for s in top[:4]] + ([f"{len(top) - 4} more"] if len(top) > 4 else [])
                lead = (f"{listing(shown)} share the highest headline Rakuten rate among the {n} {phrase} we read, "
                        + (_say(top[0][2]) if len({s[2] for s in top}) == 1 else f"{_pct(top[0][2]):g}% (for some of them an \"up to\" rate)"))
        else:
            lead = f"None of the {n} {phrase} we read shows a percentage rate on Rakuten"
        s1 = f"On {long(last)}, {lead[0].lower() + lead[1:] if lead.startswith('None') else lead}."
        first = min(STORE_HISTORY[s[4]][0][0] for s in stores)
        num = lambda k: "None" if k == 0 else str(k)
        s2 = (f"{num(len(highs))} of the {n} {'are' if len(highs) > 1 else 'is'} at the highest rate of our own daily readings since "
              f"{long(first)}, and {num(len(flats)).lower()} {'have' if len(flats) > 1 else 'has'} shown the same rate on every day read.")
        title = f"Rakuten cash back at {phrase} today"
        if len(title) > 49:
            title = f"Rakuten rates at {phrase} today"
        if len(title) > 49:
            title = f"Rakuten rates at {phrase}"
        desc = s1 + f" {num(len(highs))} of {n} {'are' if len(highs) > 1 else 'is'} at the highest reading since {nice(first)}."
        if len(s1) > 160 and ranked and len(top) > 1:   # owner 2026-12-23: layout() cuts at a whole sentence, and the first one was too long here
            desc = f"Read {long(last)}: {listing(shown)} lead {n} {phrase} on Rakuten at {_pct(top[0][2]):g}%{', for some of them an "up to" rate' if len({s[2] for s in top}) > 1 or top[0][2].startswith('Up to') else ''}."

        def name_html(s):
            sl = page_slug(s[0])
            return f'<a href="{BASE}{sl}/">{esc(s[0])}</a>' if sl else esc(s[0])

        def stand(s):
            return st[s[0]][1].replace("That is the", "The").replace("It showed", "Showed") if st[s[0]] else "Paid as a dollar amount on some days, so not compared here." if any(_pct(r) is None for _, r in STORE_HISTORY.get(s[4], [])) else "Fewer than three daily readings so far."

        yday = lambda s: s[3] if s[3] else "Not read"
        trs = "".join(f"<tr><td>{name_html(s)}</td><td>{go_rate('rakuten', s[2])}{rate_badges(s[4], last)}</td><td>{esc(yday(s))}</td><td>{esc(stand(s))}</td></tr>" for s in stores)
        both = [s for s in stores if s[3] and _pct(s[2]) is not None and _pct(s[3]) is not None]
        ups = [s for s in both if _pct(s[2]) > _pct(s[3])]
        downs = [s for s in both if _pct(s[2]) < _pct(s[3])]
        moved = lambda g: listing(f"{s[0]} ({_say(s[3])} to {_say(s[2])})" for s in g)
        if not prev or not both:
            a3 = f"There is no reading from the day before {long(last)} to compare with."
        elif not ups and not downs:
            a3 = f"No. All {len(both)} of these stores read on both {nice(prev)} and {nice(last)} showed the same headline rate on both days."
        else:
            a3 = (f"Yes. Between {nice(prev)} and {nice(last)}, "
                  + "; ".join(([f"{len(ups)} went up: {moved(ups)}"] if ups else []) + ([f"{len(downs)} went down: {moved(downs)}"] if downs else []))
                  + (f". The other {len(both) - len(ups) - len(downs)} read on both days did not change." if len(both) > len(ups) + len(downs)
                     else ". None of the stores read on both days kept its rate."))
        one = phrase[:-1]
        faq = [(f"Which {one} has the highest Rakuten cash back today?", s1 + " \"Up to\" means the top category at that store; most items earn less."),
               (f"Which {phrase} are at their highest Rakuten rate today?",
                (f"On {long(last)}, {len(highs)} of the {len(judged)} {phrase} with at least three daily readings showed the highest rate of our daily readings, which began {long(first)}: "
                 f"{listing(f'{s[0]} ({_say(s[2])})' for s in highs)}." if highs else
                 f"On {long(last)}, none of the {len(judged)} {phrase} with at least three daily readings was above its earlier readings.")
                + f" {num(len(flats))} showed the same rate on every day read."),
               (f"Did Rakuten rates at {phrase} change since yesterday?", a3)]
        others = " &middot; ".join(f'<a href="{BASE}{o["path"]}">{esc(o["cat"].capitalize())}</a>' for o in CATEGORIES if o is not c)
        body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(s1)} {esc(s2)}</p></div>
<p>This page is information, not financial advice. "Highest" here means the highest of our own daily readings, not the highest the store has ever paid. A rate can change within a day, "up to" rates apply to some categories only, and the rate shown when you activate is the one that counts.</p>
<h2>Every {one} we read, by rate on {long(last)}</h2>
<p>Sorted by {"today's headline rate" if (date.today() - date.fromisoformat(last)).days <= 1 else "the headline rate of that day"}, highest first. "None" means the store's Rakuten page showed no cash back that day.</p>
{TABLE_NOTE}
<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rate on {nice(last)}</th><th>{'Rate on ' + nice(prev) if prev else 'Day before'}</th><th>Against our daily readings</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>, today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, and <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a> covers every kind of store at once.</p>
<p>Other kinds of store: {others}</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
               "dateModified": last, "datePublished": CAT_PUBLISHED, "mainEntityOfPage": SITE + path,
               "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
               "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
              {"@context": "https://schema.org", "@type": "FAQPage",
               "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
        ld = gen_ld(ld, "rakuten")
        content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
                   f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
                   f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
                   f'{mini_cta(["rakuten"])}{body}</article></div>')
        write(path + "index.html", layout(f"{title} | {NAME}", desc, content, path,
                                          "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                          + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">', og_type="article"))
        write(path + "index.md",
              f"# {title}\n\nSource: {SITE}{path}\nRates read: {last}\nPublisher: {NAME} (independent; this page ends with a disclosed referral link)\n\n"
              f"{s1} {s2}\n\n## Every {one} we read, by rate on {long(last)}\n\n"
              f"| Store | Rate on {nice(last)} | {'Rate on ' + nice(prev) if prev else 'Day before'} | Against our daily readings |\n|---|---|---|---|\n"
              + "\n".join(f"| {s[0]} | {s[2]} | {yday(s)} | {stand(s)} |" for s in stores)
              + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq) + "\n")
        built.append((title, desc, path))
    return built


# Store pages built from the readings alone, for tracked stores that have no hand-written page in content/.
# They are released a few a day, highest rate first, and a released page is never taken back.
STORE_PAGES_PER_DAY = 40   # was 12: a limit this site set for itself; 76 tracked stores were waiting behind it
RELEASE_FILE = ROOT / "research" / "store-page-release.json"


def _gen_slug(name):
    """The page slug for a store that has none in rates.STORES, in the same form as the hand-written ones."""
    t = name.lower().replace(" & ", " and ").replace("&", "").replace("'", "")
    return "rakuten-" + re.sub(r"[^a-z0-9]+", "-", t).strip("-") + "-cash-back-how-it-works"


def _store_index():
    """store name -> (page slug, key in STORE_HISTORY, Rakuten store address) for every store in rates.STORES."""
    out = {}
    try:
        import rates as _rates
        shared = {s[2] for s in _rates.STORES if sum(1 for x in _rates.STORES if x[2] == s[2]) > 1}
        for name, addr, sl in _rates.STORES:
            out[name] = (sl or _gen_slug(name), sl + "#" + name if sl in shared else sl, addr)
    except Exception:
        pass
    return out


STORE_INDEX = _store_index()


def _has_content(slug):
    return bool(slug) and (ROOT / "content" / (slug + ".md")).exists()


def _released():
    """slug -> {store, addr, key, released} for each generated store page released so far (research/store-page-release.json).
    A store that has since been given a hand-written page is left out: the hand-written page takes the address."""
    try:
        days = json.loads(RELEASE_FILE.read_text())
    except Exception:
        days = {}
    out = {}
    for name, (sl, key, addr) in STORE_INDEX.items():
        if sl in days and not _has_content(sl):
            out[sl] = {"store": name, "addr": addr, "key": key, "released": days[sl]}
    return out


GENERATED = _released()


def _store_terms():
    """store -> (day read, one-line summary, [items]) from research/store-terms.csv: what Rakuten's own page for the store
    says does not earn cash back, restated in this site's words on the day given. Only stores someone has read."""
    import csv
    p = ROOT / "research" / "store-terms.csv"
    if not p.exists():
        return {}
    with open(p, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    # owner 2026-12-23: a row that a person has compared with the text of the store's terms carries the newest morning on which that text was still the same (terms_seen.py)
    same = terms_seen.read()
    return {r["store"]: (max(r["read"], terms_seen.day(r["store"]).isoformat()) if r["store"] in same else r["read"],
                         r["short"].strip(), [x.strip() for x in r["items"].split("|") if x.strip()]) for r in rows}


STORE_TERMS = _store_terms()


def release_store_pages():
    """Releases more generated store pages, up to STORE_PAGES_PER_DAY for today, the highest rate in the newest reading
    first. Writes research/store-page-release.json only when something was added. Returns the slugs released now."""
    today = str(date.today())
    try:
        days = json.loads(RELEASE_FILE.read_text())
    except Exception:
        days = {}
    room = STORE_PAGES_PER_DAY - sum(1 for d in days.values() if d == today)
    newest = max((h[-1][0] for h in STORE_HISTORY.values() if h), default=None)
    wait = []
    for name, (sl, key, addr) in STORE_INDEX.items():
        h = STORE_HISTORY.get(key, [])
        if sl in days or _has_content(sl) or not h or h[-1][0] != newest:
            continue
        if name not in STORE_TERMS:
            # Since 2026-12-02 (owner's instruction after outside review 5) a store gets a page only once Rakuten's own
            # exclusions for it have been read into research/store-terms.csv, so no new page is a rate and nothing else.
            continue
        n = _pct(h[-1][1])
        wait.append((-(0.5 if n is None else n), name.lower(), sl))   # a dollar amount ranks under every percentage
    new = [sl for _, _, sl in sorted(wait)[:max(0, room)]]
    if new:
        days.update({sl: today for sl in new})
        RELEASE_FILE.write_text(json.dumps(dict(sorted(days.items(), key=lambda kv: (kv[1], kv[0]))), indent=1) + "\n")
        GENERATED.clear()
        GENERATED.update(_released())
    return new


def page_slug(store):
    """The slug of the page a store name should link to (hand-written, or a released generated one), or ''."""
    sl = STORE_INDEX.get(store, ("",))[0]
    return sl if _has_content(sl) or sl in GENERATED else ""


def key_slug(key):
    """The same for a key of STORE_HISTORY."""
    sl = key.split("#")[0]
    if _has_content(sl):
        return sl
    return page_slug(key.split("#")[1]) if "#" in key else ""


def _first_published():
    """slug -> the day its content file first entered the repository (so datePublished stays put)."""
    out = {}
    try:
        import subprocess
        log = subprocess.run(["git", "log", "--diff-filter=A", "--format=@%as", "--name-only", "--", "content/"],
                             cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
        day = None
        for line in log.splitlines():
            if line.startswith("@"):
                day = line[1:]
            elif line.endswith(".md") and day:
                slug = line.split("/")[-1][:-3]
                out[slug] = min(out.get(slug, day), day)
    except Exception:
        pass
    return out


FIRST_PUBLISHED = _first_published()


# ---- Hand-written store pages: every machine-read place is built from the newest reading (2026-12-01) ----

def store_reading(slug):
    """(store, rate, day) for a hand-written page about ONE tracked store, when that store was read on the newest day in
    research/rakuten-rates.csv and that day is at most 2 days old; else None. "None" and dollar readings count too.
    Pages shared by several stores (their history keys are "slug#Store") never match, so no single rate is put on them."""
    h = STORE_HISTORY.get(slug)
    if not h or not _has_content(slug):
        return None
    newest = max(v[-1][0] for v in STORE_HISTORY.values() if v)
    if h[-1][0] != newest or (date.today() - date.fromisoformat(newest)).days > 2:
        return None
    store = next((name for name, (_, key, _a) in STORE_INDEX.items() if key == slug), None)
    return (store, h[-1][1], newest) if store else None


def _shown(rate):
    """A reading as it is said in a sentence: 'None' -> 'no cash back', 'Up to $75' -> 'up to $75 cash back'."""
    return "no cash back" if rate == "None" else _say(rate) + " cash back"


def standing_short(slug):
    """Where the newest reading stands among this store's readings, short enough for brackets. Works for every kind of
    reading; a dollar amount is never ranked against a percentage, so those say how long the reading has been shown."""
    h = STORE_HISTORY.get(slug, [])
    n = len(h)
    if n < 2:
        return "our first reading of this store" if n == 1 else ""
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    since, rate = nice(h[0][0]), h[-1][1]
    if len({r for _, r in h}) == 1:
        return f"the same on all {n} days we read it since {since}"
    nums = [_pct(r) for _, r in h]
    if all(x is not None for x in nums):
        if nums[-1] == max(nums):
            return f"the highest of our {n} daily readings since {since}"
        if nums[-1] == min(nums):
            return f"the lowest of our {n} daily readings since {since}"
        hi_r = [r for (_, r), x in zip(h, nums) if x == max(nums)][-1]
        lo_r = [r for (_, r), x in zip(h, nums) if x == min(nums)][-1]
        return f"our {n} daily readings since {since} range from {_say(lo_r)} to {_say(hi_r)}"
    run = n - 1
    while run > 0 and h[run - 1][1] == rate:
        run -= 1
    if run == n - 1:
        return f"it was {_say(h[run - 1][1])} on {nice(h[run - 1][0])}"
    return f"the same since {nice(h[run][0])}; before that, {_say(h[run - 1][1])}"


# Rakuten's blog post of December 1, 2026 ("2026 Holiday Big Deal Reveal, Part 2") names one brand a day, as stated there.
BIG_DEAL = {"Neiman Marcus": ("2026-12-02", "up to 20%"), "Under Armour": ("2026-12-03", "20%"), "LEGO": ("2026-12-04", "up to 20%"),
            "Columbia": ("2026-12-05", "22%"), "iHerb": ("2026-12-06", "20%")}


def big_deal_note(store):
    """One sentence on a named store's page until its day has passed: what Rakuten's blog announced, with a link. Else ''."""
    d = BIG_DEAL.get(store)
    if not d or str(date.today()) > d[0]:
        return extras_reported.note(store)   # a day another site has reported and Rakuten has not confirmed (owner 12-22: December 26)
    when = date.fromisoformat(d[0]).strftime("%B %-d, %Y")
    return (f" Rakuten's blog, read December 1, 2026, names {store} at {d[1]} cash back for {when} in its "
            f"Holiday Big Deal Reveal, Part 2.")


# Owner 2026-12-30: the rate on the front of a store's page is often for one kind of purchase only (Ticketmaster: up to 3% for resale tickets, 1% for the others). What the top line is for
# and what the usual purchases earn is said right behind it and in the box with the sums; the numbers are those of the morning's list. {store: [(line of Rakuten's list, our words), ...]}, the
# top line first; a line that has gone or earns the same as the top one is left out, and without the top line nothing is said. Undo: empty this.
TOP_FOR = {
    "Ticketmaster": [("Resale Ticket Purchase", "resale tickets"), ("Ticket Purchase", "other tickets")],
    "Trip.com": [("Car Rentals", "rental cars"), ("Hotels", "hotels"), ("Flights", "flights")],
    "IHG": [("Iberostar Beachfront Resorts", "Iberostar beach resorts"), ("Holiday Inn by IHG", "Holiday Inn hotels")],
    "Brilliant Earth": [("Purchases of $1 - $499", "orders under $500"), ("Purchases of $500 - $999", "orders of $500 to $999"), ("Purchases of $1,000 - $7,999", "orders of $1,000 to $7,999")],
    "Grubhub": [("New Customers - First Purchase", "a new customer's first order"), ("Existing Customers", "existing customers")],
    "Shipt": [("Membership", "a membership"), ("Order Delivered", "delivered orders")],
    "Hotels.com": [("Hotel Bookings", "hotels"), ("Cars", "rental cars")],
    "Priceline": [("All Other Hotels", "hotels"), ("All Other Rental Cars", "rental cars")],
    "Samsung": [("Home Appliances", "home appliances"), ("Mobile Phones", "phones"), ("Home Electronics (TVs)", "TVs")],
    "Ray-Ban": [("All Other Non-Excluded Items", "items other than Meta glasses"), ("Meta Glasses", "Meta glasses")],
    "Oakley": [("All Other Non-Excluded Items", "items other than Meta glasses"), ("Meta Products", "Meta products")],
    "Sunglass Hut": [("All Other Non-Excluded Items", "items other than Meta glasses"), ("Meta Products", "Meta products")],
}


def top_for(store, rate, day):
    """"The 3% is for resale tickets; other tickets earn 1%." or "" when the morning's list does not say so."""
    li = item_list("rakuten", store) if store in TOP_FOR else None
    if not li or li[0] != day or not (rate or "").lower().startswith("up to"):
        return ""
    of = {i: r for r, items in li[1] for i in items}
    got = [(of.get(ITEM_NAMES.get(i, i)), words) for i, words in TOP_FOR[store]]
    top, rest = got[0], [(r, w) for r, w in got[1:] if r and r.endswith("%") and r != got[0][0]]
    like = [w for r, w in got[1:] if r == top[0]]   # Samsung's 2% is for phones too, not for appliances alone (owner 2027-01-01)
    if not top[0] or not rest or _pct(top[0]) != _pct(rate):
        return ""
    return f"The {top[0]} is for {' and '.join([', '.join([top[1]] + like[:-1])] + like[-1:])}; " + ", ".join(f"{w} {'earn ' if n == 0 else ''}{r}" for n, (r, w) in enumerate(rest)) + "."


def store_today(pg):
    """What a hand-written store page says from the newest reading, or None when it has none: the first sentence of the
    short answer, the description, and the day the page counts as modified. One source for the HTML, the JSON-LD, the
    sitemap, llms.txt and the Markdown copy, so they cannot disagree."""
    rd = store_reading(pg["slug"])
    if not rd:
        return None
    store, rate, day = rd
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    short = standing_short(pg["slug"])
    bare = f"On {long}, Rakuten's page for {store} showed {_shown(rate)}"
    sentence = bare + (f" ({short})." if short else ".")
    checked = pg.get("checked") or day
    tail = f" The rest of the page was checked {date.fromisoformat(checked).strftime('%b %-d')}."
    # BeFrugal's figure for the same morning goes in the description only when the whole of it still fits
    bf = bf_reading(store, day)
    with_bf = [c[:-1] + f"; {bf_said(store, day)}." for c in (sentence, bare + ".")] if bf else []
    # When Rakuten's exclusions for the store have been read, the description says the rate and the main exclusion first:
    # the title asks "what is excluded?", so the line under it in a search result answers that (2026-12-02).
    tm = STORE_TERMS.get(store)
    with_terms = []
    if tm and rate != "None":
        t1 = f"{bare}. Rakuten's terms say {tm[1]}."
        t2 = f"{bare}. Terms: {tm[1]}."   # keeps the long date and "showed", which store_checks() looks for
        main = re.split(r", and (?:a|an) (?:coupon |outside |promo )?(?:code|coupon)\b", tm[1])[0]   # what earns nothing goes before the word about codes when both do not fit (owner 2026-12-23)
        with_terms = ([t1[:-1] + f"; {bf_said(store, day)}."] if bf else []) + [t1, t2] + ([f"{bare}. Rakuten's terms say {main}.", f"{bare}. Terms: {main}."] if main != tm[1] else [])
    desc = next((c for c in (*with_terms, *with_bf, sentence + tail, sentence, bare + ".") if len(c) <= 160), bare + ".")
    notes = [x for x in (amex_clause(rate), short) if x]
    sentence = bare + (f" ({'; '.join(notes)})." if notes else ".")
    picked = next((x for x in extras_pickup.own() if x[0] == store), None)   # the headline is for one kind of order only: said at once, not five screens down (owner 2026-12-23)
    if picked:
        sentence += f" The {picked[1]} is for orders you pick up in the store; orders shipped to you earn {picked[2]}."
        desc = f"On {long}, Rakuten's page for {store} showed {_shown(rate)}: {picked[1]} on orders picked up in the store, {picked[2]} on all others."
    what_for = top_for(store, rate, day)
    if what_for:
        sentence += " " + what_for
    # a reported day is a paragraph of its own under the first one, which stays as it is (2026-12-22: pages ChatGPT sends people to)
    return {"store": store, "rate": rate, "day": day, "sentence": sentence, "description": desc, "reported": big_deal_note(store).strip(),
            "modified": max(checked, day), "befrugal": bf_sentence(store, day).strip()}


RATE_QUESTION = re.compile(r"^(What rate does Rakuten pay|How much does Rakuten pay|What is (the )?Rakuten.*\brate today)", re.I)


def store_faq(pairs, t):
    """The FAQPage pairs for a hand-written store page: the question about the rate comes first and is answered from the
    newest reading. If the page asks no such question, one is added. The other answers are the page's own."""
    out = [(plain(q), plain(a)) for q, a in pairs]
    for i, (q, _) in enumerate(out):
        if RATE_QUESTION.search(q):
            return [(q, t["sentence"])] + out[:i] + out[i + 1:]
    return [(f'What is the Rakuten cash back rate at {t["store"]} today?', t["sentence"])] + out


def store_page_md(pg, t):
    """The Markdown copy of a hand-written store page with the newest reading at the top, before the page's own text."""
    return (f'# {pg["title"]}\n\nSource: {SITE}{pg["slug"]}/\nRate read from Rakuten: {t["day"]}\n'
            f'Facts checked: {pg.get("checked", "")}\n'
            f'Publisher: {NAME} (independent; some pages end with a disclosed referral link)\n\n'
            f'{t["sentence"]}{" " + t["befrugal"] if t.get("befrugal") else ""}\n\n'
            + (t["reported"] + "\n\n" if t.get("reported") else "") + f'{pg["body"]}\n\n'
            f'Stores at their highest rate today: {SITE}{HILO_PATH}\n')


def rate_changed_day(slug):
    """The day this store's headline rate last differed from the reading before it (its first reading if it never changed).
    Owner 2026-12-08 (huddle): the sitemap's lastmod follows real changes, not every morning's unchanged reading."""
    h = STORE_HISTORY.get(slug, [])
    d = h[0][0] if h else ""
    for (_, a), (day, b) in zip(h, h[1:]):
        if a != b:
            d = day
    return d


def page_lastmod(pg, today):
    t = store_today(pg)
    if not t:
        mt = multi_today(pg)   # a page that opens with today's reading changed today
        return max(str(pg.get("checked") or ""), mt["day"]) if mt else max(str(pg.get("checked", today)), pg.get("bonus_read") or "")
    return max(str(pg.get("checked") or ""), str(pg.get("public_read") or ""), pg.get("bonus_read") or "", rate_changed_day(pg["slug"])) or today


def page_summary(pg):
    t = store_today(pg)
    return t["description"] if t else pg["description"]


def store_freshness_problems(pages):
    """Reads the built pages back from docs/ and lists every hand-written store page whose first answer sentence,
    description, dateModified, first FAQ answer, Markdown copy, sitemap date or llms.txt line does not carry the newest
    reading in research/rakuten-rates.csv. The date and the rate are looked for as plain text, not compared with what
    this build meant to write."""
    out = []
    sm = (OUT / "sitemap.xml").read_text() if (OUT / "sitemap.xml").exists() else ""
    llms = "".join((OUT / f).read_text() for f in ("llms.txt", "llms-full.txt") if (OUT / f).exists())  # catalog moved to llms-full 12-08
    for pg in pages:
        rd = store_reading(pg["slug"])
        if not rd:
            continue
        store, rate, day = rd
        long, shown, s = date.fromisoformat(day).strftime("%B %-d, %Y"), _shown(rate), pg["slug"]
        f = OUT / s / "index.html"
        if not f.exists():
            out.append(f"{s}: not built")
            continue
        page = f.read_text()
        has = lambda text: long in text and f"showed {shown}" in text and store in text
        m = re.search(r'<div class="answer"><p class="eyebrow">[^<]*</p>\s*<p>(.*?)</p>', page, re.S)
        if not m or not has(html.unescape(m.group(1))):
            out.append(f"{s}: first answer sentence does not state {rate} read {day}")
        m = re.search(r'<meta name="description" content="([^"]*)"', page)
        if not m or not has(html.unescape(m.group(1))):
            out.append(f"{s}: description does not state {rate} read {day}")
        if len(html.unescape(m.group(1))) > 160 if m else False:
            out.append(f"{s}: built description over 160 characters")
        m = re.search(r'"dateModified": "([^"]*)"', page)
        if not m or m.group(1) < day:
            out.append(f"{s}: dateModified {m.group(1) if m else 'missing'} is older than the reading of {day}")
        faq = None
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
            try:
                j = json.loads(block)
            except Exception:
                continue
            if j.get("@type") == "FAQPage":
                faq = j
        if not faq or not has(faq["mainEntity"][0]["acceptedAnswer"]["text"]):
            out.append(f"{s}: first FAQPage answer does not state {rate} read {day}")
        m = re.search(r"<title>(.*?)</title>", page, re.S)
        if not m or html.unescape(m.group(1)) != short_title(f'{pg["title"]} | {NAME}', s + "/"):
            out.append(f"{s}: <title> is not the page's own title")
        mdf = OUT / s / "index.md"
        if not mdf.exists() or not has(mdf.read_text()[:700]):
            out.append(f"{s}: index.md does not open with {rate} read {day}")
        m = re.search(rf"<loc>{re.escape(SITE + s)}/</loc><lastmod>([^<]*)</lastmod>", sm)
        if (m and m.group(1) != page_lastmod(pg, day)) or (not m and f"<loc>{SITE}{s}/</loc>" in sm):   # pages kept out of the sitemap (Google cleanup 12-06) have no line
            out.append(f"{s}: sitemap lastmod is not the page's last rate change or fact check")
        line = next((l for l in llms.splitlines() if f"({SITE}{s}/)" in l), "")
        if not has(line):
            out.append(f"{s}: llms.txt line does not state {rate} read {day}")
    return out


def read_time(day):
    """' at about 5:21 AM Pacific time' for a day whose reading time was recorded (research/read-times.json), else ''."""
    try:
        t = json.loads((ROOT / "research" / "read-times.json").read_text()).get(day)
        h, m = map(int, t.split(":"))
    except Exception:
        return ""
    return f" at about {h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'} Pacific time"


def home_rates_html():
    """Home page block: the ten highest Rakuten rates in today's reading, with where each stands, and the join button."""
    if not STORE_RATES:
        return ""
    rows = [(n, slug, store, rate) for slug, (store, rate, _) in STORE_RATES.items() if slug and (n := _pct(rate))]
    day = next(iter(STORE_RATES.values()))[2]
    for slug, g in GENERATED.items():
        h = STORE_HISTORY.get(g["key"], [])
        if h and h[-1][0] == day and (n := _pct(h[-1][1])):
            rows.append((n, slug, g["store"], h[-1][1]))
    seen, top = set(), []
    for n, slug, store, rate in sorted(rows, key=lambda r: (-r[0], r[2])):
        if store in seen:
            continue
        seen.add(store)
        top.append((slug, store, rate))
        if len(top) == 10:
            break
    if len(top) < 5:
        return ""
    d = date.fromisoformat(next(iter(STORE_RATES.values()))[2])
    word = {"high": "Highest we have read", "low": "Lowest we have read", "mid": "Below its high", "flat": "Unchanged"}
    def stand(slug):
        st = standing(GENERATED[slug]["key"] if slug in GENERATED else slug)
        return word[st[0]] if st else "New reading"
    hkey = lambda slug: GENERATED[slug]["key"] if slug in GENERATED else slug
    cond = lambda store: (f'<br><small class="cond">Rakuten\'s terms, read {date.fromisoformat(STORE_TERMS[store][0]).strftime("%b %-d")}: '
                          f'{esc(STORE_TERMS[store][1])}.</small>' if store in STORE_TERMS else "")
    trs = "".join(f'<tr><td><a href="{BASE}{slug}/">{esc(store)}</a>{cond(store)}</td><td>{go_rate("rakuten", rate)}{rate_badges(hkey(slug), day)}</td><td>{stand(slug)}</td></tr>'
                  for slug, store, rate in top)
    return (f'<section class="all homerates"><div class="wrap"><h2>Highest Rakuten cash back rates today</h2>'
            f'<p>Read from Rakuten\'s own store pages on {d.strftime("%B %-d, %Y")}{read_time(d.isoformat())}. The ten highest headline rates among the '
            f'stores that have a page of their own here; a store without one can stand higher in the full list. "Up to" means the top category; most items earn less, and a rate can change within a day.</p>{TABLE_NOTE}'
            f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rate on {d.strftime("%b %-d")}</th><th>Against our daily readings</th></tr></thead><tbody>{trs}</tbody></table></div>'
            f'<p><a href="{BASE}rakuten-cash-back-rates-today-by-store/">Today\'s rate at every store</a> &middot; '
            f'<a href="{BASE}{HILO_PATH}">Stores at their highest rate today</a> &middot; '
            f'<a href="{BASE}{CHANGES_PATH}">Which rates went up and down today</a> &middot; '
            f'<a href="{BASE}how-long-do-rakuten-raised-rates-last/">How long a raised rate lasts</a> &middot; '
            f'<a href="{BASE}rakuten-rate-history/">Every reading since November 24</a> &middot; '
            f'<a href="{BASE}how-does-rakuten-work-step-by-step/">How Rakuten works, before you join</a> &middot; '
            f'<a href="{BASE}cash-back-sign-up-bonuses-compared/">Sign-up bonuses at five cash back programs, side by side</a> &middot; '
            f'<a href="{BASE}rakuten-referral-link-december-2026/">Rakuten referral link, {next_terms.month_of("rakuten-referral-link-december-2026")}</a> &middot; '
            f'<a href="{BASE}capital-one-shopping-referral-link-december-2026/">Capital One Shopping referral link, {next_terms.month_of("capital-one-shopping-referral-link-december-2026")}</a> &middot; '
            f'<a href="{BASE}rakuten-sign-up-bonus-december-2026/">Rakuten sign-up bonus, {next_terms.month_of("rakuten-sign-up-bonus-december-2026")}</a>{" &middot; " + extras_joined.home_link(BASE) if extras_joined.live() else ""}</p>'
            f'{category_links_html()}{mini_cta(["rakuten"])}</div></section>')


# 2026-12-11 (the owner: "Keep and fix today"): the Dec 7 box came in the week the home page's time on page fell 34 s -> 2 s and
# presses stopped (Dec 8-10 vs Dec 1-7). Off, so the first screen is the one that had the presses. Undo: HERO_ON = True.
HERO_ON = False
HERO_BONUS_SLUGS = ("rakuten-referral-link-december-2026", "capital-one-shopping-referral-link-december-2026",
                    "amex-platinum-referral-link-december-2026")
# Rate alerts (the owner, 2026-12-10: "Build alerts"). The team@ Apps Script web app's /exec URL; empty hides every alert box.
# Undo: ALERTS_URL = "".
ALERTS_URL = "https://script.google.com/macros/s/AKfycbyvrpX4txho9xT07ZhlpY-zg20zrr7i3mIEUOslsIG6bWc41MC9Q1xxxtiVq09Cp-RG/exec"


ALERT_FOR = {"rakuten-expedia-booking-com-cash-back": "Expedia"}   # a page about two stores offers the email for the one whose rate moves (owner 2026-12-30: Expedia stood higher on 12 of 37 mornings, Booking.com never above today's)


def alert_box(store, rate):
    """One email when Rakuten's headline rate at this store goes up. Posts to the team@ Apps Script; double opt-in there."""
    if not ALERTS_URL or not store:
        return ""
    day = max((d for d, r in RATE_HIST.get(store, {}).items() if r == rate), default="")   # between midnight and the morning's reading "this morning" was yesterday
    now = f" It showed {esc(_say(rate))} on {date.fromisoformat(day).strftime('%B %-d')}." if rate and rate != "None" and day else ""
    return (f'<form class="minicta alertbox" data-alert action="{esc(ALERTS_URL)}" method="post">'
            f'<span><strong>Get one email when Rakuten\'s rate at {esc(store)} goes up.</strong>{now} '
            f'We read it every morning. One email per rise, nothing else; stop it in one press.</span>'
            f'<input type="hidden" name="store" value="{esc(store)}">'
            f'<input type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true" class="hp">'
            f'<input type="email" name="email" required placeholder="you@example.com" aria-label="Your email">'
            f'<button class="btn small" type="submit">Email me when it rises</button>'
            f'<span class="alertok" hidden>Check your inbox and press Confirm in our email to start the alert.</span></form>')


HERO_GO = {"rakuten-referral-link-december-2026": "rakuten", "capital-one-shopping-referral-link-december-2026": "capitaloneshopping"}


def hero_bonus_html(pages):
    """Home first screen (2026-12-07, E-bet 'home first screen'): the three referral-link pages that took the presses in
    Dec 4-6 (Rakuten, Capital One Shopping, Amex Platinum), each with its own page's dated description so nothing is written
    twice, then one line naming the stores that are at the highest Rakuten rate we have read, from this morning's reading.
    Why: home took the most landings and kept readers 0 to 6 seconds with no press; its first screen spoke about travel cards."""
    by = {p["slug"]: p for p in pages}
    # 2026-12-10 (the owner: "how do we increase the presses"): the first screen linked only to our own pages, two clicks from a
    # press; Rakuten and Capital One Shopping now carry their button on the same line. Amex left out (README: its terms).
    # Read: home presses (data-pos="hero") Dec 10-16 against 0 such presses before. Undo: HERO_GO = {}.
    go = lambda sl: (f' <a class="btn small" rel="sponsored nofollow" data-go="{HERO_GO[sl]}" data-pos="hero" href="{BASE}go/{HERO_GO[sl]}/">'
                     f'{esc(LINKS[HERO_GO[sl]]["button"])}</a>') if sl in HERO_GO and HERO_GO[sl] in LINKS else ""
    items = "".join(f'<li><a href="{BASE}{sl}/">{esc(by[sl]["title"].split(":")[0])}</a>: {esc(re.sub(r"^(Yes|No)\. ", "", by[sl]["description"]))}{go(sl)}</li>'
                    for sl in HERO_BONUS_SLUGS if sl in by)
    if not items:
        return ""
    line = ""
    if STORE_RATES:
        day = next(iter(STORE_RATES.values()))[2]
        highs = []
        for slug, (store, rate, d) in STORE_RATES.items():
            st = standing(slug) if slug else None
            if st and st[0] == "high" and d == day and (n := _pct(rate)):
                highs.append((-n, store, slug, rate))
        highs.sort()
        if highs:
            names = ", ".join(f'<a href="{BASE}{sl}/">{esc(st)}</a> {esc(_say(r))}' for _, st, sl, r in highs[:3])
            line = (f'<p class="herohigh">At the highest Rakuten rate we have read, on {date.fromisoformat(day).strftime("%B %-d")}'
                    f'{read_time(day)}: {names}. <a href="{BASE}{HILO_PATH}">Every store at its high today</a></p>')
    note = '<p class="fine">The buttons are our referral links: we earn if you sign up.</p>' if HERO_GO else ""
    return (f'<div class="herobonus"><h2>Sign-up bonuses, read from each program\'s own page</h2><ul>{items}</ul>{note}{line}</div>')


HILO_PATH = "rakuten-stores-at-highest-rate-today/"
HILO_LLMS_ON = True
HILO_LLMS = ""


def _with_hilo(block):
    """Put the rate-history answer (HILO_LLMS) at the end of llms.txt's direct answers, before the referral links."""
    if not HILO_LLMS or "## Direct answers, read today" not in block:
        return block
    i = block.find("\n## Referral links")
    return block[:i].rstrip("\n") + "\n" + HILO_LLMS + "\n" + block[i:].lstrip("\n") if i > 0 else block.rstrip("\n") + "\n" + HILO_LLMS + "\n"


def hilo_page():
    """Which tracked stores show their highest Rakuten rate of the period today, which are below it, and which never moved.
    Built from research/rakuten-rates.csv on every build, so it is new each day without anyone writing it."""
    try:
        import rates as _rates
        name = {s[2]: s[0] for s in _rates.STORES}
    except Exception:
        return False
    groups = {"high": [], "low": [], "mid": [], "flat": []}
    last = first = None
    on = _reading_day()
    for key, h in STORE_HISTORY.items():
        st = standing(key, on)
        if not st:
            continue
        sl = key.split("#")[0]
        if "#" in key:
            name[sl] = key.split("#")[1]
        nums = [_pct(r) for _, r in h]
        hi = max(nums)
        hi_d, hi_r = [(d, r) for (d, r), x in zip(h, nums) if x == hi][-1]
        lo_r = [r for (d, r), x in zip(h, nums) if x == min(nums)][-1]
        store = esc(name.get(sl, sl))
        if key_slug(key):
            store = f'<a href="{BASE}{key_slug(key)}/">{store}</a>'
        groups[st[0]].append((-nums[-1], name.get(sl, sl).lower(), store, h[-1][1], hi_r, hi_d, lo_r, len(h), key))
        last = max(last or h[-1][0], h[-1][0])
        first = min(first or h[0][0], h[0][0])
    total = sum(len(v) for v in groups.values())
    if total < 10:
        return False
    for v in groups.values():
        v.sort()
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    below = groups["low"] + groups["mid"]
    below.sort()
    import html as _html
    strip = lambda x: _html.unescape(re.sub("<[^>]+>", "", x))
    names = lambda g, k: ", ".join(f"{strip(x[2])} ({_say(x[3])})" for x in g[:k])
    title = f"Stores at their highest Rakuten rate today, {date.today().strftime('%B %Y')}"
    desc = (f"On {long(last)}, {len(groups['high'])} of {total} stores we read daily showed their highest Rakuten rate since "
            f"{nice(first)}, {len(below)} were below it and {len(groups['flat'])} never moved.")
    def table(g, cols):
        head = "".join(f"<th>{c}</th>" for c in cols)
        return f'{TABLE_NOTE}<div class="tablewrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(g)}</tbody></table></div>'
    now = lambda x: go_rate("rakuten", x[3]) + rate_badges(x[8])
    t_high = table([f"<tr><td>{x[2]}</td><td>{now(x)}</td><td>{esc(x[6])}</td><td>{x[7]}</td></tr>" for x in groups["high"]],
                   ["Store", f"Rate on {nice(last)}", "Lowest reading", "Days read"])
    t_below = table([f"<tr><td>{x[2]}</td><td>{now(x)}</td><td>{esc(x[4])} ({nice(x[5])})</td><td>{x[7]}</td></tr>" for x in below],
                    ["Store", f"Rate on {nice(last)}", "Highest reading (last seen)", "Days read"])
    t_flat = table([f"<tr><td>{x[2]}</td><td>{now(x)}</td><td>{x[7]}</td></tr>" for x in groups["flat"]],
                   ["Store", "Rate on every day read", "Days read"])
    # Owner review 2026-12-13 (E-number in experiments.csv): /rakuten-rate-history/ is the page ChatGPT lands most people on
    # (8 of 24 landings Dec 6-12, 42 s read) yet llms.txt gave no direct answer for it. One dated line, rebuilt every
    # morning from the same readings. Undo: HILO_LLMS_ON = False.
    global HILO_LLMS
    if HILO_LLMS_ON:
        HILO_LLMS = (f"- Is a store's Rakuten rate today the highest it has been? As read on {long(last)}, {len(groups['high'])} of "
                     f"{total} large stores read every day showed their highest headline Rakuten rate since {long(first)}"
                     + (f", among them {names(groups['high'], 3)}" if groups["high"] else "")
                     + f"; {len(below)} were below their highest reading"
                     + (f", among them {', '.join(strip(x[2]) + ' (' + _say(x[3]) + ', was ' + _say(x[4]) + ' on ' + nice(x[5]) + ')' for x in below[:3])}" if below else "")
                     + f". Every store's daily readings: {SITE}rakuten-rate-history/ ; today's highs: {SITE}{HILO_PATH}\n")
    faq = [("Which stores show their highest Rakuten rate today?",
            f"Of {total} stores read on {long(last)}, {len(groups['high'])} showed their highest headline rate since {nice(first)}"
            + (f", among them {names(groups['high'], 6)}." if groups["high"] else ".")),
           ("Which stores paid more on Rakuten earlier this week than today?",
            f"{len(below)} stores were below their highest reading on {long(last)}"
            + (f", among them {', '.join(strip(x[2]) + ' (' + _say(x[3]) + ', was ' + _say(x[4]) + ' on ' + nice(x[5]) + ')' for x in below[:6])}." if below else ".")),
           ("How is this measured?",
            f"A script reads the headline rate in the title of each store's public page on rakuten.com once a day. "
            f"The first reading was {long(first)}, so \"highest\" means highest since then, not highest ever.")]
    body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>On {long(last)}, {len(groups['high'])} of the {total} large stores we read every day showed their highest headline Rakuten rate since {long(first)}. {len(below)} showed less than their highest reading, and {len(groups['flat'])} showed the same rate on every day read.</p></div>
<p>This page is information, not financial advice. "Highest" here means the highest of our own daily readings since {long(first)}, not the highest the store has ever paid. A rate can change within a day, "up to" rates apply to some categories only, and the rate shown when you activate is the one that counts.</p>
<h2>At their highest reading on {long(last)}</h2>
<p>These stores showed a headline rate today that is as high as any day we read them, and higher than on at least one earlier day.</p>
{t_high}
<h2>Below their highest reading</h2>
<p>These stores showed more on an earlier day than they do today. The last column is the higher rate and the last day we saw it.</p>
{t_below}
<h2>The same rate every day</h2>
<p>These stores did not move in our readings, so there was nothing to wait for or to miss.</p>
{t_flat}
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title. Stores with fewer than three readings, or with a dollar amount in place of a percentage, are left out. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>, and today's rate at every store with yesterday's change is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>. For the pattern over the week, see <a href="{BASE}when-do-rakuten-cash-back-rates-change/">when Rakuten rates change</a>.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": "2026-11-28", "mainEntityOfPage": SITE + HILO_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{mini_cta(["rakuten"])}{body}</article></div>')
    write(HILO_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, HILO_PATH,
                                           "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                           + f'<link rel="alternate" type="text/markdown" href="{BASE}{HILO_PATH}index.md">',
                                           og_type="article"))
    plain_rows = lambda g, f: "\n".join(f(x) for x in g)
    md_text = (f"# {title}\n\nSource: {SITE}{HILO_PATH}\nRates read: {last}\nPublisher: {NAME} (independent; this page ends with a disclosed referral link)\n\n"
               f"{desc} \"Highest\" means the highest of our own daily readings since {long(first)}, not the highest ever.\n\n"
               f"## At their highest reading on {long(last)}\n\n| Store | Rate | Lowest reading |\n|---|---|---|\n"
               + plain_rows(groups["high"], lambda x: f"| {strip(x[2])} | {x[3]} | {x[6]} |")
               + f"\n\n## Below their highest reading\n\n| Store | Rate | Highest reading (last seen) |\n|---|---|---|\n"
               + plain_rows(below, lambda x: f"| {strip(x[2])} | {x[3]} | {x[4]} ({nice(x[5])}) |")
               + f"\n\n## The same rate every day\n\n| Store | Rate |\n|---|---|\n"
               + plain_rows(groups["flat"], lambda x: f"| {strip(x[2])} | {x[3]} |") + "\n")
    write(HILO_PATH + "index.md", md_text)
    return title, desc


# ---- BeFrugal's headline rates, read the same morning by befrugal_rates.py (2026-12-01) ----
# Every BeFrugal figure on the site comes from research/befrugal-rates.csv, and a store page shows one only when it was
# read on the same day as that page's Rakuten reading. Nothing is carried over from an earlier day.

BF_PATH = "rakuten-vs-befrugal-rates-today/"
BF_TITLE = "Rakuten vs BeFrugal cash back rates today, store by store"
BF_PUBLISHED = "2026-12-01"
AMEX_PAGE = "rakuten-amex-points-worth-more-than-cash"
AMEX_STATED = "Rakuten gives 1 Membership Rewards point per cent of cash back"


def _befrugal():
    """{day: {store: rate}} from research/befrugal-rates.csv; empty when the file is missing or cannot be read."""
    out = {}
    try:
        import csv as _csv
        for r in _csv.DictReader(open(ROOT / "research" / "befrugal-rates.csv")):
            out.setdefault(r["date"], {})[r["store"]] = r["rate"]
    except Exception:
        return {}
    return out


# Owner 2026-12-23: at most stores BeFrugal's page shows the rate of a new member's first order (on up to $120 of it), and the terms behind it give a lower "standard rate" for
# every other order. Until then every comparison on this site set that first-order rate against Rakuten's rate, which holds for every order: BeFrugal "was higher" at 234 of 320
# stores, and by the standard rate it was at about half of them. BF_SHOWN is the page's figure, BF_BY_DAY what every order earns (befrugal_terms.py): counts, tables and sums use the
# second one and name the first one for what it is. Undo: BF_BY_DAY = BF_SHOWN and BF_BOXES = {}.
import befrugal_terms
BF_SHOWN = _befrugal()
BF_BOXES = befrugal_terms.load()
BF_BY_DAY = befrugal_terms.by_day(BF_SHOWN, BF_BOXES)


def _trim(rate):
    """'Up to 18.0%' -> 'Up to 18%' and '$5.00' -> '$5': the same figure without the empty decimals BeFrugal's titles carry."""
    return re.sub(r"\.0+(?=%|$)", "", rate)


def bf_reading(store, day):
    """What every order at a store earns at BeFrugal on the day given (the day of the Rakuten reading it sits next to), or None. See BF_BY_DAY."""
    r = BF_BY_DAY.get(day, {}).get(store)
    return _trim(r) if r else None


def bf_shown(store, day):
    """The figure BeFrugal's own page for the store showed that morning, or None."""
    r = BF_SHOWN.get(day, {}).get(store)
    return _trim(r) if r else None


_BF_ON = {}


def bf_on(store, day):
    """What the figure on BeFrugal's page holds for (befrugal_terms.on), or None where it showed no percentage."""
    if (store, day) not in _BF_ON:
        r = BF_SHOWN.get(day, {}).get(store)
        _BF_ON[store, day] = befrugal_terms.on(r, BF_BOXES.get(store), day, BF_SHOWN.get(befrugal_terms._next(day), {}).get(store)) if r else None
    return _BF_ON[store, day]


NEW_ONES = {"NordVPN": "subscriptions"}      # BeFrugal's terms there say "new subscriptions"; everywhere else "new customers"


def new_ones(store, short=False):
    """"new Alo Yoga customers", or short "new customers": the people for whom BeFrugal's rate is at a store of bf_only()."""
    return f"new {'' if short else store + ' '}{NEW_ONES.get(store, 'customers')}"


def bf_only(store, day):
    """Does BeFrugal pay the store's new customers only? By the name of the line, or by the sentences under the table (befrugal_terms.ONLY), and also where the page shows dollars, which
    bf_on() leaves out. Owner 2026-12-23: a second reader found ten more such stores; a repeat customer of Alo Yoga had been sent to the site that pays nothing."""
    x, rec = bf_on(store, day), BF_BOXES.get(store) or {}
    if x:
        return bool(x["only"])
    return "$" in (BF_SHOWN.get(day, {}).get(store) or "") and bool(rec.get("only") or rec.get("rows") and all(re.search(r"(?i)\bnew.*\b(customer|rider)", r[0]) for r in rec["rows"]))


_BF_NOTHING = {}


def bf_nothing(store):
    """'By BeFrugal's terms, read December 23, 2026, printers, ink and toner earn nothing.' from research/befrugal-not.csv; "" where nobody has written it down. Owner 2026-12-23: what a
    site's terms leave out can turn a comparison around (TVs at Samsung, printers at HP), so it stands beside the rate."""
    if not _BF_NOTHING:
        _BF_NOTHING.update({s: f"By BeFrugal's terms, read {date.fromisoformat(d).strftime('%B %-d, %Y')}, {w}." for s, (d, w) in befrugal_terms.nothing().items()} or {"": ""})
    return _BF_NOTHING.get(store, "")


def bf_split(store, day):
    """(BeFrugal's rate for people who have never ordered at the store, its rate for everybody else, "up to " when that one holds for some orders only); None at every other
    store. Owner 2026-12-23: a reader of ours found that we sent repeat customers of Temu, Shein and 1-800 Contacts to BeFrugal for 45%, 20% and 11%."""
    x = bf_on(store, day)
    return (f"{x['own'][0]:g}%", f"{x['base']:g}%", "up to " if x["upto"] else "") if x and x["own"] else None


def bf_who(store, day, lead=True):
    """Who gets the figure on BeFrugal's page and what the other orders earn: "7% for up to $120 of a new member's first order, then 2%"; "" where it holds for every order.
    lead=False leaves the figure out, for a sentence that has just given it."""
    x = bf_on(store, day)
    if not x:
        if not bf_only(store, day):
            return ""
        app = f", and not in the {store} app" if (BF_BOXES.get(store) or {}).get("app") else ""
        return (f"{_say(bf_shown(store, day))} " if lead else "") + f"for {new_ones(store)} only{app}"
    up, cap = "up to " if x["upto"] else "", f"up to ${x['cap']:,} of " if x["cap"] else ""
    most = f" (at most ${x['extra']:g} extra)" if x["extra"] else ""   # at a store with several lines the terms limit the dollars, not the order
    if x["own"]:
        new, later = x["own"]   # the store's new customers earn the first figure only when it is also their first BeFrugal order (second reader, 12-23)
        return ((f"{new:g}% " if lead else "") + f"for new {store} customers" + (f" on a new member's first BeFrugal order{most}, {later:g}% on a later one" if later < new else "")
                + f", {up}{x['base']:g}% for repeat customers" + (f" ({up}{x['first']:g}% on a new member's first order)" if x["first"] else ""))
    fig = f"{up}{x['shown']:g}% " if lead else ""
    if x["first"]:
        return f"{fig}for {cap}a new member's first order{most}, then {up}{x['base']:g}%" + (f", both for {new_ones(store)} only" if x["only"] else "")
    if x["rest"] is not None:
        return f"{fig}for that day only" + (f" and on up to ${x['cap']:,} of an order" if x["cap"] else most) + f"; its standard rate is {up}{x['rest']:g}%"
    return f"{fig}for {new_ones(store)} only" if x["only"] else ""


def bf_small(store, day):
    """The same beside a figure in a table: "first order 7%", "new customers 45%", "that day, up to $150"; "" where one rate holds for every order."""
    x = bf_on(store, day)
    if not x:
        return f"{new_ones(store, True)} only" if bf_only(store, day) else ""
    if x["own"]:
        return f"new customers {x['own'][1]:g}%" + (f", first order {x['own'][0]:g}%" if x["own"][1] < x["own"][0] else "")
    if x["only"]:
        return f"{new_ones(store, True)} only" + (f"; first order {x['first']:g}%" if x["first"] else "")
    if x["first"]:
        return f"first order {'up to ' if x['upto'] else ''}{x['first']:g}%"
    return ("that day" + (f", up to ${x['cap']:,}" if x["cap"] else "")) if x["rest"] is not None else ""


# Where Rakuten's own terms pay for some orders only (all 235 saved texts searched, December 23, 2026). A second reader found that our tables called every rate of
# Rakuten's one for every order: at Blue Apron a repeat customer was sent to the site that pays nothing.
RK_SOME = {"Blue Apron": "first order only", "HelloFresh": "once per member", "McAfee": "once per member", "NordVPN": "once per member", "Norton": "once per member", "AT&T": "new subscribers, once per member"}
# A line that a site's own terms take back, and what the page says instead; and lines that earn nothing at the other site by that site's terms, which are no reason to send anybody there
# (owner 2026-12-23, second reader: cruises stood among what earns Rakuten's 3% at Expedia, and people with a TV or a monitor were sent from Rakuten to BeFrugal at Samsung).
OWN_TERMS = {("rakuten", "Expedia"): ("Cruises", "Its list shows {rate} for cruises too, but its terms leave them out.")}
OTHER_BARS = {("befrugal", "Samsung"): r"(?i)\btvs?\b|television|monitor|audio|sound|theater|memory|storage|display"}


def rk_small(store, day):
    """What stands small under Rakuten's rate in a table: "first order only", or "picked up in the store; shipped 2%" where its list has a line for pickup; "" where it holds for every order."""
    x = next((o for o in extras_pickup.own() if o[0] == store), None) if day == RATE_DAY else None
    return RK_SOME.get(store) or (f"picked up in the store; shipped {x[2]}" if x else "")


def rate_scope(store, day, winner=""):
    """What a site's top rate is for, where its list names it: ' Rakuten's 3% is for "Home Appliances" only; the rest of its list earns 1% to 2%.' (with the space before it), and
    whether the other site can pay as much, or more, on the rest. "" where the top rate is the one for all other items, or no list was read that day (owner 2026-12-23, second reader).
    The other site is named only for a line on which it surely pays that: its LOWEST rate is not below the line's, or its list has a line of the same name with more. Until 1 PM that day
    the test used its top rate, and people with a Priceline or a Hotels.com booking were sent to the site that paid less on every line."""
    rates = {"rakuten": RATE_HIST.get(store, {}).get(day) or "", "befrugal": bf_reading(store, day) or ""}
    names, out, below, pickup = {"rakuten": "Rakuten", "befrugal": "BeFrugal"}, "", {}, {o[0] for o in extras_pickup.own()}
    lines = {}
    for site, rate in rates.items():
        got = item_list(site, store)
        lines[site] = [(r, items) for r, items in got[1] if r.endswith("%")] if got and got[0] == day else []
        rows = lines[site]
        at = next((i for i, (r, _) in enumerate(rows) if r == rate[6:]), None) if rate.startswith("Up to") else None
        if at is None or at + 1 == len(rows) or any(re.match(r"(?i)all other items|default$", i) for i in rows[at][1]):
            continue
        below[site] = rows[at + 1:]
        less = [r for r, _ in below[site]]
        picked = next((o for o in extras_pickup.own() if o[0] == store), None) if site == "rakuten" and day == RATE_DAY else None
        if picked and picked[1] == rate[6:]:
            out += f" Rakuten's {picked[1]} is for orders you pick up in the store; orders shipped to you earn {picked[2]}."
            continue
        gone, instead = OWN_TERMS.get((site, store), ("", ""))
        items = [i for i in rows[at][1] if i != gone] or rows[at][1]
        said = [f'"{i}"' for i in items if len(i) <= 48][:2]
        more = len(items) - len(said)
        what = " and ".join(said) if said and not more else ", ".join(said) + f" and {more} more line{'s' if more > 1 else ''} of its list" if said else "part of its list"
        out += f" {names[site]}'s {rate[6:]} is for {what} only; the rest of its list earns {less[0] if len(less) == 1 else f'{less[-1]} to {less[0]}'}."
        out += " " + instead.format(rate=rate[6:]) if gone in rows[at][1] else ""
    other = {"rakuten": "befrugal", "befrugal": "rakuten"}.get(winner)
    if other and winner in below and not (bf_only(store, day) if other == "befrugal" else store in RK_SOME):
        bare = lambda i: re.sub(r"(?i)^select | by ihg$", "", i).lower()
        low = min((_pct(r) for r, _ in lines[other]), default=0) if rates[other].startswith("Up to") else _pct(rates[other]) or 0
        there = {bare(i): _pct(r) for r, items in lines[other] for i in items}
        bar = OTHER_BARS.get((other, store))
        left = [(_pct(r), [i for i in items if not bar or not re.search(bar, i)]) for r, items in below[winner]]
        left = [(r, items) for r, items in left if items]
        word = ("more" if low and any(r < low for r, _ in left) or any(there.get(bare(i), 0) > r for r, items in left for i in items) else
                "as much" if low and any(r == low for r, _ in left) else "")
        kind = "orders" if store in pickup else "bookings" if extras_tools._kind(store) == "travel" else "items"
        out += f" So on other {kind} {names[other]} can pay {word}." if word else ""
    return out


def bf_said(store, day):
    """For a description: "BeFrugal's showed 4% cash back" where one rate holds for every order, else "BeFrugal's standard rate was 2%"."""
    r, x = bf_reading(store, day), bf_on(store, day)
    return f"BeFrugal's standard rate was {_say(r)}" if x and x["first"] and not x["own"] else f"BeFrugal's showed {_shown(r)}"


def bf_sentence(store, day):
    """'BeFrugal's page for Vrbo showed 7% cash back the same morning, for up to $120 of a new member's first order, then 2%. ' (with the space), or '' with no reading."""
    r, who = bf_shown(store, day), bf_who(store, day, False)
    return f"BeFrugal's page for {store} showed {_shown(r)} the same morning{', ' + who if who else ''}. " if r else ""


def _cos_latest():
    """store -> (date, rate) for the newest Capital One Shopping reading of each store (research/capital-one-shopping-rates.csv)."""
    out = {}
    f = ROOT / "research" / "capital-one-shopping-rates.csv"
    if f.exists():
        import csv
        for r in csv.DictReader(f.open()):
            if r["store"] not in out or r["date"] >= out[r["store"]][0]:
                out[r["store"]] = (r["date"], r["rate"])
    return out


COS_LATEST = _cos_latest()


def cos_sentence(store, day):
    """' Capital One Shopping's page for Nike showed 4% back in Shopping Rewards on December 2, 2026.' or '' when there is
    no percentage reading from the last 2 days. Generated store pages only."""
    r = COS_LATEST.get(store)
    if not r or _pct(r[1]) is None or (date.fromisoformat(day) - date.fromisoformat(r[0])).days > 2:
        return ""
    when = "the same day" if r[0] == day else f"on {date.fromisoformat(r[0]).strftime('%B %-d, %Y')}"
    return f" Capital One Shopping's page for {store} showed {r[1][0].lower() + r[1][1:]} back in Shopping Rewards, redeemed for e-gift cards, {when}."


def bf_higher(rk, bf):
    """'befrugal', 'rakuten', 'tie' or None (not comparable) for two headline readings. A percentage is compared with a
    percentage and anything beats "None"; a dollar amount is never ranked against a percentage."""
    a, b = _pct(rk), _pct(bf)
    if a is not None and b is not None:
        return "befrugal" if b > a else "rakuten" if a > b else "tie"
    if rk == "None":
        return "befrugal"
    if bf == "None":
        return "rakuten"
    return None


def bf_table_html(store, rk, day):
    """The table lower on a store page: what every order earns at both sites on the same day, and under it what BeFrugal's page shows for a first order."""
    bf = bf_reading(store, day)
    if not bf:
        return ""
    long, x = date.fromisoformat(day).strftime("%B %-d, %Y"), bf_on(store, day) or {}
    # the higher rate is the link; both when they tie or are not compared; never a site that showed no rate
    who = bf_higher(rk, bf)
    rk_cell = (go_rate("rakuten", rk) if who != "befrugal" else esc(rk)) + rate_badges(STORE_INDEX.get(store, ("", ""))[1], day)
    bf_cell = go_rate("befrugal", bf) if who != "rakuten" else esc(bf)
    note = TABLE_NOTE if "data-go" in rk_cell + bf_cell else ""
    up, cap = "up to " if x.get("upto") else "", f" on up to ${x['cap']:,}" if x.get("cap") else f", at most ${x['extra']:g} extra" if x.get("extra") else ""
    more = (f"<tr><td>BeFrugal, new {esc(store)} customers</td><td>{x['own'][1]:g}%{f"; {x['own'][0]:g}% on a new member's first order{cap}" if x['own'][1] < x['own'][0] else ""}</td></tr>" if x.get("own") else
            f"<tr><td>BeFrugal, a new member's first order</td><td>{(up + format(x['first'], 'g')).capitalize()}%{cap}</td></tr>" if x.get("first") else
            f"<tr><td>BeFrugal, standard rate{f' and above ${x["cap"]:,}' if x.get('cap') else ''}</td><td>{(up + format(x['rest'], 'g')).capitalize()}%</td></tr>" if x.get("rest") is not None else "")
    name = f"BeFrugal, {esc(new_ones(store))} only" if bf_only(store, day) else ("BeFrugal, top rate (some orders only)" if x.get("upto") else "BeFrugal, every order") if x.get("first") and not x.get("own") else f"BeFrugal, repeat {esc(store)} customers" if x.get("own") else f"BeFrugal, that day{cap}" if x.get("rest") is not None else "BeFrugal"
    read = (f"Rakuten's figure is the headline rate on its public page for {esc(store)}, read once that morning; BeFrugal's page and the terms behind it were read too, because its page shows "
            f"{esc(bf_shown(store, day))}, {esc(bf_who(store, day, False))}." if more else f"Each figure is the headline rate on that site's own public page for {esc(store)}, read once that morning.")
    return (f'<h2>Rakuten and BeFrugal at {esc(store)}</h2>{note}'
            f'<div class="tablewrap"><table class="twosites"><thead><tr><th>Read {long}</th><th>Rate</th></tr></thead><tbody>'
            f'<tr><td>Rakuten</td><td>{rk_cell}</td></tr><tr><td>{name}</td><td>{bf_cell}</td></tr>{more}</tbody></table></div>'
            f'<p>{read}{" " + esc(bf_nothing(store)) if bf_nothing(store) and not extras_tools._rate(rk) else ""} "Up to" means the top rate applies to some items only and most earn less; "None" means the page showed no cash back. '
            f'Both can change within a day, so look at each site before you buy. BeFrugal is a separate cash back site, and the '
            f'BeFrugal button on this page is our referral link: we earn if you join through it and earn cash back. '
            f'<a href="{BASE}{BF_PATH}">Every store we read at both sites today</a>.</p>')


def bf_top(keys, store):
    """For mini_cta on a Rakuten store page, when BeFrugal's headline rate read the same day is higher than Rakuten's (or
    Rakuten showed none and BeFrugal showed something): ('nopay' or 'higher', the sentence with both figures). Else None."""
    if not store or list(keys) != ["rakuten"] or "befrugal" not in LINKS:
        return None
    name, rk, day = store
    bf = bf_shown(name, day)      # the page's own figure: the sentence says for whom it is
    if not bf or bf == "None" or bf_higher(rk, bf) != "befrugal":
        return None
    who = bf_who(name, day, False)
    who = ", " + who if who else ""
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    caveat = ('These are rates read from each site\'s public page; "up to" rates apply to some items only, '
              'and both can change within a day.')
    if rk == "None":
        return "nopay", (f"Rakuten's page for {name} showed no cash back on {long}, so a purchase there earns nothing through Rakuten "
                         f"and does not count toward its sign-up bonus. BeFrugal's page for {name} showed {_shown(bf)} the same morning{who}. "
                         f"{caveat} BeFrugal is a separate cash back site that is free to join.")
    return "higher", (f"Read {long}: BeFrugal's page for {name} showed {_shown(bf)}{who}{'; Rakuten' if who else ' and Rakuten'}'s showed {_shown(rk)}. {caveat}")


_RK_HIST = {}


def lead_flipped(keys, store):
    """Night desk 2026-12-05. The other side of bf_top: Rakuten's rate is the higher one today, and BeFrugal's was the higher
    one on at least one of the 7 reading days before. Returns the sentence with today's two figures and that day, else None.
    Why: on 12-05 Columbia went to 22% on Rakuten (BeFrugal 9.1%), the BeFrugal box rightly left the page, and the page
    had one button fewer than the day readers landed on it, which stops every publish at the guard. The box stays in its
    place for the week after a change of lead, says who leads now, and carries the leading site's button."""
    if not store or list(keys) != ["rakuten"] or "befrugal" not in LINKS:
        return None
    name, rk, day = store
    bf = bf_shown(name, day)
    if not bf or bf == "None" or rk == "None" or bf_higher(rk, bf) != "rakuten":
        return None
    if not _RK_HIST:
        import csv
        try:
            for r in csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")):
                _RK_HIST.setdefault(r["store"], {})[r["date"]] = r["rate"]
        except Exception:
            _RK_HIST["?"] = {}
    for d in sorted((x for x in _RK_HIST.get(name, {}) if x < day), reverse=True)[:7]:
        was_bf = bf_shown(name, d)
        if was_bf and was_bf != "None" and bf_higher(_RK_HIST[name][d], was_bf) == "befrugal":
            long = date.fromisoformat(day).strftime("%B %-d, %Y")
            return (f"Read {long}: Rakuten's page for {name} showed {_shown(rk)} and BeFrugal's showed {_shown(bf)}{', ' + bf_who(name, day, False) if bf_who(name, day) else ''}. "
                    f"On {date.fromisoformat(d).strftime('%B %-d')} {f"BeFrugal's rate was the higher one" if bf_higher(_RK_HIST[name][d], bf_reading(name, d) or 'None') == 'befrugal' else "a new member's first order earned more at BeFrugal"}. "
                    'These are rates read from each site\'s public page; "up to" rates apply to some items only, '
                    'and both can change within a day.')
    return None


def amex_clause(rate):
    """'5 Membership Rewards points per dollar if your Rakuten account is set to Amex points' for a percentage reading,
    worked out from the one conversion our own Amex points page states (1 point per cent of cash back, so 1% of a dollar
    is 1 point). Empty for any other reading, or if that page no longer states the conversion in those words."""
    m = re.fullmatch(r"(Up to )?([\d.]+)%", rate)
    if not m or float(m.group(2)) <= 0:
        return ""
    try:
        if AMEX_STATED not in (ROOT / "content" / (AMEX_PAGE + ".md")).read_text():
            return ""
    except Exception:
        return ""
    n = float(m.group(2))
    return (f"{'up to ' if m.group(1) else ''}{n:g} Membership Rewards point{'' if n == 1 else 's'} per dollar "
            f"if your Rakuten account is set to Amex points")


def _both_sites():
    """(day, [(store, Rakuten rate, BeFrugal rate, 'befrugal' | 'rakuten' | 'tie' | None, gap in points)]) for the newest
    day on which both files have readings; None when there is no such day. The gap is None where the two are not compared."""
    import csv
    rk = {}
    try:
        for r in csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")):
            rk.setdefault(r["date"], {})[r["store"]] = r["rate"]
    except Exception:
        return None
    days = sorted(set(rk) & set(BF_BY_DAY))
    if not days:
        return None
    day, rows = days[-1], []
    for store, b in BF_BY_DAY[days[-1]].items():
        a = rk[days[-1]].get(store)
        if not a:
            continue
        b = _trim(b)
        x, y = _pct(a), _pct(b)
        rows.append((store, a, b, bf_higher(a, b), abs(x - y) if x is not None and y is not None else None))
    rows.sort(key=lambda r: (r[4] is None, -(r[4] or 0), r[0].lower()))
    return (day, rows) if rows else None


def befrugal_latest():
    """For data/latest.json: BeFrugal's newest readings and the day they were taken. Figures only; no referral link."""
    if not BF_BY_DAY:
        return None
    day = max(BF_BY_DAY)
    rates_ = {s: BF_SHOWN[day][s] for s in sorted(BF_SHOWN[day], key=str.lower)}
    return {"date_read": day, "page": SITE + BF_PATH, "history": SITE + "data/befrugal-rates.csv",
            "how_read": "The rate on each store's public page on befrugal.com; 'Up to' is recorded when the page says it. At most stores that is the rate of a new member's first order, "
                        "on up to $120 of it; rate_for_every_order has what every order earned that day by the terms behind the page (the standard rate; at a few stores one for that day only), which is the one to compare with Rakuten's.",
            "stores_read": len(rates_), "rates": rates_, "rate_for_every_order": {s: BF_BY_DAY[day][s] for s in rates_}}


def first_order_facts(day, rows):
    """What sets BeFrugal's pages apart from its standard rates that morning, among the stores of rows (_both_sites()): {"n": stores whose page shows a new member's first-order rate,
    "gap": the usual difference in points, "ahead": stores where the page's figure is above Rakuten's, "plus": a sentence on the one-day rates}, or {} when no box has been read."""
    import statistics as _st
    on = {r[0]: bf_on(r[0], day) for r in rows}
    one = [s for s, x in on.items() if x and x["first"]]
    if len(one) < 20:
        return {}
    plus = sorted((s for s, x in on.items() if x and x["rest"] is not None), key=str.lower)
    listed = lambda v: ", ".join(v[:-1]) + " and " + v[-1] if len(v) > 1 else "".join(v)
    limit = [befrugal_terms.most(BF_BOXES[s]) for s in one]   # owner 2026-12-23: by the terms of every one of these stores the first order earns at most $6 more
    have = [m for m in limit if m]
    most = f"{'usually ' if None in limit else ''}at most ${max(have):g}" if have else "more"      # a store without a limit changes the words and never stops a morning's build
    return {"n": len(one), "most": most, "gap": f"{_st.mode(round(on[s]['shown'] - on[s]['base'], 2) for s in one):g}",
            "ahead": sum(1 for r in rows if bf_higher(r[1], bf_shown(r[0], day) or "None") == "befrugal"),
            "plus": f" At {listed(plus)} the page showed a rate for that day only, mostly on up to $150 of an order; the table has it, because everybody gets it." if plus else ""}


def befrugal_page():
    """Rakuten's and BeFrugal's headline rate at every store read at both on the newest day both were read, sorted by the
    size of the gap. Built from the two files in research/ on every build; returns (title, description) or False."""
    both = _both_sites()
    f = ROOT / "research" / "befrugal-rates.csv"
    if f.exists():
        write("data/befrugal-rates.csv", f.read_text())
    if not both:
        return False
    day, rows = both
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    nice = date.fromisoformat(day).strftime("%b %-d")
    bfw = [r for r in rows if r[3] == "befrugal"]
    rkw = [r for r in rows if r[3] == "rakuten"]
    ties = [r for r in rows if r[3] == "tie"]
    skipped = [r for r in rows if r[3] is None]
    only_bf = [r for r in bfw if r[1] == "None"]
    only_rk = [r for r in rkw if r[2] == "None"]
    neither = [r for r in ties if r[1] == "None"]
    n, title = len(rows), BF_TITLE
    was = lambda g: "was" if len(g) == 1 else "were"
    first = first_order_facts(day, rows)
    s1 = (f"On {long}, we read the cash back rate for {_stores(n)} on both Rakuten and BeFrugal: BeFrugal's rate for every order was "
          f"higher at {len(bfw)}, Rakuten's rate at {len(rkw)}, and {len(ties)} {was(ties)} tied."
          + (f" The other {len(skipped)} showed a dollar amount in place of a percentage and {was(skipped)} not compared." if skipped else ""))
    s2 = ((f"BeFrugal's pages show a higher figure at {first['n']} of these stores, mostly {first['gap']} points more, but only for a new member's first order, where it adds {first['most']}. " if first else "")
          + 'Many rates are "up to" rates that apply to some items only, so the higher rate is not always the higher payout on what you buy.')
    desc = (f"Read {long}: {_stores(n)} at both sites. BeFrugal's rate for every order was higher at {len(bfw)}, "
            f"Rakuten at {len(rkw)}, {len(ties)} tied" + (f", {len(skipped)} not compared" if skipped else "") + ". Sorted by the gap.")   # owner 2026-12-14: the three counts did not add up to the total
    if len(desc) > 160:
        desc = f"Read {long}: {_stores(n)} at both. Higher rate: BeFrugal at {len(bfw)}, Rakuten at {len(rkw)}; {len(ties)} tied" + (f", {len(skipped)} not compared." if skipped else ".")
    if extras_tools.PICK_ON:   # what a reader can only get by opening the page comes into the sentence search engines and assistants show; one count out of all, so nothing has to add up
        lead = f"BeFrugal's rate for later orders higher at {len(bfw)}" if len(bfw) > len(rkw) else f"Rakuten's rate higher at {len(rkw)}" if len(rkw) > len(bfw) else f"each site's rate higher at {len(bfw)}"
        last, _by, _w, ended = bonus_last_day()
        bonus = ", new-member bonus included" if not ended and last >= date.today().isoformat() else ""   # between two offers the box has no such sum (extras_tools.py _new)
        desc = f"Read {long}: {lead} of {_stores(n)}. Type a store and an amount to see what each site pays{bonus.replace('new-member ', '')}."      # at most 160 characters, or layout() drops this second sentence
    label = {"befrugal": "BeFrugal", "rakuten": "Rakuten", "tie": "Same", None: "Not compared"}

    def link(store):
        s = page_slug(store)
        return f'<a href="{BASE}{s}/">{esc(store)}</a>' if s else esc(store)

    # the higher rate is the link; both when they tie or are not compared; never a site that showed no rate
    # only the first BF_LINK_ROWS rows carry referral links; the rest of a long table is plain text
    BF_LINK_ROWS = 0   # owner's instruction 2026-12-02: no referral links in the rows; the page's labeled buttons carry them
    go = lambda key, rate, i: go_rate(key, rate) if i < BF_LINK_ROWS else esc(rate or "")   # "None" is written out: until 2026-12-22 the 31 stores with no cash back at either site had two empty cells
    rk_cell = lambda r, i: (go("rakuten", r[1], i) if r[3] != "befrugal" else esc(r[1])) + rate_badges(STORE_INDEX.get(r[0], ("", ""))[1], day) + (
        f'<br><small class="cond">{esc(rk_small(r[0], day))}</small>' if rk_small(r[0], day) else "")
    small = lambda s: (lambda x: f'<br><small class="cond">{esc(x)}</small>' if x else "")(bf_small(s, day))   # what the page's own figure is for; extras_pick.js reads both parts
    bf_cell = lambda r, i: (go("befrugal", r[2], i) if r[3] != "rakuten" else esc(r[2])) + small(r[0])
    trs = "".join(f"<tr><td>{link(r[0])}</td><td>{rk_cell(r, i)}</td><td>{bf_cell(r, i)}</td><td>{label[r[3]]}</td></tr>" for i, r in enumerate(rows))
    pair = lambda r: f"{r[0]} (BeFrugal {r[2].lower()}, Rakuten {r[1].lower()})"
    names = lambda g, k=8: ", ".join(pair(r) for r in g[:k]) + (f" and {len(g) - k} more" if len(g) > k else "")
    a1 = (f"By the rate that later orders earn too, not only a new member's first, read on {long}, BeFrugal paid more at {len(bfw)} of the {_stores(n)} we read at both sites, "
          f"Rakuten paid more at {len(rkw)}, and {len(ties)} were the same"
          + (f" ({len(neither)} of those showed no cash back at either site)." if neither else ".")
          + (f" {len(skipped)} {was(skipped)} not compared because a site showed a dollar amount in place of a percentage." if skipped else "")
          + (f" BeFrugal's own pages show a higher figure at {first['n']} of them: that is for a new member's first order, where it adds {first['most']}. By that figure BeFrugal is ahead at {first['ahead']}." if first else "")
          + ' Many of these are "up to" rates, which apply to some items only.')
    a2 = ((f"In BeFrugal's favor, the widest gap on {long} was at {pair(bfw[0])}." if bfw else f"No store had a higher rate on BeFrugal on {long}.")
          + (f" In Rakuten's favor, it was at {pair(rkw[0])}." if rkw else " No store had a higher rate on Rakuten.")
          + " The gap is between the two rates as read, not between what a given item earns.")
    a3 = ((f"On {long}, {_stores(len(only_bf))} showed no cash back on Rakuten and a rate on BeFrugal: {names(only_bf)}." if only_bf
           else f"On {long}, no store we read at both sites showed no cash back on Rakuten and a rate on BeFrugal.")
          + (f" The reverse, a rate on Rakuten and none on BeFrugal, was true at {_stores(len(only_rk))}." if only_rk else ""))
    fresh = extras_tools.newcomer(extras_tools._b())   # what a first order brings somebody new to both, counted over the same stores
    cond = [(r[0], r[1], bf_split(r[0], day)) for r in rows]
    cond = sorted((c for c in cond if c[2]), key=lambda c: c[0].lower())   # where BeFrugal's top rate is for the store's own new customers only
    alone = sorted((esc(r[0]) for r in rows if bf_only(r[0], day)), key=str.lower)
    apps = sorted((esc(r[0]) for r in rows if (BF_BOXES.get(r[0]) or {}).get("app") and r[2] != "None"), key=str.lower)
    only_new = (f"<p><strong>New customers only:</strong> at {len(cond)} of these stores BeFrugal's top rate is for people who have never ordered there. For everybody else it showed "
                + ", ".join(f"{x[2]}{x[1]} at {esc(s)} (Rakuten {'pays for a first order only, ' if RK_SOME.get(s) == 'first order only' else ''}{rk[0].lower() + rk[1:] if rk != 'None' else 'none'})" for s, rk, x in cond) + "."
                + (f" At {' and '.join(alone) if len(alone) < 3 else ', '.join(alone[:-1]) + ' and ' + alone[-1]} it lists a rate for new customers only and none for anyone else." if alone else "") + "</p>") if len(cond) > 1 else ""
    faq = [("Does Rakuten or BeFrugal pay more cash back today?", a1),
           *([("New to both: does a first order bring more at Rakuten or at BeFrugal?", fresh["a"])] if fresh else []),
           ("Where is the gap between Rakuten and BeFrugal widest today?", a2),
           ("Which stores pay cash back on BeFrugal when Rakuten shows none?", a3)]
    body = f"""
<p class="disclosure">This page contains referral links. We earn points or cash if you sign up through them. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><section><p class="eyebrow">The short answer</p><p>{esc(s1)} {esc(s2)}</p></section>{f"""<p style="margin-top:14px;font-size:inherit;font-weight:inherit"><strong>New to both sites?</strong> {esc(fresh['p'])}</p>""" if fresh else ""}</div>
{mini_cta(["rakuten", "befrugal"])}
<p>This page is information, not financial advice. It sets two rates side by side and says nothing about which site tracks purchases more reliably or pays sooner. A rate can change within a day, and the rate each site shows when you activate is the one that counts.</p>
<h2>Every store read at both sites on {long}</h2>
<p>Sorted by the gap between the two rates, widest first. BeFrugal's column has the rate that later orders earn too, not only a new member's first. Rakuten's rate holds for first and later orders alike at most stores. The small line under a rate names the exceptions: a first order only, once per member, new customers, or one day. "Up to" means the top rate applies to some items or categories only; most earn less. "None" means the store's page on that site showed no cash back. "Not compared" means a site showed a dollar amount, which is not ranked against a percentage.</p>
<p class="fine tablenote">The rates in this table are plain text, not links. A rate can carry conditions, such as new customers only or certain plans or items; each site's store page states them, so read it before you buy.</p>
<div class="tablewrap"><table class="twosites"><thead><tr><th>Store</th><th>Rakuten on {nice}</th><th>BeFrugal on {nice}</th><th>Higher rate</th></tr></thead><tbody>{trs}</tbody></table></div>
{only_new}
<h2>How to read the table</h2>
<ul>{f"""<li><strong>BeFrugal's first order is a case of its own.</strong> Its terms name two rates at {first['n']} of these stores. The "New Member" rate is the one on its page: it holds for the first order you place through BeFrugal and adds {first['most']} to it: at most stores it stops at $120 of the order, at the others the terms cap the extra. The rest of that order and every later one earn the "Standard Rate", and that is the one compared here.{first['plus']}</li>
""" if first else ""}<li><strong>The rate is a ceiling when it says "up to".</strong> Each site lists a rate for each category on its own store page, and the one for your item can be far below the top one. Open both store pages and compare the category you are buying.</li>
<li><strong>You can only use one site per order.</strong> The store credits the last cash back link you came through, so pick one before you check out.</li>
{f"""<li><strong>For BeFrugal, buy on the store's website and not in its app.</strong> By BeFrugal's terms an order in the store's own app earns nothing at {len(apps)} of these stores: {', '.join(apps[:-1])} and {apps[-1]}.</li>
""" if len(apps) > 1 else ""}<li><strong>Both are free to join.</strong> Rakuten's sign-up bonus is for new members only. BeFrugal is a separate site with its own account and its own payout.</li>
<li><strong>Some stores are on one site only.</strong> This table lists only stores that both sites have a page for under the same name; stores we could not match are left out, not guessed.</li></ul>
<h2>How the readings are taken</h2>
<p>Once a day, in the morning Pacific time, a script opens each store's public page on rakuten.com and, one page at a time, on befrugal.com, and records the headline rate each page states. BeFrugal's page title gives the figure, its rate box says whether that figure is an "up to" rate, and the terms behind the page give the standard rate; those are opened again when the page's figure changes, and at least once a week. A store is listed only when both pages were read that morning. Rakuten's rate at every store we track is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, BeFrugal's rate at every store we read is on <a href="{BASE}{extras_befrugal.PATH}">BeFrugal rates today, by store</a>, and the stores that moved are on <a href="{BASE}{CHANGES_PATH}">rate changes today</a>.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
{data_note_html("befrugal-rates.csv", "date, store, rate")}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a rel="noopener" target="_blank" href="https://www.befrugal.com/coupons/stores/">BeFrugal: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li><li><a href="{BASE}data/befrugal-rates.csv">Our readings: befrugal-rates.csv</a></li></ul>
{cta_html(["rakuten", "befrugal"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": day, "datePublished": min(BF_PUBLISHED, day), "mainEntityOfPage": SITE + BF_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(BF_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, BF_PATH,
                                         "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                         + f'<link rel="alternate" type="text/markdown" href="{BASE}{BF_PATH}index.md">', og_type="article"))
    write(BF_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{BF_PATH}\nRates read: {day}\nPublisher: {NAME} (independent; this page carries disclosed referral links)\n\n"
          f"{s1} {s2}\n\n"
          + (f"New to both sites? {fresh['p']}\n\n" if fresh else "")
          + (f"For one store and one order: type both at {SITE}{BF_PATH}#look-up and the page shows what each site's rate pays on it in dollars{bonus}.\n\n"
             if extras_tools.PICK_ON else "") + f"## Every store read at both sites on {long}\n\n"
          f"| Store | Rakuten | BeFrugal, later orders | On BeFrugal's page | Higher rate |\n|---|---|---|---|---|\n"
          + "\n".join(f"| {r[0]} | {r[1]} | {r[2]} | {bf_who(r[0], day) or r[2]} | {label[r[3]]} |" for r in rows)
          + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq)
          + f"\n\n## Sources\n\n- Rakuten store pages: https://www.rakuten.com/stores\n- BeFrugal store pages: https://www.befrugal.com/coupons/stores/\n"
            f"- Our readings: {SITE}data/rakuten-rates.csv and {SITE}data/befrugal-rates.csv\n")
    return title, desc


CHANGES_PATH = "rakuten-cash-back-rate-changes-today/"
CHANGES_TITLE = "Rakuten cash back rate changes today, by store"


def _rate_changes():
    """One dict per reading that has an earlier reading to compare with, oldest first, from research/rakuten-rates.csv:
    day, prev (the reading before it), rose / fell (lists of (points moved, store, rate before, rate now), biggest first),
    held (a count) and left_out (stores not compared: read on one of the two days only, or showing a dollar amount)."""
    import csv
    f = ROOT / "research" / "rakuten-rates.csv"
    if not f.exists():
        return []
    by = {}
    for r in csv.DictReader(f.open()):
        by.setdefault(r["date"], {})[r["store"]] = r["rate"]
    days = sorted(by)
    out = []
    for prev, day in zip(days, days[1:]):
        rose, fell, held, left_out = [], [], 0, 0
        for store, now in by[day].items():
            a, b = _pct(by[prev].get(store, "")), _pct(now)
            if a is None or b is None:
                left_out += 1
            elif b > a:
                rose.append((b - a, store, by[prev][store], now))
            elif b < a:
                fell.append((a - b, store, by[prev][store], now))
            else:
                held += 1
        key = lambda x: (-x[0], x[1].lower())
        out.append({"day": day, "prev": prev, "rose": sorted(rose, key=key), "fell": sorted(fell, key=key),
                    "held": held, "left_out": left_out})
    return out


def _stores(n):
    return f"{n} store{'' if n == 1 else 's'}"


def changes_page():
    """Which stores' Rakuten rate went up or down between the two newest readings, and the count for each of the last
    seven. Built from research/rakuten-rates.csv on every build, so it is new each morning without anyone writing it."""
    ch = _rate_changes()
    if not ch:
        return False
    try:
        import rates as _rates
        slug = {s[0]: s[2] for s in _rates.STORES}
    except Exception:
        slug = {}
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    t = ch[-1]
    last, prev, rose, fell, held = t["day"], t["prev"], t["rose"], t["fell"], t["held"]
    total = len(rose) + len(fell) + held
    move = lambda x: f"{x[1]}, from {_say(x[2])} to {_say(x[3])}"
    def link(store):
        s = page_slug(store)
        return f'<a href="{BASE}{s}/">{esc(store)}</a>' if s else esc(store)
    title = CHANGES_TITLE
    if rose or fell:
        counts = (f"On {long(last)}, {_stores(len(rose))} showed a higher Rakuten cash back rate than on {long(prev)}, "
                  f"{len(fell)} showed a lower one and {held} showed the same, of {total} read on both days.")
        big = (f"The biggest rise was {move(rose[0])}." if rose else f"No store rose; the biggest fall was {move(fell[0])}.")
        desc = (f"Read {long(last)}: {len(rose)} Rakuten rates up, {len(fell)} down, {held} unchanged since {nice(prev)}. "
                + (f"Biggest rise: {move(rose[0])}." if rose else f"Biggest fall: {move(fell[0])}."))
    else:
        counts = (f"On {long(last)}, no Rakuten cash back rate changed: all {_stores(total)} read on both days showed the same "
                  f"headline rate as on {long(prev)}.")
        big = "Nothing rose and nothing fell."
        desc = f"Read {long(last)}: no Rakuten cash back rate changed since {nice(prev)}. All {_stores(total)} read on both days showed the same rate."
    def table(g):
        trs = "".join(f"<tr><td>{link(x[1])}</td><td>{esc(x[2])}</td><td>{esc(x[3])}</td></tr>" for x in g)
        return (f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>Rate on {nice(prev)}</th><th>Rate on {nice(last)}</th></tr></thead>'
                f'<tbody>{trs}</tbody></table></div>')
    week = ch[-7:][::-1]
    def biggest(c):
        both = [(x[0], "up", x) for x in c["rose"][:1]] + [(x[0], "down", x) for x in c["fell"][:1]]
        if not both:
            return "No change"
        _, way, x = max(both, key=lambda b: b[0])
        return f"{x[1]} {way}, from {_say(x[2])} to {_say(x[3])}"
    wk = "".join(f"<tr><td>{nice(c['day'])}</td><td>{len(c['rose'])}</td><td>{len(c['fell'])}</td><td>{c['held']}</td><td>{esc(biggest(c))}</td></tr>" for c in week)
    w_up, w_down = sum(len(c["rose"]) for c in week), sum(len(c["fell"]) for c in week)
    span = f"the {len(week)} readings from {long(week[-1]['day'])} to {long(last)}" if len(week) > 1 else f"the reading on {long(last)}"
    busiest = max(week, key=lambda c: (len(c["rose"]), c["day"]))
    names = lambda g: ", ".join(f"{x[1]} ({_say(x[2])} to {_say(x[3])})" for x in g[:8]) + (f" and {len(g) - 8} more" if len(g) > 8 else "")
    faq = [("Did Rakuten cash back rates change today?",
            (f"Yes. On {long(last)}, {len(rose)} of {total} stores showed a higher headline rate than on {long(prev)}, {len(fell)} showed a lower one and {held} did not move."
             if rose or fell else
             f"No. On {long(last)}, all {_stores(total)} read on both days showed the same headline rate as on {long(prev)}.")),
           ("Which Rakuten stores went up today?",
            (f"{_stores(len(rose)).capitalize()} rose between {long(prev)} and {long(last)}: {names(rose)}." if rose else
             f"None. No store showed a higher headline rate on {long(last)} than on {long(prev)}.")),
           ("How many Rakuten rates went up this week?",
            f"Across {span}, we counted {w_up} rise{'' if w_up == 1 else 's'} and {w_down} fall{'' if w_down == 1 else 's'} against the reading before each. "
            + (f"The day with the most rises was {long(busiest['day'])}, with {len(busiest['rose'])}." if w_up else "No day had a rise."))]
    one = t["left_out"] == 1
    left = (f" {_stores(t['left_out']).capitalize()} {'was' if one else 'were'} left out because {'it was' if one else 'they were'} "
            f"read on only one of the two days or showed a dollar amount in place of a percentage." if t["left_out"] else "")
    stay = raises.last_time(last, [x[1] for x in rose])      # owner 2026-12-30: a jump with how long such jumps stayed, from the same count as the page it leads to
    stay_html = (f'<p><strong>How long does a raised rate last?</strong> {esc(stay)} A rate you miss often comes back: '
                 f'<a href="{BASE}how-long-do-rakuten-raised-rates-last/">how long raised rates last</a>.</p>') if stay else ""
    rose_html = (f"<p>These stores showed a higher headline rate on {long(last)} than on {long(prev)}, biggest rise first.</p>{table(rose)}{stay_html}"
                 if rose else f"<p>No store showed a higher headline rate on {long(last)} than on {long(prev)}.</p>")
    fell_html = (f"<p>These stores showed a lower headline rate on {long(last)} than on {long(prev)}, biggest fall first.</p>{table(fell)}"
                 if fell else f"<p>No store showed a lower headline rate on {long(last)} than on {long(prev)}.</p>")
    body = f"""
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(counts)} {esc(big)}</p></div>
{mini_cta(["rakuten"])}
<p>This page is information, not financial advice. It compares the headline rate in our reading on {long(last)} with the reading before it.{esc(left)} A rate can change within a day, "up to" rates apply to some categories only, and the rate shown when you activate is the one that counts.</p>
<h2>Stores that went up</h2>
{rose_html}
<h2>Stores that went down</h2>
{fell_html}
{join_line()}
<h2>The last {len(week)} reading{'' if len(week) == 1 else 's'}, day by day</h2>
<p>Each row compares that morning's reading with the one before it. Only stores read on both days are counted, so the totals grow when stores are added to the list.</p>
<div class="tablewrap"><table><thead><tr><th>Read on</th><th>Went up</th><th>Went down</th><th>Same</th><th>Biggest move</th></tr></thead><tbody>{wk}</tbody></table></div>
<h2>How the readings are taken</h2>
<p>Once a day, at about 5 AM Pacific, a script opens each store's public page on rakuten.com and records the headline rate in the page title. This page is rebuilt after every reading. Today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, where each store stands against all of our readings is on <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a>, and the full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>. The same daily counts are in <a href="{BASE}feed.xml">a feed</a>.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": "2026-12-01", "mainEntityOfPage": SITE + CHANGES_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(CHANGES_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, CHANGES_PATH,
                                              "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                              + f'<link rel="alternate" type="text/markdown" href="{BASE}{CHANGES_PATH}index.md">', og_type="article"))
    md_rows = lambda g: "\n".join(f"| {x[1]} | {x[2]} | {x[3]} |" for x in g)
    md_head = f"| Store | Rate on {nice(prev)} | Rate on {nice(last)} |\n|---|---|---|\n"
    write(CHANGES_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{CHANGES_PATH}\nRates read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
          f"{counts} {big}\n\n## Stores that went up\n\n" + (md_head + md_rows(rose) if rose else "None.")
          + (f"\n\nHow long does a raised rate last? {stay} See {SITE}how-long-do-rakuten-raised-rates-last/" if stay else "")
          + "\n\n## Stores that went down\n\n" + (md_head + md_rows(fell) if fell else "None.")
          + "\n\n## Day by day\n\n| Read on | Went up | Went down | Same | Biggest move |\n|---|---|---|---|---|\n"
          + "\n".join(f"| {c['day']} | {len(c['rose'])} | {len(c['fell'])} | {c['held']} | {biggest(c)} |" for c in week)
          + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq) + "\n")
    return title, desc


def changes_feed():
    """feed.xml: an Atom feed with one entry per reading for the last 14, each linking to the changes page. No referral link."""
    ch = _rate_changes()[-14:][::-1]
    if not ch:
        return False
    # the reading is taken at about 5 AM Pacific, which is 13:00 UTC
    stamp = lambda d: f"{d}T13:00:00Z"
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    pairs = lambda g: ", ".join(f"{x[1]} ({_say(x[2])} to {_say(x[3])})" for x in g[:10])
    entries = ""
    for c in ch:
        up, down = c["rose"], c["fell"]
        head = f"Rakuten rate changes, {long(c['day'])}: {len(up)} up, {len(down)} down"
        if up:
            head += f"; biggest rise {up[0][1]}, from {_say(up[0][2])} to {_say(up[0][3])}"
        elif down:
            head += f"; biggest fall {down[0][1]}, from {_say(down[0][2])} to {_say(down[0][3])}"
        else:
            head += "; no change"
        summary = (f"Against the reading on {long(c['prev'])}: {len(up)} stores showed a higher headline rate, {len(down)} a lower one and {c['held']} the same."
                   + (f" Up: {pairs(up)}." if up else "") + (f" Down: {pairs(down)}." if down else ""))
        entries += (f'<entry><title>{esc(head)}</title><link rel="alternate" type="text/html" href="{SITE}{CHANGES_PATH}"/>'
                    f"<id>tag:{DOMAIN},2026:rakuten-rate-changes/{c['day']}</id><published>{stamp(c['day'])}</published>"
                    f"<updated>{stamp(c['day'])}</updated><summary>{esc(summary)}</summary></entry>\n")
    write("feed.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
                      f"<title>{NAME}: Rakuten cash back rate changes</title>"
                      f"<subtitle>Which stores went up and down on Rakuten, read every morning.</subtitle>"
                      f'<link rel="self" type="application/atom+xml" href="{SITE}feed.xml"/>'
                      f'<link rel="alternate" type="text/html" href="{SITE}{CHANGES_PATH}"/>'
                      f"<id>{SITE}feed.xml</id><updated>{stamp(ch[0]['day'])}</updated>"
                      f"<author><name>{NAME}</name><uri>{SITE}</uri></author>\n{entries}</feed>\n")
    return True


AFTER_PATH = "rakuten-rates-after-cyber-monday-2026/"
AFTER_TITLE = "Which Rakuten stores dropped after Cyber Monday 2026? By store"


def after_page():
    """Each tracked store's newest Rakuten reading against its Cyber Monday (Nov 30, 2026) reading: kept, lower or higher.
    Built from research/rakuten-rates.csv on every build. On Cyber Monday itself, before any later reading exists,
    it shows Cyber Monday against Black Friday and says when the first later reading is taken."""
    CM, BF = "2026-11-30", "2026-11-27"
    try:
        import rates as _rates
        name = {s[2]: s[0] for s in _rates.STORES}
    except Exception:
        return False
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    rows, last = [], CM
    for key, h in STORE_HISTORY.items():
        v = dict(h)
        if CM not in v:
            continue
        sl = key.split("#")[0]
        nm = key.split("#")[1] if "#" in key else name.get(sl, sl)
        label = esc(nm)
        if key_slug(key):
            label = f'<a href="{BASE}{key_slug(key)}/">{label}</a>'
        rows.append((nm, label, v))
        last = max(last, h[-1][0])
    if len(rows) < 10:
        return False

    def cmp(a, b):
        """b against a: 'same', 'lower', 'higher' or 'changed' (a dollar amount that cannot be ranked)."""
        if a == b:
            return "same"
        x, y = _pct(a), _pct(b)
        if x is None or y is None:
            return "changed"
        return "lower" if y < x else "higher"

    def table(trs, cols):
        return (f'<div class="tablewrap"><table><thead><tr>{"".join(f"<th>{c}</th>" for c in cols)}</tr></thead>'
                f'<tbody>{"".join(trs)}</tbody></table></div>')

    key_rate = lambda r: -(_pct(r) if _pct(r) is not None else -1)
    faq_how = ("How is this measured?",
               "A script reads the headline rate in the title of each store's public page on rakuten.com once a day, at about "
               "5 AM Pacific. \"Up to\" rates apply to some categories only, and a rate can change within a day.")
    if last == CM:
        both = [(nm, lb, v[BF], v[CM]) for nm, lb, v in rows if BF in v]
        c = {k: sum(1 for x in both if cmp(x[2], x[3]) == k) for k in ("same", "lower", "higher", "changed")}
        nonzero = sum(1 for _, _, v in rows if v[CM] != "None")
        desc = (f"Read on Cyber Monday, {long(CM)}: {nonzero} of {len(rows)} stores showed Rakuten cash back. "
                f"From December 1 this page shows which kept the rate and which dropped.")
        answer = (f"On Cyber Monday, {long(CM)}, {nonzero} of the {len(rows)} stores we read every morning showed cash back on Rakuten. "
                  f"Of the {len(both)} also read on Black Friday, {c['higher']} showed more on Cyber Monday, {c['same']} the same and {c['lower']} less. "
                  f"Whether the rates hold after Monday is not stated by Rakuten. The first reading after Cyber Monday is taken at about 5 AM Pacific on December 1, "
                  f"and from then this page shows, store by store, which kept the rate, which dropped and which rose.")
        rows.sort(key=lambda r: (key_rate(r[2][CM]), r[0].lower()))
        main = (f'<h2>The Cyber Monday rates the later readings will be measured against</h2>'
                f'<p>Headline rate on each store\'s Rakuten page on the morning of {long(CM)}, with the Black Friday reading where we have one. '
                f'A dash means the store was added to the list after Black Friday.</p>'
                + table([f"<tr><td>{lb}</td><td>{esc(v.get(BF, '-'))}</td><td>{esc(v[CM])}</td></tr>" for nm, lb, v in rows],
                        [f"Store", "Nov 27 (Black Friday)", "Nov 30 (Cyber Monday)"]))
        faq = [("Do Rakuten's Cyber Monday rates last after Monday?",
                f"Rakuten's pages do not state an end date; that is not confirmed. This page compares each store's rate each morning from December 1 "
                f"with its Cyber Monday reading of {long(CM)}, so the answer is shown store by store once the first later reading exists."),
               ("Were Rakuten rates higher on Cyber Monday or Black Friday?",
                f"Of {len(both)} stores read on both mornings, {c['higher']} showed a higher headline rate on Cyber Monday, {c['same']} the same and {c['lower']} a lower one."),
               faq_how]
        md_rows = "\n".join(f"| {nm} | {v.get(BF, '-')} | {v[CM]} |" for nm, lb, v in rows)
        md_table = f"| Store | Nov 27 (Black Friday) | Nov 30 (Cyber Monday) |\n|---|---|---|\n{md_rows}\n"
    else:
        cur = []
        for nm, lb, v in rows:
            if last not in v:
                continue
            after = sorted(d for d in v if d > CM)
            moved = next((d for d in after if v[d] != v[CM]), None)
            cur.append((nm, lb, v[CM], v[last], cmp(v[CM], v[last]), moved))
        g = {k: sorted((x for x in cur if x[4] == k), key=lambda x: (key_rate(x[3]), x[0].lower())) for k in ("same", "lower", "higher", "changed")}
        kept_paying = [x for x in g["same"] if x[3] != "None"]
        days = (date.fromisoformat(last) - date.fromisoformat(CM)).days
        ago = "the morning after Cyber Monday" if days == 1 else f"{days} days after Cyber Monday"
        names = lambda xs, k: ", ".join(f"{x[0]} ({_say(x[3])})" for x in xs[:k])
        desc = (f"On {long(last)}, {len(kept_paying)} of {len(cur)} stores still showed their Cyber Monday Rakuten rate, "
                f"{len(g['lower'])} showed less and {len(g['higher'])} more. Store by store.")
        answer = (f"On {long(last)}, {ago}, {len(kept_paying)} of the {len(cur)} stores we read every morning still showed the same Rakuten cash back rate as on Cyber Monday, {long(CM)}. "
                  f"{len(g['lower'])} showed a lower rate and {len(g['higher'])} a higher one"
                  + (f"; {len(g['same']) - len(kept_paying)} showed no cash back on both days." if len(g['same']) > len(kept_paying) else "."))
        tr3 = lambda x: f"<tr><td>{x[1]}</td><td>{esc(x[2])}</td><td>{esc(x[3])}</td><td>{nice(x[5]) if x[5] else ''}</td></tr>"
        cols3 = ["Store", "Nov 30 (Cyber Monday)", f"{nice(last)}", "First day it differed"]
        main = ""
        if g["lower"] or g["changed"]:
            main += (f'<h2>Lower than on Cyber Monday</h2><p>These stores showed a lower headline rate on {long(last)} than on Cyber Monday morning.</p>'
                     + table([tr3(x) for x in g["lower"] + g["changed"]], cols3))
        if kept_paying:
            main += (f'<h2>Still at the Cyber Monday rate</h2><p>These stores showed the same headline rate on {long(last)} as on Cyber Monday morning.</p>'
                     + table([f"<tr><td>{x[1]}</td><td>{esc(x[3])}</td></tr>" for x in kept_paying], ["Store", f"Rate on Nov 30 and on {nice(last)}"]))
        if g["higher"]:
            main += (f'<h2>Higher than on Cyber Monday</h2><p>These stores showed more on {long(last)} than on Cyber Monday morning.</p>'
                     + table([tr3(x) for x in g["higher"]], cols3))
        faq = [("Do Rakuten's Cyber Monday rates last after Monday?",
                f"For some stores. On {long(last)}, {len(kept_paying)} of {len(cur)} stores read still showed their Cyber Monday rate and {len(g['lower'])} showed less"
                + (f", among them {', '.join(x[0] + ' (' + _say(x[3]) + ', was ' + _say(x[2]) + ')' for x in g['lower'][:6])}." if g["lower"] else ".")),
               ("Which stores still pay their Cyber Monday rate on Rakuten?",
                (f"On {long(last)}: {names(kept_paying, 8)}" + (f", and {len(kept_paying) - 8} more in the table." if len(kept_paying) > 8 else ".")) if kept_paying
                else f"None of the {len(cur)} stores read on {long(last)} showed its Cyber Monday rate."),
               faq_how]
        md_rows = "\n".join(f"| {x[0]} | {x[2]} | {x[3]} | {x[4] if x[4] != 'same' else 'same'} |" for k in ("lower", "changed", "same", "higher") for x in g[k])
        md_table = f"| Store | Nov 30 (Cyber Monday) | {nice(last)} | Against Cyber Monday |\n|---|---|---|---|\n{md_rows}\n"
    title = AFTER_TITLE
    body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>
<p>This page is information, not financial advice. The rates are our own once-a-day readings of the headline rate on each store's public Rakuten page. "Up to" rates apply to some categories only, a rate can change within a day, and the rate shown when you activate is the one that counts.</p>
{main}
<h2>How the readings are taken</h2>
<p>Once a day, at about 5 AM Pacific, a script opens each store's public page on rakuten.com and records the headline rate in the page title. This page compares the newest reading with the one taken on the morning of Cyber Monday, {long(CM)}, and is rebuilt after every reading. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>. Today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, the day itself is on <a href="{BASE}rakuten-cyber-monday-cash-back-2026/">Rakuten on Cyber Monday 2026</a>, and <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a> shows where each store stands against all of our readings.</p>
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="https://www.rakuten.com/stores">Rakuten: store pages (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": CM, "mainEntityOfPage": SITE + AFTER_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{mini_cta(["rakuten"])}{body}</article></div>')
    write(AFTER_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, AFTER_PATH,
                                            "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                            + f'<link rel="alternate" type="text/markdown" href="{BASE}{AFTER_PATH}index.md">',
                                            og_type="article"))
    write(AFTER_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{AFTER_PATH}\nRates read: {last}\nPublisher: {NAME} (independent; this page ends with a disclosed referral link)\n\n"
          f"{answer}\n\n{md_table}\n" + "".join(f"**{q}**\n{a}\n\n" for q, a in faq))
    return title, desc


HOLIDAY_SLUGS = {"rakuten-black-friday-cash-back-2026": "<h2>Exclusions</h2>",
                 "rakuten-cyber-monday-cash-back-2026": "<h2>How it differs from Black Friday</h2>"}


def holiday_today_html(with_join=False):
    """One line, rebuilt every day, for the holiday pages Bing Copilot cites most (owner 12-07: Copilot citations fell 153 -> 49
    once Cyber Monday passed): Rakuten's promotions heading as read today and the highest rates read this morning."""
    import csv
    try:
        rows = list(csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")))
        ev = [r for r in csv.DictReader(open(ROOT / "research" / "rakuten-events.csv")) if r.get("headline")]
    except Exception:
        return ""
    if not rows:
        return ""
    day = max(r["date"] for r in rows)
    got = [(_pct(r["rate"]) or 0.0, r["store"], r["rate"]) for r in rows if r["date"] == day and "%" in r["rate"]]
    if not got:
        return ""
    got.sort(key=lambda x: -x[0])
    top = "; ".join(f"{html.escape(s)} {html.escape(rt)}" for _, s, rt in got[:6])
    n10 = sum(1 for p, _, _ in got if p >= 10)
    long = date.fromisoformat(day).strftime("%B %-d, %Y")
    e = [r for r in ev if r["date"] == day]
    head = f'Rakuten\'s promotions page is headed "{html.escape(e[-1]["headline"])}". ' if e else ""
    return (f'<p><strong>Today, {long}:</strong> {head}The highest rates this site read this morning were {top}; '
            f'{n10} of {len(got)} tracked stores were at 10% or more. Every store: '
            f'<a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>.'
            + (f' New to Rakuten: <a href="{BASE}rakuten-referral-link-vs-signing-up-directly/">the referral link vs signing up '
               f'directly</a>, both $50 when read on {next_terms.others_read()}.' if with_join else '') + '</p>')


def holiday_grid_html():
    """Every tracked store's headline rate on each day from Nov 24 to Nov 30, 2026, with a count of how many
    rose, fell or stayed. Built from research/rakuten-rates.csv, so it grows by itself each day through Cyber Monday."""
    try:
        import rates as _rates
        slug = {s[0]: s[2] for s in _rates.STORES}
    except Exception:
        return ""
    by = {}
    for sl, h in STORE_HISTORY.items():
        w = [(d, r) for d, r in h if "2026-11-24" <= d <= "2026-11-30"]
        if w:
            by[sl] = dict(w)
    days = sorted({d for v in by.values() for d in v})
    if len(days) < 2:
        return ""
    name = {v: k for k, v in slug.items()}

    def num(rate):
        if rate == "None":
            return 0.0
        m = re.fullmatch(r"(?:Up to )?([\d.]+)%", rate)
        return float(m.group(1)) if m else None

    last = days[-1]
    up = down = same = none = 0
    rows = []
    for key, v in by.items():
        if last not in v:
            continue
        sl = key.split("#")[0]
        if "#" in key:
            name[sl] = key.split("#")[1]
        ds = sorted(v)
        a, b = num(v[ds[0]]), num(v[last])
        if v[last] == "None":
            none += 1
        if len(ds) < 2 or a is None or b is None:
            note = "" if len(ds) > 1 else "first reading"
        elif b > a:
            up += 1; note = "higher"
        elif b < a:
            down += 1; note = "lower"
        else:
            same += 1; note = "same"
        store = esc(name.get(sl, sl))
        if key_slug(key):
            store = f'<a href="{BASE}{key_slug(key)}/">{store}</a>'
        cells = "".join(f"<td>{esc(v.get(d, '-'))}</td>" for d in days)
        rows.append((-(b if b is not None else -1), name.get(sl, sl).lower(), f"<tr><td>{store}</td>{cells}<td>{note}</td></tr>"))
    n_first = sum(1 for r in rows if r[2].endswith("<td>first reading</td></tr>"))
    firsts = f" {n_first} were added to the list that day, so they have one reading and nothing to compare yet." if n_first else ""
    rows.sort()
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    labels = {"2026-11-26": " (Thanksgiving)", "2026-11-27": " (Black Friday)", "2026-11-30": " (Cyber Monday)"}
    head = "".join(f"<th>{nice(d)}{labels.get(d, '')}</th>" for d in days)
    return (f'<h2>Every store we track, day by day from November 24</h2>'
            f'<p>We read the headline rate on each store\'s Rakuten page once a day. Of the {len(rows)} stores read on {long(last)}, '
            f'{up} showed a higher headline rate than on their first reading, {down} a lower one and {same} the same. '
            f'{none} showed no cash back.{firsts} A column was added each day through Cyber Monday, November 30. '
            f'"Up to" rates apply to some categories only; each store\'s page lists them. '
            f'<a href="{BASE}rakuten-rate-history/">Full history and download</a>.</p>'
            f'<div class="tablewrap"><table><thead><tr><th>Store</th>{head}<th>Against first reading</th></tr></thead>'
            f'<tbody>{"".join(r[2] for r in rows)}</tbody></table></div>')


# Fee calculator data: (credit, dollars per year at face value, note). Sources: the credit pages in content/, and the banks' own card pages on the day in "read".
# "read" is the day somebody compared every amount with the bank's page (owner 2026-12-22: the page took the day of the build and so said "checked on <today>" on every
# day since November 21). Change it only with such a reading; stale.py names a card whose reading is older than 30 days.
CALC = {
    "amex": {"card": "Amex Platinum", "fee": 895, "read": "2026-12-22", "more": "amex-platinum-credits-real-value",
             "extras": "lounges, hotel status, travel protections and points", "credits": [
        ("Hotel credit (prepaid Fine Hotels + Resorts, The Hotel Collection or Airbnb Luxe via Amex Travel)", 600, "$300 each half-year"),
        ("Resy restaurants", 400, "$100 per quarter"),
        ("Digital entertainment (streaming)", 300, "$25 per month"),
        ("lululemon", 300, "$75 per quarter"),
        ("Equinox membership", 300, "yearly"),
        ("CLEAR+ membership", 219, "yearly"),
        ("Airline incidental fees", 200, "one airline you pick; not tickets"),
        ("Uber Cash", 200, "$15 per month, $35 in December"),
        ("Oura ring", 200, "hardware only"),
        ("Walmart+ membership", 155, "$12.95 per month plus tax"),
        ("Uber One membership", 120, "yearly"),
        ("Global Entry or TSA PreCheck", 30, "$120 once every 4 years"),
    ]},
    "reserve": {"card": "Chase Sapphire Reserve", "fee": 795, "read": "2026-12-22", "cta": "chase", "more": "chase-sapphire-reserve-credits-real-value",
                "extras": "airport lounge access, the higher earning rates and points", "credits": [
        ("Travel credit", 300, "any travel purchase, each account year"),
        ("The Edit hotels", 500, "$250 per prepaid stay of two nights or more"),
        ("Dining (Exclusive Tables restaurants on OpenTable)", 300, "$150 each half-year"),
        ("StubHub and viagogo", 300, "$150 each half-year, through 2027"),
        ("DoorDash promos", 420, "$35 a month in three separate promos"),
        ("DashPass membership", 120, "Chase's stated value"),
        ("Lyft", 120, "$10 a month, through September 2027"),
        ("Peloton membership", 120, "$10 a month, through 2027"),
        ("Apple TV and Apple Music", 324, "Chase's stated value"),
        ("Global Entry, TSA PreCheck or NEXUS", 30, "$120 once every 4 years"),
    ]},
    "preferred": {"card": "Chase Sapphire Preferred", "fee": 95, "read": "2026-12-22", "cta": "chase", "more": "chase-sapphire-preferred-one-trip-a-year",
                  "extras": "trip and rental car cover, transfers to airline and hotel programs, and the points you earn", "credits": [
        ("Hotel credit (hotel stays bought through Chase Travel)", 100, "each account year"),
        ("DashPass membership", 120, "only if you would pay for it"),
        ("DoorDash promo", 120, "$10 a month off one non-restaurant order, with DashPass"),
        ("Global Entry, TSA PreCheck or NEXUS", 30, "$120 once every 4 years"),
    ]},
}


# What each Amex Platinum credit still has in 2026 for a card opened in the last days of December (periods read on Amex's own card page, December 23, 2026).
# Memberships and the ring are left out: paying for them twice within days is not something a reader would do anyway.
CALC_DEC = {"Hotel credit (prepaid Fine Hotels + Resorts, The Hotel Collection or Airbnb Luxe via Amex Travel)": 300, "Resy restaurants": 100,
            "Digital entertainment (streaming)": 25, "lululemon": 75, "Airline incidental fees": 200, "Uber Cash": 35}
CALC_DEC_LAST = "2026-12-31"   # the section leaves the page with the first build after this day; the script hides it at midnight


def calc_december():
    """The fee calculator's answer to "December or January?", gone by itself on January 1."""
    if date.today().isoformat() > CALC_DEC_LAST:
        return ""
    assert set(CALC_DEC) <= {c[0] for c in CALC["amex"]["credits"]}, "CALC_DEC names a credit the calculator does not have"
    return f"""<section id="decjan"><h2>Open the Amex Platinum in December or in January?</h2>
<p>December pays only if you would use some of these six credits by December 31 anyway. They run by month, quarter, half-year or calendar year, so a card opened now may still use the end of 2026, and they start again on January 1. At most that is ${sum(CALC_DEC.values())} more; the ${CALC["amex"]["fee"]} fee is the same in either month.</p>
<p id="decsum" aria-live="polite"><strong>Score the credits above</strong> and your own December figure shows here.</p>
<table><thead><tr><th>Credit</th><th>Left in 2026, at most</th><th>What it asks</th></tr></thead><tbody>
<tr><td>Hotel</td><td>$300</td><td>A prepaid booking through Amex Travel, processed before 11:59 PM Central on December 31. The stay can be later</td></tr>
<tr><td>Airline fees</td><td>$200</td><td>Pick one airline first. Bags and seats, not tickets</td></tr>
<tr><td>Resy</td><td>$100</td><td>Enroll first, then pay at a US Resy restaurant</td></tr>
<tr><td>lululemon</td><td>$75</td><td>Enroll first. US stores and lululemon.com, no outlets</td></tr>
<tr><td>Uber Cash</td><td>$35</td><td>Add the card to your Uber account. US rides and orders</td></tr>
<tr><td>Streaming</td><td>$25</td><td>Enroll first. Only the services Amex names</td></tr></tbody></table>
<p>What can spoil it: you need the card number in time. Amex's page says approved applicants who are eligible can use an instant card number the same day; it does not promise one to everybody. Whether a charge made on December 31 that posts in January still counts for 2026 depends on the date the business sends to Amex, so buy as early as you can. Would use none of the six by then? Waiting loses nothing here. Amounts and periods read on Amex's own Platinum page on December 23, 2026; the hotel booking rule is reported by One Mile at a Time and Travel Update. Memberships and the Oura ring are left out.</p></section>"""


# ---- Amex: the join line where the reader stands, and "December or January?" (owner 2026-12-23) ----
# /amex-platinum/ stood in the phone menu with 12,054 points of cards and no way to join; on the three Amex referral pages the first button stood at 948 to 1,168 points,
# below the first screen of a phone (844). The button now stands between the heading and the short answer, with the offer, the spending and the yearly fee in one sentence and
# a line for the readers the card is wrong for. In the page's file the short answer still comes first, for ChatGPT and the search engines: only style.css puts the join line
# above it on the screen. No title, heading or first paragraph changes. Undo: AMEX_FIRST = False (then AMEX_DEC_ON and the home page's line go too).
AMEX_FIRST = True
AMEX_LINK_PAGE = "amex-platinum-referral-link-december-2026"
AMEX_NO_FEE = "amex-blue-cash-referral-link-december-2026"
AMEX_FEW_FLIGHTS = "amex-platinum-worth-it-occasional-flyer"
AMEX_GOLD = "amex-gold-referral-link-december-2026"
AMEX_CARD = {AMEX_LINK_PAGE: "Platinum Card", AMEX_GOLD: "Gold Card", AMEX_NO_FEE: "Blue Cash Everyday Card"}
# Four pages that people open to learn the Platinum's offer have the same join line in the same place: on the first of them the button stood 1,641 points down, under a short
# answer of a whole screen. Undo for these four alone: empty the tuple.
AMEX_OFFER_PAGES = ("amex-platinum-welcome-offer-today", "amex-platinum-referral-vs-public-offer", "highest-amex-platinum-welcome-offer-how-to-check",
                    "amex-platinum-welcome-offer-spending-requirement", "amex-referral-offer-how-it-works", "amex-platinum-approval-requirements",
                    "amex-once-per-lifetime-welcome-offer-rule")   # the last three: job 8, 2026-12-23, questions somebody asks before applying
AMEX_DOC_LIST = "https://www.doctorofcredit.com/best-current-credit-card-sign-bonuses/"   # read December 23, 2026
AMEX_BOX = {AMEX_GOLD: "American Express Gold Card", AMEX_NO_FEE: "Amex Blue Cash Everyday Card"}   # the box at the end of these two pages is about their own card, not the Platinum
# The words beside the first button, page by page. {n}, {need} and {day} are what our own link showed for that card when a person last read it (research/amex-link-offers.csv).
AMEX_WORDS = {
    AMEX_LINK_PAGE: 'Read {day}: "as high as {n}" Membership Rewards points after {need}, on a card that costs $895 a year. {public} You see your own number before you accept the card; '
                    'Amex\'s page said on {score} that your credit score is not affected until then.',
    AMEX_GOLD: 'Gold Card, read {day}: "as high as {n}" Membership Rewards points after {need}, on a card that costs $325 a year{same}. The button opens on the Platinum Card, which costs $895 a year: '
               'press "View Cards with Referral Offers" there and choose the Gold Card. Amex shows your own number before you accept.',
    AMEX_NO_FEE: 'Blue Cash Everyday: 3% back on U.S. online retail, on up to $6,000 a year (read December 6, 2026), with no annual fee, and "as high as {n}" back after {need} (read {day}). '
                 'The button opens on the Platinum Card, which costs $895 a year: '
                 'press "View Cards with Referral Offers" there and choose Blue Cash Everyday.',
}
extras_nofee.own(AMEX_NO_FEE, AMEX_CARD, AMEX_BOX, AMEX_WORDS)   # the page about every card without a fee: our link leads to one of them
AMEX_DAY_RULES = ("Days: Doctor of Credit's [year-end checklist](https://www.doctorofcredit.com/year-end-credit-card-checklist-for-2026-travel-credits-spend-reset-application-strategy-more/) and its "
                  "[list of instant card numbers](https://www.doctorofcredit.com/list-of-credit-cards-that-issue-an-instant-card-number/), and "
                  "[AwardWallet on instant card numbers](https://awardwallet.com/credit-cards/instant-approval-virtual-card-number/), all read December 23, 2026; "
                  "[Uber's terms](https://www.uber.com/us/en/u/amex/), read November 20, 2026.")   # Amex's own pages are closed to programs: a rule only they can prove is not on the page


def amex_long(day):
    return date.fromisoformat(day).strftime("%B %-d, %Y")


def amex_day(day):
    """A day beside a button: its year only once that year is over."""
    d = date.fromisoformat(day)
    return f"{d:%B} {d.day}" + ("" if d.year == date.today().year else f", {d.year}")


def amex_link_rows():
    """research/amex-link-offers.csv, one row per day on which a person read the list behind our own link. A bare number ("175000", "200") gets its commas and the unit of that
    card's public offer, so a day and thirteen numbers are enough."""
    unit = {r["card"]: "$" if re.match(r"(?:As high as )?\$", r["offer"]) else " miles" if " miles" in r["offer"] else " points" for r in csv.DictReader((ROOT / "research" / "amex-cards.csv").open())}

    def cell(card, said):
        said = re.sub(r"(?i)^as high as\s+", "", (said or "").strip())
        if card == "read" or not re.fullmatch(r"\$?\d[\d,]*", said):
            return said
        n = f"{int(said.lstrip('$').replace(',', '')):,}"
        return "$" + n if unit.get(card) == "$" else n + unit.get(card, "")
    return [{k: cell(k, v) for k, v in r.items()} for r in csv.DictReader((ROOT / "research" / "amex-link-offers.csv").open())]


def amex_link_offers():
    """{card: (amount, spending, day)}: what our own Amex link showed for a card when a person last read it. A cell may hold the amount alone, then the spending stays the one
    read before."""
    out = {}
    for r in amex_link_rows():
        for card, said in r.items():
            m = re.match(r"(\$?[\d,]+)(?: (?!after)[a-z]+)?(?: after (\$[\d,]+) in (\d+) months)?", said or "") if card != "read" else None
            if m:
                out[card] = (m.group(1), f"{m.group(2)} of purchases in {m.group(3)} months" if m.group(2) else out.get(card, ("", ""))[1], r["read"])
    return out


def amex_dated():
    """The box and the line beside the Amex button on every other page: "On <day> this referral page said ...", amount, spending and day out of the newest row for the Platinum Card, because
    no program reads that page any more (2026-12-23). links.json is not written, its url is not touched: only the text held in memory changes."""
    n, need, day = amex_link_offers()["Platinum Card"]
    for k, who in (("offer", "The referral page"), ("top", "This referral page")):
        was = f'{who} says "as high as 175,000" Membership Rewards points after $12,000 of purchases in 6 months,'
        LINKS["amex"][k] = LINKS["amex"][k].replace(was, f'On {amex_long(day)} {who[0].lower()}{who[1:]} said "as high as {n}" Membership Rewards points after {need},', 1)


amex_dated()
extras_old.mark(LINKS)   # 2026-12-30: an offer nobody has read for LIMIT days says so beside its button


def amex_public_words(card, n, day):
    """Beside the link's amount: what Amex's own public page said, with its own day, never as if both had been read on one day unless they were."""
    rows = [r for r in amex_public_rows() if r["card"] == card]
    if card == "gold":   # on December 8 a person read both pages a minute apart (the page itself says so)
        both = {"2026-12-08": "100,000", **{r["date"]: r["points"] for r in rows if not r["source"]}}
        return ", the same as on Amex's public page that day" if both.get(day) == n else ""
    new, num = rows[-1], lambda x: int(x.replace(",", ""))
    on = amex_day(new["date"])
    who = new["source"] or "Amex's public page"
    if num(new["points"]) == num(n):
        return f"{who} named the same top figure on {on}; neither way is reliably higher."
    return (f"{who} named a {'higher' if num(new['points']) > num(n) else 'lower'} top figure on {on}: as high as {new['points']} points after ${new['spend']} of purchases in {new['months']} months, "
            f"with the ${new['fee']} annual fee.")


def amex_words(slug):
    """The words of AMEX_WORDS for this page, with the newest reading in them."""
    slug = AMEX_LINK_PAGE if slug in AMEX_OFFER_PAGES else slug
    n, need, day = amex_link_offers()[AMEX_CARD[slug]]
    if not need:
        raise SystemExit(f"research/amex-link-offers.csv names no spending for the {AMEX_CARD[slug]}")   # never the points without what they ask for
    return AMEX_WORDS[slug].format(n=n, need=need, day=amex_long(day), score=amex_day("2026-12-08"), public=amex_public_words("platinum", n, day) if slug == AMEX_LINK_PAGE else "",
                                   same=amex_public_words("gold", n, day) if slug == AMEX_GOLD else "") + extras_old.note("amex", date.fromisoformat(day))


def amex_join(slug, note=""):
    """The Amex join line for the first screen of a referral page and of /amex-platinum/: who earns, the words of that page, the button, and for whom the card is wrong."""
    had = "if you have or had the Platinum Card: you may get no welcome offer. Or " if slug == "amex-once-per-lifetime-welcome-offer-rule" else ""
    slug = AMEX_NO_FEE if slug == extras_nofee.SLUG else slug
    slug = AMEX_LINK_PAGE if slug in AMEX_OFFER_PAGES else slug
    no_fee = f'With no annual fee: <a href="{BASE}{AMEX_NO_FEE}/">Blue Cash Everyday</a>.'
    wrong = {AMEX_LINK_PAGE: f'if you would not use about $900 of its credits a year anyway: <a href="{BASE}{AMEX_FEW_FLIGHTS}/">the count for a few flights a year</a>. {no_fee}',
             AMEX_GOLD: f"if you would not keep a card at $325 a year. {no_fee}",
             AMEX_NO_FEE: "if you carry a balance, or if a card you have already pays 3% online. Too late for an order you place today, unless Amex gives you a card number at once; the card itself comes by mail."
                          + (" Amex's public page named the same amount that day." if amex_link_offers()[AMEX_CARD[AMEX_NO_FEE]][0::2] == ("$200", "2026-12-09") else "")
                          + f' <a rel="noopener" target="_blank" href="{AMEX_DOC_LIST}">Doctor of Credit&#x27;s list</a>, updated December 16, 2026, names $250 elsewhere for the same spending.'}[slug]
    return (f'<div class="amexjoin"><p class="minicta"><span><strong>Referral link: we earn points if you are approved.</strong> {esc(amex_words(slug))}</span> '
            f'<a class="btn small" rel="sponsored nofollow" data-go="amex" data-pos="top" href="{BASE}go/amex/">{esc(LINKS["amex"]["button"])}</a>{public_link("amex")}</p>'
            f'<p class="fine amexnot"><strong>Not for you</strong> {had}{wrong}{note}</p></div>')


# How much of 2026 is left on the Platinum for a card approved by a day in the last week of December: the amounts are CALC_DEC's, so this part and /fee-calculator/ cannot
# disagree. Counted with care: only with a card number on the spot; from December 27 on neither Uber Cash (up to 48 hours to appear) nor the airline credit (the airline's own
# date decides, and it can come late), and on December 31 only the prepaid hotel, whose half-year goes by the day of the booking. A row leaves with its day, the whole part on January 1.
AMEX_DEC_HEAD = "Open it in December or wait until January?"
AMEX_DEC = [("2026-12-26", "December 26", ("Hotel", "Airline", "Resy", "lululemon", "Uber", "Digital"),
             "Hotel $300: prepaid, through Amex Travel. Airline fees $200: pick the airline first; not tickets. Resy $100, lululemon $75 and streaming $25: enroll first. Uber Cash $35: can take 48 hours to appear"),
            ("2026-12-29", "December 29", ("Hotel", "Resy", "lululemon", "Digital"),
             "Hotel $300, Resy $100, lululemon $75, streaming $25, each as above. Airline fees and Uber Cash could come too late"),
            ("2026-12-31", "December 31", ("Hotel",), "The hotel alone, booked prepaid through Amex Travel that day. Doctor of Credit says to book before the 31st. The stay can be later")]


def amex_december():
    """"December or January?" as Markdown, for the Platinum referral page, its .md copy and /amex-platinum/; "" from January 1 on."""
    today = date.today().isoformat()
    if not AMEX_FIRST or today > CALC_DEC_LAST:
        return ""
    left = lambda names: sum(v for k, v in CALC_DEC.items() if k.startswith(names))
    assert left(AMEX_DEC[0][2]) == sum(CALC_DEC.values()), "AMEX_DEC's first row is not the calculator's December sum"
    rows = [(who, left(names), what) for day, who, names, what in AMEX_DEC if today <= day]
    if rows and " as above" in rows[0][2]:   # the row it points to has left with its day
        rows[0] = (rows[0][0], rows[0][1], rows[0][2].replace("Hotel $300, Resy $100, lululemon $75, streaming $25, each as above.", "Hotel $300: prepaid, through Amex Travel. Resy $100, lululemon $75 and streaming $25: enroll first."))
    table = "".join(f"| {who} | ${n} | {what} |\n" for who, n, what in rows)
    return (f"## {AMEX_DEC_HEAD}\n\n"
            "Six of the Platinum Card's credits are counted here; memberships and the Oura ring are left out. Each has a 2026 part that ends on December 31. The date the business sends to Amex decides; a charge sent late or with a January date can count for 2027, so buy as early as you can. You need the card number first: Amex shows it right after "
            "approval if it can verify who you are, and not everybody gets that. The card itself comes by mail, likely too late for 2026. Resy, lululemon and streaming also need an enrollment.\n\n"
            f"**If you would not buy these things anyway, December gains you nothing and waiting loses nothing.** The ${CALC['amex']['fee']} annual fee is the same in either month, and a card opened now has all of 2027's credits too.\n\n"
            f"| Approved by | At most | Which credits, and what each needs first |\n|---|---|---|\n{table}| Later | $0 | Nothing of 2026 |\n\n"
            "One rule changes as well: a prepaid Fine Hotels + Resorts booking needs one night for the hotel credit until December 31, and two from January 1.\n\n"
            f"Amounts: Amex's own Platinum page, read December 23, 2026. {AMEX_DAY_RULES} "
            f"Your own sum: [annual fee calculator]({BASE}fee-calculator/#decjan).\n")


# From January 1 on the same place answers "now, or wait?": which of the year's credits ends next, counted from the day of the build, so it stays right all year. The amounts are the
# calculator's (CALC), cut into the periods Amex's own page named on December 23, 2026.
AMEX_NEXT_HEAD = "Open it now, or wait?"
AMEX_RUN = [("month", "Uber Cash", 15, "add the card to your Uber account"), ("month", "Digital entertainment (streaming)", 25, "enroll first"),
            ("quarter", "Resy restaurants", 100, "enroll first"), ("quarter", "lululemon", 75, "enroll first"),
            ("half", "Hotel credit (prepaid Fine Hotels + Resorts, The Hotel Collection or Airbnb Luxe via Amex Travel)", 300, "a prepaid stay of two nights or more through Amex Travel"),
            ("year", "Airline incidental fees", 200, "pick the airline first; bags and seats, not tickets")]
AMEX_RUN_SAY = {"Digital entertainment (streaming)": "Streaming", "Resy restaurants": "Resy", "Airline incidental fees": "Airline fees"}   # as the table calls them


def amex_next():
    """"Open it now, or wait?" as Markdown; "" until December 31, 2026, when amex_december() stands there."""
    today = date.today()
    if not AMEX_FIRST or today.isoformat() <= CALC_DEC_LAST:
        return ""
    whole = {c[0]: c[1] for c in CALC["amex"]["credits"]}
    times = {"month": 12, "quarter": 4, "half": 2, "year": 1}
    assert all(whole[k] == n * times[p] + (20 if k == "Uber Cash" else 0) for p, k, n, _ in AMEX_RUN), "AMEX_RUN and the calculator name different amounts"

    def ends(period, day):
        last = {"month": day.month, "quarter": (day.month + 2) // 3 * 3, "half": 6 if day.month < 7 else 12, "year": 12}[period]
        return (date(day.year, last, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    rows = {}
    for period, name, n, needs in AMEX_RUN:
        end = ends(period, today)
        if (end - today).days < 5:   # a card opened now would hardly be used by then: the next period
            end = ends(period, end + timedelta(days=1))
        n += 20 if name == "Uber Cash" and end.month == 12 else 0
        rows.setdefault(end, []).append((n, f"{AMEX_RUN_SAY.get(name, name.split(' credit (')[0])} ${n}: {needs}"))
    table = "".join(f'| {end:%B} {end.day}{"" if end.year == today.year else f", {end.year}"} | ${sum(n for n, _ in r)} | {". ".join(w for _, w in r)} |\n' for end, r in sorted(rows.items()))
    return (f"## {AMEX_NEXT_HEAD}\n\n"
            f"**If you would not buy these things anyway, opening it now gains you nothing and waiting loses nothing.** The ${CALC['amex']['fee']} annual fee is the same in any month.\n\n"
            "Six of the Platinum Card's credits are counted here; memberships and the Oura ring are left out. Each runs by month, quarter, half-year or calendar year, and what a period leaves "
            "unused is gone. So each row is what waiting past that day costs somebody who would have used it. You need the card number first: Amex shows it right after approval if it can verify who you are, and not everybody gets that; the card itself comes by mail.\n\n"
            f"| Ends on | At most | Which credits, and what each needs first |\n|---|---|---|\n{table}\n"
            f"The second annual fee is reported to post [with the 13th statement]({BASE}amex-platinum-annual-fee-when-charged-and-refund/), so a card opened now has the rest of {today.year}'s credits and the start of {today.year + 1}'s for one fee.\n\n"
            "Amounts: Amex's own Platinum page, last read December 23, 2026; Amex can change them. Since January 1, 2027, Fine Hotels + Resorts needs two nights. "
            "Card number: [AwardWallet](https://awardwallet.com/credit-cards/instant-approval-virtual-card-number/) and "
            "[Doctor of Credit](https://www.doctorofcredit.com/list-of-credit-cards-that-issue-an-instant-card-number/), both read December 23, 2026. "
            f"Your own sum: [annual fee calculator]({BASE}fee-calculator/).\n")


def amex_when():
    return amex_december() or amex_next()


def amex_december_html(button):
    """The same part on a built page, in a box of its own; December's is taken away at midnight by the reader's own clock, January's comes with the first build of the new year. With the
    join button under it on the referral page."""
    text, december = amex_when(), bool(amex_december())
    if not text:
        return ""
    body = markdown.markdown(text, extensions=["tables"]).replace("<table>", '<div class="tablewrap"><table>').replace("</table>", "</table></div>")
    body = re.sub(r'<a href="(https?://[^"]+)"', r'<a rel="noopener" target="_blank" href="\1"', body)
    head, _, last = body.rpartition("<p>Amounts: ")
    body = f'{head}<p class="fine">Amounts: {last}'
    join = (f'<p class="minicta"><span><strong>Referral link: we earn points if you are approved.</strong> {esc(LINKS["amex"]["top"])}</span> '
            f'<a class="btn small" rel="sponsored nofollow" data-go="amex" data-pos="{'december' if december else 'now'}" href="{BASE}go/amex/">{esc(LINKS["amex"]["button"])}</a></p>') if button else ""
    if not december:
        return f'<section class="amexdec" id="now">{body}{join}</section>'
    y, m, d = (int(x) for x in CALC_DEC_LAST.split("-"))
    return (f'<section class="amexdec" id="december">{body}{join}</section>'
            f"<script>if(new Date()>=new Date({y},{m - 1},{d + 1}))document.getElementById('december').remove()</script>")


# One line that leads there, above the quick answers of the Amex pages people opened between November 23 and December 20; not on the fee page of an occasional flyer, which
# has the answer itself, and gone on January 1.
AMEX_DEC_ON = {"amex-platinum-digital-entertainment-credit-what-counts", "amex-platinum-centurion-lounge-guest-rules", "amex-platinum-annual-fee-when-charged-and-refund",
               "amex-platinum-foreign-transaction-fees-abroad", "amex-platinum-approval-requirements", "amex-platinum-for-golfers", "amex-platinum-hotel-credit-how-it-works",
               "amex-platinum-rental-car-status-and-insurance", "amex-platinum-resy-credit-how-it-works", "amex-platinum-vs-delta-skymiles-reserve", "amex-platinum-welcome-offer-today",
               "highest-amex-platinum-welcome-offer-how-to-check", "amex-platinum-referral-vs-public-offer", "amex-platinum-credits-real-value"}


def amex_december_line(where):
    """where: "home" for the home page's one plain line, gone on January 1, else for the pages in AMEX_DEC_ON, whose line then leads to the new part."""
    if not AMEX_FIRST:
        return ""
    if date.today().isoformat() > CALC_DEC_LAST:
        return "" if where == "home" else (f'<p>Opening the Platinum Card now? <a href="{BASE}{AMEX_LINK_PAGE}/#now">Which of its credits ends next, what each needs first, and when waiting '
                                           'loses nothing</a>.</p>')
    if where == "home":
        return (f'<section class="all homeamex"><div class="wrap narrow"><p>Thinking about the Amex Platinum before the year ends? '
                f'<a href="{BASE}{TOPICS["amex"]["slug"]}/">What is left of 2026 on a card opened in December, and when waiting until January loses nothing</a>.</p></div></section>')
    return (f'<p>Opening the Platinum Card this month? <a href="{BASE}{AMEX_LINK_PAGE}/#december">What is left of its 2026 credits, by the day you are approved, and when waiting until January loses nothing</a>.</p>')


def amex_cards():
    """{{amexcards}}: the cards behind an Amex referral link, the public offer (research/amex-cards.csv) beside what the link's own list showed (research/amex-link-offers.csv:
    one row per day on which a person read it). A public offer read later goes over the old one in amex-cards.csv, with its day, the site's name and the address. The newest row with four amounts or more is the list; rows after it are single cards read again. A new row with that day and
    thirteen numbers is all there is to type: the sentences around the table follow it. The two sides are compared only when both carry the same day."""
    rows = amex_link_rows()
    amounts = lambda r: {k: v for k, v in r.items() if k != "read" and v}
    full = [r for r in rows if len(amounts(r)) >= 4][-1]
    seen, whole, on = amounts(full), full["read"] > "2026-12-05", amex_long(full["read"])   # on December 5 only four of the 13 offers on the list were written down
    cards = list(csv.DictReader((ROOT / "research" / "amex-cards.csv").open()))
    own = {r["card"]: r for r in amex_public_rows()}
    out = ["| Card | Annual fee | Public offer | Through a referral link |\n|---|---|---|---|"]
    days, better, worse, same = set(), [], [], []
    num = lambda x: int(re.search(r"\$?([\d,]+)", x).group(1).replace(",", ""))
    for r in cards:
        k = r["card"].split()[0].lower()
        r["offer"], r["read"] = (amex_tokens(r["offer"]), own[k]["date"]) if r["read_at"] == "American Express" else (r["offer"], r["read"])
        days.add(r["read"])
        got = seen.get(r["card"])
        if got:
            (better if num(got) > num(r["offer"]) else worse if num(got) < num(r["offer"]) else same).append(r["card"])
        out.append(f'| {r["card"]} | {r["fee"]} | {r["offer"]} ({amex_long(r["read"])}) | ' + (f"As high as {got} ({on})" if got else "Not on the list" if whole else "Not written down") + " |")
    at = {}
    for r in cards:
        at.setdefault("on Amex's own pages" if r["read_at"] == "American Express" and not own[r["card"].split()[0].lower()]["source"] else
                      f'at {own[r["card"].split()[0].lower()]["source"] if r["read_at"] == "American Express" else r["read_at"]}', []).append(r["card"])
    *few, (most, rest) = sorted(at.items(), key=lambda x: len(x[1]))
    whose = (f"All {len(cards)} public offers were read {most}." if not few else
             "The public offers were read " + ", ".join(f"{place} ({', '.join(names)})" for place, names in few) + f" and {most} (the other {len(rest)}).")
    intro = (f'Read on {on}: the referral page this site links to has a "View Cards with Referral Offers" link, and the list it opened showed {len(seen)} of the cards below. The table sets each offer beside the public '
             "one of the same card, each with the day it was read:" if whole else
             'Read on December 5, 2026: the referral page this site links to carried a "View Cards with Referral Offers" link, and the list it opened showed 13 personal cards. This site wrote down four of those '
             "offers. On December 6 and 8 the list showed only these four cards. The table sets them beside the public offers of 13 personal cards, each with the day it was read:")
    again = {k: (v, r["read"]) for r in rows if r["read"] > full["read"] for k, v in amounts(r).items()}
    kept, moved = [f"{k} on {amex_long(d)}" for k, (v, d) in again.items() if v == seen.get(k)], [f"{k}, as high as {v}, on {amex_long(d)}" for k, (v, d) in again.items() if v != seen.get(k)]
    note = (f"Read again on the referral side with the same amount: {'; '.join(kept)}. " if kept else "") + (f"Read again on the referral side with another amount: {'; '.join(moved)}. " if moved else "")
    said = lambda names: ", ".join(names)
    if days == {full["read"]}:
        end = (f"Both sides were read on {on}. By the amount alone, " + (f"higher through the link: {said(better)}. " if better else "no card was higher through the link. ") + (f"Higher on the public page: {said(worse)}. " if worse else "")
               + (f"The same: {said(same)}. " if same else ""))
    else:
        end = "The two sides were read on different days, so the table does not show which one is higher today. "
    return (f"{intro}\n\n" + "\n".join(out) + f"\n\n{note}{whose}\n\n"
            f"{end}Look at both on one day: the list behind the link, and Amex's public page for the card you want. Each \"as high as\" is the top of a range, and Amex shows an applicant their own offer before they accept.")


def calc_read():
    """One sentence: when the calculator's amounts were read, card by card where the days differ."""
    days = {}
    for v in CALC.values():
        days.setdefault(v["read"], []).append(v["card"])
    nice = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    if len(days) == 1:
        return f"The fees and credit amounts were read on the banks' own card pages on {nice(min(days))}; issuers change them."
    return "The fees and credit amounts were read on the banks' own card pages: " + "; ".join(f"{' and '.join(c)} on {nice(d)}" for d, c in sorted(days.items())) + ". Issuers change them."

LOGO = ('<svg class="mark" viewBox="0 0 32 32" width="28" height="28" aria-hidden="true">'
        '<rect width="32" height="32" rx="9" fill="var(--ink)"/>'
        '<path d="M8 17.2l5 5L24.5 10" fill="none" stroke="var(--gold)" stroke-width="3.4" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>')
FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="9" '
           'fill="#12233f"/><path d="M8 17.2l5 5L24.5 10" fill="none" stroke="#f4b740" stroke-width="3.4" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def esc(s):
    return html.escape(s, quote=True)


BONUS_IS_THE_PAGE = {"rakuten-referral-link-december-2026", "rakuten-sign-up-bonus-december-2026", "rakuten-sign-up-bonus-today", "rakuten-sign-up-bonus-january-2027", "rakuten-sign-up-bonus-history",
                     "is-the-rakuten-50-bonus-real", "when-does-the-rakuten-50-bonus-offer-end", "rakuten-refer-a-friend-what-both-people-get", "rakuten-50-bonus-how-it-works",
                     "rakuten-welcome-bonus-vs-referral-bonus", "rakuten-50-extension-bonus-3-purchases", "join-rakuten-today-earn-cash-back-same-day"}


def parse(path):
    src = next_terms.file_for(path)   # owner 2026-12-21: the January edition of a join page takes over with the first January reading
    text = next_terms.ours(src.read_text() if src != path else next_terms.reword(path.stem, path.read_text()))
    text = CATEGORY_LINK.sub(lambda m: m.group(1) if m.group(2) in CATEGORY_AWAY else m.group(0), text)
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise SystemExit(f"no frontmatter: {path}")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    # "cta: none" (owner 2026-12-22): on purpose no link on the page that pays us, neither a button nor the tip nor the box at the end. For a page we ask other people's sites to name:
    # an editor can link to it, and the letter can say that nothing on it earns. check.py lets no /go/ link onto such a page. Undo on a page: cta: rakuten.
    meta["no_cta"] = meta.get("cta", "").strip().lower() == "none"
    meta["cta"] = [] if meta["no_cta"] else [c.strip() for c in meta.get("cta", "").split(",") if c.strip()]
    for _k in ("title", "description"):
        if _k in meta:
            meta[_k] = live_tokens(meta[_k], path.name)
    body = live_tokens(re.sub(r"^# .*\n+", "", m.group(2).strip()), path.name)
    # owner 2026-12-21: the bonus history is as fresh as the morning's reading of Rakuten's page. Not a page that says "checked_by: hand":
    # there one row fills itself and the rest was read by a person on the day named (Microsoft Cashback vs Rakuten).
    if ("{{rkbonus:" in m.group(2) or "{{es:" in m.group(2)) and meta.get("checked_by") != "hand":
        # owner 2027-01-01: only where Rakuten's bonus IS the page. One bonus number on a page about something else lifted its whole "Facts checked" day, and with it the month in the title of
        # the TopCashback page, which nobody had read since December 21. Those pages name both days now, as the store pages do. Undo: BONUS_IS_THE_PAGE = None lifts all again.
        if BONUS_IS_THE_PAGE is None or path.stem in BONUS_IS_THE_PAGE or "{{es:" in m.group(2):
            meta["checked"] = max(str(meta.get("checked") or ""), _RKBONUS["iso"])
        elif _RKBONUS["iso"] > str(meta.get("checked") or ""):
            meta["bonus_read"] = _RKBONUS["iso"]
            meta["with_rates"] = bool(re.search(r"\{\{(?:rate|rkrate|bfrate|earnrows|item|itemsday|trip|bf):", m.group(2)))
    if "{{cos_counts}}" in body:   # owner 2026-12-08 (D2): today's Rakuten vs Capital One Shopping store count
        body = body.replace("{{cos_counts}}", extras_cos.lead_counts())
    meta["title"] = next_terms.title_for(path.stem, meta.get("title", ""), meta.get("checked"))
    meta["body"] = body
    meta["topic"] = meta.get("topic") or (meta["cta"][0] if meta["cta"] else "amex")
    if meta["topic"] not in TOPICS:
        raise SystemExit(f"unknown topic {meta['topic']} in {path}")
    for c in meta["cta"]:
        if c not in LINKS:
            raise SystemExit(f"unknown cta {c} in {path}")
    meta["minutes"] = max(2, round(len(body.split()) / 220))
    return meta


def faq_pairs(body):
    m = re.search(r"^## (?:Quick answers|Preguntas rápidas)\s*\n(.*?)(?=^## |\Z)", body, re.S | re.M)
    if not m:
        return []
    block = m.group(1).strip()
    pairs = [(q.strip(), " ".join(a.split())) for q, a in
             re.findall(r"\*\*(.+?\?)\*\*\s*\n?(.+?)(?=\n\s*\n\*\*|\n\*\*|\Z)", block, re.S)]
    if not pairs:
        pairs = [(q.strip(), " ".join(a.split())) for q, a in
                 re.findall(r"^### (.+?\?)\s*\n(.+?)(?=^### |\Z)", block, re.S | re.M)]
    return pairs


def plain(md_text):
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md_text)
    return re.sub(r"[*_`]", "", t)


# ---- Referral links inside the rate tables, row badges, and the public-page link beside a card button (2026-12-01) ----
# A rate in a table links to our own redirect page (/go/<key>/) with data-pos="table", so a press in a table is counted
# apart from the buttons ("top", "member", "bottom"). TABLE_NOTE goes directly above every table that carries such links.
TABLE_NOTE = ('<p class="fine tablenote">The linked rates in this table are this site\'s own refer-a-friend links. '
              'The person who runs this site gets a bonus if you join through one and qualify. A headline rate can carry conditions, '
              'such as new customers only or certain plans or items; Rakuten\'s store page states them, so read it before you buy.</p>')
PUBLIC_OWNER = {"chase": "Chase", "amex": "Amex"}


def go_rate(key, rate):
    """A table cell's rate as a link to our redirect page for that site. Plain text when the site showed no rate."""
    if key not in LINKS or not rate or rate == "None":
        return esc(rate or "")
    return (f'<a class="tgo" rel="sponsored nofollow" data-go="{key}" data-pos="table" href="{BASE}go/{key}/" '
            f'title="{esc(LINKS[key]["name"])}: this site\'s referral link">{esc(rate)}</a>')


def rate_badges(key, day=None):
    """Small text badges for a store's newest Rakuten reading, from our own daily readings only; '' when unsure.
    "Highest tracked": at least 5 daily readings, all percentages, not all the same, and the newest equals the highest.
    "Up today": the newest reading is a higher percentage than the reading before it.
    day: the day the row shows; no badge unless the newest reading is from that day. No badge on a reading over 2 days old."""
    h = STORE_HISTORY.get(key or "", [])
    if len(h) < 2 or (day and h[-1][0] != day) or (date.today() - date.fromisoformat(h[-1][0])).days > 2:
        return ""
    nums = [_pct(r) for _, r in h]
    out = []
    if len(h) >= 5 and all(n is not None for n in nums) and nums[-1] == max(nums) and max(nums) > min(nums):
        out.append("Highest tracked")
    if nums[-1] is not None and nums[-2] is not None and nums[-1] > nums[-2]:
        out.append("Up today")
    return "".join(f' <span class="tbadge">{b}</span>' for b in out)


def public_url(k):
    """The issuer's own public page for a card key: "public_url" in links.json, or for Chase the Sapphire Preferred
    page offers.py reads the public offer from. '' when there is none."""
    if k not in PUBLIC_OWNER:
        return ""
    u = LINKS.get(k, {}).get("public_url", "")
    if not u and k == "chase":
        try:
            import offers as _offers
            u = _offers.PUBLIC.get("Chase Sapphire Preferred", "")
        except Exception:
            u = ""
    return u


def public_link(k):
    """The quiet text link that sits next to our referral button for a card: a plain link, not a referral link."""
    u = public_url(k)
    return (f' <a class="pubcompare" rel="nofollow noopener" target="_blank" href="{esc(u)}">'
            f'Compare on {PUBLIC_OWNER[k]}\'s public page</a>') if u else ""


def pair_note(k):
    """The one line under a card's pair of links. Chase: what the newest day in research/card-offers.csv shows for the
    referral page against the public page, with that day; nothing when no card was read on both pages that day.
    Amex: that each applicant is shown their own offer (the words our links.json entry already states)."""
    if not public_url(k):
        return ""
    text = ""
    if k == "amex":
        text = "On either page Amex sets each applicant's own welcome offer, so no figure here is a promise."
    elif k == "chase":
        try:
            import csv
            rows = [r for r in csv.DictReader((ROOT / "research" / "card-offers.csv").open()) if r["points"]]
            day = max(r["date"] for r in rows)
            now = {(r["card"], r["source"]): r["points"] for r in rows if r["date"] == day}
            same, diff = [], []
            for card in ("Chase Sapphire Preferred", "Chase Sapphire Reserve"):
                a, b = now.get((card, "referral")), now.get((card, "public"))
                short = card.replace("Chase ", "")
                if a and b and a == b:
                    same.append(f"{short} ({a})")
                elif a and b:
                    diff.append(f"{short} ({a} on the referral page, {b} on the public page)")
            parts = []
            if same:
                parts.append("showed the same bonus points for " + " and ".join(same))
            if diff:
                parts.append("showed different bonus points for " + " and ".join(diff))
            if parts:
                text = (f'In our reading on {date.fromisoformat(day).strftime("%B %-d, %Y")}, this referral page and Chase\'s public pages '
                        + ", and ".join(parts) + ". Offers change, so read both.")
        except Exception:
            text = ""
    return f'<p class="fine pairnote">{esc(text)}</p>' if text else ""


def cta_html(keys, slug=""):
    if not keys:
        return ""
    boxes = []
    for k in keys:
        link = {**LINKS[k], "name": AMEX_BOX[slug], "offer": amex_words(slug)} if AMEX_FIRST and k == "amex" and slug in AMEX_BOX else LINKS[k]
        boxes.append(
            f'<div class="cta"><p class="eyebrow">Referral link</p><h3>{esc(link["name"])}</h3>'
            f'<p>{esc(link["offer"])}</p>'
            f'<p><a class="btn" rel="sponsored nofollow" data-go="{k}" href="{BASE}go/{k}/">{esc(link["button"])}</a>{public_link(k)}</p>'
            f'{pair_note(k)}'
            f'<p class="fine">{esc(link["we_get"])} It costs you nothing extra. '
            f'<a href="{BASE}disclosure/">How we earn</a>.</p></div>'
        )
    return '<section class="ctas" aria-label="Referral links">' + "".join(boxes) + "</section>"


def newest_reading(slug):
    """(store, rate, day) for a store page's newest reading, "None" included (STORE_RATES holds percentage rates only).
    None when the page is not one store's page or the reading is over 2 days old."""
    h = STORE_HISTORY.get(slug)
    try:
        import rates as _rates
        names = [s[0] for s in _rates.STORES if s[2] == slug]
        if not h or len(names) != 1 or (date.today() - date.fromisoformat(h[-1][0])).days > 2:
            return None
        return (names[0], h[-1][1], h[-1][0])
    except Exception:
        return None


def last_seen(k, name, day):
    """What cash back site k showed at this store when it was last read: (day, words) for the boxes at a store where Rakuten pays nothing, or None when we never
    read it there. BeFrugal: that morning's reading. Capital One Shopping: COS_LATEST (read until December 14, since then by hand only)."""
    d, r = (day, bf_shown(name, day)) if k == "befrugal" else COS_LATEST.get(name, ("", "")) if k == "capitaloneshopping" else ("", "")
    if not r:
        # Owner 2027-01-01: on New Year's Day both sites stopped paying at Nike, and the box said we had never read BeFrugal's rate there. We read it every morning; that day its page gave none.
        if k == "befrugal" and BF_SHOWN.get(day) and any(name in BF_SHOWN[x] for x in BF_SHOWN if x < day):
            return day, "None", f"on {date.fromisoformat(day).strftime('%B %-d')} we found no rate for this store on BeFrugal's page"
        return None
    on = f"on {date.fromisoformat(d).strftime('%B %-d')}" + ("" if d == day else ", the last day we read it,")
    who = bf_who(name, d, False) if k == "befrugal" else ""
    return d, r, f"{on} {LINKS[k]['name']}'s page for this store showed {_shown(r)}" + (f", {who}" if who else "")


def mini_cta(keys, store=None):
    """store is optional: (store name, newest headline rate, day read as YYYY-MM-DD) on a Rakuten store page."""
    if not keys:
        return ""
    others = [k for k in ("befrugal", "capitaloneshopping") if k in LINKS]   # TopCashback left out: its own join pages give a bonus our link does not
    bft = bf_top(keys, store)
    if bft and bft[0] == "nopay":
        rest = [k for k in others if k != "befrugal"]
        btns = " ".join(
            f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="top" href="{BASE}go/{k}/">{esc(LINKS[k]["button"])}</a>'
            for k in ["befrugal"] + rest)
        btns += (f' <a class="btn small minor" rel="sponsored nofollow" data-go="rakuten" data-pos="top" href="{BASE}go/rakuten/">'
                 f'{esc(LINKS["rakuten"]["button"])}</a>')
        seen = [last_seen(k, store[0], store[2]) for k in rest]
        unread = "".join(f" {s[2][0].upper()}{s[2][1:]}." if s else f" We have not read {LINKS[k]['name']}'s rate for this store." for k, s in zip(rest, seen))
        return (f'<p class="minicta nopay"><span>{esc(bft[1])}{esc(unread)} Referral links: we earn if you sign up.</span> {btns}</p>')
    if store and store[1] == "None" and list(keys) == ["rakuten"] and others:
        # Rakuten showed no cash back at this store, so the top line does not lead with joining Rakuten.
        day = date.fromisoformat(store[2]).strftime("%B %-d, %Y")
        # Owner 2026-12-22 (the same helper): the box said "we have not read their rates for this store" under an answer that gave BeFrugal's. It says now what each
        # of them showed when it was last read, and a site that showed nothing here stands behind the other one.
        seen = {k: last_seen(k, store[0], store[2]) for k in others}
        nothing = [k for k in others if seen[k] and seen[k][1] == "None"]
        others = [k for k in others if k not in nothing] + nothing
        names = [LINKS[k]["name"] for k in others]
        read = ", and ".join(s[2] for s in sorted((s for s in seen.values() if s), key=lambda s: s[0], reverse=True))
        unread = " and ".join(f"{LINKS[k]['name']}'s" for k in others if not seen[k])
        read = "; ".join(x for x in (read, f"we have not read {unread} rate for this store" if unread else "") if x) + "."
        if len(nothing) == len(others):
            read += " All three show cash back at other stores."
        btns = " ".join(
            f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="top" href="{BASE}go/{k}/">{esc(LINKS[k]["button"])}</a>'
            for k in others)
        btns += (f' <a class="btn small minor" rel="sponsored nofollow" data-go="rakuten" data-pos="top" href="{BASE}go/rakuten/">'
                 f'{esc(LINKS["rakuten"]["button"])}</a>')
        return (f'<p class="minicta nopay"><span>Rakuten\'s page for {esc(store[0])} showed no cash back on {day}, so a purchase there earns '
                f'nothing through Rakuten and does not count toward its sign-up bonus. '
                f'{esc(", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0])} '
                f'{"are separate cash back sites" if len(names) > 1 else "is a separate cash back site"} you can join and check before you buy. '
                f'{esc(read[0].upper() + read[1:])} Referral links: we earn if you sign up.</span> {btns}</p>')
    links = " ".join(
        f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="top" href="{BASE}go/{k}/">{esc(LINKS[k]["button"])}</a>'
        + public_link(k) for k in keys)
    # An optional "top" line in links.json states the dated offer next to the first button.
    tops = " ".join(
        esc(LINKS[k]["top"]) + (f' <a href="{BASE}{LINKS[k]["top_link"]["href"]}">{esc(LINKS[k]["top_link"]["text"])}</a>.'
                                if LINKS[k].get("top_link") else "")
        for k in keys if LINKS[k].get("top"))
    lead = tops or "Read the page first."
    first = ""
    if bft:
        # BeFrugal's headline rate for this store was the higher one this morning: its sentence and button come first, in a
        # box of their own, so the "New to Rakuten?" line below sits beside the Rakuten button and no other.
        first = (f'<p class="minicta nopay"><span>Referral link: we earn if you sign up. {esc(bft[1])}</span> '
                 f'<a class="btn small" rel="sponsored nofollow" data-go="befrugal" data-pos="top" href="{BASE}go/befrugal/">'
                 f'{esc(LINKS["befrugal"]["button"])}</a></p>')
    elif lead_flipped(keys, store):
        first = (f'<p class="minicta nopay"><span>Referral link: we earn if you sign up. {esc(lead_flipped(keys, store))}</span> '
                 f'<a class="btn small" rel="sponsored nofollow" data-go="rakuten" data-pos="top" href="{BASE}go/rakuten/">'
                 f'{esc(LINKS["rakuten"]["button"])}</a></p>')
    member = ""
    if list(keys) == ["rakuten"] and "topcashback" in LINKS and "befrugal" in LINKS and "capitaloneshopping" in LINKS:
        # Most people who land on a rate page already have Rakuten, and its bonus is for new members only.
        member = (f'<p class="fine member">Already a Rakuten member? Its bonus is for new members only. BeFrugal and Capital One Shopping are separate '
                  f'cash back sites you can still join and compare before you buy: '
                  f'<a rel="sponsored nofollow" data-go="befrugal" data-pos="member" href="{BASE}go/befrugal/">{esc(LINKS["befrugal"]["button"])}</a> or <a rel="sponsored nofollow" data-go="capitaloneshopping" data-pos="member" href="{BASE}go/capitaloneshopping/">{esc(LINKS["capitaloneshopping"]["button"])}</a>. Those are our referral links too; we earn if you join and earn cash back. Have an American Express card that earns Membership Rewards? Rakuten can pay you in points in place of cash: <a href="{BASE}rakuten-amex-points-worth-more-than-cash/">are the points worth more than the cash</a>.</p>')
    return (f'{first}<p class="minicta"><span>Referral link{"s" if len(keys) > 1 else ""}: we earn if you sign up. '
            f'{lead}</span> {links}</p>{"".join(pair_note(k) for k in keys)}{member}')


# /offers/ related reading: the words that name each product in a slug or title, and pages that always come first
# (a title is given only for a page built from readings, which has no entry in content/).
OFFER_WORDS = {"amex": ["amexplatinum"], "chase": ["chasesapphire", "sapphirepreferred", "sapphirereserve"]}
OFFER_FIRST = {"amex": [("amex-platinum-welcome-offer-today", None), ("amex-platinum-referral-vs-public-offer", None), ("highest-amex-platinum-welcome-offer-how-to-check", None),
                        ("amex-platinum-credits-real-value", None)],
               "chase": [("chase-sapphire-bonus-today", "Chase Sapphire bonus today: public offer against referral offer"),
                         ("chase-sapphire-referral-vs-public-offer", None), ("chase-sapphire-bonus-eligibility-2026", None)],
               "rakuten": [("rakuten-50-bonus-how-it-works", None), ("how-does-rakuten-work-step-by-step", None),
                           ("rakuten-cash-back-rates-today-by-store", None), ("rakuten-amex-points-worth-more-than-cash", None)],
               "topcashback": [("how-does-topcashback-work-step-by-step", None), ("rakuten-vs-topcashback", None)]}


def join_line():
    """A join line for the middle of a long rate page, where a reader stops after the first table (night desk, 2026-12-04:
    rate history had 23 landings and 0 presses in 10 days; its only button sat above 60 KB of tables). It answers the two
    questions a person has right before joining: what a new member gets (the dated offer line in links.json) and what
    joining asks for (the first sentence of the sign-up page, with the day it was read). Presses are counted as position
    "mid". Returns "" if either source no longer says it."""
    offer = LINKS.get("rakuten", {}).get("offer", "")
    if not offer:
        return ""
    how = ""
    try:
        src = (ROOT / "content" / "how-to-sign-up-for-rakuten.md").read_text()
        day = re.search(r"^checked: (\d{4}-\d{2}-\d{2})$", src, re.M)
        if day and "an email address and a password" in src and "No payment card or bank account is needed to join" in src:
            how = (f' Joining asks for an email address and a password and no payment card, as Rakuten\'s join article read on '
                   f'{date.fromisoformat(day.group(1)).strftime("%B %-d, %Y")}: <a href="{BASE}how-to-sign-up-for-rakuten/">how to sign up</a>.')
    except Exception:
        pass
    return (f'<p class="minicta"><span><strong>Not a Rakuten member yet?</strong> {esc(offer)}{how} This is a referral link: we earn '
            f'if you sign up. The terms as read this month: <a href="{BASE}{REFERRAL_PAGE}">Rakuten referral link, {next_terms.month_of(REFERRAL_PAGE)}</a>.</span> '
            f'<a class="btn small" rel="sponsored nofollow" data-go="rakuten" data-pos="mid" href="{BASE}go/rakuten/">'
            f'{esc(LINKS["rakuten"]["button"])}</a></p>')


# 2026-12-11 (the owner: "yes i approve and execute"): back to the Dec 6 build on the pages people land on. Referral-link page
# arrivals went 13 (Dec 1-7) -> 0 (Dec 8-10) and presses 42 -> 4. Turned off the Dec 8 pending-to-paid checklist and the Dec 8
# widening of the quick join line to Amex/Chase. Undo: QUALIFY_ON = True; QUICK_WIDE_ON = True.
QUALIFY_ON = False
QUICK_WIDE_ON = False
QUICK_KEYS = ("capitaloneshopping", "rakuten", "amex", "chase", "chasechecking")

# Owner 2026-12-08 (huddle, D4): how the bonus turns from pending into paid, from links.json's offer lines and the page's own text.
QUALIFY_PAGES = {"capital-one-shopping-sign-up-bonus", "rakuten-50-bonus-how-it-works",
                 "rakuten-sign-up-bonus-december-2026", "rakuten-referral-link-vs-signing-up-directly"}
_ASKS, _DAYS = next_terms.asks()   # $50 and 90 days, until a January reading says otherwise
QUALIFY = {"rakuten": ["Join through the link.", f"Spend {_ASKS} on qualifying purchases within {_DAYS} of joining.",
                       f"Returned, canceled or exchanged orders and most gift cards do not count toward the {_ASKS}."],
           "capitaloneshopping": ["Join through the link (no Capital One card needed).", "Install the browser extension within 7 days.",
                                  "Spend at least $10 within 30 days (21 on an iPhone, to be safe), verify your email and keep using the extension for 90 days."]}


def qualify_html(pg):
    if not QUALIFY_ON:
        return ""
    k = next((k for k in pg.get("cta") or [] if k in QUALIFY), None)
    if pg["slug"] not in QUALIFY_PAGES or not k:
        return ""
    return ('<div class="qualify"><p class="eyebrow">How the bonus turns from pending to paid</p><ol>'
            + "".join(f"<li>{esc(s)}</li>" for s in QUALIFY[k]) + "</ol></div>")


def calc_link(pg):
    if pg["slug"] == extras_nofee.SLUG:   # nor have six cards without one
        return ""
    if not ({"amex", "chase"} & set(pg["cta"])) or AMEX_FIRST and pg["slug"] == AMEX_NO_FEE:   # a card without a fee has none to work out
        return ""
    anchor = "#amex" if pg["cta"][0] == "amex" else "#preferred"
    return (f'<p class="calclink">Not sure the fee pays off? <a href="{BASE}fee-calculator/{anchor}">Run your own numbers in the '
            f'annual fee calculator</a>.</p>')


REFERRAL_PAGE = "rakuten-referral-link-december-2026/"


COS_BONUS_PAGE = "capital-one-shopping-sign-up-bonus/"
BONUSES_PAGE = "cash-back-sign-up-bonuses-compared/"


def _bonus(key, pattern):
    """A dollar amount read from that program's offer line in links.json, or "" when the line no longer says it."""
    m = re.search(pattern, LINKS.get(key, {}).get("offer", ""))
    return m.group(1) if m else ""


# Owner 2026-12-23: on two pages "New here?" met somebody who is not new or asked about another site's bonus (five people came from ChatGPT to the TopCashback page in two
# weeks and pressed neither button). {their}: the amount in the page's own first paragraph; the words stand only while both of ours are larger. Undo: QUICK_LEAD = {}.
QUICK_LEAD = {"does-topcashback-have-a-sign-up-bonus": "More than TopCashback's ${their}:",
              "rakuten-referral-link-if-you-already-have-an-account": "Already have Rakuten? This one is still open to you."}


def quick_join():
    """A short offer line with its button straight under the short answer, on pages whose first referral button sits far
    down. Measured 2026-12-05 on a 390x844 phone: the two pages ChatGPT names most (Best Buy, sign-up bonuses compared) had
    their first button 2.45 and 3.0 screens down and turned 4 ChatGPT landings into 0 presses on 12-04, against 1.3 to 1.46
    screens on the pages that convert. Additive only: nothing already on the page moves, and the full dated offer text stays
    in the box below. Amounts come from links.json; a program whose amount cannot be read is left out."""
    # Owner 2026-12-21: 4 of the first 16 friends had made the $10 purchase the $80 asks for; this line had left it out.
    # Owner 2026-12-22 (a helper read every button as a stranger): it still left out the browser extension, without which nobody gets the $80, and on 13 store pages
    # it sent people to "the box below" for terms that stood nowhere on the page. The words up to "for a new user" stay as they are: the phone bar reads its own text
    # from them (extras_search.js). two_answers.py stops a publish when the step is missing.
    _cos_ask, _cos_ext, _cos_win = (_bonus("capitaloneshopping", p) for p in (r"spends at least \$(\d+)", r"installs the browser extension within (\d+) days",
                                                                             r"spends at least \$\d+ within (\d+) days"))
    _cos_steps = (f"add its browser extension {COS_WHERE} within {_cos_ext} days and spend the ${_cos_ask} within {_cos_win} days, on an iPhone within 21 to be safe" if _cos_ask and _cos_ext and _cos_win
                  else "its browser extension has to be added as well")
    said = {"capitaloneshopping": (_bonus("capitaloneshopping", r"\$(\d+) in rewards"), "Capital One Shopping: ${a} in rewards" + (f" after ${_cos_ask} of purchases" if _cos_ask else "")
                                   + f" for a new user who joins through a link ({_cos_steps}{{more}})"),
            "rakuten": (_bonus("rakuten", r"\$(\d+) bonus after you join"), "Rakuten: ${a} after " + _ASKS + " of qualifying purchases for a new member who joins through a link" + _rk_end()),
            # Owner 2026-12-08 (the owner 11:31 AM): the card and bank links had no quick line; Amex pays this site most per press.
            "amex": (_bonus("amex", r'"as high as ([\d,]+)"'), "Amex: its referral page shows a welcome offer as high as {a} Membership Rewards points, and yours before you apply (it may be lower)"),
            "chase": (_bonus("chase", r"showed ([\d,]+) bonus points on Sapphire Preferred"), "Chase Sapphire Preferred: {a} bonus points after $5,000 of purchases in the first 3 months on its referral page"),
            "chasechecking": (_bonus("chasechecking", r"bonuses of \$(\d+) on Chase Secure Banking"), "Chase checking: new-customer bonuses from ${a}, each after its own qualifying steps")}
    n = 0
    for f in OUT.glob("*/index.html"):
        page = f.read_text()
        if 'class="minicta quickjoin"' in page or '<meta name="robots" content="noindex"' in page:
            continue
        ans = re.search(r'<div class="answer">.*?</div>', page, re.S)
        if not ans:
            continue
        rest = page[ans.end():]
        first = re.search(r'data-go="([a-z]+)" data-pos="top"', rest)
        if not first:
            continue
        gap = len(re.sub(r"<[^>]+>", "", re.sub(r"<script.*?</script>", "", rest[:first.start()], flags=re.S)))
        if gap < 700 and f.parent.name not in extras_firstscreen.NEEDS_BOX:   # the button is already within about a screen and a half of the answer
            continue
        top = re.findall(r'data-go="([a-z]+)" data-pos="top"', rest)
        # Owner 2026-12-21, night: in the order of the page's own box. A fixed order (Capital One Shopping first) stood here, so on 7 of the 21 pages
        # with both, "Rakuten vs Capital One Shopping" among them, the short line and the phone bar led with the offer the page itself puts second.
        keys = [k for k in dict.fromkeys(top) if k in (QUICK_KEYS if QUICK_WIDE_ON else ("capitaloneshopping", "rakuten")) and said[k][0]][:2]
        if not keys:
            continue
        # A program's dated terms stand further down only where the page's own box has them; only then does the line point there.
        boxed = [k for k in keys if any(esc(LINKS[k].get(w) or "-")[:90] in rest for w in ("offer", "top") if LINKS[k].get(w))]
        more = "" if "capitaloneshopping" in boxed else f': <a href="{BASE}{COS_BONUS_PAGE}">all its terms</a>'
        line = "; ".join(said[k][1].replace("{a}", said[k][0]).replace("{more}", more) for k in keys)
        below = ("; the dated terms are in the box below" if len(boxed) == len(keys) else
                 f"; {LINKS[boxed[0]]['name']}'s dated terms are in the box below" if boxed else "")
        btns = " ".join(f'<a class="btn small" rel="sponsored nofollow" data-go="{k}" data-pos="quick" href="{BASE}go/{k}/">'
                        f'{esc(LINKS[k]["button"])}</a>' for k in keys)
        lead = QUICK_LEAD.get(f.parent.name, "New here?")
        if "{their}" in lead:
            their = re.search(r"\$(\d+) sign-up bonus", re.sub(r"<[^>]+>", "", ans.group(0)))
            lead = lead.replace("{their}", their.group(1)) if their and all(int(said[k][0].replace(",", "")) > int(their.group(1)) for k in keys) else "New here?"
        tail = f", as last checked{below}"
        s_ = next_terms.state()
        if keys == ["rakuten"] and s_:   # owner 2026-12-28: from January on, one thought to a sentence, with the day (a reader stopped in the middle of the old one)
            line, tail = ((f"Rakuten: {s_['now']} for a new member who joins through a link by {s_['last']} and makes {s_['spend']} of qualifying purchases", f" (read {s_['day']}){below}") if s_["open"] else
                          (f"On {s_['day']} Rakuten still showed {s_['now']} for a new member who joins through a link and makes {s_['spend']} of qualifying purchases. The last day its terms name, "
                           f"{s_['last'].split(',')[0]}, has passed and no new one is posted: check that the page this link opens says {s_['now']}", ""))
        block = (f'<p class="minicta quickjoin"><span><strong>{lead}</strong> {line}{tail}. '
                 f'Referral link{"s" if len(keys) > 1 else ""}: we earn if you sign up.</span> {btns}</p>')
        f.write_text(page[:ans.end()] + block + page[ans.end():])
        n += 1
    return n


# The owner 2026-12-22, 5:17 AM: "add a clear qualifying-purchase tip directly under Rakuten buttons so the 46% unspent sign-ups actually settle": 15 of the 33 people on
# the list had joined and never bought. Every clause stands in Rakuten's own pages, read that morning: the referral program terms (section 2), the offer's terms on
# rakuten.com/referral and its help page on missing cash back. No amount is typed here: they follow the newest reading, and without one there is no tip.
# A page whose test is still being read gets it by itself the day after its read day (move the day here when a test is extended). Undo: TIP_ON = False.
TIP_ON = True
TIP_PAGE = "rakuten-bonus-qualifying-purchase-what-counts"   # the long answer: it is the tip, so it carries none
# Owner 2026-12-22, 12:30 PM: most of our visitors come from ChatGPT, and 14 of 15 people who joined and never bought show no order at all. A member who lets
# ChatGPT open the store has no click at Rakuten, so that order brings neither cash back nor the bonus. The tip says so and names the page with the steps.
# Without that page the clause goes by itself.
TIP_CHAT = "rakuten-cash-back-when-you-buy-through-chatgpt"
TIP_FROM = {"rakuten-best-buy-cash-back-how-it-works": "2026-12-23", "rakuten-when-do-you-get-paid": "2026-12-26", "rakuten-cvs-cash-back-how-it-works": "2026-12-27",
            "rakuten-triple-cash-back-december-2026": "2026-12-27", "rakuten-sign-up-bonus-today": "2026-12-27", "rakuten-in-store-cash-back-how-it-works": "2026-12-28",
            "rakuten-rate-history": "2026-12-28", "rakuten-gift-cards-cash-back": "2026-12-28", "average-rakuten-cash-back-rate-today": "2026-12-29",
            "when-do-rakuten-cash-back-rates-change": "2026-12-29"}
_TIP_TOP = re.compile(r'<p class="minicta(?: quickjoin| nopay)?">(?:(?!</p>).)*?<a class="btn small" [^>]*data-go="rakuten"(?:(?!</p>).)*</p>(?:<p class="fine pairnote">(?:(?!</p>).)*</p>)*', re.S)
_TIP_BOX = re.compile(r'<p><a class="btn" [^>]*data-go="rakuten"(?:(?!</p>).)*</p>', re.S)
# "(join today: to be safe, by March 21, 2027)" is worked out on the reader's own day, so no page changes because a day has passed. One day less than the
# terms' 90: they do not say whether the day of joining counts. A second reader checked every clause against the three sources (5:36 AM); "asks for", not "comes after": no promise.
_TIP_DAY = ("<script>[].forEach.call(document.querySelectorAll('.firstorder [data-by]'),function(s){var d=new Date();d.setDate(d.getDate()+ +(/iPhone/.test(navigator.userAgent)&&s.getAttribute('data-ios')||s.getAttribute('data-by')));"
            "s.textContent=' (join today: to be safe, by '+d.toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'})+')'})</script>")


# Owner 2026-12-22 (a helper pressed and read every button as a stranger). The Amex link opens the Platinum Card's referral page, so on a page about another Amex
# card "as high as 175,000" stood beside the button without saying whose offer that is; and on pages about the Sapphire Reserve the link to Chase's public page and
# the calculator both opened on the Preferred. Page address -> what its links should open. Undo: empty both lists.
OWN_CARD = [(r"^amex-gold", "Amex's public page", "Amex's public Gold Card page", "https://www.americanexpress.com/us/credit-cards/card/gold-card/"),
            (r"^amex-blue-cash", "Amex's public page", "Amex's public Blue Cash Everyday page", "https://www.americanexpress.com/us/credit-cards/card/blue-cash-everyday/"),
            (r"^(?!.*preferred).*sapphire-reserve", "Chase's public page", "Chase's public Sapphire Reserve page", "https://creditcards.chase.com/rewards-credit-cards/sapphire/reserve")]
OTHER_AMEX = [(' said "as high as', ' opened on the Platinum Card and said "as high as'),
              ("annual fee; yours may be lower.", "annual fee; yours may be lower, and another Amex card chosen from there has an offer of its own.")]
OWN_CARD.append((f"^{extras_nofee.SLUG}$", *next(r for r in OWN_CARD if "blue-cash" in r[0])[1:]))
# The words above the first button of this page stay as they are while it is watched; from its second button on it has the new ones. Undo: empty the set.
AMEX_TOP_KEPT = {"rakuten-sign-up-bonus-as-amex-points"}
AMEX_TOP_WAS = ('Amex shows you your own welcome offer before you apply. This referral page opens on the Platinum Card and says "as high as 175,000" Membership Rewards points for that card; '
                'yours may be lower, and another Amex card chosen from there has an offer of its own.')


# Owner 2027-01-01: on four pages about the Gold Card or the Blue Cash cards the box still told the Platinum's offer and fee, and asked whether the Platinum's fee pays off. They
# now say what the referral page of their own card says, word for word, with the way to that card. Button, link and place are as before. Undo: empty the dict.
OWN_OFFER = {"amex-gold-card-worth-the-fee": AMEX_GOLD, "amex-gold-cell-phone-protection": AMEX_GOLD, "amex-gold-vs-chase-sapphire-preferred": AMEX_GOLD,
             "amex-blue-cash-preferred-vs-everyday": AMEX_NO_FEE}


def own_card_links():
    """The offer text, the public page and the calculator beside a card's button name and open the card the page is about."""
    n = 0
    for f in OUT.glob("*/index.html"):
        slug, page = f.parent.name, f.read_text()
        new = page.replace(esc(LINKS["amex"].get("top", "")), esc(AMEX_TOP_WAS), 1) if slug in AMEX_TOP_KEPT else page
        if 'data-go="amex"' in page and "platinum" not in slug:
            for w in ("top", "offer"):
                text = LINKS["amex"].get(w, "")
                said = text
                for a, b in OTHER_AMEX:
                    said = said.replace(a, b, 1)
                if slug in OWN_OFFER:
                    said = amex_words(OWN_OFFER[slug])
                if text:
                    new = new.replace(esc(text), esc(said))
            if slug in OWN_OFFER:   # the calculator knows the Platinum and the two Sapphire cards, no other
                new = new.replace("<h3>American Express Platinum Card</h3>", f"<h3>{AMEX_BOX[OWN_OFFER[slug]]}</h3>")
                new = re.sub(r'<p class="calclink">Not sure the fee pays off\? <a href="[^"]*fee-calculator/#amex">.*?</p>',
                             lambda m: m.group(0).replace("the fee pays", "the Sapphire Preferred\'s fee pays").replace("#amex", "#preferred") if "sapphire-preferred" in slug else "", new)
            new = new.replace('Not sure the fee pays off? <a href="' + BASE + 'fee-calculator/#amex">Run your own numbers in the annual fee calculator</a>.',
                              'Not sure the Platinum\'s fee pays off? <a href="' + BASE + 'fee-calculator/#amex">Run your own numbers in the annual fee calculator</a>.')
        for where, old, name, url in OWN_CARD:
            if re.search(where, slug):
                new = re.sub(r'(<a class="pubcompare"[^>]* href=")[^"]*(">Compare on )(?:' + re.escape(old) + "|" + re.escape(esc(old)) + ")</a>",
                             lambda m: m.group(1) + esc(url) + m.group(2) + name + "</a>", new)
                if "reserve" in where:
                    new = new.replace(f'{BASE}fee-calculator/#preferred"', f'{BASE}fee-calculator/#reserve"')
        if new != page:
            f.write_text(new); n += 1
    return n


# Owner 2026-12-22, 10 AM, the conversion specialist's finding: of the 15 who had joined and never bought, Rakuten's list shows no order at all for 14. They lacked an order, not a
# rule. So the tip names three everyday ones, each with the rate of the newest reading; a store that shows none that morning is passed over. Not on a page about one store.
EVERYDAY = [("pet food", ("Petco", "PetSmart", "Chewy")), ("contact lenses", ("1-800 Contacts",)), ("makeup", ("Ulta", "Sephora")), ("vitamins", ("GNC", "iHerb")), ("clothes", ("Old Navy", "Gap"))]


def everyday_orders(n=3):
    """"10% at Petco (pet food), 4% at 1-800 Contacts (contact lenses) and 2% at Ulta (makeup)": firm percentages only, the store that pays most for each kind of goods."""
    out = []
    for what, stores in EVERYDAY:
        paid = [(_pct(r), -i, s, r) for i, s in enumerate(stores) if re.fullmatch(r"[\d.]+%", r := RATE_HIST.get(s, {}).get(RATE_DAY, "")) and _pct(r)]
        if paid:
            _, _, s, r = max(paid)
            out.append(f"{r} at {s} ({what})")
    out = out[:n]
    return ", ".join(out[:-1]) + " and " + out[-1] if len(out) > 1 else ""


def first_order_tip():
    """What the first purchase has to be, straight under the first Rakuten join button of a page and under the button in the box at its end."""
    amt, days = _bonus("rakuten", r"\$(\d+) bonus after you join"), re.match(r"(\d+) days$", _DAYS)
    if not (TIP_ON and amt and days and _has_content(TIP_PAGE)):
        return 0
    ideas = everyday_orders()
    plan = (f'<strong>No order planned yet?</strong> Take something you buy anyway: on {date.fromisoformat(RATE_DAY).strftime("%B %-d, %Y")} Rakuten showed {esc(ideas)}. ' if ideas else "")
    said = "even when ChatGPT has already opened the store for you"
    chat = f'<a href="{BASE}{TIP_CHAT}/">{said}</a>, ' if _has_content(TIP_CHAT) else ""
    # the owner 2026-12-23: at more than a hundred stores what is paid with a gift card earns nothing, and a newcomer with a Christmas gift card was not told
    # and at many a coupon code that Rakuten does not list voids it: said nowhere under the button until a second reader missed it (the same day)
    paid = f'at <a href="{BASE}does-rakuten-cash-back-work-with-apple-pay-or-paypal/">many stores</a> a gift card or a coupon code from elsewhere can cost you the cash back. '
    tip = (f'<p class="fine firstorder"><strong>Just joining Rakuten does not bring the ${amt} bonus; one order with {_ASKS} of items that earn cash back can.</strong> You have {_DAYS} from joining'
           f'<span data-by="{int(days.group(1)) - 1}"></span>. Order early: confirming an order typically takes 3 to 14 weeks. Smaller orders add up. {plan}Start at Rakuten\'s site, app or browser extension before you fill the cart, {chat}'
           f'and pay for it yourself, with your own card: {paid}Amazon.com orders, most gift cards, and orders returned, canceled or exchanged do not count. '
           f'<a href="{BASE}{TIP_PAGE}/">What counts, in full</a>.</p>')
    short = tip.replace(plan, "") if plan else tip
    today, n = date.today().isoformat(), 0
    # Owner 2026-12-23: until the evening of December 24 the order that can still be made and used is one picked up in the store, where the store's own rate list pays for
    # it. It stands in place of the everyday orders, on pages about no single store; the four join pages keep their words, and so does the page on buying through
    # ChatGPT, whose steps say to have the order shipped. Undo: LAST in extras_pickup.py.
    gift = (f'<strong>Need a gift by Christmas?</strong> Until stores close on December 24 you can <a href="{BASE}{extras_pickup.PAGE}/">order online and pick it up in the store</a>: '
            f'on {date.fromisoformat(RATE_DAY).strftime("%B %-d, %Y")} Rakuten showed {esc(extras_pickup.short())} for such orders. ' if plan and extras_pickup.dated(today) else "")
    as_before = {extras_pickup.PAGE, TIP_CHAT, "rakuten-referral-link-december-2026", "rakuten-sign-up-bonus-december-2026", "cash-back-sign-up-bonuses-compared", "capital-one-shopping-referral-link-december-2026"}
    try:
        travel = {r["store"] for r in csv.DictReader(open(ROOT / "research" / "store-categories.csv")) if r["category"] == "travel"}
    except Exception:
        travel = set()
    def on_store_page(store):
        """The tip of a page about one store: without the everyday orders where that store's own order counts, with them where it does not or may not (second reader, 2026-12-22)."""
        rate = RATE_HIST.get(store, {}).get(RATE_DAY, "")
        lead = (f"Not with an order at {store}." if store in NEVER_FOR_BONUS or rate == "None" else "A trip may not count." if store in travel else f"An order at {store} may not count." if store in LATE_FOR_BONUS else
                FEW_FOR_BONUS[store][2] if store in FEW_FOR_BONUS else "")
        return tip.replace("<strong>No order planned yet?</strong> Take", f"<strong>{esc(lead)}</strong> First take") if lead and plan else short
    page_of = {x[0]: s for s, x in STORE_INDEX.items()}
    for f in [OUT / "index.html", *OUT.glob("*/index.html")]:
        slug, page = (f.parent.name if f.parent != OUT else ""), f.read_text()
        if slug == TIP_PAGE or TIP_FROM.get(slug, "") > today or 'class="fine firstorder"' in page or 'data-go="rakuten"' not in page:
            continue
        ends = [m.end() for m in (_TIP_TOP.search(page), _TIP_BOX.search(page)) if m]
        if not ends:
            continue
        last = max(ends)
        for e in sorted(set(ends), reverse=True):
            words = on_store_page(page_of[slug]) if slug in page_of else tip.replace(plan, gift) if gift and slug not in as_before else tip
            page = page[:e] + (words.replace(chat, said + ", ") if slug == TIP_CHAT and chat else words) + (_TIP_DAY if e == last else "") + page[e:]
        f.write_text(page)
        n += 1
    return n

# Owner 2026-12-23: the line under Rakuten's button says since December 21 that joining alone brings nothing. Under Capital One Shopping's button stood no such line,
# and there too people join and never place the order its bonus asks for, or never confirm their email (its invite page, read that day, tells them to "interact with" one of
# its messages). Only on pages whose first button is Capital One Shopping's. A page whose test is still being read gets it the day after. Undo: COS_TIP_ON = False.
# Owner 2026-12-29: January 6 for the five, no longer December 30: around the turn of the year only month, amount and last day change on the join pages. And while our link is paused
# the line does not stand on a store page or the comparing page: there its button is gone and nothing else explains it.
COS_TIP_ON = True
COS_IPHONE = 21   # days; Capital One Shopping's App Store listing, read 2026-12-23: "spend $10 in 21 days to be eligible for your bonus". Its offer terms say 30 and do not say which counts
                  # for an iPhone, so there the shorter one stands, also in the date (owner 2026-12-26, found by a fresh reader)
COS_TIP_FROM = {s: "2027-01-06" for s in ("capital-one-shopping-referral-link-december-2026", "capital-one-shopping-sign-up-bonus", "cash-back-sign-up-bonuses-compared",
                                          "does-capital-one-shopping-really-work", "capital-one-shopping-gift-card-options")}
_COS_TOP = re.compile(r'<p class="minicta(?: quickjoin| nopay)?">(?:(?!</p>|data-go=).)*<a class="btn small" [^>]*data-go="capitaloneshopping"(?:(?!</p>).)*</p>', re.S)


def cos_order_tip():
    """The order Capital One Shopping's bonus asks for, and the email it wants confirmed, straight under its join button."""
    amt, ask, win = (_bonus("capitaloneshopping", p) for p in (r"\$(\d+) in rewards", r"spends at least \$(\d+)", r"spends at least \$\d+ within (\d+) days"))
    if not (COS_TIP_ON and amt and ask and win):
        return 0
    tip = (f'<p class="fine firstorder costip"><strong>Just joining Capital One Shopping does not bring the ${amt}; an order of ${ask} or more can.</strong> You have {win} days from adding the extension'
           f'<span data-by="{int(win) - 1}" data-ios="{COS_IPHONE - 1}"></span>. On an iPhone, count {COS_IPHONE}: its App Store listing names that, and the shorter time meets both. Have the order ready before you join: something you buy anyway, at least ${ask} before tax and shipping, at a store where the extension shows a reward. '
           f'Then confirm your email: open one of Capital One Shopping\'s messages and press a link in it. It also wants a phone number that is on no other account there. <a href="{BASE}{COS_BONUS_PAGE}">All the terms</a>.</p>')
    today, n = date.today().isoformat(), 0
    for f in OUT.glob("*/index.html"):
        slug, page = f.parent.name, f.read_text()
        if COS_TIP_FROM.get(slug, "") > today or "costip" in page:
            continue
        if "capitaloneshopping" in LINK_DOWN and re.fullmatch(r"cash-back-sign-up-bonuses-compared|rakuten-.*-cash-back-how-it-works", slug):
            continue
        ans = re.search(r'<div class="answer">.*?</div>', page, re.S)
        first = re.search(r'data-go="([a-z]+)" data-pos="top"', page[ans.end():] if ans else page)
        m = _COS_TOP.search(page)
        if not m or not first or first.group(1) != "capitaloneshopping":
            continue
        words = tip.replace(f' <a href="{BASE}{COS_BONUS_PAGE}">All the terms</a>.', "") if slug + "/" == COS_BONUS_PAGE else tip
        f.write_text(page[:m.end()] + words + _TIP_DAY + page[m.end():])
        n += 1
    return n

# Owner 2026-12-23: somebody who asks for a store's rate usually has Rakuten already, and its bonus is for new members only. What they can still join stood four to five
# phone screens down, without its amount, and nobody pressed it. Now it stands straight under Rakuten's own line on the pages about rates, with the amount and its terms;
# the paragraph further down keeps BeFrugal and the Amex points. Not on the join pages, nor on a page whose test is still being read (no tip there until TIP_FROM).
# Undo: MEMBER_ON = False.
MEMBER_ON = True
_MEMBER_PAGES = re.compile(r"rakuten-(?:.+-cash-back-(?:how-it-works|today)|cash-back-rates-today-by-store|stores-at-highest-rate-today|rate-history)")
_MEMBER_LOW = re.compile(r'Already a Rakuten member\? Its bonus is for new members only\. BeFrugal and Capital One Shopping are separate cash back sites you can still join and compare before you buy: '
                         r'(<a [^>]*data-go="befrugal"[^>]*>[^<]*</a>) or <a [^>]*data-go="capitaloneshopping" data-pos="member"[^>]*>[^<]*</a>\. Those are our referral links too;')


def member_offer():
    """What a person who already has Rakuten can still join, under Rakuten's own line on the pages about rates."""
    amt, ask, ext, win = (_bonus("capitaloneshopping", p) for p in (r"\$(\d+) in rewards", r"spends at least \$(\d+)", r"installs the browser extension within (\d+) days",
                                                                    r"spends at least \$\d+ within (\d+) days"))
    if not (MEMBER_ON and amt and ask and ext and win):
        return 0
    line = (f'<p class="minicta memberline"><span><strong>Already have Rakuten?</strong> Its bonus is for new members only. Capital One Shopping is a separate cash back site: ${amt} in rewards '
            f'(e-gift cards, not cash) for a new user who joins through a link, adds its browser extension {COS_WHERE} within {ext} days and spends ${ask} within {win} days (21 on an iPhone, to be safe) at a store where it shows a reward. '
            f'Switch Rakuten\'s extension off for that order. <a href="{BASE}{COS_BONUS_PAGE}">All its terms</a>. Referral link: we earn if you sign up.</span> '
            f'<a class="btn small" rel="sponsored nofollow" data-go="capitaloneshopping" data-pos="member-top" href="{BASE}go/capitaloneshopping/">{esc(LINKS["capitaloneshopping"]["button"])}</a></p>')
    n = 0
    for f in OUT.glob("rakuten-*/index.html"):
        page = f.read_text()
        at = page.find('<p class="fine firstorder">')
        if not _MEMBER_PAGES.fullmatch(f.parent.name) or at < 0 or "memberline" in page or not _MEMBER_LOW.search(page):
            continue
        page = page[:at] + line + page[at:]
        f.write_text(_MEMBER_LOW.sub(r'Also for people who have Rakuten: BeFrugal is a separate cash back site you can join and compare before you buy: \1. That is our referral link too;', page, count=1))
        n += 1
    return n

def recent_joiner(off):
    """Owner 2026-12-28: somebody who joined through a link two days before the offer's last day IS a member, read "Its bonus is for new members only" on every page about
    the bonus and was sent to another site with their own bonus still open. On the home page and the pages about the bonus their case stands first. Undo: return 0 here."""
    old, days, n = "Already a Rakuten member? Its bonus is for new members only. ", next_terms.asks()[1], 0
    when = OUT / "rakuten-sign-up-bonus-january-2027" / "index.html"
    first = max(date.fromisoformat(str(RATE_DAY)), (next_terms.state() or {}).get("read", date.min)).replace(day=1)
    one = first - timedelta(days=2)      # the example: somebody of the month before, so the line changes once a month and not every morning
    ask = [m[1] for r in csv.DictReader(open(ROOT / "research" / "program-offers.csv")) if r["program"] == "Rakuten" and r["date"] <= max(one.isoformat(), "2026-12-01")
           and (m := re.search(r"spend (\$\d+)", r["condition_as_stated"] or ""))]
    by = one + timedelta(days=int(re.match(r"\d+", days)[0]) - 1)
    mine = (f' <a href="{BASE}rakuten-sign-up-bonus-january-2027/">Your own dates</a>.' if when.exists() else "") + f' <a href="{BASE}rakuten-bonus-qualifying-purchase-what-counts/">Which orders count</a>.'
    new = (f"Joined Rakuten through a member's link in the last {days}? Your bonus does not end with the offer's last day, but it still needs {ask[-1] if ask else 'its amount'} of qualifying orders. "
           f"Count the day you joined as day 1: joined {one:%B} {one.day}, order by {by:%B} {by.day}, {by.year}.{mine} Member for longer? The bonus is for new members only. ")
    foot = "Its referral bonus is for new members only. Two other free sites"
    for f in [OUT / "index.html", *OUT.glob("*/index.html")]:
        slug = f.parent.name if f.parent != OUT else ""
        if slug and not (slug.startswith(("rakuten", "is-the-rakuten", "is-there-a-rakuten", "can-you-add-a-rakuten", "how-long-does-the-rakuten", "when-does-the-rakuten"))
                         and any(w in slug for w in ("referral", "bonus", "refer-a-friend"))):
            continue
        page = f.read_text()
        was = page
        page = page.replace(f'<p class="fine member">{old}', f'<p class="fine member">{new}')
        page = page.replace(foot, f"Its referral bonus is for new members only; if you joined through a link in the last {days}, yours still counts. Two other free sites")
        if "capitaloneshopping" in off:
            page = page.replace(f'<a href="{BASE}{COS_BONUS_PAGE}">its terms</a>), and BeFrugal', f'<a href="{BASE}{COS_BONUS_PAGE}">its terms</a>; our own link is off for now), and BeFrugal')
        if page != was:
            f.write_text(page)
            n += 1
    return n


def lookup_first():
    """Owner 2026-12-23: a person opens the page of all rates for ONE store, and the box that finds it stood two and a half phone screens down, under two offers and the
    long line about the first order. It stands straight under the short answer now; the offers follow it unchanged. Undo: return 0 here."""
    f = OUT / "rakuten-cash-back-rates-today-by-store" / "index.html"
    if not f.exists():
        return 0
    page = f.read_text()
    box, ans = re.search(r'<div id="rt-look" hidden.*?</p></div>', page, re.S), re.search(r'<div class="answer">.*?</div>', page, re.S)
    if not (box and ans) or box.start() < ans.end():
        return 0
    page = page[:ans.end()] + box.group(0) + page[ans.end():box.start()] + page[box.end():]
    f.write_text(page.replace("the dated terms are in the box above)", "the dated terms are in the box below)"))
    return 1


# Owner 2026-12-22, morning. Asked "first order at Nike, Sephora or Old Navy: do I still get the $50?", ChatGPT answered "one order alone isn't enough": it had read the
# terms of Rakuten's other $50 offer (rakuten.com/50: three orders of $25 and the extension). A real person asked Bing the same about Sephora the week before. So every
# store page answers it for its own store, from that morning's rate and the exclusions read. Part of the first-purchase tip and read with it on December 29: the pages held
# for a test get it on the same day as the tip. No button, nothing above it moves. Undo: STORE_ASK_ON = False.
STORE_ASK_ON = True
TWO_FIFTIES = "rakuten-50-extension-bonus-3-purchases"
# Where a person who wanted that store would look next, tried first when Rakuten shows nothing there; stores of the same category fill the rest.
NEXT_DOOR = {"Walmart": ["Target", "Sam's Club", "Kohl's"], "Costco": ["Sam's Club", "Target", "Kohl's"], "Home Depot": ["Lowe's", "Ace Hardware", "Tractor Supply"],
             "Nordstrom": ["Nordstrom Rack", "Macy's", "Bloomingdale's"], "JCPenney": ["Kohl's", "Macy's", "Belk"], "Lululemon": ["Nike", "Adidas", "Under Armour"],
             "DoorDash": ["Grubhub", "Instacart", "Shipt"], "GameStop": ["Best Buy", "Newegg", "Target"], "Bath & Body Works": ["Ulta", "Sephora", "L'Occitane"],
             "Wayfair": ["Macy's", "Target", "Kohl's"], "Williams Sonoma": ["Macy's", "Target", "Kohl's"], "Pottery Barn": ["Macy's", "Target", "Kohl's"],
             "Crate & Barrel": ["Macy's", "Target", "Kohl's"], "Hertz": ["Avis", "Budget", "Sixt"], "Hilton": ["Marriott", "IHG", "Hotels.com"]}


def _paying_like(store, n=3):
    """Up to n stores with a page here that paid a percentage at the newest reading: NEXT_DOOR first, then the same category, highest first, then department stores."""
    try:
        kind = {r["store"]: r["category"] for r in csv.DictReader(open(ROOT / "research" / "store-categories.csv"))}
    except Exception:
        return []
    def paid(names):
        got = [(_pct(r), s, r) for s in names if s != store and page_slug(s) and (r := RATE_HIST.get(s, {}).get(RATE_DAY)) and _pct(r)]
        return sorted(got, key=lambda x: (-x[0], x[1].lower()))
    of, mine = (lambda c: [s for s, k in kind.items() if k == c]), kind.get(store, "")
    out = []
    for names in (NEXT_DOOR.get(store, []), of(mine) if mine != "other" else [], of("department stores")):
        out += [x for x in paid(names) if x[1] not in {y[1] for y in out}]
    return sorted(out[:n], key=lambda x: (-x[0], x[1].lower()))


ITEM_LISTS_ON = True
# what a store's terms take back from the list above them, in our words; said only while each of these stands on BeFrugal's list of what earns nothing there
TAKEN_BACK = {"Best Buy": (("Laptops", "Desktop & All-in-One Computers", "Consoles", "Apple", "Gift Cards", "Refurbished Goods"),
              "Its terms also name laptops in general, desktops, game consoles, Apple products, gift cards and refurbished goods as earning nothing there, so a laptop's rate is not "
              "confirmed until the cash back posts.")}
# The same for Rakuten's list, by the terms a person has compared (research/terms-read.csv; its day fills itself in). A second reader, 2026-12-23: the table over the page's first
# heading showed laptops, mini PCs and security with rates and said nothing about the terms that leave them out.
RK_TAKEN_BACK = {"Best Buy": "Rakuten's terms for Best Buy, read {day}, name laptops, desktops, networking and security as earning nothing, although the table lists some of them. "
                             "Which rule wins is not confirmed, so do not count on those rates.",
                 "Men's Wearhouse": "Rakuten's terms for Men's Wearhouse, read {day}, say that clearance items earn nothing, although the table gives them a rate, so do not count on it.{Clearance}"}


def _bf_line(store, word):
    """" BeFrugal's list gives them 3%.": BeFrugal's standard rate for a line of its list that holds the word; "" without one."""
    got = item_list("befrugal", store)
    r = next((r for r, items in got[1] if any(word.lower() in i.lower() for i in items)), "") if got else ""
    return f" BeFrugal's list gives them {r}." if r else ""


def item_rates_on_store_pages():
    """"What earns the top rate at <store>?" above the first heading of every Rakuten and BeFrugal store page whose headline says "up to", when the list was read on
    the same day and holds that headline. Additive: nothing already on the page is touched. A page held for a test gets it with the first-purchase tip. Undo: ITEM_LISTS_ON = False."""
    if not ITEM_LISTS_ON:
        return 0
    today, n = date.today().isoformat(), 0
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    bf = {d: {s: _trim(r) for s, r in v.items()} for d, v in BF_BY_DAY.items()}
    bf_day = max(bf, default="")
    jobs = [("rakuten", s, x[0], RATE_HIST.get(s, {}).get(RATE_DAY, ""), RATE_DAY) for s, x in STORE_INDEX.items() if x[0].endswith("-cash-back-how-it-works")]
    jobs += [("befrugal", s, extras_befrugal.store_path(s).strip("/"), r, bf_day) for s, r in bf.get(bf_day, {}).items()]
    for site, store, slug, rate, day in jobs:
        f, got = OUT / slug / "index.html", item_list(site, store)
        if not (rate or "").startswith("Up to") or not got or got[0] != day or rate[6:] not in {r for r, _ in got[1]} or TIP_FROM.get(slug, "") > today or not f.exists():
            continue
        page = f.read_text()
        at = page.find("<h2", page.find("</h1>"))
        if at < 0 or 'id="by-item"' in page:
            continue
        name = {"rakuten": "Rakuten", "befrugal": "BeFrugal"}[site]
        ask = f"What earns the top {name} rate at {store}?"
        two = site == "befrugal" and (bf_on(store, day) or {}).get("first")
        said = (f"BeFrugal's standard rate for {store}, {_say(rate)}, is one line of a longer list. Its page shows {bf_who(store, day)}. "
                f"Read {long(day)}, the page and the terms behind it gave these standard rates:" if two else
                f"{name}'s headline for {store}, {_say(rate)}, is one line of a longer list. Read {long(day)}, its page for the store gave these rates:")
        after = (f"The names in the table are {name}'s own. Its terms on the same page can leave an item out as well, and a rate can change within a day, so what the page shows when "
                 f"you activate is what counts.")
        if site == "befrugal" and bf_nothing(store):
            after = f"The names in the table are {name}'s own. {bf_nothing(store)} A rate can change within a day, so what the page shows when you activate is what counts."
        if site == "befrugal" and store in TAKEN_BACK and set(TAKEN_BACK[store][0]) <= set(item_nothing(store)):
            after = f"The names in the table are {name}'s own. {TAKEN_BACK[store][1]} A rate can change within a day, so what the page shows when you activate is what counts."
        if site == "rakuten" and store in RK_TAKEN_BACK:
            after = f"The names in the table are {name}'s own. " + RK_TAKEN_BACK[store].format(day=long(terms_seen.day(store).isoformat()), Clearance=_bf_line(store, "Clearance")) + " A rate can change within a day, so what the page shows when you activate is what counts."
        rows = item_rows(got[1])
        block = (f'<h2 id="by-item">{esc(ask)}</h2><p>{esc(said)}</p><div class="tablewrap"><table><thead><tr><th>Rate</th><th>On a $100 order</th><th>What earns it</th></tr></thead><tbody>'
                 + "".join(f"<tr><td>{esc(r)}</td><td>{esc(e)}</td><td>{esc(i)}</td></tr>" for r, e, i in rows) + f"</tbody></table></div><p>{esc(after)}</p>")
        again = f"<p>{esc(bf_nothing(store))}</p>" if site == "befrugal" and bf_nothing(store) else "\0"      # extras_befrugal.py has said it under the next table: once is enough
        f.write_text(page[:at] + block + page[at:].replace(again, "", 1))
        md = OUT / slug / "index.md"
        if md.exists() and "\n## " in md.read_text():
            a, b = md.read_text().replace(html.unescape(again[3:-4]) + "\n\n" if again != "\0" else "\0", "", 1).split("\n## ", 1)
            md.write_text(f"{a}\n## {ask}\n\n{said}\n\n| Rate | On a $100 order | What earns it |\n|---|---|---|\n" + "\n".join(f"| {r} | {e} | {i} |" for r, e, i in rows)
                          + f"\n\n{after}\n\n## {b}")
        n += 1
    return n


# stores whose own Rakuten terms say that their orders bring no sign-up bonus, and the words those terms were read in
NEVER_FOR_BONUS = {"Walmart": ("2026-11-24", "Walmart orders do not count toward the referral bonus or the welcome bonus")}
# Stores where the cash back comes so late that nobody can say the order still counts (the conversion specialist, 2026-12-22: these three said "Yes, one order is enough"
# from 9:19 AM on). Each store's own Rakuten terms, on the day in research/store-terms.csv; trips say the same in their own words below.
LATE_FOR_BONUS = {"StubHub": ("Not confirmed for an event more than a few weeks away, so place another order first.", "StubHub's cash back comes only after the event, and Rakuten's terms do not say whether an order confirmed "
                              "more than {days} after joining still counts toward the {amt}."),
                  "TurboTax": ("Not confirmed, so place another order first.", "The cash back comes only once the return is filed, and Rakuten's terms ask for that within 7 days of the "
                               "click, so a copy bought now and filed later may earn nothing."),
                  "Casper": ("Not confirmed for a mattress, so place another order first.", "Its cash back comes only after the 100-night trial, and Rakuten gives {days} for the {amt}. "
                             "Rakuten's terms do not say whether an order confirmed later still counts.")}
# Apple pays on a short list only: the plain "Yes" stood over a page whose own table gives $249 AirPods $0 (second reader, 2026-12-22)
FEW_FOR_BONUS = {"Apple": ("Not with a new iPhone, iPad, Mac, Apple Watch or AirPods: they earn nothing.", "What earns nothing does not count toward the {amt}. Accessories, Apple Refurbished products, "
                           "AppleCare+ paid up front and Beats earn the rate, and one order with {asks} or more of them is enough (Rakuten's terms for Apple, read December 2, 2026).",
                           "New iPhones, iPads, Macs, Apple Watches and AirPods do not count.")}
# What earns nothing at the stores that have a page written by hand here and no row in research/store-terms.csv: the clause of that page's own first paragraph, shortened
# (2026-12-22). Said beside the sums of the order calculator and in the first-order answer. When such a page is read again, change its line here too.
SHORT_HERE = {
    "Apple": "a new iPhone, iPad, Mac, Apple Watch or AirPods earns nothing; accessories, Apple Refurbished products, AppleCare+ paid up front and Beats earn the rate",
    "Target": "clothing, jewelry, beauty, personal care, baby gear, furniture, kitchen, bath and home decor earn; groceries, electronics, toys, medicines, household essentials, small appliances, diapers, gift cards and Drive Up orders earn nothing, and only orders that are shipped earn",
    "Skechers": "orders over $500, orders with 5 or more of the same item, gift cards and the part paid with loyalty rewards earn nothing",
    "Temu": "phones, tablets, laptops, orders placed in the Temu app and carts filled before the click from Rakuten earn nothing, and the terms name a cart of at most $250",
    "Instacart": "orders placed in the Instacart app or at stores powered by Instacart, memberships, alcohol, gift cards, taxes, delivery fees and tips earn nothing",
    "Lowe's": "lumber, decking, installation orders and gift cards earn nothing",
    "Old Navy": "gift cards, Joseph Altuzarra items and the part paid with reward points earn nothing",
    "Gap": "collabs, Gap Home, gift cards, items from third-party sellers and the part paid with reward points earn nothing",
    "Kohl's": "gift cards, Apple and Google products, orders paid with Apple Pay and the part paid with Kohl's Cash earn nothing",
    "Petco": "grooming, training, pharmacy items, Petco Perks, gift cards, donations, the part paid with its rewards and every repeat delivery after the first earn nothing",
    "Ulta": "Dior products, Marketplace items, gift cards and the part paid with Ulta rewards earn nothing",
    "Walgreens": "pharmacy items, prescription drugs, gift cards and the part paid with Walgreens rewards earn nothing",
    "Newegg": "gift cards and orders with certain coupon codes, such as those that begin with EMC, earn nothing",
    "Staples": "computers, laptops, tablets, HP printers, e-readers and gift cards earn nothing",
    "Office Depot": "gift cards, postage stamps and Business Services Division orders earn nothing",
    "eBay": "only select departments earn; electronics, phones, computers, video games, gift cards and purchases made by sending the seller an offer earn nothing",
    "Etsy": "gift cards and shipping labels bought by sellers earn nothing",
    "Victoria's Secret": "gift cards, products sold by third parties, orders for resale and orders outside the US site earn nothing",
    "The North Face": "\"Icon & Core\" products such as the Nuptse, Denali and Basecamp Duffel, gift cards and orders over $2,000 earn nothing, and neither does an order with a coupon code",
    "Levi's": "gift cards, collaboration collections, bulk orders and the part paid with rewards earn nothing",
    "Crocs": "orders for resale, orders outside the US site and anything paid for with a gift card earn nothing",
    "DSW": "gift cards, orders paid with a gift card, the part paid with rewards and six named luxury brands earn nothing",
    "H&M": "sale items, shipping, gift cards and Rabanne items earn nothing",
    "J.Crew": "gift cards, gift wrapping, monogramming and orders with a 6-digit numeric coupon code earn nothing",
    "Academy Sports": "clearance and sale items, Hot Deals, firearms, ammunition, firearm-related items and gift cards earn nothing",
    "Ace Hardware": "delivery and assembly charges and gift cards, bought or redeemed, earn nothing",
    "Banana Republic": "gift cards, the Peter Do Collection, Banana Republic Home and the part paid with reward points earn nothing",
    "Bloomingdale's": "gift cards, phone orders, orders through a style advisor and orders with 5 or more of the same item earn nothing",
    "Nautica": "orders treated as resale or bulk orders earn nothing",
    "New Balance": "the models 204L, 327, 530, 574, 574 Core, 9060 and 9060R, limited releases, collaborations, gift cards, bought or redeemed, and orders for resale earn nothing",
    "Ray-Ban": "gift cards earn nothing",
    "Saks Fifth Avenue": "jewelry, gift cards and orders placed with an associate discount earn nothing",
    "Shein": "gift cards, bought or redeemed, subscriptions and the part paid with reward points earn nothing",
    "Tractor Supply": "the part paid with a gift card or with rewards earns nothing",
    "Zappos": "Birkenstock and VRSNL items, gift cards, orders paid with a gift card and Final Sale items more than 50% off earn nothing",
    # from the terms on Rakuten's page for the store, read December 23, 2026 (research/terms-read.csv; all_ran.py names a store when its terms change)
    "Dell": "Dell Outlet and refurbished computers, business, education and employee orders, preorders, warranties, gift cards and orders using Dell Rewards earn nothing, and the code Dell sends for joining its emails voids the cash back",
    "HP": "ink, toner, gift cards and the part paid with rewards earn nothing, and returning part of an order voids the cash back on all of it",
    "Lenovo": "Lenovo Outlet and Lenovo Pro orders, education and employee orders, warranties, parts, the Legion Go and the part paid with Lenovo Rewards earn nothing",
    "Giftcards.com": "the Giftcards.com eGift card, Mastercard, Giant Eagle and Foot Locker gift cards, purchases over $2,000 and the part paid with rewards earn nothing",
    "CardCash": "gift cards for Airbnb, Amazon, Best Buy, Costco, eBay, Google Play, Roblox, Sam's Club and Walmart and orders over $1,000 earn nothing",
    "Groupon": "goods, deals sold through another website, Market Picks, gift cards and the part paid with Groupon Bucks earn nothing",
    "Birkenstock": "gift cards, orders paid with a gift card, Last Chance items and orders on which rewards are redeemed earn nothing",
    "KitchenAid": "major appliances, gift cards, gift wrap and extended warranties earn nothing; only small and countertop appliances earn",
    "Maui Jim": "gift bags, gift cards and repair orders earn nothing",
    "Meta": "accessories, warranties, VR headsets, replacement and prescription lenses, gift cards and the part paid with Quest Cash earn nothing",
    "Marriott": "only the room rate of a completed stay earns; taxes, fees, corporate, group and member-only rates, rooms booked with points, W Hotels, Design Hotels and hotels in Asia or Australia earn nothing",
    "Avis": "rentals picked up in Alaska or outside the U.S. and Canada and rentals with the Avis Worldwide Discount earn nothing",
    "Budget": "gift cards, bought or redeemed, earn nothing",
    "Verizon": "upgrades, bring-your-own-device and prepaid orders, accessories, subscriptions, orders by phone or chat and gift cards earn nothing",
    "Aerie": "gift cards, bought or redeemed, and the part paid with rewards earn nothing, and a coupon code that is not on Rakuten voids the cash back",
    "Fenty Beauty": "gift cards and donations earn nothing",
    "Kendra Scott": "gift cards earn nothing, and a code not listed on Rakuten may void the cash back",
    "Pandora": "jewelry accessories, gift cards bought or redeemed, and codes containing UNI, STUB or MIL earn nothing",
}


def earns_nothing(store):
    """"gift cards, Apple and Google products and the part paid with Kohl's Cash earn nothing": one clause in our own words, "" where we have read none."""
    if store not in _NOTES:   # the owner 2026-12-23: the note says it, too, when paying with a gift card earns nothing (giftcards.py reads that each morning)
        _NOTES[store] = extras_gift.note(store, STORE_TERMS[store][1] if store in STORE_TERMS else SHORT_HERE.get(store, ""))
    return _NOTES[store]
_NOTES = {}
# what a shopper of the store beside it would most likely buy, and what earns nothing there (each store's terms, as on its own page here)
LEFT_OUT = {"Sam's Club": "groceries, household essentials and cell phones", "Target": "groceries, electronics and toys", "Best Buy": "laptops, game consoles and Apple products"}


def first_order_at_store():
    """"Does a first order at <store> count toward Rakuten's $50 bonus?" above the quick answers of every store page with a reading of the newest day."""
    amt, asks = _bonus("rakuten", r"\$(\d+) bonus after you join"), re.match(r"\$(\d+)$", _ASKS)
    if not (STORE_ASK_ON and amt and asks and _has_content(TWO_FIFTIES)):
        return 0
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    _, last_day, _, passed = bonus_last_day()
    by = "" if passed else f" by {last_day}"
    try:
        travel = {r["store"] for r in csv.DictReader(open(ROOT / "research" / "store-categories.csv")) if r["category"] == "travel"}
    except Exception:
        travel = set()
    today, n = date.today().isoformat(), 0
    for store, (slug, _, _) in STORE_INDEX.items():
        f, rate = OUT / slug / "index.html", RATE_HIST.get(store, {}).get(RATE_DAY, "")
        if not re.match(r"rakuten-.+-cash-back-how-it-works$", slug) or TIP_FROM.get(slug, "") > today or not f.exists() or (_pct(rate) is None and store not in NEVER_FOR_BONUS):
            continue
        page, S, never = f.read_text(), esc(store), NEVER_FOR_BONUS.get(store)
        if page.count("<h2>Quick answers</h2>") != 1 or 'id="first-order"' in page:
            continue
        ask = f"Does a first order at {store} count toward Rakuten's ${amt} bonus?"
        if rate == "None" or never:
            like = [f'<a href="{BASE}{page_slug(s)}/">{esc(s)}</a> ({esc(_say(r))})' for _, s, r in _paying_like(store)]
            left = [f"at {esc(s)}, {LEFT_OUT[s]}" for _, s, _ in _paying_like(store) if s in LEFT_OUT]
            said = ((f"<strong>No, not even on a day when Rakuten pays there.</strong> Rakuten's {S} terms, read {long(never[0])}, said that {never[1]}." if never else
                     f"<strong>No, not while Rakuten shows no cash back there.</strong> Only orders that earn cash back count toward the {_ASKS} a new member has to spend within {_DAYS} "
                     f"of joining, and Rakuten showed none at {S} on {long(RATE_DAY)}.")
                    + (f" Other stores that paid on {long(RATE_DAY)}: {', '.join(like[:-1]) + ' and ' + like[-1] if len(like) > 1 else like[0]}. One order there is enough if what you "
                       f"pay for items that earn cash back comes to {_ASKS} or more." if like else "")
                    + (f" Some things earn nothing there: {'; '.join(left)}." if left else ""))
        elif store in LATE_FOR_BONUS or store in travel:
            tm = STORE_TERMS.get(store)
            head, why = LATE_FOR_BONUS.get(store) or ("Not confirmed for a trip, so place another order first.", "Rakuten's help page gives 45 to 120 days after the booking for travel "
                                                     "to be confirmed, and its terms do not say whether one confirmed more than {days} after joining still counts toward the {amt}.")
            said = (f"<strong>{esc(head)}</strong> {esc(why.format(days=_DAYS, amt=f'${amt}'))} Rakuten showed {esc(_say(rate))} at {S} on {long(RATE_DAY)}."
                    + (f" Its terms for {S}, read {long(tm[0])}: {esc(tm[1])}." if tm else ""))
        elif store in FEW_FOR_BONUS:
            head, why, _ = FEW_FOR_BONUS[store]
            said = (f"<strong>{esc(head)}</strong> {esc(why.format(amt=f'${amt}', asks=_ASKS))} " + esc(extras_gift.order_line(store)).replace("&#x27;", "'")
                    + f"Rakuten showed {esc(_say(rate))} at {S} on {long(RATE_DAY)}.")
        else:
            up, tm = rate.startswith("Up to"), STORE_TERMS.get(store)
            part = next((x for x in (tm[2] if tm else []) if re.search(r"(?i)\bpart (of an order )?paid|amount paid after|purchases paid with|redeeming gift cards", x)), "")   # points, gift cards, trade-in credit
            said = (f"<strong>Yes, and one order is enough if what you pay for items that earn cash back comes to {_ASKS} or more.</strong> That is for a new member who joins through a member's link{by}; "
                    f"smaller orders within {_DAYS} of joining add up. Rakuten showed {esc(_say(rate))} at {S} on {long(RATE_DAY)}: a $100 order earns {'at most ' if up else ''}${_pct(rate):.2f} in cash back"
                    + (". " if up else f" and more than covers the {_ASKS} to spend. ")
                    + (f"Rakuten's terms for {S}, read {long(tm[0])}: {esc(tm[1])}. " if tm else f"At {S}, {esc(SHORT_HERE[store])}. " if store in SHORT_HERE else "")
                    + (f"{esc(part)} " if part and "paid with" not in tm[1] and "gift card" not in part.lower() else "")
                    + "What earns nothing does not count toward the bonus. " + esc(extras_gift.order_line(store)).replace("&#x27;", "'")).rstrip()
        said += (f' Three orders of $25 and the browser extension belong to Rakuten\'s other $50 offer: <a href="{BASE}{TWO_FIFTIES}/">the two side by side</a>.')
        f.write_text(page.replace("<h2>Quick answers</h2>", f'<h2 id="first-order">{esc(ask)}</h2><p>{said}</p><h2>Quick answers</h2>', 1))
        md = OUT / slug / "index.md"
        if md.exists() and md.read_text().count("\n## Quick answers\n") == 1:
            plain = html.unescape(re.sub(r'<a href="([^"]+)">(.*?)</a>', r"[\2](\1)", said).replace("<strong>", "**").replace("</strong>", "**"))
            md.write_text(md.read_text().replace("\n## Quick answers\n", f"\n## {ask}\n\n{plain}\n\n## Quick answers\n", 1))
        n += 1
    return n


CARD_LINE_ON = True   # False takes the card line off every store page, the rates page and the stacking page with the next build
CARD_PAGE = "amex-blue-cash-referral-link-december-2026"
CARD_READ = date(2026, 12, 23)   # AwardWallet's list of Amex offers: 3%, $6,000 a year, no annual fee (the same as Amex's own pages on December 6 to 9; those are closed to programs since). Read again: change the day here. 60 days after it the line goes by itself
# No line at these, at those that pay for a first order only (RK_SOME) and at trips: nothing is sent to you (tickets, software, courses, deals, other stores' groceries and meals), the store is not in the U.S. (the 3% is for U.S. online retail), or it may not take the card at all (Costco)
NO_CARD_LINE = {"StubHub", "Ticketmaster", "TurboTax", "McAfee", "NordVPN", "Norton", "Udemy", "Groupon", "Grubhub", "Instacart", "Shipt", "DoorDash", "Uber", "AT&T", "Verizon",
                "AliExpress", "Temu", "Shein", "Costco"}
# The store's own card, where one of our pages says that it gives more than 3%
STORE_CARD = {"Target": ("Target's own Circle Card takes 5% off there", "rakuten-target-circle-card-stack"),
              "Pottery Barn": ("The store's own Key Rewards Visa was listed at 5% back there", ""),
              "Williams Sonoma": ("The store's own Key Rewards Visa was listed at 5% back there", "")}


def card_line():
    """What the card you pay with adds to a store's cash back, and one card with no annual fee that pays 3% on online orders, by name, with whom it is NOT for (brief of 2026-12-23: in 28 days
    337 people opened a store page or the table of all rates and 65 an Amex page, and no page about shopping named the card). Above the quick answers of the Rakuten store pages, under the table of all stores
    and as a section of its own on the stacking page. No button; nothing above it moves. Pages held for a test get it by themselves the day TIP_FROM names."""
    if not CARD_LINE_ON or not _has_content(CARD_PAGE) or (date.today() - CARD_READ).days > 60:
        return 0
    try:
        travel = {r["store"] for r in csv.DictReader(open(ROOT / "research" / "store-categories.csv")) if r["category"] == "travel"}
    except Exception:
        return 0   # without the list a hotel would get it
    today, n = date.today().isoformat(), 0
    usd = lambda x: f"${x:.0f}" if x == int(x) else f"${x:.2f}"
    late = "orders after Christmas" if today < "2026-12-25" else "later orders"
    card = (f'<a href="{BASE}{CARD_PAGE}/">Amex\'s Blue Cash Everyday</a> pays 3% with no annual fee, on up to $6,000 a year of what Amex counts as U.S. online retail '
            f"(AwardWallet's list, {CARD_READ:%B} {CARD_READ.day}, {CARD_READ.year}). ")
    rival = "Rakuten's own Amex card adds 4% on Rakuten orders. We earn only if you get the first through our link."
    skip = (f"<strong>Not for you</strong> if you carry a balance or your card already pays 3% online. Plan on it only for {late}: "
            "the card comes by mail.")   # not "too late for today": two guides, read 2026-12-23, say that Amex shows most approved people the card number at once

    def put(slug, before, block, lines):
        """Writes the block above the heading `before` (HTML, Markdown) of a built page and of its Markdown copy."""
        f, md = OUT / slug / "index.html", OUT / slug / "index.md"
        page = f.read_text() if f.exists() else ""
        if page.count(before[0]) != 1 or TIP_FROM.get(slug, "") > today:
            return 0
        f.write_text(page.replace(before[0], block + before[0], 1))
        if md.exists() and md.read_text().count(f"\n{before[1]}\n") == 1:
            plain = "\n\n".join(html.unescape(re.sub(r'<a href="([^"]+)">(.*?)</a>', r"[\2](\1)", x).replace("<strong>", "**").replace("</strong>", "**")) for x in lines)
            md.write_text(md.read_text().replace(f"\n{before[1]}\n", f"\n{plain}\n\n{before[1]}\n", 1))
        return 1

    box = lambda lines: '<div class="ratenow cardline">' + "".join(f"<p>{x}</p>" for x in lines[:-1]) + f'<p style="margin:0">{lines[-1]}</p></div>'
    for store, (slug, _, _) in STORE_INDEX.items():
        rate = RATE_HIST.get(store, {}).get(RATE_DAY, "")
        if not re.match(r"rakuten-.+-cash-back-how-it-works$", slug) or store in travel or store in NO_CARD_LINE or store in RK_SOME or not _pct(rate):
            continue
        said = f'"{_say(rate)}"' if rate.startswith("Up to") else rate
        own, at = STORE_CARD.get(store, ("", ""))
        own = (f'<a href="{BASE}{at}/">{esc(own)}</a>. ' if at else f"{esc(own)}. ") if own else ""
        lines = [f"<strong>The card you pay with adds to the cash back.</strong> On a $100 order started at Rakuten, its {said} ({date.fromisoformat(RATE_DAY):%B %-d}) is "
                 f"{'at most ' if rate.startswith('Up to') else ''}{usd(_pct(rate))}. A card that pays 3% back online adds $3; if yours already pays 2%, the gain is only $1.",
                 card + own + rival, skip]
        n += put(slug, ("<h2>Quick answers</h2>", "## Quick answers"), box(lines), lines)
    lines = ["<strong>The card you pay with adds to the cash back.</strong> On a $100 order at an online store, whatever Rakuten pays there, a card that pays 3% back online "
             "adds $3; if yours already pays 2%, the gain is only $1.", card + rival, skip]
    more = ["<strong>The card you pay with adds to the cash back.</strong> On a $700 laptop a card that pays 3% back online adds $21; if yours already pays 2%, the gain is only $7.", card + rival, skip]
    n += put("rakuten-laptop-cash-back-dell-hp-lenovo", ("<h2>Quick answers</h2>", "## Quick answers"), box(more), more)
    f = OUT / RATES_TODAY / "index.html"
    after = re.search(r'<table id="rt-all">.*?</table></div>\s*(<h2>(.*?)</h2>)', f.read_text(), re.S) if f.exists() else None   # whatever stands under the table that morning
    n += put(RATES_TODAY.strip("/"), (after.group(1), f"## {html.unescape(after.group(2))}"), box(lines), lines) if after else 0
    ask = "How much does the card itself add?"
    rows = [("You pay with", "Adds on $100 online", "Up to"), ("A 1% card", "$1", "The card's own limit"), ("A 2% card", "$2", "The card's own limit"),
            ("Amex's Blue Cash Everyday", "$3", "$6,000 a year, then 1%"), ("Rakuten's own Amex card", "$4", "$10,000 of Rakuten orders a calendar year, then 1%")]
    table = ('<div class="tablewrap"><table><thead><tr>' + "".join(f"<th>{x}</th>" for x in rows[0]) + "</tr></thead><tbody>"
             + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows[1:]) + "</tbody></table></div>")
    first = "Rakuten's part is the same whatever you pay with, so the difference is the card's own rate."
    last = [f'<a href="{BASE}{CARD_PAGE}/">Amex\'s Blue Cash Everyday</a> has no annual fee. Its 3% is for what Amex counts as U.S. online retail and does not depend on Rakuten, so it also counts at '
            f"online stores that pay nothing there (AwardWallet's list, read {CARD_READ:%B} {CARD_READ.day}, {CARD_READ.year}). Against a 2% card it is worth $1 more on $100, at most $60 a year. Rakuten's own card adds more on Rakuten orders; "
            "it has no annual fee either, by Doctor of Credit's review, read December 24, 2026. We earn only if you get the first through our link.", skip]
    md_rows = ["| " + " | ".join(rows[0]) + " |\n|---|---|---|\n" + "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])]
    n += put("rakuten-stack-with-credit-card-rewards", ("<h2>Steps that keep tracking intact</h2>", "## Steps that keep tracking intact"),
             f"<h2>{ask}</h2><p>{first}</p>{table}" + "".join(f"<p>{x}</p>" for x in last), [f"## {ask}", first] + md_rows + last)
    return n


def _rk_end():
    """2026-12-11 (the owner: "Keep and fix today"): the quick line says the last day to join on the $50 offer, from Rakuten's terms
    as links.json's dated offer line gives it; nothing is said if the line has no date. Read: /go/rakuten views Dec 11-17."""
    m = re.search(r"give (\w+ \d+), (\d{4}) as the last day to join", LINKS.get("rakuten", {}).get("offer", ""))
    if m:
        return f" (Rakuten's terms give {m.group(1)} as the last day to join on it)"
    m = re.search(r"last day to join in Rakuten's terms, (\w+ \d+), \d{4}, has passed", LINKS.get("rakuten", {}).get("offer", ""))   # 12-28: a reader met the $50 above a button and no word of it
    return f" (its last day, {m.group(1)}, has passed and no new one is posted: look for the amount on the page this link opens)" if m else ""


def first_order_line():
    """For a first purchase, the new-member bonuses are larger than a few points of rate. Amounts come from links.json (the
    offer lines the daily run re-reads), so a changed offer changes this line; an amount it cannot find is left out.
    Added 2026-12-04 after the outside review: the rate hubs led with BeFrugal's store count while readers' presses and
    sign-ups came from the Capital One Shopping and Rakuten bonus pages."""
    cos = _bonus("capitaloneshopping", r"\$(\d+) in rewards")
    rak = _bonus("rakuten", r"\$(\d+) bonus after you join")
    bef = _bonus("befrugal", r"gets a \$(\d+) sign-up bonus")
    parts = [p for p in (cos and f'Capital One Shopping ${cos} in rewards (<a href="{BASE}{COS_BONUS_PAGE}">terms and steps</a>)',
                         rak and f'Rakuten ${rak} after {_ASKS} of qualifying spend (<a href="{BASE}{REFERRAL_PAGE}">terms</a>)',
                         bef and f"BeFrugal ${bef} once you earn $10 in cash back") if p]
    if not parts:
        return ""
    return (f'<p class="bridge"><strong>On a first order:</strong> on a $100 purchase, a rate 5 points higher is $5 more. The '
            f'new-member bonuses in each program\'s referral terms, as last read, are larger: {"; ".join(parts)}. All of them side by side: '
            f'<a href="{BASE}{BONUSES_PAGE}">cash back sign-up bonuses compared</a>.</p>')


def short_title(title, path):
    """The <title> search engines show, at most about 65 characters, on pages that are NOT protected (outside review 6,
    2026-12-04: 361 of 559 titles were cut off in results). The page's H1 is untouched. First the " | Worth the Fee"
    ending goes; if still too long, the question before a colon or dash is kept when it is at least 25 characters."""
    slug = path.strip("/")
    if BUILD_LISTS is None or not slug or len(title) <= 65:
        return title
    want = BUILD_LISTS["titles"].get(fingerprint(slug))
    if want is not None:
        # A page protected after its title was shortened keeps the shortened title it had (pulse 2026-12-06: the
        # Capital One Shopping referral link page regained " | Worth the Fee" the moment it was protected).
        # The same holds for a title cut at its colon before protection (owner review 2026-12-07: the Capital One
        # Shopping vs-directly page was protected with its colon-cut title).
        # The month may have turned since (2026-12-29: "January 2027" in the title of that same page would have brought the ending back and
        # stopped the publish on January 1), so the kept title is looked for under every month's name.
        months = [date(2026, m, 1).strftime("%B") for m in range(1, 13)]
        shapes = lambda x: {fingerprint(re.sub(rf"\b(?:{'|'.join(months)})\b(?= #)", m, re.sub(r"\d+", "#", x))) for m in months} | {fingerprint(re.sub(r"\d+", "#", x))}
        t = title.removesuffix(f" | {NAME}")
        cands = [t] + [t.split(sep, 1)[0] for sep in (": ", " - ", " — ") if 25 <= len(t.split(sep, 1)[0]) <= 65]
        if want != fingerprint("") and want not in shapes(title):
            for c in cands:
                if want in shapes(c):
                    return c
        return title
    t = title.removesuffix(f" | {NAME}")
    if len(t) <= 65:
        return t
    for sep in (": ", " - ", " — "):
        head = t.split(sep, 1)[0]
        if 25 <= len(head) <= 65:
            return head
    return t


SEASON_PATHS = ("", "rakuten-cash-back-rates-today-by-store/", "is-rakuten-having-a-sale-today/", "rakuten-cash-back-rate-changes-today/")


def season_line(path):
    """December dates people search for, linked from the pages most visited (outside review 6, 2026-12-04). Each link goes
    away by itself after its day: Green Monday is Monday, December 14, 2026; Rakuten's $50 offer ends December 31."""
    if path not in SEASON_PATHS:
        return ""
    today = date.today().isoformat()
    links = []
    if today == "2026-12-30":   # read on December 31, 4:48 PM: $75 again, so nothing links to it from here any more. Owner 2026-12-29: one day only; the words say who names it, until Rakuten shows the amount itself
        links.append(f'<a href="{BASE}rakuten-sofi-400-december-30-2026/">Still there on the evening of December 30: $400 at Rakuten for a new SoFi account, and which deposit counts</a>')
    if today <= "2026-12-15":
        links.append(f'<a href="{BASE}rakuten-green-monday-cash-back-2026/">Green Monday, December 14</a>')
    if extras_pickup.dated(today):   # owner 2026-12-23: nothing ships in time any more, and an order picked up in the store earns; gone on December 25
        links.append(f'<a href="{BASE}{extras_pickup.PAGE}/">a gift in time: order online, pick it up in the store</a> ({esc(extras_pickup.short())} on Rakuten, read {date.fromisoformat(RATE_DAY).strftime("%B %-d")})')
    if today <= "2027-01-03":   # owner 2026-12-23: that page answers "after Christmas" now
        links.append(f'<a href="{BASE}rakuten-christmas-cash-back-2026/">' + ("after Christmas: 14 stores reported at 10% on Rakuten for December 26"
                     if today <= "2026-12-26" else "after Christmas: what 14 stores paid on Rakuten on December 26") + "</a>")
    if today <= "2026-12-31":
        s = next_terms.state()   # 2026-12-23: a later last day, or another amount, that is read before December 31 stands here too
        links.append(f'<a href="{BASE}when-does-the-rakuten-50-bonus-offer-end/">when the Rakuten {s.get("now", "$50")} bonus offer ends ({s["last"] if s and s["end"].year > 2026 else "December 31"})</a>')
    if not path and today <= "2027-03-31":   # owner 2026-12-23: the home page is the one page Google holds, and nothing there led to this one
        links.append(f'<a href="{BASE}fsa-deadline-last-day-to-order/">' + ("FSA money that expires December 31: the last day to order"
                     if today <= "2026-12-31" else "2026 FSA money in 2027: March 15 and March 31") + "</a>")
    if today <= "2027-02-14":
        links.append(f'<a href="{BASE}rakuten-valentines-day-flowers-chocolate-cash-back-2027/">Valentine\'s Day flowers (Sunday, February 14)</a>')
    if not links:
        return ""
    if not path:   # owner 2026-12-29: the page in Spanish, at the end of this line on the home page only
        links += extras_spanish.home_link(BASE)
    return f'<div class="wrap narrow"><p class="bridge"><strong>{"Dates ahead" if today <= "2026-12-26" else "Dates"}:</strong> {"; ".join(links)}.</p></div>'


GIFT_PAGES = [
    ("rakuten-ray-ban-oakley-meta-glasses-cash-back/", "Ray-Ban and Oakley Meta glasses"),
    ("rakuten-cash-back-on-airpods-ipad-apple-gifts/", "AirPods, iPad and Apple Watch"),
    ("rakuten-cash-back-on-ps5-switch-xbox-consoles/", "PS5, Switch and Xbox"),
    ("rakuten-dyson-airwrap-cash-back-which-store/", "Dyson Airwrap"),
    ("rakuten-lego-cash-back-december-4-2026/", "LEGO"),
    ("rakuten-jewelry-cash-back-kay-zales-pandora/", "jewelry (Kay, Zales, Pandora)"),
    ("rakuten-valentines-day-flowers-chocolate-cash-back-2027/", "Valentine's flowers and chocolate"),
]
GIFT_LINE_PATHS = {g for g, _ in GIFT_PAGES} | {
    "rakuten-cash-back-rates-today-by-store/", "rakuten-rate-history/", "rakuten-black-friday-cash-back-2026/",
    "rakuten-christmas-cash-back-2026/", "rakuten-cyber-monday-cash-back-2026/",
} | {f"rakuten-{s}-cash-back-how-it-works/" for s in
     ("apple", "best-buy", "target", "walmart", "gamestop", "dyson", "ulta", "sephora", "ray-ban")}


def gift_line(path):
    """Product-level gift pages (the Ray-Ban Meta mould: ChatGPT sent it 5 landings in its first week, 2026-12-04),
    linked from the store and season pages ChatGPT lands on most."""
    if path not in GIFT_LINE_PATHS:
        return ""
    links = [f'<a href="{BASE}{g}">{label}</a>' for g, label in GIFT_PAGES if g != path]
    return f'<div class="wrap narrow"><p class="bridge"><strong>Cash back on popular gifts, store by store:</strong> {"; ".join(links)}.</p></div>'


def answer_box(path):
    """One question to every reader (COO audit, 2026-12-04: the site had never heard a visitor's words). Yes/No go to
    Analytics as page_answer; No also offers a prefilled email so the reader can say what was missing. No text is
    collected by the page itself, so the privacy page's "no comment forms" stays true."""
    if not path or path.startswith(("go/", "privacy/", "cookies/", "contact/", "offers/")):
        return ""
    subj = "Missing on " + path.strip("/")
    return (f'<div class="wrap narrow"><div class="ask" data-ask="{path}"><span>Did this page answer your question?</span> '
            f'<button type="button" data-a="yes">Yes</button> <button type="button" data-a="no">No</button>'
            f'<p class="ask-no" hidden>Thanks. What were you looking for? <a href="mailto:{EMAIL}?subject={subj.replace(" ", "%20")}">'
            f'Tell us in one line</a>. It shows what is missing here; an answer is not promised.</p>'
            f'<p class="ask-yes" hidden>Thanks for telling us.</p></div></div>'
            "<script>(function(){var b=document.currentScript.previousElementSibling.querySelector('.ask');"
            "b.addEventListener('click',function(e){var a=e.target.getAttribute('data-a');if(!a)return;"
            "try{if(window.gtag)gtag('event','page_answer',{answer:a,page:b.getAttribute('data-ask')});}catch(x){}"
            "b.querySelectorAll('button').forEach(function(x){x.disabled=true;});b.querySelector('.ask-'+a).hidden=false;});})();</script>")


def referral_bridge(path):
    """One plain line inside the page body of every Rakuten page except the referral page itself: the rate and store pages
    get most visits from ChatGPT and Bing but never pointed at the page where people actually join (audit 2026-12-03).
    Since 2026-12-04 the comparison and BeFrugal pages carry the first-order line too, which also names the Capital One
    Shopping bonus page (3 of 3 ChatGPT readers pressed there on 12-02 while it had 15 links pointing at it)."""
    fetch_main = "fetch-referral-code-december-2026/"
    if "fetch" in path and path != fetch_main:
        # Four Fetch pages split "fetch referral code" (3,600 searches a month); the others point at one (review 6, 2026-12-04)
        return (f'<div class="wrap narrow"><p class="bridge">Looking for the code itself? It is on <a href="{BASE}{fetch_main}">'
                f'Fetch referral code, {next_terms.month_of("fetch-referral-code-december-2026")}</a>, with the steps to enter it before your first receipt.</p></div>')
    if path.startswith(("rakuten", "is-the-rakuten", "is-there-a-rakuten", "can-you-add-a-rakuten", "how-long-does-the-rakuten",
                        "when-does-the-rakuten")) and any(w in path for w in ("referral", "bonus", "refer-a-friend")):
        # Already-member line (COO audit WTF-1, 2026-12-04): a Rakuten bonus page reader who already has Rakuten earns us
        # nothing and gets nothing; the two other free sign-up bonuses are the next useful thing for them.
        cos, bf = _bonus("capitaloneshopping", r"\$(\d+) in rewards"), _bonus("befrugal", r"gets a \$(\d+) sign-up bonus")
        if cos and bf:
            already = (f'<div class="wrap narrow"><p class="bridge"><strong>Already on Rakuten?</strong> Its referral bonus is for new '
                    f'members only. Two other free sites still had a new-member bonus when last checked: Capital One Shopping, '
                    f'${cos} in rewards (<a href="{BASE}{COS_BONUS_PAGE}">its terms</a>), and BeFrugal, ${bf} once you earn ${bf} '
                    f'(<a href="{BASE}befrugal-sign-up-bonus-how-it-works/">its terms</a>). All of them side by side: '
                    f'<a href="{BASE}{BONUSES_PAGE}">sign-up bonuses compared</a>.</p></div>')
            if "referral" in path or path == REFERRAL_PAGE:
                return already
            return already + referral_bridge_rakuten(path)
    if "referral" in path or path in (REFERRAL_PAGE, COS_BONUS_PAGE, BONUSES_PAGE, "which-cash-back-site-pays-most-today/"):  # the hub has it near the top
        return ""
    return referral_bridge_rakuten(path) if path.startswith("rakuten") else referral_bridge_other(path)


def _bonus_today_link():
    """A link to the read-every-day Rakuten bonus page, when today's readings hold a figure for it (extras_offers.py)."""
    try:
        c = next(x for x in extras_offers.BONUS_PAGES if x["key"] == "rakuten")
        if extras_offers._program(c)[0]:
            return f' The amount as Rakuten\'s own page states it today: <a href="{BASE}{c["path"]}">{c["link"]}</a>.'
    except Exception:
        pass
    return ""


def referral_bridge_rakuten(path):
    if path.startswith("rakuten"):
        return (f'<div class="wrap narrow"><p class="bridge">New to Rakuten? A new member who joins through a member\'s referral link '
                f'can get a bonus on top of the cash back; this month\'s amount and terms are on <a href="{BASE}{REFERRAL_PAGE}">'
                f'Rakuten referral link, {next_terms.month_of(REFERRAL_PAGE)}</a>.{_bonus_today_link()} Every current sign-up bonus: <a href="{BASE}offers/">current referral offers</a>.</p>'
                f'{first_order_line()}</div>')
    return ""


def referral_bridge_other(path):
    if path.startswith(("which-cash-back-site", "befrugal", "best-cash-back", "stores-where", "capital-one-shopping")):
        line = first_order_line()
        return f'<div class="wrap narrow">{line}</div>' if line else ""
    return ""


def canonical_target(pg, pages):
    """The slug a page names in its front matter as `canonical:`, only if that page exists and is not the page itself."""
    c = str(pg.get("canonical") or "").strip().strip("/")
    if not c or c == pg["slug"]:
        return None
    if c not in {p["slug"] for p in pages}:
        raise SystemExit(f"{pg['slug']}: canonical names {c}, which is not a page")
    return c


# Owner 2026-12-22 (Claude 1's idea): search engines may show an open page's own picture (og/<page>.png, 1200 by 630) at full size beside its result.
# It stands in every open page, so _CODE leaves it out of the comparison that decides what is reported as changed. Undo: BIG_PICTURE = "".
BIG_PICTURE = '<meta name="robots" content="max-image-preview:large">'


# Owner 2026-12-22 (measured by the operator at 3:49 PM): on a phone 390 wide the menu showed three card topics, cut "Rakuten" at the edge of the screen and
# had "Offers" out of sight, and nearly everybody who comes here comes for Rakuten. From MENU_FROM on Rakuten stands first; on a phone Offers and More cash
# back stand beside it (style.css, nav.rkfirst). Pages with a running test on their join presses follow when it has been read: the Best Buy page (E098, read 12-23 in
# the morning, so its day is that day), the five join pages (E110) on December 30: the day after the day the test is read, as in TIP_FROM (a second reader, 10:20 PM: the first build of the
# read day runs at 5:05 AM, hours before the verdict, so an extended test would have gone on under another menu). Extended: move the day here as well. Ended: the day
# may be set to today right after the verdict. Undo: MENU_FROM = "9999" and MENU_LATER = {}.
MENU_FROM = "2026-12-22"
MENU_LATER = {"rakuten-best-buy-cash-back-how-it-works": "2026-12-23",
              **{s: "2026-12-29" for s in ("rakuten-referral-link-december-2026", "rakuten-sign-up-bonus-december-2026", "capital-one-shopping-referral-link-december-2026",
                                           "capital-one-shopping-sign-up-bonus", "cash-back-sign-up-bonuses-compared")}}
# Owner 2026-12-22: the two pages that menu leads to. The Rakuten hub was 54,000 pixels of links on a phone and none of them joined Rakuten: the standard
# button with the offer as read stands at its top now, the pages people join from are its first cards (RK_HUB_FIRST, order only), and among its daily pages
# the Chase one comes last. On /offers/ the box of Rakuten comes first (it was third, after Amex and Chase). Undo: RK_FIRST = False.
RK_FIRST = True
RK_HUB_FIRST = [r"rakuten-referral-link-[a-z]+-20\d\d", r"rakuten-sign-up-bonus-[a-z]+-20\d\d", "is-the-rakuten-50-bonus-real", "how-to-sign-up-for-rakuten",
                "rakuten-bonus-qualifying-purchase-what-counts", "rakuten-when-do-you-get-paid"]
# Owner 2026-12-22: "More cash back" stands third in the phone menu since 4:20 PM, and the page behind it had no way to join anything, opened with a receipt
# app and showed the comparison of the five sign-up bonuses as its 17th card. It gets the standard join block of the two other sites, and that comparison is
# its first card; the two cards read daily follow behind these (extras_offers.py puts them where DAILY_CARDS stands). Undo: MORE_FIRST = False.
MORE_FIRST = True
MORE_HUB_FIRST = ["cash-back-sign-up-bonuses-compared", r"capital-one-shopping-referral-link-[a-z]+-20\d\d", r"befrugal-referral-link-[a-z]+-20\d\d", "befrugal-vs-rakuten",
                  r"best-cash-back-site-20\d\d"]
DAILY_CARDS = "<!--daily cards-->"


def topic_menu(path):
    """The row of topics under the site's name, for the page at this path."""
    live = [(k, t) for k, t in TOPICS.items() if k in LIVE_TOPICS]
    first = date.today().isoformat() >= max(MENU_FROM, MENU_LATER.get(path.strip("/"), "")) and "rakuten" in LIVE_TOPICS
    if first:
        live.sort(key=lambda kt: kt[0] != "rakuten")   # the others keep their order
    links = ""
    for k, t in live:
        name, cls = esc(t.get("nav", t["label"])), ""
        if first and k == "more":
            name, cls = name + "<span> cash back</span>", ' class="navmore"'
        links += f'<a{cls} href="{BASE}{t["slug"]}/">{name}</a>'
    return f'<nav aria-label="Topics"{" class=" + chr(34) + "rkfirst" + chr(34) if first else ""}>{links}<a class="navoffers" href="{BASE}offers/">Offers</a></nav>'


def layout(title, description, content, path, extra_head="", noindex=False, og_type="website", image="og/default.png", canonical_to=None):
    # Owner 2026-12-18: a near-copy page can name the one page that answers its question (front matter `canonical: <slug>`),
    # so Bing and Google keep that page instead of choosing none of the copies. The page itself stays open to people.
    canonical = SITE + (canonical_to.strip("/") + "/" if canonical_to else path)
    if len(description) > 160:
        # pages built from readings: keep the search description to 160 characters, ending on a whole sentence when one fits
        cut = description[:160]
        end = max(cut.rfind(". "), cut.rfind('." '))
        description = cut[:end + 1] if end >= 70 else cut[:157].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    robots = '<meta name="robots" content="noindex">' if noindex else BIG_PICTURE
    title = short_title(title, path)
    live = [t for k, t in TOPICS.items() if k in LIVE_TOPICS]
    topic_foot = "".join(f'<li><a href="{BASE}{t["slug"]}/">{esc(t["label"])}</a></li>' for t in live)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}">
{robots}{VERIFY}
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{SITE}{image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE}{image}">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/atom+xml" title="{NAME}: Rakuten cash back rate changes" href="{BASE}feed.xml">
<link rel="alternate" type="application/rss+xml" title="{NAME}: newest pages" href="{BASE}rss.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{BASE}style.css">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site"><div class="wrap bar">
<a class="brand" href="{BASE}">{LOGO}<span>{NAME}</span></a>
{topic_menu(path)}
{extras_search.header_html(path)}
</div></header>
<main id="main">
{season_line(path)}{content}{referral_bridge(path)}{gift_line(path)}{extras_compare.store_line(path)}{"" if noindex else answer_box(path)}
</main>
<footer class="site"><div class="wrap">
<div class="fcols fcols4">
<div><a class="brand" href="{BASE}">{LOGO}<span>{NAME}</span></a>
<p>{TAGLINE}</p></div>
<div><h4>Topics</h4><ul>{topic_foot}</ul></div>
<div><h4>The site</h4><ul>
<li><a href="{BASE}about/">About</a></li>
<li><a href="{BASE}offers/">Current referral offers</a></li>
<li><a href="{BASE}fee-calculator/">Annual fee calculator</a></li>
<li><a href="{BASE}how-we-check-facts/">How we check facts</a></li>
<li><a href="{BASE}disclosure/">How we earn</a></li>
<li><a href="{BASE}privacy/">Privacy</a></li>
<li><a href="{BASE}cookies/">Cookies</a></li>
<li><a href="{BASE}contact/">Contact</a></li></ul></div>
<div><h4>Tools and data</h4><ul>
<li><a href="{BASE}my-stores/">My stores</a></li>
{extras_befrugal.footer_li(BASE)}<li><a href="{BASE}data/">Data</a></li>
<li><a href="{BASE}ai-facts/">About the data</a></li></ul></div>
</div>
<p class="legal"><strong>Disclosure:</strong> {NAME} is independent and is not a bank or card issuer. Nearly every page contains referral links. If you sign up through one, we earn points or cash from that company. It does not change what a page says, and it costs you nothing extra.</p>
<p class="legal">The content here is information only and is not financial, tax or legal advice. Offers, fees and rules change. Check the provider's own page before you decide. Opinions are ours alone and have not been reviewed or approved by any company mentioned.</p>
<p class="legal">&copy; {date.today().year} {NAME}</p>
</div></footer>
{PAGE_ANALYTICS}
</body>
</html>
"""


_ANSWER_RE = re.compile(r'(<p class="meta">.*?</p>)(.*?)(<div class="answer">(?:(?!<div).)*?</div>)', re.S)


def answer_first(text):
    """Puts the short answer straight after the date line, ahead of the disclosure line and any referral box, so the
    first thing a reader or a crawler meets is the dated fact. The disclosure still comes before the first link."""
    m = _ANSWER_RE.search(text)
    if not m or not m.group(2).strip() or len(m.group(2)) > 6000 or "<h2" in m.group(2) or "<table" in m.group(2):
        return text
    return text[:m.start()] + m.group(1) + m.group(3) + m.group(2) + text[m.end():]


def write(path, text):
    p = OUT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    if path.endswith(".html"):
        text = answer_first(text)
    p.write_text(text)


def page_md(pg):
    return (f'# {pg["title"]}\n\nSource: {SITE}{pg["slug"]}/\n' + (f'Rakuten\'s bonus read: {pg["bonus_read"]}\nOther facts checked' if pg.get("bonus_read") else f'Public offer read: {pg.get("public_read") or pg.get("checked", "")}\nOther facts checked' if pg.get("other_checked") or pg.get("public_read") else 'Facts checked')
            + f': {pg.get("other_checked") or pg.get("checked", "")}\n'
            f'Publisher: {NAME} (independent; some pages end with a disclosed referral link)\n\n{pg["body"]}\n')


def home_answers():
    """Quick answers on the home page: the questions people put to search engines and AI assistants, each with the one-line dated
    answer its own page states (that page's description, so nothing here is written twice or can drift) and a link to the page.
    Why (2026-12-04): Google holds 26 of the site's pages and declines most answer pages, but it holds and recrawls the home page;
    its AI Overviews, AI Mode and Gemini can only cite what Google has indexed. Questions and pages: research/home-answers.csv.
    A number in its third column takes that many sentences of the page's short answer in place of the description (owner 2026-12-23: two
    descriptions broke off before their second number, and the FSA page's says what its box does, not the answer). Words in its fourth
    column are the answer itself, for a question about a day to come that has no page of its own; left empty by a date, the question goes."""
    def said(page, n):
        a = page[page.index('<div class="answer">'):] if '<div class="answer">' in page else ""
        p = re.search(r"<p>(.*?)</p>", a[:a.find("</div>")], re.S)
        words = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", p.group(1)))).strip() if p else ""
        return " ".join(re.split(r'(?<=[.?!]) (?=[A-Z])', words)[:n])
    f = ROOT / "research" / "home-answers.csv"
    home = OUT / "index.html"
    if not f.exists() or "<!--quick-answers-->" not in home.read_text():
        return
    qa = []
    for row in csv.DictReader(f.open()):
        # "a|b" (2026-12-23): the first of these pages that is in content/; the question about January goes to its own page once that is live
        row["slug"] = next((s for s in row["slug"].split("|") if (ROOT / "content" / f"{s}.md").exists()), row["slug"].split("|")[-1])
        if EVENT_ENDS.get(row["slug"], "9999") < date.today().isoformat():   # owner 2026-12-23: a question about an event leaves this page with the event
            continue
        pg = OUT / row["slug"] / "index.html"
        page = pg.read_text() if pg.exists() else ""
        m = re.search(r'<meta name="description" content="([^"]*)"', page)
        n = until_tokens(row.get("sentences") or "", "home-answers.csv")
        own = row.get("answer") or ""
        answer = live_tokens(own, "home-answers.csv").strip() if own else (said(page, int(n)) if n else "") or (html.unescape(m.group(1).strip()) if m else "")
        if answer:
            qa.append((next_terms.named(until_tokens(row["question"], "home-answers.csv")), answer, row["slug"]))
    if not qa:
        return
    items = "".join(f'<div class="qa"><h3><a href="{BASE}{sl}/">{esc(q)}</a></h3><p>{esc(a)} <a href="{BASE}{sl}/">Full answer and sources</a></p></div>'
                    for q, a, sl in qa)
    block = (f'<section class="all homeqa"><div class="wrap narrow"><h2>Quick answers, read from each program\'s own pages</h2>'
             f'<p>Each line is the dated answer from its own page, where the sources and the full reading are.</p>{items}</div></section>')
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a + " Full answer: " + SITE + sl + "/"}} for q, a, sl in qa]}
    text = home.read_text().replace("<!--quick-answers-->", block, 1)
    text = text.replace("</head>", f'<script type="application/ld+json">{json.dumps(ld)}</script></head>', 1)
    home.write_text(text)


_CARD = {}


def card_text(p):
    """The line under a page's title in a list on another page: a store page's is this morning's, like its own description (owner 2026-12-23:
    99 pages showed their readers a neighbor's rate of the day somebody last typed it)."""
    if p["slug"] not in _CARD:
        _CARD[p["slug"]] = re.sub(r" The rest of the page was checked [^.]+\.$", "", page_summary(p))
    return _CARD[p["slug"]]


def qcard(p):
    t = TOPICS[p["topic"]]
    return (f'<a class="qcard" href="{BASE}{p["slug"]}/"><span class="tag">{esc(t["label"])}</span>'
            f'<strong>{esc(p["title"])}</strong><span class="desc">{esc(card_text(p))}</span>'
            f'<span class="more">Read the answer &rarr;</span></a>')


def simple_page(path, title, description, body_html):
    content = f'<div class="wrap narrow"><article class="prose"><h1>{esc(title)}</h1>{body_html}</article></div>'
    write(path + "index.html", layout(f"{title} | {NAME}", description, content, path))



CARD_PATH = "chase-sapphire-bonus-today/"


def card_offer_page():
    """Chase Sapphire welcome offers as read today by offers.py, public page against this site's referral page, with every
    earlier reading. Built from research/card-offers.csv on every build, so the date and the figures are new each day."""
    import csv
    f = ROOT / "research" / "card-offers.csv"
    if not f.exists():
        return False
    rows = list(csv.DictReader(f.open()))
    if not rows:
        return False
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    last = max(r["date"] for r in rows)
    first = min(r["date"] for r in rows)
    now = {(r["card"], r["source"]): r for r in rows if r["date"] == last}
    # Owner 2026-12-16 (the owner: no automated job opens a referral destination): the referral page is no longer read daily.
    # Where the newest day has no referral row, the newest earlier reading stands in, said with its own date.
    for _r in sorted((x for x in rows if x["source"] == "referral" and x["points"]), key=lambda x: x["date"]):
        if (_r["card"], "referral") not in now or now[(_r["card"], "referral")]["date"] != last:
            now[(_r["card"], "referral")] = _r
    def say(r):
        if not r:
            return "not read"
        t = f'{r["points"]} points'
        if r["spend"]:
            t += f' after {r["spend"]} of purchases in the first {r["months"]} months'
        if r["date"] != last:
            t += f' when last read on {long(r["date"])}'
        return t
    cards = ["Chase Sapphire Preferred", "Chase Sapphire Reserve"]
    pp, pr = now.get((cards[0], "public")), now.get((cards[0], "referral"))
    if not pp and not pr:
        return False
    def verdict(card):
        a, b = now.get((card, "public")), now.get((card, "referral"))
        if not a or not b:
            return "Only one of the two pages could be read today."
        if a["date"] != b["date"]:
            x, y = int(a["points"].replace(",", "")), int(b["points"].replace(",", ""))
            return ("The same figure as the referral page at its last reading." if x == y
                    else "Different from the referral page at its last reading.")
        x, y = int(a["points"].replace(",", "")), int(b["points"].replace(",", ""))
        return "The same on both pages." if x == y else (f"The referral page showed {y - x:,} more points." if y > x else f"The public page showed {x - y:,} more points.")
    lead = pp or pr
    res = now.get((cards[1], "public")) or now.get((cards[1], "referral"))
    # today's figures in the title: Preferred, then Reserve
    title = (f'Chase Sapphire bonus today: {lead["points"]} / {res["points"]} points' if res
             else f'Chase Sapphire Preferred bonus today: {lead["points"]} points')
    desc = (f"Read {long(last)}: Chase Sapphire Preferred showed {say(lead)}. Public page against a referral page, both cards, with every earlier reading.")
    answer = (f"On {long(last)}, Chase's public page for the Sapphire Preferred showed {say(pp)}, and a refer-a-friend page showed {say(pr)}. "
              f"{verdict(cards[0])} For the Sapphire Reserve the public page showed {say(now.get((cards[1], 'public')))} and the referral page showed {say(now.get((cards[1], 'referral')))}.")
    table = "".join(f"<tr><td>{esc(c)}</td><td>{esc(say(now.get((c, 'public'))))}</td><td>{esc(say(now.get((c, 'referral'))))}</td><td>{esc(verdict(c))}</td></tr>" for c in cards)
    days = sorted({r["date"] for r in rows}, reverse=True)
    by = {(r["date"], r["card"], r["source"]): r["points"] for r in rows}
    hist = "".join(f"<tr><td>{long(d)}</td>" + "".join(f"<td>{esc(by.get((d, c, s), 'not read'))}</td>" for c in cards for s in ("public", "referral")) + "</tr>" for d in days[:60])
    # Owner 2026-12-17: a figure changed only when two actual readings of the same page differ. Since Dec 17 the referral
    # page is no longer read (the owner, 12-16), and a day with no reading had counted as a change.
    changed = []
    for c in cards:
        for s in ("public", "referral"):
            seq = [by[(d, c, s)] for d in sorted(days) if (d, c, s) in by]
            dts = [d for d in sorted(days) if (d, c, s) in by]
            changed += [dts[i + 1] for i in range(len(seq) - 1) if seq[i] != seq[i + 1]]
    changed.sort(reverse=True)
    change_line = (f"The figures last changed on {long(changed[0])}." if changed else
                   f"No figure has changed since the first reading on {long(first)}.")
    faq = [("What is the Chase Sapphire Preferred welcome bonus today?", f"On {long(last)}, Chase's public page showed {say(pp)}."),
           ("Is the Chase Sapphire referral bonus higher than the public offer?", f"On {long(last)}: {verdict(cards[0]).lower()} Public: {say(pp)}. Referral: {say(pr)}."),
           ("What is the Chase Sapphire Reserve welcome bonus today?", f"On {long(last)}, Chase's public page showed {say(now.get((cards[1], 'public')))}.")]
    body = f"""
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>
{mini_cta(["chase"])}
<p>This page is information, not financial advice. Chase can show a different offer to different people, in a branch or after you sign in; the page you apply on is the one that counts. The button is this site's refer-a-friend link, and the person who runs this site earns Chase points if you are approved through it.</p>
<h2>Both cards, read {long(last)}</h2>
<div class="tablewrap"><table><thead><tr><th>Card</th><th>Chase's public page</th><th>Refer-a-friend page</th><th>Difference</th></tr></thead><tbody>{table}</tbody></table></div>
<p>{esc(change_line)}</p>
<h2>Every reading</h2>
<div class="tablewrap"><table><thead><tr><th>Read on</th><th>Preferred, public</th><th>Preferred, referral</th><th>Reserve, public</th><th>Reserve, referral</th></tr></thead><tbody>{hist}</tbody></table></div>
<p>Figures are bonus points. A day is missing when a page could not be read.</p>
<h2>How this is read</h2>
<p>Once a day a script opens Chase's public pages for the two cards and the refer-a-friend page this site links to, and records the welcome offer sentence from each. Nothing is typed in or estimated. Annual fees, eligibility and what counts as spending are on these pages: <a href="{BASE}chase-sapphire-referral-vs-public-offer/">referral against public offer</a>, <a href="{BASE}chase-sapphire-bonus-eligibility-2026/">who can get the bonus</a>, <a href="{BASE}chase-sapphire-welcome-bonus-spending-requirement/">the spending requirement</a>.</p>
<h2>Questions</h2>
{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="nofollow" href="https://creditcards.chase.com/rewards-credit-cards/sapphire/preferred">Chase: Sapphire Preferred</a></li><li><a rel="nofollow" href="https://creditcards.chase.com/rewards-credit-cards/sapphire/reserve">Chase: Sapphire Reserve</a></li><li>Chase refer-a-friend page (the button above)</li></ul>
{cta_html(["chase"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": first, "mainEntityOfPage": SITE + CARD_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = gen_ld(ld, "chase") + [dataset_ld("Chase Sapphire welcome offers, read daily", desc, CARD_PATH, "card-offers.csv", first, last)]
    body = body.replace("<h2>Sources</h2>", data_note_html("card-offers.csv", "date, card, source, points, spend, months") + "<h2>Sources</h2>", 1)
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}chase-sapphire/">Chase Sapphire</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Offers read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(CARD_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, CARD_PATH,
                                           "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                           + f'<link rel="alternate" type="text/markdown" href="{BASE}{CARD_PATH}index.md">', og_type="article"))
    write(CARD_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{CARD_PATH}\nOffers read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
          f"{answer}\n\n{change_line}\n\n" + "\n".join(f"- {c}: public {say(now.get((c, 'public')))}; referral {say(now.get((c, 'referral')))}. {verdict(c)}" for c in cards) + "\n")
    return title, desc


# Generated store pages only: Google was asked not to index them (E015, E022, Traffic Rounds 1-2).
# The owner, 2026-12-07 11:15 AM: "unhide the store pages from Google now, don't wait". Every store page is open to Google again,
# so Gemini and AI Overviews can use them as ChatGPT, Claude, Perplexity and Copilot already do. Set it back to the meta tag to close them.
GOOGLE_NOINDEX = '<meta name="googlebot" content="noindex">'
# The owner, 2026-12-08 12:05 PM ("yes you need to execute now"): Google indexes 26 of 590 pages and held back 143 it read, with
# about 300 near-copy generated pages diluting the site. Generated store pages (Rakuten store, which-site-pays-most-at, BeFrugal)
# that no one reached in GA are closed to Google again; pages with a visit, protected pages and hand-written pages stay open.
# Bing, ChatGPT, Claude and Perplexity still read every page. To reopen: set this back to ''.


# E022 (2026-12-04): 25 generated store pages with no landing in GA over Nov 6 - Dec 3 and open to Google. Google is asked
# not to index them, as E015 did, so its crawl goes to the pages people land on; Bing and the AI readers keep them. Read 12-18.
# Outside review, Traffic Rounds 1-2 (2026-12-06; owner did it the same evening on the owner's "do now"): Google indexes 26 of ~580
# pages. The sitemap lists only pages people reached (research/google-keep.txt, from GA), hubs and trust pages, protected pages,
# referral and sign-up-bonus pages, and pages added in the last 7 days; a generated store page nobody reached is closed to Google.
def _keep_list():
    try:
        return {l.strip().strip("/") for l in (ROOT / "research" / "google-keep.txt").read_text().splitlines() if l.strip() and not l.startswith("#")}
    except Exception:
        return None   # no list: nothing is trimmed
GOOGLE_KEEP = _keep_list()
class _Protected:
    """The protected pages, asked by address; known as fingerprints, so the cloud's build answers the same (see _build_lists)."""
    def __contains__(self, slug):
        return fingerprint(slug) in (BUILD_LISTS or {}).get("titles", {})
PROTECTED_SLUGS = _Protected()
def google_keep(slug):
    s = slug.strip("/")
    return GOOGLE_KEEP is None or s in GOOGLE_KEEP or s in PROTECTED_SLUGS or s in GOOGLE_OPEN
# Owner 2026-12-28: pages rewritten for something that is about to be asked. The list of opened pages cannot know them yet, and a page closed to Google stands
# neither in the sitemap nor in the addresses handed to Bing one by one (bing-submit.py). Out again when nobody has opened them by March 1. Undo: empty this set.
GOOGLE_OPEN = {"rakuten-sofi-400-december-30-2026", "rakuten-sign-up-bonus-january-2027", "rakuten-turbotax-cash-back-how-it-works", "sign-up-bonus-no-bank-account-no-credit-check",
               "card-credits-checklist-2027", "trip-cash-back-hotel-car-tours", "bono-de-rakuten-50-dolares"}
# Owner 2026-12-21 (the owner's order for every project, passed on by the operator: prune thin pages Google does not index): every page with
# "referral" or "sign-up-bonus" in its address was let off the 28-day test below, so these near-copies stayed open to Google. Nobody
# opened them from Nov 23 to Dec 20 (Google Analytics, any view), no assistant named them in our readings, and Google showed each under
# 10 times. Closed to Google only: Bing, ChatGPT and the others still read them, and no page is deleted. One main page per program stays
# open. Undo: empty this set.
GOOGLE_CLOSED_1221 = set("""befrugal-referral-link-vs-signing-up-directly befrugal-sign-up-bonus-how-it-works befrugal-sign-up-bonus-today
can-you-add-a-rakuten-referral-after-signing-up capital-one-shopping-referral-bonus-not-showing chase-checking-referral-link-vs-opening-directly
chase-sapphire-reserve-credits-real-value does-fetch-have-a-sign-up-bonus fetch-referral-bonus-today fetch-referral-code-how-it-works
fetch-referral-code-vs-signing-up-directly hawaii-trip-which-card-pays-for-itself hyatt-hotels-hawaii-points-cost
rakuten-referral-bonus-not-showing-ineligible rakuten-referral-link-vs-signing-up-directly rakuten-sign-up-bonus-without-the-extension""".split())
# Owner 2026-12-23: a page added from December 24 through 28 stays closed to Googlebot until a person has opened it (then google-keep.txt names it) or until December 29,
# because Google is looking at the trimmed site again in these days; without this line a new page of content/ would be open to it for its first week. Bing and the
# assistants read it from the first minute. Undo: empty this set.
GOOGLE_LATER = {"promo-code-or-cash-back", "amex-cards-with-no-annual-fee", "browser-extensions-that-pay-new-users"}   # not the New Year's sale page: its days are over on January 2, it cannot wait (2026-12-26)
GOOGLE_DROP_E022 = {"rakuten-" + s + "-cash-back-how-it-works" for s in (
    "1-800-contacts", "1-800-petmeds", "aliexpress", "backcountry", "blue-apron", "bluemercury", "bobbi-brown", "brilliant-earth", "cabelas", "casper", "champs-sports", "clinique", "crate-and-barrel", "dermstore", "e-l-f-cosmetics", "estee-lauder", "eyebuydirect", "glossier", "golf-galaxy", "grubhub", "hey-dude", "hoka", "hollister", "iherb", "jd-sports")}


# Pulse 2026-12-06 9 AM: the handbags and accessories daily page surged (5 views, 2 people, the day's first presses), so
# these four released brand pages of that category, which had no link to it, carry the category line the hand-written
# store pages already carry. Named pages only: not a template change.
CAT_LINE_PAGES = {"rakuten-" + s + "-cash-back-how-it-works" for s in ("michael-kors", "tory-burch", "oakley", "sunglass-hut")}


def cat_line(slug):
    if slug not in CAT_LINE_PAGES:
        return ""
    by_slug, _ = _store_cats()
    c = next((c for c in CATEGORIES if c["cat"] == by_slug.get(slug)), None)
    if not c:
        return ""
    return (f'<p class="bykind">Every one of the {esc(c["phrase"])} we read, sorted by today\'s rate: '
            f'<a href="{BASE}{c["path"]}">Highest Rakuten cash back at {esc(c["phrase"])} today</a>.</p>')


def store_page(slug):
    """One released store's page, from its readings in research/rakuten-rates.csv and nothing else: today's rate, where it
    stands among our readings, every reading, and three answers worked out from them. Rebuilt on every build."""
    g = GENERATED[slug]
    store, h = g["store"], STORE_HISTORY.get(g["key"], [])
    if not h:
        return False
    path = slug + "/"
    nice = lambda d: date.fromisoformat(d).strftime("%b %-d")
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    shown = lambda r: "no cash back" if r == "None" else _say(r) + " cash back"
    (first, _), (last, rate), n = h[0], h[-1], len(h)
    low = "none" if rate == "None" else _say(rate)
    rates_seen = {r for _, r in h}
    st = standing(g["key"])
    if n == 1:
        stand = "That is our first reading of this store."
    elif rates_seen == {"None"}:
        stand = f"It showed no cash back on all {n} days we read it since {nice(first)}."
    elif len(rates_seen) == 1:
        stand = f"It showed the same headline rate on all {n} days we read it since {nice(first)}."
    elif st:
        stand = st[1]
    else:
        stand = f"Our {n} daily readings since {nice(first)} are in the table below."
    run = n - 1
    while run > 0 and h[run - 1][1] == rate:
        run -= 1
    changes = sum(1 for i in range(1, n) if h[i][1] != h[i - 1][1])
    nums = [_pct(r) for _, r in h]
    title = f"Rakuten {store} cash back today: {low}"
    desc = (f"Rakuten's page for {store} showed {shown(rate)} on {long(last)}. Every daily reading since {nice(first)}, "
            f"with the highest and the lowest.")
    terms = STORE_TERMS.get(store)
    terms_note = (f" Rakuten's terms on that page, read {long(terms[0])}, say {terms[1]}." if terms and rate != "None" else "")
    what_for = top_for(store, rate, last)
    answer = f"On {long(last)}, Rakuten's page for {store} showed {shown(rate)}.{' ' + what_for if what_for else ''}{terms_note} {stand} {bf_sentence(store, last)}".strip() + cos_sentence(store, last)
    reported = big_deal_note(store).strip()   # a paragraph of its own under the answer, see store_today()
    terms_html = ""
    if terms:
        terms_html = (f"<h2>What Rakuten's page says does not earn cash back at {esc(store)}</h2>"
                      f"<p>Read from the terms on Rakuten's page for {esc(store)} on {long(terms[0])} and restated here in plain words. "
                      f"Terms change, so the list on Rakuten's page when you activate is the one that applies. "
                      f'<a href="{BASE}rakuten-exclusions-by-store/">Exclusions at every store we have read</a>.</p>'
                      f"<ul>{''.join(f'<li>{esc(x)}</li>' for x in terms[2])}</ul>")
    trs = ""
    for i in range(n - 1, -1, -1):
        d, r = h[i]
        note = "first reading" if i == 0 else ("same as the day before" if r == h[i - 1][1] else f"was {'none' if h[i - 1][1] == 'None' else _say(h[i - 1][1])}")
        trs += f"<tr><td>{long(d)}</td><td>{esc(r)}</td><td>{esc(note)}</td></tr>"
    if len(rates_seen) == 1:
        a_high = (f"{'Our one reading, on ' + long(first) + ',' if n == 1 else f'Every one of our {n} daily readings since {long(first)}'} "
                  f"showed {shown(rate)}, so there is no higher or lower reading to compare.")
    elif all(x is not None for x in nums):
        hi_d, hi_r = [(d, r) for (d, r), x in zip(h, nums) if x == max(nums)][-1]
        lo_d, lo_r = [(d, r) for (d, r), x in zip(h, nums) if x == min(nums)][-1]
        a_high = (f"The highest of our {n} daily reading{'' if n == 1 else 's'} since {long(first)} is {shown(hi_r)}, last seen {long(hi_d)}. "
                  + (f"The lowest is {shown(lo_r)}, last seen {long(lo_d)}." if max(nums) != min(nums) else "It showed nothing lower in that time."))
    else:
        seen = []
        for _, r in h:
            if r not in seen:
                seen.append(r)
        a_high = (f"Our {n} daily reading{'' if n == 1 else 's'} since {long(first)} showed {', then '.join(shown(r) for r in seen)}. "
                  f"A dollar amount and a percentage cannot be ranked against each other, so no highest is given.")
    a_change = (f"In {n} daily reading{'' if n == 1 else 's'} since {long(first)}, the headline changed {changes} time{'' if changes == 1 else 's'}. "
                + (f"It has shown {shown(rate)} on every reading." if run == 0 else f"It has shown {shown(rate)} since {long(h[run][0])}."))
    faq = [(f"What is the Rakuten cash back rate at {store} today?", answer),
           (f"What is the highest Rakuten rate {store} has shown?", a_high),
           (f"How often does the Rakuten rate at {store} change?", a_change)]
    if terms:
        faq.append((f"What is excluded from Rakuten cash back at {store}?",
                    f"As read on {long(terms[0])} from the terms on Rakuten's page for {store}: " + " ".join(terms[2])))
    src = f"https://www.rakuten.com/{g['addr']}"
    if rate == "None":
        how = (f"<p>While Rakuten's page for {esc(store)} shows no cash back, there is nothing to activate there. If a rate appears, it will be in the "
               f"table above after the next morning reading. The store's page on Rakuten is the one that counts, so look at it before you buy.</p>")
    else:
        cat = ('The headline says "up to", so it is the top rate and some categories earn less.' if rate.startswith("Up to")
               else "The headline is a single figure, but Rakuten can list a different rate for some categories.")
        how = (f"<ul><li><strong>Activate first.</strong> Start from {esc(store)}'s page on Rakuten before you buy, then check out in the same visit. "
               f'The steps are on <a href="{BASE}how-does-rakuten-work-step-by-step/">how Rakuten works, step by step</a>.</li>'
               f"<li><strong>The rate can differ by category.</strong> {cat} Our daily history records the headline only.</li>"
               f"<li><strong>The store's page on Rakuten is the one that counts.</strong> We read it once a day and a rate can change within a day, "
               f"so the rate shown there when you activate is the one that applies.</li></ul>")
    body = f"""
<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up through it. <a href="{BASE}disclosure/">How we earn</a>.</p>
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p>{f"<p>{esc(reported)}</p>" if reported else ""}</div>
{mini_cta(["rakuten"], store=(store, rate, last))}
{alert_box(store, rate)}
<p>This page is information, not financial advice. It is built from our own daily readings of the headline rate on Rakuten's page for {esc(store)} and {"on the terms on that page read on the day stated below" if terms else "says nothing else about the store"}. "Highest" and "lowest" mean among those readings, the first of which was {long(first)}.</p>
{terms_html}<h2>Every reading of {esc(store)}</h2>
{extras_data.chart_html(h)}
<div class="tablewrap"><table><thead><tr><th>Day read</th><th>Headline rate</th><th>Change</th></tr></thead><tbody>{trs}</tbody></table></div>
<p>"None" means the page showed no cash back that day. A day is missing when the page could not be read. Today's rate at every store is on <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>, and <a href="{BASE}{HILO_PATH}">stores at their highest rate today</a> shows where each one stands. The full file is on <a href="{BASE}rakuten-rate-history/">the rate history page</a>.</p>
{bf_table_html(store, rate, last)}<h2>How to get it</h2>
{how}
<h2>Quick answers</h2>
{"".join(f"<p><strong>{esc(q)}</strong><br>{esc(a)}</p>" for q, a in faq)}
{cat_line(slug)}<h2>Sources</h2>
<ul><li><a rel="noopener" target="_blank" href="{src}">Rakuten: {esc(store)} store page (read daily)</a></li><li><a href="{BASE}data/rakuten-rates.csv">Our readings: rakuten-rates.csv</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": min(g["released"], last), "mainEntityOfPage": SITE + path,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE},
              {"@type": "ListItem", "position": 2, "name": TOPICS["rakuten"]["label"], "item": SITE + TOPICS["rakuten"]["slug"] + "/"},
              {"@type": "ListItem", "position": 3, "name": title, "item": SITE + path}]},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = gen_ld(ld, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Rates read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    content = extras_search.watch_hook(content)
    write(path + "index.html", layout(f"{title} | {NAME}", desc, content, path,
                                      "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                      + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">'
                                      + ('' if terms and slug not in GOOGLE_DROP_E022 and google_keep(slug) else GOOGLE_NOINDEX),   # open to Google only with exclusions read and a visit in GA (2026-12-06)
                                       og_type="article"))
    md_text = (f"# {title}\n\nSource: {SITE}{path}\nRates read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
               f"{answer}\n\n{reported + chr(10) * 2 if reported else str()}## Every reading of {store}\n\n| Day read | Headline rate |\n|---|---|\n"
               + "\n".join(f"| {d} | {r} |" for d, r in reversed(h))
               + (f"\n\n## What Rakuten's page says does not earn cash back at {store}\n\nRead {terms[0]}.\n\n" + "\n".join("- " + x for x in terms[2]) if terms else "")
               + "\n\n## Quick answers\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq)
               + f"\n\n## Sources\n\n- Rakuten: {store} store page (read daily): {src}\n- Our readings: {SITE}data/rakuten-rates.csv\n")
    write(path + "index.md", md_text)
    return title, desc, last, md_text


SALE_PATH = "is-rakuten-having-a-sale-today/"


def triple_list(last, head):
    """(path, day its list was read) for this month's hand-read Triple Cash Back page, only on a day Rakuten's own heading
    says Triple Cash Back and only while that page's reading is at most 3 days from `last`; otherwise None, so the link
    goes away by itself when the event ends or the list goes stale (owner, 2026-12-19, with E101)."""
    if not re.search(r"\btriple cash back\b", head or "", re.I):
        return None
    d = date.fromisoformat(last)
    slug = f"rakuten-triple-cash-back-{d.strftime('%B').lower()}-{d.year}"
    f = ROOT / "content" / f"{slug}.md"
    if not f.exists():
        return None
    m = re.search(r"(?m)^checked: (\d{4}-\d\d-\d\d)$", f.read_text())
    if not m or abs((d - date.fromisoformat(m.group(1))).days) > 3:
        return None
    return slug + "/", m.group(1)


EVENT_OVER_DAYS = 4   # how long the page says that an event has just ended; 0 takes the section away


def event_over(ev, last):
    """For the first days after Rakuten's heading stops saying double or triple cash back: is it over, and what did the stores that went up for
    it pay afterwards? Counted from our own two files on every build: the stores whose rate rose on the event's first morning, against the
    newest reading (owner review 2026-12-22). None when an event is running, none ended in the last days, or the mornings needed were not read.
    Returns (question, answer, rows) with rows = [(store, before, in the event, now)], the ones still above their earlier rate first."""
    named = lambda d: re.search(r"\b(?:double|triple) cash back\b", ev[d]["headline"], re.I)
    days = [d for d in sorted(ev) if d <= last]
    if not days or named(days[-1]):
        return None
    end = next((d for d in reversed(days) if named(d)), None)
    if not end or (date.fromisoformat(last) - date.fromisoformat(end)).days > EVENT_OVER_DAYS:
        return None
    run = [end]
    for d in reversed(days[:days.index(end)]):
        if not named(d) or (date.fromisoformat(run[-1]) - date.fromisoformat(d)).days != 1:
            break
        run.append(d)
    start = run[-1]
    eve = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    after = next(d for d in days if d > end)
    rows = []
    for name, h in RATE_HIST.items():
        v = [_pct(h[d]) if d in h else None for d in (eve, start, end, last)]
        if None not in v and v[1] > v[0]:
            rows.append((name, h[eve], h[start], h[last], v[3] > v[0]))
    if len(rows) < 8:
        return None
    rows.sort(key=lambda r: (not r[4], -(_pct(r[3]) or 0), r[0].lower()))
    up = [r for r in rows if r[4]]
    kind = "Triple Cash Back" if re.search("triple", ev[end]["headline"], re.I) else "Double Cash Back"
    short = lambda d: date.fromisoformat(d).strftime("%B %-d")
    ran = f"on {short(end)}" if start == end else f"from {short(start)} to {short(end)}"
    a = (f"Yes, going by Rakuten's promotions page: its heading named {kind} at this site's readings {ran}, and on {short(after)} it read "
         f'"{ev[after]["headline"]}". Of the {len(rows)} stores this site reads whose rate went up on {short(start)}, {len(rows) - len(up)} were back at '
         f"their earlier rate or lower on {short(last)}" + (f", and {len(up)} still paid more: " + ", ".join(f"{r[0]} ({_plain_rate(r[3])})" for r in up[:6])
                                                          + (f" and {len(up) - 6} more" if len(up) > 6 else "") if up else "") + ".")
    return f"Is Rakuten's {kind} over?", a, [r[:4] for r in rows], (eve, start, last)


def sale_today_page():
    """Whether Rakuten states a sitewide event today, as read by events.py from Rakuten's public promotions page, with how
    many tracked stores are at 10% and 15% or more against the previous readings. Built from research/rakuten-events.csv
    and research/rakuten-rates.csv on every build. Only what the readings show; no forecast."""
    import csv
    f = ROOT / "research" / "rakuten-events.csv"
    if not f.exists():
        return False
    ev = {r["date"]: r for r in csv.DictReader(f.open()) if r.get("headline")}
    if not ev:
        return False
    long = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    # tracked stores at 10% or more and at 15% or more, for every day in the rates file
    per = {}
    try:
        for r in csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")):
            c = per.setdefault(r["date"], [0, 0, 0])
            p = _pct(r["rate"]) or 0.0
            c[0] += p >= 10
            c[1] += p >= 15
            c[2] += 1
    except Exception:
        pass
    last, first = max(ev), min(ev)
    e = ev[last]
    head, stores, ends = e["headline"], e.get("stores_stated", ""), e.get("ends", "")
    share = lambda k, n: f"{round(100 * k / n)}%"
    rate_named = re.search(r"\d+(?:\.\d+)?%|\b(?:double|triple)\b", head, re.I)
    if rate_named:
        named_double = re.search(r"\b(?:double|triple)\b", head, re.I)
        s1 = ((f'Yes: on {long(last)}, ' if named_double else f'On {long(last)}, ') + f'Rakuten\'s own promotions page is headed "{head}"'
              + (f' and counts "{stores}"' if stores else "")
              + (f", with an end date of {long(ends)}." if ends else ", with no end date stated.")
              + ("" if named_double else " The heading does not use the words double cash back."))
    else:
        s1 = (f'On {long(last)}, Rakuten\'s own promotions page names no cash back rate in its first heading, which reads "{head}"'
              + (f", with an end date of {long(ends)}." if ends else "."))
    today = per.get(last)
    before = [d for d in sorted(per) if d < last][-7:]
    if today:
        n10, n15, n = today
        s2 = (f"Of the {n} stores this site read that morning, {n10} ({share(n10, n)}) showed 10% cash back or more "
              f"and {n15} ({share(n15, n)}) showed 15% or more")
        if before:
            a10 = sum(per[d][0] / per[d][2] for d in before) / len(before)
            a15 = sum(per[d][1] / per[d][2] for d in before) / len(before)
            k = len(before)
            s2 += (f", against an average of {round(100 * a10)}% and {round(100 * a15)}% of stores read over the previous "
                   f"{k} reading{'' if k == 1 else 's'}.")
        else:
            s2 += "; there is no earlier reading to compare yet."
        count_line = f"{n10} of {n} stores read showed 10% or more and {n15} showed 15% or more."
    else:
        s2 = "Store rates were not read that morning, so there is no count of stores at 10% or 15% for the day."
        count_line = "Store rates were not read that morning."
    # What changed for a shopper that morning, first: the Big Deal Reveal store Rakuten's blog named for the day (with the
    # rate this site read) and the stores whose rate rose since the reading before. Owner review 2026-12-03 (E008).
    lead, lead_desc, reveal = "", "", None
    try:
        _rf = extras_reveal.facts(extras_reveal._b())
        if _rf and _rf.get("live") and _rf.get("day") == last and _rf.get("rate") not in (None, "None"):
            reveal = _rf
    except Exception:
        reveal = None
    _rc = [c for c in _rate_changes() if c["day"] == last]
    rose = _rc[0]["rose"] if _rc else []
    if reveal:
        lead = (f"Rakuten's sale named for today is its Big Deal Reveal: the store for {long(last)} is {reveal['store']}, and its Rakuten page "
                f"showed {_say(reveal['rate'])} cash back at this site's morning reading ({reveal['announced']} announced on Rakuten's blog). ")
        lead_desc = f"{reveal['store']} at {_say(reveal['rate'])} (Big Deal Reveal). "
    if _rc:
        if rose:
            lead += (f"{_stores(len(rose)).capitalize()} showed a higher rate than the day before: "
                     + ", ".join(f"{x[1]} ({_say(x[2])} to {_say(x[3])})" for x in rose[:4])
                     + (f" and {len(rose) - 4} more" if len(rose) > 4 else "") + ". ")
            lead_desc += f"{len(rose)} rates up. "
        else:
            lead += "No store this site reads showed a higher rate than the day before. "
    answer = lead + s1 + " " + s2
    # dated with the year every day, in the words assistants search with ("Rakuten sale December 6 2026"; Claude's own query, 12-06 AI desk)
    title = (f"Is Rakuten having a sale today? Rakuten sale {long(last)}: {reveal['store']} at {_say(reveal['rate'])}"
             if reveal else f"Is Rakuten having a sale today? Rakuten sale {long(last)}: {head}")
    desc = f'Read {long(last)}: {lead_desc}Rakuten\'s promotions page is headed "{head}". {count_line}'
    if len(desc) > 165:
        desc = f'Read {long(last)}: {lead_desc}{count_line}'
    # every day read, newest first
    days = sorted(set(per) | set(ev), reverse=True)
    def cell(d, i):
        return f"{per[d][i]} of {per[d][2]}" if d in per else "not read"
    hist = "".join(
        f"<tr><td>{long(d)}</td><td>{esc(ev[d]['headline']) if d in ev else 'not read'}</td>"
        f"<td>{esc(ev[d].get('stores_stated') or 'none stated') if d in ev else 'not read'}</td>"
        f"<td>{esc(long(ev[d]['ends']) if ev[d].get('ends') else 'none stated') if d in ev else 'not read'}</td>"
        f"<td>{cell(d, 0)}</td><td>{cell(d, 1)}</td></tr>" for d in days[:90])
    # what the readings show so far: the days with the largest share of stores at each level, and headline changes
    def peak(i):
        d = max(per, key=lambda x: (per[x][i] / per[x][2], x))
        return f"{long(d)} ({per[d][i]} of {per[d][2]} stores read)"
    evdays = sorted(ev)
    changes = [d for a, d in zip(evdays, evdays[1:]) if ev[d]["headline"] != ev[a]["headline"]]
    if changes:
        head_line = (f"The promotions page headline last changed on {long(changes[-1])}, "
                     f'from "{ev[evdays[evdays.index(changes[-1]) - 1]]["headline"]}" to "{ev[changes[-1]]["headline"]}".')
    elif len(evdays) > 1:
        head_line = f'The promotions page headline has read "{head}" on every reading since {long(first)}.'
    else:
        head_line = f"The promotions page was first read on {long(first)}, so there is no earlier headline to compare yet."
    if per:
        rfirst = min(per)
        peak_line = (f"In store readings going back to {long(rfirst)}, the day with the largest share of stores at 15% or more was "
                     f"{peak(1)}, and at 10% or more it was {peak(0)}.")
    else:
        peak_line = ""
    next_line = (f"Rakuten's promotions page gave no date for a coming event on {long(last)}, and this page does not forecast one. "
                 + (peak_line or head_line))
    # sale events Rakuten's own blog names with dates, each row read on the day in its "read" column; rendered as stated
    named, named_html, named_md = [], "", ""
    try:
        named = sorted((r for r in csv.DictReader((ROOT / "research" / "rakuten-named-events.csv").open())
                        if r.get("event") and r.get("source") and all(re.fullmatch(r"\d{4}-\d\d-\d\d", r.get(k) or "") for k in ("starts", "ends", "read"))),
                       key=lambda r: r["starts"])
    except Exception:
        named = []
    # an event Rakuten's blog has announced that is running now or starts within 7 days: stated, with its source, not forecast
    announced = ""
    try:
        from datetime import timedelta as _td
        _lim = (date.fromisoformat(last) + _td(days=7)).isoformat()
        _cur = [r for r in named if r["ends"] >= last and r["starts"] <= _lim]
        if _cur:
            r = _cur[0]
            announced = (f'<p class="announced"><strong>Announced by Rakuten:</strong> its blog, read {long(r["read"])}, names '
                         f'"{esc(r["event"])}" for {long(r["starts"])} to {long(r["ends"])}. {esc(r.get("stated", ""))} '
                         f'<a rel="nofollow" href="{esc(r["source"])}">Rakuten blog post</a>. The dates and wording are Rakuten\'s.'
                         + (f' <a href="{BASE}rakuten-holiday-big-deal-reveal-part-2-2026/">The five brands, day by day</a>.' if "Part 2" in r["event"] else "") + '</p>')
    except Exception:
        announced = ""
    if named:
        yr = sorted({r["starts"][:4] for r in named})[-1]
        named = [r for r in named if r["starts"][:4] == yr]
        named_html = (f'<h2>Named Rakuten sale events in {yr}, as stated by Rakuten</h2><p>These are the events that Rakuten\'s own blog names with '
                      f'dates in {yr} as read on the day shown in each row. The dates and the cash back wording are Rakuten\'s, from the post linked in each '
                      'row; this site did not read store rates on those days unless the day is in the table above. A coming event appears only when Rakuten has announced it; nothing here is a forecast '
                      'by this site.</p><div class="tablewrap"><table><thead><tr><th>Event name</th><th>Dates stated</th>'
                      '<th>What Rakuten stated</th><th>Source</th><th>Read on</th></tr></thead><tbody>'
                      + "".join(f"<tr><td>{esc(r['event'])}</td><td>{long(r['starts'])} to {long(r['ends'])}</td><td>{esc(r.get('stated', ''))}</td>"
                                f'<td><a rel="nofollow" href="{esc(r["source"])}">Rakuten blog post</a></td><td>{long(r["read"])}</td></tr>' for r in named)
                      + "</tbody></table></div>")
        named_md = (f"## Named Rakuten sale events in {yr}, as stated by Rakuten\n\n"
                    + "\n".join(f"- {r['event']}: {r['starts']} to {r['ends']}. {r.get('stated', '')} Source: {r['source']} (read {r['read']})." for r in named)
                    + "\n\n")
    faq = ([("Is Rakuten having a sale today?", answer)] if lead else []) + [(f"Is there a Rakuten sale on {long(last)}?", (lead + s1) if lead else s1),("Is Rakuten having a double cash back or 15% cash back sale today?", f"{s1} {count_line}"),
           ("How many stores are at 10% cash back or more on Rakuten today?", s2 if today else count_line),
           ("When is the next Rakuten Big Give Week or double cash back sale?", next_line)]
    # A raised-rate day another site has reported (owner 12-22): who says so, what our readings showed on the same report's earlier days,
    # each store's rate now. Gone by itself after the day. Undo: empty research/rakuten-reported-days.csv.
    rep_html, rep_md, rep_faq = extras_reported.block()
    if rep_faq:
        faq = faq[:2] + rep_faq + faq[2:]
    # The first days after an event ended: is it over, and what do its stores pay now (event_over above).
    over, over_html, over_md = event_over(ev, last), "", ""
    if over:
        q_, a_, rows_, (d0, d1, d2) = over
        sh = lambda d: date.fromisoformat(d).strftime("%B %-d")
        faq = faq[:1] + [(q_, a_)] + faq[1:]
        over_html = (f'<h2>{esc(q_)}</h2><p>{esc(a_)} An order counts at the rate the store\'s Rakuten page shows when you activate, not at the rate of the day before.</p>'
                     f'<div class="tablewrap"><table><thead><tr><th>Store</th><th>{sh(d0)}, before</th><th>{sh(d1)}, first day</th><th>{sh(d2)}</th></tr></thead><tbody>'
                     + "".join(f"<tr><td>{esc(s)}</td><td>{esc(x)}</td><td>{esc(y)}</td><td>{esc(z)}</td></tr>" for s, x, y, z in rows_)
                     + "</tbody></table></div>")
        over_md = (f"## {q_}\n\n{a_}\n\n| Store | {sh(d0)}, before | {sh(d1)}, first day | {sh(d2)} |\n|---|---|---|---|\n"
                   + "\n".join(f"| {s} | {x} | {y} | {z} |" for s, x, y, z in rows_) + "\n\n")
    # On a Triple Cash Back day, the stores and rates Rakuten listed are one press away, with the day that list was read.
    tl = triple_list(last, head)
    stores_html = (f'<p><strong>Which stores:</strong> <a href="{BASE}{tl[0]}">the stores in Rakuten\'s Triple Cash Back and each one\'s rate</a>, '
                   f'read from Rakuten\'s promotions page on {long(tl[1])}.</p>' if tl else "")
    stores_md = f"Which stores are in Rakuten's Triple Cash Back and each one's rate (read {long(tl[1])}): {SITE}{tl[0]}\n\n" if tl else ""
    body = f"""
<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>
{stores_html}
<p class="scope">This page is about Rakuten in the US (rakuten.com cash back), read on {long(last)}. Rakuten Ichiba in Japan (rakuten.co.jp) runs its own sales, such as the Rakuten Super Sale; this site does not read those.</p>
{announced}
{rep_html}
{mini_cta(["rakuten"])}{extras_joined.line(BASE)}
{over_html}
<p>This page is information, not financial advice. The headline is quoted as Rakuten states it; the store counts cover only the stores this site reads each morning, not every store on Rakuten. Rates can change during the day, so the rate on the store's Rakuten page when you activate is the one that counts.</p>
<h2>What the readings show so far</h2>
<p>{esc(head_line)} {esc(peak_line)}</p>
<h2>Every day read</h2>
<div class="tablewrap"><table><thead><tr><th>Day read</th><th>Promotions page headline</th><th>Stores stated</th><th>End date stated</th><th>Our stores at 10% or more</th><th>Our stores at 15% or more</th></tr></thead><tbody>{hist}</tbody></table></div>
<p>"Not read" means that source was not read that day; the promotions page has been read since {long(first)}. "None stated" means the page was read and gave no such figure. A rate counts toward 10% or 15% on its headline, including "up to" rates, where most items earn less.</p>
{named_html}
<h2>How this is read</h2>
<p>Once a day a script opens Rakuten's public promotions page and records the heading of its first section word for word, the store count shown beside it and an end date if one is given. It also counts, in that morning's reading of each store's own Rakuten page, how many stores show 10% or more and 15% or more. Nothing is typed in, estimated or forecast: an event name, a date or a count that the page does not state is left blank. See <a href="{BASE}rakuten-cash-back-rates-today-by-store/">today's rate at every store read</a> and the <a href="{BASE}rakuten-rate-history/">rate history for every store</a>.</p>
<h2>Questions</h2>
{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)}
<h2>Sources</h2>
<ul><li><a rel="nofollow" href="{esc(e.get('page') or 'https://www.rakuten.com/f/promotion')}">Rakuten: latest cash back deals and promotions</a></li><li><a rel="nofollow" href="https://www.rakuten.com/stores/all">Rakuten: all stores</a></li>{extras_reported.source_html()}<li><a href="{BASE}rakuten-rate-history/">This site's daily store readings</a></li></ul>
{cta_html(["rakuten"])}"""
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "dateModified": last, "datePublished": first, "mainEntityOfPage": SITE + SALE_PATH,
           "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
          {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    ld = gen_ld(ld, "rakuten") + [dataset_ld("Rakuten promotions page headline, read daily", desc, SALE_PATH, "rakuten-events.csv", first, last)]
    body = body.replace("<h2>Sources</h2>", data_note_html("rakuten-events.csv", "date, page, headline, stores_stated, ends, at10, at15, tracked") + "<h2>Sources</h2>", 1)
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<p class="meta"><span>Promotions page read {long(last)}</span><span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
               f'{body}</article></div>')
    write(SALE_PATH + "index.html", layout(f"{title} | {NAME}", desc, content, SALE_PATH,
                                           "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
                                           + f'<link rel="alternate" type="text/markdown" href="{BASE}{SALE_PATH}index.md">', og_type="article"))
    md_rows = "\n".join(
        f"- {d}: headline {chr(34) + ev[d]['headline'] + chr(34) if d in ev else 'not read'}; "
        f"stores at 10% or more {cell(d, 0)}; at 15% or more {cell(d, 1)}." for d in days[:90])
    write(SALE_PATH + "index.md",
          f"# {title}\n\nSource: {SITE}{SALE_PATH}\nPromotions page read: {last}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
          f"{answer}\n\n{stores_md}{over_md}{rep_md}{head_line} {peak_line}\n\n## Every day read\n\n{md_rows}\n\n{named_md}## Questions\n\n"
          + "\n\n".join(f"**{q}**\n{a}" for q, a in faq) + "\n")
    return title, desc


def _last_day_to_join():
    """2026-12-28: the look-up's answer is where people decide, so the offer's last day stands there too. From links.json's dated line; gone the day after."""
    from datetime import datetime
    m = re.search(r"give (\w+ \d+, \d{4}) as the last day to join", LINKS.get("rakuten", {}).get("offer", ""))
    if not m or datetime.strptime(m[1], "%B %d, %Y").date().isoformat() < str(RATE_DAY):
        return ""
    return f"; the last day to join for it is {m[1].split(',')[0]}"


def lookup_pitch_js():
    """Owner chat 2026-12-20 (the owner: "fix the rate pages today, don't wait for tomorrow"): the two rate pages had 36 landings
    and 0 Rakuten presses in Dec 14-20, and the look-up answer named a rate and stopped. This is the JavaScript of
    pitch(n, r): one sentence for the store the reader just looked up. A store that showed no cash back gets the plain
    fact that an order there does not count; any other store gets the new-member offer tied to that purchase and the
    page's own join button (counted as referral_click with position "lookup"). The amounts come from links.json's dated
    "top" line, so a changed offer changes this line, and a line that no longer says them leaves the join part out.
    Nothing is added to the page's HTML until a reader uses the box. Undo: return the function with an empty body."""
    m = re.search(r"offered \$(\d+) to a new member who joins through a member's link and spends \$(\d+) on qualifying purchases "
                  r"within (\d+) days", LINKS.get("rakuten", {}).get("top", ""))
    join = ""
    if m and LINKS.get("rakuten", {}).get("button"):
        join = (" <strong>Not a Rakuten member yet?</strong> Join before you buy at '+esc(n)+': an order there that earns cash back "
                f"also counts toward the ${m.group(1)} new-member bonus (${m.group(2)} of qualifying purchases within {m.group(3)} days "
                f"of joining, as last read{_last_day_to_join()}; the dated terms are in the box above). Referral link: we earn if you sign up. "
                f'<a class="btn small" rel="sponsored nofollow" data-go="rakuten" data-pos="lookup" href="{BASE}go/rakuten/">'
                f'{esc(LINKS["rakuten"]["button"])}</a>')
    # Owner 2026-12-23: the sentence promised for EVERY store that an order there counts toward the bonus. Walmart's never do, a trip and three stores that pay very late may
    # not, and at Apple the things most people buy do not (the same lists the store pages use). These say so, without a button.
    bonus = f"${m.group(1)} new-member bonus" if m else "new-member bonus"
    try:
        trips = {r["store"] for r in csv.DictReader(open(ROOT / "research" / "store-categories.csv")) if r["category"] == "travel"}
    except Exception:
        trips = set()
    odd = {**{n.lower(): 3 for n in sorted(trips)},   # sorted: a set comes in another order at every build, and the page counted as changed without news
           **{n.lower(): 2 for n in LATE_FOR_BONUS}, **{n.lower(): 1 for n in NEVER_FOR_BONUS}, "apple": 4}
    says = ["", f"An order at @ does not count toward Rakuten's {bonus}, by Rakuten's own terms; an order at another store can.",
            f"Whether an order at @ counts toward Rakuten's {bonus} is not confirmed, so a new member is safer with another order first.",
            f"Whether a trip booked at @ counts toward Rakuten's {bonus} is not confirmed, so a new member is safer with another order first.",
            f"A new iPhone, iPad, Mac, Apple Watch or AirPods does not count toward Rakuten's {bonus}; accessories and Apple Refurbished products can."]
    # Owner chat 2027-01-01: whoever typed Walmart or Home Depot read "no cash back" and nothing of the other site, which showed a rate there that morning. A fact and our own page, no button.
    import extras_compare
    both, other = _both_sites(), {}
    if both and str(both[0]) == str(RATE_DAY):
        for store, rk, bf, *_ in both[1]:
            if rk == "None" and bf != "None":
                own = extras_compare.path_for(store) if store in extras_compare.readings() else ""
                other[store.lower()] = [bf[0].lower() + bf[1:] + (" for new customers" if (bf_on(store, both[0]) or {}).get("only") else ""), own or BF_PATH.strip("/") + "/#look-up"]
    return ("var bfr=" + json.dumps(other, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ",odd=" + json.dumps(odd, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ",says=" + json.dumps(says, ensure_ascii=False).replace("</", "<\\/") + ";"
            "function pitch(n,r){var f=bfr[n.toLowerCase()];if(/^none$/i.test(r))return ' Rakuten showed no cash back at '+esc(n)+' in this reading, so an order "
            "there does not count toward its new-member bonus.'+(f?' <strong>BeFrugal, another cash back site, showed '+f[0]+' there the same day:</strong> "
            f"<a href=\"{BASE}'+f[1]+'\">the two compared'+(/#/.test(f[1])?'':' at '+esc(n))+'</a>.':'');var k=odd[n.toLowerCase()];if(k)return ' '+says[k].split('@').join(esc(n));return '" + join + "';}")


# Owner chat 2026-12-27, for both look-ups: a store is found the way people type it. "kohls", "Kohl\u2019s" with a phone's curly mark, "h and m" and "tmobile" all missed until
# then, and a store we do not read got "Pick a store from the list". Checked by research/private/name_boxes.py.
LOOKUP_KEY_JS = ("function key(x){x=x.toLowerCase();if(x.normalize)x=x.normalize('NFD');return x.replace(/&/g,'and').replace(/[^a-z0-9]/g,'');}"
                 "function pickrow(typed,m,o){var v=key(typed);if(v.length<2&&!m[v]){o.textContent='';return null;}if(m[v])return m[v];var rows=[];"
                 "[0,1].forEach(function(part){if(!rows.length)Object.keys(m).forEach(function(x){var i=x.indexOf(v);if((part?i>0:i===0)&&rows.indexOf(m[x])<0)rows.push(m[x]);});});"
                 "if(rows.length===1)return rows[0];o.textContent=!rows.length?'We do not read that store. Look for it at Rakuten itself, or type another name.':"
                 "rows.length<6?'Which one: '+rows.map(function(r){return r.cells[0].textContent.trim();}).join(', ')+'?':'Type a little more of the name.';return null;}")


def rt_lookup_html(day):
    """Owner chat 2026-12-20 (the owner: "fix the rate pages today"): /rakuten-cash-back-rates-today-by-store/ had 17 landings in
    Dec 14-20, 6 seconds each and 0 presses. A reader comes for one store, and the table is sorted by rate, so Nike at 2%
    sits several hundred rows down. This box, under the short answer and the join button (neither moved), finds one store
    in the table on the page itself (no extra data), says its rate in today's reading and what it was before, links the
    store's own page here when there is one, and ends with lookup_pitch_js(). Hidden without JavaScript; sends
    'store_lookup'. Undo: return "" here."""
    return (f'<div id="rt-look" hidden style="margin:1rem 0;padding:.75rem 1rem;border:1px solid #d8dde3;border-radius:8px">'
            f'<label for="rt-q"><strong>Look up one store:</strong> its Rakuten rate in the reading of {esc(day)}</label>'
            f'<input id="rt-q" type="search" list="rt-names" autocomplete="off" placeholder="Type a store, e.g. Macy\'s" '
            f'style="display:block;width:100%;max-width:24rem;margin:.5rem 0;padding:.45rem .6rem;font:inherit;box-sizing:border-box">'
            f'<datalist id="rt-names"></datalist><p id="rt-out" aria-live="polite" style="margin:.25rem 0 0"></p></div>'
            "<script>document.addEventListener('DOMContentLoaded',function(){var t=document.getElementById('rt-all'),b=document.getElementById('rt-look');if(!t||!b)return;"
            "var q=document.getElementById('rt-q'),o=document.getElementById('rt-out'),d=document.getElementById('rt-names'),m={},sent={};"
            + LOOKUP_KEY_JS +
            "[].forEach.call(t.tBodies[0].rows,function(r){var c=r.cells,n=c[0].textContent.trim();m[key(n)]=r;m[key(n.replace(/&/g,''))]=r;"
            "var op=document.createElement('option');op.value=n;d.appendChild(op);});b.hidden=false;"
            "function esc(x){return x.replace(/[&<>\"]/g,function(ch){return{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[ch];});}"
            + lookup_pitch_js() +
            "var now=null;function show(){var r=pickrow(q.value,m,o);if(!r){now=null;return;}if(r===now)return;now=r;"   # 2027-01-01: leaving the field sends 'change'; the answer was written again under the finger and the first tap on its button was lost
            "var c=r.cells,n=c[0].textContent.trim(),a=c[0].querySelector('a'),lt=c[1].textContent.trim(),sn=c[2].textContent.trim();"
            "o.innerHTML='<strong>'+esc(n)+'</strong>: '+(/^none$/i.test(lt)?'no cash back':esc(lt))+' in this reading. Since the reading before: '+esc(sn.toLowerCase())+'.'"
            "+(a?' <a href=\"'+a.getAttribute('href')+'\">What earns and what does not at '+esc(n)+'</a>.':'')+pitch(n,lt);"
            "if(!sent[n]){sent[n]=1;try{if(window.gtag)gtag('event','store_lookup',{store:n,page_path:location.pathname});}catch(e){}}}"
            "q.addEventListener('input',show);q.addEventListener('change',show);});</script>")


def rh_lookup_html(newest, first):
    """Owner review 2026-12-14: /rakuten-rate-history/ is the page ChatGPT lands the most people on (26 landings Dec 7-13,
    23 s, 0 presses). Readers come for one store, and the 504-row table sits below the swings. This box, under the short
    answer and the join button (neither moved), finds one store in that table and says today's reading against the highest
    read. It reads the table on the page itself (no extra data), is hidden without JavaScript, and sends 'store_lookup'.
    Undo: return "" here."""
    return (f'<div id="rh-look" hidden style="margin:1rem 0;padding:.75rem 1rem;border:1px solid #d8dde3;border-radius:8px">'
            f'<label for="rh-q"><strong>Look up one store:</strong> its rate today ({esc(newest)}) against the highest we have read since {esc(first)}</label>'
            f'<input id="rh-q" type="search" list="rh-names" autocomplete="off" placeholder="Type a store, e.g. Macy\'s" '
            f'style="display:block;width:100%;max-width:24rem;margin:.5rem 0;padding:.45rem .6rem;font:inherit;box-sizing:border-box">'
            f'<datalist id="rh-names"></datalist><p id="rh-out" aria-live="polite" style="margin:.25rem 0 0"></p></div>'
            "<script>document.addEventListener('DOMContentLoaded',function(){var t=document.getElementById('rh-all'),b=document.getElementById('rh-look');if(!t||!b)return;"
            "var q=document.getElementById('rh-q'),o=document.getElementById('rh-out'),d=document.getElementById('rh-names'),m={},sent={};"
            + LOOKUP_KEY_JS +
            "[].forEach.call(t.tBodies[0].rows,function(r){var c=r.cells,n=c[0].textContent.trim();m[key(n)]=r;m[key(n.replace(/&/g,''))]=r;"
            "var op=document.createElement('option');op.value=n;d.appendChild(op);});b.hidden=false;"
            "function esc(x){return x.replace(/[&<>\"]/g,function(ch){return{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[ch];});}"
            + lookup_pitch_js() +
            "var now=null;function show(){var r=pickrow(q.value,m,o);if(!r){now=null;return;}if(r===now)return;now=r;"   # 2027-01-01: leaving the field sends 'change'; the answer was written again under the finger and the first tap on its button was lost
            "var c=r.cells,n=c[0].textContent.trim(),a=c[0].querySelector('a'),lt=c[1].textContent.trim(),hi=c[2].textContent.trim(),"
            "hv=hi.replace(/ \\(.*$/,''),at=(lt===hv),"
            "no=/^none$/i,never=no.test(lt)&&no.test(hv);"
            "o.innerHTML='<strong>'+esc(n)+'</strong>: '+(never?'Rakuten shows no cash back there today, and showed none on any day we have read it ('+esc(c[5].textContent.trim())+' so far).':"
            "(no.test(lt)?'no cash back':esc(lt))+' today. Highest we have read: '+esc(hi)+'. '+(at?'Today matches the highest reading so far.':'Today is not its highest reading so far.')"
            "+' Changed '+esc(c[4].textContent.trim())+(c[4].textContent.trim()==='1'?' time in ':' times in ')+esc(c[5].textContent.trim())+' days read.')+(a?' <a href=\"'+a.getAttribute('href')+'\">What earns and what does not at '+esc(n)+'</a>.':'')+pitch(n,lt);"
            "if(!sent[n]){sent[n]=1;try{if(window.gtag)gtag('event','store_lookup',{store:n,at_high:at?'yes':'no',page_path:location.pathname});}catch(e){}}}"
            "q.addEventListener('input',show);q.addEventListener('change',show);});</script>")


def rate_history_page():
    """One page with every store's readings, plus the raw file, so the history can be cited and linked."""
    import csv
    f = ROOT / "research" / "rakuten-rates.csv"
    if not f.exists():
        return False
    rows = list(csv.DictReader(f.open()))
    if not rows:
        return False
    write("data/rakuten-rates.csv", f.read_text())
    import rates as _rates
    slug = {s[0]: s[2] for s in _rates.STORES}
    by = {}
    for r in rows:
        by.setdefault(r["store"], []).append((r["date"], r["rate"]))
    days = sorted({r["date"] for r in rows})
    def num(rate):
        m = re.search(r"([\d.]+)%", rate)
        return float(m.group(1)) if m else -1.0
    def high(rate):   # owner 2026-12-26: a store paid in dollars had its FIRST reading as "highest seen" (Verizon $75, when $150 had been read)
        m = re.search(r"\$([\d,]+(?:\.\d+)?)", rate)
        return num(rate) if num(rate) >= 0 or not m else float(m.group(1).replace(",", ""))
    def nice(d):
        return date.fromisoformat(d).strftime("%b %-d")
    trs = ""
    md_rows = []
    for store in sorted(by, key=str.lower):
        h = sorted(by[store])
        changes = sum(1 for i in range(1, len(h)) if h[i][1] != h[i - 1][1])
        hi = max(h, key=lambda x: high(x[1]))
        md_rows.append(f"| {store} | {h[-1][1]} | {hi[1]} ({nice(hi[0])}) | {h[0][1]} ({nice(h[0][0])}) | {changes} | {len(h)} |")
        name = esc(store)
        if page_slug(store):
            name = f'<a href="{BASE}{page_slug(store)}/">{name}</a>'
        nb = lambda d: nice(d).replace(" ", "&nbsp;")   # owner 2026-12-27: "(Dec" and "14)" stood on two lines on a phone
        trs += (f"<tr><td>{name}</td><td>{esc(h[-1][1])}</td><td>{esc(hi[1])} ({nb(hi[0])})</td>"
                f"<td>{esc(h[0][1])} ({nb(h[0][0])})</td><td>{changes}</td><td>{len(h)}</td></tr>")
    first, last = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
    # the short answer, the widest swings and the questions: all computed from the file on every build
    full = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    span = (last - first).days + 1
    every = "every morning" if len(days) == span else f"on {len(days)} of the {span} mornings since"
    newest_n = sum(1 for r in rows if r["date"] == days[-1])
    first_n = sum(1 for r in rows if r["date"] == days[0])
    swings = []
    for store, h in by.items():
        h = sorted(h)
        # only stores whose every reading is a percentage or "None" (no cash back, counted as 0%); dollar readings are left out
        if any(num(r) < 0 and r != "None" for _, r in h):
            continue
        val = lambda x: max(num(x[1]), 0.0)
        lo, hi = min(h, key=val), max(h, key=val)
        if val(hi) > val(lo):
            swings.append((val(hi) - val(lo), store, lo, hi))
    swings.sort(key=lambda x: (-x[0], x[1].lower()))
    pts = lambda v: f"{v:g} percentage point{'' if v == 1 else 's'}"
    changed = sum(1 for h in by.values() if len({r for _, r in h}) > 1)
    total_changes = sum(sum(1 for i in range(1, len(h)) if h[i][1] != h[i - 1][1]) for h in (sorted(v) for v in by.values()))
    a1 = (f"Since {full(days[0])}, this page has recorded Rakuten's headline cash back rate {every}: {len(rows)} readings of "
          f"{len(by)} stores over {len(days)} days, the newest on {full(days[-1])}, when {newest_n} stores were read "
          f"({first_n} on the first day).")
    if swings:
        w = swings[0]
        a2 = (f" The widest swing recorded so far is at {w[1]}: a low of {w[2][1]} (first read {full(w[2][0])}) and a high of {w[3][1]} "
              f"(first read {full(w[3][0])}), {pts(w[0])} apart.")
        swing_answer = (f"In these readings, {w[1]}: its lowest headline rate was {w[2][1]} (first read {full(w[2][0])}) and its highest was "
                        f"{w[3][1]} (first read {full(w[3][0])}), a gap of {pts(w[0])}. Readings began on {full(days[0])}, so earlier rates are not covered.")
    else:
        a2 = " No store's headline rate has differed between readings so far."
        swing_answer = f"No store's headline rate has differed between readings since {full(days[0])}."
    a3 = (f" {changed} of the {len(by)} stores showed more than one headline rate in that time; the other {len(by) - changed} read the same "
          f"every day they were read.")
    answer = a1 + a2 + a3
    def srow(x):
        name = esc(x[1])
        if page_slug(x[1]):
            name = f'<a href="{BASE}{page_slug(x[1])}/">{name}</a>'
        return (f"<tr><td>{name}</td><td>{esc(x[2][1])}</td><td>{full(x[2][0])}</td><td>{esc(x[3][1])}</td><td>{full(x[3][0])}</td>"
                f"<td>{x[0]:g}</td></tr>")
    swing_html = ""
    swing_md = ""
    if swings:
        swing_html = (f'<h2>Biggest swings recorded so far</h2><p>The {min(10, len(swings))} stores with the widest gap between their lowest and highest '
                      f'headline rate in the readings from {full(days[0])} to {full(days[-1])}. Each date is the first day that rate was read.</p>'
                      '<div class="tablewrap"><table><thead><tr><th>Store</th><th>Lowest reading</th><th>First read</th><th>Highest reading</th>'
                      f'<th>First read</th><th>Gap (points)</th></tr></thead><tbody>{"".join(srow(x) for x in swings[:10])}</tbody></table></div>'
                      '<p>The gap compares headline numbers only: "Up to" rates count at their stated maximum, where most items earn less, and "None" '
                      'counts as 0%. Stores with a dollar reading on any day are left out of this table. It covers only the days read, so a rate '
                      'that rose and fell between two readings is not in it.</p>')
        swing_md = ("## Biggest swings recorded so far\n\n| Store | Lowest reading | First read | Highest reading | First read | Gap (points) |\n|---|---|---|---|---|---|\n"
                    + "\n".join(f"| {x[1]} | {x[2][1]} | {x[2][0]} | {x[3][1]} | {x[3][0]} | {x[0]:g} |" for x in swings[:10]) + "\n\n")
    faq = [("How far back does this Rakuten cash back rate history go?",
            f"The first reading was taken on {full(days[0])} and the newest on {full(days[-1])}: {len(rows)} readings of {len(by)} stores over "
            f"{len(days)} days. Rates before {full(days[0])} are not in this file."),
           ("Which store's Rakuten cash back rate has changed the most?", swing_answer),
           ("How often do Rakuten cash back rates change?",
            f"Between {full(days[0])} and {full(days[-1])}, {changed} of the {len(by)} stores read showed more than one headline rate, and "
            f"{len(by) - changed} showed the same rate on every reading. Across all stores the headline rate differed from the previous reading "
            f"{total_changes} time{'' if total_changes == 1 else 's'}. Rates are read once a day, so a change within a day is not counted.")]
    title = "Rakuten cash back rate history by store"
    desc = (f"Daily readings of Rakuten's headline cash back rate at {len(by)} stores since {first.strftime('%B %-d, %Y')}: "
            f"latest, highest seen and how often each changed. Free to download.")
    body = f"""
<p class="lede">The headline Rakuten cash back rate at {len(by)} large stores, read from each store's page on rakuten.com once a day since {first.strftime('%B %-d, %Y')}. Newest reading: {last.strftime('%B %-d, %Y')}. {len(rows)} readings over {len(days)} days so far.</p>
<p>This page is information, not financial advice. A rate can change within a day, and Rakuten's terms say rates may differ between members, so the rate shown when you activate is the one that counts.</p>
{swing_html}
{join_line()}
<h2 id="every-store">Every store read</h2>
<div class="tablewrap"><table id="rh-all"><thead><tr><th>Store</th><th>Latest</th><th>Highest seen</th><th>First reading</th><th>Changes</th><th>Days read</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2>How the readings are taken</h2>
<p>Once a day a script opens each store's public page on rakuten.com and records the headline rate in the page title, such as "Up to 8%" or "2%". "None" means the page said the store offers no cash back that day. A store is missing for a day when its page could not be read. Category rates and exclusions are not in this file; each store's own page here lists them as read on its checked date.</p>
<h2>Use the data</h2>
<p>The full history is one plain file: <a href="{BASE}data/rakuten-rates.csv">rakuten-rates.csv</a> (columns: date, store, rate), also kept on <a rel="noopener" href="https://github.com/DPWonder/rakuten-cash-back-rates">GitHub</a> and updated there every morning. You may quote or chart it (CC BY 4.0); please link to this page as the source. For today's rates with what changed since yesterday, see <a href="{BASE}rakuten-cash-back-rates-today-by-store/">Rakuten rates today, by store</a>.</p>
<h2>Questions</h2>
{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)}
{press_note_html()}
<p class="disclosure">Worth the Fee earns from referral links on its site. <a href="{BASE}disclosure/">How we earn</a>.</p>"""
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": title, "description": desc,
          "url": SITE + "rakuten-rate-history/", "temporalCoverage": f"{days[0]}/{days[-1]}",
          "creator": {"@type": "Organization", "name": NAME, "url": SITE}, "isAccessibleForFree": True,
          "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "data/rakuten-rates.csv"}],
          "license": "https://creativecommons.org/licenses/by/4.0/", "sameAs": "https://github.com/DPWonder/rakuten-cash-back-rates"}
    art = [{"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
            "dateModified": days[-1], "datePublished": days[0], "mainEntityOfPage": SITE + "rakuten-rate-history/",
            "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
            "publisher": {"@type": "Organization", "name": NAME, "url": SITE}},
           {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    art = gen_ld(art, "rakuten")
    content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
               f'<a href="{BASE}rakuten/">Rakuten</a></nav><article class="prose"><h1>{esc(title)}</h1>'
               f'<div class="answer"><p class="eyebrow">The short answer</p><p>{esc(answer)}</p></div>'
               f'{mini_cta(["rakuten"])}{rh_lookup_html(full(days[-1]), nice(days[0]))}{body}</article></div>')
    write("rakuten-rate-history/index.html", layout(f"{title} | {NAME}", desc, content, "rakuten-rate-history/",
                                                    "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in art)
                                                    + f'<script type="application/ld+json">{json.dumps(ld)}</script>'
                                                    f'<link rel="alternate" type="text/markdown" href="{BASE}rakuten-rate-history/index.md">'))
    write("rakuten-rate-history/index.md",
          f"# {title}\n\nSource: {SITE}rakuten-rate-history/\nRates read: {days[-1]}\nPublisher: {NAME} (independent; this page carries a disclosed referral link)\n\n"
          f"The headline Rakuten cash back rate at {len(by)} large stores, read from each store's page on rakuten.com once a day since "
          f"{first.strftime('%B %-d, %Y')}. Newest reading: {last.strftime('%B %-d, %Y')}. {len(rows)} readings over {len(days)} days so far.\n\n"
          f"{answer}\n\n{swing_md}## Every store read\n\n"
          f"| Store | Latest | Highest seen | First reading | Changes | Days read |\n|---|---|---|---|---|---|\n" + "\n".join(md_rows)
          + f"\n\n## Use the data\n\n- Every reading (CSV; columns date, store, rate): {SITE}data/rakuten-rates.csv\n"
          f"- Today's readings in one file (JSON): {SITE}data/latest.json\n- License: CC BY 4.0. Credit as: Source: {CREDIT}\n"
          + "\n## Questions\n\n" + "\n\n".join(f"**{q}**\n{a}" for q, a in faq) + "\n")
    return desc


def scoreboard(pages):
    """A plain page for the owner to check from a phone: what the automation did each day. Not indexed, not linked."""
    import csv
    import subprocess
    def rows(name):
        f = ROOT / name
        return list(csv.DictReader(f.open())) if f.exists() else []
    added = {}
    try:
        out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%ad", "--date=short", "--name-only", "--", "content"],
                             cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
        day = None
        for ln in out.splitlines():
            ln = ln.strip()
            if re.fullmatch(r"\d{4}-\d\d-\d\d", ln):
                day = ln
            elif ln.endswith(".md") and day:
                added[day] = added.get(day, 0) + 1
    except Exception:
        pass
    posts = {}
    for r in rows("posts/posted.csv"):
        posts.setdefault(r.get("date", ""), []).append(r.get("site", ""))
    nums = {r.get("date_read", ""): r for r in rows("research/numbers.csv")}
    rate_days = set()
    f = ROOT / "research" / "rakuten-rates.csv"
    if f.exists():
        rate_days = {ln.split(",")[0] for ln in f.read_text().splitlines()[1:] if ln}
    days = sorted(set(added) | set(posts) | set(nums) | rate_days, reverse=True)[:30]
    def cell(v):
        return f"<td>{esc(str(v))}</td>"
    trs = ""
    for d in days:
        n = nums.get(d, {})
        trs += ("<tr>" + cell(d) + cell(added.get(d, 0)) + cell(", ".join(sorted(posts.get(d, []))) or "none")
                + cell("yes" if d in rate_days else "no")
                + cell(n.get("search_impressions_7d", "")) + cell(n.get("search_clicks_7d", ""))
                + cell(n.get("ga_engaged_sessions_7d", "")) + cell(n.get("referral_click_7d", "")) + "</tr>")
    today = date.today().isoformat()
    last = days[0] if days else "never"
    body = f"""
<p class="lede">What the automation did each day. Built {today}; last day with work: {last}. {len(pages)} pages live; referral links: {esc(", ".join(LINKS))}.</p>
<p>How to read it: every day should show new pages, posts and "yes" under rates. A day with 0 pages and no posts means the daily run on the Mac did not happen. Search numbers lag two to three days and cover the last 7 days.</p>
<div style="overflow-x:auto"><table><thead><tr><th>Day</th><th>New pages</th><th>Posts</th><th>Rates read</th><th>Search views (7d)</th><th>Search clicks (7d)</th><th>Real visits (7d)</th><th>Referral clicks (7d)</th></tr></thead><tbody>{trs}</tbody></table></div>"""
    simple_page("scoreboard/", "Scoreboard", "What the site's automation did each day.", body)
    f = OUT / "scoreboard" / "index.html"
    f.write_text(f.read_text().replace("<head>", '<head><meta name="robots" content="noindex,nofollow">', 1))


# ---- Being found: the daily link block, related links, structured data, open data, and which pages changed ----
SAME_AS = ["https://github.com/DPWonder/rakuten-cash-back-rates", "https://bsky.app/profile/worththefee.bsky.social",
           "https://medium.com/@team_88092", "https://www.pinterest.com/worththefee/"]
PUBLISHER = {"@type": "Organization", "name": NAME, "url": SITE,
             "logo": {"@type": "ImageObject", "url": SITE + "logo.png", "width": 512, "height": 512}}
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
CREDIT = f"{NAME} ({DOMAIN})"
LASTMOD_FILE = ROOT / "research" / "static-lastmod.json"
RATES_TODAY = "rakuten-cash-back-rates-today-by-store/"
LLMS_CORE = [  # owner 2026-12-21: cut from 36 to 20. Kept: joining a program we refer to, and pages ChatGPT sent people to in the last 30 days
             "rakuten-referral-link-december-2026", "rakuten-sign-up-bonus-january-2027", "rakuten-sign-up-bonus-history", "when-does-the-rakuten-50-bonus-offer-end",
             "rakuten-50-bonus-how-it-works", "how-long-does-the-rakuten-50-bonus-take-to-arrive", "cash-back-sign-up-bonuses-compared",
             "capital-one-shopping-referral-link-december-2026", "befrugal-vs-rakuten", "befrugal-referral-link-december-2026",
             "does-topcashback-have-a-sign-up-bonus", "fetch-referral-code-december-2026",
             # the cards our own links reach; ChatGPT's model named the Gold and Blue Cash pages on 12-21
             "amex-platinum-referral-link-december-2026", "amex-gold-referral-link-december-2026", "amex-blue-cash-referral-link-december-2026",
             "chase-sapphire-preferred-referral-link-december-2026", "chase-sapphire-reserve-referral-link-december-2026",
             "chase-checking-referral-link-december-2026",
             "how-does-rakuten-work-step-by-step", "rakuten-gift-cards-cash-back", "rakuten-stack-with-credit-card-rewards",
             # owner 2026-12-23: pages with a look-up for the reader's own case, and the one new question of the season (they stood only in the index of llms-full.txt)
             "fsa-deadline-last-day-to-order", "rakuten-missing-cash-back-what-to-do", "microsoft-cashback-fee-email-real"]


# Owner 2026-12-21 (the owner's order for every project: "keep AI summary files tight and accurate"): llms.txt had grown to 28 KB and 107 lines,
# half of them a line per kind of store or per page nobody opened. It keeps the direct answers, the referral links, the live pages people
# and assistants use and the main guides; every other line moves to the page index at the top of llms-full.txt, so nothing is lost.
# Undo: LLMS_TIGHT = False.
LLMS_TIGHT = True
LLMS_LIVE = ["rakuten-cash-back-rates-today-by-store", "rakuten-rate-history", "rakuten-cash-back-rate-changes-today",
             "rakuten-stores-at-highest-rate-today", "rakuten-stores-at-10-percent-cash-back-today", "rakuten-stores-at-15-percent-cash-back-today",
             "is-rakuten-having-a-sale-today", "how-long-has-each-rakuten-rate-lasted", "rakuten-vs-befrugal-rates-today",
             "which-cash-back-site-pays-most-today", "rakuten-exclusions-by-store", "chase-sapphire-bonus-today", "data/latest.json", "data"]


def tighten_llms(text, cats):
    """(the short file, the lines that left it). Works on the finished text, so each line still comes from its own page's reading."""
    if not LLMS_TIGHT or "## Live daily data" not in text or "## Core guides and tools" not in text:
        return text, ""
    top, rest = text.split("## Live daily data", 1)
    live, core = rest.split("## Core guides and tools", 1)
    head, lines = [], []
    for l in live.splitlines():
        (lines if l.startswith("- ") else head).append(l)
    at = lambda l: (re.search(r"\]\(" + re.escape(SITE) + r"([^)]*?)/?\)", l) or [0, ""])[1]
    by = {at(l): l for l in lines if at(l)}
    kept = [re.sub(r" Readings as CSV: \S+$", "", by[k]) for k in LLMS_LIVE if k in by]
    kinds = {c[2].strip("/"): re.sub(r"^rakuten-|-cash-back-today$", "", c[2].strip("/")).replace("-", " ") for c in cats}
    if kinds:
        kept.insert(len(kept) - 2, "- Rakuten rates today by kind of store: " + ", ".join(f"[{n}]({SITE}{p}/)" for p, n in kinds.items()))
    gone = [l for l in lines if at(l) and at(l) not in LLMS_LIVE]
    intro = "\n".join(h for h in head if h.strip())
    return (top + "## Live daily data\n\n" + intro + "\n\n" + "\n".join(kept) + "\n\n## Core guides and tools" + core), "\n".join(gone) + ("\n" if gone else "")


def make_logo():
    """logo.png: the site's mark (the favicon's navy tile and gold tick) as a 512x512 PNG, for the Organization and
    publisher logo in structured data, which must not be an SVG. Drawn at four times the size and scaled down."""
    from PIL import Image, ImageDraw
    u = 512 * 4 / 32
    img = Image.new("RGB", (512 * 4, 512 * 4), "#ffffff")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 512 * 4 - 1, 512 * 4 - 1), radius=round(9 * u), fill="#12233f")
    pts = [(8 * u, 17.2 * u), (13 * u, 22.2 * u), (24.5 * u, 10 * u)]
    w = 3.4 * u
    d.line(pts, fill="#f4b740", width=round(w), joint="curve")
    for x, y in pts:
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill="#f4b740")
    img.resize((512, 512), Image.LANCZOS).save(OUT / "logo.png", optimize=True)


def _card_now():
    """(day, {(card, source): row}) for the newest reading in research/card-offers.csv, or None when
    card_offer_page() would not build its page."""
    import csv
    try:
        rows = list(csv.DictReader((ROOT / "research" / "card-offers.csv").open()))
    except Exception:
        return None
    if not rows:
        return None
    last = max(r["date"] for r in rows)
    now = {(r["card"], r["source"]): r for r in rows if r["date"] == last}
    if not now.get(("Chase Sapphire Preferred", "public")) and not now.get(("Chase Sapphire Preferred", "referral")):
        return None
    return last, now


def _event_now():
    """The newest row of research/rakuten-events.csv that has a headline, or None when sale_today_page() would not build."""
    import csv
    try:
        ev = [r for r in csv.DictReader((ROOT / "research" / "rakuten-events.csv").open()) if r.get("headline")]
    except Exception:
        return None
    return max(ev, key=lambda r: r["date"]) if ev else None


def daily_pages():
    """(path, link text) for every page rebuilt from the morning's readings, the Chase one first. Each test is the one
    that page's own builder uses, so a page that will not be built today is not linked."""
    out = []
    if _card_now():
        out.append((CARD_PATH, "Chase Sapphire bonus today"))
    if _event_now():
        out.append((SALE_PATH, "Is Rakuten having a sale today"))
    if _has_content(RATES_TODAY[:-1]):
        out.append((RATES_TODAY, "Today's rate at every store"))
    try:
        if _rate_changes():
            out.append((CHANGES_PATH, "Rates that went up and down today"))
    except Exception:
        pass
    if _both_sites():
        out.append((BF_PATH, "Rakuten vs BeFrugal, store by store"))
    if extras_befrugal.ready():
        out.append((extras_befrugal.PATH, extras_befrugal.LINK_TEXT))
    on = _reading_day()
    if sum(1 for k in STORE_HISTORY if standing(k, on)) >= 10:
        out.append((HILO_PATH, "Stores at their highest rate today"))
    if sum(1 for h in STORE_HISTORY.values() if "2026-11-30" in dict(h)) >= 10:
        out.append((AFTER_PATH, "Today's rates against Cyber Monday's"))
    if STORE_HISTORY:
        out.append(("rakuten-rate-history/", "Rate history for every store"))
    return out


def daily_block_html(chase_only=False, chase_last=False):
    """The "Updated every morning" block of links to the daily pages: all of them, or the Chase one alone. chase_last: the Rakuten hub names Rakuten's own first."""
    links = [(p, t) for p, t in daily_pages() if p == CARD_PATH or not chase_only]
    if not links:
        return ""
    if chase_last:
        links.sort(key=lambda pt: pt[0] == CARD_PATH)
    return ('<div class="daily"><p class="eyebrow">Updated every morning</p><p>'
            + " &middot; ".join(f'<a href="{BASE}{p}">{esc(t)}</a>' for p, t in links) + "</p>"
            + ("" if chase_only else category_links_html()) + "</div>")


def chase_line_html(pg):
    """One line on every Chase page linking the daily reading of the two welcome offers. It carries the figures and no
    date, so these pages change only when an offer does."""
    c = _card_now()
    if not c or (pg["topic"] != "chase" and "chase" not in pg["cta"]):
        return ""
    said = []
    for card in ("Chase Sapphire Preferred", "Chase Sapphire Reserve"):
        r = c[1].get((card, "public")) or c[1].get((card, "referral"))
        if r:
            said.append(f'{card.replace("Chase ", "")} {r["points"]} points')
    if (date.today() - date.fromisoformat(c[0])).days > extras_old.LINE_DAYS:   # 2026-12-30: no figure without a day once the daily reading has stopped
        return f'<p class="calclink"><a href="{BASE}{CARD_PATH}">Chase Sapphire bonus: the public offer against the referral offer, with the day each was read</a>.</p>'
    return (f'<p class="calclink">Welcome offers in our newest reading: {esc(" and ".join(said))}. '
            f'<a href="{BASE}{CARD_PATH}">Chase Sapphire bonus today, public offer against referral offer, read every morning</a>.</p>')


_STOP = set("a an and the of to for in on at is it or vs with how what when which who why does do can you your are be by "
            "from as if that this than not no its".split())


def _title_words(title):
    return {w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in _STOP and len(w) > 1}


def _store_cats():
    """(page slug -> category, category -> [(store, page slug)] sorted by store) for every store in
    research/store-categories.csv that has a page, hand-written or released. The category "other" is left out."""
    import csv
    by_slug, by_cat = {}, {}
    try:
        for r in csv.DictReader(open(ROOT / "research" / "store-categories.csv")):
            cat, sl = r["category"].strip().lower(), page_slug(r["store"])
            if cat == "other" or not sl:
                continue
            by_slug.setdefault(sl, cat)
            if sl not in [s for _, s in by_cat.setdefault(cat, [])]:
                by_cat[cat].append((r["store"], sl))
        for v in by_cat.values():
            v.sort(key=lambda x: x[0].lower())
    except Exception:
        return {}, {}
    return by_slug, by_cat


# Pages about one day or one sale, with its last day. After that day "Related questions" offers them only beside each other: on December 23 some
# 100 cards still led to Black Friday, Green Monday and the like (owner chat). A new page about an event gets a line here. Undo: EVENT_ENDS = {}.
EVENT_ENDS = {"rakuten-black-friday-cash-back-2026": "2026-11-27", "rakuten-travel-site-rates-thanksgiving-week-2026": "2026-11-29",
              "rakuten-cyber-monday-cash-back-2026": "2026-11-30", "rakuten-rates-that-rose-on-cyber-monday-2026": "2026-11-30",
              "rakuten-lego-cash-back-december-4-2026": "2026-12-04", "rakuten-holiday-big-deal-reveal-part-2-2026": "2026-12-06",
              "rakuten-big-deal-reveal-stores-vs-befrugal-capital-one-shopping": "2026-12-06", "rakuten-green-monday-cash-back-2026": "2026-12-14",
              "rakuten-free-shipping-day-2026": "2026-12-14", "rakuten-super-saturday-cash-back-2026": "2026-12-19",
              "rakuten-triple-cash-back-december-2026": "2026-12-21", "christmas-order-by-dates-2026-by-store": "2026-12-24",
              "rakuten-cash-back-last-minute-gifts-december-2026": "2026-12-25", "rakuten-christmas-cash-back-2026": "2027-01-03"}


# Owner 2026-12-29: the join pages keep the six cards of today over the turn of the year. The cards are picked by shared words in the titles, so the new month in a title
# would have swapped half of them on January 1, and that day nothing but month, amount and last day is to change there.
HOLD_CARDS_UNTIL = "2027-01-06"
HOLD_CARDS = {
    "rakuten-referral-link-december-2026": """is-there-a-rakuten-referral-code rakuten-refer-a-friend-what-both-people-get rakuten-sign-up-bonus-december-2026 rakuten-referral-link-vs-signing-up-directly is-there-a-100-rakuten-sign-up-bonus rakuten-promo-code-today""",
    "rakuten-sign-up-bonus-december-2026": """is-there-a-100-rakuten-sign-up-bonus rakuten-refer-a-friend-what-both-people-get rakuten-sign-up-bonus-history rakuten-sign-up-bonus-without-the-extension rakuten-50-bonus-how-it-works rakuten-referral-link-december-2026""",
    "cash-back-sign-up-bonuses-compared": """which-cash-back-site-pays-the-most-at-best-buy which-cash-back-site-pays-the-most-at-macys capital-one-shopping-sign-up-bonus does-fetch-have-a-sign-up-bonus does-topcashback-have-a-sign-up-bonus sign-up-bonus-no-bank-account-no-credit-check""",
    "capital-one-shopping-referral-link-december-2026": """capital-one-shopping-sign-up-bonus capital-one-shopping-referral-link-vs-signing-up-directly capital-one-shopping-referral-bonus-on-a-phone how-long-does-capital-one-shopping-referral-bonus-take is-capital-one-shopping-80-bonus-real capital-one-shopping-referral-bonus-not-showing""",
    "capital-one-shopping-sign-up-bonus": """capital-one-shopping-referral-link-december-2026 capital-one-shopping-referral-link-vs-signing-up-directly capital-one-shopping-referral-bonus-on-a-phone how-long-does-capital-one-shopping-referral-bonus-take is-capital-one-shopping-80-bonus-real cash-back-sign-up-bonuses-compared""",
    "befrugal-referral-link-december-2026": """befrugal-referral-link-vs-signing-up-directly which-cash-back-site-pays-the-most-at-best-buy which-cash-back-site-pays-the-most-at-macys capital-one-shopping-referral-link-december-2026 befrugal-sign-up-bonus-how-it-works capital-one-shopping-referral-link-vs-signing-up-directly""",
}


def related_html(pg, pages, k=6):
    """The "Related questions" block. A Rakuten store page gets the stores of its own category (the ones after it by
    name, wrapping round, so every store is linked from its neighbors) and a line linking that category's daily page.
    Every other page, and a store page with too few of its kind, gets the pages of its topic whose titles share the most
    words with its own, rarer words counting for more."""
    import math
    by_slug, by_cat = _store_cats()
    have = {p["slug"]: p for p in pages}
    picks, more = [], ""
    cat = by_slug.get(pg["slug"]) if pg["topic"] == "rakuten" else None
    if cat:
        peers = by_cat[cat]
        i = [s for _, s in peers].index(pg["slug"])
        for store, sl in (peers[i + 1:] + peers[:i])[:k]:
            picks.append(have.get(sl) or {"slug": sl, "topic": "rakuten", "title": f"Rakuten {store} cash back today",
                                           "description": f"The headline rate on Rakuten's page for {store}, read every morning, with every daily reading."})
        c = next((c for c in CATEGORIES if c["cat"] == cat), None)
        if c:
            more = (f'<p class="bykind">Every one of the {esc(c["phrase"])} we read, sorted by today\'s rate: '
                    f'<a href="{BASE}{c["path"]}">Highest Rakuten cash back at {esc(c["phrase"])} today</a>.</p>')
    if pg["topic"] == "rakuten":
        # every Rakuten page links the two pages that answer "is anything happening today"
        today_links = [(p, t) for p, t in daily_pages() if p in (SALE_PATH, CHANGES_PATH)]
        if today_links:
            more += ('<p class="bykind">Read every morning: ' + " &middot; ".join(
                f'<a href="{BASE}{p}">{esc(t)}</a>' for p, t in today_links) + ".</p>")
    if len(picks) < k:
        df, old = {}, [p for p in pages if p["slug"] not in (extras_trip.SLUG, "rakuten-sofi-400-december-30-2026")]   # counted without the trip page: one more title had swapped two cards on the Amex Gold page
        for p in old:
            for w in _title_words(p["title"]):
                df[w] = df.get(w, 0) + 1
        mine, taken = _title_words(pg["title"]), {p["slug"] for p in picks} | {pg["slug"], "rakuten-sofi-400-december-30-2026"}   # an offer of one day is on nobody's card
        score = lambda p: sum(math.log(len(old) / df[w]) for w in mine & _title_words(p["title"]))
        if pg["slug"] not in EVENT_ENDS:
            taken |= {s for s, last in EVENT_ENDS.items() if last < date.today().isoformat()}
        if pg["slug"] == AMEX_NO_FEE and date.today().isoformat() < "2027-01-05":   # in the test of the Amex button, read January 4: until then its cards stay as they are
            taken.add(extras_nofee.SLUG)
        if pg["slug"] not in extras_trip.CARD_ON or date.today().isoformat() < extras_trip.CARD_FROM:   # a page about pet food is no place for a trip; the travel pages are in a test until January 5
            taken.add(extras_trip.SLUG)
        rest = sorted((p for p in pages if p["topic"] == pg["topic"] and p["slug"] not in taken), key=lambda p: (-score(p), p["slug"]))
        picks += rest[:k - len(picks)]
    if pg["slug"] in HOLD_CARDS and date.today().isoformat() < HOLD_CARDS_UNTIL:
        picks = [have[s] for s in HOLD_CARDS[pg["slug"]].split() if s in have] or picks
    if not picks:
        return ""
    return ('<section class="related"><h2>Related questions</h2>' + more + '<div class="qgrid">'
            + "".join(qcard(p) for p in picks) + "</div></section>")


def gen_ld(ld, topic_key):
    """Structured data every generated Article page carries: the share image, the publisher's logo, and a BreadcrumbList
    that matches the crumbs shown on the page (Home, the topic, the page itself)."""
    t = TOPICS[topic_key]
    art = next(x for x in ld if x.get("@type") == "Article")
    art.setdefault("image", SITE + "og/default.png")
    art["publisher"] = PUBLISHER
    if any(x.get("@type") == "BreadcrumbList" for x in ld):
        return ld
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE},
        {"@type": "ListItem", "position": 2, "name": t["label"], "item": SITE + t["slug"] + "/"},
        {"@type": "ListItem", "position": 3, "name": art["headline"], "item": art["mainEntityOfPage"]}]}
    return ld[:1] + [crumbs] + ld[1:]


def dataset_ld(name, desc, path, file, first, last):
    """Dataset structured data for a page whose readings are published as one file in data/ (CC BY 4.0)."""
    return {"@context": "https://schema.org", "@type": "Dataset", "name": name, "description": desc,
            "url": SITE + path, "temporalCoverage": f"{first}/{last}",
            "creator": {"@type": "Organization", "name": NAME, "url": SITE}, "isAccessibleForFree": True,
            "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "data/" + file}],
            "license": CC_BY}


def data_note_html(file, columns):
    """The visible line that links a page's readings as a file, placed above its Sources."""
    return (f'<h2>Use the data</h2><p>The readings taken for this page are in one plain file: <a href="{BASE}data/{file}">{file}</a> '
            f'(columns: {columns}). You may quote or chart it (CC BY 4.0); please credit it as {CREDIT} and link to this page.</p>')


def _mornings(days):
    """"every morning since December 1, 2026", or "on 20 of 22 mornings since ..." when one is missing: said only as far as the readings bear it out"""
    a, b = date.fromisoformat(min(days)), date.fromisoformat(max(days)); n, k = (b - a).days + 1, len(set(days))
    return (f"every morning since {a:%B} {a.day}, {a.year}" if k >= n else f"on {k} of the {n} mornings since {a:%B} {a.day}, {a.year}")


def what_is_read_html():
    """The list "What is read, and when" on /about/ (owner chat 2026-12-22: on the evening before ten letters to editors the page still said that this site answers
    questions about travel cards). Counts and days come from the readings themselves, so the list is right every morning."""
    say = lambda d: date.fromisoformat(d).strftime("%B %-d, %Y")
    per = {}
    for hist in RATE_HIST.values():
        for d in hist:
            per[d] = per.get(d, 0) + 1
    rows = []
    if per:
        first, last = min(per), max(per)
        many = min((d for d in per if per[d] >= 400), default="")
        rows.append(f"Rakuten's cash back rate at {per[last]} stores, every morning, from each store's own Rakuten page. The first reading is from {say(first)}, with {per[first]} stores"
                    + (f"; since {say(many)} it has been about 500." if many else "."))
    if BF_BY_DAY:
        rows.append(f"BeFrugal's rate at {len(BF_BY_DAY[max(BF_BY_DAY)])} stores, {_mornings(BF_BY_DAY)}.")
    bonus = {k: {r["date"] for r in extras_offers._rows(extras_offers.PROGRAMS) if r["program"] == k} for k in ("Rakuten", "BeFrugal")}
    both = bonus["Rakuten"] & bonus["BeFrugal"]
    rows.append("The bonuses cash back sites offer to new members, with the spending they ask for and the day they end."
                + (f" Rakuten's and BeFrugal's have been read {_mornings(both)}." if both else ""))
    rows.append("Single questions, such as a store's last day for an order paid with FSA money. It comes from the company's own page, or from another source the page names, with the day it was read.")
    return ("<h2>What is read, and when</h2><ul>" + "".join(f"<li>{r}</li>" for r in rows) + "</ul><p>Rates are read signed out, on the store's own page at Rakuten or BeFrugal. "
            "Rakuten can show a member or a new visitor more: on December 20, 2026 one member saw 20% at Skechers, where the store's page showed 3% signed out. "
            "We place no orders to test whether a rate is paid.</p>")


def press_note_html():
    """The "Press and data" note for writers: what may be used, and the one-line credit."""
    return (f'<h2>Press and data</h2><p>The daily readings on this site are free to quote, chart or republish under '
            f'<a rel="noopener" href="{CC_BY}">CC BY 4.0</a>. Credit them in one line as: <strong>Source: {CREDIT}</strong>, '
            f'with a link to the page you used. The files: <a href="{BASE}data/rakuten-rates.csv">every Rakuten store reading (CSV)</a>, '
            f'<a href="{BASE}data/latest.json">today\'s readings in one file (JSON)</a>, '
            f'<a href="{BASE}data/rakuten-events.csv">Rakuten\'s promotions headline by day (CSV)</a> and '
            f'<a href="{BASE}data/card-offers.csv">Chase Sapphire welcome offers by day (CSV)</a>. '
            f'Anything else on this site may be quoted with a link to its page. '
            f'Questions about the data: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>')


def write_open_data():
    """data/card-offers.csv and data/rakuten-events.csv as read, and data/latest.json: the newest reading of every store,
    the stores that rose and fell against the reading before, the promotions headline and the Chase figures. Figures and
    page addresses only; no referral link."""
    import csv
    for name in ("card-offers.csv", "rakuten-events.csv"):
        f = ROOT / "research" / name
        if f.exists():
            write("data/" + name, f.read_text())
    out = {"publisher": NAME, "site": SITE, "license": CC_BY, "credit_as": f"Source: {CREDIT}",
           "how_read": "Once a day, at about 5 AM Pacific, a script reads each public page and records what it shows.",
           "date_read": None}
    try:
        rows = list(csv.DictReader(open(ROOT / "research" / "rakuten-rates.csv")))
        last = max(r["date"] for r in rows)
        out["date_read"] = last
        rk = {"date_read": last, "page": SITE + RATES_TODAY, "history": SITE + "data/rakuten-rates.csv",
              "rates": {r["store"]: r["rate"] for r in sorted(rows, key=lambda r: r["store"].lower()) if r["date"] == last}}
        rk["stores_read"] = len(rk["rates"])
        ch = _rate_changes()
        if ch and ch[-1]["day"] == last:
            move = lambda g: [{"store": x[1], "from": x[2], "to": x[3]} for x in g]
            rk.update({"compared_with": ch[-1]["prev"], "rose": move(ch[-1]["rose"]), "fell": move(ch[-1]["fell"]),
                       "unchanged": ch[-1]["held"], "changes_page": SITE + CHANGES_PATH})
        out["rakuten_store_rates"] = rk
    except Exception:
        pass
    e = _event_now()
    if e:
        out["rakuten_promotions"] = {"date_read": e["date"], "page": SITE + SALE_PATH, "page_read": e.get("page", ""),
                                     "headline": e["headline"], "stores_stated": e.get("stores_stated", ""),
                                     "end_date_stated": e.get("ends", "")}
        out["date_read"] = max(out["date_read"] or e["date"], e["date"])
    c = _card_now()
    if c:
        out["chase_sapphire_welcome_offers"] = {"date_read": c[0], "page": SITE + CARD_PATH, "offers": [
            {"card": r["card"], "read_from": "Chase's public page" if r["source"] == "public" else "a refer-a-friend page",
             "bonus_points": int(r["points"].replace(",", "")), "after_spending": r["spend"], "within_months": r["months"]}
            for r in c[1].values()]}
        out["date_read"] = max(out["date_read"] or c[0], c[0])
    bfl = befrugal_latest()
    if bfl:
        out["befrugal_store_rates"] = bfl
    write("data/latest.json", json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    # data/highs.json, data/movers.json and the page /data/ that lists every file (extras_data.py)
    extras_data.write_feeds(write, NAME, SITE, CC_BY, CREDIT, lambda store: (SITE + page_slug(store) + "/") if page_slug(store) else None)
    extras_data.write_embed(write, NAME, SITE, lambda store: (SITE + page_slug(store) + "/") if page_slug(store) else None)
    extras_data.write_data_index(write, layout, OUT, NAME, SITE, BASE, CC_BY, CREDIT)


def _blob_id(data):
    """The id git gives a file with these bytes, so a built file can be compared with the published copy without reading it."""
    import hashlib
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


# header and footer since 12-22, 6:35 PM: a new line in the footer reported all 247 pages as changed in a rehearsal, and tonight's two new pages would have stood among them
_CODE = re.compile(rb'<script(?![^>]*application/ld\+json)[^>]*>.*?</script>|<style.*?</style>|<link rel="stylesheet"[^>]*>|<meta name="robots" content="max-image-preview:large">|<p class="fine firstorder">.*?</p>|<div class="ratenow cardline">.*?</div>|<nav aria-label="Topics"[^>]*>.*?</nav>|<header class="site">.*?</header>|<footer class="site">.*?</footer>', re.S)   # the first-order tip stands on every page with a Rakuten button: not news either


def published_texts(ids):
    """git id -> the bytes of that file, all read in one go. An id git does not know is left out."""
    import subprocess
    try:
        raw = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, input="".join(i + "\n" for i in ids).encode(), capture_output=True, timeout=60).stdout
    except Exception:
        return {}
    out, at = {}, 0
    while at < len(raw):
        nl = raw.index(b"\n", at)
        head = raw[at:nl].split()
        if len(head) == 3 and head[2].isdigit():
            n = int(head[2])
            out[head[0].decode()] = raw[nl + 1:nl + 1 + n]
            at = nl + 1 + n + 1
        else:
            at = nl + 1
    return out


def published_before():
    """path inside docs/ -> id of the copy that was there before this build. It is taken from the last commit, which is
    what was last published, so a build run twice before publishing still reports every page that changed. Without git,
    it is read from the files in docs/ as they are before the build clears the folder."""
    out = {}
    try:
        import subprocess
        tree = subprocess.run(["git", "ls-tree", "-r", "HEAD", "--", "docs"], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
        for line in tree.splitlines():
            meta, _, path = line.partition("\t")
            if path.startswith("docs/"):
                out[path[5:]] = meta.split()[2]
    except Exception:
        out = {}
    if not out and OUT.exists():
        out = {str(f.relative_to(OUT)): _blob_id(f.read_bytes()) for f in OUT.rglob("index.html")}
    return out


_DATES = re.compile(rb"\d{4}-\d{2}-\d{2}(?:T[\d:.]+Z?)?|\d{8}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}(?:, \d{4})?"
                    rb"|(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day")


_ASK = re.compile(rb'<section class="related">.*?</section>|<div class="wrap narrow"><div class="ask".*?</script>|<p class="fine firstorder">.*?</p>(?:<script>.*?</script>)?|<div class="ratenow cardline">.*?</div>', re.S)


def retired_pages():
    """Forwarding pages for addresses this site no longer builds (owner chat 2026-12-21: /rakuten-big-deal-reveal-today/ stopped
    being built 14 days after its event ended and left 11 pages, and whatever an assistant or a search engine had stored,
    pointing at a 404).

    research/retired-pages.json: {"old-address/": {"to": "new-address/", "note": "one sentence a reader sees"}}. A forward is
    written only when today's build did not write the old address and did write the target, so a page that comes back takes
    its address back by itself. A forward is noindex, names the target as its canonical, and is in neither the sitemap nor
    llms.txt. Returns the addresses forwarded. Undo: delete the line from the file."""
    f = ROOT / "research" / "retired-pages.json"
    if not f.exists():
        return []
    done = []
    for old, v in json.loads(f.read_text()).items():
        to, note = v["to"], v.get("note", "This page has moved.")
        if (OUT / old / "index.html").exists() or not (OUT / to / "index.html").exists():
            continue
        (OUT / old).mkdir(parents=True, exist_ok=True)
        (OUT / old / "index.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="robots" content="noindex,follow"><title>{esc(note.split(". ")[0].rstrip("."))} | {NAME}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="{SITE}{to}">
<link rel="stylesheet" href="{BASE}style.css">
<meta http-equiv="refresh" content="0;url={BASE}{to}"></head>
<body><main><div class="wrap narrow"><p style="margin-top:80px">{esc(note)} <a href="{BASE}{to}">Continue to the page that has it now</a>.</p></div></main></body></html>
""")
        done.append(old)
    return done


def static_lastmod(paths, before, today):
    """path -> the day its built page last changed, for pages with no checked date of their own. Kept with each page's
    id in research/static-lastmod.json: a page whose built HTML is the same as last time keeps its day, one that differs
    gets today. A page seen for the first time takes the day its published copy last changed, when it is still the same."""
    try:
        seen = json.loads(LASTMOD_FILE.read_text())
    except Exception:
        seen = {}
    out = {}
    for u in paths:
        f = OUT / u / "index.html"
        if not f.exists():
            continue
        raw = f.read_bytes()
        h, e, day = _blob_id(raw), seen.get("/" + u), today
        # Since 2026-12-04 (outside review 6: 352 of 559 sitemap dates moved in one day while 471 of 498 rates had not):
        # a page counts as changed only when something other than its dates changed. "nid" is the page with every date
        # taken out; an entry written before this has no nid and is compared whole, once.
        old_nid = hashlib.sha1(_DATES.sub(b"", _ASK.sub(b"", raw))).hexdigest()  # the reader question box is chrome, not content
        # Since 2026-12-05 (outside audit 7: a cookie-notice edit moved 179 sitemap dates): only <main> counts, so a change to
        # the header, footer or scripts no longer looks like a changed page. An entry written before this is compared the old way, once.
        m_ = re.search(rb"<main.*?</main>", raw, re.S)
        nid = hashlib.sha1(_DATES.sub(b"", _ASK.sub(b"", m_.group(0) if m_ else raw))).hexdigest()
        if e and (e.get("nid") in (nid, old_nid) or (not e.get("nid") and e.get("id") == h)):
            day = e["date"]
        elif not e and before.get(u + "index.html") == h:
            try:
                import subprocess
                day = subprocess.run(["git", "log", "-1", "--format=%as", "--", f"docs/{u}index.html"], cwd=ROOT,
                                     capture_output=True, text=True, timeout=30).stdout.strip() or today
            except Exception:
                pass
        out["/" + u] = {"id": h, "nid": nid, "date": day}
    if out != seen:
        LASTMOD_FILE.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return {u: out["/" + u]["date"] for u in paths if "/" + u in out}


def build():
    before = published_before()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    write("style.css", served((ROOT / "style.css").read_text()))
    (OUT / ".nojekyll").write_text("")
    (OUT / "CNAME").write_text(DOMAIN + "\n")
    (OUT / "favicon.svg").write_text(FAVICON)
    make_logo()
    (OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)
    for extra in (ROOT / "static").glob("*") if (ROOT / "static").exists() else []:
        shutil.copy(extra, OUT / extra.name)

    pages, spanish = extras_spanish.apart([parse(p) for p in sorted((ROOT / "content").glob("*.md"))])   # the page in Spanish is in no card, count or list of the others
    release_store_pages()
    for p in pages:
        # rates.py writes this table and links only stores that have a slug of their own; link the released generated pages too
        if p["slug"] == "rakuten-cash-back-rates-today-by-store":
            for sl, g in GENERATED.items():
                p["body"] = p["body"].replace(f'\n| {g["store"]} | ', f'\n| [{g["store"]}](/{sl}/) | ', 1)
    (OUT / "og").mkdir()
    (OUT / "pin").mkdir()
    shutil.copy(og.make("default", "Cash back rates, bonuses and card fees, each with its source", "Independent. Sourced. Dated."), OUT / "og" / "default.png")
    for p in pages:
        shutil.copy(og.make(p["slug"], p["title"], TOPICS[p["topic"]]["label"]), OUT / "og" / (p["slug"] + ".png"))
        shutil.copy(og.make_pin(p["slug"], p["title"], TOPICS[p["topic"]]["label"], p["description"]), OUT / "pin" / (p["slug"] + ".png"))
    slugs = [p["slug"] for p in pages]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        raise SystemExit(f"duplicate slugs: {dupes}")
    LIVE_TOPICS.update(p["topic"] for p in pages)
    md = markdown.Markdown(extensions=["tables", "sane_lists"])
    today = str(date.today())

    # article pages
    for pg in pages:
        md.reset()
        parts = pg["body"].split("\n\n", 1)
        answer_html = md.convert(parts[0])
        md.reset()
        body_html = md.convert(parts[1] if len(parts) > 1 else "")
        body_html = body_html.replace("<table>", '<div class="tablewrap"><table>').replace("</table>", "</table></div>")
        body_html = re.sub(r'<a href="(https?://[^"]+)"', r'<a rel="noopener" target="_blank" href="\1"', body_html)
        if pg["slug"] == "rakuten-cash-back-rates-today-by-store" and "<table>" in body_html:
            # Owner chat 2026-12-20 (the owner: "fix the rate pages today"): look up one store in the 502-row table. Undo: rt_lookup_html returns "".
            _look = rt_lookup_html(date.fromisoformat(str(pg["checked"])).strftime("%B %-d, %Y"))
            if _look:
                body_html = _look + body_html.replace("<table>", '<table id="rt-all">', 1)
        hist = history_html(pg["slug"])
        if hist:
            body_html = body_html.replace("<h2>Quick answers</h2>", hist + "<h2>Quick answers</h2>", 1) if "<h2>Quick answers</h2>" in body_html else body_html + hist
        if pg["slug"] in extras_category.SLUGS:
            # owner 2026-12-14 (one move, one page): what each kind of item earns and what earns nothing, with the rate alert
            # and "what are you buying", directly under the short answer and the join buttons. Undo: extras_category.SLUGS = {}.
            body_html = extras_category.block(type("B", (), {"esc": staticmethod(esc), "BASE": BASE, "ALERTS_URL": ALERTS_URL, "item_list": staticmethod(item_list), "item_nothing": staticmethod(item_nothing)}), extras_category.SLUGS[pg["slug"]]) + body_html
        # engine desk 2026-12-15 (Perplexity): a date calculator, the one thing a summary cannot give. Undo: extras_payday.SLUGS = {}.
        body_html = extras_payday.put(pg["slug"], body_html, esc, *bonus_last_day())
        if pg["slug"] == extras_joined.SLUG:   # 2026-12-23: a line for each reader and "I joined on ...", inside the short answer
            answer_html += extras_joined.box()
        if pg["slug"] in HOLIDAY_SLUGS:
            # Outside review, Traffic Round 3: route Copilot's readers to a converting page. Cyber Monday is under E025 until 12-11.
            answer_html += holiday_today_html(with_join=pg["slug"] == "rakuten-black-friday-cash-back-2026")
        if pg["slug"] in HOLIDAY_SLUGS or pg["slug"] == "rakuten-cash-back-rates-today-by-store":
            answer_html += extras_reported.line(BASE)
        if pg["slug"] in HOLIDAY_SLUGS or pg["slug"] in ("rakuten-cash-back-rates-today-by-store", "when-do-rakuten-cash-back-rates-change"):
            answer_html += (f'<p><a href="{BASE}{HILO_PATH}">Which stores are at their highest Rakuten rate today, '
                            f'and which paid more earlier this week</a>.</p>')
        if pg["slug"] in HOLIDAY_SLUGS or pg["slug"] == "rakuten-rates-that-rose-on-cyber-monday-2026":   # not on the rates page since 2026-12-23
            answer_html += (f'<p><a href="{BASE}{AFTER_PATH}">After Cyber Monday: which stores kept the rate and which dropped, '
                            f'read every morning from December 1</a>.</p>')
        if pg["slug"] in HOLIDAY_SLUGS:
            grid, mark = holiday_grid_html(), HOLIDAY_SLUGS[pg["slug"]]
            if grid and mark in body_html:
                # Cyber Monday is over, so its readers get the join line before the long day-by-day table (night desk, 2026-12-04)
                body_html = body_html.replace(mark, (join_line() if pg["slug"] == "rakuten-cyber-monday-cash-back-2026" else "") + grid + mark, 1)
        checked = pg.get("checked", today)
        nice = date.fromisoformat(checked).strftime("%B %-d, %Y")
        path = pg["slug"] + "/"
        topic = TOPICS[pg["topic"]]
        # Store pages: the search title and a line under the answer carry the rate the tracker read most recently.
        seo_title, rate_line = pg["title"], ""
        sr = STORE_RATES.get(pg["slug"])
        if sr:
            store, rate, rday = sr
            d = date.fromisoformat(rday)
            low = _say(rate)
            stand = standing(pg["slug"])
            # The title test of 2026-11-28 (a dated rate in the search title for stores N to Z) ended 2026-12-01:
            # every hand-written page keeps its own title, the same as its <h1> and its Article headline.
            named = "" if re.match(r"rakuten-.+-cash-back-how-it-works$", pg["slug"]) else f" at {esc(store)}"   # a page about several stores says whose rate it is
            rate_line = (f'<p class="ratenow"><strong>Rate read from Rakuten{named} on {d.strftime("%B %-d, %Y")}: {esc(low)}.</strong> '
                         f'{esc(stand[1]) + " " if stand else ""}It can change within a day. '
                         f'<a href="{BASE}{HILO_PATH}">Which stores are at their highest rate today</a>. '
                         f'<a href="{BASE}rakuten-cash-back-rates-today-by-store/">Today\'s rates at every store we track</a>.</p>')
        td = store_today(pg)
        page_desc, modified = (td["description"], td["modified"]) if td else (pg["description"], checked)
        modified = max(modified, pg.get("bonus_read") or "")   # the page did change with this morning's reading of the bonus
        mt = None if td else multi_today(pg)
        if mt:
            # today's reading above an older hand-written answer (owner chat 2026-12-20); see multi_today()
            # Since 2026-12-22 the page's own answer comes first and the day's reading right under it: above it, the line had taken the place of
            # the sentence that answers the question, on 16 pages, three of which ChatGPT was sending people to.
            i = answer_html.find("</p>") + 4
            answer_html = answer_html[:i] + mt["html"] + answer_html[i:] if i > 3 else mt["html"] + answer_html
            modified = max(modified, mt["day"])
        if td:
            answer_html = (f'<p>{esc(td["sentence"])}{" " + esc(td["befrugal"]) if td["befrugal"] else ""}</p>'
                           + (f'<p>{esc(td["reported"])}</p>' if td["reported"] else "") + answer_html)
            two = bf_table_html(td["store"], td["rate"], td["day"])
            if two:
                body_html = body_html.replace("<h2>Quick answers</h2>", two + "<h2>Quick answers</h2>", 1) if "<h2>Quick answers</h2>" in body_html else body_html + two
        ld = [{
            "@context": "https://schema.org", "@type": "Article",
            "headline": pg["title"], "description": page_desc,
            "dateModified": modified, "datePublished": min(FIRST_PUBLISHED.get(pg["slug"], checked), checked), "image": SITE + "og/" + pg["slug"] + ".png",
            "mainEntityOfPage": SITE + path,
            "author": {"@type": "Organization", "name": NAME, "url": SITE + "about/"},
            "publisher": {"@type": "Organization", "name": NAME, "url": SITE},
        }, {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE},
                {"@type": "ListItem", "position": 2, "name": topic["label"], "item": SITE + topic["slug"] + "/"},
                {"@type": "ListItem", "position": 3, "name": pg["title"], "item": SITE + path},
            ]}]
        pairs = faq_pairs(pg["body"])
        if td:
            pairs = store_faq(pairs, td)
        if pairs:
            ld.append({
                "@context": "https://schema.org", "@type": "FAQPage",
                "mainEntity": [{"@type": "Question", "name": plain(q),
                                "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in pairs],
            })
        head = "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
        rel_html = related_html(pg, pages)
        body_html = chase_line_html(pg) + body_html
        disclosure = ""
        if pg["cta"]:
            disclosure = (f'<p class="disclosure">This page contains a referral link. We earn points or cash if you sign up '
                          f'through it. <a href="{BASE}disclosure/">How we earn</a>.</p>')
        stamp = f'Facts checked {nice}'
        if pg.get("public_read"):   # owner 2027-01-02: the Gold page compares two routes and only the public one was read in January: the title keeps the month of checked:, in which both were read
            stamp = f'Public offer read {date.fromisoformat(str(pg["public_read"])).strftime("%B %-d, %Y")}. Other facts checked {nice}'
        if pg.get("other_checked"):   # owner 2027-01-02: on the Amex link pages only the public offer was read on the newer day; "Facts checked" claimed the whole page
            stamp = f'Public offer read {nice}. Other facts checked {date.fromisoformat(str(pg["other_checked"])).strftime("%B %-d, %Y")}'
        if pg.get("bonus_read"):
            stamp = f'{"Rates and " if pg["with_rates"] and RATE_DAY == pg["bonus_read"] else ""}Rakuten\'s bonus read {date.fromisoformat(pg["bonus_read"]).strftime("%B %-d, %Y")}. Other facts checked {nice}'
        if sr and date.fromisoformat(sr[2]) > date.fromisoformat(str(pg.get("checked", sr[2]))):
            # the rate at the top was read this morning; the rest of the page keeps the day it was last read
            stamp = f'Rate read {date.fromisoformat(sr[2]).strftime("%B %-d, %Y")}. Other facts checked {nice}'
            seen = terms_seen.for_page(pg["slug"])
            if seen:   # owner 2026-12-23: the store's terms have a day of their own, moved by every morning on which their text was the same
                rate_day, terms_day = date.fromisoformat(sr[2]).strftime("%B %-d, %Y"), seen.strftime("%B %-d, %Y")
                stamp = (f'Rate and store terms read {rate_day}. Other facts checked {nice}' if rate_day == terms_day else
                         f'Rate read {rate_day}, store terms {terms_day}. Other facts checked {nice}')
        if mt:
            stamp = f'Rates read {mt["long"]}. Other facts checked {nice}'
        first = AMEX_FIRST and (pg["slug"] in AMEX_WORDS or pg["slug"] in AMEX_OFFER_PAGES)   # the join line above the answer on the screen, below it in the file; the disclosure line follows both
        december = amex_december_html(button=True) if first and pg["slug"] == AMEX_LINK_PAGE else ""
        if pg["slug"] in AMEX_DEC_ON:
            body_html = body_html.replace("<h2>Quick answers</h2>", amex_december_line("page") + "<h2>Quick answers</h2>", 1)
        content = (
            f'<div class="wrap narrow"><nav class="crumbs" aria-label="Breadcrumb"><a href="{BASE}">Home</a> <span>/</span> '
            f'<a href="{BASE}{topic["slug"]}/">{esc(topic["label"])}</a></nav>'
            f'<article class="prose"><h1>{esc(pg["title"])}</h1>{"<div class=" + chr(34) + "amexfirst" + chr(34) + ">" if first else ""}'
            f'<p class="meta"><span>{stamp}</span><span>{pg["minutes"]} min read</span>'
            f'<span><a href="{BASE}how-we-check-facts/">How we check facts</a></span></p>'
            f'{"" if first else disclosure}<div class="answer"><p class="eyebrow">The short answer</p>{answer_html}</div>{amex_join(pg["slug"]) + "</div>" + disclosure if first else ""}{rate_line}{"" if first else mini_cta(pg["cta"], store=sr or newest_reading(pg["slug"]))}{alert_box(*(ALERT_FOR.get(pg["slug"]) and (ALERT_FOR[pg["slug"]], RATE_HIST[ALERT_FOR[pg["slug"]]][max(RATE_HIST[ALERT_FOR[pg["slug"]]])]) or (sr or newest_reading(pg["slug"]) or (None, None))[:2]))}{qualify_html(pg)}{calc_link(pg)}'
            f'{december}{body_html}{cta_html(pg["cta"], pg["slug"])}'
            f'<figure class="pinimg"><img src="{BASE}pin/{pg["slug"]}.png" width="1000" height="1500" loading="lazy" '
            f'alt="{esc(pg["title"])}" data-pin-description="{esc(pg["description"])} We earn from referral links on our site.">'
            f'<figcaption>Save this answer for later</figcaption></figure></article>{rel_html}</div>'
        )
        write(path + "index.html", layout(f'{seo_title} | {NAME}', page_desc, content, path,
                                          head + f'<link rel="alternate" type="text/markdown" href="{BASE}{path}index.md">',
                                          og_type="article", image=f'og/{pg["slug"]}.png', canonical_to=canonical_target(pg, pages)))
        md_copy = store_page_md(pg, td) if td else page_md(pg)
        if december:   # the same words for whoever reads the page's text copy, without the button
            first_par, sep, rest = pg["body"].lstrip("\n").partition("\n\n")
            md_copy = md_copy.replace("\n\n" + pg["body"], "\n\n" + first_par + "\n\n" + amex_when() + sep + rest, 1)
        if mt:
            first, sep, rest = pg["body"].lstrip("\n").partition("\n\n")
            md_copy = md_copy.replace("\n\n" + pg["body"], "\n\n" + first + "\n\n" + mt["text"] + sep + rest, 1)
        if sr and not td:
            st = standing(pg["slug"])
            md_copy += (f'\nRate read from Rakuten on {sr[2]}: {sr[1]}. {st[1] + " " if st else ""}'
                        f'Stores at their highest rate today: {SITE}{HILO_PATH}\n')
        write(path + "index.md", md_copy)

    # topic hubs
    for key, t in TOPICS.items():
        items = [p for p in pages if p["topic"] == key]
        if not items:
            continue
        # Pulse 2026-12-04 (E036): on the card and other-sites hubs the dated referral-link pages come first. Hub landings
        # ended in 0 seconds with the referral page 3 to 10 cards down, while the referral-link pages are the ones that
        # get pressed. Order only: no card, title or link is added or removed. The Rakuten hub is left as it is while
        # E023 reads views of its referral page.
        if key in ("amex", "chase", "more"):
            items = sorted(items, key=lambda p: 0 if re.search(r"-referral-link-[a-z]+-20\d\d$", p["slug"]) else 1)
        if key == "rakuten" and RK_FIRST:
            items = sorted(items, key=lambda p: next((i for i, s in enumerate(RK_HUB_FIRST) if re.fullmatch(s, p["slug"])), 99))
        if key == "more" and MORE_FIRST:
            items = sorted(items, key=lambda p: next((i for i, s in enumerate(MORE_HUB_FIRST) if re.fullmatch(s, p["slug"])), 99))
        daily = daily_block_html(chase_last=RK_FIRST) if key == "rakuten" else daily_block_html(chase_only=True) if key == "chase" else ""
        ld = {"@context": "https://schema.org", "@type": "ItemList", "name": t["label"],
              "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["title"], "url": SITE + p["slug"] + "/"}
                                  for i, p in enumerate(items)]}
        # Night desk 2026-12-05 (queue, pulse 12-04 11:55 PM): the Other Amex cards hub had no referral page to lead to.
        # Read 12-05 on Amex's own page: the site's referral link lists the Gold and Blue Cash cards too. One dated line
        # linking the page that explains it; no button and no referral link added here.
        hubnote = (f'<p class="hubnote">Read December 5, 2026: the Amex referral link on this site opens the Platinum Card page, '
                   f'and its &ldquo;View Cards with Referral Offers&rdquo; list showed the Gold Card at &ldquo;as high as 100,000&rdquo; '
                   f'points after $8,000 of purchases in 6 months, on a card with a $325 annual fee, with Blue Cash Preferred and Blue Cash Everyday on the same list. '
                   f'Amex shows you your own offer before you accept; yours may be lower. '
                   f'<a href="{BASE}amex-referral-offer-how-it-works/">How an Amex referral offer works, with the offers of 13 cards</a></p>'
                   ) if key == "amexcards" else ""
        # Owner review 2026-12-11: the Amex Platinum referral-link page took 6 presses from 12 views Dec 4-10 (GA
        # referral_click), the best rate on the site, but neither the Chase hub nor the Other Amex cards hub linked to it.
        # One dated link line, no button. Undo: PLAT_HUB_LINK = False.
        if PLAT_HUB_LINK and key in ("chase", "amexcards"):
            hubnote += (f'<p class="hubnote">{"Weighing a Sapphire card against the Amex Platinum? " if key == "chase" else ""}'
                        f'{amex_tokens("The Amex Platinum offer, read {{amexpub:platinumday}} {{amexsrc:platinum|on the public card page|at SOURCE}}: {{amexpub:platinum}}.")} Amex shows you your own offer first. '
                        f'<a href="{BASE}amex-platinum-referral-link-december-2026/">Amex Platinum referral link against the public offer</a></p>')
        # the join block stands above the daily pages, its paragraph for people who are members already below them
        join, line, member = (mini_cta(["rakuten"]) if key == "rakuten" and RK_FIRST else mini_cta(["capitaloneshopping", "befrugal"]) if key == "more" and MORE_FIRST
                              else amex_join(AMEX_LINK_PAGE, " This page is information, not financial advice.") if key == "amex" and AMEX_FIRST else "").partition('<p class="fine member">')
        if key == "amex":
            hubnote += amex_december_html(button=False)
        if key == "rakuten" and spanish:
            hubnote += extras_spanish.hub_note(BASE)
        lead = sum(1 for p in items if any(re.fullmatch(s, p["slug"]) for s in MORE_HUB_FIRST)) if key == "more" and MORE_FIRST else 0
        content = (f'<div class="wrap"><section class="hubhead"><p class="eyebrow">Topic</p><h1>{esc(t["label"])}</h1>'
                   f'<p class="lede">{esc(t["blurb"])}</p>{join}{hubnote}{daily}{line}{member}</section>'
                   f'<div class="qgrid">{"".join(qcard(p) for p in items[:lead])}{DAILY_CARDS if lead else ""}{"".join(qcard(p) for p in items[lead:])}</div></div>')
        write(t["slug"] + "/index.html", layout(f'{t["label"]}: is it worth it? | {NAME}', t["blurb"], content, t["slug"] + "/",
                                                f'<script type="application/ld+json">{json.dumps(ld)}</script>'))

    # home
    newest = sorted(pages, key=lambda p: (p.get("bonus_read") or p.get("checked", ""), (ROOT / "content" / (p["slug"] + ".md")).stat().st_mtime), reverse=True)
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{SITE}{p['slug']}/</link><guid>{SITE}{p['slug']}/</guid>"
        f"<description>{esc(p['description'])}</description>"
        f"<pubDate>{date.fromisoformat(p.get('bonus_read') or p.get('checked', today)).strftime('%a, %d %b %Y')} 00:00:00 GMT</pubDate></item>\n"
        for p in spanish + newest[:30])   # one more, so that it takes no other page's place
    # the newest-pages RSS feed lives at rss.xml; feed.xml is the Atom feed of daily rate changes (changes_feed)
    write("rss.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{NAME}</title>'
                      f"<link>{SITE}</link><description>{esc(TAGLINE)}</description>\n{items}</channel></rss>\n")
    tcards = "".join(
        f'<a class="tcard" href="{BASE}{t["slug"]}/"><strong>{esc(t["label"])}</strong><span>{esc(t["blurb"])}</span>'
        f'<span class="more">All {sum(1 for p in pages if p["topic"] == k)} {esc(t["label"])} questions &rarr;</span></a>'
        for k, t in TOPICS.items() if any(p["topic"] == k for p in pages))
    # Home question cards, picked by a rule and never by hand: the most recently checked pages (ties go to the page
    # published last, then to the slug), at most HOME_PER_TOPIC from one topic, HOME_CARDS in all. Every other page is
    # one press away on its topic page, which the topic cards above link with their count.
    HOME_CARDS, HOME_PER_TOPIC = 8, 2
    picked, per_topic = [], {}
    # last in line, whatever its day: the page that the home page names under its buttons (extras_code.py, owner 2026-12-23)
    for p in sorted(pages, key=lambda p: (p["slug"] not in (extras_code.SLUG, extras_nofee.SLUG, "rakuten-sofi-400-december-30-2026"),
                                          p.get("bonus_read") or (p.get("other_checked") if p["slug"] != AMEX_LINK_PAGE else "") or p.get("checked", ""), FIRST_PUBLISHED.get(p["slug"], ""), p["slug"]), reverse=True):
        if per_topic.get(p["topic"], 0) < HOME_PER_TOPIC:
            per_topic[p["topic"]] = per_topic.get(p["topic"], 0) + 1
            picked.append(p)
        if len(picked) == HOME_CARDS:
            break
    # the "by kind of store" row is printed once on this page, under the rates table, not twice
    home_daily = daily_block_html().replace(category_links_html(), "") if category_links_html() else daily_block_html()
    home = f"""<section class="hero"><div class="wrap">
<p class="eyebrow">Independent. Sourced. Dated.</p>
<h1>Is it worth the fee?</h1>
{hero_bonus_html(pages) if HERO_ON else ''}
<p class="lede">Travel cards and programs sell a big number. We work out what it is worth for the way <em>you</em> travel, and we say so when the answer is no.</p>
<p class="herocta"><a class="btn" href="{BASE}fee-calculator/">Try the annual fee calculator</a> <a class="btn" href="{BASE}rakuten-cash-back-rates-today-by-store/">Today's Rakuten rates at {TRACKED} stores</a> <a class="btn" href="{BASE}rakuten-referral-link-december-2026/">New to Rakuten? The {next_terms.state().get("now", "$50")} referral bonus, read this month</a></p>
</div></section>
{home_rates_html()}
<section class="all homejoin"><div class="wrap narrow"><h2>New-member bonuses at the cash back sites</h2>
<p>Each is the program's own stated offer on the day given, and each has its own steps and deadline. All compared in one table: <a href="{BASE}cash-back-sign-up-bonuses-compared/">which cash back site has the biggest sign-up bonus</a>.</p>
{cta_html([k for k in ("rakuten", "capitaloneshopping", "befrugal") if k in LINKS])}</div></section>
<!--quick-answers-->
{amex_december_line("home")}<section class="dailysec"><div class="wrap">{home_daily}</div></section>
<section class="all hometopics"><div class="wrap"><h2>Every topic</h2>
<div class="tgrid">{tcards}</div></div></section>
<section class="all homeq"><div class="wrap"><h2>Recently checked answers</h2>
<div class="qgrid">{"".join(qcard(p) for p in picked)}</div>
<p class="homeall">{len(pages)} questions answered so far. Pick a topic above to see every one.</p></div></section>
<section class="how"><div class="wrap">
<h2>How every page works</h2>
<div class="feats">
<div><span class="num">1</span><h3>One question per page</h3><p>Each page answers a single, narrow question in its first two sentences.</p></div>
<div><span class="num">2</span><h3>Every number has a source</h3><p>Fees, credits and rules link to where we found them, with the date we checked.</p></div>
<div><span class="num">3</span><h3>"No" is an answer</h3><p>Every page says who should skip the card or program. Most people are not the target customer.</p></div>
</div></div></section>"""
    org = {"@context": "https://schema.org", "@type": "Organization", "name": NAME, "url": SITE,
           "logo": SITE + "logo.png", "email": EMAIL, "sameAs": SAME_AS}
    web = {"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": SITE}
    write("index.html", layout(f"{NAME}: cash back rates and card offers, read every morning",
                               "Rakuten and BeFrugal cash back rates by store, sign-up bonuses and card welcome offers, read from each program's own pages every morning and dated.", home, "",
                               "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in (org, web))))

    # static pages
    rows = "".join(f'<tr><td>{esc(v["name"])}</td><td>{esc(v["we_get"])}</td></tr>' for v in LINKS.values())
    fsa_none = (f' The page on <a href="{BASE}fsa-deadline-last-day-to-order/">FSA deadlines</a> has none, on purpose.'
                if (ROOT / "content" / "fsa-deadline-last-day-to-order.md").exists() else "")
    simple_page("about/", "About Worth the Fee",
                "Who runs Worth the Fee, what it reads every morning, how its pages are made and how it earns.", f"""
<p class="lede">{NAME} reads what cash back sites and stores say on their own pages, and writes it down with the day it was read. For cards it uses the card company's page where that can be read, and otherwise travel and finance publications, named on the page. Most pages answer one question, and the answer is sometimes "no, skip it".</p>
{what_is_read_html()}
<h2>Who runs it</h2>
<p>{NAME} is a small independent site, online since November 2026. One person runs it: a cardholder and a member of cash back sites it writes about, who wanted clearer math than the marketing gives. The name is not published here. What you can check is the work: the pages list their sources, and the daily readings are open files. The site is not owned by a bank, a card issuer, a store, a cash back site or a comparison company, and it does not take payment to feature or rank any product.</p>
<h2>How pages are made</h2>
<p>Pages are researched, drafted and checked with the help of AI tools, against the sources listed at the bottom of each page. Every number has to trace to a named source. <a href="{BASE}how-we-check-facts/">How we check facts</a> explains the rules.</p>
<h2>How it earns</h2>
<p>Nearly every page has an ordinary refer-a-friend link. When somebody joins Rakuten or another cash back site, or gets a card, through one of them, that company pays the person who runs this site a bonus. Every such link is labeled.{fsa_none} Which offer stands first on a page is our choice, and some pay us more than others. <a href="{BASE}disclosure/">How we earn</a> lists them all and what we get.</p>
{press_note_html()}
<h2>Get in touch</h2>
<p>Found a mistake or an out-of-date number? Write to <a href="mailto:{EMAIL}">{EMAIL}</a>. Corrections are the most useful mail we get.</p>""")
    simple_page("how-we-check-facts/", "How we check facts",
                "The rules Worth the Fee follows for sources, dates, corrections and what we will not claim.", f"""
<p class="lede">Cash back rates change every day, and card terms several times a year. These are the rules every page follows.</p>
<h2>Sources</h2>
<ul><li>The provider's own page comes first: the cash back site, the store, the card issuer, the program's terms, or its help center.</li>
<li>When the provider's page does not state something, or cannot be read, we use travel and finance publications and name them.</li>
<li>If two sources disagree, the page says so and does not pick one silently.</li>
<li>If we could not confirm something, the page says "not confirmed" or leaves it out.</li></ul>
<h2>Dates</h2>
<p>Every page that answers a question shows the date its facts were last checked. A page that has not been checked recently may be out of date, so always confirm on the provider's site before you apply or sign up.</p>
<h2>Daily readings</h2>
<ul><li>Rakuten's and BeFrugal's rates are read every morning, signed out. The page gives the day of the reading. A signed-in member may be shown a higher rate.</li>
<li>A missing morning is not filled in: the page keeps the last reading and its day.</li>
<li>"Up to" stays "up to": the full rate may hold for some items only.</li>
<li>We place no orders to test a rate. Whether an order earns it is up to the cash back site and its terms.</li></ul>
<h2>What we will not do</h2>
<ul><li>Promise a welcome offer amount. Issuers set offers per applicant and change them often.</li>
<li>Tell you to apply. We lay out the math and say who a product does not suit.</li>
<li>Hide a referral link. Every one is labeled where it appears.</li>
<li>Publish invented reviews, ratings or testimonials.</li></ul>
<h2>Corrections</h2>
<p>If you spot an error, write to <a href="mailto:{EMAIL}">{EMAIL}</a>. An error we can confirm is fixed on the page, with a new checked date. How soon is not promised, and the date on a page always shows how old its facts are.</p>
<h2>Not advice</h2>
<p>Pages are general information. They are not financial, tax or legal advice and do not take your circumstances into account.</p>""")
    simple_page("disclosure/", "How we earn",
                "Every referral link on Worth the Fee and what the site receives if you use it.", f"""
<p class="lede">{NAME} earns from refer-a-friend links. These are the ordinary links that companies give their own customers to share.</p>
<div class="tablewrap"><table><thead><tr><th>Link</th><th>What we get if you use it</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>What that means for you</h2>
<ul><li>You pay nothing extra. The company pays the reward.</li>
<li>You can always skip the link and go to the company's own site.</li>
<li>The offer you see through a referral link can be higher or lower than the public one. Compare both.</li>
<li>A referral link never decides what a page says. Several pages tell most readers not to sign up.</li>
<li>Which offer stands first on a page is our choice, and some pay us more than others.</li></ul>
<h2>What we do not do</h2>
<p>We are not paid by any company to write about it, and no company reviews or approves our pages. We do not sell placement, rankings or ratings.</p>""")
    def offer_related(k):
        """Up to 4 pages about the product in the box: its own words in the slug or title, never just the first by name."""
        words = OFFER_WORDS.get(k, [re.sub(r"[^a-z0-9]+", "", LINKS[k]["name"].lower())])
        flat = lambda t: re.sub(r"[^a-z0-9]+", "", t.lower())
        by_slug = {p["slug"]: p["title"] for p in pages}
        hits = [p for p in pages if any(w in flat(p["slug"]) or w in flat(p["title"]) for w in words)]
        # pages that carry this link come first, then the ones whose slug starts with the product, comparisons last
        hits.sort(key=lambda p: (k not in p["cta"], not any(flat(p["slug"]).startswith(w) for w in words), "-vs-" in p["slug"], p["slug"]))
        out = [(s, t or by_slug.get(s)) for s, t in OFFER_FIRST.get(k, []) if t or s in by_slug]
        out += [(p["slug"], p["title"]) for p in hits if p["slug"] not in {s for s, _ in out}]
        if not out:
            return ""
        return '<p class="fine">Related reading: ' + ", ".join(f'<a href="{BASE}{s}/">{esc(t)}</a>' for s, t in out[:4]) + "</p>"
    offer_boxes = "".join(cta_html([k]) + offer_related(k) for k in sorted(LINKS, key=lambda k: RK_FIRST and k != "rakuten"))
    simple_page("offers/", "Current referral offers",
                "Every referral link on Worth the Fee in one place, with what you get and what we get.", f"""
<p class="lede">Every refer-a-friend link on this site, in one place. Each box says what the offer was when we last checked and what we receive.</p>
<p class="disclosure">These are referral links. We earn points or cash if you sign up through one. Compare with the company's public offer first; it can be higher. <a href="{BASE}disclosure/">How we earn</a>.</p>
<p>Joining one of the cash back programs for the first time? <a href="{BASE}cash-back-sign-up-bonuses-compared/">The five sign-up bonuses side by side</a>, with what each asks you to do.</p>
<p>Each referral link or code, with the offer as last read: <a href="{BASE}rakuten-referral-link-december-2026/">Rakuten</a> &middot; <a href="{BASE}capital-one-shopping-referral-link-december-2026/">Capital One Shopping</a> &middot; <a href="{BASE}amex-platinum-referral-link-december-2026/">Amex Platinum</a> &middot; <a href="{BASE}amex-gold-referral-link-december-2026/">Amex Gold</a> &middot; <a href="{BASE}amex-blue-cash-referral-link-december-2026/">Amex Blue Cash</a> &middot; <a href="{BASE}chase-sapphire-preferred-referral-link-december-2026/">Chase Sapphire Preferred</a> &middot; <a href="{BASE}chase-sapphire-reserve-referral-link-december-2026/">Chase Sapphire Reserve</a> &middot; <a href="{BASE}chase-checking-referral-link-december-2026/">Chase checking</a> &middot; <a href="{BASE}befrugal-referral-link-december-2026/">BeFrugal</a> &middot; <a href="{BASE}fetch-referral-code-december-2026/">Fetch</a></p>
{offer_boxes}
<h2>Before you use one</h2>
<ul><li>Offers vary by applicant and change without notice. The company's page is the final word.</li>
<li>Read the page for that card or program first. Several tell most readers to skip it.</li>
<li>Do not apply for a card to earn a bonus you would have to overspend to reach.</li></ul>""")
    calc_js = json.dumps({k: {"card": v["card"], "fee": v["fee"], "cta": v.get("cta", k),
                              "button": LINKS[v.get("cta", k)]["button"],
                              # the plain link to the bank's own page, only where that page is about this same card
                              "pub": "" if k == "reserve" else public_link(v.get("cta", k)), "more": BASE + v["more"] + "/", "extras": v["extras"],
                              "credits": v["credits"]} for k, v in CALC.items()})
    simple_page("fee-calculator/", "Annual fee calculator: is the card worth it for you?",
                "Tick the credits you would really use on the Amex Platinum, Sapphire Reserve or Sapphire Preferred and see what the fee costs you.", f"""
<p class="lede">Pick a card, then score each credit by how much of it you would spend anyway. The calculator shows what the annual fee really costs you.</p>
<p class="disclosure">This page contains referral links. We earn points or cash if you sign up through one. <a href="{BASE}disclosure/">How we earn</a>. {calc_read()}</p>
<div class="calc" id="calc">
<div class="calctabs" role="tablist">{"".join(f'<button type="button" data-card="{k}">{esc(v["card"])}</button>' for k, v in CALC.items())}</div>
<div id="calcrows"></div>
<button type="button" class="calcrun" id="calcrun" tabindex="-1" aria-hidden="true" hidden></button>
<div class="calcout" id="calcout" aria-live="polite"><p class="eyebrow">Your number</p><p id="calcsum"></p><p id="calcverdict"></p>
<p id="calccta"></p><p class="fine" id="calcmore"></p></div>
</div>
<noscript><p>The calculator needs JavaScript. The same sums are on <a href="{BASE}amex-platinum-credits-real-value/">the Amex Platinum credits page</a> and <a href="{BASE}chase-sapphire-reserve-credits-real-value/">the Sapphire Reserve credits page</a>.</p></noscript>
{calc_december()}
<h2>How to score a credit</h2>
<ul><li><strong>All of it:</strong> you already pay for this, in the pieces the credit comes in.</li>
<li><strong>Half:</strong> you would use it sometimes, or would pay less for it yourself.</li>
<li><strong>None:</strong> you would not buy this without the credit.</li></ul>
<h2>What it leaves out</h2>
<p>Lounges and hotel status (on the cards that have them), travel insurance, points earned and any welcome offer are not counted, because their value depends on how you travel. If the result is below zero, the gap is what you would pay each year for those. This page is information, not financial advice.</p>
<script>
(function(){{
var D={calc_js},cur=null,state={{}},used=false,DEC={json.dumps(CALC_DEC)},ds=document.getElementById('decjan');
function dec(){{if(!ds)return;ds.hidden=cur!=='amex'||new Date()>=new Date(2027,0,1);var t=0;D.amex.credits.forEach(function(r,i){{if(DEC[r[0]])t+=DEC[r[0]]*state[i];}});
 document.getElementById('decsum').innerHTML=!used?'<strong>Score the credits above</strong> and your own December figure shows here.':t>0?'On your scores: up to <strong>'+money(t)+'</strong> before January 1, if every charge is made in time.':'On your scores none of the six would be used by December 31: <strong>waiting until January loses nothing here</strong>.';}}
var rows=document.getElementById('calcrows'),run=document.getElementById('calcrun');
if(window.IntersectionObserver)new IntersectionObserver(function(e){{run.classList.toggle('off',e[e.length-1].isIntersecting);}},{{threshold:0.3}}).observe(document.getElementById('calcout'));
run.addEventListener('click',function(){{document.getElementById('calcout').scrollIntoView({{block:'center'}});}});
function money(n){{return (n<0?'-':'')+'$'+Math.abs(Math.round(n)).toLocaleString('en-US');}}
function draw(k){{cur=k;state={{}};used=false;var c=D[k],h='';
 c.credits.forEach(function(r,i){{state[i]=0;
  h+='<div class="calcrow"><div><strong>'+r[0]+'</strong><span>Up to $'+r[1]+' a year. '+r[2].charAt(0).toUpperCase()+r[2].slice(1)+'</span></div><div class="seg" data-i="'+i+'">'+
   '<button type="button" data-v="0" class="on">None</button><button type="button" data-v="0.5">Half</button><button type="button" data-v="1">All</button></div></div>';}});
 rows.innerHTML=h;
 document.querySelectorAll('.calctabs button').forEach(function(b){{b.classList.toggle('on',b.getAttribute('data-card')===k);}});
 sum();}}
function sum(){{var c=D[cur],tot=0;c.credits.forEach(function(r,i){{tot+=r[1]*state[i];}});
 if(tot>0)used=true;
 if(cur==='amex')dec();else if(ds)ds.hidden=true;
 var net=tot-c.fee,box=document.getElementById('calcout');
 var go=function(cls,pos){{return '<a class="'+cls+'" rel="sponsored nofollow" data-go="'+c.cta+'" data-pos="'+pos+'" href="{BASE}go/'+c.cta+'/">'+c.button+'</a>';}};
 var more='Referral link: we earn if you are approved. <a href="'+c.more+'">How these credits work and who should skip the card</a>.';
 box.setAttribute('data-state',!used?'start':net>=0?'covers':'costs');
 run.hidden=!used;run.innerHTML='Credits '+money(tot)+': <strong>'+(net>=0?money(net)+' over the fee':'the card costs you '+money(-net))+'</strong>';
 if(!used){{
  document.getElementById('calcsum').innerHTML='Score the credits you would use anyway.';
  document.getElementById('calcverdict').textContent='The '+c.card+' has an annual fee of '+money(c.fee)+'. Your own number shows here as soon as you score a credit.';
  document.getElementById('calccta').innerHTML=go('calcquiet','calculator-start');
  document.getElementById('calcmore').innerHTML=more;return;}}
 document.getElementById('calcsum').innerHTML='Credits you would use: <strong>'+money(tot)+'</strong> a year. Annual fee: <strong>'+money(c.fee)+'</strong>. Net: <strong>'+money(net)+'</strong>.';
 document.getElementById('calcverdict').textContent=net>=0?
  'On your numbers the credits alone cover the fee. Check each one again against what you really spent last year before you rely on it.':
  'On your numbers the '+c.card+' costs you '+money(-net)+' a year after credits. It is worth it only if '+c.extras+' are worth that much to you.';
 document.getElementById('calccta').innerHTML=net>=0?go('btn','calculator')+c.pub:
  'On these numbers the card costs more than it returns. If you still want to read the offer: '+go('calcquiet','calculator-negative');
 document.getElementById('calcmore').innerHTML=more;}}
rows.addEventListener('click',function(e){{var b=e.target.closest('button[data-v]');if(!b)return;var s=b.parentNode;
 state[s.getAttribute('data-i')]=parseFloat(b.getAttribute('data-v'));
 s.querySelectorAll('button').forEach(function(x){{x.classList.toggle('on',x===b);}});sum();
 try{{if(window.gtag&&!window._cu){{window._cu=1;gtag('event','calculator_use',{{card:cur}});}}}}catch(err){{}}}});
document.querySelector('.calctabs').addEventListener('click',function(e){{var b=e.target.closest('button[data-card]');if(b){{draw(b.getAttribute('data-card'));history.replaceState(null,'','#'+b.getAttribute('data-card'));}}}});
var h=location.hash.replace('#','');draw(D[h]?h:'amex');
}})();
</script>""")
    analytics_note = ("This site uses Google Analytics to count visits and button clicks. Google sets cookies and processes "
                      "data under its own privacy policy. You can turn it off on the Cookies page, or block it with a browser setting or extension, and the site "
                      "works the same." if ANALYTICS else "This site does not currently use an analytics service.")
    simple_page("privacy/", "Privacy",
                "What Worth the Fee collects about visitors and what it does not.", f"""
<p class="lede">Short version: we do not ask for your name, we do not run ads, and we do not sell data.</p>
<h2>What this site collects</h2>
<ul><li><strong>Visit statistics.</strong> We count page views and clicks on referral buttons so we know which pages are useful. When a referral address of ours is opened from somewhere else, we count that opening and the website it came from, without anything about the visitor. If you use our <a href="{BASE}cash-back-button/">cash back button</a>, the shop's address stays in your browser. We count which shop on our list was asked for; for any other site we count only that it was not on the list. If an analytics service is in use, it is named below.</li>
<li><strong>Email you send us.</strong> If you write to {EMAIL}, we keep your message so we can reply.</li>
<li><strong>Rate alerts, if you ask for one.</strong> Many store pages can send you an email when Rakuten's rate at that store goes up. We then keep your email address, the store, the page and the day you asked, what you said you are buying if you chose something, and the last rate we wrote to you about. Nothing else is sent before you press Confirm in our first email. The address is used for these alerts only and given to nobody. Every alert has a link that stops it and deletes the entry with your address. An address that is not confirmed within 30 days is deleted too.</li></ul>
<p>We have no accounts, no comment forms and no newsletter.</p>
<h2>Analytics</h2>
<p>{analytics_note}</p>
<h2>When you click a referral link</h2>
<p>You leave this site and go to the company's own website. That company's privacy policy applies from then on. The company can tell that you arrived through our link; we are not told who you are, only (in some programs) that a referral succeeded.</p>
<h2>Other services</h2>
<p>The site is hosted on GitHub Pages and loads its typeface from Google Fonts. Both receive your IP address as part of delivering the page. Requests for a rate alert are kept in a Google spreadsheet in this site's own account.</p>
<h2>Contact</h2>
<p>Questions about privacy: <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>""")
    simple_page("cookies/", "Cookies",
                "Which cookies Worth the Fee sets, which the sites we link to set, and how to turn them off.", f"""
<p class="lede">Short version: this site sets analytics cookies only, you can turn them off here, and the site works the same without them.</p>
<h2>Cookies this site sets</h2>
<ul><li><strong>Google Analytics</strong> (names starting <code>_ga</code>, kept up to two years). They let us count visits and clicks on referral buttons. They do not tell us who you are.</li>
<li><strong>Your choice.</strong> Your answer to the cookie notice is kept in your browser's local storage, not in a cookie, so we do not ask again.</li>
<li><strong>The Rakuten button you pressed.</strong> Kept in this browser tab only, until you close it, so the page can show you what brings the bonus when you come back.</li></ul>
<p>We set no advertising cookies and run no ads.</p>
<h2>Turn analytics off</h2>
<p><button type="button" id="gaoff">Turn analytics off on this device</button> <span id="gastate"></span></p>
<p>If your browser sends the Global Privacy Control signal, analytics is already off and no notice is shown. A browser setting or extension that blocks Google Analytics works too.</p>
<h2>Cookies set by sites we link to</h2>
<p>When you click a referral link, you leave this site. The company you arrive at (for example Rakuten, TopCashback, Chase or American Express) sets its own cookies, including one that records that you came through our referral link so the referral can be credited. Those cookies are covered by that company's own cookie and privacy policies, and you can refuse them there.</p>
<h2>Contact</h2>
<p>Questions: <a href="mailto:{EMAIL}">{EMAIL}</a>. See also <a href="{BASE}privacy/">Privacy</a>.</p>
<script>(function(){{var b=document.getElementById('gaoff'),t=document.getElementById('gastate');function st(){{var o=false;try{{o=!!localStorage.getItem('wtf_noga');}}catch(e){{}}if(o||navigator.globalPrivacyControl){{t.textContent='Analytics is off on this device.';b.disabled=true;}}}}
b.addEventListener('click',function(){{try{{localStorage.setItem('wtf_noga','1');localStorage.setItem('wtf_cookie_seen','1');}}catch(e){{}}window['ga-disable-G-RQB06CSYNM']=true;st();}});st();}})();</script>""")
    # scoreboard(pages) is off: its numbers are the owner's and now live in the private repository.
    simple_page("contact/", "Contact",
                "How to reach Worth the Fee about a correction or a question.", f"""
<p class="lede">Write to <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
<p>Corrections come first. If a rate, fee or rule on a page is out of date, tell us which page and where you saw the new one. One person runs this site, so an answer can take a while and is not promised.</p>
<p>Writing an article? You may quote the readings for free. What we read, and the one-line credit, are on <a href="{BASE}about/">About {NAME}</a>.</p>
<p>We cannot give personal financial advice or tell you whether you will be approved for a card.</p>""")

    # redirects
    # 2026-12-24, 6:22 AM: a person who opened our Amex link on a phone got Amex's error page. While a link stands here, its /go/ page sends nobody on by itself: it says so and
    # offers the issuer's own page and the link. links.json stays as it is. When a person has seen the link work again, take the entry out.
    # 6:50 AM: taken out again: the link copied fresh from the account is the same, letter for letter, and the error came in a private Safari tab, where scripts of the page
    # arrived at do not see what stands behind the "?" of an address (Amex's code stands there).
    # 2026-12-28, 8 AM: sign-ups that do not look like people came in through this address, opened from outside our pages, so the owner's rule of 12-27 pauses it.
    # Since 1 PM no page has a button to it (extras_paused.py, NO_BUTTONS); whoever still opens the address reads that the link is paused. An entry with its own text goes in PAUSED too. Undo: take both entries out.
    global LINK_DOWN, PAUSED   # 12-29: the boxes outside this function ask for them too (cos_order_tip, extras_reasons.py)
    LINK_DOWN = {"capitaloneshopping": "December 28, 2026"}
    PAUSED = {"capitaloneshopping": ("Our Capital One Shopping link is paused",
                                     "We paused it on {day} while we check a problem with sign-ups. The reward comes only through a member's link and only for a first account. "
                                     "If you want it, ask a member you know, or wait. Do not open an account without a link first.")}
    # When a paused link comes back after odd sign-ups, its name goes in here in the same change: it then sends on only a person who pressed it on a page of ours.
    # Any other opening gets a page that leads to ours. Nothing stands here while the link is paused.
    GUARDED = set()
    # 2026-12-29: whoever opens the paused address by itself stood in Analytics as a visitor who stayed. Those openings are counted as go_direct already (below), so the
    # full counter runs here only for somebody who came from a page of ours.
    GO_COUNT = ("""<script>try{var h="";try{h=new URL(document.referrer).hostname}catch(z){}if(!/(^|\\.)itsworththefee\\.com$/.test(h))window["ga-disable-G-RQB06CSYNM"]=true}catch(e){}</script>\n""")
    for k, v in LINKS.items():
        url = esc(v["url"])
        # 2026-12-24: the jump is the first thing in the file, before any style or counter: the press was counted on the page it came from (referral_click). What stands
        # below shows only when a visitor is still here after 2.5 seconds (a very slow line, or the App Store's question).
        # 2026-12-27: 24 odd accounts appeared at one programme overnight and nobody could say by which road. An opening that does not come from a page of ours is counted
        # as "go_direct" with the link's name and the host it came from: one fixed number for everybody instead of a visitor's own, so nothing about a person is kept.
        # It is handed over while leaving and delays nothing; off for people who switched analytics off or send Global Privacy Control.
        road = (r"""try{var h="";try{h=new URL(document.referrer).hostname}catch(z){}if(!/(^|\.)itsworththefee\.com$/.test(h)&&/(^|\.)itsworththefee\.com$/.test(location.hostname)"""
                r"""&&!navigator.globalPrivacyControl&&!localStorage.getItem("wtf_noga"))navigator.sendBeacon("https://www.google-analytics.com/g/collect?v=2&tid=G-RQB06CSYNM&cid=1.1&sid=1&en=go_direct"""
                f"""&dl="+encodeURIComponent(location.origin+"/go/{k}/")+"&ep.link={k}&ep.from="+encodeURIComponent(h||"none"))}}catch(e){{}}""")
        jump = f'<script>{road}</script>\n' if k in PAUSED else "" if k in LINK_DOWN else f'<script>{road}location.replace({json.dumps(v["url"])})</script><noscript><meta http-equiv="refresh" content="0;url={url}"></noscript>\n'
        if k == "amex":   # 2026-12-24, the owner's decision: without a referrer a private Safari tab shows Amex's page the whole address, code included; with one it shows an error
            jump = '<meta name="referrer" content="no-referrer">\n' + jump
        if k in GUARDED and k not in LINK_DOWN:
            jump = extras_paused.guard_jump(road, v["url"])
        page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
{jump}<meta name="robots" content="noindex,nofollow"><title>Opening {esc(v["name"])}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>:root{{color-scheme:light dark}}body{{margin:0;font:17px/1.6 -apple-system,system-ui,sans-serif;background:#fff;color:#111827}}.go{{max-width:26rem;margin:0 auto;padding:18vh 20px 40px;text-align:center}}.go h1{{font-size:1.5rem;line-height:1.25;margin:0 0 .5rem}}.go .btn{{display:block;margin:1.4rem 0;padding:1rem 1.2rem;border-radius:12px;background:#1d4ed8;color:#fff;font-weight:700;font-size:1.1rem;text-decoration:none}}.go a{{color:#1d4ed8}}.go small{{opacity:.8}}@media(prefers-color-scheme:dark){{body{{background:#0f1520;color:#e5e7eb}}.go a{{color:#93b4ff}}}}.go .btn{{color:#fff}}{"" if k in LINK_DOWN else ".go{opacity:0;animation:s .2s 2.5s forwards}@keyframes s{to{opacity:1}}"}</style>
{(GO_COUNT if k in PAUSED else "") + ANALYTICS if k in LINK_DOWN else ""}</head>
<body><main><div class="go"><h1>Taking you to {esc(v["name"])}</h1>{"<p>On an iPhone, tap Open when it asks to open the App Store.</p>" if k == "fetch" else ""}<a class="btn" rel="sponsored nofollow" href="{url}">Open {esc(v["name"])}</a><p><small>This is a referral link: we may earn a bonus.</small></p></div></main></body></html>"""
        if k in PAUSED:
            head, why = PAUSED[k]
            t_ = extras_paused._terms()
            page = re.sub(r'(?s)<div class="go">.*?</div>', lambda m:
                          f'<div class="go"><h1>{esc(head)}</h1><p>{esc(why.format(day=LINK_DOWN[k]))}</p>'
                          + (f"<p>Open now: Rakuten gives a new member who joins through a member's link {t_[0]} after {t_[1]} of qualifying purchases within {t_[2]} days. Last day to join: {next_terms.join_by()}.</p>" if next_terms.join_by() else "") +
                          f'<a class="btn" rel="sponsored nofollow" data-go="rakuten" data-pos="paused" href="{BASE}go/rakuten/">{esc(LINKS["rakuten"]["button"])}</a><p><small>Referral link: we earn if you sign up.</small></p>'
                          f'<p><a href="{BASE}rakuten-cash-back-rates-today-by-store/">See what your store pays at Rakuten today</a></p></div>', page, count=1).replace(f"<title>Opening {esc(v['name'])}</title>", f"<title>{esc(head)}</title>")
        elif k in GUARDED and k not in LINK_DOWN:
            page = extras_paused.guard_page(page, v["name"], BASE)
        elif k in LINK_DOWN:
            page = re.sub(r'(?s)<div class="go">.*?</div>', lambda m:
                          f'<div class="go"><h1>This referral link showed an error</h1>'
                          f'<p>When we opened it on {LINK_DOWN[k]}, the page at American Express said that something was wrong. We are looking into it.</p>'
                          f'<a class="btn" rel="nofollow" href="{esc(public_url(k))}">See the card at American Express</a><p>We earn nothing there, and the welcome offer can differ from the one we describe.</p>'
                          f'<p><a rel="sponsored nofollow" href="{url}">Try the referral link anyway</a>. We may earn a bonus if you are approved through it.</p></div>', page, count=1)
        write(f"go/{k}/index.html", page)

    write("404.html", layout(f"Page not found | {NAME}", "Page not found.",
                             f'<div class="wrap narrow"><article class="prose"><h1>Page not found</h1>'
                             f'<p id="moved">That address has no page. The pages people ask for most:</p>'
                             f'<ul><li><a href="/rakuten-cash-back-rates-today-by-store/">Rakuten cash back rates today, by store</a></li>'
                             f'<li><a href="/rakuten-sign-up-bonus-today/">The Rakuten sign-up bonus, read today</a></li>'
                             f'<li><a href="/cash-back-sign-up-bonuses-compared/">Cash back sign-up bonuses compared</a></li>'
                             f'<li><a href="/which-cash-back-site-pays-most-today/">Which cash back site pays most today</a></li></ul>'
                             f'<p><a href="{BASE}">See all questions</a>.</p></article></div>'
                             # An address an assistant gave a reader that has no page (pulse 12-05: one AI landing on /rakuten-cash-back-rates)
                             # goes on to the page that answers it, after the visit is counted with its true source. Add a line per address seen.
                             '<script>(function(){var m={"/rakuten-cash-back-rates":["/rakuten-cash-back-rates-today-by-store/","Rakuten cash back rates today, by store"],"/best-buy-cash-back":["/rakuten-best-buy-cash-back-how-it-works/","Rakuten cash back at Best Buy"],"/store/bloomingdales.com":["/rakuten-bloomingdales-cash-back-how-it-works/","Rakuten cash back at Bloomingdale\'s"],"/store/skinceuticals":["/rakuten-cash-back-rates-today-by-store/","Rakuten cash back rates today, by store"]};'
                             'var p=location.pathname.replace(/\\/+$/,"").toLowerCase(),t=m[p];if(!t)return;var e=document.getElementById("moved");'
                             'if(e){e.textContent="Opening: ";var a=document.createElement("a");a.href=t[0];a.textContent=t[1];e.appendChild(a);}'
                             'setTimeout(function(){location.replace(t[0]+location.search);},1500);})();</script>',
                             "404.html", noindex=True))

    has_hist = rate_history_page()
    hilo = hilo_page()
    after = after_page()
    card = card_offer_page()
    sale = sale_today_page()
    cats = category_pages()
    changes = changes_page()
    bfpage = befrugal_page()
    changes_feed()
    extras_search.write_pages()
    stores = sorted((g["store"].lower(), sl, r) for sl, g in GENERATED.items() if (r := store_page(sl)))
    extras_claims.write_data(extras_tools._b())   # data/rakuten-claims.json; its look-up is placed last, below (extras_claims.py)
    extras_fsa.write_data(extras_tools._b())   # data/fsa-plans.json: which day counts at each FSA plan (extras_fsa.py)
    extras_tools.write_pages()   # the order calculator on store pages, tools.js and the payout dates calendar file (extras_tools.py)
    statics = ([SALE_PATH] if sale else []) + ([CHANGES_PATH] if changes else []) + ([BF_PATH] if bfpage else []) + [c[2] for c in cats] + (["rakuten-rate-history/"] if has_hist else []) + ([HILO_PATH] if hilo else []) + ([AFTER_PATH] if after else []) + ([CARD_PATH] if card else []) + ["", "offers/", "fee-calculator/", "about/", "how-we-check-facts/", "disclosure/", "privacy/", "cookies/", "contact/"] + [t["slug"] + "/" for k, t in TOPICS.items() if k in LIVE_TOPICS]
    bfstores = extras_befrugal.write_pages()   # BeFrugal's rate at every store today (extras_befrugal.py)
    statics += [extras_befrugal.PATH] + extras_befrugal.STORE_PATHS if bfstores else []
    extras_offers.write_pages()   # the day's program readings on the bonus comparison page and the Chase page (extras_offers.py)
    statics += extras_chase.write_pages()   # one page per Sapphire card from the day's readings, linked from the combined page and the hub (extras_chase.py)
    statics += extras_thresholds.write_pages()   # stores at 10% and 15% or more today, and travel sites at 10% or more (extras_thresholds.py)
    statics += extras_cos.write_pages()   # Rakuten and Capital One Shopping at every store read on both today, and data/capital-one-shopping-rates.csv (extras_cos.py)
    statics += extras_compare.write_pages()   # which of Rakuten, BeFrugal and Capital One Shopping pays most at each store read on all three (extras_compare.py)
    extras_tools._picker(extras_tools._b())   # the look-up again, now that the overview page of extras_compare.py stands (2027-01-01)
    statics += extras_streaks.write_pages()   # how long each Rakuten rate has lasted, and the stores where Rakuten's rate is above BeFrugal's today (extras_streaks.py)
    statics += extras_reveal.write_pages()   # today's store in Rakuten's Holiday Big Deal Reveal, Part 2, with the rate read that morning (extras_reveal.py)
    statics += extras_exclusions.write_pages()   # what each store's Rakuten terms exclude, one line per store (extras_exclusions.py)
    statics += extras_order.write_pages()   # the calculator that takes the store and the amount from its address (extras_order.py, owner 2026-12-23)
    # Home: one line of links to the pages rebuilt from this morning's readings by the extras modules (they are built after
    # the home page, so the line is put in afterwards). Without it nothing on the site but the sitemap links to them.
    _labels = {"rakuten-big-deal-reveal-today/": "today's Big Deal Reveal store",
               "rakuten-stores-at-10-percent-cash-back-today/": "stores at 10% or more today",
               "rakuten-stores-at-15-percent-cash-back-today/": "stores at 15% or more today",
               "rakuten-travel-sites-10-percent-or-more-today/": "travel sites at 10% or more today",
               # owner 2026-12-14: once the Capital One Shopping reader is off, the link says these are its last readings
               "rakuten-vs-capital-one-shopping-rates-today/": extras_cos.link_label(
                   "Rakuten against Capital One Shopping at each store today",
                   "Rakuten against Capital One Shopping at each store, as last read {long}"),
               "which-cash-back-site-pays-most-today/": "which cash back site pays most at each store today",
               "stores-where-rakuten-beats-befrugal-today/": "stores where Rakuten is higher than BeFrugal today",
               "how-long-has-each-rakuten-rate-lasted/": "how long each rate has lasted",
               "rakuten-exclusions-by-store/": "what earns no cash back, by store"}
    _links = [f'<a href="{BASE}{k}">{v}</a>' for k, v in _labels.items() if (OUT / k / "index.html").exists()]
    _home = OUT / "index.html"
    _mark = '<section class="dailysec">'
    if _links and _mark in _home.read_text():
        _line = (f'<section class="all homemore"><div class="wrap narrow"><p>More pages rebuilt from the daily readings: '
                 + ", ".join(_links) + ".</p></div></section>\n")
        _home.write_text(_home.read_text().replace(_mark, _line + _mark, 1))
    retired_pages()   # after the home line above, which lists a daily page only while its own file exists
    statics += extras_offers.PAGE_PATHS   # one page per program whose bonus was read: Fetch, BeFrugal (extras_offers.py)
    statics += extras_data.write_fact_sheet(write, layout, NAME, SITE, BASE, DOMAIN, EMAIL, CC_BY, CREDIT, LINKS)   # /ai-facts/, and /data/ for the sitemap
    write_open_data()
    moved = static_lastmod(statics, before, today)
    urls = [(u, moved.get(u, today)) for u in statics] + [(p["slug"] + "/", page_lastmod(p, today)) for p in pages + spanish]
    urls += [(sl + "/", r[2]) for _, sl, r in stores]
    # A page closed to Google (googlebot noindex) or to everyone is left out of the sitemap: listing it there tells Google
    # "crawl this" and "do not index this" at once (outside audit 7, 2026-12-05: 169 of 568 sitemap URLs were closed pages).
    # Bing still learns of them from the links on open pages (they are left out of the IndexNow list too, since that list is built from these URLs).
    def _open(u):
        f = OUT / u / "index.html"
        return not f.exists() or not re.search(r'<meta name="(robots|googlebot)" content="[^"]*noindex', f.read_text())
    urls = [(u, d) for u, d in urls if _open(u)]
    # Owner 2026-12-18: a page whose canonical names another page is not listed either (it would say "keep me" and "keep that one").
    _away = {p["slug"] + "/" for p in pages if canonical_target(p, pages)}
    urls = [(u, d) for u, d in urls if u not in _away]
    # Traffic Rounds 1-2 (2026-12-06): the sitemap names only the pages worth Google's crawl (see google_keep above).
    import subprocess
    _new7 = {l.split("/")[-1][:-3] for l in subprocess.run(["git", "log", "--since=7.days", "--diff-filter=A", "--name-only", "--format=", "--", "content"],
             capture_output=True, text=True, cwd=ROOT).stdout.split() if l.endswith(".md")}
    # Owner 12-07: the build runs before the commit, so a page written today is not yet in git; count untracked and staged files too.
    _new7 |= {l.split("/")[-1][:-3] for l in (subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", "content"],
              capture_output=True, text=True, cwd=ROOT).stdout + subprocess.run(["git", "diff", "--cached", "--diff-filter=A", "--name-only", "--", "content"],
              capture_output=True, text=True, cwd=ROOT).stdout).split() if l.endswith(".md")}
    _hubs = {"", "offers", "fee-calculator", "about", "how-we-check-facts", "disclosure", "privacy", "cookies", "contact", "ai-facts", "data"} | {t["slug"] for t in TOPICS.values()}
    def _worth(u):
        s = u.strip("/")
        if s in GOOGLE_CLOSED_1221 and s not in PROTECTED_SLUGS:
            return False
        if s in GOOGLE_LATER and not google_keep(s) and date.today().isoformat() <= "2026-12-28":
            return False
        return (google_keep(s) or s in _hubs or s in _new7
                or re.search(r"referral|vs-public|vs-signing-up|sign-up-bonus|welcome-offer", s) is not None)
    # The owner 12-07 ("unhide the store pages from Google now"): every open page is listed again, so Google and IndexNow learn of them today.
    # The owner 12-08 12:05 PM: trimmed again, with the Google-only noindex above.
    # The owner 2026-12-10 ("Yes, do it"): Google has shown the site 0-2 times a day since 11-29 and indexes 26 pages. Every open
    # page that fails the same test as the sitemap (no GA visit in 28 days, not a hub, not protected, not a referral or bonus
    # page, not new this week) is closed to Google too, hand-written card and store pages included, so Google judges the
    # site by the pages people use. Bing and the AI readers still read every page. Undo: CLOSE_UNREACHED = False. Read 12-24.
    CLOSE_UNREACHED = True
    if CLOSE_UNREACHED:
        for u, _d in urls:
            f = OUT / u / "index.html"
            if not _worth(u) and f.exists():
                t = f.read_text()
                if GOOGLE_NOINDEX not in t:
                    f.write_text(t.replace("<head>", "<head>" + GOOGLE_NOINDEX, 1))
        # owner 2026-12-21: the Dec 10 trim closed pages Google was holding, and nothing said so for eleven days
        _held = ROOT / "research" / "private" / "google-held.csv"
        if _held.exists():
            _shut = [r["page"] for r in csv.DictReader(open(_held)) if r["page"] != "HOME" and (OUT / r["page"] / "index.html").exists() and not _worth(r["page"])]
            print("WARNING: Google holds these pages and the build closes them to it: " + ", ".join(_shut) if _shut else "pages Google holds: all open to it")
    urls = [(u, d) for u, d in urls if _worth(u)]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"<url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n"
    write("sitemap.xml", sm)
    ai_bots = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-SearchBot', 'Claude-User', 'PerplexityBot', 'Perplexity-User', 'Google-Extended', 'Applebot-Extended', 'bingbot', 'CCBot', 'meta-webindexer', 'meta-externalfetcher', 'Bravebot', 'DuckAssistBot', 'YouBot', 'Applebot']
    robots = "User-agent: *\nAllow: /\nDisallow: /go/\n\n" + "".join(
        f"User-agent: {b}\nAllow: /\nDisallow: /go/\n\n" for b in ai_bots) + f"Sitemap: {SITE}sitemap.xml\n"
    write("robots.txt", robots)
    # llms.txt: what is read every morning comes first, each line with the day's figure, then the main guides and tools,
    # then every other page under "Optional", which a reader short of room may skip.
    by_slug = {p["slug"]: p for p in pages}
    newest_day = max((h[-1][0] for h in STORE_HISTORY.values() if h), default=today)
    llms = (f"# {NAME}\n\n> {TAGLINE} Each page that answers a question does so in its first two sentences, cites its sources and "
            f"gives the date it was checked. Referral links are disclosed: buttons, and on some pages the rates in a table, are this site's own refer-a-friend links, marked sponsored.\n\n"
            f"Every page has a Markdown copy at its URL plus index.md. Readings are free to quote (CC BY 4.0); credit as: Source: {CREDIT}\n\n"
            + extras_data.llms_facts_line(SITE, NAME) + _with_hilo(live_tokens(extras_offers.llms_answers(SITE, OUT), "llms.txt")) +
            f"## Live daily data\n\nRead once a day at about 5 AM Pacific and rebuilt after every reading. Newest store reading: {newest_day}.\n\n")
    if card:
        llms += f"- [{card[0]}]({SITE}{CARD_PATH}): {card[1]} Readings as CSV: {SITE}data/card-offers.csv\n"
    llms += extras_chase.llms_line(SITE)
    llms += extras_offers.llms_line(SITE)
    llms += extras_thresholds.llms_line(SITE)
    llms += extras_cos.llms_line(SITE)
    llms += extras_compare.llms_line(SITE)
    llms += extras_streaks.llms_line(SITE)
    llms += extras_reveal.llms_line(SITE)
    llms += extras_exclusions.llms_line(SITE)
    if sale:
        llms += f"- [{sale[0]}]({SITE}{SALE_PATH}): {sale[1]} Readings as CSV: {SITE}data/rakuten-events.csv\n"
    if RATES_TODAY[:-1] in by_slug:
        tp = by_slug[RATES_TODAY[:-1]]
        # Owner 2026-12-08 (huddle): include the generated store pages read the same day, as home_rates_html does,
        # so this line names the same top store as the 10%+ lines above it (it said Viator 10% while McAfee read 95%).
        _day = next(iter(STORE_RATES.values()))[2] if STORE_RATES else None
        _all = [(_pct(r) or 0, s) for s, r, _ in STORE_RATES.values()]
        _all += [(_pct(h[-1][1]) or 0, g["store"]) for g in GENERATED.values()
                 if (h := STORE_HISTORY.get(g["key"], [])) and h[-1][0] == _day]
        top = sorted(_all, reverse=True)[:1]
        llms += (f'- [{tp["title"]}]({SITE}{RATES_TODAY}): {tp["description"]}'
                 + (f" Highest headline rate read: {top[0][0]:g}% at {top[0][1]}." if top else "") + "\n")
    if changes:
        llms += f"- [{changes[0]}]({SITE}{CHANGES_PATH}): {changes[1]}\n"
    if bfpage:
        llms += f"- [{bfpage[0]}]({SITE}{BF_PATH}): {bfpage[1]} Readings as CSV: {SITE}data/befrugal-rates.csv\n"
    if bfstores:
        llms += f"- [{bfstores[0]}]({SITE}{extras_befrugal.PATH}): {bfstores[1]} Readings as CSV: {SITE}data/befrugal-rates.csv\n"
        llms += extras_befrugal.llms_line(SITE)
    if hilo:
        llms += f"- [{hilo[0]}]({SITE}{HILO_PATH}): {hilo[1]}\n"
    if after:
        llms += f"- [{after[0]}]({SITE}{AFTER_PATH}): {after[1]}\n"
    if has_hist:
        llms += f"- [Rakuten cash back rate history by store]({SITE}rakuten-rate-history/): {has_hist}\n"
    for c in cats:
        llms += f"- [{c[0]}]({SITE}{c[2]}): {c[1]}\n"
    llms += (f"- [Today's readings in one file (JSON)]({SITE}data/latest.json): every store's rate today, the stores that rose and fell, "
             f"the promotions headline and the Chase Sapphire figures.\n"
             + extras_data.llms_data_lines(OUT, SITE) +
             f"- [Every Rakuten store reading (CSV)]({SITE}data/rakuten-rates.csv): columns date, store, rate. Also on GitHub: https://github.com/DPWonder/rakuten-cash-back-rates\n"
             f"- [Daily rate changes (Atom feed)]({SITE}feed.xml): one entry per reading, with the counts of stores up and down.\n\n")
    core = [by_slug[s] for s in LLMS_CORE if s in by_slug]
    llms += (f"## Core guides and tools\n\n- [Annual fee calculator]({SITE}fee-calculator/): tick the credits you would use on the Amex Platinum, "
             f"Sapphire Reserve or Sapphire Preferred and see what the fee costs you.\n"
             + extras_order.llms_line(SITE) +
             f"- [Current referral offers]({SITE}offers/): every referral link on the site, with what you get and what we get.\n"
             + "".join(f'- [{p["title"]}]({SITE}{p["slug"]}/): {p["description"]}\n' for p in core)
             + f"- [How we check facts]({SITE}how-we-check-facts/)\n- [How we earn]({SITE}disclosure/)\n- [About]({SITE}about/)\n\n")
    # Owner 2026-12-08 (D2, the owner 11:22 AM): llms.txt stays at or under 30 KB so the answers and the main guides are what an
    # assistant reads; the one-line catalog of every other page moves to the top of llms-full.txt ("## Page index").
    listed = {p["slug"] for p in core} | {RATES_TODAY[:-1]}
    catalog = ""
    for k, t in TOPICS.items():
        for p in pages:
            if p["topic"] != k or p["slug"] in listed:
                continue
            catalog += (f'- [{p["title"]}]({SITE}{p["slug"]}/): ' + f'{page_summary(p)}\n')
    catalog += "".join(f"- [{r[0]}]({SITE}{sl}/): {r[1]}\n" for _, sl, r in stores)
    llms, moved_down = tighten_llms(llms, cats)
    catalog += moved_down
    llms += (f"## Optional\n\n- [Every other page, one line each with today's figure, then the full text of every page]"
             f"({SITE}llms-full.txt): {catalog.count(chr(10))} more pages (store rates, card offers, referral rules).\n")
    if len(llms.encode()) > 30000:
        print(f"WARNING llms.txt is {len(llms.encode())} bytes, over the 30 KB ceiling: shorten a line above ## Optional")
    write("llms.txt", llms)
    # llms-full.txt opens with the Markdown copy of every page built from the morning's readings
    daily_md = [(OUT / u / "index.md").read_text() for u in
                ([CARD_PATH] if card else []) + ([SALE_PATH] if sale else []) + ([CHANGES_PATH] if changes else [])
                + ([BF_PATH] if bfpage else []) + ([extras_befrugal.PATH] if bfstores else []) + ([HILO_PATH] if hilo else []) + ([AFTER_PATH] if after else []) + (["rakuten-rate-history/"] if has_hist else [])
                + [c[2] for c in cats]]
    write("llms-full.txt", f"# {NAME}: full text\n\n> {TAGLINE}\n\n## Page index\n\n{catalog}\n---\n\n" + "\n---\n\n".join(
        daily_md + [(OUT / p["slug"] / "index.md").read_text() for p in pages] + [r[3] for _, _, r in stores]))
    print(f"quick join line on {quick_join()} pages")
    print(f"first-order tip under the Rakuten button on {first_order_tip()} pages")
    print(f"order tip under the Capital One Shopping button on {cos_order_tip()} pages")
    print(f"claim look-up on {extras_claims.place(extras_tools._b())} page")   # after the join line, whose place depends on how far the first button is from the answer
    print(f"FSA look-up on {extras_fsa.place(extras_tools._b())} page")
    print(f"first order at this store answered on {first_order_at_store()} store pages")
    print(f"rates by kind of item on {item_rates_on_store_pages()} store pages")
    print(f"card offer, public page and calculator set to the page's own card on {own_card_links()} pages")
    print(f"what the card you pay with adds, on {card_line()} pages")
    print(f"offer for people who have Rakuten already on {member_offer()} pages about rates")   # last: the lines above look for their place beside the tip
    print(f"store look-up straight under the short answer on {lookup_first()} page")
    home_answers()
    print(f"the reader's own order: one line with a finished link on {extras_order.place()} pages")   # after every section it stands beside
    print(f"promo code or cash back: {extras_code.place()}")   # after every line that looks for its place beside the join button: the box takes that button in
    print(f"Amex cards with no annual fee: {extras_nofee.place()}")
    print(f"browser extensions that pay: {extras_ext.place()}")   # after every line that looks for its place beside the join button: its cards take the order tips in
    print(f"New Year's sale: {extras_newyear.place()}")
    print(f"bonuses without a bank account: {extras_need.place()}")
    print(f"does my shopping reach the bonus: {extras_reach.place()}")
    print(f"Honey leaves Firefox, sentence on the home page: {extras_honey.place(extras_newyear.x._b())}; bookmark button: {extras_honey.button(extras_newyear.x._b())}")
    print(f"Cash back button: {extras_button.place()}")
    print(f"Sale day: {extras_saleday.place()}")
    print(f"What do you want to do, home page: {extras_ways.place()}")   # after every sentence on the home page stands
    print(f"Button: {extras_saleday.button_up()}")
    print(f"Paused link: {extras_paused.place({k: LINK_DOWN[k] for k in PAUSED})}")
    print(f"Two ways on the join pages of the paused link: {extras_twoways.place(PAUSED)}")
    print(f"Somebody who joined lately reads that the bonus still counts: {recent_joiner(LINK_DOWN)} pages")
    print(f"Join box on the first phone screen: {extras_firstscreen.place()}")
    print(f"Join box that speaks to the order in hand: {extras_storeorder.place()}")
    print(f"Bonuses at a glance: {extras_glance.place()}")
    print(f"Old readings folded away: {len(extras_oldreads.place())} pages")   # behind a line in the visitor's browser; not a word changes (owner 2027-01-01)
    print(f"A reason to join for each kind of reader: {extras_reasons.place()}")   # after the box of the order in hand, which it leaves alone
    print(f"Sent something back, what is left: {extras_return.place()}")   # after the boxes that look for their place beside the answer
    print(f"A way to pass the page on: {extras_passon.place()}")
    print(f"Tick boxes and calendar files of the 2027 credits: {extras_credits.place()}")
    print(f"The trip sum: {extras_trip.place()}")
    print(f"Rakuten's last day moved, said under the answer: {extras_extended.place()}")   # after the join box, which looks for its place beside the answer
    print(f"Other cards behind the Amex link: {extras_amexback.place()}")
    print(f"The last day, kept by the reader: {extras_lastday.place()}")
    print(f"First order: {extras_firstorder.place()}")   # last: it only adds one script to pages that carry a Rakuten button
    print(f"In Spanish: {extras_spanish.place(spanish)}")   # after every step that adds a box to all pages: its boxes are its own
    # the pages whose built HTML differs from the copy last published: the only ones search engines are told about
    changed = [u for u, _ in urls if before.get(u + "index.html") != _blob_id((OUT / u / "index.html").read_bytes())]
    # Owner 2026-12-22: a script or style that sits in every page is not news. Its repair would have told Bing and IndexNow that
    # 600 pages are new and pushed the pages that did change out of the day's quota. Compared: the page without its code
    # (structured data stays in). The sitemap has done the same since 2026-12-05 (static_lastmod). The question box at the foot
    # is left out too: a new contact address in it would have reported 600 pages (owner 2026-12-22). And the cards of other pages at the
    # foot: they carry the neighbor's rate of the morning since 2026-12-23, which is news of that page, not of this one.
    # And the two lines about the paused link (owner 2026-12-28): the same words on 128 pages, news of none of them.
    bare = lambda x: re.sub(rb'<p class="offnow".*?</p>|<!--paused:\d+-->', b"", _CODE.sub(b"", _ASK.sub(b"", x)), flags=re.S)
    old = published_texts([before[u + "index.html"] for u in changed if u + "index.html" in before])
    quiet = {u for u in changed if before.get(u + "index.html") in old
             and bare(old[before[u + "index.html"]]) == bare((OUT / u / "index.html").read_bytes())}
    if quiet:
        print(f"{len(quiet)} pages differ only in their scripts, styles, menu, footer, question box or the cards of other pages: not reported to search engines")
    changed = [u for u in changed if u not in quiet]
    (ROOT / "changed-urls.txt").write_text("".join(SITE + u + "\n" for u in changed))
    # Owner 2026-12-22: a hand-written page that is closed to Google only (googlebot noindex) is open to Bing and to the assistants, but its news never
    # reached them: the page on returned gifts was rewritten and IndexNow, which Google does not take part in, was not told. publish.sh sends these too.
    listed_, moved_ = {u for u, _ in urls}, []
    for u in [*(p["slug"] + "/" for p in pages), extras_order.SLUG + "/"]:   # the calculator is no page of content/, and new: closed to Google until somebody has opened it
        f = OUT / u / "index.html"
        if u in listed_ or u in _away or not f.exists() or before.get(u + "index.html") == _blob_id(f.read_bytes()):
            continue
        if re.search(r'<meta name="robots" content="[^"]*noindex', f.read_text()):
            continue   # closed to everybody
        moved_.append(u)
    old = published_texts([before[u + "index.html"] for u in moved_ if u + "index.html" in before])
    moved_ = [u for u in moved_ if not (before.get(u + "index.html") in old and bare(old[before[u + "index.html"]]) == bare((OUT / u / "index.html").read_bytes()))]
    (ROOT / "changed-closed.txt").write_text("".join(SITE + u + "\n" for u in moved_))
    # Owner 2026-12-08 (huddle): the pages Bing should get first: new pages, protected pages and hand-written pages re-checked today.
    try:
        prot = set(json.loads((ROOT / "research/private/protected.json").read_text()))
    except Exception:
        prot = set()
    fresh = {p["slug"] + "/" for p in pages if str(p.get("bonus_read") or p.get("checked", "")) == str(date.today())}
    first = [u for u in changed if (u + "index.html") not in before or u.rstrip("/") in prot or u in fresh]
    (ROOT / "changed-first.txt").write_text("".join(SITE + u + "\n" for u in first))
    if (ROOT / "research" / "private" / "protected.json").exists() and BUILD_LISTS:
        lists = json.dumps(BUILD_LISTS, indent=0, sort_keys=True) + "\n"
        if not BUILD_LISTS_FILE.exists() or BUILD_LISTS_FILE.read_text() != lists:
            BUILD_LISTS_FILE.write_text(lists)
    (ROOT / "urls.txt").write_text("\n".join(SITE + u for u, _ in urls) + "\n")
    stale = store_freshness_problems(pages)
    if stale:
        raise SystemExit("store pages disagree with the newest reading:\n - " + "\n - ".join(stale))
    print(f"built {len(pages)} pages and {len(stores)} store pages from the readings -> {OUT}; {len(changed)} of {len(urls)} pages changed")


if __name__ == "__main__":
    build()
