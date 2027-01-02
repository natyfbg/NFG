"""The picture that shows when someone shares a link (og:image in base.html), 1200 x 630.

Every page has the one of Home. A workout of the coach, a program, an exercise and a recipe have
their own: the page's color, its name and the same drawn person. They're drawn when a messenger
asks for one and kept in Cloudflare; the address carries a fingerprint of what's on the picture,
so a new name gets a new address.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import unicodedata
from functools import lru_cache
from typing import Callable, List, Optional, Tuple

from flask import Flask, Response, abort
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

URL = "/share/"
SIZE = W, H = 1200, 630
LOOK = 1  # one more when the drawing below changes, or people keep seeing the old one
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
INK, SOFT, WHITE, GOLD, HONEY = "#141413", "#55504a", "#ffffff", "#ffb42e", "#ffcf76"
MACROS = (("protein", "#c8402f"), ("carbs", "#2f7fc1"), ("fat", "#b07812"))
LEFT, BOTTOM = 64, 64
HOME = {
    "title": "What are we training today?",
    "posters": (
        ("Legs", "goblet-squat", "#bedacb", 1080, 414, -7),
        ("Push", "barbell-bench-press", "#f3c0bd", 813, 244, 6),
    ),
}


# -----------------------------------------------------------------------------
# The pieces
# -----------------------------------------------------------------------------
@lru_cache(maxsize=64)
def _font(head: bool, size: int) -> ImageFont.FreeTypeFont:
    name = "gabarito-latin.woff2" if head else "figtree-latin.woff2"
    font = ImageFont.truetype(os.path.join(STATIC, "fonts", name), size)
    font.set_variation_by_axes([800 if head else 650])
    return font


def _plain(text: str) -> str:
    """What the fonts can write: "ł" and "ş" without their marks, no emoji."""
    out = ""
    for ch in str(text or "").translate(str.maketrans("łŁđĐı", "lLdDi")):
        if ord(ch) < 0x100 or ch in "–—‘’“”…":
            out += ch
        else:
            out += "".join(c for c in unicodedata.normalize("NFKD", ch) if ord(c) < 0x100)
    return " ".join(out.split())


def _shade(color: str) -> Tuple[int, int, int]:
    """A day's color, dark enough for white words (app.css does the same)."""
    return tuple(round(int(color[i : i + 2], 16) * 0.84) for i in (1, 3, 5))  # type: ignore


@lru_cache(maxsize=64)
def _round(w: int, h: int, r: int) -> Image.Image:
    """A mask with smooth round corners."""
    big = Image.new("L", (w * 4, h * 4), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), r * 4, fill=255)
    return big.resize((w, h), Image.LANCZOS)


def _block(img: Image.Image, x: int, y: int, w: int, h: int, r: int, color) -> None:
    img.paste(Image.new("RGB", (w, h), color), (x, y), _round(w, h, r))


@lru_cache(maxsize=1)
def _mark() -> Image.Image:
    """The logo the other way round, the gold mark on black: the page may be gold itself."""
    with Image.open(os.path.join(STATIC, "img", "brand", "logo-128.png")) as found:
        logo = found.convert("RGBA")
    out = Image.new("RGB", logo.size, INK)
    out.paste(GOLD, (0, 0), ImageOps.autocontrast(ImageOps.invert(logo.getchannel("R"))))
    out.putalpha(logo.getchannel("A"))
    return out


def _figure(slug: str) -> Optional[Image.Image]:
    """The drawn person, cut to what's on the sheet."""
    path = os.path.join(STATIC, "img", "body", "s", "big", f"{slug}.webp")
    if not slug or os.path.basename(slug) != slug or not os.path.exists(path):
        return None
    with Image.open(path) as found:
        figure = found.convert("RGBA")
    return figure.crop(figure.getbbox())


def _fit(figure: Image.Image, w: int, h: int) -> Image.Image:
    scale = min(w / figure.width, h / figure.height)
    size = max(1, round(figure.width * scale)), max(1, round(figure.height * scale))
    return figure.resize(size, Image.LANCZOS)


