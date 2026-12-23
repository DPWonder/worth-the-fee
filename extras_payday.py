"""When does my Rakuten $50 arrive? A date calculator on TWO pages (engine desk, Perplexity day, 2026-12-15; the second one owner 2026-12-22).

Why: Perplexity names this site on 23 of 23 questions (AI desk paid run 12-15) and has sent 1 to 3 visits a week. It gives
the answer in its own summary, so the reader has no reason to click. The one thing a summary cannot give is the reader's own
dates: "I joined on X and bought on Y, when is the last day, and when is the money paid?". This block turns the page's own
timing table (Rakuten's pages read Dec 1 and Dec 4: 90 days to reach $50, store confirms 3 to 14 weeks after the purchase,
paid by the next of Feb 15, May 15, Aug 15, Nov 15) into two dates. Nothing here is new data; only the sum is new.

build.py's article loop calls block() for SLUGS only, in front of "The honest sum". Hidden without JavaScript. Sends the
GA event 'payday_calc'. Whether Rakuten pays a referral bonus ahead of the quarterly dates is not confirmed, and the block says so.
Owner 2026-12-22: in the first weeks of a quarter Rakuten's help page and its blog do not agree on the payment; then the later date stands first,
as in build.py's payday_tokens.
Owner 2026-12-22 (the owner, 5:34 AM: "force the click ... calculators, tools"): the page whose title asks "When is the Rakuten bonus paid if you join in ...?"
did not have it. And the last day to buy is counted as everywhere else on the site: the day of joining is day 1 of the 90, so 89 days are added, not 90
(the line under the button said March 21 and this block March 22 on the same page).
Undo: SLUGS = {}."""

# page -> (the heading it stands in front of, the day its timings were read)
SLUGS = {"is-the-rakuten-50-bonus-real": ("The honest sum", "read December 1 and 4, 2026"),
         "how-long-does-the-rakuten-50-bonus-take-to-arrive": ("Worked out from those ranges", "read December 21, 2026")}


def put(slug, body, *args):
    """The page's body with the calculator in front of its heading; unchanged when the page is not in SLUGS or the heading is gone."""
    if slug not in SLUGS:
        return body
    where, read = SLUGS[slug]
    return body.replace(f"<h2>{where}</h2>", block(*args, timings=read) + f"<h2>{where}</h2>", 1)


def block(esc, last_iso, last_text, read_text, passed, timings="read December 1 and 4, 2026"):
    """last_*: the last day to join as Rakuten's page stated it at the newest reading; passed: that day is behind the reading and no new one was posted.
    Until 2026-12-22 the day stood here by hand and would have told every visitor of January 1 that the offer "ends December 31, 2026"."""
    say = (f"Rakuten\\'s terms named {last_text} as the last day to join, and no new last day was posted when its page was read on {read_text}; the amount on the page you join from is the one that counts. "
           if passed else f"Rakuten\\'s current referral offer period ends {last_text}; a later join falls under whatever offer Rakuten shows that day. ")
    return (
        '<div id="pd" hidden style="margin:1.2rem 0;padding:.75rem 1rem;border:1px solid #d8dde3;border-radius:8px">'
        '<p style="margin:0 0 .4rem"><strong>When would your $50 arrive? Put in your own two dates.</strong></p>'
        '<p style="margin:0 0 .5rem">Uses the timings in the table above (Rakuten\'s pages, ' + timings + '). It is a sum, not a promise: '
        'Rakuten decides when a store confirms a purchase.</p>'
        '<label for="pd-j" style="display:block">Day you join Rakuten</label> '
        '<input id="pd-j" type="date" style="font:inherit;margin:.2rem .6rem .4rem 0"> '
        '<label for="pd-p" style="display:block">Day your orders reach $50</label> '
        '<input id="pd-p" type="date" style="font:inherit;margin:.2rem 0 .4rem 0">'
        '<p id="pd-o" aria-live="polite" style="margin:.3rem 0 0"></p></div>'
        "<script>document.addEventListener('DOMContentLoaded',function(){var b=document.getElementById('pd');if(!b)return;"
        "var j=document.getElementById('pd-j'),p=document.getElementById('pd-p'),o=document.getElementById('pd-o'),sent=0;"
        "function iso(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);}"
        "function fmt(d){return d.toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'});}"
        "function pd(d){var y=d.getFullYear(),c=[[1,15],[4,15],[7,15],[10,15]],i,t;for(i=0;i<4;i++){t=new Date(y,c[i][0],c[i][1]);if(t>=d)return t;}return new Date(y+1,1,15);}"
        "function mk(s){var a=s.split('-');return new Date(+a[0],+a[1]-1,+a[2]);}"
        "function add(d,n){var x=new Date(d.getTime());x.setDate(x.getDate()+n);return x;}"
        "var t=new Date();j.value=iso(t);p.value=iso(t);b.hidden=false;"
        "function go(u){if(!j.value||!p.value){o.textContent='';return;}var J=mk(j.value),P=mk(p.value),last=add(J,89),end=mk('@LAST'),m='';"
        "if(J>end)m+='@SAY';"
        "if(P<J){o.textContent='Your orders cannot reach $50 before the day you join.';return;}"
        "if(P>last){o.innerHTML=m+'Too late: the 90 days that start on '+fmt(J)+' end on <strong>'+fmt(last)+'</strong>, before '+fmt(P)+'.';return;}"
        "var e1=pd(add(P,21)),e2=pd(add(P,98));"
        "var sq=Math.floor(P.getMonth()/3)===Math.floor(e1.getMonth()/3)&&P.getFullYear()===e1.getFullYear();o.innerHTML=m+'Last day to reach $50 of qualifying orders: <strong>'+fmt(last)+'</strong>. '+(sq?'If the store confirms your orders in the typical 3 to 14 weeks, the bonus goes out with the <strong>'+fmt(e2)+'</strong> payment. Orders confirmed in 3 weeks could be in time for '+fmt(e1)+', but Rakuten\\'s blog ties that payment to orders of the quarter before.':'If the store confirms your orders in 3 weeks, the bonus goes out with the <strong>'+fmt(e1)+'</strong> payment; if it takes 14 weeks, with the <strong>'+fmt(e2)+'</strong> payment.')+' Whether a referral bonus is paid ahead of those dates is not confirmed.';"
        "if(u&&!sent){sent=1;try{if(window.gtag)gtag('event','payday_calc',{page_path:location.pathname});}catch(e){}}}"
        "j.addEventListener('change',function(){go(1)});p.addEventListener('change',function(){go(1)});go(0);});</script>").replace('@LAST', last_iso).replace('@SAY', say)
