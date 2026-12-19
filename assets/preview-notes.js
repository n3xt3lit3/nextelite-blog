// Preview-only notes widget for nextelite.no.
// Mounts only off production hosts. Notes stay in localStorage.
// No cookies, no network, no analytics events.
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module.exports) {
    module.exports = api;
  }
  if (root) root.NextelitePreviewNotes = api;
  if (typeof window !== 'undefined' && window.document && window.location) {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', function () { api.mount(); });
    } else {
      api.mount();
    }
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var STORAGE_KEY = 'nextelite_preview_notes_v1';
  var CATEGORIES = ['Copy', 'Design', 'Bug', 'Idea'];
  var PRODUCTION_HOSTS = {
    'nextelite.no': true,
    'www.nextelite.no': true
  };

  function normalizeHostname(hostname) {
    return String(hostname == null ? '' : hostname)
      .trim()
      .toLowerCase()
      .replace(/\.+$/, '');
  }

  function isProductionHostname(hostname) {
    return !!PRODUCTION_HOSTS[normalizeHostname(hostname)];
  }

  // Hostname guard: false on production hosts, true on preview/local hosts.
  function isPreviewHostname(hostname) {
    var host = normalizeHostname(hostname);
    if (!host) return false;
    return !isProductionHostname(host);
  }

  function readBuildEnv(explicitEnv) {
    if (explicitEnv != null && String(explicitEnv).trim() !== '') {
      return String(explicitEnv).trim().toLowerCase();
    }
    if (typeof window === 'undefined') return '';
    if (window.VERCEL_ENV) return String(window.VERCEL_ENV).trim().toLowerCase();
    if (window.__NEXTELITE_ENV) return String(window.__NEXTELITE_ENV).trim().toLowerCase();
    var meta = window.document && document.querySelector('meta[name="nextelite-preview-env"]');
    if (meta && meta.getAttribute('content')) {
      return String(meta.getAttribute('content')).trim().toLowerCase();
    }
    return '';
  }

  // Dual gate: a production build/env never mounts, and production hostnames never mount.
  function shouldMountPreviewNotes(hostname, env) {
    var resolvedEnv = readBuildEnv(env);
    if (resolvedEnv === 'production') return false;
    return isPreviewHostname(hostname);
  }

  function formatMarkdown(notes) {
    var list = Array.isArray(notes) ? notes.slice() : [];
    var lines = ['# Preview notes', ''];
    if (!list.length) {
      lines.push('_No notes saved._', '');
      return lines.join('\n');
    }
    list.forEach(function (note, index) {
      var category = note.category ? String(note.category) : 'Uncategorized';
      lines.push('## ' + (index + 1) + '. ' + category);
      lines.push('');
      lines.push('- Timestamp: ' + (note.createdAt || ''));
      lines.push('- Path: ' + (note.pathname || ''));
      lines.push('- URL: ' + (note.url || ''));
      lines.push('- Note: ' + (note.note || ''));
      lines.push('');
    });
    return lines.join('\n');
  }

  function loadNotes(storage) {
    var store = storage || (typeof localStorage !== 'undefined' ? localStorage : null);
    if (!store) return [];
    try {
      var raw = store.getItem(STORAGE_KEY);
      if (!raw) return [];
      var parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (err) {
      return [];
    }
  }

  function saveNotes(notes, storage) {
    var store = storage || (typeof localStorage !== 'undefined' ? localStorage : null);
    if (!store) return;
    store.setItem(STORAGE_KEY, JSON.stringify(notes));
  }

  function makeId() {
    if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID();
    return 'note-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
  }

  function createNote(text, category, loc) {
    var locationLike = loc || window.location;
    return {
      id: makeId(),
      url: String(locationLike.href || ''),
      pathname: String(locationLike.pathname || ''),
      note: String(text || '').trim(),
      category: category || '',
      createdAt: new Date().toISOString()
    };
  }

  function el(tag, className, attrs) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        if (key === 'text') node.textContent = attrs[key];
        else node.setAttribute(key, attrs[key]);
      });
    }
    return node;
  }

  function mount() {
    if (typeof window === 'undefined' || !window.document) return false;
    if (!shouldMountPreviewNotes(window.location.hostname)) return false;
    if (document.getElementById('preview-notes-root')) return true;

    var notes = loadNotes();
    var selectedCategory = '';
    var clearArmed = false;
    var copyTimer = null;
    var lastFocus = null;

    var root = el('div', 'preview-notes', { id: 'preview-notes-root' });
    var pill = el('button', 'preview-notes__pill', {
      type: 'button',
      'aria-expanded': 'false',
      'aria-controls': 'preview-notes-panel',
      'aria-haspopup': 'dialog'
    });
    var pillLabel = el('span', 'preview-notes__pill-label', { text: 'Preview Note' });
    var badge = el('span', 'preview-notes__badge', { text: '0', 'aria-hidden': 'true' });
    pill.appendChild(pillLabel);
    pill.appendChild(badge);

    var panel = el('div', 'preview-notes__panel', {
      id: 'preview-notes-panel',
      role: 'dialog',
      'aria-modal': 'true',
      'aria-labelledby': 'preview-notes-title',
      hidden: ''
    });

    var header = el('div', 'preview-notes__header');
    var title = el('h2', 'preview-notes__title', { id: 'preview-notes-title', text: 'Preview notes' });
    var closeBtn = el('button', 'preview-notes__close', { type: 'button', 'aria-label': 'Close preview notes', text: 'Close' });
    header.appendChild(title);
    header.appendChild(closeBtn);

    var urlLabel = el('p', 'preview-notes__url-label', { text: 'Current URL' });
    var urlValue = el('p', 'preview-notes__url', { id: 'preview-notes-url' });

    var catGroup = el('div', 'preview-notes__cats', { role: 'group', 'aria-label': 'Note category' });
    CATEGORIES.forEach(function (name) {
      var btn = el('button', 'preview-notes__cat', {
        type: 'button',
        'data-category': name,
        'aria-pressed': 'false',
        text: name
      });
      catGroup.appendChild(btn);
    });

    var fieldLabel = el('label', 'preview-notes__field-label', { for: 'preview-notes-input', text: 'Note' });
    var textarea = el('textarea', 'preview-notes__input', {
      id: 'preview-notes-input',
      rows: '3',
      maxlength: '500',
      placeholder: 'Short note for this page'
    });
    var saveBtn = el('button', 'preview-notes__save', { type: 'button', text: 'Save note' });

    var list = el('ol', 'preview-notes__list', { 'aria-label': 'Saved notes' });
    var empty = el('p', 'preview-notes__empty', { text: 'No notes yet.' });

    var footer = el('div', 'preview-notes__footer');
    var copyBtn = el('button', 'preview-notes__action', { type: 'button', text: 'Copy Markdown' });
    var downloadBtn = el('button', 'preview-notes__action', { type: 'button', text: 'Download .md' });
    var clearBtn = el('button', 'preview-notes__action preview-notes__action--danger', { type: 'button', text: 'Clear all' });
    var status = el('p', 'preview-notes__status', { role: 'status', 'aria-live': 'polite' });
    footer.appendChild(copyBtn);
    footer.appendChild(downloadBtn);
    footer.appendChild(clearBtn);

    panel.appendChild(header);
    panel.appendChild(urlLabel);
    panel.appendChild(urlValue);
    panel.appendChild(catGroup);
    panel.appendChild(fieldLabel);
    panel.appendChild(textarea);
    panel.appendChild(saveBtn);
    panel.appendChild(list);
    panel.appendChild(empty);
    panel.appendChild(footer);
    panel.appendChild(status);

    root.appendChild(pill);
    root.appendChild(panel);
    document.body.appendChild(root);

    function persist() {
      saveNotes(notes);
      badge.textContent = String(notes.length);
      pill.setAttribute('aria-label', 'Preview Note, ' + notes.length + ' saved');
    }

    function refreshUrl() {
      var href = window.location.href;
      urlValue.textContent = href;
      urlValue.setAttribute('title', href);
    }

    function renderList() {
      list.textContent = '';
      empty.hidden = notes.length > 0;
      notes.forEach(function (item) {
        var li = el('li', 'preview-notes__item');
        var meta = el('p', 'preview-notes__meta');
        meta.textContent = item.createdAt + (item.category ? ' · ' + item.category : '');
        var path = el('a', 'preview-notes__path', {
          href: item.url,
          title: item.url,
          text: item.pathname || item.url
        });
        var full = el('p', 'preview-notes__item-url', { title: item.url, text: item.url });
        var body = el('p', 'preview-notes__item-note', { text: item.note });
        var del = el('button', 'preview-notes__delete', {
          type: 'button',
          'aria-label': 'Delete note',
          text: 'Delete'
        });
        del.addEventListener('click', function () {
          notes = notes.filter(function (n) { return n.id !== item.id; });
          persist();
          renderList();
        });
        li.appendChild(meta);
        li.appendChild(path);
        li.appendChild(full);
        li.appendChild(body);
        li.appendChild(del);
        list.appendChild(li);
      });
    }

    function setOpen(open) {
      panel.hidden = !open;
      pill.setAttribute('aria-expanded', open ? 'true' : 'false');
      root.classList.toggle('is-open', open);
      if (open) {
        lastFocus = document.activeElement;
        refreshUrl();
        textarea.focus();
      } else if (lastFocus && lastFocus.focus) {
        lastFocus.focus();
      }
    }

    function saveCurrent() {
      var text = textarea.value.trim();
      if (!text) {
        status.textContent = 'Write a note first.';
        textarea.focus();
        return;
      }
      notes.unshift(createNote(text, selectedCategory));
      persist();
      renderList();
      textarea.value = '';
      status.textContent = 'Saved.';
    }

    function disarmClear() {
      clearArmed = false;
      clearBtn.textContent = 'Clear all';
    }

    pill.addEventListener('click', function () {
      setOpen(panel.hidden);
    });
    closeBtn.addEventListener('click', function () { setOpen(false); });

    catGroup.addEventListener('click', function (event) {
      var btn = event.target.closest('[data-category]');
      if (!btn) return;
      var name = btn.getAttribute('data-category');
      selectedCategory = selectedCategory === name ? '' : name;
      Array.prototype.forEach.call(catGroup.querySelectorAll('[data-category]'), function (elBtn) {
        var on = elBtn.getAttribute('data-category') === selectedCategory;
        elBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
        elBtn.classList.toggle('is-selected', on);
      });
    });

    saveBtn.addEventListener('click', saveCurrent);
    textarea.addEventListener('keydown', function (event) {
      if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
        event.preventDefault();
        saveCurrent();
      }
    });

    copyBtn.addEventListener('click', function () {
      var md = formatMarkdown(notes);
      function done() {
        copyBtn.textContent = 'Copied!';
        status.textContent = 'Copied!';
        window.clearTimeout(copyTimer);
        copyTimer = window.setTimeout(function () {
          copyBtn.textContent = 'Copy Markdown';
        }, 1600);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(md).then(done).catch(function () {
          status.textContent = 'Copy failed.';
        });
      } else {
        var helper = el('textarea', 'preview-notes__clipboard');
        helper.value = md;
        document.body.appendChild(helper);
        helper.select();
        try { document.execCommand('copy'); done(); } catch (err) { status.textContent = 'Copy failed.'; }
        helper.remove();
      }
    });

    downloadBtn.addEventListener('click', function () {
      var blob = new Blob([formatMarkdown(notes)], { type: 'text/markdown;charset=utf-8' });
      var href = URL.createObjectURL(blob);
      var a = el('a', '', { href: href, download: 'nextelite-preview-notes.md' });
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(href);
      status.textContent = 'Downloaded.';
    });

    clearBtn.addEventListener('click', function () {
      if (!clearArmed) {
        clearArmed = true;
        clearBtn.textContent = 'Click again to clear';
        status.textContent = 'Click Clear all again to confirm.';
        return;
      }
      notes = [];
      persist();
      renderList();
      disarmClear();
      status.textContent = 'All notes cleared.';
    });

    document.addEventListener('keydown', function (event) {
      if (panel.hidden) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        setOpen(false);
        disarmClear();
        return;
      }
      if (event.key !== 'Tab') return;
      var focusable = Array.prototype.filter.call(
        panel.querySelectorAll('button, textarea, a[href]'),
        function (node) { return !node.disabled && node.offsetParent !== null; }
      );
      if (!focusable.length) return;
      var first = focusable[0];
      var last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });

    persist();
    renderList();
    refreshUrl();
    return true;
  }

  return {
    STORAGE_KEY: STORAGE_KEY,
    CATEGORIES: CATEGORIES,
    normalizeHostname: normalizeHostname,
    isProductionHostname: isProductionHostname,
    isPreviewHostname: isPreviewHostname,
    shouldMountPreviewNotes: shouldMountPreviewNotes,
    formatMarkdown: formatMarkdown,
    loadNotes: loadNotes,
    saveNotes: saveNotes,
    createNote: createNote,
    mount: mount
  };
});
