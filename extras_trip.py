"""The trip sum: which booking site for the hotel, the car, the tours and the flights (owner 2026-12-29, a try for December 30).

A headline rate says little about a trip: "up to 11%" at Expedia was cruises, and a hotel there earned 4%. This page adds up, for the visitor's own four amounts, what each part earns by
the item lines both cash back sites list that morning, names the booking site that pays most for each part, and sets the sum against booking everything at one site.
  WHERE                which line of which list is a hotel, a car, a tour or a flight; "*" is a store with one rate for everything. A headline that begins with "up to" is never used
  tokens(text, where)  {{trip:...}} in content/trip-cash-back-hotel-car-tours.md: the first sentences, the description, the tables of rates
  place()              after the pages are written: the box above the short answer, with its own button
Rakuten's rates are those of its lists; BeFrugal's are its standard rates (befrugal_terms.py), never the higher ones of a new member's first order, which add a few dollars once: first().
A line that a site no longer lists leaves the sum by itself (a NOTE in the build says which). say() writes the same words as the script; both were compared over 404 trips on December 29.
Counted: calculator_use, card "trip" (first amount typed); presses of the button in the box have the position "tripcalc". Undo: ON = False takes the box; the page: delete the content file."""
import csv
import html
import json
import re
from datetime import date

import extras_code
import extras_tools as x

SLUG = "trip-cash-back-hotel-car-tours"
ON = True
CARD_ON, CARD_FROM = {"rakuten-hotels-flights-cash-back", "rakuten-expedia-booking-com-cash-back"}, "2027-01-05"   # the pages whose "Related questions" may lead here (build.py related_html)
PARTS = (("hotel", "Hotel", "room", 800), ("car", "Rental car", "car", 300), ("tours", "Tours", "tour", 150), ("flight", "Flights", "flight", 400))   # the example the box opens with
# booking site, Rakuten's line, BeFrugal's line, what the name needs beside it
WHERE = {
    "hotel": (("Expedia", "Hotels and Homes", "Hotel Or Vacation Rental", ""), ("Booking.com", "Accommodations", "Accommodations", ""), ("Priceline", "All Other Hotels", "Hotel", ""),
              ("Hotels.com", "Hotel Bookings", "Hotel Booking", ""), ("Agoda", "*", "*", ""), ("Trip.com", "Hotels", "Hotel", ""),
              ("Orbitz", "Hotels", "Consumed Hotel Booking without Promo Code", ""), ("Travelocity", "Hotels", "Hotels Stay without Coupon Code", "")),
    "car": (("Expedia", "Cars", "Car Rental", ""), ("Booking.com", "Rental Cars Pre-Paid", "Cars Pay Now", "prepaid"), ("Booking.com", "Rental Cars Pay at Pickup", "Cars Pay Local", "paid at pickup"),
            ("Priceline", "All Other Rental Cars", "Rental Car", ""), ("Hotels.com", "Cars", "Rental Car", ""), ("Trip.com", "Car Rentals", "Car Rental", ""),
            ("Orbitz", "Car Rentals", "Consumed Rental Car Trip", ""), ("Travelocity", "Car Rentals", "Rental Car", ""), ("Sixt", "*", "*", "prepaid"), ("Avis", "*", "*", ""), ("Budget", "*", "*", ""),
            ("Hertz", "*", "*", ""), ("Alamo", "*", "*", ""), ("Enterprise", "*", "*", ""), ("National Car Rental", "*", "*", "")),
    "tours": (("Viator", "*", "*", ""), ("GetYourGuide", "*", "*", ""), ("Expedia", "Things to Do", "Activities", ""), ("Booking.com", "Attractions", "Attractions", ""),
              ("Trip.com", "Tours & Activities", "Tours & Activities", ""), ("Orbitz", "Activities", "Consumed Activities", ""), ("Travelocity", "Activities", "Activity", "")),
    "flight": (("Expedia", "Flights", "Airfare", ""), ("Booking.com", "Flights", "Flights", ""), ("Priceline", "Flights", "Flights (per order)", ""),
               ("Orbitz", "Flights", "Consumed Flight Transaction (Per transaction not per ticket)", ""), ("Travelocity", "Flights", "Airline Tickets", ""), ("CheapOair", "", "Flights", ""),
               ("Trip.com", "Flights", "Flight", "flights abroad")),
}
ABROAD, PREPAID = "flights abroad", "prepaid"   # what the two tick boxes are about. ABROAD stands only while Rakuten's terms for Trip.com leave out every domestic flight (until 2027-01-01); see _china()
WHOLE = ("Expedia", "Booking.com", "Priceline", "Trip.com", "Orbitz", "Travelocity", "Hotels.com")   # sites that sell more than one part
EXPEDIA = "event tickets, cruises, bookings through a travel agent and bookings with a coupon code earn nothing"   # its terms at Rakuten, as /rakuten-expedia-booking-com-cash-back/ has them
_ROWS, _GONE = {}, set()


