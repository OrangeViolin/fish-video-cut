"""Generate an original animated test presenter, matte and instrumental test tones locally."""

import math
import subprocess as sp
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image as I
from PIL import ImageDraw as D

from art import centered, cream, ink, rgba, star, yellow
from media import ASSETS, FF, ROOT, SR, Project, dump, json, shutil, tempfile


def avatar(t):
    # Supersampled, geometric test character. The foreground, matte and landmark
    # coordinates all come from the same transform. It never reads a user's face.
    w, h = 540, 960
    q = 2
    x = w + round(27 * math.sin(2.6 * t))
    y = 744 + round(16 * math.cos(4 * t))
    a = 5.2 * math.sin(2.53 * t)
    skin = "#FFCC99"
    hair = "#162F2B"
    shade = "#2C5645"
    blush = "#EF8055"
    im = rgba(q * w, q * h)
    d = D.Draw(im)
    d.rounded_rectangle((34, 1118, 1046, 2492), 447, fill=cream, outline=ink, width=12)
    d.rounded_rectangle((69, 1158, 1011, 2492), 418, fill="#307360", outline=ink, width=9)
    for yy in range(1424, 1902, 106):
        ww = round(439 * math.sqrt(max(0, 1 - max(0, 1628 - yy) ** 2 / 452**2)))
        d.rounded_rectangle((540 - ww, yy, 540 + ww, yy + 26), 12, fill=shade)
    d.rounded_rectangle((404, 939, 677, 1277), 94, fill=skin, outline=ink, width=12)
    d.polygon([(362, 1134), (540, 1264), (445, 1384), (268, 1229)], fill=shade, outline=ink, width=7)
    d.polygon([(710, 1134), (540, 1264), (636, 1384), (814, 1229)], fill=shade, outline=ink, width=7)
    for i in range(4):
        d.ellipse((520, 1422 + 101 * i, 560, 1462 + 101 * i), fill=yellow, outline=ink, width=6)
    head = rgba(980, 1390)
    d = D.Draw(head)
    d.ellipse((203, 48, 768, 507), fill=hair, outline=cream, width=12)
    d.ellipse((179, 226, 808, 400), fill=yellow, outline=ink, width=10)
    d.rounded_rectangle((82, 246, 898, 1214), 340, fill=hair, outline=PAPER_WHITE, width=12)
    for side in (-1, 1):
        cx = 490 + side * 315
        d.ellipse((cx - 73, 667, cx + 73, 854), fill=skin, outline=ink, width=10)
        d.ellipse((cx - 30, 809, cx + 30, 871), fill=yellow, outline=ink, width=9)
    d.rounded_rectangle((166, 338, 814, 1145), 315, fill=skin, outline=ink, width=12)
    d.pieslice((82, 233, 899, 747), 180, 357, fill=hair)
    d.pieslice((115, 245, 612, 622), 55, 212, fill=hair)
    d.pieslice((480, 267, 879, 582), -4, 121, fill=hair)
    d.arc((140, 290, 557, 556), 75, 173, fill=shade, width=17)
    blink = max(0, 1 - abs(math.sin(t * 1.31 + 0.39)) / 0.100)
    for sign in (-1, 1):
        xx = 490 + sign * 126
        d.arc((xx - 73, 615, xx + 73, 665), 194, 344, fill=hair, width=15)
        d.ellipse((xx - 14 + sign * 69 - 47, 806, xx + 14 + sign * 69 + 47, 867), fill=blush)
        if blink > 0.5:
            d.line((xx - 36, 737, xx + 36, 737), fill=ink, width=14)
        else:
            d.ellipse((xx - 29, 687, xx + 29, 790), fill=ink)
            d.ellipse((xx - 12, 704, xx + 2, 720), fill=cream)
    d.arc((461, 774, 520, 850), 342, 131, fill="#AC663C", width=8)
    d.chord(
        (366, 825, 614, 963 + round(23 * math.cos(t * 6))), 7, 173, fill="#8F4034", outline=ink, width=10
    )
    d.line((393, 907 + 9 * math.cos(t * 6), 587, 907 + 9 * math.cos(t * 6)), fill=cream, width=13)
    star(d, 764, 422, 74, yellow)
    star(d, 831, 485, 39, cream)
    scale = 0.704
    centered(im, head, x, y, a, scale)
    ang = math.radians(a)

    def point(u, v):
        xx, yy = (u - 490) * scale, (v - 695) * scale
        return [
            (x + math.cos(ang) * xx + math.sin(ang) * yy) / (w * q),
            (y - math.sin(ang) * xx + math.cos(ang) * yy) / (h * q),
        ]

    data = {"l": point(364, 737), "r": point(616, 737), "mouth": point(490, 940)}
    mask = im.getchannel("A").resize((w, h), I.Resampling.LANCZOS)
    layer = I.new("RGB", im.size, "#F5DDBF")
    ld = D.Draw(layer)
    for j in range(8):
        ld.line((23 + j * 155, 0, 23 + j * 155, h * q), fill="#D3AF81", width=5)
    for j in range(10):
        ld.ellipse((855 - 20 * j, 568 + j * 29, 990 - 17 * j, 623 + j * 29), fill="#84B47A")
    layer.paste(im, (0, 0), im)
    return layer.resize((w, h), I.Resampling.LANCZOS), mask, data


