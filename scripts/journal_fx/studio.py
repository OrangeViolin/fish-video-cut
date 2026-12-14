#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy>=2,<3","pillow>=11,<14","opencv-python-headless>=4.10,<6","scipy>=1.13,<2","soundfile>=0.13,<1","fonttools>=4.50,<5"]
# ///
"""Render isolated effect checks, 3:4 or archival 9:16 video, and matching cover artwork."""

import argparse
import os
import math
import subprocess as sp
import time

import cv2 as cv
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image as I
from PIL import ImageDraw as D

from art import (
    FONT,
    H,
    Portrait,
    W,
    bkg,
    centered,
    cream,
    fittext,
    img8,
    img16,
    ink,
    label,
    mood,
    over,
    rays,
    rgba,
    scrap,
    signature,
    size_for,
    star,
    stroke,
    used,
    white,
    yellow,
)
from cards import fan, head, polaroid, raylayer
from edit import plan, save
from media import FF, Fraction, Project, checksum, dump, hashlib, json, probe, shutil
from motion import Director


def choose(pr, shots, caps, width):
    if pr.is34:
        from portrait34 import ThreeFour

        return ThreeFour(pr, shots, caps, width)
    return Director(pr, shots, caps, width)


def sample(pr, shots, caps, width, keys=None):
    director = choose(pr, shots, caps, width)
    tw = 300 if pr.is34 else 225
    frames = []
    check = pr.out / "stills"
    check.mkdir(exist_ok=True)
    for j, c in enumerate(shots):
        if keys and j + 1 not in keys:
            continue
        points = c.get(
            "review",
            {
                "cover": [0.1, 0.75] if "split" in c else [0.41],
                "paper": [0.78],
                "wheel": [0.38, 0.82],
                "info": [0.025, 0.16, 0.86],
                "behind": [0.27, 0.88],
                "orbit": [0.1, 0.50, 0.85],
                "scene": [0.54],
                "jump": [0.94],
                "pages": [0.145, 0.80],
            }.get(c["fx"], [0.61]),
        )
        for f in points:
            k = min(c["after"] - 1, round(c["first"] + (c["after"] - c["first"]) * f))
            cut = next(item for item in pr.timeline if item["out_in"] <= k < item["out_out"])
            n = cut["src_in"] + k - cut["out_in"]
            out = director.render(pr.still(n), n, cut, k)
            if out.shape != (width * 16 // 9, pr.output_width(width), 3) or out.dtype != np.uint16:
                raise ValueError(f"Unexpected frame {k}")
            filename = f"{j + 1:02d}-{c['fx']}-{k:05d}.jpg"
            im = img8(out)
            im.save(check / filename, quality=95, subsampling=0)
            frames.append(im.resize((tw, 400), I.Resampling.LANCZOS))
            print("STILL", filename, flush=True)
    if not frames:
        raise ValueError("No sample selected")
    check_font()
    cols = min(5, len(frames))
    contact = I.new("RGB", (cols * (tw + 4), math.ceil(len(frames) / cols) * 404), bkg)
    for j, pic in enumerate(frames):
        contact.paste(pic, (j % cols * (tw + 4) + 2, j // cols * 404 + 2))
    contact.save(pr.out / "contact.jpg", quality=94)


def check_font():
    cmap = TTFont(str(FONT)).getBestCmap()
    missing = sorted(g for g in used if g.strip() and ord(g) not in cmap)
    if missing:
        raise ValueError(f"Missing glyphs {missing}")


def audit(pr, dst, width, lossless=False):
    info = probe(dst)
    v = next(x for x in info["streams"] if x["codec_type"] == "video")
    a = next(x for x in info["streams"] if x["codec_type"] == "audio")
    expected = (
        pr.output_width(width),
        width * 16 // 9,
        pr.total,
        "yuv420p10le",
        "hvc1",
        "bt709",
        "bt709",
        "bt709",
        "tv",
        pr.rate,
    )
    actual = (
        v["width"],
        v["height"],
        int(v["nb_frames"]),
        v["pix_fmt"],
        v["codec_tag_string"],
        v["color_space"],
        v["color_transfer"],
        v["color_primaries"],
        v["color_range"],
        Fraction(v["avg_frame_rate"]),
    )
    if expected != actual:
        raise RuntimeError(("Inconsistent video", actual, expected))
    if v.get("sample_aspect_ratio", "1:1") not in ("1:1", "N/A") or any(
        x.get("rotation") for x in v.get("side_data_list", [])
    ):
        raise RuntimeError("Export needs upright square pixels")
    if (
        int(a["sample_rate"]) != 48000
        or abs(float(a["duration"]) - pr.duration) > max(0.024, 1 / pr.fps)
        or abs(float(v["duration"]) - pr.duration) > 0.001
    ):
        raise RuntimeError("Media duration differs from EDL")
    if abs(float(a["start_time"]) - float(v["start_time"])) > 0.001:
        raise RuntimeError("Start offset")
    sp.run(FF + ["-i", dst, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
    report = dict(
        status="DECODED",
        video=v,
        audio=a,
        sha256=checksum(dst),
        config=checksum(pr.config),
        source=pr.sig,
        count=pr.total,
        delivery=dst.name,
        seconds=pr.duration,
        listening="NEEDS_LISTEN",
    )
    if lossless:

        def digest(file, stream):
            args = (
                ["-map", "0:v:0", "-pix_fmt", "yuv420p10le"]
                if stream == "v"
                else ["-map", "0:a:0", "-c:a", "pcm_s24le"]
            )
            return sp.check_output(
                FF + ["-i", file] + args + ["-f", "hash", "-hash", "sha256", "-"], text=True
            ).strip()

        if digest(dst, "v") != (pr.out / "samples.sha256").read_text().strip() or digest(
            dst, "a"
        ) != digest(pr.out / "mix.wav", "a"):
            raise RuntimeError("Lossless verification failed")
        report["sample_equality"] = "PASS"
    return report


def settings(p, w, output, lossless=False, preview=False):
    vf = "scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_inp,setsar=1,format=yuv420p10le"
    args = FF + [
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb48le",
        "-video_size",
        f"{p.output_width(w)}x{w * 16 // 9}",
        "-framerate",
        str(p.rate),
        "-i",
        "pipe:0",
        "-i",
        p.out / "mix.wav",
    ]
    if lossless:
        args += [
            "-filter_complex_threads",
            "3",
            "-filter_complex",
            "[0:v]" + vf + ",split=2[v][check]",
            "-map",
            "[v]",
        ]
    else:
        args += ["-filter_threads", "3", "-vf", vf, "-map", "0:v:0"]
    args += [
        "-map",
        "1:a:0",
        "-c:v",
        "libx265",
        "-pix_fmt",
        "yuv420p10le",
        "-preset",
        "ultrafast" if lossless or preview else "fast",
    ]
    params = "log-level=error:pools=4:frame-threads=2:open-gop=0:keyint=60:repeat-headers=0"
    if lossless:
        args += ["-c:a", "pcm_s24le", "-x265-params", params + ":lossless=1:no-sao=1:bframes=0"]
    else:
        args += [
            "-crf",
            "16" if preview else "12",
            "-x265-params",
            params + ":aq-mode=3:aq-strength=0.8:high-tier=1:vbv-maxrate=90000:vbv-bufsize=110000",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
        ]
    args += [
        "-metadata",
        "title=" + p.data["name"],
        "-metadata",
        "artist=01fish",
        "-tag:v",
        "hvc1",
        "-video_track_timescale",
        str(p.rate.numerator * max(1, 30000 // p.rate.numerator)),
        "-color_range",
        "tv",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-bsf:v",
        "hevc_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
        "-movflags",
        "+faststart+write_colr",
        output,
    ]
    if lossless:
        args += [
            "-map",
            "[check]",
            "-pix_fmt",
            "yuv420p10le",
            "-f",
            "hash",
            "-hash",
            "sha256",
            p.out / "samples.sha256",
        ]
    return args


def render(pr, shots, caps, dest, width, lossless=False, preview=False):
    if not preview and width != pr.w:
        raise ValueError("Delivery must match native resolution")
    target = pr.out / dest
    if target.exists():
        raise FileExistsError(f"Choose a fresh out folder. Existing version preserved at {target}")
    temp = target.with_name(".building-" + target.name)
    d = choose(pr, shots, caps, width)
    tm = time.monotonic()
    checks = []
    count = 0
    used.clear()
    print("START", pr.output_width(width), pr.total, pr.rate, flush=True)
    process = sp.Popen(settings(pr, width, temp, lossless, preview), stdin=sp.PIPE)
    try:
        for cut in pr.timeline:
            first, last = cut["src_in"], cut["src_out"]
            with pr.frames(first, last - first) as frames:
                for n, raw in enumerate(frames, first):
                    if n in (first, last - 1, (first + last) // 2):
                        checks.append(
                            dict(
                                source=n,
                                output=count,
                                sha256=hashlib.sha256(memoryview(raw).cast("B")).hexdigest(),
                            )
                        )
                    if count != cut["out_in"] + n - first:
                        raise RuntimeError("Frame index drift")
                    img = d.render(raw, n, cut, count)
                    if img.dtype != np.uint16 or img.shape != (
                        width * 16 // 9,
                        pr.output_width(width),
                        3,
                    ):
                        raise ValueError("Video frame format")
                    process.stdin.write(memoryview(np.ascontiguousarray(img)).cast("B"))
                    count += 1
                    if count % 40 == 0 or n == last - 1:
                        free = shutil.disk_usage(pr.out).free
                        print(
                            "FRAME",
                            count,
                            "/",
                            pr.total,
                            "cut",
                            cut["index"],
                            "elapsed",
                            round(time.monotonic() - tm, 1),
                            "MB free",
                            round(free / 1e6),
                            flush=True,
                        )
                        if free < max(
                            550_000_000, int(os.environ.get("FISH_RESERVE_BYTES", 550_000_000))
                        ):
                            raise OSError("Low space. Stop before filling disk.")
            check_font()
        process.stdin.close()
        if process.wait() or count != pr.total:
            raise RuntimeError("Encoder failed")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    dump(pr.out / (dest + ".source.json"), checks)
    report = audit(pr, temp, width, lossless)
    report.update(
        delivery=target.name, glyph_count=len(used), missing=[], elapsed=round(time.monotonic() - tm, 1)
    )
    temp.replace(target)
    dump(pr.out / (dest + ".json"), report)
    print("DONE", target, report["elapsed"], report["sha256"], flush=True)


def audit_cover(p, master=None):
    """Check actual PNG size, not its filename or the low-resolution JPEG proof."""
    path = p.out / "covers/B-3x4.png"
    if not p.is34 or not path.exists():
        if master is not None and p.is34 and "poster" in p.data:
            raise FileNotFoundError("Cover missing. Run covers to complete the 3:4 delivery.")
        return
    with I.open(path) as pic:
        w, h = pic.size
        pic.verify()
    if w * 4 != h * 3 or (w, h) != (2304, 3072):
        raise RuntimeError("Expected a full-resolution upright 3:4 PNG cover")
    result = dict(
        aspect="3:4",
        poster=path.name,
        width=w,
        height=h,
        sha256=checksum(path),
        config=checksum(p.config),
    )
    stamp = p.out / "covers/B-3x4.json"
    if master is not None:
        vid = master["video"]
        if vid["width"] * h != vid["height"] * w:
            raise RuntimeError("Poster and final video have different ratios")
        if stamp.is_file() and json.loads(stamp.read_text()) != result:
            raise RuntimeError("Poster or edit plan changed. Recheck the selected cover.")
        dump(
            p.out / "verified-pair.json",
            dict(cover=result, movie=master["sha256"], resolution=[vid["width"], vid["height"]]),
        )
    else:
        dump(stamp, result)
    print("COVER OK", w, h, "3:4", flush=True)


def poster_set(pr, shots, caps):
    if "poster" not in pr.data:
        raise ValueError("Choose a sharp camera timestamp in poster")
    n = round(pr.data["poster"] * pr.fps)
    p = Portrait(pr, n, pr.still(n), {"src_in": n, "src_out": n + 1}, W, pr.data.get("beauty"))
    cfg = pr.data
    director = Director(pr, shots, caps, W)
    items = director.items
    note = cfg.get("note", "")
    model, hook, column = cfg["cover"]
    out = pr.out / "covers"
    out.mkdir(exist_ok=True)

    def write(name, im):
        if not cv.imwrite(
            str(out / (name + ".png")),
            cv.cvtColor(im, cv.COLOR_RGB2BGR),
            [cv.IMWRITE_PNG_COMPRESSION, 4],
        ):
            raise IOError("PNG encode failed")
        j = img8(im)
        j.thumbnail((720, 800), I.Resampling.LANCZOS)
        j.save(out / (name + ".jpg"), quality=95)

    if pr.is34:
        from portrait34 import poster

        poster(p, cfg, items)
        check_font()
        write("B-3x4", p.im)
        audit_cover(pr)
        return
    matte = p.mask.copy()
    # Close a truncated shoulder with a smooth die-cut arc, retaining face and hair geometry.
    dx = np.minimum(np.arange(W), np.arange(W)[::-1])
    top = 1460 + 964 * np.maximum(0, 1 - dx / 368) ** 2
    curve = np.clip((np.arange(H)[:, None] - top[None, :]) * 210 + 125, 0, 255).astype("uint8")
    # Start outside the hair and widen gently towards the lower edge.
    curve[:, :W] = np.where(dx[None, :] > 324, 255, curve)
    curve[:1530, :] = 255
    for h in [2304, 3072]:
        p.mask = np.minimum(matte, curve) if h == 2304 else matte
        p.im = img16(mood(W, h, 2))
        p.overlay(head(*cfg["cover"]))
        fan(p, items, 0, static=True)
        p.place(
            cfg.get("poster_y", 655) if h == 2304 else cfg.get("poster_9_y", 572),
            13,
            cfg.get("poster_scale", 0.754) if h == 2304 else cfg.get("poster_9_scale", 1),
        )
        p.overlay(raylayer(0, True), 0, 1221)
        plt = rgba(W, 594)
        if h == 2304:
            centered(plt, scrap(1900, 318, 139, yellow), 864, 534, 2.8)
            centered(plt, scrap(1900, 275, 128, ink), 864, 568, 1.5)
            p.overlay(plt, 0, 1800)
        elif note:
            centered(plt, scrap(1920, 507, 75, yellow), 864, 410, 3)
            centered(plt, scrap(1920, 495, 36, ink), 864, 452, 2)
            label(D.Draw(plt), 864, 391, note, size_for(note, 105, 1504), white)
            p.overlay(plt, 0, 2478)
        write("B-3x4" if h == 2304 else "B-9x16", p.im)
    z = mood(H, W, 2).convert("RGBA")
    d = D.Draw(z)
    signature(z)
    label(d, 1685, 110, column, 53, cream, "rm")
    d.line((378, 105, 1212, 105), fill="#67937E", width=4)
    centered(z, fittext(model, 1520, 288, yellow, 4), 858, 459, -1)
    tag = scrap(1770, 562, 42, cream).copy()
    centered(tag, fittext(hook, 1521, 368, ink, 4), 890, 276)
    centered(z, tag, 897, 978, 3.1)
    stroke(d, 753, 1291, 761, yellow)
    if note:
        label(d, 172, 1440, note, size_for(note, 87, 1379), white, "lm")
    for j, (x, y, angle) in enumerate([(2025, 532, 16), (2395, 362, 0), (2779, 538, -17)]):
        centered(z, polaroid(items[j][0], "", 494, 572), x, y, angle)
    p.mask = np.minimum(matte, curve)
    p.im = img16(z.convert("RGB"))
    p.place(cfg.get("poster_16_y", -28), 12, cfg.get("poster_16_scale", 0.79), 805)
    layer = rgba(H, W)
    d = D.Draw(layer)
    star(d, 1814, 960, 69, yellow)
    rays(d, 2885, 897, -0.36, 1, white)
    centered(layer, scrap(1758, 296, 34, yellow), 2402, 1760, 1.4)
    centered(layer, scrap(1748, 282, 61, ink), 2424, 1810, 1.2)
    over(p.im, layer)
    check_font()
    write("B-16x9", p.im)


def main():
    from sound import mix
    from sync import check_camera

    cli = argparse.ArgumentParser(
        description="01fish camera-synchronous journal effects • portrait 3:4 or 9:16 • SDR Rec.709",
        epilog="Optional speech recognition: ./fish transcribe --help. See README.md for first-run examples.",
    )
    cli.add_argument(
        "mode",
        choices=[
            "init",
            "finish",
            "demo",
            "study",
            "board",
            "check",
            "prepare",
            "mix",
            "stills",
            "covers",
            "preview",
            "render",
            "lossless",
            "verify",
        ],
    )
    cli.add_argument(
        "path", help="cut.json, a work folder for init, or an empty directory for demo/study"
    )
    cli.add_argument("--shots", type=int, nargs="+", help="1-based selection for stills only")
    cli.add_argument("--source", help="camera file for init")
    cli.add_argument("--archive", action="store_true", help="also render the lossless MOV in finish")
    cli.add_argument(
        "--apple", action="store_true", help="additional AVFoundation decode for finish or verify on Mac"
    )
    args = cli.parse_args()
    if args.mode == "init":
        from release import init_plan

        if not args.source:
            cli.error("init needs --source FILE")
        init_plan(args.path, args.source)
        return
    if (
        args.source
        or args.archive
        and args.mode != "finish"
        or args.apple
        and args.mode not in ("finish", "verify")
        or args.shots
        and args.mode != "stills"
    ):
        cli.error(
            "use --source with init, --archive with finish, --apple with finish or verify, --shots with stills"
        )

    if args.mode in ("demo", "study"):
        from demo import make

        p = make(args.path, "layouts.json" if args.mode == "study" else "example.json")
    else:
        p = Project(args.path)
    shots, caps = plan(p)
    print(
        "EDL",
        len(p.timeline),
        "cuts",
        len(shots),
        "shots",
        p.canvas_w,
        p.h,
        str(p.rate),
        round(p.duration, 3),
        flush=True,
    )
    if args.mode == "check":
        from sound import music_path

        music_path(p)
        return
    if args.mode == "board":
        from board import produce

        produce(p, shots, caps)
        return
    from release import release_report
    from sound import music_path

    masters = [p.out / n for n in ("master.mp4", "master.mov") if (p.out / n).is_file()]
    if args.mode == "verify":
        if not masters:
            raise FileNotFoundError("Render a master before verification.")
        for ref in masters:
            doc = json.loads((p.out / (ref.name + ".json")).read_text())
            if (
                doc["sha256"] != checksum(ref)
                or doc["config"] != checksum(p.config)
                or doc["source"] != p.sig
            ):
                raise ValueError(
                    "Source, cut list or movie changed since rendering. Use a fresh version."
                )
            audit(p, ref, p.w, ref.suffix == ".mov")
            check_camera(p, ref.name)
        audit_cover(p, json.loads((p.out / (masters[0].name + ".json")).read_text()))
        release_report(p, masters, args.apple)
        return
    full = args.mode == "finish"
    if full and "poster" not in p.data:
        raise ValueError("Set poster to a clear timestamp in the camera source.")
    jobs = {
        "preview": ["preview.mp4"],
        "demo": ["master.mp4"],
        "study": ["master.mp4"],
        "render": ["master.mp4"],
        "lossless": ["master.mov"],
        "finish": ["master.mp4"] + (["master.mov"] if args.archive else []),
    }
    movies = [p.out / name for name in jobs.get(args.mode, [])]
    if any(file.exists() for file in movies):
        raise FileExistsError("Use a fresh out folder to preserve the earlier version.")
    manifest = p.out / "inputs.json"
    backing = music_path(p)
    entry = {"source": p.sig, "config": checksum(p.config)}
    if backing:
        entry["backing"] = checksum(backing)
    if masters:
        if not manifest.exists() or json.loads(manifest.read_text()) != entry:
            raise ValueError("Cut or music changed since master. Choose a fresh output folder.")
        if args.mode in ("mix", "stills", "preview"):
            raise ValueError("Choose a fresh output folder for experiments after export.")
    if args.mode != "mix":
        p.prepare()
    if args.mode == "prepare":
        return
    if not masters:
        save(p, shots, caps)
        mix(p, shots)
        dump(manifest, entry)
    if args.mode == "mix":
        return
    if args.mode in ("covers", "demo", "study", "finish"):
        poster_set(p, shots, caps)
    if args.mode in ("stills", "demo", "study", "finish"):
        sample(p, shots, caps, min(p.w, 540), args.shots)
    if movies:
        from board import produce

        for file in movies:
            preview = file.name == "preview.mp4"
            width = min(540, p.w) if preview else p.w
            render(p, shots, caps, file.name, width, file.suffix == ".mov", preview)
            check_camera(p, file.name)
        produce(p, shots, caps)
        if full or args.mode in ("demo", "study"):
            doc = json.loads((p.out / (movies[0].name + ".json")).read_text())
            audit_cover(p, doc)
            release_report(p, movies, args.apple)


if __name__ == "__main__":
    main()
