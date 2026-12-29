"""A way to pass a page on (owner 2026-12-29). No page had one, and two readers need it: somebody who reads on the phone and orders on the computer, and somebody whose partner places
the order. One line under the short answer, in the browser only: the phone's own share sheet, or the address copied on a computer. No account, no script from outside, nothing about the
reader is kept. Counted: share_page; people who arrive through it carry utm_source=passed. Undo: ON = False."""
import extras_tools as x

ON = True
LINES = {"can-two-people-in-one-household-have-rakuten-accounts": "Is the other person not here?"}   # any page with a line of its own; the store and product pages share one
STORE = "Ordering on another device, or does somebody else place the order?"
JS = ("<script>(function(){var a=document.querySelector('.answer');if(!a||!(navigator.share||navigator.clipboard))return;var p=document.createElement('p'),b=document.createElement('button'),"
      "u=location.origin+location.pathname+'?utm_source=passed&utm_medium=share',t='Send this page';p.className='fine passon';p.style.margin='0 0 18px';p.appendChild(document.createTextNode('%s '));"
      "b.type='button';b.textContent=t;b.style.cssText='padding:10px 0;border:0;background:none;color:inherit;font:inherit;font-weight:600;text-decoration:underline;cursor:pointer';p.appendChild(b);"
      "function done(w){if(window.gtag)gtag('event','share_page',{method:w})}"
      "b.addEventListener('click',function(){if(navigator.share){navigator.share({title:document.title,url:u}).then(function(){done('sheet')},function(){})}"
      "else navigator.clipboard.writeText(u).then(function(){done('copy');b.textContent='Address copied';setTimeout(function(){b.textContent=t},4000)},function(){})});"
      "a.insertAdjacentElement('afterend',p)})()</script>")


def place():
    if not ON:
        return "off"
    b, n = x._b(), 0
    for f in sorted(b.OUT.glob("*/index.html")):
        page = f.read_text()
        line = LINES.get(f.parent.name) or (STORE if "window.wtfStore=" in page else "")
        if line and "passon" not in page and "</main>" in page:
            i = page.rindex("</main>")
            f.write_text(page[:i] + JS % line + page[i:])
            n += 1
    return f"{n} pages"
