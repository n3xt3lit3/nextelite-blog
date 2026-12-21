/**
 * Neminee portfolio data
 *
 * This file is the single source for covers, spreads, and captions.
 * The page at /neminee/ reads window.NEMINEE_PORTFOLIO and draws
 * typographic plates when a plate has no photograph yet.
 *
 * HOW TO SWAP IN YOUR OWN POSTER, ARTWORK, OR PHOTO
 * ------------------------------------------------
 * 1. Put the file in neminee/images/  (jpg, png, or webp; keep it under 2 MB).
 *    Use a plain studio filename, for example:  my-poster.jpg
 *    Avoid camera-roll names such as IMG_1234.jpg.
 * 2. Find the plate below and set:
 *       image: "images/my-poster.jpg"
 * 3. Optional framing:
 *       fit: "cover"    fills the 3:4 plate (default, gallery crop)
 *       fit: "contain"  shows the whole picture on the plate ground
 * 4. Update alt so the picture has a short description.
 * 5. Leave image empty ("") to keep the typographic template.
 *
 * Example:
 *   {
 *     template: "monde-n",
 *     kicker: "EDITION 01",
 *     title: "NEMINEE",
 *     meta: "POSTERS  ·  01 A",
 *     image: "images/my-poster.jpg",
 *     fit: "cover",
 *     alt: "Neminee poster, edition 01"
 *   }
 *
 * Categories open from the overview grid and from the URL hash:
 *   #posters   #artwork   #editorial   #covers   #film
 * A numbered spread can be linked as #posters/2
 */
