# Brand assets

The mark in ink on the brand gold (#ffc233), written by `mobile/scripts/make_icons.py` from
`mobile/assets/mark.svg`. Don't edit the files below by hand: change the script or the mark
and run it, and the app's icons follow.

- `favicon-32.png`, `apple-touch-icon.png` (180 px), `icon-192.png`, `icon-512.png`: browser
  and home-screen icons (the last two are in the web app's manifest).
- `icon-maskable-512.png`: the mark smaller, to fit the circle Android crops icons to.
- `logo-128.png`: the sign-in and offline pages.
- `natty-logo-v5-black-gold.png`: the first logo, kept as the source of the mark's shape.

The site only shows these when the files exist (`_brand_assets()` in `app.py`).
