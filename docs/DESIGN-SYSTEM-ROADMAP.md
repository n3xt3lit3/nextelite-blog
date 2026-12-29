# Design system roadmap

Tracked checklist for unifying `/`, `/links/`, `/xrp-playbook/`, and post pages.
Each step is its own pull request. Later steps stay blocked until the previous
step is merged.

Canonical stylesheets:

- Tokens: `assets/ds/design-tokens.css`
- Shared baseline: `assets/ds/nextelite-base.css`
- Site chrome: `assets/blog.css`
- Links page: `links/links.css`
- Playbook page: `xrp-playbook/xrp-playbook.css`

Canonical width breakpoints: `640px`, `768px`, `1200px`.
`min-width` complements `641px`, `769px`, and `1201px` are allowed.

## Step 1 — Tokens and breakpoints (this PR)

Zero unintended visual change. Plumbing only.

- [x] Single `design-tokens.css` wired across `/`, `/links/`, and `/xrp-playbook/`
- [x] Semantic surface, text, line, side, and radius tokens mapped to the approved look
- [x] `--font-display` points at a loaded family from `/fonts/site-fonts.css`
- [x] `blog.css` and `xrp-playbook.css` consume tokens from `design-tokens.css`
- [x] Dead `blog.css` DS BRIDGE token duplicates cleaned up
- [x] `/links/` loads `../assets/ds/design-tokens.css` and maps `--ps-*` onto shared tokens
- [x] Width queries consolidated to `640px`, `768px`, and `1200px`

Definition of done:

- Zero unintended visual drift on desktop `1280×800` and mobile `390×844`
- Tablet `768×1024` has no horizontal overflow
- `python3 build.py`, `python3 tools/verify-build.py`, `node tools/test-apex-playback.js`,
  `python3 tools/security-guardrails.py --base origin/main --head HEAD`, and
  `python3 tools/test-security-guardrails.py` all pass

## Step 2 — Shared `build.py` partials and sync checks

- [ ] Single shared nav partial injected by `build.py`
- [ ] Single shared footer partial injected by `build.py`
- [ ] Single shared promo-rail partial injected by `build.py`
- [ ] Single shared pill partial injected by `build.py`
- [ ] Single shared apex partial injected by `build.py`
- [ ] Partials used on `/`, `/links/`, `/xrp-playbook/`, and post pages
- [ ] Consistent `BLOGG` / `BLOG` nav target
- [ ] `tools/verify-build.py` checks shared footer markup
- [ ] `tools/verify-build.py` checks token-scale radii

Definition of done:

- One source for nav, footer, promo-rail, pill, and apex
- Verify-build fails if a page drifts from the shared footer or radius scale

## Step 3 — Column widths and lone `week 1` balance

- [ ] Unified `520px` content/card column on `/` and `/xrp-playbook/`
- [ ] Fix the `14px` width mismatch between the link stack and promo rail on `/links/`
- [ ] Balance the lone `week 1` card on `/xrp-playbook/` per Nemine's choice

Definition of done:

- `/` and `/xrp-playbook/` share the same content column
- `/links/` stack and promo rail share one width
- Playbook `week 1` card matches the chosen balance

## Step 4 — Micro-interactions, responsive images, and 3 design picks

- [ ] Unified `:focus-visible`
- [ ] Consistent card hover
- [ ] `prefers-reduced-motion` on `/links/`
- [ ] System-colored article links
- [ ] `srcset` / `sizes` responsive images
- [ ] Nemine pick: H1 font on `/links/`
- [ ] Nemine pick: closed vs open `apex` size rule
- [ ] Nemine pick: post-page sidebar `week 1` variant

Definition of done:

- Shared focus, hover, and reduced-motion behavior
- Article images ship responsive sources
- The three named design picks are implemented as chosen

## Out of scope until a later decision

- Boxing, medlemskap, and other standalone sections
- Redesign of the approved look
- Publishing or merging without the review gates in `AGENTS.md`
