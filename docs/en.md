# CohereTranscribe 2.0.2 — User guide

## Get started

1. Download the 64-bit Windows ZIP from https://github.com/mtk1x1x1-tech/CohereTranscribe/releases/latest and extract the entire archive to a writable folder. The portable build needs no separate Python installation. To run from source, install Python 3 with Tkinter and open `run.bat`.
2. Download `cohere-transcribe-2-q5_k.gguf` (about 1.52 GB) from https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF. Create `models/` beside the executable and put the file there. The model is a separate download.
3. Open `CohereTranscribe.exe`. Choose the model, a source language or automatic detection, and Vulkan or CPU. Use CPU if Vulkan is unavailable. Set the UI language with the selector at the upper right. The Help menu opens the guide for the current UI language.

## Transcribe and export

- Open one audio or video file, use **File → Add files to batch**, or drag files into the window. Click **Transcribe** to process the queue in order. Select an entry to review that file's results.
- Choose SRT (the default), VTT, TXT, or ASS. Files are saved alongside the input. You can change output formats after transcription. Double-click a cue to play it, or use the loop and copy controls.
- For video transcription, download FFmpeg from https://ffmpeg.org/download.html. Put `ffmpeg.exe` and `ffplay.exe` in `bin/`, or add their directory to PATH. `ffplay` is required for segment playback. Video overlay requires the libass `subtitles` filter; burn-in also requires `libx264`. FFmpeg is distributed separately.

## Translate and edit subtitles

- Translation is on by default and sends subtitle text to Google Translate over the internet. Turn it off for offline use. The target follows the UI language until you choose one manually. Save a bilingual file with the translation above the original, or save the translation only, for example `video.en.srt`.
- **Subtitles** includes quality checks and automatic fixes, a whole-file timing shift in milliseconds (negative moves cues earlier), a glossary (`original=replacement`, one entry per line), and Simplified/Traditional Chinese conversion.
- Preview subtitles over a video or burn them into `filename.hardsub.mp4`. These tools use SRT. Export ASS to retain subtitle styles for editing elsewhere. After changing cue boundaries, translate again if the existing translation no longer matches.
- The Windows ZIP includes drag and drop and Chinese script conversion. For source installs, enable them with `python -m pip install tkinterdnd2 opencc-python-reimplemented`.

## License

The application code and documentation are MIT licensed. The separate model is Apache 2.0; see `bin/LICENSE`, `bin/THIRD_PARTY_NOTICES.txt`, and the archive's `licenses/` folder for bundled components.
