/* The look-up of /browser-extensions-that-pay-new-users/ (extras_ext.py writes this behind the box). Device and browser come from the page's own address,
   ?device=iphone&browser=safari, or are what the reader's browser says of itself, and both can be changed. Every word stands in the data that extras_ext.py wrote.
   Counted: a choice somebody makes and one that came with the address, as store_lookup with the pair as its name. What the page guesses by itself is not counted. */
(function () {
  var D = document, W = window, N = navigator, $ = function (i) { return D.getElementById(i); }, F = JSON.parse($('bex-f').textContent), dev = $('bex-d'), bro = $('bex-b'), all = $('bex-all'), sent = {}, now, open;
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }

  /* An iPad says that it is a Mac and an Android tablet that it is a Linux computer, but these have no touch screen, or hardly ever. An app's own window on an iPhone,
     which has no "Version/", is taken for another browser. */
  function guess() {
    var u = N.userAgent, d = /iPhone|iPod/.test(u) ? 'iphone' : /iPad/.test(u) || /Macintosh/.test(u) && N.maxTouchPoints > 1 ? 'ipad' : /Android/.test(u) || /X11; Linux/.test(u) && N.maxTouchPoints > 1 ? 'android' : 'computer';
    return [d, d == 'android' ? 'any' : d != 'computer' ? (/Version\/.*Safari/.test(u) && !N.brave && !/CriOS|FxiOS|EdgiOS|OPT\/|OPiOS|DuckDuckGo|Ddg\/|GSA\/|YaBrowser/.test(u) ? 'safari' : 'other') :
      /Edg\//.test(u) ? 'edge' : /OPR\//.test(u) ? 'opera' : /SamsungBrowser/.test(u) ? 'samsung' : /Firefox\//.test(u) ? 'firefox' :
      N.brave || /Vivaldi|YaBrowser|DuckDuckGo|Ddg\//.test(u) ? 'other' : /Chrome\//.test(u) ? 'chrome' : /Safari\//.test(u) ? 'safari' : 'other'];
  }
  function show(d, b) {
    var v;
    if (!has(F.v, d)) d = F.first[0];
    if (!has(F.v[d], b)) b = F.b[d][0][0];
    v = F.v[d][b];
    if (now != d) {
      now = d;
      bro.textContent = '';
      F.b[d].forEach(function (p) { var o = D.createElement('option'); o.value = p[0]; o.textContent = p[1]; bro.appendChild(o); });
    }
    dev.value = d;
    bro.value = b;
    $('bex-h').textContent = v.h;
    $('bex-s').textContent = v.s;
    D.querySelector('#bex-rk .bext b').textContent = v.a;
    v.o.forEach(function (k, i) {
      var c = $('bex-' + k);
      c.className = 'bexc ' + v.c[k][0];
      c.querySelector('.bexs').textContent = v.c[k][1];
      if (all.children[i] != c) all.insertBefore(c, all.children[i]);
    });
  }
  function count(how) {
    var n = dev.value + ' ' + bro.value;
    if (W.gtag && !sent[n]) { sent[n] = 1; try { W.gtag('event', 'store_lookup', { store: n, position: how, page_path: location.pathname }); } catch (e) {} }
  }

  /* The last day to join goes once it has passed, by the reader's own calendar or by Rakuten's, which is Pacific, until the page is built again. */
  function today(z) {
    var d = new Date(), m = z && /(\d+)\/(\d+)\/(\d+)/.exec(d.toLocaleDateString('en-US', { timeZone: z, year: 'numeric', month: 'numeric', day: 'numeric' }));
    return m ? m[3] * 1e4 + m[1] * 100 + +m[2] : d.getFullYear() * 1e4 + (d.getMonth() + 1) * 100 + d.getDate();
  }
  function check() {
    var is = Math.max(today(), today('America/Los_Angeles')) <= F.end;
    if (is === open) return;
    open = is;
    $('bex-last').hidden = !is;
    $('bex-over').textContent = is ? '' : $('bex-over').getAttribute('data-over');   /* not in the page's text before its day: a program that reads the text took it as said */
    $('bex-over').hidden = is;
  }

  var p = {}, g = guess();
  location.search.slice(1).replace(/&amp;/gi, '&').split('&').forEach(function (s) { var i = s.indexOf('='); if (i > 0) p[s.slice(0, i).toLowerCase()] = s.slice(i + 1).toLowerCase().replace(/[^a-z]/g, ''); });
  if (has(F.v, p.device)) { show(p.device, has(F.v[p.device], p.browser) ? p.browser : p.device == g[0] ? g[1] : ''); setTimeout(function () { count('address'); }, 1500); } else show(g[0], g[1]);
  $('bex-in').hidden = false;
  dev.addEventListener('change', function () { show(dev.value, dev.value == g[0] ? g[1] : ''); count('choice'); });
  bro.addEventListener('change', function () { show(dev.value, bro.value); count('choice'); });
  check();
  D.addEventListener('visibilitychange', check);
  W.addEventListener('pageshow', function () { show(dev.value, bro.value); check(); });   /* a browser that puts an earlier choice back into the fields */
  setInterval(check, 60000);
})();
