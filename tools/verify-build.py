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
sys.path.insert(0, os.path.join(ROOT, "tools"))
import neminee_posters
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
    "neminee/index.html", "neminee/neminee.css", "neminee/neminee.js",
    "neminee/portfolio-data.js", "neminee/posters.json", "neminee/README.md",
    "neminee/images/nemine-portrait.jpg",
    "templates/neminee.html", "tools/neminee_posters.py",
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
    f"{SITE}/boxing/", f"{SITE}/medlemskap/", f"{SITE}/neminee/",
]:
    check(required in locs, f"sitemap: {required}")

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
check(len(img_tags) == 2, "links: to img-tag (profilavatar og nextelite.no-foto)",
      f"fant {len(img_tags)}")
check(any("links-avatar." in tag and 'alt="Nemine Steffensen"' in tag
          for tag in img_tags),
      "links: profilavatar peker på img/links-avatar.*")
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
check(links_page.count("data-umami-event=") == 9, "links: 9 Umami-klikk-events")
check(card_html.count("<svg") == 6,
      "links: inline SVG-ikoner på APEX, YouTube, X, Instagram, TikTok, Facebook")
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

# ── (g) Alt 2 footer + blog.css cache-bust ─────

print("(g) /neminee/ portfolio")
neminee_page = read("neminee/index.html")
neminee_css = read("neminee/neminee.css")
neminee_js = read("neminee/neminee.js")
neminee_data = read("neminee/portfolio-data.js")
neminee_json = read("neminee/posters.json")
neminee_readme = read("neminee/README.md")
try:
    neminee_catalog = neminee_posters.load_catalog(ROOT)
    neminee_catalog_ok = True
    neminee_catalog_error = ""
except neminee_posters.CatalogError as exc:
    neminee_catalog = None
    neminee_catalog_ok = False
    neminee_catalog_error = str(exc)
check(neminee_catalog_ok, "neminee: posters.json schema" + (f" ({neminee_catalog_error})" if neminee_catalog_error else ""))
if neminee_catalog_ok:
    expected_data = neminee_posters.emit_js(neminee_catalog)
    check(neminee_data == expected_data, "neminee: portfolio-data.js matcher posters.json")
    themes = {plate["theme"] for plate in neminee_catalog["plates"]}
    for theme in ("m-monde", "uomo-blush", "gallery-serif", "monochrome-frame"):
        check(theme in themes, f"neminee: theme {theme} i posters.json")
    portrait = "images/nemine-portrait.jpg"
    posters_cover = next(p for p in neminee_catalog["plates"] if p["id"] == "posters-cover")
    covers_cover = next(p for p in neminee_catalog["plates"] if p["id"] == "covers-cover")
    check(posters_cover["imageUrl"] == portrait and posters_cover["theme"] == "m-monde",
          "neminee: POSTERS cover bruker Nemines portrett")
    check(covers_cover["imageUrl"] == portrait and covers_cover["theme"] == "uomo-blush",
          "neminee: COVERS cover bruker Nemines portrett")
    check(all(not plate["imageUrl"] or plate["imageUrl"] == portrait
              for plate in neminee_catalog["plates"]),
          "neminee: bare Nemines eget portrett i imageUrl")
    check(all("TEMPLATE" not in (plate.get("subtitle") or "") and "TEMPLATE" not in plate.get("title", "")
              for plate in neminee_catalog["plates"]),
          "neminee: ingen TEMPLATE-etiketter i katalogen")
check('rel="canonical" href="https://nextelite.no/neminee/"' in neminee_page,
      "neminee: canonical https://nextelite.no/neminee/")
check("<title>Neminee</title>" in neminee_page, "neminee: title Neminee")
check('property="og:url" content="https://nextelite.no/neminee/"' in neminee_page
      and 'property="og:type" content="website"' in neminee_page,
      "neminee: Open Graph metadata")
check("noindex" not in neminee_page.lower(), "neminee: ingen noindex")
check('<p class="nm-hero__sub">INFLUENCER</p>' in neminee_page, "neminee: hero subtitle")
check("·" not in neminee_page and "•" not in neminee_page
      and "·" not in neminee_js and "•" not in neminee_js
      and "·" not in neminee_data and "•" not in neminee_data
      and "·" not in neminee_json and "•" not in neminee_json,
      "neminee: ingen midtprikk eller bullet")
