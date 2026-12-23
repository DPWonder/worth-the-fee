"""Which day counts at the reader's own FSA plan: the look-up and the two lists on /fsa-deadline-last-day-to-order/.

Owner 2026-12-22. Every page about FSA deadlines ends with "ask your plan", and so did ours. The plan companies and the states say on public pages which day counts for
something bought (or say nothing about it), until when the money can be spent and until when it can be claimed; nobody had put them side by side. Read page by page, by
two readers a row: research/fsa-plans.csv. When a store charges the card: research/fsa-stores.csv.

  lines(d, plan, store, late, today)   the look-up's sentences, written once more in extras_fsa.js; research/private/fsa_same.py compares the two. Two readers went
                                       through them on December 22 (44 and 18 points): a purchase in person is the one way that is right under every rule,
                                       and no day is called the last one without what it is the last day of
  said(d), tokens(text)                {{fsa:said}}: how many plans name which day, for the page's own text
  faults()                             rows that must not go out: an unknown word, a missing link, a date of another year, two readers who disagree
  write_data(b), place(b)              called by build.py like those of extras_claims.py

The page has no button and no link that pays us ("cta: none"), and neither has this box. Undo: ON = False."""
import csv
import html
import json
import re
from datetime import date, timedelta
from pathlib import Path

ON = True
ROOT = Path(__file__).parent
PAGE, DATA, JS = "fsa-deadline-last-day-to-order", "data/fsa-plans.json", ROOT / "extras_fsa.js"
PLANS, STORES = ROOT / "research" / "fsa-plans.csv", ROOT / "research" / "fsa-stores.csv"
AGAIN = ROOT / "research" / "fsa-again.csv"      # for whom the money that is left moves into the next year, plan by plan (owner 2026-12-23)
NOTICES = ROOT / "research" / "fsa-notices.csv"  # the way to the account is closed for some days: name, the last of these days, our sentence, the page that says it
YEAR_END, LATE, MOST = date(2026, 12, 31), date(2027, 3, 15), 680        # the day most plans end; the most that can move from 2026 into 2027 (IRS)
GONE = date(2027, 5, 1)                         # by then the last claims for 2026 are in: the box leaves the page
SAYS = {"buy": "the day you buy", "order": "the day you order", "pay": "the day you pay", "charge": "the day the card is charged", "ship": "the day the order ships", "receive": "the day you receive the order"}
CELL = {"buy": "Day you buy", "order": "Day you order", "pay": "Day you pay", "charge": "Day the card is charged", "ship": "Day it ships", "receive": "Day you receive it", "split": "Two different days", "service": "Not stated", "unsaid": "Not stated"}
STATE_WHO = "The state plan of "          # not "for state employees": in South Carolina teachers are in it, in North Carolina universities and some charter schools (second reader, December 22, 11:29 PM)
IN_IT = "in this plan: the state's own workers and, in some states, those of schools, colleges or towns"
SAME_DAY = ("DoorDash", "Uber Eats", "Shipt", "Gopuff")
CLOSED = {"HealthEquity": ["WageWorks"], "Inspira Financial": ["PayFlex"], "Navia": ["Navia Benefit Solutions"], "TASC": []}      # their own pages do not let a reader's program in (December 22, 2026)
EYE = re.compile(r"glasses|eye|lens|contacts|warby|zenni|optical", re.I)      # stores for glasses and contacts: a plan's rule for "over-the-counter products" does not name them
ITEM = re.compile(r"\b(items?|products?|merchandise|suppl(y|ies)|(eye)?glasses|contacts|lenses|medicines?|over-the-counter|purchases?|purchased|orders?|ordered)\b", re.I)
NAMES_DAY = {"buy": r"\b(buy|bought|purchas\w*)\b", "order": r"\border(s|ed)?\b(?! to\b)", "pay": r"\b(pay|paid|payment)\b", "charge": r"\b(charg\w+|debit\w*|swip\w+|process\w*)\b", "ship": r"\bship\w*\b",
             "receive": r"\b(receiv\w+|arriv\w+|deliver\w*|provided|picked up|in hand)\b"}      # the word a reader's quote has to hold for its day
OLD_CAPS = (500, 550, 570, 610, 640, 660)            # the most that could be carried over in earlier years: a page that names one of these speaks of another year
WHEN = {"order": "charges the card when you order", "ship": "charges the card only once the order has shipped", "pickup": "charges the card when you pick the order up", "delivery": "charges the card on the day of delivery"}
QUESTIONS = "What is the last day I can buy something? Which day counts for an online order: the order, the charge, the shipment or the delivery? Until when can I send in claims?"
STATES = dict(p.split("=") for p in ("AL=Alabama|AK=Alaska|AZ=Arizona|AR=Arkansas|CA=California|CO=Colorado|CT=Connecticut|DE=Delaware|DC=District of Columbia|FL=Florida|GA=Georgia|HI=Hawaii|ID=Idaho|"
    "IL=Illinois|IN=Indiana|IA=Iowa|KS=Kansas|KY=Kentucky|LA=Louisiana|ME=Maine|MD=Maryland|MA=Massachusetts|MI=Michigan|MN=Minnesota|MS=Mississippi|MO=Missouri|MT=Montana|NE=Nebraska|NV=Nevada|"
    "NH=New Hampshire|NJ=New Jersey|NM=New Mexico|NY=New York|NC=North Carolina|ND=North Dakota|OH=Ohio|OK=Oklahoma|OR=Oregon|PA=Pennsylvania|RI=Rhode Island|SC=South Carolina|SD=South Dakota|"
    "TN=Tennessee|TX=Texas|UT=Utah|VT=Vermont|VA=Virginia|WA=Washington|WV=West Virginia|WI=Wisconsin|WY=Wyoming").split("|"))


def _long(day):
    return (day if isinstance(day, date) else date.fromisoformat(day)).strftime("%B %-d, %Y")


def _short(day):
    return (day if isinstance(day, date) else date.fromisoformat(day)).strftime("%b %-d, %Y")


