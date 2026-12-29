// Deterministic client-state tests; no packages, network or real YouTube playback.
// Run: node tools/test-apex-playback.js
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../assets/blog.js'), 'utf8');
const template = fs.readFileSync(path.join(__dirname, '../templates/apex-card.html'), 'utf8');
const playbook = fs.readFileSync(path.join(__dirname, '../xrp-playbook/index.html'), 'utf8');

function fixture() {
  let document;
  class Element {
    constructor(tag, classes = '') {
      this.tagName = tag.toUpperCase();
      this.children = [];
      this.attributes = {};
      this.events = {};
      this.hidden = false;
      this.disabled = false;
      this.clientWidth = 640;
      this.textContent = '';
      this.className = classes;
      const names = new Set(classes.split(' ').filter(Boolean));
      this.classList = {
        add: name => names.add(name), remove: name => names.delete(name),
        contains: name => names.has(name),
        toggle: (name, on) => on ? names.add(name) : names.delete(name)
      };
      this.style = { setProperty() {} };
    }
    appendChild(child) { child.remove(); this.children.push(child); child.parentElement = this; return child; }
    remove() {
      if (this.parentElement) this.parentElement.children = this.parentElement.children.filter(child => child !== this);
      this.parentElement = null;
    }
    setAttribute(name, value) { this.attributes[name] = String(value); }
    getAttribute(name) { return this.attributes[name] ?? null; }
    removeAttribute(name) { delete this.attributes[name]; }
    addEventListener(name, listener) { (this.events[name] ||= []).push(listener); }
    fire(name, event = {}) { (this.events[name] || []).forEach(listener => listener(event)); }
    focus() { document.activeElement = this; }
    click() { if (!this.disabled) { this.focus(); this.fire('click'); } }
    querySelector(selector) {
      for (const child of this.children) {
        if (selector[0] === '.' && child.classList.contains(selector.slice(1))) return child;
        const found = child.querySelector(selector);
        if (found) return found;
      }
      return null;
    }
    closest(selector) {
      return this.classList.contains(selector.slice(1)) ? this : this.parentElement?.closest(selector);
    }
  }

  const card = new Element('aside', 'affiliate-feature');
  const toggle = card.appendChild(new Element('button', 'apex-expand'));
  toggle.setAttribute('aria-expanded', 'false');
  const details = card.appendChild(new Element('div'));
  details.hidden = true;
  const stage = details.appendChild(new Element('div', 'apex-video'));
  const langBtns = ['no', 'en'].map(lang => {
    const button = new Element('button');
    button.setAttribute('data-lang-btn', lang);
    return button;
  });
  document = {
    head: new Element('head'), body: new Element('body'), documentElement: new Element('html'),
    activeElement: null, createElement: tag => new Element(tag),
    querySelector: selector => selector === '.apex-expand' ? toggle : null,
    querySelectorAll: selector => selector === '[data-lang-btn]' ? langBtns : [],
    getElementById: id => id === 'apex-details' ? details : null
  };
  document.body.setAttribute('data-lang', 'no');
  const window = {
    location: { protocol: 'https:', origin: 'https://nextelite.no' },
    addEventListener() {}, scrollTo() {},
    matchMedia: () => ({ matches: false }),
    setTimeout: () => 0,
    clearTimeout() {}
  };
  vm.runInNewContext(source, {
    window, document, Promise,
    IntersectionObserver: function () { this.observe = this.unobserve = () => {}; }
  });
  return {
    window, document, card, toggle, details, stage, langBtns,
    iframe: () => stage.children.find(child => child.tagName === 'IFRAME') || null,
    state: () => stage.getAttribute('data-apex-playback'),
    close: () => card.children.find(child => child.className === 'apex-video-close')
  };
}

const tests = [];
function test(name, run) { tests.push({ name, run }); }

test('expanding the card injects a non-autoplay YouTube iframe', () => {
  const f = fixture();
  f.toggle.click();
  const frame = f.iframe();
  assert.equal(f.details.hidden, false);
  assert.equal(f.toggle.getAttribute('aria-expanded'), 'true');
  assert.ok(frame);
  assert.equal(f.state(), 'ready');
  assert.match(frame.src, /youtube-nocookie\.com\/embed\/gMKWIcmWru0/);
  assert.match(frame.src, /playsinline=1/);
  assert.match(frame.src, /rel=0/);
  assert.doesNotMatch(frame.src, /autoplay=1/);
  assert.equal(frame.allow.includes('autoplay'), false);
  assert.equal(f.document.head.children.length, 0);
  assert.match(f.close().innerHTML, /Lukk ×/);
  assert.match(f.close().innerHTML, /Close ×/);
});