def _long(d):
    return date.fromisoformat(str(d)).strftime("%B %-d, %Y")


def _raw(site, store):
    """{item: rate} of a store's own list read on the newest morning; {} when there is none of that day."""
    try:
        got = json.loads((x.ROOT / "research" / "rate-tiers.json").read_text())[site][store]
    except (OSError, ValueError, KeyError):
        return {}
    return {i: r for r, items in got["tiers"] for i in items} if got["day"] == x._b().RATE_DAY else {}


def _rk(b, store, item):
    if item == "*":
        r = x._rate(b.RATE_HIST.get(store, {}).get(b.RATE_DAY))
        return f"{r[0]:g}%" if r and not r[1] and not _raw("rakuten", store) else ""
    got = _raw("rakuten", store)
    if item and not got and "Flight" not in item:
        # Owner 2027-01-01: Hotels.com went to 1% for hotels and cars alike. tiers.py keeps no list whose lines are all the same, and the box left the site out. One plain rate for the
        # whole store counts for its rooms and cars; not for flights, which some sites leave out.
        return _rk(b, store, "*")
    return got.get(item, "") if item else ""


def _bf(b, store, item):
    """What every order of that kind earns at BeFrugal: its standard rate, never the one of a first order or of a single day."""
    if item == "*":
        on = b.bf_on(store, b.RATE_DAY)
        if not on or on["upto"] or _raw("befrugal", store):
            return ""
        return f"{on['rest'] if on['rest'] is not None else on['base']:g}%"
    shown, rec = _raw("befrugal", store).get(item, ""), b.BF_BOXES.get(store)
    if not shown or not rec or not rec["kind"]:
        return shown
    std = {i: (a, s) for i, a, s in rec["rows"]}.get(item)
    if std and std[0] == shown:
        return std[1]
    return b._bf_every(store, b.RATE_DAY)(shown) if rec["kind"] == "new" else ""   # another figure on a day after a one-day rate: not known, so left out


def _say(r):
    return re.sub(r"(\.\d*?)0+(?=%|$)", r"\1", r).replace(".%", "%").rstrip(".") if r.endswith("%") else "$" + re.sub(r"\.00$", "", f"{float(r.replace('$', '').replace(',', '')):.2f}") if r else ""


def _china():
    """The day on which Rakuten's terms for Trip.com were read, when they leave out only flights within China (since 2027-01-02); "" when they leave out more: then the tick box for flights abroad is back."""
    import csv
    r = next((r for r in csv.reader((x.ROOT / "research" / "store-terms.csv").open()) if r[0] == "Trip.com"), None)
    return r[1] if r and "flights within China" in r[2] else ""


def rows(b):
    """{part: [[site, Rakuten's rate or "", BeFrugal's or "", the words beside the name], ...]}, highest first."""
    if not _ROWS:
        for part, sites in WHERE.items():
            got = []
            for store, a, c, beside in sites:
                r, f = _say(_rk(b, store, a)), _say(_bf(b, store, c))
                gone = [n for n, i, site in (("Rakuten", a, "rakuten"), ("BeFrugal", c, "befrugal")) if i not in ("", "*") and i not in _raw(site, store) and not (site == "rakuten" and r)]
                if gone:
                    _GONE.add(f"{store} ({part}) at {' and '.join(gone)}")
                if r or f:
                    got.append([store, r, f, "" if beside == ABROAD and _china() else beside])
            _ROWS[part] = sorted(got, key=lambda v: -max(cents(v[1], 100), cents(v[2], 100)))
    return _ROWS


