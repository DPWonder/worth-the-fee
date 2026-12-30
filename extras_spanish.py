"""One page in Spanish: is Rakuten's $50 real, until when, and when is it paid (owner 2026-12-29).

Why: on December 29 two web searches in Spanish ("¿el bono de $50 de Rakuten es real?", "código de referido Rakuten") returned no page in Spanish and answered that the
offer may end on December 31, 2026. This site had read the new last day the evening before.
The text stands in content/bono-de-rakuten-50-dolares.md; every fact that follows Rakuten's page is a {{es:...}} mark, filled in by every build from the same readings as the
English page (next_terms.state(), extras_extended.moved(), the last days in build.py's record): amount, purchases, days, last day to join, the day it was read, how many last days
have passed, and when an order of today is paid. After the last day the sentences speak of it as past by themselves.
The page is built by itself, after all others: it takes part in no card, count, list or box of the English pages, so nothing there moves for it. What is around the text
(offer box, tip, look-up, box after the press, question at the foot, notices, cookie line) stands here in Spanish; the menu and the topic links of the foot stay English.
The date look-up is the English one with its words changed (extras_payday.py); when that one gets new words, the look-up stays off this page and the build says so.
On English pages: one line in the dates of the home page, one line on the Rakuten hub, and in the head of the English page the mark for its other language, both ways.
Counted like every page: referral_click with position first or bottom, payday_calc, page_answer, joined_panel, joined_calendar, joined_whatcounts.
Undo: git revert; the address then needs one line in research/retired-pages.json."""
import csv
import html
import json
import re
import shutil
from datetime import date, datetime, timedelta

import markdown

import extras_extended
import extras_firstscreen
import extras_payday
import extras_tools as x
import next_terms

SLUG, ENGLISH, LANG = "bono-de-rakuten-50-dolares", "is-the-rakuten-50-bonus-real", "es-US"
MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
COUNT = "cero una dos tres cuatro cinco seis siete ocho nueve diez once doce".split()
WORDS = "Palabras en inglés que vas a ver"   # the heading the first paragraph points to
BUTTON = "Unirme a Rakuten con el bono"


def day(d):
    return f"{d.day} de {MONTHS[d.month - 1]} de {d.year}"


def hour(t):
    return f"a la{'' if t.hour % 12 == 1 else 's'} {t.hour % 12 or 12}:{t.minute:02d} {'a. m.' if t.hour < 12 else 'p. m.'}"


def fit(most, *texts):
    """The first of these wordings that is not longer than a search result shows; the last one always is short enough."""
    return next((t for t in texts if len(t) <= most), texts[-1])


def facts():
    """The offer as Rakuten's page was last read, in plain values: what the English pages say, from the same place."""
    b, s = x._b(), next_terms.state()
    b.bonus_tokens("{{rkbonus:now}}")
    rows = [r for r in csv.DictReader(next_terms.OFFERS.open()) if r["program"] == "Rakuten" and r["bonus_as_stated"].strip()]
    period = [r for r in csv.DictReader(next_terms.PERIOD.open()) if r["date"] <= rows[-1]["date"]][-1]
    now, spend, days, end = (s["now"], s["spend"], s["days"], s["end"]) if s else (*next_terms.DECEMBER[:2], int(next_terms.DECEMBER[2]), next_terms.DECEMBER[3])
    read = date.fromisoformat(rows[-1]["date"])
    return {"now": now, "spend": spend, "days": days, "end": end, "read": read, "end_read": date.fromisoformat(period["date"]), "open": end >= max(read, date.today()),
            "hour": "11:59 PM PT" in period["ends_as_stated"], "gone": b._RKBONUS["_gone"], "others": datetime.strptime(next_terms.others_read(), "%B %d, %Y").date()}