def _iso(s):
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _more(end):
    """The last day a grace period can run to: the 15th of the third month after the plan year, "up to 2 1/2 months" (IRS Publication 969)."""
    m = end.month + 3
    return date(end.year + (m - 1) // 12, (m - 1) % 12 + 1, 15)


def _read(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)]


def _wrong(r, plan):
    """What keeps a row off the page, in words; empty when it can go out."""
    out, link = [], r.get("url_day" if plan else "url", "")
    if not r.get("name"):
        out.append("no name")
    if not link.startswith("https://") or re.search(r"/go/|amazon\.|archive\.org|rakuten|ebates", link):
        out.append("no link to the page")
    if not _iso(r.get("read_at", "")[:10]):
        out.append("no day of reading")
    if "second" in r and r["second"].lower().strip(" .") != "agree":
        out.append("the second reader does not agree")
    if plan:
        if r["which_day"] not in CELL:
            out.append(f"which_day {r['which_day']!r}")
        words = r.get("which_words", "read by the owner")
        if not words.startswith("read by the owner"):      # a reader's row: the page's own words have to carry it; what the owner read at the source is marked so (owner-plans.csv)
            if r["which_day"] in SAYS:
                if not re.search(NAMES_DAY[r["which_day"]], words, re.I) or not ITEM.search(words):
                    out.append("its words do not name something bought and this day")
                if re.search(r"\bnot (when|(on )?the (day|date))\b[^.]{0,60}" + NAMES_DAY[r["which_day"]], words, re.I):
                    out.append("its words deny this day")
                if re.search(r"receipts? (must|has to|needs)|must show|documentation|has to show", words + " " + r.get("note", ""), re.I):
                    out.append("a list of what a receipt must show is no rule: read it by hand")
            if _iso(r["grace"]) and _iso(r["grace"]) != _more(_iso(r["ends"]) or YEAR_END):
                out.append(f"grace {r['grace']}: not the 15th of the third month: read it by hand")
            if r.get("year", "") in ("", "undated") and (_iso(r["grace"]) or _iso(r["claims_until"])):
                out.append("a day from a page without a year: read it by hand")
        if r["which_day"] == "split" and not r.get("says"):
            out.append("two days in its own papers: that needs a sentence of ours")
        if r["kind"] not in ("company", "state", "federal", "public") or (r["kind"] == "state" and r["state"] not in STATES):      # public: a university system or another public employer with a plan of its own
            out.append("kind or state")
        end = _iso(r["ends"])
        if not end and (r["ends"] != "employer" or r["kind"] != "company"):      # a state without such a plan would come in as a plan otherwise
            out.append(f"ends {r['ends']!r}")
        if end and not YEAR_END <= end <= date(2027, 12, 31):      # a plan year that ended before December: the one that runs now ends later, so read that day
            out.append(f"ends {end}: not the plan year that runs now")
        for k, words in (("grace", ("no", "employer", "unsaid")), ("claims_until", ("employer", "unsaid"))):
            day = _iso(r[k])
            if not day and r[k] not in words:
                out.append(f"{k} {r[k]!r}")
            if day and (day <= (end or YEAR_END) or day > date(2027, 12, 31)):
                out.append(f"{k} {day}: not after the end of the plan year, or too late")
        grace, claims, c = _iso(r["grace"]), _iso(r["claims_until"]), r["carryover"].replace("$", "")
        if grace and grace > _more(end or YEAR_END):
            out.append(f"grace {grace}: later than any grace period can run ({_more(end or YEAR_END)}); a day for claims?")
        if grace and claims and claims < grace:
            out.append("claims end before the grace period does")
        if c.isdigit() and int(c) in OLD_CAPS and r.get("year", "") != "2026":      # a plan may set less than the IRS allows: Kentucky's page for 2026 says $660 in so many words
            out.append(f"carryover {c}: the amount of an earlier year")
        if re.search(r"\bno (health ?care |medical |state )?(FSA|flexible spending)|(does not|doesn't) offer|not offered|offers (none|no )", r.get("note", ""), re.I):
            out.append("the remark says there is no FSA: read it by hand")
        if r.get("year", "") not in ("2026", "2027", "2026-27", "2026-2027", "undated", "") and (grace or claims or c.isdigit()):
            out.append(f"its dates are of a page about {r['year']}")
        if c not in ("no", "employer", "unsaid") and not (c.isdigit() and 0 < int(c) <= MOST):
            out.append(f"carryover {r['carryover']!r}")
        if grace and c.isdigit():
            out.append("grace period and carryover together: the IRS allows one of the two")
    else:
        if r["charged"] not in ("order", "ship", "pickup", "delivery", "unsaid"):
            out.append(f"charged {r['charged']!r}")
        if r["fsa_card"] not in ("yes", "no", "unsaid"):
            out.append(f"fsa_card {r['fsa_card']!r}")
        if r.get("year", "") not in ("", "2026"):
            out.append(f"read on a page of {r['year']}")
        if r["last_day"] and not (_iso(r["last_day"]) and date(2026, 12, 1) <= _iso(r["last_day"]) <= YEAR_END):
            out.append(f"last_day {r['last_day']!r}")
    return out


def faults():
    """[(file, name, what is wrong)] of the rows that stay off the page."""
    return [(path.name, r.get("name") or "?", "; ".join(w)) for path, plan in ((PLANS, True), (STORES, False)) for r in _read(path) for w in [_wrong(r, plan)] if w]


def _again():
    """{plan: row} of research/fsa-again.csv. again: "must" (it moves only for people who sign up again), "no" (also for people who do not), "or" (signing up again saves a smaller balance too),
    "ask" (its papers do not settle it) or empty; least: the smallest balance that moves; fee: taken from an account without a new sign-up; note: for the table; more: one sentence of ours;
    before, after: both sentences by hand, for a plan with conditions of its own (Rhode Island: only once; Michigan: one more year; Wisconsin: what is there on March 31; Utah: not at every employer)."""
    out = {}
    for r in _read(AGAIN):
        if r["again"] not in ("must", "no", "or", "ask", "") or not (r["least"].isdigit() or r["least"] == "") or not (r["again"] or r["least"] or r["before"]) or r["again"] in ("or", "ask") and not r["least"] or bool(r["before"]) != bool(r["after"]) or not r["url"].startswith("https://") or not _iso(r["read_at"]):
            raise SystemExit(f"research/fsa-again.csv: {r['name']!r} is not in order")
        out[r["name"]] = r
    return out


