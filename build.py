#!/usr/bin/env python3
"""build.py — statisk generator for nextelite-blog.

Kjør: python3 build.py   (ren Python 3 stdlib, ingen pip-avhengigheter)

Leser content/posts/YYYY-MM-DD-slug.md (NO+EN i samme fil) og genererer:
  - <slug>.html        flate post-sider på eksakt dagens stier (URL-bevaring)
  - index.html         forsiden = nyeste post + post-nav (dagens semantikk)
  - arkiv/index.html   alle poster gruppert per år
  - arkiv/<år>.html    arkivside per år
  - links/index.html   foto-fri lenkeside; Nyeste innlegg peker på nyeste post
  - xrp-playbook/index.html  daglige videovalgt fra data/xrp-playbook.json
    (`updated` styrer synlig UPDATED-stempel og JSON-LD dateModified)
  - challenges/index.html  challenge-historikk med nyttårsaften-arkiv og bento-krysslenker
  - sitemap.xml        alle poster + arkiv + challenges/links/xrp-playbook + boxing/medlemskap
  - feed.xml           RSS 2.0

To markup-varianter, bevart 1:1 fra de to originale JS-rendererne:
  - "index"-varianten (renderBlog i gamle index.html): brukt av pakken-kom
    + fotball. Default. Blokk-tekst escapes som default (BLOCKER-001);
    blokker med `html: true` settes inn rått (legitim markup: lenker,
    strong — rå-med-vilje, eksplisitt per blokk).
  - "vega"-varianten (renderPost i forste-kamp.html): escapeHtml på all
    tekst, body-klasse v-vega for scopede CSS-avvik. Velges med
    `variant: vega` i frontmatter.

Begge språk emittes statisk som <span class="l-no">/<span class="l-en">
inni samme element; assets/blog.js + blog.css bytter synlighet.
"""

import datetime
import hashlib
import json
import os
import re
import sys
from email.utils import format_datetime
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
POSTS_DIR = os.path.join(ROOT, "content", "posts")
TEMPLATES_DIR = os.path.join(ROOT, "templates")

SITE = "https://nextelite.no"
SITE_NAME = "nextelite"
SITE_DESCRIPTION = "nextelite. boxing, protocol, art. en blogg fra vesteralen."
SITE_FOOTER_LABEL = "uke 1 / 2026"  # forsidens live footer-tekst i dag
PUBLISHER_LOGO = SITE + "/img/boxing-topten-mirror.jpg"

# Kanonisk spilleliste-kort: vises paa ALLE poster + forside (CEO 260722).
# Poster med egen ::spotify-card-blokk bruker sin egen; resten faller til denne.
SITE_PLAYLIST = {
    "title": "Week 1",
    "image": "img/baklengs-spotify-week1.jpg",
    "href": "https://open.spotify.com/playlist/1bag4cb83tQ1TxEwUqUJOL",
}

# Antall duplikater av marquee-item for sømløs translateX(-50%) loop.
# 6 tilsvarer ~2x desktop-viewport-bredde ved typisk item-lengde — nok
# horisontal luft for jevn animasjon uten hakk (enc0re REVIEW-260709 LOW).
MARQUEE_LOOP_COPIES = 6

# Statisk innhold utenfor bloggen — inn i sitemap (Krav 7d).
# personvern/ og salgsbetingelser/ er fjernet fra nettstedet.
STATIC_SECTIONS = [
    "/boxing/",
    "/medlemskap/",
]


# ─────────────────────────────────────────────
# Parsing
# ─────────────────────────────────────────────

def parse_kv(line, path, lineno):
    m = re.match(r"^([a-z][a-z0-9_]*): ?(.*)$", line)
    if not m:
        sys.exit(f"{path}:{lineno}: forventet 'key: value', fikk: {line!r}")
    return m.group(1), m.group(2)