def _wrap(text: str, font: ImageFont.FreeTypeFont, room: int) -> List[str]:
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and font.getlength(longer) > room:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def _lines(text: str, room: int) -> Tuple[int, List[str]]:
    """(size, lines): the name as big as it fits. Two lines before three, as long as they
    stay big; a name too long even then loses its end."""
    for most, smallest in ((1, 104), (2, 80), (3, 48)):
        for size in range(104, smallest - 1, -4):
            font = _font(True, size)
            lines = _wrap(text, font, room)
            if len(lines) <= most and max(font.getlength(line) for line in lines) <= room:
                return size, lines
    return 48, lines[:3]


def _name(draw: ImageDraw.ImageDraw, text: str, bottom: int, room: int) -> None:
    size, lines = _lines(text, room)
    y = bottom - round(size * 0.98) * len(lines)
    for line in lines:
        draw.text((LEFT - 3, y), line, font=_font(True, size), fill=INK)
        y += round(size * 0.98)


def _pills(img: Image.Image, labels: List[str], room: int) -> None:
    x, font = LEFT, _font(False, 31)
    for label in labels:
        w = round(font.getlength(label)) + 48
        if x + w > LEFT + room:
            break
        _block(img, x, H - BOTTOM - 58, w, 58, 29, WHITE)
        ImageDraw.Draw(img).text(
            (x + w / 2, H - BOTTOM - 29), label, font=font, fill=INK, anchor="mm"
        )
        x += w + 12


