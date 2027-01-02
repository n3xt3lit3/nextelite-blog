#!/usr/bin/env python3
"""verify-build.py — beviser URL- og innholds-bevaring etter build.py.

Kjør: python3 tools/verify-build.py   (ren Python 3 stdlib)

Sjekker (Krav 7 / dvl:// catch):
  (a) alle dagens .html-stier finnes (flate poster + passthrough-seksjoner)
  (b) tekst-innhold per post bevart — normalisert diff mot de originale
      JS-innholdsarrayene (git show main:...) OG mot content/posts/*.md
  (c) canonical / og:url / JSON-LD korrekt per side
      (selv-canonical, BlogPosting på alle poster)
  (d) sitemap.xml komplett inkl. boxing/ og medlemskap/
  (e) feed.xml er well-formed XML med riktig antall items
  (h) footer uten redundante tekstlenker, og ingen rå nettleser-blå lenker

Exit 0 = alle PASS. Exit 1 = minst én FAIL.
"""

import hashlib
import html as htmllib
import json
import os
import re
import runpy
import subprocess
import sys

PLAYBOOK_PROMO_PILL = (
    '<span class="promo-pill">'
    '<span class="l-no" lang="no">krypto</span>'
    '<span class="l-en" lang="en">crypto</span>'
    '</span>'
)

# Enkelte homebrew-Python-bygg har ødelagt pyexpat (dylib-mismatch).
# XML-sjekkene (d)+(e) krever expat — fall tilbake til system-Python.
try:
    import xml.parsers.expat  # noqa: F401
except ImportError:
    if os.environ.get("VERIFY_REEXEC") != "1" and os.path.exists("/usr/bin/python3"):
        os.environ["VERIFY_REEXEC"] = "1"
        os.execv("/usr/bin/python3", ["/usr/bin/python3"] + sys.argv)
    sys.exit("pyexpat mangler og ingen fallback-Python funnet")

import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://nextelite.no"

failures = []
passes = 0


def check(ok, label, detail=""):
    global passes
    if ok:
        passes += 1
        print(f"  PASS  {label}")
    else:
        failures.append(label)
        print(f"  FAIL  {label}" + (f" — {detail}" if detail else ""))


def read(relpath):
    with open(os.path.join(ROOT, relpath), encoding="utf-8") as f:
        return f.read()


# draft: true frontmatter — speiler build.py-gaten (d981427):
# `str(p.get("draft", "")).strip().lower() in ("true", "yes", "1")`.
# Frontmatter er alltid i toppen, så les kun de første 2 KB.
_DRAFT_RE = re.compile(r"^draft:\s*(true|yes|1)\s*$",
                       re.MULTILINE | re.IGNORECASE)


def _is_draft(path):
    with open(path, encoding="utf-8") as fh:
        return bool(_DRAFT_RE.search(fh.read(2000)))


# ── normalisering ──────────────────────────────

def js_unescape(s):
    """JS-string-literal → tekst. Målrettet: \\uXXXX, \\', \\", \\\\, \\/."""
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)
    return (s.replace("\\'", "'").replace('\\"', '"')
            .replace("\\/", "/").replace("\\\\", "\\"))


def strip_tags(s):
    """Fjern KUN ekte HTML-tagger — '<333' overlever."""
    return re.sub(r"</?[a-zA-Z][^>]*>", "", s)


def norm(s):
    """Normalisert tekst for innholds-diff: uten tagger/entiteter, kollapset."""
    s = strip_tags(s)
    s = htmllib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def extract_js_strings(src):
    """Alle no:/en:/alt_no:/alt_en:/caption_*-tekstverdier fra et JS-array-slice.

    index.html bruker enkle anførselstegn, forste-kamp.html doble — begge
    fanges. Nestede {no: ..., en: ...} i alt/caption-dicts fanges av samme
    mønster.
    """
    out = []
    pattern = (r'\b(?:no|en|alt_no|alt_en|caption_no|caption_en)\s*:\s*'
               r'("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')')
    for m in re.finditer(pattern, src):
        out.append(js_unescape(m.group(1)[1:-1]))
    return [s for s in out if s.strip()]


def slice_array(src, marker):
    start = src.find(marker)
    if start < 0:
        return None
    open_idx = src.find("[", start)
    end_idx = src.find("\n];", open_idx)
    if end_idx < 0:
        return None
    return src[open_idx:end_idx + 2]


