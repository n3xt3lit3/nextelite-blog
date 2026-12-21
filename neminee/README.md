# Neminee posters

The `/neminee` page is built from `neminee/posters.json`. Each plate is a finished
template example. Leave `imageUrl` empty to keep the live typographic layout.
Set `imageUrl` to a file under `neminee/images/` and the photo is placed inside
that plate’s masthead and frame.

## Swap a plate in three steps

1. Drop a jpg, png, or webp into `neminee/images/` (plain filename, under 2 MB).
2. In `neminee/posters.json`, set that plate’s `imageUrl` to `images/my-poster.jpg`.
   Keep `theme` as `m-monde`, `uomo-blush`, `gallery-serif`, or `monochrome-frame`.
3. Run `python3 build.py`. The catalog is checked, `neminee/portfolio-data.js` is
   rewritten, and `/neminee` is rebuilt with cache-busted CSS and JS.

To add a new plate, copy an existing object in `plates`, give it a unique `id`,
and list that id on a two-plate spread in the matching category. Then run
`python3 build.py` again.

`python3 tools/verify-build.py` confirms the catalog, the generated data file,
and the published page.
