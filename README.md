# CohereTranscribe 2.0.2

[繁體中文](使用說明.md) · [简体中文](docs/zh-Hans.md) · [English](docs/en.md) · [日本語](docs/ja.md) · [한국어](docs/ko.md) · [Windows Release](https://github.com/mtk1x1x1-tech/CohereTranscribe/releases/latest)

## 繁體中文

**CohereTranscribe** 是 Windows 桌面語音轉錄與字幕工具，使用 [CrispASR](https://github.com/CrispStrobe/CrispASR) 的 `cohere_v2` 後端，在本機把音訊和影片轉成逐字稿或字幕。

### 快速開始

**Windows 64 位元免安裝版**：到 [GitHub Releases](https://github.com/mtk1x1x1-tech/CohereTranscribe/releases/latest) 下載 Windows ZIP，將整包解壓縮。依下方步驟 2 放好模型後，直接開啟 `CohereTranscribe.exe`，不需要另外安裝 Python。影片功能仍需另外準備步驟 3 的 FFmpeg。

**從原始碼執行：**

1. 下載此儲存庫的 ZIP 並解壓縮，或使用 Git 複製儲存庫。安裝 Windows 版 Python 3（含 tkinter），並將 Python 加到 PATH。`bin/` 已提供 CrispASR 的 Windows 執行檔與 DLL。
2. **模型要另外下載。** 從 [Hugging Face](https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF/blob/main/cohere-transcribe-2-q5_k.gguf) 下載 `cohere-transcribe-2-q5_k.gguf`（約 1.52 GB）。在主程式旁建立 `models/` 資料夾，再把模型檔放進去。也可使用其他與 `cohere_v2` 相容的 GGUF 模型。
3. 轉錄影片需要另外安裝 [FFmpeg](https://ffmpeg.org/download.html)。逐段播放需要 `ffplay`；在影片上預覽或燒錄字幕需要支援 `subtitles` 濾鏡（libass）的版本，燒錄字幕還需要 `libx264`。請將 `ffmpeg.exe`、`ffplay.exe` 放在 `bin/`，或將兩者所在的資料夾加到 PATH。
4. 在 `run.bat` 上按兩下，或執行 `python CohereTranscribe.pyw`。選好模型、語言與裝置，加入音訊或影片檔案，再按「開始轉錄」。

### 功能

- **本機轉錄**：可轉錄單一檔案，也可一次加入多個檔案，依序處理並顯示各檔案的進度。支援 14 種語言及自動偵測，可選用支援 Vulkan 的顯示卡或 CPU。轉錄影片時會用 FFmpeg 擷取音軌。程式也會記住最近開啟的檔案，並可加裝套件啟用拖放功能。
- **字幕與逐字稿**：依每個字或詞的時間碼、停頓與標點自動分段。可匯出 SRT（預設）、VTT、TXT 或 ASS，檔案會儲存在來源檔所在的資料夾。更換輸出格式不用重新轉錄；也可播放或循環播放單段，並複製單段或全文。
- **字幕翻譯**：預設開啟，可自行關閉。翻譯語言預設跟隨介面語言，例如英文介面預設翻成英文；手動選擇後則會記住偏好。可另存為雙語字幕或只含譯文的字幕（例如 `video.zh-Hant.srt`）。轉錄可離線進行；開啟翻譯時，字幕文字會透過網路傳送給 Google 翻譯，不需要 API 金鑰。
- **字幕工具**：可檢查字幕品質並自動修正、將整份字幕提前或延後、套用自訂用詞，以及轉換簡體字與繁體字。也可在影片上預覽字幕，或把字幕燒錄到畫面中，輸出 `檔名.hardsub.mp4`。預覽和燒錄使用 SRT；後製需要字幕樣式時可匯出 ASS。
- **五種介面語言**：繁體中文（預設）、簡體中文、英文、日文、韓文。

選用功能：`python -m pip install tkinterdnd2 opencc-python-reimplemented`（拖放、簡繁轉換）。詳見 [繁體中文使用說明](使用說明.md)。

## English

**CohereTranscribe** is a Windows desktop app that turns audio and video files into transcripts and subtitles locally using the [CrispASR](https://github.com/CrispStrobe/CrispASR) `cohere_v2` backend.

### Quick start

**Portable 64-bit Windows build:** Download the Windows ZIP from [GitHub Releases](https://github.com/mtk1x1x1-tech/CohereTranscribe/releases/latest) and extract the entire archive. Add the model as described in step 2, then open `CohereTranscribe.exe`; no separate Python installation is needed. Video features still require the FFmpeg setup in step 3.

**Run from source:**

1. Download or clone this repository. Install Python 3 for Windows with tkinter and add Python to PATH. The CrispASR Windows executable and DLLs are included in `bin/`.
2. **Download the model separately.** Get [`cohere-transcribe-2-q5_k.gguf`](https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF/blob/main/cohere-transcribe-2-q5_k.gguf) from Hugging Face (about 1.52 GB), create `models/`, and save the file as `models/cohere-transcribe-2-q5_k.gguf`. Other GGUF models compatible with `cohere_v2` can also be placed there.
3. Install [FFmpeg](https://ffmpeg.org/download.html) for video transcription. Use a build with `ffplay` for segment playback, the libass `subtitles` filter for overlay preview and burn-in, and `libx264` for burn-in. Place `ffmpeg.exe` and `ffplay.exe` in `bin/` or on PATH.
4. Double-click `run.bat` or run `python CohereTranscribe.pyw`. Choose a model, language, and device, add media files, then click **Transcribe**.

### Features

- **Local single-file and batch transcription:** 14 speech languages plus automatic detection, with Vulkan or CPU. FFmpeg extracts the audio track from video. The queue shows per-file status and supports recent files and optional drag and drop.
- **Subtitles and transcripts:** Cues are built from word or character timestamps, pauses, and punctuation. Export SRT (default), VTT, TXT, or ASS beside the source file. Change formats without retranscribing. Play or loop individual segments and copy a segment or the full transcript.
- **Subtitle translation:** Enabled by default and can be turned off. The default target follows the UI language (for example, an English UI defaults to English). A manual choice is saved. Save bilingual or translation-only output separately, such as `video.en.srt`. Transcription runs offline; enabling translation sends subtitle text to Google Translate over the internet without an API key.
- **Subtitle tools:** Quality checks and automatic fixes, whole-file timing shifts, glossary replacements, Simplified/Traditional Chinese conversion, video overlay preview, and hardcoded subtitles in `filename.hardsub.mp4`. Preview and burn-in use SRT; export ASS for styled subtitles.
- **Five UI languages:** Traditional Chinese (default), Simplified Chinese, English, Japanese, and Korean.

Optional dependencies: `python -m pip install tkinterdnd2 opencc-python-reimplemented` for drag and drop and Chinese script conversion.

## Self-test / 自我測試

With the model, a Vulkan-capable device and driver, and `samples/jfk.wav` in place:

```powershell
python CohereTranscribe.pyw --selftest
```

The test uses local inference and offline translation fixtures. 自我測試會在本機執行模型，並用範例譯文檢查字幕輸出。

## License / 授權

CohereTranscribe application code and documentation: [MIT](LICENSE). 本專案程式碼與文件採 MIT 授權。

- CrispASR binaries: [license](bin/LICENSE) and [third-party notices](bin/THIRD_PARTY_NOTICES.txt).
- Separately downloaded model weights: Apache 2.0; see the [model card](https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF).
