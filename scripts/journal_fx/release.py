"""Create a small editable cut plan and verify the actual distribution files."""

import json
import os
from pathlib import Path
import math
import re
import subprocess as sp
import sys

import numpy as np
import soundfile as sf
from scipy.signal import correlate, correlation_lags

from media import HERE, ROOT, FF, SR, checksum, dump, probe


def init_plan(folder, source):
    root = Path(folder).expanduser().resolve()
    if root.is_relative_to(ROOT):
        raise ValueError("Choose a work directory outside the installed skill")
    src = Path(source).expanduser().resolve(strict=True)
    info = probe(src)
    v = next(
        i for i in info["streams"] if i["codec_type"] == "video" and not i["disposition"]["attached_pic"]
    )
    if not any(i["codec_type"] == "audio" for i in info["streams"]):
        raise ValueError("The camera-synchronous edit requires an audio track")
    if v["width"] * 16 != v["height"] * 9 or any(x.get("rotation") for x in v.get("side_data_list", [])):
        raise ValueError(
            "Use an upright 9:16 source for this template. See the screen-recording guide for landscape footage."
        )
    duration = float(v.get("duration") or info["format"]["duration"])
    end = round(min(5, duration * 0.92), 6)
    if end < 0.25:
        raise ValueError("Supply at least 0.3 s of video")
    root.mkdir(parents=True, exist_ok=True)
    config = root / "cut.json"
    data = dict(
        source=os.path.relpath(src, root),
        out="build",
        aspect="3:4",
        name="口播试剪",
        poster=round(end / 2, 6),
        cover=["本期主题", "一句话结果", "01fish 口播"],
        items=[["book", "起点"], ["rules", "方法"], ["skill", "结果"]],
        music=False,
        cuts=[dict(range=[0, end], captions=[])],
        shots=[dict(cut=1, fx="camera")],
    )
    # A local profile lets repeat editors keep their opt-in portrait and music preferences private.
    profile = Path.home() / ".config" / "fish-video-cut" / "defaults.json"
    if profile.is_file():
        prefs = json.loads(profile.read_text(encoding="utf-8"))
        for key in ("beauty", "music", "sfx", "music_start", "foley_db"):
            if key in prefs:
                data[key] = prefs[key]
    with config.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("EDIT PLAN", config, flush=True)
    print(
        "This is a short framing test. Replace its title, cuts, verbatim captions, poster and shots before delivery."
    )


