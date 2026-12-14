# 录屏与画中画剪辑

适用于桌面操作占主画面、角落有真人圆窗的教程。真人主讲，偶尔插一段界面时，优先用 [真人口播的 tutorial 模式](journal-fx.md)。已有录屏工程仍按本页操作，保留最初的原片与剪点。

## 先定位画面

用 `ffprobe` 确认分辨率、帧率、音轨、时长。抽一帧标出人脸圆窗和不宜公开的区域。长录屏分段复核位置变化。原脚本的坐标来自样片，开始和结束时间、坐标、裁剪和文字区域需要按本条改。

在仓库根目录执行。FFmpeg 需要 libass 来烧录 ASS 字幕。安装 Python 依赖后使用独立的私有工作目录。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

export FISH_VIDEO="$HOME/Movies/fish-projects/screen-01"
mkdir -p "$FISH_VIDEO/out" "$FISH_VIDEO/final"
# 将录屏保留为 "$FISH_VIDEO/raw.mp4"。已有逐词转写可跳过下一步。
./fish transcribe "$FISH_VIDEO/raw.mp4" --out "$FISH_VIDEO/out" --download
```

## 确定剪点与字幕

1. 对照原声、转写和静音检测，去掉重说、误操作、长停顿，保留有用的连续操作与完整解释。需要人工判断的改动留在剪辑记录里。按同一份剪点剪画面与声音，生成 `out/cut.mp4`。
2. 在 `$FISH_VIDEO/out/edl.md` 按行记录原片和成片的时间映射。以下为格式示例，前三个时间写十进制秒，保留数字列。转写的 `segments[].words[]` 要有 `word`、`start`、`end`。
3. 在 `$FISH_VIDEO/cues.txt` 放校对后的字幕。优先使用工作目录自己的 `stickers.json`。脚本缺少该文件时会使用仓库里的演示贴纸，关闭贴纸时写入 `{"stickers":[]}`。一行一句，需要强调的片段用方括号，行末可用 `@秒数` 标记起点。

| 序号 | 原片入点 | 原片出点 | 成片入点 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | 1.200 | 4.500 | 0.000 | 开场 |
| 2 | 8.100 | 12.300 | 3.300 | 演示 |

## 追踪打码

示例中气泡出现在 17–42 秒，参考帧在第 28 秒。将数值改为你素材中的时间与矩形。矩形写左、上、右、下像素坐标。先在源画面和结果画面中检查，确认入场、滚动、过渡和消失都无泄露。出现漏帧时扩展遮挡、补关键帧或换用静态遮挡。

```bash
python scripts/mosaic/track_bubble.py \
  --video "$FISH_VIDEO/out/cut.mp4" --ref-time 28 --start 17 --end 42 \
  --rect 16,86,706,220 --out "$FISH_VIDEO/out/track.json"
python scripts/mosaic/apply_mosaic.py \
  --video "$FISH_VIDEO/out/cut.mp4" --track "$FISH_VIDEO/out/track.json" \
  --audio-from "$FISH_VIDEO/out/cut.mp4" --block 16 --sigma 10 \
  --out-nosub "$FISH_VIDEO/out/final-nosub.mp4"
```

保留 [跟踪代码](../scripts/mosaic/track_bubble.py)、[高斯模糊与马赛克](../scripts/mosaic/apply_mosaic.py)、[抽帧对照示例](../scripts/mosaic/check.py)。对照脚本中的文件和抽帧秒数按本片重设。没有敏感区域时可直接使用精剪底片。

## 字幕、音乐和封面

[字幕脚本](../scripts/subs/subs.py) 的风格 B 用大白字、墨绿底条和关键词色块，风格 A 更活泼。默认设计坐标为 994 × 1080，确保字条、贴纸与圆窗错开。先检查字幕时间，输出母版时指定无字幕底片。

```bash
python scripts/subs/subs.py timing
python scripts/subs/subs.py burn --style B \
  --input "$FISH_VIDEO/out/final-nosub.mp4" \
  --output "$FISH_VIDEO/final/final.mp4" --offset 0
```

- 有品牌片头时按真实时长调整偏移。5 秒片头减 0.25 秒交叉淡化才用 `--offset 4.75`。可选 [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) 和 [混音示例](../scripts/mix/build_mix.py)。音源放在 `SHOTCRAFT_AUDIO` 指定的本地目录。混音示例使用自己的剪点、音效时刻和资源文件名，逐条替换再跑。有人声时降低配乐，参考 −14 LUFS、真峰值不超过 −1 dBTP。仓库不附 Mixkit 音源。
- 屏幕模板沿用墨绿 `#1A3328`、鱼红 `#C44536`、宣纸 `#F2EDE3`。Noto Sans CJK SC Black 用于字幕，得意黑用于封面。保留原有 3:4 和可选 16:9 封面方法，历史示例分别为 1080 × 1440、1920 × 1080。真人画面选真实清晰帧，生成背景时避开多余的人和字。
- 最后检查片头、遮挡边界、字幕密集处、尾帧和人声。交付播放版、无字幕底片、封面、打码记录、质检图。发布前按当前平台核实原创和内容标注选项，用户明确要求发布后再操作，并核对结果。
