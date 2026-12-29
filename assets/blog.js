// nextelite blog — delt klient-JS for statisk genererte sider.
// Innholdet er statisk i HTML (begge språk emittet som .l-no/.l-en).
// Denne fila gjør KUN: språkbryter, fade-in-observer, nav-skjuling.
// Oppførselen er bevart 1:1 fra de originale inline-skriptene.

(function () {
  'use strict';

  var langBtns = document.querySelectorAll('[data-lang-btn]');
  var LANG_KEY = 'nextelite_lang';

  function readStoredLang() {
    try {
      var stored = localStorage.getItem(LANG_KEY);
      if (stored === 'no' || stored === 'en') return stored;
    } catch (err) {}
    return null;
  }

  function writeStoredLang(lang) {
    try { localStorage.setItem(LANG_KEY, lang); } catch (err) {}
  }

  function queryLang() {
    try {
      var value = new URLSearchParams(window.location.search).get('lang');
      if (value === 'no' || value === 'en') return value;
    } catch (err) {}
    return null;
  }

  function pageDefaultLang() {
    return document.body.getAttribute('data-lang') === 'en' ? 'en' : 'no';
  }

  function resolveLang() {
    var fromQuery = queryLang();
    if (fromQuery) {
      writeStoredLang(fromQuery);
      return fromQuery;
    }
    return readStoredLang() || pageDefaultLang();
  }

  function setLang(lang) {
    document.documentElement.lang = lang;
    document.body.setAttribute('data-lang', lang);

    langBtns.forEach(function (b) {
      var active = b.getAttribute('data-lang-btn') === lang;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', active ? 'true' : 'false');
    });

    // swap nav labels with data-no / data-en
    document.querySelectorAll('[data-no][data-en]').forEach(function (el) {
      el.textContent = el.getAttribute('data-' + lang);
    });

    // bilingual media attributes (alt / aria-label)
    document.querySelectorAll('[data-alt-no][data-alt-en]').forEach(function (el) {
      el.setAttribute('alt', el.getAttribute('data-alt-' + lang));
    });
    document.querySelectorAll('[data-aria-no][data-aria-en]').forEach(function (el) {
      el.setAttribute('aria-label', el.getAttribute('data-aria-' + lang));
    });
    document.querySelectorAll('[data-title-no][data-title-en]').forEach(function (el) {
      el.setAttribute('title', el.getAttribute('data-title-' + lang));
    });

    // sidebar promo CTA
    var sidebarCta = document.querySelector('[data-sidebar-cta]');
    if (sidebarCta) {
      sidebarCta.innerHTML = (lang === 'no' ? 'Se mer' : 'See more') + ' <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8h10M9 4l4 4-4 4"/></svg>';
    }

    // boxing promo links carry current language — Mission Babel
    document.querySelectorAll('[data-boxing-link]').forEach(function (link) {
      link.href = 'https://nextelite.no/boxing/?lang=' + lang;
    });
  }

  langBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var lang = btn.getAttribute('data-lang-btn');
      writeStoredLang(lang);
      setLang(lang);
    });
  });

  setLang(resolveLang());

  // ═══════════════════════════════════════
  // INTERSECTION OBSERVER — fade-in on scroll
  // (index-sider: threshold 0.1 + rootMargin; vega-sider: 0.15)
  // ═══════════════════════════════════════
  var isVega = document.body.classList.contains('v-vega');
  var observer = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        observer.unobserve(entry.target);
      }
    });
  }, isVega ? { threshold: 0.15 } : { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });

  document.querySelectorAll('.fade-in').forEach(function (el) {
    observer.observe(el);
  });

  // ═══════════════════════════════════════
  // MARQUEE — invisible pause + prefers-reduced-motion runtime
  // Portert fra rhode-staging (Mission Cassini). Synlig pause-knapp fjernet
  // 2026-07-19 (CEO-korreksjon: satt midt i teksten, off UI). Pause-mekanisme
  // beholdt usynlig for WCAG 2.2.2 (32s > 5s krever pause-tilgang):
  //   - Desktop: mouseenter/leave paa .marquee (JS her).
  //   - Touch:   touchstart/touchend/touchcancel paa .marquee (JS her).
  //   - Keyboard: :focus-within paa .marquee (CSS-only, blog.css).
  //   - System:  prefers-reduced-motion runtime + OS-toggle-lytter (JS her).
  // enc0re REVIEW-260709 ISSUE-003 matchMedia change-listener med Safari<14
  // addListener-fallback bevart.
  // ═══════════════════════════════════════
  var marqueeEl = document.querySelector('.marquee');
  if (marqueeEl) {
    var pauseOn  = function () { marqueeEl.classList.add('is-paused'); };
    var pauseOff = function () { marqueeEl.classList.remove('is-paused'); };
    marqueeEl.addEventListener('mouseenter', pauseOn);
    marqueeEl.addEventListener('mouseleave', pauseOff);
    marqueeEl.addEventListener('touchstart',  pauseOn,  { passive: true });
    marqueeEl.addEventListener('touchend',    pauseOff, { passive: true });
    marqueeEl.addEventListener('touchcancel', pauseOff, { passive: true });

    // Runtime reduced-motion: init state fra OS-preferansen + OS-toggle mid-økt.
    var mm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
    if (mm && mm.matches) marqueeEl.classList.add('is-paused');
    if (mm) {
      var onReduceChange = function (e) {
        marqueeEl.classList.toggle('is-paused', e.matches);
      };
      if (mm.addEventListener) {
        mm.addEventListener('change', onReduceChange);
      } else if (mm.addListener) {
        mm.addListener(onReduceChange);
      }
    }
  }

  // ═══════════════════════════════════════
  // NAV HIDE ON SCROLL DOWN, SHOW ON UP
  // (marquee slides sammen med nav når den er tilstede — sømløs top-of-page-motiv)
  // ═══════════════════════════════════════
  var lastScroll = 0;
  var navEl = document.querySelector('nav');
  window.addEventListener('scroll', function () {
    var current = window.scrollY;
    var hide = current > lastScroll && current > 100;
    if (navEl) navEl.style.transform = hide ? 'translateY(-100%)' : 'translateY(0)';
    if (marqueeEl) marqueeEl.style.transform = hide ? 'translateY(-100%)' : 'translateY(0)';
    lastScroll = current;
  }, { passive: true });
})();

