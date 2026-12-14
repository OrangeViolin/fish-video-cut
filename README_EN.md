# fish-video-cut

[中文](README.md) · [Agent skill](SKILL.md) · [Portrait guide](references/journal-fx.md) · [Screen tutorial guide](references/screen-recording.md)

**Edit a talking head from the original take.** Keep speech and camera cuts together, arrange typography behind the speaker, show steps above a small portrait and export a matching 3:4 cover. Search the local storyboard to jump to any line and trace it to the original recording.

<a href="assets/journal-fx/demo.mp4"><img src="assets/journal-fx/cards.gif" alt="Photo wheel and paper transitions" width="30%"></a>
<a href="assets/journal-fx/demo.mp4"><img src="assets/journal-fx/explain.gif" alt="Title behind the speaker and step cards" width="30%"></a>
<a href="assets/journal-fx/study.mp4"><img src="assets/journal-fx/tutorial.gif" alt="Screen focus and phone overlay" width="30%"></a>

### Choose a workflow

| Primary footage | Workflow |
| --- | --- |
| Presenter, commentary, product walkthrough | Default portrait editor. Preserve live audio, add timed cards, captions, optional retouch and sound effects. |
| Screen recording with a corner camera | Existing mosaic, ASS caption and mix tools in `scripts/mosaic`, `scripts/subs` and `scripts/mix`. Calibrate the crop and bubble coordinates before rendering. |

### Install and try it

Use macOS with Xcode Command Line Tools, FFmpeg including libx264 and libx265, ffprobe and uv. The launcher requests Python 3.12. Live portrait tracking uses Apple Vision. The two reproducible examples include a drawn presenter and test tones.

```bash
git clone https://github.com/OrangeViolin/fish-video-cut.git
cd fish-video-cut
mkdir -p "$HOME/.codex/skills"
ln -s "$PWD" "$HOME/.codex/skills/fish-video-cut"
# Cursor users can link the same directory into ~/.cursor/skills instead.
work=$(mktemp -d)
./fish demo "$work/cards"
./fish study "$work/tutorial"
open "$work/cards/render/storyboard.html"
```

### Edit a camera take

Use an upright 9:16 constant-frame-rate SDR Rec.709 file with audio. Work outside the skill repository. The initial plan is a framing test of up to five seconds. Review the local word timestamps and edit `cut.json` yourself or with an agent. The CLI renders your decisions. [Example plan](assets/journal-fx/example.json) · [Tutorial layouts](assets/journal-fx/layouts.json).

```bash
job="$HOME/Movies/fish-projects/take-01"
./fish init "$job" --source "$HOME/Movies/take-01.mp4"
cfg="$job/cut.json"
./fish transcribe "$cfg" --model small --language en --download
# Edit title, poster time, cards, source ranges, verbatim captions and shot cues.
./fish check "$cfg"
./fish preview "$cfg"
./fish finish "$cfg" --archive --apple
./fish verify "$cfg"
```

Skip transcription with a reviewed transcript. Omit `--download` for cached models. Use `music: false` or point the music setting at a licensed local track. The cut list uses half-open ranges in camera seconds. Caption offsets are relative to their cut. Shot beats are relative to the shot.

A 1728 × 3072 recording becomes a re-composed 2304 × 3072 page. The MP4 is a 10-bit HEVC share copy. The optional MOV preserves post-composite 10-bit 4:2:0 video and 24-bit PCM samples losslessly. The original file stays intact. `--apple` adds a macOS decode pass. In the build folder, review the separate PNG cover, SRT, audio stems, timeline, CSV, HTML storyboard and verification reports. Keep the original take and all private project files outside the repository. Review audio, faces and confidential screen content before sharing.

[MIT](LICENSE) for code and documentation. Fonts retain their own licenses. No personal voice model or licensed music is included. The [original 01fish examples](assets/demos/) and [Chinese guide](README.md) remain available.
