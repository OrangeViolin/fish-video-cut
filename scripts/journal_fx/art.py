"""Native 16-bit foreground compositing and 1728 x 3072 design-space artwork."""

import ctypes as C
import math
import platform
import subprocess as sp
import tempfile
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image as I
from PIL import ImageColor as IC
from PIL import ImageDraw as D
from PIL import ImageFilter as IF
from PIL import ImageFont as T
from PIL import ImageOps as O

from media import ASSETS, HERE, FONT

cv.setNumThreads(3)
cv.ocl.setUseOpenCL(False)
W, H = 1728, 3072
bkg = "#03130F"
line = "#1B352D"
dk = "#19372D"
white = "#F4F5EF"
yellow = "#FFD84D"
mint = "#AFF1C1"
cream = "#FFF4D9"
ink = "#06241D"


def native_library():
    suffix = ".dylib" if platform.system() == "Darwin" else ".so"
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / ("blend" + suffix)
        sp.run(["cc", "-O3", "-fPIC", "-shared", HERE / "blend.c", "-o", path], check=True)
        return C.CDLL(str(path))


lib = native_library()
ptr = C.c_void_p
integer = C.c_int
lib.blend16.argtypes = [ptr] * 3 + [integer] * 5
lib.over8.argtypes = [ptr] * 2 + [integer] * 4
lib.skin.argtypes = [ptr] * 3 + [integer, C.c_float]
lib.relight.argtypes = [ptr] * 4 + [integer] * 2 + [C.c_float] * 8
lib.relight.restype = None
for z in [lib.blend16, lib.over8, lib.skin]:
    z.restype = None


def array(im):
    if isinstance(im, np.ndarray):
        return im
    return np.asarray(im)


def img8(arr):
    if isinstance(arr, I.Image):
        return arr
    if arr.dtype == np.uint16:
        arr = np.right_shift(arr, 8).astype("uint8")
    return I.fromarray(arr)


def img16(im):
    ar = array(im)
    if ar.dtype == np.uint16:
        return ar
    return ar.astype("uint16") * 257


