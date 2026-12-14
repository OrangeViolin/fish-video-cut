"""Information-first 01fish compositions illustrated with private, local media or labelled diagrams."""

import math
from functools import lru_cache

import cv2 as cv
import numpy as np
from PIL import Image as I, ImageDraw as D

from art import (
    H,
    W,
    bkg,
    centered,
    clip,
    cream,
    dash,
    dk,
    ease,
    fittext,
    grid,
    ink,
    label,
    lerp,
    mint,
    outback,
    paste,
    rgba,
    scrap,
    signature,
    size_for,
    sm,
    star,
    stroke,
    studio,
    tape,
    title,
    txt,
    white,
    yellow,
    zoom,
)
from cards import emblem, polaroid
from portrait_layout import bust


@lru_cache(20)
def mask(w, h, r):
    pic = I.new("L", (w * 2, h * 2))
    D.Draw(pic).rounded_rectangle((1, 1, w * 2 - 2, h * 2 - 2), 2 * r, fill=255)
    return pic.resize((w, h), I.Resampling.LANCZOS)


def viewport(photo, w, h, focus=None, scale=1, phase=0, accent=0, bg=dk, lens=False):
    """x,y,w,h refer to fractions of the unscaled insert, independent of letterboxing."""
    fw, fh = photo.size
    x, y, bw, bh = focus or [0, 0, 1, 1]
    fit = min(w / fw, h / fh)
    target = min(scale, w / (fw * bw * fit * 1.12), h / (fh * bh * fit * 1.12)) if focus else 1
    mag = lerp(1, max(1, target), phase)
    s = fit * (1 if lens else mag)
    a, b = round(fw * s), round(fh * s)

    def pos(frame, content, q):
        middle = (frame - content) / 2
        if frame >= content:
            return round(middle)
        return round(lerp(middle, max(frame - content, min(0, frame / 2 - content * q)), phase))

    dx, dy = pos(w, a, x + bw / 2), pos(h, b, y + bh / 2)
    pic = I.new("RGB", (w, h), bg)
    pic.paste(zoom(photo, a, b), (dx, dy))
    if focus is not None and phase > 0:
        lit = (round(dx + a * x), round(dy + b * y), round(dx + a * (x + bw)), round(dy + b * (y + bh)))
        veil = I.new("L", (w, h), round(126 * phase))
        if lens:
            left, top, right, bottom = lit
            u = max(2, round((right - left) * mag))
            v = max(2, round((bottom - top) * mag))
            xx = round(lerp(left, (w - u) / 2, phase))
            yy = max(0, min(h - v, round((top + bottom - v) / 2)))
            box = (fw * x, fh * y, fw * (x + bw), fh * (y + bh))
            window = photo.resize(
                (u, v), I.Resampling.LANCZOS, box=(box[0], box[1], min(fw, box[2]), min(fh, box[3]))
            )
            pic.paste(bkg, (0, 0, w, h), veil)
            pic.paste(window, (xx, yy), mask(u, v, round(min(14, u / 2, v / 2))))
            lit = (xx, yy, xx + u - 1, yy + v - 1)
        else:
            D.Draw(veil).rounded_rectangle(lit, 14, fill=0)
            pic.paste(bkg, (0, 0, w, h), veil)
        d = D.Draw(pic)
        d.rounded_rectangle(lit, 14, outline=yellow, width=round(3 + 4 * phase))
        if accent:
            stroke(d, lit[0] + 19, min(h - 23, lit[3] + 24), lit[2] - lit[0] - 38, yellow, accent)
    return pic


