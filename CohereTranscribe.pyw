"""CohereTranscribe 桌面轉錄工具（CrispASR cohere_v2 引擎）。

比照 WhisperDesktop：選模型 → 選音檔 → 轉錄 → 匯出 TXT/SRT/VTT/ASS。
介面預設繁體中文，可切換 简中 / English / 日本語 / 한국어。
路徑一律轉成 ASCII 相對路徑再交給 crispasr.exe（它吃不下含中文的參數）。
"""

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
APP_TITLE = "CohereTranscribe 2.0.2"
GUIDES = {
    "zh-Hant": "使用說明.md",
    "zh-Hans": "docs/zh-Hans.md",
    "en": "docs/en.md",
    "ja": "docs/ja.md",
    "ko": "docs/ko.md",
}
EXE = BASE / "bin" / "crispasr.exe"
MODELS = BASE / "models"
WORK = BASE / "_work"
LANG_FILE = WORK / "ui_lang.txt"
TR_CFG = WORK / "tr_cfg.txt"      # 翻譯設定：開關 目標語言 模式
FMT_CFG = WORK / "out_fmt.txt"    # 輸出格式：srt,vtt,txt,ass
FMT_EXTS = (".srt", ".vtt", ".txt", ".ass")
GLOSSARY = BASE / "glossary.txt"  # 用詞表：一行一組「原文=取代」
LAST_DIR = WORK / "last_dir.txt"  # 上次開檔的資料夾
RECENT = WORK / "recent.txt"      # 最近開過的檔案（最多 8 筆）
BACKEND = "cohere_v2"
CURRENT = None  # 執行中的 crispasr 程序，給「停止」用
PLAYER = None   # 執行中的 ffplay（試聽字幕分段）
FFMPEG = "ffmpeg"  # 影片先抽音軌成 16 kHz 單聲道 WAV
NO_FFMPEG = "__no_ffmpeg__"  # 哨兵：由 UI 換成該介面語言的訊息
NO_AUDIO = "__no_audio__"
VIDEO = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".flv",
         ".wmv", ".mpg", ".mpeg", ".ogv", ".3gp"}
AUDIO_EXT = "*.wav *.mp3 *.flac *.ogg *.m4a *.aac *.opus *.webm *.wma"
VIDEO_EXT = "*.mp4 *.mkv *.mov *.avi *.m4v *.ts *.flv *.wmv *.mpg *.mpeg *.ogv *.3gp"

# 介面語言（顯示名稱, 代碼）
UI_LANGS = [("繁體中文", "zh-Hant"), ("简体中文", "zh-Hans"),
            ("English", "en"), ("日本語", "ja"), ("한국어", "ko")]

# 語音語言（顯示名稱沿用各語言自稱, ISO 代碼）；auto 由介面語言翻譯
AUDIO_LANGS = [("auto", "auto"), ("English", "en"), ("中文", "zh"), ("日本語", "ja"),
               ("한국어", "ko"), ("Français", "fr"), ("Deutsch", "de"), ("Español", "es"),
               ("Italiano", "it"), ("Português", "pt"), ("Nederlands", "nl"),
               ("Polski", "pl"), ("Ελληνικά", "el"), ("Tiếng Việt", "vi"),
               ("العربية", "ar")]

S = {
    "zh-Hant": dict(
        model="模型", audio_lang="語言", device="裝置", ui_lang="介面",
        pick="選擇音檔／影片…", start="開始轉錄", stop="停止", ready="就緒",
        loading="正在載入模型或轉錄…（首次使用 Vulkan 可能需要編譯著色器）",
        auto="自動偵測", no_speech="（未偵測到語音）", failed="轉錄失敗",
        failed_short="失敗", stopped="已停止", open_folder="開啟輸出資料夾",
        copy="複製全文", copied="已複製",
        hint="字幕會儲存在來源檔所在的資料夾，譯文會另存新檔。",
        col_time="時間碼", col_text="原文", play_seg="播放這一段",
        loop_seg="循環播放", play_stop="停止播放", copy_seg="複製這一段",
        playing="播放中", pick_seg="請先在左側清單選取一段字幕",
        no_seg="還沒有字幕，先按「開始轉錄」",
        need_file="請先選取要轉錄的音檔或影片",
        need_model="找不到模型。請將 .gguf 模型檔放進 models\\ 資料夾，再重新開啟程式。",
        no_ffmpeg="找不到 FFmpeg。轉錄影片需要先擷取音軌，請安裝 FFmpeg，或把 ffmpeg.exe 放進 bin\\ 資料夾。",
        no_audio="這個檔案沒有音軌，無法轉錄。",
        status="{stat}｜耗時 {sec:.1f} 秒｜已儲存：{files}",
        picker="音訊／影片", all_files="所有檔案"),
    "zh-Hans": dict(
        model="模型", audio_lang="语言", device="设备", ui_lang="界面",
        pick="选择音频／视频…", start="开始转录", stop="停止", ready="就绪",
        loading="加载模型／转录中…（首次会编译 GPU shader，约 20 秒）",
        auto="自动检测", no_speech="(未检测到语音)", failed="转录失败",
        failed_short="失败", stopped="已停止", open_folder="打开输出文件夹",
        copy="复制全文", copied="已复制",
        hint="字幕自动保存到视频旁边；有翻译时另存 name.zh-Hant.srt",
        col_time="时间", col_text="文字", play_seg="播放本段",
        loop_seg="循环", play_stop="停止播放", copy_seg="复制本段",
        playing="播放中", pick_seg="先在左边选一段字幕",
        no_seg="还没有字幕，先按「开始转录」",
        need_file="请先选择有效的音频或视频",
        need_model="models\\ 文件夹里没有 .gguf 模型",
        no_ffmpeg="找不到 ffmpeg。视频需要先提取音轨，请安装 ffmpeg 或把 ffmpeg.exe 放进 bin\\ 文件夹。",
        no_audio="这个文件没有音轨（没有声音），无法转录。",
        status="{stat}｜耗时 {sec:.1f}s｜已存 {files}",
        picker="音频／视频", all_files="所有文件"),
    "en": dict(
        model="Model", audio_lang="Language", device="Device", ui_lang="UI",
        pick="Choose audio / video…", start="Transcribe", stop="Stop", ready="Ready",
        loading="Loading model / transcribing… (first run compiles GPU shaders, ~20 s)",
        auto="Auto detect", no_speech="(no speech detected)", failed="Transcription failed",
        failed_short="Failed", stopped="Stopped", open_folder="Open output folder",
        copy="Copy all", copied="Copied",
        hint="Saved next to the video; translations go to name.zh-Hant.srt",
        col_time="Time", col_text="Text", play_seg="Play segment",
        loop_seg="Loop", play_stop="Stop playback", copy_seg="Copy segment",
        playing="Playing", pick_seg="Pick a segment on the left first",
        no_seg="No subtitles yet — run Transcribe first",
        need_file="Pick a valid audio or video file first",
        need_model="No .gguf model in models\\",
        no_ffmpeg="ffmpeg not found. Video needs its audio extracted first — install ffmpeg or drop ffmpeg.exe into bin\\.",
        no_audio="This file has no audio track, so there is nothing to transcribe.",
        status="{stat} | {sec:.1f}s | saved {files}",
        picker="Audio / video", all_files="All files"),
    "ja": dict(
        model="モデル", audio_lang="言語", device="デバイス", ui_lang="表示言語",
        pick="音声／動画を選択…", start="文字起こし", stop="停止", ready="準備完了",
        loading="モデル読み込み／文字起こし中…（初回は GPU シェーダー構築で約 20 秒）",
        auto="自動判定", no_speech="(音声を検出できませんでした)", failed="文字起こし失敗",
        failed_short="失敗", stopped="停止しました", open_folder="出力フォルダーを開く",
        copy="全文をコピー", copied="コピーしました",
        hint="動画の隣に保存。翻訳時は name.zh-Hant.srt も作成されます",
        col_time="時間", col_text="テキスト", play_seg="この区間を再生",
        loop_seg="繰り返し", play_stop="再生停止", copy_seg="区間をコピー",
        playing="再生中", pick_seg="左の字幕を先に選んでください",
        no_seg="字幕がまだありません。先に文字起こしを実行してください",
        need_file="有効な音声／動画ファイルを選択してください",
        need_model="models\\ に .gguf モデルがありません",
        no_ffmpeg="ffmpeg が見つかりません。動画は音声を抽出する必要があります。ffmpeg をインストールするか、bin\\ に ffmpeg.exe を置いてください。",
        no_audio="このファイルには音声トラックがないため、文字起こしできません。",
        status="{stat}｜{sec:.1f}s｜保存 {files}",
        picker="音声／動画", all_files="すべてのファイル"),
    "ko": dict(
        model="모델", audio_lang="언어", device="장치", ui_lang="인터페이스",
        pick="오디오／동영상 선택…", start="전사 시작", stop="중지", ready="준비됨",
        loading="모델 로드／전사 중… (첫 실행은 GPU 셰이더 컴파일로 약 20초)",
        auto="자동 감지", no_speech="(음성이 감지되지 않음)", failed="전사 실패",
        failed_short="실패", stopped="중지됨", open_folder="출력 폴더 열기",
        copy="전체 복사", copied="복사됨",
        hint="동영상 옆에 저장됩니다. 번역 시 name.zh-Hant.srt 도 저장됩니다",
        col_time="시간", col_text="텍스트", play_seg="이 구간 재생",
        loop_seg="반복", play_stop="재생 중지", copy_seg="구간 복사",
        playing="재생 중", pick_seg="왼쪽에서 자막 구간을 먼저 선택하세요",
        no_seg="아직 자막이 없습니다. 먼저 전사를 실행하세요",
        need_file="유효한 오디오 또는 동영상 파일을 먼저 선택하세요",
        need_model="models\\ 폴더에 .gguf 모델이 없습니다",
        no_ffmpeg="ffmpeg을(를) 찾을 수 없습니다. 동영상은 오디오 추출이 필요합니다. ffmpeg을 설치하거나 bin\\ 폴더에 ffmpeg.exe를 넣어 주세요.",
        no_audio="이 파일에는 오디오 트랙이 없어 전사할 수 없습니다.",
        status="{stat} | {sec:.1f}s | 저장 {files}",
        picker="오디오／동영상", all_files="모든 파일"),
}

# 翻譯相關字串（單獨維護，避免動到上面五份主字典）
_TR_STRINGS = {
    "zh-Hant": dict(tr_on="翻譯", tr_to="翻成", tr_bi="雙語（譯文在上，原文在下）",
                    tr_only="只保留譯文", tr_btn="開始翻譯",
                    tr_doing="正在使用 Google 翻譯…", tr_done="已翻譯 {n} 段，另存為：{files}",
                    tr_fail="翻譯失敗，原文已保留。請確認網路連線後再試一次。",
                    tr_429="Google 翻譯暫時限制請求次數（429）。請稍後再按「開始翻譯」。",
                    col_tr="譯文", tr_none="沒有可翻譯的字幕", fmt_l="輸出格式"),
    "zh-Hans": dict(tr_on="翻译", tr_to="翻成", tr_bi="双语（上译文／下原文）",
                    tr_only="只留译文", tr_btn="开始翻译",
                    tr_doing="调用 Google 翻译中…", tr_done="已翻译 {n} 段，另存 {files}",
                    tr_fail="翻译失败（需联网；原文已保留）",
                    tr_429="Google 翻译暂时限流（429），稍后再按一次「开始翻译」",
                    col_tr="译文", tr_none="没有可翻译的字幕", fmt_l="输出格式"),
    "en": dict(tr_on="Translate", tr_to="into", tr_bi="Bilingual (tr. on top)",
               tr_only="Translation only", tr_btn="Translate",
               tr_doing="Calling Google Translate…", tr_done="Translated {n} lines, saved {files}",
               tr_fail="Translation failed (needs internet; original kept)",
               tr_429="Google Translate is rate limiting (429); press Translate again shortly",
               col_tr="Translation", tr_none="Nothing to translate", fmt_l="Output"),
    "ja": dict(tr_on="翻訳", tr_to="翻訳先", tr_bi="2 か国語（上：訳文）",
               tr_only="訳文のみ", tr_btn="翻訳する",
               tr_doing="Google 翻訳を呼び出し中…", tr_done="{n} 行を翻訳し、{files} を保存しました",
               tr_fail="翻訳に失敗（ネット接続が必要／原文は保存済み）",
               tr_429="Google 翻訳が一時的に制限中（429）。少し後にもう一度押してください",
               col_tr="訳文", tr_none="翻訳する字幕がありません", fmt_l="出力形式"),
    "ko": dict(tr_on="번역", tr_to="번역 언어", tr_bi="이중 언어 (위: 번역)",
               tr_only="번역문만", tr_btn="번역하기",
               tr_doing="Google 번역 호출 중…", tr_done="{n}줄 번역 완료, {files} 저장",
               tr_fail="번역 실패 (인터넷 필요 / 원문은 저장됨)",
               tr_429="Google 번역이 일시적으로 제한 중(429). 잠시 후 다시 눌러 주세요",
               col_tr="번역문", tr_none="번역할 자막이 없습니다", fmt_l="출력 형식"),
}
for _c, _d in _TR_STRINGS.items():
    S[_c].update(_d)