check("TEMPLATE EXAMPLE" not in neminee_page and "TEMPLATE EXAMPLE" not in neminee_data
      and "READY FOR PORTRAIT" not in neminee_data,
      "neminee: ingen template-etiketter")
check("BIOGRAPHY" in neminee_page and "Vesterålen" in neminee_page,
      "neminee: biography from Vesterålen")
check("© 2026 NEMINEE" in neminee_page, "neminee: footer copyright")
neminee_blob = (neminee_page + neminee_css + neminee_js + neminee_data + neminee_json).lower()
for banned in ("grok", "chatgpt", "openai", "automation"):
    check(banned not in neminee_blob, f"neminee: ingen {banned}-ord")
check("cursor.com" not in neminee_blob and "cursor.sh" not in neminee_blob,
      "neminee: ingen Cursor-produktlenker")
check("vogue" not in (neminee_page + neminee_data + neminee_json).lower()
      and "chanel" not in (neminee_page + neminee_data + neminee_json).lower(),
      "neminee: ingen fremmede magasin- eller motehusnavn")
with open(os.path.join(ROOT, "neminee", "neminee.css"), "rb") as _nm_css:
    neminee_css_hash = hashlib.sha256(_nm_css.read()).hexdigest()[:8]
with open(os.path.join(ROOT, "neminee", "portfolio-data.js"), "rb") as _nm_data:
    neminee_data_hash = hashlib.sha256(_nm_data.read()).hexdigest()[:8]
with open(os.path.join(ROOT, "neminee", "neminee.js"), "rb") as _nm_js:
    neminee_js_hash = hashlib.sha256(_nm_js.read()).hexdigest()[:8]
check(f'<link rel="stylesheet" href="neminee.css?v={neminee_css_hash}">' in neminee_page,
      f"neminee: stylesheet cache-bust neminee.css?v={neminee_css_hash}")
check(f'<script src="portfolio-data.js?v={neminee_data_hash}"></script>' in neminee_page,
      f"neminee: data cache-bust portfolio-data.js?v={neminee_data_hash}")
check(f'<script src="neminee.js?v={neminee_js_hash}"></script>' in neminee_page,
      f"neminee: script cache-bust neminee.js?v={neminee_js_hash}")
check("repeat(5, 1fr)" in neminee_css and "aspect-ratio: 3 / 4" in neminee_css,
      "neminee: 5-kolonne grid og 3:4-plater")
check("#ffffff" in neminee_css.lower() and "#ff4fa3" in neminee_css.lower()
      and "#ff8c8c" in neminee_css.lower() and "#0b0b0b" in neminee_css.lower(),
      "neminee: gallery white, jet, electric pink, coral tokens")
for cat in ("posters", "artwork", "editorial", "covers", "film"):
    check(f'"id": "{cat}"' in neminee_data, f"neminee: kategori {cat} i portfolio-data.js")
check('"imageUrl"' in neminee_json and "images/my-poster.jpg" in neminee_readme,
      "neminee: posters.json og README dokumenterer imageUrl-bytte")
check("python3 build.py" in neminee_readme and "neminee/posters.json" in neminee_readme,
      "neminee: README beskriver 3-stegs platebytte")
check("nm-theme-" in neminee_js and "imageUrl" in neminee_js,
      "neminee: renderer tegner theme og legger bilde inn i layout")
check(".nm-theme-m-monde" in neminee_css and ".nm-theme-uomo-blush" in neminee_css
      and ".nm-theme-gallery-serif" in neminee_css,
      "neminee: CSS for de tre cover-temaene")
check("grayscale(100%)" in neminee_css and "contrast(1.12)" in neminee_css,
      "neminee: monokrom filter på cover-portrett")
check("VIEW ALL" in neminee_page and 'id="nm-viewer"' in neminee_page,
      "neminee: spread viewer og VIEW ALL")
check("style=" not in neminee_page, "neminee: ingen inline style-attributt")

print("(h) Alt 2 footer og blog.css cache-bust")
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
]
legal_line_1 = '<span class="footer-legal-line">© 2026 NEMINEE STEFFENSEN ENK</span>'
legal_line_2 = '<span class="footer-legal-line">ORG.NR. 926 490 486 · VESTERÅLEN</span>'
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

# ── resultat ───────────────────────────────────

print()
if failures:
    print(f"RESULTAT: {len(failures)} FAIL, {passes} PASS")
    for f in failures:
        print(f"  FAIL: {f}")
    sys.exit(1)
print(f"RESULTAT: ALLE {passes} SJEKKER PASS")