def moving(g, c, end):
    """(before, after): what becomes of the money that is left, for a plan whose papers say for whom it moves. The same sentence twice when the plan year ends in summer.
    Every sentence names the job: who leaves, retires or goes on unpaid leave mostly loses what is left (second reader, December 23)."""
    n, again, e = g["least"], g["again"], _long(YEAR_END)
    if g["before"]:
        if any(f"${c}" not in g[k] for k in ("before", "after")):
            raise SystemExit(f"research/fsa-again.csv: {g['name']!r} names another amount than research/fsa-plans.csv (${c})")
        return g["before"], g["after"]
    fee, more = " Without a new sign-up the plan can take a small fee from it every month." if g["fee"] else "", f" {g['more']}" if g["more"] else ""
    if end != YEAR_END:
        t = f"If you stay in the job, up to ${c} can move into the plan's next year" + (f", if at least ${n} is left" if n else "") + {"must": ", but only if you sign up again.", "no": ", even if you do not sign up again.", "": "."}[again] + fee + more
        return t, t
    if again == "must":
        return (f"If you stay in the job, up to ${c} moves into 2027, but only if you signed up for a 2027 account.{more} Not signed up, or more than ${c} left? Spend by {e} what would be lost.",
                f"If you still work there, up to ${c} of what was left moves into 2027, but only if you signed up for a 2027 account.")
    if again == "or":
        return (f"Up to ${c} moves into 2027 if you stay in the job and signed up for 2027. Not signed up? Then at least ${n} must be left. Less than that, or more than ${c}? Spend by {e} what would be lost.",
                f"Up to ${c} of what was left moves into 2027 if you still work there and signed up for 2027. Not signed up? Then at least ${n} must have been left.")
    if n and again == "no":
        return (f"Up to ${c} moves into 2027 if you stay in the job and at least ${n} is left, even if you did not sign up for 2027. Less than ${n} left? Spend all of it by {e}. More than ${c}? Spend what is above that.",
                f"Up to ${c} of what was left moves into 2027 if at least ${n} was left and you still work there, even if you did not sign up for 2027.")
    if n:
        return (f"Up to ${c} can move into 2027 if you stay in the job and at least ${n} is left. Not signed up for 2027?{more} Ask, or spend it by {e}, like anything above ${c} or under ${n}.",
                f"Up to ${c} of what was left can move into 2027 if you still work there and it was at least ${n}. Not signed up for 2027?{more} Ask before you count on it.")
    return (f"If you stay in the job, up to ${c} moves into 2027, even if you did not sign up for 2027.{fee}{more} More than ${c} left? Spend the rest by {e}.",
            f"If you still work there, up to ${c} of what was left moves into 2027, even if you did not sign up for 2027.{fee}{more}")


def data():
    """{plans, stores}: what the look-up loads, without our notes and without the second reader's."""
    plans, stores, again = {}, {}, _again()
    notes = {r["name"]: r for r in _read(NOTICES)}
    for r in _read(PLANS):
        if _wrong(r, True):
            continue
        state = STATES.get(r["state"]) if r["kind"] == "state" else ""
        end, grace, c = _iso(r["ends"]), _iso(r["grace"]), r["carryover"].replace("$", "")
        x = {"who": f"{STATE_WHO}{state}" if state else r["name"], "kind": r["kind"], "day": r["which_day"], "grace": r["grace"], "carry": int(c) if c.isdigit() else c, "claims": r["claims_until"],
             "url": r["url_day"], "read": r["read_at"][:10]}
        also = [a.strip() for a in r["also"].split(";") if a.strip()] + ([r["name"]] if state else [])
        x.update({k: v for k, v in (("also", also), ("ends", str(end) if end else ""), ("where", r["where"].rstrip(".")), ("runs", r["runs"]),
                                    ("dates", r["url_dates"] if r["url_dates"].startswith("https://") and r["url_dates"] != r["url_day"] else ""),
                                    ("says", r.get("says", "")), ("nocard", r.get("nocard", "")), ("moves", r.get("moves", "")), ("noeyes", 1 if r.get("noeyes") else ""), ("for", r.get("for", ""))) if v})      # three sentences of ours, only where we know more: owner-plans.csv
        g = again.pop(r["name"], None)
        if g and not isinstance(x["carry"], int):
            raise SystemExit(f"research/fsa-again.csv: {r['name']} moves no amount by research/fsa-plans.csv")
        if g:
            x["moves"], x["moved"] = moving(g, x["carry"], end)
            x["again"] = f"{g['least']} {g['again']}".strip()      # "must", "no", "50 no", "50 or", "25 ask", "25", ""
            if g["note"].startswith("once"):
                x["once"] = 1
            if g["url"] not in (x["url"], x.get("dates")):
                x["paper"] = [g["url"], g["read_at"][:10]]      # the page that says for whom the rest moves, when it is not one of the two linked already
            if g["note"].endswith("canceled? ask"):
                x["unless"] = "canceled for the new year? ask"
        w = notes.pop(r["name"], None)
        if w:
            x["notice"] = [w["text"], w["until"], w["url"]]
        plans[f"{state}: state plan" if state else r["name"]] = x
    if again:
        raise SystemExit(f"research/fsa-again.csv: not in the list of plans: {', '.join(again)}")
    if notes:
        raise SystemExit(f"research/fsa-notices.csv: not in the list of plans: {', '.join(notes)}")
    for r in _read(STORES):
        if not _wrong(r, False):
            stores[r["name"]] = {"charged": r["charged"], "card": r["fsa_card"], "url": r["url"], "read": r["read_at"][:10], **{k: v for k, v in (("last", r["last_day"]), ("more", r.get("more", "")), ("eye", 1 if EYE.search(r["name"]) else "")) if v}}
    return {"year_end": str(YEAR_END), "closed": {n: also for n, also in CLOSED.items() if n not in plans}, "plans": dict(sorted(plans.items(), key=lambda p: p[0].lower())), "stores": dict(sorted(stores.items(), key=lambda p: p[0].lower()))}


