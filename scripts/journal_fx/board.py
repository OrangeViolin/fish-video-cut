"""Private review sheets. Only command-line project outputs hold camera filenames and frames."""

import base64
import csv
import io
import json
import subprocess as sp
from html import escape
from pathlib import Path

from PIL import Image

from media import FF, checksum, clock

LABELS = dict(
    cover="翻卡片头",
    scene="背景切换",
    loop="首尾回扣",
    wheel="滚轮翻卡",
    pages="透视翻页",
    jump="关键词跳字",
    orbit="前后环绕",
    paper="手撕纸条",
    behind="人物背字",
    camera="原景口播",
    info="下移信息图",
    team="分工连线",
    breakout="越框大字",
    tutorial="讲解与高亮",
    quad="四格对比",
    contrast="虚焦对照",
    phone="手机展示",
    collage="胶片拼贴",
)
FIELDS = [
    "序号",
    "成片入点",
    "成片出点",
    "口播原句",
    "原片文件",
    "原片入点 / 出点",
    "原片帧区间",
    "剪点编号",
    "画面",
    "素材类别",
    "补充素材 / 时间",
    "动作节拍（成片秒）",
    "拟音（成片秒）",
    "备注",
]


def timecode(t):
    return clock(t).replace(",", ".")


def sheet_rows(p, shots, caps, cues):
    # A caption can span multiple camera cuts. Resolve half-open frame ranges, never bridge gaps.
    intervals = []
    last = 0
    for c in caps:
        a, b = round(c["start"] * p.fps), round(c["end"] * p.fps)
        if last < a:
            intervals.append((last, a, "（无字幕）"))
        if a < b:
            intervals.append((a, b, c["text"]))
        last = b
    if last < p.total:
        intervals.append((last, p.total, "（无字幕）"))
    for i, (a, b, caption) in enumerate(intervals, 1):
        src = []
        idx = []
        for cut in p.timeline:
            lo, hi = max(a, cut["out_in"]), min(b, cut["out_out"])
            if lo >= hi:
                continue
            idx.append(str(cut["index"]))
            offset = cut["src_in"] - cut["out_in"]
            src.append((lo + offset, hi + offset))
        if sum(y - x for x, y in src) != b - a:
            raise ValueError("Incomplete source mapping")
        overlapping = [c for c in shots if c["first"] < b and a < c["after"]]
        tags = []
        notes = []
        design = []
        extra = []
        beats = []
        for sh in overlapping:
            style = sh["fx"]
            label = LABELS[style]
            if "specs" in sh:
                label += " + 手绘眼镜"
            design.append(label)
            attrs = sh.get("board", {})
            category = attrs.get(
                "kind",
                "演示素材"
                if p.data.get("synthetic_demo")
                else "原片"
                if style == "camera"
                else "原片 + 图解",
            )
            tags.append(category)
            if attrs.get("note"):
                notes.append(attrs["note"])
            if attrs.get("asset"):
                extra.append(attrs["asset"])
            else:
                for item in [sh.get("media"), *sh.get("tiles", []), *sh.get("screens", [])]:
                    if isinstance(item, dict) and item.get("path"):
                        detail = Path(item["path"]).name
                        if "at" in item:
                            length = sh["duration"]
                            if style == "phone":
                                k = sh["screens"].index(item)
                                length = [*sh["beats"], length][k + 1] - sh["beats"][k]
                            detail += f"  {timecode(item['at'])} – {timecode(item['at'] + length)}"
                        extra.append(detail)
                    elif isinstance(item, dict) and item.get("title"):
                        extra.append(item["title"] + "（示意）")
                if "pages" in sh:
                    extra.extend(z[1] + " · " + z[2] for z in sh["pages"])
                if style == "info":
                    extra.extend(z[0] for z in sh["rows"])
                if style == "team":
                    extra.extend(sh["nodes"])
                if style in ("wheel", "cover", "collage", "loop"):
                    extra.extend(z[1] for z in p.data["items"] if z[1])
                if style == "scene":
                    pic, caption_name = p.data["items"][sh["item"]]
                    extra.append(
                        caption_name + "（合成背景）"
                        if pic in ("cyber", "ice", "palace")
                        else Path(pic).name
                    )
                if style in ("behind", "breakout", "orbit"):
                    extra.append(sh["text"])
            for rel in sh.get("beats", []):
                t = rel + sh["start"]
                if a / p.fps <= t < b / p.fps:
                    beats.append(f"{t:.2f}")
        sound = [f"{cue['at']:.2f} {cue['fx']}" for cue in cues if a / p.fps <= cue["at"] < b / p.fps]

        def join(values):
            return " · ".join(dict.fromkeys(values))

        fields = [
            f"{i:02d}",
            timecode(a / p.fps),
            timecode(b / p.fps),
            caption,
            p.src.name,
            " | ".join(f"{timecode(x / p.fps)} – {timecode(y / p.fps)}" for x, y in src),
            " | ".join(f"[{x}, {y})" for x, y in src),
            " / ".join(idx),
            join(design),
            join(tags),
            join(extra),
            join(beats),
            join(sound),
            join(notes),
        ]
        yield a, b, fields


