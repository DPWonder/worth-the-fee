/* The calculator for every store, /cash-back-calculator/ (extras_order.py writes this into that page). The store and the amount come from the page's own address,
   ?store=Best+Buy&amount=649, or are typed. What is known about each store stands in #od-f; the sums and their words come from tools.js, which is run once more on the
   new box, so there is one set of words for every calculator here. What somebody types is not stored; the name of a store we read goes out as store_lookup, with "address",
   "typed" or "choice" as the position, and a name we do not read goes out as "(not read)" and never as it was typed. */
(function () {
  var D = document, W = window, $ = function (i) { return D.getElementById(i); }, box = $('order'), hold = $('od-calc'), js = D.querySelector('script[src*="/tools.js"]');
  if (!box || !hold || !js || !$('od-f')) return;
  var F = JSON.parse($('od-f').textContent), S = F.s, NAMES = Object.keys(S), q = $('od-q'), a = $('od-a'), msg = $('od-msg'), pick = $('od-pick'), say = $('od-say'), join = hold.querySelector('.occta').cloneNode(true),
    PAID = 'These stores paid a percentage at Rakuten on ' + F.day + ':', tpl = hold.innerHTML, fine = join.querySelector('.fine'), words = fine.textContent, by = Object.create(null), now = '', amt, open, used, sent = {}, terms = D.querySelector('.odoffer'), asks, x;

  /* ---- words and amounts ---- */
  function plain(s) { return (s.normalize ? s.normalize('NFD').replace(/[\u0300-\u036f]/g, '') : s).toLowerCase(); }
  function key(s) { return plain(s).replace(/&/g, ' and ').replace(/[^a-z0-9]/g, ''); }
  function bare(s) { return key(plain(s).replace(/&|\band\b/g, ' ').replace(/^\s*the\s+/, '').replace(/\.com$/, '')); }   /* H&M: hm; The North Face: northface; Booking.com: booking */
  function round(x) { return Math.floor(x + 0.5 + 1e-9); }
  function usd(c) { return '$' + (c / 100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function short(v) { return usd(round(v * 100)).replace(/\.00$/, ''); }
  function put(p, t, strong) { var e = strong ? D.createElement('strong') : D.createTextNode(t); if (strong) e.textContent = t; p.appendChild(e); return e; }
  function para(t) { var p = D.createElement('p'); if (t) put(p, t); say.appendChild(p); return p; }
  function to(p, t, href) { var e = D.createElement('a'); e.href = href; e.textContent = t; p.appendChild(e); }
  function ev(n, o) { o.page_path = location.pathname; try { W.gtag('event', n, o); } catch (e) {} }
  /* "$1,299.99", "1299.99 USD", "649 dollars" and "649,50" are amounts; 0 stands for what is none */
  function amount(t) {
    var s = String(t).split('?')[0].replace(/us(?=\s*\$)|usd|dollars?|[$\s]|[)\]>.,;:!"'*]+$/gi, '');
    s = /,\d{1,2}$/.test(s) ? s.replace(/\./g, '').replace(/,(?=\d{1,2}$)/, '.').replace(/,/g, '') : s.replace(/,/g, '');
    s = /^(\d+\.?\d*|\.\d+)$/.test(s) ? Math.round(s * 100) / 100 : 0;
    return s <= 1e7 ? s : 0;
  }
  function typed(v) { return v % 1 ? v.toFixed(2) : String(v); }
  /* what an order brings at BeFrugal, as tools.js works it out for everybody who is no new member; used where Rakuten has no sum, and to see which button leads there */
  function bsum(v, b) {
    var on = b[4] ? Math.min(v, b[4]) : v;
    return !b[5] ? round(v * b[0]) : b[6] ? round(v * b[5] + Math.min(v * (b[0] - b[5]), b[6] * 100)) : round(on * b[0] + (v - on) * b[5]);
  }

  function first(v, b) {   /* a new member's first order there, worked out as in tools.js */
    var on = b[4] ? Math.min(v, b[4]) : v;
    return b[6] ? round(v * b[0] + Math.min(v * (b[3] - b[0]), b[6] * 100)) : round(on * b[3] + (v - on) * b[0]);
  }
  function part(v, b) {   /* where BeFrugal's rate does not hold for the whole amount, in the words of tools.js */
    return b[5] && b[4] && v > b[4] ? ' (' + b[5] + '% above ' + short(b[4]) + ')' : b[5] && b[6] && v * (b[0] - b[5]) > b[6] * 100 ? ' (at most $' + b[6] + ' more than at ' + b[5] + '%)' : '';
  }

  /* ---- which store is meant ---- */
  function add(k, n) { if (k && S[n] && !by[k]) by[k] = n; }
  NAMES.forEach(function (n) { by[key(n)] = n; });   /* the full names first: a shorter form never takes a name away from another store */
  Object.keys(F.a).forEach(function (k) { add(k, F.a[k]); });
  NAMES.forEach(function (n) { add(bare(n), n); });
  function far(s, t) {   /* how many letters two names differ by; two swapped neighbors count as one */
    var p, r = [], c = [], i, j, u;
    for (j = 0; j <= t.length; j++) r[j] = j;
    for (i = 1; i <= s.length; i++) {
      u = [i];
      for (j = 1; j <= t.length; j++) {
        u[j] = Math.min(r[j] + 1, u[j - 1] + 1, r[j - 1] + (s[i - 1] == t[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && s[i - 1] == t[j - 2] && s[i - 2] == t[j - 1]) u[j] = Math.min(u[j], c[j - 2] + 1);
      }
      c = r; r = u;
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
    near = names(function (x) { return x.indexOf(k) === 0; });
    if (near.length == 1) return { n: near[0], near: [] };
    w = s.replace(/&/g, ' and ').replace(/[^a-z0-9 ]/g, ' ').split(/ +/);
    for (i = w.length - 1; i > 0 && !n; i--) n = by[key(w.slice(0, i).join(' '))];
    if (n && w.slice(i + 1).every(function (x) { return F.g.indexOf(x) >= 0; })) return { n: n, near: [] };   /* "Ulta Beauty", "Macy's department store" */
    if (n && near.indexOf(n) < 0) near.unshift(n);
    if (k.length > 2) names(function (x) { return x.indexOf(k) > 0; }).forEach(function (x) { if (near.indexOf(x) < 0) near.push(x); });
    if (!near.length && k.length > 3) {
      Object.keys(by).forEach(function (x) {
        d = far(k, x);
        if (d > (k.length > 8 ? 2 : 1) || d > best) return;
        if (d < best) { best = d; near = []; }
        if (near.indexOf(by[x]) < 0) near.push(by[x]);
      });
      if (near.length == 1 && k.length > 4) return { n: near[0], near: [], loose: 1 };
    }
    return { n: '', near: near.slice(0, 6) };
  }

  /* ---- what the page shows ---- */
  /* The $50 is gone once its last day has passed, by the reader's own calendar or by Rakuten's, which is Pacific. Nothing on this page may promise it after that. */
  function today(z) {
    var d = new Date(), m = z && /(\d+)\/(\d+)\/(\d+)/.exec(d.toLocaleDateString('en-US', { timeZone: z, year: 'numeric', month: 'numeric', day: 'numeric' }));
    return m ? m[3] * 1e4 + m[1] * 100 + +m[2] : d.getFullYear() * 1e4 + (d.getMonth() + 1) * 100 + d.getDate();
  }
  function check() {
    var is = !!F.end && Math.max(today(), today('America/Los_Angeles')) <= F.end;
    if (is === open) return;
    open = is;
    if (terms) { asks = asks || terms.innerHTML; terms.innerHTML = is ? asks : F.over; }   /* our own words, out of #od-f */
    if (now) draw(now);
  }
  function label(e) { if (!open) [].forEach.call(e.querySelectorAll('a[data-side="rk"]'), function (z) { z.textContent = F.join; }); }   /* the usual words speak of the bonus */
  /* under the buttons: what the $50 asks for, while there is one */
  function under(p, both) {
    var t = open ? words : words.replace(F.w50, '');
    p.textContent = both ? t : t.replace('the site you joined', 'Rakuten');
  }
  function choices(list, lead) {   /* stores to press, with the same amount */
    var p = D.createElement('p'), o = D.createElement('span');
    pick.textContent = '';
    pick.hidden = !list.length;
    if (lead) { p.textContent = lead; pick.appendChild(p); }
    o.className = 'ocquick';
    list.forEach(function (n) {
      var e = D.createElement('button'), s = S[n];
      e.type = 'button';
      e.textContent = n + (s.r ? ' ' + (s.r[1] ? 'up to ' : '') + s.r[0] + '%' : '');
      e.onclick = function () { q.value = n; show('choice'); };
      o.appendChild(e);
    });
    pick.appendChild(o);
  }
  function note(n, s) {   /* what the highest rate is for, and what this store's terms leave out (extras_order.py _note writes the words) */
    return (s.y ? s.y + ' ' : '') + (open && s.z ? s.z : (open && s.p ? F.p[s.p - 1] : '') + (s.t || F.u).split('{s}').join(n).replace('{+}', open && !s.n ? F.q : ''));
  }
  function more(p, n, s) { if (s.u) { put(p, ' '); to(p, 'More on cash back at ' + n, F.base + s.u + '/'); put(p, '.'); } }
  function all(n, s) {   /* the whole list of what the store leaves out, behind one press */
    var e = D.createElement('details'), t = D.createElement('summary'), u = D.createElement('ul');
    e.className = 'odterms';
    t.textContent = F.terms + n;
    s.e.forEach(function (i) { var l = D.createElement('li'); l.textContent = i; u.appendChild(l); });
    e.appendChild(t);
    e.appendChild(u);
    return e;
  }
  function fresh(p, s) {   /* what somebody new to BeFrugal gets there on a first order, where no line for somebody new says it already */
    var b = s.b, u = b[1] ? 'up to ' : '', c = b[3] ? first(amt, b) : 0;
    if (c <= bsum(amt, b)) return 0;
    put(p, ' ');
    put(p, 'New to BeFrugal?', 1);
    put(p, ' A first order there brings ');
    put(p, u + usd(c), 1);
    put(p, ' (' + u + b[3] + '% on ' + (b[4] ? 'up to ' + short(b[4]) + ' of ' : '') + 'a first order' + (b[6] ? ', at most $' + b[6] + ' extra' : '') + ').' + (F.bp && !s.f ? ' Its $' + F.bp + ' for new members is not in that sum.' : ''));
    return c;
  }
  function own(n) {   /* the sentence with the finished link follows the store and the amount */
    $('od-link').href = F.base + F.path + (x = '?store=' + encodeURIComponent(n).replace(/%20/g, '+').replace(/'/g, '%27') + '&amount=' + typed(amt));
    $('od-link').textContent = F.site + F.path + x;
    $('od-what').textContent = short(amt) + ' at ' + n;
  }
  function draw(n) {
    var s = S[n], b = s.b, l = s.l, c, p, day = s.d || F.day;
    now = n;
    box.className = 'order';
    own(n);
    say.textContent = '';
    hold.hidden = !s.r;
    say.hidden = !!s.r;
    join.hidden = true;
    if (!s.r) return other(n, s, day);
    hold.innerHTML = tpl;
    c = hold.querySelector('.ordercalc');
    function set(k, v) { if (v === undefined || v === null || v === false) c.removeAttribute(k); else c.setAttribute(k, v); }
    set('data-store', n);
    set('data-rk', s.r[0]); set('data-rk-upto', s.r[1] ? '' : null);
    set('data-bf', b && b[0]); set('data-bf-upto', b && b[1] ? '' : null); set('data-bf-say', b && b[2] ? F.say[b[2]] : null);
    ['first', 'cap', 'rest', 'extra'].forEach(function (k, i) { set('data-bf-' + k, b && b[3 + i] ? b[3 + i] : null); });
    set('data-bfno', s.f ? '' : null); set('data-once', s.o ? '' : null);
    set('data-limit', l && l[0]); set('data-over', l && l[1]);
    if (!b) { set('data-bfplus'); set('data-bffrom'); }
    p = c.querySelector('#oc-new');
    if (!open || s.n) { set('data-plus'); if (p) p.remove(); }
    else if (p) p.textContent = '';
    p = c.querySelector('.ochead');
    p.textContent = '';
    put(p, n, 1);
    put(p, (s.d ? ', not read since ' : ', read ') + day + ': ' + s.h + '.');
    c.querySelector('.ocres').textContent = '';
    p = c.querySelector('.ocnot');
    p.textContent = note(n, s);
    more(p, n, s);
    if (x = c.querySelector('.odterms')) x.remove();
    if (s.e) p.parentNode.insertBefore(all(n, s), p.nextSibling);
    under(c.querySelector('.occta .fine'), b);
    label(c);
    c.lastElementChild.textContent = (b && b[2] ? 'Rates' : 'Headline rate' + (b ? 's' : '')) + ' read ' + day + ' from ' + (b ? "each site's" : "Rakuten's") + ' public page for ' + n + '.' +
      (s.r[1] || (b && b[1]) ? ' "Up to" means the top rate applies to some items only and most earn less.' : '') +
      " A rate can change within a day, so the store's page on " + (b ? 'each site' : 'Rakuten') + ' is the one that counts.';
    x = D.createElement('script');
    x.src = js.src;
    x.onload = function () { this.remove(); if (now == n) sum(); };
    x.onerror = function () { c.querySelector('.ocres').textContent = 'The sums did not load. Reload the page to try again.'; };
    D.body.appendChild(x);
  }
  /* the sums, for the amount in the field */
  function sum() {
    var s = S[now], inp = hold.querySelector('input'), rest = $('od-rest'), g = W.gtag, over = s.l && amt > s.l[0], r, b, win, one;
    inp.value = amount(a.value) ? amt : '';   /* "2k" is no 2 */
    W.gtag = null;   /* tools.js counts typing; this is not somebody typing */
    inp.dispatchEvent(new Event('input'));
    W.gtag = g;
    x = hold.querySelector('.ocres').firstChild;   /* "A $80 order" is what tools.js says for every amount */
    if (x && x.nodeType == 3) x.nodeValue = x.nodeValue.replace(/^A (?=\$(8|1[18](?!\d)))/, 'An ');
    x = hold.querySelector('#oc-new');
    if (x && !s.r[1]) [].forEach.call(x.childNodes, function (e) { if (e.nodeType == 3) e.nodeValue = e.nodeValue.replace(F.full[0], F.full[1]); });
    r = over ? 0 : round(amt * s.r[0]); b = s.b ? bsum(amt, s.b) : 0; win = b > r;
    rest.textContent = '';
    one = 0;
    if (!over && amount(a.value)) {
      if (s.x) put(rest, "Rakuten's list there runs from " + s.x[0] + '% to ' + s.x[1] + '%: ' + usd(round(amt * s.x[0])) + ' to ' + usd(round(amt * s.x[1])) + ', depending on the order, and nothing for what its terms leave out.');
      if (s.w) put(rest, ' ' + s.w);
      if (s.b && (!open || s.n)) one = fresh(rest, s);
    }
    rest.hidden = !rest.textContent;
    if (open && !s.n) return;   /* tools.js shows the button of the site that brings more */
    [].forEach.call(hold.querySelectorAll('.occta a'), function (e) { e.hidden = e.getAttribute('data-side') == 'bf' ? !win && one <= r : over || win && !s.b[1]; });
  }
  /* no percentage at Rakuten: nothing, a dollar amount, no reading at all */
  function other(n, s, day) {
    var p = para(), b = s.b, k = s.k;
    if (k == 't') { put(p, n, 1); put(p, ': ' + s.t + (open && s.a ? s.a : '')); more(p, n, s); }
    else { put(p, n, 1); put(p, (s.d ? ', not read since ' : ', read ') + day + ': ' + s.h + '.'); }
    if (k == 'n') {
      put(p, ' An order there earns nothing through Rakuten' + (open ? ' and does not count toward its new-member bonus.' : '.'));
      more(p, n, s);
    }
    if (k == 'd') {
      put(p, ' That is a dollar amount with conditions of its own and not a share of what you pay, so there is no sum for ' + short(amt) + " here. Read the conditions on Rakuten's page for the store.");
      p = para(note(n, s));
      more(p, n, s);
      if (s.e) say.appendChild(all(n, s));
    }
    if (k == 'o') { put(p, ' That is too long ago for a sum.'); more(p, n, s); self(); }
    if (k == 't' && s.h) para('BeFrugal is a separate cash back site. Read ' + day + ': ' + s.h + '.');
    if (b && k != 'd') fresh(para((k == 't' ? 'At its ' : "At BeFrugal's ") + F.say[b[2]] + ' of ' + (b[1] ? 'up to ' : '') + b[0] + '%' + part(amt, b) + ', this ' + short(amt) + ' order brings ' + (b[1] ? 'up to ' : '') + usd(bsum(amt, b)) + ' there.' +
      (b[1] ? ' "Up to" means the top rate applies to some items only and most earn less.' : '')), s);
    if (s.v || k == 'd') {
      join.hidden = false;
      label(join);
      [].forEach.call(join.querySelectorAll('a'), function (e) { e.hidden = e.getAttribute('data-side') == 'bf' ? !s.v : k != 'd'; });
      if (k == 'd') under(fine, s.v); else fine.textContent = F.wbf;
    }
    if (s.m) choices(s.m, PAID);
  }
  function self() {   /* the sum anybody can do with a rate read at Rakuten */
    para('If you see a rate for it on Rakuten\'s own site: at 1% this ' + short(amt) + ' order brings ' + usd(round(amt)) + ', at 5% ' + usd(round(amt * 5)) + ' and at 10% ' + usd(round(amt * 10)) + '.');
  }
  function unknown(t, near) {
    now = '';
    box.className = 'order';
    hold.hidden = join.hidden = true;
    say.hidden = false;
    say.textContent = '';
    var p = para('We do not read a rate for ');
    put(p, '\u201c' + (t.length > 40 ? t.slice(0, 40) + '\u2026' : t) + '\u201d', 1);
    put(p, ', so there is no sum for it here. ' + (near.length ? 'Did you mean one of these?' : 'Rakuten has more stores than the ' + F.n + ' we read each morning; if it does not list this one, an order there earns nothing through it.'));
    if (near.length) return choices(near);
    self();
    choices(F.m, PAID);
  }
  function tell(t) { msg.textContent = t; msg.hidden = !t; }
  /* how: "live" while somebody types, "typed" once the field is left, "choice" for a pressed name, "address" for the one in the page's address */
  function show(how) {
    var t = q.value.replace(/\s+/g, ' ').trim(), g = find(t), n = g.n;
    if (how != 'address') tell('');
    choices([]);
    if (!t) { if (how != 'live' && now) q.value = now; return; }
    if (how == 'live' && (!n || g.loose)) {
      now = '';
      hold.hidden = say.hidden = join.hidden = true;
      if (g.near.length || g.loose) choices(g.loose ? [n] : g.near); else if (key(t).length > 1) tell('No store by that name among the ' + F.n + ' we read.');
      return;
    }
    if (n) {
      if (g.loose) tell('We read \u201c' + t.slice(0, 40) + '\u201d as ' + n + '.');
      if (how != 'live') q.value = n;
      if (n != now) draw(n); else if (S[n].m) choices(S[n].m, PAID);
    } else unknown(t, g.near);
    n = n || '(not read)';
    if (!sent[n]) { sent[n] = 1; ev('store_lookup', { store: n, position: how == 'live' ? 'typed' : how }); }
  }

  /* ---- start ---- */
  join.id = 'od-join';   /* the same buttons, for the stores without a sum */
  join.hidden = true;
  say.parentNode.insertBefore(join, pick);
  NAMES.forEach(function (n) { x = D.createElement('option'); x.value = n; $('od-names').appendChild(x); });
  $('od-in').hidden = false;
  q.addEventListener('input', function () { show('live'); });
  q.addEventListener('change', function () { if (q.value != now) show('typed'); });
  q.addEventListener('keydown', function (e) { if (e.key == 'Enter') { e.preventDefault(); show('typed'); q.blur(); } });
  q.addEventListener('focus', function () { q.select(); });
  a.addEventListener('focus', function () { a.select(); });
  a.addEventListener('keydown', function (e) { if (e.key == 'Enter') { e.preventDefault(); a.blur(); } });
  a.addEventListener('input', function () {
    var v = amount(a.value);
    if (v) amt = v;
    if (!used && now) { used = 1; ev('store_calc_use', { store: now }); }
    if (now && S[now].r) {
      own(now);
      sum();
    } else if (now) draw(now);
    else if (q.value.trim()) show('typed');
  });
  /* the address: an "&" in a name that nobody wrote as %26 (?store=H&M&amount=80) belongs to the name, and "&amp;" is an "&" */
  x = { store: '', amount: '' };
  location.search.slice(1).replace(/&amp;/gi, '&').split('&').forEach(function (p) {
    var i = p.indexOf('='), v = p.slice(i + 1).replace(/\+/g, ' ');
    try { v = decodeURIComponent(v); } catch (e) {}
    if (i > 0) x[used = p.slice(0, i).toLowerCase()] = v; else if (p && used == 'store') x.store += '&' + v;
  });
  used = 0;
  amt = amount(x.amount) || (x.amount || x.store ? 100 : amount(a.value));   /* no address at all: the example that stands on the page */
  if (x.amount && !amount(x.amount)) tell('The amount in the address could not be read, so this is for $100.');
  a.value = typed(amt);
  x = x.store.trim();
  q.value = x || F.first;
  open = null;
  check();
  if (x) show('address'); else draw(F.first);
  D.addEventListener('visibilitychange', check);
  W.addEventListener('pageshow', check);
  setInterval(check, 60000);
})();
