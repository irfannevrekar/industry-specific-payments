/* Industry payment page: selection, live order summary, validation and checkout.
   Page data (solutions, add-ons, prices, checkout mode) is embedded by tools/build_payment_pages.py. */
(function () {
  'use strict';

  var dataEl = document.getElementById('pay-data');
  var form = document.getElementById('pay-form');
  if (!dataEl || !form) return;
  var D = JSON.parse(dataEl.textContent);

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return [].slice.call((root || document).querySelectorAll(sel)); };
  var byId = function (list) { var m = {}; list.forEach(function (x) { m[x.id] = x; }); return m; };
  var SOL = byId(D.solutions);
  var ADD = byId(D.addons);

  var fmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
  function money(n) {
    var v = Math.round(n * 100) / 100;
    return D.currency + ' ' + (v % 1 ? v.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',') : fmt.format(v));
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  /* ---------- State + pricing ---------- */
  function state() {
    return {
      solutions: $$('input[name="solution"]:checked', form).map(function (i) { return SOL[i.value]; }),
      addons: $$('input[name="addon"]:checked', form).map(function (i) { return ADD[i.value]; }),
      annual: ($('input[name="cycle"]:checked', form) || {}).value === 'annual',
      method: ($('input[name="method"]:checked', form) || {}).value || 'card'
    };
  }

  function quote(s) {
    var sum = function (list, key) { return list.reduce(function (t, x) { return t + x[key]; }, 0); };
    var setup = sum(s.solutions, 'setup');
    var solMonthly = sum(s.solutions, 'monthly');
    var addMonthly = sum(s.addons, 'monthly');
    var bundle = s.solutions.length === D.solutions.length ? solMonthly * D.bundleDiscountPercent / 100 : 0;
    var monthly = solMonthly + addMonthly - bundle;
    var months = s.annual ? 12 : 1;
    var gross = (solMonthly + addMonthly) * months;
    var bundleTotal = bundle * months;
    var annualOff = s.annual ? monthly * 12 * D.annualDiscountPercent / 100 : 0;
    var recurring = monthly * months - annualOff;
    var subtotal = setup + recurring;
    var vat = subtotal * D.vatPercent / 100;
    return {
      setup: setup, gross: gross, bundle: bundleTotal, annualOff: annualOff, recurring: recurring,
      subtotal: subtotal, vat: vat, total: subtotal + vat,
      renewal: recurring * (1 + D.vatPercent / 100), period: s.annual ? 'year' : 'month', months: months
    };
  }

  /* ---------- Summary rendering ---------- */
  function linesHtml(s, q) {
    if (!s.solutions.length) return '<p class="pay-empty">Choose at least one solution to see your total.</p>';
    var per = s.annual ? '/year' : '/month';
    var rows = s.solutions.map(function (x) {
      return '<div class="pay-line"><span class="pay-line-name">' + esc(x.name) + '<small>Setup ' + money(x.setup) + ' one-time</small></span>' +
        '<span class="pay-line-amt">' + money(x.monthly * q.months) + '<small>' + per + '</small></span></div>';
    });
    s.addons.forEach(function (x) {
      rows.push('<div class="pay-line"><span class="pay-line-name">' + esc(x.name) + '<small>Add-on</small></span>' +
        '<span class="pay-line-amt">' + money(x.monthly * q.months) + '<small>' + per + '</small></span></div>');
    });
    return rows.join('');
  }

  function totalsHtml(s, q) {
    if (!s.solutions.length) return '';
    var row = function (k, v, cls) { return '<dt class="' + (cls || '') + '">' + k + '</dt><dd class="' + (cls || '') + '">' + v + '</dd>'; };
    var out = row('One-time setup', money(q.setup));
    out += row(s.annual ? 'Fees for 12 months' : 'First month', money(q.gross));
    if (q.bundle) out += row('All-three bundle (−' + D.bundleDiscountPercent + '%)', '−' + money(q.bundle), 'pay-discount');
    if (q.annualOff) out += row('Annual billing (−' + D.annualDiscountPercent + '%)', '−' + money(q.annualOff), 'pay-discount');
    out += row('VAT (' + D.vatPercent + '%)', money(q.vat));
    out += row('Due today', money(q.total), 'pay-grand');
    out += row('Then, from next ' + q.period, money(q.renewal) + ' per ' + q.period + ' incl. VAT', 'pay-then');
    return out;
  }

  var submitBtn = $('#pay-submit');
  function render() {
    var s = state();
    var q = quote(s);
    $('#pay-lines').innerHTML = linesHtml(s, q);
    $('#pay-totals').innerHTML = totalsHtml(s, q);
    $$('.pay-option').forEach(function (el) { el.classList.toggle('is-selected', $('input', el).checked); });
    $$('.pay-addon').forEach(function (el) { el.classList.toggle('is-selected', $('input', el).checked); });
    $$('.pay-method-panel').forEach(function (p) { p.hidden = p.getAttribute('data-panel') !== s.method; });
    var label = s.method === 'bank' ? 'Place order' : (s.solutions.length ? 'Pay ' + money(q.total) : 'Pay');
    if (!submitBtn.disabled) $('span', submitBtn).textContent = label;
    if (s.solutions.length) clearError('solution-error');
  }

  /* ---------- Validation ---------- */
  function setError(id, msg, input) {
    var el = document.getElementById(id);
    if (el) { el.textContent = msg; el.hidden = false; }
    if (input) { input.setAttribute('aria-invalid', 'true'); input.setAttribute('aria-describedby', id); }
  }
  function clearError(id, input) {
    var el = document.getElementById(id);
    if (el) { el.textContent = ''; el.hidden = true; }
    if (input) input.removeAttribute('aria-invalid');
  }
  function luhn(num) {
    var sum = 0, alt = false;
    for (var i = num.length - 1; i >= 0; i--) {
      var n = +num[i];
      if (alt) { n *= 2; if (n > 9) n -= 9; }
      sum += n; alt = !alt;
    }
    return sum % 10 === 0;
  }
  var checks = {
    fullName: function (v) { return v.length >= 2 || 'Enter your full name.'; },
    company: function (v) { return v.length >= 2 || 'Enter your company name.'; },
    email: function (v) { return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) || 'Enter a valid email address.'; },
    phone: function (v) { return v.replace(/\D/g, '').length >= 7 || 'Enter a phone number with country code.'; },
    cardName: function (v) { return v.length >= 2 || 'Enter the name shown on the card.'; },
    cardNumber: function (v) {
      var d = v.replace(/\D/g, '');
      return (d.length >= 13 && d.length <= 19 && luhn(d)) || 'Enter a valid card number.';
    },
    cardExpiry: function (v) {
      var m = /^(\d{2})\/(\d{2})$/.exec(v);
      if (!m || +m[1] < 1 || +m[1] > 12) return 'Use the format MM/YY.';
      var now = new Date();
      var end = new Date(2000 + +m[2], +m[1], 1);
      return end > now || 'This card has expired.';
    },
    cardCvc: function (v) { return /^\d{3,4}$/.test(v) || 'Enter the 3 or 4 digit code.'; }
  };
  function validateField(input) {
    var check = checks[input.name];
    if (!check || input.closest('[hidden]')) return true;
    var res = check(input.value.trim());
    if (res === true) { clearError(input.id + '-error', input); return true; }
    setError(input.id + '-error', res, input);
    return false;
  }
  function validate(s) {
    var first = null;
    if (!s.solutions.length) {
      setError('solution-error', 'Choose at least one solution.');
      first = first || $('input[name="solution"]', form);
    }
    $$('input', form).forEach(function (input) {
      if (!checks[input.name]) return;
      if (!validateField(input)) first = first || input;
    });
    var terms = $('#f-terms');
    if (!terms.checked) { setError('f-terms-error', 'Please accept the Terms and Privacy Policy.', terms); first = first || terms; }
    else clearError('f-terms-error', terms);
    if (first) {
      first.focus({ preventScroll: true });
      (first.closest('.pay-option, .pay-field, .pay-terms') || first).scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    return !first;
  }

  /* ---------- Input formatting ---------- */
  var cardNumber = $('#f-cardNumber');
  if (cardNumber) cardNumber.addEventListener('input', function () {
    var d = cardNumber.value.replace(/\D/g, '').slice(0, 19);
    cardNumber.value = d.replace(/(\d{4})(?=\d)/g, '$1 ');
  });
  var expiry = $('#f-cardExpiry');
  if (expiry) expiry.addEventListener('input', function (e) {
    var d = expiry.value.replace(/\D/g, '').slice(0, 4);
    if (d.length === 1 && +d > 1) d = '0' + d;
    expiry.value = d.length > 2 || (d.length === 2 && e.inputType !== 'deleteContentBackward') ? d.slice(0, 2) + '/' + d.slice(2) : d;
  });
  var cvc = $('#f-cardCvc');
  if (cvc) cvc.addEventListener('input', function () { cvc.value = cvc.value.replace(/\D/g, '').slice(0, 4); });

  $$('input', form).forEach(function (input) {
    if (!checks[input.name]) return;
    input.addEventListener('blur', function () { if (input.value) validateField(input); });
    input.addEventListener('input', function () { if (input.getAttribute('aria-invalid')) validateField(input); });
  });
  $('#f-terms').addEventListener('change', function () { if (this.checked) clearError('f-terms-error', this); });
  form.addEventListener('change', render);

  /* ---------- Submit ---------- */
  function orderPayload(s, q) {
    var val = function (n) { var el = form.elements[n]; return el ? el.value.trim() : ''; };
    return {
      industry: D.industry.slug,
      solutions: s.solutions.map(function (x) { return x.id; }),
      addons: s.addons.map(function (x) { return x.id; }),
      billing: s.annual ? 'annual' : 'monthly',
      paymentMethod: s.method,
      customer: {
        name: val('fullName'), company: val('company'), email: val('email'), phone: val('phone'),
        country: val('country'), trn: val('trn'), notes: val('notes')
      },
      quote: { currency: D.currency, dueToday: Math.round(q.total * 100) / 100, renewal: Math.round(q.renewal * 100) / 100, period: q.period }
    };
  }

  function reference() {
    var code = D.industry.slug.split('-').map(function (w) { return w[0]; }).join('').toUpperCase();
    var rnd = Math.random().toString(36).slice(2, 8).toUpperCase();
    return 'ED-' + code + '-' + rnd;
  }

  function showSuccess(s, q, ref) {
    var demo = D.checkout.mode === 'demo';
    var email = form.elements.email.value.trim();
    var bank = s.method === 'bank';
    var title = bank ? 'Order placed' : (demo ? 'Demo payment complete' : 'Payment received');
    var text = bank
      ? 'Your order is reserved. Transfer the amount due using the invoice details, and we’ll start work once it arrives.'
      : 'Thank you. Our team will contact you within one business day to start the discovery call.';
    var note = demo
      ? '<p><strong>Demo mode:</strong> no payment was taken and nothing was sent. Connect a payment provider in <code>config/pricing.json</code> to take real payments.</p>'
      : '<p>A confirmation will be sent to <strong>' + esc(email) + '</strong>.</p>';
    var box = $('#pay-success');
    box.innerHTML =
      '<div class="pay-card pay-success-card">' +
      '<span class="pay-success-icon"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21.801 10A10 10 0 1 1 17 3.335"></path><path d="m9 11 3 3L22 4"></path></svg></span>' +
      '<h2>' + title + '</h2><p>' + esc(D.industry.name) + ' AI solutions</p>' +
      '<span class="pay-ref">Order ' + ref + '</span>' +
      '<p>' + text + '</p>' + note +
      '<div class="pay-lines">' + linesHtml(s, q) + '</div><dl class="pay-totals">' + totalsHtml(s, q) + '</dl>' +
      '<div class="pay-success-actions"><a class="pay-btn-secondary" href="/">Back to all industries</a>' +
      '<a class="pay-btn-secondary" href="https://www.eurodigi.ai/contact">Contact our team</a></div></div>';
    $('#pay-checkout').hidden = true;
    box.hidden = false;
    // card details are never kept once the order is placed
    ['cardName', 'cardNumber', 'cardExpiry', 'cardCvc'].forEach(function (n) { if (form.elements[n]) form.elements[n].value = ''; });
    window.scrollTo({ top: box.getBoundingClientRect().top + window.scrollY - 120, behavior: 'smooth' });
    box.focus({ preventScroll: true });
  }

  function setBusy(busy) {
    submitBtn.disabled = busy;
    var icon = submitBtn.querySelector('svg, .pay-spinner');
    if (busy) {
      if (icon) icon.outerHTML = '<span class="pay-spinner" aria-hidden="true"></span>';
      $('span:last-child', submitBtn).textContent = 'Processing…';
    } else {
      var sp = submitBtn.querySelector('.pay-spinner');
      if (sp) sp.outerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="pay-icon-sm" aria-hidden="true"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path></svg>';
      render();
    }
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    clearError('pay-form-error');
    var s = state();
    if (!validate(s)) return;
    var q = quote(s);
    setBusy(true);

    if (D.checkout.mode === 'endpoint' && D.checkout.endpoint) {
      fetch(D.checkout.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(orderPayload(s, q))
      }).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      }).then(function (res) {
        if (res.url) { window.location.assign(res.url); return; }
        setBusy(false);
        showSuccess(s, q, res.reference || reference());
      }).catch(function () {
        setBusy(false);
        setError('pay-form-error', 'We couldn’t start the payment. Please try again, or contact sales@eurodigital.ae.');
      });
      return;
    }

    // demo mode: nothing leaves the browser
    setTimeout(function () { setBusy(false); showSuccess(s, q, reference()); }, 1200);
  });

  /* ---------- Preselect from ?solution=N ---------- */
  var pre = new URLSearchParams(window.location.search).get('solution');
  if (pre) {
    var inputs = $$('input[name="solution"]', form);
    var hit = inputs[+pre - 1];
    if (hit) hit.checked = true;
  }
  render();
})();
