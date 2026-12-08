# CohereTranscribe 2.0.2 — 사용 설명서

## 시작하기

1. https://github.com/mtk1x1x1-tech/CohereTranscribe/releases/latest 에서 Windows 64비트 ZIP을 다운로드하고, 쓰기 권한이 있는 폴더에 전체 압축을 풉니다. 포터블 버전은 Python을 별도로 설치할 필요가 없습니다. 소스에서 실행하려면 Tkinter가 포함된 Python 3을 설치하고 `run.bat`을 엽니다.
2. https://huggingface.co/cstr/cohere-transcribe-2.0-GGUF 에서 `cohere-transcribe-2-q5_k.gguf`(약 1.52 GB)를 다운로드합니다. 실행 파일 옆에 `models/` 폴더를 만들고 모델 파일을 넣습니다. ZIP에는 모델 파일이 포함되지 않습니다.
3. `CohereTranscribe.exe`를 열고 모델, 음성 언어(또는 자동 감지), Vulkan 또는 CPU를 선택합니다. Vulkan을 사용할 수 없으면 CPU를 선택하세요. 오른쪽 위에서 인터페이스 언어를 바꿀 수 있으며, 도움말 메뉴에서는 현재 언어의 설명서를 엽니다.

## 음성 전사 및 자막 내보내기

- 오디오나 동영상 파일 하나를 열거나, **파일 → 일괄 목록에 추가**로 파일을 여러 개 선택합니다. 파일을 창에 끌어 놓을 수도 있습니다. **변환 시작**을 누르면 목록 순서대로 처리합니다. 목록에서 파일을 선택하면 해당 결과를 확인할 수 있습니다.
- SRT(기본값), VTT, TXT, ASS 형식을 지원합니다. 결과는 원본과 같은 폴더에 저장되며, 처리 후에도 출력 형식을 바꿀 수 있습니다. 자막을 더블 클릭하면 해당 구간을 재생하며, 반복 재생이나 복사도 가능합니다.
- 동영상 전사에는 FFmpeg가 필요합니다: https://ffmpeg.org/download.html . `ffmpeg.exe`와 `ffplay.exe`를 `bin/`에 넣거나 두 파일이 있는 폴더를 PATH에 추가하세요. 구간 재생에는 `ffplay`, 자막 미리보기와 하드서브에는 libass의 `subtitles` 필터가 필요합니다. 하드서브에는 `libx264`도 필요합니다.

## 번역과 자막 도구

- 번역은 기본으로 켜져 있으며 자막 텍스트를 인터넷을 통해 Google 번역으로 전송합니다. 끄면 오프라인에서 전사할 수 있습니다. 직접 선택하기 전까지는 인터페이스 언어를 번역 대상 언어로 사용합니다. 번역을 위에, 원문을 아래에 배치하거나 번역문만 `video.ko.srt` 등의 별도 파일에 저장할 수 있습니다.
- **자막** 메뉴에는 품질 검사 및 자동 수정, 전체 자막 시간 이동(밀리초, 음수는 앞당김), 용어집(한 줄에 `원문=변경`), 중국어 간체자와 번체자 변환이 있습니다.
- 동영상에 자막을 겹쳐 미리 보거나 화면에 고정해 `파일명.hardsub.mp4`로 저장할 수 있습니다. 두 기능은 SRT를 사용합니다. 자막 스타일을 유지하려면 ASS로 내보내세요. 구간을 수정한 뒤 기존 번역과 원문이 어긋나면 다시 번역하세요.
- Windows ZIP에는 끌어 놓기와 간체자·번체자 변환 기능이 포함됩니다. 소스 버전에는 `python -m pip install tkinterdnd2 opencc-python-reimplemented`로 추가할 수 있습니다.

## 라이선스

앱 코드와 문서는 MIT 라이선스를 따릅니다. 별도 다운로드 모델은 Apache 2.0입니다. 포함된 구성 요소의 라이선스는 `bin/LICENSE`, `bin/THIRD_PARTY_NOTICES.txt`, `licenses/`를 참고하세요.
