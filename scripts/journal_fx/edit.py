"""Join shot cues to frame-accurate camera cuts. All authored time values are seconds."""

import sys

from fontTools.ttLib import TTFont

from media import FONT, Project, clock, dump
from layout_media import EXTRA, check_layout

FX = EXTRA | {
    "cover",
    "loop",
    "scene",
    "wheel",
    "orbit",
    "jump",
    "paper",
    "behind",
    "info",
    "pages",
    "team",
    "camera",
}


def plan(p):
    cuts = p.timeline
    f = p.fps
    shots = [dict(item) for item in p.data["shots"]]
    if not shots or shots[0]["cut"] != 1:
        raise ValueError("First effect must start on cut 1")
    if len(p.data["items"]) != 3 or len(p.data["cover"]) != 3:
        raise ValueError("Supply three card designs and the cover text")
    for i, x in enumerate(shots):
        first = x["cut"]
        after = shots[i + 1]["cut"] if i + 1 < len(shots) else len(cuts) + 1
        if not 1 <= first < after <= len(cuts) + 1:
            raise ValueError("Shot cut order")
        a, b = cuts[first - 1]["out_in"], cuts[after - 2]["out_out"]
        x.update(start=a / f, stop=b / f, duration=(b - a) / f, first=a, after=b)
        kind = x["fx"]
        if kind not in FX:
            raise ValueError(f"Unknown effect {kind}")
        beats = x.get("beats", [])
        if beats and (beats != sorted(set(beats)) or min(beats) < 0 or max(beats) >= x["duration"]):
            raise ValueError(f"Invalid beats at cut {first} ({kind})")
        required = {
            "wheel": 3,
            "info": len(x.get("rows", [])),
            "paper": 2,
            "jump": len(x.get("words", [])),
            "pages": len(x.get("pages", [])),
        }
        if kind in required and (not beats or len(beats) != required[kind]):
            raise ValueError(f"Beat count at cut {first}")
        if kind in EXTRA:
            check_layout(x, p.base)
        if kind == "orbit" and not 1 <= len(x["text"]) <= 7:
            raise ValueError("Use at most seven readable arc glyphs")
        if kind == "info" and not 3 <= len(x["rows"]) <= 6:
            raise ValueError("Supply three to six rows")
        if kind == "info" and x.get("style") == "notebook":
            from cards import DECOR

            if len(x["rows"]) != 3 or any(z[-1] not in DECOR for z in x["rows"]):
                raise ValueError("The illustrated notebook needs three built-in icons")
        if "bust" in x:
            spec = x["bust"]
            if (
                not 0.4 <= spec["width"] <= 1
                or spec["bottom"] > spec["top"] + 3072 * spec["width"]
                or spec["top"] >= spec["bottom"]
            ):
                raise ValueError("Choose a visible portrait crop inside the source frame")
        if kind == "behind" and len(x["text"]) > 4:
            raise ValueError("Shorten the hero word")
    captions = []
    for c in cuts:
        a, b = c["out_in"] / f, c["out_out"] / f
        seg = c.get("captions", [])
        if not seg:
            continue
        for j, part in enumerate(seg):
            start, text = part[:2]
            end = seg[j + 1][0] if j + 1 < len(seg) else b - a
            if not 0 <= start < end <= b - a + 0.00001:
                raise ValueError(f"Caption time at cut {c['index']}")
            keys = part[2] if len(part) > 2 else [[0, text]]
            if "".join(z[1] for z in keys) != text or any(z[0] < 0 or z[0] >= end - start for z in keys):
                raise ValueError(f"Bad reveal script {text}")
            if j == 0 and c.get("link_caption") and captions:
                prev = captions[-1]
                prev["end"] = a + end
                prev["text"] += text
                prev["keys"] = prev["keys"] + [[a + start + u - prev["start"], v] for u, v in keys]
            else:
                captions.append(dict(start=a + start, end=a + end, text=text, keys=keys, cut=c["index"]))
    approved = TTFont(str(FONT)).getBestCmap()
    glyphs = set("".join(r["text"] for r in captions))
    missing = sorted(g for g in glyphs if g.strip() and ord(g) not in approved)
    if missing:
        raise ValueError(f"Missing caption glyphs {missing}")
    return shots, captions


def save(p, shots, captions):
    dump(
        p.out / "timeline.json",
        dict(
            frames=p.total,
            fps=str(p.rate),
            duration=p.duration,
            shots=shots,
            cuts=p.timeline,
            captions=captions,
        ),
    )
    lines = []
    for j, c in enumerate(captions, 1):
        lines.append(f"{j}\n{clock(c['start'])} --> {clock(c['end'])}\n{c['text']}")
    (p.out / "sync.srt").write_text("\n\n".join(lines) + "\n")
    (p.out / "script.md").write_text(
        "# "
        + p.data["name"]
        + "\n\n"
        + "\n\n".join(
            "".join(c["text"] for c in captions if sh["start"] <= c["start"] < sh["stop"])
            for sh in shots
        )
        + "\n"
    )


if __name__ == "__main__":
    import sound

    p = Project(sys.argv[1])
    shots, caps = plan(p)
    save(p, shots, caps)
    print(
        "Timeline", p.total, p.duration, [(x["fx"], round(x["duration"], 2)) for x in shots], flush=True
    )
    sound.mix(p, shots)
