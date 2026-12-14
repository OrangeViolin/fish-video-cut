"""3:4 editorial layout. Preserve the camera's height and rearrange layers on a wider page."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image as I, ImageDraw as D, ImageFilter as IF, ImageOps as O

from art import (
    H,
    Portrait,
    bez,
    bits,
    bkg,
    centered,
    clip,
    cream,
    dash,
    dk,
    drawline,
    ease,
    fittext,
    font,
    grad,
    img16,
    ink,
    label,
    mint,
    mood,
    move,
    orbit_layers,
    outback,
    paste,
    project,
    rays,
    rgba,
    scene,
    scrap,
    shadow,
    signature,
    size_for,
    sm,
    star,
    stroke,
    studio,
    tape,
    tear_mask,
    title,
    txt,
    white,
    yellow,
    zoom,
)
from cards import DECOR, PAPER, emblem, polaroid
from motion import Director, paper_tag, ticket, wobble
from portrait_layout import bust, small_window

WIDTH = 2304
MID = WIDTH // 2
EDGE = 124


@lru_cache(10)
def background(kind):
    if kind in ("mood", "loop"):
        return mood(WIDTH, H, 2 if kind == "mood" else 1)
    im = I.new("RGB", (WIDTH, H), bkg)
    d = D.Draw(im)
    for x in range(0, WIDTH, 96):
        d.line((x, 0, x, H), fill="#1B352D", width=2)
    for y in range(0, H, 96):
        d.line((0, y, WIDTH, y), fill="#1B352D", width=2)
    if kind != "grid":
        wash = O.fit(studio(kind), (WIDTH, H), method=I.Resampling.BICUBIC)
        im = I.blend(im, wash.filter(IF.GaussianBlur(5.4)), 0.89)
        fine = rgba(WIDTH, H)
        d = D.Draw(fine)
        for x in range(0, WIDTH, 96):
            d.line((x, 0, x, H), fill=(144, 204, 169, 33), width=2)
        for y in range(0, H, 96):
            d.line((0, y, WIDTH, y), fill=(144, 204, 169, 33), width=2)
        im.paste(fine, (0, 0), fine)
    return im


def base(p, pic):
    if isinstance(pic, str):
        pic = background(pic)
    w = p.px(WIDTH)
    p.im = img16(pic if pic.size == (w, p.h) else zoom(pic, w, p.h))


@lru_cache(24)
def mast(column):
    a = rgba(WIDTH, 202)
    signature(a)
    d = D.Draw(a)
    s = size_for(column, 64, 1087)
    label(d, WIDTH - 93, 99, column, s, white, "rm")
    d.line((380, 103, WIDTH - 153 - font(s).getlength(column), 103), fill="#678E79", width=3)
    return a


@lru_cache(12)
def headline(model, hook, column):
    layer = rgba(WIDTH, 1182)
    layer.alpha_composite(mast(column))
    latin = sum(1 for glyph in model if glyph.isascii()) > len(model) * 0.7
    centered(layer, fittext(model, 2050, 304 if latin else 330, yellow, 6), MID, 354 if latin else 386)
    tag = scrap(2360, 464, 4, cream).copy()
    centered(tag, fittext(hook, 1850, 350, ink, 6), 1180, 227)
    shadow(layer, tag.rotate(2.3, I.Resampling.BICUBIC, expand=True), MID, 802, rad=17)
    return layer


def opening(p, cover, items, t=0, still=False):
    base(p, "mood")
    p.overlay(headline(*cover))
    for j, (x, y, ang) in enumerate([(468, 1568, 14.7), (MID, 1429, 1.5), (1836, 1536, -14.5)]):
        q = 1 if still else outback((t + 0.23 - 0.042 * j) / 0.52)
        p.stamp(
            polaroid(items[j][0], "", 713, 720 if still else 751),
            MID + (x - MID) * (0.61 + 0.39 * q),
            y + (1 - q) * 153 + (0 if still else 16 * math.cos(t * 3 + j)),
            ang * q + (0 if still else 1.6 * wobble(t, j)),
        )
    if still:
        # Shape the shoulder ends where the source frame would have had a vertical cut.
        x = np.minimum(np.arange(p.w), np.arange(p.w)[::-1])
        y = np.arange(p.h)[:, None]
        lo = p.px(1742) + p.px(966) * np.maximum(0, 1 - x / p.px(233)) ** 2
        crop = np.clip((y - lo[None, :]) * 165 + 125, 0, 255).astype("uint8")
        crop[:, :] = np.where(x[None, :] > p.px(232), 255, crop)
        crop[: p.px(1742)] = 255
        p.mask = np.minimum(p.mask, crop)
        p.place(997, 16, 0.820)
        band = rgba(WIDTH, 400)
        centered(band, scrap(WIDTH + 168, 385, 133, yellow), MID, 422, 1.8)
        centered(band, scrap(WIDTH + 168, 365, 125, ink), MID, 472, 1.2)
        p.overlay(band, 0, H - 400)
    else:
        framed(p, 0.778, 911, 2803, 1840, 10)
    z = rgba(WIDTH, 730)
    d = D.Draw(z)
    rays(d, 447, 369, -2.56, 0.91, yellow)
    rays(d, 1855, 387, -0.49, 0.78, white)
    for x, y, r, col in [(199, 387, 61, yellow), (281, 322, 26, cream), (2101, 431, 49, white)]:
        star(d, x, y, r * (1 if still else 0.86 + 0.17 * wobble(t)), col)
    p.overlay(z, 0, 1567)


def poster(p, cfg, items):
    opening(p, cfg["cover"], items, still=True)


def framed(p, w, top, bottom, panel, rim=0):
    bust(
        p,
        {"bust": {"width": w, "top": top, "bottom": bottom, "panel": panel, "rim": rim, "radius": 221}},
        top,
    )


@lru_cache(48)
def subtitle34(line, part, sz):
    size = size_for(line, sz, 1980, 80)
    w = round(font(size).getlength(line))
    a = rgba(w + 120, size * 2 + 110)
    label(D.Draw(a), 56, size + 48, part, size, yellow, "lm", 2, ink)
    z = rgba(WIDTH, 365)
    shadow(z, a, MID, 181, offset=(2, 6), rad=13, alpha=0.98)
    return z


def text_layer(p, caps, time, cy, sz):
    cap = next((v for v in caps if v["start"] <= time + 1e-7 < v["end"]), None)
    if cap:
        part = "".join(v for at, v in cap["keys"] if time - cap["start"] >= at - 1e-7)
        if part:
            p.overlay(subtitle34(cap["text"], part, sz), 0, cy - 181)


def ruler(p, k, total, samples=None, tm=0):
    z = rgba(WIDTH, 170)
    d = D.Draw(z)
    if samples is not None:
        pos = round(tm * 48000)
        voice = samples[max(0, pos - 16200) : pos + 16200]
        for j, block in enumerate(np.array_split(voice, 156)):
            x = EDGE + j * (WIDTH - 2 * EDGE) / 155
            h = 5 + min(61, round(180 * float(np.mean(block**2)) ** 0.33)) if len(block) else 5
            d.rounded_rectangle(
                (x - 4, 85 - h, x + 4, 85 + h),
                radius=4,
                fill=yellow if j / 156 <= (k + 1) / total else mint,
            )
    else:
        d.line((EDGE, 85, WIDTH - EDGE, 85), fill=(155, 179, 161, 130), width=7)
        d.line((EDGE, 85, EDGE + round((WIDTH - 2 * EDGE) * (k + 1) / total), 85), fill=yellow, width=7)
    p.overlay(z, 0, 2899 if samples is None else 2852)


@lru_cache(30)
def step(j, row, lit):
    name, detail, icon = row
    a = rgba(2024, 317)
    d = D.Draw(a)
    bg = yellow if lit else PAPER
    d.rounded_rectangle((2, 2, 2021, 314), 42, fill=bg, outline="#FFF3D5" if lit else "#D3D0BB", width=5)
    label(d, 148, 157, f"{j + 1:02d}", 137, ink)
    d.line((276, 55, 276, 261), fill="#B3B386" if lit else "#D4CDAA", width=4)
    label(d, 365, 103, name, size_for(name, 122, 1000), ink, "lm", 3)
    label(d, 365, 240, detail, size_for(detail, 72, 1005, 54), dk, "lm")
    if icon in DECOR:
        d.rounded_rectangle((1426, 41, 1777, 275), 31, fill=ink)
        centered(a, emblem(icon), 1601, 159, 0, 0.383)
    elif icon == "places":
        for i, pic in enumerate(("cyber", "palace", "ice")):
            a.paste(
                O.fit(scene(pic), (119, 204), centering=(0.5, 0.26), method=I.Resampling.LANCZOS),
                (1408 + 129 * i, 56),
            )
    else:
        insert = O.contain(scene(icon), (369, 232), method=I.Resampling.LANCZOS)
        a.paste(insert, (1602 - insert.width // 2, 158 - insert.height // 2))
    d.ellipse(
        (1844, 97, 1965, 218), fill=ink if lit else None, outline=ink if lit else "#A1AB94", width=7
    )
    if lit:
        drawline(d, [(1867, 157), (1893, 183), (1940, 129)], yellow, 12)
    return a


@lru_cache(12)
def note(rows, current):
    page = scrap(2032, 1071, 91, cream).copy()
    d = D.Draw(page)
    for y in range(68, 1040, 54):
        d.line((12, y, 2020, y), fill="#EADDB9", width=2)
    d.line((268, 17, 268, 1043), fill="#DB9E77", width=4)
    d.line((140, 184, 140, 875), fill="#98A582", width=9)
    if current > 0:
        d.line((140, 184, 140, 184 + current * 345), fill="#216E57", width=12)
    for j, (name, detail, icon) in enumerate(rows):
        selected = current == j
        done = j <= current
        y = 184 + j * 345
        col = ink if done else "#617567"
        d.ellipse((71, y - 69, 209, y + 69), fill=ink if done else PAPER, outline=col, width=7)
        label(d, 140, y, f"{j + 1:02d}", 76, yellow if done else col)
        if selected:
            centered(page, scrap(1087, 166, 103 + j, yellow), 887, y - 66, 1.1 if j != 1 else -1.2)
        label(d, 386, y - 70, name, size_for(name, 130, 1021), col, "lm", 2)
        label(d, 386, y + 75, detail, size_for(detail, 77, 1091), col, "lm")
        d.rounded_rectangle((1569, y - 132, 1904, y + 132), 44, fill=ink if selected else "#446754")
        centered(page, emblem(icon), 1736, y, -6 if selected else 0, 0.415 if selected else 0.376)
    o = rgba(2080, 1119)
    centered(o, page, 1040, 567)
    centered(o, tape(340, 78, -4), 1702, 46)
    return o


def window34(p, c):
    # The 9:16 camera crop is kept upright, with extra headroom above the original hairline.
    view = dict(window=1140, window_h=1116, y0=358)
    view.update(c)
    small_window(p, view)
    z = rgba(WIDTH, 724)
    d = D.Draw(z)
    for j in [-1, 1]:
        xx = MID + j * 897
        star(d, xx, 342, 43, yellow)
        star(d, xx + 63, 266, 21, white)
        for sign in (-1, 1):
            near = xx + sign * 88
            d.line((near, 342, near + sign * 138, 342), fill="#648471", width=4)
    p.overlay(z, 0, 1993)


def info34(p, t, c, name):
    base(p, "grid")
    p.overlay(mast(name))
    left, right = c["header"]
    z = rgba(WIDTH, 477)
    d = D.Draw(z)
    # Optical spacing follows the actual glyph widths of mixed Latin and Chinese.
    sz = size_for(left + " " + right, 209, 2032, 122)
    lw = font(sz).getlength(left)
    rw = font(sz).getlength(right)
    x0 = MID - (lw + rw + 55) / 2
    label(d, x0, 314, left, sz, white, "lm", 3)
    x2 = x0 + lw + 55
    label(d, x2, 314, right, sz, yellow, "lm", 3)
    stroke(d, x2 + 30, 442, rw - 56, yellow)
    p.overlay(z)
    if c.get("style") == "notebook":
        s = sum(t >= v for v in c["beats"]) - 1
        pulse = math.sin(clip((t - c["beats"][s]) / 0.29) * math.pi) if s >= 0 else 0
        enter = outback((t + 0.11) / 0.45)
        p.stamp(
            note(tuple(c["rows"]), s),
            MID,
            1021 + 83 * (1 - enter),
            0,
            0.888 + 0.112 * enter + 0.012 * pulse,
        )
        if pulse:
            z = rgba(WIDTH, 228)
            star(D.Draw(z), 2126, 88, 60 * pulse, yellow)
            p.overlay(z, 0, 494 + 345 * s)
    else:
        shift = sum(sm((t - beat + 0.42) / 0.39) for beat in c["beats"][3:])
        z = rgba(WIDTH, 1107)
        d = D.Draw(z)
        for j, beat in enumerate(c["beats"]):
            y = j - shift
            if not -1 < y < 3:
                continue
            enter = 1 if j >= 3 else outback((t + 0.053 - 0.078 * j) / 0.408)
            if enter <= 0:
                continue
            pulse = math.sin(math.pi * clip((t - beat) / 0.24))
            card = step(j, tuple(c["rows"][j]), t >= beat)
            opacity = 1 - sm(max(0, abs(y - 1) - 1))
            if opacity < 1:
                card = card.copy()
                card.putalpha(card.getchannel("A").point(lambda k: round(k * opacity)))
            yy = 184 + y * 364
            centered(
                z,
                card,
                MID + (1 - enter) * (-1) ** (j + 1) * 2256,
                yy,
                (1 - enter) * 5 - 0.55 * pulse,
                1 + 0.037 * pulse,
            )
            if pulse > 0.03:
                star(d, 2143, yy - 122, 27 + 40 * pulse, yellow)
                star(d, 2218, yy - 146, 30 * pulse, cream)
        p.overlay(z, 0, 477)
    window34(p, c)


def hero(p, text, age):
    if age < 0:
        return
    if len(text) == 2:
        for i, word in enumerate(text):
            q = outback((age + 0.114 - i * 0.13) / 0.36)
            if q > 0:
                glyph = title(word, 951, 1053, "#FFFDFB", 22, "#FFDEA4", 36)
                p.stamp(
                    glyph,
                    640 + i * 1024,
                    656 + 65 * (1 - q) + 6 * wobble(age),
                    (-1) ** i * 7 * (1 - q),
                    q,
                )
    else:
        q = outback((age + 0.066) / 0.36)
        pic = title(text, 1988, 838 if len(text) == 3 else 589, cream, 12, "#FFDEA4", 22)
        p.stamp(pic, MID, 576 + 81 * (1 - q) + 6 * wobble(age), 1.85, 0.71 + 0.29 * q)
    z = rgba(WIDTH, 1113)
    d = D.Draw(z)
    for x, y, r, sec in [(112, 300, 46, 0.30), (2133, 145, 35, 0.48), (2109, 948, 50, 0.68)]:
        if age > sec:
            star(d, x, y, r * (0.8 + 0.25 * math.cos(5 * age + sec)), yellow)
    p.overlay(z)


def jump34(p, t, c):
    seq = c["words"]
    split = c.get("split_at", 4 if len(seq) > 4 else 2)
    for j, row in enumerate((seq[:split], seq[split:])):
        if not row:
            continue
        index = 0 if j == 0 else split
        h = size_for("".join(row), 202 if j == 0 else 235, 1812, 102)
        y = 2227 + 362 * j
        w = font(h).getlength("".join(row))
        if j:
            q = outback((t - c["beats"][index] + 0.02) / 0.23)
            if q > 0:
                p.stamp(scrap(round(w + 207), 353, 62, yellow), MID, y, -1.4, q)
        x = MID - w / 2
        for i, word in enumerate(row):
            pop = outback((t - c["beats"][index + i] + 0.03) / 0.21)
            width = font(h).getlength(word)
            if pop > 0:
                p.stamp(
                    txt(word, h, ink if j else (white if i % 2 == 0 else yellow), 4, ink),
                    x + width / 2,
                    y + 107 * (1 - pop),
                    8 * (pop - 1),
                    pop,
                )
            x += width
    if c.get("icon"):
        p.stamp(emblem(c["icon"]), 304, 1454, -12 + 3 * wobble(t), 0.604)


class ThreeFour(Director):
    def pages34(self, p, t, c):
        base(p, "grid")
        p.overlay(mast(self.model))
        z = rgba(WIDTH, 449)
        d = D.Draw(z)
        label(d, MID, 313, c["header"], size_for(c["header"], 162, 2034), yellow, "mm", 2)
        p.overlay(z)
        i = max(0, sum(t >= u for u in c["beats"]) - 1)
        v = c["beats"] + [c["duration"]]
        age = max(0, t - v[i])
        dur = v[i + 1] - v[i]
        motion = c["pages"][i][0]
        q = clip(age / dur)

        def picture(j):
            return self.page(*c["pages"][j][1:], j, c["start"] + v[j], c["start"] + v[j + 1])

        ang, cx, scale, zrot = move(dict(motion=motion), age, dur, q)
        cx = MID + (cx - 864) * 1.23
        if motion == "carousel":
            for j, dist in ((max(0, i - 1), -1479), (min(len(c["pages"]) - 1, i + 1), 1479)):
                p.overlay(
                    project(picture(j), -16 if dist > 0 else 16, 0, 0.77, cx + dist, 720, WIDTH), 0, 266
                )
        p.overlay(
            project(picture(i), ang, zrot, scale, cx, 720 + 12 * math.sin(q * math.pi), WIDTH), 0, 266
        )
        window34(p, c)

    def loop34(self, p, t, c):
        base(p, "loop")
        p.overlay(mast(self.model))
        changed = "second" in c and t >= c["at"]
        text = c["second"] if changed else c["text"]
        q = outback(((t - c["at"] if changed else t) + 0.11) / 0.36)
        w = min(1960, max(1055, len(text) * 397))
        p.stamp(
            fittext(text, w, 510 if len(text) <= 5 else 412, yellow if changed else cream, 5),
            MID,
            539,
            -2.3,
            0.84 + 0.16 * q,
        )
        top = rgba(WIDTH, 246)
        stroke(D.Draw(top), 882, 98, 993, yellow, ease((t - 0.07) / 0.34))
        p.overlay(top, 0, 774)
        for j, (idx, x, ang) in enumerate(((0, 387, 15), (2, 1917, -14))):
            r = ease((t + 0.09 - j * 0.06) / 0.47)
            p.stamp(
                polaroid(self.items[idx][0], "", 623, 735),
                MID + (x - MID) * r,
                1422 + 31 * math.cos(4 * t + j),
                ang * r,
            )
        framed(p, 0.805, 656, 2798, 1818, 4)
        if c.get("tag"):
            p.stamp(paper_tag(c["tag"], 666, 194), 1711, 890, 4)

    def render(self, raw, n, cut, k):
        c = next(sh for sh in self.shots if sh["first"] <= k < sh["after"])
        tm = k / self.pr.fps
        t = (k - c["first"]) / self.pr.fps
        p = Portrait(self.pr, n, raw, cut, self.width, self.ret)
        typ = c["fx"]
        cy = 2435
        size = 135
        if typ == "cover":
            if "split" in c:
                self.split34(p, t, c)
            else:
                opening(p, self.cover, self.items, t)
            cy = 2506
        elif typ == "info":
            info34(p, t, c, self.model)
            cy, size = 1692, 116
        elif typ == "pages":
            self.pages34(p, t, c)
            cy, size = 1692, 116
        elif typ in ("behind", "jump"):
            base(p, c.get("bg", "ice"))
            at = c.get("at", 0)
            if t < at:
                hero(p, c["pre"], t)
            else:
                hero(p, c["text"], t - at)
            framed(p, 0.795, 536 if typ == "jump" else 598, 2768, 1586)
            if typ == "jump":
                jump34(p, t, c)
                cy = 0
        elif typ == "loop":
            self.loop34(p, t, c)
            cy = 2468
        else:
            cy, size = self.more(p, t, c)
        if "specs" in c:
            start, stop = c["specs"]
            scale = min(ease((t - start) / 0.53), sm((stop - t) / 0.17))
            if scale > 0.02:
                p.draw_specs(scale)
        if cy and c.get("caption", True):
            text_layer(p, self.caps, tm, cy, size)
        if c.get("wave") or c.get("progress", True):
            ruler(p, k, self.pr.total, self.voice if c.get("wave") else None, tm)
        return p.im

    def split34(self, p, t, c):
        mark = c["split"]
        if t < mark + 0.21:
            opening(p, self.cover, self.items, t)
        if t < mark:
            return
        prev = p.im
        age = t - mark
        a, b = c["words"]
        base(p, "loop")
        p.overlay(mast(self.column))
        p.stamp(fittext(a, 1871, 375, white, 6), MID, 467 + 88 * (1 - ease(age / 0.29)), -1.7)
        tag = scrap(1820, 506, 42, yellow if t >= c["at"] else cream).copy()
        centered(tag, fittext(b, 1230, 352, ink, 4), 910, 255)
        p.stamp(tag, MID, 974 - 32 * sm((t - c["at"]) / 0.31), 3.21 + 2 * (1 - ease(age / 0.52)))
        z = rgba(WIDTH, 703)
        d = D.Draw(z)
        stroke(d, 975, 612, 870, white, ease((t - c["at"]) / 0.44))
        star(d, 153, 209, 53, yellow)
        star(d, 2061, 114, 55, white)
        p.overlay(z, 0, 640)
        for j, (idx, angle) in enumerate(((0, 10), (2, -10), (1, -1))):
            q = ease((age + 0.04 - j * 0.081) / 0.49)
            if q > 0:
                x = MID + (idx - 1) * 640 * q
                p.stamp(
                    self.live_card(p, idx),
                    x,
                    1704 + 160 * (1 - q) + 52 * (idx != 1) + 16 * wobble(t, j),
                    q * angle + 1.83 * wobble(t, j),
                    1.14,
                )
        phase = (age - 0.1) / max(0.5, c["duration"] - mark - 0.3)
        snip = rgba(WIDTH, 400)
        d = D.Draw(snip)
        dash(d, [(183, 183), (MID, 183), (WIDTH - 183, 183)], white, 7, 61)
        x = 264 + 1762 * clip(phase)
        theta = 0.141 + 0.176 * (0.5 + 0.5 * math.cos(30 * phase))
        for side in (-1, 1):
            dy = side * math.sin(theta) * 224
            d.line((x - 127, 186 + dy, x + 151, 186 - dy), fill=yellow, width=20)
            d.ellipse((x - 189, 147 + dy, x - 102, 230 + dy), outline=yellow, width=13)
        d.ellipse((x - 11, 175, x + 11, 197), fill=ink)
        p.overlay(snip, 0, 2112)
        if age < 0.21 and prev is not None:
            w = p.im.shape[1]
            x = np.arange(w) / p.s
            edge = p.s * (
                (H + 350) * (1 - sm(age / 0.21))
                - 167
                + np.linspace(95, -95, w)
                + 10 * np.sin(x * 0.035)
                + 6 * np.cos(x * 0.075)
            )
            paste(p.im, prev, (np.arange(p.h)[:, None] < edge[None, :]).astype("uint8") * 255)

    @lru_cache(4)
    def scenic34(self, idx):
        im = O.fit(
            scene(self.items[idx][0]), (WIDTH, H), method=I.Resampling.LANCZOS, centering=(0.5, 0.32)
        )
        for y, a in (
            (0, grad(WIDTH, 1126, "#06100D", 155, 0)),
            (H - 905, grad(WIDTH, 905, "#06100D", 0, 164)),
        ):
            im.paste(a, (0, y), a)
        return im

    def scene34(self, p, t, c):
        idx = c["item"]
        base(p, self.scenic34(idx))
        if idx and t < 0.115:
            w = p.im.shape[1]
            old = img16(zoom(self.scenic34(idx - 1), w, p.h))
            x = np.arange(w) / p.s
            y = np.arange(p.h)[:, None] / p.s
            a = np.clip(
                (x + 0.215 * y - ((WIDTH + 978) * ease(t / 0.115) - 300)) * 0.42 + 106, 0, 255
            ).astype("uint8")
            paste(p.im, old, a)
        color = ["#ACF5FF", "#FFF6BE", "#E0FCFF"][idx]
        glow = ["#BD53FA", "#F7AE39", "#42AEF8"][idx]
        s = self.items[idx][1]
        pop = outback((t + 0.08) / 0.33)
        p.stamp(
            title(s, 1920 if len(s) >= 3 else 1420, 543 if len(s) >= 3 else 612, color, 8, glow, 27),
            MID,
            517 + 82 * (1 - pop),
            -1.8 + 1.02 * wobble(t),
            0.77 + 0.23 * pop,
        )
        p.stamp(txt(f"0{idx + 1}    /    03", 67, white), MID, 109)
        framed(p, 0.821, 457, 2818, 1594, 6)
        if idx:
            z = rgba()
            bits(z, t, "ice" if idx == 2 else "palace")
            p.overlay(z, (WIDTH - 1728) // 2)
        return 2471, 141

    def wheel34(self, p, t, c):
        base(p, "night")
        p.overlay(mast(self.model))
        beats = c["beats"]

        def rot(b):
            start = max(0, b - 0.28)
            return sm((t - start) / (b - start + 0.13))

        angle = 29 * (1 - ease((t + 0.03) / (beats[0] + 0.13))) - 29 * rot(beats[1]) - 29 * rot(beats[2])
        oy = 2150 + 157 * (1 - ease(t / 0.36))
        r = 1514
        z = rgba(WIDTH, 1680)
        d = D.Draw(z)
        for rad in (1573, 1597):
            pts = [
                (MID + rad * math.sin(a), oy - rad * math.cos(a)) for a in np.linspace(-1.1, 1.1, 119)
            ]
            drawline(d, pts, (255, 231, 145, 184), 4, noise=0.8)
        order = c.get("order", [0, 1, 2])
        cards = []
        for j in range(-3, 5):
            theta = 29 * j + angle
            if abs(theta) > 68:
                continue
            rd = math.radians(theta)
            x = MID + r * math.sin(rd)
            y = oy - r * math.cos(rd)
            k = 1 - 0.002 * abs(theta)
            pic = polaroid(*self.items[order[j % 3]], 683, 769)
            cards.append((abs(theta), pic, x, y, theta, k))
        for _, pic, x, y, a, scale in sorted(cards, key=lambda row: -row[0]):
            if scale < 0.998:
                pic = zoom(pic, pic.width * scale, pic.height * scale)
            shadow(z, pic.rotate(-a, I.Resampling.BICUBIC, expand=True), x, y, rad=14)
        d.polygon([(1089, 114), (1215, 114), (MID, 202)], fill=yellow)
        p.overlay(z)
        framed(p, 0.788, 655, 2820, 1698, 8)
        if c.get("text"):
            p.stamp(paper_tag(c["text"], 656, 223), 1849, 2199, 5, outback((t - 0.53) / 0.29) * 0.89)
        return 2510, 137

    def paper34(self, p, t, c):
        base(p, "ice")
        framed(p, 0.80, 405, 2818, 1465)
        a, b = c["beats"]
        sep = sm((t - b + 0.39) / 0.43)
        z = rgba(WIDTH, 984)
        d = D.Draw(z)
        for j, (y, angle) in enumerate(((465 - 172 * sep, 1.34 + 1.23 * sep), (469 + 169 * sep, -1.73))):
            v = sm((t - c["beats"][j] + 0.03) / (0.39 if j == 0 else 0.35))
            if v <= 0:
                continue
            strip = tear_mask(ticket(c["lines"][j], j), v, bool(j), 31 + 43 * j)
            strip = zoom(strip, strip.width * 1.187, strip.height * 1.187)
            shadow(
                z, strip.rotate(angle, I.Resampling.BICUBIC, expand=True), MID - 17 + j * 36, y, rad=11
            )
        if t > b + 0.22:
            rays(d, 1979, 587, -0.3, sm((t - b - 0.22) / 0.3), white)
            star(d, 220, 590, 47, yellow)
        p.overlay(z, 0, 1907)
        z = rgba(WIDTH, 715)
        d = D.Draw(z)
        dash(d, [(145, 411), (368, 71), (1854, 240), (2140, 393)], cream, 6, 29)
        star(d, 272, 206, 55, yellow)
        star(d, 1952, 230, 62, yellow)
        if c.get("badge"):
            centered(z, txt(c["badge"], 201, cream, 4), 965, 354, -3)
            centered(z, emblem(c["icon"]), 1724, 345, -12 + 4 * wobble(t), 0.622)
            stroke(d, 656, 509, 658, yellow, ease(t / 0.47))
        else:
            centered(z, txt("01", 168, white), 766, 320 - 56 * sep, 6)
            centered(z, txt("02", 168, yellow), 1488, 305 + 63 * sep, -6)
            for j, col in enumerate((cream, yellow)):
                drawline(d, bez([(937, 289 + 74 * j), (1315, 289 + 74 * j)]), col, 9, ease(t / 0.46))
        p.overlay(z)
        return 0, 0

    def more(self, p, t, c):
        kind = c["fx"]
        if kind == "scene":
            return self.scene34(p, t, c)
        if kind == "wheel":
            return self.wheel34(p, t, c)
        if kind == "paper":
            return self.paper34(p, t, c)
        if kind == "orbit":
            base(p, "night")
            rear, front = orbit_layers(clip(t / c["duration"]), c["text"])
            p.stamp(rear, MID, 720, 0, 1.196)
            framed(p, 0.83, 470, 2814, 1441)
            p.stamp(front, MID, 720, 0, 1.196)
            if c.get("tag"):
                p.stamp(paper_tag(c["tag"], 469, 215), 1817, 1977, 6, outback((t - 1.59) / 0.36))
            return 2472, 137
        if kind == "team":
            from motion import team

            base(p, "night")
            team(p, t, c)
            framed(p, 0.788, 812, 2772, 1670)
            return 2440, 133
        if kind == "camera":
            base(p, "night")
            p.overlay(mast(self.model))
            # Lettering stays on the open canvas while the camera window keeps native proportions.
            small_window(p, dict(window=1661, window_h=2456, window_y=261, y0=152), 1)
            return 2500, 136
        from layouts import display

        if kind not in ("phone", "contrast"):
            base(p, "ice" if kind == "breakout" else "grid")
        return display(p, t, c, self.inserts, self.items), 129
