/* The look-up on /rakuten-missing-cash-back-what-to-do/ (extras_claims.py box() writes it into that page). The reader types a store and picks the day of the order; the
   store's time to report it, the rate of that morning and what earns nothing there come from data/rakuten-claims.json, loaded when a field is first touched.
   extras_claims.py lines() writes the same words; research/private/claim_same.py compares the two. Nothing typed is stored; the store's name goes out as store_lookup. */
(function () {
  var D = document, box = D.getElementById('cl');
  if (!box || !window.fetch) return;
  var s = D.getElementById('cl-s'), d = D.getElementById('cl-d'), out = D.getElementById('cl-out'), more = D.getElementById('cl-more'), next = D.getElementById('cl-nextbox'), bf = D.getElementById('cl-bf'), FORM = 'rakuten.com/help/missing-cash-back', shown = '', J = null, asked = 0, by = {}, sent = {},
    M = 'January February March April May June July August September October November December'.split(' '), n0 = new Date(), DAY = 864e5, now = Date.UTC(n0.getFullYear(), n0.getMonth(), n0.getDate()) / DAY;
  function key(x) { return x.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]/g, ''); }
  function num(iso) { return Date.parse(iso + 'T00:00:00Z') / DAY; }
  function iso(n) { return new Date(n * DAY).toISOString().slice(0, 10); }
  function long(n) { var x = new Date(n * DAY); return M[x.getUTCMonth()] + ' ' + x.getUTCDate() + ', ' + x.getUTCFullYear(); }
  function low(r) { return r.charAt(0).toLowerCase() + r.slice(1); }
  function last(o, days, from) {
    if (from == 'month') { var x = new Date(o * DAY); o = Date.UTC(x.getUTCFullYear(), x.getUTCMonth() + 1, 0) / DAY; }
    return o + days;
  }
  function days(k) { return ' day' + (k == 1 ? '' : 's'); }
  function lines(n, x, o) {
    var g = J.general_days, own = x.days, sure = typeof own == 'number', known = sure || (!!x.terms_read && own != '?'), trip = x.travel, L = [],
      at = x.terms_read ? 'the terms for ' + n + ' on Rakuten, read ' + long(num(x.terms_read)) : '', At = at.charAt(0).toUpperCase() + at.slice(1), general, end, to, left, early, over = false, i, r, k;
    if (o !== null) {
      if (o > now) return ['That day is still to come.'];
      general = o + g;
      to = sure ? last(o, own, x.from) : general;
      end = Math.min(general, to);   /* never later than Rakuten's general terms allow */
      left = end - now;
      early = trip == 'after the trip' || now - o < (trip ? 5 : 2);   /* too soon to call it missing */
      over = left < 0;
      if (left >= 0 && known) L.push(left === 0 ? 'Report it today, ' + long(end) + ': it is the last day.' : 'Report it by ' + long(end) + ': ' + left + days(left) + ' left.');
      else if (left >= 0) L.push((trip == 'after the trip' ? 'If the trip is over, report it now. ' : early ? '' : 'Report it now. ') + "Rakuten's general limit is " + long(general) + '; ' + n + (own == '?' ? ' sets a time of its own.' : ' may set an earlier one.'));
      else if (sure && to >= now) L.push("Report it today. Rakuten's general limit was " + long(general) + ', but the terms for ' + n + ' run until ' + long(to) + '.');
      else if (trip == 'after the trip' && general >= now) L.push('Ask Rakuten today. The terms for ' + n + ' gave until ' + long(end) + ", but Rakuten's general limit is " + long(general) + ', and a booking may not show until the trip is over.');
      else if (trip == 'after the trip') L.push('Ask Rakuten today. Its general limit, ' + g + ' days from the booking, was ' + long(general) + ', but a booking may not show until the trip is over.');
      else if (!known) L.push("Report it today. Rakuten's general limit was " + long(general) + ', but this order may have longer.');
      else L.push('The last day was ' + long(end) + '. A late report may be refused, but asking costs nothing.');
      L.push('Where: the Missing Cash Back form, ' + FORM + ', signed in.');
      if (!over && early && !trip) L.push('Wait until ' + long(o + 2) + ' first: Rakuten says a new order shows as processing for 24 to 48 hours.');
    }
    k = x.from == 'month' ? "after the end of the order's month" : 'from the order date';
    if (sure) L.push(At + (x.kind == 'research' ? ', say an order can be looked into only for ' + own + ' days ' + k + (over ? '' : ', so report it well before the last day') : ', give ' + own + ' days ' + k) +
      (own != g ? "; Rakuten's general terms give " + g + ' from the purchase.' : '.'));
    else if (own == '?') L.push("Rakuten's general terms give " + g + ' days from the purchase. ' + At + ', set a time of their own: look there first.');
    else if (known) L.push("Rakuten's general terms give " + g + ' days from the purchase; no other time was found in ' + at + '.');
    else L.push("Rakuten's general terms give " + g + ' days from the purchase. Whether ' + n + ' sets a shorter time is not on this list yet: look under Terms & Exclusions on its Rakuten page.');
    if (trip == 'after the trip' && !over) L.push('Rakuten says a booking may not show as pending until the trip is over. If your trip ends after the last day, contact Rakuten before that day.');
    else if (trip && trip != 'after the trip') L.push('Rakuten says a booking at ' + n + ' shows as pending ' + trip + '.');
    if (o !== null) {
      k = J.days.indexOf(iso(o));
      for (i = 0, r = ''; k >= 0 && i < x.rates.length && x.rates[i][0] <= k; i++) r = x.rates[i][1];
      if (r) L.push('On the morning of ' + long(o) + ", Rakuten's page for " + n + ' showed ' + (r == 'None' ? 'no cash back. If it showed a rate when you ordered, still report it.' : low(r) + ' cash back.'));
    }
    if (x.not_earning) L.push('Through Rakuten, ' + x.not_earning + ' (terms for ' + n + (x.not_earning_read ? ', read ' + long(num(x.not_earning_read)) : '') + '). If your order is one that earns nothing, there may be nothing to claim.');
    return L;
  }
  /* the next order: the higher of the two sites first, whichever it is; BeFrugal's button only where BeFrugal's rate is the higher one */
  function nextOrder(n, m) {
    var say = function (r) { return r == 'None' ? 'no cash back' : low(r); }, A = m.higher == 'befrugal' ? ['BeFrugal', 'Rakuten'] : ['Rakuten', 'BeFrugal'];
    return 'Next order at ' + n + ': on ' + long(num(J.befrugal_read)) + ' the rate was ' + say(m[A[0].toLowerCase()]) + ' at ' + A[0] + ' and ' + say(m[A[1].toLowerCase()]) + ' at ' + A[1] + '.';
  }
  function para(x) {   /* the form's address becomes a link, the words stay the same */
    var p = D.createElement('p'), i = x.indexOf(FORM), a;
    if (i < 0) p.textContent = x;
    else {
      a = D.createElement('a');
      a.href = 'https://www.' + FORM;
      a.rel = 'noopener';
      a.textContent = FORM;
      p.append(x.slice(0, i), a, x.slice(i + FORM.length));
    }
    out.appendChild(p);
    return p;
  }
  function show() {
    if (!J) return;
    var v = key(s.value), n = by[v], o = d.value && d.value > '2000' ? num(d.value) : null, still = o !== null && o > now, k, x, L, p, a, m;
    if (!n && v.length > 1) {
      k = Object.keys(by).filter(function (y) { return y.indexOf(v) === 0; });
      if (k.length == 1) n = by[k[0]];
    }
    shown = n || '';
    out.textContent = '';
    next.hidden = true;
    more.hidden = !(n && o !== null && !still);
    if (!n) {
      if (v.length > 1) para(k && k.length ? 'Pick the store from the list as you type.' : 'Not among the ' + Object.keys(by).length + " stores we read. Rakuten's general terms give " + J.general_days + ' days from the purchase' +
        (o !== null && !still ? ', so until ' + long(o + J.general_days) : '') + '; a store can set less under Terms & Exclusions on its Rakuten page.');
      return;
    }
    x = J.stores[n];
    L = lines(n, x, o);
    if (o === null) L.unshift('Now pick the day you ordered.');
    L.forEach(para);
    if (x.page) {
      p = para('');
      a = D.createElement('a');
      a.href = box.getAttribute('data-base') + x.page + '/';
      a.textContent = 'What earns and what does not at ' + n;
      p.appendChild(a);
    }
    m = still ? null : x.same_morning;
    if (m) {
      D.getElementById('cl-next').textContent = nextOrder(n, m);
      if (bf) bf.hidden = m.higher != 'befrugal';
      next.hidden = false;
    }
    if (!sent[n] && window.gtag) { sent[n] = 1; gtag('event', 'store_lookup', { store: n, page_path: location.pathname }); }
  }
  function load() {
    if (asked) return;
    asked = 1;
    fetch(box.getAttribute('data-src')).then(function (r) { return r.json(); }).then(function (j) {
      var l = D.getElementById('cl-names');
      J = j;
      Object.keys(J.stores).forEach(function (n) { var o = D.createElement('option'); by[key(n)] = n; o.value = n; l.appendChild(o); });
      show();
    }).catch(function () { asked = 0; out.textContent = 'The list did not load. The times stand further down this page.'; });
  }
  [s, d].forEach(function (f) { f.addEventListener('focus', load); f.addEventListener('input', function () { load(); show(); }); });
  /* the sheet: what stands in the box now, with lines to fill in, as the only thing on the paper */
  D.getElementById('cl-print').addEventListener('click', function () {
    var w = D.createElement('div'), n = shown, L = ['Missing Rakuten cash back: ' + n + ', ordered ' + long(num(d.value))], p;
    [].forEach.call(out.children, function (e) { if (!/^(What earns|Where:)/.test(e.textContent)) L.push(e.textContent.replace(/: \d+ days? left\.$/, '.')); });
    w.className = 'clpaper';
    L.concat(['', 'Order number: ______________________________', 'Total: ______________________________', 'Items: ____________________________________________________________', 'Shopping trip on that day in the account: yes / no', 'Reported on: ______________________________',
      'Where: the Missing Cash Back form, ' + FORM + ', signed in. Keep the confirmation email. ' + location.hostname.replace('www.', '') + location.pathname]).forEach(function (y, i) {
      p = D.createElement(i ? 'p' : 'h1');
      if (/__|yes \/ no/.test(y)) p.className = 'clwrite';
      p.textContent = y;
      w.appendChild(p);
    });
    D.body.appendChild(w);
    D.body.classList.add('clsheet');
    if (window.gtag) gtag('event', 'claim_print', { page_path: location.pathname });
    window.print();
    setTimeout(function () { D.body.classList.remove('clsheet'); w.remove(); }, 800);
  });
  d.max = iso(now);
  box.hidden = false;
})();