def cents(rate, dollars):
    """Cash back in cents, half a cent rounded up as in the script; a flat amount counts once and never for more than was paid."""
    if not rate or dollars <= 0:
        return 0
    return int(dollars * float(rate[:-1]) + 0.5 + 1e-7) if rate.endswith("%") else int(min(float(rate[1:]), dollars) * 100 + 0.5 + 1e-7)


def usd(c):
    return f"${c / 100:,.2f}".replace(".00", "")


def total(got, pay, out_=(ABROAD,), site=None, only=None):
    """out_: the lines left out, by the words beside their name. ([(part, cents, [(row, 1 for Rakuten or 2 for BeFrugal), ...])], sum): the most for each part, anywhere or at one booking site, at both cash back sites or at one."""
    out = []
    for part, _, _, _ in PARTS:
        amount = pay.get(part, 0)
        offers = [(cents(r[k], amount), r, k) for r in got[part] for k in ((only,) if only else (1, 2)) if (not site or r[0] == site) and r[3] not in out_]
        most = max((c for c, _, _ in offers), default=0)
        if amount > 0:
            out.append((part, most, [(r, k) for c, r, k in offers if c == most and c]))
    return out, sum(c for _, c, _ in out)


def one_site(got, pay, out_=(ABROAD,)):
    """[(cents, site, 1 or 2)], highest first: everything at one booking site, opened from one cash back site."""
    return sorted(((total(got, pay, out_, s, k)[1], s, k) for s in WHOLE for k in (1, 2)), key=lambda t: (-t[0], WHOLE.index(t[1]), t[2]))


BY = {1: "Rakuten", 2: "BeFrugal"}


def _or(v):
    return ", ".join(v[:-1]) + " or " + v[-1] if len(v) > 1 else "".join(v)


def _where(wins, bare=False):
    """"8% at Booking.com or Priceline, opened from Rakuten"; "10% at Viator, opened from Rakuten or BeFrugal"; bare: without the rate."""
    names = {}
    for r, k in wins:
        names.setdefault(r[0] + ((f" {r[3]}" if bare else f" ({r[3]})") if r[3] and r[3] != ABROAD else ""), []).append(k)
    rates = {r[k] for r, k in wins}
    lead = rates.pop() + " at " if len(rates) == 1 and not bare else ""
    if len({tuple(v) for v in names.values()}) == 1:
        return f"{lead}{_or(list(names))}, opened from {_or([BY[k] for k in next(iter(names.values()))])}"
    return lead + _or([f"{n} from {_or([BY[k] for k in v])}" for n, v in names.items()])


def _nothing(b):
    """{site: [what earns nothing there by Rakuten's terms, by BeFrugal's]}, "" where this site has not read them."""
    import befrugal_terms
    sites, bf = {r[0] for v in rows(b).values() for r in v}, befrugal_terms.nothing()
    return {s: [b.earns_nothing(s) or (EXPEDIA if s == "Expedia" else ""), bf[s][1] if s in bf else ""] for s in sorted(sites)}


def _voids(terms, lines):
    """What earns nothing at the sites named in the sum, once each."""
    seen, out = set(), []
    for _, _, wins in lines:
        for r, k in wins:
            if (r[0], k) in seen:
                continue
            seen.add((r[0], k))
            said = terms[r[0]][k - 1]
            out.append(f"<li>{r[0]} from {BY[k]}: " + (f"{html.escape(said, False)}." if said else f"we have not read these terms. Read them on {BY[k]}'s page for {r[0]} first.") + "</li>")
    return "".join(out)


