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
    /* Owner 2026-12-30: the link "Email me when it changes" (12-08) is gone: it opened an email that somebody had to answer by hand, and nobody ever
       used it. The form further down the page does the same by itself, without anybody here. */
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

/* JOINBAR 2026-12-15 (owner): on a phone the first join button sits below the first screen (y 850 to 1410 of an 812 px
   screen on every page measured). This shows that same button, with the page's own dated amount, in a slim bar until the
   real one scrolls into view. It adds no text to any page's HTML. It shows on the pages in ONLY. Presses arrive in GA as referral_click with position "bar". Undo: delete this block. */
(function () {
  try {
    if (!window.matchMedia || !matchMedia('(max-width:768px)').matches) return;
    /* Owner 2026-12-23 (E097, dropped): on the pages that answer a question the bar brought nothing, every press came from a button in the page. So it shows only on
       the five pages people open to join (E110, read December 29; nothing there either: this block goes). Undo: git revert. */
    var ONLY = ['rakuten-referral-link-december-2026', 'rakuten-sign-up-bonus-december-2026', 'capital-one-shopping-referral-link-december-2026',
      'capital-one-shopping-sign-up-bonus', 'cash-back-sign-up-bonuses-compared'];
    if (ONLY.indexOf(location.pathname.replace(/^\/|\/$/g, '')) < 0) return;
    try { if (sessionStorage.getItem('wtf_bar_x')) return; } catch (e) {}
    var run = function () {
      try {
        var a = document.querySelector(document.querySelector('.offnow') ? 'main a.btn[data-go]:not([data-go="capitaloneshopping"])' : 'main a.btn[data-go]');   /* .offnow: that link is paused (extras_paused.py) */   /* a join button only, never a rate link */
        /* Owner 2027-01-01: until now the bar gave up for the whole visit when this button stood on the first screen. Since December 29, 7:41 AM it does, on four of the
           five pages, so the bar was gone there by accident. Now it starts hidden and comes when none of the page's own buttons is in sight. */
        if (!a) return;
        var above = a.getBoundingClientRect().top < window.innerHeight;
        if (above && !('IntersectionObserver' in window)) return;
        var st = document.createElement('style');
        st.textContent = '.joinbar{position:fixed;left:0;right:0;bottom:0;z-index:49;background:#fff;border-top:1px solid #cfcfcf;box-shadow:0 -2px 12px rgba(0,0,0,.1);padding:8px 10px;display:flex;align-items:center;gap:8px;font-size:12px;line-height:1.3;color:#444}.joinbar .btn{flex:0 1 auto;min-width:0;margin:0;white-space:normal;text-align:center}.joinbar span{flex:1 1 84px;min-width:0}.joinbar button{flex:0 0 32px;padding:0;font:inherit;font-size:20px;line-height:1;width:32px;height:32px;border:0;background:none;color:#444;cursor:pointer}@media(max-width:480px){.joinbar{flex-wrap:wrap;gap:6px 8px}.joinbar span{order:-2;flex:1 1 200px}.joinbar button{order:-1}.joinbar .btn{flex:1 1 100%}}';
        document.head.appendChild(st);
        var b = document.createElement('div'); b.className = 'joinbar'; b.setAttribute('role', 'region'); b.setAttribute('aria-label', 'Join link');
        var l = document.createElement('a'); l.className = 'btn small'; l.rel = 'sponsored nofollow'; l.href = a.getAttribute('href');
        l.textContent = a.textContent; l.setAttribute('data-go', a.getAttribute('data-go')); l.setAttribute('data-pos', 'bar');
        var s = document.createElement('span'), q = a.closest && a.closest('.quickjoin') || document.querySelector('main .quickjoin');
        /* only the part of the short line that belongs to this button's own program (a helper, 2026-12-22: another wording of the line
           would have put Rakuten's $50 beside the Capital One Shopping button) */
        var own = {rakuten: 'Rakuten: ', capitaloneshopping: 'Capital One Shopping: '}[a.getAttribute('data-go')], qt = q && own ? q.textContent : '', at = qt.indexOf(own);
        var m = at >= 0 && qt.slice(at + own.length).match(/^(\$\d+[^;,(]{0,45}?)\s+for a new/), say = m ? m[1] : '';
        /* since January the line says "$50 for a new member who joins ... and makes $50 of qualifying purchases": never the amount without what it asks for (2027-01-01) */
        m = say && !/ after /.test(say) && qt.slice(at).match(/ and makes (\$\d+ of qualifying purchases)/);
        if (m) say += ' after ' + m[1];
        if (!say) {   /* no quick line above this button: the amount and what it asks for, from the dated terms beside the button itself */
          var k = a.getAttribute('data-go'), w = ((a.closest && a.closest('.minicta')) || a.parentElement).textContent;
          m = k == 'rakuten' ? w.match(/offered (\$\d+) to a new member [^;]*?spends (\$\d+) on qualifying/)
            : k == 'capitaloneshopping' ? w.match(/gave (\$\d+ in rewards) to a new user [^;]*?spends at least (\$\d+) /) : null;
          if (!m && k == 'rakuten') m = w.match(/pays a (\$\d+) bonus .*?you need (\$\d+) of qualifying/);   /* the box with two ways (extras_twoways.py) */
          if (m) say = m[1] + ' after ' + m[2] + (k == 'rakuten' ? ' of qualifying purchases' : ' of purchases');
        }
        /* Capital One Shopping pays nothing without its browser extension (owner 2026-12-22): the bar names that step too, and that no Android phone can add it */
        if (a.getAttribute('data-go') == 'capitaloneshopping') say = say.replace(/^(\$\d+ in rewards) after (\$\d+) of purchases$/, '$1: add its extension (computer or iPhone), spend $2');
        /* a page about a program whose link is paused: say why another program's button stands here (owner 2026-12-28, extras_paused.py) */
        s.textContent = (/^(paused|two)$/.test(a.getAttribute('data-pos')) && say ? 'Our Capital One Shopping link is paused. Rakuten is open: ' : '') + (say ? say + '. ' : '') + 'Referral link: we earn.';
        var x = document.createElement('button'); x.type = 'button'; x.setAttribute('aria-label', 'Close'); x.textContent = '×';
        x.onclick = function () { b.remove(); fit(); try { sessionStorage.setItem('wtf_bar_x', '1'); } catch (e) {} };
        b.appendChild(l); b.appendChild(s); b.appendChild(x); document.body.appendChild(b);
        /* Owner 2026-12-22 (a helper pressed everything on a small phone): at 320 px half the cross was off the screen; the last lines of a page could not be
           scrolled out from under the bars; a phone turned on its side, or back, left the bar over the headline or under the cookie notice; and it covered
           the store list while somebody typed. fit() now runs at every such moment: where the bar sits, whether it shows, and the room below the page. */
        var seen = above, typing = false, told = false;
        var fit = function () {
          var c = document.querySelector('.cookiebar:not(.intop)'), h = c ? Math.ceil(c.getBoundingClientRect().height) : 0, on = document.body.contains(b);
          b.style.bottom = h + 'px';
          b.style.display = seen || typing || innerHeight < 420 ? 'none' : '';
          tall = Math.max(tall, b.offsetHeight);
          if (on && b.offsetHeight && !told) { told = true; if (window.gtag) gtag('event', 'joinbar_shown', { link: l.getAttribute('data-go'), page_path: location.pathname }); }   /* counted when it is really seen */
          document.body.style.paddingBottom = h + (on ? tall : 0) ? h + (on ? tall : 0) + 'px' : '';
        }, tall = 0;
        fit(); document.addEventListener('click', function () { setTimeout(fit, 60); }); addEventListener('load', fit); addEventListener('resize', fit);
        var field = function (e) { return /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName); };
        document.addEventListener('focusin', function (e) { if (field(e)) { typing = true; fit(); } });
        document.addEventListener('focusout', function (e) { if (field(e)) setTimeout(function () { typing = false; fit(); }, 250); });
        /* away while one of the page's own buttons to the same place is on the screen (until 2026-12-22 only the first one counted) */
        var same = [].slice.call(document.querySelectorAll('main a.btn[data-go="' + a.getAttribute('data-go') + '"]'));
        if ('IntersectionObserver' in window) {
          var io = new IntersectionObserver(function (es) {
            es.forEach(function (e) { e.target.wtfSeen = e.isIntersecting; });
            seen = same.some(function (e) { return e.wtfSeen; }); fit();
          });
          same.forEach(function (e) { io.observe(e); });
        }
      } catch (e) {}
    };
    if (document.readyState == 'loading') document.addEventListener('DOMContentLoaded', run); else run();
  } catch (e) {}
})();
