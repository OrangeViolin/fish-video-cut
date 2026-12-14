"""Scale a camera subject uniformly. Frame clipped shoulders without stretching the face."""

from functools import lru_cache
import cv2 as cv
import numpy as np
from PIL import Image as I, ImageDraw as D
from art import rgba, paste, over, lerp, W, H
from cards import PAPER


@lru_cache(10)
def bottom_cut(w, h, r):
    # Tight die-cut around the bottom, open at the top. Render the matte at two samples per pixel.
    m = I.new("L", (w * 2, h * 2))
    d = D.Draw(m)
    d.rounded_rectangle((1, -2 * r, w * 2 - 2, h * 2 - 2), radius=2 * r, fill=255)
    return np.asarray(m.resize((w, h), I.Resampling.LANCZOS))


def bust(p, c, y, rim=0):
    a = c.get("bust")
    if not a:
        p.place(y, rim)
        return
    scale = a["width"]
    p.dy = a["top"]
    p.dx = a.get("x", 0)
    p.scale = scale
    w = p.px(W * scale)
    h = p.px(H * scale)
    x = (p.im.shape[1] - w) // 2 + p.px(p.dx)
    top = p.px(p.dy)
    bottom = min(h, p.px(a["bottom"]) - top)
    mask = cv.resize(p.mask, (w, h), interpolation=cv.INTER_AREA)[:bottom]
    subject = cv.resize(p.face, (w, h), interpolation=cv.INTER_AREA)[:bottom]
    alpha = bottom_cut(w, bottom, min(w // 2, p.px(a.get("radius", 296))))
    mask = np.minimum(mask, alpha)
    panel = a.get("panel")
    if panel:
        # A soft-edged portrait window. Hair and gestures can extend into the headline.
        bg_y = p.px(panel)
        height = top + bottom - bg_y
        frame = p.px(5)
        rad = p.px(a.get("radius", 296))
        back = rgba(w + frame * 2, height + frame * 2)
        d = D.Draw(back)
        d.rounded_rectangle(
            (0, 0, back.width - 1, back.height - 1),
            rad + frame,
            fill=(11, 48, 43, 224),
            outline=(250, 239, 194, 239),
            width=max(1, frame),
        )
        over(p.im, back, x - frame, bg_y - frame)
    edge = p.px(a.get("rim", rim))
    if edge:
        # Pad first so the die-cut outline also follows the actual shoulder boundary.
        padded = cv.copyMakeBorder(mask, edge, edge, edge, edge, cv.BORDER_CONSTANT, value=0)
        stroke = cv.dilate(padded, cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * edge + 1,) * 2))
        stroke = cv.GaussianBlur(stroke, (0, 0), max(0.48, p.s))
        color = np.empty((*stroke.shape, 3), dtype="uint16")
        color[:] = [65278, 63736, 58082]
        paste(p.im, color, stroke, x - edge, top - edge)
    paste(p.im, subject, mask, x, top)


def small_window(p, c, k=1):
    w = p.px(lerp(W, c.get("window", 1118), k))
    h = p.px(lerp(H, c.get("window_h", 1076), k))
    x = (p.im.shape[1] - w) // 2
    y = p.px(c.get("window_y", 1807) * k)
    src = p.in_room()
    hh = min(p.h, round(p.w * h / w))
    y0 = min(p.h - hh, p.px(c.get("y0", 458) * k))
    buf = cv.resize(src[y0 : y0 + hh], (w, h), interpolation=cv.INTER_AREA)
    rad = p.px(117 * k)
    b = p.px(7 * k)
    mask = I.new("L", (w, h))
    D.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), rad, fill=255)
    if b > 0:
        border = rgba(w + 2 * b, h + 2 * b)
        D.Draw(border).rounded_rectangle(
            (0, 0, border.width - 1, border.height - 1), rad + b, fill=PAPER
        )
        over(p.im, border, x - b, y - b)
    paste(p.im, buf, np.asarray(mask), x, y)
