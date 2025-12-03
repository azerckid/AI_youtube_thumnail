# YouTube 썸네일 메이커

YouTube 비디오를 다운로드하고, 오디오를 추출하여 음성을 텍스트로 변환한 후, AI를 활용하여 썸네일을 자동으로 생성하는 프로젝트입니다.

## 필수 요구사항

- Python 3.13 이상
- FFmpeg (오디오 추출용)
- OpenAI API 키 (이미지 생성용)
- Google Gemini API 키 (음성 전사 및 요약용)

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
# .env 파일 생성 또는 환경 변수 설정
export OPENAI_API_KEY="your-api-key"      # 이미지 생성용 (필수)
export GEMINI_API_KEY="your-api-key"      # 음성 전사 및 요약용 (필수)
```

또는 `.env` 파일을 생성하여 설정:
```bash
OPENAI_API_KEY=your-api-key
GEMINI_API_KEY=your-api-key
```

## 사용 방법

### 방법 1: Jupyter 노트북 사용 (main.ipynb)

1. **YouTube 비디오 다운로드**
```bash
uv run python download_video.py
```

2. **Jupyter 노트북 실행**
```bash
jupyter notebook main.ipynb
```

또는 VS Code에서 `.ipynb` 파일을 열어 실행하세요.

3. **셀 순서대로 실행**
   - Cell 0: 라이브러리 및 설정 로드
   - Cell 1: 함수 정의
   - Cell 2: (선택) 사용 가능한 모델 목록 확인
   - Cell 3: 그래프 구성
   - Cell 4: 결과 출력 (선택)
   - Cell 5: 워크플로우 실행
   - Cell 6: 사용자 피드백 제공 (인터럽트 후)

### 방법 2: LangGraph API 배포 (graph.py)

LangGraph API를 통해 워크플로우를 배포하고 사용할 수 있습니다.

1. **LangGraph CLI 설치** (필요한 경우)
```bash
pip install langgraph-cli
```

2. **LangGraph API로 배포**
```bash
langgraph dev
```

3. **로컬에서 실행** (선택)
```python
from graph import graph
from langgraph.types import Command

config = {"configurable": {"thread_id": "1"}}

# 첫 번째 실행 (인터럽트까지)
result = graph.invoke({"video_file": "temp.mp4"}, config=config)