def over(base, layer, x=0, y=0):
    x, y = int(round(x)), int(round(y))
    a = array(layer)
    if a.ndim != 3 or a.shape[2] != 4 or a.dtype != np.uint8:
        raise ValueError("RGBA overlay expected")
    a = np.ascontiguousarray(a)
    if base.ndim != 3 or base.shape[2] != 3 or not base.flags.c_contiguous or not base.flags.writeable:
        raise ValueError("contiguous RGB canvas expected")
    if base.dtype != np.uint16:
        raise ValueError("base depth")
    x1 = max(0, x)
    y1 = max(0, y)
    cw = min(base.shape[1], x + a.shape[1]) - x1
    ch = min(base.shape[0], y + a.shape[0]) - y1
    if cw <= 0 or ch <= 0:
        return
    b = base[y1:, x1:]
    f = a[y1 - y :, x1 - x :]
    lib.over8(b.ctypes.data, f.ctypes.data, cw, ch, b.strides[0] // 2, f.strides[0])


def paste(base, photo, mask, x=0, y=0):
    x, y = int(round(x)), int(round(y))
    x1 = max(0, x)
    y1 = max(0, y)
    cw = min(base.shape[1], x + photo.shape[1]) - x1
    ch = min(base.shape[0], y + photo.shape[0]) - y1
    if cw <= 0 or ch <= 0:
        return
    if (
        photo.shape[:2] != mask.shape
        or (base.ndim, photo.ndim, base.shape[-1], photo.shape[-1]) != (3, 3, 3, 3)
        or not base.flags.c_contiguous
        or not base.flags.writeable
    ):
        raise ValueError("check mask/foreground shapes")
    photo = np.ascontiguousarray(photo)
    mask = np.ascontiguousarray(mask)
    b = base[y1:, x1:]
    f = photo[y1 - y :, x1 - x :]
    m = mask[y1 - y :, x1 - x :]
    if f.dtype != np.uint16 or b.dtype != np.uint16 or m.dtype != np.uint8 or m.ndim != 2:
        raise ValueError("Bad mask depth")
    lib.blend16(
        b.ctypes.data,
        f.ctypes.data,
        m.ctypes.data,
        cw,
        ch,
        b.strides[0] // 2,
        f.strides[0] // 2,
        m.strides[0],
    )


def rgba(w=W, h=H):
    return I.new("RGBA", (round(w), round(h)))


def clip(t):
    return max(0, min(1, t))


def ease(t):
    return 1 - (1 - clip(t)) ** 3


def sm(t):
    t = clip(t)
    return t * t * (3 - 2 * t)


def outback(t):
    t = clip(t) - 1
    return 1 + 2.70158 * t**3 + 1.70158 * t * t


def lerp(a, b, q):
    return a + (b - a) * q


def zoom(im, w, h):
    return im.resize((max(1, round(w)), max(1, round(h))), I.Resampling.LANCZOS)


def centered(layer, pic, x, y, ang=0, scale=1):
    if abs(scale - 1) > 0.001:
        pic = zoom(pic, pic.width * scale, pic.height * scale)
    if ang:
        pic = pic.rotate(ang, I.Resampling.BICUBIC, expand=True)
    xy = round(x - pic.width / 2), round(y - pic.height / 2)
    if isinstance(layer, I.Image):
        if layer.mode == "RGBA":
            layer.alpha_composite(pic, xy)
        else:
            layer.paste(pic, xy, pic if pic.mode == "RGBA" else None)
    else:
        over(layer, pic, *xy)


@lru_cache(250)
def font(sz):
    return T.truetype(str(FONT), round(sz))


used = set()


def label(d, x, y, s, size, c=white, anchor="mm", sw=0, stroke=None):
    used.update(s)
    d.text(
        (round(x), round(y)),
        s,
        font=font(round(size)),
        fill=c,
        anchor=anchor,
        stroke_width=sw,
        stroke_fill=stroke or c,
    )


@lru_cache(120)
def txt(s, size, c=white, sw=0, stroke=None):
    f = font(size)
    l, t, r, b = f.getbbox(s, stroke_width=sw)
    im = rgba(r - l + 36, b - t + 36)
    used.update(s)
    D.Draw(im).text((18 - l, 18 - t), s, font=f, fill=c, stroke_width=sw, stroke_fill=stroke or c)
    return im.crop(im.getbbox()) if im.getbbox() else im


def fittext(s, w, h, c=white, weight=0):
    return zoom(txt(s, int(h * 1.2), c, weight), w, h)


@lru_cache(36)
def title(s, w, h, c=white, weight=0, glow="#FFF0B7", radius=18):
    im = fittext(s, w, h, c, weight)
    pad = round(radius * 3 + 8)
    base = rgba(w + 2 * pad, h + 2 * pad)
    a = I.new("L", base.size)
    a.paste(im.getchannel("A"), (pad, pad))
    if radius:
        for r, alpha in [(radius * 1.5, 0.55), (max(2, radius * 0.38), 0.68)]:
            g = I.new("RGBA", base.size, glow)
            g.putalpha(a.filter(IF.GaussianBlur(r)).point(lambda j: int(j * alpha)))
            base.alpha_composite(g)
    base.alpha_composite(im, (pad, pad))
    return base


def star(d, x, y, r, c=yellow):
    d.polygon(
        [
            (x, y - r),
            (x + r * 0.22, y - 0.22 * r),
            (x + r * 0.83, y),
            (x + 0.22 * r, y + 0.18 * r),
            (x, y + r),
            (x - r * 0.2, y + 0.18 * r),
            (x - r * 0.8, y),
            (x - 0.2 * r, y - 0.2 * r),
        ],
        fill=c,
    )


@lru_cache(6)
def scene(name):
    return I.open(
        (ASSETS / (name + ".png")) if name in ("ice", "palace", "cyber") else Path(name)
    ).convert("RGB")


@lru_cache(12)
def plate(name, strength=0, blur=0):
    a = O.fit(scene(name), (W, H), method=I.Resampling.LANCZOS)
    if blur:
        a = a.filter(IF.GaussianBlur(blur))
    if strength:
        a = I.blend(a, I.new("RGB", a.size, "#041711"), strength)
    return a


@lru_cache(12)
def grad(w, h, c, alpha1, alpha2):
    im = I.new("RGBA", (w, h), c)
    im.putalpha(
        I.fromarray(np.rint(np.linspace(alpha1, alpha2, h)).astype("uint8")[:, None]).resize((w, h))
    )
    return im


@lru_cache(6)
def grid(color=bkg, stroke=line):
    a = I.new("RGB", (W, H), color)
    d = D.Draw(a)
    for x in range(0, W, 96):
        d.line((x, 0, x, H), fill=stroke, width=2)
    for y in range(0, H, 96):
        d.line((0, y, W, y), fill=stroke, width=2)
    return a


# Person layer only. Ease back to the original geometry at the outer edges so the sweater never ends at a vertical seam.
@lru_cache(3)
def maps(w, h, slim):
    dx = np.arange(w, dtype=np.float32) - w * 0.5
    k = abs(dx) / (w * 0.5)
    r = np.clip((k - 0.67) / 0.33, 0, 1)
    factor = 1 - r * r * (3 - 2 * r)
    sx = (w * 0.5 + dx * (1 + slim * factor))[None, :].repeat(h, 0)
    sy = np.arange(h, dtype=np.float32)[:, None].repeat(w, 1)
    return cv.convertMaps(sx, sy, cv.CV_16SC2)


def bez(points, num=36):
    p = np.array(points)
    t = np.linspace(0, 1, num)[:, None]
    r = len(p) - 1
    return np.array(sum(math.comb(r, j) * (1 - t) ** (r - j) * (t**j) * p[j] for j in range(len(p))))


def drawline(d, pts, col, wide, q=1, seed=33, noise=0):
    if q <= 0:
        return
    pts = np.array(pts, dtype=float)
    n = min(len(pts), max(2, round(len(pts) * q)))
    if noise:
        pts = pts + np.random.default_rng(seed).normal(0, noise, pts.shape)
    d.line([tuple(x) for x in pts[:n]], fill=col, width=max(1, round(wide)), joint="curve")


def arrow(d, points, c=white, w=7, q=1):
    curve = bez(points)
    drawline(d, curve, c, w, q, noise=0.8)
    if q > 0.95:
        xy = curve[-1]
        v = curve[-5] - xy
        v = v / np.linalg.norm(v)
        n = np.array([-v[1], v[0]])
        drawline(d, [xy + v * (w * 5) + n * (w * 2.8), xy, xy + v * (w * 5.6) - n * (w * 2.2)], c, w)


def dash(d, points, c=white, w=6, count=15):
    pp = bez(points, count * 5)
    for j in range(count):
        drawline(d, pp[j * 5 : j * 5 + 3], c, w)


def rays(d, x, y, ang=0, scale=1, col=yellow):
    for j in range(3):
        a = ang + 0.52 * (j - 1)
        u = np.array([math.cos(a), math.sin(a)])
        v = np.array([-u[1], u[0]])
        p = np.array([x, y])
        tip = p + u * (150 if j == 1 else 110) * scale
        d.polygon(
            [tuple(p + u * 35 * scale), tuple(tip + v * 12 * scale), tuple(tip - v * 12 * scale)],
            fill=col,
        )


def glasses(layer, pts, q=1, signature=False):
    left, right = pts
    xm, ym = (left + right) / 2.0
    dx, dy = right - left
    sz = np.hypot(dx, dy) / 394
    ang = -math.degrees(math.atan2(dy, dx))
    im = rgba(1060, 490)
    d = D.Draw(im)
    for side in [-1, 1]:
        y = 235
        points = [
            [(24, -67), (186, -104), (414, -120)],
            [(414, -120), (400, -20), (337, 139), (195, 133)],
            [(195, 133), (85, 134), (14, 46), (24, -67)],
        ]
        pol = np.vstack([bez(p, 35) for p in points])
        pol[:, 0] = 530 + side * pol[:, 0]
        pol[:, 1] += y
        f = clip(q * 1.62 - (0.18 if side == 1 else 0))
        if f > 0.65:
            fill = (14, 30, 36, int((50 if side < 0 else 105) * sm((f - 0.65) / 0.35)))
            d.polygon(list(map(tuple, pol)), fill=fill)
        for off, wd, col in [
            ((2, 6), 18, (3, 15, 13, 155)),
            ((0, 0), 10, "#FFFCEF"),
            ((2, -9), 4, "#FFF7D9"),
            ((-6, 6), 3, "#FFFDF3"),
        ]:
            drawline(d, pol + off, col, wd, f, seed=24 + side + wd, noise=1.8 if wd < 8 else 0.85)
        if side == 1 and q > 0.55:
            # Diagonal hatching inside the second lens only.
            h = rgba(*im.size)
            hd = D.Draw(h)
            for j in range(20):
                xx = 520 + j * 22
                drawline(
                    hd,
                    [(xx - 120, 387), (xx + 156, 95), (xx - 89, 384)],
                    "#FFF8D1" if j % 7 == 0 else "#FFFFFF",
                    6 + (j % 3),
                    clip((q - 0.55) * 3.3 - j * 0.023),
                )
            m = I.new("L", h.size)
            D.Draw(m).polygon(list(map(tuple, pol)), fill=255)
            im.alpha_composite(I.composite(h, rgba(*im.size), m))
    drawline(d, bez([(498, 184), (523, 166), (558, 185)]), "#FFF9EC", 11, clip(q * 2))
    if q > 0.68:
        rays(d, 96, 104, -2.19, (q - 0.68) * 2.35, yellow)
        star(d, 925, 95, 38 * clip((q - 0.68) * 4), yellow)
        star(d, 962, 162, 18 * clip((q - 0.68) * 4), "white")
    centered(layer, im, xm, ym + 6, ang, sz)


@lru_cache(36)
def scrap(w, h, seed=1, color=cream, mode=0):
    # Frayed paper fibers in three scales. The same edge map persists across frames.
    rs = np.random.default_rng(seed)
    x = np.arange(w)
    rng = lambda n: np.interp(x, np.linspace(0, w - 1, n), rs.normal(0, 1, n))

    def edge():
        return (np.clip(15 + 5 * rng(15) + 3 * rng(max(3, w // 15)) + 2 * rng(w), 1, 34)).astype(int)

    t = edge()
    b = edge()
    yy = np.arange(h)[:, None]
    a = ((yy >= t) & (yy < h - b)).astype("uint8") * 255
    base = np.zeros((h, w, 4), np.uint8)
    texture = rs.normal(0, 3.6, (h, w, 1))
    base[:, :, :3] = np.clip(np.array(IC.getrgb(color))[None, None] + texture, 0, 255)
    base[:, :, 3] = a
    im = I.fromarray(base)
    d = D.Draw(im)
    if mode:
        for y in range(52, h - 25, 50):
            d.line((1, y, w - 2, y), fill=(133, 162, 154, 115), width=2)
    return im


def tape(w, h, ang=0, c=yellow):
    im = scrap(w, h, 22, c).copy()
    im.putalpha(im.getchannel("A").point(lambda v: v * 0.88))
    return im.rotate(ang, I.Resampling.BICUBIC, expand=True)


def shadow(layer, im, x, y, offset=(4, 12), rad=18, alpha=0.56):
    p = int(2.5 * rad)
    s = I.new("L", (im.width + 2 * p, im.height + 2 * p))
    s.paste(im.getchannel("A"), (p, p))
    sh = I.new("RGBA", s.size, "#001710")
    sh.putalpha(s.filter(IF.GaussianBlur(rad)).point(lambda j: j * alpha))
    centered(layer, sh, x + offset[0], y + offset[1])
    centered(layer, im, x, y)


def stroke(d, x, y, w, col=yellow, q=1):
    drawline(
        d,
        bez([(x, y + 12), (x + w * 0.4, y - 14), (x + w * 0.77, y - 24), (x + w, y + 3)]),
        col,
        13,
        q,
        noise=1,
    )
    drawline(
        d,
        bez([(x + w * 0.18, y + 20), (x + w * 0.58, y - 7), (x + w * 0.87, y + 2)]),
        col,
        5,
        clip((q - 0.1) * 1.3),
        noise=1,
    )


@lru_cache(5)
def studio(name):
    # Dark paper with a soft pool of light, echoing the set in the scene behind the cutout.
    bg = grid().copy()
    if name == "gold":
        im = plate("palace", 0.38, 48).copy()
        im = I.blend(im, I.new("RGB", im.size, "#6D3B13"), 0.24)
        im.paste(grad(W, H, "#241104", 42, 116), (0, 0), grad(W, H, "#241104", 42, 116))
    else:
        im = I.blend(
            bg, plate("ice" if name == "ice" else "cyber", 0.38, 32), 0.29 if name == "ice" else 0.24
        )
        glow = I.new("L", (144, 256))
        D.Draw(glow).ellipse((15, 39, 141, 194), fill=134)
        im.paste("#147256", (0, 0, W, H), glow.filter(IF.GaussianBlur(28)).resize((W, H)))
    return im


def signature(lay, c=white):
    d = D.Draw(lay)
    label(d, 84, 102, "01fish", 57, c, "lm")
    for i, h in enumerate([18, 44, 69, 47, 26]):
        x = 249 + i * 14
        d.rounded_rectangle((x, 102 - h * 0.5, x + 6, 102 + h * 0.5), radius=4, fill=yellow)


def orbit_layers(q, symbols):
    front = rgba(W, 1210)
    back = rgba(W, 1210)

    # Screen projection of a tilted elliptical orbit. Separate planes let hair and hand occult the rear rim.
    def pos(a):
        return np.array([864 + 772 * np.sin(a), 611 + 241 * np.cos(a) - 143 * np.sin(a)])

    for frontplane, layer in [(False, back), (True, front)]:
        d = D.Draw(layer)
        mid = 0 if frontplane else np.pi
        pts = np.array([pos(a) for a in np.linspace(mid - 1.571, mid + 1.571, 140)])
        for j, off in enumerate([0, 19]):
            drawline(
                d,
                pts + [0, off],
                (255, 227, 126, 215 if frontplane else 165) if j == 0 else (255, 255, 231, 148),
                6 if j == 0 else 3,
                noise=0.55,
            )
        if not frontplane:
            for i in range(37):
                a = i * 0.087 + 0.34 + 1.30 + q * 0.7
                px, py = pos(a)
                star(d, px, py - 32, 11 + 4 * math.sin(i), cream)
    angle = math.tau * sm(q)
    for i in range(5):
        a = angle - i * 0.052
        px, py = pos(a)
        r = 63 * (1 - i * 0.185)
        star(D.Draw(front if math.cos(a) >= 0 else back), px, py, r, yellow if i == 0 else white)
    # Settle the large glyphs in a readable arc, then sweep the line away on the same ellipse.
    phase = (
        -1.04 * (1 - ease(q / 0.32))
        + 0.195 * math.sin((q - 0.48) * 1.81)
        + 1.00 * sm((q - 0.795) / 0.23)
    )
    for i, c in enumerate(symbols):
        a = math.asin((i - (len(symbols) - 1) / 2) * min(0.40, 1.68 / max(len(symbols) - 1, 1))) + phase
        cs = math.cos(a)
        sn = math.sin(a)
        x, y = pos(a)
        sz = round(157 + 59 * max(cs, 0) ** 0.45)
        col = yellow if i >= len(symbols) // 2 else "#FFF9DF"
        slab = txt(c, sz, col, 4, ink)
        # Perspective reduces side widths without reducing the primary reading size.
        if cs < 0.105:
            continue
        if cs < 0.65:
            slab = zoom(slab, slab.width * max(0.26, cs / 0.65), slab.height * (0.82 + 0.18 * cs / 0.65))
            if cs < 0.41:
                fade = sm((cs - 0.105) / 0.305)
                slab.putalpha(slab.getchannel("A").point(lambda a: round(a * fade)))
        ang = math.degrees(math.atan2(241 * sn + 143 * cs, max(405, 772 * abs(cs)))) * 0.78
        centered(front if cs >= 0 else back, slab, x, y - 91 if cs >= 0 else y - 15, ang)
    return back, front


def tear_mask(im, q, right=False, seed=30):
    if q >= 1:
        return im
    w, h = im.size
    rs = np.random.default_rng(seed)
    edge = (
        q * (w + 122)
        - 61
        + np.interp(np.arange(h), np.linspace(0, h, 18), rs.normal(0, 12, 18))
        + rs.normal(0, 5, h)
        + np.linspace(-29, 29, h)
    )
    k = np.arange(w)[None, :] < edge[:, None]
    if right:
        k = k[:, ::-1]
    out = im.copy()
    out.putalpha(I.fromarray((np.asarray(im.getchannel("A")) * k).astype("uint8")))
    return out


@lru_cache(4)
def scenic(name):
    im = plate(name, 0.03, 1).copy()
    for g, y in [(grad(W, 1130, "#06100D", 145, 0), 0), (grad(W, 860, "#06100D", 0, 124), H - 860)]:
        im.paste(g, (0, y), g)
    return im


def bits(layer, t, style):
    d = D.Draw(layer)
    rng = np.random.default_rng(1607)
    for j in range(58 if style == "ice" else 22):
        x, py, r, v = rng.uniform(0, W), rng.uniform(-100, H), rng.uniform(4, 16), rng.uniform(146, 595)
        y = (py + t * v * (1 if style == "ice" else -1)) % (H + 90) - 50
        x += 37 * math.sin(t * 2 + j)
        if (321 < x < 1410) and (765 < y < 2270):
            continue
        if style == "ice":
            col = (233, 250, 255, int(r * 15))
            if j % 4 == 0:
                star(d, x, y, 2.8 * r, col)
            else:
                d.ellipse((x - r * 0.59, y - r * 0.59, x + r * 0.59, y + r * 0.59), fill=col)
        else:
            star(d, x, y, r * 2.4, (255, 231, 127, 210))


@lru_cache(4)
def mood(w, h, theme):
    im = O.fit(plate("cyber" if theme == 1 else "palace", 0.30, 12), (w, h), centering=(0.5, 0.31))
    im = I.blend(im, I.new("RGB", (w, h), ink), 0.5)
    im.paste(bkg, (0, 0, w, h), grad(w, h, bkg, 252, 0).getchannel("A"))
    gr = rgba(w, h)
    d = D.Draw(gr)
    for x in range(0, w, 96):
        d.line((x, 0, x, h), fill=(132, 207, 153, 42), width=2)
    for y in range(0, h, 96):
        d.line((0, y, w, y), fill=(132, 207, 153, 42), width=2)
    im.paste(gr, (0, 0), gr)
    return im


def size_for(s, sz, width, minimum=35):
    while sz > minimum and font(sz).getlength(s) > width:
        sz -= 1
    if font(sz).getlength(s) > width:
        raise ValueError(f"Please split the overlong line: {s}")
    return sz


def shrink(p, w, h):
    if p.size == (w, h):
        return p
    return zoom(p, w, h)


def window(raw, mask, x, y, w, h):
    """Resample together. The foreground never traverses an 8-bit image."""
    if (w, h) == (raw.shape[1], raw.shape[0]):
        return raw, mask, x, y
    return (
        cv.resize(raw, (w, h), interpolation=cv.INTER_AREA),
        cv.resize(mask, (w, h), interpolation=cv.INTER_LINEAR),
        x,
        y,
    )


class Portrait:
    def __init__(self, p, n, raw, cut, width, beauty=None, eyes=None, mask=None):
        self.s = width / W
        self.page = p.output_width(W)
        self.w, self.h = width, round(H * self.s)
        self.frame = n
        self.im = None
        if (self.w, self.h) != (raw.shape[1], raw.shape[0]):
            raw = cv.resize(raw, (self.w, self.h), interpolation=cv.INTER_AREA)
        self.original = raw
        if mask is None:
            mask = cv.imread(str(p.mask(n)), cv.IMREAD_GRAYSCALE)
            if mask is None:
                raise FileNotFoundError(p.mask(n))
        if mask.max() < 64:
            raise ValueError(f"No usable person matte at frame {n}")
        mask = cv.resize(mask, (self.w, self.h), interpolation=cv.INTER_CUBIC)
        if self.s >= 0.8:
            mask = cv.erode(mask, np.ones((3, 3), np.uint8))
        mask = cv.GaussianBlur(mask, (0, 0), max(0.56, 1.33 * self.s))
        self.uv = mask
        if eyes is None:
            samples = []
            weights = []
            for k in range(max(n - 2, cut["src_in"]), min(n + 3, cut["src_out"])):
                data = p.points(k)
                pair = [data.get("l", []), data.get("r", [])]
                if all(len(r) == 2 for r in pair):
                    samples.append(sorted(pair, key=lambda r: r[0]))
                    weights.append(math.exp(-0.35 * (k - n) ** 2))
            if samples:
                eyes = np.average(samples, axis=0, weights=weights) * [W, H]
        if eyes is not None:
            eyes = np.array(eyes, dtype=np.float64, copy=True)
        face = beauty or {}
        slim = float(face.get("slim", 0))
        soft = float(face.get("skin", 0))
        if not 0 <= slim <= 0.06 or not 0 <= soft <= 1:
            raise ValueError("Subtle portrait range exceeded.")
        if slim:
            mx, my = maps(self.w, self.h, slim)
            raw = cv.remap(raw, mx, my, cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)
            mask = cv.remap(mask, mx, my, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
            if eyes is not None:
                eyes[:, 0] = (eyes[:, 0] - W / 2) / (1 + slim) + W / 2
        fill = float(face.get("fill", 0.0))
        if not 0 <= fill <= 1:
            raise ValueError("fill should be between zero and one")
        if fill and eyes is not None:
            if not raw.flags.writeable or raw is self.original:
                raw = raw.copy()
            marks = p.points(n).get("mouth", []) if p is not None else []
            if len(marks) == 2:
                mouth = np.array(marks) * [W, H]
                mouth[0] = (mouth[0] - W / 2) / (1 + slim) + W / 2
            else:
                mouth = eyes.mean(axis=0) + np.array([0, np.linalg.norm(eyes[0] - eyes[1]) * 1.15])
            # At the camera master all portrait processing is carried out on 16-bit RGB.
            face_px = np.linalg.norm(eyes[0] - eyes[1]) * self.s
            near = cv.GaussianBlur(raw, (0, 0), max(0.64, face_px * 0.011))
            quarter = cv.resize(raw, (self.w // 4, self.h // 4), interpolation=cv.INTER_AREA)
            far = cv.GaussianBlur(quarter, (0, 0), max(0.95, face_px * 0.014))
            far = cv.resize(far, (self.w, self.h), interpolation=cv.INTER_LINEAR)
            lib.relight(
                raw.ctypes.data,
                near.ctypes.data,
                far.ctypes.data,
                mask.ctypes.data,
                self.w,
                self.h,
                *(eyes.ravel() * self.s),
                *(mouth * self.s),
                fill,
                soft,
            )
        elif soft:
            if not raw.flags.writeable:
                raw = raw.copy()
            low = cv.GaussianBlur(raw, (0, 0), max(0.7, 2.35 * self.s))
            lib.skin(raw.ctypes.data, low.ctypes.data, mask.ctypes.data, self.w * self.h, soft)
        self.face = raw
        self.mask = mask
        self.eyes = eyes

    def px(self, x):
        return int(round(x * self.s))

    def background(self, pic):
        self.im = img16(shrink(pic.convert("RGB") if pic.mode != "RGB" else pic, self.w, self.h))

    def overlay(self, layer, x=0, y=0):
        if self.s != 1:
            layer = zoom(layer, layer.width * self.s, layer.height * self.s)
        over(self.im, layer, self.px(x), self.px(y))

    def stamp(self, layer, x, y, ang=0, scale=1):
        if scale <= 0:
            return
        centered(self.im, layer, self.px(x), self.px(y), ang, scale * self.s)

    def place(self, y=0, rim=0, scale=1, x=0):
        self.dy = y
        self.dx = x
        self.scale = scale
        w = round(self.w * scale)
        h = round(self.h * scale)
        ox = self.px(x) + (self.im.shape[1] - w) // 2
        oy = self.px(y)
        fg, m, ox, oy = window(self.face, self.mask, ox, oy, w, h)
        if rim:
            v = max(1, self.px(rim))
            r = cv.dilate(m, cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * v + 1, 2 * v + 1)))
            r = cv.GaussianBlur(r, (0, 0), max(0.5, self.s * 1.7))
            color = np.empty_like(fg)
            color[:] = [65278, 63736, 58082]
            paste(self.im, color, r, ox, oy)
        paste(self.im, fg, m, ox, oy)

    def draw_specs(self, q):
        if self.eyes is None:
            raise ValueError(f"No eye landmarks for glasses at frame {self.frame}")
        pts = (self.eyes - [W / 2, 0]) * self.scale + [W / 2 + self.dx, self.dy]
        layer = rgba(W, 900)
        y = round(pts[:, 1].mean() - 450)
        glasses(layer, pts - [0, y], q)
        self.overlay(layer, (self.im.shape[1] - self.w) / 2 / self.s, y)

    def in_room(self):
        # Keep background geometry unchanged. Light retouch only inside the foreground.
        tmp = self.original.copy()
        paste(tmp, self.face, np.minimum(self.mask, self.uv))
        return tmp


# Ported v5 camera math at 1.6 times the approved 1080 design grid.
def project(card, ang, zrot, scale, cx, cy, canvas_w=W):
    sw, sh = card.size
    w = sw * scale
    h = sh * scale
    theta = math.radians(ang)
    rz = math.radians(zrot)
    pts = []
    for x, y in [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]:
        xx = x * math.cos(theta)
        zz = -x * math.sin(theta)
        yy = y
        px = xx * math.cos(rz) - yy * math.sin(rz)
        py = xx * math.sin(rz) + yy * math.cos(rz)
        factor = 2560 / (2560 + zz)
        pts.append((cx + px * factor, cy + py * factor))
    source = [(0, 0), (sw, 0), (sw, sh), (0, sh)]
    mat = []
    v = []
    for (x, y), (u, vv) in zip(pts, source):
        mat.extend([[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -vv * x, -vv * y]])
        v.extend([u, vv])
    coeff = np.linalg.solve(np.array(mat), np.array(v))
    return card.convert("RGBA").transform(
        (canvas_w, 1488), I.Transform.PERSPECTIVE, coeff, I.Resampling.BICUBIC
    )


def move(s, age, dur, q):
    ease = 1 - (1 - min(1, age / 0.55)) ** 3
    exitq = max(0, (age - dur + 0.32) / 0.32)
    if s["motion"] == "flip":
        ang = 78 * (1 - ease) - 72 * exitq
        cx = 540
        scale = 0.96
        zrot = -2 + 2 * ease
    elif s["motion"] == "carousel":
        ang = -12 * (1 - ease) + 3 * math.sin(q * math.pi)
        cx = 540 + 580 * (1 - ease) - 600 * exitq
        scale = 0.88
        zrot = 0
    else:
        ang = 2 * math.sin(q * math.pi)
        cx = 540
        scale = 0.94 + 0.07 * q
        zrot = 0
    return ang, cx * 1.6, scale, zrot
