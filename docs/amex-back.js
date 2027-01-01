(function(){
var O={"head": "Not the Platinum? The same link also leads to cards that cost less.", "cards": [["Gold Card", "$325 a year. As high as 100,000 points after $8,000 of purchases in 6 months, read December 8, 2026. Leave it if you would not keep a card at that fee.", "The Gold offer, in full", "/amex-gold-referral-link-december-2026/"], ["Blue Cash Everyday", "no annual fee. As high as $200 back after $2,000 of purchases in 6 months, read December 9, 2026. Doctor of Credit's list named $250 elsewhere for the same spending on December 29, 2026. Leave it if you carry a balance.", "What it pays, and on what", "/amex-blue-cash-referral-link-december-2026/"]], "how": "At Amex, press “View Cards with Referral Offers” and choose the card there. Amex shows your own number before you accept; it can be lower, or none if you had that card before.", "button": "See the other cards at Amex", "fine": "Referral link: we earn points if you are approved, for any of these cards. This is information, not financial advice."},D=document,W=window,K="wtf_amexback";
function count(n,v){if(W.gtag)W.gtag("event",n,v||{})}
function el(t,s){var e=D.createElement(t);if(s)e.textContent=s;return e}
function all(){return[].slice.call(D.querySelectorAll('a[data-go="amex"]'))}
function show(a){if(D.getElementById("amex-back")||D.querySelector('a[data-go="rakuten"],a[data-go="befrugal"]'))return;
var b=el("section"),l=el("ul");b.id="amex-back";b.setAttribute("aria-label","Other cards behind the same link");
b.style.cssText="border:2px solid var(--line);border-radius:12px;padding:14px 16px;margin:14px 0;font-size:16px;line-height:1.5;text-align:left";
b.appendChild(el("strong",O.head));l.style.margin="10px 0";
O.cards.forEach(function(c){var i=el("li");i.appendChild(el("b",c[0]+": "));i.appendChild(D.createTextNode(c[1]+" "));var k=el("a",c[2]);k.href=c[3];
k.addEventListener("click",function(){count("amex_back_card",{card:c[0]})});if(k.pathname!==location.pathname)i.appendChild(k);l.appendChild(i)});b.appendChild(l);
b.appendChild(el("p",O.how));
var p=el("p"),g=el("a",O.button);g.className="btn small";g.style.padding="12px 18px";g.rel="sponsored nofollow";g.href=a.getAttribute("href");g.setAttribute("data-go","amex");g.setAttribute("data-pos","back");p.appendChild(g);b.appendChild(p);
var f=el("p",O.fine);f.className="fine";b.appendChild(f);
var m=a.closest("main")?a:[].filter.call(D.querySelectorAll('main a[data-go="amex"]'),function(k){return k.offsetWidth})[0]||a,q=m.closest(".amexjoin")||m.closest("p,div")||m;
q.insertAdjacentElement("afterend",b);
setTimeout(function(){var r=b.getBoundingClientRect(),d=Math.min(r.bottom-W.innerHeight+16,r.top-80);if(d>0)W.scrollBy({top:d,behavior:"instant"})},80);
if(W.IntersectionObserver){var io=new IntersectionObserver(function(v){if(v.some(function(z){return z.isIntersecting})){io.disconnect();count("amex_back")}},{threshold:.4});io.observe(b)}else count("amex_back")}
D.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[data-go="amex"]');if(!a||a.closest("#amex-back"))return;
try{sessionStorage.setItem(K,JSON.stringify([location.pathname,all().indexOf(a)]))}catch(z){}},true);
W.addEventListener("pageshow",function(){var v;try{v=JSON.parse(sessionStorage.getItem(K))}catch(z){}if(!v||v[0]!==location.pathname)return;var a=all()[v[1]]||all()[0];if(a)show(a)});
})();
