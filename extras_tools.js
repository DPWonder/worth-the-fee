/* The order calculator on store pages (extras_tools.py writes this to /tools.js). No library, cookie or outside request.
   The rates are the ones written into the page when it was built; nothing typed here is stored or sent. */
(function () {
  var D = document, used;
  function money(c) { return '$' + (c / 100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function num(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function cents(a, p) { return Math.floor(a * p + 0.5 + 1e-9); }
  function add(p, t, strong) {
    if (strong) { var s = D.createElement('strong'); s.textContent = t; p.appendChild(s); } else p.appendChild(D.createTextNode(t));
  }
  [].forEach.call(D.querySelectorAll('.ordercalc'), function (box) {
    var inp = box.querySelector('input'), res = box.querySelector('.ocres'), row = box.querySelector('.ocrow'),
      btns = box.querySelectorAll('.ocquick button'), store = box.getAttribute('data-store'),
      rk = parseFloat(box.getAttribute('data-rk')), bf = parseFloat(box.getAttribute('data-bf')),
      up = box.hasAttribute('data-rk-upto') ? 'up to ' : '', bup = box.hasAttribute('data-bf-upto') ? 'up to ' : '';
    if (!inp || !res || !(rk > 0)) return;
    function show() {
      var a = parseFloat(inp.value.replace(/[$,\s]/g, '')), c;
      [].forEach.call(btns, function (b) { b.setAttribute('aria-pressed', parseFloat(b.getAttribute('data-v')) === a); });
      res.textContent = '';
      if (!(a > 0) || a > 1e7) { add(res, 'Type an order amount, such as 100.'); return; }
      a = Math.round(a * 100) / 100;
      c = cents(a, rk);
      add(res, 'A ' + money(a * 100).replace(/\.00$/, '') + ' order at ' + store + ': ');
      add(res, up + money(c), 1);
      add(res, " cash back at Rakuten's headline rate of " + up + rk + '%');
      if (box.hasAttribute('data-amex')) {
        add(res, ', or ');
        add(res, up + num(c), 1);
        add(res, ' Membership Rewards point' + (c == 1 ? '' : 's') + ' if your Rakuten account is set to Amex points');
      }
      add(res, '.');
      if (bf > 0) {
        add(res, " At BeFrugal's headline rate of " + bup + bf + '%: ');
        add(res, bup + money(cents(a, bf)), 1);
        add(res, '.');
      }
    }
    /* sent the way the site's other events are: nothing goes out for a visitor who turned analytics off */
    function first() {
      if (used) return;
      used = 1;
      try { gtag('event', 'store_calc_use', { store: store, page_path: location.pathname, transport_type: 'beacon' }); } catch (e) {}
    }
    inp.addEventListener('input', function () { first(); show(); });
    [].forEach.call(btns, function (b) {
      b.addEventListener('click', function () { inp.value = b.getAttribute('data-v'); first(); show(); });
    });
    row.hidden = false;
    res.setAttribute('aria-live', 'polite');
  });
})();