# 工具列／選單相關字串
_TOOL_STRINGS = {
    "zh-Hant": dict(
        menu_file="檔案", menu_sub="字幕", menu_help="說明",
        open_file="開啟單一檔案…", add_batch="加入批次（可多選）…", clear_batch="清空批次清單",
        quit="結束", recent="最近開啟的檔案", no_recent="（尚無紀錄）",
        col_file="檔案", col_state="狀態",
        st_queued="待處理", st_running="轉錄中…", st_done="完成", st_fail="失敗",
        batch_prog="正在轉錄第 {i} 個檔案（共 {n} 個）：{name}",
        batch_done="已完成 {ok} 個檔案，共 {n} 個（{sec:.1f} 秒）",
        qc="字幕品質檢查…", qc_title="字幕品質檢查", qc_none="未發現字幕品質問題。",
        qc_found="發現 {n} 個問題", qc_fix="自動修正", qc_fixed="已修正 {n} 處並重新儲存字幕",
        qc_empty="目前沒有字幕可檢查", qc_close="關閉",
        qc_cue="段落", qc_issue="問題", qc_detail="詳細資訊",
        q_short="顯示時間太短（未滿 0.9 秒）", q_long="顯示時間太長（超過 7.5 秒）", q_cps="每秒字數過多",
        q_lines="超過兩行", q_overlap="與下一段重疊",
        t_off="時間偏移…", t_off_title="調整整份字幕的時間", t_off_lbl="調整量（毫秒，負數表示提前）",
        t_off_apply="套用", t_off_hint="例如 -350 表示整份字幕提前 0.35 秒",
        gloss="用詞表…", gloss_title="用詞表（原文=取代）", gloss_apply="儲存並套用",
        gloss_saved="已儲存用詞表", gloss_hint="每行一組，格式：原文=取代",
        to_trad="簡體 → 繁體", to_simp="繁體 → 簡體",
        cc_no="請先安裝 OpenCC：pip install opencc-python-reimplemented", cc_done="已轉換 {n} 個字元",
        preview="在影片上預覽字幕", burn="將字幕燒錄到影片…",
        burning="正在燒錄字幕，請稍候…", burn_done="已輸出：{name}",
        burn_no_video="這項功能只能用於影片。請選取影片檔。",
        burn_fail="字幕燒錄失敗",
        help_open="使用說明"),
    "zh-Hans": dict(
        menu_file="文件", menu_sub="字幕", menu_help="帮助",
        open_file="打开单个文件…", add_batch="加入批次（可多选）…", clear_batch="清空批次列表",
        quit="退出", recent="最近打开", no_recent="(暂无记录)",
        col_file="文件", col_state="状态",
        st_queued="待处理", st_running="转写中…", st_done="完成", st_fail="失败",
        batch_prog="第 {i}/{n} 个：{name}",
        batch_done="{ok}/{n} 个完成（{sec:.1f}s）",
        qc="字幕质量检查…", qc_title="字幕质量检查", qc_none="没有任何问题，可以直接交付。",
        qc_found="发现 {n} 个问题", qc_fix="自动修正", qc_fixed="已修正 {n} 处并重写字幕",
        qc_empty="目前没有字幕可检查", qc_close="关闭",
        qc_cue="段落", qc_issue="问题", qc_detail="详细信息",
        q_short="太短（<1s）", q_long="太长（>7.5s）", q_cps="每秒字数过多",
        q_lines="超过两行", q_overlap="与下一段重叠",
        t_off="时间偏移…", t_off_title="整体时间偏移", t_off_lbl="偏移毫秒（负数＝提前）",
        t_off_apply="应用", t_off_hint="例如 -350 表示整体提前 0.35 秒",
        gloss="用词表…", gloss_title="用词表（原文=替换）", gloss_apply="保存并应用",
        gloss_saved="用词表已保存，已应用到当前字幕", gloss_hint="一行一组，格式：原文=替换",
        to_trad="简体 → 繁体", to_simp="繁体 → 简体",
        cc_no="需要 opencc： pip install opencc-python-reimplemented", cc_done="已转换 {n} 个字",
        preview="字幕预览（叠在画面上）", burn="烧录字幕到视频…",
        burning="正在烧录字幕，请稍候…", burn_done="已输出 {name}",
        burn_no_video="烧录字幕需要视频文件（当前是音频）", burn_fail="烧录字幕失败",
        help_open="使用说明"),
    "en": dict(
        menu_file="File", menu_sub="Subtitles", menu_help="Help",
        open_file="Open a file…", add_batch="Add files to batch…", clear_batch="Clear batch list",
        quit="Exit", recent="Recent files", no_recent="(none yet)",
        col_file="File", col_state="Status",
        st_queued="queued", st_running="transcribing…", st_done="done", st_fail="failed",
        batch_prog="File {i}/{n}: {name}",
        batch_done="{ok}/{n} file(s) done ({sec:.1f}s)",
        qc="Check subtitle quality…", qc_title="Subtitle quality", qc_none="No issues found — ready to ship.",
        qc_found="{n} issue(s) found", qc_fix="Fix automatically", qc_fixed="Fixed {n} and rewrote subtitles",
        qc_empty="No subtitles to check", qc_close="Close",
        qc_cue="Cue", qc_issue="Issue", qc_detail="Details",
        q_short="too short (<1s)", q_long="too long (>7.5s)", q_cps="characters/second too high",
        q_lines="more than 2 lines", q_overlap="overlaps next cue",
        t_off="Time offset…", t_off_title="Shift all subtitles", t_off_lbl="Offset in ms (negative = earlier)",
        t_off_apply="Apply", t_off_hint="e.g. -350 shifts everything 0.35 s earlier",
        gloss="Glossary…", gloss_title="Glossary (from=to)", gloss_apply="Save and apply",
        gloss_saved="Glossary saved and applied to the current subtitles",
        gloss_hint="One pair per line: from=to",
        to_trad="Simplified → Traditional", to_simp="Traditional → Simplified",
        cc_no="opencc required: pip install opencc-python-reimplemented", cc_done="Converted {n} characters",
        preview="Preview subtitles on video", burn="Burn subtitles into video…",
        burning="Burning subtitles, please wait…", burn_done="Saved {name}",
        burn_no_video="Burning needs a video file (this is audio)", burn_fail="Burning failed",
        help_open="User guide"),
    "ja": dict(
        menu_file="ファイル", menu_sub="字幕", menu_help="ヘルプ",
        open_file="ファイルを開く…", add_batch="バッチに追加…", clear_batch="バッチを空にする",
        quit="終了", recent="最近開いたファイル", no_recent="(まだありません)",
        col_file="ファイル", col_state="状態",
        st_queued="待機", st_running="文字起こし中…", st_done="完了", st_fail="失敗",
        batch_prog="{i}/{n} 件目：{name}",
        batch_done="{ok}/{n} 件完了（{sec:.1f}s）",
        qc="字幕の品質チェック…", qc_title="字幕の品質チェック", qc_none="問題はありません。",
        qc_found="{n} 件の問題", qc_fix="自動修正", qc_fixed="{n} か所を修正して保存しました",
        qc_empty="チェックできる字幕がありません", qc_close="閉じる",
        qc_cue="字幕区間", qc_issue="問題", qc_detail="詳細",
        q_short="短すぎ（<1s）", q_long="長すぎ（>7.5s）", q_cps="1 秒あたりの文字数が多い",
        q_lines="3 行以上", q_overlap="次の字幕と重複",
        t_off="時間オフセット…", t_off_title="字幕全体をずらす", t_off_lbl="オフセット (ms・負で早める)",
        t_off_apply="適用", t_off_hint="例：-350 で 0.35 秒早くなります",
        gloss="用語表…", gloss_title="用語表（元=置換）", gloss_apply="保存して適用",
        gloss_saved="用語表を保存し、現在の字幕に適用しました", gloss_hint="1 行 1 組：元=置換",
        to_trad="簡体字 → 繁体字", to_simp="繁体字 → 簡体字",
        cc_no="opencc が必要です: pip install opencc-python-reimplemented",
        cc_done="{n} 文字を変換しました",
        preview="字幕プレビュー（映像に重ねる）", burn="字幕を映像に焼き込む…",
        burning="焼き込み中です…", burn_done="{name} を保存しました",
        burn_no_video="焼き込みには動画ファイルが必要です（現在は音声）", burn_fail="焼き込みに失敗",
        help_open="使い方"),
    "ko": dict(
        menu_file="파일", menu_sub="자막", menu_help="도움말",
        open_file="파일 열기…", add_batch="일괄 목록에 추가…", clear_batch="일괄 목록 비우기",
        quit="종료", recent="최근 파일", no_recent="(없음)",
        col_file="파일", col_state="상태",
        st_queued="대기", st_running="변환 중…", st_done="완료", st_fail="실패",
        batch_prog="{i}/{n}번째: {name}",
        batch_done="{ok}/{n}개 완료 ({sec:.1f}s)",
        qc="자막 품질 검사…", qc_title="자막 품질 검사", qc_none="문제가 없습니다.",
        qc_found="{n}개 문제 발견", qc_fix="자동 수정", qc_fixed="{n}곳을 수정해 저장했습니다",
        qc_empty="검사할 자막이 없습니다", qc_close="닫기",
        qc_cue="구간", qc_issue="문제", qc_detail="세부 정보",
        q_short="너무 짧음 (<1s)", q_long="너무 김 (>7.5s)", q_cps="초당 글자 수 초과",
        q_lines="3줄 이상", q_overlap="다음 자막과 겹침",
        t_off="시간 오프셋…", t_off_title="자막 전체 이동", t_off_lbl="오프셋(ms, 음수=앞당김)",
        t_off_apply="적용", t_off_hint="예: -350 이면 0.35초 앞당김",
        gloss="용어집…", gloss_title="용어집 (원문=변경)", gloss_apply="저장 후 적용",
        gloss_saved="용어집을 저장하고 현재 자막에 적용했습니다", gloss_hint="한 줄에 하나: 원문=변경",
        to_trad="간체 → 번체", to_simp="번체 → 간체",
        cc_no="opencc 필요: pip install opencc-python-reimplemented", cc_done="{n}자를 변환했습니다",
        preview="자막 미리보기(영상 위에 표시)", burn="영상에 자막 굽기…",
        burning="자막을 굽는 중입니다…", burn_done="{name} 저장 완료",
        burn_no_video="굽기에는 영상 파일이 필요합니다(현재는 오디오)", burn_fail="굽기 실패",
        help_open="사용 설명"),
}
for _c, _d in _TOOL_STRINGS.items():
    S[_c].update(_d)

# 翻譯目標語言（顯示名稱, 顯示代碼, Google 語言碼）
TR_TARGETS = [("繁體中文", "zh-Hant", "zh-TW"), ("简体中文", "zh-Hans", "zh-CN"),
              ("English", "en", "en"), ("日本語", "ja", "ja"), ("한국어", "ko", "ko")]


def ffmpeg_exe() -> str:
    """優先吃 bin\\ffmpeg.exe（可攜），其次 PATH 上的 ffmpeg。"""
    local = BASE / "bin" / "ffmpeg.exe"
    if local.is_file():
        return str(local)
    found = shutil.which(FFMPEG)
    if found:
        return found
    raise RuntimeError(NO_FFMPEG)


