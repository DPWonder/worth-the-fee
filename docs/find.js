/* Store search and My stores (extras_search.py writes this to /find.js). No library, cookie or outside request.
   The saved list lives in this browser's localStorage and in the page address after "#"; neither is sent to us. */
(function () {
  var D = document, KEY = 'wtf_stores', data, wait, onAdd;
  function get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) {} }
  function set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); return 1; } catch (e) {} }
  function saved() { var a = get(KEY); return Array.isArray(a) ? a.map(String) : []; }
  /* sent the way the site's other events are: nothing goes out for a visitor who turned analytics off */
  function ev(n, s) { try { gtag('event', n, { store: s, page_path: location.pathname, transport_type: 'beacon' }); } catch (e) {} }
  function el(t, c, x) { var e = D.createElement(t); e.className = c || ''; e.textContent = x || ''; return e; }
  function each(q, f) { [].forEach.call(D.querySelectorAll(q), f); }
  function key(s) { return s.toLowerCase().replace(/[^a-z0-9]/g, ''); }
  function and(s) { return key(s.replace(/&/g, 'and')); }
  function say(r) { return r == 'None' ? 'none' : r; }
  function load() {
    return wait = wait || fetch('/data/search.json').then(function (r) { return r.json(); }).then(function (j) { data = j; });
  }
  function find(q) {
    var out = [];
    data.stores.forEach(function (s) {
      var i = key(s[1]).indexOf(key(q));
      if (i < 0) i = and(s[1]).indexOf(and(q));
      if (i >= 0) out.push([i ? 1 : 0, s]);
    });
    return out.sort(function (x, y) { return x[0] - y[0]; }).slice(0, 8).map(function (x) { return x[1]; });
  }
  function badge() {
    var n = saved().length;
    each('.mylink', function (a) { a.hidden = !n; a.title = 'My stores (' + n + ')'; a.setAttribute('aria-label', a.title); });
  }

  /* search boxes */
  each('.find', function (box) {
    var inp = box.querySelector('input'), pan = box.querySelector('.findpanel'), ul = pan.firstChild, msg = pan.children[1],
      btn = box.querySelector('.findopen'), hits = [], cur = -1;
    function mark(i) {
      cur = i;
      [].forEach.call(ul.children, function (li, n) { li.setAttribute('aria-selected', n == i); });
      if (i < 0) inp.removeAttribute('aria-activedescendant'); else inp.setAttribute('aria-activedescendant', ul.children[i].id);
    }
    function open(on) { pan.hidden = !on; inp.setAttribute('aria-expanded', !!on); }
    function fold() { if (btn) { box.classList.remove('open'); btn.setAttribute('aria-expanded', false); } }
    function pick(s) {
      ev('store_search', s[1]);
      if (onAdd && box.hasAttribute('data-add')) { inp.value = ''; show(); onAdd(s); } else location.href = s[2];
    }
    function show() {
      var q = key(inp.value);
      ul.textContent = '';
      hits = q && data ? find(inp.value) : [];
      hits.forEach(function (s, i) {
        var li = el('li');
        li.id = inp.id + '-o' + i;
        li.setAttribute('role', 'option');
        li.appendChild(el('span', 'fn', s[1]));
        li.appendChild(el('span', 'fr', 'Rakuten ' + (say(s[3]) || 'not read today') + (s[4] ? ' · BeFrugal ' + say(s[4]) : '')));
        li.onclick = function () { pick(s); };
        ul.appendChild(li);
      });
      msg.textContent = !data ? 'Could not load the rates. Try again in a moment.'
        : hits[0] ? 'Rates read ' + data.read + '.' : 'No store by that name among the ' + data.stores.length + ' we read.';
      open(q);
      mark(hits[0] ? 0 : -1);
    }
    function ready() { load().then(show, show); }
    inp.onfocus = inp.oninput = ready;
    inp.onkeydown = function (e) {
      var k = e.key, n = hits.length;
      if (k == 'ArrowDown' || k == 'ArrowUp') {
        e.preventDefault();
        if (n) mark((cur + (k == 'ArrowDown' ? 1 : n - 1)) % n);
      } else if (k == 'Enter' && cur >= 0) {
        e.preventDefault();
        pick(hits[cur]);
      } else if (k == 'Escape') {
        if (inp.value) { inp.value = ''; show(); } else if (btn) { fold(); btn.focus(); }
      }
    };
    /* a press inside the list must not take focus from the box, or the list would close before the click lands */
    pan.onmousedown = function (e) { e.preventDefault(); };
    inp.onblur = function () { open(0); mark(-1); if (!inp.value) fold(); };
    if (btn) btn.onclick = function () { box.classList.add('open'); btn.setAttribute('aria-expanded', true); inp.focus(); };
    box.classList.add('on');
  });
  badge();

  /* "Watch this store" on a page about one store */
  var w = D.querySelector('[data-watch]'), meta = D.querySelector('.prose .meta'),
    slot = D.querySelector('span.watch') || (w && meta && meta.appendChild(el('span', 'watch')));
  if (w && slot) {
    var id = w.getAttribute('data-watch'), name = w.getAttribute('data-name'), b = el('button'), go = el('a', '', 'See my stores');
    var paint = function () {
      var on = saved().indexOf(id) >= 0;
      b.textContent = on ? '★ Watching ' + name : '☆ Watch this store';
      b.setAttribute('aria-pressed', on);
      go.hidden = !on;
      badge();
    };
    b.type = 'button';
    go.href = '/my-stores/';
    b.onclick = function () {
      var l = saved(), i = l.indexOf(id);
      if (i < 0) { l.push(id); ev('watch_store', name); } else l.splice(i, 1);
      /* no storage in this browser: the store is carried in the address of the My stores page */
      if (!set(KEY, l) && i < 0) location.href = go.href + '#stores=' + id;
      paint();
    };
    slot.appendChild(b);
    slot.appendChild(go);
    /* Owner 2026-12-08: email rate alerts. The visitor sends one email from their own mailbox (that is the opt-in);
       Worth the Fee writes back only when this store's Rakuten rate changes. No form, no password, no tracking. */
    var m = el('a', 'mailalert', 'Email me when it changes');
    m.href = 'mailto:team@itsworththefee.com?subject=' + encodeURIComponent('Rate alert: ' + name + ' [' + id + ']') +
      '&body=' + encodeURIComponent('Please email me when the Rakuten cash back rate at ' + name +
      ' changes. Reply STOP to any alert to end them.\n');
    m.onclick = function () { ev('email_alert', name); };
    slot.appendChild(m);
    paint();
  }

  /* the My stores page */
  var page = D.getElementById('mylist');
  if (page) {
    /* extras_search.py's script in the head took the list out of the address before the visit was counted */
    var mine = saved(), by = {}, shown = 0;
    if (!mine[0]) mine = (/stores=([^&]*)/.exec(window.wtfHash || location.hash) || ['', ''])[1].split(',');
    var num = function (r) {   /* '4%' -> ['%', 4]; 'Up to $50' -> ['$', 50]; 'None' -> ['%', 0]; anything else -> null */
      var m = /^(?:Up to )?(\$?)([\d.]+)(%?)$/.exec(r == 'None' ? '0%' : r);
      return m && [m[1] + m[3], +m[2]];
    };
    var addr = function () {
      if (shown) try { history.replaceState(null, '', mine[0] ? '#stores=' + mine : location.pathname); } catch (e) {}
    };
    var draw = function () {
      /* seen.r: what each store showed the last time the page was opened; seen.p: the same for the last earlier day */
      var seen = get('wtf_seen') || {}, old = (seen.d == data.day ? seen.p : seen.r) || {}, now = {}, t = el('table'),
        head = t.createTHead().insertRow(), body = t.createTBody();
      mine = mine.filter(function (x, i) { return by[x] && mine.indexOf(x) == i; });
      set(KEY, mine);
      addr();
      ['Store', 'Rakuten', 'BeFrugal', ''].forEach(function (h) { head.appendChild(el('th', '', h)); });
      mine.forEach(function (x) {
        var s = by[x], tr = body.insertRow(), a = el('a', '', s[1]), rm = el('button', 'myrm', 'Remove'), was = num(old[x]), is = num(s[3]);
        now[x] = s[3] || old[x];
        a.href = s[2];
        tr.insertCell().appendChild(a);
        tr.insertCell().textContent = s[3] || 'Not read today';
        if (was && is && was[0] == is[0] && is[1] > was[1]) tr.cells[1].appendChild(el('span', 'myup', 'Up since your last visit (was ' + say(old[x]) + ')'));
        tr.insertCell().textContent = s[4] || 'No reading';
        rm.type = 'button';
        rm.setAttribute('aria-label', 'Remove ' + s[1]);
        rm.onclick = function () { mine.splice(mine.indexOf(x), 1); draw(); };
        tr.insertCell().appendChild(rm);
      });
      page.textContent = '';
      page.appendChild(t);
      page.appendChild(el('p', 'fine', 'Rates read ' + data.read + '. The address of this page holds your list, so you can bookmark it or open it on another device.'));
      page.hidden = !mine[0];
      D.getElementById('myempty').hidden = !!mine[0];
      set('wtf_seen', { d: data.day, r: now, p: old });
      badge();
    };
    onAdd = function (s) { if (mine.indexOf(s[0]) < 0) { mine.push(s[0]); ev('watch_store', s[1]); } draw(); };
    load().then(function () { data.stores.forEach(function (s) { by[s[0]] = s; }); draw(); },
      function () { page.hidden = false; page.textContent = 'Could not load the rates. Try again in a moment.'; });
    /* once the page has loaded, analytics is switched off for the rest of this page view, and only then does the list go
       into the address: the list is never part of anything sent */
    /* owner 2026-12-08: a returning watcher is counted once per visit (a yes, with no store names and no list) before
       analytics is switched off, so return visits to My stores can be read */
    var back = !!get('wtf_seen');
    var late = function () {
      if (back) ev('mystores_return', 'returning');
      setTimeout(function () {
        each('script[src*="gtag/js?id="]', function (s) { window['ga-disable-' + s.src.split('id=')[1]] = true; });
        shown = 1;
        if (data) addr();
      }, 1500);
    };
    if (D.readyState == 'complete') late(); else addEventListener('load', late);
  }
})();