def git_show(ref_path):
    r = subprocess.run(["git", "show", ref_path], cwd=ROOT,
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


# ── (a) URL-stier ──────────────────────────────

print("(a) Dagens URL-stier finnes som filer")
for relpath in [
    "index.html", "forste-kamp.html", "pakken-kom.html", "fotball.html",
    "boxing/index.html", "medlemskap/index.html",
    "CNAME", "robots.txt", "sitemap.xml", "feed.xml",
    "lang.js", "lang-toggle.css",
    "arkiv/index.html", "arkiv/2026.html",
    "links/index.html", "links/links.css", "img/links-avatar.jpg",
    "img/baklengs-nyksund.jpg",
    "img/xrp-playbook-tile.jpg", "img/xrp-playbook-hero.jpg", "img/share-cards/xrp-playbook-og.jpg",
    "xrp-playbook/index.html", "xrp-playbook/xrp-playbook.css", "data/xrp-playbook.json",
    "challenges/index.html", "challenges/challenges.css", "assets/highlighter-marks.css",
    "img/leo-hero-16x9-glass.png", "img/leo-hero-16x9-glass-clean.png",
    "img/challenges-hero-mural-v8.jpg",
    "img/meme-kevin-hart-excuse-me.png",
    "img/meme-frodo-not-today.png", "img/myizDz0c5XA-hqdefault.jpg",
    "img/wHx51zMqmcg-hqdefault.jpg", "img/nextelite-logo-square.jpg",
    "img/leo-square-glass-text.png",
]:
    check(os.path.exists(os.path.join(ROOT, relpath)), f"finnes: /{relpath}")
for d in ["img", "fonts", "share-cards"]:
    check(os.path.isdir(os.path.join(ROOT, d)), f"katalog: /{d}/")

# ── (b) innholds-bevaring ──────────────────────

print("(b) Tekst-innhold per post bevart (normalisert diff)")

PAGES = {
    "forste-kamp": read("forste-kamp.html"),
    "fotball": read("fotball.html"),
    "pakken-kom": read("pakken-kom.html"),
    "index": read("index.html"),
}
# Include every published post, not only the original migration pages.
POSTS_DIR = os.path.join(ROOT, "content", "posts")
for fname in sorted(os.listdir(POSTS_DIR)):
    if not fname.endswith(".md"):
        continue
    post_path = os.path.join(POSTS_DIR, fname)
    if _is_draft(post_path):
        continue
    with open(post_path, encoding="utf-8") as post_file:
        slug = re.search(r"^slug: (.+)$", post_file.read(), re.M).group(1)
    PAGES[slug] = read(f"{slug}.html")

NORM_PAGES = {k: norm(v) for k, v in PAGES.items()}
RAW_COLLAPSED = {k: re.sub(r"\s+", " ", htmllib.unescape(v)) for k, v in PAGES.items()}


def content_preserved(strings, page_key, label):
    # anti-vacuous-guard (§4.1.7): 0 ekstraherte strenger er en FAIL i
    # ekstraksjonen, aldri et bevis på bevaring.
    if len(strings) < 10:
        check(False, f"{label}: ekstraksjon ga kun {len(strings)} strenger",
              "kildemønsteret matcher ikke — sjekk regex/quote-stil")
        return
    page_text = NORM_PAGES[page_key]
    page_raw = RAW_COLLAPSED[page_key]
    missing = []
    for s in strings:
        n = norm(s)
        if n and n not in page_text and n not in page_raw:
            missing.append(n[:80])
    check(not missing, f"{label}: {len(strings)} strenger bevart i {page_key}.html",
          f"mangler {len(missing)}: {missing[:3]}")


# (b1) mot de originale JS-arrayene på main (migrasjonsbeviset)
old_index = git_show("main:index.html")
old_vega = git_show("main:forste-kamp.html")
legacy = old_index and "postFotballContent" in old_index
if legacy:
    fotball_src = slice_array(old_index, "const postFotballContent =")
    pakken_src = slice_array(old_index, "let blogContent =")
    vega_src = slice_array(old_vega, "const postForsteKampContent =")
    content_preserved(extract_js_strings(fotball_src), "fotball", "main:index.html→fotball")
    content_preserved(extract_js_strings(pakken_src), "pakken-kom", "main:index.html→pakken-kom")
    content_preserved(extract_js_strings(pakken_src), "index", "main:index.html→forside")
    content_preserved(extract_js_strings(vega_src), "forste-kamp", "main:forste-kamp.html")
else:
    print("  SKIP  legacy-arrays ikke på main (post-migrasjon) — bruker kun content/-sjekk")

# (b2) mot content/posts/*.md (varig kontrakt, kjører også i CI)
POSTS_DIR = os.path.join(ROOT, "content", "posts")
for fname in sorted(os.listdir(POSTS_DIR)):
    if not fname.endswith(".md"):
        continue
    if _is_draft(os.path.join(POSTS_DIR, fname)):
        continue
    body = open(os.path.join(POSTS_DIR, fname), encoding="utf-8").read()
    slug = re.search(r"^slug: (.+)$", body, re.M).group(1)
    strings = []
    for block in re.split(r"(?m)(?=^::)", body):
        for m in re.finditer(
                r"^(no|en|alt_no|alt_en|caption_no|caption_en|title_no|title_en|kicker_no|kicker_en): (.+)$",
                block, re.M):
            if block.startswith("::ordered-list\n") and m.group(1) in ("no", "en"):
                strings.extend(json.loads(m.group(2)))
            else:
                strings.append(m.group(2))
    content_preserved(strings, slug, f"content/{fname}")
    check(not re.search(r"^(?:no|en):\s*(?:\d+[.)]|[-*•])\s+", body, re.M),
          f"{slug}: ingen manuelt nummererte listeavsnitt")
    if "::numbered-entry" in body or "::ordered-list" in body:
        page = PAGES[slug]
        check(page.count('class="protocol-entry fade-in"') == body.count("::numbered-entry\n"),
              f"{slug}: alle nummererte produktinnslag rendret")
        check(page.count('<ol class="editorial-list">') == body.count("::ordered-list\n"),
              f"{slug}: nummererte regler bevart som ordnede lister")
        source_lists = re.findall(r"^::ordered-list\nno: (.+)$", body, re.M)
        rendered_lists = re.findall(r'<ol class="editorial-list">(.*?)</ol>', page, re.S)
        check([len(json.loads(items)) for items in source_lists] ==
              [items.count("<li>") for items in rendered_lists],
              f"{slug}: hvert listepunkt bevart i riktig liste")

# (b3) strukturell blokk-bevaring (HIGH-001): substring-sjekken i (b1)/(b2)
# beviser at teksten ikke er BORTE, men ikke at den rendres i riktig
# blokk-struktur. Disse asserts teller renderte blokker mot kildefila.
print("(b3) strukturell blokk-bevaring (block-count per post)")
for fname in sorted(os.listdir(POSTS_DIR)):
    if not fname.endswith(".md"):
        continue
    if _is_draft(os.path.join(POSTS_DIR, fname)):
        continue
    body = open(os.path.join(POSTS_DIR, fname), encoding="utf-8").read()
    slug = re.search(r"^slug: (.+)$", body, re.M).group(1)
    page = read(f"{slug}.html")
    types = re.findall(r"^::(\S+)", body, re.M)
    n_para = types.count("paragraph")
    n_fig = types.count("image") + types.count("video") + types.count("image-pair")
    if re.search(r"^variant: vega$", body, re.M):
        n_fig += 1  # vega: header_image fra frontmatter rendres som egen <figure>
    n_disc = types.count("disclosure")
    got_p = len(re.findall(r"<p[ >]", page))
    got_fig = page.count("<figure")
    got_disc = page.count('<aside class="affiliate-disclosure')
    check(got_p >= n_para,
          f"{slug}: {got_p} <p> >= {n_para} ::paragraph-blokker")
    check(got_fig == n_fig,
          f"{slug}: {got_fig} <figure> == {n_fig} bilde/video-blokker i kilden")
    check(got_disc == n_disc,
          f"{slug}: {got_disc} disclosure-blockquotes == {n_disc} ::disclosure-blokker")

# (b4) Shared editorial renderer: language order, safe text, invalid input.
builder = runpy.run_path(os.path.join(ROOT, "build.py"))
render_editorial = builder["render_editorial_block"]
sample_list = {"type": "ordered-list", "no": '["A & B", "<script>test</script>"]',
               "en": '["C & D", "<b>text</b>"]'}
sample_html = render_editorial(sample_list)
check(sample_html.count("<li>") == 2 and "<script>" not in sample_html and
      "A &amp; B" in sample_html and "&lt;b&gt;text&lt;/b&gt;" in sample_html,
      "ordnede lister bevarer begge språk og escaper tekst")
invalid_lists = [('["one"]', '["one", "two"]'), ('[]', '[]'),
                 ('"text"', '"text"'), ('[1]', '[2]')]
rejected = 0
for no, en in invalid_lists:
    try:
        render_editorial({"type": "ordered-list", "no": no, "en": en})
    except ValueError:
        rejected += 1
check(rejected == len(invalid_lists), "ugyldige eller ulike språklister avvises")
sample_entry = {"type": "numbered-entry", "number": "2", "html": "true",
                "title_no": "<b>Tittel</b>", "title_en": "<b>Title</b>",
                "no": "<em>Tekst</em>", "en": "<em>Text</em>"}
vega_entry = render_editorial(sample_entry, escape_all=True)
check('>02</span>' in vega_entry and "<b>" not in vega_entry and
      "&lt;em&gt;Text&lt;/em&gt;" in vega_entry,
      "nummererte innslag bevarer Vegas tekst-escaping")
for variant, renderer in (("index", "render_index_body"), ("vega", "render_vega_body")):
    sample_post = next(builder["parse_post"](os.path.join(POSTS_DIR, name))
                       for name in sorted(os.listdir(POSTS_DIR)) if name.endswith(".md")
                       and builder["parse_post"](os.path.join(POSTS_DIR, name)).get("variant", "index") == variant)
    sample_post["_blocks"] = [sample_list, sample_entry]
    rendered = builder[renderer](sample_post, sample_post)
    check('<ol class="editorial-list">' in rendered and 'class="protocol-entry fade-in"' in rendered,
          f"{variant}: begge listetyper støttes i post-rendereren")

# Chapter navigation must resolve to unique targets even across separate chapters.
chapter_post = dict(sample_post, variant="index", entry_layout="chapter-index")
chapter_post["_blocks"] = [{"type": "section-label", "no": "Kapittel", "en": "Chapter"}, sample_entry]
chapter_html = builder["render_index_body"](chapter_post, chapter_post)
check('href="#protocol-entry-02"' in chapter_html and 'id="protocol-entry-02"' in chapter_html
      and 'protocol-entry-number' not in chapter_html,
      "kapittelindeks lenker til enkeltstående overskrift uten doble tall")
chapter_post["_blocks"] += [{"type": "section-label", "no": "Neste", "en": "Next"}, sample_entry]
try:
    builder["render_index_body"](chapter_post, chapter_post)
    duplicate_rejected = False
except ValueError:
    duplicate_rejected = True
check(duplicate_rejected, "kapittelindeks avviser dupliserte mål på tvers av kapitler")
check(builder["media_dimensions"]({"width": "720", "height": "1280"}) == ' width="720" height="1280"',
      "intrinsiske mediedimensjoner reserverer proporsjonal plass før lasting")
try:
    builder["media_dimensions"]({"width": "0", "height": "1280"})
    invalid_dimensions_rejected = False
except ValueError:
    invalid_dimensions_rejected = True
check(invalid_dimensions_rejected, "ugyldige mediedimensjoner avvises")

# Reject unrecognised frame names instead of silently changing the composition.
try:
    builder["desktop_frame_class"]('unknown-frame" onload="bad')
    unknown_frame_rejected = False
except ValueError:
    unknown_frame_rejected = True
check(unknown_frame_rejected, "ukjente mediarammer avvises før HTML genereres")
for filename in sorted(os.listdir(POSTS_DIR)):
    if not filename.endswith(".md") or _is_draft(os.path.join(POSTS_DIR, filename)):
        continue
    post = builder["parse_post"](os.path.join(POSTS_DIR, filename))
    frames = []
    if post.get("header_image"):
        frames.append(post.get("header_frame"))
    for block in post["_blocks"]:
        if block["type"] in ("image", "video"):
            frames.append(block.get("desktop_frame"))
        elif block["type"] == "image-pair":
            n = 1
            while block.get(f"src_{n}"):
                frames.append(block.get(f"desktop_frame_{n}"))
                n += 1
    check(all(frame in builder["DESKTOP_MEDIA_FRAMES"] for frame in frames),
          f"{post['slug']}: hvert artikkelmedium har eksplisitt redaksjonell ramme")

# ── (c) canonical / og:url / JSON-LD ───────────

print("(c) canonical / og:url / JSON-LD per side")


def head_meta(page, pattern):
    m = re.search(pattern, page)
    return m.group(1) if m else None


for slug in ["forste-kamp", "pakken-kom", "fotball"]:
    page = PAGES[slug]
    canonical = head_meta(page, r'<link rel="canonical" href="([^"]+)"')
    og_url = head_meta(page, r'<meta property="og:url" content="([^"]+)"')
    expected = f"{SITE}/{slug}"
    check(canonical == expected, f"{slug}: selv-canonical", f"{canonical!r} != {expected!r}")
    check(og_url == expected, f"{slug}: og:url uten hash == canonical", f"{og_url!r}")
    types = [json.loads(m.group(1)).get("@type") for m in re.finditer(
        r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', page, re.S)]
    check("BlogPosting" in types, f"{slug}: JSON-LD BlogPosting", f"fant {types}")
    check("BreadcrumbList" in types, f"{slug}: JSON-LD BreadcrumbList", f"fant {types}")

idx = PAGES["index"]
check(head_meta(idx, r'<link rel="canonical" href="([^"]+)"') == f"{SITE}/",
      "forside: canonical https://nextelite.no/")
idx_types = [json.loads(m.group(1)).get("@type") for m in re.finditer(
    r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', idx, re.S)]
check("Blog" in idx_types, "forside: JSON-LD Blog", f"fant {idx_types}")
check("location.replace" in idx and "fotball" in idx.split("location.replace")[0][-2000:] or
      re.search(r'var slugs = \{[^}]*"fotball"', idx) is not None,
      "forside: hash-redirect-snutt med fotball-slug")

# ── (d) sitemap ────────────────────────────────

print("(d) sitemap.xml komplett")
sm = ET.parse(os.path.join(ROOT, "sitemap.xml"))
ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
locs = {el.text for el in sm.getroot().findall(".//s:url/s:loc", ns)}
for required in [
    f"{SITE}/", f"{SITE}/forste-kamp", f"{SITE}/pakken-kom", f"{SITE}/fotball",
    f"{SITE}/arkiv/", f"{SITE}/arkiv/2026",
    f"{SITE}/boxing/", f"{SITE}/medlemskap/",
    f"{SITE}/challenges/", f"{SITE}/links/", f"{SITE}/xrp-playbook/",
]:
    check(required in locs, f"sitemap: {required}")
sitemap_lastmods = {
    el.find("s:loc", ns).text: (el.find("s:lastmod", ns).text if el.find("s:lastmod", ns) is not None else None)
    for el in sm.getroot().findall("s:url", ns)
}
check(sitemap_lastmods.get(f"{SITE}/challenges/") == "2027-01-02",
      "sitemap: /challenges/ lastmod 2027-01-02")
check(sitemap_lastmods.get(f"{SITE}/xrp-playbook/") == "2027-01-02",
      "sitemap: /xrp-playbook/ lastmod 2027-01-02")

# ── (e) feed ───────────────────────────────────

print("(e) feed.xml well-formed")
try:
    feed = ET.parse(os.path.join(ROOT, "feed.xml"))
    items = feed.getroot().findall(".//item")
    n_posts = sum(1 for f in os.listdir(POSTS_DIR)
                  if f.endswith(".md")
                  and not _is_draft(os.path.join(POSTS_DIR, f)))
    check(len(items) == n_posts,
          f"feed: {len(items)} items == {n_posts} publiserbare poster")
    links = [i.find("link").text for i in items]
    check(f"{SITE}/pakken-kom" in links, "feed: nyeste post i feed")
except ET.ParseError as e:
    check(False, "feed.xml parser", str(e))

# ── (f) /links/ produksjonsside ────────────────

print("(f) /links/ lenkeside")
links_page = read("links/index.html")
links_css = read("links/links.css")
avatar_candidates = [
    path for path in ("img/links-avatar.jpg", "img/links-avatar.webp")
    if os.path.exists(os.path.join(ROOT, path))
]
check(len(avatar_candidates) == 1, "links: ett profilbilde img/links-avatar.*",
      f"fant {avatar_candidates}")
if avatar_candidates:
    avatar_path = os.path.join(ROOT, avatar_candidates[0])
    avatar_size = os.path.getsize(avatar_path)
    check(avatar_size < 150 * 1024, "links: profilbilde under 150 KB",
          f"{avatar_size} bytes")
check("noindex" not in links_page.lower(), "links: ingen noindex")
check("All previews" not in links_page, "links: ingen All previews-knapp")
check("preview-styles" not in links_page and "preview-styles" not in links_css,
      "links: ingen preview-styles-referanser")
img_tags = re.findall(r"<img\b[^>]*>", links_page, flags=re.I)
check(len(img_tags) == 5, "links: fem img-tag (profilavatar, nextelite.no-foto, challenges, week 1 og xrp playbook)",
      f"fant {len(img_tags)}")
check(any("links-avatar." in tag and 'alt="Nemine Steffensen"' in tag
          for tag in img_tags),
      "links: profilavatar peker på img/links-avatar.*")
check(any('src="../img/xrp-playbook-tile.jpg"' in tag
          and 'alt="xrp playbook"' in tag
          and 'width="512"' in tag
          and 'height="512"' in tag
          for tag in img_tags),
      "links: xrp playbook-kort bruker xrp-playbook-tile.jpg")
check(any('src="../img/baklengs-spotify-week1.jpg"' in tag for tag in img_tags),
      "links: week 1-kort bruker baklengs-spotify-week1.jpg")
check(any('src="../img/nextelite-logo-square.jpg"' in tag
          and 'alt="Nextelite"' in tag
          for tag in img_tags),
      "links: challenges-kort bruker nextelite-logo-square.jpg")
card_html = "".join(re.findall(r'<a class="ps-link-card[^"]*".*?</a>', links_page, flags=re.S))
check('class="ps-link-card ps-link-card--blog"' in links_page
      and 'src="../img/baklengs-nyksund.jpg"' in card_html
      and "ps-blog-arrow" in card_html,
      "links: nextelite.no bruker Alt 5 foto-kort")
check(card_html.count('class="ps-tile') == 6 and card_html.count("<svg") == 6,
      "links: øvrige lenkekort bruker ikon-tiles og inline SVG")
check("linktree" not in links_page.lower(), "links: ingen Linktree-branding")
check("grok" not in links_page.lower() and "grok bot" not in links_page.lower(),
      "links: ingen Grok-ord")
check('rel="canonical" href="https://nextelite.no/links/"' in links_page,
      "links: canonical https://nextelite.no/links/")
check("<title>Nemine Steffensen — NextElite</title>" in links_page,
      "links: produksjonstittel")
check('property="og:title"' in links_page and 'property="og:description"' in links_page
      and 'property="og:url" content="https://nextelite.no/links/"' in links_page
      and 'property="og:type" content="website"' in links_page,
      "links: Open Graph metadata")
header_html = ""
header_match = re.search(r'<header class="ps-links-header">(.*?)</header>', links_page, flags=re.S)
if header_match:
    header_html = header_match.group(1)
check("Nemine Steffensen" in links_page
      and 'class="ps-avatar"' in links_page
      and ">NE</div>" not in links_page,
      "links: profilavatar og navn")
check('class="ps-handle"' not in header_html
      and "@n3xt3lit3" not in header_html
      and "NextElite" not in header_html
      and "nextelite" not in header_html.lower(),
      "links: ingen handle-linje eller NextElite i synlig toppheader")
check('<p class="ps-bio">fra Vesterålen &lt;33</p>' in links_page
      and "Blogger fra Vesterålen og Lofoten." not in header_html,
      "links: bio er fra Vesterålen &lt;33")
check("https://umami-alpha-gilt.vercel.app/script.js" in links_page
      and 'data-website-id="71ca9de2-6862-426f-8db6-310c55b662bc"' in links_page,
      "links: Umami-script")
with open(os.path.join(ROOT, "links", "links.css"), "rb") as _links_css_fh:
    links_css_hash = hashlib.sha256(_links_css_fh.read()).hexdigest()[:8]
check(f'<link rel="stylesheet" href="links.css?v={links_css_hash}">' in links_page,
      f"links: stylesheet cache-bust links.css?v={links_css_hash}")
check(".ps-micro" in links_css
      and "letter-spacing: normal" in links_css
      and "letter-spacing: 0.14em" not in links_css,
      "links: kort-undertekster uten strukket letter-spacing")
check("#fafafa" in links_css.lower() and "#ffffff" in links_css.lower()
      and "#f3f4f6" in links_css.lower() and "18px" in links_css,
      "links: godkjent bakgrunn, kort, tiles og 18px radius")

published = []
for fname in sorted(os.listdir(POSTS_DIR)):
    if not fname.endswith(".md"):
        continue
    post_path = os.path.join(POSTS_DIR, fname)
    if _is_draft(post_path):
        continue
    body = open(post_path, encoding="utf-8").read()
    slug = re.search(r"^slug: (.+)$", body, re.M).group(1)
    date = re.search(r"^date: (.+)$", body, re.M).group(1)
    published.append((date, slug))
published.sort(reverse=True)
newest_slug = published[0][1]
check(f'href="../{newest_slug}.html"' in links_page
      and 'data-umami-event="links-newest"' in links_page
      and "Nyeste innlegg" in links_page,
      f"links: Nyeste innlegg peker på {newest_slug}")

required_links = [
    ("https://nextelite.no/", "links-blog", "nextelite.no"),
    ("https://nextelite.no/xrp-playbook/", "links-xrp-playbook", "xrp playbook"),
    ("/challenges/", "links-challenges", "challenges"),
    ("https://www.skool.com/apex-crypto-community/about?ref=7516856c25c7465d9803f74c4ad4f589",
     "links-apex", "APEX"),
    ("https://www.youtube.com/@n3xt3lit3", "links-youtube", "YouTube"),
    ("https://x.com/N3XT3LIT3", "links-x", ">X<"),
    ("https://www.instagram.com/neminesteffensen/", "links-instagram", "Instagram"),
    ("https://www.tiktok.com/@n3xt3lit3", "links-tiktok", "TikTok"),
    ("https://www.facebook.com/nemines/", "links-facebook", "Facebook"),
]
for href, event, label in required_links:
    check(f'href="{href}"' in links_page and f'data-umami-event="{event}"' in links_page
          and label in links_page,
          f"links: {event} → {href}")
check(links_page.count("data-umami-event=") == 11, "links: 11 Umami-klikk-events")
check(card_html.count("<svg") == 6,
      "links: inline SVG-ikoner på APEX, YouTube, X, Instagram, TikTok, Facebook")
check('href="https://nextelite.no/xrp-playbook/"' in links_page
      and 'class="promo-word">xrp playbook</span>' in links_page
      and PLAYBOOK_PROMO_PILL in links_page
      and 'class="promo-word">Week 1</span>' in links_page
      and 'class="promo-pill">spotify</span>' in links_page
      and 'href="https://open.spotify.com/playlist/1bag4cb83tQ1TxEwUqUJOL"' in links_page
      and 'src="../img/baklengs-spotify-week1.jpg"' in links_page
      and 'src="../img/xrp-playbook-tile.jpg"' in links_page
      and 'href="/challenges/"' in links_page
      and 'class="promo-word">challenges</span>' in links_page
      and 'src="../img/nextelite-logo-square.jpg"' in links_page
      and 'class="links-bento-rail"' in links_page
      and "flex: 0 0 45%" in links_css
      and "Daily video picks" not in links_page
      and "object-fit: cover" in links_css
      and "border-left" not in links_css,
      "links: xrp playbook-kort peker på /xrp-playbook/")
links_blog_pos = links_page.find('data-umami-event="links-blog"')
links_apex_pos = links_page.find('data-umami-event="links-apex"')
links_facebook_pos = links_page.find('data-umami-event="links-facebook"')
links_playbook_pos = links_page.find('data-umami-event="links-xrp-playbook"')
links_rail_pos = links_page.find('class="links-bento-rail"')
check(0 <= links_blog_pos < links_apex_pos < links_facebook_pos < links_rail_pos < links_playbook_pos
      and links_page.count('data-umami-event="links-xrp-playbook"') == 1
      and 'rel="noopener sponsored"' in links_page[links_apex_pos - 220:links_apex_pos + 80]
      and "Crypto community · Annonselenke" in links_page
      and "tangem.com" not in links_page
      and "nexo.com" not in links_page
      and links_page.find('class="promo-word">challenges</span>') < links_page.find('class="promo-word">Week 1</span>')
      and links_page.find('class="promo-word">Week 1</span>') < links_page.find('class="promo-word">xrp playbook</span>'),
      "links: challenges, week 1 og xrp playbook under Facebook, APEX med annonselenke, uten Tangem/Nexo")
check("M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" in links_page,
      "links: offisiell X-logo path")
check('fill="var(--ps-icon-skool-s, #1b36a8)"' in links_page
      and 'fill="var(--ps-icon-skool-k, #e13521)"' in links_page
      and "--ps-icon-skool-s: #1b36a8;" in links_css
      and "--ps-icon-skool-k: #e13521;" in links_css,
      "links: inline Skool sk-logo med hex-fallback")
check(not os.path.exists(os.path.join(ROOT, "img/links-skool-icon.png"))
      and not os.path.exists(os.path.join(ROOT, "img/links-nextelite-meme.jpg"))
      and "links-skool-icon.png" not in links_page
      and "links-nextelite-meme.jpg" not in links_page,
      "links: ingen meme- eller Skool-bildefiler")
check('aria-label="Del lenkeside"' in links_page
      and 'data-umami-event="links-share"' in links_page
      and 'type="button"' in links_page
      and "navigator.share" in links_page
      and "https://nextelite.no/links/" in links_page
      and "Kopiert" in links_page
      and 'role="status"' in links_page
      and 'aria-live="polite"' in links_page,
      "links: del-knapp, navigator.share og Kopiert-bekreftelse")

# ── (f1) /challenges/ nyttårsaften ─────────────

print("(f1) /challenges/ nyttårsaften")
challenges_page = read("challenges/index.html")
challenges_css = read("challenges/challenges.css")
check("<title>challenges</title>" in challenges_page
      and '<meta property="og:title" content="challenges">' in challenges_page
      and '<meta name="twitter:title" content="challenges">' in challenges_page
      and "NextElite —" not in challenges_page
      and "— NextElite" not in challenges_page
      and "— nextelite" not in challenges_page,
      "challenges: tittel uten NextElite-strek")
check('property="og:description"' not in challenges_page
      and 'name="twitter:description"' not in challenges_page,
      "challenges: ingen og:description eller twitter:description")
check('property="og:image" content="https://nextelite.no/img/challenges-hero-mural-v8.jpg"' in challenges_page
      and 'property="og:image:width" content="1600"' in challenges_page
      and 'property="og:image:height" content="900"' in challenges_page
      and 'name="twitter:card" content="summary_large_image"' in challenges_page
      and 'name="twitter:image" content="https://nextelite.no/img/challenges-hero-mural-v8.jpg"' in challenges_page,
      "challenges: og:image og twitter:image peker på 1600x900-mural")
check('rel="canonical" href="https://nextelite.no/challenges/"' in challenges_page,
      "challenges: canonical https://nextelite.no/challenges/")
check("noindex" not in challenges_page.lower(), "challenges: ingen noindex")
check("https://umami-alpha-gilt.vercel.app/script.js" in challenges_page
      and 'data-website-id="71ca9de2-6862-426f-8db6-310c55b662bc"' in challenges_page,
      "challenges: Umami-script")
check("Ett forsøk til<br>på nyttårsaften" in challenges_page
      and "One more try<br>on New Year's Eve" in challenges_page
      and "31. DES 2026" in challenges_page
      and "31 DEC 2026" in challenges_page
      and "myizDz0c5XA" in challenges_page
      and "wHx51zMqmcg" in challenges_page
      and "EXTREME Tabata HIIT Workout av Caroline Girvan" in challenges_page
      and "Super Veggie (Bryan Johnson)" in challenges_page
      and '<span class="hl-underline hl-yellow">Null alkohol, røyk, snus eller kokain</span>.' in challenges_page
      and "snapchat.com/add/nemineelise" in challenges_page
      and "meme-kevin-hart-excuse-me.png" in challenges_page
      and "meme-frodo-not-today.png" in challenges_page
      and 'meme-kevin-hart-excuse-me.png" width="800" height="800" alt="Kevin Hart: EXCUSE ME?" loading="lazy"' not in challenges_page
      and 'meme-frodo-not-today.png" width="800" height="800" alt="Frodo Baggins: NOT TODAY" loading="lazy"' not in challenges_page
      and "Vinner du challenges, er du inne i NextElite" in challenges_page
      and "Win challenges and you are in NextElite" in challenges_page,
      "challenges: godkjent NO/EN-innhold, regler, memes og disclaimer")
check('src="../img/challenges-hero-mural-v8.jpg"' in challenges_page
      and 'width="1600" height="900"' in challenges_page
      and 'class="challenge-blog-hero"' in challenges_page
      and "aspect-ratio: 16 / 9" in challenges_css,
      "challenges: 16:9 mural-hero")
check('href="../links/"' in challenges_page
      and 'href="/xrp-playbook/"' in challenges_page
      and 'href="https://open.spotify.com/playlist/1bag4cb83tQ1TxEwUqUJOL"' in challenges_page
      and 'class="promo-word">Week 1</span>' in challenges_page
      and 'class="promo-pill">spotify</span>' in challenges_page
      and 'src="../img/baklengs-spotify-week1.jpg"' in challenges_page
      and PLAYBOOK_PROMO_PILL in challenges_page
      and 'promo-pill">guide</span>' not in challenges_page
      and 'class="promo-pill">socials</span>' in challenges_page
      and "challenge-crosslinks" in challenges_page
      and challenges_page.count('class="sidebar-promo') == 3
      and 'href="/challenges/"' not in challenges_page
      and 'href="../challenges/"' not in challenges_page,
      "challenges: tre krysslenker uten selvlenke")
check("scroll-snap-type: x mandatory" in challenges_css
      and "overflow-x: auto" in challenges_css
      and "flex: 0 0 45%" in challenges_css,
      "challenges: horisontal scroll-snap på krysslenker")
with open(os.path.join(ROOT, "challenges", "challenges.css"), "rb") as _challenges_css_fh:
    challenges_css_hash = hashlib.sha256(_challenges_css_fh.read()).hexdigest()[:8]
check(f'<link rel="stylesheet" href="challenges.css?v={challenges_css_hash}">' in challenges_page,
      f"challenges: stylesheet cache-bust challenges.css?v={challenges_css_hash}")
highlighter_marks_css = read("assets/highlighter-marks.css")
with open(os.path.join(ROOT, "assets", "highlighter-marks.css"), "rb") as _hl_css_fh:
    hl_css_hash = hashlib.sha256(_hl_css_fh.read()).hexdigest()[:8]
check(f'<link rel="stylesheet" href="../assets/highlighter-marks.css?v={hl_css_hash}">' in challenges_page,
      f"challenges: highlighter-marks.css cache-bust ?v={hl_css_hash}")
check(".hl-squared" not in highlighter_marks_css,
      "highlighter-marks.css: ingen .hl-squared (kun v1 tre farger)")
check('class="hl-underline hl-pink">Siste måltid</span>' in challenges_page
      and 'class="hl-underline hl-pink">Last meal</span>' in challenges_page
      and 'class="hl-circle hl-cyan">Vannfaste fra kl. 18:30.</span>' in challenges_page
      and 'class="hl-circle hl-cyan">Water fast from 18:30.</span>' in challenges_page
      and 'class="hl-underline hl-yellow">No alcohol, smoking, snus, or cocaine</span>.' in challenges_page
      and ".hl-underline" in highlighter_marks_css
      and ".hl-circle" in highlighter_marks_css,
      "challenges: godkjente v1 highlighter-merker NO/EN")
check('class="marquee"' in challenges_page
      and 'data-lang-btn="no"' in challenges_page
      and 'data-lang-btn="en"' in challenges_page
      and "mobile-back" in challenges_page
      and '© 2026 NEMINEE STEFFENSEN ENK' in challenges_page,
      "challenges: marquee, språkbryter, mobil-tilbake og magasin-footer")
check("grok" not in challenges_page.lower() and "grok bot" not in challenges_page.lower(),
      "challenges: ingen Grok-ord")
check('class="post-nav fade-in"' in challenges_page
      and 'href="../snake-oil.html" class="post-nav-link"' in challenges_page
      and '<span class="l-no">les også</span><span class="l-en">also read</span>' in challenges_page
      and "jeg har kjøpt snake oil. bokstavelig talt." in challenges_page
      and "i bought snake oil. literally." in challenges_page
      and '<span class="l-no">Juli 2026</span><span class="l-en">July 2026</span>' in challenges_page
      and challenges_page.find("challenge-disclaimer") < challenges_page.find('class="post-nav fade-in"')
      and challenges_page.find('class="post-nav fade-in"') < challenges_page.find("challenge-crosslinks"),
      "challenges: les også peker på nyeste post under disclaimer")
check(".post-nav {" in read("assets/blog.css")
      and ".post-nav-label {" in read("assets/blog.css")
      and ":where(body.editorial-layout) .post-nav" in read("assets/blog.css")
      and "editorial-layout" in challenges_page
      and 'href="../assets/blog.css?' in challenges_page,
      "challenges: les også bruker bloggens post-nav CSS")
check("Challenge-historikk" in challenges_page
      and "Challenge History" in challenges_page
      and "LOCKED IN" in challenges_page
      and '"dateModified": "2027-01-02"' in challenges_page
      and "OPPDATERT 2. JAN 2027" in challenges_page
      and "UPDATED 2 JAN 2027" in challenges_page
      and "Neste challenge kommer snart." in challenges_page
      and "Next challenge coming soon." in challenges_page
      and challenges_page.find("challenges-page-header") < challenges_page.find("Challenge-historikk")
      and challenges_page.find("Challenge-historikk") < challenges_page.find("Ett forsøk til<br>på nyttårsaften")
      and challenges_page.find("LOCKED IN") < challenges_page.find("Ett forsøk til<br>på nyttårsaften")
      and 'src="../img/challenges-hero-mural-v8.jpg"' in challenges_page
      and challenges_page.count("<li") >= 6
      and 'class="hl-underline hl-pink">Siste måltid</span>' in challenges_page
      and 'class="hl-circle hl-cyan">Vannfaste fra kl. 18:30.</span>' in challenges_page
      and 'class="hl-underline hl-yellow">Null alkohol, røyk, snus eller kokain</span>.' in challenges_page
      and "background: var(--challenge-locked-bg)" in challenges_css
      and "--challenge-locked-bg: #111111" in challenges_css
      and "--challenge-locked-text: #ffffff" in challenges_css
      and "border-left" not in challenges_css,
      "challenges: historikk, LOCKED IN, 2027-01-02, mural og seks NYE-regler")

# ── (f2) /xrp-playbook/ daglige videovalgt ────

print("(f2) /xrp-playbook/ videovalgt")
check(not os.path.exists(os.path.join(ROOT, "newsletter", "index.html"))
      and not os.path.exists(os.path.join(ROOT, "newsletter"))
      and not os.path.exists(os.path.join(ROOT, "playbook", "index.html"))
      and not os.path.exists(os.path.join(ROOT, "playbook")),
      "xrp playbook: gamle /newsletter/- og /playbook/-ruter er fjernet")
newsletter_page = read("xrp-playbook/index.html")
newsletter_css = read("xrp-playbook/xrp-playbook.css")
with open(os.path.join(ROOT, "data", "xrp-playbook.json"), encoding="utf-8") as _newsletter_fh:
    newsletter_payload = json.load(_newsletter_fh)
check(isinstance(newsletter_payload, dict)
      and isinstance(newsletter_payload.get("updated"), str)
      and isinstance(newsletter_payload.get("days"), list)
      and newsletter_payload["days"],
      "xrp playbook: data/xrp-playbook.json har updated og en ikke-tom days-liste")
newsletter_days = newsletter_payload["days"]
newsletter_dates = [day.get("date") for day in newsletter_days]
check(newsletter_dates == sorted(newsletter_dates, reverse=True),
      "xrp playbook: datoer står nyeste først")
check(newsletter_payload.get("updated") == "2027-01-02",
      "xrp playbook: data/xrp-playbook.json updated er 2027-01-02")
check("<title>xrp playbook</title>" in newsletter_page
      and '<meta property="og:title" content="xrp playbook">' in newsletter_page
      and '<meta name="twitter:title" content="xrp playbook">' in newsletter_page
      and "— nextelite" not in newsletter_page
      and "NextElite —" not in newsletter_page
      and ">xrp playbook</h1>" in newsletter_page
      and "Here are a few videos for today." not in newsletter_page
      and "Newsletter" not in newsletter_page
      and "the playbook" not in newsletter_page
      and "/newsletter/" not in newsletter_page
      and "nextelite.no/playbook/" not in newsletter_page,
      "xrp playbook: tittel og undertittel")
check('class="nl-day-heading">UPDATED 2 January 2027</h2>' in newsletter_page
      and 'class="nl-day-heading">UPDATED 30 December 2026</h2>' not in newsletter_page
      and 'class="nl-day-heading">UPDATED 29 December 2026</h2>' not in newsletter_page
      and 'class="nl-day-heading">29 December 2026</h2>' not in newsletter_page
      and 'class="nl-day-heading">30 December 2026</h2>' not in newsletter_page,
      "newsletter: UPDATED 2 January 2027")
check('"dateModified": "2027-01-02"' in newsletter_page
      and '"@type": "WebPage"' in newsletter_page
      and "https://nextelite.no/xrp-playbook/" in newsletter_page,
      "xrp playbook: JSON-LD dateModified 2027-01-02")
check("SOMETHING BIG IS HAPPENING! IS XRP READY?!" in newsletter_page,
      "newsletter: SOMETHING BIG IS HAPPENING! IS XRP READY?!")
check("Austin Hilton" in newsletter_page,
      "newsletter: Austin Hilton")
check("https://youtu.be/g-eBE_sNJ30" in newsletter_page,
      "newsletter: https://youtu.be/g-eBE_sNJ30")
check("HOLY!!! IT'S OVER XRP ARMY!! WATCH ASAP" in newsletter_page,
      "newsletter: HOLY!!! IT'S OVER XRP ARMY!! WATCH ASAP")
check("Crypto Sensei" in newsletter_page,
      "newsletter: Crypto Sensei")
check("https://youtu.be/7Hc1I1k0ZOk" in newsletter_page,
      "newsletter: https://youtu.be/7Hc1I1k0ZOk")
first_video = newsletter_page.find("https://youtu.be/g-eBE_sNJ30")
second_video = newsletter_page.find("https://youtu.be/7Hc1I1k0ZOk")
check(0 <= first_video < second_video,
      "newsletter: første video står før andre video 29 December 2026")
check(newsletter_page.count('target="_blank"') >= 2
      and newsletter_page.count('rel="noopener noreferrer"') >= 2,
      "newsletter: videokort åpner i ny fane med noopener noreferrer")
check(newsletter_page.count('class="nl-bento-card"') >= 2
      and newsletter_page.count('class="nl-arrow"') >= 2
      and "↗" in newsletter_page,
      "newsletter: to klikkbare bento-videokort med ↗")
check('src="https://i.ytimg.com/vi/g-eBE_sNJ30/' in newsletter_page
      and 'src="https://i.ytimg.com/vi/7Hc1I1k0ZOk/' in newsletter_page
      and newsletter_page.count('<img class="nl-thumb"') >= 2,
      "newsletter: hvert videokort har YouTube-miniatyr fra i.ytimg.com")
check("Austin Hilton · @AustinHilton" in newsletter_page
      and "Crypto Sensei · @CryptoSenseii" in newsletter_page,
      "newsletter: kanalnavn Austin Hilton og Crypto Sensei")
check("aspect-ratio: 16 / 9" in newsletter_css
      and "object-fit: cover" in newsletter_css
      and "display: flex" in newsletter_css
      and "width: 108px" in newsletter_css
      and "width: 88px" in newsletter_css
      and "-webkit-line-clamp: 2" in newsletter_css,
      "newsletter: kompakte horisontale videokort med 16:9-miniatyrer")
check('class="nl-hero"' in newsletter_page
      and 'src="../img/xrp-playbook-hero.jpg"' in newsletter_page
      and 'width="1200"' in newsletter_page
      and 'height="630"' in newsletter_page
      and 'alt="SELL YOUR XRP or draw 25 / ME"' in newsletter_page
      and newsletter_page.find('class="nl-cross"') < newsletter_page.find('class="nl-hero"')
      and newsletter_page.find('class="nl-hero"') < newsletter_page.find('class="nl-day-heading"')
      and os.path.exists(os.path.join(ROOT, "img/xrp-playbook-hero.jpg"))
      and "aspect-ratio: 1200 / 630" in newsletter_css
      and "object-fit: contain" in newsletter_css
      and ".nl-hero img" in newsletter_css
      and "object-fit: cover" not in newsletter_css.split(".nl-hero img", 1)[-1][:280],
      "xrp playbook: uncropped 1200x630 hero between intro and UPDATED")
check('rel="canonical" href="https://nextelite.no/xrp-playbook/"' in newsletter_page,
      "xrp playbook: canonical https://nextelite.no/xrp-playbook/")
check('property="og:image" content="https://nextelite.no/img/share-cards/xrp-playbook-og.jpg"' in newsletter_page
      and 'property="og:image:width" content="1200"' in newsletter_page
      and 'property="og:image:height" content="630"' in newsletter_page
      and 'property="og:image:alt" content="xrp playbook"' in newsletter_page
      and 'name="twitter:card" content="summary_large_image"' in newsletter_page
      and 'name="twitter:image" content="https://nextelite.no/img/share-cards/xrp-playbook-og.jpg"' in newsletter_page
      and os.path.exists(os.path.join(ROOT, "img/xrp-playbook-tile.jpg"))
      and os.path.exists(os.path.join(ROOT, "img/share-cards/xrp-playbook-og.jpg")),
      "xrp playbook: og:image og twitter:image peker på share-kortet")
check('class="nav-logo"' in newsletter_page
      and ">nextelite</a>" in newsletter_page
      and 'data-lang-btn="no"' in newsletter_page
      and 'data-lang-btn="en"' in newsletter_page
      and 'class="marquee"' in newsletter_page
      and "&lt;3" in newsletter_page,
      "newsletter: nextelite-header med NO / EN og announcement bar")
check('class="footer-magazine"' in newsletter_page
      and 'class="footer-wordmark"' in newsletter_page
      and '© 2026 NEMINEE STEFFENSEN ENK' in newsletter_page
      and "ORG.NR." in newsletter_page
      and 'class="footer-orgnr"' in newsletter_page
      and "926 490 486" in newsletter_page
      and 'href="https://x.com/N3XT3LIT3"' in newsletter_page
      and 'href="https://www.youtube.com/@n3xt3lit3"' in newsletter_page
      and 'href="https://www.instagram.com/neminesteffensen/"' in newsletter_page
      and 'href="https://www.tiktok.com/@n3xt3lit3"' in newsletter_page
      and 'href="https://www.facebook.com/nemines/"' in newsletter_page
      and 'aria-label="Alle lenker"' in newsletter_page
      and "®" not in newsletter_page
      and "Patent Pending" not in newsletter_page,
      "newsletter: full nextelite-footer med sosiale ikoner og org.nr.")
check('class="affiliate-feature-name">Apex</span>' in newsletter_page
      and "Crypto Community" in newsletter_page
      and "https://www.skool.com/apex-crypto-community/about?ref=7516856c25c7465d9803f74c4ad4f589" in newsletter_page
      and 'src="../img/apex-video-gMKWIcmWru0.jpg"' not in newsletter_page
      and "apex-video-cover" not in newsletter_page
      and "apex-expand" not in newsletter_page
      and "apex-video-close" not in newsletter_page
      and "Close ×" not in newsletter_page
      and "Lukk ×" not in newsletter_page
      and 'id="apex-details" hidden' not in newsletter_page
      and 'src="https://www.youtube-nocookie.com/embed/gMKWIcmWru0?playsinline=1&amp;rel=0"' in newsletter_page
      and 'loading="lazy"' in newsletter_page
      and "autoplay=1" not in newsletter_page
      and 'data-umami-event="playbook-apex"' in newsletter_page
      and 'class="apex-skool-mark"' in newsletter_page
      and 'fill="var(--ps-icon-skool-s, #1b36a8)"' in newsletter_page
      and 'fill="var(--ps-icon-skool-k, #e13521)"' in newsletter_page
      and 'aria-label="APEX on Skool"' in newsletter_page
      and 'rel="noopener sponsored"' in newsletter_page
      and 'target="_blank"' in newsletter_page
      and '<span class="l-no">Skool ↗</span>' in newsletter_page
      and '<span class="l-en" lang="en">Skool ↗</span>' in newsletter_page
      and "Join APEX on Skool ↗" not in newsletter_page
      and "Bli med i APEX på Skool ↗" not in newsletter_page
      and "documentation. your cheat sheet." in newsletter_page
      and "dokumentasjon. fasiten din." not in newsletter_page
      and "documentation. your homework." not in newsletter_page
      and "dokumentasjon. leksa di." not in newsletter_page
      and "documentation. do your homework." not in newsletter_page
      and "dokumentasjon. gjør leksa di." not in newsletter_page
      and "I follow APEX for documentation." not in newsletter_page
      and "Jeg følger APEX for dokumentasjon." not in newsletter_page
      and "Avspillingen startet ikke" not in newsletter_page
      and "Åpne på YouTube" not in newsletter_page
      and "data-apex-video-feedback" not in newsletter_page,
      "newsletter: apex CRYPTO COMMUNITY-kort")
check('<html lang="en">' in newsletter_page
      and 'data-lang="en"' in newsletter_page
      and newsletter_page.count('class="lang-btn active" data-lang-btn="en"') == 2
      and 'class="lang-btn active" data-lang-btn="no"' not in newsletter_page,
      "xrp playbook: English default with NO / EN toggle")
check('class="promo-word">Week 1</span>' in newsletter_page
      and 'class="promo-pill">spotify</span>' in newsletter_page
      and "https://open.spotify.com/playlist/1bag4cb83tQ1TxEwUqUJOL" in newsletter_page
      and 'src="../img/baklengs-spotify-week1.jpg"' in newsletter_page
      and 'class="promo-rail home-bento-rail"' in newsletter_page
      and 'href="../links/"' in newsletter_page
      and 'src="../img/links-avatar.jpg"' in newsletter_page
      and 'alt="Nemine Steffensen"' in newsletter_page
      and 'data-umami-event="playbook-socials"' in newsletter_page
      and 'class="promo-name-line">Nemine</span>' in newsletter_page
      and 'class="promo-name-line">Steffensen</span>' in newsletter_page
      and 'class="promo-pill">socials</span>' in newsletter_page
      and "text-transform: none" in newsletter_css
      and "blog-tile.jpg" not in newsletter_page
      and newsletter_page.find('class="promo-word">challenges</span>') < newsletter_page.find('class="promo-word">Week 1</span>')
      and newsletter_page.find('class="promo-word">Week 1</span>') < newsletter_page.find('src="../img/links-avatar.jpg"')
      and 'href="/challenges/"' in newsletter_page
      and 'src="../img/nextelite-logo-square.jpg"' in newsletter_page
      and 'alt="Nextelite"' in newsletter_page
      and 'width="1000" height="1000"' in newsletter_page
      and 'class="l-no" lang="no">31. des</span>' in newsletter_page
      and 'class="l-en" lang="en">Dec 31</span>' in newsletter_page
      and 'data-umami-event="playbook-challenges"' in newsletter_page
      and newsletter_page.count('class="sidebar-promo') == 3,
      "newsletter: challenges, week 1 og socials i samme bento-rad")
check("grid-template-columns: repeat(3, minmax(0, 1fr))" in newsletter_css
      and "max-width: 520px" in newsletter_css
      and "repeat(2, minmax(0, 1fr))" not in newsletter_css
      and "padding: 12px" in newsletter_css
      and "padding: 10px" in newsletter_css
      and "border-radius: 20px" in newsletter_css
      and "border-radius: 18px" in newsletter_css
      and "text-align: left" in newsletter_css
      and "justify-content: flex-start" in newsletter_css
      and "margin: 0 0 38px" in newsletter_css
      and "margin-bottom: 46px" in newsletter_css
      and "padding-left: 14px" in newsletter_css
      and "padding-left: 12px" in newsletter_css
      and "text-align: center" not in newsletter_css
      and "flex-direction: column" in newsletter_css
      and "aspect-ratio: 1 / 1" in newsletter_css
      and "border-radius: 8px" in newsletter_css
      and "height: 84px" not in newsletter_css
      and "width: 204px" not in newsletter_css
      and "width: 153px" not in newsletter_css
      and "affiliate-feature-name {\n  font-size: 36px;" not in newsletter_css
      and "affiliate-feature-name {\n    font-size: 32px;" not in newsletter_css,
      "xrp playbook: challenges, week 1 og socials matcher compact 3-kolonne bento")
check("border-left" not in newsletter_css,
      "newsletter: ingen farget venstrekant på kort")
with open(os.path.join(ROOT, "xrp-playbook", "xrp-playbook.css"), "rb") as _newsletter_css_fh:
    newsletter_css_hash = hashlib.sha256(_newsletter_css_fh.read()).hexdigest()[:8]
with open(os.path.join(ROOT, "assets", "blog.css"), "rb") as _newsletter_blog_css_fh:
    newsletter_blog_css_hash = hashlib.sha256(_newsletter_blog_css_fh.read()).hexdigest()[:8]
check(f'<link rel="stylesheet" href="xrp-playbook.css?v={newsletter_css_hash}">' in newsletter_page,
      f"xrp playbook: stylesheet cache-bust xrp-playbook.css?v={newsletter_css_hash}")
check(f'href="../assets/blog.css?v={newsletter_blog_css_hash}"' in newsletter_page
      and 'href="../assets/ds/design-tokens.css"' in newsletter_page
      and 'href="../assets/ds/nextelite-base.css"' in newsletter_page,
      "newsletter: homepage design-tokens, nextelite-base og blog.css")
check("var(--card-bg)" in newsletter_css
      and "border-radius: 24px" in newsletter_css
      and "#fafafa" not in newsletter_css.lower()
      and "440px" not in newsletter_css,
      "newsletter: soft-grey bento-kort fra homepage-tokens")
check('class="nav-logo" href="/"' in newsletter_page
      or 'href="/" class="nav-logo"' in newsletter_page,
      "newsletter: header-logo peker på /")
check('href="/"' in newsletter_page
      and ('href="../links/"' in newsletter_page or 'href="/links/"' in newsletter_page)
      and ">socials</a>" in newsletter_page
      and ">lenker</a>" not in newsletter_page
      and newsletter_page.count("<nav") == 1,
      "xrp playbook: lenker til / og /links/ med socials-etikett")
check('href="https://tangem.com/invite/BHDC5D"' in newsletter_page
      and 'href="https://nexo.com/ref/fkoaivtmy2?src=ios-link"' in newsletter_page
      and newsletter_page.count('rel="noopener sponsored"') >= 3
      and ">tangem</span>" in newsletter_page
      and ">nexo</span>" in newsletter_page
      and 'data-umami-event="playbook-tangem"' in newsletter_page
      and 'data-umami-event="playbook-nexo"' in newsletter_page
      and "copy my homework" in newsletter_page
      and "kopier leksa mi" not in newsletter_page
      and "I did the research so you don't have to, including APEX for the documentation everyone should have before investing. Not sponsored, only what I use, and yes, affiliate links should pay the bills. Not financial advice." in newsletter_page
      and "Jeg gjorde researchen så du slipper, inkludert APEX for dokumentasjonen alle bør ha før de investerer. Ikke sponset, kun ting jeg bruker selv, og ja, annonselenker burde betale regningene. Ikke økonomisk rådgivning." not in newsletter_page
      and "Affiliate links (APEX, Tangem, Nexo). Not financial advice." not in newsletter_page
      and "Contains affiliate links." not in newsletter_page
      and "grid-template-columns: 1fr 1fr" in newsletter_css
      and "border-left" not in newsletter_css,
      "xrp playbook: kompakte Tangem- og Nexo-kort med affiliate-merking")
playbook_videos_pos = newsletter_page.find('id="videos"')
playbook_heading_pos = newsletter_page.find('id="nl-affiliate-heading"')
playbook_apex_pos = newsletter_page.find('class="affiliate-feature"')
playbook_tangem_pos = newsletter_page.find("https://tangem.com/invite/BHDC5D")
playbook_week_pos = newsletter_page.find('class="promo-rail home-bento-rail"')
check(0 <= playbook_videos_pos < playbook_heading_pos < playbook_apex_pos < playbook_tangem_pos < playbook_week_pos,
      "xrp playbook: videoer, apex, tangem/nexo og week 1 i den rekkefølgen")
check("nl-articles" not in newsletter_page
      and "nl-article-card" not in newsletter_page
      and "x articles" not in newsletter_page
      and "x-artikler" not in newsletter_page
      and "x-article-" not in newsletter_page
      and "nl-article" not in newsletter_css
      and not os.path.exists(os.path.join(ROOT, "img/x-article-behavior-science.jpg"))
      and not os.path.exists(os.path.join(ROOT, "img/x-article-meme-edition.jpg")),
      "xrp playbook: ingen x articles-seksjon eller coverfiler")
check(not os.path.exists(os.path.join(ROOT, "img/blog-tile.jpg")),
      "img/blog-tile.jpg er ikke en del av repoet")
check(not os.path.exists(os.path.join(ROOT, "uploads")),
      "uploads/ er ikke en del av repoet")

# ── (f3) gjensidige krysslenker ────────────────

print("(f3) gjensidige krysslenker")
home_page = read("index.html")
check('href="xrp-playbook/"' in home_page
      and ">xrp playbook</a>" in home_page
      and "newsletter" not in home_page.lower()
      and "the playbook" not in home_page,
      "forside: lenke til /xrp-playbook/")
check('data-umami-event="home-xrp-playbook"' in home_page
      and 'class="home-playbook-card"' in home_page
      and 'href="/xrp-playbook/"' in home_page
      and 'class="promo-word">xrp playbook</span>' in home_page
      and PLAYBOOK_PROMO_PILL in home_page
      and 'src="img/xrp-playbook-tile.jpg"' in home_page
      and 'class="promo-rail home-bento-rail blog-challenges-rail"' in home_page
      and "Daglige XRP-videotips · Ikke finansråd" not in home_page
      and "Daily XRP video picks · Not financial advice" not in home_page
      and 'class="affiliate-feature-name">Apex</span>' not in home_page
      and 'href="links/"' in home_page
      and ">socials</a>" in home_page
      and home_page.find('class="promo-word">challenges</span>') < home_page.find('class="promo-word">Week 1</span>')
      and home_page.find('class="promo-word">Week 1</span>') < home_page.find('class="promo-word">xrp playbook</span>'),
      "forside: xrp playbook-bento erstatter apex-kortet")
check('class="promo-rail home-bento-rail blog-challenges-rail"' in home_page
      and 'href="/challenges/"' in home_page
      and 'data-umami-event="home-challenges"' in home_page
      and 'class="promo-word">challenges</span>' in home_page
      and 'class="l-no" lang="no">31. des</span>' in home_page
      and 'class="l-en" lang="en">Dec 31</span>' in home_page
      and 'src="img/nextelite-logo-square.jpg"' in home_page
      and 'alt="Nextelite"' in home_page
      and 'width="1000" height="1000"' in home_page
      and "flex: 0 0 45%" in read("assets/blog.css"),
      "forside: challenges-kort med 31. des og nextelite-logo-square.jpg")
for post_name in ("snake-oil.html", "pakken-kom.html", "fotball.html", "forste-kamp.html"):
    post_page = read(post_name)
    check('class="promo-rail home-bento-rail blog-challenges-rail"' in post_page
          and 'class="promo-word">challenges</span>' in post_page
          and 'href="/challenges/"' in post_page
          and 'src="img/nextelite-logo-square.jpg"' in post_page
          and 'alt="Nextelite"' in post_page
          and 'width="1000" height="1000"' in post_page
          and 'data-umami-event="post-challenges"' in post_page
          and 'class="l-no" lang="no">31. des</span>' in post_page
          and 'class="l-en" lang="en">Dec 31</span>' in post_page
          and 'class="promo-word">Week 1</span>' in post_page
          and 'class="promo-word">xrp playbook</span>' in post_page
          and 'href="/xrp-playbook/"' in post_page
          and 'src="img/xrp-playbook-tile.jpg"' in post_page
          and 'data-umami-event="post-xrp-playbook"' in post_page
          and PLAYBOOK_PROMO_PILL in post_page
          and 'promo-pill">guide</span>' not in post_page
          and post_page.find('class="promo-word">challenges</span>') < post_page.find('class="promo-word">Week 1</span>')
          and post_page.find('class="promo-word">Week 1</span>') < post_page.find('class="promo-word">xrp playbook</span>'),
          f"{post_name}: challenges, week 1 og xrp playbook i samme bento-rad")
    check("apex-expand" not in post_page
          and 'class="affiliate-feature"' not in post_page
          and "apex-bottom-section" not in post_page
          and "NextElite-protokollen er expensive enough" not in post_page
          and "The NextElite protocol is expensive enough" not in post_page
          and 'id="apex-details"' not in post_page
          and "apex-video-caption" not in post_page,
          f"{post_name}: ingen gammel collapsed apex-kort")
check("apex-expand" not in home_page
      and 'class="affiliate-feature"' not in home_page
      and "apex-bottom-section" not in home_page
      and "NextElite-protokollen er expensive enough" not in home_page,
      "forside: ingen gammel collapsed apex-kort")
check('class="affiliate-feature-name">Apex</span>' in newsletter_page
      and "apex-expand" not in newsletter_page
      and 'class="apex-card-header"' in newsletter_page
      and "copy my homework" in newsletter_page
      and "documentation. your cheat sheet." in newsletter_page
      and 'src="https://www.youtube-nocookie.com/embed/gMKWIcmWru0?playsinline=1&amp;rel=0"' in newsletter_page
      and 'class="apex-skool-mark"' in newsletter_page
      and '<span class="l-no">Skool ↗</span>' in newsletter_page
      and 'id="apex-details" hidden' not in newsletter_page,
      "xrp playbook: ny åpen apex-kort er urørt")
check('href="https://nextelite.no/"' in links_page
      and 'href="https://nextelite.no/xrp-playbook/"' in links_page
      and "Newsletter" not in links_page
      and "the playbook" not in links_page
      and "/newsletter/" not in links_page
      and "nextelite.no/playbook/" not in links_page
      and "Daily video picks" not in links_page,
      "links: lenker til / og /xrp-playbook/")
check(('href="/"' in newsletter_page)
      and ('href="../links/"' in newsletter_page)
      and ">socials</a>" in newsletter_page,
      "xrp playbook: lenker til / og /links/")
check('data-umami-event="home-xrp-playbook"' in home_page
      and 'data-umami-event="links-xrp-playbook"' in links_page
      and 'data-umami-event="links-apex"' in links_page
      and 'data-umami-event="playbook-apex"' in newsletter_page
      and 'data-umami-event="playbook-tangem"' in newsletter_page
      and 'data-umami-event="playbook-nexo"' in newsletter_page
      and 'data-umami-event="playbook-socials"' in newsletter_page
      and 'data-umami-event="playbook-challenges"' in newsletter_page
      and 'data-umami-event="post-xrp-playbook"' in read("snake-oil.html"),
      "umami: home-xrp-playbook, links-xrp-playbook, links-apex, playbook-apex, playbook-tangem, playbook-nexo, playbook-socials, playbook-challenges, post-xrp-playbook")

# ── (g) Alt 2 footer + blog.css cache-bust ─────

print("(g) Alt 2 footer og blog.css cache-bust")
with open(os.path.join(ROOT, "assets", "blog.css"), "rb") as _blog_css_fh:
    blog_css_hash = hashlib.sha256(_blog_css_fh.read()).hexdigest()[:8]
blog_pages = [
    ("index.html", "assets/blog.css"),
    ("forste-kamp.html", "assets/blog.css"),
    ("fotball.html", "assets/blog.css"),
    ("pakken-kom.html", "assets/blog.css"),
    ("snake-oil.html", "assets/blog.css"),
    ("arkiv/index.html", "../assets/blog.css"),
    ("arkiv/2026.html", "../assets/blog.css"),
    ("challenges/index.html", "../assets/blog.css"),
]
legal_line_1 = '<span class="footer-legal-line">© 2026 NEMINEE STEFFENSEN ENK</span>'
legal_line_2 = '<span class="footer-legal-line">ORG.NR. <span class="footer-orgnr">926 490 486</span> · VESTERÅLEN</span>'
for relpath, css_prefix in blog_pages:
    page = read(relpath)
    check(f'href="{css_prefix}?v={blog_css_hash}"' in page,
          f"{relpath}: blog.css cache-bust ?v={blog_css_hash}")
    check('class="footer-magazine"' in page
          and 'class="footer-wordmark"' in page
          and 'class="footer-legal footer-legal--caps"' in page
          and legal_line_1 in page
          and legal_line_2 in page
          and "ENK · ORG.NR." not in page
          and 'href="https://x.com/N3XT3LIT3"' in page
          and 'href="https://www.youtube.com/@n3xt3lit3"' in page
          and 'href="https://www.instagram.com/neminesteffensen/"' in page
          and 'href="https://www.tiktok.com/@n3xt3lit3"' in page
          and 'href="https://www.facebook.com/nemines/"' in page
          and "skool.com/apex-crypto-community" in page
          and 'aria-label="Alle lenker"' in page,
          f"{relpath}: Alt 2 magasin-footer")
blog_css = read("assets/blog.css")
check(".footer-legal-line" in blog_css
      and "white-space: nowrap" not in blog_css.split(".footer-legal--caps", 1)[-1][:400],
      "blog.css: to-linjers legal uten nowrap-pyramide")
check(not os.path.exists(os.path.join(ROOT, "preview-styles", "footer-options.html")),
      "preview-styles/footer-options.html er slettet")

# ── (h) footer-opprydding + monokrome lenker ───

print("(h) Footer-opprydding og monokrome lenker")

BROWSER_BLUE_MARKERS = (
    "#0000ee",
    "#0000ff",
    "rgb(0, 0, 238)",
    "rgb(0,0,238)",
    "#551a8b",
    "rgb(85, 26, 139)",
    "rgb(85,26,139)",
)

FOOTER_PAGES = [
    "index.html",
    "forste-kamp.html",
    "fotball.html",
    "pakken-kom.html",
    "snake-oil.html",
    "arkiv/index.html",
    "arkiv/2026.html",
    "xrp-playbook/index.html",
    "challenges/index.html",
]


def footer_html(page):
    start = page.find('<footer class="footer-magazine">')
    end = page.find("</footer>", start)
    if start < 0 or end < 0:
        return ""
    return page[start:end + len("</footer>")]


def normalize_href(href):
    href = (href or "").strip()
    if href.startswith("https://nextelite.no"):
        href = href[len("https://nextelite.no"):] or "/"
    href = href.split("#", 1)[0].split("?", 1)[0]
    while href.startswith("../"):
        href = href[3:]
    if href in ("", ".", "./", "index.html", "/index.html"):
        return "/"
    if href in ("links", "links/", "/links", "/links/"):
        return "/links/"
    if not href.startswith("/") and href.endswith("/"):
        return "/" + href
    if href in ("/", "/links/"):
        return href
    return href


check("a { color: revert" not in blog_css
      and "a { color: inherit" in blog_css
      and "a:where(:not([class])):visited { color: inherit; }" in blog_css,
      "blog.css: standard <a> er monokrom, ikke nettleser-revert")
check(".article-body a:where(:not([class]))" in blog_css
      and ".section-label a" in blog_css
      and ".footer-orgnr" in blog_css
      and ".footer-legal a" in blog_css
      and "a[x-apple-data-detectors]" in blog_css,
      "blog.css: brodtekst-, arkiv- og footer-lenker har monokrom styling")
check("color: inherit" in newsletter_css.split(".apex-skool-mark", 1)[-1][:280],
      "xrp playbook: apex-skool-mark har monokrom farge")
check(all(marker not in blog_css.lower() and marker not in newsletter_css.lower()
          and marker not in links_css.lower()
          for marker in BROWSER_BLUE_MARKERS),
      "css: ingen rå nettleser-blå eller visited-lilla fargeverdier")

for relpath in FOOTER_PAGES:
    page = read(relpath)
    footer = footer_html(page)
    check(bool(footer), f"{relpath}: magasin-footer finnes")
    check('class="footer-wordmark"' in footer
          and 'href="/"' in footer
          and 'class="footer-social-link"' in footer
          and 'aria-label="Alle lenker"' in footer,
          f"{relpath}: footer beholder wordmark og /links/-ikon")
    check("footer-legal-links" not in footer
          and ">socials</a>" not in footer
          and ">nextelite.no</a>" not in footer
          and ">xrp playbook</a>" not in footer,
          f"{relpath}: ingen redundant footer-tekstlenke")
    check(legal_line_2 in footer
          and 'class="footer-orgnr"' in footer
          and not re.search(r"<a\b[^>]*>[^<]*926 490 486", footer),
          f"{relpath}: ORG.NR. er wrappet og ikke en rå lenke")
    check('name="format-detection" content="telephone=no"' in page,
          f"{relpath}: format-detection slår av telefon-autolenker")

    wordmark_and_icons = set()
    if 'class="footer-wordmark"' in footer:
        wordmark_and_icons.add("/")
    if 'aria-label="Alle lenker"' in footer:
        wordmark_and_icons.add("/links/")
    redundant = []
    for match in re.finditer(r"<a\b([^>]*)>(.*?)</a>", footer, flags=re.S):
        attrs, inner = match.group(1), match.group(2)
        if 'class="footer-wordmark"' in attrs or 'class="footer-social-link"' in attrs:
            continue
        href_m = re.search(r'href="([^"]+)"', attrs)
        if not href_m:
            continue
        dest = normalize_href(href_m.group(1))
        text = norm(inner)
        if dest in wordmark_and_icons and text:
            redundant.append(f"{text} -> {dest}")
    check(not redundant,
          f"{relpath}: ingen footer-tekstlenker som dupliserer / eller /links/",
          ", ".join(redundant))

check("footer-legal-links" not in read("templates/index.html")
      and "footer-legal-links" not in blog_css,
      "footer-legal-links er fjernet fra template og CSS")
check('name="format-detection" content="telephone=no"' in read("links/index.html"),
      "links: format-detection slår av telefon-autolenker")

for relpath in [
    "index.html", "forste-kamp.html", "fotball.html", "pakken-kom.html",
    "snake-oil.html", "arkiv/index.html", "arkiv/2026.html",
    "xrp-playbook/index.html", "links/index.html",
    "challenges/index.html",
]:
    page = read(relpath)
    raw_blue = [m for m in BROWSER_BLUE_MARKERS if m in page.lower()]
    check(not raw_blue, f"{relpath}: ingen rå nettleser-blå farge i markup",
          ", ".join(raw_blue))

# ── (i) Last updated / dateModified ────────────
# Visible Last updated is opt-in: only an explicit `updated` date strictly
# after publish `date`. Existing `modified` values must not invent a line.

print("(i) Last updated og dateModified")
check(builder["post_shows_last_updated"]({"date": "2026-07-18"}) is False,
      "updated-regel: manglende updated gir ingen synlig Last updated")
check(builder["post_shows_last_updated"](
          {"date": "2026-07-18", "updated": "2026-07-18"}) is False,
      "updated-regel: updated lik date gir ingen synlig Last updated")
check(builder["post_shows_last_updated"](
          {"date": "2026-07-18", "modified": "2026-09-02"}) is False,
      "updated-regel: modified alene gir ingen synlig Last updated")
check(builder["post_shows_last_updated"](
          {"date": "2026-07-18", "updated": "2026-12-30"}) is True,
      "updated-regel: updated etter date viser Last updated")
check(builder["post_date_modified"]({"date": "2026-07-18"}) == "2026-07-18",
      "updated-regel: dateModified faller tilbake til date")
check(builder["post_date_modified"](
          {"date": "2026-07-18", "modified": "2026-09-02"}) == "2026-09-02",
      "updated-regel: dateModified bruker modified når updated mangler")
check(builder["post_date_modified"](
          {"date": "2026-07-18", "modified": "2026-09-02",
           "updated": "2026-12-30"}) == "2026-12-30",
      "updated-regel: dateModified bruker updated når feltet finnes")

for fname in sorted(os.listdir(POSTS_DIR)):
    if not fname.endswith(".md") or _is_draft(os.path.join(POSTS_DIR, fname)):
        continue
    post = builder["parse_post"](os.path.join(POSTS_DIR, fname))
    slug = post["slug"]
    page = PAGES[slug]
    jsonld_blocks = [json.loads(m.group(1)) for m in re.finditer(
        r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', page, re.S)]
    blogposting = next((block for block in jsonld_blocks
                        if block.get("@type") == "BlogPosting"), None)
    expected_modified = builder["post_date_modified"](post)
    check(blogposting is not None
          and blogposting.get("datePublished") == post["date"]
          and blogposting.get("dateModified") == expected_modified,
          f"{slug}: JSON-LD dateModified matcher {expected_modified}")
    shows = builder["post_shows_last_updated"](post)
    has_line = 'article-meta--updated' in page
    if shows:
        updated = post["updated"]
        no_label = "OPPDATERT " + builder["format_post_date_no"](updated)
        en_label = "UPDATED " + builder["format_post_date_en"](updated)
        check(has_line and no_label in page and en_label in page,
              f"{slug}: synlig Last updated {updated}")
        check(blogposting.get("dateModified") == updated,
              f"{slug}: JSON-LD dateModified matcher synlig updated")
        if slug in ("snake-oil", "fotball", "pakken-kom", "forste-kamp"):
            check(updated == "2026-12-30"
                  and "OPPDATERT 30. desember 2026" in page
                  and "UPDATED 30 December 2026" in page
                  and '"dateModified": "2026-12-30"' in page,
                  f"{slug}: updated 2026-12-30 med synlig OPPDATERT / UPDATED")
    else:
        check(not has_line and "OPPDATERT " not in page,
              f"{slug}: ingen Last updated uten updated etter publish date")

# Synthetic render: a post with updated after date must emit the quiet line.
for variant, renderer, escape_flag in (
        ("index", "render_index_body", False),
        ("vega", "render_vega_body", True)):
    sample_post = next(
        builder["parse_post"](os.path.join(POSTS_DIR, name))
        for name in sorted(os.listdir(POSTS_DIR)) if name.endswith(".md")
        and builder["parse_post"](os.path.join(POSTS_DIR, name)).get("variant", "index") == variant
        and not _is_draft(os.path.join(POSTS_DIR, name)))
    sample_post = dict(sample_post)
    sample_post["updated"] = "2026-12-30"
    rendered = builder[renderer](sample_post, sample_post)
    check("article-meta--updated" in rendered
          and "OPPDATERT 30. desember 2026" in rendered
          and "UPDATED 30 December 2026" in rendered,
          f"{variant}: updated etter date rendrer OPPDATERT / UPDATED")
    sample_post["updated"] = sample_post["date"]
    rendered_equal = builder[renderer](sample_post, sample_post)
    check("article-meta--updated" not in rendered_equal,
          f"{variant}: updated lik date rendrer ikke Last updated")
    sample_post.pop("updated")
    rendered_absent = builder[renderer](sample_post, sample_post)
    check("article-meta--updated" not in rendered_absent,
          f"{variant}: uten updated rendres ikke Last updated")

published_posts = [
    builder["parse_post"](os.path.join(POSTS_DIR, name))
    for name in sorted(os.listdir(POSTS_DIR))
    if name.endswith(".md") and not _is_draft(os.path.join(POSTS_DIR, name))
]
published_posts.sort(key=lambda item: (item["_date"], item["slug"]), reverse=True)
latest_published = published_posts[0]
if builder["post_shows_last_updated"](latest_published):
    check("article-meta--updated" in PAGES["index"],
          "forside: Last updated vises når nyeste post har updated etter date")
else:
    check("article-meta--updated" not in PAGES["index"],
          "forside: ingen Last updated uten eksplisitt updated etter date")

# ── bento: pill skal aldri gjenta heading ──────
BENTO_PAGES = [
    "index.html",
    "links/index.html",
    "xrp-playbook/index.html",
    "challenges/index.html",
    "snake-oil.html",
    "pakken-kom.html",
    "fotball.html",
    "forste-kamp.html",
]
_CARD_RE = re.compile(
    r'<aside class="sidebar-promo[^"]*"[^>]*>.*?</aside>',
    re.DOTALL,
)
_LANG_RE = re.compile(
    r'<span class="l-(?:no|en)">(.*?)</span>',
    re.DOTALL,
)


def _span_inner(html, class_name):
    start = html.find(f'<span class="{class_name}">')
    if start < 0:
        return None
    i = start + len(f'<span class="{class_name}">')
    depth = 1
    while i < len(html) and depth:
        next_open = html.find("<span", i)
        next_close = html.find("</span>", i)
        if next_close < 0:
            return None
        if next_open != -1 and next_open < next_close:
            depth += 1
            i = next_open + 5
        else:
            depth -= 1
            if depth == 0:
                return html[start + len(f'<span class="{class_name}">'):next_close]
            i = next_close + 7
    return None


def _visible_texts(fragment):
    langs = [norm(strip_tags(part)) for part in _LANG_RE.findall(fragment)]
    if langs:
        return [text for text in langs if text]
    text = norm(strip_tags(fragment))
    return [text] if text else []


bento_repeat_hits = []
bento_card_count = 0
for page_name in BENTO_PAGES:
    page_html = read(page_name)
    for card in _CARD_RE.findall(page_html):
        word_html = _span_inner(card, "promo-word")
        pill_html = _span_inner(card, "promo-pill")
        if word_html is None or pill_html is None:
            bento_repeat_hits.append(f"{page_name}: mangler heading eller pill")
            continue
        bento_card_count += 1
        headings = {text.lower() for text in _visible_texts(word_html)}
        pills = {text.lower() for text in _visible_texts(pill_html)}
        if headings & pills:
            bento_repeat_hits.append(
                f"{page_name}: pill {sorted(pills)} gjentar heading {sorted(headings)}"
            )
        if card.find('class="promo-word"') > card.find('class="promo-pill"'):
            bento_repeat_hits.append(f"{page_name}: heading står ikke over pill")
check(bento_card_count >= 23 and not bento_repeat_hits,
      "bento: heading over pill, og ingen pill gjentar heading",
      "; ".join(bento_repeat_hits) or f"kort={bento_card_count}")
check("min-height: calc(1.15em * 2)" not in read("xrp-playbook/xrp-playbook.css"),
      "xrp playbook: ingen reservert 2-linjers tittelhøyde")
check('class="promo-name-line">Nemine</span>' in read("xrp-playbook/index.html")
      and 'class="promo-name-line">Steffensen</span>' in read("xrp-playbook/index.html"),
      "xrp playbook: Nemine Steffensen kan brytes ved fornavn og etternavn")

# ── resultat ───────────────────────────────────

print()
if failures:
    print(f"RESULTAT: {len(failures)} FAIL, {passes} PASS")
    for f in failures:
        print(f"  FAIL: {f}")
    sys.exit(1)
print(f"RESULTAT: ALLE {passes} SJEKKER PASS")
