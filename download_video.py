import yt_dlp
import os


def download_youtube_video(url: str, output_path: str = "./temp.mp4"):
    """
    유튜브 영상을 다운로드하는 함수
    
    Args:
        url: 유튜브 영상 URL
        output_path: 저장할 파일 경로 (기본값: ./temp.mp4)
    """
    ydl_opts = {
        "format": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",  # 최고 품질 비디오+오디오
        "outtmpl": output_path.replace(".mp4", ".%(ext)s"),  # 출력 파일명 템플릿
        "merge_output_format": "mp4",  # 병합 시 mp4로 출력
        "postprocessors": [
            {
                "key": "FFmpegVideoConvertor",
                "preferedformat": "mp4",  # mp4로 변환
            }
        ],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "Unknown")
        print(f"{title} 다운로드 완료")
        return output_path


if __name__ == "__main__":
    # 사용 예제
    url = input("유튜브 영상 URL을 입력하세요: ")
    output_file = download_youtube_video(url)
    print(f"파일이 저장되었습니다: {output_file}")