def say(got, terms, pay, out_=(ABROAD,)):
    """(the result, what is folded away under the button), word for word as the script writes them."""
    lines, most = total(got, pay, out_)
    if not lines:
        return '<p class="coch"><strong>Type at least one amount.</strong></p>', ""
    if not most:
        return '<p class="coch"><strong>Too small to earn a cent.</strong></p>', ""
    name, row = {p: (label, thing) for p, label, thing, _ in PARTS}, lambda a, c, small="": f"<div><dt>{a}{f'<small>{small}</small>' if small else ''}</dt><dd>{c}</dd></div>"
    out = f'<p class="coch"><strong>{usd(most)} back, each part where it pays most</strong></p><dl class="cocr">'
    out += "".join(row(f"{name[p][0]}, {usd(round(pay[p] * 100))}", usd(c), _where(w) if w else "nothing listed") for p, c, w in lines) + "</dl>"
    one, rk, bf = one_site(got, pay, out_)[0], total(got, pay, out_, None, 1)[1], total(got, pay, out_, None, 2)[1]
    out += '<dl class="cocr">' + (row("All of it at one booking site, at most", usd(one[0]), f"{one[1]}, opened from {BY[one[2]]}") if one[0] else "")
    out += row("With Rakuten alone", usd(rk)) + row("With BeFrugal alone", usd(bf)) + "</dl>"
    big = max(lines, key=lambda t: t[1])
    out += f"<p>Compare prices first. The same {name[big[0]][1]} for {usd(big[1])} less at another site is worth as much as this cash back.</p>"
    table = "".join(f"<tr><td>{s}</td><td>{usd(total(got, pay, out_, s, 1)[1])}</td><td>{usd(total(got, pay, out_, s, 2)[1])}</td></tr>" for s in WHOLE)
    more = (f'<details class="coc-more"><summary>All of it at one site: seven compared</summary><table><thead><tr><th>Booking site</th><th>Rakuten</th><th>BeFrugal</th></tr></thead><tbody>{table}</tbody></table>'
            '<p class="fine">A part that a site does not list counts as $0.</p></details>')
    return out, more + f'<details class="coc-more"><summary>What earns nothing at the sites above</summary><ul>{_voids(terms, lines)}</ul></details>'