def parse_post(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    if lines[0] != "---":
        sys.exit(f"{path}: mangler frontmatter '---'")
    meta = {}
    i = 1
    while lines[i] != "---":
        k, v = parse_kv(lines[i], path, i + 1)
        meta[k] = v
        i += 1
    i += 1

    blocks = []
    cur = None
    for lineno in range(i, len(lines)):
        line = lines[lineno]
        if line.startswith("::"):
            cur = {"type": line[2:].strip()}
            blocks.append(cur)
        elif line.strip() == "":
            cur = None
        else:
            if cur is None:
                sys.exit(f"{path}:{lineno + 1}: tekst utenfor blokk: {line!r}")
            k, v = parse_kv(line, path, lineno + 1)
            cur[k] = v

    required = ("slug", "date", "title_no", "title_en", "description")
    for k in required:
        if k not in meta:
            sys.exit(f"{path}: mangler frontmatter-felt {k!r}")
    # affiliate: true -> Forbrukertilsynet-merkingsplikt. Posten MAA ha
    # minst én ::disclosure-blokk. Et glemt disclosure-flagg er en
    # legal/compliance-risiko, ikke en stil-feil, så build-feil er
    # den eneste forsvarbare gaten.
    if str(meta.get("affiliate", "")).strip().lower() in ("true", "yes", "1"):
        if not any(b["type"] == "disclosure" for b in blocks):
            sys.exit(
                f"{path}: 'affiliate: true' i frontmatter krever minst én "
                f"::disclosure-blokk i posten (Forbrukertilsynet-merkingsplikt)."
            )
    meta["_date"] = datetime.date.fromisoformat(meta["date"])
    # Optional `updated` is an explicit ISO date. Visible Last updated
    # renders only when this date is strictly after `date`. Do not infer
    # it from `modified` or from file mtime.
    if "updated" in meta:
        try:
            meta["_updated"] = datetime.date.fromisoformat(meta["updated"])
        except ValueError:
            sys.exit(
                f"{path}: ugyldig updated {meta['updated']!r} "
                "(forventet YYYY-MM-DD)"
            )
        if meta["_updated"] < meta["_date"]:
            sys.exit(
                f"{path}: updated {meta['updated']} er før date {meta['date']}"
            )
    meta["_blocks"] = blocks
    meta["_path"] = path
    return meta


# ─────────────────────────────────────────────
# Hjelpere
# ─────────────────────────────────────────────

def esc(s):
    """Identisk med escapeHtml() i forste-kamp.html."""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


def attr(s):
    """Trygg attributt-verdi (samme tegnsett som esc)."""
    return esc(s)


def bi(no, en):
    """Begge språk i samme element. CSS skjuler det inaktive."""
    if no == en:
        return no
    return f'<span class="l-no">{no}</span><span class="l-en">{en}</span>'


def bi_esc(no, en):
    return bi(esc(no), esc(en))


def esc_text(s):
    """Tekst-node-escaping (&, <, >). Kvoter er ufarlige utenfor attributter
    — bevarer apostrofer byte-likt i eksisterende poster."""
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def bi_text(no, en):
    return bi(esc_text(no), esc_text(en))


def block_bi(b, no_key="no", en_key="en"):
    """Blokk-tekst i index-varianten. Escaped som default (BLOCKER-001).
    `html: true` på blokken = rå-med-vilje (legitim markup i innholdet)."""
    if b.get("html") == "true":
        return bi(b[no_key], b[en_key])
    return bi_text(b[no_key], b[en_key])


def bi_attr(name, no, en, default_lang="no"):
    """Attributt med JS-byttbar tospråklighet (alt / aria-label)."""
    base = no if default_lang == "no" else en
    if no == en:
        return f' {name}="{attr(base)}"'
    return (f' {name}="{attr(base)}" data-{name.replace("aria-label", "aria")}-no="{attr(no)}"'
            f' data-{name.replace("aria-label", "aria")}-en="{attr(en)}"')


def oslo_offset(d):
    """Europe/Oslo UTC-offset for en dato (siste søndag mars→oktober = CEST)."""
    def last_sunday(year, month):
        last = datetime.date(year, month, 31 if month in (3, 10) else 30)
        return last - datetime.timedelta(days=(last.weekday() + 1) % 7)
    if last_sunday(d.year, 3) <= d < last_sunday(d.year, 10):
        return "+02:00", datetime.timezone(datetime.timedelta(hours=2))
    return "+01:00", datetime.timezone(datetime.timedelta(hours=1))


def canonical_url(post):
    return f"{SITE}/{post['slug']}"


def read_template(name):
    with open(os.path.join(TEMPLATES_DIR, name), encoding="utf-8") as f:
        return f.read()


def write_out(relpath, content):
    path = os.path.join(ROOT, relpath)
    os.makedirs(os.path.dirname(path) or ROOT, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  wrote {relpath}")


# ─────────────────────────────────────────────
# Markup-varianter: nav
# ─────────────────────────────────────────────

def nav_html(variant, page, root=""):
    """Site-nav. variant: 'index' | 'vega'. page: 'home' | 'post' | 'arkiv'."""
    if variant == "vega":
        return f'''<nav>
  <div class="nav-left">
    <a href="{root}index.html" class="nav-link" data-no="blogg" data-en="blog">blogg</a>
  </div>
  <a href="{root}index.html" class="nav-logo">nextelite</a>
  <div class="nav-right">
    <div class="lang-toggle desktop-lang">
      <button class="lang-btn active" data-lang-btn="no">NO</button>
      <span class="lang-sep">/</span>
      <button class="lang-btn" data-lang-btn="en">EN</button>
    </div>
  </div>
  <div class="lang-toggle mobile-lang">
    <button class="lang-btn active" data-lang-btn="no">NO</button>
    <span class="lang-sep">/</span>
    <button class="lang-btn" data-lang-btn="en">EN</button>
  </div>
</nav>'''
    # index-varianten. Forsiden: blogg → arkiv/.
    # Logo peker til forsiden. protokoll og om er fjernet: ingen sider finnes.
    blogg_href = "arkiv/" if page == "home" else f"{root}index.html"
    logo_href = "/" if page == "home" else f"{root}index.html"
    return f'''<nav>
  <div class="nav-left">
    <a href="{blogg_href}" class="nav-link" data-no="blogg" data-en="blog">blogg</a>
  </div>
  <a href="{logo_href}" class="nav-logo">nextelite</a>
  <div class="nav-right">
    <div class="lang-toggle desktop-lang">
      <button class="lang-btn active" data-lang-btn="no">NO</button>
      <span class="lang-sep">/</span>
      <button class="lang-btn" data-lang-btn="en">EN</button>
    </div>
  </div>
  <div class="lang-toggle mobile-lang">
    <button class="lang-btn active" data-lang-btn="no">NO</button>
    <span class="lang-sep">/</span>
    <button class="lang-btn" data-lang-btn="en">EN</button>
  </div>
</nav>'''


# ─────────────────────────────────────────────
# Markup-varianter: marquee (announcement bar, index only)
# ─────────────────────────────────────────────

def marquee_html(latest, root=""):
    """Announcement-bånd øverst på forsiden — «hei fra vesterålen <3 ny post · <lenke>».
    Selv-oppdaterende: tittel + slug kommer fra nyeste post (posts[0] etter dato-sort).
    Portert fra rhode-staging (l1ft0ff / Mission Cassini) og oversatt til publisert-
    designets språk (Inter, tokens, l-no/l-en bilingual). Sitewide fra
    2026-07-19 (CEO): forside, post- og arkiv-sider, alltid lenke til nyeste post.
    Sømløs loop: samme item duplisert 6 ganger så translateX(-50%) løper uten hakk.
    Prefers-reduced-motion: CSS + JS begge stopper animasjonen (rhode hadde bare
    duration-squish — dispatch krevde ekte static). Pause-knapp er 44x44 touch-target."""
    slug = latest["slug"]
    title_no = latest["title_no"]
    title_en = latest["title_en"]
    href = f"{root}{attr(slug)}.html"
    # `&lt;3` = the <3 glyph. Escaped tekst-node (esc_text-mekanikk) så
    # posten-tittel-endring aldri kan bryte ut av span-kontekst.
    ny_post = bi("ny post", "new post")
    hei = bi("hei fra vesterålen", "hi from vesterålen")
    heart = '<span class="marquee__heart" aria-hidden="true">&lt;3</span>'

    def build_item(is_copy):
        """Ett bånd-item. is_copy=True → aria-hidden + tabindex=-1 på lenken
        så duplikatene (2..N) ikke annonseres 6 ganger av skjermleser og
        heller ikke er tabbable (vrd1ct QA BUG-002 fix)."""
        hidden_attr = ' aria-hidden="true"' if is_copy else ''
        link_tab = ' tabindex="-1"' if is_copy else ''
        link_html = (f'<a href="{href}" class="marquee__link"{link_tab}>'
                     f'{bi_text(title_no, title_en)}</a>')
        return (f'<span class="marquee__item"{hidden_attr}>{hei}&nbsp;'
                f'{heart}&nbsp;{ny_post}&nbsp;·&nbsp;{link_html}</span>')

    # Første er live-item (skjermleser + tab-order). Resten er visuell fyll.
    first_item = build_item(is_copy=False)
    copy_item = build_item(is_copy=True)
    viewport_items = "\n      ".join(
        [first_item] + [copy_item] * (MARQUEE_LOOP_COPIES - 1)
    )
    aside_aria = bi_attr("aria-label", "siste post", "latest post")
    return f'''<!-- MARQUEE — annonseringsbånd for nyeste post. Portert fra
     rhode-staging 2026-07-09 (Mission Marquee). Slug/tittel er build-time-
     generert fra posts[0]; oppdaterer seg selv når ny post ships.
     Synlig pause-button fjernet 2026-07-19 (CEO-korreksjon); pause-mekanisme
     nå usynlig: hover/touch/focus-within pauser animasjonen (WCAG 2.2.2
     dekket via CSS :hover + :focus-within + JS touchstart/end + prefers-
     reduced-motion runtime i blog.js). -->
<aside class="marquee"{aside_aria}>
  <div class="marquee__viewport">
      {viewport_items}
  </div>
</aside>'''


# ─────────────────────────────────────────────
# Markup-varianter: artikkelkropp
# ─────────────────────────────────────────────

def post_nav_html(other, root=""):
    """Kryss-lenke til neste eldre post (med wrap). Markup fra renderBlog."""
    title_no = other.get("nav_title_no", other["title_no"])
    title_en = other.get("nav_title_en", other["title_en"])
    date_no = other.get("nav_date_label_no", other.get("date_label_no", other["date"]))
    date_en = other.get("nav_date_label_en", other.get("date_label_en", other["date"]))
    return f'''<div class="post-nav fade-in" role="navigation" aria-label="Andre innlegg" data-aria-no="Andre innlegg" data-aria-en="Other posts">
    <a href="{root}{other["slug"]}.html" class="post-nav-link">
      <span class="post-nav-label">{bi("les også", "also read")}</span>
      <span class="post-nav-title">{bi_text(title_no, title_en)}</span>
      <span class="post-nav-date">{bi_text(date_no, date_en)}</span>
    </a>
  </div>'''


DESKTOP_MEDIA_FRAMES = {"natural", "portrait", "hero", "tall", "ponytail", "vest"}


def desktop_frame_class(value):
    """Named editorial frames carry the approved phone composition to desktop."""
    if not value:
        return ""
    if value not in DESKTOP_MEDIA_FRAMES:
        raise ValueError(f"unknown desktop media frame: {value!r}")
    return "media-frame--" + value


def media_dimensions(block):
    """Optional intrinsic dimensions reserve a proportional box before lazy load."""
    if not (block.get("width") and block.get("height")):
        return ""
    width, height = int(block["width"]), int(block["height"])
    if width < 1 or height < 1:
        raise ValueError("media dimensions must be positive integers")
    return f' width="{width}" height="{height}"'


def render_editorial_block(b, escape_all=False, chapter_index=False):
    """Numbered entries use number/title_no/title_en/no/en.

    ordered-list no/en values are matching JSON arrays of plain-text items.
    Both renderers share this markup; Vega keeps its text-only contract.
    """
    def bilingual(no_key="no", en_key="en"):
        return bi_text(b[no_key], b[en_key]) if escape_all else block_bi(b, no_key, en_key)

    if b["type"] == "numbered-entry":
        number = int(b["number"])
        if number < 1:
            raise ValueError("numbered-entry requires a positive number")
        anchor = f' id="protocol-entry-{number:02d}" data-chapter-entry="true"' if chapter_index else ""
        counter = "" if chapter_index else f'<span class="protocol-entry-number">{number:02d}</span>'
        return f'''<section class="protocol-entry fade-in"{anchor}>
          <h3 class="protocol-entry-heading">{counter}<span>{bilingual("title_no", "title_en")}</span></h3>
          <p>{bilingual()}</p>
        </section>'''
    if b["type"] == "ordered-list":
        items_no, items_en = json.loads(b["no"]), json.loads(b["en"])
        if (not isinstance(items_no, list) or not isinstance(items_en, list)
                or not items_no or len(items_no) != len(items_en)
                or not all(isinstance(item, str) for item in items_no + items_en)):
            raise ValueError("ordered-list requires matching nonempty arrays of strings")
        items = "".join(f'<li>{bi_text(no, en)}</li>' for no, en in zip(items_no, items_en))
        return f'<div class="fade-in"><ol class="editorial-list">{items}</ol></div>'
    raise ValueError(f"unsupported editorial block: {b['type']}")


def render_index_body(post, other):
    """Artikkelkropp, index-varianten (renderBlog 1:1, statisk tospråklig)."""
    m = post
    html = []

    # ::disclosure standing pattern (CEO 2026-07-18): mini-linje (whisper) rett
    # etter header + full <aside class="affiliate-disclosure"> RETT ETTER foerste
    # figure. build.py auto-flytter aside-plasseringen slik at source-rekkefolgen
    # av ::disclosure blir irrelevant. Whisper-tekst overstyres per-post via
    # whisper_no/whisper_en pa selve disclosure-blokken; ellers default under.
    disclosure_block = next(
        (b for b in m["_blocks"] if b["type"] == "disclosure"), None
    )

    # header (fra frontmatter — tilsvarer 'header'-blokken).
    # CEO 2026-07-19 for post 4: disclosure kan sette byline_marker_no/en
    # (f.eks. "REKLAME") som appendes til byline paa én kombinert linje —
    # grn//red-spec at markoren alltid er i foerste viewport (header-blokka).
    # Uten byline_marker: bevar 2-linje default header (backward-compat).
    byline_marker_no = ""
    byline_marker_en = ""
    if disclosure_block is not None:
        byline_marker_no = disclosure_block.get("byline_marker_no", "")
        byline_marker_en = disclosure_block.get("byline_marker_en", "")
    if byline_marker_no or byline_marker_en:
        no_parts = [m["kicker_no"], m["date_label_no"]]
        if byline_marker_no:
            no_parts.append(byline_marker_no)
        en_parts = [m["kicker_en"], m["date_label_en"]]
        if byline_marker_en:
            en_parts.append(byline_marker_en)
        # Middle-dot U+00B7 separator (typografisk byline-mønster).
        combined_no = " · ".join(no_parts)
        combined_en = " · ".join(en_parts)
        html.append(f'''<div class="fade-in">
          <p class="article-meta">{bi_text(combined_no, combined_en)}</p>
          <h1 class="article-title">{bi_text(m["title_no"], m["title_en"])}</h1>{post_last_updated_html(m)}
        </div>''')
    else:
        html.append(f'''<div class="fade-in">
          <p class="article-meta">{bi_text(m["kicker_no"], m["kicker_en"])}</p>
          <h1 class="article-title">{bi_text(m["title_no"], m["title_en"])}</h1>
          <p class="article-meta article-meta--date">{bi_text(m["date_label_no"], m["date_label_en"])}</p>{post_last_updated_html(m)}
        </div>''')
    html.append('<div class="article-body">')

    # Whisper-linje (typografisk hvisken, ikke banner). Foerste ting leseren
    # moeter. Muted --text-light, 12px, ingen boks/ramme. Full aside kommer
    # rett etter foerste figure. Emiteres kun naar ::disclosure eksisterer
    # OG blokka ikke har suppress_whisper: true (CEO 2026-07-19 for post 4:
    # aside alene under hero er tilstrekkelig annonse-anker, dobbel plassering
    # er off UI. Post 3 uendret — den mangler suppress_whisper-flagg).
    if disclosure_block is not None:
        _suppress_val = str(disclosure_block.get("suppress_whisper", "")).lower()
        suppress_whisper = _suppress_val in ("true", "yes", "1")
        if not suppress_whisper:
            whisper_no = disclosure_block.get(
                "whisper_no",
                "Reklame: innlegget inneholder annonselenker og rabattkode."
            )
            whisper_en = disclosure_block.get(
                "whisper_en",
                "Ad disclosure: this post contains affiliate links and a discount code."
            )
            html.append(
                '<p class="affiliate-whisper fade-in" role="note" aria-label="Reklame">'
                + bi_text(whisper_no, whisper_en)
                + '</p>'
            )

    def _render_disclosure_aside(b):
        """Full disclosure-aside. Bevart 1:1 fra tidligere elif-gren."""
        inner_parts = []
        i = 1
        while b.get(f"p{i}_no"):
            inner_parts.append(f"<p>{block_bi(b, f'p{i}_no', f'p{i}_en')}</p>")
            i += 1
        inner = "".join(inner_parts) if inner_parts else block_bi(b)
        return (
            f'<aside class="affiliate-disclosure fade-in" role="note"'
            f' aria-label="Reklame">{inner}</aside>'
        )

    disclosure_pending = disclosure_block is not None

    def _flush_disclosure_after_figure():
        """Kall RETT ETTER en figure-emit (image/video/image-pair). Emiterer
        aside-en akkurat en gang, uansett hvor mange figurer som foelger."""
        nonlocal disclosure_pending
        if disclosure_pending:
            html.append(_render_disclosure_aside(disclosure_block))
            disclosure_pending = False

    use_chapter_index = m.get("entry_layout") == "chapter-index"
    emit_chapter_nav = use_chapter_index and str(m.get("chapter_nav", "true")).strip().lower() not in (
        "false", "no", "0"
    )
    if use_chapter_index:
        numbers = [int(entry["number"]) for entry in m["_blocks"] if entry["type"] == "numbered-entry"]
        if len(numbers) != len(set(numbers)):
            raise ValueError("chapter-index requires page-wide unique entry numbers")
    for block_index, b in enumerate(m["_blocks"]):
        t = b["type"]
        if t == "disclosure":
            # Emiteres auto rett etter foerste figure. Aldri i source-rekkefolge.
            continue
        if t == "paragraph":
            # Bilingual paragrafer: standard-mønster (både no+en) rendrer som
            # ett <p> med .l-no/.l-en-spans inne. Single-språk-blokker (fra
            # kladd med separate NO/EN-avsnitt) rendrer som ett <p> med
            # klasse .l-no eller .l-en så CSS-language-toggle skjuler hele
            # avsnittet i motsatt språk (ikke bare innholdet).
            has_no = b.get("no") is not None
            has_en = b.get("en") is not None
            if has_no and has_en:
                html.append(f'''<div class="fade-in">
          <p>{block_bi(b)}</p>
        </div>''')
            elif has_no:
                content = b["no"] if b.get("html") == "true" else esc_text(b["no"])
                html.append(f'''<div class="fade-in">
          <p class="l-no">{content}</p>
        </div>''')
            elif has_en:
                content = b["en"] if b.get("html") == "true" else esc_text(b["en"])
                html.append(f'''<div class="fade-in">
          <p class="l-en">{content}</p>
        </div>''')
        elif t in ("numbered-entry", "ordered-list"):
            html.append(render_editorial_block(b, chapter_index=use_chapter_index))
        elif t == "tagline-code":
            html.append(f'''<div class="fade-in">
          <p class="tagline tagline-code">{block_bi(b)}</p>
        </div>''')
        elif t == "tagline-statement":
            html.append(f'''<div class="fade-in">
          <p class="tagline-statement">{block_bi(b)}</p>
        </div>''')
        elif t == "section-label":
            entries = []
            if use_chapter_index:
                for following in m["_blocks"][block_index + 1:]:
                    if following["type"] == "section-label":
                        break
                    if following["type"] == "numbered-entry":
                        entries.append(following)
            index_html = ""
            if entries and emit_chapter_nav:
                links = "".join(
                    f'<a href="#protocol-entry-{int(entry["number"]):02d}">'
                    f'<span>{int(entry["number"]):02d}</span>'
                    f'<span>{block_bi(entry, "title_no", "title_en")}</span></a>'
                    for entry in entries
                )
                index_html = ('<div class="protocol-chapter-index" role="navigation"'
                              ' aria-label="I dette kapittelet" data-aria-no="I dette kapittelet"'
                              ' data-aria-en="In this chapter">' + links + '</div>')
            chapter_class = " protocol-chapter" if entries else ""
            html.append(f'''<div class="section-heading-block fade-in{chapter_class}">
          <h2 class="section-label">{block_bi(b)}</h2>{index_html}
        </div>''')
        elif t == "pull-quote":
            html.append(f'''<div class="fade-in">
          <p class="pull-quote">{block_bi(b)}</p>
        </div>''')
        elif t == "image":
            style = op_class(b.get("object_position"), desktop_frame_class(b.get("desktop_frame")))
            # hero: true -> ubeskaaret hoyde (post 4 parkert-havna CEO 260718).
            # Legger til .article-image--hero-full som overrider max-height 50vh.
            hero_cls = " article-image--hero-full" if str(b.get("hero", "")).lower() == "true" else ""
            fig = (f'<figure class="article-image{hero_cls} fade-in">\n'
                   f'          <img src="{attr(b["src"])}"{media_dimensions(b)}{bi_attr("alt", b["alt_no"], b["alt_en"])} loading="lazy"{style}>')
            if b.get("caption_no"):
                fig += f'<figcaption>{block_bi(b, "caption_no", "caption_en")}</figcaption>'
            fig += "</figure>"
            html.append(fig)
            _flush_disclosure_after_figure()
        elif t == "video":
            poster = f' poster="{attr(b["poster"])}"' if b.get("poster") else ""
            muted = " muted" if b.get("audio") == "false" else ""
            style = op_class(b.get("object_position"), desktop_frame_class(b.get("desktop_frame")))
            aria = bi_attr("aria-label", b.get("alt_no", ""), b.get("alt_en", "")) if b.get("alt_no") else ' aria-label=""'
            # preload: default "metadata" (post 3 mirror-selfie backward compat);
            # optional block-level override for research-spec compliance (post 4:
            # preload="none" per d33p-visual-density-research 260705).
            preload = attr(b.get("preload", "metadata"))
            # hero: true -> ubeskaaret hoyde (post 4 ponytail hero video CEO 260719).
            # CSS .article-image--hero-full-regelen daekker allerede video via
            # doble-selektor `.article-image--hero-full img, .article-image--hero-full video`.
            hero_cls = " article-image--hero-full" if str(b.get("hero", "")).lower() == "true" else ""
            # webm_src: optional secondary source for WebM fallback (d33p-research).
            # Naar satt, bruk <source>-children i stedet for src-attributt paa <video>.
            # Ellers: bevar postens 3 single-src-attributt-mønster uendret.
            webm_src = b.get("webm_src", "").strip()
            if webm_src:
                sources = (
                    f'<source src="{attr(webm_src)}" type="video/webm">'
                    f'<source src="{attr(b["src"])}" type="video/mp4">'
                )
                fig = (f'<figure class="article-image{hero_cls} fade-in">\n'
                       f'          <video{poster}{media_dimensions(b)} controls preload="{preload}" playsinline{muted}{aria}{style}>{sources}</video>')
            else:
                fig = (f'<figure class="article-image{hero_cls} fade-in">\n'
                       f'          <video src="{attr(b["src"])}"{poster}{media_dimensions(b)} controls preload="{preload}" playsinline{muted}{aria}{style}></video>')
            if b.get("caption_no"):
                fig += f'<figcaption>{block_bi(b, "caption_no", "caption_en")}</figcaption>'
            fig += "</figure>"
            html.append(fig)
            _flush_disclosure_after_figure()
        elif t == "image-pair":
            fig = '<figure class="image-pair fade-in">'
            n = 1
            while b.get(f"src_{n}"):
                fig += f'<img src="{attr(b[f"src_{n}"])}"{op_class(None, desktop_frame_class(b.get(f"desktop_frame_{n}")))}{bi_attr("alt", b[f"alt_{n}_no"], b[f"alt_{n}_en"])} loading="lazy">'
                n += 1
            if b.get("caption_no"):
                fig += f'<figcaption>{block_bi(b, "caption_no", "caption_en")}</figcaption>'
            fig += "</figure>"
            html.append(fig)
            _flush_disclosure_after_figure()
        elif t == "spotify-card":
            # Statisk lenke-kort (aldri iframe/embed per GDPR-prinsipp).
            # CEO 260719 restyle: Spotify-feeling layout — moerkt kort, stort artwork,
            # tydelig tekst-hierarki. Vertikal stack (cover paa topp, tekst nederst)
            # istedenfor tidligere horisontal cream-warm design (CEO screenshot viste
            # kortet med usynlig tekst i grå stripe — restyle med div-nodes for
            # sikker block-level layout, ikke inline spans som feilkollapser).
            title = block_bi(b, "title_no", "title_en")
            subtitle = block_bi(b, "subtitle_no", "subtitle_en")
            has_label = b.get("label_no") is not None or b.get("label_en") is not None
            label_html = ""
            if has_label:
                label_html = f'<h2 class="section-label">{block_bi(b, "label_no", "label_en")}</h2>\n  '
            href = attr(b["href"])
            img_src = attr(b["image"])
            img_alt = bi_attr("alt", b.get("image_alt_no", ""), b.get("image_alt_en", "")) if b.get("image_alt_no") else ' alt=""'
            source_text = esc_text(b.get("source", "Spotify"))
            html.append(
                f'<div class="spotify-card-wrap fade-in">\n'
                f'  {label_html}<a class="spotify-card" href="{href}" rel="noopener" target="_blank">\n'
                f'    <img class="spotify-card__cover" src="{img_src}"{img_alt} loading="eager" decoding="async">\n'
                f'    <div class="spotify-card__title">{title}</div>\n'
                f'    <div class="spotify-card__subtitle">{subtitle}</div>\n'
                f'    <div class="spotify-card__source">{source_text}</div>\n'
                f'  </a>\n'
                f'</div>'
            )
        elif t == "sign-off":
            # Safety-flush: post uten figurer far aside-en her, foer sign-off.
            _flush_disclosure_after_figure()
            # Signatur: lite hult hjerte i border-farge, forskjovet til siden (CEO 260720).
            html.append('''<div class="fade-in">
          <p class="sign-off"><svg class="sign-off-heart" viewBox="0 0 204.193381 204.000000" fill="currentColor" aria-hidden="true"><g transform="translate(-62.599879,212.000000) scale(0.100000,-0.100000)"><path d="M925 2106 c-51 -19 -118 -62 -151 -98 -40 -41 -104 -142 -104 -162 0 -8 -4 -17 -9 -20 -32 -20 -48 -306 -22 -416 20 -88 69 -209 121 -295 16 -27 37 -63 46 -80 29 -52 138 -197 177 -234 20 -20 37 -40 37 -44 0 -5 57 -72 126 -150 70 -78 149 -167 175 -197 27 -30 95 -113 150 -183 56 -71 112 -132 126 -138 13 -5 42 -9 63 -9 30 0 43 6 63 30 14 16 29 40 32 52 8 27 29 75 62 143 26 52 158 245 278 404 38 51 81 110 95 130 35 51 79 109 117 155 18 22 33 43 33 48 0 4 24 41 53 81 114 156 192 302 203 380 3 23 14 53 24 67 9 14 20 41 24 60 22 113 28 175 21 244 -6 66 -11 80 -36 105 -16 16 -29 36 -29 44 0 19 -26 41 -86 71 -41 21 -67 26 -122 26 -39 0 -74 -4 -77 -10 -3 -5 -16 -10 -29 -10 -30 0 -149 -62 -212 -111 -57 -44 -178 -172 -221 -234 -38 -55 -60 -94 -126 -218 -11 -21 -23 -35 -27 -30 -4 4 -27 51 -51 103 -58 126 -99 190 -178 278 -67 75 -177 162 -205 162 -8 0 -17 4 -21 9 -8 14 -65 41 -86 41 -10 0 -21 5 -24 10 -8 13 -172 11 -210 -4z m1508 -196 c13 -11 28 -31 31 -45 10 -40 -14 -162 -49 -250 -7 -16 -18 -45 -25 -64 -21 -53 -94 -179 -149 -258 -28 -39 -51 -76 -51 -82 0 -5 -6 -14 -14 -18 -12 -7 -123 -160 -274 -377 -113 -162 -209 -313 -231 -361 -20 -45 -61 -56 -61 -17 0 10 -18 40 -41 67 -22 27 -45 58 -51 69 -6 11 -57 74 -112 139 -56 64 -119 139 -141 166 -22 27 -83 100 -135 162 -116 137 -143 176 -201 284 -18 33 -36 67 -40 75 -19 34 -39 115 -45 178 -11 118 23 227 89 285 27 24 39 27 99 27 37 0 70 -4 73 -10 3 -5 13 -10 21 -10 28 0 155 -102 219 -177 36 -42 65 -81 65 -86 0 -6 6 -18 14 -26 25 -30 106 -201 106 -226 0 -7 4 -16 9 -19 5 -3 11 -23 14 -43 2 -21 11 -63 20 -94 9 -30 19 -79 23 -108 10 -74 40 -115 87 -119 32 -3 39 1 55 28 11 17 22 61 26 98 4 37 11 83 16 102 5 19 17 67 25 105 9 39 30 97 46 129 16 33 29 63 29 69 0 5 10 23 23 40 12 17 27 39 32 48 31 52 100 131 151 175 130 111 178 139 259 154 61 11 61 11 88 -10z"/></g></svg></p>
        </div>''')
            html.append("</div>")  # lukk .article-body
        else:
            sys.exit(f"{m['_path']}: ukjent blokktype i index-variant: {t!r}")

    html.append(post_nav_html(other))
    return "".join(html)


def render_vega_body(post, other):
    """Artikkelkropp, vega-varianten (renderPost 1:1, escapeHtml på all tekst)."""
    m = post
    html = []

    # hero (fra frontmatter)
    html.append(f'''<div class="fade-in">
          <p class="article-meta">{bi_esc(m["kicker_no"], m["kicker_en"])}</p>
          <h1 class="article-title">{bi_esc(m["title_no"], m["title_en"])}</h1>
          <p class="article-meta article-meta--date">{bi_esc(m["date_label_no"], m["date_label_en"])}</p>{post_last_updated_html(m, escape_all=True)}
        </div>''')
    html.append(f'''<figure class="article-header-image fade-in">
          <img src="{attr(m["header_image"])}"{op_class(None, desktop_frame_class(m.get("header_frame")))}{bi_attr("alt", m["header_image_alt_no"], m["header_image_alt_en"])} loading="eager">
          <figcaption>{bi_esc(m["header_image_caption_no"], m["header_image_caption_en"])}</figcaption>
        </figure>''')
    html.append('<div class="article-body">')

    for b in m["_blocks"]:
        t = b["type"]
        if t == "paragraph":
            html.append(f'<div class="fade-in"><p>{bi_esc(b["no"], b["en"])}</p></div>')
        elif t in ("numbered-entry", "ordered-list"):
            html.append(render_editorial_block(b, escape_all=True))
        elif t == "section-label":
            html.append(f'<div class="section-heading-block fade-in"><h2 class="section-label">{bi_esc(b["no"], b["en"])}</h2></div>')
        elif t == "tagline-statement":
            html.append(f'<div class="fade-in"><p class="tagline-statement">{bi_esc(b["no"], b["en"])}</p></div>')
        elif t == "tagline-code":
            html.append(f'<div class="fade-in"><p class="tagline-code">{bi_esc(b["no"], b["en"])}</p></div>')
        elif t == "pull-quote":
            html.append(f'<div class="fade-in"><p class="pull-quote">{bi_esc(b["no"], b["en"])}</p></div>')
        elif t == "image":
            fig = (f'<figure class="article-image fade-in">\n'
                   f'          <img src="{attr(b["src"])}"{op_class(None, desktop_frame_class(b.get("desktop_frame")))}{bi_attr("alt", b["alt_no"], b["alt_en"])} loading="lazy">')
            if b.get("caption_no"):
                fig += f'<figcaption>{bi_esc(b["caption_no"], b["caption_en"])}</figcaption>'
            fig += "</figure>"
            html.append(fig)
        elif t == "video":
            poster = attr(b.get("poster", ""))
            video_class = op_class(None, ("article-video--tall " + desktop_frame_class(b.get("desktop_frame"))).strip())
            fig = (f'<figure class="article-image fade-in">\n'
                   f'          <video src="{attr(b["src"])}" poster="{poster}" controls playsinline preload="metadata" '
                   f'{video_class}></video>')
            if b.get("caption_no"):
                fig += f'<figcaption>{bi_esc(b["caption_no"], b["caption_en"])}</figcaption>'
            fig += "</figure>"
            html.append(fig)
        elif t == "post-footer":
            html.append(f'<div class="post-footer fade-in">{bi_esc(b["no"], b["en"])}</div>')
            html.append("</div>")  # lukk .article-body
        else:
            sys.exit(f"{m['_path']}: ukjent blokktype i vega-variant: {t!r}")

    html.append(post_nav_html(other))
    return "".join(html)


# ─────────────────────────────────────────────
# Head-metadata + JSON-LD
# ─────────────────────────────────────────────

def og_image_abs(post):
    img = post["og_image"]
    return img if img.startswith("http") else f"{SITE}/{img}"


def og_image_extra(post):
    out = ""
    if post.get("og_image_width"):
        out += f'<meta property="og:image:width" content="{attr(post["og_image_width"])}">\n'
        out += f'<meta property="og:image:height" content="{attr(post["og_image_height"])}">\n'
    if post.get("og_image_alt"):
        out += f'<meta property="og:image:alt" content="{attr(post["og_image_alt"])}">\n'
    return out


def jsonld_for_post(post):
    blogposting = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title_no"],
        "author": {"@type": "Person", "name": "Neminee", "url": SITE},
        "datePublished": post["date"],
        "dateModified": post_date_modified(post),
        "image": og_image_abs(post),
        "publisher": {
            "@type": "Organization",
            "name": SITE_NAME,
            "logo": {"@type": "ImageObject", "url": PUBLISHER_LOGO},
        },
        "description": post["description"],
        "inLanguage": ["nb", "en"],
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url(post)},
    }
    if post.get("keywords"):
        blogposting["keywords"] = post["keywords"]
    if post.get("section"):
        blogposting["articleSection"] = post["section"]
    breadcrumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": SITE},
            {"@type": "ListItem", "position": 2, "name": post["title_no"],
             "item": canonical_url(post)},
        ],
    }
    # `</` → `<\/` er standard JSON-in-script-mitigering: hindrer at et
    # `</script>` i frontmatter-tekst stenger script-blokken tidlig.
    # JSON-spec tillater \/ — payloaden er semantisk identisk.
    return (
        '<script type="application/ld+json">\n'
        + json.dumps(blogposting, indent=2, ensure_ascii=False).replace("</", "<\\/")
        + "\n</script>\n"
        + '<script type="application/ld+json">\n'
        + json.dumps(breadcrumb, indent=2, ensure_ascii=False).replace("</", "<\\/")
        + "\n</script>"
    )