def _left(n):
    return "today is the last day. Do it well before midnight, the store's clock may be ahead of yours" if n == 0 else f"{n} day{'' if n == 1 else 's'} left"


def asks(x):
    """True when the reader has to say whether there is a grace period: the plan's own page does not settle it. A plan with a carryover has none (the IRS allows one of the two)."""
    if not x or x["kind"] == "company":
        return not x or x["grace"] != "no"
    return x["grace"] != "no" and not _iso(x["grace"]) and not isinstance(x["carry"], int) and (_iso(x.get("ends", "")) or YEAR_END) == YEAR_END


def last_day(x, late):
    """The last day to buy the box works with: the plan's own where its page names one, March 15, 2027 where the reader says there is a grace period, else December 31, 2026."""
    if late and asks(x):
        return LATE
    return (_iso(x["grace"]) or _iso(x.get("ends", "")) or YEAR_END) if x and x["kind"] != "company" else YEAR_END


def lines(d, plan, store, late, today):
    """[(label, text, more)]: the answer for one plan and one store. The first line has no label and is set larger; more = 1 goes into the closed part.
    plan and store: a name of the lists, "" when nothing is typed, "?" when something is typed that is not on the list. late: the reader says the plan has a grace period.
    Third writing, December 22, 11 PM: until then the reader typed any day into a date field, and a day for claims, a last day at work or a grace period that does not exist led to
    sentences that could cost the whole balance. Now there is one question with two answers, asked only where the plan's page does not settle it."""
    x, y, out = d["plans"].get(plan), d["stores"].get(store), []
    shut, own = plan in d["closed"], bool(x) and x["kind"] != "company"            # own: a plan with dates of its own; at a company each employer sets them
    typed = bool(x) or shut or plan == "?"
    need = x["day"] if x and x["day"] in SAYS and not (x.get("noeyes") and y and y.get("eye")) else ""      # noeyes: its rule is for store items only
    ends, until, grace = _iso(x.get("ends", "")) or YEAR_END if own else YEAR_END, last_day(x, late), _iso(x["grace"]) if own else None
    carry, claims = x["carry"] if x else "", _iso(x["claims"]) if x else None
    whole = isinstance(carry, int)
    nograce = bool(x) and (x["grace"] == "no" or own and whole)
    card, pays, nocard = need in ("buy", "order", "pay", "charge"), need in ("pay", "charge"), bool(x and x.get("nocard"))
    mine = nocard or bool(y) and y["card"] == "no"                                 # paid with the reader's own card
    the, how = "your card" if mine else "the card", y["charged"] if y else ""
    e31, m15, end = _long(YEAR_END), _long(LATE), _long(until)
    elsewhen, over = ends != YEAR_END, today > YEAR_END                            # its year ends on another day; December 31 is behind us
    wide = not elsewhen and until > YEAR_END                                       # there is time after December 31
    done = today > (until if elsewhen or wide else LATE)                           # nobody can buy with this money any more
    run, left = not (elsewhen or over or wide), (YEAR_END - today).days            # run: the last days of December, the case the box is made for
    last = _iso(y["last"]) if y and y.get("last") and run and not mine else None   # a store's last day is for FSA cards and for money that ends on December 31
    missed, soon, shop = bool(last) and last < today, " Safer now: buy in person at a store." if left <= 2 and store not in SAME_DAY else "", False

    def say(label, *parts, more=0):
        out.append((label, " ".join(q for q in parts if q), more))

    # the first line
    if elsewhen:
        first = f"The time to buy with this plan year's money is over: it ended on {end}." if done else f"This plan's year runs until {_long(ends)}, not December 31." + (f" You can buy until {end}, if you are still in the plan on {_long(ends)}." if grace else "")
    elif not typed and not missed:
        first = "Now type who runs your FSA."
    elif done:
        first = "The time to buy with money from 2026 is over." if own else f"If your plan year ended on {e31}, the time to buy with that money is over."
    elif wide:
        first = f"{'If you were in the plan' if grace else 'With a grace period, if you were in the plan'} on {e31}, you can buy until {end} with the money left from 2026." if over else f"{'If you are' if grace else 'With a grace period, if you are'} still in the plan on {e31}, you can buy until {end}."
    elif over:
        first = f"The last day to buy was {e31}." if nograce else f"{e31} has passed, but the money may not be lost: some plans let you buy until {m15}. Ask yours today."
    elif missed:
        shop = True
        first = f"Too late for an online order at {store} with an FSA card: its last day was {_long(last)}. Until {e31} you can still buy in person at a store" + (", or order from one that charges the card at once." if card else ".")
    elif not need:                                                                 # charged AND delivered in time is right under every rule
        first = f"To be safe, have your order charged and delivered, not only placed, by {e31}.{soon}"
    elif not card:
        first = f"The order has to {'ship' if need == 'ship' else 'arrive'}, not only be placed, by {e31}.{soon}"
    elif mine and not pays:
        first = f"Order by {e31} with your own card: {_left(left)}."
    elif not store:
        first = f"{the[0].upper() + the[1:]} has to be charged, not only the order placed, by {e31}." if pays else f"Order by {e31}, from a store that charges the card at once: {_left(left)}."
    elif not y or how == "unsaid":
        shop = left <= 2
        first = f"It is not known when {store if y else 'this store'} charges {the}. Safer: buy in person at a store by {e31}." if shop else f"Ask {store if y else 'this store'} when it charges {the}: by {e31} is safe, later may not be."
    elif how == "ship" and last and (YEAR_END - last).days > 1:
        first = f"Order at {store} by {_long(last)}, its own last day for FSA cards: {_left((last - today).days)}."
    elif how == "ship":
        shop = left <= 3
        first = f"{store} may ship too late now, and it charges {the} only then. Safer: buy in person at a store by {e31}." if shop else f"Do not wait: {store} charges {the} only when the order ships, and that should be by {e31}."
    elif how in ("pickup", "delivery"):
        verb = "Pick it up" if how == "pickup" else "Have it delivered"
        first = f"{verb} today: tomorrow can be too late." if left == 0 else f"{verb} by {e31}, better {'today' if left == 1 else 'a day or two earlier'}."
    else:
        first = f"Order by {e31}{' with your own card' if mine else ''}: {_left(left)}."
    out.append(("", (f"State plan of {x['who'].replace(STATE_WHO, '')}: " if x and x["kind"] == "state" else f"{x['who']}: " if x and x["kind"] == "public" else "") + first, 0))
    if wide and not grace and not done:
        say("Check first", "Look in your plan's papers whether this is the last day to buy, not only for claims.", "Some plans name an earlier day." if over else f"If you cannot find out in time, buy by {e31}.")

    # what the plan says, what the store does
    if x:
        read, who = _long(x["read"]), x["who"][0].lower() + x["who"][1:] if x["kind"] == "state" else x["who"]
        say("Your plan", f"{x['says']} (Read {read}.)" if x.get("says") else f"{x['who']} says on its page that {SAYS[need]} counts (read {read})." if need else f"The pages read for {who} on {read} speak only of the day of a service, such as a doctor's visit, and not of an online order."
            if x["day"] == "service" else f"The pages read for {who} on {read} do not say which day counts for an online order.", f"Only for people {('in this plan (' + x['for'] + ')' if x.get('for') else IN_IT) if x['kind'] == 'state' else 'who work there'}. Everybody else: type the company on your FSA card." if x["kind"] in ("state", "public") else "" if own else "Your employer's plan has the last word.")
        if nocard and not over:
            say("The card", x["nocard"])
        if x.get("notice") and today <= _iso(x["notice"][1]):
            say("Looking up what is left?", x["notice"][0])
    elif typed:
        say("Your plan", f"{plan}'s own pages could not be read for this list, so this answer is the general one." if shut else f"It is not among the {len(d['plans'])} plans read so far, so this answer is the general one.", f"Call the number on your FSA card and ask: {QUESTIONS}")
    if (wide or elsewhen) and not done and typed:
        say("Ordering online?", f"Place the order by {end}." if need in ("buy", "order") else f"{the[0].upper() + the[1:]} has to be charged by {end}, not only the order placed." if pays else f"The order has to {'ship' if need == 'ship' else 'arrive'} by {end}, not only be placed." if need
            else f"To be safe, have it charged and delivered by {end}, not only placed.")
    if (run or wide and not over or elsewhen and not done) and typed:
        say("Leaving the job, retiring or going on unpaid leave?", "Then the plan pays only for what you buy while you are in it, often only until your last day at work. What is left after that is usually lost.")
    if done or over and not wide:
        pass                                                                       # nothing to order any more, or only after a word with the plan
    elif y:
        seen = _long(y["read"])
        if y["card"] == "no" and not nocard:
            t = f"{store} takes no FSA cards (read {seen}). Check that your plan covers the item, pay with your own card and send in the receipt." + (f" It {WHEN[how].replace('the card', 'your card')}." if how in WHEN else "")
        elif how == "unsaid":
            t = f"On the page read {seen}, {store} does not say when it charges {'your' if nocard else 'an FSA'} card."
        else:
            t = f"{store} {WHEN[how].replace('the card', the)} (read {seen})."
        say("The store", t, "Until then you only see a hold, and parts that ship later are charged later." if how == "ship" and y["card"] != "no" else "",
            "Charged in January, the FSA card can take the new year's money, whatever day you ordered." if run and how == "ship" and card and not pays and not mine else "",
            "The day of the charge alone may not be enough here." if run and how == "order" and typed and not card and store not in SAME_DAY else "",
            "" if not last or missed or how == "ship" and card else f"Its very last day for FSA orders is {_long(last)}." if card else f"Do not wait for its own last day for FSA orders ({_long(last)}): an order of that day can {'ship' if need == 'ship' else 'arrive'} too late.",
            y.get("more", "") if run else "", "There you can order, pay and get it on the same day, if you order early enough." if store in SAME_DAY and how in ("order", "delivery") else "",
            "It is not confirmed whether it takes FSA cards." if y["card"] == "unsaid" and not nocard else "")
    elif store == "?":
        say("The store", f"It is not on the list. Look on its help page for when it charges {the}.")
    elif run and typed and (pays or not mine) and need not in ("ship", "receive"):
        say("The store", f"Some stores charge {the} only once the order has shipped. Type yours to see.")
    refused = "If the FSA card is refused, the item may not be covered: look it up in your plan's list. Only if it is covered, pay with your own card and send in the receipt." if run and left <= 2 and not nocard else ""
    if run and not shop:
        say("Safest", f"Buy something your FSA covers in person at a store and take it home by {e31}. That is in time, whichever day your plan goes by.", refused)
    elif run:
        say("At the store", refused or "Take it home the same day. Then it is in time, whichever day your plan goes by.")
    if not typed:
        return out
    if wide and over and not done and not nocard:
        say("Which money?", "You may have money left from 2026 and new money for 2027. Ask whether your FSA card takes the 2026 money first. If not, pay with your own card and ask for the 2026 money in the claim.")
    if over and not (elsewhen or wide or done):
        late_ = {"pay": f"{the} was charged", "charge": f"{the} was charged", "ship": "it shipped", "receive": "it arrived"}.get(need)
        say("Ordered in December?", f"If {late_} in January, your 2026 money does not pay for it by this rule{'' if nograce else ', unless your plan has a grace period'}. Ask before you give up the claim." if late_ else f"By this rule your 2026 money pays for it, even if {the} was charged in January." if need else "Ask your plan which day counts.",
            "" if pays or mine else "The card may have used your 2027 money: ask your plan to put that right." if need in ("buy", "order") else "If the FSA card was charged in January, it may have used your 2027 money." if not need else "")
    if over and not elsewhen and not nocard:
        say("A bill from 2026 still open?", "Do not use the FSA card: it can take your 2027 money. Pay it yourself and send in a claim.")
    say("Nothing to buy?", f"Paid for care, glasses or medicine yourself {'in this plan year' if elsewhen else f'between January 1, 2026 and {end}' if wide and done else 'since January 1, 2026' if wide and over else 'in 2026'}?",
        "You may still be able to claim it." if done or over and not (elsewhen or wide) else "Send in that receipt first: it uses the money without buying anything.")

    # what moves on, and the claims
    if elsewhen:
        t = x.get("moves") or f"If you stay in the job, up to ${carry} can move into the plan's next year. Ask whether you have to sign up again." if whole else f"This plan moves no money into its next year: what {'was' if done else 'is'} not spent by {end} is lost." if carry == "no" else ""
    elif wide:
        t = (f"What was not spent by {end} is lost." if done else f"What is not spent by {end} and claimed in time is lost.") + " A plan with a grace period moves no money into the new year."
    elif nograce and carry == "no":
        t = "This plan moved no money into 2027." if over else f"This plan moves no money into 2027. What is not spent by {e31} and claimed in time is lost."
    elif own and whole:
        t = x.get("moved") or f"If you still work there, up to ${carry} of what was left can move into 2027. The pages read do not say whether you have to sign up for 2027 for that. Not signed up? Ask before you count on it." if over else x.get("moves") or f"If you stay in the job, up to ${carry} can move into 2027. The pages read do not say whether you have to sign up for 2027 for that. Not signed up? Ask, or spend all of it by {e31}. More than ${carry} left? Spend the rest by then, too."
    elif own:
        t = "No money moves into 2027. Its page does not say whether there is more time to buy (a grace period): ask your plan." if carry == "no" else "There is no grace period. Its page does not say whether money moves into 2027: ask your plan." if nograce \
            else "Its page does not say whether there is more time to buy (a grace period) or whether money moves into 2027: ask your plan."
    else:
        time, move, most = not done and not nograce, not x or carry != "no", carry if whole else MOST
        t = f"Your employer decides: more time to buy, until {m15} at the latest, or up to ${most} moved into 2027, or neither. {'Ask today.' if over else 'Ask before you count on it.'}" if time and move else f"Your employer decides whether up to ${most} {'moved' if done else 'moves'} into 2027." + ("" if done else " There is no extra time to buy.") if move \
            else f"Your employer decides whether you have more time to buy, until {m15} at the latest. No money moves into 2027." if time else "No money moved into 2027."
    if t:
        say("Money left over", t)
    closed, weekend = int(not over), f" That day is a {claims:%A}: send them earlier." if claims and claims.weekday() > 4 and claims >= today else ""
    if own and claims:
        say("Claims", f"They had to reach the plan by {_long(claims)}." if claims < today else f"They have to reach the plan by {_long(claims)}. That is time for the paperwork, not for buying.{weekend}", more=closed)
    elif claims:
        say("Claims", f"They often have to be in by {_long(claims)}. Your employer can set an earlier day.{weekend}" if claims >= today else f"They often had to be in by {_long(claims)}. Ask whether yours can still go in.", more=closed)
    else:
        say("Claims", f"What you bought by {end} can often still be claimed for some weeks. Ask today until when." if over and not elsewhen and (done or not wide) else "Ask your plan until when you can send them in.", more=closed)
    if x and x.get("where"):
        back = f" (on a computer again from {_long(_iso(x['notice'][1]) + timedelta(1))})" if x.get("notice") and today <= _iso(x["notice"][1]) else ""
        say("Your own dates", f"You find them in your online FSA account, under {x['where']}{back}.", more=closed)
    k = [q[0] for q in out]
    if "Your plan" in k and "Money left over" in k and (over or own and whole):        # what becomes of the rest, right behind what the plan says: many come with this question
        out.insert(k.index("Your plan") + 1, out.pop(k.index("Money left over")))
    return out


