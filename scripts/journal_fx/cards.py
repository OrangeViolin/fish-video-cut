"""Paper props, clickable lists and the chosen B cover. Text is supplied by the cut list."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image as I
from PIL import ImageDraw as D
from PIL import ImageOps as O

from art import (
    W,
    bez,
    centered,
    cream,
    dash,
    dk,
    drawline,
    fittext,
    font,
    ink,
    label,
    mint,
    outback,
    rays,
    rgba,
    scene,
    scrap,
    shadow,
    signature,
    size_for,
    star,
    stroke,
    tape,
    white,
    yellow,
)

RED = "#DF6249"
PAPER = "#FFF7DE"
GREEN = "#22795E"
DECOR = {"book", "team", "rules", "letter", "privacy", "cycle", "skill", "type", "wave"}


def polygon(d, pts, col=yellow, edge=None):
    d.polygon(pts, fill=col)
    if edge:
        d.line([*pts, pts[0]], fill=edge, width=8, joint="curve")


@lru_cache(32)
def emblem(name):
    im = rgba(600, 600)
    d = D.Draw(im)
    if name == "book":
        for j, (x, y, c) in enumerate([(74, 180, "#17664D"), (106, 141, RED), (142, 93, "#184437")]):
            d.rounded_rectangle((x, y, x + 322, y + 367), 18, fill=ink)
            d.rounded_rectangle((x + 2, y + 2, x + 315, y + 358), 17, fill=c, outline=cream, width=5)
            d.rounded_rectangle((x + 8, y + 309, x + 314, y + 351), 12, fill=PAPER)
            for k in range(2):
                d.line((x + 30, y + 320 + 15 * k, x + 305, y + 320 + 15 * k), fill="#D1B870", width=3)
            d.line((x + 38, y + 1, x + 38, y + 298), fill=yellow, width=4)
        d.rectangle((203, 125, 430, 362), outline=yellow, width=3)
        label(d, 318, 205, "管理", 84, cream)
        label(d, 318, 288, "实践", 70, yellow)
        polygon(d, [(362, 427), (401, 427), (401, 504), (381, 486), (362, 504)], RED)
        star(d, 487, 79, 65, yellow)
        star(d, 543, 140, 22, cream)
    elif name == "team":
        d.line((300, 205, 300, 302), fill=PAPER, width=12)
        d.line((102, 342, 102, 295, 498, 295, 498, 342), fill=PAPER, width=12)
        d.line((300, 295, 300, 355), fill=PAPER, width=12)
        for i, (x, y, c) in enumerate(
            [(300, 143, yellow), (102, 438, PAPER), (300, 438, mint), (498, 438, yellow)]
        ):
            d.rounded_rectangle((x - 84, y - 78, x + 84, y + 78), 37, c, outline=ink, width=6)
            d.rounded_rectangle((x - 58, y - 34, x + 58, y + 34), 29, fill=ink)
            for j in [-1, 1]:
                d.ellipse((x + 24 * j - 9, y - 14, x + 24 * j + 9, y + 14), fill=c)
            if i == 0:
                d.line((x, y - 78, x, y - 110), fill=cream, width=5)
                d.ellipse((x - 12, y - 121, x + 12, y - 98), fill=RED)
            else:
                d.line((x - 27, y + 52, x + 27, y + 52), fill=ink, width=7)
    elif name == "rules":
        d.rounded_rectangle((104, 57, 475, 530), 18, fill=PAPER, outline=yellow, width=6)
        d.rounded_rectangle((153, 27, 420, 100), 16, fill=ink, outline=cream, width=6)
        label(d, 286, 59, "手册", 55, cream)
        for i in range(3):
            y = 172 + 89 * i
            drawline(d, [(146, y), (163, y + 16), (202, y - 21)], GREEN, 15)
            d.rounded_rectangle((225, y - 7, 416 - 21 * i, y + 8), 7, fill=ink)
        polygon(d, [(385, 449), (467, 438), (515, 569), (452, 546), (418, 597)], RED)
        d.polygon(
            [
                (
                    430 + (95 if k % 2 == 0 else 83) * math.sin(k * math.pi / 15),
                    426 + (95 if k % 2 == 0 else 83) * math.cos(k * math.pi / 15),
                )
                for k in range(30)
            ],
            fill=RED,
        )
        d.ellipse((361, 357, 499, 495), outline=cream, width=5)
        star(d, 430, 426, 54, cream)
    elif name == "letter":
        polygon(d, [(35, 239), (560, 61), (397, 525), (274, 368), (170, 443), (174, 344)], PAPER, ink)
        polygon(d, [(174, 344), (549, 72), (250, 337), (170, 443)], yellow)
        polygon(d, [(170, 443), (250, 337), (275, 371)], RED)
        dash(d, [(450, 570), (125, 574), (280, 380), (68, 491)], cream, 9, 9)
    elif name == "privacy":
        outline = np.vstack(
            [
                bez([(300, 36), (421, 113), (527, 110)]),
                bez([(527, 110), (537, 425), (300, 555)]),
                bez([(300, 555), (64, 425), (73, 110)]),
                bez([(73, 110), (186, 113), (300, 36)]),
            ]
        )
        polygon(d, [tuple(p) for p in outline], mint, ink)
        d.arc((212, 151, 388, 364), 180, 360, ink, width=28)
        d.rounded_rectangle((161, 248, 439, 426), 26, fill=ink)
        d.ellipse((272, 293, 328, 349), fill=yellow)
        d.line((300, 340, 300, 385), fill=yellow, width=17)
    elif name == "cycle":
        for angle, col in [(0, yellow), (180, PAPER)]:
            d.arc((93, 93, 507, 507), angle + 12, angle + 151, fill=col, width=49)
        for sign, col in [(-1, yellow), (1, PAPER)]:
            polygon(
                d,
                [(300 + sign * x, 300 + sign * y) for x, y in [(276, -142), (135, -22), (107, -195)]],
                col,
            )
        star(d, 300, 300, 115, mint)
    elif name == "skill":
        d.rounded_rectangle((57, 92, 531, 504), 51, fill=mint)
        d.rounded_rectangle((42, 132, 548, 544), 51, fill=cream, outline=ink, width=9)
        label(d, 295, 306, "Skill", 181, ink)
        stroke(d, 114, 424, 349, RED)
        star(d, 482, 128, 123, yellow)
    elif name == "type":
        label(d, 300, 288, "字", 399, cream)
        star(d, 489, 123, 79, yellow)
        stroke(d, 76, 503, 428, yellow)
    elif name == "wave":
        for j, h in enumerate([35, 110, 197, 120, 60, 189, 71, 126, 208, 90, 34]):
            x = 58 + j * 48
            d.rounded_rectangle((x - 13, 300 - h, x + 13, 300 + h), 12, fill=yellow if j < 6 else mint)
    else:
        raise ValueError("Unknown icon " + name)
    return im


@lru_cache(40)
def polaroid(art, cap="", w=565, h=710):
    z = rgba(w + 48, h + 80)
    d = D.Draw(z)
    d.rounded_rectangle((24, 47, w + 23, h + 46), 16, fill=PAPER)
    inner = w - 40, h - (119 if cap else 40)
    if art in DECOR:
        view = I.new(
            "RGBA",
            inner,
            {
                "book": "#22795E",
                "team": "#164D41",
                "rules": "#335F55",
                "letter": "#0D473D",
                "cycle": "#453B23",
                "privacy": "#336F56",
            }.get(art, dk),
        )
        dd = D.Draw(view)
        for u in range(0, inner[0], 42):
            dd.line((u, 0, u, inner[1]), fill="#486F61", width=1)
        for u in range(0, inner[1], 42):
            dd.line((0, u, inner[0], u), fill="#486F61", width=1)
        centered(view, emblem(art), inner[0] / 2, inner[1] / 2, -4, min(*inner) / 620)
    else:
        view = O.fit(scene(art), inner, centering=(0.5, 0.22), method=I.Resampling.LANCZOS)
    z.paste(view, (44, 67))
    if cap:
        label(d, w / 2 + 24, h - 3, cap, size_for(cap, 59, w - 58), ink)
    centered(z, tape(round(w * 0.49), 86, 5), w / 2 + 20, 50)
    return z


@lru_cache(16)
def head(model, hook, column, mode="B"):
    im = rgba(W, 1020)
    d = D.Draw(im)
    signature(im)
    s = size_for(column, 53, 605)
    label(d, 1644, 102, column, s, white, "rm")
    d.line((373, 103, 1590 - font(s).getlength(column), 103), fill="#629178", width=3)
    if mode == "B":
        centered(im, fittext(model, 1560, 274, yellow, 4), 864, 322)
        tag = scrap(1752, 405, 4, cream).copy()
        centered(tag, fittext(hook, 1465, 303, ink, 5), 876, 201)
        shadow(im, tag.rotate(2.6, I.Resampling.BICUBIC, expand=True), 864, 711, rad=14)
    else:
        centered(im, fittext(model, 1540, 274, cream, 5), 864, 338, 2)
        centered(im, fittext(hook, 1540, 340, yellow, 5), 864, 687, 2)
        stroke(d, 933, 894, 621, white)
    return im


def fan(p, items, t, static=False):
    for j, (x, y, angle) in enumerate([(270, 1334, 18), (864, 1232, 2), (1454, 1317, -15)]):
        k = 1 if static else outback((t + 0.12 - j * 0.035) / 0.50)
        z = polaroid(items[j][0], "", 567, 567 if static else 614)
        p.stamp(
            z,
            864 + (x - 864) * (0.59 + 0.41 * k),
            y + (1 - k) * 198 + (0 if static else 22 * math.cos(3 * t + j)),
            angle * k + (0 if static else 1.9 * math.cos(3 * t + j)),
        )


def raylayer(t, static=False):
    l = rgba(W, 700)
    d = D.Draw(l)
    star(d, 158, 246, 66 if static else 53 + 17 * math.cos(6 * t), yellow)
    star(d, 233, 179, 32, white)
    star(d, 1501, 311, 61, white)
    rays(d, 348, 401, -2.61, 0.9, yellow)
    rays(d, 1356, 345, -0.51, 0.79, white)
    return l


@lru_cache(8)
def info_row(j, heading, detail, icon, lit):
    im = rgba(1512, 323)
    d = D.Draw(im)
    d.rounded_rectangle(
        (1, 1, 1510, 321),
        42,
        fill=yellow if lit else PAPER,
        outline="#F3FFE5" if lit else "#D6D1B4",
        width=4,
    )
    label(d, 63, 156, f"{j + 1:02d}", 121, ink, "lm")
    d.line((237, 60, 237, 262), fill="#A1A77A" if lit else "#DFD6BB", width=4)
    label(d, 300, 105, heading, size_for(heading, 112, 676, 76), ink, "lm", 2)
    label(d, 301, 236, detail, size_for(detail, 57, 697, 45), dk, "lm")
    if icon in DECOR:
        d.rounded_rectangle((1026, 54, 1297, 269), 28, fill=ink)
        centered(im, emblem(icon), 1163, 161, 0, 0.34)
    elif icon == "places":
        for k, name in enumerate(("cyber", "palace", "ice")):
            v = O.fit(scene(name), (93, 190), method=I.Resampling.LANCZOS, centering=(0.5, 0.18))
            im.paste(v, (1015 + 101 * k, 66))
            d.rectangle((1014 + 101 * k, 65, 1109 + 101 * k, 256), outline=cream, width=3)
    else:
        real = O.contain(scene(icon), (288, 227))
        im.paste(real, (1160 - real.width // 2, 160 - real.height // 2))
    d.ellipse(
        (1357, 110, 1457, 210), fill=ink if lit else None, outline=ink if lit else "#9CA992", width=6
    )
    if lit:
        drawline(d, [(1377, 158), (1397, 179), (1438, 137)], yellow, 10)
    return im


@lru_cache(24)
def notebook(steps, state):
    """A single illustrated page for the input / deliverable / use case."""
    im = rgba(1590, 1138)
    page = scrap(1540, 1080, 117, cream).copy()
    d = D.Draw(page)
    for y in range(91, 1068, 53):
        d.line((18, y, 1522, y), fill="#EADDB9", width=2)
    d.line((215, 20, 215, 1060), fill="#D69B76", width=3)
    d.line((123, 189, 123, 890), fill="#97A581", width=8)
    if state >= 1:
        d.line((123, 190, 123, 190 + state * 346), fill="#216E57", width=11)
    for j, (name, detail, icon) in enumerate(steps):
        y = 189 + j * 346
        selected = state == j
        done = j <= state
        col = ink if done else "#617567"
        d.ellipse((67, y - 56, 179, y + 56), fill=ink if done else PAPER, outline=col, width=6)
        label(d, 123, y, f"{j + 1:02d}", 61, yellow if done else col)
        if selected:
            band = scrap(867, 143, 391 + j, yellow)
            centered(page, band, 693, y - 59, 1.2 if j != 1 else -1.4)
        label(d, 307, y - 58, name, size_for(name, 110, 780), col, "lm", 2)
        label(d, 306, y + 71, detail, size_for(detail, 65, 842, 51), col, "lm")
        d.rounded_rectangle((1190, y - 130, 1457, y + 130), 39, fill=ink if selected else "#426558")
        centered(page, emblem(icon), 1324, y, -6 if selected else 0, 0.41 if selected else 0.354)
    centered(im, page, 795, 569)
    centered(im, tape(280, 72, -5), 1298, 43)
    return im