def iso_time(date_str):
    d = datetime.date.fromisoformat(date_str)
    off, _ = oslo_offset(d)
    return f"{date_str}T00:00:00{off}"


POST_MONTHS_NO = (
    "januar", "februar", "mars", "april", "mai", "juni",
    "juli", "august", "september", "oktober", "november", "desember",
)
POST_MONTHS_EN = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def format_post_date_no(iso_date):
    day = datetime.date.fromisoformat(iso_date)
    return f"{day.day}. {POST_MONTHS_NO[day.month - 1]} {day.year}"


def format_post_date_en(iso_date):
    day = datetime.date.fromisoformat(iso_date)
    return f"{day.day} {POST_MONTHS_EN[day.month - 1]} {day.year}"


def post_updated_iso(post):
    raw = str(post.get("updated", "")).strip()
    return raw or None


def post_shows_last_updated(post):
    """Visible Last updated only when `updated` is strictly after `date`."""
    updated = post_updated_iso(post)
    if not updated:
        return False
    return datetime.date.fromisoformat(updated) > datetime.date.fromisoformat(post["date"])


def post_date_modified(post):
    """JSON-LD / OG dateModified: `updated` if set, else `modified`, else `date`."""
    updated = post_updated_iso(post)
    if updated:
        return updated
    return post.get("modified", post["date"])


