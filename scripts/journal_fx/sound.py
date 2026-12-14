"""Original synchronous sound, procedural stereo Foley, voice-priority mixing."""

import math
import os
from pathlib import Path
import subprocess as sp

import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, resample_poly, sosfilt

from media import FF, SR, dump

s = SR
r = np.random.default_rng(613)


def t(d):
    return np.arange(round(s * d)) / s


def band(x, lo, hi):
    return sosfilt(butter(3, [lo, hi], fs=s, btype="bandpass", output="sos"), x)


def noise(x, lo, hi):
    return band(r.standard_normal(len(x)), lo, hi)


def shuffle(d=0.2, pitch=1):
    x = t(d)
    u = x / d
    return (
        noise(x, 210 * pitch, 1250 * pitch) * 0.82 + noise(x, 1300 * pitch, 5120 * pitch) * u * 0.30
    ) * np.sin(np.pi * u) ** 2.4


def snap(k=1):
    x = t(0.121)
    v = noise(x, 950, 5900) * np.exp(-175 * x) * 0.55
    for f, g in [(410, 1.0), (1125, 0.42), (2450, 0.21)]:
        v += np.sin(2 * np.pi * f * k * x) * np.exp(-(90 + f * 0.02) * x) * g
    return v


def bell(hz, d=0.32):
    x = t(d)
    return sum(
        np.sin(2 * np.pi * x * hz * h) * np.exp(-x * rate) * g
        for h, g, rate in [(1, 0.78, 14), (2.014, 0.24, 22), (3.878, 0.09, 32)]
    ) * (1 - np.exp(-700 * x))


def sketch():
    x = t(0.46)
    a = noise(x, 1450, 6950)
    u = x / x[-1]
    rub = (0.3 + 0.7 * np.sin(2 * np.pi * 4.4 * x) ** 4) * np.sin(u * np.pi) ** 0.58
    return rub * (
        a * (1 + 0.27 * np.sin(211 * x)) + 0.19 * np.sin(2 * np.pi * (2540 * x + 74 * np.sin(11 * x)))
    )


def rip(d):
    x = t(d)
    n = len(x)
    out = np.zeros(n)
    k = 0
    while k < n - 150:
        ln = min(n - k, r.integers(90, 450))
        out[k : k + ln] += (
            np.exp(-np.arange(ln) / r.uniform(25, 175))
            * noise(x[:ln], 750, r.uniform(3000, 9200))
            * r.uniform(0.4, 1)
        )
        k += r.integers(48, 310)
    return (out + 0.16 * noise(x, 120, 1000)) * np.sin(np.pi * x / d) ** 0.62


def pop(hz, d=0.132):
    x = t(d)
    return (
        np.sin(2 * np.pi * hz * (x - 0.0038 * np.sin(42 * x))) * np.exp(-39 * x) * (1 - np.exp(-970 * x))
    )


def db(x):
    return round(float(10 * np.log10(np.mean(x * x) + 1e-16)), 3)


def rms(x):
    return np.sqrt((x * x).mean())


