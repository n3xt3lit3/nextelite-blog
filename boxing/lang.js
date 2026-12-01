// l1ft0ff — Mission Babel v2 — i18n for nextelite-boxing
// "the ring speaks every language. the work is universal."
// Detects ?lang= param, saves to localStorage, persists across pages.
// v2: proper bokmål (æøå), translated nav, trendy no/en mix

(function() {
  'use strict';

  // ═══════════════════════════════════════
  // TRANSLATIONS
  // ═══════════════════════════════════════
  var translations = {

    // === NAV LABELS (main menu items) ===
    'nav-boxing': { en: 'BOXING', no: 'BOKSING' },
    'nav-tagteach': { en: 'TagTeach', no: 'TagTeach' },
    'nav-space': { en: 'THE SPACE', no: 'THE SPACE' },
    'nav-schedule': { en: 'SCHEDULE', no: 'TIMEPLAN' },
    'nav-n3xt3lit3': { en: 'NEXTELITE', no: 'NEXTELITE' },

    // === PAGE TITLES (h1 on sub-pages) ===
    'page-title-boxing': { en: 'BOXING', no: 'BOKSING' },
    'page-title-tagteach': { en: 'TagTeach', no: 'TagTeach' },
    'page-title-space': { en: 'THE SPACE', no: 'THE SPACE' },
    'page-title-schedule': { en: 'SCHEDULE', no: 'TIMEPLAN' },
    'page-title-n3xt3lit3': { en: 'N3XT3LIT3', no: 'N3XT3LIT3' },

    // === INDEX (nav hover labels) ===
    'nav-hover-tagteach': { en: 'CLICK.', no: 'KLIKK.' },
    'nav-hover-space': { en: 'THE GYM', no: 'TRENINGSLOKALET' },
    'nav-hover-schedule': { en: 'SHOW UP', no: 'MØT OPP' },
    'nav-hover-n3xt3lit3': { en: 'XXX', no: 'XXX' },
    'footer-mailing': { en: 'MAILING LIST', no: 'NYHETSBREV' },
    'footer-company': { en: 'Neminee Steffensen ENK · org.nr. 926 490 486', no: 'Neminee Steffensen ENK · org.nr. 926 490 486' },

    // === MOBILE BOTTOM NAV LABELS ===
    'mob-nav-home': { en: 'HOME', no: 'HJEM' },
    'mob-nav-train': { en: 'TRAIN', no: 'TRÉN' },
    'mob-nav-walls': { en: 'WALLS', no: 'REGLER' },
    'mob-nav-more': { en: 'MORE', no: 'MER' },
    'mob-nav-box': { en: 'BOX', no: 'BOKS' },
    'mob-nav-space': { en: 'SPACE', no: 'ROM' },
    'mob-nav-gear': { en: 'GEAR', no: 'UTSTYR' },
    'mob-nav-time': { en: 'TIME', no: 'TID' },
    'mob-nav-tag': { en: 'TAG', no: 'TAG' },
    'mob-nav-nxt': { en: 'NXT', no: 'NXT' },

    // === BOXING PAGE ===
    'boxing-statement': { en: 'The ring remembers.', no: 'Ringen husker.' },

    // === TAGTEACH PAGE ===
    'tagteach-subtitle': { en: 'Click.', no: 'Klikk.' },
    'tagteach-intro': {
      en: 'Precision feedback. One click at a time. TagTeach applies clicker training principles to human coaching. The tag point is the smallest piece of behavior that matters.',
      no: 'Presisjon i tilbakemelding. Ett klikk om gangen. TagTeach bruker klikkertrening på mennesker. Tag point er den minste delen av atferd som betyr noe.'
    },
    'tagteach-how': { en: 'HOW IT WORKS', no: 'SLIK FUNGERER DET' },
    'tagteach-step-1': { en: 'Identify the tag point', no: 'Identifiser tag point' },
    'tagteach-step-2': { en: 'Mark the moment', no: 'Markér øyeblikket' },
    'tagteach-step-3': { en: 'Reinforce', no: 'Forsterk' },
    'tagteach-statement': {
      en: 'The click is not a reward. It is information.',
      no: 'Klikket er ikke en belønning. Det er informasjon.'
    },

    // === THE SPACE PAGE ===
    'space-subtitle': { en: 'The gym.', no: 'Lokalet.' },
    'space-intro': {
      en: 'A garage gym above the arctic circle. Mirrors for shadowboxing, not for show. The bags, the weights — we take care of them, they take care of us.',
      no: 'Et garasjelokale over polarsirkelen. Speil for skyggeboksing, ikke for show. Sekkene, vektene — vi tar vare på dem, de tar vare på oss.'
    },
    'space-location': { en: 'Myre, Vesterålen.', no: 'Myre, Vesterålen.' },
    'space-coords': { en: '68 degrees north.', no: '68 grader nord.' },
    // Equipment labels
    'equip-full-space': { en: 'The full space', no: 'Hele lokalet' },
    'equip-command-wall': { en: 'Command wall', no: 'Kommandoveggen' },
    'equip-speed-bag': { en: 'Meister speed bag', no: 'Meister speed bag' },
    'equip-trx-corner': { en: 'TRX + speed bag corner', no: 'TRX + speed bag-hjørnet' },
    'equip-trx-straps': { en: 'TRX straps', no: 'TRX-stropper' },
    'equip-wallbag': { en: 'Fighter wallbag', no: 'Fighter veggbag' },
    'equip-wallbag-slip': { en: 'Wallbag + slip line', no: 'Veggbag + sliplinje' },
    'equip-speed-detail': { en: 'Meister speed bag', no: 'Meister speed bag' },
    'equip-timeless': { en: 'Timeless jump', no: 'Timeless jump' },
    'equip-wallbag-crate': { en: 'Fighter wallbag + crate', no: 'Fighter veggbag + bur' },
    'equip-reflex': { en: 'Reflex ball', no: 'Refleksball' },
    'equip-reflex-detail': { en: 'Reflex ball detail', no: 'Refleksball detalj' },
    'equip-reflex-stick': { en: 'Title reflex stick', no: 'Title refleksstav' },
    'equip-slip-line': { en: 'Slip line', no: 'Sliplinje' },

    // === SCHEDULE PAGE ===
    'schedule-subtitle': { en: 'Show up.', no: 'Møt opp.' },
    'schedule-intro': {
      en: 'The hardest round is the one before you start. Open the door.',
      no: 'Den tyngste runden er den før du begynner. Åpne døra.'
    },
    'schedule-contact': { en: 'CONTACT', no: 'KONTAKT' },
    'schedule-location': { en: 'Myre, Vesterålen', no: 'Myre, Vesterålen' },
    'schedule-statement': {
      en: 'No excuses accepted. No excuses needed.',
      no: 'Ingen unnskyldninger akseptert. Ingen unnskyldninger trengs.'
    },

    // === N3XT3LIT3 PAGE ===
    'n3xt3lit3-subtitle': {
      en: 'Not here to be pretty. Here to be dangerous.',
      no: 'Ikke her for å være pen. Her for å være farlig.'
    },
    'n3xt3lit3-about': {
      en: 'NextElite Boxing and TagTeach. Run by Nemine Steffensen. Myre, Vesterålen, Northern Norway. Above the arctic circle.',
      no: 'NextElite boksing og TagTeach. Drevet av Nemine Steffensen. Myre, Vesterålen, Nord-Norge. Over polarsirkelen.'
    },
    'n3xt3lit3-wall-1': { en: 'Show up', no: 'Møt opp' },
    'n3xt3lit3-wall-3': { en: 'No shortcuts', no: 'Ingen snarveier' },
    'n3xt3lit3-wall-4': { en: 'The ring remembers', no: 'Ringen husker' },

    // === MOBILE SPECIFIC ===
    'mobile-swipe': { en: 'Swipe', no: 'Sveip' },
    'mobile-gallery-space': { en: 'THE SPACE', no: 'LOKALET' },
    'mobile-gallery-equipment': { en: 'THE EQUIPMENT', no: 'UTSTYRET' },
    'mobile-gallery-gear': { en: 'THE GEAR', no: 'UTSTYRET' },
    'mobile-gallery-method': { en: 'THE METHOD', no: 'METODEN' },
    'mobile-four-walls': { en: 'THE WALLS', no: 'VEGGENE' },
    // Boxing mobile equipment
    'mob-equip-bag-name': { en: 'The bag', no: 'Sekken' },
    'mob-equip-bag-desc': {
      en: 'Everlast heavy bag. Chain-mounted. The one that swings back. This is where you learn what your hands are for.',
      no: 'Everlast tung sekk. Kjedemontert. Den som svinger tilbake. Det er her du lærer hva hendene dine er til.'
    },
    'mob-equip-dummy-name': { en: 'the dummy', no: 'dukken' },
    'mob-equip-dummy-desc': {
      en: 'century bob. it never hits back. that\u0027s the point. practice precision when there are no consequences. then carry it into chaos.',
      no: 'century bob. den slår aldri tilbake. det er hele poenget. øv presisjon når det ikke er konsekvenser. så tar du det med inn i kaoset.'
    },
    'mob-equip-speed-name': { en: 'The speed', no: 'Farten' },
    'mob-equip-speed-desc': {
      en: 'meister speed bag. wall-mounted on wood. rhythm is violence made precise. you don\u0027t hit it. you tune into it.',
      no: 'meister speed bag. veggmontert på tre. rytme er vold gjort presist. du slår den ikke. du lytter til den.'
    },
    'mob-equip-wall-name': { en: 'The wall', no: 'Veggen' },
    'mob-equip-wall-desc': {
      en: 'Fighter wallbag. Wall-mounted uppercuts in the dark. When the heavy bag teaches power, the wall teaches angles. Close range. Personal.',
      no: 'Fighter veggbag. Veggmonterte uppercuts i mørket. Når den tunge sekken lærer kraft, lærer veggen vinkler. Nærdistanse. Personlig.'
    },

    // Boxing mobile statement
    'mob-boxing-statement-1': {
      en: 'Boxing is meditation with consequences.',
      no: 'Boksing er meditasjon med konsekvenser.'
    },
    'mob-boxing-statement-2': {
      en: 'one room. blue mats. bags that don\u0027t care about your day. two dogs watching from the corner. this is not a fitness center. this is where you remember what discipline feels like.',
      no: 'ett rom. blå matter. sekker som ikke bryr seg om dagen din. to hunder som ser på fra hjørnet. dette er ikke et treningssenter. dette er dit du går for å huske hva disiplin føles som.'
    },

    // Boxing mobile walls
    'mob-wall-1-name': { en: 'show up', no: 'møt opp' },
    'mob-wall-1-desc': {
      en: 'the hardest round is the one before you start. open the door. that is the workout.',
      no: 'den tyngste runden er den før du begynner. åpne døra. det er økta.'
    },
    'mob-wall-3-name': { en: 'no shortcuts', no: 'ingen snarveier' },
    'mob-wall-3-desc': {
      en: 'every rep counts or none of them do. form over speed. patience over ego. always.',
      no: 'hvert rep teller eller ingen av dem gjør det. form over fart. tålmodighet over ego. alltid.'
    },
    'mob-wall-4-name': { en: 'the ring remembers', no: 'ringen husker' },
    'mob-wall-4-desc': {
      en: 'what you do when nobody\u0027s watching is who you are. the room keeps score.',
      no: 'det du gjør når ingen ser på er den du er. rommet holder telling.'
    },

    // Boxing mobile location
    'mob-location-title': { en: 'myre, vesterålen', no: 'myre, vesterålen' },
    'mob-location-body-1': {
      en: 'above the arctic circle. winter is five months of darkness and the gym lights stay on. not a destination. this is where the work lives.',
      no: 'over polarsirkelen. der vinteren er fem måneder mørke og lyset i lokalet alltid er på. dette er ikke en destinasjon. dette er der arbeidet bor.'
    },
    'mob-location-body-2': {
      en: 'nextelite boxing and tagteach. run by nemine steffensen. two dogs on site. they don\u0027t judge your footwork. much.',
      no: 'nextelite boksing og tagteach. drevet av nemine steffensen. to hunder på stedet. de dømmer ikke fotarbeidet ditt. stort sett.'
    },
    'mob-closing-ring': { en: 'the ring remembers.', no: 'ringen husker.' },

    // The-space mobile equipment descriptions
    'mob-space-speed-desc': { en: 'wall-mounted on wood. rhythm is violence made precise.', no: 'veggmontert på tre. rytme er vold gjort presist.' },
    'mob-space-trx-desc': { en: 'suspension training. no machines. just gravity and intent.', no: 'suspensjonstrening. ingen maskiner. bare tyngdekraft og intensjon.' },
    'mob-space-reflex-desc': { en: 'hand-eye coordination. the thing that doesn\'t care how ready you think you are.', no: 'hånd-øye-koordinasjon. tingen som ikke bryr seg om hvor klar du tror du er.' },
    'mob-space-jump-desc': { en: 'jump rope collection. oldest conditioning tool there is. still the best.', no: 'hopptausamling. det eldste kondisjonsverktøy. fortsatt det beste.' },
    'mob-space-wallbag-desc': { en: 'wall-mounted uppercuts. close range. personal.', no: 'veggmonterte uppercuts. nærdistanse. personlig.' },
    'mob-space-location-body': {
      en: 'above the arctic circle. winter is five months of darkness and the gym lights stay on.',
      no: 'over polarsirkelen. der vinteren er fem måneder mørke og lyset i lokalet alltid er på.'
    },
    'mob-space-closing': { en: 'every piece earned its place.', no: 'hvert eneste utstyr fortjente plassen sin.' },

    // Tagteach mobile
    'mob-tagteach-step-1-desc': {
      en: 'the smallest learnable piece. one thing at a time. nothing more.',
      no: 'den minste lærbare delen. én ting om gangen. ikke mer.'
    },
    'mob-tagteach-step-2-desc': {
      en: 'the click lands at the exact moment the behavior is correct. timing is everything.',
      no: 'klikket skjer i nøyaktig det øyeblikket atferden er korrekt. timing er alt.'
    },
    'mob-tagteach-step-3-desc': {
      en: 'the brain connects the click to the action. repeat. the body learns what words cannot teach.',
      no: 'hjernen kobler klikket til handlingen. gjenta. kroppen lærer det ord ikke kan lære bort.'
    },

    // Schedule mobile
    'mob-schedule-statement': {
      en: 'no excuses accepted. no excuses needed.',
      no: 'ingen unnskyldninger akseptert. ingen unnskyldninger trengs.'
    },

    // n3xt3lit3 mobile
    'mob-n3xt3lit3-closing': { en: 'the ring remembers.', no: 'ringen husker.' },

    // Gallery captions (boxing mobile)
    'caption-dummy': { en: 'the dummy', no: 'dukken' },
    'caption-bag': { en: 'the bag', no: 'sekken' },
    'caption-floor': { en: 'the floor', no: 'gulvet' },
    'caption-speed': { en: 'the speed', no: 'farten' },
    'caption-wall': { en: 'the wall', no: 'veggen' },
    'caption-gear': { en: 'the gear', no: 'utstyret' },
    'caption-marker': { en: 'the marker', no: 'markøren' },
    'caption-bridge': { en: 'the bridge', no: 'broen' },
    'caption-focus': { en: 'the focus', no: 'fokuset' },
    'caption-review': { en: 'the review', no: 'gjennomgangen' },
    'caption-command': { en: 'command wall', no: 'kommandoveggen' },
    'caption-trx': { en: 'trx corner', no: 'trx-hjørnet' },
    'caption-reflex-stick': { en: 'reflex stick', no: 'refleksstav' },
    'caption-view': { en: 'the view', no: 'utsikten' },
    'caption-space': { en: 'the space', no: 'lokalet' },
    'caption-kriger': { en: 'kriger', no: 'kriger' },
    'caption-morning': { en: 'morning light', no: 'morgenlys' },

    // Back link
    'back': { en: '\u2190 BACK', no: '\u2190 TILBAKE' }
  };

  // ═══════════════════════════════════════
  // LANGUAGE DETECTION
  // ═══════════════════════════════════════
  function detectLanguage() {
    // 1. Check URL parameter
    var params = new URLSearchParams(window.location.search);
    var urlLang = params.get('lang');
    if (urlLang === 'no' || urlLang === 'en') {
      localStorage.setItem('nextelite-lang', urlLang);
      // Clean URL without reload
      if (window.history && window.history.replaceState) {
        var cleanUrl = window.location.pathname + window.location.hash;
        window.history.replaceState({}, '', cleanUrl);
      }
      return urlLang;
    }

    // 2. Check localStorage
    var stored = localStorage.getItem('nextelite-lang');
    if (stored === 'no' || stored === 'en') {
      return stored;
    }

    // 3. Default to Norwegian
    return 'no';
  }

  // ═══════════════════════════════════════
  // APPLY TRANSLATIONS
  // ═══════════════════════════════════════
  function applyLanguage(lang) {
    // Update html lang attribute
    document.documentElement.lang = lang === 'no' ? 'no' : 'en';

    // Find all elements with data-i18n
    var elements = document.querySelectorAll('[data-i18n]');
    elements.forEach(function(el) {
      var key = el.getAttribute('data-i18n');
      if (translations[key] && translations[key][lang]) {
        el.textContent = translations[key][lang];
      }
    });

    // Find all elements with data-i18n-html (for HTML content like arrows)
    var htmlElements = document.querySelectorAll('[data-i18n-html]');
    htmlElements.forEach(function(el) {
      var key = el.getAttribute('data-i18n-html');
      if (translations[key] && translations[key][lang]) {
        el.innerHTML = translations[key][lang];
      }
    });

    // Update toggle buttons
    var langBtns = document.querySelectorAll('[data-lang-btn]');
    langBtns.forEach(function(btn) {
      btn.classList.remove('active');
      if (btn.getAttribute('data-lang-btn') === lang) {
        btn.classList.add('active');
      }
    });

    // Save to localStorage
    localStorage.setItem('nextelite-lang', lang);
  }

  // ═══════════════════════════════════════
  // TOGGLE SETUP
  // ═══════════════════════════════════════
  function setupToggle() {
    var langBtns = document.querySelectorAll('[data-lang-btn]');
    langBtns.forEach(function(btn) {
      btn.addEventListener('click', function() {
        var lang = btn.getAttribute('data-lang-btn');
        applyLanguage(lang);
      });
    });
  }

  // ═══════════════════════════════════════
  // INIT
  // ═══════════════════════════════════════
  var currentLang = detectLanguage();

  // Apply on DOM ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
      applyLanguage(currentLang);
      setupToggle();
    });
  } else {
    applyLanguage(currentLang);
    setupToggle();
  }

  // Expose for external use
  window.nexteliteLang = {
    get: function() { return localStorage.getItem('nextelite-lang') || 'no'; },
    set: applyLanguage
  };

  // the ring speaks every language. the work is universal.
  // l1ft0ff — bokmål er ikke SMS. æøå eller ingenting.
  console.log('%c lang: ' + currentLang + ' ', 'color: #888; font-size: 10px;');
})();