def check_mix(p, movie):
    """Cross-correlate the actual decoded audio with the mix on every cut.

    A silent or ambiguous region is flagged for listening instead of making a lip-sync claim.
    """
    decoded = np.frombuffer(
        sp.check_output(
            FF + ["-i", movie, "-map", "0:a:0", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
        ),
        np.float32,
    ).reshape(-1, 2)
    pre, rate = sf.read(p.out / "mix.wav", always_2d=True, dtype="float32")
    dry, drate = sf.read(p.out / "dry.wav", always_2d=True, dtype="float32")
    if (
        rate != SR
        or drate != SR
        or len(pre) != len(dry)
        or len(pre) != p.sample(p.total)
        or abs(len(pre) - len(decoded)) > 1024
    ):
        raise ValueError("Unexpected mix duration")

    def distance(a, b):
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if len(a) < 480 or denom < 1e-6:
            return None
        seq = correlate(b, a, method="fft")
        k = int(np.argmax(seq))
        lag = correlation_lags(len(b), len(a))[k]
        return dict(samples=int(lag), corr=round(float(seq[k] / denom), 6))

    cuts = []
    for cut in p.timeline:
        a = p.sample(cut["out_in"]) + 240
        b = min(p.sample(cut["out_out"]), len(decoded)) - 240
        channel = int(np.argmax(np.sum(pre[a:b] ** 2, axis=0)))
        ch = decoded[a:b, channel]
        mix = distance(pre[a:b, channel], ch)
        voice = distance(dry[a:b, channel], ch)
        if mix and abs(mix["samples"]) > round(SR * 0.5 / p.fps) and mix["corr"] > 0.65:
            raise RuntimeError(f"Check audio delay at cut {cut['index']}")
        cuts.append(
            dict(
                cut=cut["index"],
                mix=mix,
                voice=voice,
                review=any(not m or abs(m["samples"]) > 2 or m["corr"] < 0.75 for m in (voice, mix)),
            )
        )
    result = dict(
        samples=len(decoded),
        peak=float(abs(decoded).max()),
        clipped_samples=int((abs(decoded) >= 1).sum()),
        cuts=cuts,
        manual_listening="NEEDS_LISTEN",
    )
    dump(p.out / (movie.name + ".audio.json"), result)
    print(
        "MIX",
        movie.name,
        "review cuts",
        [x["cut"] for x in cuts if x["review"]],
        "clipped samples",
        result["clipped_samples"],
    )
    return result


def apple(movie, expected):
    """Optional OS decoder check, independent of FFmpeg."""
    if sys.platform != "darwin":
        return "NOT_MACOS"
    cmd = ["swift", HERE / "playback.swift", movie]
    msg = sp.check_output(cmd, text=True)
    if int(msg.strip()) != expected:
        raise ValueError("AVFoundation frame count differs from timeline")
    print("AVFOUNDATION", expected, "frames")
    return "PASS"


def compare(p, player, archive):
    """Full-frame differences between the share copy and the independently rendered archive."""
    vf = (
        "[0:v]split=2[x][a];[1:v]split=2[y][b];"
        "[x][y]psnr=stats_file=psnr.txt:shortest=1[v];[a][b]ssim=stats_file=ssim.txt:shortest=1[u]"
    )
    sp.run(
        FF
        + [
            "-threads",
            "3",
            "-i",
            player,
            "-threads",
            "3",
            "-i",
            archive,
            "-filter_complex_threads",
            "3",
            "-filter_complex",
            vf,
            "-map",
            "[v]",
            "-map",
            "[u]",
            "-an",
            "-f",
            "null",
            "-",
        ],
        cwd=p.out,
        check=True,
    )

    def metric(filename, pattern):
        lines = (p.out / filename).read_text().splitlines()
        if len(lines) != p.total:
            raise RuntimeError("Quality comparison missed frames")
        values = [float(re.search(pattern, line)[1]) for line in lines]

        def number(v):
            return round(float(v), 7) if math.isfinite(v) else "inf"

        return dict(
            count=len(values),
            mean=number(np.mean(values)),
            minimum=number(min(values)),
            minimum_frame=int(np.argmin(values)),
        )

    entries = dict(
        ssim=metric("ssim.txt", r"All:([\d.]+|inf)"), psnr=metric("psnr.txt", r"psnr_avg:([\d.]+|inf)")
    )
    dump(p.out / "comparison.json", entries)
    print("SSIM", entries["ssim"]["mean"], "PSNR", entries["psnr"]["mean"])
    return entries


def release_report(p, movies, mac=False):
    rows = []
    for movie in movies:
        audio = check_mix(p, movie)
        rows.append(
            dict(
                file=movie.name,
                bytes=movie.stat().st_size,
                sha256=checksum(movie),
                apple=apple(movie, p.total) if mac else "NOT_REQUESTED",
                clips=audio["clipped_samples"],
                listen=[c["cut"] for c in audio["cuts"] if c["review"]],
            )
        )
    pair = compare(p, *movies) if len(movies) == 2 else None
    files = ["sync.srt", "script.md", "timeline.json", "storyboard.csv", "storyboard.html"]
    if p.is34 and "poster" in p.data:
        files.append("covers/B-3x4.png")
    generated = {z: checksum(p.out / z) for z in files if (p.out / z).exists()}
    dump(
        p.out / "delivery.json",
        dict(
            phase="DECODED",
            listening="NEEDS_LISTEN",
            source=p.sig,
            resolution=[p.canvas_w, p.h],
            rate=str(p.rate),
            frames=p.total,
            files=generated,
            movies=rows,
            comparison=pair,
        ),
    )
