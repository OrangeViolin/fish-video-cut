"""Live portrait motion effects. Artwork is separate from source frame selection."""

import math
from functools import lru_cache

import cv2 as cv
import numpy as np
import soundfile as sf
from PIL import Image as I
from PIL import ImageDraw as D
from PIL import ImageOps as O

from art import (
    H,
    Portrait,
    W,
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
    grid,
    img8,
    img16,
    ink,
    label,
    lerp,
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
    scenic,
    scrap,
    shadow,
    shrink,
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
from portrait_layout import bust, small_window
from layout_media import Bank, EXTRA
from layouts import display
from cards import DECOR, PAPER, notebook, emblem, fan, head, info_row, polaroid, raylayer


def wobble(t, j=0):
    return math.sin(3.3 * t + j)


@lru_cache(24)
def header(column):
    z = rgba(W, 191)
    signature(z)
    label(D.Draw(z), 1640, 103, column, size_for(column, 54, 1090), white, "rm")
    return z


@lru_cache(36)
def subtitle(text, part, size):
    # All prefixes occupy the final line width. No sideways drift as a phrase is revealed.
    sz = size_for(text, size, 1515, 74)
    w = round(font(sz).getlength(text))
    lay = rgba(w + 115, sz * 2 + 82)
    label(D.Draw(lay), 54, sz + 38, part, sz, yellow, "lm")
    sh = rgba(W, 312)
    shadow(sh, lay, 864, 150, offset=(1, 5), rad=12, alpha=0.95)
    return sh


def paper_tag(s, w=646, h=192, col=yellow):
    z = scrap(w, h, 91, col).copy()
    label(D.Draw(z), w / 2, h / 2 - 2, s, size_for(s, round(0.53 * h), w - 64), ink, "mm", 1)
    return z


@lru_cache(18)
def ticket(s, j):
    w = min(1480, max(986, round(153 * len(s) + 176)))
    h = 278
    im = scrap(w, h, 97 + j, cream if not j else yellow, int(not j)).copy()
    d = D.Draw(im)
    sz = size_for(s, 158, w - 130, 91)
    label(d, w * 0.51, h * 0.48, s, sz, ink, "mm", 2)
    if j == 0:
        d.line((54, 33, 54, h - 28), fill="#ED926A", width=5)
    else:
        stroke(d, w * 0.44, 226, w * 0.36, "#BE7528")
    return im


@lru_cache(8)
def hero_pair(s):
    return [title(c, 731, 1005, "#FFFDFB", 22, "#FFDEA4", 37) for c in s]


@lru_cache(6)
def hero_word(text):
    return title(
        text,
        1490,
        round(1030 if len(text) == 2 else 716 if len(text) == 3 else 477),
        cream,
        12,
        "#FFDEA4",
        22,
    )


def place_hero(p, text, a, primary=True, offset=0):
    if not a >= 0:
        return
    if len(text) == 2:
        for j, g in enumerate(hero_pair(text)):
            z = outback((a + 0.11 - j * 0.13) / 0.355)
            if z > 0:
                p.stamp(
                    g,
                    482 + j * 770,
                    689 + 65 * (1 - z) + 7 * math.sin(a * 4 + j),
                    (-1) ** j * 7 * (1 - z),
                    z,
                )
    else:
        z = outback((a + 0.068) / 0.355)
        p.stamp(
            hero_word(text), 864, 505 + offset + 84 * (1 - z) + 6 * math.sin(4 * a), 2.0, 0.71 + 0.29 * z
        )
    l = rgba(W, 1140)
    d = D.Draw(l)
    for px, py, r, j in [(110, 331, 46, 0.3), (1590, 180, 31, 0.48), (1553, 920, 54, 0.8)]:
        if a > j:
            star(d, px, py, r * (0.8 + 0.25 * math.cos(5 * a + j)), yellow)
    p.overlay(l)


def wheel(p, t, c, items):
    beats = c["beats"]

    def rot(b):
        start = max(0, b - 0.28)
        return sm((t - start) / (b - start + 0.13))

    ang = 29 * (1 - ease((t + 0.03) / (beats[0] + 0.13))) - 29 * rot(beats[1]) - 29 * rot(beats[2])
    mid = 864
    ym = 1858 + 159 * (1 - ease(t / 0.36))
    rad = 1285
    z = rgba(W, 1560)
    d = D.Draw(z)
    for r in (1350, 1371):
        pts = [(mid + r * math.sin(u), ym - r * math.cos(u)) for u in np.linspace(-1.07, 1.07, 108)]
        drawline(d, pts, (255, 231, 145, 184), 3, noise=0.8)
    order = c.get("order", [0, 1, 2])
    vals = []
    for j in range(-3, 5):
        theta = 29 * j + ang
        rd = math.radians(theta)
        if abs(theta) > 62:
            continue
        x = mid + rad * math.sin(rd)
        y = ym - rad * math.cos(rd)
        sc = 1 - 0.00187 * abs(theta)
        pic = polaroid(*items[order[j % 3]], 565, 738)
        vals.append((abs(theta), pic, x, y, theta, sc))
    for _, pic, x, y, theta, sc in sorted(vals, reverse=True, key=lambda item: item[0]):
        if sc < 0.998:
            pic = zoom(pic, pic.width * sc, pic.height * sc)
        shadow(z, pic.rotate(-theta, I.Resampling.BICUBIC, expand=True), x, y, rad=14)
    d.polygon([(808, 109), (920, 109), (864, 184)], fill=yellow)
    p.overlay(z)


def info(p, t, c, model):
    k = 1 if c.get("small") else sm(t / 0.54)
    im = grid().convert("RGBA")
    im.alpha_composite(header(model))
    d = D.Draw(im)
    h1, h2 = c["header"]
    centered(im, fittext(h1, 801, 183, white, 2), 501, 316)
    centered(im, fittext(h2, 664, 165, yellow, 2), 1275, 310, -3)
    stroke(d, 1006, 419, 555, yellow)
    if c.get("style") == "notebook":
        stage = sum(t >= u for u in c["beats"]) - 1
        pulse = math.sin(clip((t - c["beats"][stage]) / 0.29) * math.pi) if stage >= 0 else 0
        enter = outback((t + 0.11) / 0.45)
        centered(
            im,
            notebook(tuple(c["rows"]), stage),
            864,
            1018 + 87 * (1 - enter),
            0,
            0.888 + 0.112 * enter + 0.018 * pulse,
        )
        if pulse:
            star(d, 1555, 575 + 346 * stage, 47 * pulse, yellow)
            star(d, 1602, 632 + 346 * stage, 33 * pulse, cream)
        p.background(im)
        small_window(p, c, k)
        return k
    shift = sum(sm((t - beat + 0.42) / 0.39) for beat in c["beats"][3:])
    for j, beat in enumerate(c["beats"]):
        if j - shift <= -1 or j - shift >= 3:
            continue
        z = (
            1
            if j >= 3
            else outback((t - 0.12 - 0.078 * j) / 0.4)
            if c.get("small")
            else outback((t - 0.19 - 0.078 * j) / 0.4)
        )
        if z <= 0:
            continue
        q = clip((t - beat) / 0.24)
        pulse = math.sin(math.pi * q)
        y = 663 + (j - shift) * 365
        card = info_row(j, *c["rows"][j], t >= beat)
        v = 1 - sm(max(0, abs(j - shift - 1) - 1))
        if v < 1:
            card = card.copy()
            g = card.getchannel("A").point(lambda u: round(u * v))
            if y < 643:
                g.paste(0, (0, 0, g.width, min(g.height, max(0, round(483 - y + 161)))))
            if y > 1397:
                g.paste(0, (0, min(g.height, max(0, round(1566 - y + 161))), g.width, g.height))
            card.putalpha(g)
        centered(
            im,
            card,
            864 + (1 - z) * (-1) ** (j + 1) * 1710,
            y,
            (1 - z) * 6 - 0.6 * pulse,
            1 + 0.054 * pulse,
        )
        if 0 < q < 1:
            star(d, 1603, y - 131, 27 + 44 * pulse, yellow)
            star(d, 1663, y - 164, 26 * pulse, cream)
    p.background(im)
    small_window(p, c, k)
    return k


def team(p, t, c):
    layer = rgba(W, 1190)
    d = D.Draw(layer)
    label(d, 864, 143, c["text"], size_for(c["text"], 148, 1512), yellow)
    node = c["nodes"]
    for j in range(3):
        k = sm((t - 0.3 - 0.14 * j) / 0.26)
        x = 318 + 546 * j
        drawline(d, bez([(864, 431), (864, 577), (x, 478), (x, 625)]), cream, 7, k)
    d.rounded_rectangle((407, 250, 1321, 443), 46, fill=yellow)
    label(d, 864, 341, node[0], size_for(node[0], 129, 837), ink)
    for j in range(3):
        x = 318 + 546 * j
        k = outback((t - 0.42 - 0.14 * j) / 0.32)
        if k > 0:
            sticker = paper_tag(node[j + 1], 443, 193, cream if j != 1 else mint)
            centered(layer, sticker, x, 706 + 36 * (1 - k), -5 + j * 5, k)
            star(d, x + 174, 595, 30 * k, yellow)
    if p.page == W:
        p.overlay(layer)
    else:
        p.stamp(layer, p.page // 2, 729, 0, 1.175)


def draw_wave(p, samples, t, top=2728):
    win = rgba(W, 147)
    d = D.Draw(win)
    for j in range(94):
        a = round((t + 0.013 * (j - 46)) * 48000)
        seg = samples[max(0, a - 480) : max(0, a + 480)]
        strength = np.sqrt(np.mean(seg * seg)) if len(seg) else 0
        x = 112 + 16.14 * j
        h = 4 + min(58, 194 * strength**0.72)
        d.rounded_rectangle((x, 72 - h, x + 7, 72 + h), 4, fill=yellow if j <= 46 else "#AAC9AD")
    p.overlay(win, 0, top)


def scissors(p, t):
    z = rgba(W, 379)
    d = D.Draw(z)
    dash(d, [(104, 183), (864, 183), (W - 104, 183)], white, 7, 46)
    x = 184 + 1393 * clip(t)
    angle = 0.14 + 0.175 * (0.5 + 0.5 * math.cos(30 * t))
    for sign in (-1, 1):
        dy = sign * math.sin(angle) * 206
        d.line((x - 117, 186 + dy, x + 136, 186 - dy), fill=yellow, width=19)
        d.ellipse((x - 166, 151 + dy, x - 90, 227 + dy), outline=yellow, width=12)
    d.ellipse((x - 10, 176, x + 10, 196), fill=ink)
    p.overlay(z, 0, 2100)


class Director:
    def __init__(self, pr, shots, captions, width=None):
        self.pr = pr
        self.inserts = Bank(pr.base)
        self.shots = shots
        self.caps = captions
        self.width = width or pr.w
        self.cover = pr.data["cover"]
        self.model, self.hook, self.column = self.cover

        def resolve(n):
            if n in DECOR or n in ("cyber", "palace", "ice", "places"):
                return n
            return str((pr.base / n).resolve())

        self.items = [(resolve(art), text) for art, text in pr.data["items"]]
        for c in shots:
            if "rows" in c:
                c["rows"] = [(a, b, resolve(k)) for a, b, k in c["rows"]]
            if "pages" in c:
                c["pages"] = [(a, b, h, resolve(k)) for a, b, h, k in c["pages"]]
        self.voice, s = sf.read(pr.out / "dry.wav", dtype="float32", always_2d=True)
        if s != 48000 or len(self.voice) != pr.sample(pr.total):
            raise ValueError("Run mix again to update the camera stem")
        self.ret = pr.data.get("beauty", {})

    @lru_cache(4)
    def board(self, a, b):
        im = grid().copy()
        d = D.Draw(im)
        label(d, 96, 140, "01fish  /  " + self.column, 52, white, "lm")
        d.rounded_rectangle((96, 240, 1632, 560), 35, fill=dk)
        for y, text, s, col in [
            (340, self.model, 82, white),
            (455, self.hook, 93, yellow),
            (681, a, 83, yellow),
            (2882, self.model, 47, "#DCE5DA"),
            (2955, b, 42, "#A4B4A7"),
        ]:
            label(d, 864, y, text, size_for(text, s, 1504), col)
        return im

    @lru_cache(10)
    def page(self, titletext, desc, art, k, begin, end):
        im = I.new("RGBA", (1568, 1120), PAPER)
        d = D.Draw(im)
        for y in range(33, 1120, 53):
            d.line((0, y, 1568, y), fill="#ECDEC1", width=2)
        d.line((106, 0, 106, 1120), fill="#E39773", width=4)
        label(d, 161, 108, f"0{k + 1}    /    {titletext}", 81, ink, "lm")
        if art in ("wave", "places"):
            tag = scrap(1300, 210, 62, yellow).copy()
            centered(tag, txt(desc, size_for(desc, 102, 1170), ink, 1), 650, 103)
            centered(im, tag, 795, 292, 1.9)
            if art == "places":
                for j, (name, s) in enumerate(self.items):
                    centered(im, polaroid(name, s, 390, 523), 370 + 416 * j, 727, 9 - j * 8)
            else:
                d.rounded_rectangle((163, 438, 1470, 1020), 26, fill=ink)
                for j, k in enumerate(np.linspace(begin, end - 0.104, 4)):
                    cut = next(
                        c for c in self.pr.timeline if c["out_in"] <= int(k * self.pr.fps) < c["out_out"]
                    )
                    n = cut["src_in"] + int(k * self.pr.fps) - cut["out_in"]
                    shot = self.pr.still(n)
                    im.paste(
                        O.fit(
                            img8(shot), (290, 331), method=I.Resampling.LANCZOS, centering=(0.5, 0.34)
                        ),
                        (198 + 317 * j, 478),
                    )
                sound = self.voice[round(begin * 48000) : round(end * 48000)]
                for j, chunk in enumerate(np.array_split(sound, 147)):
                    h = 4 + min(67, 198 * np.sqrt(np.mean(chunk * chunk)) ** 0.72)
                    x = 199 + j * 8.48
                    d.rounded_rectangle((x, 907 - h, x + 4, 907 + h), 2, fill=mint)
        elif art in DECOR:
            d.rounded_rectangle((145, 192, 1458, 1020), 38, fill=dk)
            centered(im, emblem(art), 817, 515, -6, 0.99)
            centered(im, paper_tag(desc, 1217, 210), 797, 913, 1.8)
            star(d, 266, 344, 63, cream)
            star(d, 1337, 709, 91, yellow)
            dash(d, [(172, 677), (456, 784), (723, 227), (1334, 324)], cream, 6, 32)
        else:
            # A real screenshot is contained in full, without cropping any evidence.
            view = O.contain(scene(art), (1365, 679), method=I.Resampling.LANCZOS)
            im.paste(view, (811 - view.width // 2, 572 - view.height // 2))
            label(d, 803, 1003, desc, size_for(desc, 73, 1253), ink)
        return im

    def pages(self, p, t, c):
        if c.get("small"):
            bg = grid().convert("RGBA")
            bg.alpha_composite(header(self.model))
            label(D.Draw(bg), 864, 292, c["header"], size_for(c["header"], 141, 1512), yellow)
            p.background(bg)
        else:
            p.background(self.board(c["header"], c.get("footer", self.column)))
        dy = 274 if c.get("small") else 808
        i = max(0, sum(1 for beat in c["beats"] if beat <= t) - 1)
        v = c["beats"] + [c["duration"]]
        age = max(0, t - v[i])
        dur = v[i + 1] - v[i]
        motion = c["pages"][i][0]
        progress = clip(age / dur)

        def img(j):
            return self.page(*c["pages"][j][1:], j, c["start"] + v[j], c["start"] + v[j + 1])

        ang, cx, scale, zrot = move(dict(motion=motion), age, dur, progress)
        if motion == "carousel":
            for idx, offset in [(max(0, i - 1), -1216), (min(len(c["pages"]) - 1, i + 1), 1216)]:
                p.overlay(project(img(idx), -16 if offset > 0 else 16, 0, 0.72, cx + offset, 720), 0, dy)
        p.overlay(project(img(i), ang, zrot, scale, cx, 720 + 16 * math.sin(progress * math.pi)), 0, dy)

        if c.get("small"):
            small_window(p, c)

    def default_title(self, p, t, c):
        p.background(mood(W, H, 1))
        p.overlay(header(self.model))
        second = "second" in c and t >= c["at"]
        phrase = c["second"] if second else c["text"]
        k = outback(((t - c["at"] if second else t) + 0.105) / 0.36)
        w = min(1505, max(890, len(phrase) * 345))
        p.stamp(
            fittext(phrase, w, 437 if len(phrase) <= 5 else 365, yellow if second else cream, 5),
            871,
            492,
            -3.4,
            0.84 + 0.16 * k,
        )
        z = rgba(W, 236)
        d = D.Draw(z)
        stroke(d, 622, 78, 815, yellow, ease((t - 0.07) / 0.34))
        p.overlay(z, 0, 712)
        for j, (idx, x, ang) in enumerate([(0, 241, 18), (2, 1497, -16)]):
            k = ease((t + 0.09 - j * 0.06) / 0.47)
            p.stamp(
                polaroid(self.items[idx][0], "", 528, 687),
                864 + (x - 864) * k,
                1384 + 31 * math.cos(4 * t + j),
                ang * k,
            )
        bust(p, c, 354)
        if c.get("tag"):
            p.stamp(paper_tag(c["tag"], 582, 167), 1315, 829, 4)

    def opening(self, p, t, c):
        split = c.get("split", 1e4)
        if t < split + 0.21:
            p.background(mood(W, H, 2))
            p.overlay(head(*self.cover))
            fan(p, self.items, t)
            bust(p, c, 634 - 46 * ease(t / 1.45), 10)
            p.overlay(raylayer(t), 0, 1221)
        if t >= split:
            prev = p.im
            dt = t - split
            flag = t >= c["at"]
            p.background(mood(W, H, 1))
            p.overlay(header(self.column))
            a, b = c["words"]
            p.stamp(fittext(a, 1508, 332, white, 5), 864, 454 + 93 * (1 - ease(dt / 0.29)), -1.8)
            tag = scrap(1390, 537, 42, yellow if flag else cream).copy()
            centered(tag, fittext(b, 1034, 340, ink, 4), 697, 265)
            p.stamp(tag, 864, 973 - 30 * sm((t - c["at"]) / 0.3), 4.3 + 3 * (1 - ease(dt / 0.52)))
            z = rgba(W, 720)
            d = D.Draw(z)
            stroke(d, 711, 648, 741, white, ease((t - c["at"]) / 0.44))
            star(d, 151, 235, 50, yellow)
            star(d, 1520, 56, 40, white)
            p.overlay(z, 0, 641)
            # Same live frame in all three miniature sets, so the visible mouths stay in sync.
            for j, (idx, ang) in enumerate(((0, 12), (2, -11), (1, -1))):
                v = ease((dt + 0.04 - j * 0.08) / 0.50)
                if v <= 0:
                    continue
                z = self.live_card(p, idx)
                p.stamp(
                    z,
                    864 + (idx - 1) * 498 * v,
                    1719 + 158 * (1 - v) + 53 * (idx != 1) + 18 * math.sin(3 * t + j),
                    v * ang + 2 * wobble(t, j),
                )
            scissors(p, (dt - 0.1) / max(0.5, c["duration"] - split - 0.3))
            if dt < 0.21 and prev is not None:
                x = np.arange(p.w) / p.s
                edge = p.s * (
                    (H + 350) * (1 - sm(dt / 0.21))
                    - 167
                    + np.linspace(95, -95, p.w)
                    + 10 * np.sin(x * 0.035)
                    + 6 * np.cos(x * 0.075)
                )
                paste(p.im, prev, (np.arange(p.h)[:, None] < edge[None, :]).astype(np.uint8) * 255)

    @lru_cache(3)
    def mini(self, idx):
        return O.fit(
            scene(self.items[idx][0]), (502, 709), centering=(0.5, 0.31), method=I.Resampling.LANCZOS
        )

    def live_card(self, p, idx):
        z = rgba(582, 821)
        d = D.Draw(z)
        d.rounded_rectangle((16, 33, 566, 784), 18, fill=PAPER)
        bg = self.mini(idx).copy()
        pr = cv.resize(p.face, (502, 893), interpolation=cv.INTER_AREA)
        m = cv.resize(p.mask, (502, 893), interpolation=cv.INTER_LINEAR)
        bg.paste(img8(pr), (0, 20), I.fromarray(m))
        z.paste(bg, (41, 55))
        centered(z, tape(268, 87, -3), 290, 44)
        return z

    def jump(self, p, t, c):
        p.background(studio("ice"))
        place_hero(p, c["text"], t, offset=c.get("headline_y", 0))
        bust(p, c, 256)
        seq = c["words"]
        split = c.get("split_at", 4 if len(seq) > 4 else 2)
        for j, row in enumerate((seq[:split], seq[split:])):
            if not row:
                continue
            st = 0 if not j else split
            h = size_for("".join(row), 187 if not j else 205, 1317, 102)
            y = 2259 + 324 * j
            w = font(h).getlength("".join(row))
            if j:
                q = outback((t - c["beats"][st] + 0.02) / 0.23)
                if q > 0:
                    p.stamp(scrap(round(w + 179), 327, 62, yellow), 864, y, -1.4, q)
            x = 864 - w / 2
            for i, s in enumerate(row):
                q = outback((t - c["beats"][st + i] + 0.03) / 0.21)
                width = font(h).getlength(s)
                if q > 0:
                    p.stamp(
                        txt(s, h, ink if j else (white if i % 2 == 0 else yellow), 4, ink),
                        x + width / 2,
                        y + 103 * (1 - q),
                        8 * (q - 1),
                        q,
                    )
                x += width
        if c.get("icon"):
            p.stamp(emblem(c["icon"]), 209, 1438, -12 + 3 * wobble(t), 0.53)

    def render(self, raw, n, cut, k):
        time = k / self.pr.fps
        c = next(s for s in self.shots if s["first"] <= k < s["after"])
        t = (k - c["first"]) / self.pr.fps
        kind = c["fx"]
        q = clip(t / c["duration"])
        p = Portrait(self.pr, n, raw, cut, self.width, self.ret)
        cy = 2400
        opacity = 1
        show = True
        size = 111
        progress = 2792
        vignette = True
        if kind == "cover":
            self.opening(p, t, c)
            cy = 2532
        elif kind == "loop":
            self.default_title(p, t, c)
            cy = 2472
        elif kind == "scene":
            idx = c["item"]
            asset, name = self.items[idx]
            p.background(scenic(asset))
            if idx and t < 0.115:
                old = img16(shrink(scenic(self.items[idx - 1][0]), p.w, p.h))
                x = np.arange(p.w) / p.s
                y = np.arange(p.h)[:, None] / p.s
                alpha = np.clip(
                    (x + 0.215 * y - ((W + 970) * ease(t / 0.115) - 300)) * 0.42 + 104, 0, 255
                ).astype("uint8")
                paste(p.im, old, alpha)
            col = ["#ACF5FF", "#FFF6BE", "#E0FCFF"][idx]
            gl = ["#BD53FA", "#F7AE39", "#42AEF8"][idx]
            a = outback((t + 0.08) / 0.33)
            p.stamp(
                title(
                    name,
                    1490 if len(name) >= 3 else 1100,
                    495 if len(name) >= 3 else 612,
                    col,
                    7,
                    gl,
                    23,
                ),
                864,
                476 + 82 * (1 - a),
                -2 + 1.2 * wobble(t),
                0.77 + 0.23 * a,
            )
            p.stamp(txt(f"0{idx + 1}    /    03", 59, white), 864, 103)
            p.place(187)
            if idx in [1, 2]:
                z = rgba()
                bits(z, t, "ice" if idx == 2 else "palace")
                p.overlay(z)
        elif kind == "wheel":
            p.background(studio("night"))
            p.overlay(header(self.model))
            wheel(p, t, c, self.items)
            p.place(320)
            z = outback((t - 0.53) / 0.29)
            if z > 0:
                p.stamp(paper_tag(c["text"], 602, 199), 1407, 2194, 5, z * 0.82)
        elif kind == "team":
            p.background(studio("night"))
            team(p, t, c)
            bust(p, c, 379)
        elif kind == "pages":
            self.pages(p, t, c)
            vignette = False
            size = 83
            if c.get("small"):
                size = 94
                cy = 1700
                progress = 2950
        elif kind == "jump":
            self.jump(p, t, c)
            show = False
            vignette = False
        elif kind == "orbit":
            p.background(studio("night"))
            rear, front = orbit_layers(q, c["text"])
            p.overlay(rear)
            p.place(56)
            p.overlay(front)
            if "tag" in c:
                p.stamp(
                    paper_tag(c["tag"], 452, 207),
                    1410,
                    2041 + 16 * wobble(t),
                    6,
                    outback((t - 1.59) / 0.36),
                )
        elif kind == "paper":
            p.background(studio("ice"))
            p.place(63)
            show = False
            vignette = False
            a, b = c["beats"]
            sep = sm((t - b + 0.39) / 0.43)
            z = rgba(W, 892)
            d = D.Draw(z)
            for j, (y, theta) in enumerate(
                [(396 - 135 * sep, 1.34 + 1.23 * sep), (410 + 148 * sep, -1.73)]
            ):
                start = c["beats"][j]
                v = sm((t - start + 0.03) / (0.39 if not j else 0.35))
                if v <= 0:
                    continue
                strip = tear_mask(ticket(c["lines"][j], j), v, bool(j), 31 + 43 * j)
                shadow(
                    z, strip.rotate(theta, I.Resampling.BICUBIC, expand=True), 855 + j * 34, y, rad=10
                )
            if t > b + 0.22:
                rays(d, 1476, 506, -0.3, sm((t - b - 0.22) / 0.3), white)
                star(d, 226, 529, 42, yellow)
            p.overlay(z, 0, 1883)
            top = rgba(W, 752)
            d = D.Draw(top)
            dash(d, [(130, 398), (292, 78), (1414, 263), (1582, 396)], cream, 5, 22)
            star(d, 201, 208, 43, yellow)
            star(d, 1491, 219, 58, yellow)
            if c.get("badge"):
                centered(top, txt(c["badge"], 188, cream, 4), 712, 356, -3)
                centered(top, emblem(c["icon"]), 1386, 337, -12 + 4 * wobble(t), 0.59)
                stroke(d, 451, 508, 588, yellow, ease(t / 0.47))
            else:
                centered(top, txt("01", 142, white), 553, 318 - 56 * sep, 6)
                centered(top, txt("02", 142, yellow), 1110, 297 + 63 * sep, -6)
                for j, col in enumerate((cream, yellow)):
                    drawline(d, bez([(694, 289 + 65 * j), (991, 289 + 65 * j)]), col, 7, ease(t / 0.46))
            p.overlay(top)
        elif kind == "behind":
            p.background(studio(c.get("bg", "gold")))
            mark = c.get("at", 0)
            if t < mark:
                place_hero(p, c["pre"], t, offset=c.get("headline_y", 0))
            else:
                place_hero(p, c["text"], t - mark)
            bust(p, c, 259)
        elif kind == "info":
            u = info(p, t, c, self.model)
            if u < 0.64:
                cy = round(lerp(2420, 2745, u))
                opacity = 1 - sm((u - 0.37) / 0.27)
            else:
                cy = 1700
                opacity = sm((u - 0.69) / 0.27)
            size = 94
            progress = 2950
            vignette = False
        elif kind in EXTRA:
            cy = display(p, t, c, self.inserts, self.items)
            size = 104
            progress = 2950
            vignette = False
        elif kind == "camera":
            p.im = p.in_room()
        else:
            raise ValueError(kind)
        if "specs" in c:
            a, b = c["specs"]
            opacity2 = min(ease((t - a) / 0.53), sm((b - t) / 0.17))
            if opacity2 > 0.02:
                p.draw_specs(opacity2)
        if vignette:
            p.overlay(grad(W, 749, bkg, 0, 153), 0, H - 749)
        if show and c.get("caption", True):
            cap = next((v for v in self.caps if v["start"] <= time + 1e-7 < v["end"] - 1e-7), None)
            if cap:
                part = "".join(v for sec, v in cap["keys"] if time - cap["start"] >= sec - 1e-7)
                sub = subtitle(cap["text"], part, size)
                if opacity < 1:
                    sub = sub.copy()
                    sub.putalpha(sub.getchannel("A").point(lambda j: round(j * opacity)))
                p.overlay(sub, 0, cy - 150)
        if c.get("wave"):
            draw_wave(p, self.voice, time, top=2828 if c.get("bust") else 2728)
        elif c.get("progress", True):
            if c.get("bust"):
                progress = 2950
            z = rgba(W, 19)
            d = D.Draw(z)
            d.line((96, 9, W - 96, 9), fill=(155, 179, 161, 111), width=6)
            d.line((96, 9, 96 + round((W - 192) * (k + 1) / self.pr.total), 9), fill=yellow, width=6)
            p.overlay(z, 0, progress - 9)
        return p.im
