"""Re-decode sequentially to independently verify the exact camera frames and samples at each cut."""

import subprocess as sp
import sys

import numpy as np
import soundfile as sf

from media import FF, SR, Project, dump, hashlib, json


def check_camera(p, dest):
    data = json.loads((p.out / "mix.json").read_text())
    if data["source_sha256"] != p.sig:
        raise ValueError("Wrong camera source")
    x = np.frombuffer(
        sp.check_output(
            FF
            + [
                "-i",
                p.src,
                "-map",
                f"0:{p.a['index']}",
                "-ac",
                "2",
                "-ar",
                str(SR),
                "-f",
                "f32le",
                "pipe:1",
            ]
        ),
        np.float32,
    ).reshape(-1, 2)
    dry, s = sf.read(p.out / "dry.wav", always_2d=True)
    if len(x) == 0 or len(dry) != p.sample(p.total) or s != SR:
        raise ValueError("Invalid camera stem")
    proof = []
    idx = []
    for cut in p.timeline:
        a, b = cut["out_in"], cut["out_out"]
        sa, sb = cut["src_in"], cut["src_out"]
        if b - a != sb - sa:
            raise ValueError("Rate change")
        i, j = p.sample(a), p.sample(b)
        u = p.sample(sa)
        n = j - i
        # Compare interior samples. Four-millisecond fades are intentional at discontinuities.
        r = min(n // 3, round(0.004 * SR))
        error = float(
            np.max(
                np.abs(dry[i + r : j - r] - data["voice_gain"] * x[u + r : u + n - r].astype("float64"))
            )
        )
        if error > 1.5 / 2**23 or abs(u + n - p.sample(sb)) > 1:
            raise ValueError((cut["index"], error))
        proof.append(
            dict(cut=cut["index"], peak_error=error, boundary_error_samples=u + n - p.sample(sb))
        )
        idx.extend(sorted(set([sa, sb - 1, (sa + sb) // 2])))
    selected = sorted(set(idx))
    cache = p.out / ("full-source-" + p.sig[:16] + ".json")
    if cache.exists():
        res = json.loads(cache.read_text())
    else:
        res = {}
    if any(str(k) not in res for k in selected):
        expr = "+".join(f"eq(n\\,{k})" for k in selected)
        vf = (
            "select="
            + expr
            + ",scale=in_color_matrix=bt709:in_range=tv:out_range=full:flags=lanczos+accurate_rnd+full_chroma_int,format=rgb48le"
        )
        args = FF + [
            "-threads",
            "3",
            "-i",
            p.src,
            "-map",
            f"0:{p.v['index']}",
            "-vf",
            vf,
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
        proc = sp.Popen(args, stdout=sp.PIPE)
        try:
            for k in selected:
                buf = proc.stdout.read(p.h * p.w * 6)
                if len(buf) != p.h * p.w * 6:
                    raise EOFError(k)
                res[str(k)] = hashlib.sha256(buf).hexdigest()
            if proc.wait():
                raise ValueError("Bad sequential source decoding")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        dump(cache, res)
    report = dict(
        source=p.sig,
        cuts=proof,
        checked_video_frames=len(idx),
        max_sample_error=max(abs(x["boundary_error_samples"]) for x in proof),
    )
    if dest:
        observed = json.loads((p.out / (dest + ".source.json")).read_text())
        if [x["source"] for x in observed] != idx:
            raise ValueError("Wrong frame list")
        bad = [x for x in observed if res[str(x["source"])] != x["sha256"]]
        if bad:
            raise ValueError(f"Seek did not match sequential source frames: {bad[:3]}")
        report.update(
            decoded_reference_match=True,
            method="Camera frames at start, middle and last of each cut. PCM excluding fade edges compared before final mix. No perceptual lip-reading claim.",
        )
        dump(p.out / (dest + ".sync.json"), report)
    print(
        "Audio windows",
        len(proof),
        "frame probes",
        len(idx),
        "checked" if dest else "indexed",
        flush=True,
    )


if __name__ == "__main__":
    check_camera(Project(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else None)
