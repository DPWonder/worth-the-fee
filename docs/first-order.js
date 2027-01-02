function wtfKeep(O,last,joined,where){var D=document,W=window,N=navigator,p=D.createElement("p"),two=function(n){return("0"+n).slice(-2)},
say=function(d){return d.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"})},n=last.getFullYear()+"-"+two(last.getMonth()+1)+"-"+two(last.getDate()),
ios=/iP(hone|ad|od)/.test(N.userAgent)||N.platform==="MacIntel"&&N.maxTouchPoints>1,fine=!!W.matchMedia&&W.matchMedia("(hover:hover) and (pointer:fine)").matches,
look="display:inline-block;margin:4px 8px 4px 0;padding:11px 14px;font:inherit;line-height:1.3;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;text-decoration:none;cursor:pointer",
count=function(e){if(W.gtag)W.gtag("event",e,{where:where})};
if(last<new Date())return null;
if((ios||fine)&&n>=O.first&&n<=O.newest){var a=D.createElement("a");a.textContent="Put my last day in my calendar";a.href=O.base+"last-day/"+n+".ics";if(!ios)a.download="rakuten-last-day.ics";a.style.cssText=look;
a.addEventListener("click",function(){count("joined_calendar")});p.appendChild(a);p.appendChild(D.createTextNode(" "))}
if(!fine&&N.share){var b=D.createElement("button");b.type="button";b.textContent=p.firstChild?"Send it to myself":"Send my last day to myself";b.style.cssText=look;
b.addEventListener("click",function(){N.share({text:"Rakuten "+O.bonus+" bonus: if I joined on "+say(joined)+", "+say(last)+" is my last day for "+O.spend+" of orders that earn cash back. Open the store from Rakuten each time. What counts: "+O.counts+"?utm_source=later&utm_medium=share"}).then(function(){count("joined_send")},function(){})});p.appendChild(b)}
p.style.margin="10px 0";return p.firstChild?p:null}
(function(){
var O={"bonus": "$50", "spend": "$50", "days": 90, "read": "January 2, 2027", "base": "/", "picks": [["Contact lenses", "1-800 Contacts", "4%", "glasses, eye exams, price-matched orders and the part covered by insurance earn nothing"], ["Pet food", "Chewy", "2%", "pet prescriptions, flea and tick products and Autoship orders after the first earn nothing"], ["Vitamins", "iHerb", "10%", "orders placed in the iHerb app or with a customer referral code earn nothing"]], "by": "20270331", "last": "March 31", "keep": {"bonus": "$50", "spend": "$50", "days": 90, "end": "2027-03-31", "base": "/", "counts": "https://itsworththefee.com/rakuten-bonus-qualifying-purchase-what-counts/", "first": "2026-12-30", "newest": "2027-06-28"}},D=document,W=window,K="wtf_joinpress";
function last(t){var d=new Date(t);d.setDate(d.getDate()+O.days-1);return d}
function ymd(d){return ""+d.getFullYear()+("0"+(d.getMonth()+1)).slice(-2)+("0"+d.getDate()).slice(-2)}
function count(n,v){if(W.gtag)W.gtag("event",n,v||{})}
function add(d,n){var r=new Date(d);r.setDate(r.getDate()+n);return r}
function ics(d){function ev(i,a,s){return["BEGIN:VEVENT","UID:"+i+ymd(d)+"@itsworththefee.com","DTSTAMP:"+ymd(new Date())+"T000000Z","DTSTART;VALUE=DATE:"+ymd(a),"DTEND;VALUE=DATE:"+ymd(add(a,1)),"SUMMARY:"+s,"END:VEVENT"]}
return["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Worth the Fee//First order//EN"].concat(ev("warn",add(d,-14),"Rakuten: 14 days left for "+O.spend+" of orders"),ev("last",d,"Rakuten: last day for "+O.spend+" of orders"),["END:VCALENDAR",""]).join("\r\n")}
function el(t,s){var e=D.createElement(t);if(s)e.textContent=s;return e}
function fine(){return W.matchMedia&&W.matchMedia("(hover:hover) and (pointer:fine)").matches}
function near(y,a){var k=[].filter.call(D.querySelectorAll('main a[data-go="rakuten"]'),function(k){return k.offsetWidth}),f=function(k){return Math.abs(k.getBoundingClientRect().top+W.pageYOffset-y)};return k.sort(function(i,j){return f(i)-f(j)})[0]||a}
function spot(a){return W.pageYOffset+(a.closest("main")?a.getBoundingClientRect().top:W.innerHeight/2)}
function show(a,t){if(D.getElementById("firstorder-next"))return;
var d=last(t),day=d.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"}),b=el("section"),l=el("ol");
b.id="firstorder-next";b.setAttribute("aria-label","After you join Rakuten");b.style.cssText="border:2px solid var(--line);border-radius:12px;padding:14px 16px;margin:14px 0;font-size:16px;line-height:1.5;text-align:left";
var now=new Date(),same=ymd(now)===ymd(new Date(t)),on=same?"today":"on "+new Date(t).toLocaleDateString("en-US",{month:"long",day:"numeric"});
b.appendChild(el("strong","Joined Rakuten? Your "+O.bonus+" still needs "+O.spend+" of orders. If you joined "+on+", your last day is "+day+"."));
["Find "+(W.wtfStore||"the store")+" on Rakuten, open it from there, then fill the cart.",
"Only items that earn cash back count. To be safe, reach "+O.spend+" without tax and shipping. Smaller orders add up; returned ones do not count."].forEach(function(s){l.appendChild(el("li",s))});b.appendChild(l);
if(O.picks.length){var q=el("p","What do you need to buy anyway? "),o=el("p");o.setAttribute("aria-live","polite");O.picks.forEach(function(p){var k=el("button",p[0]);k.type="button";k.style.cssText="margin:4px 6px 4px 0;padding:10px 14px;font:inherit;border:1px solid var(--line);border-radius:10px;background:transparent;color:inherit;cursor:pointer";
k.addEventListener("click",function(){o.textContent="On Rakuten, search for "+p[1]+" and open it from there. Rakuten showed "+p[2]+" there on "+O.read+". Not everything counts: "+p[3]+".";count("joined_pick",{store:p[1]})});q.appendChild(k)});
var h=el("a","Another store");h.href=O.base+"rakuten-cash-back-rates-today-by-store/";h.style.cssText="display:inline-block;margin:4px 6px 4px 0;padding:10px 0";h.addEventListener("click",function(){count("joined_pick",{store:"another"})});q.appendChild(h);b.appendChild(q);b.appendChild(o)}
var w=el("a","What counts, in full");w.href=O.base+"rakuten-bonus-qualifying-purchase-what-counts/";w.addEventListener("click",function(){count("joined_whatcounts")});
if(fine()){var c=el("a","Put the last day in my calendar");c.href=URL.createObjectURL(new Blob([ics(d)],{type:"text/calendar"}));c.download="rakuten-last-day.ics";c.addEventListener("click",function(){count("joined_calendar")});b.appendChild(c);b.appendChild(D.createTextNode(" \u00b7 "))}else if(O.keep){var kp=wtfKeep(O.keep,d,new Date(t),"box");if(kp)b.appendChild(kp)}
b.appendChild(w);
if(!O.by||ymd(now)<=O.by){var z=el("p","Not finished joining? Press the button above again."+(O.by?" The last day for this offer is "+O.last+".":""));z.style.margin="12px 0 0";b.appendChild(z)}
var m=a,p=m.closest("p,div")||m,tip=p.nextElementSibling;
p.insertAdjacentElement("afterend",b);if(tip&&tip.matches("p.fine.firstorder"))tip.style.display="none";
setTimeout(function(){var r=b.getBoundingClientRect(),jb=D.querySelector(".joinbar"),d=Math.min(r.bottom-W.innerHeight+16+(jb?104:0),r.top-80);if(d>0||r.top<80)W.scrollBy({top:d,behavior:"instant"})},80);
if(W.IntersectionObserver){var io=new IntersectionObserver(function(v){if(v.some(function(q){return q.isIntersecting})){io.disconnect();count("joined_panel")}},{threshold:.4});io.observe(b)}else count("joined_panel")}
D.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest('a[data-go="rakuten"]');if(!a)return;var t=Date.now(),y=spot(a);
try{sessionStorage.setItem(K,JSON.stringify([t,location.pathname,y]))}catch(z){}
if(fine()&&!D.querySelector("script[data-same-tab]")){a.target="_blank";a.rel="sponsored nofollow noopener";setTimeout(function(){show(near(y,a),t)},400)}},true);
var tz="";try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||""}catch(z){}
if(/^America\/(Toronto|Montreal|Vancouver|Edmonton|Winnipeg|Halifax|Regina|St_Johns|Moncton|Glace_Bay|Goose_Bay|Thunder_Bay|Swift_Current|Creston|Dawson_Creek|Fort_Nelson|Whitehorse|Yellowknife|Iqaluit)$/.test(tz)&&/rakuten|cash-back/.test(location.pathname)){var h1=D.querySelector("main h1");
if(h1){var ca=el("p");ca.id="from-canada";ca.style.cssText="border:2px solid var(--line);border-radius:12px;padding:12px 16px;margin:14px 0;font-size:16px;line-height:1.5";ca.appendChild(el("strong","Reading from Canada? "));
ca.appendChild(D.createTextNode("The rates on this page are read on the US sites, and Rakuten's "+O.bonus+" bonus is for people in the 50 states or D.C. Canada has a Rakuten site of its own, rakuten.ca. We do not read its rates and have no link there."));
var mt=h1.nextElementSibling;(mt&&mt.matches("p.meta")?mt:h1).insertAdjacentElement("afterend",ca)}}
W.addEventListener("pageshow",function(){var v;try{v=JSON.parse(sessionStorage.getItem(K))}catch(z){}if(!v||v[1]!==location.pathname)return;var a=near(v[2]);if(a)show(a,v[0])});
})();
