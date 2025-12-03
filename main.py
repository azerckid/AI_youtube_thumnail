from langgraph.graph import END, START, StateGraph
from typing import TypedDict
import subprocess
from openai import OpenAI


class State(TypedDict):
    video_file: str
    audio_file: str
    transcription: str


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
    client = OpenAI()
    with open(state["audio_file"], "rb") as audio_file:
        transcription = client.audio.transcriptions.create(
            model="whisper-1",
            response_format="text",
            file=audio_file,
            language="en",
            prompt="Netherlands, Rotterdam, Amsterdam, The Hage",
        )
        return {
            "transcription": transcription,
        }


def main():
    graph_builder = StateGraph(State)

    graph_builder.add_node("extract_audio", extract_audio)
    graph_builder.add_node("transcribe_audio", transcribe_audio)

    graph_builder.add_edge(START, "extract_audio")
    graph_builder.add_edge("extract_audio", "transcribe_audio")
    graph_builder.add_edge("transcribe_audio", END)

    graph = graph_builder.compile()

    # 비디오 파일 처리 실행
    result = graph.invoke({"video_file": "netherlands.mp4"})
    print("Transcription:", result.get("transcription"))


if __name__ == "__main__":
    main()
