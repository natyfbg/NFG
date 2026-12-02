"""Third-party files the pages load, served from our own domain.

Bootstrap 5.3.3 lives in static/vendor/bootstrap-5.3.3/: the untouched files (the CSS
is kept as the reference for scripts/trim_bootstrap.mjs and tests/test_vendor.py) and
bootstrap.trimmed.min.css, the stylesheet pages actually load (about 13 KB compressed
instead of 31). Same-origin means no extra connection on a phone's first visit, and the
offline worker can keep them. BOOTSTRAP_V goes in the URL (?v=), so they are cached for a
year; bump it whenever the files change (a re-trim, a Bootstrap upgrade).
"""

from flask import url_for

BOOTSTRAP_DIR = "vendor/bootstrap-5.3.3"
BOOTSTRAP_V = "5.3.3-1"


def bootstrap_css() -> str:
    return url_for("static", filename=f"{BOOTSTRAP_DIR}/bootstrap.trimmed.min.css", v=BOOTSTRAP_V)


def bootstrap_js() -> str:
    return url_for("static", filename=f"{BOOTSTRAP_DIR}/bootstrap.bundle.min.js", v=BOOTSTRAP_V)