JS = r"""(function(){var d=document,F=JSON.parse(d.getElementById("trip-f").textContent),o=d.getElementById("trip-out"),box=d.getElementById("trip"),ab=d.getElementById("trip-abroad"),pk=d.getElementById("trip-pickup"),B={1:"Rakuten",2:"BeFrugal"},told,I=F.p.map(function(p){return d.getElementById("trip-"+p[0])});
function cents(r,a){if(!r||a<=0)return 0;return r.slice(-1)==="%"?Math.floor(a*parseFloat(r)+.5+1e-7):Math.floor(Math.min(parseFloat(r.slice(1)),a)*100+.5+1e-7)}
function usd(c){return"$"+(c/100).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2}).replace(".00","")}
function num(v){return Math.round(Math.min(Math.max(parseFloat(v.replace(/[$,\s]/g,""))||0,0),99999)*100)/100}
function total(P,A,s,only){var L=[],S=0;F.p.forEach(function(p){var a=P[p[0]],m=0,f=[];if(!(a>0))return;F.r[p[0]].forEach(function(r){(only?[only]:[1,2]).forEach(function(k){if(s&&r[0]!==s||A.indexOf(r[3])>-1)return;var c=cents(r[k],a);f.push([c,r,k]);if(c>m)m=c})});
L.push([p,m,f.filter(function(t){return t[0]===m&&m})]);S+=m});return[L,S]}
function or(v){return v.length>1?v.slice(0,-1).join(", ")+" or "+v[v.length-1]:v.join("")}
function where(w){var n=[],by={},rates={};w.forEach(function(t){var r=t[1],q=r[0]+(r[3]&&r[3]!==F.abroad?" ("+r[3]+")":"");if(!by[q]){by[q]=[];n.push(q)}by[q].push(t[2]);rates[r[t[2]]]=1});var R=Object.keys(rates),lead=R.length===1?R[0]+" at ":"",
from=function(q){return or(by[q].map(function(k){return B[k]}))};if(n.every(function(q){return from(q)===from(n[0])}))return lead+or(n)+", opened from "+from(n[0]);return lead+or(n.map(function(q){return q+" from "+from(q)}))}
function row(a,c,s){return"<div><dt>"+a+(s?"<small>"+s+"</small>":"")+"</dt><dd>"+c+"</dd></div>"}
function esc(t){return t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")}
function say(P,A){var T=total(P,A),L=T[0];if(!L.length)return['<p class="coch"><strong>Type at least one amount.</strong></p>',""];if(!T[1])return['<p class="coch"><strong>Too small to earn a cent.</strong></p>',""];
var h='<p class="coch"><strong>'+usd(T[1])+' back, each part where it pays most</strong></p><dl class="cocr">';L.forEach(function(l){h+=row(l[0][1]+", "+usd(Math.round(P[l[0][0]]*100)),usd(l[1]),l[2].length?where(l[2]):"nothing listed")});h+="</dl>";
var one=[0],t="";F.w.forEach(function(s){var a=total(P,A,s,1)[1],b=total(P,A,s,2)[1];if(a>one[0])one=[a,s,1];if(b>one[0])one=[b,s,2];t+="<tr><td>"+s+"</td><td>"+usd(a)+"</td><td>"+usd(b)+"</td></tr>"});
h+='<dl class="cocr">'+(one[0]?row("All of it at one booking site, at most",usd(one[0]),one[1]+", opened from "+B[one[2]]):"")+row("With Rakuten alone",usd(total(P,A,0,1)[1]))+row("With BeFrugal alone",usd(total(P,A,0,2)[1]))+"</dl>";
var big=L[0];L.forEach(function(l){if(l[1]>big[1])big=l});h+="<p>Compare prices first. The same "+big[0][2]+" for "+usd(big[1])+" less at another site is worth as much as this cash back.</p>";
var m='<details class="coc-more"><summary>All of it at one site: seven compared</summary><table><thead><tr><th>Booking site</th><th>Rakuten</th><th>BeFrugal</th></tr></thead><tbody>'+t+'</tbody></table><p class="fine">A part that a site does not list counts as $0.</p></details>';
var seen={},v="";L.forEach(function(l){l[2].forEach(function(t){var s=t[1][0],k=t[2];if(seen[s+k])return;seen[s+k]=1;var q=F.t[s][k-1];v+="<li>"+s+" from "+B[k]+": "+(q?esc(q)+".":"we have not read these terms. Read them on "+B[k]+"'s page for "+s+" first.")+"</li>"})});
return[h,m+'<details class="coc-more"><summary>What earns nothing at the sites above</summary><ul>'+v+"</ul></details>"]}
window.tripSay=say;
function go(){var P={},more=d.getElementById("trip-more"),open=[].map.call(more.querySelectorAll("details"),function(e){return e.open});F.p.forEach(function(p,i){P[p[0]]=num(I[i].value)});var A=(ab&&ab.checked?[]:[F.abroad]).concat(pk.checked?[F.prepaid]:[]),h=say(P,A);if(h[0]!==o.innerHTML)o.innerHTML=h[0];more.innerHTML=h[1];[].forEach.call(more.querySelectorAll("details"),function(e,i){e.open=!!open[i]});
var a=total(P,A,0,1)[1],b=total(P,A,0,2)[1],w=a||b?a>=b?"rakuten":"befrugal":"",J=box.querySelectorAll(".minicta[data-for]"),has=[].some.call(J,function(j){return j.getAttribute("data-for")===w});
[].forEach.call(J,function(j){j.hidden=!w||has&&j.getAttribute("data-for")!==w;var s=j.querySelector("[data-sum]"),c=j.getAttribute("data-for")==="rakuten"?a:b;if(s)s.textContent=usd(c)})}
function used(){if(!told){told=1;if(window.gtag)gtag("event","calculator_use",{card:"trip",page_path:location.pathname})}go()}
d.getElementById("trip-in").hidden=false;I.forEach(function(i){i.addEventListener("input",used);i.addEventListener("focus",function(){i.select()});i.addEventListener("keydown",function(e){if(e.key==="Enter"){e.preventDefault();i.blur()}})});if(ab)ab.addEventListener("change",used);pk.addEventListener("change",used);go()})();"""
STYLE = ("<style>.trg{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 10px}.trab{display:flex;align-items:center;gap:10px;min-height:44px;margin:0 0 4px;font-size:16px;cursor:pointer}.trab input{width:20px;height:20px;margin:0;flex:none}"
         "#trip .cocr dt{min-width:0}#trip .cocr dt small{display:block;color:var(--muted);font-size:14px;line-height:1.4}#trip .cocr dd{font-weight:700}#trip table{width:100%;margin:0 0 8px}#trip td:not(:first-child),#trip th:not(:first-child){text-align:right}"
         "#trip .minicta{margin:4px 0 12px!important}#trip .minicta .small-print{flex-basis:100%;font-size:.93em}#trip .coc-more ul{margin:0 0 8px;padding-left:20px}@media(min-width:700px){.trg{grid-template-columns:repeat(4,1fr)}}</style>")


