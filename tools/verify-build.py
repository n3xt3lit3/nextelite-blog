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
  (h) NextElite OG Share Card Rules: title, site_name, description,
      1200×630 image, twitter card, and generator layout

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
    "img/xrp-playbook-tile.jpg", "img/share-cards/xrp-playbook-og.jpg",
    "img/share-cards/home-og.jpg",
    "xrp-playbook/index.html", "xrp-playbook/xrp-playbook.css", "data/xrp-playbook.json",
    "docs/OG-SHARE-CARD-RULES.md",
]:
    check(os.path.exists(os.path.join(ROOT, relpath)), f"finnes: /{relpath}")
for d in ["img", "fonts", "img/share-cards"]:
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
check(len(img_tags) == 4, "links: fire img-tag (profilavatar, nextelite.no-foto, week 1 og xrp playbook)",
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
check('property="og:title" content="Nemine Steffensen"' in links_page
      and 'property="og:description"' not in links_page
      and 'name="twitter:description"' not in links_page
      and 'property="og:url" content="https://nextelite.no/links/"' in links_page
      and 'property="og:type" content="website"' in links_page
      and 'property="og:site_name" content="NextElite"' in links_page
      and 'property="og:image"' not in links_page
      and 'property="og:image:width"' not in links_page
      and 'property="og:image:height"' not in links_page
      and 'name="twitter:image"' not in links_page
      and 'name="twitter:card" content="summary"' in links_page,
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
check(links_page.count("data-umami-event=") == 10, "links: 10 Umami-klikk-events")
check(card_html.count("<svg") == 6,
      "links: inline SVG-ikoner på APEX, YouTube, X, Instagram, TikTok, Facebook")
check('href="https://nextelite.no/xrp-playbook/"' in links_page
      and 'class="promo-word">xrp playbook</span>' in links_page
      and 'class="promo-pill">crypto</span>' in links_page
      and 'class="promo-word">Week 1</span>' in links_page
      and 'class="promo-pill">spotify</span>' in links_page
      and 'href="https://open.spotify.com/playlist/1bag4cb83tQ1TxEwUqUJOL"' in links_page
      and 'src="../img/baklengs-spotify-week1.jpg"' in links_page
      and 'src="../img/xrp-playbook-tile.jpg"' in links_page
      and 'class="links-bento-rail"' in links_page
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
      and links_page.find('class="promo-word">Week 1</span>') < links_page.find('class="promo-word">xrp playbook</span>'),
      "links: twin week 1 og xrp playbook under Facebook, APEX med annonselenke, uten Tangem/Nexo")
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
    newsletter_days = json.load(_newsletter_fh)
check(isinstance(newsletter_days, list) and newsletter_days,
      "xrp playbook: data/xrp-playbook.json er en ikke-tom liste")
newsletter_dates = [day.get("date") for day in newsletter_days]
check(newsletter_dates == sorted(newsletter_dates, reverse=True),
      "xrp playbook: datoer står nyeste først")
check("<title>xrp playbook — nextelite</title>" in newsletter_page
      and ">xrp playbook</h1>" in newsletter_page
      and "Here are a few videos for today." not in newsletter_page
      and "Newsletter" not in newsletter_page
      and "the playbook" not in newsletter_page
      and "/newsletter/" not in newsletter_page
      and "nextelite.no/playbook/" not in newsletter_page,
      "xrp playbook: tittel og undertittel")
check('class="nl-day-heading">UPDATED 29 December 2026</h2>' in newsletter_page
      and 'class="nl-day-heading">29 December 2026</h2>' not in newsletter_page,
      "newsletter: UPDATED 29 December 2026")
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
check('rel="canonical" href="https://nextelite.no/xrp-playbook/"' in newsletter_page,
      "xrp playbook: canonical https://nextelite.no/xrp-playbook/")
check('property="og:image" content="https://nextelite.no/img/share-cards/xrp-playbook-og.jpg"' in newsletter_page
      and 'property="og:image:width" content="1200"' in newsletter_page
      and 'property="og:image:height" content="630"' in newsletter_page
      and 'property="og:image:alt" content="SELL YOUR XRP or draw 25. ME."' in newsletter_page
      and 'property="og:title" content="xrp playbook"' in newsletter_page
      and 'property="og:description"' not in newsletter_page
      and 'name="twitter:description"' not in newsletter_page
      and 'property="og:site_name" content="NextElite"' in newsletter_page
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
      and "ORG.NR. 926 490 486 · VESTERÅLEN" in newsletter_page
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
      and 'class="promo-rail home-bento-rail"' in newsletter_page,
      "newsletter: week 1 spotify-kort")
check("width: 204px" in newsletter_css
      and "width: 153px" in newsletter_css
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
      and "affiliate-feature-name {\n  font-size: 36px;" not in newsletter_css
      and "affiliate-feature-name {\n    font-size: 32px;" not in newsletter_css,
      "xrp playbook: week 1 matcher compact bento-proporsjoner fra / og /links/")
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
      and 'class="promo-pill">crypto</span>' in home_page
      and 'src="img/xrp-playbook-tile.jpg"' in home_page
      and 'class="promo-rail home-bento-rail"' in home_page
      and "Daglige XRP-videotips · Ikke finansråd" not in home_page
      and "Daily XRP video picks · Not financial advice" not in home_page
      and 'class="affiliate-feature-name">Apex</span>' not in home_page
      and 'href="links/"' in home_page
      and ">socials</a>" in home_page
      and home_page.find('class="promo-word">Week 1</span>') < home_page.find('class="promo-word">xrp playbook</span>'),
      "forside: xrp playbook-bento erstatter apex-kortet")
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
      and 'data-umami-event="playbook-nexo"' in newsletter_page,
      "umami: home-xrp-playbook, links-xrp-playbook, links-apex, playbook-apex, playbook-tangem, playbook-nexo")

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

