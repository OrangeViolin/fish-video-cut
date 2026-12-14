"""CFR cut list. Audio, masks and full-resolution RGB use the same source frame numbers."""

import hashlib
import json
import shutil
import subprocess as sp
import sys
import tempfile
from contextlib import contextmanager
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FONT = ROOT / "scripts" / "subs" / "fonts" / "SmileySans-Oblique.ttf"
ASSETS = ROOT / "assets" / "journal-fx"
SR = 48000
FF = ["ffmpeg", "-v", "error", "-xerror", "-nostdin"]


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def probe(path):
    return json.loads(
        sp.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path])
    )


def checksum(path):
    with open(path, "rb") as fio:
        return hashlib.file_digest(fio, "sha256").hexdigest()


def clock(t):
    n = round(t * 1000)
    return f"{n // 3600000:02d}:{n // 60000 % 60:02d}:{n // 1000 % 60:02d},{n % 1000:03d}"


class Project:
    def __init__(self, config):
        self.config = Path(config).resolve()
        self.base = self.config.parent
        self.data = json.loads(self.config.read_text())
        d = self.data
        self.src = (self.base / d["source"]).resolve(strict=True)
        if self.src.is_relative_to(ROOT):
            raise ValueError("Use a project outside this public repository")
        self.meta = probe(self.src)
        self.v = v = next(
            s
            for s in self.meta["streams"]
            if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]
        )
        self.a = a = next((s for s in self.meta["streams"] if s["codec_type"] == "audio"), None)
        self.w, self.h = v["width"], v["height"]
        if (
            self.w * 16 != self.h * 9
            or self.w % 2
            or self.h % 2
            or any(x.get("rotation") for x in v.get("side_data_list", []))
        ):
            raise ValueError(
                "Expected upright even 9:16 input. Prepare a full-resolution portrait mezzanine first."
            )
        if any(
            v.get(k, "unknown") not in ("bt709", "unknown", "unspecified")
            for k in ("color_space", "color_transfer", "color_primaries")
        ):
            raise ValueError("Set a deliberate colour transform before using this SDR Rec.709 preset.")
        if v.get("color_range") not in ("tv", "unknown", None):
            raise ValueError("Explicitly convert full range to limited Rec.709 before compositing.")
        self.rate = Fraction(v["avg_frame_rate"])
        self.fps = float(self.rate)
        if not 1 <= self.fps <= 120 or abs(self.fps - float(Fraction(v["r_frame_rate"]))) > 0.0001:
            raise ValueError("The cut list requires a constant frame rate.")
        if a and abs(float(v.get("start_time", 0)) - float(a.get("start_time", 0))) > 0.5 / self.fps:
            raise ValueError("Correct audio/video PTS offset first.")
        self.maxn = (
            int(v["nb_frames"])
            if v.get("nb_frames")
            else round(float(v.get("duration") or self.meta["format"]["duration"]) * self.fps)
        )
        # Keep the intent of older, already rendered projects whose cut list had no aspect key.
        self.aspect = d.get("aspect", "3:4")
        if "aspect" not in d:
            archive = (self.base / d.get("out", "build")).resolve()
            for name in ("master.mp4.json", "master.mov.json", "preview.mp4.json"):
                sidecar = archive / name
                if sidecar.is_file():
                    prior = json.loads(sidecar.read_text())
                    v0 = prior.get("video", {})
                    if (
                        prior.get("config") == checksum(self.config)
                        and v0.get("width", 0) * 16 == v0.get("height", 1) * 9
                    ):
                        self.aspect = "9:16"
                        break
        if self.aspect not in ("9:16", "3:4"):
            raise ValueError("Supported canvas ratios are 9:16 and 3:4")
        self.is34 = self.aspect == "3:4"
        self.canvas_w = self.output_width(self.w)
        if "poster" in d and not 0 <= round(d["poster"] * self.fps) < self.maxn:
            raise ValueError("Poster timestamp is outside the source")
        self.sig = checksum(self.src)
        self.out = (self.base / d.get("out", "build")).resolve()
        if self.out.is_relative_to(ROOT):
            raise ValueError("Keep private inputs and renders outside the skill.")
        self.out.mkdir(exist_ok=True, parents=True)
        self.cache = self.out / "track" / self.sig[:16]
        self.timeline = []
        self.total = 0
        for j, incoming in enumerate(d["cuts"]):
            c = incoming.copy()
            start, end = [round(float(u) * self.fps) for u in c["range"]]
            if not 0 <= start < end <= self.maxn:
                raise ValueError(f"Invalid source interval {j + 1}")
            c.update(
                index=j + 1,
                src_in=start,
                src_out=end,
                out_in=self.total,
                out_out=self.total + end - start,
            )
            self.total = c["out_out"]
            self.timeline.append(c)
        if not self.total:
            raise ValueError("No footage selected.")
        self.duration = self.total / self.fps

    def output_width(self, camera_width):
        return camera_width * 4 // 3 if self.is34 else camera_width

    def sample(self, frame):
        return round(frame * SR / self.rate)

    def reader(self, start, count):
        # Seek one eighth of a frame early. The first presentation timestamp after the
        # seek is the requested source frame. No fps conversion or motion interpolation.
        if not (0 <= start < start + count <= self.maxn):
            raise ValueError("Requested frames outside source")
        return FF + [
            "-ss",
            f"{max(0, (start - 0.125) / self.fps):.9f}",
            "-threads",
            "4",
            "-i",
            self.src,
            "-map",
            f"0:{self.v['index']}",
            "-an",
            "-frames:v",
            str(count),
            "-fps_mode",
            "passthrough",
        ]

    @contextmanager
    def frames(self, start, count):
        vf = "scale=in_color_matrix=bt709:in_range=tv:out_range=full:flags=lanczos+accurate_rnd+full_chroma_int,format=rgb48le"
        proc = sp.Popen(
            self.reader(start, count) + ["-vf", vf, "-f", "rawvideo", "pipe:1"], stdout=sp.PIPE
        )

        def stream():
            for i in range(count):
                buf = proc.stdout.read(self.w * self.h * 6)
                if len(buf) != self.w * self.h * 6:
                    raise EOFError(f"Short video at {start + i}")
                yield np.frombuffer(buf, np.uint16).reshape(self.h, self.w, 3)

        try:
            yield stream()
            proc.stdout.close()
            if proc.wait():
                raise RuntimeError("Video decoding failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

    def still(self, k):
        with self.frames(k, 1) as frames:
            return next(frames)

    def mask(self, i):
        return self.cache / f"{i:07d}.png"

    @lru_cache(maxsize=128)
    def points(self, i):
        return json.loads(self.mask(i).with_suffix(".json").read_text())

    def prepare(self, pad=0):
        d = self.cache
        d.mkdir(exist_ok=True, parents=True)
        src = HERE / "track.swift"
        exe = d.parent / ("vision-" + checksum(src)[:12])
        required = set()
        for c in self.timeline:
            required.update(range(max(0, c["src_in"] - pad), min(self.maxn, c["src_out"] + pad)))
        if "poster" in self.data:
            required.add(round(self.data["poster"] * self.fps))
        missing = sorted(
            i
            for i in required
            if not (self.mask(i).is_file() and self.mask(i).with_suffix(".json").is_file())
        )
        if not missing:
            return
        if not exe.exists():
            if not shutil.which("swiftc"):
                raise RuntimeError("Provide masks and tracks or use macOS Vision.")
            sp.run(["swiftc", "-O", src, "-o", exe], check=True)
        batches = []
        for i in missing:
            if batches and i == batches[-1][-1] + 1 and len(batches[-1]) < 75:
                batches[-1].append(i)
            else:
                batches.append([i])
        for j, batch in enumerate(batches, 1):
            with tempfile.TemporaryDirectory(dir=d) as temp:
                path = Path(temp)
                width = min(self.w, 648)
                sp.run(
                    self.reader(batch[0], len(batch))
                    + [
                        "-vf",
                        f"scale={width}:-2:flags=lanczos:in_color_matrix=bt709,setsar=1",
                        "-pix_fmt",
                        "rgb24",
                        "-start_number",
                        str(batch[0]),
                        path / "%07d.png",
                    ],
                    check=True,
                )
                if len(list(path.glob("*.png"))) != len(batch):
                    raise EOFError("Vision proxy was truncated")
                sp.run([exe, path, d], check=True)
                print("VISION", j, "/", len(batches), batch[0], batch[-1], flush=True)
        if not all(
            self.mask(i).exists() and self.mask(i).with_suffix(".json").exists() for i in required
        ):
            raise RuntimeError("Incomplete Vision output")


if __name__ == "__main__":
    p = Project(sys.argv[1])
    p.prepare(int(sys.argv[2]) if len(sys.argv) > 2 else 0)
