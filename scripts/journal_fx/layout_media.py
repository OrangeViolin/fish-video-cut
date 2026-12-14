"""Local, muted inserts and original explanatory cards. Never fetch network assets."""

import json
import math
from functools import lru_cache
from pathlib import Path

import cv2 as cv
from PIL import Image as I, ImageDraw as D, ImageOps as O

from art import centered, cream, dk, ink, label, mint, size_for, star, stroke, white, yellow
from cards import DECOR, emblem
from media import Fraction, probe

EXTRA = {"breakout", "tutorial", "contrast", "quad", "phone", "collage"}
MOVIES = {".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm"}


def source_key(spec, base):
    if not isinstance(spec, dict):
        raise ValueError("Use a local path or an illustrated slide object")
    if "path" not in spec:
        if not spec.get("title") or spec.get("icon", "book") not in DECOR:
            raise ValueError("A diagram needs a title and a valid icon")
        if "lines" in spec and not 1 <= len(spec["lines"]) <= 5:
            raise ValueError("Keep one to five rows on the illustrated insert")
        return None
    if not isinstance(spec["path"], str) or "://" in spec["path"]:
        raise ValueError("Use local media files")
    path = (base / spec["path"]).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Insert is not a file")
    return path


def check_layout(c, base):
    k = c["fx"]
    beats = c.get("beats", [])
    duration = c["duration"]
    items = []
    if "specs" in c:
        raise ValueError("Use glasses in a shot where the full-size face is visible")
    if k == "breakout" and len(c.get("text", "")) != 2:
        raise ValueError("Breakout needs two hero characters")
    if k == "contrast" and (len(c.get("lines", [])) != 2 or len(beats) != 2):
        raise ValueError("Use two beats and two lines for contrast")
    if k == "collage" and (
        len(c.get("stickers", [])) != 2 or any(t not in DECOR for t in c["stickers"])
    ):
        raise ValueError("Use two sticker icons from the card set")
    if k == "tutorial":
        if c.get("style", "circle") not in ("circle", "dashed", "split", "screen"):
            raise ValueError("Use circle, dashed, split or screen presenter style")
        if not c.get("heading"):
            raise ValueError("Supply a tutorial heading")
        if "focus" in c:
            x, y, w, h = c["focus"]
            if min(x, y) < 0 or min(w, h) <= 0 or x + w > 1.000001 or y + h > 1.000001:
                raise ValueError("Focus is an x,y,width,height fraction of the source frame")
            if not 0 <= c.get("at", 0.4) < duration or not 1 <= c.get("zoom", 1.4) <= 2:
                raise ValueError("Check focus time and zoom")
        items = [(c["media"], duration)]
    if k == "quad":
        if (
            len(c.get("tiles", [])) != 4
            or len(beats) != 4
            or any(not t.get("label") for t in c["tiles"])
        ):
            raise ValueError("Use four labelled tiles and four ordered beats")
        items = [(item, duration) for item in c["tiles"]]
    if k == "phone":
        if not beats or len(beats) != len(c.get("screens", [])) or beats[0] != 0:
            raise ValueError("One beat per phone screen, beginning at 0")
        items = [
            (spec, end - start) for spec, start, end in zip(c["screens"], beats, [*beats[1:], duration])
        ]
    for spec, span in items:
        path = source_key(spec, base)
        if path is None:
            continue
        if path.suffix.lower() not in MOVIES:
            with I.open(path) as pic:
                pic.verify()
            continue
        if "at" not in spec or not math.isfinite(spec["at"]) or spec["at"] < 0:
            raise ValueError("Movie inserts need an explicit nonnegative 'at' start in seconds")
        stream = next(
            s
            for s in probe(path)["streams"]
            if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]
        )
        fps = Fraction(stream["avg_frame_rate"])
        if fps <= 0 or abs(float(fps - Fraction(stream["r_frame_rate"]))) > 0.0001:
            raise ValueError("Prepare a constant-rate insert first")
        if stream.get("color_transfer") in ("smpte2084", "arib-std-b67") or "bt2020" in stream.get(
            "color_space", ""
        ):
            raise ValueError("Tone-map the insert to SDR Rec.709 first")
        length = (
            int(stream["nb_frames"]) / float(fps)
            if stream.get("nb_frames")
            else float(stream["duration"])
        )
        if length + 1e-5 < spec["at"] + span:
            raise ValueError(f"Insert {path.name} is too short for this shot. Choose a valid in point.")


