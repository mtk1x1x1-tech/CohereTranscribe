# CohereTranscribe

[繁體中文](#繁體中文) · [English](#english)

## 繁體中文

**CohereTranscribe** 是 Windows 桌面語音轉錄與字幕工具，使用 [CrispASR](https://github.com/CrispStrobe/CrispASR) 的 `cohere_v2` 後端，在本機把音訊和影片轉成逐字稿或字幕。

### 快速開始

1. 下載或複製此儲存庫，安裝 Windows 版 Python 3（含 tkinter），並將 Python 加入 PATH。`bin/` 已提供 CrispASR Windows 執行檔與 DLL。
2. **模型需另外下載。** 從 [Hugging Face](https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF/blob/main/cohere-transcribe-2-q5_k.gguf) 下載 `cohere-transcribe-2-q5_k.gguf`（約 1.52 GB），建立 `models/`，把檔案放在 `models/cohere-transcribe-2-q5_k.gguf`。也可使用其他與 `cohere_v2` 相容的 GGUF 模型。
3. 影片轉錄請另外準備 [FFmpeg](https://ffmpeg.org/download.html)。逐段播放需 `ffplay`，畫面預覽與燒錄需支援 `subtitles` 濾鏡（libass）的版本；燒錄另需 `libx264`。將 `ffmpeg.exe`、`ffplay.exe` 放入 `bin/` 或加到 PATH。
4. 雙擊 `run.bat`，或執行 `python CohereTranscribe.pyw`。選模型、語言與裝置，加入音訊或影片後按「開始轉錄」。

### 功能

- **本機單檔或批次轉錄**：支援 14 種語音語言與自動偵測，可選 Vulkan 顯卡或 CPU。影片透過 FFmpeg 擷取音軌。批次逐檔顯示狀態，另有最近開啟紀錄與選用的檔案拖放。
- **字幕與逐字稿**：依字／詞級時間戳、停頓與標點自動切段。可選 SRT（預設）、VTT、TXT、ASS，直接存到來源檔旁；更換格式不用重轉。可逐段播放、循環、複製單段或全文。
- **字幕翻譯**：預設勾選，可關閉。支援繁中、簡中、英文、日文、韓文，另存雙語或純譯文檔（例如 `video.zh-Hant.srt`）。轉錄可離線進行；啟用翻譯時會連網將字幕文字傳給 Google 翻譯，無需 API 金鑰。
- **字幕工具**：品質檢查與自動修正、整份字幕時間偏移、自訂用詞替換、簡繁轉換、影片畫面預覽，以及輸出 `檔名.hardsub.mp4`。預覽及燒錄使用 SRT；ASS 檔可用於需要樣式的後製流程。
- **五種介面語言**：繁體中文（預設）、簡體中文、英文、日文、韓文。

選用功能：`python -m pip install tkinterdnd2 opencc-python-reimplemented`（拖放、簡繁轉換）。詳見 [繁體中文使用說明](使用說明.md)。

## English

**CohereTranscribe** is a Windows desktop app that turns audio and video files into transcripts and subtitles locally using the [CrispASR](https://github.com/CrispStrobe/CrispASR) `cohere_v2` backend.

### Quick start

1. Download or clone this repository. Install Python 3 for Windows with tkinter and add Python to PATH. The CrispASR Windows executable and DLLs are included in `bin/`.
2. **Download the model separately.** Get [`cohere-transcribe-2-q5_k.gguf`](https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF/blob/main/cohere-transcribe-2-q5_k.gguf) from Hugging Face (about 1.52 GB), create `models/`, and save the file as `models/cohere-transcribe-2-q5_k.gguf`. Other GGUF models compatible with `cohere_v2` can also be placed there.
3. Install [FFmpeg](https://ffmpeg.org/download.html) for video transcription. Use a build with `ffplay` for segment playback, the libass `subtitles` filter for overlay preview and burn-in, and `libx264` for burn-in. Place `ffmpeg.exe` and `ffplay.exe` in `bin/` or on PATH.
4. Double-click `run.bat` or run `python CohereTranscribe.pyw`. Choose a model, language, and device, add media files, then click **Transcribe**.

### Features

- **Local single-file and batch transcription:** 14 speech languages plus automatic detection, with Vulkan or CPU. FFmpeg extracts the audio track from video. The queue shows per-file status and supports recent files and optional drag and drop.
- **Subtitles and transcripts:** Cues are built from word or character timestamps, pauses, and punctuation. Export SRT (default), VTT, TXT, or ASS beside the source file. Change formats without retranscribing. Play or loop individual segments and copy a segment or the full transcript.
- **Subtitle translation:** Enabled by default and can be turned off. Translate into Traditional Chinese, Simplified Chinese, English, Japanese, or Korean. Save bilingual or translation-only output separately, such as `video.en.srt`. Transcription runs offline; enabling translation sends subtitle text to Google Translate over the internet without an API key.
- **Subtitle tools:** Quality checks and automatic fixes, whole-file timing shifts, glossary replacements, Simplified/Traditional Chinese conversion, video overlay preview, and hardcoded subtitles in `filename.hardsub.mp4`. Preview and burn-in use SRT; export ASS for styled subtitles.
- **Five UI languages:** Traditional Chinese (default), Simplified Chinese, English, Japanese, and Korean.

Optional dependencies: `python -m pip install tkinterdnd2 opencc-python-reimplemented` for drag and drop and Chinese script conversion.

## Self-test / 自我測試

With the model, a Vulkan-capable device and driver, and `samples/jfk.wav` in place:

```powershell
python CohereTranscribe.pyw --selftest
```

The test uses local inference and offline translation fixtures. 自測使用本機模型及離線譯文範例。

## Third-party licenses / 第三方授權

- CrispASR binaries: [license](bin/LICENSE) and [third-party notices](bin/THIRD_PARTY_NOTICES.txt).
- Separately downloaded model weights: Apache 2.0; see the [model card](https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF).