def _week(img: Image.Image, days: List[dict], room: int) -> None:
    gap = 10
    w = min(116, (room - gap * (len(days) - 1)) // len(days))
    for n, day in enumerate(days):
        x, name = LEFT + n * (w + gap), _plain(day["name"])
        _block(img, x, H - BOTTOM - 68, w, 68, 16, _shade(day["color"]))
        words = [name]
        font = _font(False, 27)
        if font.getlength(name) > w - 12 and " " in name:
            words = name.split(" ", 1)
        size = 27
        while size > 14 and max(_font(False, size).getlength(t) for t in words) > w - 12:
            size -= 1
        ImageDraw.Draw(img).multiline_text(
            (x + w / 2, H - BOTTOM - 34),
            "\n".join(words),
            font=_font(False, size),
            fill=WHITE,
            anchor="mm",
            align="center",
            spacing=2,
        )


def _ring(img: Image.Image, macros: dict) -> int:
    """A recipe has nobody on it: its calories, and a ring of where they come from."""
    side, line = 400, 46
    x, y = W - 90 - side, (H - side) // 2
    _block(img, x, y, side, side, side // 2, WHITE)
    big = Image.new("RGBA", (side * 3, side * 3), (0, 0, 0, 0))
    draw, box = ImageDraw.Draw(big), [54, 54, side * 3 - 54, side * 3 - 54]
    parts = [macros.get(k, 0) * (9 if k == "fat" else 4) for k, _ in MACROS]
    at, whole = -90.0, sum(parts) or 1
    for part, (_, color) in zip(parts, MACROS):
        end = at + 360 * part / whole
        draw.arc(box, at + 2, max(at + 2, end - 2), fill=color, width=line * 3)
        at = end
    big = big.resize((side, side), Image.LANCZOS)
    img.paste(big, (x, y), big)
    draw = ImageDraw.Draw(img)
    cx, cy = x + side // 2, y + side // 2
    draw.text(
        (cx, cy - 16), str(macros.get("kcal", "")), font=_font(True, 92), fill=INK, anchor="mm"
    )
    draw.text((cx, cy + 52), "kcal", font=_font(False, 32), fill=SOFT, anchor="mm")
    return x


def _poster(
    img: Image.Image, name: str, slug: str, color: str, cx: int, cy: int, turn: int
) -> None:
    """A small card like the ones on Train, a little turned, with its shadow."""
    w, h, room = 290, 400, 50
    card = Image.new("RGB", (w, h), color)
    figure = _figure(slug)
    if figure:
        figure = _fit(figure, w - 36, h - 130)
        card.paste(figure, ((w - figure.width) // 2, 26), figure)
    ImageDraw.Draw(card).text((28, h - 34), name, font=_font(True, 44), fill=INK, anchor="ls")
    sheet = Image.new("RGBA", (w + 2 * room, h + 2 * room), color + "00")
    sheet.paste(card, (room, room), _round(w, h, 34))
    sheet = sheet.rotate(turn, Image.BICUBIC, expand=True)
    dark = Image.new("RGBA", sheet.size, (70, 45, 0, 0))
    dark.putalpha(sheet.getchannel("A").point(lambda a: a // 5))
    dark = dark.filter(ImageFilter.GaussianBlur(18))
    at = cx - sheet.width // 2, cy - sheet.height // 2
    img.paste(dark, (at[0], at[1] + 16), dark)
    img.paste(sheet, at, sheet)


# -----------------------------------------------------------------------------
# The picture
# -----------------------------------------------------------------------------
def draw(card: dict) -> bytes:
    """A card {title, color (the light top of its page), pills, week, picture, macros} as a
    JPEG; HOME for everything else."""
    img = Image.new("RGB", SIZE, card.get("color") or HONEY)
    edge = W - 40
    if card.get("posters"):
        for poster in card["posters"]:
            _poster(img, *poster)
        edge = 745
    elif card.get("macros"):
        edge = _ring(img, card["macros"])
    else:
        figure = _figure(card.get("picture") or "")
        if figure:
            figure = _fit(figure, 540, 530)
            edge = W - 50 - (max(figure.width, 440) + figure.width) // 2
            img.paste(figure, (edge, (H - figure.height) // 2 + 6), figure)
    room = edge - LEFT - 24
    logo = _mark().resize((68, 68), Image.LANCZOS)
    img.paste(logo, (LEFT, 56), logo)
    pen = ImageDraw.Draw(img)
    pen.text((LEFT + 86, 90), "Qiltsim", font=_font(True, 46), fill=INK, anchor="lm")
    bottom = H - BOTTOM + 8
    days, pills = card.get("week") or [], [_plain(p) for p in card.get("pills") or []]
    if days:
        _week(img, days, room)
        bottom = H - BOTTOM - 68 - 28
    elif any(pills):
        _pills(img, [p for p in pills if p], room)
        bottom = H - BOTTOM - 58 - 28
    _name(pen, _plain(card["title"]) or "Qiltsim", bottom, room)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=86, optimize=True)
    return out.getvalue()


def fingerprint(card: dict) -> str:
    text = json.dumps([LOOK, card], sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:10]


def register(app: Flask, find: Callable[..., Optional[dict]]) -> None:
    """`find(kind, slug, doc=None)` is the card of something everyone may see, or None."""

    @lru_cache(maxsize=24)  # about 100 KB each
    def drawn(text: str) -> bytes:
        return draw(json.loads(text))

    @app.template_global()
    def share_image(kind: str = "", slug: str = "", doc: Optional[dict] = None) -> str:
        """The address of a page's picture, without the domain."""
        card = find(kind, slug, doc) if kind else None
        name = f"{kind}/{slug}" if card else "qiltsim"
        return f"{URL}{name}.jpg?v={fingerprint(card or HOME)}"

    def reply(card: Optional[dict]) -> Response:
        if not card:
            abort(404)
        resp = Response(drawn(json.dumps(card, sort_keys=True)), mimetype="image/jpeg")
        resp.headers["Cache-Control"] = "public, max-age=604800"
        return resp

    @app.get(URL + "qiltsim.jpg")
    def share_home():
        return reply(HOME)

    @app.get(URL + "<kind>/<slug>.jpg")
    def share_one(kind: str, slug: str):
        return reply(find(kind, slug))