def soft_bg(p):
    # Crop to the page only for the defocused background. No stretching of the person.
    room = p.in_room()
    h = min(p.h, round(p.w * H / p.page))
    y0 = (p.h - h) // 2
    small = cv.resize(room[y0 : y0 + h], (p.page // 16, 192), interpolation=cv.INTER_AREA)
    low = cv.GaussianBlur(small, (0, 0), 7.6)
    key = np.full_like(low, [791, 4820, 3964])
    p.im = cv.resize(
        cv.addWeighted(low, 0.39, key, 0.61, 0), (p.px(p.page), p.h), interpolation=cv.INTER_LINEAR
    )


def stage(p, caption, sub=None):
    layer = rgba(p.page, 500)
    signature(layer)
    d = D.Draw(layer)
    if sub:
        label(d, p.page - 98, 104, sub, size_for(sub, 55, p.page - 758), cream, "rm")
    if caption:
        label(
            d,
            p.page // 2,
            324,
            caption,
            size_for(caption, 161 if p.page > W else 151, p.page - 222),
            yellow,
            "mm",
            2,
        )
    p.overlay(layer)


def talk(p, box, style="circle", origin=330):
    x, y, w, h = map(p.px, box)
    if style == "dashed":
        # An outline follows the actual silhouette, not the bounding box.
        cropw = round(w / 0.98)
        croph = round(cropw * H / W)
        y0 = round(cropw * origin / W)
        a = cv.resize(p.mask, (cropw, croph), interpolation=cv.INTER_AREA)[y0 : y0 + h, :w]
        img = cv.resize(p.face, (cropw, croph), interpolation=cv.INTER_AREA)[y0 : y0 + h, :w]
        size = max(1, p.px(13))
        plane = np.pad(a, size * 3)
        halo = cv.dilate(
            plane, cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * size + 1, 2 * size + 1)), iterations=1
        )
        contours, _ = cv.findContours(np.uint8(halo > 135), cv.RETR_EXTERNAL, cv.CHAIN_APPROX_NONE)
        outline = np.zeros_like(plane)
        for contour in contours:
            if cv.contourArea(contour) < w * h * 0.01:
                continue
            step = max(4, p.px(41))
            for j in range(0, len(contour), step):
                seg = contour[j : j + max(2, round(step * 0.62))]
                cv.polylines(outline, [seg], False, 255, max(1, p.px(7)), cv.LINE_AA)
        color = np.full((*outline.shape, 3), [62708, 61166, 56797], np.uint16)
        paste(p.im, color, outline, x - size * 3, y - size * 3)
        paste(p.im, img, a, x, y)
        return
    room = p.in_room()
    if style == "split":
        # Widen the stage with a blurred crop; fit an undistorted presenter within the top band.
        hh = min(p.h, round(p.w * h / w))
        y0 = max(0, min(p.h - hh, p.px(origin)))
        blurred = cv.resize(room[y0 : y0 + hh], (144, 76), interpolation=cv.INTER_AREA)
        bg = cv.GaussianBlur(blurred, (0, 0), 8)
        img = cv.resize((bg * 0.54).astype(np.uint16), (w, h), interpolation=cv.INTER_LINEAR)
        fitH = min(p.h, p.px(1850))
        y0 = max(0, min(p.h - fitH, p.px(origin)))
        ww = round(h * p.w / fitH)
        off = (w - ww) // 2
        center = cv.resize(room[y0 : y0 + fitH], (ww, h), interpolation=cv.INTER_AREA)
        feather = np.minimum(np.arange(ww), np.arange(ww)[::-1])
        matte = np.repeat(
            np.clip(feather / (ww * 0.15) * 255, 0, 255).astype("uint8")[None, :], h, axis=0
        )
        paste(img, center, matte, off, 0)
        radius = p.px(88)
    else:
        hh = min(p.h, round(p.w * h / w))
        y0 = max(0, min(p.h - hh, p.px(origin)))
        img = cv.resize(room[y0 : y0 + hh], (w, h), interpolation=cv.INTER_AREA)
        radius = w // 2
    b = max(1, p.px(8))
    paste(
        p.im,
        np.full((h + 2 * b, w + 2 * b, 3), [65535, 62194, 55197], np.uint16),
        np.asarray(mask(w + 2 * b, h + 2 * b, radius + b)),
        x - b,
        y - b,
    )
    paste(p.im, img, np.asarray(mask(w, h, radius)), x, y)


@lru_cache(6)
def step_card(tag):
    card = scrap(1278, 291, 33, yellow).copy()
    centered(card, txt(tag, size_for(tag, 179, 1134, 76), ink, 3), 639, 143)
    return card