def extract_audio(video: Path) -> Path:
    """影片 → 16 kHz 單聲道 WAV（CrispASR 不吃影片容器）。"""
    dst = WORK / "in.wav"
    if dst.exists():
        dst.unlink()
    r = subprocess.run(
        [ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(video),
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dst)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode != 0 or not dst.exists():
        err = (r.stderr or "").strip()
        if "does not contain any stream" in err or "matches no streams" in err:
            raise RuntimeError(NO_AUDIO)  # 靜音影片：沒有音軌可轉
        raise RuntimeError(err[-800:] or "ffmpeg failed")
    return dst


def transcribe(audio: Path, model: str, lang: str, device: str):
    """同步跑一次轉錄；回傳 (合併輸出, json 路徑)。audio 會被複製成 ASCII 檔名。"""
    WORK.mkdir(exist_ok=True)
    if audio.suffix.lower() in VIDEO:
        src = extract_audio(audio)
    else:
        src = WORK / ("in" + audio.suffix.lower())
        shutil.copy2(audio, src)
    for old in WORK.glob("out.*"):
        old.unlink()
    # 字幕切段：-sp 在句末標點斷行，-ml 限制每行字數（中日韓用短一點）
    ml = 24 if lang in ("zh", "ja", "ko") else (32 if lang == "auto" else 42)
    cmd = [
        str(EXE), "-m", str(Path("models") / model), "--backend", BACKEND,
        "-f", str(Path("_work") / src.name), "-l", lang,
        "--gpu-backend", device, "-of", str(Path("_work") / "out"),
        "-ojf", "-otxt", "-osrt", "-ovtt",
        "-sp", "-ml", str(ml),
    ]
    global CURRENT
    # stdout 是轉錄文字，stderr 是統計與錯誤
    CURRENT = subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True,
                               encoding="utf-8", errors="replace",
                               creationflags=subprocess.CREATE_NO_WINDOW)
    out, err = CURRENT.communicate()
    if CURRENT.returncode != 0:
        raise RuntimeError((err or out or "").strip()[-800:])
    CURRENT = None
    return (out or "") + "\n" + (err or ""), WORK / "out.json"


CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uff66-\uff9f]")
# 斷句用的標點：Terminal 一定斷；Soft 只在句子太長時才斷（同 stable-ts / 廣播字幕規範）
TERMINAL = "。．.！!？?…‥"
SOFT = "，,、；;：:）)】」』"


def units_from_json(json_path: Path):
    """把 JSON 的 word/字級時間戳攤平成 [(start_ms, end_ms, text)]。"""
    data = json.loads(json_path.read_text(encoding="utf-8-sig"))
    units = []
    for seg in data.get("transcription", []):
        for w in seg.get("words") or []:
            txt = (w.get("text") or "").strip()
            if not txt:
                continue
            off = w.get("offsets") or {}
            s, e = off.get("from"), off.get("to")
            if s is None:  # 沒有 offsets 就用 centisecond 的 t0/t1
                s = int((w.get("t0") or 0) * 10)
                e = int((w.get("t1") or 0) * 10)
            units.append((int(s), int(e), txt))
    units.sort(key=lambda u: u[0])
    return units


def _span(group):
    return group[0][0] / 1000.0, group[-1][1] / 1000.0


def _group_text(group, cjk):
    return ("".join(t for _, _, t in group) if cjk
            else " ".join(t for _, _, t in group)).strip()


def _sentences(units, cjk, gap=0.5, max_dur=15.0):
    """第一階段：切句。句末標點、或停頓超過 gap 秒就斷（stable-ts 預設 0.5s）。"""
    out, cur = [], []
    for s, e, t in units:
        if cur and s - cur[-1][1] > gap * 1000:
            out.append(cur)
            cur = []
        cur.append((s, e, t))
        tail = t[-1:] if t else ""
        if tail in TERMINAL or (cur[0] and e - cur[0][0] > max_dur * 1000):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [g for g in out if _group_text(g, cjk)]


def _merge_tiny(groups, cjk, min_chars, min_dur=1.0):
    """第二階段：合併過短的段落（避免「ask not」這種一句兩字的字幕）。"""
    out = []
    for g in groups:
        if out:
            prev = out[-1]
            ptxt, p_dur = _group_text(prev, cjk), _span(prev)[1] - _span(prev)[0]
            if len(ptxt) < min_chars or p_dur < min_dur:
                out[-1] = prev + g
                continue
        out.append(list(g))
    # 尾巴太短就併回前一句
    if len(out) > 1:
        last = out[-1]
        if (len(_group_text(last, cjk)) < min_chars
                or _span(last)[1] - _span(last)[0] < min_dur):
            out[-2] = out[-2] + last
            out.pop()
    return out


