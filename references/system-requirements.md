# 电脑配置与存储

## 合成和编辑

使用已有素材合成视频时，只需要支持 Python 3.9 或更新版本的电脑、FFmpeg 和 ffprobe。默认脚本使用 CPU 上的 libx264 输出 H.264，音轨输出 AAC。可以在终端用 `ffmpeg -encoders` 检查是否列出 `libx264` 和 `aac`。[FFmpeg 编码器文档](https://ffmpeg.org/ffmpeg-codecs.html#libx264_002c-libx264rgb)

在 Shotcut 剪辑时，可用下表估算资源。官方配置列出的是分辨率的最低编辑要求。实际能否按 60 fps 流畅预览，还取决于素材解码、透明图层、滤镜、存储速度和预览尺寸。[Shotcut 官方 FAQ](https://www.shotcut.org/FAQ/#what-are-the-minimum-system-requirements)

| 工程 | CPU | 内存 | 磁盘与预览 |
| --- | --- | --- | --- |
| 标清（SD） | 至少 1 个 2 GHz 核心 | 4 GB | 短片可先用此规格试剪。 |
| 高清（HD，包括 1080p） | 4 核 | 8 GB | 多轨工程可以开启代理与预览缩放。 |
| 4K | 8 核 | 16 GB | 多层 4K60 工作建议 32 GB 内存，素材与缓存放 SSD。 |

在 Shotcut 中，先开启「代理」和「预览缩放」，用小尺寸素材剪辑，完成后按项目尺寸导出。短片与长片的暂存空间差别很大，建议用代表性镜头试渲染，量一下媒体、代理、缓存和输出的大小，再按全片时长估算。仅算交付 MP4，50 Mb/s 的总码率每分钟约 375 MB。透明中间片、逐帧图片和多份导出需另计。

## 演示片实测

《从口播到成片》完成于 Apple M4、10 核 CPU、10 核 GPU、16 GB 统一内存的 Mac。画面为竖屏 2160 × 3840、每秒 60 帧。该项目使用 Metal 生成动效、VideoToolbox 编码。若用技能随包的通用 CPU 渲染器重做同规格内容，应按自己的素材试测耗时。

## 可选的本地 AI 生成

- **配音**可直接使用自己的录音或已有语音文件。所选的 MOSS-TTS-Nano ONNX 也支持 CPU 推理。[MOSS-TTS-Nano ONNX 模型卡](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX)
- **生成视频素材**时，先查具体模型、推理实现、量化方式、生成尺寸及帧数。例如 Wan2.2 TI2V-5B 的官方单 GPU 命令在启用卸载等选项时列出至少 24 GB 显存。这个数字只适用于该示例。本地 MLX 实现应按所用模型检查统一内存和实测峰值。已有图片、图形和拍摄素材可以直接进入时间线。[Wan2.2 官方说明](https://github.com/Wan-Video/Wan2.2/blob/main/README.md)
