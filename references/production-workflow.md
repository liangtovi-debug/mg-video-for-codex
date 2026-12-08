# 从文稿到成片

随包脚本使用 Python 3.9 或更新版本。把 `ffmpeg` 和 `ffprobe` 放在可调用的路径中。模型、字体和剪辑软件按项目需要调用本地已有工具。

## 1. 写分镜，锁定时长

把长稿拆成一句或几秒一个节拍。在工作稿逐行记录「起止或句序｜念到什么｜准确上屏文字｜画面层级｜入场、停留和转场｜声音」。开头把主问题直接写出来，正文用词卡、图形、数字或流程解释，收尾为关键信息留阅读时间。针对短视频应用构图时，为界面覆盖区域和真人主体留空间。

先确定音轨，再锁画面。导入原声或先生成旁白，逐段用实际时长和停顿定入场点。长句按语义和停顿换字幕，朗读稿可为英文品牌调整发音，画面保留原写法。无旁白的片子按动作节奏安排音效和字幕。

## 2. 调用可用的本地模型

优先使用用户提供的项目素材与已配置的本地工具。检查相应命令、模型目录或本地服务能否启动，先做一小段，检查音画，再批量处理。可直接使用下面已在本机工作流中采用的调用方式，变量填本机实际路径。已有其他模型时复用它的本地命令或接口。

### 普通话配音

如本机已装 MOSS-TTS-Nano ONNX，选择同一音色，按句保存 UTF-8 文稿与 WAV。这样可以替换个别句子并对齐时间线。`Junhao` 是示例音色，`MG_MOSS_MODELS` 指向安装内存放 ONNX 权重的 `models/` 目录。使用该安装已有的 Python 环境和依赖。

```sh
"$MG_MOSS_PYTHON" "$MG_MOSS_INSTALL/infer_onnx.py" --model-dir "$MG_MOSS_MODELS" \
  --voice Junhao --text-file narration-01.txt --output-audio-path narration-01.wav
```

听首尾，复核专名、语速和漏念。只裁外侧无用静音，保留词头和内部停顿。把人声、配乐和音效各做独立 WAV。无原声、用户要求保留原声且尚未提供时可先完成无替代旁白的部分。

### 画面和动效

需要实景、纸纹或其他非文字画面时可按分镜逐镜调用本地视频模型。以已安装的 Apple Silicon MLX Wan2.2 为例，先试约两秒，再决定哪些镜头值得高分辨率生成。

```sh
"$MG_WAN_CLI" --model-dir "$MG_WAN_MODELS" \
  --prompt "Portrait ivory paper, red and blue cut paper at the frame edges, clean center, locked camera, slow stop motion" \
  --negative-prompt "text, letters, numbers, logos, watermark" \
  --width 352 --height 640 --num-frames 49 --steps 18 --seed 82 \
  --output-path background.mp4
```

准确的中文、数字、标签和图表由排版工具或可编辑图形产生。用所选剪辑软件的原生文字、HTML/CSS 或已有动画工具做词卡。撕纸拼贴可从灰色稿页开场，重要词按朗读时点从字稿上弹入，纸片底和字形各用一层。用少量重复动作表达同一信息层级，先在单帧验证文字大小与版式，再加动效。

## 3. 准备工程媒体

用一份时间线记录素材顺序、起点、源入点和长度。优先在源里保留独立文字与图形。为兼容不同剪辑器，交给随包脚本的视频素材预先统一画幅和恒定帧率，音轨统一为独立 WAV。用尺寸匹配的无声视频做基础场景，透明词卡可用带 alpha 的 ProRes 4444。以目标软件的实测支持为准。字幕可另附 UTF-8 SRT，烧录版可用独立字幕画面层参与渲染。

在分镜和素材生成前定下时间线规格。把尺寸和帧率分别写入 `timeline.json`，例如横屏 4K60 用 `"resolution": "4K", "fps": 60`，竖屏 4K59.94 用 `"resolution": "2160x3840", "fps": "60000/1001"`。也可沿用 `"width": 3840, "height": 2160`。若同时指定两种尺寸写法，像素值须一致。

| `resolution` 写法 | 宽 × 高（像素） |
|---|---|
| `480p`、`720p`、`1080p` | 854×480、1280×720、1920×1080 |
| `1440p`、`DCI 2K` | 2560×1440、2048×1080 |
| `4K`、`2160p`、`4K UHD` | 3840×2160 |
| `DCI 4K` | 4096×2160 |
| `8K`、`4320p` | 7680×4320 |
| 自定义 `宽x高` | 如竖屏 `1080x1920`、方形 `1080x1080`、超宽屏 `3440x1440` |