def _split_long(group, cjk, max_chars, max_dur):
    """第三階段：太長就切。優先切在逗號類標點，其次切在接近中點的字/詞邊界。"""
    txt = _group_text(group, cjk)
    t0, t1 = _span(group)
    if len(txt) <= max_chars and t1 - t0 <= max_dur:
        return [group]

    mid = len(group) / 2
    best_i, best_score = None, 0.0
    for i in range(1, len(group)):
        left = _group_text(group[:i], cjk)
        right = _group_text(group[i:], cjk)
        if not left or not right:
            continue
        score = -abs(i - mid) / max(1.0, mid)          # 越靠中點越好
        if left[-1:] in SOFT:
            score += 0.6                                # 標點優先
        if cjk is False and left[-1:].isalnum() and i > 0:
            score -= 0.2                                # 英文不要切在單字中間
        if 0.2 <= i / len(group) <= 0.8 and score > best_score:
            best_i, best_score = i, score
    if best_i is None:
        best_i = max(1, len(group) // 2)
    return (_split_long(group[:best_i], cjk, max_chars, max_dur)
            + _split_long(group[best_i:], cjk, max_chars, max_dur))


def _wrap_all(text, width):
    """折成每行 ≤ width 的行（不限行數）。中日韓按字數、拉丁語系按空白斷詞。"""
    text = (text or "").strip()
    if not text:
        return []
    if CJK_RE.search(text):
        out, cur = [], ""
        for ch in text:
            if len(cur) >= width and ch not in "，。！？、；：）」』」":
                out.append(cur)
                cur = ""
            cur += ch
        if cur:
            out.append(cur)
        return out
    lines, cur = [], ""
    for w in text.split():
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    out = []
    for l in lines:                     # 單字本身就超長 → 硬切
        while len(l) > width:
            out.append(l[:width])
            l = l[width:].lstrip()
        out.append(l)
    return [l for l in out if l]


def wrap_lines(text, width):
    """把一段文字折成最多兩行（原文用；過長的話先被 _split_long 切過）。"""
    lines = _wrap_all(text, width)
    if len(lines) <= 2:
        return lines
    k = (len(lines) + 1) // 2           # 保險：萬一超出行數，均分兩行
    joiner = "" if CJK_RE.search(text) else " "
    return [joiner.join(lines[:k]), joiner.join(lines[k:])]


def build_cues(units, max_chars=None, max_dur=7.0, gap=0.5, min_dur=1.0):
    """把字級時間戳組成真正的字幕段落。

    流程照成熟工具（stable-ts 的 regroup + 廣播字幕規範）：
      1. 切句：句末標點、停頓 > 0.5s
      2. 併短：少於一行字數或短於 1 秒的句子併進鄰句
      3. 切長：超過兩行字數或 7 秒的句子，在逗號／中點切開
      4. 折行：每段最多兩行（中文 20 字、英文 42 字一行）
      5. 整時間：最短 1 秒、與下一段至少留 0.08 秒、不重疊
    """
    if not units:
        return []
    sample = units[:200]
    cjk = sum(1 for _, _, t in sample if CJK_RE.search(t)) > len(sample) * 0.3
    width = max_chars or (20 if cjk else 42)
    max_chars = width * 2                      # 一段最多兩行
    min_chars = 6 if cjk else 12

    groups = _sentences(units, cjk, gap=gap)
    groups = _merge_tiny(groups, cjk, min_chars, min_dur)
    split = []
    for g in groups:
        split.extend(_split_long(g, cjk, max_chars, max_dur))

    cues = []
    for g in split:
        txt = _group_text(g, cjk)
        if not txt:
            continue
        t0, t1 = _span(g)
        if t1 - t0 < min_dur:                   # 太短：往後借一點時間
            t1 = t0 + min_dur
        cues.append({"t0": t0, "t1": t1, "text": txt,
                     "lines": wrap_lines(txt, width)})

    for i, c in enumerate(cues):                # 不重疊、留 0.08s 空隙
        if i:
            prev = cues[i - 1]
            if c["t0"] < prev["t1"] + 0.08:
                prev["t1"] = max(prev["t0"] + 0.5, c["t0"] - 0.08)
        if c["t1"] <= c["t0"]:
            c["t1"] = c["t0"] + 0.5
    return cues


def ts_text(sec: float, sep: str = ",") -> str:
    """0.32 → 00:00:00,320"""
    ms = int(round(max(0.0, sec) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def render(cues, trs=None, bi=True) -> str:
    """右側全文面板：雙語時每段上方譯文、下方原文（與字幕檔一致）。"""
    out = []
    for i, c in enumerate(cues):
        head = f"[{ts_text(c['t0'], '.')} → {ts_text(c['t1'], '.')}]"
        t = trs[i] if trs and i < len(trs) else ""
        if t and bi:
            out.append(f"{head}  {t}")
            out.append(f"    {c['text']}")
        elif t:
            out.append(f"{head}  {t}")
        else:
            out.append(f"{head}  {c['text']}")
    return "\n".join(out)


def _write_text(path: Path, text: str):
    """手動寫檔：newline='' 才不會把我們自己的 CRLF 又轉一次。"""
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def write_subs(cues, base: Path, suffix: str = ""):
    """寫 SRT / VTT / TXT（UTF-8、CRLF）。base 不含副檔名，suffix 例如 '.zh-Hant'。"""
    name = base.name + suffix

    srt = []
    for i, c in enumerate(cues, 1):
        body = "\r\n".join(c.get("lines") or [c["text"]])
        srt.append(f"{i}\r\n{ts_text(c['t0'])} --> {ts_text(c['t1'])}\r\n{body}\r\n")
    _write_text(base.with_name(name + ".srt"), "\r\n".join(srt))

    vtt = ["WEBVTT\r\n"]
    for i, c in enumerate(cues, 1):
        body = "\r\n".join(c.get("lines") or [c["text"]])
        vtt.append(f"\r\n{i}\r\n{ts_text(c['t0'], '.')} --> "
                   f"{ts_text(c['t1'], '.')}\r\n{body}\r\n")
    _write_text(base.with_name(name + ".vtt"), "".join(vtt))

    _write_text(base.with_name(name + ".txt"),
                "\r\n".join(c["text"] for c in cues) + "\r\n")

    write_ass(cues, base.with_name(name + ".ass"), translated=False)


def write_translation(tcues, base: Path, suffix: str, bilingual: bool):
    """寫譯文字幕。bilingual=True：每段上方譯文、下方原文（各最多兩行）。"""
    name = base.name + suffix

    def body_of(c):
        lines = list(c.get("lines") or [c["text"]])
        if bilingual and c.get("src"):
            lines += list(c["src"])
        return lines

    srt = []
    for i, c in enumerate(tcues, 1):
        srt.append(f"{i}\r\n{ts_text(c['t0'])} --> {ts_text(c['t1'])}\r\n"
                   + "\r\n".join(body_of(c)) + "\r\n")
    _write_text(base.with_name(name + ".srt"), "\r\n".join(srt))

    vtt = ["WEBVTT\r\n"]
    for i, c in enumerate(tcues, 1):
        vtt.append(f"\r\n{i}\r\n{ts_text(c['t0'], '.')} --> "
                   f"{ts_text(c['t1'], '.')}\r\n" + "\r\n".join(body_of(c)) + "\r\n")
    _write_text(base.with_name(name + ".vtt"), "".join(vtt))

    blocks = ["\r\n".join(body_of(c)) for c in tcues]
    _write_text(base.with_name(name + ".txt"),
                ("\r\n\r\n" if bilingual else "\r\n").join(blocks) + "\r\n")

    write_ass(tcues, base.with_name(name + ".ass"), translated=True, bilingual=bilingual)


# --- ASS 字幕（雙語可以分開設定字級／顏色／位置）-----------------------------
ASS_HEAD = f"""[Script Info]
; {APP_TITLE}
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Orig,Microsoft YaHei,54,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2.5,1.2,2,60,60,42,1
Style: Tr,Microsoft YaHei,54,&H0000D7FF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2.5,1.2,2,60,60,104,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ASS_SAFE = str.maketrans({"\\": "＼", "{": "（", "}": "）"})


def _ass_time(sec: float) -> str:
    """0.32 → 0:00:00.32（ASS 用百分秒）"""
    cs = int(round(max(0.0, sec) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def write_ass(cues, path: Path, translated: bool = False, bilingual: bool = True):
    """寫 ASS。translated=True 時譯文用 Tr 樣式（在下方原文之上）。"""
    def clean(s):
        return s.translate(ASS_SAFE)

    ev = []
    for c in cues:
        t0, t1 = _ass_time(c["t0"]), _ass_time(c["t1"])
        body = "\\N".join(clean(l) for l in (c.get("lines") or [c["text"]]))
        if not translated:
            ev.append(f"Dialogue: 0,{t0},{t1},Orig,,0,0,0,,{body}")
            continue
        ev.append(f"Dialogue: 0,{t0},{t1},Tr,,0,0,0,,{body}")
        if bilingual and c.get("src"):
            src = "\\N".join(clean(l) for l in c["src"])
            ev.append(f"Dialogue: 0,{t0},{t1},Orig,,0,0,0,,{src}")
    _write_text(path, ASS_HEAD + "\r\n".join(ev) + "\r\n")


# --- 用詞表（固定專有名詞／人名譯法）----------------------------------------
GLOSSARY_HEAD = """# 用詞表：每行一組，格式為「原文=取代」。
# 以 # 開頭的行是註解，不會套用到字幕。
# 編輯後按「儲存並套用」即可更新目前的字幕。
# 例如：
# OpenAI=Open AI
# 台灣=臺灣
"""


def load_glossary(path: Path = GLOSSARY):
    """回傳 [(原文, 取代), ...]，長的先套用，避免短詞蓋掉長詞。"""
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        return []
    pairs = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        a, b = line.split("=", 1)
        if a.strip():
            pairs.append((a.strip(), b.strip()))
    pairs.sort(key=lambda p: -len(p[0]))
    return pairs


def apply_glossary(cues, pairs, width=None):
    """把用詞表的取代套到每一段，重新折行；沒中的段落完全不動。"""
    if not pairs:
        return cues
    out = []
    for c in cues:
        t = c["text"]
        for a, b in pairs:
            if a in t:
                t = t.replace(a, b)
        if t != c["text"]:
            c = dict(c, text=t, lines=wrap_lines(t, width or (20 if CJK_RE.search(t) else 42)))
        out.append(c)
    return out


# --- 字幕品質檢查 / 自動修正 ------------------------------------------------
def cue_cps(c) -> float:
    return len(c["text"]) / max(0.1, c["t1"] - c["t0"])


def quality_report(cues, cps_limit=None):
    """回傳 [(段號, 種類, 說明)]；種類：short / long / cps / lines / overlap。"""
    issues = []
    for i, c in enumerate(cues):
        d = c["t1"] - c["t0"]
        lim = cps_limit or (20.0 if CJK_RE.search(c["text"]) else 17.0)
        if d < 0.9:
            issues.append((i + 1, "short", f"{d:.2f}s"))
        if d > 7.5:
            issues.append((i + 1, "long", f"{d:.2f}s"))
        cps = cue_cps(c)
        if cps > lim * 1.05:
            issues.append((i + 1, "cps", f"{cps:.1f}/{lim:.0f}"))
        if len(c.get("lines") or []) > 2:
            issues.append((i + 1, "lines", str(len(c["lines"]))))
        if i + 1 < len(cues) and c["t1"] > cues[i + 1]["t0"] + 0.01:
            issues.append((i + 1, "overlap", ""))
    return issues


def _chunk_text(text: str, k: int):
    """把一段文字切成 k 塊；拉丁語系盡量切在空白處。"""
    text = text.strip()
    if k <= 1 or len(text) < 2:
        return [text]
    cjk = bool(CJK_RE.search(text))
    cuts = [round(len(text) * i / k) for i in range(1, k)]
    if not cjk:
        adj = []
        for pos in cuts:
            best = pos
            for off in range(0, 12):            # 往前找最近的空白
                if pos - off > 0 and text[pos - off - 1] == " ":
                    best = pos - off
                    break
            adj.append(best)
        cuts = sorted({c for c in adj if 0 < c < len(text)})
    parts, prev = [], 0
    for pos in cuts + [len(text)]:
        chunk = text[prev:pos].strip()
        if chunk:
            parts.append(chunk)
        prev = pos
    return parts or [text]


def split_cue(c, k: int, min_dur: float = 0.6):
    """一段切成 k 段，時間依字數比例分配。"""
    parts = _chunk_text(c["text"], k)
    if len(parts) <= 1:
        return [c]
    total = sum(len(p) for p in parts) or 1
    width = 20 if CJK_RE.search(c["text"]) else 42
    out, before = [], 0
    for p in parts:
        n = len(p)
        s = c["t0"] + (c["t1"] - c["t0"]) * before / total
        e = c["t0"] + (c["t1"] - c["t0"]) * (before + n) / total
        before += n
        if e - s < min_dur:
            e = s + min_dur
        out.append({"t0": s, "t1": e, "text": p, "lines": wrap_lines(p, width)})
    return out


def fix_cues(cues, cps_limit=None):
    """自動修正：太長／CPS 過高就切段，太短就延長，最後統一收重疊。回傳 (cues, 修正段數)。"""
    out, fixed = [], 0
    for i, c in enumerate(cues):
        nxt = cues[i + 1]["t0"] if i + 1 < len(cues) else None
        c = dict(c)
        c.setdefault("lines", wrap_lines(c["text"], 20 if CJK_RE.search(c["text"]) else 42))
        lim = cps_limit or (20.0 if CJK_RE.search(c["text"]) else 17.0)
        d = c["t1"] - c["t0"]
        need = len(c["text"]) / lim
        k = 1
        if d > 7.5:
            k = max(k, int(-(-d // 7.0)))
        if d > 0 and need > d * 1.05:
            k = max(k, int(-(-need // max(0.8, d)) ))
            if k > 1 and d / k < 1.0:
                k = max(1, int(d // 1.0))
        if len(c["lines"]) > 2:
            k = max(k, int(-(-len(c["lines"]) // 2)))
        if k > 1:
            parts = split_cue(c, k)
            if len(parts) > 1:
                fixed += 1
        else:
            parts = [c]

        for p in parts:
            if p["t1"] - p["t0"] < 1.0:
                end = p["t0"] + 1.0
                if nxt is not None:
                    end = min(end, nxt - 0.04)
                if end > p["t1"] + 0.001:
                    p["t1"] = end
                    fixed += 1
            out.append(p)

    for i in range(1, len(out)):                # 收重疊
        prev, cur = out[i - 1], out[i]
        if prev["t1"] > cur["t0"] - 0.04:
            prev["t1"] = max(prev["t0"] + 0.2, cur["t0"] - 0.04)
            fixed += 1
    return out, fixed


def shift_cues(cues, ms: int):
    """整份字幕平移 ms 毫秒（負數往前）。"""
    d = ms / 1000.0
    out = []
    for c in cues:
        t0 = max(0.0, c["t0"] + d)
        t1 = max(t0 + 0.2, c["t1"] + d)
        out.append(dict(c, t0=t0, t1=t1))
    return out


def copy_formats(audio: Path, stem: str, suffix: str, fmts):
    """把 _work\\<stem><suffix>.<ext> 複製到影音旁邊，只複製勾選的格式。"""
    saved = []
    for ext in fmts:
        src = WORK / (stem + suffix + ext)
        if not src.exists():
            continue
        dst = audio.with_name(f"{audio.stem}{suffix}{ext}")
        try:
            shutil.copy2(src, dst)
            saved.append(dst.name)
        except OSError:
            pass
    return saved


def _tr(mode: str):
    """opencc 轉換器；沒安裝就回 None（介面會提示）。"""
    try:
        import opencc
        return opencc.OpenCC(mode)
    except Exception:
        return None


def convert_cues(cues, mode: str):
    """簡繁轉換（s2t / t2s / s2twp / t2s）；回傳 (cues, 轉了幾個字)。"""
    cc = _tr(mode)
    if cc is None:
        return None, 0
    out, n = [], 0
    for c in cues:
        t = cc.convert(c["text"])
        if t != c["text"]:
            n += len(t)
            c = dict(c, text=t, lines=wrap_lines(t, 20 if CJK_RE.search(t) else 42))
        out.append(c)
    return out, n


# --- Google 翻譯（免費端點，不需要 API key）--------------------------------
GT_URL = "https://translate.googleapis.com/translate_a/single"


def gt_call(text: str, tl: str, sl: str = "auto", tries: int = 4) -> str:
    """呼叫 Google 翻譯。429（被限流）會等久一點再試，避免整個翻譯直接失敗。"""
    params = urllib.parse.urlencode({"client": "gtx", "dt": "t", "sl": sl, "tl": tl, "q": text})
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(GT_URL + "?" + params,
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            return "".join(seg[0] for seg in data[0] if seg and seg[0])
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:      # 限流：2 → 6 → 15 → 30 秒退避
                time.sleep([2, 6, 15, 30][min(i, 3)])
            else:
                time.sleep(1.5 * (i + 1))
        except Exception as e:      # 斷線 → 一般退避
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"translate failed: {last}")


def translate_lines(texts, tl: str, batch: int = 10, progress=None):
    """逐行翻譯。先合併成多行一次送（省請求），行數對不上就退回一行一請求。"""
    out = []
    for i in range(0, len(texts), batch):
        chunk = texts[i:i + batch]
        ok = False
        try:
            got = gt_call("\n".join(chunk), tl)
            parts = [p.strip() for p in got.split("\n")]
            if len(parts) == len(chunk) and all(parts):
                out.extend(parts)
                ok = True
        except Exception:
            ok = False
        if not ok:
            for t in chunk:
                try:
                    out.append(gt_call(t, tl).strip())
                except Exception:
                    out.append("")
                time.sleep(0.3)
        if progress:
            progress(min(1.0, (i + len(chunk)) / max(1, len(texts))))
        time.sleep(0.4)         # 免費端點別打太急，避免 429
    return out


CJK_TARGETS = {"zh-Hant", "zh-Hans", "ja", "ko"}


def translated_cues(cues, trs, target: str = "en"):
    """把譯文套回時間軸。譯文比原文長時，每兩行切一段，時間按字數比例分配。"""
    width = 20 if target in CJK_TARGETS else 42
    joiner = "" if target in CJK_TARGETS else " "
    out = []
    for c, t in zip(cues, trs):
        t = (t or "").strip()
        if not t:
            continue
        lines = _wrap_all(t, width)
        groups = [lines[i:i + 2] for i in range(0, len(lines), 2)]
        total = sum(len(l) for l in lines) or 1
        t0, t1 = c["t0"], c["t1"]
        before = 0
        for gi, g in enumerate(groups):
            if len(groups) == 1:
                s, e = t0, t1
            else:                        # 依字數比例把時間切給每一段
                n = sum(len(l) for l in g)
                s = t0 + (t1 - t0) * before / total
                e = t0 + (t1 - t0) * (before + n) / total
                before += n
                if e - s < 0.6:          # 太短看不到，補到 0.6 秒
                    e = s + 0.6
            # 雙語字幕：只有第一個子段帶原文，後面延續的段落不再重複貼原文
            src = (c.get("lines") or [c["text"]]) if gi == 0 else None
            out.append({"t0": s, "t1": e, "text": joiner.join(g),
                        "lines": g, "src": src})
    # 補時間可能造成重疊 → 統一收一次，保證不疊
    for i in range(1, len(out)):
        prev, cur = out[i - 1], out[i]
        if prev["t1"] > cur["t0"] - 0.04:
            prev["t1"] = max(prev["t0"] + 0.2, cur["t0"] - 0.04)
    return out


def ffplay_exe() -> str:
    """跟 ffmpeg 同一個資料夾的 ffplay（用來試聽單一段落）。"""
    exe = Path(ffmpeg_exe()).with_name("ffplay.exe")
    return str(exe) if exe.is_file() else "ffplay"


def _ffplay(src: Path, video: bool, extra):
    cmd = [ffplay_exe(), "-loglevel", "error", "-autoexit"] + extra + [str(src)]
    if not video:
        cmd.insert(1, "-nodisp")
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW)


def play_range(src: Path, t0: float, t1: float, video: bool):
    """播 src 的 [t0, t1] 這一段。"""
    dur = max(0.3, (t1 - t0) if t1 > t0 else 1.0)
    return _ffplay(src, video, ["-ss", f"{t0:.3f}", "-t", f"{dur:.3f}"])


def play_from(src: Path, t0: float, video: bool):
    """從 t0 播到檔尾（跟播用）。"""
    return _ffplay(src, video, ["-ss", f"{t0:.3f}"])


def selftest():
    audio = BASE / "samples" / "jfk.wav"
    model = sorted(p.name for p in MODELS.glob("*.gguf"))[0]
    _, js = transcribe(audio, model, "en", "vulkan")
    cues = build_cues(units_from_json(js))
    text = render(cues)
    assert "country" in text.lower(), f"unexpected transcript: {text!r}"
    assert len(cues) >= 2, f"should split into several cues, got {len(cues)}"

    # 翻譯的離線部分（折行、時間軸、寫檔）也要能驗，不依賴網路
    fake = ["第%d段譯文" % i for i in range(len(cues))]
    tcues = translated_cues(cues, fake, "zh-Hant")
    assert len(tcues) == len(cues)
    assert all(len(l) <= 20 for c in tcues for l in c["lines"])
    write_translation(tcues, WORK / "selftest", ".zh-Hant", True)
    body = (WORK / "selftest.zh-Hant.srt").read_text(encoding="utf-8")
    assert body.count("-->") == len(cues), "translated srt cue count mismatch"
    def _bodies(path):
        t = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        return [b.split("\n")[2:] for b in t.strip().split("\n\n")]

    srt = WORK / "selftest.zh-Hant.srt"
    b1 = _bodies(srt)
    assert b1[0] == ["第0段譯文", cues[0]["text"]], b1[0]   # 上譯文、下原文
    write_translation(tcues, WORK / "selftest", ".zh-Hant.only", False)
    b2 = _bodies(WORK / "selftest.zh-Hant.only.srt")
    assert b2[0] == ["第0段譯文"], b2[0]                  # 只留譯文

    # ASS：雙語要分兩個樣式（Tr 在上、Orig 在下）
    write_subs(cues, WORK / "selftest")
    ass = (WORK / "selftest.zh-Hant.ass").read_text(encoding="utf-8")
    assert "[V4+ Styles]" in ass and ",Tr," in ass and ",Orig," in ass
    assert ass.count("Dialogue:") >= 2 * len(cues)
    plain = (WORK / "selftest.ass").read_text(encoding="utf-8")
    assert "Style: Orig" in plain and ",Orig,," in plain

    # 品質檢查 / 自動修正 / 時間偏移 / 用詞表
    assert all(len(r) == 3 for r in quality_report(cues))
    fixed, _n = fix_cues(cues)
    assert len(fixed) >= len(cues)
    assert all(c["t1"] > c["t0"] + 0.1 for c in fixed)
    for a, b in zip(fixed, fixed[1:]):
        assert a["t1"] <= b["t0"] + 0.001, (a, b)

    sh = shift_cues(cues, -100000)
    assert sh[0]["t0"] == 0.0 and all(c["t0"] >= 0 for c in sh)
    back = shift_cues(cues, 350)
    assert abs(back[0]["t0"] - (cues[0]["t0"] + 0.35)) < 0.001

    g = apply_glossary(cues, [("Americans", "Citizens"), ("And so", "So")])
    assert "Citizens" in g[0]["text"] and "And so" not in g[0]["text"]
    assert all(len(c.get("lines") or []) <= 2 for c in g)

    cc, _ = convert_cues(cues, "s2t")       # 沒装 opencc 就回 None，不算失敗
    assert cc is None or len(cc) == len(cues)

    # 五種介面語言都要有新增的工具字串
    need = set(_TOOL_STRINGS["zh-Hant"]) | set(_TR_STRINGS["zh-Hant"])
    for code in S:
        miss = sorted(need - set(S[code]))
        assert not miss, (code, miss)

    print("selftest OK:", len(cues), "cues |", " ".join(text.split())[:120])

class App:
    def __init__(self, root):
        self.root = root
        self.ui = self._load_ui_lang()
        self.w = {}
        self.running = False
        self.q = queue.Queue()  # worker → UI：跨執行緒只走 queue，不碰 tkinter
        self.segs = []          # 目前這份轉錄的字幕分段
        self.playing_idx = None  # 正在試聽的分段索引
        self.trs = []           # 目前這份字幕的譯文（與 segs 對齊）
        self.tr_code = ""       # 目前譯文的語言代碼，例如 zh-Hant
        self.tr_idx = None      # 尚未手動選擇時，跟隨介面語言
        self.tr_busy = False
        self.tr_gen = 0         # 每次重新翻譯 +1，舊結果直接丟棄
        self.tq = queue.Queue()  # 翻譯執行緒 → UI
        self.src_lang = ""      # 這份轉錄的來源語言（同語言就不送翻譯）
        self.tcues = []         # 已切好時間軸/折行的譯文字幕（切換模式時重用）
        self.batch = []         # 批次清單：[{"path","cues","trs","code","src","state"}]
        self.cur = 0            # 目前顯示的是第幾個檔
        self.gloss = load_glossary()
        root.geometry("1040x700")
        root.minsize(900, 560)

        top = ttk.Frame(root, padding=10)
        top.pack(fill="x")

        self.w["model_l"] = ttk.Label(top)
        self.w["model_l"].grid(row=0, column=0, sticky="w")
        self.model = ttk.Combobox(top, state="readonly", width=34,
                                  values=sorted(p.name for p in MODELS.glob("*.gguf")))
        if self.model["values"]:
            self.model.current(0)
        self.model.grid(row=0, column=1, sticky="we", padx=(6, 16))

        self.w["audio_l"] = ttk.Label(top)
        self.w["audio_l"].grid(row=0, column=2, sticky="w")
        self.lang = ttk.Combobox(top, state="readonly", width=13)
        self.lang.grid(row=0, column=3, sticky="we", padx=(6, 16))

        self.w["device_l"] = ttk.Label(top)
        self.w["device_l"].grid(row=0, column=4, sticky="w")
        self.device = ttk.Combobox(top, state="readonly", width=8, values=["vulkan", "cpu"])
        self.device.current(0)
        self.device.grid(row=0, column=5, padx=(6, 16))

        self.w["ui_l"] = ttk.Label(top)
        self.w["ui_l"].grid(row=0, column=6, sticky="w")
        self.uicb = ttk.Combobox(top, state="readonly", width=10,
                                 values=[n for n, _ in UI_LANGS])
        self.uicb.grid(row=0, column=7, padx=6)
        self.uicb.bind("<<ComboboxSelected>>", self.on_ui_lang)

        row = ttk.Frame(root, padding=(10, 0))
        row.pack(fill="x")
        self.path = tk.StringVar()
        ttk.Entry(row, textvariable=self.path).pack(side="left", fill="x", expand=True)
        self.w["pick"] = ttk.Button(row, command=self.pick)
        self.w["pick"].pack(side="left", padx=6)
        self.w["start"] = ttk.Button(row, command=self.start)
        self.w["start"].pack(side="left")
        self.w["stop"] = ttk.Button(row, command=self.halt, state="disabled")
        self.w["stop"].pack(side="left", padx=6)

        bar = ttk.Frame(root, padding=(10, 8))
        bar.pack(fill="x")
        self.pb = ttk.Progressbar(bar, mode="indeterminate")
        self.pb.pack(fill="x")
        self.status_var = tk.StringVar()
        ttk.Label(root, textvariable=self.status_var, padding=(10, 0)).pack(fill="x")

        body = ttk.Frame(root, padding=10)
        body.pack(fill="both", expand=True)
        pan = ttk.Panedwindow(body, orient="horizontal")
        pan.pack(fill="both", expand=True)
        self.pan = pan

        left = ttk.Panedwindow(pan, orient="vertical")
        filebox = ttk.Frame(left)
        self.files_tree = ttk.Treeview(filebox, columns=("name", "state"),
                                       show="headings", selectmode="browse", height=4)
        self.files_tree.column("name", width=330, stretch=True, anchor="w")
        self.files_tree.column("state", width=120, stretch=False, anchor="w")
        fsb = ttk.Scrollbar(filebox, command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=fsb.set)
        fsb.pack(side="right", fill="y")
        self.files_tree.pack(side="left", fill="both", expand=True)
        self.files_tree.bind("<<TreeviewSelect>>", self.on_file_sel)
        left.add(filebox, weight=1)

        segbox = ttk.Frame(left)
        self.tree = ttk.Treeview(segbox, columns=("time", "text", "tr"),
                                 show="headings", selectmode="browse")
        self.tree.column("time", width=186, stretch=False, anchor="w")
        self.tree.column("text", width=195, stretch=True, anchor="w")
        self.tree.column("tr", width=195, stretch=True, anchor="w")
        self.tree.tag_configure("playing", background="#ffe9a3")
        tsb = ttk.Scrollbar(segbox, command=self.tree.yview)
        self.tree.configure(yscrollcommand=tsb.set)
        tsb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", self.play_selected)
        self.tree.bind("<Return>", self.play_selected)
        left.add(segbox, weight=4)
        pan.add(left, weight=3)

        right = ttk.Frame(pan)
        self.text = tk.Text(right, wrap="word", font=("Consolas", 11))
        sb = ttk.Scrollbar(right, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        pan.add(right, weight=2)

        segbar = ttk.Frame(root, padding=(10, 0))
        segbar.pack(fill="x")
        self.w["play_seg"] = ttk.Button(segbar, command=self.play_selected)
        self.w["play_seg"].pack(side="left")
        self.loop = tk.BooleanVar(value=False)
        self.w["loop"] = ttk.Checkbutton(segbar, variable=self.loop)
        self.w["loop"].pack(side="left", padx=8)
        self.w["play_stop"] = ttk.Button(segbar, command=self.stop_play)
        self.w["play_stop"].pack(side="left")
        self.w["copy_seg"] = ttk.Button(segbar, command=self.copy_segment)
        self.w["copy_seg"].pack(side="left", padx=8)

        trbar = ttk.Frame(root, padding=(10, 6, 10, 0))
        trbar.pack(fill="x")
        self.tr_on = tk.BooleanVar(value=True)
        self.w["tr_on"] = ttk.Checkbutton(trbar, variable=self.tr_on,
                                          command=self.on_tr_toggle)
        self.w["tr_on"].pack(side="left")
        self.w["tr_l"] = ttk.Label(trbar)
        self.w["tr_l"].pack(side="left", padx=(8, 0))
        self.trcb = ttk.Combobox(trbar, state="readonly", width=11)
        self.trcb.pack(side="left", padx=6)
        self.trcb.bind("<<ComboboxSelected>>", self.on_tr_sel)
        self.tr_mode = tk.StringVar(value="bi")
        self.w["tr_bi"] = ttk.Radiobutton(trbar, variable=self.tr_mode, value="bi",
                                          command=self.on_tr_mode)
        self.w["tr_bi"].pack(side="left", padx=(10, 0))
        self.w["tr_only"] = ttk.Radiobutton(trbar, variable=self.tr_mode, value="only",
                                            command=self.on_tr_mode)
        self.w["tr_only"].pack(side="left", padx=(10, 0))
        self.w["translate"] = ttk.Button(trbar, command=self.apply_translation)
        self.w["translate"].pack(side="left", padx=12)
        self.tr_note = ttk.Label(trbar, foreground="#666")
        self.tr_note.pack(side="left")
        self._load_tr_cfg()
        self._sync_tr_state()

        fmtbar = ttk.Frame(root, padding=(10, 6, 10, 0))
        fmtbar.pack(fill="x")
        self.w["fmt_l"] = ttk.Label(fmtbar)
        self.w["fmt_l"].pack(side="left")
        self.fmt = {}
        for ext in FMT_EXTS:
            self.fmt[ext] = tk.BooleanVar(value=(ext == ".srt"))
            self.w["fmt" + ext] = ttk.Checkbutton(fmtbar, variable=self.fmt[ext],
                                                  text=ext.lstrip(".").upper(),
                                                  command=self.on_fmt)
            self.w["fmt" + ext].pack(side="left", padx=(8, 0))
        self.fmt_note = ttk.Label(fmtbar, foreground="#666")
        self.fmt_note.pack(side="left", padx=10)
        self._load_fmt()

        foot = ttk.Frame(root, padding=(10, 0, 10, 10))
        foot.pack(fill="x")
        self.w["open"] = ttk.Button(foot, command=self.open_folder)
        self.w["open"].pack(side="left")
        self.w["copy"] = ttk.Button(foot, command=self.copy)
        self.w["copy"].pack(side="left", padx=6)
        self.w["hint"] = ttk.Label(foot, foreground="#666")
        self.w["hint"].pack(side="left", padx=12)

        self.build_audio_langs()
        self.build_tr_targets()
        self.retranslate()
        self.root.after(150, self._init_sash)
        self._init_dnd()
        root.protocol("WM_DELETE_WINDOW", self.quit)

    def _init_sash(self):
        """左邊清單有三欄，預設給它約 57% 寬，不然譯文欄會被擠掉。"""
        try:
            self.pan.sashpos(0, max(430, int(self.pan.winfo_width() * 0.57)))
        except tk.TclError:
            pass

    def quit(self):
        self.stop_play(quiet=True)
        global CURRENT
        if CURRENT and CURRENT.poll() is None:
            CURRENT.terminate()
        self.root.destroy()

    # --- 介面語言 -------------------------------------------------------
    def _load_ui_lang(self):
        try:
            code = LANG_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            code = ""
        return code if code in S else "zh-Hant"

    def t(self, key):
        return S[self.ui][key]

    def on_ui_lang(self, _evt=None):
        for name, code in UI_LANGS:
            if name == self.uicb.get():
                self.ui = code
                break
        self.uicb.set(dict((c, n) for n, c in UI_LANGS)[self.ui])
        WORK.mkdir(exist_ok=True)
        LANG_FILE.write_text(self.ui, encoding="utf-8")
        self.build_audio_langs()
        self.retranslate()

    def build_audio_langs(self):
        cur = self.lang.get()
        labels = [self.t("auto") if code == "auto" else name for name, code in AUDIO_LANGS]
        self.lang.configure(values=labels)
        self.lang.current(labels.index(cur) if cur in labels else 0)

    def build_tr_targets(self):
        """翻譯目標下拉（只有語言；開不開翻譯由旁邊的勾選框決定）。"""
        self.trcb.configure(values=[n for n, _, _ in TR_TARGETS])
        index = self.tr_idx
        if index is None:
            index = next((i for i, (_, code, _) in enumerate(TR_TARGETS) if code == self.ui), 0)
        self.trcb.current(index)

    def tr_target(self):
        """回傳 (顯示代碼, Google 語言碼)；未勾選翻譯回 None。"""
        if not self.tr_on.get():
            return None
        _, code, google_code = TR_TARGETS[self.trcb.current()]
        return code, google_code

    # --- 翻譯設定：勾選開關、目標語言、雙語/只譯文，記在 _work\tr_cfg.txt ---
    def _load_tr_cfg(self):
        try:
            parts = TR_CFG.read_text(encoding="utf-8").split()
        except OSError:
            parts = []
        if len(parts) >= 3:
            self.tr_on.set(parts[0] == "1")
            try:
                index = int(parts[1])
            except ValueError:
                index = -1
            self.tr_idx = index if 0 <= index < len(TR_TARGETS) else None
            self.tr_mode.set(parts[2] if parts[2] in ("bi", "only") else "bi")

    def _save_tr_cfg(self):
        try:
            WORK.mkdir(exist_ok=True)
            target = "auto" if self.tr_idx is None else self.tr_idx
            TR_CFG.write_text(f"{int(self.tr_on.get())} {target} {self.tr_mode.get()}",
                              encoding="utf-8")
        except OSError:
            pass

    def _sync_tr_state(self):
        """沒勾翻譯時，語言與模式都不給動。"""
        on = self.tr_on.get()
        self.trcb.configure(state="readonly" if on else "disabled")
        for k in ("tr_bi", "tr_only"):
            self.w[k].configure(state="normal" if on else "disabled")
        self.w["translate"].configure(state="normal" if on and not self.tr_busy
                                      and not getattr(self, "running", False)
                                      else "disabled")

    def on_tr_toggle(self):
        self._sync_tr_state()
        self._save_tr_cfg()
        if not self.tr_on.get():          # 取消勾選：畫面回到原文，檔案不動
            self.tr_gen += 1
            self.tr_busy = False
            self.trs, self.tr_code, self.tcues = [], "", []
            self.tr_note.configure(text="")
            if self.segs:
                self.fill_segments(self.segs)
                self.text.delete("1.0", "end")
                self.text.insert("1.0", render(self.segs))
            return
        if self.segs:
            self.apply_translation()

    def on_tr_mode(self):
        self._save_tr_cfg()
        if not self.segs:
            return
        if self.trs:                      # 只是換呈現方式：重寫檔案，不重打 API
            saved = self._save_translation()
            self.fill_segments(self.segs, self.trs)
            self._show_panel()
            self.status_var.set(self.t("tr_done").format(
                n=len([x for x in self.trs if x]), files=", ".join(saved) or "-"))
        elif self.tr_on.get():
            self.apply_translation()

    # --- 輸出格式 -------------------------------------------------------
    def chosen_formats(self):
        """至少要輸出 SRT；使用者把全部都取消時自動退回 SRT。"""
        exts = [e for e in FMT_EXTS if self.fmt[e].get()]
        return exts or [".srt"]

    def _load_fmt(self):
        try:
            parts = FMT_CFG.read_text(encoding="utf-8").split(",")
        except OSError:
            parts = ["srt"]
        got = {"." + p.strip().lower() for p in parts if p.strip()}
        for ext in FMT_EXTS:
            self.fmt[ext].set(ext in got)
        if not any(self.fmt[e].get() for e in FMT_EXTS):
            self.fmt[".srt"].set(True)

    def _save_fmt(self):
        try:
            WORK.mkdir(exist_ok=True)
            FMT_CFG.write_text(",".join(e.lstrip(".") for e in self.chosen_formats()),
                               encoding="utf-8")
        except OSError:
            pass

    def on_fmt(self):
        """改格式不用重轉：中間檔都在 _work，直接補寫/補複製到影音旁邊。"""
        self._save_fmt()
        self.fmt_note.configure(text="")
        if not self.segs:
            return
        saved = self._copy_out("")
        if self.trs and self.tr_code:
            saved += self._copy_out("." + self.tr_code)
        self.fmt_note.configure(text=", ".join(saved))

    def _copy_out(self, suffix: str):
        """把 _work 的中間檔複製到影音旁邊，只複製勾選的格式。"""
        audio = self._cur_path()
        if not audio or not audio.is_file():
            return []
        return copy_formats(audio, self._stem(), suffix, self.chosen_formats())

    def _show_panel(self):
        self.text.delete("1.0", "end")
        if not self.segs:
            self.text.insert("1.0", self.t("no_speech"))
            return
        self.text.insert("1.0", render(self.segs, self.trs or None,
                                       bi=self.tr_mode.get() == "bi"))

    def _save_translation(self):
        """把目前譯文寫成 <名字>.<語言>.srt/.vtt/.txt 並複製勾選的格式到影音旁邊。"""
        self.tcues = translated_cues(self.segs, self.trs, self.tr_code)
        write_translation(self.tcues, WORK / self._stem(), "." + self.tr_code,
                          self.tr_mode.get() == "bi")
        return self._copy_out("." + self.tr_code)

    def retranslate(self):
        self.root.title(APP_TITLE)
        self.w["model_l"].configure(text=self.t("model"))
        self.w["audio_l"].configure(text=self.t("audio_lang"))
        self.w["device_l"].configure(text=self.t("device"))
        self.w["ui_l"].configure(text=self.t("ui_lang"))
        self.w["pick"].configure(text=self.t("pick"))
        self.w["start"].configure(text=self.t("start"))
        self.w["stop"].configure(text=self.t("stop"))
        self.w["open"].configure(text=self.t("open_folder"))
        self.w["copy"].configure(text=self.t("copy"))
        self.w["hint"].configure(text=self.t("hint"))
        self.w["play_seg"].configure(text=self.t("play_seg"))
        self.w["loop"].configure(text=self.t("loop_seg"))
        self.w["play_stop"].configure(text=self.t("play_stop"))
        self.w["copy_seg"].configure(text=self.t("copy_seg"))
        self.w["tr_on"].configure(text=self.t("tr_on"))
        self.w["tr_l"].configure(text=self.t("tr_to"))
        self.w["tr_bi"].configure(text=self.t("tr_bi"))
        self.w["tr_only"].configure(text=self.t("tr_only"))
        self.w["translate"].configure(text=self.t("tr_btn"))
        self.w["fmt_l"].configure(text=self.t("fmt_l"))
        self.build_tr_targets()
        self.tree.heading("time", text=self.t("col_time"))
        self.tree.heading("text", text=self.t("col_text"))
        self.tree.heading("tr", text=self.t("col_tr"))
        self.files_tree.heading("name", text=self.t("col_file"))
        self.files_tree.heading("state", text=self.t("col_state"))
        self._make_menubar()
        if self.batch:
            self.fill_files()
        self.uicb.set(dict((c, n) for n, c in UI_LANGS)[self.ui])
        if not self.status_var.get() or self.status_var.get() in \
                [v["ready"] for v in S.values()] + [v["stopped"] for v in S.values()]:
            self.status_var.set(self.t("ready"))

    # --- 動作 -----------------------------------------------------------
    def pick(self):
        f = filedialog.askopenfilename(
            title=self.t("open_file"), initialdir=self._last_dir(),
            filetypes=[(self.t("picker"), f"{AUDIO_EXT} {VIDEO_EXT}"),
                       (self.t("all_files"), "*.*")])
        if f:
            p = Path(f)
            self.path.set(f)
            self.batch = [{"path": p, "cues": [], "trs": [], "code": "", "src": "",
                           "state": "queued"}]
            self.cur = 0
            self.fill_files()
            self._remember_dir(p)

    # --- 翻譯 -----------------------------------------------------------
    def on_tr_sel(self, _evt=None):
        self.tr_idx = self.trcb.current()
        self._save_tr_cfg()
        if self.segs and self.tr_on.get():
            self.apply_translation()          # 換語言就重翻，不用再按鈕

    def apply_translation(self):
        """把目前字幕丟去 Google 翻譯，回來後同時更新清單、右側面板與檔案。"""
        if not self.tr_on.get():
            return
        if not self.segs:
            self.status_var.set(self.t("tr_none"))
            return
        target = self.tr_target()
        self.tr_gen += 1
        token = self.tr_gen

        if target is None:                    # 沒勾翻譯 → 清掉譯文
            self.tr_busy = False
            self.trs, self.tr_code, self.tcues = [], "", []
            self.fill_segments(self.segs)
            self._show_panel()
            self.tr_note.configure(text="")
            return

        code, gt = target
        if self.src_lang and code == self.src_lang:   # 目標＝來源語言，不必翻
            self.tr_busy = False
            self.trs = [c["text"] for c in self.segs]
            self.tr_code = code
            self.fill_segments(self.segs, self.trs)
            self._show_panel()
            self.tr_note.configure(text="")
            self.status_var.set(self.t("ready"))
            return
        texts = [c["text"] for c in self.segs]
        self.tr_busy = True
        self._sync_tr_state()
        self.status_var.set(self.t("tr_doing"))
        self.tr_note.configure(text="0%")

        def work():
            try:
                def prog(p):
                    self.tq.put(("prog", token, int(p * 100)))
                trs = translate_lines(texts, gt, progress=prog)
                self.tq.put(("done", token, code, trs))
            except Exception as e:
                self.tq.put(("fail", token, str(e)))

        threading.Thread(target=work, daemon=True).start()
        self.root.after(200, self._poll_tr)

    def _poll_tr(self):
        """翻譯專用輪詢；用 token 丟掉過期結果（連續切語言時不會互相蓋掉）。"""
        while True:
            try:
                msg = self.tq.get_nowait()
            except queue.Empty:
                break
            if msg[1] != self.tr_gen:
                continue
            if msg[0] == "prog":
                self.tr_note.configure(text=f"{msg[2]}%")
            elif msg[0] == "done":
                self._tr_done(msg[2], msg[3])
            elif msg[0] == "fail":
                self.tr_busy = False
                self._sync_tr_state()
                self.tr_note.configure(text="")
                self.status_var.set(self.t("tr_429") if "429" in msg[2]
                                    else self.t("tr_fail"))
        if self.tr_busy:
            self.root.after(200, self._poll_tr)

    def _tr_done(self, code, trs):
        self.tr_busy = False
        self._sync_tr_state()
        self.tr_note.configure(text="")
        if not trs or not any(trs):
            self.status_var.set(self.t("tr_fail"))
            return
        self.tr_code = code
        self.trs = trs
        saved = self._save_translation()
        if self.batch and 0 <= self.cur < len(self.batch):
            self.batch[self.cur]["trs"] = trs
            self.batch[self.cur]["code"] = code
        self.fill_segments(self.segs, trs)
        self._show_panel()
        self.status_var.set(self.t("tr_done").format(
            n=len([t for t in trs if t]), files=", ".join(saved) or "-"))

    # --- 批次 / 選檔 -----------------------------------------------------
    def _cur_path(self):
        if self.batch and 0 <= self.cur < len(self.batch):
            return self.batch[self.cur]["path"]
        p = self.path.get()
        return Path(p) if p else None

    def _stem(self):
        """每檔一個中間檔名，批次處理時不會互相蓋掉。"""
        return ("out_%d" % self.cur) if self.batch else "out"

    def _last_dir(self):
        try:
            d = LAST_DIR.read_text(encoding="utf-8").strip()
            if d and Path(d).is_dir():
                return d
        except OSError:
            pass
        return str(BASE)

    def _remember_dir(self, p: Path):
        try:
            WORK.mkdir(exist_ok=True)
            LAST_DIR.write_text(str(p.parent), encoding="utf-8")
        except OSError:
            pass
        self._add_recent(p)

    def _load_recent(self):
        try:
            return [l.strip() for l in RECENT.read_text(encoding="utf-8").splitlines()
                    if l.strip()]
        except OSError:
            return []

    def _add_recent(self, p: Path):
        items = [str(p.resolve())] + [x for x in self._load_recent()
                                      if x.lower() != str(p.resolve()).lower()]
        try:
            WORK.mkdir(exist_ok=True)
            RECENT.write_text("\n".join(items[:8]) + "\n", encoding="utf-8")
        except OSError:
            pass

    def fill_files(self):
        self._filling = True
        self.files_tree.delete(*self.files_tree.get_children())
        for i, b in enumerate(self.batch):
            self.files_tree.insert("", "end", iid=str(i),
                                   values=(b["path"].name,
                                           self.t("st_" + b.get("state", "queued"))))
        if self.batch:
            self.files_tree.selection_set(str(min(self.cur, len(self.batch) - 1)))
        self._filling = False

    def _set_state(self, i, state):
        if not (0 <= i < len(self.batch)):
            return
        self.batch[i]["state"] = state
        iid = str(i)
        if self.files_tree.exists(iid):
            self.files_tree.item(iid, values=(self.batch[i]["path"].name,
                                              self.t("st_" + state)))

    def on_file_sel(self, _evt=None):
        if getattr(self, "_filling", False):
            return
        sel = self.files_tree.selection()
        if not sel:
            return
        i = int(sel[0])
        if 0 <= i < len(self.batch):
            self._show_file(i)

    def _show_file(self, i):
        b = self.batch[i]
        self.cur = i
        if not self.files_tree.exists(str(i)):
            return
        self.path.set(str(b["path"]))
        self.src_lang = b.get("src", "")
        self.trs = list(b.get("trs") or [])
        self.tr_code = b.get("code", "")
        self.tcues = []
        self.fill_segments(b["cues"], self.trs)
        self._show_panel()

    def add_batch(self):
        files = filedialog.askopenfilenames(
            title=self.t("add_batch"), initialdir=self._last_dir(),
            filetypes=[(self.t("picker"), f"{AUDIO_EXT} {VIDEO_EXT}"),
                       (self.t("all_files"), "*.*")])
        if not files:
            return
        for f in files:
            p = Path(f)
            if any(b["path"] == p for b in self.batch):
                continue
            self.batch.append({"path": p, "cues": [], "trs": [], "code": "",
                               "src": "", "state": "queued"})
        self._remember_dir(Path(files[0]))
        if not self.path.get():
            self.path.set(files[0])
        self.cur = 0
        self.fill_files()

    def clear_batch(self):
        self.batch = []
        self.cur = 0
        self.fill_files()

    # --- 拖放 -----------------------------------------------------------
    def _init_dnd(self):
        try:
            from tkinterdnd2 import DND_FILES
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass                        # 沒裝 tkinterdnd2 就只用選檔

    def _on_drop(self, evt):
        try:
            paths = [Path(p) for p in self.root.tk.splitlist(evt.data)]
        except Exception:
            paths = [Path(evt.data.strip("{}"))]
        paths = [p for p in paths if p.is_file()]
        if not paths:
            return
        self.batch = [{"path": p, "cues": [], "trs": [], "code": "", "src": "",
                       "state": "queued"} for p in paths]
        self.cur = 0
        self.path.set(str(paths[0]))
        self._remember_dir(paths[0])
        self.fill_files()
        self.status_var.set(self.t("st_queued") + f"  ({len(paths)})")

    # --- 主流程 ---------------------------------------------------------
    def audio_code(self):
        labels = [self.t("auto") if c == "auto" else n for n, c in AUDIO_LANGS]
        return dict(zip(labels, [c for _, c in AUDIO_LANGS])).get(self.lang.get(), "auto")

    def _start_files(self):
        if self.batch:
            out = [b["path"] for b in self.batch]
        else:
            out = [Path(self.path.get())] if self.path.get() else []
        return [p for p in out if p.is_file()]

    def start(self):
        files = self._start_files()
        if not files:
            messagebox.showwarning("Cohere Transcribe", self.t("need_file"))
            return
        if not self.model.get():
            messagebox.showwarning("Cohere Transcribe", self.t("need_model"))
            return
        code = self.audio_code()
        if code != "auto":
            self.src_lang = code
        # 先把 widget 值抓下來，worker 執行緒不碰 tkinter
        model, device = self.model.get(), self.device.get()
        fmts = self.chosen_formats()
        tr = self.tr_target()
        tr_bi = self.tr_mode.get() == "bi"
        self.gloss = load_glossary()

        self.batch = [{"path": p, "cues": [], "trs": [], "code": "", "src": "",
                       "state": "queued"} for p in files]
        self.cur = 0
        self.path.set(str(files[0]))
        self.fill_files()
        self.text.delete("1.0", "end")
        self.fill_segments([])
        self.pb.start(12)
        self.running = True
        self.tr_busy = False
        self.w["start"].configure(state="disabled")
        self.w["stop"].configure(state="normal")
        self._sync_tr_state()
        self.status_var.set(self.t("loading"))
        self.t0 = time.time()
        while not self.q.empty():       # 清掉上一次殘留
            self.q.get_nowait()
        self.root.after(300, self._tick)
        threading.Thread(target=self._worker,
                         args=(files, code, model, device, fmts, tr, tr_bi),
                         daemon=True).start()

    def _tick(self):
        """UI 執行緒每 300ms 巡一次 queue：worker 只丟訊息，絕不直接碰 tkinter。"""
        while True:
            try:
                msg = self.q.get_nowait()
            except queue.Empty:
                break
            kind = msg[0]
            if kind == "file":
                self._set_state(msg[1], "running")
                self.status_var.set(self.t("batch_prog").format(
                    i=msg[1] + 1, n=len(self.batch),
                    name=self.batch[msg[1]]["path"].name))
            elif kind == "file_done":
                self._file_done(*msg[1:])
            elif kind == "file_fail":
                self._set_state(msg[1], "fail")
                self.status_var.set("%s: %s" % (self.batch[msg[1]]["path"].name,
                                                self._err_text(msg[2])[:100]))
            elif kind == "tr_done":
                self._tr_file_done(*msg[1:])
            elif kind == "tr_prog":
                self.tr_note.configure(text=f"{msg[2]}%")
            elif kind == "tr_fail":
                self.tr_note.configure(text="")
                self.status_var.set(self.t("tr_429") if "429" in msg[2]
                                    else self.t("tr_fail"))
            elif kind == "all_done":
                self._all_done()
            elif kind == "fail":
                self.fail(msg[1])
        if not self.running:
            return
        self.root.after(300, self._tick)

    def _worker(self, files, code, model, device, fmts, tr, tr_bi):
        try:
            for i, audio in enumerate(files):
                if not self.running:
                    break
                self.q.put(("file", i))
                stem = "out_%d" % i
                try:
                    out, js = transcribe(audio, model, code, device)
                    cues = apply_glossary(build_cues(units_from_json(js)), self.gloss)
                    write_subs(cues, WORK / stem)   # 用自己的切段覆蓋引擎的 srt/vtt
                    saved = copy_formats(audio, stem, "", fmts)
                    stat = [l for l in out.strip().splitlines() if "transcribed" in l]
                    stat = stat[-1].split(": ", 1)[-1].strip() if stat else ""
                    self.q.put(("file_done", i, cues, stat, saved, code))
                except Exception as e:
                    self.q.put(("file_fail", i, str(e)))
                    continue
                if not tr or not cues or not self.running:
                    continue
                tcode, gt = tr
                try:
                    if code == tcode:       # 目標＝來源語言，不必翻
                        self.q.put(("tr_done", i, [c["text"] for c in cues], [], tcode))
                        continue

                    def prog(p, i=i):
                        self.q.put(("tr_prog", i, int(p * 100)))

                    trs = translate_lines([c["text"] for c in cues], gt, progress=prog)
                    if not any(trs):
                        raise RuntimeError("empty")
                    tcues = translated_cues(cues, trs, tcode)
                    write_translation(tcues, WORK / stem, "." + tcode, tr_bi)
                    s2 = copy_formats(audio, stem, "." + tcode, fmts)
                    self.q.put(("tr_done", i, trs, s2, tcode))
                except Exception as e:
                    self.q.put(("tr_fail", i, str(e)))
            self.q.put(("all_done",))
        except Exception as e:  # 任何失敗都要回到 UI，不要讓執行緒靜默死掉
            self.q.put(("fail", str(e)))

    def _file_done(self, i, cues, stat, saved, code):
        b = self.batch[i]
        b["cues"] = cues
        b["src"] = "" if code == "auto" else code
        b["stat"] = stat
        self._set_state(i, "done")
        self._show_file(i)
        self.status_var.set(self.t("status").format(
            stat=stat or "", sec=time.time() - self.t0, files=", ".join(saved) or "-"))

    def _tr_file_done(self, i, trs, saved, code):
        b = self.batch[i]
        b["trs"], b["code"] = trs, code
        self.tr_note.configure(text="")
        if i == self.cur:
            self.trs, self.tr_code = list(trs), code
            self.fill_segments(b["cues"], self.trs)
            self._show_panel()
        self.status_var.set(self.t("tr_done").format(
            n=len([t for t in trs if t]), files=", ".join(saved) or "-"))

    def _all_done(self):
        self.running = False
        self.pb.stop()
        self.w["start"].configure(state="normal")
        self.w["stop"].configure(state="disabled")
        self.tr_busy = False
        self._sync_tr_state()
        ok = sum(1 for b in self.batch if b["state"] == "done")
        self.status_var.set(self.t("batch_done").format(
            ok=ok, n=len(self.batch), sec=time.time() - self.t0))

    # --- 選單 -----------------------------------------------------------
    def _make_menubar(self):
        m = tk.Menu(self.root)
        f = tk.Menu(m, tearoff=0)
        f.add_command(label=self.t("open_file"), command=self.pick)
        f.add_command(label=self.t("add_batch"), command=self.add_batch)
        f.add_command(label=self.t("clear_batch"), command=self.clear_batch)
        f.add_separator()
        r = tk.Menu(f, tearoff=0)
        items = [x for x in self._load_recent() if Path(x).is_file()]
        if items:
            for path in items:
                r.add_command(label=Path(path).name, command=lambda p=path: self._open_recent(p))
        else:
            r.add_command(label=self.t("no_recent"), state="disabled")
        f.add_cascade(label=self.t("recent"), menu=r)
        f.add_separator()
        f.add_command(label=self.t("open_folder"), command=self.open_folder)
        f.add_command(label=self.t("quit"), command=self.quit)
        m.add_cascade(label=self.t("menu_file"), menu=f)

        s = tk.Menu(m, tearoff=0)
        s.add_command(label=self.t("qc"), command=self.qc_dialog)
        s.add_command(label=self.t("t_off"), command=self.offset_dialog)
        s.add_separator()
        s.add_command(label=self.t("gloss"), command=self.gloss_dialog)
        s.add_command(label=self.t("to_trad"), command=lambda: self.convert_cc("s2t"))
        s.add_command(label=self.t("to_simp"), command=lambda: self.convert_cc("t2s"))
        s.add_separator()
        s.add_command(label=self.t("preview"), command=self.preview_subs)
        s.add_command(label=self.t("burn"), command=self.burn_video)
        m.add_cascade(label=self.t("menu_sub"), menu=s)

        h = tk.Menu(m, tearoff=0)
        h.add_command(label=self.t("help_open"), command=self.open_help)
        m.add_cascade(label=self.t("menu_help"), menu=h)
        self.root.configure(menu=m)
        self.mb = (m, f, s, h)

    def _open_recent(self, path: str):
        p = Path(path)
        if not p.is_file():
            return
        self.path.set(str(p))
        self.batch = [{"path": p, "cues": [], "trs": [], "code": "", "src": "",
                       "state": "queued"}]
        self.cur = 0
        self.fill_files()

    # --- 字幕工具（品質／偏移／用詞表／簡繁／預覽／燒字幕）-----------------
    def _commit(self, cues, note=""):
        """把改過的字幕寫回目前檔案（原文＋已有的譯文一起重寫）並刷新畫面。"""
        stem = self._stem()
        write_subs(cues, WORK / stem)
        saved = self._copy_out("")
        if self.trs and self.tr_code:
            self.tcues = translated_cues(cues, self.trs, self.tr_code)
            write_translation(self.tcues, WORK / stem, "." + self.tr_code,
                              self.tr_mode.get() == "bi")
            saved += self._copy_out("." + self.tr_code)
        if self.batch and 0 <= self.cur < len(self.batch):
            self.batch[self.cur]["cues"] = cues
        self.fill_segments(cues, self.trs)
        self._show_panel()
        if note:
            self.status_var.set(note)
        return saved

    def qc_dialog(self):
        if not self.segs:
            messagebox.showinfo(self.t("qc_title"), self.t("qc_empty"))
            return
        top = tk.Toplevel(self.root)
        top.title(self.t("qc_title"))
        top.transient(self.root)
        top.geometry("620x380")
        lbl = ttk.Label(top, padding=10)
        lbl.pack(fill="x")
        cols = ("i", "k", "d")
        tv = ttk.Treeview(top, columns=cols, show="headings", height=12)
        for c, w, key in zip(cols, (70, 240, 120), ("qc_cue", "qc_issue", "qc_detail")):
            tv.heading(c, text=self.t(key))
            tv.column(c, width=w, anchor="w", stretch=(c == "k"))
        sb = ttk.Scrollbar(top, command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(fill="both", expand=True, padx=10)

        kind_label = {"short": "q_short", "long": "q_long", "cps": "q_cps",
                      "lines": "q_lines", "overlap": "q_overlap"}

        def refresh():
            tv.delete(*tv.get_children())
            issues = quality_report(self.segs)
            for i, kind, detail in issues:
                tv.insert("", "end", values=(i, self.t(kind_label.get(kind, kind)), detail))
            lbl.configure(text=self.t("qc_none") if not issues
                          else self.t("qc_found").format(n=len(issues)))
            btn.configure(state="normal" if issues else "disabled")

        def do_fix():
            fixed, n = fix_cues(self.segs)
            self._commit(fixed, self.t("qc_fixed").format(n=n))
            refresh()

        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=10, pady=8)
        btn = ttk.Button(bar, text=self.t("qc_fix"), command=do_fix)
        btn.pack(side="left")
        ttk.Button(bar, text=self.t("qc_close"), command=top.destroy).pack(side="right")
        refresh()

    def offset_dialog(self):
        if not self.segs:
            messagebox.showinfo(self.t("t_off_title"), self.t("qc_empty"))
            return
        top = tk.Toplevel(self.root)
        top.title(self.t("t_off_title"))
        top.transient(self.root)
        top.resizable(False, False)
        box = ttk.Frame(top, padding=14)
        box.pack(fill="both", expand=True)
        ttk.Label(box, text=self.t("t_off_lbl")).grid(row=0, column=0, columnspan=2, sticky="w")
        var = tk.StringVar(value="0")
        ttk.Spinbox(box, from_=-10000, to=10000, increment=50, width=10,
                    textvariable=var).grid(row=1, column=0, sticky="w", pady=8)
        ttk.Label(box, text=self.t("t_off_hint"),
                  foreground="#666").grid(row=2, column=0, columnspan=2, sticky="w")

        def apply():
            try:
                ms = int(float(var.get()))
            except ValueError:
                return
            self._commit(shift_cues(self.segs, ms), "%+d ms" % ms)
            top.destroy()

        bar = ttk.Frame(box)
        bar.grid(row=3, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(bar, text=self.t("t_off_apply"), command=apply).pack(side="left", padx=4)
        ttk.Button(bar, text=self.t("qc_close"), command=top.destroy).pack(side="left", padx=4)

    def gloss_dialog(self):
        top = tk.Toplevel(self.root)
        top.title(self.t("gloss_title"))
        top.transient(self.root)
        top.geometry("640x420")
        ttk.Label(top, text=self.t("gloss_hint"), padding=(10, 8)).pack(fill="x")
        txt = tk.Text(top, wrap="none", font=("Consolas", 11))
        sb = ttk.Scrollbar(top, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True, padx=10)
        try:
            body = GLOSSARY.read_text(encoding="utf-8-sig")
        except OSError:
            body = GLOSSARY_HEAD
        txt.insert("1.0", body)

        def save():
            GLOSSARY.write_text(txt.get("1.0", "end").rstrip() + "\n", encoding="utf-8")
            self.gloss = load_glossary()
            if self.segs:
                self._commit(apply_glossary(self.segs, self.gloss), self.t("gloss_saved"))
            else:
                self.status_var.set(self.t("gloss_saved"))
            top.destroy()

        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=10, pady=8)
        ttk.Button(bar, text=self.t("gloss_apply"), command=save).pack(side="left")
        ttk.Button(bar, text=self.t("qc_close"), command=top.destroy).pack(side="right")

    def convert_cc(self, mode):
        if not self.segs:
            messagebox.showinfo(self.t("menu_sub"), self.t("qc_empty"))
            return
        cues, n = convert_cues(self.segs, mode)
        if cues is None:
            messagebox.showwarning("opencc", self.t("cc_no"))
            return
        self._commit(cues, self.t("cc_done").format(n=n))

    # --- 預覽 / 燒字幕 ---------------------------------------------------
    def _burn_srt(self):
        """把目前顯示的字幕（含譯文）寫成 _work\\burn.srt，給 ffmpeg／ffplay 用。"""
        if not self.segs:
            return None
        if self.trs and self.tr_code:
            tcues = translated_cues(self.segs, self.trs, self.tr_code)
            write_translation(tcues, WORK / "burn", "", self.tr_mode.get() == "bi")
        else:
            write_subs(self.segs, WORK / "burn")
        p = WORK / "burn.srt"
        return p if p.exists() else None

    def preview_subs(self):
        src = self._cur_path()
        if not src or src.suffix.lower() not in VIDEO:
            messagebox.showinfo(self.t("preview"), self.t("burn_no_video"))
            return
        if not self._burn_srt():
            return
        try:
            subprocess.Popen([ffplay_exe(), "-loglevel", "error", "-autoexit",
                              "-vf", "subtitles=_work/burn.srt", str(src)],
                             cwd=str(BASE), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            messagebox.showerror(self.t("preview"), str(e))

    def burn_video(self):
        src = self._cur_path()
        if not src or src.suffix.lower() not in VIDEO:
            messagebox.showinfo(self.t("burn"), self.t("burn_no_video"))
            return
        if not self._burn_srt():
            messagebox.showinfo(self.t("burn"), self.t("qc_empty"))
            return
        out = WORK / "burn_out.mp4"
        dst = src.with_name(src.stem + ".hardsub.mp4")
        self.status_var.set(self.t("burning"))
        self._burn = {"state": "run", "msg": ""}

        def work():
            try:
                cmd = [ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src),
                       "-vf", "subtitles=_work/burn.srt", "-c:v", "libx264",
                       "-preset", "veryfast", "-crf", "20", "-c:a", "copy", str(out)]
                subprocess.run(cmd, cwd=str(BASE), check=True,
                               creationflags=subprocess.CREATE_NO_WINDOW,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                shutil.copy2(out, dst)
                self._burn = {"state": "ok", "msg": dst.name}
            except subprocess.CalledProcessError as e:
                self._burn = {"state": "err", "msg": (e.stderr or b"").decode("utf-8", "replace")[-300:]}
            except Exception as e:
                self._burn = {"state": "err", "msg": str(e)}

        threading.Thread(target=work, daemon=True).start()
        self.root.after(600, self._poll_burn)

    def _poll_burn(self):
        st = getattr(self, "_burn", None)
        if not st or st["state"] == "run":
            self.root.after(600, self._poll_burn)
            return
        if st["state"] == "ok":
            self.status_var.set(self.t("burn_done").format(name=st["msg"]))
        else:
            self.status_var.set(self.t("burn_fail"))
            messagebox.showerror(self.t("burn_fail"), st["msg"] or "-")

    def open_help(self):
        doc = BASE / GUIDES[self.ui]
        try:
            content = doc.read_text(encoding="utf-8")
        except OSError as error:
            messagebox.showerror(self.t("help_open"), str(error))
            return
        window = tk.Toplevel(self.root)
        window.title(self.t("help_open"))
        window.geometry("850x600")
        text = ScrolledText(window, wrap="word", padx=12, pady=12)
        text.pack(fill="both", expand=True)
        text.insert("1.0", content)
        text.configure(state="disabled")

    # --- 字幕分段：逐段試聽 ---------------------------------------------
    def fill_segments(self, segs, trs=None):
        """把分段塞進左邊清單；時間顯示 00:00:01.234 → 00:00:03.456。"""
        self.stop_play()
        self.segs = segs
        self.tree.delete(*self.tree.get_children())
        for i, s in enumerate(segs, 1):
            span = f"{ts_text(s['t0'], '.')} → {ts_text(s['t1'], '.')}"
            tr = trs[i - 1] if trs and i - 1 < len(trs) else ""
            self.tree.insert("", "end", iid=str(i), values=(span, s["text"], tr))
        if segs:
            self.tree.selection_set("1")
            self.tree.focus("1")

    def _sel_idx(self):
        sel = self.tree.selection()
        return int(sel[0]) - 1 if sel else None

    def play_selected(self, _evt=None):
        idx = self._sel_idx()
        if idx is None:
            self.status_var.set(self.t("no_seg") if not self.segs else self.t("pick_seg"))
            return
        if _evt is not None and self.tree.identify_row(_evt.y) == "":
            return  # 點在空白處不要播
        self._play(idx)

    def _play(self, idx):
        global PLAYER
        if not self.segs or not (0 <= idx < len(self.segs)):
            return
        src = self._cur_path()
        if not src or not src.is_file():
            return
        self.stop_play()
        s = self.segs[idx]
        iid = str(idx + 1)
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.tree.see(iid)
        self.tree.item(iid, tags=("playing",))
        self.playing_idx = idx
        self.status_var.set(f"{self.t('playing')} {ts_text(s['t0'], '.')} → "
                            f"{ts_text(s['t1'], '.')}")
        PLAYER = play_range(src, s["t0"], s["t1"], src.suffix.lower() in VIDEO)
        self.root.after(150, self._watch_player)

    def _watch_player(self):
        global PLAYER
        if PLAYER is None:
            return
        if PLAYER.poll() is None:
            self.root.after(150, self._watch_player)
            return
        idx = self.playing_idx
        PLAYER = None
        if self.loop.get() and idx is not None:
            self._play(idx)  # 循環同一段
            return
        self.playing_idx = None
        if idx is not None and self.tree.exists(str(idx + 1)):
            self.tree.item(str(idx + 1), tags=())
        self.status_var.set(self.t("ready"))

    def stop_play(self, quiet=False):
        global PLAYER
        if PLAYER is not None:
            if PLAYER.poll() is None:
                PLAYER.terminate()
            PLAYER = None
        if self.playing_idx is not None and self.tree.exists(str(self.playing_idx + 1)):
            self.tree.item(str(self.playing_idx + 1), tags=())
        self.playing_idx = None
        if not quiet and self.segs:
            self.status_var.set(self.t("ready"))

    def copy_segment(self):
        idx = self._sel_idx()
        if idx is None:
            self.status_var.set(self.t("no_seg") if not self.segs else self.t("pick_seg"))
            return
        self.root.clipboard_clear()
        txt = self.segs[idx]["text"]
        if idx < len(self.trs) and self.trs[idx]:
            txt += "\r\n" + self.trs[idx]      # 有譯文就一起複製
        self.root.clipboard_append(txt)
        self.status_var.set(self.t("copied"))

    def _err_text(self, msg):
        """把內部哨兵換成目前介面語言的說明。"""
        return {NO_FFMPEG: self.t("no_ffmpeg"), NO_AUDIO: self.t("no_audio")}.get(msg, msg)

    def fail(self, msg):
        self.running = False
        self.pb.stop()
        self.w["start"].configure(state="normal")
        self.w["stop"].configure(state="disabled")
        self.status_var.set(self.t("failed_short"))
        messagebox.showerror(self.t("failed"), self._err_text(msg))

    def halt(self):
        self.running = False
        self.stop_play(quiet=True)
        if CURRENT and CURRENT.poll() is None:
            CURRENT.terminate()
        self.pb.stop()
        self.w["start"].configure(state="normal")
        self.w["stop"].configure(state="disabled")
        self.status_var.set(self.t("stopped"))

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.text.get("1.0", "end").strip())
        self.status_var.set(self.t("copied"))

    def open_folder(self):
        p = self._cur_path()
        os.startfile(p.parent if p else BASE)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        try:
            from tkinterdnd2 import TkinterDnD
            root = TkinterDnD.Tk()          # 支援把檔案拖進來
        except Exception:
            root = tk.Tk()
        App(root)
        root.mainloop()