PAPER_WHITE = "#FFFBE4"


def make(folder, example="example.json"):
    folder = Path(folder).resolve()
    if folder.is_relative_to(ROOT):
        raise ValueError("Choose a project outside the skill")
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError("Demo expects an empty directory")
    folder.mkdir(parents=True, exist_ok=True)
    cfg = folder / "cut.json"
    shutil.copyfile(ASSETS / example, cfg)
    seconds = json.loads(cfg.read_text())["cuts"][-1]["range"][1]
    # Simple original pitched pulses to make the sync and ducking tests reproducible.
    tones = np.zeros(round(seconds * SR))
    for j, t in enumerate(np.arange(0.065, seconds - 0.51, 0.375)):
        hz = [392, 493.8833, 587.33, 739.989, 659.255, 587.33, 493.883, 440][j % 8]
        dt = np.arange(int(SR * 0.49)) / SR
        a = round(t * SR)
        tones[a : a + len(dt)] += (
            (np.sin(2 * np.pi * hz * dt) + 0.24 * np.sin(2 * np.pi * 2 * hz * dt))
            * 0.135
            * np.exp(-8.3 * dt)
            * (1 - np.exp(-140 * dt))
        )
        if j % 4 == 0:
            tones[a : a + len(dt)] += (
                0.155
                * np.sin(2 * np.pi * (98 if j % 8 == 0 else 110) * dt)
                * np.exp(-5.4 * dt)
                * (1 - np.exp(-96 * dt))
            )
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        td = Path(temp)
        wav = td / "tones.wav"
        sf.write(wav, np.column_stack([tones, tones]), SR, subtype="PCM_24")
        mdir = td / "track"
        mdir.mkdir()
        cmd = FF + [
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            "540x960",
            "-framerate",
            "20",
            "-i",
            "pipe:0",
            "-i",
            wav,
            "-vf",
            "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_range",
            "tv",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-crf",
            "12",
            "-c:a",
            "pcm_s24le",
            folder / "demo.mov",
        ]
        enc = sp.Popen(cmd, stdin=sp.PIPE)
        try:
            for n in range(round(seconds * 20)):
                frame, mask, data = avatar(n / 20)
                mask.save(mdir / f"{n:07d}.png", compress_level=1)
                dump(mdir / f"{n:07d}.json", data)
                enc.stdin.write(frame.tobytes())
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError("Test asset creation failed")
        finally:
            if enc.poll() is None:
                enc.kill()
                enc.wait()
        p = Project(cfg)
        p.cache.parent.mkdir(exist_ok=True, parents=True)
        mdir.rename(p.cache)
    return p
