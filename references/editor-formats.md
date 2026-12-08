# 剪辑软件与交付格式

工程包放剪辑工程与它引用的 `media/`，需要重建或重连时附 `timeline.json`、对应的导出器和 `video_spec.py`（两个 Python 文件放在同一目录）。成片 MP4 另外提供直接播放入口。以下命令从 Skill 目录运行。先把例子中的路径换成当前项目路径，把项目文件写到 `timeline.json` 同目录。所有导出器读取同一份分辨率与帧率设置。

## Shotcut

使用随包导出器创建原生工程。

```sh
python3 scripts/export_shotcut.py /path/to/project/timeline.json /path/to/project/video.mlt
```

把 `video.mlt` 和 `media/` 放在同一解压目录。用 **文件 → 打开文件** 打开 `video.mlt`。在时间线检查视频轨和音轨分别可选、片段可移动和裁切。若剪辑软件版本或项目迁移导致媒体离线，在打开工程时通过缺失文件列表重新定位 `media/`。

## Final Cut Pro

使用随包导出器创建 Final Cut Pro 可导入的 FCPXML。

```sh
python3 scripts/export_fcpxml.py /path/to/project/timeline.json /path/to/project/video.fcpxml
```

在 Final Cut Pro 打开一个资料库，选择 **文件 → 导入 → XML**，选中 `video.fcpxml`，打开新项目。工程包移动到另一台电脑后，可在新的解压路径运行随包导出器重写媒体地址，也可以用 Final Cut Pro 的 **文件 → 重新链接文件 → 原始媒体** 重连。要求 `.fcpbundle` 时，在可用的 Final Cut Pro 内新建资料库、导入时间线，并检查资料库及其媒体引用。

## Adobe Premiere Pro

随包脚本输出 Premiere 能导入的旧版 Final Cut Pro XML（XMEML），文件扩展名是 `.xml`。

```sh
python3 scripts/export_premiere_xml.py /path/to/project/timeline.json /path/to/project/video.xml
```

旧版 XMEML 用整数 `timebase` 和 NTSC 标记描述帧率。例如 60 fps 写为 60/FALSE，59.94 fps 写为 60/TRUE。无法精确编码的自定义分数帧率会报错。可选择支持该帧率的目标工具，或与用户确定可接受的规格。导入前将视频素材转为项目的恒定帧率。[Apple 时间基准规范](https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/FinalCutPro_XML/FrameRate/FrameRate.html)

在 Premiere Pro 创建项目，选择 **文件 → 导入** 打开 `video.xml`，在项目面板打开导入的序列。应有独立画面和音频剪辑。同一音轨的媒体使用一致的声道数。工程包换位置时，可在新的解压目录重建为 `video-relinked.xml`，或在离线素材上使用 **链接媒体**，从 `media/` 定位。要求 `.prproj` 时，在可用的 Premiere Pro 内导入，通过 **文件 → 另存为** 保存，再重新打开核对媒体路径。

## DaVinci Resolve

可将随包的 XMEML（`export_premiere_xml.py`）作为导入时间线。在 Resolve 建立项目，在 **文件 → 导入 → 时间线** 选择 XML，允许导入媒体，核对帧率、画幅和轨道。创建原生 `.drp` 时，在项目管理器选中项目并导出。通过 Resolve 本地 API 执行时，使用 `project.GetMediaPool().ImportTimelineFromFile(absolute_xml_path)` 导入，再通过 `resolve.GetProjectManager().ExportProject(project_name, absolute_drp_path)` 导出。验证调用返回值，重开已导出工程并提供媒体。具体导入选项取决于本地版本。

## 剪映专业版、CapCut 及其他编辑器

优先用用户提供且在当前版本验证可用的本地适配器。没有适配器但编辑器可控时，在本地新建项目，设画幅、帧率，导入各轨素材，按 `timeline.json` 放置、裁切和对齐，再让编辑器自己保存工程或打包。重开项目核对视频、字幕与独立音轨。剪映 macOS 10.x 的部分版本采用加密草稿，旧版 JSON 写入方式可能无法打开。在可用本地应用里保存、重开后再声称生成了该应用的可编辑工程。

只要求指定软件且其有可验证的交换格式时，可以交付该软件能导入的格式并注明。用户明确要求原生扩展名时，通过对应软件或已验证的原生适配器生成。环境缺目标软件或无法验证时，完成 MP4 和整理好的媒体，说明实际拿到的工程或待完成的步骤。

## 可编辑范围和交付检查

- 随包导出器写入独立的图层、剪辑区间和音轨。作为视频媒体进入工程的文字词卡可移动、裁切或替换。需要在编辑器里改字时，使用原生字幕、原生文字，或交付可修改字形并重新输出的文字源。
- 提供给使用者的工程包只包含必要素材。若目标工程文件使用绝对媒体地址，写明导入后如何重连，或者在 `timeline.json` 旁附可重建工程的脚本。最终另交付成片 MP4，连同实际导入或打开验证结果。
