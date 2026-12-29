# NextElite Typography & Text-UI Ruleset

Permanent rules for type, hierarchy, fonts, gutters, and text UI on nextelite.no.
Round 1 (`typo-1`) is enforced in `tools/verify-build.py`. Rounds 2 and 3 stay
documented here until their checks become blocking.

## Hierarchy

Strict descending scale. A lower level never renders larger than the level above it.

| Level | Desktop | Mobile | Notes |
|---|---|---|---|
| H1 | 48px | 36px | `/xrp-playbook/` H1 stays 36px |
| H2 | 24px | 22px | Section labels on blog posts |
| H3 | 20px | 19px | Protocol entry titles on blog posts |
| Card / module titles | max 28px | max 28px | Featured cards such as `apex` stay strictly below H1 |

`apex` on the four blog posts (`/snake-oil`, `/pakken-kom`, `/fotball`, `/forste-kamp`)
and on `/xrp-playbook/` uses 28px. Archive H1 (`/arkiv/`, `/arkiv/2026`) uses 48px
desktop / 36px mobile at weight 600.

## Fonts

Zero silent fallback. Display and body stacks use only families served by
`/fonts/site-fonts.css`:

- Clash Display
- Rektorat Heavy
- Inter
- Archivo Black

Forbidden where display or body fonts are declared:

- Arimo
- Arial
- Times New Roman
- Unloaded names such as `NN Rektorat`

Blog post titles, `.post-nav-title`, and archive post titles use Clash Display so
they match article H1/H2 and never fall through to an unloaded face.

## Links

Zero raw browser-blue (`rgb(0, 0, 238)`) and zero purple visited links.
Round 2 target.

## Mobile gutter and overflow

- Horizontal gutter is at least 16px.
- Zero horizontal overflow at 390×844 and 360×780.
- On blog posts, body text and captions align at `x=24`.
- `/forste-kamp` hero caption (`figure.article-header-image > figcaption`) uses the
  same 24px inline padding as other mobile captions.

## Column and rail alignment

Flush column / rail alignment with a 2px tolerance.
Round 3 target.

## Interface typography polish

Rounds 2–3 targets:

- No forced `text-transform: uppercase` on `@handles`
- `text-wrap: balance` on headings
- Unified metadata block above H1

## Preserved baseline

These stay as published:

- 520px desktop prose
- 17px Inter body text
- Existing colors
- Zero extra visible affiliate labels
- `/xrp-playbook/` affiliate block stays English in both NO and EN

## Round map

| Round | Scope | CI |
|---|---|---|
| Round 1 (`typo-1`) | H1 dominance, loaded fonts, mobile gutter, unclamped playbook titles | Blocking in `tools/verify-build.py` |
| Round 2 | Browser-blue / visited links, `@handle` casing | Documented, non-blocking |
| Round 3 | Flush column / rail alignment, metadata block, heading wrap | Documented, non-blocking |