def breakout(p, t, c):
    if p.page == W:
        p.background(studio("ice"))
    for j, glyph in enumerate(c["text"]):
        pop = outback((t + 0.135 - 0.095 * j) / 0.36)
        if pop > 0:
            p.stamp(
                title(
                    glyph,
                    593 if p.page > W else 518,
                    666 if p.page > W else 621,
                    cream,
                    7,
                    "#F0DF91",
                    20,
                ),
                p.page // 2 + (j - 0.5) * (1210 if p.page > W else 931),
                548 + j * 47 + 91 * (1 - pop),
                (-1) ** j * (8 + 9 * (1 - pop)),
                0.59 + 0.41 * pop,
            )
    frame = ((p.page - 1538) // 2, 961, 1538, 1600)
    x, y, w, h = frame
    px, py, pw, ph = map(p.px, frame)
    dy = c.get("top", 303)
    full = cv.resize(p.in_room(), (pw, round(p.h * w / W)), interpolation=cv.INTER_AREA)
    y0 = p.px(y - dy)
    rounded = np.asarray(mask(pw, ph, p.px(143)))
    b = p.px(9)
    paste(
        p.im,
        np.full((ph + 2 * b, pw + 2 * b, 3), [64100, 62300, 56900], np.uint16),
        np.asarray(mask(pw + 2 * b, ph + 2 * b, p.px(152))),
        px - b,
        py - b,
    )
    paste(p.im, full[y0 : y0 + ph], rounded, px, py)
    # Place just the upper half over the frame to keep the rounded bottom corners intact.
    subject = cv.resize(p.face, (pw, len(full)), interpolation=cv.INTER_AREA)
    matte = cv.resize(p.mask, (pw, len(full)), interpolation=cv.INTER_AREA)
    stop = y0 + p.px(230)
    paste(p.im, subject[:stop], matte[:stop], px, p.px(dy))
    if c.get("tag"):
        q = outback((t - 0.245) / 0.338)
        if q > 0:
            p.stamp(step_card(c["tag"]), p.page // 2, 2492, -2.5, 0.71 + 0.29 * q)
    return 2781


def tutorial(p, t, c, bank):
    if p.page == W:
        p.background(grid())
    style = c.get("style", "circle")
    y, h = 732, 1746
    margin = 124 if p.page > W else 92
    w = p.page - margin * 2
    extra = p.page - W
    if style == "split":
        talk(p, (margin, 93, w, 823), "split", c.get("y0", 283))
        y, h = 1051, 1431
        p.stamp(step_card(c["heading"]), p.page // 2, 937, -1.7, 0.71 if extra else 0.67)
    elif style == "screen":
        stage(p, c["heading"], c.get("sub"))
        y, h = 503, 1942
    else:
        if style == "circle":
            talk(p, (p.page - 645 - margin + 92, 103, 522, 522), "circle", c.get("y0", 347))
        if style == "dashed":
            talk(p, (p.page - 734 - margin + 92, 71, 639, 724), "dashed", c.get("y0", 244))
        top = rgba(p.page, 701)
        signature(top)
        d = D.Draw(top)
        heading = c["heading"]
        label(
            d,
            margin,
            314,
            heading,
            size_for(heading, 167 if extra else 156, 886 + extra - (margin - 92) * 2, 70),
            yellow,
            "lm",
            3,
        )
        stroke(d, margin + 9, 439, 680 + extra // 2, yellow, ease(t / 0.38))
        if c.get("sub"):
            label(
                d,
                margin + 7,
                567,
                c["sub"],
                size_for(c["sub"], 77 if extra else 70, 826 + extra - (margin - 92) * 2),
                cream,
                "lm",
            )
        p.overlay(top)
    img = bank.frame(c["media"], t, w, h)
    at = c.get("at", 0.4)
    q = sm((t - at) / 0.306)
    shot = viewport(
        img,
        w,
        h,
        c.get("focus"),
        c.get("zoom", 1.4),
        q,
        ease((t - at - 0.208) / 0.23),
        lens=c.get("lens", style == "screen"),
    )
    lift = round(64 * (1 - ease((t + 0.085) / 0.36)))
    frame = rgba(w + 20, h + 20)
    D.Draw(frame).rounded_rectangle((0, 0, w + 19, h + 19), 70, fill=cream)
    frame.paste(shot, (10, 10), mask(w, h, 60))
    p.overlay(frame, margin - 10, y + lift - 10)
    return 2663


def quad(p, t, c, bank):
    if p.page == W:
        p.background(grid())
    stage(p, c.get("heading"), c.get("sub"))
    idx = sum(t >= a for a in c["beats"]) - 1
    together = sm((t - max(c["beats"][-1] + 0.30, c["duration"] - 0.86)) / 0.22)
    for j, spec in enumerate(c["tiles"]):
        w, h = (994 if p.page > W else 737), 820
        pic = bank.frame(spec, t, w, h)
        card = rgba(w + 22, 1016)
        a = viewport(pic, w, h)
        shade = 1 if idx < 0 or j == idx else lerp(0.65, 1, together)
        if shade < 1:
            a = I.blend(I.new("RGB", a.size, ink), a, shade)
        fill = yellow if j == idx or together > 0.5 else cream
        d = D.Draw(card)
        d.rounded_rectangle((0, 0, w + 21, 1015), 58, fill=fill)
        card.paste(a, (11, 11), mask(w, h, 48))
        label(
            d,
            (w + 22) // 2,
            912,
            spec["label"],
            size_for(spec["label"], 98 if p.page > W else 94, w - 74),
            ink,
            "mm",
            2,
        )
        x, y = p.page // 2 + (j % 2 - 0.5) * (w + 47), 986 + (j // 2) * 1041
        pulse = math.sin(math.pi * clip((t - c["beats"][j]) / 0.255))
        p.stamp(card, x, y + 42 * (1 - ease((t + 0.18 - j * 0.056) / 0.36)), 0, 0.969 + 0.035 * pulse)
    return 2705


def contrast(p, t, c):
    soft_bg(p)
    stage(p, c.get("heading"), c.get("sub"))
    turn = sm((t - c["beats"][1]) / 0.235)
    for j, word in enumerate(c["lines"]):
        age = t - c["beats"][j]
        pop = outback((age + 0.03) / 0.31)
        rate = turn if j else (1 - turn)
        col = tuple(round(lerp(x, y, rate)) for x, y in zip([162, 183, 173], [255, 216, 77]))
        y = 908 + 1029 * j
        if j and age < 0:
            color = (128, 150, 141)
        else:
            color = col
        w = min(p.page - 231, (387 if p.page > W else 350) * len(word))
        line = fittext(word, w, min(403, round(w / len(word) * 1.12)), color, 4)
        p.stamp(
            line,
            p.page // 2,
            y + (1 - pop) * 50,
            (-2 if not j else 2) * rate,
            0.84 + 0.12 * rate + 0.04 * pop,
        )
        z = rgba(p.page, 194)
        if age > 0 and rate > 0:
            length = min(p.page - 555, w + 104)
            stroke(D.Draw(z), (p.page - length) // 2, 70, length, yellow, ease(age / 0.31) * rate)
        p.overlay(z, 0, y + 265)
    center = rgba(p.page, 263)
    d = D.Draw(center)
    for x1, x2 in ((124, p.page // 2 - 289), (p.page // 2 + 289, p.page - 124)):
        d.line((x1, 132, x2, 132), fill="#ACC4B1", width=4)
    tag = c.get("bridge", "换个角度")
    centered(center, txt(tag, size_for(tag, 84, 481), white, 1), p.page // 2, 133)
    p.overlay(center, 0, 1312)
    return 2592


def phone(p, t, c, bank):
    soft_bg(p)
    stage(p, c.get("heading"), c.get("sub"))
    i = sum(t >= a for a in c["beats"]) - 1
    i = max(i, 0)
    local = t - c["beats"][i]
    screen = c["screens"][i]
    w, h = 1071, 1904
    shot = viewport(bank.frame(screen, local, w, h), w, h)
    fg = rgba(1227, 2140)
    d = D.Draw(fg)
    d.rounded_rectangle((23, 28, 1204, 2116), 146, fill="#9CB4A2", outline=cream, width=9)
    d.rounded_rectangle((39, 43, 1188, 2101), 130, fill="#06120E")
    d.rounded_rectangle((518, 71, 701, 92), 11, fill="#5C6B65")
    d.ellipse((725, 68, 754, 97), fill="#476358")
    d.rounded_rectangle((454, 2056, 773, 2074), 9, fill="#F2F4E5")
    fg.paste(shot, (78, 121), mask(w, h, 81))
    p.stamp(
        fg,
        p.page // 2,
        1512 + (1 - ease((t + 0.10) / 0.39)) * 80,
        0,
        0.898 + 0.069 * outback((t + 0.174) / 0.45),
    )
    badge = rgba(385, 166)
    centered(badge, scrap(373, 147, 39, yellow), 192, 83)
    label(D.Draw(badge), 193, 81, f"{i + 1:02d} / {len(c['screens']):02d}", 88, ink, "mm", 2)
    p.stamp(badge, p.page // 2 + 513, 567, -6, 0.83 + 0.17 * outback((local + 0.075) / 0.22))
    return 2717


@lru_cache(4)
def filmstrip(inks):
    strip = I.new("RGBA", (1513, 2068), ink)
    d = D.Draw(strip)
    for side in [32, 1419]:
        for y in range(49, 2049, 121):
            d.rounded_rectangle((side, y, side + 61, y + 81), 13, fill=cream)
    d.rounded_rectangle((132, 52, 1378, 2018), 26, fill=dk)
    for x in range(165, 1375, 94):
        d.line((x, 66, x, 2004), fill="#325649", width=2)
    for y in range(90, 2004, 92):
        d.line((150, y, 1355, y), fill="#325649", width=2)
    return strip


def collage(p, t, c, items):
    if p.page == W:
        p.background(grid())
    stage(p, c.get("heading"), c.get("sub"))
    mid = p.page // 2
    roomy = p.page > W
    p.stamp(filmstrip(ink), mid, 1549, -2.8, 0.995)
    for j, (art, caption) in enumerate(items[:2]):
        z = ease((t + 0.015 - 0.11 * j) / 0.367)
        if z > 0:
            p.stamp(
                polaroid(art, caption, 449, 581),
                mid + (j - 0.5) * (1480 if roomy else 1116) * z,
                1031 + j * 55,
                14 - 29 * j,
                z * (1.105 if roomy else 0.88),
            )
    bust(p, {"bust": {"width": 0.62, "top": 1064, "bottom": 2714, "rim": 13, "radius": 160}}, 0)
    phase = sm((t - 0.236) / 0.313)
    flap = scrap(921, 215, 71, cream).copy()
    tag = c.get("tag", "灵感")
    centered(flap, txt(tag, size_for(tag, 121, 812), ink, 2), 460, 106)
    # Rotate the paper about its left edge. The subject never deforms.
    theta = math.radians(27 * phase)
    p.stamp(
        flap, mid - 310 + 329 * math.cos(theta), 937 - 329 * math.sin(theta), math.degrees(theta), 0.71
    )
    p.stamp(tape(152, 62, -13), mid - 308, 943)
    for j, icon in enumerate(c["stickers"]):
        rise = outback((t - 0.35 - 0.115 * j) / 0.325)
        if rise > 0:
            p.stamp(
                emblem(icon), mid - 124 + j * 267, 1276 - 175 * rise - j * 61, -8 + j * 17, 0.42 * rise
            )
    z = rgba(W, 652)
    d = D.Draw(z)
    dash(d, [(88, 427), (219, 42), (1226, 367), (1614, 120)], mint, 6, 23)
    star(d, 277, 221, 43, yellow)
    star(d, 1471, 241, 49, yellow)
    p.overlay(z, mid - W // 2, 274)
    return 2486


def display(p, t, c, bank, items):
    fx = c["fx"]
    if fx == "tutorial":
        return tutorial(p, t, c, bank)
    if fx == "quad":
        return quad(p, t, c, bank)
    if fx == "contrast":
        return contrast(p, t, c)
    if fx == "phone":
        return phone(p, t, c, bank)
    if fx == "breakout":
        return breakout(p, t, c)
    if fx == "collage":
        return collage(p, t, c, items)
    raise ValueError(fx)
