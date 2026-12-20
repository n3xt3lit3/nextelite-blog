// Hostname-guard and Markdown-export tests for the preview notes widget.
// Run: node tools/test-preview-notes.js
'use strict';

const assert = require('node:assert/strict');
const notes = require('../assets/preview-notes.js');

function test(name, fn) {
  fn();
  console.log('PASS ' + name);
}

test('hostname guard is false for production hosts, including case and trailing-dot variants', () => {
  const blocked = [
    'nextelite.no',
    'www.nextelite.no',
    'NEXTELITE.NO',
    'WWW.NEXTELITE.NO',
    'NextElite.No',
    'www.Nextelite.NO',
    'nextelite.no.',
    'www.nextelite.no.',
    'NEXTELITE.NO.',
    'WWW.NEXTELITE.NO.',
    ' nextelite.no ',
    'www.nextelite.no..'
  ];
  blocked.forEach((host) => {
    assert.equal(notes.isPreviewHostname(host), false, host);
    assert.equal(notes.shouldMountPreviewNotes(host), false, host);
  });
});

test('hostname guard is true for Vercel preview hosts and localhost', () => {
  const allowed = [
    'nextelite-blog.vercel.app',
    'nextelite-blog-git-preview-team.vercel.app',
    'foo.vercel.app',
    'localhost',
    'LOCALHOST',
    'localhost.',
    '127.0.0.1'
  ];
  allowed.forEach((host) => {
    assert.equal(notes.isPreviewHostname(host), true, host);
    assert.equal(notes.shouldMountPreviewNotes(host), true, host);
  });
});

test('production build/env blocks mounting even on a preview hostname', () => {
  assert.equal(notes.shouldMountPreviewNotes('localhost', 'production'), false);
  assert.equal(notes.shouldMountPreviewNotes('foo.vercel.app', 'PRODUCTION'), false);
  assert.equal(notes.shouldMountPreviewNotes('localhost', 'preview'), true);
  assert.equal(notes.shouldMountPreviewNotes('nextelite.no', 'preview'), false);
});

test('Markdown export includes exact URL, category, timestamp, and note text', () => {
  const markdown = notes.formatMarkdown([
    {
      id: '1',
      url: 'http://localhost:8000/pakken-kom.html?preview=1',
      pathname: '/pakken-kom.html',
      note: 'Heading wraps on mobile',
      category: 'Copy',
      createdAt: '2026-12-19T18:16:00.000Z'
    },
    {
      id: '2',
      url: 'https://nextelite-blog-git-notes.vercel.app/arkiv/',
      pathname: '/arkiv/',
      note: 'Rail overlaps the title',
      category: 'Design',
      createdAt: '2026-12-19T18:17:00.000Z'
    }
  ]);
  assert.match(markdown, /^# Preview notes\n/);
  assert.match(markdown, /## 1\. Copy/);
  assert.match(markdown, /Timestamp: 2026-12-19T18:16:00\.000Z/);
  assert.match(markdown, /Path: \/pakken-kom\.html/);
  assert.match(markdown, /URL: http:\/\/localhost:8000\/pakken-kom\.html\?preview=1/);
  assert.match(markdown, /Note: Heading wraps on mobile/);
  assert.match(markdown, /## 2\. Design/);
  assert.match(markdown, /URL: https:\/\/nextelite-blog-git-notes\.vercel\.app\/arkiv\//);
  assert.match(markdown, /Note: Rail overlaps the title/);
});

console.log('4 preview-notes tests passed.');