def _buttons(b, a, c):
    """Rakuten's and BeFrugal's button with what must stand beside each; the script shows the one whose site brings more for the amounts typed."""
    import next_terms
    from extras_reasons import BF, OURS, terms_said
    s, down, out = next_terms.state(), set(getattr(b, "LINK_DOWN", {})), ""
    day = date.fromisoformat(b.RATE_DAY).strftime("%B %-d")
    block = lambda go, lead, small, hide: (f'<p class="minicta" data-for="{go}"{" hidden" if hide else ""}><span>{lead}</span> <a class="btn small" rel="sponsored nofollow" data-go="{go}" data-pos="tripcalc" href="{b.BASE}go/{go}/">'
                                           f'{html.escape(b.LINKS[go]["button"])}</a><span class="small-print">{small}</span></p>')
    earn = lambda n: f"This trip can earn <span data-sum>{usd(n)}</span> there at the rates read {day}."
    with (b.ROOT / "research" / "program-offers.csv").open() as f:
        same = terms_said(list(csv.DictReader(f)))
    bf = "befrugal" in b.LINKS and "befrugal" not in down
    if "rakuten" in b.LINKS and "rakuten" not in down:
        offer = (f" Join through this link and Rakuten pays a {s['now']} bonus once you qualify; you need {s['spend']} of qualifying purchases within {s['window']}, so add one other order: whether a trip counts is not confirmed."
                 if s and s["open"] else "")
        out += block("rakuten", f"<strong>New to Rakuten? Join before you book.</strong> {earn(a)}{offer} {OURS}",
                     (f"Join by {s['last']}, then open the booking site from Rakuten. The bonus is paid later. " if s and s["open"] else "Join first, then open the booking site from Rakuten. ") + "Cash back on a trip comes after you have traveled.", bf and c > a)
    if bf:
        out += block("befrugal", f"<strong>New to BeFrugal? Join before you book.</strong> {earn(c)} {BF + ' ' if same else ''}{OURS}", "Join first, then open the booking site from BeFrugal." + first(b, " A first order there can add {}."), bool(out) and a >= c)
    return out


def first(b, words):
    """What BeFrugal's rate for a new member's first order adds at most at these sites; "" when its terms give no limit or name none."""
    import befrugal_terms
    got = [befrugal_terms.most(b.BF_BOXES[s]) for s in sorted({r[0] for v in rows(b).values() for r in v if r[2]}) if b.BF_BOXES.get(s, {}).get("kind") == "new"]
    return words.format(f"at most ${max(got):g} more") if got and all(got) else ""


def _read(b):
    """The oldest day on which BeFrugal's terms of the sites with such a rate were read."""
    days = [b.BF_BOXES[s]["day"] for s in {r[0] for v in rows(b).values() for r in v if r[2]} if b.BF_BOXES.get(s, {}).get("kind") == "new"]
    return _long(min(days)) if days else ""


