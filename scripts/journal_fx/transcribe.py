#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["faster-whisper>=1,<2","numpy>=2,<3"]
# ///
"""Offline word timestamps. Write source-time review files, never overwrite the approved cut list."""

import argparse
import os
from pathlib import Path
import subprocess as sp

import numpy as np
from faster_whisper import WhisperModel

from media import FF, ROOT, checksum, clock, dump, json


def main():
    cli = argparse.ArgumentParser(
        description="Transcribe the uncut camera track locally, with word timestamps"
    )
    cli.add_argument("path", type=Path, help="cut.json or a local media file with --out")
    cli.add_argument(
        "--out", type=Path, help="private output directory for transcript.json and transcript.srt"
    )
    cli.add_argument(
        "--model", default="small", help="cached CTranslate2 model directory or a Whisper model name"
    )
    cli.add_argument("--language", default="zh", help="language code, or auto")
    cli.add_argument(
        "--download", action="store_true", help="allow downloading model weights on first use"
    )
    cli.add_argument("--prompt", default="", help="optional names and terms from the source")
    args = cli.parse_args()
    source = args.path.expanduser().resolve(strict=True)
    if source.suffix == ".json":
        cfg = json.loads(source.read_text(encoding="utf-8"))
        dest = args.out or source.parent / "review"
        source = (source.parent / cfg["source"]).resolve(strict=True)
    elif not args.out:
        cli.error("Give --out for a media file")
    else:
        dest = args.out
    dest = dest.expanduser().resolve()
    if dest.is_relative_to(ROOT):
        cli.error("Keep transcripts in a work folder outside the repository")
    dest.mkdir(parents=True, exist_ok=True)
    if any((dest / f).exists() for f in ("transcript.json", "transcript.srt")):
        raise FileExistsError("Keep previous corrections. Choose a new --out directory.")
    model = WhisperModel(
        args.model,
        device="cpu",
        compute_type="int8",
        cpu_threads=max(1, min(6, os.cpu_count() or 1)),
        local_files_only=not args.download,
    )
    track = sp.check_output(
        FF + ["-i", source, "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"]
    )
    segments, info = model.transcribe(
        np.frombuffer(track, np.float32).copy(),
        language=None if args.language == "auto" else args.language,
        beam_size=5,
        temperature=0,
        word_timestamps=True,
        condition_on_previous_text=False,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 530, "speech_pad_ms": 200},
        initial_prompt=args.prompt or None,
    )
    rows = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        rows.append(
            dict(
                start=seg.start,
                end=seg.end,
                text=text,
                words=[
                    dict(word=w.word, start=w.start, end=w.end, probability=w.probability)
                    for w in (seg.words or [])
                ],
            )
        )
    if not rows:
        raise ValueError("No speech recognized. Check the audio stream or language.")
    dump(
        dest / "transcript.json",
        dict(
            source=source.name,
            sha256=checksum(source),
            language=info.language,
            status="NEEDS_REVIEW",
            segments=rows,
        ),
    )
    parts = [
        f"{n}\n{clock(r['start'])} --> {clock(r['end'])}\n{r['text']}\n" for n, r in enumerate(rows, 1)
    ]
    (dest / "transcript.srt").write_text("\n".join(parts), encoding="utf-8")
    print("TRANSCRIPT", len(rows), "segments for local review in", dest)


if __name__ == "__main__":
    main()
