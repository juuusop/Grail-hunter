# Grail Atlas (site)

The finds browser for the scanner, published as a private claude.ai artifact.

    python atlas/build_page.py . OUT/atlas.html ATLAS_IMAGES_CHECKOUT

- `atlas_template.html`: markup + styles, `atlas_app.js`: the app; both are inlined with the data JSON into one page.
- Pictures ship next to the page: `img/sN.jpg` (120 px sprites) and `hi/hN.webp` (360 px sheets from the `atlas-images` branch).
  Publish all of them with the page (max 255 files per publish, so split over two).
- Views: Etusivu, Sulle (`data/sulle.json`, read live from the repo in the browser), Löydöt (faceted filters, category tree, brand picker, sizes), Brändit (brand guide), Poiminnat,
  Tallessa (hearts, per browser), Logiikka. Item and brand pages open as sheets, so the list and its filters never reset.
- Filters, sort, loaded rows and scroll per view are kept in localStorage (`atlas-state-v2`, migrates `atlas-state-v1`).
- `notes.py` (brand notes) and `picks.py` (curator picks) feed the "why" lines.

## Publishing (private)

The Atlas is a private claude.ai artifact that opens only for its owner: https://claude.ai/artifact/K79A9Dtsd4mVh5axh9V6op
There is no public copy any more (30.12.2026). A Claude session publishes it with `publish_files`:

- **Sulle tab only (~5 files, do this often):** `python atlas/build_sulle.py . OUT` → publish `sulle.json` and `su/sN.webp`.
- **Whole site:** `python atlas/build_page.py . OUT/index.html ATLAS_IMAGES_CHECKOUT` → publish `index.html`, `img/`, `hi/`, `su/`,
  `sulle.json` and remove the old sheets the new page no longer uses.

An artifact may load only its own files, so every picture ships with it. The live lists are `SULLE.md` and `FINDS.md` on GitHub.