test('the collapsed card does not load a player before expand', () => {
  const f = fixture();
  assert.equal(f.details.hidden, true);
  assert.equal(f.iframe(), null);
  assert.equal(f.toggle.getAttribute('aria-expanded'), 'false');
});

test('close, Escape, and repeated open/close unload the iframe', () => {
  const f = fixture();
  f.toggle.click();
  assert.ok(f.iframe());
  f.close().click();
  assert.equal(f.details.hidden, true);
  assert.equal(f.iframe(), null);
  assert.equal(f.toggle.getAttribute('aria-expanded'), 'false');
  assert.equal(f.document.activeElement, f.toggle);
  for (let i = 0; i < 3; i++) {
    f.toggle.click();
    assert.ok(f.iframe());
    assert.doesNotMatch(f.iframe().src, /autoplay=1/);
    f.card.fire('keydown', { key: 'Escape' });
    assert.equal(f.iframe(), null);
    assert.equal(f.details.hidden, true);
  }
});

test('language switching still updates the page and the shared template stays bilingual', () => {
  const f = fixture();
  f.toggle.click();
  f.langBtns[1].click();
  assert.equal(f.document.body.getAttribute('data-lang'), 'en');
  assert.equal(f.document.documentElement.lang, 'en');
  assert.equal(f.langBtns[1].classList.contains('active'), true);
  f.langBtns[0].click();
  assert.equal(f.document.body.getAttribute('data-lang'), 'no');
  assert.match(template, /<div class="apex-video"/);
  assert.match(template, /<button class="apex-expand" type="button"/);
  assert.match(template, /7516856c25c7465d9803f74c4ad4f589/);
  assert.doesNotMatch(template, /apex-video-cover/);
  assert.doesNotMatch(template, /apex-video-gMKWIcmWru0/);
  assert.doesNotMatch(template, /Avspillingen startet ikke/);
  assert.doesNotMatch(template, /Åpne på YouTube/);
  assert.doesNotMatch(template, /data-apex-video-feedback/);
  assert.doesNotMatch(source, /Avspillingen startet ikke/);
  assert.doesNotMatch(source, /Åpne på YouTube/);
  assert.doesNotMatch(source, /iframe_api/);
  assert.doesNotMatch(source, /autoplay=1/);
  assert.match(source, /playsinline=1&rel=0/);
});

test('the playbook Apex card stays open with a lazy native embed and no close control', () => {
  assert.match(playbook, /<div class="apex-card-header">/);
  assert.match(playbook, /<h2 id="apex-title"><span class="affiliate-feature-name">Apex<\/span><span class="affiliate-feature-category">Crypto Community<\/span><\/h2>/);
  assert.match(playbook, /class="apex-skool-mark"[^>]*aria-label="APEX on Skool"/);
  assert.match(playbook, /class="apex-skool-mark"[^>]*data-umami-event="playbook-apex"/);
  assert.match(playbook, /fill="var\(--ps-icon-skool-s, #1b36a8\)"/);
  assert.match(playbook, /fill="var\(--ps-icon-skool-k, #e13521\)"/);
  assert.match(playbook, /src="https:\/\/www\.youtube-nocookie\.com\/embed\/gMKWIcmWru0\?playsinline=1&amp;rel=0"/);
  assert.match(playbook, /loading="lazy"/);
  assert.doesNotMatch(playbook, /autoplay=1/);
  assert.doesNotMatch(playbook, /apex-expand/);
  assert.doesNotMatch(playbook, /apex-video-close/);
  assert.doesNotMatch(playbook, /Close ×/);
  assert.doesNotMatch(playbook, /Lukk ×/);
  assert.doesNotMatch(playbook, /id="apex-details" hidden/);
  assert.match(playbook, /documentation\. your cheat sheet\./);
  assert.doesNotMatch(playbook, /dokumentasjon\. fasiten din\./);
  assert.match(playbook, /copy my homework/);
  assert.doesNotMatch(playbook, /kopier leksa mi/);
  assert.match(playbook, /I did the research so you don't have to/);
  assert.doesNotMatch(playbook, /Jeg gjorde researchen/);
  assert.match(playbook, /rel="noopener sponsored" data-umami-event="playbook-apex"/);
  assert.match(playbook, /<span class="l-en" lang="en">Skool<\/span>/);
  assert.doesNotMatch(playbook, /Skool ↗/);
  assert.doesNotMatch(playbook, /↗/);
});

(async () => {
  for (const { name, run } of tests) {
    await run();
    console.log('PASS ' + name);
  }
  console.log(`${tests.length} deterministic state tests passed. Real browser/YouTube playback is not covered.`);
})().catch(error => { console.error(error); process.exitCode = 1; });