def post_lastmod(post):
    """Sitemap lastmod: latest of date, modified, and updated."""
    candidates = [post["date"]]
    if post.get("modified"):
        candidates.append(post["modified"])
    updated = post_updated_iso(post)
    if updated:
        candidates.append(updated)
    return max(candidates)


def post_last_updated_html(post, escape_all=False):
    if not post_shows_last_updated(post):
        return ""
    iso = post_updated_iso(post)
    no = "OPPDATERT " + format_post_date_no(iso)
    en = "UPDATED " + format_post_date_en(iso)
    inner = bi_esc(no, en) if escape_all else bi_text(no, en)
    return (
        '\n          <p class="article-meta article-meta--date article-meta--updated">'
        f"{inner}</p>"
    )


# ─────────────────────────────────────────────
# Sidebygging
# ─────────────────────────────────────────────

def sidebar_challenges_html(umami_event="post-challenges", root=""):
    """Square challenges tile for the homepage, blog posts, and /xrp-playbook/."""
    image = f"{root}img/nextelite-logo-square.jpg"
    return f"""<aside class="sidebar-promo sidebar-promo--challenges" aria-label="challenges">
  <a href="/challenges/" data-umami-event="{attr(umami_event)}">
    <div class="promo-top">
      <span class="promo-word">challenges</span>
      <span class="promo-pill"><span class="l-no" lang="no">31. des</span><span class="l-en" lang="en">Dec 31</span></span>
    </div>
    <img class="promo-img" src="{attr(image)}" alt="Nextelite" width="1000" height="1000">
  </a>
</aside>"""


