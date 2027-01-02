"""The exercise pictures as coloured pencil sketches: python tools/figures/sketch/sketch.py [slugs]

Writes static/img/body/s/<slug>.webp (a card) and s/big/<slug>.webp (its page). About 12
seconds each; `--part 0/2` does every other one, to run two at once. `--look folder` writes big
PNGs there instead, to check before anything changes on the site."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT / "backend")]

import cv2  # noqa: E402
import second_look  # noqa: E402,F401  (and fixes: they change POSES)
import numpy as np  # noqa: E402
from draw import exercises  # noqa: E402
from pencil import draw  # noqa: E402
from PIL import Image  # noqa: E402
from poses import POSES  # noqa: E402
from world import build, lit  # noqa: E402

OUT = ROOT / "backend/static/img/body/s"
SIZES = {OUT: (480, 600), OUT / "big": (800, 1000)}  # three dots a point on a phone


def picture(slug, library, size):
    """One sketch on nothing, as an RGBA image."""
    drawn, alpha = draw(lit(slug, library, build(slug, library), count=48, res=700))
    drawn, alpha = (cv2.resize(x, size, interpolation=cv2.INTER_AREA) for x in (drawn, alpha))
    color = np.where(alpha[..., None] > 0.004, drawn / np.maximum(alpha, 0.004)[..., None], 0)
    return Image.fromarray((np.dstack([color, alpha]) * 255).clip(0, 255).astype(np.uint8))


def save(image, slug):
    for folder, size in SIZES.items():
        folder.mkdir(parents=True, exist_ok=True)
        small = image.resize(size, Image.LANCZOS)
        small.save(folder / f"{slug}.webp", quality=62, alpha_quality=90, method=6)


def main():
    ask = argparse.ArgumentParser(description=__doc__)
    ask.add_argument("slugs", nargs="*")
    ask.add_argument("--part", default="0/1")
    ask.add_argument("--look")
    a = ask.parse_args()
    part, parts = map(int, a.part.split("/"))
    library = exercises()
    for slug in (a.slugs or sorted(POSES))[part::parts]:
        image = picture(slug, library, (800, 1000))
        if a.look:
            Path(a.look).mkdir(parents=True, exist_ok=True)
            image.save(Path(a.look) / f"{slug}.png")
        else:
            save(image, slug)
        print(slug, flush=True)


if __name__ == "__main__":
    main()
