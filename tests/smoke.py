"""Exercise the public workflows using only generated media, outside the installed skill."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def run(*args, reject=None):
    proc = subprocess.run(
        [str(ROOT / "fish"), *map(str, args)],
        capture_output=bool(reject),
        text=True,
        check=not reject,
    )
    if reject and (proc.returncode == 0 or reject not in proc.stderr):
        raise RuntimeError(f"Expected rejection containing {reject}: {proc.stderr}")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(folder, count, n_movies=1):
    data = json.loads((folder / "delivery.json").read_text(encoding="utf-8"))
    assert data["frames"] == count and data["rate"] == "20"
    assert data["resolution"] == [720, 960]
    assert len(data["movies"]) == n_movies
    for movie in data["movies"]:
        assert digest(folder / movie["file"]) == movie["sha256"]
        assert movie["clips"] == 0
    assert {
        "covers/B-3x4.png",
        "sync.srt",
        "storyboard.html",
        "storyboard.csv",
        "timeline.json",
        "script.md",
    } <= data["files"].keys()
    for file, expected in data["files"].items():
        assert digest(folder / file) == expected
    if n_movies == 2:
        assert data["comparison"]["ssim"]["count"] == count


def main(work):
    for mode, count in (("demo", 525), ("study", 666)):
        project = work / mode
        run(mode, project)
        verify(project / "render", count)
        run("check", project / "cut.json")
        run(mode, project, reject="empty directory")

    # Keep test media and masks paired, so CI needs no camera or private profile.
    job = work / "two cuts"
    source = work / "demo" / "demo.mov"
    run("init", job, "--source", source)
    config = job / "cut.json"
    initial = json.loads(config.read_text(encoding="utf-8"))
    assert initial["aspect"] == "3:4"
    run("init", job, "--source", source, reject="FileExistsError")
    plan = {key: initial[key] for key in ("source", "out", "aspect", "cover", "poster", "items", "name")}
    plan.update(
        cuts=[
            {"range": [0, 1.8], "captions": [[0, "听清原声"]]},
            {"range": [2.2, 3.7], "captions": [[0, "再看分镜"]]},
        ],
        shots=[{"cut": 1, "fx": "camera"}, {"cut": 2, "fx": "behind", "text": "分镜"}],
        beauty={"skin": 0.88, "fill": 0.82, "slim": 0.032},
        music="../demo/render/foley.wav",
    )
    config.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    out = job / "build"
    shutil.copytree(work / "demo" / "render" / "track", out / "track")
    run("check", config)
    run("board", config)
    run("stills", config, "--shots", "1")
    run("preview", config)
    apple = ["--apple"] if sys.platform == "darwin" else []
    run("finish", config, "--archive", *apple)
    run("verify", config, *apple)
    verify(out, 66, 2)
    run("finish", config, reject="Use a fresh out folder")
    plan["cuts"][0]["range"][1] = 1.7
    config.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    run("verify", config, reject="changed since rendering")
    print("PASS: both demos, preview, playback master, archive, delivery files and version guards.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="fish-video-cut-") as temp:
        main(Path(temp))