def sidebar_playlist_html(post):
    """Rail-kort for spilleliste: samme feature som gloves-on-promoen. Vises paa
    ALLE poster + forside (CEO 260722). Poster med egen ::spotify-card-blokk
    bruker sin egen data; resten faller til SITE_PLAYLIST (kanonisk kilde)."""
    b = next((x for x in post["_blocks"] if x["type"] == "spotify-card"), None)
    if b is not None:
        href, image, title = b["href"], b["image"], b.get("title_no", "")
    else:
        href, image, title = SITE_PLAYLIST["href"], SITE_PLAYLIST["image"], SITE_PLAYLIST["title"]
    return f"""<!-- sidebar promo -- spilleliste -->
<aside class="sidebar-promo sidebar-promo--playlist" aria-label="Spilleliste">
  <a href="{attr(href)}" target="_blank" rel="noopener noreferrer">
    <div class="promo-top">
      <span class="promo-word">{esc_text(title)}</span>
      <span class="promo-pill">spotify</span>
    </div>
    <img class="promo-img" src="{attr(image)}" alt="" loading="lazy">
  </a>
</aside>"""


PLAYBOOK_PROMO_PILL = (
    '<span class="promo-pill">'
    '<span class="l-no" lang="no">krypto</span>'
    '<span class="l-en" lang="en">crypto</span>'
    '</span>'
)


def sidebar_playbook_html(root="", umami_event="post-xrp-playbook"):
    """Twin bento tile for /xrp-playbook/, matching / and /links/."""
    image = f"{root}img/xrp-playbook-tile.jpg"
    return f"""<aside class="sidebar-promo sidebar-promo--playbook" aria-label="xrp playbook">
  <a class="home-playbook-card" href="/xrp-playbook/" data-umami-event="{attr(umami_event)}">
    <div class="promo-top">
      <span class="promo-word">xrp playbook</span>
      {PLAYBOOK_PROMO_PILL}
    </div>
    <img class="promo-img" src="{attr(image)}" alt="xrp playbook" width="630" height="630">
  </a>
</aside>"""


def sidebar_socials_html(root="", umami_event="playbook-socials"):
    """Twin bento tile for /links/, using the same avatar as the links page."""
    image = f"{root}img/links-avatar.jpg"
    href = f"{root}links/"
    return f"""<aside class="sidebar-promo sidebar-promo--socials" aria-label="Nemine Steffensen">
  <a class="home-socials-card" href="{attr(href)}" data-umami-event="{attr(umami_event)}">
    <div class="promo-top">
      <span class="promo-word"><span class="promo-name-line">Nemine</span> <span class="promo-name-line">Steffensen</span></span>
      <span class="promo-pill">socials</span>
    </div>
    <img class="promo-img" src="{attr(image)}" alt="Nemine Steffensen" width="512" height="512">
  </a>
</aside>"""


def build_post_page(post, other, tpl, latest):
    variant = post.get("variant", "index")
    if variant == "vega":
        content = render_vega_body(post, other)
        body_class = ' class="v-vega has-marquee editorial-layout"'
        nav = nav_html("vega", "post")
    else:
        content = render_index_body(post, other)
        body_class = ' class="has-marquee editorial-layout"'
        nav = nav_html("index", "post")

    out = tpl
    # frontmatter-felter inn i attributt-/tekst-kontekst i template: kvote-
    # sikker escaping (BLOCKER-001). CANONICAL/tider/nav er build.py-styrt.
    repl = {
        "{{DESCRIPTION}}": attr(post["description"]),
        "{{CANONICAL}}": canonical_url(post),
        "{{OG_TITLE}}": attr(f"{post['title_no']} / {SITE_NAME}"),
        "{{OG_IMAGE}}": attr(og_image_abs(post)),
        "{{OG_IMAGE_EXTRA}}": og_image_extra(post),
        "{{PUBLISHED_TIME}}": iso_time(post["date"]),
        "{{MODIFIED_TIME}}": iso_time(post_date_modified(post)),
        "{{SECTION}}": attr(post.get("section", "Blog")),
        "{{JSONLD}}": jsonld_for_post(post),
        "{{BODY_CLASS}}": body_class,
        "{{NAV}}": nav,
        "{{CONTENT}}": content,
        "{{FOOTER_LABEL}}": attr(post.get("footer_label", SITE_FOOTER_LABEL)),
        "{{SIDEBAR_PLAYLIST}}": sidebar_challenges_html("post-challenges") + "\n" + sidebar_playlist_html(post) + "\n" + sidebar_playbook_html(),
        "{{MARQUEE}}": marquee_html(latest),
    }
    for k, v in repl.items():
        out = out.replace(k, v)
    out = apply_blog_css_href(out, "templates/post.html")
    write_out(f"{post['slug']}.html", out)


def build_index_page(posts, tpl):
    latest = posts[0]
    other = posts[1] if len(posts) > 1 else posts[0]
    content = render_index_body(latest, other)
    slug_map = {p["slug"]: 1 for p in posts}
    repl = {
        "{{REDIRECT_SLUGS}}": json.dumps(slug_map),
        "{{OG_TITLE}}": attr(latest["title_no"]),
        "{{OG_DESCRIPTION}}": attr(latest["description"]),
        "{{OG_IMAGE}}": attr(og_image_abs(latest)),
        "{{OG_IMAGE_EXTRA}}": og_image_extra(latest),
        "{{LATEST_SLUG}}": latest["slug"],
        "{{MARQUEE}}": marquee_html(latest),
        "{{NAV}}": nav_html("index", "home").replace(
            '<a href="arkiv/" class="nav-link" data-no="blogg" data-en="blog">blogg</a>',
            '<a href="arkiv/" class="nav-link" data-no="blogg" data-en="blog">blogg</a>\n'
            '    <a href="xrp-playbook/" class="nav-link" data-no="xrp playbook" data-en="xrp playbook">xrp playbook</a>\n'
            '    <a href="links/" class="nav-link" data-no="socials" data-en="socials">socials</a>',
        ),
        "{{CONTENT}}": content,
        "{{FOOTER_LABEL}}": SITE_FOOTER_LABEL,
        "{{SIDEBAR_PLAYLIST}}": sidebar_challenges_html("home-challenges") + "\n" + sidebar_playlist_html(latest),
    }
    out = tpl
    for k, v in repl.items():
        out = out.replace(k, v)
    out = apply_blog_css_href(out, "templates/index.html")
    write_out("index.html", out)


def links_css_content_hash():
    """Short deterministic SHA-256 of links/links.css for cache-busting."""
    css_path = os.path.join(ROOT, "links", "links.css")
    with open(css_path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:8]


def blog_css_content_hash():
    """Short deterministic SHA-256 of assets/blog.css for cache-busting."""
    css_path = os.path.join(ROOT, "assets", "blog.css")
    with open(css_path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:8]


def blog_css_href():
    return f"assets/blog.css?v={blog_css_content_hash()}"


def apply_blog_css_href(html, template_name):
    placeholder = "{{BLOG_CSS_HREF}}"
    if placeholder not in html:
        sys.exit(f"{template_name}: mangler {placeholder}")
    return html.replace(placeholder, blog_css_href())


def build_links_page(posts):
    """Photo-free /links/ page. Newest-post CTA follows posts[0] after date sort."""
    latest = posts[0]
    tpl = read_template("links.html")
    newest_href = f"../{latest['slug']}.html"
    if "{{NEWEST_HREF}}" not in tpl:
        sys.exit("templates/links.html: mangler {{NEWEST_HREF}}")
    if "{{LINKS_CSS_HREF}}" not in tpl:
        sys.exit("templates/links.html: mangler {{LINKS_CSS_HREF}}")
    css_href = f"links.css?v={links_css_content_hash()}"
    out = tpl.replace("{{NEWEST_HREF}}", attr(newest_href))
    out = out.replace("{{LINKS_CSS_HREF}}", attr(css_href))
    write_out(os.path.join("links", "index.html"), out)


