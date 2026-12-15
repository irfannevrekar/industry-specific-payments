/* Interactions for the static Industry-Specific page:
   scroll reveal, FAQ accordion, auto-hiding header. */
(function () {
  'use strict';

  /* ---------- Scroll reveal (cards + FAQ items start at opacity:0) ---------- */
  var revealEls = [].filter.call(document.querySelectorAll('[style*="opacity:0"]'), function (el) {
    return /translateY/.test(el.getAttribute('style') || '');
  });
  function show(el) {
    el.style.opacity = '1';
    el.style.transform = 'none';
  }
  revealEls.forEach(function (el) { el.setAttribute('data-reveal', ''); });
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        var siblings = [].slice.call(el.parentNode.children);
        el.style.transitionDelay = (siblings.indexOf(el) % 3) * 0.1 + 's';
        show(el);
        io.unobserve(el);
        setTimeout(function () { el.style.transitionDelay = ''; }, 900);
      });
    }, { rootMargin: '0px 0px -40px 0px' });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(show);
  }

  /* ---------- FAQ accordion (one item open at a time) ---------- */
  var faqButtons = [].slice.call(document.querySelectorAll('button[aria-controls*="-answer-"]'));
  faqButtons.forEach(function (btn) {
    var svg = btn.querySelector('svg');
    if (svg) svg.classList.add('faq-chevron');
  });
  function setFaq(btn, open) {
    var panel = document.getElementById(btn.getAttribute('aria-controls'));
    var svg = btn.querySelector('svg');
    if (!panel) return;
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (svg) svg.style.transform = open ? 'rotate(180deg)' : 'rotate(0deg)';
    if (open) {
      panel.hidden = false;
      panel.style.height = '0px';
      panel.offsetHeight; // force reflow so the transition runs
      panel.style.height = panel.scrollHeight + 'px';
      panel.style.opacity = '1';
      panel._t = setTimeout(function () { panel.style.height = 'auto'; }, 320);
    } else {
      clearTimeout(panel._t);
      panel.style.height = panel.offsetHeight + 'px';
      panel.offsetHeight;
      panel.style.height = '0px';
      panel.style.opacity = '0';
      panel._t = setTimeout(function () { panel.hidden = true; }, 320);
    }
  }
  faqButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var isOpen = btn.getAttribute('aria-expanded') === 'true';
      faqButtons.forEach(function (other) {
        if (other !== btn && other.getAttribute('aria-expanded') === 'true') setFaq(other, false);
      });
      setFaq(btn, !isOpen);
    });
  });

  /* ---------- Header: hide on scroll down, show on scroll up ---------- */
  var header = document.querySelector('header');
  var lastY = window.scrollY;
  window.addEventListener('scroll', function () {
    var y = window.scrollY;
    var hide = y > lastY && y > 120;
    if (Math.abs(y - lastY) > 4) {
      header.classList.toggle('-translate-y-full', hide);
      header.classList.toggle('translate-y-0', !hide);
      lastY = y;
    }
  }, { passive: true });

})();