命名预设为横屏。自定义宽、高都取正偶数。帧率 `fps` 可填 24、25、30、48、50、60、100、120 等整数。常用小数 23.976（或 23.98）、29.97、47.952、59.94、119.88 分别对应以 1001 为分母、以 24000、30000、48000、60000、120000 为分子的精确帧率。分数字符串原样保留，例如 `"60000/1001"`。特殊帧率还要核对[目标工程格式](editor-formats.md)和编辑器的支持情况。

把同一规格用于素材转码和逐帧动画。下例配合后面的竖屏 30 fps 时间线。若做横屏 4K60，把首行改为 `W=3840 H=2160 FPS=60`。若做 59.94 fps，给 FFmpeg 传入 `FPS=60000/1001`。文字、图形和逐帧动画按交付尺寸与帧率生成，低帧率原片升帧时会重复已有画格。

```sh
W=1080 H=1920 FPS=30
mkdir -p media
ffmpeg -i source.mp4 -an \
  -vf "fps=${FPS},scale=${W}:${H}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=${W}:${H}:(ow-iw)/2:(oh-ih)/2,setsar=1" \
  -c:v libx264 -pix_fmt yuv420p media/scene-01.mp4
ffmpeg -i narration-01.wav -vn -ar 48000 -c:a pcm_s24le media/narration-01.wav
ffmpeg -framerate "${FPS}" -i 'keyword-frames/%05d.png' -an \
  -c:v prores_ks -profile:v 4 -pix_fmt yuva444p10le media/keywords-01.mov
```

在工作目录整理成如下结构。完成工程后以整包交付 `media/` 与工程。

```text
project/
  timeline.json
  media/
    scene-01.mp4
    keywords-01.mov
    narration-01.wav
    music.wav
```

```json
{
  "name": "茶叶冲泡",
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "duration_frames": 120,
  "tracks": [
    {"name": "画面", "kind": "video", "clips": [
      {"path": "media/scene-01.mp4", "start_frame": 0, "duration_frames": 120}
    ]},
    {"name": "词卡", "kind": "video", "clips": [
      {"path": "media/keywords-01.mov", "start_frame": 30, "duration_frames": 60}
    ]},
    {"name": "旁白", "kind": "audio", "clips": [
      {"path": "media/narration-01.wav", "start_frame": 9, "duration_frames": 99}
    ]},
    {"name": "配乐", "kind": "audio", "clips": [
      {"path": "media/music.wav", "start_frame": 0, "duration_frames": 120, "source_in_frame": 12}
    ]}
  ]
}
```

- 所有剪辑位置与长度均写整数帧。第 0 帧是起点，结束帧不计入区间。若把既有工程换成新帧率并保留原时长，按「新帧率 ÷ 旧帧率」换算每个边界并取最近整帧，再用换算后的结束帧减起始帧得到片段长度。例如原来 30 fps 下的 120 帧，在 60 fps 下是 240 帧。300 帧在 60 fps 下为 5 秒，在 60000/1001 fps 下为 5.005 秒。省略 `source_in_frame` 表示从素材第 0 帧开始。同轨片段的占用范围不能重叠，可将同一时间出现的素材放在不同轨。视频轨按底层到顶层排列，音轨在输出时混合。
- 素材路径基于 `timeline.json` 的所在目录。使用文件名后缀对应的真实媒体。视频轨取画面，音频轨取声音。片段素材必须覆盖声明的源入点和持续时长。
- 在声音素材或目标工程里先把需要的音量与淡入淡出处理好，再用脚本合成。助手支持基础镜头、透明叠加和音轨混合。复杂转场、遮罩和编辑器专有特效在相应应用内完成，或者分层预渲染后重新导入。

## 4. 生成和验收

从 Skill 文件夹调用渲染器，输出路径与工程可以分别存放。

```sh
python3 scripts/render_mp4.py /path/to/project/timeline.json /path/to/finished.mp4
ffprobe -v error -show_entries format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,duration_ts,time_base \
  -of json /path/to/finished.mp4
ffmpeg -v error -xerror -i /path/to/finished.mp4 -f null -
```

检查视频流宽高、平均帧率和总帧数是否与时间线完全一致。分数帧率按分数比对，例如 59.94 的期望值是 `60000/1001`。再用 [剪辑软件与交付格式](editor-formats.md) 导出所选工程。检查开头、关键字幕、画面切换、混音和片尾。素材重连后核对工程与成片的时间轴一致。工程保留的字幕、音轨、词卡与预渲染特效需在交付备注中据实说明。