@lru_cache(14)
def illustration(params, w, h):
    data = json.loads(params)
    icon = data.get("icon", "book")
    rows = data.get("lines", [])
    color = data.get("color", "#205548")
    im = I.new("RGBA", (w, h), cream if rows else color)
    d = D.Draw(im)

    def write(x, y, s, size, col=ink, anchor="mm", space=0.86):
        label(d, x * w, y * h, s, size_for(s, round(w * size), round(w * space)), col, anchor)

    if rows:
        for i in range(round(h * 0.24), h, round(w * 0.046)):
            d.line((0, i, w, i), fill="#E4D7BD", width=2)
        d.line((0.066 * w, 0, 0.066 * w, h), fill="#D99577", width=3)
        write(0.113, 0.072, "01fish   /   分镜示意", 0.036, dk, "lm")
        write(0.11, 0.165, data["title"], 0.084, ink, "lm", 0.65)
        centered(im, emblem(icon), w * 0.84, h * 0.14, -8, 0.19 * w / 530)
        for i, line in enumerate(rows):
            y = 0.31 + (0.53 * i / max(1, len(rows) - 1))
            d.rounded_rectangle(
                (0.1 * w, (y - 0.053) * h, 0.928 * w, (y + 0.053) * h),
                0.018 * w,
                fill="#FFFAEB",
                outline="#C6C9AB",
                width=3,
            )
            write(0.165, y, f"{i + 1:02d}", 0.04, "#207459")
            write(0.23, y, line, 0.052, ink, "lm", 0.655)
        write(0.53, 0.956, data.get("sub", "按口播顺序安排镜头"), 0.032, dk)
    else:
        for y in range(0, h, max(1, round(w * 0.09))):
            d.line((0, y, w, y), fill="#FFFFFF16", width=2)
        for x in range(0, w, max(1, round(w * 0.09))):
            d.line((x, 0, x, h), fill="#FFFFFF16", width=2)
        # A flat grid is sufficient for diagrams. Resolve its alpha against the chosen paper.
        bg = I.new("RGBA", (w, h), color)
        bg.alpha_composite(im)
        im = bg
        d = D.Draw(im)
        write(0.5, 0.096, "01fish   /   示意", 0.046, cream)
        star(d, 0.18 * w, 0.28 * h, w * 0.041, mint)
        star(d, 0.83 * w, 0.546 * h, w * 0.056, yellow)
        centered(im, emblem(icon), w * 0.5, h * 0.405, -5, min(0.69 * w, 0.51 * h) / 566)
        write(0.5, 0.746, data["title"], 0.129, white)
        stroke(d, round(0.24 * w), round(0.832 * h), round(0.53 * w), yellow)
        if data.get("sub"):
            write(0.5, 0.91, data["sub"], 0.054, cream)
    return im.convert("RGB")


@lru_cache(8)
def photo(path):
    with I.open(path) as im:
        source = O.exif_transpose(im).convert("RGBA")
        paper = I.new("RGB", source.size, cream)
        paper.paste(source, (0, 0), source)
        return paper


class Take:
    def __init__(self, path):
        self.cap = cv.VideoCapture(str(path))
        if not self.cap.isOpened():
            raise ValueError(f"Cannot decode insert {path.name}")
        self.fps = self.cap.get(cv.CAP_PROP_FPS)
        self.n = -1
        self.pic = None

    def frame(self, sec):
        f = int(math.floor(self.fps * sec + 1e-6))
        if self.n == f:
            return self.pic
        if f != self.n + 1 and not self.cap.set(cv.CAP_PROP_POS_FRAMES, f):
            raise ValueError(f"Cannot seek to insert frame {f}")
        ok, bgr = self.cap.read()
        if not ok:
            raise EOFError(f"Missing insert frame {f}")
        self.pic = I.fromarray(cv.cvtColor(bgr, cv.COLOR_BGR2RGB))
        self.n = f
        return self.pic

    def __del__(self):
        if hasattr(self, "cap"):
            self.cap.release()


class Bank:
    def __init__(self, base):
        self.base = Path(base)
        self.takes = {}

    def frame(self, spec, t, w, h):
        key = source_key(spec, self.base)
        if key is None:
            return illustration(json.dumps(spec, sort_keys=True, ensure_ascii=False), w, h)
        if key.suffix.lower() not in MOVIES:
            return photo(key)
        index = (key, spec["at"])
        if index not in self.takes:
            if len(self.takes) >= 6:
                old = next(iter(self.takes))
                self.takes.pop(old).cap.release()
            self.takes[index] = Take(key)
        return self.takes[index].frame(t + spec["at"])