def _dates(x):
    """The dates of a plan, short enough for a phone, for the list. At a company every employer sets its own."""
    grace, claims, out, own = _iso(x["grace"]), _iso(x["claims"]), [], x["kind"] != "company"
    if grace:
        out.append(f"good until {_short(grace)} (grace period)")
    elif own and x.get("ends"):
        out.append(f"good until {_short(x['ends'])}")      # not "buy by": some plans count the day an item arrives
    if claims:
        out.append(f"claims until {_short(claims)}")
    if isinstance(x["carry"], int):
        a = x.get("again", "")
        n = re.match(r"\d*", a).group()
        out.append((f"${n} to" if n else "up to") + f" ${x['carry']} " + ("can move on (ask whether you have to sign up again)" if own and (not a or a.endswith("ask")) else "moves on" + (", only if you sign up again" if a == "must" else ", or less if you sign up again" if a.endswith("or") else ", once" if x.get("once") else f" ({x['unless']})" if x.get("unless") else "")))
    if not own:
        return "Set by your employer" + (f" (its page names: {'; '.join(out)})" if out else "")
    t = "; ".join(out) or "not stated"
    return t[0].upper() + t[1:]


def groups(d):
    """[(title, [(name, plan)])] for the lists: companies, then the plans for public employees."""
    p = d["plans"].items()
    return [g for g in (("Plan companies", [i for i in p if i[1]["kind"] == "company"]), ("State, university and federal plans", [i for i in p if i[1]["kind"] != "company"])) if g[1]]


