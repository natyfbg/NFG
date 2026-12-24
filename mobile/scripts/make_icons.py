"""The app's and the website's icons, all from mobile/assets/mark.svg.

    python mobile/scripts/make_icons.py      (needs: pip install playwright pillow, and Chrome)
"""

import re
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "mobile" / "assets"
WEB = ROOT / "backend" / "static" / "img" / "brand"
GOLD, INK, CLEAR = "#ffc233", "#171714", "transparent"

svg = (APP / "mark.svg").read_text()
BOX = re.search(r'viewBox="([^"]+)"', svg)[1]
MARK = re.search(r' d="([^"]+)"', svg)[1]

# file, size, background, mark, how much of the tile the mark fills, corner radius
ICONS = [
    (APP / "icon.png", 1024, GOLD, INK, 0.6, 0),
    (APP / "adaptive-foreground.png", 1024, CLEAR, INK, 0.42, 0),
    (APP / "adaptive-monochrome.png", 1024, CLEAR, "#000", 0.42, 0),
    (APP / "splash.png", 512, CLEAR, INK, 0.9, 0),
    (APP / "splash-dark.png", 512, CLEAR, GOLD, 0.9, 0),
    (APP / "notification.png", 96, CLEAR, "#ffffff", 0.86, 0),
    (APP / "favicon.png", 64, GOLD, INK, 0.62, 0),
    (ROOT / "mobile" / "store" / "app-icon-512.png", 512, GOLD, INK, 0.6, 0),
    (WEB / "apple-touch-icon.png", 180, GOLD, INK, 0.6, 0),
    (WEB / "icon-192.png", 192, GOLD, INK, 0.62, 0.22),
    (WEB / "icon-512.png", 512, GOLD, INK, 0.62, 0.22),
    (WEB / "icon-maskable-512.png", 512, GOLD, INK, 0.5, 0),
    (WEB / "favicon-32.png", 32, GOLD, INK, 0.68, 0.25),
    (WEB / "logo-128.png", 128, GOLD, INK, 0.62, 0.24),
]


def page(size: int, background: str, mark: str, scale: float, radius: float) -> str:
    k = size * scale
    return (
        '<body style="margin:0;background:transparent">'
        f'<div style="width:{size}px;height:{size}px;display:grid;place-items:center;'
        f'background:{background};border-radius:{radius * size}px">'
        f'<svg width="{k}" height="{k}" viewBox="{BOX}" fill="{mark}">'
        f'<path fill-rule="evenodd" d="{MARK}"/></svg></div>'
    )


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    for path, size, background, mark, scale, radius in ICONS:
        tab = browser.new_page(viewport={"width": size, "height": size})
        tab.set_content(page(size, background, mark, scale, radius))
        tab.screenshot(path=str(path), omit_background=True)
        tab.close()
        if background != CLEAR and not radius and "store" not in path.parts:
            Image.open(path).convert("RGB").save(path, optimize=True)  # stores want no alpha
    browser.close()
