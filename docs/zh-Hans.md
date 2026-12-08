# CohereTranscribe 2.0.2 — 使用说明

## 开始使用

1. 从 https://github.com/mtk1x1x1-tech/CohereTranscribe/releases/latest 下载 Windows 64 位 ZIP，将整个压缩包解压到可写入的文件夹。免安装版不需要单独安装 Python。从源代码运行时，请安装含 Tkinter 的 Python 3，再打开 `run.bat`。
2. 从 https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF 下载 `cohere-transcribe-2-q5_k.gguf`（约 1.52 GB），在程序旁创建 `models/` 文件夹并放入模型文件。安装包不包含模型。
3. 打开 `CohereTranscribe.exe`，选择模型、源语言或自动检测，再选 Vulkan 或 CPU。如果 Vulkan 不可用，请选择 CPU。右上角可切换界面语言；「帮助」菜单会打开对应语言的说明。

## 转写与导出

- 可以打开单个音频或视频文件，通过「文件 → 加入批次」选择多个文件，或直接拖入窗口。点「开始转写」后，程序会按顺序处理文件。点列表中的文件可以查看对应结果。
- 支持导出 SRT（默认）、VTT、TXT 和 ASS，输出文件保存在源文件所在的文件夹。转写后可以更改导出格式。双击字幕段落可播放对应片段，也可循环播放或复制。
- 转写视频需要另外下载 FFmpeg：https://ffmpeg.org/download.html 。将 `ffmpeg.exe` 和 `ffplay.exe` 放入 `bin/`，或将它们所在的文件夹加入 PATH。逐段播放需要 `ffplay`；视频字幕预览和烧录需要 libass 的 `subtitles` 滤镜，烧录还需要 `libx264`。

## 翻译与字幕工具

- 翻译默认开启，会通过网络把字幕文字发送给 Google 翻译。只需离线转写时可取消勾选。未手动选择时，目标语言跟随界面；手动选择后会保留该设置。可另存双语字幕（译文在上、原文在下）或仅含译文的文件，例如 `video.zh-Hans.srt`。
- 「字幕」菜单提供质量检查、自动修正、整份字幕的时间偏移（毫秒，负值表示提前）、用词表（每行 `原文=替换`）和简繁转换。
- 可以在视频上预览字幕，或烧录字幕并输出 `文件名.hardsub.mp4`。这两项功能使用 SRT；如需保留字幕样式，请导出 ASS。调整字幕分段后，若译文与原文不再对齐，建议重新翻译。
- Windows ZIP 已包含文件拖放与简繁转换组件。从源代码运行时，可执行 `python -m pip install tkinterdnd2 opencc-python-reimplemented` 启用这两项功能。

## 许可证

应用程序代码与文档采用 MIT 许可证。单独下载的模型采用 Apache 2.0 许可证。随包组件的许可证见 `bin/LICENSE`、`bin/THIRD_PARTY_NOTICES.txt` 和 `licenses/`。