XRP_PLAYBOOK_JSON = os.path.join(ROOT, "data", "xrp-playbook.json")
NEWSLETTER_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
NEWSLETTER_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
NEWSLETTER_YOUTUBE_HOSTS = {
    "youtu.be",
    "www.youtu.be",
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


def xrp_playbook_css_content_hash():
    """Short deterministic SHA-256 of xrp-playbook/xrp-playbook.css for cache-busting."""
    css_path = os.path.join(ROOT, "xrp-playbook", "xrp-playbook.css")
    with open(css_path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:8]


def format_newsletter_date(iso_date):
    day = datetime.date.fromisoformat(iso_date)
    return f"{day.day} {NEWSLETTER_MONTHS[day.month - 1]} {day.year}"


def youtube_video_id(url, explicit_id=None):
    """Return an 11-character YouTube ID from video_id or a watch/share URL."""
    if isinstance(explicit_id, str) and explicit_id.strip():
        video_id = explicit_id.strip()
        if NEWSLETTER_VIDEO_ID_RE.match(video_id):
            return video_id
        return None

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in NEWSLETTER_YOUTUBE_HOSTS:
        return None
    path = parsed.path or ""
    candidate = ""
    if host in ("youtu.be", "www.youtu.be"):
        candidate = path.lstrip("/").split("/", 1)[0]
    elif path.startswith("/watch"):
        candidate = (parse_qs(parsed.query).get("v") or [""])[0]
    else:
        parts = [part for part in path.split("/") if part]
        if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live", "v"):
            candidate = parts[1]
    if NEWSLETTER_VIDEO_ID_RE.match(candidate):
        return candidate
    return None


def newsletter_thumbnail_urls(video_id):
    base = f"https://i.ytimg.com/vi/{video_id}"
    return f"{base}/maxresdefault.jpg", f"{base}/hqdefault.jpg"


def load_xrp_playbook():
    """Read page updated date plus dated video picks. Newest day first.

    `updated` is the explicit page/asset date behind the visible
    UPDATED stamp. Hero or copy changes bump `updated` without
    requiring a new video day.
    """
    if not os.path.isfile(XRP_PLAYBOOK_JSON):
        sys.exit("data/xrp-playbook.json mangler")
    with open(XRP_PLAYBOOK_JSON, encoding="utf-8") as fh:
        try:
            payload = json.load(fh)
        except json.JSONDecodeError as exc:
            sys.exit(f"data/xrp-playbook.json: ugyldig JSON ({exc})")
    if not isinstance(payload, dict):
        sys.exit("data/xrp-playbook.json: forventet objekt med updated og days")
    updated = payload.get("updated")
    day_entries = payload.get("days")
    if not isinstance(updated, str):
        sys.exit("data/xrp-playbook.json: mangler updated")
    try:
        datetime.date.fromisoformat(updated)
    except ValueError:
        sys.exit(f"data/xrp-playbook.json: ugyldig updated {updated!r}")
    if not isinstance(day_entries, list) or not day_entries:
        sys.exit("data/xrp-playbook.json: days må være en ikke-tom liste")

    days = []
    seen_dates = set()
    for index, entry in enumerate(day_entries):
        if not isinstance(entry, dict):
            sys.exit(f"data/xrp-playbook.json.days[{index}]: forventet objekt")
        iso_date = entry.get("date")
        videos = entry.get("videos")
        if not isinstance(iso_date, str):
            sys.exit(f"data/xrp-playbook.json.days[{index}]: mangler date")
        try:
            parsed = datetime.date.fromisoformat(iso_date)
        except ValueError:
            sys.exit(f"data/xrp-playbook.json.days[{index}]: ugyldig date {iso_date!r}")
        if iso_date in seen_dates:
            sys.exit(f"data/xrp-playbook.json: duplikat date {iso_date}")
        seen_dates.add(iso_date)
        if not isinstance(videos, list) or not videos:
            sys.exit(f"data/xrp-playbook.json.days[{index}]: videos må være en ikke-tom liste")
        cleaned = []
        for video_index, video in enumerate(videos):
            if not isinstance(video, dict):
                sys.exit(
                    f"data/xrp-playbook.json.days[{index}].videos[{video_index}]: forventet objekt"
                )
            title = video.get("title")
            channel = video.get("channel")
            url = video.get("url")
            if not all(isinstance(value, str) and value.strip() for value in (title, channel, url)):
                sys.exit(
                    f"data/xrp-playbook.json.days[{index}].videos[{video_index}]: "
                    "title, channel og url må være ikke-tom tekst"
                )
            if not url.startswith("https://"):
                sys.exit(
                    f"data/xrp-playbook.json.days[{index}].videos[{video_index}]: "
                    "url må starte med https://"
                )
            video_id = youtube_video_id(url.strip(), video.get("video_id"))
            if not video_id:
                sys.exit(
                    f"data/xrp-playbook.json.days[{index}].videos[{video_index}]: "
                    "kunne ikke lese YouTube video-id fra url"
                )
            thumbnail = video.get("thumbnail")
            if thumbnail is None:
                thumbnail, fallback = newsletter_thumbnail_urls(video_id)
            else:
                if not isinstance(thumbnail, str) or not thumbnail.startswith("https://"):
                    sys.exit(
                        f"data/xrp-playbook.json.days[{index}].videos[{video_index}]: "
                        "thumbnail må være en https-URL"
                    )
                thumbnail = thumbnail.strip()
                fallback = newsletter_thumbnail_urls(video_id)[1]
            cleaned.append({
                "title": title.strip(),
                "channel": channel.strip(),
                "url": url.strip(),
                "video_id": video_id,
                "thumbnail": thumbnail,
                "thumbnail_fallback": fallback,
            })
        days.append({"date": parsed, "iso": iso_date, "videos": cleaned})

    days.sort(key=lambda item: item["date"], reverse=True)
    return {"updated": updated, "days": days}


def load_newsletter_days():
    """Backward-compatible day list. Page date lives on load_xrp_playbook()."""
    return load_xrp_playbook()["days"]


def newsletter_video_card(video):
    return (
        f'        <a class="nl-bento-card" href="{attr(video["url"])}" '
        f'target="_blank" rel="noopener noreferrer">\n'
        f'          <img class="nl-thumb" src="{attr(video["thumbnail"])}" '
        f'data-fallback="{attr(video["thumbnail_fallback"])}" '
        f'width="1280" height="720" alt="{attr(video["title"])}" '
        f'loading="eager" decoding="async">\n'
        f'          <span class="nl-bento-meta">\n'
        f'            <span class="nl-bento-copy">\n'
        f'              <strong>{esc_text(video["title"])}</strong>\n'
        f'              <span class="nl-channel">{esc_text(video["channel"])}</span>\n'
        f'            </span>\n'
        f'            <span class="nl-arrow" aria-hidden="true">↗</span>\n'
        f'          </span>\n'
        f'        </a>'
    )


def newsletter_days_html(days, page_updated):
    """Newest day uses the explicit page `updated` date, not the video-day date."""
    sections = []
    for index, day in enumerate(days):
        if index == 0:
            heading = "UPDATED " + format_newsletter_date(page_updated)
        else:
            heading = format_newsletter_date(day["iso"])
        cards = "\n".join(newsletter_video_card(video) for video in day["videos"])
        sections.append(
            f'      <section class="nl-day">\n'
            f'        <h2 class="nl-day-heading">{esc_text(heading)}</h2>\n'
            f'        <div class="nl-stack">\n'
            f'{cards}\n'
            f'        </div>\n'
            f'      </section>'
        )
    return "\n".join(sections)


def playbook_jsonld(page_updated):
    payload = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "xrp playbook",
        "url": f"{SITE}/xrp-playbook/",
        "dateModified": page_updated,
    }
    return (
        '  <script type="application/ld+json">\n'
        + json.dumps(payload, indent=2, ensure_ascii=False).replace("</", "<\\/")
        + "\n  </script>"
    )


def newsletter_footer_html():
    """Reuse the homepage magazine footer, with /xrp-playbook/ relative links."""
    index_tpl = read_template("index.html")
    start = index_tpl.find('<footer class="footer-magazine">')
    end = index_tpl.find("</footer>", start)
    if start < 0 or end < 0:
        sys.exit("templates/index.html: mangler footer-magazine")
    footer = index_tpl[start:end + len("</footer>")]
    return footer.replace('href="links/"', 'href="../links/"')


def newsletter_nav_html():
    """Playbook nav defaults to English, matching the page copy."""
    nav = nav_html("index", "home").replace(
        'href="arkiv/"', 'href="../arkiv/"'
    ).replace(
        '<a href="../arkiv/" class="nav-link" data-no="blogg" data-en="blog">blogg</a>',
        '<a href="/" class="nav-link" data-no="blogg" data-en="blog">blog</a>\n'
        '    <a href="../links/" class="nav-link" data-no="socials" data-en="socials">socials</a>',
    )
    return nav.replace(
        '<button class="lang-btn active" data-lang-btn="no">NO</button>',
        '<button class="lang-btn" data-lang-btn="no">NO</button>',
    ).replace(
        '<button class="lang-btn" data-lang-btn="en">EN</button>',
        '<button class="lang-btn active" data-lang-btn="en">EN</button>',
    )