def paid(t):
    """When an order made on day t is paid: the sums of build.py's payday_tokens, in Spanish. (soon, late, early): 3 weeks to confirm, 14 weeks, and the payment Rakuten's help page would allow."""
    dates = [date(y, m, 15) for y in (t.year, t.year + 1) for m in (2, 5, 8, 11)]
    ends = lambda d: date(d.year + (d.month > 9), (d.month - 1) // 3 * 3 % 12 + 5 if d.month < 10 else 2, 15)
    return ends(t + timedelta(weeks=3)), ends(t + timedelta(weeks=14)), next(p for p in dates if p > t + timedelta(weeks=3))


def words():
    f, t = facts(), date.today()
    now, spend, window, last, read = f["now"], f["spend"], f["days"], day(f["end"]), day(f["read"])
    until_read = f"según las condiciones de Rakuten, consultadas el {day(f['end_read'])}"
    who = (f"es para miembros nuevos en Estados Unidos que se unen con el enlace de otro miembro y juntan {spend} en compras que califican "
           f"(las que dan cash back, o reembolso en efectivo) dentro de {window} días.")
    english = f"El registro en Rakuten está en inglés, y muchas tiendas también; más abajo tienes [una tabla con las palabras que vas a ver](#palabras)."
    slow = ("El dinero tarda: primero la tienda confirma la compra, lo que suele tardar de 3 a 14 semanas, y después el bono sale con uno de los cuatro pagos del año "
            "(15 de febrero, 15 de mayo, 15 de agosto o 15 de noviembre).")
    past = f"El {read} la página de Rakuten todavía mostraba {now}, sin una fecha nueva"
    soon, late, early = paid(t)
    pay = f"Por ejemplo, si compras el {day(t)}, el bono sale a más tardar el {day(soon)}" + (f" si la tienda confirma en 3 semanas, y el {day(late)} si tarda 14." if soon != late else
                                                                                             ", tarde la tienda 3 semanas o 14 en confirmar.")
    if early < soon:
        quarter = date(early.year, early.month - 1, 1) - timedelta(days=1)
        pay += (f" Según la página de ayuda de Rakuten, un pedido confirmado en 3 semanas podría entrar en el pago del {day(early)}; según su blog, en ese pago solo entra lo confirmado hasta el {day(quarter)}.")
    n, mv = len(f["gone"]), extras_extended.moved()
    passed = (f"Desde {MONTHS[f['gone'][0].month - 1]} de {f['gone'][0].year} han pasado {COUNT[n] if n < len(COUNT) else n} fechas límite seguidas, y la oferta de $50 siguió después de cada una."
              + (f" La siguiente, el {day(mv['old'])}, Rakuten la cambió antes de que llegara." if mv and f["open"] and mv["new"] == f["end"] and mv["old"] not in f["gone"] else "")
              + " Eso no garantiza que la próxima vez pase lo mismo. ") if now == "$50" and n > 1 else ""
    moved = ""
    if extras_extended.line() and f["open"]:   # the same five weeks as the line on the English pages
        one, old, new = mv["before"].date() == mv["after"].date(), day(mv["old"]), day(mv["new"])
        moved = (f"**Fecha nueva:** " + (f"el {day(mv['after'].date())}, {hour(mv['before'])} (hora del Pacífico), la página de Rakuten todavía decía {old}; {hour(mv['after'])} ya decía {new}." if one else
                                         f"el {day(mv['before'].date())} la página de Rakuten todavía decía {old}; el {day(mv['after'].date())} leímos en ella por primera vez {new}.")
                 + f" Si un artículo o un asistente de IA todavía te dice que la oferta termina el {old}, esa información es vieja.")
    q = f"¿Es real el bono de {now} de Rakuten?"
    return {
        "now": now, "spend": spend, "window": f"{window} días", "day": read, "last": last, "others": day(f["others"]), "payday": pay, "extended": moved,
        "ours": now if now == "$50" else "un bono",
        "heading": f"{q} Sí, y vence el {last}" if f["open"] else q,
        "title": fit(65, f"Bono de {now} de Rakuten: es real, hasta el {last}", f"Bono de {now} de Rakuten: real, hasta el {last}", q) if f["open"] else
                 fit(65, f"Bono de {now} de Rakuten: es real, consultado el {read}", q),
        "description": fit(160, f"Sí, vigente hasta el {last}: {now} si eres nuevo, te unes con el enlace de un miembro y juntas {spend} en compras que califican en {window} días.",
                           f"Sí, vigente hasta el {last}. Consultado el {read}.") if f["open"] else
                       fit(160, f"Sí, pero la última fecha para unirse, el {last}, ya pasó. El {read} Rakuten todavía mostraba {now}: mira la cantidad antes de registrarte.",
                           f"Sí. El {read} Rakuten todavía mostraba {now}: mira la cantidad antes de registrarte."),
        "first": (f"Sí, el bono de {now} de Rakuten es real y la oferta sigue abierta: puedes unirte hasta el {last}, {until_read}. No te lo dan solo por registrarte: {who} {english} {slow}" if f["open"] else
                  f"Sí, el bono de {now} de Rakuten es real, pero la última fecha para unirse que nombran sus condiciones, el {last}, ya pasó. {past}: vale la cantidad que veas en la página que abre el enlace, "
                  f"antes de dar tus datos. {english} No te lo dan solo por registrarte: {who} {slow}"),
        "until": (f"Hasta {'las 11:59 p. m., hora del Pacífico, d' if f['hour'] else ''}el {last}, {until_read}. Es la fecha para unirte, no para comprar: los {window} días empiezan a contar cuando te unes. "
                  f"Rakuten no aclara si el día en que te unes cuenta. Para ir a lo seguro, cuéntalo como el día 1: si te unes el {day(t)}, haz tus compras a más tardar el {day(t + timedelta(days=window - 1))}." if f["open"] else
                  f"Todavía no hay una fecha nueva: la última que nombran las condiciones de la oferta, el {last}, ya pasó. {past}. Los {window} días para comprar empiezan a contar cuando te unes."),
        "record": f"{passed}Rakuten puede cambiar o cancelar la oferta en cualquier momento. Te toca el bono que esté vigente el día en que te registras."}


_WORDS = {}


def tokens(text, where=""):
    if "{{es:" not in text:
        return text
    if not _WORDS:
        _WORDS.update(words())

    def one(m):
        if m.group(1) not in _WORDS:
            raise SystemExit(f"{{{{es:{m.group(1)}}}}} is not a known mark ({where})")
        return _WORDS[m.group(1)]
    return re.sub(r"\{\{es:([a-z]+)\}\}", one, text)


def apart(pages):
    """(the pages every list, card and count is made of, the page in Spanish)"""
    return [p for p in pages if p.get("lang") != LANG], [p for p in pages if p.get("lang") == LANG]


def _link(base):
    return f'<a lang="es" href="{base}{SLUG}/">En español: ¿es real el bono de {facts()["now"]} de Rakuten?</a>'


def home_link(base):
    """[one link] for the end of the dates line of the home page, while the page is there."""
    return [_link(base)] if (next_terms.ROOT / "content" / f"{SLUG}.md").exists() else []


def hub_note(base):
    """One line on the Rakuten hub, under its join button."""
    return f'<p class="hubnote">{_link(base)}</p>'


# The date look-up: the words of extras_payday.block() -> Spanish. {now} {spend} are the amounts of the day. Each of the first group has to be found exactly once.
CALC = [("When would your $50 arrive? Put in your own two dates.", "¿Cuándo llegarían tus {now}? Pon tus dos fechas."),
        ("Uses the timings in the table above (Rakuten's pages, ", "Usa los plazos de la tabla de arriba (páginas de Rakuten, "),
        ("). It is a sum, not a promise: Rakuten decides when a store confirms a purchase.", "). Es un cálculo, no una promesa: Rakuten decide cuándo queda confirmada una compra."),
        ("Day you join Rakuten", "Día en que te unes a Rakuten"),
        ("Day your orders reach $50", "Día en que tus pedidos llegan a {spend}"),
        ("toLocaleDateString('en-US'", "toLocaleDateString('es-US'"),
        ("Your orders cannot reach $50 before the day you join.", "Tus pedidos no pueden llegar a {spend} antes del día en que te unes."),
        ("Too late: the 90 days that start on ", "Demasiado tarde: los 90 días que empiezan el "),
        (" end on <strong>", " terminan el <strong>"),
        ("</strong>, before ", "</strong>, antes del "),
        ("Last day to reach $50 of qualifying orders: <strong>", "Último día para llegar a {spend} en compras que califican: <strong>"),
        ("</strong>. If the store confirms your orders in 3 weeks, the bonus goes out with the <strong>", "</strong>. Si la tienda confirma tus pedidos en 3 semanas, el bono sale con el pago del <strong>"),
        ("'</strong> payment'+(+e1===+e2?', and also if it takes 14.'", "'</strong>'+(+e1===+e2?', y también si tarda 14.'"),
        ("'; if it takes 14 weeks, with the <strong>'", "'; si tarda 14 semanas, con el del <strong>'"),
        ("'</strong> payment.')", "'</strong>.')"),
        (" By Rakuten\\'s help page orders confirmed in 3 weeks could be in time for ", " Según la página de ayuda de Rakuten, lo confirmado en 3 semanas podría entrar en el pago del "),
        ("; its blog counts only what is confirmed by the end of the quarter before.", "; según su blog, en ese pago solo entra lo confirmado hasta el final del trimestre anterior."),
        (" Whether a referral bonus is paid ahead of those dates is not confirmed.", " No está confirmado que un bono de referido se pague antes de esas fechas.")]
CALC_OPEN = [("Rakuten\\'s current referral offer period ends ", "La oferta de referidos que Rakuten tiene ahora termina el "),
             ("; a later join falls under whatever offer Rakuten shows that day. ", "; si te unes después, vale la oferta que Rakuten muestre ese día. ")]
CALC_PAST = [("Rakuten\\'s terms named ", "Las condiciones de Rakuten ponían el "),
             (" as the last day to join, and no new last day was posted when its page was read on ", " como último día para unirse, y no había una fecha nueva cuando leímos su página el "),
             ("; the amount on the page you join from is the one that counts. ", "; vale la cantidad que veas en la página donde te registras. ")]
LEFT = re.compile(r"\b(?:the|your|you|with|when|weeks|payment|orders|before|join|joined|this|read|after|and|how|what|bonus|from)\b", re.I)


def look_up(b):
    """The date look-up in Spanish, or "" (and why) when the English one no longer has the words above."""
    f = facts()
    if f["days"] != 90:
        return "", "the look-up counts 90 days, Rakuten's page another number"
    t = extras_payday.block(b.esc, f["end"].isoformat(), day(f["end"]), day(f["read"]), not f["open"], timings="consultadas el 23 de diciembre de 2026")
    for old, new in CALC + (CALC_OPEN if f["open"] else CALC_PAST):
        if t.count(old) != 1:
            return "", f"the English look-up has other words now: {old[:60]!r}"
        t = t.replace(old, new.replace("{now}", f["now"]).replace("{spend}", f["spend"]))
    left = [s for s in re.findall(r"'([^']*)'|>([^<>]+)<", t) for s in s if LEFT.search(re.sub(r"<[^>]*>", " ", s))]
    return ("", f"English left over in the look-up: {left[:3]}") if left else (t, "")


# The box after a press on the join button, as extras_firstorder.py has it on the English pages, in Spanish and without its stores: there when the person comes back to the page.
AFTER = r"""<script>(function(){var O=__DATA__,D=document,W=window,K="wtf_joinpress";
function say(d,y){return d.toLocaleDateString("es-US",y?{month:"long",day:"numeric",year:"numeric"}:{month:"long",day:"numeric"})}
function ymd(d){return ""+d.getFullYear()+("0"+(d.getMonth()+1)).slice(-2)+("0"+d.getDate()).slice(-2)}
function plus(d,n){var r=new Date(d);r.setDate(r.getDate()+n);return r}
function count(n){if(W.gtag)W.gtag("event",n,{})}
function el(t,s){var e=D.createElement(t);if(s)e.textContent=s;return e}
function ics(d){function ev(i,a,s){return["BEGIN:VEVENT","UID:"+i+ymd(d)+"@itsworththefee.com","DTSTAMP:"+ymd(new Date())+"T000000Z","DTSTART;VALUE=DATE:"+ymd(a),"DTEND;VALUE=DATE:"+ymd(plus(a,1)),"SUMMARY:"+s,"END:VEVENT"]}
return["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Worth the Fee//Primer pedido//ES"].concat(ev("warn",plus(d,-14),"Rakuten: quedan 14 días para juntar "+O.spend+" en compras"),ev("last",d,"Rakuten: último día para juntar "+O.spend+" en compras"),["END:VCALENDAR",""]).join("\r\n")}
function show(a,t){if(D.getElementById("firstorder-next"))return;var d=plus(new Date(t),O.days-1),now=new Date(),b=el("section"),l=el("ol"),p=a.closest("p,div")||a;
b.id="firstorder-next";b.setAttribute("aria-label","Después de unirte a Rakuten");b.style.cssText="border:2px solid var(--line);border-radius:12px;padding:14px 16px;margin:14px 0;font-size:16px;line-height:1.5;text-align:left";
b.appendChild(el("strong","¿Ya te uniste a Rakuten? Para recibir tus "+O.bonus+" todavía tienes que juntar "+O.spend+" en compras. Si te uniste "+(ymd(now)===ymd(new Date(t))?"hoy":"el "+say(new Date(t)))+", tu último día es el "+say(d,1)+"."));
["Busca la tienda en Rakuten, ábrela desde ahí y después llena el carrito.","Solo cuentan los artículos que dan cash back. Para ir a lo seguro, llega a "+O.spend+" sin contar impuestos ni envío. Los pedidos pequeños se suman; los que devuelves no cuentan."].forEach(function(s){l.appendChild(el("li",s))});b.appendChild(l);
if(W.matchMedia&&W.matchMedia("(hover:hover) and (pointer:fine)").matches){var c=el("a","Poner el último día en mi calendario");c.href=URL.createObjectURL(new Blob([ics(d)],{type:"text/calendar"}));c.download="rakuten-ultimo-dia.ics";c.addEventListener("click",function(){count("joined_calendar")});b.appendChild(c);b.appendChild(D.createTextNode(" \u00b7 "))}
var w=el("a","Qué cuenta, en detalle (en inglés)");w.href=O.base+"rakuten-bonus-qualifying-purchase-what-counts/";w.addEventListener("click",function(){count("joined_whatcounts")});b.appendChild(w);
if(!O.by||ymd(now)<=O.by){var z=el("p","¿No terminaste de registrarte? Pulsa otra vez el botón de arriba."+(O.by?" El último día para unirte a esta oferta es el "+O.last+".":""));z.style.margin="12px 0 0";b.appendChild(z)}
p.insertAdjacentElement("afterend",b);
setTimeout(function(){var r=b.getBoundingClientRect(),n=Math.min(r.bottom-W.innerHeight+16,r.top-80);if(n>0)W.scrollBy({top:n,behavior:"instant"})},80);
if(W.IntersectionObserver){var io=new IntersectionObserver(function(v){if(v.some(function(q){return q.isIntersecting})){io.disconnect();count("joined_panel")}},{threshold:.4});io.observe(b)}else count("joined_panel")}
function all(){return[].slice.call(D.querySelectorAll('a[data-go="rakuten"]'))}
D.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[data-go="rakuten"]');if(a)try{sessionStorage.setItem(K,JSON.stringify([Date.now(),location.pathname,all().indexOf(a)]))}catch(z){}},true);
W.addEventListener("pageshow",function(){var v;try{v=JSON.parse(sessionStorage.getItem(K))}catch(z){}if(!v||v[1]!==location.pathname)return;var a=all()[v[2]]||all()[0];if(a)show(a,v[0])})})()</script>"""

ASK = ('<div class="wrap narrow"><div class="ask" data-ask="{path}"><span>¿Esta página respondió tu pregunta?</span> '
       '<button type="button" data-a="yes">Sí</button> <button type="button" data-a="no">No</button>'
       '<p class="ask-no" hidden>Gracias. ¿Qué buscabas? <a href="mailto:{mail}?subject=Falta%20en%20{slug}">Cuéntanoslo en una línea</a>: leemos todos los mensajes, '
       'y la próxima página puede ser la respuesta.</p><p class="ask-yes" hidden>Gracias, eso nos ayuda a decidir qué escribir.</p></div></div>')
LEGAL = ("<strong>Aviso:</strong> {name} es independiente; no es un banco ni emite tarjetas. Casi todas las páginas tienen enlaces de referido. Si te registras con uno, ganamos puntos o dinero "
         "de esa empresa. Eso no cambia lo que dice la página, y a ti no te cuesta nada más.",
         "Lo que lees aquí es información, no asesoría financiera, fiscal ni legal. Las ofertas, los cargos y las reglas cambian. Revisa la página de la empresa antes de decidir. "
         "Las opiniones son solo nuestras; ninguna empresa mencionada las ha revisado ni aprobado.")
COOKIES = [("This site uses Google Analytics cookies to count visits. Referral links lead to sites that set their own cookies.",
            "Este sitio usa cookies de Google Analytics para contar las visitas. Los enlaces de referido llevan a sitios que ponen sus propias cookies."),
           (">Turn analytics off<", ">No contar mis visitas<")]


def _html(b, f, link):
    """The parts around the text: the offer box with its button, the tip under it, the notice, and the box at the foot. Without our link (paused): why, and no button."""
    now, spend, window, last, read = f["now"], f["spend"], f["days"], day(f["end"]), day(f["read"])
    esc, how = b.esc, f'<a href="{b.BASE}disclosure/">Cómo ganamos (en inglés)</a>'
    if not link:
        return '<p class="offnow" style="font-weight:600">Nuestro enlace de Rakuten está en pausa por ahora. El bono llega con el enlace de un miembro: si conoces a uno, pídele el suyo antes de abrir la cuenta.</p>', "", ""
    said = (f"Rakuten ofrece {now} si te unes con un enlace de referido a más tardar el {last} y juntas {spend} en compras que califican en {window} días (consultado el {day(f['end_read'])})." if f["open"] else
            f"El {read} Rakuten todavía mostraba {now} para un miembro nuevo que se une con un enlace y junta {spend} en compras que califican. La última fecha que nombran sus condiciones, el {last}, ya pasó "
            f"y no hay una nueva: fíjate que la página que abre este enlace diga {now}.")
    box = (f'<p class="minicta quickjoin"><span><strong>¿Nuevo en Rakuten?</strong> {esc(said)} El registro está en inglés. El enlace es nuestro: ganamos si te registras.</span> '
           f'<a class="btn small" rel="sponsored nofollow" data-go="rakuten" data-pos="quick" href="{b.BASE}go/rakuten/">{BUTTON}</a></p>' + extras_firstscreen.MOVE)
    tip = (f'<p class="fine firstorder"><strong>Registrarte no basta para recibir los {now}; un solo pedido con {spend} en artículos que dan cash back sí puede bastar.</strong> Los pedidos más pequeños se suman. '
           f'Tienes {window} días desde que te unes. <a href="{b.BASE}rakuten-bonus-qualifying-purchase-what-counts/">Qué cuenta, en detalle (en inglés)</a>.</p>'
           f'<p class="disclosure">Esta página tiene un enlace de referido. Ganamos puntos o dinero si te registras con él. {how}.</p>')
    ours = f"{now} de Rakuten" if now == "$50" else "un bono de Rakuten"
    foot = (f'<section class="ctas" aria-label="Enlace de referido"><div class="cta"><p class="eyebrow">Enlace de referido</p><h3>Rakuten</h3><p>El {read}, la página de Rakuten para invitar amigos ofrecía un bono de {now} '
            f'a quien se une con el enlace de un miembro y junta {spend} en compras que califican en {window} días. '
            + (f"Sus condiciones dan el {last} como último día para unirse con esta oferta." if f["open"] else f"El último día para unirse que nombran sus condiciones, el {last}, ya pasó, y no había una fecha nueva.")
            + f'</p><p><a class="btn" rel="sponsored nofollow" data-go="rakuten" href="{b.BASE}go/rakuten/">{BUTTON}</a></p>'
            f'<p class="fine">Si cumples los requisitos, la persona que maneja este sitio también recibe {ours}. A ti no te cuesta nada más. {how}.</p></div></section>')
    return box, tip, foot


def _heads(b, path):
    """The two languages of one page name each other in the head, and nowhere else (owner 2026-12-29)."""
    pair = "".join(f'<link rel="alternate" hreflang="{l}" href="{b.SITE}{s}/">\n' for l, s in ((LANG, SLUG), ("en-US", ENGLISH)))
    f = b.OUT / path / "index.html"
    page = f.read_text()
    canon = f'<link rel="canonical" href="{b.SITE}{path}/">\n'
    if "hreflang=" in page or page.count(canon) != 1:
        return f"no language mark on {path}; "
    f.write_text(page.replace(canon, canon + pair, 1))
    return ""


def place(pages):
    """Writes the page in Spanish, after everything else has been written."""
    b, f, note = x._b(), facts(), ""
    for pg in pages:
        path, link = pg["slug"] + "/", "rakuten" in b.LINKS and "rakuten" not in getattr(b, "LINK_DOWN", {})
        heading, body, canon = tokens(pg["heading"]), pg["body"], b.SITE + pg["slug"] + "/"
        if not link:   # our link is paused: the sentence about the button goes with the button
            body = re.sub(r"(?m)^El botón de esta página es nuestro propio enlace.*?al final\. ", "", body)
        first, _, rest = body.partition("\n\n")
        md = lambda t: markdown.Markdown(extensions=["tables", "sane_lists"]).convert(t)
        text = md(rest).replace("<table>", '<div class="tablewrap"><table>').replace("</table>", "</table></div>").replace(f"<h2>{WORDS}</h2>", f'<h2 id="palabras">{WORDS}</h2>')
        text = re.sub(r'<a href="(https?://[^"]+)"', r'<a rel="noopener" target="_blank" href="\1"', text)
        calc, why = look_up(b)
        text = text.replace("<h2>Qué compras no cuentan</h2>", calc + "<h2>Qué compras no cuentan</h2>", 1)
        note += f"WITHOUT the date look-up: {why}; " if why else ""
        box, tip, foot = _html(b, f, link)
        shutil.copy(b.og.make(pg["slug"], heading, "Rakuten"), b.OUT / "og" / (pg["slug"] + ".png"))
        pub, topic = {"@type": "Organization", "name": b.NAME, "url": b.SITE}, b.TOPICS["rakuten"]
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": heading, "description": pg["description"], "inLanguage": LANG, "dateModified": pg["checked"],
               "datePublished": min(b.FIRST_PUBLISHED.get(pg["slug"], pg["checked"]), pg["checked"]), "image": f"{b.SITE}og/{pg['slug']}.png", "mainEntityOfPage": canon,
               "author": {**pub, "url": b.SITE + "about/"}, "publisher": pub},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(
                  (("Inicio", b.SITE), (topic["label"], f"{b.SITE}{topic['slug']}/"), (heading, canon)))]},
              {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": LANG, "mainEntity": [
                  {"@type": "Question", "name": b.plain(q), "acceptedAnswer": {"@type": "Answer", "text": b.plain(a)}} for q, a in b.faq_pairs(body)]}]
        content = (f'<div class="wrap narrow"><nav class="crumbs" aria-label="Ruta"><a href="{b.BASE}">Inicio</a> <span>/</span> <a href="{b.BASE}{topic["slug"]}/">{b.esc(topic["label"])}</a></nav>'
                   f'<article class="prose"><h1>{b.esc(heading)}</h1><p class="meta"><span>Oferta consultada el {day(f["read"])}</span><span>{pg["minutes"]} min de lectura</span>'
                   f'<span><a href="{b.BASE}how-we-check-facts/">Cómo revisamos los datos (en inglés)</a></span></p><div class="answer"><p class="eyebrow">La respuesta corta</p>{md(first)}</div>'
                   f'{box}{tip}{text}{foot}</article></div>')
        page = b.layout(f"{pg['title']} | {b.NAME}", pg["description"], content, path,
                        "".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in ld) + f'<link rel="alternate" type="text/markdown" href="{b.BASE}{path}index.md">',
                        og_type="article", image=f"og/{pg['slug']}.png")
        page = page.replace('<html lang="en">', f'<html lang="{LANG}">', 1).replace(f'<meta property="og:site_name" content="{b.NAME}">', f'<meta property="og:site_name" content="{b.NAME}">\n<meta property="og:locale" content="es_US">', 1)
        page = re.sub(r'(<a class="skip" href="#main">)[^<]*', r"\1Ir al contenido", page, count=1).replace('<header class="site">', '<header class="site" lang="en">', 1).replace('<div class="fcols fcols4">', '<div class="fcols fcols4" lang="en">', 1)
        ask = b.answer_box(path)
        if ask:   # the same question, counted by the same script
            page = page.replace(ask, ASK.format(path=path, mail=b.EMAIL, slug=pg["slug"]) + ask[ask.index("<script>"):], 1)
        old = [m for m in re.findall(r'<p class="legal">.*?</p>\n', page, re.S) if "&copy;" not in m]
        for i, m in enumerate(old):
            page = page.replace(m, "".join(f'<p class="legal">{t.format(name=b.NAME)}</p>\n' for t in LEGAL) if i == 0 else "", 1)
        for en, es in COOKIES:
            note += "" if en in page else "the cookie line has other words now; "
            page = page.replace(en, es, 1)
        if link:
            data = {"bonus": f["now"], "spend": f["spend"], "days": f["days"], "base": b.BASE, "by": f"{f['end']:%Y%m%d}" if f["open"] else "", "last": day(f["end"])}
            page = page.replace("</body>", AFTER.replace("__DATA__", json.dumps(data, ensure_ascii=False)) + "\n</body>", 1)
        b.write(path + "index.html", page)
        b.write(path + "index.md", f"# {heading}\n\nFuente: {canon}\nOferta consultada: {f['read']}. Otros datos: {pg['others']}\nEditor: {b.NAME} (independiente{'; esta página tiene un enlace de referido, señalado' if link else ''})\n\n{body}\n")
        seen = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", re.search(r"<main.*?</main>", page, re.S).group(0), flags=re.S)))
        left = [w for w in LEFT.findall(seen)]
        note += f"ENGLISH LEFT OVER: {left[:6]}; " if left else ""
        note += "".join(_heads(b, p) for p in (SLUG, ENGLISH))
    return f"{len(pages)} page" + (f", {note.rstrip('; ')}" if note else ", whole, and tied to the English one")