# 인터럽트 후 재개 (사용자 피드백 제공)
response = {
    "chosen_thumbnail": "1",  # 1-3 중 선택
    "feedback": "미소를 더 밝게, 로고 제거",
}
result = graph.invoke(Command(resume=response), config=config)
```

### 방법 3: OpenAI Whisper 사용 (main.py)

```bash
uv run python main.py
```

> **참고**: `main.py`는 기본적인 음성 전사만 수행하며, 썸네일 생성 기능은 포함되어 있지 않습니다.

## 워크플로우

프로젝트는 LangGraph를 사용하여 다음 워크플로우를 실행합니다:

1. **비디오 파일 입력** → `video_file` 상태에 저장
2. **오디오 추출** → FFmpeg를 사용하여 비디오에서 오디오 추출 (2배속 처리)
3. **음성 전사** → Google Gemini API로 음성을 텍스트로 변환
4. **텍스트 요약** → 전사된 텍스트를 청크로 나누어 병렬 요약 후 통합
5. **썸네일 프롬프트 생성** → 최종 요약을 기반으로 3개의 썸네일 프롬프트 생성
6. **썸네일 이미지 생성** → OpenAI gpt-image-1 모델로 썸네일 이미지 생성 (base64 디코딩)
7. **사용자 피드백 수집** → 생성된 썸네일 중 선택 및 피드백 입력
8. **최종 고화질 썸네일 생성** → 사용자 피드백을 반영한 고화질 썸네일 생성

## 주요 기능

### download_video.py
- YouTube 비디오 다운로드 (최대 1080p 품질)
- 자동으로 MP4 형식으로 변환

### main.ipynb
- Google Gemini API를 사용한 음성 전사
- 텍스트 요약 및 썸네일 프롬프트 생성
- OpenAI gpt-image-1 모델을 사용한 썸네일 이미지 생성
- 사용자 피드백을 통한 썸네일 개선
- LangGraph를 통한 워크플로우 관리
- 재시도 로직 및 에러 처리

### graph.py
- LangGraph API 배포를 위한 Python 스크립트
- `main.ipynb`의 모든 기능을 포함
- `langgraph.json`과 함께 LangGraph API에 배포 가능

### langgraph.json
- LangGraph API 배포 설정 파일
- 그래프 이름: `mr_thumbs`
- 의존성 및 환경 변수 설정

## 파일 구조

```
.
├── download_video.py      # YouTube 비디오 다운로드 스크립트
├── main.py                # OpenAI Whisper를 사용한 기본 메인 스크립트
├── main.ipynb            # Google Gemini를 사용한 Jupyter 노트북 (썸네일 생성 포함)
├── graph.py               # LangGraph API 배포용 Python 스크립트
├── langgraph.json        # LangGraph API 배포 설정 파일
├── pyproject.toml        # 프로젝트 의존성 설정
└── README.md             # 프로젝트 문서
```

## 이미지 생성 스타일

`main.ipynb` 또는 `graph.py`에서 `THUMBNAIL_IMAGE_STYLE` 변수를 수정하여 썸네일 스타일을 변경할 수 있습니다:

- `"photorealistic"`: 사진처럼 사실적인 스타일
- `"cinematic"`: 영화적 스타일 (기본값)
- `"anime"`: 애니메이션 스타일
- `"cartoon"`: 만화 스타일
- `"watercolor"`: 수채화 스타일
- `"digital art"`: 디지털 아트 스타일
- `"3D render"`: 3D 렌더링 스타일
- `"comic book"`: 코믹북 스타일

## 주의사항

- `main.py`는 기본적인 음성 전사만 수행하며, 썸네일 생성 기능은 포함되어 있지 않습니다.
- 오디오 추출 시 2배속으로 처리되므로, 원본 속도가 필요하면 `atempo=2.0` 부분을 `atempo=1.0`으로 변경하세요.
- Gemini API는 한국어 요약을 지원합니다.
- OpenAI API 키와 Gemini API 키 모두 필요합니다.
- 생성된 이미지 파일(`thumbnail_*.jpg`)과 프롬프트 파일(`thumbnail_*_prompt.txt`)은 프로젝트 디렉토리에 저장됩니다.

## 문제 해결

### FFmpeg 오류
- FFmpeg가 설치되어 있는지 확인: `ffmpeg -version`
- PATH에 FFmpeg가 포함되어 있는지 확인

### API 키 오류
- 환경 변수가 올바르게 설정되었는지 확인: `echo $OPENAI_API_KEY` 또는 `echo $GEMINI_API_KEY`
- `.env` 파일을 사용하는 경우 `python-dotenv`로 로드됩니다

### 비디오 다운로드 실패
- YouTube URL이 올바른지 확인
- 네트워크 연결 확인
- `uv run python download_video.py`를 사용하여 실행했는지 확인
- `uv sync`로 의존성이 올바르게 설치되었는지 확인

### 모듈을 찾을 수 없는 오류 (ModuleNotFoundError)
- `python` 대신 `uv run python`을 사용하세요
- 예: `uv run python download_video.py`
- 또는 가상환경을 활성화: `source .venv/bin/activate` 후 `python download_video.py`

### API 할당량 초과 오류
- Gemini API와 OpenAI API 모두 할당량 제한이 있습니다
- 코드에 재시도 로직이 포함되어 있지만, 과도한 사용 시 대기 시간이 발생할 수 있습니다
- API 키의 사용량 제한을 확인하세요

### 이미지 생성 실패
- OpenAI API 키가 올바르게 설정되었는지 확인
- `gpt-image-1` 모델이 사용 가능한지 확인
- 프롬프트가 너무 길면 잘릴 수 있습니다 (자동으로 처리됨)
