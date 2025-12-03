# YouTube 썸네일 메이커

YouTube 비디오를 다운로드하고, 오디오를 추출하여 음성을 텍스트로 변환하는 프로젝트입니다.

## 필수 요구사항

- Python 3.13 이상
- FFmpeg (오디오 추출용)
- OpenAI API 키 또는 Google Gemini API 키

## 설치 방법

1. 프로젝트 의존성 설치:
```bash
uv sync
```

2. FFmpeg 설치:
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt-get install ffmpeg

# Windows
# https://ffmpeg.org/download.html 에서 다운로드
```

3. 환경 변수 설정:
```bash
# OpenAI 사용 시
export OPENAI_API_KEY="your-api-key"

# Google Gemini 사용 시 (main.ipynb)
export GEMINI_API_KEY="your-api-key"
```

## 사용 방법

### 방법 1: YouTube 비디오 다운로드 후 처리

#### 1단계: YouTube 비디오 다운로드

```bash
uv run python download_video.py
```

실행하면 YouTube URL을 입력하라는 프롬프트가 나타납니다. 비디오가 `temp.mp4`로 다운로드됩니다.

> **참고**: 이 프로젝트는 `uv`를 사용하여 의존성을 관리합니다. `python` 대신 `uv run python`을 사용해야 필요한 패키지에 접근할 수 있습니다.

또는 Python 코드에서 직접 사용:

```python
from download_video import download_youtube_video

url = "https://www.youtube.com/watch?v=VIDEO_ID"
output_file = download_youtube_video(url, output_path="./netherlands.mp4")
```

#### 2단계: 오디오 추출 및 음성 인식

**옵션 A: OpenAI Whisper 사용 (main.py)**

```bash
uv run python main.py
```

`main.py`는 하드코딩된 `netherlands.mp4` 파일을 처리합니다. 다른 파일을 처리하려면 코드를 수정하세요.

**옵션 B: Google Gemini 사용 (main.ipynb)**

Jupyter 노트북을 실행하고 셀을 순서대로 실행하세요:

```bash
jupyter notebook main.ipynb
```

또는 VS Code에서 `.ipynb` 파일을 열어 실행하세요.

## 워크플로우

프로젝트는 LangGraph를 사용하여 다음 워크플로우를 실행합니다:

1. **비디오 파일 입력** → `video_file` 상태에 저장
2. **오디오 추출** → FFmpeg를 사용하여 비디오에서 오디오 추출 (2배속 처리)
3. **음성 인식** → OpenAI Whisper 또는 Google Gemini로 음성을 텍스트로 변환
4. **결과 출력** → 전사된 텍스트 출력

## 주요 기능

### download_video.py
- YouTube 비디오 다운로드 (최대 1080p 품질)
- 자동으로 MP4 형식으로 변환

### main.py / main.ipynb
- FFmpeg를 사용한 오디오 추출
- 오디오 속도 2배 증가 처리
- OpenAI Whisper 또는 Google Gemini를 사용한 음성 인식
- LangGraph를 통한 워크플로우 관리

## 파일 구조

```
.
├── download_video.py    # YouTube 비디오 다운로드 스크립트
├── main.py              # OpenAI Whisper를 사용한 메인 스크립트
├── main.ipynb          # Google Gemini를 사용한 Jupyter 노트북
├── pyproject.toml       # 프로젝트 의존성 설정
└── README.md           # 프로젝트 문서
```

## 주의사항

- `main.py`는 현재 `netherlands.mp4` 파일을 하드코딩하고 있습니다. 다른 파일을 처리하려면 코드를 수정해야 합니다.
- 오디오 추출 시 2배속으로 처리되므로, 원본 속도가 필요하면 `atempo=2.0` 부분을 `atempo=1.0`으로 변경하세요.
- OpenAI Whisper는 영어 전용으로 설정되어 있습니다 (`language="en"`). 다른 언어를 사용하려면 코드를 수정하세요.

## 문제 해결

### FFmpeg 오류
- FFmpeg가 설치되어 있는지 확인: `ffmpeg -version`
- PATH에 FFmpeg가 포함되어 있는지 확인

### API 키 오류
- 환경 변수가 올바르게 설정되었는지 확인: `echo $OPENAI_API_KEY` 또는 `echo $GEMINI_API_KEY`
- `.env` 파일을 사용하는 경우 `python-dotenv`로 로드해야 합니다

### 비디오 다운로드 실패
- YouTube URL이 올바른지 확인
- 네트워크 연결 확인
- `uv run python download_video.py`를 사용하여 실행했는지 확인
- `uv sync`로 의존성이 올바르게 설치되었는지 확인

### 모듈을 찾을 수 없는 오류 (ModuleNotFoundError)
- `python` 대신 `uv run python`을 사용하세요
- 예: `uv run python download_video.py`
- 또는 가상환경을 활성화: `source .venv/bin/activate` 후 `python download_video.py`

