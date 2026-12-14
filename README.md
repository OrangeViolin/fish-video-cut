<div align="center">

# fish-video-cut

**一句话剪口播，一份工程留住每个剪点。**

[English](README_EN.md) · [安装](#安装) · [试看片子](#先跑一个样片) · [真人口播手册](references/journal-fx.md) · [录屏教程手册](references/screen-recording.md) · [Skill 入口](SKILL.md)

<a href="assets/journal-fx/demo.mp4"><img src="assets/journal-fx/cards.gif" alt="翻卡、撕纸和场景切换" width="30%"></a>
<a href="assets/journal-fx/demo.mp4"><img src="assets/journal-fx/explain.gif" alt="发光背字和上方信息框、下方人物小窗" width="30%"></a>
<a href="assets/journal-fx/study.mp4"><img src="assets/journal-fx/tutorial.gif" alt="操作聚焦和手机内屏切换" width="30%"></a>

**翻卡与撕纸　·　背字与信息框　·　教程与手机演示**

[看 26 秒动效样片](assets/journal-fx/demo.mp4)　[看 33 秒分镜练习](assets/journal-fx/study.mp4)

</div>

把一段有停顿、重说和现场指令的原片交给剪辑 Agent。它先找出你真正想说的那一遍，再让字幕、手势和图卡跟着**同一段原声**走。讲到一个观点，大字从身后出现。讲到三个步骤，人物退到下方，信息框随口播逐项点亮。

默认交付 **3:4 视频和同画幅主封面**，并保留逐句分镜。下次改一句话，可以点开那句，找到原片位置和成片时间。上方演示采用程序绘制的角色和测试音，任何人都能在本地复现。

## 这条片怎么剪

| 你给的素材 | 推荐流程 | 能得到什么 |
| --- | --- | --- |
| 面对镜头讲话、知识分享、商业观点 | **真人口播，默认** | 去重说、现场原声、逐字或分组字幕、发光背字、信息图、B 款翻卡封面 |
| 人在讲，偶尔展示操作或资料 | **口播加图解** | 保留人声，在指定时刻插入图片或静音录屏，支持局部放大、四格和手机内屏切换 |
| 以桌面录屏为主，角落有人脸圆窗 | **原录屏流程** | 跟踪打码、A/B 风格 ASS 字幕、片头和混音示例，保留操作界面 |

装好技能后，可以在 Codex 或 Cursor 里直接用这句。

> 用 $fish-video-cut 剪这条口播。保留我说得最好的一遍，开头直接讲结果。重点词放在身后，讲步骤时上方放信息框、下面留小人像。视频和封面都用 3:4，给我一份能按台词回看的分镜。

需要额外效果时，可以加一句“自然柔光，保留皮肤纹理”“用滚轮翻卡展示三个案例”或“再留一份无损母版”。只改某个镜头时，指出台词或时间即可。

## 安装

**真人口播**使用 macOS Vision 做真人分割和五官定位。准备 macOS、Xcode Command Line Tools（`swiftc` 和 `cc`）、[FFmpeg](https://ffmpeg.org/) 与 ffprobe，FFmpeg 需支持 libx264 和 libx265。推荐用 [uv](https://docs.astral.sh/uv/) 自动准备 Python 3.12 和脚本依赖。运行示例使用预制的测试轨迹，无需摄像头、个人照片或账号。

```bash
git clone https://github.com/OrangeViolin/fish-video-cut.git
cd fish-video-cut

# 选用 Codex
mkdir -p "$HOME/.codex/skills"
ln -s "$PWD" "$HOME/.codex/skills/fish-video-cut"

# 使用 Cursor 时，改为链接到 "$HOME/.cursor/skills/fish-video-cut"
```

已有安装时在原仓库运行 `git pull --ff-only`。脚本也可单独运行。没有 uv 时可在 Python 3.11–3.13 虚拟环境中执行 `python -m pip install -r requirements.txt`，并设置 `FISH_PYTHON` 指向该环境的 Python。需要本地语音识别时另装 `faster-whisper`。录屏模板的安装说明和界面参数见 [录屏手册](references/screen-recording.md)。

## 先跑一个样片

从仓库根目录运行。以下命令新建临时工程，生成 3:4 测试片、独立封面、素材、逐句分镜和可修改的时间线。

```bash
work=$(mktemp -d)
./fish demo "$work/cards"
./fish study "$work/tutorial"
open "$work/cards/render/storyboard.html"
```

| 练习 | 重点 | 照着改 |
| --- | --- | --- |
| 翻卡手帐 | 扇形照片、换景、眼镜、滚轮、环绕、撕纸、背字、逐项信息图 | [镜头配置](assets/journal-fx/example.json) · [关键帧](assets/journal-fx/contact.jpg) |
| 知识和教程 | 纸签越框、圆窗、轮廓虚线、分屏、控件聚焦、对照、手机展示 | [镜头配置](assets/journal-fx/layouts.json) · [关键帧](assets/journal-fx/study.jpg) · [18 个参考的拆解](references/editing-reference-18.md) |

维护者可运行 `python3 tests/smoke.py`。它在临时目录重建两份样片，再验证双剪点的预览、播放版、无损存档、分镜、文件校验与防覆盖。测试仅使用生成素材。

## 剪自己的片子

**先把素材放在仓库外。** 示例中以 `~/Movies/take-01.mp4` 为例，替换成自己的本地路径。当前真人渲染入口需要无旋转标记、竖向存储的 9:16、恒定帧率、SDR BT.709、带音轨的源文件。横向操作视频走 [录屏流程](references/screen-recording.md)。HDR 或可变帧率素材请先做有意的色彩或时间转换，保留原始文件。

### 第一步　建立工程，核对原话

```bash
project="$HOME/Movies/fish-projects/take-01"
./fish init "$project" --source "$HOME/Movies/take-01.mp4"
config="$project/cut.json"

# 首次需要下载识别模型时加 --download。已有本地模型可去掉这个参数。
./fish transcribe "$config" --model small --language zh --download
```

`init` 建立一个最长五秒的试构图，原片留在原位置。`transcribe` 在本机生成带词级时间的 `review/transcript.json` 和 `review/transcript.srt`。识别结果需要校对。可以直接把这些文件交给 Agent，说明想保留的内容。也可以自己按下一步编辑。

### 第二步　选原话，排画面

Agent 或剪辑者负责取舍台词。命令行按照 `cut.json` 执行。先改 `name`、`cover`、`poster` 和三张 `items`，再填入真实剪点、字幕和镜头。以下仅演示要替换的两个字段。画面从相机第 2 秒开始，项目卡片在说到对应步骤时变黄。

```json
{
  "cuts": [
    {"range": [2.0, 4.0], "captions": [[0, "我只做三件事。"]]},
    {"range": [7.0, 12.0], "captions": [[0, "选好原话，"], [1.5, "排好画面，"], [3.0, "再听一遍。"]]}
  ],
  "shots": [
    {"cut": 1, "fx": "cover", "wave": true},
    {"cut": 2, "fx": "info", "header": ["剪口播", "三步"],
     "rows": [["选原话", "保留自然的表达", "wave"], ["排画面", "一句一个重点", "rules"], ["回听", "听清每个字", "skill"]],
     "beats": [0, 1.5, 3.0]}
  ]
}
```

`range` 是原片入点与出点，出点不含该帧。`cut` 从 1 开始计数。字幕秒数相对所在剪点，`beats` 相对镜头开始。上面这条片长约 7 秒。剪点、字幕和音效按源帧率对齐。

### 第三步　检查、预览、交付

```bash
./fish check "$config"
./fish board "$config"
./fish stills "$config" --shots 1
./fish preview "$config"
open "$project/build/preview.mp4"

# 修订后选一个新的 out 目录。一次生成播放版、无损母版、封面和分镜。
./fish finish "$config" --archive --apple
./fish verify "$config"
open "$project/build/storyboard.html"
```

只需要播放版和配套文件时用 `./fish finish "$config"`。加 `--archive` 会独立合成 MOV 并逐帧对照 MP4，加 `--apple` 会通过 macOS 的 AVFoundation 再解码一次。已有成片会被保留。改稿重出时把 `out` 改成 `build-v2` 之类的新目录。

## 交付物

| 默认位置 | 用途 |
| --- | --- |
| `build/master.mp4` | HEVC Main 10、hvc1、AAC 48 kHz 的日常播放版。1728 × 3072 竖拍素材重新排版为 **2304 × 3072**，保留原帧率与 3K 高度 |
| `build/covers/B-3x4.png` | 2304 × 3072 的翻卡手帐主封面，从相机原片选一帧。JPEG 是检查用小样 |
| `build/master.mov` | 选用 `--archive` 时输出。无损保存合成后 10 位 YUV 4:2:0 与 24 位 PCM 混音，解码后核对样本哈希 |
| `build/storyboard.html` 与 `storyboard.csv` | 搜索台词、查看帧区间与音效落点，点击跳到对应画面。网页、CSV 与视频保留在同目录 |
| `build/sync.srt`、`script.md`、`timeline.json` | 修改字幕、核对台本、复查原片入出点。主片已烧录字幕 |
| `build/dry.wav`、`music.wav`、`foley.wav`、`mix.wav` | 现场干声、伴奏、拟音、混音四条分轨 |
| `build/delivery.json`、`*.sync.json`、`*.audio.json` | 文件摘要、原声和源帧抽检、剪点音频互相关及待回听提示。技术检测后仍需听审 |

相机画面按原始分辨率解码。3:4 通过增加设计画布宽度、重排图卡和等比调整人像实现。低分辨率练习和预览用于选版。音画合成会修改画面，原片、剪辑配置和字幕请一并留好。

## 01fish 风格开关

- **人物和信息框**　默认知识口播优先上方信息、下方小人像，重点词用墨绿色发光背字。局部补光、皮肤柔化和轻微收窄可独立选择。先选好构图再调整强度，细节见 [人物占比与自然柔光](references/journal-fx.md#人物占比与自然柔光)。
- **特效**　说到三个例子可以翻卡，讲并列两句话可以撕纸，展示操作可以放大一处控件。涂鸦眼镜和绕头字按需启用。支持 18 种镜头和额外的跟脸眼镜、声波、进度线。
- **声音**　现场人声默认 1 倍速。翻卡声、纸声、轻铃等按动作合成。设置 `"music": "素材/伴奏.wav"` 使用自己的本地音乐，`false` 关闭伴奏。语音出现时自动压低音乐。
- **复用**　可在本机的 `~/.config/fish-video-cut/defaults.json` 保存经本人选定的 `beauty`、`music`、`sfx`、`music_start`、`foley_db`。只在新建工程时读取，已保存的工程按各自配置执行。

## 原来的录屏工作流

[录屏与画中画操作手册](references/screen-recording.md) 保留了原来的气泡追踪、局部模糊、A/B 字幕、混音脚本和无字幕底片。旧版的字幕风格 B 与新版的 B 款翻卡封面可以独立选择。

<div align="center">

<a href="assets/demos/ep01-rea-preview.mp4"><img src="assets/demos/ep01-rea-cover.jpg" width="240" alt="AI 前沿资讯 EP.01 REA"></a>
&nbsp;&nbsp;
<a href="assets/demos/ep-bot-tutorial-preview.mp4"><img src="assets/demos/ep-bot-tutorial-cover.jpg" width="240" alt="一人公司 Bot 教程"></a>

[AI 前沿资讯示例](assets/demos/ep01-rea-preview.mp4) · [Bot 教程示例](assets/demos/ep-bot-tutorial-preview.mp4)

</div>

## 隐私与授权

原片、面孔蒙版、录音、转写和私人截图都保存在本地工程。分镜页包含缩略图和原片名。分享前检查通知、账号和敏感数据。此技能不会自动向社交平台发布。请使用有权处理的素材、字体与音乐。

## ❤️ 赞赏

<div align="center">

如果这条流水线帮你把片子做完了，欢迎请一杯咖啡。谢谢。

<img src="assets/sponsor/alipay-tip.jpg" width="220" alt="支付宝赞赏码">

</div>

## 许可与致谢

[MIT License](LICENSE) 适用于代码和文档。Noto Sans CJK 与 [得意黑](scripts/subs/fonts/SmileySans-LICENSE) 按各自字体许可分发。旧版片头方法参考 [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft)，混音示例使用 [Mixkit](https://mixkit.co/) 的 House Vibez，仓库不含该音源。样片演示 01fish 的剪辑方法。
