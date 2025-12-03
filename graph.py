from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt, Command
from typing import TypedDict
from typing_extensions import Annotated
import subprocess
import google.genai as genai  # type: ignore
from google.genai import types
from google.genai.errors import ServerError
from openai import OpenAI
import os
import textwrap
import operator
import base64
import time
from dotenv import load_dotenv

# .env 파일에서 환경 변수 로드
load_dotenv()

# 이미지 생성 스타일 설정 (gpt-image-1용)
# gpt-image-1는 style 파라미터가 없지만 프롬프트에 스타일을 명시하면 됩니다
# 사용 가능한 스타일 옵션:
# - "photorealistic": 사진처럼 사실적인 스타일
# - "cinematic": 영화적 스타일 (기본값)
# - "anime": 애니메이션 스타일
# - "cartoon": 만화 스타일
# - "watercolor": 수채화 스타일
# - "digital art": 디지털 아트 스타일
# - "3D render": 3D 렌더링 스타일
# - "comic book": 코믹북 스타일
THUMBNAIL_IMAGE_STYLE = "cinematic"  # 원하는 스타일로 변경하세요


class State(TypedDict):
    video_file: str
    audio_file: str
    transcription: str
    summaries: Annotated[list[str], operator.add]  # 병렬 요약을 위한 리스트
    thumbnail_prompts: Annotated[list[str], operator.add]  # 썸네일 프롬프트 리스트
    thumbnail_sketches: Annotated[list[str], operator.add]  # 생성된 썸네일 파일명 리스트
    final_summary: str  # 최종 통합 요약
    user_feedback: str  # 사용자 피드백
    chosen_prompt: str  # 선택된 프롬프트


def extract_audio(state: State):
    output_file = state["video_file"].replace("mp4", "mp3")
    command = [
        "ffmpeg",
        "-i",
        state["video_file"],
        "-filter:a",
        "atempo=2.0",
        "-y",
        output_file,
    ]
    subprocess.run(command)
    return {
        "audio_file": output_file,
    }