def said(d):
    """One sentence with the count: how many plans name which day. The page's text takes it as {{fsa:said}}, so it cannot say another number than the list."""
    n, days = {}, sorted({x["read"] for x in d["plans"].values()})
    for x in d["plans"].values():
        n[x["day"]] = n.get(x["day"], 0) + 1
    when = _long(days[0]) if len(days) == 1 else f"{date.fromisoformat(days[0]):%B %-d} and {_long(days[-1])}" if len(days) == 2 else f"{date.fromisoformat(days[0]):%B %-d} to {_long(days[-1])}"
    pay, charge = n.get("pay", 0), n.get("charge", 0)
    named = [(n.get("buy", 0) + n.get("order", 0), "the day you buy or order"), (pay + charge, "the day you pay" if not charge else "the day the card is charged" if not pay else "the day you pay or the card is charged"), (n.get("ship", 0), "the day the order ships"), (n.get("receive", 0), "the day you receive it")]
    parts = [f"{k} name{'s' if k == 1 else ''} {w}" for k, w in named if k]
    if n.get("split"):
        parts.append(f"{n['split']} name{'s' if n['split'] == 1 else ''} two different days in {'its' if n['split'] == 1 else 'their'} own papers")
    rest = n.get("service", 0) + n.get("unsaid", 0)
    if rest:
        parts.append(f"for {rest} the pages read do not say which day counts for an online order")      # "the pages read": a guide nobody could open may say more
    return f"Public pages or guides of {len(d['plans'])} FSA plans and plan companies were read on {when}: " + (parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + ", and " + parts[-1]) + "."


