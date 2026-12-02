"""Bootstrap served from our domain: the official files, and a trimmed stylesheet that
still has every Bootstrap class the templates use (scripts/trim_bootstrap.mjs)."""

import base64
import hashlib
import os
import re

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(BACKEND, "static", "vendor", "bootstrap-5.3.3")
TEMPLATES = os.path.join(BACKEND, "templates")

# The integrity hashes jsDelivr publishes for Bootstrap 5.3.3 (the ones base.html used).
OFFICIAL = {
    "bootstrap.min.css": "QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH",
    "bootstrap.bundle.min.js": "YvpcrYf0tY3lHB60NNkmXc5s9fDVZLESaAA55NDzOxhy9GkcIdslK1eN7N6jIeHz",
}


def _read(name):
    with open(os.path.join(VENDOR, name), "rb") as f:
        return f.read()


def test_vendored_files_are_the_official_release():
    for name, want in OFFICIAL.items():
        got = base64.b64encode(hashlib.sha384(_read(name)).digest()).decode()
        assert got == want, f"{name} isn't the official Bootstrap 5.3.3 file"


def _template_classes():
    found = set()
    for root, _, files in os.walk(TEMPLATES):
        for f in files:
            if not f.endswith((".html", ".js")):
                continue
            with open(os.path.join(root, f), encoding="utf-8") as fh:
                text = fh.read()
            for attr in re.findall(r'class="([^"]*)"', text):
                attr = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", " ", attr)
                found.update(t for t in attr.split() if re.fullmatch(r"[a-z][a-z0-9-]*", t))
            for t in re.findall(r"classList\.(?:add|remove|toggle)\('([a-z][a-z0-9-]*)'", text):
                found.add(t)
    return found


def test_trimmed_stylesheet_keeps_every_bootstrap_class_in_use():
    full = _read("bootstrap.min.css").decode()
    trimmed = _read("bootstrap.trimmed.min.css").decode()

    def defines(css, cls):
        return re.search(r"\." + re.escape(cls) + r"(?![\w-])", css) is not None

    missing = sorted(c for c in _template_classes() if defines(full, c) and not defines(trimmed, c))
    assert not missing, (
        f"Bootstrap classes used in templates but trimmed away: {missing}. "
        "Run scripts/trim_bootstrap.mjs and bump BOOTSTRAP_V in assets.py."
    )


def test_trimmed_stylesheet_keeps_runtime_states():
    trimmed = _read("bootstrap.trimmed.min.css").decode()
    for sel in (
        ".dropdown-menu.show",
        ".modal.show",
        ".collapse:not(.show)",
        ".fade",
        ".tab-content>.active",
        ".modal-backdrop",
        ".visually-hidden",
        "[data-bs-theme=dark]",
    ):
        assert sel in trimmed, sel