# ── (h) NextElite OG Share Card Rules ──────────

print("(h) NextElite OG Share Card Rules")

OG_MAX_BYTES = 1048576
OG_WIDTH = 1200
OG_HEIGHT = 630
HUB_PAGES = {"links/index.html", "xrp-playbook/index.html"}
NEEDS_APPROVAL_PAGES = {"links/index.html"}
SKIP_HTML_DIRS = {".git", "templates", "tools", "content", "docs", "assets",
                  "fonts", "data", "node_modules", "__pycache__"}
META_RE = re.compile(
    r'<meta\s+[^>]*(?:property|name)=["\']([^"\']+)["\'][^>]*content=["\']([^"\']*)["\']'
    r'|<meta\s+[^>]*content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']([^"\']+)["\']',
    re.I,
)
BANNED_OG_TITLE_RE = re.compile(r"—|--|\||nextelite", re.I)
DAILY_PICKS_RE = re.compile(r"daily video picks", re.I)
FONT_SIZE_RE = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", re.I)
BAKED_URL_RE = re.compile(r"NEXTELITE\.NO/", re.I)
SPLIT_BOX_RE = re.compile(
    r"split[-_ ]?box|grid-template-columns\s*:\s*[^;]*\s+[^;]*|"
    r"display\s*:\s*flex[^;]*;[^}]*justify-content\s*:\s*space-between",
    re.I | re.S,
)
FRAME_BADGE_RE = re.compile(
    r"\b(?:border(?:-radius)?|outline|box-shadow)\s*:|"
    r"\bbadge\b|\bframe\b",
    re.I,
)


def meta_map(html_text):
    found = {}
    for m in META_RE.finditer(html_text):
        if m.group(1) is not None:
            key, val = m.group(1), m.group(2)
        else:
            val, key = m.group(3), m.group(4)
        found.setdefault(key.lower(), []).append(htmllib.unescape(val))
    return found


def first_meta(meta, key):
    vals = meta.get(key.lower(), [])
    return vals[0] if vals else None


def normalize_og_text(value):
    value = htmllib.unescape(value or "").lower()
    value = re.sub(r"[^\w\s]", "", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def jpeg_dimensions(data):
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i < len(data) - 8:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        i += 2
        if marker in (0xD8, 0xD9) or marker == 0x01 or 0xD0 <= marker <= 0xD7:
            continue
        if i + 2 > len(data):
            return None
        seglen = int.from_bytes(data[i:i + 2], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 7 > len(data):
                return None
            height = int.from_bytes(data[i + 3:i + 5], "big")
            width = int.from_bytes(data[i + 5:i + 7], "big")
            return width, height
        i += seglen
    return None


def png_dimensions(data):
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if data[12:16] != b"IHDR":
        return None
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return width, height


def image_dimensions(path):
    with open(path, "rb") as fh:
        data = fh.read()
    lower = path.lower()
    if lower.endswith(".png"):
        return png_dimensions(data), "png", len(data)
    if lower.endswith((".jpg", ".jpeg")):
        return jpeg_dimensions(data), "jpeg", len(data)
    return None, None, len(data)


def resolve_og_image(page_rel, og_image):
    if not og_image:
        return None
    if og_image.startswith(SITE + "/"):
        rel = og_image[len(SITE) + 1:]
    elif og_image.startswith("/"):
        rel = og_image.lstrip("/")
    elif og_image.startswith("http://") or og_image.startswith("https://"):
        return None
    else:
        rel = os.path.normpath(os.path.join(os.path.dirname(page_rel), og_image))
    full = os.path.join(ROOT, rel)
    return full if os.path.isfile(full) else None


def iter_public_html():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_HTML_DIRS and not d.startswith(".")]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            yield rel, full


def iter_og_generators():
    patterns = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in {".git", "__pycache__", "node_modules"}]
        for name in filenames:
            rel = os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/")
            lower = rel.lower()
            if any(token in lower for token in (
                "share-card", "share_card", "og-card", "og_card", "og-share",
            )) and lower.endswith((".html", ".css", ".py", ".js", ".svg")):
                patterns.append(rel)
            elif lower.startswith("share-cards/") and lower.endswith((".html", ".css", ".py", ".js")):
                patterns.append(rel)
    return patterns


public_pages = list(iter_public_html())
check(len(public_pages) >= 8, "og: fant offentlige HTML-sider",
      f"{len(public_pages)} sider")

# Phrase ban: built HTML, templates, generators, assets, and other source text.
# docs/ and this checker may name the forbidden phrase while documenting the rule.
phrase_hits = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in {".git", "__pycache__", "node_modules"}]
    for name in filenames:
        rel = os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/")
        if rel in {"tools/verify-build.py", "docs/OG-SHARE-CARD-RULES.md"}:
            continue
        if not name.endswith((".html", ".css", ".js", ".json", ".md", ".py", ".txt", ".xml", ".yml")):
            continue
        try:
            text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        if DAILY_PICKS_RE.search(text):
            phrase_hits.append(rel)