def newsletter_apex_card_html():
    """Playbook Apex card stays open: native lazy YouTube embed, no toggle."""
    skool_svg = (
        '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">'
        '<path fill="var(--ps-icon-skool-s, #1b36a8)" d="M6.18 11.06 L6.05 10.98 L5.49 10.98 L5.25 11.12 L4.74 11.14 L4.39 11.48 L4.32 11.67 L4.22 11.81 L4.22 12.19 L4.32 12.33 L4.40 12.53 L4.64 12.64 L4.88 12.86 L5.01 12.89 L5.18 13.01 L5.42 13.03 L5.86 13.28 L6.22 13.29 L6.40 13.42 L6.62 13.43 L6.81 13.55 L7.01 13.56 L7.22 13.69 L7.45 13.71 L7.72 13.94 L7.99 13.98 L8.27 14.21 L8.71 14.40 L9.18 14.87 L9.25 15.07 L9.47 15.31 L9.51 15.45 L9.75 15.87 L9.77 16.50 L9.90 16.73 L9.77 16.99 L9.76 17.72 L9.51 18.17 L9.48 18.43 L9.38 18.56 L9.33 18.73 L9.11 18.97 L9.04 19.16 L8.18 20.02 L7.72 20.22 L7.59 20.32 L7.35 20.34 L6.91 20.59 L6.67 20.61 L6.49 20.73 L3.18 20.74 L2.69 20.48 L2.32 20.46 L2.18 20.35 L2.05 20.32 L1.91 20.22 L1.78 20.19 L1.64 20.08 L1.22 19.91 L0.98 19.69 L0.83 19.64 L0.55 19.48 L0.55 19.17 L0.58 19.09 L1.06 18.60 L1.27 18.12 L1.73 17.67 L1.91 17.60 L2.07 17.49 L2.27 17.49 L2.47 17.62 L2.71 17.64 L2.98 17.87 L3.12 17.91 L3.54 18.15 L3.79 18.18 L4.23 18.43 L5.64 18.44 L6.01 18.26 L6.48 17.78 L6.51 17.70 L6.51 17.12 L6.45 17.02 L6.01 16.58 L5.83 16.52 L5.69 16.42 L5.45 16.40 L5.25 16.27 L5.05 16.26 L4.59 16.00 L4.25 16.00 L4.05 15.87 L3.83 15.86 L3.39 15.60 L3.25 15.57 L3.12 15.47 L2.88 15.45 L2.71 15.33 L2.57 15.30 L2.34 15.08 L2.13 15.00 L1.56 14.43 L1.47 14.21 L1.25 13.97 L1.21 13.70 L0.96 13.24 L0.95 12.65 L0.83 12.45 L0.82 12.26 L0.95 12.03 L0.97 11.26 L1.21 10.99 L1.23 10.74 L1.34 10.59 L1.39 10.42 L1.73 10.08 L1.80 9.87 L2.00 9.67 L2.20 9.60 L2.57 9.24 L2.71 9.21 L3.40 8.83 L3.78 8.81 L3.98 8.68 L4.32 8.67 L4.52 8.55 L6.59 8.54 L6.83 8.68 L7.16 8.69 L7.37 8.81 L7.84 8.82 L8.28 9.07 L8.42 9.11 L8.67 9.34 L8.98 9.39 L9.45 9.86 L9.63 9.94 L9.62 10.30 L9.25 10.69 L9.05 11.14 L8.59 11.62 L8.40 11.68 L8.25 11.79 L8.15 11.78 L7.98 11.67 L7.74 11.65 L7.30 11.40 L7.06 11.38 L6.76 11.13 L6.30 11.12 Z"/>'
        '<path fill="var(--ps-icon-skool-k, #e13521)" d="M16.34 15.40 L16.21 15.32 L15.38 15.32 L15.26 15.38 L15.19 15.50 L15.18 20.55 L15.14 20.65 L14.99 20.74 L11.86 20.74 L11.75 20.70 L11.66 20.55 L11.66 3.45 L11.71 3.35 L11.82 3.27 L14.99 3.26 L15.14 3.35 L15.28 3.64 L15.18 3.86 L15.18 12.82 L15.23 12.92 L15.33 13.00 L16.24 13.01 L16.75 12.53 L16.84 12.31 L17.06 12.08 L17.11 11.91 L17.46 11.55 L17.66 11.09 L18.00 10.74 L18.20 10.28 L18.54 9.93 L18.59 9.76 L18.81 9.52 L18.89 9.32 L19.38 8.84 L19.63 8.81 L19.85 8.68 L23.17 8.70 L23.18 8.89 L23.15 8.98 L22.80 9.33 L22.74 9.52 L22.53 9.74 L22.46 9.94 L22.13 10.28 L22.05 10.48 L21.58 10.96 L21.53 11.13 L21.31 11.36 L21.25 11.55 L20.91 11.91 L20.84 12.09 L20.64 12.31 L20.56 12.52 L20.23 12.86 L20.15 13.06 L19.56 13.65 L19.33 13.75 L19.25 13.91 L19.31 14.02 L19.91 14.63 L20.08 15.06 L20.30 15.29 L20.49 15.73 L20.72 15.99 L20.90 16.41 L21.13 16.67 L21.16 16.80 L21.26 16.94 L21.44 17.36 L21.66 17.60 L21.85 18.04 L22.07 18.29 L22.25 18.72 L22.48 18.97 L22.66 19.39 L22.89 19.65 L22.92 19.78 L23.02 19.92 L23.20 20.34 L23.40 20.56 L23.40 20.65 L23.26 20.74 L19.99 20.74 L19.78 20.62 L19.63 20.57 L19.00 19.94 L18.97 19.80 L18.86 19.66 L18.83 19.53 L18.73 19.39 L18.69 19.26 L18.59 19.12 L18.42 18.70 L18.19 18.44 L18.15 18.31 L18.05 18.17 L18.02 18.04 L17.92 17.90 L17.88 17.77 L17.78 17.63 L17.75 17.50 L17.64 17.36 L17.47 16.94 L17.24 16.68 L17.20 16.55 L17.10 16.41 L17.07 16.28 L16.97 16.14 L16.78 15.70 L16.56 15.49 Z"/>'
        "</svg>"
    )
    return (
        '  <aside class="affiliate-feature" aria-labelledby="apex-title">\n'
        '    <div class="apex-card-header">\n'
        '    <h2 id="apex-title"><span class="affiliate-feature-name">Apex</span>'
        '<span class="affiliate-feature-category">Crypto Community</span></h2>\n'
        '    <a class="apex-skool-mark" href="https://www.skool.com/apex-crypto-community/about?ref=7516856c25c7465d9803f74c4ad4f589" '
        'target="_blank" rel="noopener sponsored" aria-label="APEX on Skool" data-umami-event="playbook-apex">'
        + skool_svg +
        "</a>\n"
        "    </div>\n"
        '    <div id="apex-details">\n'
        '    <div class="apex-video">\n'
        '      <iframe src="https://www.youtube-nocookie.com/embed/gMKWIcmWru0?playsinline=1&amp;rel=0" '
        'title="Apex Crypto livestream" allow="encrypted-media; picture-in-picture; fullscreen" '
        'referrerpolicy="strict-origin-when-cross-origin" loading="lazy" playsinline="1"></iframe>\n'
        '    </div>\n'
        '    <p class="apex-video-caption"><span class="l-no" lang="en">documentation. your cheat sheet.</span>'
        '<span class="l-en" lang="en">documentation. your cheat sheet.</span></p>\n'
        '    <a class="affiliate-feature-link" href="https://www.skool.com/apex-crypto-community/about?ref=7516856c25c7465d9803f74c4ad4f589" '
        'target="_blank" rel="noopener sponsored" data-umami-event="playbook-apex">'
        '<span class="l-no">Skool ↗</span><span class="l-en" lang="en">Skool ↗</span></a>\n'
        '    </div>\n'
        '  </aside>\n'
    )


def newsletter_playlist_html():
    playlist = sidebar_playlist_html({"_blocks": []})
    return playlist.replace('src="img/', 'src="../img/')


def challenges_css_content_hash():
    """Short deterministic SHA-256 of challenges/challenges.css for cache-busting."""
    css_path = os.path.join(ROOT, "challenges", "challenges.css")
    with open(css_path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:8]


def highlighter_marks_css_content_hash():
    """Short deterministic SHA-256 of assets/highlighter-marks.css for cache-busting."""
    css_path = os.path.join(ROOT, "assets", "highlighter-marks.css")
    with open(css_path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:8]


def challenges_nav_html():
    """Challenges nav: desktop BLOGG/SOCIALS, mobile back + SOCIALS."""
    return '''<nav>
  <div class="nav-left">
    <a href="/" class="nav-link mobile-back" aria-label="Tilbake til nextelite.no" data-aria-no="Tilbake til nextelite.no" data-aria-en="Back to nextelite.no"><svg aria-hidden="true" fill="none" height="20" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" viewBox="0 0 24 24" width="20"><path d="M19 12H5M12 19l-7-7 7-7"></path></svg></a>
    <a href="/" class="nav-link" data-no="blogg" data-en="blog">blogg</a>
    <a href="../links/" class="nav-link" data-no="socials" data-en="socials">socials</a>
  </div>
  <a href="/" class="nav-logo">nextelite</a>
  <div class="nav-right">
    <div class="lang-toggle desktop-lang">
      <button class="lang-btn active" data-lang-btn="no">NO</button>
      <span class="lang-sep">/</span>
      <button class="lang-btn" data-lang-btn="en">EN</button>
    </div>
  </div>
  <div class="lang-toggle mobile-lang">
    <button class="lang-btn active" data-lang-btn="no">NO</button>
    <span class="lang-sep">/</span>
    <button class="lang-btn" data-lang-btn="en">EN</button>
  </div>
</nav>'''


def build_challenges_page(posts):
    """Approved /challenges/ page. Marquee follows the newest published post."""
    tpl = read_template("challenges.html")
    required = (
        "{{CHALLENGES_CSS_HREF}}",
        "{{HIGHLIGHTER_MARKS_CSS_HREF}}",
        "{{BLOG_CSS_HREF}}",
        "{{MARQUEE}}",
        "{{NAV}}",
        "{{FOOTER}}",
        "{{POST_NAV}}",
    )
    for placeholder in required:
        if placeholder not in tpl:
            sys.exit(f"templates/challenges.html: mangler {placeholder}")
    latest = posts[0]
    replacements = {
        "{{CHALLENGES_CSS_HREF}}": attr(
            f"challenges.css?v={challenges_css_content_hash()}"
        ),
        "{{HIGHLIGHTER_MARKS_CSS_HREF}}": attr(
            f"../assets/highlighter-marks.css?v={highlighter_marks_css_content_hash()}"
        ),
        "{{BLOG_CSS_HREF}}": attr(f"../assets/blog.css?v={blog_css_content_hash()}"),
        "{{MARQUEE}}": marquee_html(latest, root="../"),
        "{{NAV}}": challenges_nav_html(),
        "{{FOOTER}}": newsletter_footer_html(),
        "{{POST_NAV}}": post_nav_html(latest, root="../"),
    }
    out = tpl
    for placeholder, value in replacements.items():
        out = out.replace(placeholder, value)
    write_out(os.path.join("challenges", "index.html"), out)


