# MG Video for Codex

把口播稿做成动态图形（MG）解说视频。一次制作可以交付两样东西：可播放的 MP4，以及带素材、能继续剪的分轨工程。介绍片《从口播到成片》用这套技能制作，采用晓晓普通话旁白、竖屏 4K 和每秒 60 帧。

## 我的电脑能做多大的视频？

| 你想做什么 | CPU / 内存参考 | 做片时怎么用 |
| --- | --- | --- |
| 用现成的图片、视频和旁白合成 MP4 | 随包脚本使用 CPU 编码，集成显卡也可以 | 安装 Python 3.9+ 和带 libx264、AAC 编码器的 FFmpeg，以及 ffprobe。独立显卡和 CUDA 都是可选的。 |
| 在 Shotcut 剪 1080p | 官方 HD 最低为 4 核 CPU、8 GB 内存 | 适合先剪口播、字幕和少量图层。用代理素材可以减轻预览负担。 |
| 在 Shotcut 剪 4K，交付 4K60 | 官方 4K 最低为 8 核 CPU、16 GB 内存。多层 4K60 建议 32 GB 和 SSD | 编辑时可同时启用代理和预览缩放，最后按 4K60 导出。60 fps 实时预览取决于机器、素材编码和图层数。 |
| 在本地用 AI 生成声音或画面 | 按所选模型单独估算内存或显存 | 已有旁白和素材可直接剪。可选的 MOSS-TTS-Nano ONNX 支持 CPU 配音，本地视频模型的要求通常更高。 |

**这支片子用什么机器做的？** Apple M4（10 核 CPU、10 核 GPU）、16 GB 统一内存。演示片的图形和编码用到了 Metal 与 VideoToolbox，成片为 2160 × 3840、60 fps。随包通用 MP4 脚本使用 FFmpeg 的 libx264 软件编码，导出速度会受 CPU 和散热影响。[完整配置与磁盘估算](references/system-requirements.md) · [Shotcut 官方配置](https://www.shotcut.org/FAQ/#what-are-the-minimum-system-requirements)

## 观看《从口播到成片》

<a href="https://github.com/liangtovi-debug/mg-video-for-codex/blob/main/demo/intro-preview.mp4"><img src="demo/cover.jpg" alt="《从口播到成片》竖屏介绍视频封面，点击观看预览" width="570"></a>

看一次口播如何拆成分镜、文字动效、旁白和剪辑轨道。片尾用两张配置卡讲清 1080p、4K60 与本地 AI 生成的电脑要求。

[观看轻量预览](demo/intro-preview.mp4) · [简体中文字幕](demo/intro-zh-CN.srt) · [下载完整竖屏 4K60 MP4](https://github.com/liangtovi-debug/mg-video-for-codex/releases/download/v1.0.0/intro-4k60.mp4)

## 安装和第一次使用

1. 下载[技能安装包](https://github.com/liangtovi-debug/mg-video-for-codex/releases/download/v1.0.0/mg-video-for-codex.zip)，解压后，把整个 `mg-video-for-codex` 文件夹放到用户目录的 `.agents/skills/` 下。确认最终路径是 `~/.agents/skills/mg-video-for-codex/SKILL.md`。Windows 用户目录可用 `%USERPROFILE%` 定位。
2. 在终端确认 Python 3.9+、`ffmpeg -version`、`ffprobe -version` 均可运行。要打开分轨工程，再安装所用的剪辑软件。
3. 在 Codex 新开一个对话，附上口播稿或素材，写下时长、画幅、帧率和想用的剪辑软件。例如：

> $mg-video-for-codex 把附件里的口播和原声做成 30 秒竖屏 4K60 解说，标题用黄色，讲到数字时弹出词卡。给我 MP4 和一个能在 Shotcut 继续改的分轨工程。

## 输出规格与剪辑软件

| 想要的结果 | 写法或交付格式 |
| --- | --- |
| 横屏、竖屏、方形 | 横屏 UHD 4K60 为 3840 × 2160，竖屏 4K60 为 2160 × 3840。也可指定 720p、1080p、1440p、DCI 4K、8K 或自定义偶数宽高。 |
| 整数或广播帧率 | 可选 24、25、30、50、60、120 等整数，也可精确指定 24000/1001、30000/1001、60000/1001 等分数。带素材的工程与 MP4 使用同一时间线。 |
| Shotcut | 原生 `.mlt` 工程，随交付包附媒体。 |
| Final Cut Pro | 可导入的 `.fcpxml` 时间线。 |
| Adobe Premiere Pro / DaVinci Resolve | 可导入的旧版 Final Cut Pro XML（XMEML）。原生项目可在目标应用中导入后保存。 |

预渲染的文字和转场可作为独立图层移动、裁切、替换。需要在剪辑软件内直接改字时，请在制作时指定原生字幕或要求附上可重渲染的文字源。工程生成、素材准备与编辑器差异见[制作流程](references/production-workflow.md)和[剪辑格式说明](references/editor-formats.md)。

技能代码与文档采用 [MIT 许可证](LICENSE)。演示配音使用作者公开的[晓晓语音工具](https://github.com/liangtovi-debug/openclaw-skill-voice-reply)。