(function (root) {
  "use strict";

  function plate(fields) {
    return {
      template: fields.template,
      kicker: fields.kicker || "",
      title: fields.title || "NEMINEE",
      meta: fields.meta || "",
      line: fields.line || "",
      image: fields.image || "",
      fit: fields.fit || "cover",
      alt: fields.alt || fields.title || "Neminee plate"
    };
  }

  function spread(index, left, right) {
    return {
      index: index,
      plates: [plate(left), plate(right)]
    };
  }

  root.NEMINEE_PORTFOLIO = {
    brand: "NEMINEE",
    categories: [
      {
        id: "posters",
        label: "POSTERS",
        cover: plate({
          template: "monde-n",
          kicker: "EDITION 01",
          title: "NEMINEE",
          meta: "POSTERS",
          alt: "Neminee posters cover, edition 01"
        }),
        spreads: [
          spread(1,
            { template: "monde-n", kicker: "EDITION 01", title: "NEMINEE", meta: "POSTERS  ·  01 A", line: "STUDIO PLATE", alt: "Neminee poster, edition 01, plate A" },
            { template: "monde-black", kicker: "N° 01", title: "NEMINEE", meta: "POSTERS  ·  01 B", line: "VESTERÅLEN", alt: "Neminee poster, edition 01, plate B" }
          ),
          spread(2,
            { template: "monde-split", kicker: "EDITION 02", title: "NEMINEE", meta: "POSTERS  ·  02 A", line: "PINK RULE", alt: "Neminee poster, edition 02, plate A" },
            { template: "monde-pink", kicker: "STUDIO", title: "NEMINEE", meta: "POSTERS  ·  02 B", line: "ELECTRIC FIELD", alt: "Neminee poster, edition 02, plate B" }
          ),
          spread(3,
            { template: "monde-frame", kicker: "PLATE 03", title: "NEMINEE", meta: "POSTERS  ·  03 A", line: "WHITE MOUNT", alt: "Neminee poster, edition 03, plate A" },
            { template: "monde-n", kicker: "EDITION 03", title: "NEMINEE", meta: "POSTERS  ·  03 B", line: "MONOGRAM", alt: "Neminee poster, edition 03, plate B" }
          ),
          spread(4,
            { template: "monde-black", kicker: "N° 04", title: "NEMINEE", meta: "POSTERS  ·  04 A", line: "NIGHT PRESS", alt: "Neminee poster, edition 04, plate A" },
            { template: "monde-split", kicker: "EDITION 04", title: "NEMINEE", meta: "POSTERS  ·  04 B", line: "CUT PAGE", alt: "Neminee poster, edition 04, plate B" }
          ),
          spread(5,
            { template: "monde-pink", kicker: "EDITION 05", title: "NEMINEE", meta: "POSTERS  ·  05 A", line: "LAST FORM", alt: "Neminee poster, edition 05, plate A" },
            { template: "monde-frame", kicker: "ARCHIVE", title: "NEMINEE", meta: "POSTERS  ·  05 B", line: "STUDIO CLOSE", alt: "Neminee poster, edition 05, plate B" }
          )
        ]
      },
      {
        id: "artwork",
        label: "ARTWORK",
        cover: plate({
          template: "art-mount",
          kicker: "WORK 01",
          title: "NEMINEE",
          meta: "ARTWORK",
          alt: "Neminee artwork cover"
        }),
        spreads: [
          spread(1,
            { template: "art-mount", kicker: "WORK 01", title: "NEMINEE", meta: "ARTWORK  ·  01 A", line: "IVORY MOUNT", alt: "Neminee artwork, work 01, plate A" },
            { template: "art-line", kicker: "STUDY", title: "NEMINEE", meta: "ARTWORK  ·  01 B", line: "CHARCOAL RULE", alt: "Neminee artwork, work 01, plate B" }
          ),
          spread(2,
            { template: "art-field", kicker: "WORK 02", title: "NEMINEE", meta: "ARTWORK  ·  02 A", line: "QUIET FIELD", alt: "Neminee artwork, work 02, plate A" },
            { template: "art-type", kicker: "MARK", title: "N", meta: "ARTWORK  ·  02 B", line: "MONOGRAM STUDY", alt: "Neminee artwork, work 02, plate B" }
          ),
          spread(3,
            { template: "art-grid", kicker: "WORK 03", title: "NEMINEE", meta: "ARTWORK  ·  03 A", line: "MEASURED GRID", alt: "Neminee artwork, work 03, plate A" },
            { template: "art-mount", kicker: "WORK 03", title: "NEMINEE", meta: "ARTWORK  ·  03 B", line: "GALLERY EDGE", alt: "Neminee artwork, work 03, plate B" }
          ),
          spread(4,
            { template: "art-line", kicker: "WORK 04", title: "NEMINEE", meta: "ARTWORK  ·  04 A", line: "HAIRLINE", alt: "Neminee artwork, work 04, plate A" },
            { template: "art-field", kicker: "TONE", title: "NEMINEE", meta: "ARTWORK  ·  04 B", line: "WARM IVORY", alt: "Neminee artwork, work 04, plate B" }
          ),
          spread(5,
            { template: "art-type", kicker: "WORK 05", title: "NEMINEE", meta: "ARTWORK  ·  05 A", line: "SET IN TYPE", alt: "Neminee artwork, work 05, plate A" },
            { template: "art-grid", kicker: "CLOSE", title: "NEMINEE", meta: "ARTWORK  ·  05 B", line: "LAST MEASURE", alt: "Neminee artwork, work 05, plate B" }
          )
        ]
      },
      {
        id: "editorial",
        label: "EDITORIAL",
        cover: plate({
          template: "edit-coral",
          kicker: "ISSUE 01",
          title: "NEMINEE",
          meta: "EDITORIAL",
          alt: "Neminee editorial cover"
        }),
        spreads: [
          spread(1,
            { template: "edit-coral", kicker: "ISSUE 01", title: "NEMINEE", meta: "EDITORIAL  ·  01 A", line: "LOWER THIRD", alt: "Neminee editorial, issue 01, plate A" },
            { template: "edit-mono", kicker: "FOLIO", title: "NEMINEE", meta: "EDITORIAL  ·  01 B", line: "BLACK PAGE", alt: "Neminee editorial, issue 01, plate B" }
          ),
          spread(2,
            { template: "edit-rule", kicker: "ISSUE 02", title: "NEMINEE", meta: "EDITORIAL  ·  02 A", line: "COLUMN RULE", alt: "Neminee editorial, issue 02, plate A" },
            { template: "edit-stack", kicker: "INDEX", title: "NEMINEE", meta: "EDITORIAL  ·  02 B", line: "STACKED LINE", alt: "Neminee editorial, issue 02, plate B" }
          ),
          spread(3,
            { template: "edit-caption", kicker: "ISSUE 03", title: "NEMINEE", meta: "EDITORIAL  ·  03 A", line: "CAPTION BAND", alt: "Neminee editorial, issue 03, plate A" },
            { template: "uomo-quiet", kicker: "03", title: "NEMINEE", meta: "EDITORIAL  ·  03 B", line: "TONAL FRAME", alt: "Neminee editorial, issue 03, plate B" }
          ),
          spread(4,
            { template: "edit-mono", kicker: "ISSUE 04", title: "NEMINEE", meta: "EDITORIAL  ·  04 A", line: "NIGHT FOLIO", alt: "Neminee editorial, issue 04, plate A" },
            { template: "edit-coral", kicker: "ISSUE 04", title: "NEMINEE", meta: "EDITORIAL  ·  04 B", line: "CORAL MASTHEAD", alt: "Neminee editorial, issue 04, plate B" }
          ),
          spread(5,
            { template: "edit-stack", kicker: "ISSUE 05", title: "NEMINEE", meta: "EDITORIAL  ·  05 A", line: "CLOSING LINE", alt: "Neminee editorial, issue 05, plate A" },
            { template: "edit-rule", kicker: "END", title: "NEMINEE", meta: "EDITORIAL  ·  05 B", line: "LAST COLUMN", alt: "Neminee editorial, issue 05, plate B" }
          )
        ]
      },
      {
        id: "covers",
        label: "COVERS",
        cover: plate({
          template: "uomo-masthead",
          kicker: "COVER 01",
          title: "NEMINEE",
          meta: "COVERS",
          alt: "Neminee covers plate"
        }),
        spreads: [
          spread(1,
            { template: "uomo-masthead", kicker: "COVER 01", title: "NEMINEE", meta: "COVERS  ·  01 A", line: "CORAL MASTHEAD", alt: "Neminee cover 01, plate A" },
            { template: "uomo-index", kicker: "01", title: "NEMINEE", meta: "COVERS  ·  01 B", line: "MICRO INDEX", alt: "Neminee cover 01, plate B" }
          ),
          spread(2,
            { template: "uomo-column", kicker: "COVER 02", title: "NEMINEE", meta: "COVERS  ·  02 A", line: "ARCHITECTURAL", alt: "Neminee cover 02, plate A" },
            { template: "uomo-band", kicker: "02", title: "NEMINEE", meta: "COVERS  ·  02 B", line: "TONAL BAND", alt: "Neminee cover 02, plate B" }
          ),
          spread(3,
            { template: "uomo-quiet", kicker: "COVER 03", title: "NEMINEE", meta: "COVERS  ·  03 A", line: "IVORY GROUND", alt: "Neminee cover 03, plate A" },
            { template: "uomo-masthead", kicker: "COVER 03", title: "NEMINEE", meta: "COVERS  ·  03 B", line: "MASTHEAD REPEAT", alt: "Neminee cover 03, plate B" }
          ),
          spread(4,
            { template: "uomo-index", kicker: "04", title: "NEMINEE", meta: "COVERS  ·  04 A", line: "FOLIO MARK", alt: "Neminee cover 04, plate A" },
            { template: "uomo-column", kicker: "COVER 04", title: "NEMINEE", meta: "COVERS  ·  04 B", line: "STONE FRAME", alt: "Neminee cover 04, plate B" }
          ),
          spread(5,
            { template: "uomo-band", kicker: "COVER 05", title: "NEMINEE", meta: "COVERS  ·  05 A", line: "LAST BAND", alt: "Neminee cover 05, plate A" },
            { template: "uomo-quiet", kicker: "05", title: "NEMINEE", meta: "COVERS  ·  05 B", line: "CLOSING COVER", alt: "Neminee cover 05, plate B" }
          )
        ]
      },
      {
        id: "film",
        label: "FILM",
        cover: plate({
          template: "film-bars",
          kicker: "REEL 01",
          title: "NEMINEE",
          meta: "FILM",
          alt: "Neminee film cover"
        }),
        spreads: [
          spread(1,
            { template: "film-bars", kicker: "REEL 01", title: "NEMINEE", meta: "FILM  ·  01 A", line: "LETTERBOX", alt: "Neminee film, reel 01, plate A" },
            { template: "film-slate", kicker: "SCENE 01", title: "NEMINEE", meta: "FILM  ·  01 B", line: "SLATE", alt: "Neminee film, reel 01, plate B" }
          ),
          spread(2,
            { template: "film-frame", kicker: "REEL 02", title: "NEMINEE", meta: "FILM  ·  02 A", line: "GATE", alt: "Neminee film, reel 02, plate A" },
            { template: "film-still", kicker: "STILL", title: "NEMINEE", meta: "FILM  ·  02 B", line: "FRAME HOLD", alt: "Neminee film, reel 02, plate B" }
          ),
          spread(3,
            { template: "film-credit", kicker: "REEL 03", title: "NEMINEE", meta: "FILM  ·  03 A", line: "END CARD", alt: "Neminee film, reel 03, plate A" },
            { template: "film-bars", kicker: "REEL 03", title: "NEMINEE", meta: "FILM  ·  03 B", line: "WIDE GATE", alt: "Neminee film, reel 03, plate B" }
          ),
          spread(4,
            { template: "film-slate", kicker: "SCENE 04", title: "NEMINEE", meta: "FILM  ·  04 A", line: "TAKE MARK", alt: "Neminee film, reel 04, plate A" },
            { template: "film-frame", kicker: "REEL 04", title: "NEMINEE", meta: "FILM  ·  04 B", line: "INNER GATE", alt: "Neminee film, reel 04, plate B" }
          ),
          spread(5,
            { template: "film-still", kicker: "REEL 05", title: "NEMINEE", meta: "FILM  ·  05 A", line: "LAST STILL", alt: "Neminee film, reel 05, plate A" },
            { template: "film-credit", kicker: "CLOSE", title: "NEMINEE", meta: "FILM  ·  05 B", line: "STUDIO CARD", alt: "Neminee film, reel 05, plate B" }
          )
        ]
      }
    ]
  };
})(window);