def pictures(master, indices, tw=180):
    # One sequential decode and one image per row, no interpolated or regenerated frames.
    if not master:
        return {}
    frames = sorted(set(indices))
    expr = "+".join(f"eq(n\\,{i})" for i in frames)
    cmd = FF + [
        "-i",
        master,
        "-an",
        "-vf",
        f"select={expr},scale={tw}:320:flags=lanczos,format=rgb24",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    framestr = sp.check_output(cmd)
    stride = tw * 320 * 3
    if len(framestr) != len(frames) * stride:
        raise ValueError("Cannot verify the selected frame count.")
    result = {}
    for i, n in enumerate(frames):
        f = Image.frombytes("RGB", (tw, 320), framestr[i * stride : (i + 1) * stride])
        with io.BytesIO() as fh:
            f.save(fh, "JPEG", quality=89, optimize=True)
            result[n] = "data:image/jpeg;base64," + base64.b64encode(fh.getvalue()).decode("ascii")
    return result


def safe_cell(value):
    return "'" + value if value.lstrip().startswith(("=", "@", "-", "+")) else value


def produce(p, shots, caps):
    master = next(
        (p.out / n for n in ("master.mp4", "master.mov", "preview.mp4") if (p.out / n).exists()), None
    )
    pair = {"source": p.sig, "config": checksum(p.config)}
    if master:
        proof = json.loads((p.out / (master.name + ".json")).read_text())
        if any(proof.get(k) != v for k, v in pair.items()) or checksum(master) != proof.get("sha256"):
            raise ValueError("Storyboard would link to a different version. Use another output folder.")
    manifest = p.out / "inputs.json"
    mixed = p.out / "mix.json"
    valid = master or (manifest.exists() and json.loads(manifest.read_text()) == pair)
    cues = json.loads(mixed.read_text())["cues"] if valid and mixed.exists() else []
    rows = list(sheet_rows(p, shots, caps, cues))
    indices = [min(b - 1, a + round((b - a) * 0.60)) for a, b, _ in rows]
    images = pictures(master, indices, 240 if p.is34 else 180)
    dst = p.out / "storyboard.csv"
    with dst.open("w", encoding="utf-8-sig", newline="") as out:
        w = csv.writer(out)
        w.writerow(FIELDS)
        w.writerows([safe_cell(f) for f in r] for a, b, r in rows)
    title = escape(p.data["name"])
    blocks = []
    for (a, b, r), n in zip(rows, indices):
        num, start, end, line, src, times, frameids, cuts, action, kind, asset, beats, audio, note = map(
            escape, r
        )
        photo = (
            f'<img alt="第 {num} 句成片取帧" width="{108 if p.is34 else 81}" height="144" src="{images[n]}">'
            if images
            else ""
        )
        attr = f'data-start="{a / p.fps:.9f}" data-end="{b / p.fps:.9f}"'
        extras = "".join(
            f"<span class='notes'><b>{name}</b> {value}</span>"
            for name, value in (("补充", asset), ("节拍", beats), ("拟音", audio), ("备注", note))
            if value
        )
        tag = "button" if master else "article"
        blocks.append(f"""<{tag} {attr} class="row"><strong>{num}</strong>{photo}
        <span class="body"><small>{start[3:] if start.startswith("00:") else start} – {end[3:] if end.startswith("00:") else end}</small>
        <em>{line}</em><span class="pill">{action}</span><span class="kind">{kind}</span>
        <span class="source">原片 {times}　·　剪点 {cuts}　·　帧 {frameids}</span>{extras}</span></{tag}>""")
    poster = f'poster="{images[indices[0]]}"' if images else ""
    player = (
        (
            f'<video controls playsinline preload="metadata" {poster} src="{master.name}"></video>'
            f'<p id="hint">点任意一句，跳到成片对应位置。<a href="{master.name}">单独打开视频</a></p>'
        )
        if master
        else "<p>剪前分镜草案。渲染完成后重新导出，可查看成片画面和拟音。</p>"
    )
    meta = f"{len(rows)} 段　/　{len(p.timeline)} 个剪点　/　{p.duration:.2f} 秒"
    tip = "合成测试素材" if p.data.get("synthetic_demo") else "原片同步"
    page = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{title} · 逐句分镜</title><style>{STYLE}</style>
    <main><aside><header>01fish <i>✦</i> 逐句分镜</header><h1>{title}</h1><p>{meta}</p>{player}
    <p>{tip}　·　{p.canvas_w} × {p.h}　·　{p.rate} 帧/秒<br>{escape(p.src.name)}</p>
    <p>帧号从 0 起，出点不含该帧。保留同目录影片即可离线回看。</p>
    </aside><section><nav><input aria-label="搜索台词或画面" type="search" placeholder="搜索台词、画面、音效"><a href="storyboard.csv" download>下载表格 ↓</a></nav>
    <div id="rows">{"".join(blocks)}</div><p id="empty" hidden>没有找到匹配的分镜。</p></section></main>
    <script>{SCRIPT}</script></html>"""
    if p.is34:
        page = page.replace(
            "aspect-ratio:9/16", "aspect-ratio:3/4;object-fit:contain;height:auto;max-height:55vh"
        ).replace("width:56px;height:100px", "width:72px;height:96px")
    (p.out / "storyboard.html").write_text(page, encoding="utf-8")
    print("BOARD", len(rows), "rows", len(images), "thumbnail frames", dst)


STYLE = """
*{box-sizing:border-box}body{background:#061b16;color:#fff4d9;font-family:-apple-system,"PingFang SC",sans-serif;margin:0}
main{max-width:1280px;margin:auto;display:grid;gap:clamp(18px,4vw,64px);grid-template-columns:minmax(270px,32%) 1fr;padding:0 4vw 44px}
aside{position:sticky;top:0;padding-top:32px;align-self:start}header{letter-spacing:.12em;font-size:15px;font-weight:700}i,b,strong,.kind,a{color:#ffd84d}i{padding:0 .4em}
h1{font-size:clamp(23px,2.2vw,34px);line-height:1.18;margin:.56em 0;text-wrap:balance}aside p{font-size:13px;color:#b5cbbf;overflow-wrap:anywhere;line-height:1.6;margin:11px 0}
video{height:clamp(190px,55vh,660px);max-width:100%;display:block;margin:15px auto 0;background:#03130f;border-radius:16px;aspect-ratio:9/16}
nav{display:flex;gap:16px;align-items:center;justify-content:space-between;position:sticky;z-index:1;top:0;background:#061b16f5;padding:24px 0 16px}
a{font-weight:600;text-underline-offset:.3em;white-space:nowrap}input{font:inherit;border-radius:12px;color:inherit;padding:12px 18px;background:#17332b;border:1px solid #426458;min-width:0;flex:1}
input::placeholder{color:#aac4b8}.row{display:flex;width:100%;text-align:left;font:inherit;align-items:flex-start;gap:16px;border:1px solid #335045;border-radius:16px;padding:19px 20px;margin-bottom:14px;color:inherit;background:#102a23}
.row[hidden]{display:none}button.row{cursor:pointer}button:hover,button:focus-visible,button.on{border-color:#ffd84d;background:#1a392d}
button.on{box-shadow:inset 4px 0 #ffd84d}.row img{border-radius:8px;object-fit:cover}strong,small{font:600 13px ui-monospace,monospace}
strong{font-size:16px}small{color:#cbdcd2}em{display:block;line-height:1.4;font-size:21px;font-style:normal;font-weight:650;margin:8px 0 12px}
.pill{display:inline-block;border-radius:5px;background:#ffd84d;color:#06241d;padding:3px 8px;font-size:13px;font-weight:700;margin-right:8px}.kind{font-size:13px}
.source,.body .notes{font-size:12px;line-height:1.55;display:block;color:#c7d9cf;overflow-wrap:anywhere;margin:8px 0 0}
@media(max-width:800px){main{display:block;padding:0 12px 24px}aside{position:relative;padding-top:20px}video{height:42vh}nav{padding-top:10px;font-size:14px}.row{gap:10px;padding:13px 10px}.row img{width:56px;height:100px}.body em{font-size:17px}small{font-size:11px}strong{font-size:12px}}
@media print{body{background:white;color:black}main{display:block}nav,video,#hint{display:none}aside{position:relative}.row{break-inside:avoid;background:white}.row *{color:#18382d}}
"""
SCRIPT = """
const all=[...document.querySelectorAll('.row')], query=document.querySelector('input'),v=document.querySelector('video');
query.oninput=()=>{let q=query.value.trim().toLowerCase();for(let row of all)row.hidden=!row.textContent.toLowerCase().includes(q);document.getElementById('empty').hidden=all.some(r=>!r.hidden)};
if(v){
 function active(){for(let row of all)row.classList.toggle('on',v.currentTime+0.00001>=Number(row.dataset.start)&&v.currentTime+0.00001<Number(row.dataset.end))}
 const warn=()=>{document.getElementById('hint').firstChild.textContent='浏览器无法播放时，请用本地播放器打开同目录视频。'};
 for(let row of all)row.onclick=()=>{v.currentTime=Number(row.dataset.start);active();v.play().catch(err=>{if(err.name!=='AbortError')warn()});if(innerWidth<=800)v.scrollIntoView({block:'center'})};
 v.addEventListener('timeupdate',active);v.addEventListener('seeked',active);v.addEventListener('error',warn);if(v.error)warn()
}
"""