def build_xrp_playbook_page(posts):
    """Daily video picks. Cards and dates come from data/xrp-playbook.json."""
    tpl = read_template("xrp-playbook.html")
    required = (
        "{{XRP_PLAYBOOK_CSS_HREF}}",
        "{{BLOG_CSS_HREF}}",
        "{{PLAYBOOK_JSONLD}}",
        "{{PLAYBOOK_DAYS}}",
        "{{MARQUEE}}",
        "{{NAV}}",
        "{{APEX_CARD}}",
        "{{SIDEBAR_PLAYLIST}}",
        "{{FOOTER}}",
    )
    for placeholder in required:
        if placeholder not in tpl:
            sys.exit(f"templates/xrp-playbook.html: mangler {placeholder}")
    latest = posts[0]
    playbook = load_xrp_playbook()
    replacements = {
        "{{XRP_PLAYBOOK_CSS_HREF}}": attr(f"xrp-playbook.css?v={xrp_playbook_css_content_hash()}"),
        "{{BLOG_CSS_HREF}}": attr(f"../assets/blog.css?v={blog_css_content_hash()}"),
        "{{PLAYBOOK_JSONLD}}": playbook_jsonld(playbook["updated"]),
        "{{PLAYBOOK_DAYS}}": newsletter_days_html(playbook["days"], playbook["updated"]),
        "{{MARQUEE}}": marquee_html(latest, root="../"),
        "{{NAV}}": newsletter_nav_html(),
        "{{APEX_CARD}}": newsletter_apex_card_html(),
        "{{SIDEBAR_PLAYLIST}}": (
            sidebar_challenges_html("playbook-challenges", root="../")
            + "\n"
            + newsletter_playlist_html()
            + "\n"
            + sidebar_socials_html("../")
        ),
        "{{FOOTER}}": newsletter_footer_html(),
    }
    out = tpl
    for placeholder, value in replacements.items():
        out = out.replace(placeholder, value)
    write_out(os.path.join("xrp-playbook", "index.html"), out)


def arkiv_list_item(post, root="../"):
    title = bi_text(post.get("nav_title_no", post["title_no"]),
                    post.get("nav_title_en", post["title_en"]))
    date = bi_text(post.get("date_label_no", post["date"]),
                   post.get("date_label_en", post["date"]))
    return (f'      <div class="fade-in"><p>'
            f'<a href="{root}{post["slug"]}.html" class="post-nav-link">'
            f'<span class="post-nav-title">{title}</span>'
            f'<span class="post-nav-date">{date}</span></a></p></div>')


def build_arkiv_pages(posts, tpl):
    years = sorted({p["_date"].year for p in posts}, reverse=True)

    # arkiv/index.html — alle år
    sections = []
    for y in years:
        sections.append(f'      <div class="fade-in"><p class="section-label">'
                        f'<a href="{y}.html">{y}</a></p></div>')
        for p in [p for p in posts if p["_date"].year == y]:
            sections.append(arkiv_list_item(p))
    repl = {
        "{{DESCRIPTION}}": "Alle innlegg fra nextelite-bloggen.",
        "{{CANONICAL}}": f"{SITE}/arkiv/",
        "{{OG_TITLE}}": f"arkiv. / {SITE_NAME}",
        "{{ROOT}}": "../",
        "{{NAV}}": nav_html("index", "arkiv", root="../"),
        "{{ARKIV_TITLE}}": bi("arkiv.", "archive."),
        "{{POST_LIST}}": "\n".join(sections),
        "{{FOOTER_LABEL}}": SITE_FOOTER_LABEL,
        "{{MARQUEE}}": marquee_html(posts[0], root="../"),
    }
    out = tpl
    for k, v in repl.items():
        out = out.replace(k, v)
    out = apply_blog_css_href(out, "templates/arkiv.html")
    write_out(os.path.join("arkiv", "index.html"), out)

    # arkiv/<år>.html
    for y in years:
        items = [arkiv_list_item(p) for p in posts if p["_date"].year == y]
        repl = {
            "{{DESCRIPTION}}": f"Innlegg fra {y} på nextelite-bloggen.",
            "{{CANONICAL}}": f"{SITE}/arkiv/{y}",
            "{{OG_TITLE}}": f"{y}. / {SITE_NAME}",
            "{{ROOT}}": "../",
            "{{NAV}}": nav_html("index", "arkiv", root="../"),
            "{{ARKIV_TITLE}}": str(y) + ".",
            "{{POST_LIST}}": "\n".join(items),
            "{{FOOTER_LABEL}}": SITE_FOOTER_LABEL,
            "{{MARQUEE}}": marquee_html(posts[0], root="../"),
        }
        out = tpl
        for k, v in repl.items():
            out = out.replace(k, v)
        out = apply_blog_css_href(out, "templates/arkiv.html")
        write_out(os.path.join("arkiv", f"{y}.html"), out)


# Inline style="" er forbudt (AGENTS.md regel 9). object_position i frontmatter
# mappes til en klasse i assets/blog.css. Ny verdi = legg til CSS-regel foerst.
OBJECT_POSITION_CLASSES = {
    "center 25%": "op-center-25",
    "center 40%": "op-center-40",
}


def op_class(value, extra_class=""):
    classes = []
    if value:
        cls = OBJECT_POSITION_CLASSES.get(str(value).strip())
        if not cls:
            sys.exit(f"build.py: unknown object_position {value!r}")
        classes.append(cls)
    if extra_class:
        classes.append(extra_class)
    return (' class="' + " ".join(classes) + '"') if classes else ""


def build_sitemap(posts):
    latest_mod = max(post_lastmod(p) for p in posts)
    years = sorted({p["_date"].year for p in posts}, reverse=True)
    urls = []

    def url(loc, lastmod=None, changefreq=None, priority=None, hreflang=False):
        out = ["  <url>", f"    <loc>{loc}</loc>"]
        if lastmod:
            out.append(f"    <lastmod>{lastmod}</lastmod>")
        if changefreq:
            out.append(f"    <changefreq>{changefreq}</changefreq>")
        if priority:
            out.append(f"    <priority>{priority}</priority>")
        if hreflang:
            out.append(f'    <xhtml:link rel="alternate" hreflang="nb" href="{loc}"/>')
            out.append(f'    <xhtml:link rel="alternate" hreflang="en" href="{loc}"/>')
        out.append("  </url>")
        urls.append("\n".join(out))

    url(f"{SITE}/", latest_mod, "weekly", "1.0", hreflang=True)
    for p in posts:
        url(canonical_url(p), post_lastmod(p), "monthly", "0.9", hreflang=True)
    url(f"{SITE}/arkiv/", latest_mod, "monthly", "0.3", hreflang=True)
    for y in years:
        url(f"{SITE}/arkiv/{y}", latest_mod, "monthly", "0.3", hreflang=True)
    url(f"{SITE}/challenges/", "2027-01-02", "monthly", "0.8", hreflang=True)
    url(f"{SITE}/links/", None, "monthly", "0.6", hreflang=True)
    url(f"{SITE}/xrp-playbook/", "2027-01-02", "weekly", "0.8", hreflang=True)
    for path in STATIC_SECTIONS:
        url(f"{SITE}{path}", None, "monthly", "0.5")

    out = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!-- generert av build.py -->\n"
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n\n'
        + "\n\n".join(urls)
        + "\n\n</urlset>\n"
    )
    write_out("sitemap.xml", out)


def build_feed(posts):
    def xml_esc(s):
        return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    items = []
    for p in posts:
        d = p["_date"]
        _, tz = oslo_offset(d)
        dt = datetime.datetime(d.year, d.month, d.day, tzinfo=tz)
        items.append(f"""    <item>
      <title>{xml_esc(p["title_no"])}</title>
      <link>{canonical_url(p)}</link>
      <guid isPermaLink="true">{canonical_url(p)}</guid>
      <pubDate>{format_datetime(dt)}</pubDate>
      <description>{xml_esc(p["description"])}</description>
    </item>""")

    # lastBuildDate = naar innholdet sist endret seg. RSS-konvensjon
    # (RFC 4287/2822): tidspunktet feeden ble sist GENERERT med faktisk
    # innholds-endring. Bruker max(mtime) av .md-filene i content/posts/
    # heller enn nyeste post-DATO. To grunner:
    #   1. En post kan editeres uten at frontmatter-date endres
    #      (typo-fiks, bilde-bytte). lastBuildDate maa fange det.
    #   2. Frontmatter-date == publiseringsdato, ikke siste-touch.
    # CI-determinisme bevart: git checkout setter mtime til checkout-tid
    # for ALLE filer, saa max(mtime) blir konstant per CI-kjoering.
    last_touch = datetime.datetime.fromtimestamp(
        max(os.path.getmtime(p["_path"]) for p in posts),
        tz=ZoneInfo("Europe/Oslo"),
    )
    now = last_touch
    out = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{SITE_NAME}</title>
    <link>{SITE}/</link>
    <description>{xml_esc(SITE_DESCRIPTION)}</description>
    <language>nb</language>
    <lastBuildDate>{format_datetime(now)}</lastBuildDate>
    <atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(items)}
  </channel>
</rss>
"""
    write_out("feed.xml", out)


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    files = sorted(f for f in os.listdir(POSTS_DIR) if f.endswith(".md"))
    if not files:
        sys.exit("ingen poster i content/posts/")
    posts = [parse_post(os.path.join(POSTS_DIR, f)) for f in files]

    # draft: true frontmatter — post ekskluderes HELT fra build (ingen HTML,
    # ikke i index/arkiv/sitemap/feed). Uten feltet eller draft: false =
    # publiseres som før. Boolean-normalisering matcher affiliate-gaten i
    # parse_post: strict on ON, liberal on OFF. Uten denne gaten ville en
    # ferdigskrevet-men-uklar post ligge én push unna live.
    def is_draft(p):
        return str(p.get("draft", "")).strip().lower() in ("true", "yes", "1")
    drafts = [p for p in posts if is_draft(p)]
    posts = [p for p in posts if not is_draft(p)]
    if drafts:
        print(f"build.py: {len(drafts)} draft(s) ekskludert: "
              f"{', '.join(sorted(p['slug'] for p in drafts))}")
    if not posts:
        sys.exit("ingen publiserbare poster i content/posts/ (alle draft: true)")

    posts.sort(key=lambda p: (p["_date"], p["slug"]), reverse=True)

    slugs = [p["slug"] for p in posts]
    if len(slugs) != len(set(slugs)):
        sys.exit(f"duplikat slug: {slugs}")

    print(f"build.py: {len(posts)} poster")
    post_tpl = read_template("post.html")
    index_tpl = read_template("index.html")
    arkiv_tpl = read_template("arkiv.html")

    # post-sider — post-nav peker på neste eldre post, eldste wrapper til nyeste
    for i, p in enumerate(posts):
        other = posts[(i + 1) % len(posts)]
        build_post_page(p, other, post_tpl, posts[0])

    build_index_page(posts, index_tpl)
    build_arkiv_pages(posts, arkiv_tpl)
    build_links_page(posts)
    build_xrp_playbook_page(posts)
    build_challenges_page(posts)
    build_sitemap(posts)
    build_feed(posts)
    print("build.py: OK")


if __name__ == "__main__":
    main()
