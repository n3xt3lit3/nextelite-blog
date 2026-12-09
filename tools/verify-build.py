#!/usr/bin/env python3
"""verify-build.py — beviser URL- og innholds-bevaring etter build.py.

Kjør: python3 tools/verify-build.py   (ren Python 3 stdlib)

Sjekker (Krav 7 / dvl:// catch):
  (a) alle dagens .html-stier finnes (flate poster + passthrough-seksjoner)
  (b) tekst-innhold per post bevart — normalisert diff mot de originale
      JS-innholdsarrayene (git show main:...) OG mot content/posts/*.md
  (c) canonical / og:url / JSON-LD korrekt per side
      (selv-canonical, BlogPosting på alle poster)
  (d) sitemap.xml komplett, uten boxing/ og medlemskap/, med om/kontakt/personvern
  (e) feed.xml er well-formed XML med riktig antall items

Exit 0 = alle PASS. Exit 1 = minst én FAIL.
"""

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
    f"{SITE}/om/", f"{SITE}/kontakt/", f"{SITE}/personvern/",
]:
    check(required in locs, f"sitemap: {required}")
for retired in (f"{SITE}/boxing/", f"{SITE}/medlemskap/"):
    check(retired not in locs, f"sitemap uten {retired}")

# ── (f) audit 2026-12-09 ───────────────────────

print("(f) telefonmeny, redirect, adresse, nye sider, reklamelinje")
for rel in ("om/index.html", "kontakt/index.html", "personvern/index.html", "404.html"):
    check(os.path.exists(os.path.join(ROOT, rel)), f"finnes: /{rel}")

home = read("index.html")
check('aria-controls="site-menu"' in home and 'class="nav-toggle"' in home,
      "forside: telefonmeny med aria-controls")
check('href="/arkiv/" class="nav-link"' in home, "forside: blogg peker til /arkiv/")
check('href="/om/"' in home and 'href="/kontakt/"' in home and 'href="/personvern/"' in home,
      "forside: footerlenker")
check('class="skip-link" href="#main"' in home and 'id="main"' in home, "forside: skip-link")
check('name="viewport"' in read("404.html"), "404: viewport")

for rel in ("fotball.html", "forste-kamp.html"):
    page = read(rel)
    head = page.split('<div class="article-body">', 1)[0]
    check("Inneholder reklame" in head and "Contains advertising" in head,
          f"{rel}: reklamelinje over brødteksten")

om = read("om/index.html")
check("Jeg heter Nemine Steffensen" in om and "I'm Nemine Steffensen" in om, "om: kopi NO+EN")
check("Hvorfor jeg skriver? Det er noe med Vesterålen og Lofoten." in om
      and "Why do I write? There's just something about Vesterålen and Lofoten." in om
      and "Blue og Kriger har ikke lest bloggen. De foretrekker tur." in om
      and "Blue and Kriger haven't read the blog. They prefer walks." in om
      and "[PLACEHOLDER:" not in om and "<!--" not in om.split("<article", 1)[-1],
      "om: hvorfor-setning og hundevits, uten placeholder")
check('href="/kontakt/"' in om, "om lenker til /kontakt/")

kontakt = read("kontakt/index.html")
check(kontakt.count("mailto:nemine@nextelite.no") == 1, "kontakt: kun mailto")
check("tel:" not in kontakt and "<form" not in kontakt, "kontakt: ingen telefon eller skjema")
check("Neminee Steffensen ENK · org. no. 926 490 486" in kontakt,
      "kontakt: org-linje i brødteksten")
check("Skriv gjerne. Blue og Kriger svarer sjelden på e-post." in kontakt
      and "Feel free to write. Blue and Kriger rarely answer email." in kontakt,
      "kontakt: hundevits i brødteksten")

pv = read("personvern/index.html")
check("UTKAST, til juridisk sjekk" not in pv and "DRAFT, pending legal review" not in pv,
      "personvern: ingen utkast-banner")
check("[PLACEHOLDER: dato]" in pv and "[PLACEHOLDER: date]" in pv,
      "personvern: dato er fortsatt en synlig placeholder")
