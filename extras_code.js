/* "Promo code or cash back?" (extras_code.py writes this into /promo-code-or-cash-back/). The store, the order and the code come from the page's own address,
   ?store=Target&amount=100&percent=10 (or dollars=15), or are typed. Which store is meant is found the way of extras_order.js. What somebody types is not stored: the name of a store
   we read goes out as store_lookup with "address", "typed" or "choice" as the position, any other as "(not read)" and never as it was typed; no amount and no code goes out. */
(function () {
  var D = document, W = window, $ = function (i) { return D.getElementById(i); }, box = $('coc');
  if (!box || !$('coc-f')) return;
  var F = JSON.parse($('coc-f').textContent), S = F.s, NAMES = Object.keys(S), q = $('coc-q'), a = $('coc-a'), c = $('coc-c'), out = $('coc-out'), pick = $('coc-pick'), msg = $('coc-msg'),
    units = D.getElementsByName('coc-u'), by = Object.create(null), now = '', amt = 0, val = 0, pct = true, sent = {}, used, open, wait, x, last;

  /* ---- words and amounts ---- */
  function plain(s) { return (s.normalize ? s.normalize('NFD').replace(/[\u0300-\u036f]/g, '') : s).toLowerCase(); }
  function key(s) { return plain(s).replace(/&/g, ' and ').replace(/[^a-z0-9]/g, ''); }
  function bare(s) { return key(plain(s).replace(/&|\band\b/g, ' ').replace(/^\s*the\s+/, '').replace(/\.com$/, '')); }   /* H&M: hm; The North Face: northface */
  function round(v) { return Math.floor(v + 0.5 + 1e-9); }
  function usd(v) { return '$' + (v / 100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function el(t, s, k) { var e = D.createElement(t); if (s) e.textContent = s; if (k) e.className = k; return e; }
  function para(s, k) { var p = el('p', s, k); out.appendChild(p); return p; }
  function head(s) { para('', 'coch').appendChild(el('strong', s)); }
  function more(p, s, n) { if (!s.u) return; var e = el('a', 'More on cash back at ' + n); e.href = F.base + s.u + '/'; p.appendChild(D.createTextNode(' ')); p.appendChild(e); p.appendChild(D.createTextNode('.')); }
  function tell(t) { msg.textContent = t; msg.hidden = !t; }
  function ev(n, o) { o.page_path = location.pathname; try { W.gtag('event', n, o); } catch (e) {} }
  /* "$1,299.99", "1299.99 USD" and "649,50" are amounts; 0 stands for what is none */
  function amount(t) {
    var s = String(t).split('?')[0].replace(/us(?=\s*\$)|usd|dollars?|[$\s]|[)\]>.,;:!"'*]+$/gi, '');
    s = /,\d{1,2}$/.test(s) ? s.replace(/\./g, '').replace(/,(?=\d{1,2}$)/, '.').replace(/,/g, '') : s.replace(/,/g, '');
    s = /^(\d+\.?\d*|\.\d+)$/.test(s) ? Math.round(s * 100) / 100 : 0;
    return s <= 1e7 ? s : 0;
  }
  function unit(p) { pct = p; [].forEach.call(units, function (e) { e.checked = (e.value == 'p') == p; }); }
  function code(t) {   /* "15%", "$20", "20 dollars off": a sign decides what it is, a bare number follows the two buttons */
    if (/\$|usd|dollar/i.test(t)) unit(false); else if (/%|percent|pct/i.test(t)) unit(true);
    return amount(String(t).replace(/%|percent|pct|\boff\b/gi, ''));
  }
  function typed(v) { return v % 1 ? v.toFixed(2) : String(v); }

  /* ---- which store is meant (extras_order.js) ---- */
  function add(k, n) { if (k && S[n] && !by[k]) by[k] = n; }
  NAMES.forEach(function (n) { by[key(n)] = n; });   /* the full names first: a shorter form never takes a name away from another store */
  Object.keys(F.a).forEach(function (k) { add(k, F.a[k]); });
  NAMES.forEach(function (n) { add(bare(n), n); });
  function far(s, t) {   /* how many letters two names differ by; two swapped neighbors count as one */
    var r = [], d = [], i, j, u;
    for (j = 0; j <= t.length; j++) r[j] = j;
    for (i = 1; i <= s.length; i++) {
      u = [i];
      for (j = 1; j <= t.length; j++) {
        u[j] = Math.min(r[j] + 1, u[j - 1] + 1, r[j - 1] + (s[i - 1] == t[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && s[i - 1] == t[j - 2] && s[i - 2] == t[j - 1]) u[j] = Math.min(u[j], d[j - 2] + 1);
      }
      d = r; r = u;
    }
    return r[t.length];
  }
  function names(test) { var o = []; Object.keys(by).forEach(function (k) { if (test(k) && o.indexOf(by[k]) < 0) o.push(by[k]); }); return o; }
  /* {n: the one store it can be, or '', near: the stores it may be, loose: a letter was wrong} */
  function find(t) {
    var s = plain(t.slice(0, 80)).replace(/[\u2018\u2019`\u00b4']/g, '').trim(), k = key(s), n, w, i, d, best = 9, near;
    n = by[k] || by[bare(s)];
    if (!n && /^\S+\.\w+/.test(s)) n = by[k = key(s.replace(/^https?:\/\//, '').replace(/^(www|m|shop|store|us)\./, '').split(/[\/?#]/)[0].replace(/\.(com|net|org|co|us)$/, ''))];
    if (n || k.length < 2) return { n: n || '', near: [] };
    near = names(function (y) { return y.indexOf(k) === 0; });
    if (near.length == 1) return { n: near[0], near: [] };
    w = s.replace(/&/g, ' and ').replace(/[^a-z0-9 ]/g, ' ').split(/ +/);
    for (i = w.length - 1; i > 0 && !n; i--) n = by[key(w.slice(0, i).join(' '))];
    if (n && w.slice(i + 1).every(function (y) { return F.g.indexOf(y) >= 0; })) return { n: n, near: [] };   /* "Ulta Beauty", "Macy's department store" */
    if (n && near.indexOf(n) < 0) near.unshift(n);
    if (k.length > 2) names(function (y) { return y.indexOf(k) > 0; }).forEach(function (y) { if (near.indexOf(y) < 0) near.push(y); });
    if (!near.length && k.length > 3) {
      Object.keys(by).forEach(function (y) {
        d = far(k, y);
        if (d > (k.length > 8 ? 2 : 1) || d > best) return;
        if (d < best) { best = d; near = []; }
        if (near.indexOf(by[y]) < 0) near.push(by[y]);
      });
      if (near.length == 1 && k.length > 4) return { n: near[0], near: [], loose: 1 };
    }
    return { n: '', near: near.slice(0, 6) };
  }

  /* ---- the answer ---- */
  /* The bonus for somebody new is gone once its last day has passed, by the reader's own calendar or by Rakuten's, which is Pacific. */
  function today(z) {
    var d = new Date(), m = z && /(\d+)\/(\d+)\/(\d+)/.exec(d.toLocaleDateString('en-US', { timeZone: z, year: 'numeric', month: 'numeric', day: 'numeric' }));
    return m ? m[3] * 1e4 + m[1] * 100 + +m[2] : d.getFullYear() * 1e4 + (d.getMonth() + 1) * 100 + d.getDate();
  }
  function check() {
    var is = !!F.n && Math.max(today(), today('America/Los_Angeles')) <= F.n.end;
    if (is === open) return;
    open = is;
    if (now) draw(now);
  }
  function rows(list) {
    var d = el('dl', '', 'cocr');
    list.forEach(function (r) { var v = el('div', '', r[2] ? 'win' : ''); v.appendChild(el('dt', r[0])); v.appendChild(el('dd', r[1])); d.appendChild(v); });
    out.appendChild(d);
  }
  /* what the store's terms on Rakuten say about codes; k: a = any code, c = cancels, m = may, s = only certain codes, n = nothing, none = not read */
  function law(n, s) {
    var t = "Rakuten's terms for " + n + ', read ' + F.t[s.t] + ', ', own = " That does not go for the codes on Rakuten's own page for " + n + '.', also = s.q && s.k != 's' ? ' ' + s.q : '',
      all = " Its general terms, read " + F.help + ', hold for every store: with a code that Rakuten did not provide, you might not earn the cash back.';
    return s.k == 'a' ? 'By ' + t + 'an order with a promo code earns no cash back. They make no clear exception for the codes Rakuten itself lists there.' + also :
      s.k == 'c' ? 'By ' + t + 'a code that Rakuten does not list cancels the cash back.' + own + also :
      s.k == 'm' ? 'By ' + t + 'a code that Rakuten does not list may cancel the cash back.' + own + also :
      s.k == 's' ? t + (s.q ? 'name only one kind of code that costs the cash back: ' + s.q + '.' : 'name certain codes that cost the cash back: read them on its page for the store.') + all :
      s.k == 'n' ? t + 'say nothing about codes.' + all + also :
      "We have not read what Rakuten's terms for " + n + ' say about codes.' + all;
  }
  function fresh(s, up, K) {   /* what the code means for somebody who would be new to Rakuten */
    if (!open) return;
    var p = para(''), o = F.n, any = '$' + o.asks + ' of items that earn cash back, within ' + o.days + ' of joining.';
    p.appendChild(el('strong', "Rakuten's $" + o.bonus + ' for new members' + (K && !s.z && amt >= o.asks ? ':' : '')));
    p.appendChild(D.createTextNode(K && !s.z && amt >= o.asks ?
      ' without the code, this order could bring it, too: ' + (up ? 'up to ' : '') + usd(K + o.bonus * 100) + ' in all. Or use the code here and let other orders bring it: ' + any :
      ' takes ' + any + ' An order whose cash back is canceled does not count toward it.'));
  }
  function draw(n) {
    var s = S[n], A = round(amt * 100), C = pct ? round(amt * val) : Math.min(round(val * 100), A), r = s.r ? s.r[0] : 0, up = !!s.r && !!s.r[1], both = s.k != 'a' && s.k != 'c',
      K = round(amt * r), T = C + round((A - C) / 100 * r), lo = up && s.x ? round(amt * s.x[0]) : 0, day = s.d || F.day, cash = lo ? usd(lo) + ' to ' + usd(K) : (up ? 'up to ' : '') + usd(K),
      seen = (up ? 'up to ' : '') + r + '%' + (s.s ? ', ' + s.s : '') + ', read ' + day, off = 'Take the code: ' + usd(C) + ' off today.', later = 'paid weeks or months later', least = Math.round(C / A * 1000) / 10 + '%', p;
    now = n;
    last = '';
    box.className = 'coc';
    out.textContent = '';
    out.hidden = false;
    if (!A || !C) return para('Type your order and what the code takes off.');
    if (!r) {
      if (s.w == 'n') { head(off); p = para('Rakuten showed no cash back at ' + n + ' on ' + day + ', so there is none to lose there.'); }
      else if (s.w == 'd') { head('Two amounts in dollars: compare them.'); para('The code saves ' + usd(C) + '. Rakuten pays ' + s.h + ' at ' + n + (s.s ? ' (' + s.s + ')' : '') + ', read ' + day + ": a dollar amount with conditions of its own, so there is no sum for it here. They stand on Rakuten's page for the store."); }
      else { head('No new rate to compare with.'); para((s.h ? 'We last read ' + s.h + ' at ' + n + ' on ' + day + ', too long ago for a sum.' : 'We have read no rate for ' + n + '.') + ' The code saves ' + usd(C) + ': the cash back is more only at a rate above ' + least + '.'); }
      more(p || para(law(n, s)), s, n);
      return fresh(s, 0, 0);
    }
    if (C >= K) {
      head(C == K && !up ? 'The same either way: ' + usd(C) + '. Take the code.' : off);
      para(up ? 'The cash back would be ' + usd(K) + ' at most (' + seen + '), ' + later + (both ? '.' : ', and you cannot have both.') :
        C == K ? 'It counts today, and the cash back (' + seen + ') is ' + later + '.' + (both ? '' : ' You cannot have both.') :
        both ? 'Even if it cancels the cash back, that is more than the ' + usd(K) + ' you would get without it (' + seen + '), ' + later + '.' :
        'The cash back would be ' + usd(K) + ' (' + seen + '), ' + later + ', and you cannot have both.');
    } else if (up && C >= lo) {
      head('It depends on what you buy.');
      para('The code saves ' + usd(C) + ' today. The cash back is more only where your items earn above ' + least + ': ' + (s.x ? "Rakuten's list for " + n + ' runs from ' + s.x[0] + '% to ' + s.x[1] + '%, read ' + day :
        "Rakuten's rate there is " + seen + ', and most items earn less') + '. It is ' + later + '.');
    } else {
      head('Leave the code off: ' + cash + ' in cash back.');
      para('The code would save ' + usd(C) + (both ? ' for sure, and more only if the cash back (' + seen + ') is paid all the same.' : ' and cost you the cash back (' + seen + ').') + ' Cash back is ' + later + '.');
    }
    rows(both ? [['With the code, cash back canceled', usd(C), C >= K], ['With the code, cash back paid', (up ? 'up to ' : '') + usd(T)], ['Cash back, no code', cash, C < (up ? lo : K)]] :
      [['With the code, no cash back', usd(C), C >= K], ['Cash back, no code', cash, C < (up ? lo : K)]]);
    p = para(law(n, s));
    if (C < K && s.e) p = para('At ' + n + ', ' + s.e + '.');   /* the advice rests on the cash back, so say what earns none */
    more(p, s, n);
    fresh(s, up, K);
  }
  function choices(list, lead) {   /* stores to press */
    pick.textContent = '';
    pick.hidden = !list.length;
    if (lead) pick.appendChild(el('p', lead));
    list.forEach(function (n) { var e = el('button', n); e.type = 'button'; e.onclick = function () { q.value = n; show('choice'); }; pick.appendChild(e); });
  }
  function unknown(t, near) {
    var A = round(amt * 100), C = pct ? round(amt * val) : Math.min(round(val * 100), A);
    now = '';
    last = t;
    box.className = 'coc';
    out.hidden = false;
    out.textContent = '';
    head('We have not read that store.');
    para('Neither a rate nor terms for \u201c' + (t.length > 40 ? t.slice(0, 40) + '\u2026' : t) + '\u201d stand in our readings.' + (A && C ? ' Your code saves ' + usd(C) + ', and cash back is more only at a rate above ' + Math.round(C / A * 1000) / 10 + '%.' : '') +
      ' If Rakuten does not list the store, there is no cash back to lose.');
    choices(near, near.length ? 'Did you mean one of these?' : '');
  }
  function count(n, how) { if (!sent[n]) { sent[n] = 1; ev('store_lookup', { store: n, position: how }); } }
  /* how: "live" while somebody types, "typed" once the field is left, "choice" for a pressed name, "address" for the one in the page's address */
  function show(how) {
    var t = q.value.replace(/\s+/g, ' ').trim(), g = find(t), n = g.n;
    if (how != 'address') tell('');
    choices([]);
    if (!t) { if (how != 'live' && now) q.value = now; return; }
    if (how == 'live' && (!n || g.loose)) {
      now = last = '';
      out.hidden = true;
      return choices(g.loose ? [n] : g.near);
    }
    if (n) {
      if (g.loose) tell('We read \u201c' + t.slice(0, 40) + '\u201d as ' + n + '.');
      if (how != 'live') q.value = n;
      draw(n);
    } else unknown(t, g.near);
    clearTimeout(wait);   /* "Cor" shows Corsair on the way to Corner Shop: a store that somebody is still typing is counted only once it stays */
    if (how == 'live') wait = setTimeout(function () { count(n, 'typed'); }, 1500); else count(n || '(not read)', how);
  }
  function sum() {   /* another amount or another code, for the store that stands there */
    amt = amount(a.value);
    val = code(c.value);
    tell(pct && val > 100 ? 'A code cannot take off more than 100 percent. For dollars, press \u201cdollars\u201d.' : '');
    if (pct && val > 100) val = 0;
    if (!used && now) { used = 1; ev('store_calc_use', { store: now }); }
    if (now) draw(now); else if (last) unknown(last, find(last).near);
  }

  /* ---- start ---- */
  NAMES.forEach(function (n) { x = D.createElement('option'); x.value = n; $('coc-names').appendChild(x); });
  $('coc-in').hidden = false;
  q.addEventListener('input', function () { show('live'); });
  q.addEventListener('change', function () { if (q.value != now) show('typed'); });   /* after Enter the full name stands there already, and what was read as what stays said */
  q.addEventListener('keydown', function (e) { if (e.key == 'Enter') { e.preventDefault(); show('typed'); q.blur(); } });
  [q, a, c].forEach(function (f) { f.addEventListener('focus', function () { f.select(); }); });
  [a, c].forEach(function (f) { f.addEventListener('input', sum); f.addEventListener('keydown', function (e) { if (e.key == 'Enter') { e.preventDefault(); f.blur(); } }); });
  [].forEach.call(units, function (e) { e.addEventListener('change', function () { c.value = c.value.replace(/[$%]|usd|dollars?|percent|pct/gi, '').trim(); pct = e.value == 'p'; sum(); }); });
  /* the address: an "&" in a name that nobody wrote as %26 (?store=H&M&amount=80) belongs to the name, and "&amp;" is an "&" */
  var p = {}, k;
  location.search.slice(1).replace(/&amp;/gi, '&').split('&').forEach(function (s) {
    var i = s.indexOf('='), v = s.slice(i + 1).replace(/\+/g, ' ');
    try { v = decodeURIComponent(v); } catch (e) {}
    if (i > 0) p[k = s.slice(0, i).toLowerCase()] = v; else if (s && k == 'store') p.store += '&' + v;
  });
  var from = p.amount || p.order || p.total, cut = p.percent || p.dollars || p.code || p.discount, notes = [];
  if (from) { if (amount(from)) a.value = typed(amount(from)); else notes.push('The amount in the address could not be read, so this is for $' + a.value + '.'); }
  if (cut) {
    if (p.dollars && !p.percent) unit(false);
    x = code(cut);
    if (x && !(pct && x > 100)) c.value = typed(x); else { unit(true); notes.push('The code in the address could not be read, so this is for ' + c.value + '%.'); }
  }
  amt = amount(a.value);
  val = code(c.value);
  x = (p.store || '').trim();
  check();
  if (x) { q.value = x; show('address'); } else { q.value = F.first; draw(F.first); }
  if (notes.length) tell((msg.hidden ? '' : msg.textContent + ' ') + notes.join(' '));
  D.addEventListener('visibilitychange', check);
  W.addEventListener('pageshow', check);
  setInterval(check, 60000);
})();
