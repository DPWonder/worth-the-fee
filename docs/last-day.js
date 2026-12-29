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
(function(){var O={"bonus": "$50", "spend": "$50", "days": 90, "end": "2027-03-31", "base": "/", "counts": "https://itsworththefee.com/rakuten-bonus-qualifying-purchase-what-counts/", "first": "2026-12-30", "newest": "2027-06-28", "at": {"pd-j": ["pd-o", "payday"], "jo-j": ["jo-o", "lookup"]}, "also": {"pd-p": "pd-j"}},D=document;
D.addEventListener("change",function(e){var f=D.getElementById(O.also[e.target.id]||e.target.id),w=f&&O.at[f.id];if(!w)return;var o=D.getElementById(w[0]),was=D.getElementById("last-day-keep"),v=/^(\d{4})-(\d\d)-(\d\d)$/.exec(f.value);
if(was)was.remove();if(!o||!v)return;var j=new Date(+v[1],v[2]-1,+v[3]),l=new Date(+v[1],v[2]-1,+v[3]+O.days-1);if(j>O.end||o.textContent.indexOf(l.toLocaleDateString("en-US",{month:"long",day:"numeric",year:"numeric"}))<0)return;   // only beside the same day in the result itself
var k=wtfKeep(O,l,j,w[1]);if(k){k.id="last-day-keep";o.insertAdjacentElement("afterend",k)}});
var z=O.end.split("-");O.end=new Date(+z[0],z[1]-1,+z[2])})();