def box(b):
    got, terms, pay = rows(b), _nothing(b), {p: v for p, _, _, v in PARTS}
    result, more = say(got, terms, pay)
    data = {"p": [[p, label, thing] for p, label, thing, _ in PARTS], "r": got, "t": terms, "w": list(WHOLE), "abroad": ABROAD, "prepaid": PREPAID}
    fields = "".join(f'<div><label class="coclab" for="trip-{p}">{label}</label><span class="cocf">$<input id="trip-{p}" type="text" inputmode="decimal" autocomplete="off" maxlength="9" placeholder="0" value="{v}"></span></div>' for p, label, _, v in PARTS)
    return (f'{extras_code.STYLE}{STYLE}<div class="coc" id="trip"><div id="trip-in" hidden><p>Type what you will pay, before taxes and fees. The amounts are an example; leave out what you do not need.</p><div class="trg">{fields}</div>'
            + ('<label class="trab"><input type="checkbox" id="trip-abroad"><span>My flight leaves the U.S.</span></label>' if any(r[3] == ABROAD for r in got["flight"]) else "") + '<label class="trab"><input type="checkbox" id="trip-pickup"><span>I pay for the car at pickup</span></label></div>'
            f'<div class="cocout" id="trip-out" aria-live="polite">{result}</div>'
            f'{_buttons(b, total(got, pay, only=1)[1], total(got, pay, only=2)[1])}<div id="trip-more">{more}</div><p class="fine">Rates read {_long(b.RATE_DAY)}; BeFrugal&#x27;s are its standard rates.</p></div>'
            f'<script type="application/json" id="trip-f">{json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<" + chr(92) + "/")}</script><script>{b.served(JS).strip()}</script>')


def _lead(b):
    got, pay, said = rows(b), {p: v for p, _, _, v in PARTS}, []
    lines, most = total(got, pay)
    if not most:
        return f"On {_long(b.RATE_DAY)} this site could not read what hotels, cars, tours and flights earn at Rakuten and BeFrugal, so there is no sum for that morning."
    for p, c, w in lines:
        if w:
            said.append(f"{w[0][0][w[0][1]]} for { {'hotel': 'a hotel', 'car': 'a rental car', 'tours': 'tours', 'flight': 'flights'}[p]} ({_where(w, True).replace('opened from', 'through')})")
    one = one_site(got, pay)[0]
    trip = "an $800 hotel, a $300 car, $150 of tours and a $400 flight"
    return (f"On {_long(b.RATE_DAY)} the highest cash back this site read was {', '.join(said[:-1]) + ' and ' + said[-1] if len(said) > 1 else said[0]}. Booked that way, {trip} bring back {usd(most)}"
            + (f"; all of it at one booking site brings at most {usd(one[0])} ({one[1]} through {BY[one[2]]})" if one[0] else "") + ". Rakuten and BeFrugal are free cash back sites: you open the booking site from them.")


def _split(b):
    """The answer to "is one site better?", for the example of the day."""
    got, pay = rows(b), {p: v for p, _, _, v in PARTS}
    most, one = total(got, pay)[1], one_site(got, pay)[0]
    if not most:
        return f"There is no sum for {_long(b.RATE_DAY)}, because the rates were not read."
    return (f"For cash back alone, not on {_long(b.RATE_DAY)}: the example trip on this page brought {usd(most)} with each part booked where it paid most, and at most {usd(one[0])} with everything at one site ({one[1]})." if most > one[0] > 0 else
            f"On {_long(b.RATE_DAY)} one booking site paid as much as several for the example trip on this page.")


def _hotels(b):
    """The three highest rates for a hotel at each of the two."""
    said = []
    for k, name in ((1, "Rakuten listed hotels at"), (2, "BeFrugal's standard rates were")):
        v = sorted((r for r in rows(b)["hotel"] if r[k]), key=lambda r: -cents(r[k], 100))[:3]
        if v:
            t = [f"{r[k]} at {r[0]}" for r in v]
            said.append(f"{name} {', '.join(t[:-1]) + ' and ' + t[-1] if len(t) > 1 else t[0]}")
    return f"On {_long(b.RATE_DAY)}, " + "; ".join(said) + "." if said else "No rate for hotels was read that morning."


def _desc(b):
    got, pay = rows(b), {p: v for p, _, _, v in PARTS}
    best = {p: w[0][0][w[0][1]] for p, _, w in total(got, pay)[0] if w}
    said = [f"{best[p]} {words}" for p, words in (("hotel", "on hotels"), ("car", "on rental cars"), ("tours", "on tours")) if p in best]
    return f"Read {_long(b.RATE_DAY)}: at most {', '.join(said)}. Type your amounts and see which site pays most for each part." if said else "Type your amounts and see which booking site pays the most cash back for the hotel, the car, the tours and the flights."