// Expand the community card and lazy-load YouTube's own embed.
// No autoplay: the native thumbnail and play button stay in the iframe.
(function () {
  'use strict';

  var toggle = document.querySelector('.apex-expand');
  if (!toggle) return;
  var card = toggle.closest('.affiliate-feature');
  var details = document.getElementById('apex-details');
  var container = details && details.querySelector('.apex-video');
  if (!card || !details || !container) return;
  var frame = null;
  var close = document.createElement('button');
  close.type = 'button';
  close.className = 'apex-video-close';
  close.innerHTML = '<span class="l-no">Lukk ×</span><span class="l-en" lang="en">Close ×</span>';

  function setPlayback(next) {
    container.setAttribute('data-apex-playback', next);
    container.setAttribute('aria-busy', 'false');
  }

  function destroyPlayer() {
    if (frame) frame.remove();
    frame = null;
    setPlayback('idle');
  }

  function collapse() {
    destroyPlayer();
    details.hidden = true;
    card.classList.remove('is-playing');
    toggle.setAttribute('aria-expanded', 'false');
    close.remove();
    toggle.focus();
  }

  function mountPlayer() {
    if (frame) return;
    frame = document.createElement('iframe');
    frame.src = 'https://www.youtube-nocookie.com/embed/gMKWIcmWru0?playsinline=1&rel=0';
    frame.title = 'Apex Crypto livestream';
    frame.allow = 'encrypted-media; picture-in-picture; fullscreen';
    frame.referrerPolicy = 'strict-origin-when-cross-origin';
    frame.setAttribute('playsinline', '1');
    container.appendChild(frame);
    setPlayback('ready');
  }

  toggle.addEventListener('click', function () {
    if (toggle.getAttribute('aria-expanded') === 'true') { collapse(); return; }
    card.style.setProperty('--apex-cta-width', (card.clientWidth - 32) + 'px');
    details.hidden = false;
    toggle.setAttribute('aria-expanded', 'true');
    card.classList.add('is-playing');
    mountPlayer();
    card.appendChild(close);
    close.focus({ preventScroll: true });
  });
  close.addEventListener('click', collapse);
  card.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && !details.hidden) collapse();
  });
})();
