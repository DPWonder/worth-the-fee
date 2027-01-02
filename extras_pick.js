/* The look-up on /rakuten-vs-befrugal-rates-today/ and, since 2027-01-01, /which-cash-back-site-pays-most-today/ (extras_tools.py pick_html writes it into that page). The reader types a store; its two rates are read from the
   page's own table; the calculator below is drawn again for that store. The sums and their words come from tools.js, which is run once more on the new box, so there is
   one set of words. Nothing typed is stored; the store's name goes out as store_lookup, as on the two rate pages. */
(function () {
  var D = document, box = D.getElementById('pick'), t = D.querySelector('table.twosites, table.hubrates'), hold = D.getElementById('pk-calc'), js = D.querySelector('script[src*="/tools.js"]');
  if (!box || !t || !hold || !js) return;
  var q = D.getElementById('pk-q'), out = D.getElementById('pk-out'), only = D.getElementById('pk-bf'), list = D.getElementById('pk-names'),
    F = JSON.parse(D.getElementById('pk-f').textContent), DAY = box.getAttribute('data-day'), tpl = hold.innerHTML, by = {}, sent = {}, now = '', x;
  function key(s) { return s.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]/g, ''); }
  function pct(r) { var m = /^(Up to )?([\d.]+)%$/.exec(r); return m && +m[2] > 0 ? [m[2], !!m[1]] : null; }
  function val(c) { var x = c.firstChild.textContent.trim(); return x == 'No cash back' ? 'None' : x; }
  function say(r) { return r == 'None' ? 'no cash back' : r.charAt(0).toLowerCase() + r.slice(1); }
  function usd(r) { var m = /^(?:Up to )?\$([\d.]+)$/.exec(r); return m ? +m[1] : null; }
  /* which join buttons stand in a line, and the sentence beside them: F.j, with Rakuten's button and without */
  function doors(p, r, f) {
    [].forEach.call(p.querySelectorAll('a[data-go]'), function (x) { x.hidden = !(x.getAttribute('data-go') == 'rakuten' ? r : f); });
    var w = p.querySelector('.fine');
    if (w) w.textContent = !r ? F.j[1] : f ? F.j[0] : F.j[0].replace('the site you joined', 'Rakuten');
    p.hidden = !(r || f);
  }
  function money(p) { return '$' + (Math.floor(p * 100 + 0.5 + 1e-9) / 100).toFixed(2); }   /* on every $100 */
  function put(p, x, strong) { var e = strong ? D.createElement('strong') : D.createTextNode(x); if (strong) e.textContent = x; p.appendChild(e); }
  [].forEach.call(t.tBodies[0].rows, function (r) {
    var n = r.cells[0].textContent.trim(), o = D.createElement('option');
    by[key(n)] = r; o.value = n; list.appendChild(o);
  });
  /* the calculator of the store pages, for this store */
  function draw(n, a, b) {
    var old = D.getElementById('oc-amt'), amt = old ? old.value : '100', c, s, x, inp, line, note, over = F.l[n], rep = F.c[n];
    if (rep) b = rep;   /* BeFrugal's rate for every order, and beside it what a first order or that one day earns (extras_tools.py _short) */
    hold.innerHTML = tpl;
    c = hold.querySelector('.ordercalc');
    function set(k, v) { if (v === null) c.removeAttribute(k); else c.setAttribute(k, v); }
    set('data-store', n);
    set('data-rk', a[0]); set('data-rk-upto', a[1] ? '' : null);
    set('data-bf', b ? b[0] : null); set('data-bf-upto', b && b[1] ? '' : null); set('data-bf-say', rep ? F.w[rep[2]] : null);
    ['first', 'cap', 'rest', 'extra'].forEach(function (k, i) { set('data-bf-' + k, rep && rep[3 + i] ? rep[3 + i] : null); });
    set('data-bfno', F.b.indexOf(n) >= 0 ? '' : null); set('data-once', F.o.indexOf(n) >= 0 ? '' : null);
    set('data-limit', over ? over[0] : null); set('data-over', over ? over[1] : null);
    if (!b) {
      set('data-bfplus', null); set('data-bffrom', null);
      x = c.querySelector('.occta .fine');
      if (x) x.textContent = x.textContent.replace('the site you joined', 'Rakuten');
    }
    line = c.querySelector('#oc-new');
    if (F.n.indexOf(n) >= 0) {   /* no new-member sum here, and the note says why */
      set('data-plus', null);
      if (line) line.remove();
      /* until 2027-01-01 no button stood here, though a site pays: 11 of the 100 stores of one page, 24 of the 317 of the other. The site that pays more has one; both when they pay
         the same, when BeFrugal's rate is a top rate only, or when only a new member's first order earns more there */
      [].forEach.call(c.querySelectorAll('.occta'), function (x) {
        doors(x, !b || +a[0] >= +b[0] || (b[1] && !a[1]), b && (+b[0] >= +a[0] || (rep && rep[3] > +a[0])));
      });
    } else if (line) line.textContent = '';
    c.querySelector('.ochead strong').textContent = 'Your order at ' + n;
    c.querySelector('.ocres').textContent = '';
    /* what this store's terms leave out, never the example's (extras_tools.py pick_note writes the words) */
    c.querySelector('.ocnot').textContent = F.t[n] || (F.n.indexOf(n) >= 0 ? F.r : F.u).split('{s}').join(n);
    note = c.lastElementChild;
    note.textContent = (rep ? 'Rates' : 'Headline rate' + (b ? 's' : '')) + ' read ' + DAY + ' from ' + (b ? "each site's" : "Rakuten's") + ' public page for ' + n + '.' +
      (a[1] || (b && b[1]) ? ' "Up to" means the top rate applies to some items only and most earn less.' : '') +
      " A rate can change within a day, so the store's page on " + (b ? 'each site' : 'Rakuten') + ' is the one that counts.';
    inp = c.querySelector('input');
    inp.value = amt;
    s = D.createElement('script');
    s.src = js.src;
    s.onload = function () { s.remove(); if (now == n) inp.dispatchEvent(new Event('input')); };
    D.body.appendChild(s);
  }
  function show() {
    var v = key(q.value), r = by[v], k = [], x;
    if (!r && v.length > 1) {
      k = Object.keys(by).filter(function (x) { return x.indexOf(v) === 0; });
      if (k.length == 1) r = by[k[0]];
      else if (!k.length) k = Object.keys(by).filter(function (x) { return x.indexOf(v) > 0; });
    }
    if (!r) {
      now = ''; only.hidden = true;   /* the last store's calculator stays, under its own name, while another name is typed */
      out.textContent = v.length < 2 ? '' : k.length ? 'Pick a store from the list as you type.' : 'No store by that name among the ' + t.tBodies[0].rows.length + " read at both sites. Rakuten's rate at more stores is on ";
      if (v.length > 1 && !k.length) {
        x = D.createElement('a');
        x.href = F.all;
        x.textContent = 'Rakuten rates today, by store';
        out.appendChild(x);
        put(out, '.');
      }
      return;
    }
    var n = r.cells[0].textContent.trim(), rk = val(r.cells[1]), bf = val(r.cells[2]), small = r.cells[2].querySelector('small'), a = pct(rk), b = pct(bf), link = r.cells[0].querySelector('a');
    if (now == n) return;
    now = n;
    out.textContent = '';
    put(out, n, 1);
    put(out, ', read ' + DAY + ': ' + (rk == 'None' && bf == 'None' ? 'neither site showed cash back, so an order there earns nothing through either.'
      : say(rk) + ' at Rakuten, ' + say(bf) + ' at BeFrugal' + (small ? ' (' + small.textContent + ')' : '') + '.'));
    if (rk == 'None' && bf != 'None') put(out, ' An order there earns nothing through Rakuten and does not count toward its new-member bonus.' +
      (b ? " At BeFrugal's " + (F.c[n] ? F.w[F.c[n][2]] : 'headline rate') + ' every $100 that earns cash back brings ' + (b[1] ? 'up to ' : '') + money(+b[0]) + '.' + (b[1] ? ' "Up to" means the top rate applies to some items only and most earn less.' : '') : ''));
    else if (!a && rk != 'None' || !b && bf != 'None') put(out, ' A dollar amount comes with conditions of its own, so read them on that site\'s store page; it is not in a sum here.');
    if (link) {
      put(out, ' ');
      x = D.createElement('a');
      x.href = link.getAttribute('href');
      x.textContent = 'What earns and what does not at ' + n;
      out.appendChild(x);
      put(out, '.');
    }
    /* no percentage at Rakuten, so no sum: a dollar amount there, or nothing */
    if (a) only.hidden = true;
    else doors(only, rk != 'None' && (bf == 'None' || usd(bf) === null || usd(rk) >= usd(bf)), bf != 'None' && (rk == 'None' || usd(bf) === null || usd(bf) >= usd(rk)));
    hold.hidden = !a;
    if (a) draw(n, a, b);
    if (!sent[n]) {
      sent[n] = 1;
      try { if (window.gtag) gtag('event', 'store_lookup', { store: n, page_path: location.pathname }); } catch (e) {}
    }
  }
  /* the line under the heading leads here: the field is ready to type in */
  x = D.querySelector('a[href="#look-up"]');
  if (x) x.addEventListener('click', function (e) { e.preventDefault(); box.parentNode.scrollIntoView(); q.focus({ preventScroll: true }); });
  box.hidden = false;
  q.addEventListener('input', show);
  q.addEventListener('change', show);
})();