pv_article = pv.split("<article", 1)[-1].split("</article>", 1)[0]
check("TIL JURIDISK SJEKK" not in pv_article and "FOR LEGAL REVIEW" not in pv_article
      and "FOR LEGAL CHECK" not in pv_article and "NEMINE" not in pv_article
      and "<!--" not in pv_article,
      "personvern: ingen juridiske markører eller kommentarer")
check("Derfor har nettsiden ikke noe cookie-banner." in pv
      and "That's why the site has no cookie banner." in pv,
      "personvern: setningen om cookie-banner er med")
check("Ansvarlig for dataene er Neminee Steffensen ENK, org.nr. 926 490 486." in pv
      and "The data controller is Neminee Steffensen ENK, org. no. 926 490 486." in pv,
      "personvern: behandlingsansvarlig er fylt ut")
check("12 måneder etter at samtalen er avsluttet. Vi beholder den lenger bare hvis" in pv
      and "12 months after the conversation ends. We keep it longer only if" in pv,
      "personvern: e-postlagring er den ferdigsjekkede setningen")
check("/boxing/" not in pv and "boksesidene" not in pv,
      "personvern: bokseavsnitt fjernet")
check(pv.count('data-umami-optout') == 2, "personvern: egen av-knapp pluss footer")
check('aria-live="polite"' in pv and "Slå av besøksstatistikk" in pv
      and "Turn off visitor stats" in pv and "Slå på igjen" in pv,
      "personvern: umami-avmelding med bekreftelse")
check('classList.add("js")' in read("index.html")
      and 'contains("menu-ready")' in read("index.html")
      and ",3000)" in read("index.html")
      and "classList.add('menu-ready')" in read("assets/blog.js"),
      "head setter js med en gang og slipper den hvis menyen ikke blir klar")
check('href="/snake-oil.html"' in read("404.html")
      and 'href="snake-oil.html"' not in read("404.html"),
      "404: marquee-lenke er rot-absolutt")
for loc in ("/om/", "/kontakt/", "/personvern/"):
    check(f"<loc>{SITE}{loc}</loc>\n    <lastmod>" in read("sitemap.xml"),
          f"sitemap lastmod {loc}")
check("umami.disabled" in read("assets/blog.js") and "localStorage" in read("assets/blog.js"),
      "blog.js setter umami.disabled")

redirects = [
    "boxing/index.html", "boxing/boxing.html", "boxing/schedule.html",
    "boxing/the-space.html", "boxing/tagteach.html", "boxing/n3xt3lit3.html",
    "boxing/index-mobile.html", "boxing/boxing-mobile.html",
    "boxing/schedule-mobile.html", "boxing/the-space-mobile.html",
    "boxing/tagteach-mobile.html", "boxing/n3xt3lit3-mobile.html",
    "medlemskap/index.html",
]
for rel in redirects:
    page = read(rel)
    check('http-equiv="refresh" content="0; url=/"' in page, f"{rel}: meta refresh")
    check('rel="canonical" href="https://nextelite.no/"' in page, f"{rel}: canonical")
    check('name="robots" content="noindex"' in page, f"{rel}: noindex")
    check('href="/"' in page, f"{rel}: synlig fallback-lenke")

banned = ("Fjellveien", "22B", "68.3919", "15.0567")
hits = []
for dirpath, _, filenames in os.walk(ROOT):
    if "/.git" in dirpath.replace("\\", "/"):
        continue
    for name in filenames:
        if os.path.splitext(name)[1].lower() not in {".html", ".xml", ".css", ".js", ".json"}:
            continue
        path = os.path.join(dirpath, name)
        text = open(path, encoding="utf-8", errors="ignore").read()
        rel = os.path.relpath(path, ROOT)
        for word in banned:
            if word in text:
                hits.append(f"{word} in {rel}")
check(not hits, "ingen gateadresse eller koordinater i publisert output",
      "; ".join(hits[:6]))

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

# ── resultat ───────────────────────────────────

print()
if failures:
    print(f"RESULTAT: {len(failures)} FAIL, {passes} PASS")
    for f in failures:
        print(f"  FAIL: {f}")
    sys.exit(1)
print(f"RESULTAT: ALLE {passes} SJEKKER PASS")
