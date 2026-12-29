# NextElite OG Share Card Rules

These rules apply to every public HTML page on nextelite.no. `tools/verify-build.py` enforces them on every pull request.

## `og:title`

- Use the pure page or post title only.
- Never include `—`, `--`, `|`, or a `nextelite` / `NextElite` brand suffix.
- `NextElite` belongs only in `og:site_name="NextElite"`.

## `og:site_name`

Always `NextElite`.

## `og:description`

- Never contains `Daily video picks`.
- Never duplicates or repeats `og:title` (checked case-insensitively, with punctuation ignored).
- Hub pages `/links/` and `/xrp-playbook/` omit `og:description` and `twitter:description`, so iMessage, X, and Slack cards stay photo + title + link.

## `og:image` and Twitter card

Every public HTML page must declare:

- a valid `og:image` pointing to a `1200×630` JPG or PNG file smaller than 1 MB (`1,048,576` bytes)
- `og:image:width="1200"`
- `og:image:height="630"`
- `twitter:card="summary_large_image"`

`/links/` is currently `needs_approval`, pending Nemine's visual photo approval. Until that photo is approved, `/links/` omits `og:image`, `og:image:width`, `og:image:height`, and `twitter:image`, and uses `twitter:card="summary"`. `img/share-cards/links-og.jpg` must not exist while `/links/` is `needs_approval`.

## Visual design (Apple TN3156)

Share images are clean full-bleed `1200×630` photographs (`object-fit: cover`, center-cropped).

- Keep the subject inside the center `630×630` square.
- No split-box layouts.
- No frames, borders, or badges.
- No text smaller than 48px.
- No baked-in bottom-left URLs such as `NEXTELITE.NO/...`.