def extract(p):
    if p.a is None:
        raise ValueError("The original voice workflow requires an audio stream")
    args = FF + [
        "-i",
        p.src,
        "-map",
        f"0:{p.a['index']}",
        "-ac",
        "2",
        "-ar",
        str(s),
        "-f",
        "f32le",
        "pipe:1",
    ]
    x = np.frombuffer(sp.check_output(args), np.float32).reshape(-1, 2)
    v = np.empty((p.sample(p.total), 2), np.float64)
    idx = []
    for j, c in enumerate(p.timeline):
        a, b = p.sample(c["out_in"]), p.sample(c["out_out"])
        first = p.sample(c["src_in"])
        last = first + (b - a)
        if last > len(x):
            raise ValueError(f"Audio ends early at cut {j + 1}")
        chunk = v[a:b]
        chunk[:] = x[first:last]
        ramp = min(len(chunk) // 3, round(s * 0.004))
        if j == 0 or p.timeline[j - 1]["src_out"] != c["src_in"]:
            chunk[:ramp] *= np.sin(np.linspace(0, np.pi / 2, ramp))[:, None] ** 2
        if j == len(p.timeline) - 1 or p.timeline[j + 1]["src_in"] != c["src_out"]:
            chunk[-ramp:] *= np.cos(np.linspace(0, np.pi / 2, ramp))[:, None] ** 2
        if not np.array_equal(chunk[ramp:-ramp], x[first + ramp : last - ramp]):
            raise ValueError("Audio sample mismatch")
        idx.append(
            dict(
                cut=j + 1,
                source_frames=[c["src_in"], c["src_out"]],
                output_frames=[c["out_in"], c["out_out"]],
                source_samples=[first, last],
                output_samples=[a, b],
                interior_equal_before_gain=True,
                drift_samples=last - p.sample(c["src_out"]),
            )
        )
    gain = min(1.0, 0.875 / max(abs(v).max(), 0.00001))
    return v * gain, gain, idx


def music_path(p):
    """Explicit project file, or a user-managed local default. Never bundle voice or licensed music."""
    value = p.data.get("music", False)
    if value is False or value is None:
        return None
    if value is True:
        value = os.environ.get("FISH_VIDEO_MUSIC") or "~/.config/fish-video-cut/music.wav"
    if not isinstance(value, str) or not value or "://" in value:
        raise ValueError("music must be false, true (local default), or a local audio path")
    path = (p.base / Path(value).expanduser()).resolve()
    if not path.is_file():
        raise FileNotFoundError(
            "No local music. Set music to false, a local path, or set FISH_VIDEO_MUSIC."
        )
    return path


def bed(p, voice):
    path = music_path(p)
    if path is None:
        return np.zeros_like(voice)
    with sf.SoundFile(path) as src:
        mr = src.samplerate
        default_start = 2 if p.data.get("music") is True and len(src) >= mr * 5 else 0
        offset = round(float(p.data.get("music_start", default_start)) * mr)
        if offset < 0 or offset >= len(src):
            raise ValueError("music_start must fall inside the selected track")
        src.seek(offset)
        music = src.read(45 * mr, always_2d=True)
    if music.shape[1] == 1:
        music = np.repeat(music, 2, axis=1)
    m = resample_poly(music[:, :2], s, mr, axis=0)
    if len(m) < s // 4 or not np.isfinite(m).all() or rms(m) < 1e-8:
        raise ValueError("Use a non-silent music excerpt at least 0.25 seconds long")
    b = m.copy()
    cross = min(round(s * 1.5), len(m) // 3)
    while len(b) < len(voice):
        blend = np.linspace(0, 1, cross)[:, None]
        b = np.concatenate([b[:-cross], b[-cross:] * (1 - blend) + m[:cross] * blend, m[cross:]])
    b = b[: len(voice)].copy()
    b *= rms(voice) * 0.28 / max(rms(b), 1e-8)
    env = np.sqrt(np.maximum(0, uniform_filter1d(np.mean(voice * voice, axis=1), size=round(s * 0.12))))
    b *= 1 - 0.48 * uniform_filter1d(np.clip((env - 0.012) / 0.06, 0, 1), size=round(s * 0.18))[:, None]
    fade = min(len(b), round(0.35 * s))
    b[:fade] *= np.linspace(0, 1, fade)[:, None]
    fade = min(len(b), round(1.4 * s))
    b[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return b


def foley(p, shots, voice):
    global r
    r = np.random.default_rng(613)
    fx = np.zeros_like(voice)
    cues = []

    def add(at, y, dbfs, desc, pan=0, glide=0):
        a = round(at * s)
        z = min(len(fx), a + len(y))
        if a < 0 or z - a < 12 or not p.data.get("sfx", True):
            return
        y = y[: z - a].copy()
        n = min(len(y) // 3, round(0.003 * s))
        y[:n] *= np.linspace(0, 1, n) ** 2
        y[-n:] *= np.linspace(1, 0, n) ** 2
        y *= 10 ** (dbfs / 20) / max(abs(y).max(), 1e-8)
        amp = np.clip(pan + glide * np.linspace(-1, 1, len(y)), -0.8, 0.8)
        fx[a:z] += np.stack((y * np.sqrt(1 - amp), y * np.sqrt(1 + amp)), axis=1)
        cues.append(dict(at=round(at, 4), fx=desc, seconds=round(len(y) / s, 4), peak_dbfs=dbfs))

    for c in shots:
        u = c["start"]
        kind = c["fx"]
        beats = c.get("beats", [])
        if not c.get("sfx", True):
            continue
        if kind == "breakout":
            add(u + 0.025, shuffle(0.22, 0.84), -25, "越框")
            if c.get("tag"):
                add(u + 0.35, snap(0.87), -26, "题签")
        if kind == "tutorial" and "focus" in c:
            at = u + c.get("at", 0.4)
            add(at + 0.146, snap(1.1), -25, "标记")
        if kind in ("quad", "phone", "contrast"):
            for j, b in enumerate(beats):
                if kind == "phone":
                    add(u + b, shuffle(0.195, 0.90 + 0.04 * j), -27, "换屏", glide=0.3)
                else:
                    add(u + b, pop([392, 523, 659, 784][j]), -26, "对比落点", -0.18 + 0.12 * j)
        if kind == "collage":
            add(u + 0.258, rip(0.23), -25, "手帐掀开", glide=0.28)
        if kind == "cover":
            add(u + 0.035, shuffle(0.28, 0.82), -23, "扇形展开", glide=0.47)
            add(u + 0.42, snap(0.92), -25, "纸片落位")
            if "split" in c:
                add(u + c["split"], shuffle(0.22, 0.88), -24, "手帐滑出", glide=0.45)
                add(u + c["at"], bell(1046.5, 0.21), -31, "专名点亮")
                add(c["stop"] - 0.48, snap(1.12), -24, "剪刀")
        if "specs" in c:
            add(u + c["specs"][0], sketch(), -29, "铅笔双线", glide=0.45)
            add(u + c["specs"][0] + 0.45, bell(1568, 0.19), -31, "镜角星光", 0.3)
        if kind == "scene":
            add(
                u,
                shuffle(0.17, 0.87 + c["item"] * 0.08),
                -24,
                "切换场景",
                glide=0.42 * (-1) ** c["item"],
            )
            if c["item"] == 2:
                add(u + 0.13, bell(1046), -28, "冰晶", -0.25)
                add(u + 0.23, bell(1568), -30, "余音", 0.28)
        if kind in ("wheel", "pages"):
            for i, beat in enumerate(beats):
                add(
                    u + max(0, beat - 0.13),
                    shuffle(0.20, 0.90 + i * 0.05),
                    -25,
                    "滚轮" if kind == "wheel" else "翻页",
                    glide=0.45 * (-1) ** i,
                )
                if kind == "wheel":
                    add(u + beat + 0.06, snap(0.88 + i * 0.13), -24, "卡扣", -0.22 + i * 0.19)
        if kind == "jump":
            for i, beat in enumerate(beats[:: max(1, math.ceil(len(beats) / 3))]):
                add(u + beat, pop([392, 523.25, 659.26][i]), -27, "跳字", -0.19 + 0.18 * i)
        if kind == "orbit":
            add(u + 0.01, shuffle(0.48, 0.9), -24, "环绕", glide=0.72)
            add((c["stop"] + u) / 2, bell(1318, 0.25), -30, "轨迹亮点", 0.35)
        if kind == "paper":
            for i, beat in enumerate(beats):
                add(u + beat, rip(0.326), -22, "撕纸", glide=0.45 * (-1) ** i)
        if kind == "behind":
            v = u + c.get("at", 0)
            add(v, shuffle(0.22, 0.7), -23, "背字升起", glide=-0.3)
            add(v + 0.20, pop(164.81, 0.18) + 0.47 * shuffle(0.18, 0.60), -21, "重点落位")
        if kind == "info":
            if c.get("small"):
                add(u, shuffle(0.27, 0.85), -26, "卡片换入", glide=0.24)
            else:
                add(u, shuffle(0.43, 0.74), -22, "人像下移", glide=0.2)
            for j, b in enumerate(beats):
                add(
                    u + b,
                    bell([783.99, 1046.5, 1318.51, 1568, 1318.51, 1568][j]),
                    -25 + 0.4 * (j % 3),
                    "信息图点亮",
                    -0.24 + 0.24 * (j % 3),
                )
                add(u + b, snap(0.68 + 0.085 * j), -28, "按下", -0.24 + 0.24 * (j % 3))
        if kind == "loop":
            add(u, shuffle(0.21, 0.92), -25, "回到全屏", glide=-0.33)
            if "second" in c:
                add(u + c["at"], snap(0.75), -26, "标题落位")
        if kind == "team":
            for j in range(3):
                add(u + 0.47 + 0.14 * j, pop(445 + j * 130), -29, "分工连线", -0.27 + 0.27 * j)
    for cue in p.data.get("cues", []):
        at, what, level = cue
        if not 0 <= at < p.duration or not -60 <= level <= -12:
            raise ValueError("Invalid manual cue")
        add(
            at,
            {
                "bell": lambda: bell(1318),
                "rip": lambda: rip(0.3),
                "snap": snap,
                "pop": lambda: pop(440),
                "swipe": shuffle,
                "pencil": sketch,
            }[what](),
            level,
            what,
        )
    env = np.sqrt(np.maximum(0, uniform_filter1d(np.mean(voice * voice, axis=1), size=round(0.075 * s))))
    fx *= 1 - 0.30 * uniform_filter1d(np.clip((env - 0.02) / 0.13, 0, 1), size=round(0.075 * s))[:, None]
    if rms(fx) > 1e-8:
        fx *= min(2.0, max(0.001, rms(voice)) / rms(fx) * 10 ** (p.data.get("foley_db", -25) / 20))
    return fx, sorted(cues, key=lambda item: item["at"])


def mix(p, shots):
    voice, gain, edl = extract(p)
    if rms(voice) < 0.00001:
        raise ValueError("Silent input, check the camera audio track")
    music = bed(p, voice)
    fx, cues = foley(p, shots, voice)
    ts = np.arange(len(voice)) / s
    for a, b in p.data.get("focus", []):
        if not 0 <= a < b <= p.duration:
            raise ValueError("Invalid spoken-name interval")
        music *= np.interp(ts, [a - 0.20, a, b, b + 0.30], [1, 10 ** (-5 / 20), 10 ** (-5 / 20), 1])[
            :, None
        ]
        fx *= np.interp(ts, [a - 0.15, a, b, b + 0.20], [1, 0.10, 0.10, 1])[:, None]

    def limit(base, add):
        for _ in range(180):
            if abs(base + add).max() <= 0.975:
                return
            add *= 0.95
        raise ArithmeticError("Mix peak exceeds the limit")

    limit(voice, music)
    limit(voice + music, fx)
    mixed = voice + music + fx
    if not np.isfinite(mixed).all() or abs(mixed).max() > 0.98:
        raise ValueError("Invalid mix")
    for name, x in [("dry", voice), ("foley", fx), ("music", music), ("mix", mixed)]:
        # Preserve APFS shared blocks when only the page layout changed between versions.
        import io

        path = p.out / (name + ".wav")
        with io.BytesIO() as wav:
            sf.write(wav, x, s, format="WAV", subtype="PCM_24")
            raw = wav.getvalue()
        if not path.is_file() or path.read_bytes() != raw:
            path.write_bytes(raw)
    summary = dict(
        source_sha256=p.sig,
        rate=s,
        voice="synthetic test tones" if p.data.get("synthetic_demo") else "camera",
        clone=False,
        tempo=1,
        voice_gain=gain,
        video_fps=str(p.rate),
        fade_ms=4,
        channels=2,
        voice_db=db(voice),
        bed_db=db(music),
        foley_db=db(fx),
        mix_peak=float(abs(mixed).max()),
        sample_count=len(mixed),
        cuts=edl,
        cues=cues,
        subjective_review="NEEDS_LISTEN",
    )
    dump(p.out / "mix.json", summary)
    print(
        "ORIGINAL",
        len(edl),
        "cuts",
        len(cues),
        "cues",
        db(voice),
        db(music),
        db(fx),
        round(abs(mixed).max(), 4),
        flush=True,
    )