def _table(b, part):
    out = [f"| {dict((p, n) for p, n, _, _ in PARTS)[part]} | Rakuten | BeFrugal |", "|---|---|---|"]
    return "\n".join(out + [f"| {s}{f' ({w})' if w else ''} | {r or 'none'} | {f or 'none'} |" for s, r, f, w in rows(b)[part]])


def _headline(b):
    """The trap this page is about, at Expedia: the headline is for another kind of booking."""
    raw, shown, std = _raw("befrugal", "Expedia"), b.bf_shown("Expedia", b.RATE_DAY) or "", next((r[2] for r in rows(b)["hotel"] if r[0] == "Expedia"), "")
    pct = {i: float(r[:-1]) for i, r in raw.items() if r.endswith("%")}
    top = max(pct, key=pct.get) if pct else ""
    if not shown.startswith("Up to") or not std or not top or "Hotel" in top:
        return ""
    return f"Do not go by the headline. BeFrugal's page for Expedia showed {b._plain_rate(shown)} on {_long(b.RATE_DAY)}. That was the line \"{top}\" on a new member's first order; a hotel there earns {std} on every order."


def _abroad(b):
    r = next((r for r in rows(b)["flight"] if r[0] == "Trip.com"), None)
    if not r:
        return "Trip.com's rate for flights was not read that morning."
    said = " and ".join(f"{v} at {n}" for v, n in ((r[1], "Rakuten"), (r[2], "BeFrugal")) if v)
    if r[3] != ABROAD:
        alone = " BeFrugal lists those flights on a line of their own." if "China Domestic Flight" in _raw("befrugal", "Trip.com") else ""
        return f"Trip.com lists a percentage: {said}. By Rakuten's terms, read {_long(_china())}, the only flights that earn nothing there are those within China.{alone}"
    return f"Trip.com lists a percentage: {said}. By Rakuten's terms domestic flights earn nothing there{', and we have not read what the line at BeFrugal covers' if r[2] else ''}, so the sum uses Trip.com for a flight only when you tick that yours leaves the U.S."


def tokens(text, where=""):
    if "{{trip:" not in text:
        return text
    b = x._b()
    made = {"lead": lambda: _lead(b), "desc": lambda: _desc(b), "headline": lambda: _headline(b), "abroad": lambda: _abroad(b), "split": lambda: _split(b), "hotels": lambda: _hotels(b), "day": lambda: _long(b.RATE_DAY),
            "first": lambda: first(b, "On a new member's first order BeFrugal adds {}, by the terms of these sites, read " + _read(b) + "; that is once, for one of the bookings, and it is not in the sum."), **{p: (lambda p=p: _table(b, p)) for p in WHERE}}

    def one(m):
        if m.group(1) not in made:
            raise SystemExit(f"{m.group(0)} is not a known token ({where})")
        return made[m.group(1)]()
    return re.sub(r"\{\{trip:([a-z]+)\}\}", one, text)


def place():
    b = x._b()
    f = b.OUT / SLUG / "index.html"
    if not (ON and f.exists()):
        return "off"
    page = f.read_text()
    line = r'(<p class="disclosure">.*?</p>)?'
    top = re.search(r'(<p class="meta">.*?</p>)' + line + r'(<div class="answer">.*?</div>)' + line, page, re.S)
    if not top or 'id="trip"' in page:
        return "NOT PLACED: the top of the page is not as expected"
    meta, before, answer, behind = (g or "" for g in top.groups())
    rest = page[top.end():]
    rest = re.sub(r'<p class="minicta quickjoin">(?:(?!</p>).)*</p>', "", rest, count=1, flags=re.S)   # the box has its own button and says there what a trip does for the bonus
    rest = re.sub(r'<p class="fine firstorder">(?:(?!</p>).)*</p>', "", rest, count=1, flags=re.S)
    rest = rest.replace("Smaller orders add up. ", "Smaller orders add up. <strong>A trip may not count.</strong> ")   # at the button below the page, as on the pages of travel sites
    f.write_text(page[:top.start()] + f'<div class="cocfirst">{meta}{answer}{box(b)}</div>{before}{behind}' + rest)
    return f"box on the page, {sum(len(v) for v in rows(b).values())} lines" + (f"; NOTE: no longer listed or not read this morning: {', '.join(sorted(_GONE))}" if _GONE else "")
