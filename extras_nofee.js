/* "Amex cards with no annual fee" (extras_nofee.py writes this into the page). The month comes from the five fields or from the page's own address,
   ?online=250&supermarkets=350&gas=100&restaurants=100&other=200. What somebody types stays on the page: only that the sum was used goes out, once, without an amount. */
(function () {
  var D = document, W = window, $ = function (i) { return D.getElementById(i); }, box = $('ncs');
  if (!box || !$('ncs-f')) return;
  var F = JSON.parse($('ncs-f').textContent), out = $('ncs-out'), msg = $('ncs-msg'), all = $('ncs-all'), f = F.k.map(function (k, i) { return $('ncs-' + i); }), used, named;

  /* ---- words and amounts ---- */
  function round(v) { return Math.floor(v + 0.5 + 1e-9); }
  function num(v) { return String(v).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function usd(v) { return '$' + num(round(v)); }
  function full(v) { return '$' + (v % 1 ? v.toFixed(2) : String(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function el(t, s, k) { var e = D.createElement(t); if (s) e.textContent = s; if (k) e.className = k; return e; }
  function para(s, k) { var p = el('p', s, k); out.appendChild(p); return p; }
  function tell(t) { msg.textContent = t; msg.hidden = !t; }
  /* "$1,299.99", "1299.99 USD" and "649,50" are amounts; an empty field is 0, and -1 stands for what is none */
  function amount(t) {
    var s = String(t).split('?')[0].replace(/us(?=\s*\$)|usd|dollars?|[$\s]|[)\]>.,;:!"'*]+$/gi, '');
    if (!s) return 0;
    s = /,\d{1,2}$/.test(s) ? s.replace(/\./g, '').replace(/,(?=\d{1,2}$)/, '.').replace(/,/g, '') : s.replace(/,/g, '');
    s = /^(\d+\.?\d*|\.\d+)$/.test(s) ? Math.round(s * 100) / 100 : -1;
    return s <= 1e6 ? s : -1;
  }
  /* An offer is gone once its last day has passed, by the reader's own calendar. */
  function today() { var d = new Date(); return d.getFullYear() * 1e4 + (d.getMonth() + 1) * 100 + d.getDate(); }

  /* ---- the sum ---- */
  /* what a year of such months brings, in the card's own unit: dollars, points or miles; better: under the card's own condition (a: field, rate, up to how much a year), so that every
     online order starts at Rakuten, or all groceries come from Albertsons' stores */
  function back(c, m, better) {
    var s = 0;
    c.r.forEach(function (r, i) {
      var y = m[i] * 12, a = better && c.a[0] == i ? c.a : [i, r, c.l], top = a[2] && a[1] > 1 ? Math.min(y, a[2]) : y;
      s += top * a[1] + (y - top);
    });
    return c.u ? s : s / 100;
  }
  function worth(c, n) { return c.u ? n * c.v / 100 : n; }
  function cell(tr, s) { tr.appendChild(el('td', s)); }
  function row(body, name, year, first, note, win, join) {
    var a = el('tr', '', win ? 'win' : ''), b = el('tr', '', 'ncsn'), h = el('th', name), d = el('td'), l;
    if (join) {   /* the card behind our button: a way down to it */
      d.appendChild(D.createTextNode('Behind our button: '));
      l = el('a', 'how to get to it');
      l.href = '#ncs-join';
      d.appendChild(l);
    }
    d.appendChild(D.createTextNode(note));
    h.setAttribute('scope', 'row');
    d.setAttribute('colspan', '3');
    a.appendChild(h);
    cell(a, year);
    cell(a, first);
    b.appendChild(d);
    body.appendChild(a);
    body.appendChild(b);
  }
  function draw(m) {
    var total = Math.round(m.reduce(function (a, b) { return a + b; }, 0) * 100) / 100, flat = total * 12 * F.flat / 100, R, top, first, by = {}, said = [], own, via, both, t, h, r, b, at = 0, put, T = round(flat), cash;
    box.className = 'ncs';
    out.textContent = '';
    all.textContent = 'In all ' + full(total) + ' a month' + (used || named ? '' : ', an example');
    if (!total) return para('Type what you pay by card in a month.');
    R = F.c.map(function (c, i) {
      var n = back(c, m), o = c.o && !(c.end && today() > c.end) ? c.o : null, reach = !!o && total * o[2] >= o[1];
      return by[c.k] = { c: c, o: o, n: n, i: i, reach: reach, y: round(worth(c, n)), f: round(worth(c, n + (reach ? o[0] : 0))) };
    });
    R.sort(function (a, b) { return b.y - a.y || b.f - a.f || a.i - b.i; });
    top = R[0];
    first = R.reduce(function (a, b) { return b.f > a.f ? b : a; });
    cash = R.filter(function (r) { return !r.c.u; })[0];
    own = back(by.albertsons.c, m, 1);
    via = back(by.rakuten.c, m, 1);
    function year(r) { return (r.c.u ? 'about ' : '') + usd(r.y); }
    function one(r, bare) { return (r.o && r.o[3] && r.reach ? 'up to ' : r.c.u && !bare ? 'about ' : '') + usd(r.f); }
    /* the first line names the card that pays most, and the plain card where that pays more */
    para('', 'ncsh').appendChild(el('strong', T > top.y ? 'A card with ' + F.flat + '% on everything pays more: ' + usd(flat) + ' a year.' :
      T == top.y ? top.c.n + ' and a card with ' + F.flat + '% on everything pay the same: ' + year(top) + ' a year.' :
      top.c.n + ' pays the most: ' + year(top) + ' a year' + (top.c.u ? ', in ' + top.c.u : '') + '.'));
    if (T > top.y) said.push('Of the six here ' + top.c.n + ' pays the most: ' + year(top) + ' a year' + (top.c.u ? ', in ' + top.c.u : '') + '.');
    if (top.c.u) said.push('In cash it is ' + cash.c.n + ': ' + usd(cash.y) + '.');
    if (first != top && first.f > top.f) said.push('In the first year ' + first.c.n + ' comes out ahead: ' + one(first) + (first.c.u ? ' in ' + first.c.u : '') + ', with its welcome offer.');
    else if (top.reach) said.push('In the first year ' + one(top) + ', with its welcome offer.');
    else if (top.o) said.push('Its welcome offer asks for ' + usd(top.o[1]) + ' in ' + top.o[5] + '; this comes to ' + full(Math.round(total * top.o[2] * 100) / 100) + '.');
    both = Math.max(top.y, T);
    if (round(own) > both) said.push('If all your groceries come from ' + (top.c.k == 'albertsons' ? 'its own stores, it pays ' : 'Safeway, Vons or a sister store, their card, Albertsons forU, pays more: ') + usd(own) + ' a year.');
    if (round(via) > both) said.push("If every online order starts at Rakuten, Rakuten's own card pays more: " + usd(via) + ' a year.');
    para(said.join(' '));
    t = el('table', '', 'ncstab');
    h = el('thead');
    r = el('tr');
    ['Card', 'A year', 'First year'].forEach(function (s) { var e = el('th', s); e.setAttribute('scope', 'col'); r.appendChild(e); });
    h.appendChild(r);
    t.appendChild(h);
    b = el('tbody');
    function plain() { put = 1; row(b, 'A ' + F.flat + '% card', usd(flat), usd(flat), F.flat + '% on everything, to compare with: you may have one already.', !at++); }
    R.forEach(function (r) {
      var c = r.c, k = c.k, late = !r.o ? (c.x ? ' Its welcome offer is not confirmed, so none is counted.' : ' No welcome offer is counted.') : r.reach ? '' : ' Its offer asks for ' + usd(r.o[1]) + ' in ' + r.o[5] + '.';
      if (!put && (r.y < T || T > top.y)) plain();
      row(b, c.n, usd(r.y), one(r, 1), (k == 'bce' ? '.' + (m.some(function (v, i) { return i < 3 && v * 12 > c.l; }) ? ' Past ' + usd(c.l) + ' a year its 3% is 1%.' : '') :
        k == 'schwab' ? 'Only with a Schwab account.' :
        k == 'albertsons' ? 'Also the card of Safeway, Vons, Jewel-Osco, ACME and others.' + (m[1] ? ' ' + usd(own) + ' with all groceries from their stores.' : '') :
        k == 'rakuten' ? (m[0] ? usd(via) + ' if every online order starts at Rakuten.' : 'It is made for orders that start at Rakuten.') :
        num(round(r.n)) + ' ' + c.u + ' a year, counted at ' + c.v + ' cents each.' + (r.reach && r.o[4] ? ' In the first year a free night, too.' : '')) + late, !at++, k == 'bce');
    });
    if (!put) plain();
    t.appendChild(b);
    out.appendChild(t);
  }
  function read() {
    var bad = [], m = f.map(function (e, i) { var v = amount(e.value); if (v < 0) bad.push(e); return Math.max(v, 0); });
    tell(bad.length ? 'Not read as an amount, so counted as 0: \u201c' + bad[0].value.slice(0, 20) + '\u201d.' : '');
    draw(m);
  }

  /* ---- start ---- */
  $('ncs-in').hidden = false;
  f.forEach(function (e) {
    e.addEventListener('focus', function () { e.select(); });
    e.addEventListener('input', function () {
      var again = used;
      used = 1;
      read();
      if (!again) try { W.gtag('event', 'calculator_use', { card: 'no-fee', page_path: location.pathname }); } catch (x) {}
    });
    e.addEventListener('keydown', function (k) { if (k.key == 'Enter') { k.preventDefault(); e.blur(); } });
  });
  /* an address with a month in it: what it does not name counts as 0 */
  var p = {}, other = { groceries: 'supermarkets', dining: 'restaurants' };
  location.search.slice(1).replace(/&amp;/gi, '&').split('&').forEach(function (s) {
    var i = s.indexOf('='), k = s.slice(0, i).toLowerCase(), v = s.slice(i + 1).replace(/\+/g, ' ');
    try { v = decodeURIComponent(v); } catch (e) {}
    k = other[k] || k;
    if (i > 0 && F.k.indexOf(k) >= 0) { p[k] = v; named = 1; }
  });
  if (named) F.k.forEach(function (k, i) { f[i].value = p[k] === undefined ? '0' : p[k].trim().slice(0, 12) || '0'; });
  read();
})();