def transcribe_audio(state: State):
    # Google API 키는 환경변수에서 가져옴 (GEMINI_API_KEY)
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    
    # 오디오 파일을 Gemini API에 업로드
    audio_file = client.files.upload(
        file=state["audio_file"],
        config=types.UploadFileConfig(
            display_name="Audio for transcription",
            mime_type="audio/mpeg"
        )
    )
    
    # 파일이 처리될 때까지 대기
    while audio_file.state == "PROCESSING":
        time.sleep(1)
        audio_file = client.files.get(name=audio_file.name)
    
    # Gemini를 사용하여 오디오 파일 전사 (재시도 로직 포함)
    max_retries = 10
    retry_delay = 5
    
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    "Please transcribe this audio file accurately.",
                    audio_file
                ]
            )
            transcription = response.text
            print(f"✅ 오디오 전사 완료!")
            break
        except ServerError as e:
            if attempt < max_retries - 1:
                wait_time = retry_delay * (attempt + 1)
                print(f"⚠️ API 과부하 오류 발생. {wait_time}초 후 재시도 중... (시도 {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                print(f"❌ 모든 재시도 실패. 잠시 후 다시 시도해주세요.")
                raise Exception(f"API 호출 실패: {e}")
    
    return {
        "transcription": transcription,
    }


def dispatch_summarizers(state: State):
    """
    전사된 텍스트를 청크로 나누고 병렬 처리를 위한 Send 객체 리스트 반환
    최대 3개의 청크만 생성
    """
    transcription = state["transcription"]
    chunks = []
    # 텍스트를 더 큰 청크로 나눔 (1000자 단위) - 최대 3개만 생성
    wrapped_chunks = textwrap.wrap(transcription, 1000)
    # 최대 3개만 사용
    for i, chunk in enumerate(wrapped_chunks[:3]):
        chunks.append({"id": i + 1, "chunk": chunk})
    # 각 청크에 대해 병렬 처리를 위한 Send 객체 생성
    return [Send("summarize_chunk", chunk) for chunk in chunks]


def summarize_chunk(chunk):
    """
    각 텍스트 청크를 Gemini API를 사용하여 한국어로 요약 (재시도 로직 포함)
    """
    chunk_id = chunk["id"]
    chunk_text = chunk["chunk"]
    
    # Google Gemini API 클라이언트 생성
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    
    # 요약 요청 (한국어로 요약하도록 명시, 재시도 로직 포함)
    max_retries = 5
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"""
                다음 텍스트를 간결하게 한국어로 요약해주세요.

                텍스트: {chunk_text}
                """
            )
            summary = f"[Chunk {chunk_id}] {response.text}"
            break
        except ServerError as e:
            if attempt < max_retries - 1:
                wait_time = retry_delay * (attempt + 1)
                print(f"청크 {chunk_id} API 과부하 오류. {wait_time}초 후 재시도 중... (시도 {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                raise Exception(f"청크 {chunk_id} API 호출 실패: {e}")
    
    return {
        "summaries": [summary],
    }


def mega_summary(state: State):
    """
    모든 청크 요약을 통합하여 최종 요약 생성 (재시도 로직 포함)
    """
    all_summaries = "\n".join(state["summaries"])
    
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    
    prompt = f"""
        You are given multiple summaries of different chunks from a video transcription.

        Please create a comprehensive final summary that combines all the key points.

        Individual summaries:

        {all_summaries}
    """
    
    max_retries = 5
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            final_summary = response.text
            break
        except ServerError as e:
            if attempt < max_retries - 1:
                wait_time = retry_delay * (attempt + 1)
                print(f"최종 요약 API 과부하 오류. {wait_time}초 후 재시도 중... (시도 {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                raise Exception(f"최종 요약 API 호출 실패: {e}")
    
    return {
        "final_summary": final_summary,
    }


def dispatch_artists(state: State):
    """
    최종 요약을 기반으로 3개의 썸네일 생성을 위한 병렬 처리 디스패치
    """
    return [
        Send(
            "generate_thumbnails",
            {
                "id": i,
                "summary": state["final_summary"],
            },
        )
        for i in [1, 2, 3]
    ]


def generate_thumbnails(args):
    """
    썸네일 프롬프트 생성 및 이미지 생성 (재시도 로직 포함)
    """
    concept_id = args["id"]
    summary = args["summary"]
    
    # 이미지 스타일 사용
    image_style = THUMBNAIL_IMAGE_STYLE
    
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    
    # 썸네일 프롬프트 생성 (스타일 포함)
    prompt = f"""
        Based on this video summary, create a detailed visual prompt for a YouTube thumbnail.

        Create a detailed prompt for generating a thumbnail image that would attract viewers. Include:
            - Main visual elements
            - Color scheme
            - Text overlay suggestions
            - Overall composition
            - Image style: {image_style} (specify this style in the prompt)
        
        Summary: {summary}
    """
    
    max_retries = 5
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            thumbnail_prompt = response.text
            break
        except ServerError as e:
            if attempt < max_retries - 1:
                wait_time = retry_delay * (attempt + 1)
                print(f"썸네일 {concept_id} API 과부하 오류. {wait_time}초 후 재시도 중... (시도 {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                raise Exception(f"썸네일 {concept_id} API 호출 실패: {e}")
    
    # 이미지 생성: OpenAI gpt-image-1 사용
    openai_api_key = os.getenv("OPENAI_API_KEY")
    
    if openai_api_key:
        try:
            openai_client = OpenAI(api_key=openai_api_key)
            
            # 프롬프트를 영어로 변환
            translation_prompt = f"""
                Translate the following Korean thumbnail prompt to English. 
                Keep it concise and suitable for image generation.
                Make sure to include the image style ({image_style}) explicitly in the prompt.
                Format: Start with the style description, then describe the scene.
                
                Korean prompt: {thumbnail_prompt}
            """
            
            max_translation_retries = 5
            retry_delay_translation = 3
            
            for trans_attempt in range(max_translation_retries):
                try:
                    if trans_attempt > 0:
                        time.sleep(retry_delay_translation * trans_attempt)
                    
                    translation_response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=translation_prompt
                    )
                    english_prompt = translation_response.text.strip()
                    break
                except ServerError as e:
                    error_str = str(e)
                    if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                        if trans_attempt < max_translation_retries - 1:
                            wait_time = 15 + (trans_attempt * 5)
                            print(f"  ⏳ Gemini API 할당량 초과. {wait_time}초 대기 후 재시도...")
                            time.sleep(wait_time)
                        else:
                            print(f"  ⚠️ 번역 실패. 원본 프롬프트를 사용합니다.")
                            english_prompt = thumbnail_prompt[:500]
                            break
                    else:
                        raise
            
            print(f"  🎨 썸네일 {concept_id} 이미지 생성 중... (프롬프트: {english_prompt[:50]}...)")
            
            # gpt-image-1로 이미지 생성 (base64 형식으로 반환)
            result = openai_client.images.generate(
                model="gpt-image-1",
                prompt=english_prompt,
                quality="low",
                moderation="low",
                size="auto",
            )
            
            # base64로 인코딩된 이미지 디코딩 및 저장
            image_bytes = base64.b64decode(result.data[0].b64_json)
            
            image_filename = f"thumbnail_{concept_id}.jpg"
            with open(image_filename, "wb") as file:
                file.write(image_bytes)
            
            print(f"  ✅ 썸네일 {concept_id} 이미지 저장 완료: {image_filename}")
            
            # 프롬프트도 함께 저장
            prompt_filename = f"thumbnail_{concept_id}_prompt.txt"
            with open(prompt_filename, "w", encoding="utf-8") as file:
                file.write(f"Korean Prompt:\n{thumbnail_prompt}\n\n")
                file.write(f"English Prompt:\n{english_prompt}\n")
            
            return {
                "thumbnail_prompts": [thumbnail_prompt],
                "thumbnail_sketches": [image_filename],
            }
            
        except Exception as e:
            print(f"  ⚠️ 썸네일 {concept_id} 이미지 생성 실패: {e}")
            print(f"  💡 프롬프트만 저장합니다.")
            filename = f"thumbnail_{concept_id}_prompt.txt"
            with open(filename, "w", encoding="utf-8") as file:
                file.write(thumbnail_prompt)
            return {
                "thumbnail_prompts": [thumbnail_prompt],
                "thumbnail_sketches": [filename],
            }
    else:
        print(f"  ⚠️ OPENAI_API_KEY가 설정되지 않았습니다. 프롬프트만 저장합니다.")
        filename = f"thumbnail_{concept_id}_prompt.txt"
        with open(filename, "w", encoding="utf-8") as file:
            file.write(thumbnail_prompt)
        return {
            "thumbnail_prompts": [thumbnail_prompt],
            "thumbnail_sketches": [filename],
        }


def human_feedback(state: State):
    """
    사용자로부터 피드백을 받는 인터럽트 함수
    생성된 썸네일 중 하나를 선택하고 피드백을 제공할 수 있습니다
    """
    print("\n" + "="*60)
    print("📋 생성된 썸네일 목록:")
    print("="*60)
    for i, (prompt, sketch) in enumerate(zip(state["thumbnail_prompts"], state["thumbnail_sketches"]), 1):
        print(f"\n[썸네일 {i}]")
        if sketch.endswith(".jpg"):
            print(f"  이미지 파일: {sketch}")
        else:
            print(f"  프롬프트 파일: {sketch}")
        print(f"  프롬프트 미리보기: {prompt[:100]}...")
    
    print("\n" + "="*60)
    print("💬 사용자 피드백 입력")
    print("="*60)
    
    # LangGraph의 interrupt()를 사용하여 사용자 입력 대기
    answer = interrupt(
        {
            "chosen_thumbnail": "가장 마음에 드는 썸네일 번호를 선택하세요 (1-3): ",
            "feedback": "원하는 수정 사항이나 피드백을 입력하세요 (예: '미소를 더 밝게', '로고 제거' 등): ",
        }
    )
    
    # 인터럽트에서 받은 답변 처리
    chosen_index = int(answer.get("chosen_thumbnail", "1")) - 1
    
    if chosen_index < 0 or chosen_index >= len(state["thumbnail_prompts"]):
        print("⚠️ 잘못된 번호입니다. 기본값 1을 사용합니다.")
        chosen_index = 0
    
    user_feedback_text = answer.get("feedback", "현재 스타일 유지")
    if not user_feedback_text.strip():
        user_feedback_text = "현재 스타일 유지"
    
    chosen_prompt = state["thumbnail_prompts"][chosen_index]
    
    print(f"\n✅ 선택된 썸네일: {chosen_index + 1}")
    print(f"✅ 피드백: {user_feedback_text}")
    
    return {
        "user_feedback": user_feedback_text,
        "chosen_prompt": chosen_prompt,
    }


def generate_hd_thumbnail(state: State):
    """
    사용자 피드백을 반영하여 최종 고화질 썸네일 생성
    """
    chosen_prompt = state["chosen_prompt"]
    user_feedback = state["user_feedback"]
    
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    # 사용자 피드백을 반영한 프롬프트 개선
    improvement_prompt = f"""
    당신은 전문 YouTube 썸네일 디자이너입니다. 
    다음 원본 썸네일 프롬프트를 사용자의 피드백을 반영하여 개선된 버전을 만들어주세요.

    원본 프롬프트:
    {chosen_prompt}

    사용자 피드백:
    {user_feedback}

    개선된 프롬프트를 작성할 때 다음을 포함해주세요:
        1. 원본 프롬프트의 핵심 개념 유지
        2. 사용자 피드백을 구체적으로 반영
        3. 전문적인 YouTube 썸네일 사양 추가:
            - 높은 대비와 굵은 시각적 요소
            - 눈을 끄는 명확한 초점
            - 전문적인 조명과 구성
            - 텍스트 배치와 가독성 최적화 (가장자리에서 충분한 여백 확보)
            - 주목을 끄는 색상
            - 작은 썸네일 크기에서도 잘 보이는 요소
            - 중요: 텍스트와 이미지 경계 사이에 항상 충분한 여백 확보
    """
    
    max_retries = 5
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=improvement_prompt
            )
            final_thumbnail_prompt = response.text.strip()
            break
        except ServerError as e:
            if attempt < max_retries - 1:
                wait_time = retry_delay * (attempt + 1)
                print(f"프롬프트 개선 API 과부하 오류. {wait_time}초 후 재시도 중...")
                time.sleep(wait_time)
            else:
                print("⚠️ 프롬프트 개선 실패. 원본 프롬프트를 사용합니다.")
                final_thumbnail_prompt = chosen_prompt
                break
    
    # 영어로 번역
    translation_prompt = f"""
    Translate the following Korean thumbnail prompt to English. 
    Keep it concise and suitable for image generation.
    Make sure to include the image style ({THUMBNAIL_IMAGE_STYLE}) explicitly.
    
    Korean prompt: {final_thumbnail_prompt}
    """
    
    try:
        translation_response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=translation_prompt
        )
        english_prompt = translation_response.text.strip()
    except Exception as e:
        print(f"⚠️ 번역 실패. 원본 프롬프트를 사용합니다: {e}")
        english_prompt = final_thumbnail_prompt[:500]
    
    print(f"\n🎨 최종 고화질 썸네일 생성 중...")
    print(f"프롬프트: {english_prompt[:100]}...")
    
    # gpt-image-1로 고화질 이미지 생성 (base64 형식으로 반환)
    result = openai_client.images.generate(
        model="gpt-image-1",
        prompt=english_prompt,
        quality="high",
        moderation="low",
        size="auto",
    )
    
    # base64로 인코딩된 이미지 디코딩 및 저장
    image_bytes = base64.b64decode(result.data[0].b64_json)
    
    final_filename = "thumbnail_final.jpg"
    with open(final_filename, "wb") as file:
        file.write(image_bytes)
    
    print(f"✅ 최종 썸네일 저장 완료: {final_filename}")
    
    # 프롬프트도 함께 저장
    prompt_filename = "thumbnail_final_prompt.txt"
    with open(prompt_filename, "w", encoding="utf-8") as file:
        file.write(f"Original Prompt:\n{chosen_prompt}\n\n")
        file.write(f"User Feedback:\n{user_feedback}\n\n")
        file.write(f"Improved Prompt (Korean):\n{final_thumbnail_prompt}\n\n")
        file.write(f"Final Prompt (English):\n{english_prompt}\n")
    
    return {
        "thumbnail_sketches": [final_filename],
    }