def rules(d):
    """The plans that name a day, as a small table for the page's text ({{fsa:rules}}): it fills itself from the list, so the page cannot say something else than the box."""
    out = ["| The day that counts | Who says so (the links lead to the sources) |", "|---|---|"]
    for days, words in ((("buy", "order"), "The day you buy"), (("pay",), "The day you pay"), (("charge",), "The day the card is charged"), (("ship",), "The day it ships"), (("receive",), "The day you receive it"), (("split",), "Two different days, in its own papers")):
        names = [f"[{n.replace(': state plan', '')}]({x['url']}) ({x.get('for') or 'state plan'})" if x.get("for") or x["kind"] == "state" else f"[{n}]({x['url']})" for n, x in d["plans"].items() if x["day"] in days]
        if names:
            out.append(f"| {words} | {'; '.join(names)} |")
    return "\n".join(out)


def _public(d):
    """The plans of public employers that name an amount: [(name, plan)], and how many of them the pages read do not settle."""
    return [(n, x) for n, x in d["plans"].items() if x["kind"] != "company" and isinstance(x["carry"], int)]


def rolls(d):
    """One sentence with the count: for whom the rest moves into the next year. {{fsa:rolls}}, so it cannot say another number than the table under it."""
    p, words = _public(d), []
    k = lambda f: sum(bool(f(x.get("again", ""))) for _, x in p)
    must, small, free, rest, ask = k(lambda a: a == "must"), k(lambda a: a[:1].isdigit()), k(lambda a: a == "no"), k(lambda a: not a), k(lambda a: a.endswith("ask"))
    some = sorted({x["carry"] for _, x in p})
    for n, w in ((must, "do it only for people who sign up again"), (free, "also for those who do not"), (small, "from a smallest amount on")):
        if n:
            words.append(f"{n} {w}")
    return (f"Of {len(p)} state and other public plans that move up to {' or '.join(f'${c}' for c in some)} into the next year, {', '.join(words[:-1])}, and {words[-1]}."
            + (f" For {rest} more{f', and for {ask} of these {small},' if ask else ''} the pages read do not settle whether a new sign-up is needed." if rest else ""))


def again_table(d):
    """Those plans by name, as a small table ({{fsa:again}}); the links lead to the pages that say so."""
    out, rows, p = ["| What is left, if you still work there | State and other public plans (the links lead to the sources) |", "|---|---|"], _again(), _public(d)
    names = {(f"{STATES[r['state']]}: state plan" if r["kind"] == "state" else r["name"]): r["name"] for r in _read(PLANS)}
    kinds = {"Moves only if you sign up again": lambda a: a == "must", "Moves even if you do not sign up again": lambda a: a == "no", "Moves if enough is left": lambda a: a[:1].isdigit() and not a.endswith("ask"),
             "Moves if enough is left, but ask whether you have to sign up again": lambda a: a.endswith("ask")}
    for words, ok in kinds.items():
        cells = []
        for n, x in p:
            a = x.get("again", "")
            if a and ok(a):
                r = rows[names[n]]
                note = [f"from ${a.split()[0]}" + (", or signed up again" if a.endswith("or") else "")] if a[:1].isdigit() else []
                note += ([r["note"]] if r["note"] else []) + ([] if x["ends"] == str(YEAR_END) else [f"its year ends {date.fromisoformat(x['ends']):%B %-d}"])
                cells.append(f"[{'Postal Service' if n.startswith('USPS') else n.replace(': state plan', '')}]({r['url']})" + (f" ({'; '.join(note)})" if note else ""))
        if cells:
            out.append(f"| {words} | {'; '.join(cells)} |")
    return "\n".join(out)


def tokens(text):
    """{{fsa:said}} the count above; {{fsa:plans}} the number of plans; {{fsa:unsaid}} how many of them name no day; {{fsa:rules}} the plans that name a day; {{fsa:rolls}} and
    {{fsa:again}}: for whom the money that is left moves into the next year, the count and the table."""
    if "{{fsa:" not in text:
        return text
    d = data()
    if not d["plans"]:
        raise SystemExit("{{fsa:...}} is used but research/fsa-plans.csv names no plan")
    return text.replace("{{fsa:said}}", said(d)).replace("{{fsa:plans}}", str(len(d["plans"]))).replace("{{fsa:unsaid}}", str(sum(x["day"] in ("service", "unsaid") for x in d["plans"].values()))).replace("{{fsa:rules}}", rules(d)).replace("{{fsa:rolls}}", rolls(d)).replace("{{fsa:again}}", again_table(d))


def _stores_said(d):
    """One sentence about when stores charge, for readers without the look-up."""
    by = {}
    for n, y in d["stores"].items():
        by.setdefault("own" if y["card"] == "no" else y["charged"], []).append(n)
    both = lambda v: v[0] if len(v) == 1 else ", ".join(v[:-1]) + " and " + v[-1]
    s = lambda k: "s" if len(by[k]) == 1 else ""
    return " ".join(f"{t.replace('_', s(k))}: {both(by[k])}." for k, t in (("order", "Charge_ when you order"), ("ship", "Charge_ once the order has shipped"), ("pickup", "Charge_ at pickup"), ("delivery", "Charge_ on the day of delivery"),
                                                                           ("own", "Take_ no FSA cards"), ("unsaid", "Not confirmed")) if by.get(k))


