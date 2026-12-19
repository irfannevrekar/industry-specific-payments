/* Header and footer interactions for the payment pages:
   mobile menu, auto-hiding header, "Book consultation" buttons. */
(function () {
  'use strict';

  /* ---------- Mobile navigation ---------- */
  var menuBtn = document.querySelector('button[aria-controls="mobile-navigation-panel"]');
  var panel = document.getElementById('mobile-navigation-panel');
  var ICON_MENU = '<path d="M4 5h16"></path><path d="M4 12h16"></path><path d="M4 19h16"></path>';
  var ICON_CLOSE = '<path d="M18 6 6 18"></path><path d="m6 6 12 12"></path>';
  function setMenu(open) {
    panel.classList.toggle('translate-x-full', !open);
    panel.classList.toggle('translate-x-0', open);
    panel.setAttribute('aria-hidden', open ? 'false' : 'true');
    if (open) panel.removeAttribute('inert'); else panel.setAttribute('inert', '');
    menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    menuBtn.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
    menuBtn.querySelector('svg').innerHTML = open ? ICON_CLOSE : ICON_MENU;
    document.body.style.overflow = open ? 'hidden' : '';
  }
  if (menuBtn && panel) {
    menuBtn.addEventListener('click', function () {
      setMenu(menuBtn.getAttribute('aria-expanded') !== 'true');
    });
    [].forEach.call(panel.querySelectorAll('button[aria-expanded]'), function (btn) {
      btn.addEventListener('click', function () {
        var open = btn.getAttribute('aria-expanded') !== 'true';
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        var list = btn.nextElementSibling;
        if (list) { list.classList.toggle('hidden', !open); list.classList.toggle('block', open); }
        var svg = btn.querySelector('svg');
        if (svg) svg.classList.toggle('rotate-180', open);
      });
    });
    window.addEventListener('resize', function () {
      if (window.innerWidth >= 1024 && menuBtn.getAttribute('aria-expanded') === 'true') setMenu(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && menuBtn.getAttribute('aria-expanded') === 'true') setMenu(false);
    });
  }

  /* ---------- Header: hide on scroll down, show on scroll up ---------- */
  var header = document.querySelector('header');
  var lastY = window.scrollY;
  window.addEventListener('scroll', function () {
    var y = window.scrollY;
    var menuOpen = menuBtn && menuBtn.getAttribute('aria-expanded') === 'true';
    var hide = !menuOpen && y > lastY && y > 120;
    if (Math.abs(y - lastY) > 4) {
      header.classList.toggle('-translate-y-full', hide);
      header.classList.toggle('translate-y-0', !hide);
      lastY = y;
    }
  }, { passive: true });

  /* ---------- "Book consultation" buttons ---------- */
  [].forEach.call(document.querySelectorAll('button'), function (btn) {
    if (/^book (a )?consultation$/i.test(btn.textContent.trim())) {
      btn.addEventListener('click', function () {
        window.location.href = 'https://www.eurodigi.ai/contact';
      });
    }
  });
})();