# 그래프 구성
graph_builder = StateGraph(State)

graph_builder.add_node("extract_audio", extract_audio)
graph_builder.add_node("transcribe_audio", transcribe_audio)
graph_builder.add_node("summarize_chunk", summarize_chunk)
graph_builder.add_node("mega_summary", mega_summary)
graph_builder.add_node("generate_thumbnails", generate_thumbnails)
graph_builder.add_node("human_feedback", human_feedback)
graph_builder.add_node("generate_hd_thumbnail", generate_hd_thumbnail)

graph_builder.add_edge(START, "extract_audio")
graph_builder.add_edge("extract_audio", "transcribe_audio")
graph_builder.add_conditional_edges(
    "transcribe_audio", dispatch_summarizers, ["summarize_chunk"]
)
graph_builder.add_edge("summarize_chunk", "mega_summary")
graph_builder.add_conditional_edges(
    "mega_summary", dispatch_artists, ["generate_thumbnails"]
)
graph_builder.add_edge("generate_thumbnails", "human_feedback")
graph_builder.add_edge("human_feedback", "generate_hd_thumbnail")
graph_builder.add_edge("generate_hd_thumbnail", END)

# LangGraph API 배포를 위한 그래프 컴파일 (name 지정)
graph = graph_builder.compile(name="mr_thumbs")