def lists(d):
    """Both lists as they stand under the look-up, closed; every name leads to the page it was read on."""
    e, out = html.escape, []
    for title, rows in groups(d):
        wide = len({_dates(x) for _, x in rows}) > 1      # one text for all of them needs no column
        cells = "".join(f'<tr><td><a rel="noopener" target="_blank" href="{e(x["url"])}">{e(n.replace(": state plan", ""))}</a>' + (f"<br>{e(_dates(x))}" if wide else "") + f"</td><td>{CELL[x['day']]}</td></tr>" for n, x in rows)      # the dates under the name: a third column is too narrow on a phone
        out.append(f'<details><summary>{title}: what {len(rows)} say</summary>' + ("" if wide else f"<p>How long the money can be spent and claimed: {e(_dates(rows[0][1])[0].lower() + _dates(rows[0][1])[1:])}.</p>")
                   + f'<div class="tablewrap"><table><thead><tr><th>Plan{" and its dates" if wide else ""}</th><th>Which day counts for an order</th></tr></thead><tbody>{cells}</tbody></table></div></details>')
    return "".join(out) + (f"<details><summary>When {len(d['stores'])} stores charge the card</summary><p>{e(_stores_said(d))}</p></details>" if d["stores"] else "")


def box(b, d=None):
    """The look-up with both lists. Without JavaScript the lists stand there alone."""
    d = d or data()
    eg = next((n for n in ("FSAFEDS", "WEX", "Optum Financial", "Fidelity") if n in d["plans"]), next(iter(d["plans"]), ""))
    return ('<style>.fsa{scroll-margin-top:84px;margin:0 0 24px;padding:14px 16px;border:1px solid var(--line);border-radius:14px;background:var(--card)}.fsa [hidden]{display:none}.fsa .fsq{margin:0 0 10px}'
            '.fsa .fsrow{display:flex;flex-wrap:wrap;gap:10px 14px}.fsa label{display:block;flex:1 1 12rem;font-size:15px;font-weight:600}.fsa input,.fsa select{display:block;width:100%;min-height:46px;margin:6px 0 0;'
            'padding:10px 12px;font:inherit;font-weight:400;box-sizing:border-box;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);color-scheme:light dark}.fsa #fs-out p{margin:12px 0 0}'
            '.fsa #fs-out .fsmain{font-size:19px;font-weight:600}.fsa .fsfine{margin:12px 0 0;font-size:15px;color:var(--muted)}.fsa details{margin:12px 0 0;padding:10px 0 0;border-top:1px solid var(--line)}.fsa summary{cursor:pointer;font-weight:600;min-height:32px}'
            '.fsa details .tablewrap,.fsa details p{margin:10px 0 0}.fsa button{margin:12px 0 0;padding:10px 16px;font:inherit;font-weight:600;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--text);cursor:pointer}'
            '.fspaper{display:none}@media print{body.fssheet>*{display:none!important}body.fssheet>.fspaper{display:block!important;font-size:15px;line-height:1.6;color:#000}.fspaper p{margin:0 0 10px}.fspaper .fswrite{line-height:2.6}}</style>'
            f'<div class="fsa" id="plan"><div id="fs" data-src="{b.BASE}{DATA}" hidden><p class="fsq"><strong>{"Which day counts at your plan, and does the rest roll over?" if date.today() <= YEAR_END else "What does your plan allow after December 31?"}</strong> Type who runs your health care FSA, or the state if you are in its plan.</p>'
            '<div class="fsrow"><label for="fs-p">Your FSA company or plan<input id="fs-p" type="search" list="fs-plans" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="' + html.escape(f"e.g. {eg}") + '"></label>'
            '<label for="fs-s">Online store (optional)<input id="fs-s" type="search" list="fs-stores" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="e.g. Walgreens"></label>'
            f'<label for="fs-g">Does your plan give extra time to buy (a grace period)?<select id="fs-g"><option value="">No, or I am not sure</option><option value="1">Yes, until {_long(LATE)}</option></select></label></div><p class="fsfine">December 31 is only the usual last day: yours stands in your plan\'s papers. '
            'Money in an HSA does not expire, and a dependent care FSA has other rules.</p><datalist id="fs-plans"></datalist><datalist id="fs-stores"></datalist><div id="fs-out" aria-live="polite"></div>'
            '<button type="button" id="fs-print" hidden>Print with the questions to ask</button></div>'
            f'{lists(d)}<p class="fsfine">Read on public pages, nearly all of them the plans\' and stores\' own. The papers of your own plan decide. Keep the receipt: it has to show the day, the item and the price. '
            'An item canceled or sent back after the last day can cost you that money. What you type stays on your screen.</p></div>'
            f'<script>document.addEventListener("DOMContentLoaded",function(){{{b.served(JS.read_text()).strip()}}});</script>')


def ready(today=None):
    """True while there is something to show: at least ten plans read twice, and the claims for 2026 still open."""
    return ON and JS.exists() and (today or date.today()) < GONE and len(data()["plans"]) >= 10


def write_data(b):
    if ready():
        b.write(DATA, json.dumps(data(), ensure_ascii=False, separators=(",", ":")) + "\n")


def place(b):
    """The box straight under the short answer. Returns 1 when it is there."""
    f = b.OUT / PAGE / "index.html"
    if not f.exists() or not ready():
        return 0
    page, d = f.read_text(), data()
    m = re.search(r'<div class="answer">.*?</div>', page, re.S)
    if not m or 'id="plan"' in page:
        return 0
    f.write_text(page[:m.end()] + box(b, d) + page[m.end():])
    md = f.with_name("index.md")
    if md.exists() and "Which day counts for an order" not in md.read_text():
        t = md.read_text()
        k = t.find("\n## ")
        if k > 0:
            tables = "".join(f"\n**{title}, read on their own pages:**\n\n| Plan | Which day counts for an order | Dates |\n|---|---|---|\n" + "".join(f"| [{n}]({x['url']}) | {CELL[x['day']]} | {_dates(x)} |\n" for n, x in rows) for title, rows in groups(d))
            md.write_text(t[:k] + tables + f"\nFor one plan and one store: {b.SITE}{PAGE}/#plan\n" + t[k:])
    return 1
