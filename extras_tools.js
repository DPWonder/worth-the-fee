/* The order calculator on store pages (extras_tools.py writes this to /tools.js). No library, cookie or outside request.
   The rates are the ones written into the page when it was built; nothing typed here is stored or sent. */
(function () {
  var D = document, used;
  function money(c) { return '$' + (c / 100).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function num(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function round(x) { return Math.floor(x + 0.5 + 1e-9); }
  function cents(a, p) { return round(a * p); }
  function add(p, t, strong) {
    if (strong) { var s = D.createElement('strong'); s.textContent = t; p.appendChild(s); } else p.appendChild(D.createTextNode(t));
  }
  [].forEach.call(D.querySelectorAll('.ordercalc'), function (box) {
    var inp = box.querySelector('input'), res = box.querySelector('.ocres'), row = box.querySelector('.ocrow'),
      btns = box.querySelectorAll('.ocquick button'), store = box.getAttribute('data-store'),
      rk = parseFloat(box.getAttribute('data-rk')), bf = parseFloat(box.getAttribute('data-bf')),
      say = box.getAttribute('data-bf-say') || '', bnew = +box.getAttribute('data-bf-first'), bcap = +box.getAttribute('data-bf-cap'), brest = box.hasAttribute('data-bf-rest') ? +box.getAttribute('data-bf-rest') : null, bextra = +box.getAttribute('data-bf-extra'), up = box.hasAttribute('data-rk-upto') ? 'up to ' : '', bup = box.hasAttribute('data-bf-upto') ? 'up to ' : '';
    if (!inp || !res || !(rk > 0)) return;
    /* what an order brings at BeFrugal; first: a new member's first one, which earns more there: at most stores on up to $120 of it, at the others at most $6 extra (bextra) */
    function bcents(a, first) {
      var on = bcap ? Math.min(a, bcap) : a, hi = first && bnew ? bnew : bf, lo = first && bnew ? bf : brest;
      return lo === null ? round(a * bf) : bextra ? round(a * lo + Math.min(a * (hi - lo), bextra * 100)) : round(on * hi + (a - on) * lo);
    }
    function show() {
      var a = parseFloat(inp.value.replace(/[$,\s]/g, '')), c;
      [].forEach.call(btns, function (b) { b.setAttribute('aria-pressed', parseFloat(b.getAttribute('data-v')) === a); });
      res.textContent = '';
      if (!(a > 0) || a > 1e7) { add(res, 'Type an amount, such as 100.'); if (out) { out.hidden = true; [].forEach.call(sides, function (x) { x.hidden = x.getAttribute('data-side') === 'bf'; }); } return; }
      a = Math.round(a * 100) / 100;
      c = cents(a, rk);
      var over = limit && a > limit;   /* above this amount the store's terms name no cash back */
      if (over) add(res, box.getAttribute('data-over'), 1);
      else {
        add(res, 'A ' + money(a * 100).replace(/\.00$/, '') + ' order at ' + store + ': ');
        add(res, up + money(c), 1);
        add(res, " cash back at Rakuten's headline rate of " + up + rk + '%');
      }
      if (box.hasAttribute('data-amex') && !over) {
        add(res, ', or ');
        add(res, up + num(c), 1);
        add(res, ' Membership Rewards point' + (c == 1 ? '' : 's') + ' if your Rakuten account is set to Amex points');
      }
      if (!over) add(res, '.');
      if (bf > 0) {
        add(res, " At BeFrugal's " + (say || 'headline rate') + ' of ' + bup + bf + '%' + (brest !== null && bcap && a > bcap ? ' (' + brest + '% above $' + num(bcap) + ')' : brest !== null && bextra && a * (bf - brest) > bextra * 100 ? ' (at most $' + bextra + ' more than at ' + brest + '%)' : '') + ': ');
        add(res, bup + money(bcents(a)), 1);
        add(res, '.');
      }
      fresh(a, c, over);
    }
    /* what the same order brings a new member, what to do with it, and the button of the site that brings more (extras_tools.py new_html writes the same for $100;
       research/private/calc_same.py compares the two) */
    var out = box.querySelector('#oc-new'), has = function (k) { return box.hasAttribute(k); }, plus = +box.getAttribute('data-plus'), asks = +box.getAttribute('data-asks'),
      bplus = +box.getAttribute('data-bfplus'), bfrom = +box.getAttribute('data-bffrom'), no = has('data-bfno'), once = has('data-once'), limit = +box.getAttribute('data-limit'), sides = box.querySelectorAll('.occta a[data-side]');
    function fresh(a, c, over) {
      if (!out || !plus) return;
      var ok = c > 0 && a >= asks, r = c + (ok ? plus * 100 : 0), e = bplus ? bcents(a, 1) : 0, eok = bplus && !no && e >= bfrom * 100, s = e + (eok ? bplus * 100 : 0),
        win = bplus && ok && s > r,   /* under the amount the bonus asks for, the bonus is still ahead */
        open = bplus && ok && (win ? !!bup : s > (up ? plus * 100 : r)),   /* an "up to" rate holds for some items only: which site brings more, nobody knows here (2027-01-01, a dishwasher) */
        later = brest !== null ? brest : bf, more = bnew > rk ? 'order' : bf > rk ? 'day' : '',   /* the orders after the first one, on another day */
        words = bnew ? bup + bnew + '% on ' + (bcap ? 'up to $' + num(bcap) + ' of ' : '') + 'a first order' + (bextra ? ', at most $' + bextra + ' extra' : '') : '';
      out.textContent = '';
      out.hidden = !!over;
      if (over) { [].forEach.call(sides, function (x) { x.hidden = x.getAttribute('data-side') !== 'bf'; }); return; }   /* the result line has said it */
      add(out, 'New to ' + (bplus ? 'both sites' : 'Rakuten') + '?' + (!bplus ? '' : open ? ' Which one brings more depends on the item.' : win ? ' At this size BeFrugal can bring more.'
        : once ? (ok ? ' Rakuten can bring more on this order.' : '')
        : later <= rk ? (more ? " Rakuten first: its bonus is bigger, and BeFrugal's higher rate holds for one " + more + ' only.'
          : ' Rakuten first: its ' + (up ? 'top ' : say ? '' : 'headline ') + 'rate here is at least as high' + (say === 'repeat-customer rate' ? ' as BeFrugal\'s for repeat customers' : '') + ', and its bonus is bigger.')
        : bup ? (ok ? ' First order at Rakuten.' : ' The first $' + asks + ' at Rakuten.') + " BeFrugal's top rate here is higher, so compare before the next one."
        : (ok ? ' First order at Rakuten, the next ones' : ' The first $' + asks + ' at Rakuten, the orders after that') + ' at BeFrugal while its rate is higher.'), 1);
      add(out, ' If every item earns cash back, this ' + money(a * 100).replace(/\.00$/, '') + ' order brings ');
      add(out, up + money(r), 1);
      add(out, (bplus ? ' at Rakuten' : ' there') + (ok ? ' (' + up + money(c) + ' and its $' + plus + ' new-member bonus)'
        : ', and its $' + plus + ' new-member bonus once your orders through Rakuten reach $' + asks + ' within ' + box.getAttribute('data-days')));
      if (bplus) {
        add(out, ok ? ' or ' : '; or ');
        add(out, bup + money(s), 1);
        add(out, ' at BeFrugal' + (eok ? ' (' + bup + money(e) + (words ? ', ' + words + ',' : '') + ' and its $' + bplus + ' bonus)' : (words ? ' (' + words + ')' : '')
          + (no ? ', whose $' + bplus + ' bonus does not count orders at ' + store : ', which adds $' + bplus + ' once you have earned $' + bfrom + ' there')));
      }
      add(out, '.' + (open ? ' An item with a low rate at both sites usually brings more at Rakuten, because of its $' + plus + '.' : ''));
      /* both buttons where it depends on the item */
      [].forEach.call(sides, function (x) { x.hidden = x.getAttribute('data-side') === 'bf' ? !(win || open) : !!(win && !open); });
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
    /* once a page view, when the button under the sums comes into view: which site they recommend at that moment. The presses on it carry the
       position "calc" (Rakuten) or "calc-bf" (BeFrugal), so the two can be read side by side (research/private/RUNBOOK.md) */
    var line = box.querySelector('.occta');
    if (line && 'IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (es) {
        if (!es.some(function (e) { return e.isIntersecting; })) return;
        io.disconnect();
        var on = [].filter.call(sides, function (x) { return !x.hidden; });
        try { gtag('event', 'calc_shown', { position: 'calc-' + (on.length > 1 ? 'both' : on.length ? on[0].getAttribute('data-go') : 'none'), page_path: location.pathname }); } catch (e) {}
      });
      io.observe(line);
    }
  });
})();
