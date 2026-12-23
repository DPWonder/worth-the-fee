/* The look-up on /fsa-deadline-last-day-to-order/ (extras_fsa.py box() writes it into that page). The reader types who runs the FSA and a store and says whether there is a grace
   period; the rest comes from data/fsa-plans.json, loaded when a field is first touched. extras_fsa.py lines() writes the same words; research/private/fsa_same.py compares the two.
   Nothing typed is stored or sent: only that the look-up was used, or that a plan was not on the list. */
(function () {
  var D = document, box = D.getElementById('fs');
  if (!box || !window.fetch) return;
  var p = D.getElementById('fs-p'), s = D.getElementById('fs-s'), g = D.getElementById('fs-g'), out = D.getElementById('fs-out'), pr = D.getElementById('fs-print'), J = null, asked = 0, plans = {}, stores = {}, other = {}, sent = {}, timer = 0, shown = '', day = 0, open = false,
    M = 'January February March April May June July August September October November December'.split(' '), DAY = 864e5, now = today(), YEAR = num('2026-12-31'), LATE = num('2027-03-15'),
    SAYS = { buy: 'the day you buy', order: 'the day you order', pay: 'the day you pay', charge: 'the day the card is charged', ship: 'the day the order ships', receive: 'the day you receive the order' }, SAME = ['DoorDash', 'Uber Eats', 'Shipt', 'Gopuff'],
    WHEN = { order: 'charges the card when you order', ship: 'charges the card only once the order has shipped', pickup: 'charges the card when you pick the order up', delivery: 'charges the card on the day of delivery' },
    ASK = 'What is the last day I can buy something? Which day counts for an online order: the order, the charge, the shipment or the delivery? Until when can I send in claims?';
  function today() { var n = new Date(); return Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()) / 864e5; }
  function key(x) { return x.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]/g, ''); }
  function num(iso) { return /^\d{4}-\d\d-\d\d$/.test(iso || '') ? Date.parse(iso + 'T00:00:00Z') / 864e5 : null; }
  function long(n) { var x = new Date(n * DAY); return M[x.getUTCMonth()] + ' ' + x.getUTCDate() + ', ' + x.getUTCFullYear(); }
  function leftOf(n) { return n === 0 ? "today is the last day. Do it well before midnight, the store's clock may be ahead of yours" : n + ' day' + (n == 1 ? '' : 's') + ' left'; }
  function endOf(x) { return x && x.kind != 'company' && num(x.ends) || YEAR; }
  function asks(x) { return !x || x.grace != 'no' && (x.kind == 'company' || num(x.grace) === null && typeof x.carry != 'number' && endOf(x) == YEAR); }
  function lastDay(x, late) { return late && asks(x) ? LATE : x && x.kind != 'company' && num(x.grace) || endOf(x); }
  function lines(plan, store, late) {   /* [[label, text, 1 for the closed part]] */
    var x = J.plans[plan], y = J.stores[store], L = [], shut = !!J.closed[plan], own = !!x && x.kind != 'company', typed = !!x || shut || plan == '?', need = x && SAYS[x.day] && !(x.noeyes && y && y.eye) ? x.day : '',
      ends = endOf(x), until = lastDay(x, late), grace = own ? num(x.grace) : null, carry = x ? x.carry : '', claims = x ? num(x.claims) : null, whole = typeof carry == 'number', nograce = !!x && (x.grace == 'no' || own && whole),
      pays = need == 'pay' || need == 'charge', card = pays || need == 'buy' || need == 'order', nocard = !!(x && x.nocard), mine = nocard || !!y && y.card == 'no', the = mine ? 'your card' : 'the card', how = y ? y.charged : '',
      e31 = long(YEAR), m15 = long(LATE), end = long(until), elsewhen = ends != YEAR, over = now > YEAR, wide = !elsewhen && until > YEAR, done = now > (elsewhen || wide ? until : LATE), run = !(elsewhen || over || wide), left = YEAR - now,
      last = y && y.last && run && !mine ? num(y.last) : null, missed = last !== null && last < now, same = SAME.indexOf(store) >= 0, soon = left <= 2 && !same ? ' Safer now: buy in person at a store.' : '', shop = false, first, t, refused, time, move, most, weekend, by;
    function say(label, parts, more) { L.push([label, parts.filter(Boolean).join(' '), more ? 1 : 0]); }
    if (elsewhen) first = done ? "The time to buy with this plan year's money is over: it ended on " + end + '.' : "This plan's year runs until " + long(ends) + ', not December 31.' + (grace !== null ? ' You can buy until ' + end + ', if you are still in the plan on ' + long(ends) + '.' : '');
    else if (!typed && !missed) first = 'Now type who runs your FSA.';
    else if (done) first = own ? 'The time to buy with money from 2026 is over.' : 'If your plan year ended on ' + e31 + ', the time to buy with that money is over.';
    else if (wide) first = (grace !== null ? 'If you ' : 'With a grace period, if you ') + (over ? 'were in the plan on ' + e31 + ', you can buy until ' + end + ' with the money left from 2026.' : 'are still in the plan on ' + e31 + ', you can buy until ' + end + '.');
    else if (over) first = nograce ? 'The last day to buy was ' + e31 + '.' : e31 + ' has passed, but the money may not be lost: some plans let you buy until ' + m15 + '. Ask yours today.';
    else if (missed) {
      shop = true;
      first = 'Too late for an online order at ' + store + ' with an FSA card: its last day was ' + long(last) + '. Until ' + e31 + ' you can still buy in person at a store' + (card ? ', or order from one that charges the card at once.' : '.');
    }
    else if (!need) first = 'To be safe, have your order charged and delivered, not only placed, by ' + e31 + '.' + soon;
    else if (!card) first = 'The order has to ' + (need == 'ship' ? 'ship' : 'arrive') + ', not only be placed, by ' + e31 + '.' + soon;
    else if (mine && !pays) first = 'Order by ' + e31 + ' with your own card: ' + leftOf(left) + '.';
    else if (!store) first = pays ? the.charAt(0).toUpperCase() + the.slice(1) + ' has to be charged, not only the order placed, by ' + e31 + '.' : 'Order by ' + e31 + ', from a store that charges the card at once: ' + leftOf(left) + '.';
    else if (!y || how == 'unsaid') {
      shop = left <= 2; t = y ? store : 'this store';
      first = shop ? 'It is not known when ' + t + ' charges ' + the + '. Safer: buy in person at a store by ' + e31 + '.' : 'Ask ' + t + ' when it charges ' + the + ': by ' + e31 + ' is safe, later may not be.';
    }
    else if (how == 'ship' && last !== null && YEAR - last > 1) first = 'Order at ' + store + ' by ' + long(last) + ', its own last day for FSA cards: ' + leftOf(last - now) + '.';
    else if (how == 'ship') {
      shop = left <= 3;
      first = shop ? store + ' may ship too late now, and it charges ' + the + ' only then. Safer: buy in person at a store by ' + e31 + '.' : 'Do not wait: ' + store + ' charges ' + the + ' only when the order ships, and that should be by ' + e31 + '.';
    }
    else if (how == 'pickup' || how == 'delivery') {
      t = how == 'pickup' ? 'Pick it up' : 'Have it delivered';
      first = left === 0 ? t + ' today: tomorrow can be too late.' : t + ' by ' + e31 + ', better ' + (left == 1 ? 'today' : 'a day or two earlier') + '.';
    }
    else first = 'Order by ' + e31 + (mine ? ' with your own card' : '') + ': ' + leftOf(left) + '.';
    say('', [(x && x.kind == 'state' ? 'State plan of ' + x.who.replace('The state plan of ', '') + ': ' : x && x.kind == 'public' ? x.who + ': ' : '') + first]);
    if (wide && grace === null && !done) say('Check first', ["Look in your plan's papers whether this is the last day to buy, not only for claims.", over ? 'Some plans name an earlier day.' : 'If you cannot find out in time, buy by ' + e31 + '.']);
    if (x) {
      t = long(num(x.read));
      by = 'The pages read for ' + (x.kind == 'state' ? x.who.charAt(0).toLowerCase() + x.who.slice(1) : x.who) + ' on ' + t;
      say('Your plan', [x.says ? x.says + ' (Read ' + t + '.)' : need ? x.who + ' says on its page that ' + SAYS[need] + ' counts (read ' + t + ').' : x.day == 'service' ? by + " speak only of the day of a service, such as a doctor's visit, and not of an online order." :
        by + ' do not say which day counts for an online order.', x.kind == 'state' || x.kind == 'public' ? 'Only for people ' + (x.kind != 'state' ? 'who work there' : x['for'] ? 'in this plan (' + x['for'] + ')' : "in this plan: the state's own workers and, in some states, those of schools, colleges or towns") + '. Everybody else: type the company on your FSA card.' : own ? '' : "Your employer's plan has the last word."]);
      if (nocard && !over) say('The card', [x.nocard]);
      if (x.notice && now <= num(x.notice[1])) say('Looking up what is left?', [x.notice[0]]);
    }
    else if (typed) say('Your plan', [(shut ? plan + "'s own pages could not be read for this list" : 'It is not among the ' + Object.keys(J.plans).length + ' plans read so far') + ', so this answer is the general one.', 'Call the number on your FSA card and ask: ' + ASK]);
    if ((wide || elsewhen) && !done && typed) say('Ordering online?', [need == 'buy' || need == 'order' ? 'Place the order by ' + end + '.' : pays ? the.charAt(0).toUpperCase() + the.slice(1) + ' has to be charged by ' + end + ', not only the order placed.' :
      need ? 'The order has to ' + (need == 'ship' ? 'ship' : 'arrive') + ' by ' + end + ', not only be placed.' : 'To be safe, have it charged and delivered by ' + end + ', not only placed.']);
    if ((run || wide && !over || elsewhen && !done) && typed) say('Leaving the job, retiring or going on unpaid leave?', ['Then the plan pays only for what you buy while you are in it, often only until your last day at work. What is left after that is usually lost.']);
    if (done || over && !wide) { /* nothing to order any more, or only after a word with the plan */ }
    else if (y) {
      by = long(num(y.read));
      if (y.card == 'no' && !nocard) t = store + ' takes no FSA cards (read ' + by + '). Check that your plan covers the item, pay with your own card and send in the receipt.' + (WHEN[how] ? ' It ' + WHEN[how].replace('the card', 'your card') + '.' : '');
      else if (how == 'unsaid') t = 'On the page read ' + by + ', ' + store + ' does not say when it charges ' + (nocard ? 'your' : 'an FSA') + ' card.';
      else t = store + ' ' + WHEN[how].replace('the card', the) + ' (read ' + by + ').';
      say('The store', [t, how == 'ship' && y.card != 'no' ? 'Until then you only see a hold, and parts that ship later are charged later.' : '',
        run && how == 'ship' && card && !pays && !mine ? "Charged in January, the FSA card can take the new year's money, whatever day you ordered." : '',
        run && how == 'order' && typed && !card && !same ? 'The day of the charge alone may not be enough here.' : '',
        last === null || missed || how == 'ship' && card ? '' : card ? 'Its very last day for FSA orders is ' + long(last) + '.' : 'Do not wait for its own last day for FSA orders (' + long(last) + '): an order of that day can ' + (need == 'ship' ? 'ship' : 'arrive') + ' too late.',
        run && y.more || '', same && (how == 'order' || how == 'delivery') ? 'There you can order, pay and get it on the same day, if you order early enough.' : '', y.card == 'unsaid' && !nocard ? 'It is not confirmed whether it takes FSA cards.' : '']);
    }
    else if (store == '?') say('The store', ['It is not on the list. Look on its help page for when it charges ' + the + '.']);
    else if (run && typed && (pays || !mine) && need != 'ship' && need != 'receive') say('The store', ['Some stores charge ' + the + ' only once the order has shipped. Type yours to see.']);
    refused = run && left <= 2 && !nocard ? "If the FSA card is refused, the item may not be covered: look it up in your plan's list. Only if it is covered, pay with your own card and send in the receipt." : '';
    if (run && !shop) say('Safest', ['Buy something your FSA covers in person at a store and take it home by ' + e31 + '. That is in time, whichever day your plan goes by.', refused]);
    else if (run) say('At the store', [refused || 'Take it home the same day. Then it is in time, whichever day your plan goes by.']);
    if (!typed) return L;
    if (wide && over && !done && !nocard) say('Which money?', ['You may have money left from 2026 and new money for 2027. Ask whether your FSA card takes the 2026 money first. If not, pay with your own card and ask for the 2026 money in the claim.']);
    if (over && !(elsewhen || wide || done)) {
      t = pays ? the + ' was charged' : { ship: 'it shipped', receive: 'it arrived' }[need];
      say('Ordered in December?', [t ? 'If ' + t + ' in January, your 2026 money does not pay for it by this rule' + (nograce ? '' : ', unless your plan has a grace period') + '. Ask before you give up the claim.' : need ? 'By this rule your 2026 money pays for it, even if ' + the + ' was charged in January.' : 'Ask your plan which day counts.',
        pays || mine ? '' : need == 'buy' || need == 'order' ? 'The card may have used your 2027 money: ask your plan to put that right.' : need ? '' : 'If the FSA card was charged in January, it may have used your 2027 money.']);
    }
    if (over && !elsewhen && !nocard) say('A bill from 2026 still open?', ['Do not use the FSA card: it can take your 2027 money. Pay it yourself and send in a claim.']);
    say('Nothing to buy?', ['Paid for care, glasses or medicine yourself ' + (elsewhen ? 'in this plan year' : wide && done ? 'between January 1, 2026 and ' + end : wide && over ? 'since January 1, 2026' : 'in 2026') + '?',
      done || over && !(elsewhen || wide) ? 'You may still be able to claim it.' : 'Send in that receipt first: it uses the money without buying anything.']);
    if (elsewhen) t = whole ? x.moves || 'If you stay in the job, up to $' + carry + " can move into the plan's next year. Ask whether you have to sign up again." : carry == 'no' ? 'This plan moves no money into its next year: what ' + (done ? 'was' : 'is') + ' not spent by ' + end + ' is lost.' : '';
    else if (wide) t = (done ? 'What was not spent by ' + end + ' is lost.' : 'What is not spent by ' + end + ' and claimed in time is lost.') + ' A plan with a grace period moves no money into the new year.';
    else if (nograce && carry == 'no') t = over ? 'This plan moved no money into 2027.' : 'This plan moves no money into 2027. What is not spent by ' + e31 + ' and claimed in time is lost.';
    else if (own && whole) t = over ? x.moved || 'If you still work there, up to $' + carry + ' of what was left can move into 2027. The pages read do not say whether you have to sign up for 2027 for that. Not signed up? Ask before you count on it.' : x.moves || 'If you stay in the job, up to $' + carry + ' can move into 2027. The pages read do not say whether you have to sign up for 2027 for that. Not signed up? Ask, or spend all of it by ' + e31 + '. More than $' + carry + ' left? Spend the rest by then, too.';
    else if (own) t = carry == 'no' ? 'No money moves into 2027. Its page does not say whether there is more time to buy (a grace period): ask your plan.' : nograce ? 'There is no grace period. Its page does not say whether money moves into 2027: ask your plan.' :
      'Its page does not say whether there is more time to buy (a grace period) or whether money moves into 2027: ask your plan.';
    else {
      time = !done && !nograce; move = !x || carry != 'no'; most = whole ? carry : 680;
      t = time && move ? 'Your employer decides: more time to buy, until ' + m15 + ' at the latest, or up to $' + most + ' moved into 2027, or neither. ' + (over ? 'Ask today.' : 'Ask before you count on it.') :
        move ? 'Your employer decides whether up to $' + most + (done ? ' moved into 2027.' : ' moves into 2027. There is no extra time to buy.') : time ? 'Your employer decides whether you have more time to buy, until ' + m15 + ' at the latest. No money moves into 2027.' : 'No money moved into 2027.';
    }
    if (t) say('Money left over', [t]);
    weekend = claims !== null && claims >= now ? { 0: 'Sunday', 6: 'Saturday' }[new Date(claims * DAY).getUTCDay()] : '';
    weekend = weekend ? ' That day is a ' + weekend + ': send them earlier.' : '';
    if (own && claims !== null) t = claims < now ? 'They had to reach the plan by ' + long(claims) + '.' : 'They have to reach the plan by ' + long(claims) + '. That is time for the paperwork, not for buying.' + weekend;
    else if (claims !== null) t = claims >= now ? 'They often have to be in by ' + long(claims) + '. Your employer can set an earlier day.' + weekend : 'They often had to be in by ' + long(claims) + '. Ask whether yours can still go in.';
    else t = over && !elsewhen && (done || !wide) ? 'What you bought by ' + end + ' can often still be claimed for some weeks. Ask today until when.' : 'Ask your plan until when you can send them in.';
    say('Claims', [t], !over);
    if (x && x.where) say('Your own dates', ['You find them in your online FSA account, under ' + x.where + (x.notice && now <= num(x.notice[1]) ? ' (on a computer again from ' + long(num(x.notice[1]) + 1) + ')' : '') + '.'], !over);
    var q = L.map(function (l) { return l[0]; });   /* what becomes of the rest, right behind what the plan says */
    if (q.indexOf('Your plan') > 0 && q.indexOf('Money left over') > 0 && (over || own && whole)) L.splice(q.indexOf('Your plan') + 1, 0, L.splice(q.indexOf('Money left over'), 1)[0]);
    return L;
  }
  function para(l, into) { var e = D.createElement('p'), b; if (l[0]) { b = D.createElement('strong'); b.textContent = l[0] + (/\?$/.test(l[0]) ? ' ' : ': '); e.appendChild(b); } e.appendChild(D.createTextNode(l[1])); into.appendChild(e); return e; }
  function link(e, href, words) { var a = D.createElement('a'); a.href = href; a.target = '_blank'; a.rel = 'noopener'; a.textContent = words; if (e.children.length) e.append(', '); e.appendChild(a); }
  function find(by, v) {   /* the name itself; the longest name it begins with ("Walgreens.com", "CVS Pharmacy"); the only one that begins like this ("State of Texas"); null: several do */
    var w = v.toLowerCase().replace(/&/g, 'and').replace(/^\s*(the )?state of /, '').split(/[^a-z0-9]+/).filter(Boolean), all = w.join(''), k = {}, i, n;
    if (all.length < 2) return by[all];
    if (all == 'fsa') return null;
    for (i = w.length; i; i--) if (by[w.slice(0, i).join('')]) return by[w.slice(0, i).join('')];
    if (by[all + 'stateplan']) return by[all + 'stateplan'];   /* "Montana" is the state, not its university system; "Washington" is not Washington, D.C. */
    Object.keys(by).forEach(function (y) { if (y.indexOf(all) === 0) k[by[y]] = 1; });
    n = Object.keys(k);
    return n.length == 1 ? n[0] : n.length ? null : undefined;
  }
  function tell(what) { if (what && !sent[what] && window.gtag) { sent[what] = 1; gtag('event', what, { page_path: location.pathname }); } }
  function show() {
    if (!J) return;
    var v = key(p.value), w = key(s.value), n = find(plans, p.value), m = find(stores, s.value), x = J.plans[n], y = J.stores[m], q, a, b, more;
    g.parentNode.hidden = !asks(x);
    day = lastDay(x, !!g.value);
    out.textContent = '';
    shown = n || '';
    pr.hidden = !(n || n === undefined && v.length > 2);
    if (n === null) para(['', 'Pick your plan from the list as you type.'], out).className = 'fsmain';
    if (n && other[v]) para(['', 'You typed ' + other[v] + ': it stands here as ' + n.replace(':', ',') + '.'], out).className = 'fsfine';
    if (m === null) para(['', 'Pick the store from the list as you type.'], out);
    a = n || (n === undefined && v.length > 1 ? '?' : ''); b = m || (m === undefined && w.length > 1 ? '?' : '');
    if (a || b) lines(a, b, !!g.value).forEach(function (l, i) {
      if (l[2] && !more) {
        more = D.createElement('details');
        more.open = open;
        more.appendChild(D.createElement('summary')).textContent = 'Claims and your own dates';
        more.addEventListener('toggle', function () { open = this.open; });
        out.appendChild(more);
      }
      if (!i) para(l, out).className = 'fsmain'; else para(l, l[2] ? more : out);
    });
    if (x || y) {
      q = para(['', 'Read it there: '], out);
      if (x) link(q, x.url, x.runs && x.kind != 'company' ? n.split(':')[0] : n);
      if (x && x.dates) link(q, x.dates, x.day == 'split' ? 'its other paper' : 'its dates');
      if (x && x.paper) link(q, x.paper[0], 'on the money left over (read ' + long(num(x.paper[1])) + ')');
      if (x && x.notice && now <= num(x.notice[1])) link(q, x.notice[2], 'about the closed system');
      if (y) link(q, y.url, m);
    }
    clearTimeout(timer);
    timer = setTimeout(function () { tell(x ? 'fsa_lookup' : a ? 'fsa_unlisted' : ''); }, 1500);
  }
  function load() {
    if (asked) return;
    asked = 1;
    fetch(box.getAttribute('data-src')).then(function (r) { return r.json(); }).then(function (j) {
      function add(list, by, word, name, label) { var o = D.createElement('option'); if (!by[key(word)]) by[key(word)] = name; o.value = word; if (label) o.label = label; list.appendChild(o); }
      var a = D.getElementById('fs-plans'), b = D.getElementById('fs-stores');
      J = j;
      Object.keys(J.plans).forEach(function (n) { add(a, plans, n, n); });
      Object.keys(J.plans).forEach(function (n) { (J.plans[n].also || []).forEach(function (o) { add(a, plans, o, n, o + ' (see ' + n + ')'); if (plans[key(o)] == n && key(o) != key(n)) other[key(o)] = o; }); });
      Object.keys(J.closed).forEach(function (n) { add(a, plans, n, n); J.closed[n].forEach(function (o) { add(a, plans, o, n, o + ' (now ' + n + ')'); if (plans[key(o)] == n) other[key(o)] = o; }); });
      Object.keys(J.stores).forEach(function (n) { add(b, stores, n, n); });
      show();
    }).catch(function () { asked = 0; out.textContent = 'The list did not load. The lists below say the same.'; });
  }
  D.addEventListener('visibilitychange', function () { if (!D.hidden && now != today()) { now = today(); show(); } });   /* a page left open overnight */
  [p, s, g].forEach(function (f) { f.addEventListener('focus', load); f.addEventListener('input', function () { load(); show(); }); });
  /* the sheet: what stands in the box now, and the questions for the plan with lines to write on, as the only thing on the paper */
  pr.addEventListener('click', function () {
    var w = D.createElement('div'), L = ['My FSA money: ' + (shown || p.value), 'Last day to buy: ' + (asks(J && J.plans[shown]) && !g.value ? long(YEAR) + ', or ' + long(LATE) + ' with a grace period (ask)' : long(day || YEAR) + ' (ask if you are not sure)')], blank = ' ______________________________';
    [].forEach.call(out.querySelectorAll('p'), function (e) { if (!/^(Read it there|Pick |Your plan: (It is not among|.* own pages could)|The store: (Some stores|It is not on))/.test(e.textContent)) L.push(e.textContent.replace(/: (\d+ days? left|today is the last day\. .*)\.$/, '.')); });
    w.className = 'fspaper';
    L.concat(['Questions for my plan:', '1. What is the last day I can buy something with this money? And if I leave the job?' + blank, '2. Which day counts for an online order: the order, the charge, the shipment or the delivery?' + blank,
      '3. Is there a grace period or a carryover? Until when, how much?' + blank, '4. Until when can I send in claims?' + blank, 'Money left after open claims: $ ____________   Asked on: ____________   Answered by: ____________________',
      'What I still want to buy, where, and by when:', '1.' + blank + blank, '2.' + blank + blank, '3.' + blank + blank, location.hostname.replace('www.', '') + location.pathname]).forEach(function (y, i) {
      var e = D.createElement(i ? 'p' : 'h1');
      if (/__/.test(y)) e.className = 'fswrite';
      e.textContent = y;
      w.appendChild(e);
    });
    D.body.appendChild(w);
    D.body.classList.add('fssheet');
    tell('fsa_print');
    window.print();
    setTimeout(function () { D.body.classList.remove('fssheet'); w.remove(); }, 800);
  });
  /* a link to one plan, for a newsroom or a colleague: .../fsa-deadline-last-day-to-order/#plan=North-Carolina */
  var link1 = /^#plan=([\w%.-]+)$/.exec(location.hash);
  if (link1) try { p.value = decodeURIComponent(link1[1]).replace(/-/g, ' '); } catch (e) { link1 = null; }
  box.hidden = false;
  if (link1) { load(); D.getElementById('plan').scrollIntoView(); }
})();