check(not phrase_hits, 'og: "Daily video picks" er fjernet fra HTML, meta, generatorer og assets',
      ", ".join(phrase_hits[:8]))

links_og_path = os.path.join(ROOT, "img/share-cards/links-og.jpg")
if "links/index.html" in NEEDS_APPROVAL_PAGES:
    check(not os.path.exists(links_og_path),
          "og: img/share-cards/links-og.jpg finnes ikke mens /links/ er needs_approval")

for rel, full in public_pages:
    html_text = open(full, encoding="utf-8").read()
    meta = meta_map(html_text)
    og_title = first_meta(meta, "og:title")
    og_site = first_meta(meta, "og:site_name")
    og_desc = first_meta(meta, "og:description")
    tw_desc = first_meta(meta, "twitter:description")
    og_image = first_meta(meta, "og:image")
    og_w = first_meta(meta, "og:image:width")
    og_h = first_meta(meta, "og:image:height")
    tw_card = first_meta(meta, "twitter:card")

    title_ok = bool(og_title) and not BANNED_OG_TITLE_RE.search(og_title)
    check(title_ok, f"{rel}: og:title er ren sidetittel uten brand-suffiks",
          og_title or "mangler og:title")
    check(og_site == "NextElite", f"{rel}: og:site_name er NextElite",
          og_site or "mangler og:site_name")

    if rel in HUB_PAGES:
        check(og_desc is None and tw_desc is None,
              f"{rel}: hub omitter og:description og twitter:description")
    else:
        desc_ok = True
        detail = ""
        if og_desc and og_title:
            nt, nd = normalize_og_text(og_title), normalize_og_text(og_desc)
            if nt and nd and nt == nd:
                desc_ok = False
                detail = f"title={og_title!r} description={og_desc!r}"
        check(desc_ok, f"{rel}: og:description gjentar ikke og:title", detail)

    tw_image = first_meta(meta, "twitter:image")
    if rel in NEEDS_APPROVAL_PAGES:
        check(og_image is None and og_w is None and og_h is None and tw_image is None,
              f"{rel}: needs_approval omitter og:image, width, height og twitter:image")
        check(tw_card in (None, "summary"),
              f"{rel}: twitter:card er summary eller utelatt mens bildet venter på godkjenning",
              tw_card or "utelatt")
        continue

    image_path = resolve_og_image(rel, og_image)
    dims_ok = False
    size_ok = False
    type_ok = False
    dim_detail = og_image or "mangler og:image"
    if image_path:
        dims, kind, size = image_dimensions(image_path)
        type_ok = kind in {"jpeg", "png"}
        size_ok = size < OG_MAX_BYTES
        dims_ok = dims == (OG_WIDTH, OG_HEIGHT)
        dim_detail = f"{os.path.relpath(image_path, ROOT)} {dims} {size}B {kind}"
    check(bool(og_image) and image_path is not None and type_ok and dims_ok and size_ok,
          f"{rel}: og:image er lokal 1200×630 JPG/PNG under 1 MB",
          dim_detail)
    check(og_w == "1200" and og_h == "630",
          f"{rel}: og:image:width=1200 og og:image:height=630",
          f"width={og_w} height={og_h}")
    check(tw_card == "summary_large_image",
          f"{rel}: twitter:card er summary_large_image",
          tw_card or "mangler twitter:card")

generators = iter_og_generators()
if not generators:
    check(True, "og: ingen gjenværende split-box OG-generatorer")
else:
    for rel in generators:
        text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        small = [m.group(0) for m in FONT_SIZE_RE.finditer(text) if float(m.group(1)) < 48]
        check(not SPLIT_BOX_RE.search(text),
              f"{rel}: OG-generator uten split-box layout")
        check(not FRAME_BADGE_RE.search(text),
              f"{rel}: OG-generator uten frames/borders/badges")
        check(not small, f"{rel}: OG-generator uten tekst under 48px",
              ", ".join(small[:6]))
        check(not BAKED_URL_RE.search(text),
              f"{rel}: OG-generator uten baked-in NEXTELITE.NO/-URL")

# ── resultat ───────────────────────────────────

print()
if failures:
    print(f"RESULTAT: {len(failures)} FAIL, {passes} PASS")
    for f in failures:
        print(f"  FAIL: {f}")
    sys.exit(1)
print(f"RESULTAT: ALLE {passes} SJEKKER PASS")
