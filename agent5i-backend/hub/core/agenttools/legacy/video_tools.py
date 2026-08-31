from pytubefix import YouTube
import yt_dlp
from datetime import datetime
import requests
from langchain_core.tools import tool
from langchain_community.document_loaders import YoutubeLoader
import base64
import os
import google.genai as genai
from dotenv import load_dotenv
import time

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")


client = genai.Client(
    api_key=api_key,
    http_options={"timeout": 600_000}
    
)

subscription_key = os.getenv("BING_SEARCH_API_KEY")

def download_video(url: str):
    """
    Download a YouTube video and its audio from a given URL.
    """
    
    save_path = "/home/abhisheksingh/Projects/work/agent-hub/agent_hub/hub/data/videos"

    # Create a YouTube object
    yt = YouTube(url=url)

    # Attempt to get the 720p video stream
    video_stream = yt.streams.filter(res="720p", only_video=True, file_extension="mp4").first()

    # If 720p is not available, fall back to the highest resolution
    if not video_stream:
        print("720p video stream not available, trying to get the highest resolution.")
        video_stream = yt.streams.filter(only_video=True, file_extension="mp4").order_by('resolution').desc().first()

    # Get the highest quality audio stream
    audio_stream = yt.streams.filter(only_audio=True, file_extension="mp4").first()

    if video_stream:
        # Download the video
        video_stream.download(output_path=save_path, filename="video.mp4")
        print(f"Video download completed: {video_stream.resolution} resolution!")
    else:
        print("No suitable video stream found for this video.")

    if audio_stream:
        # Download the audio
        audio_stream.download(output_path=save_path, filename="audio.mp4")  # Change extension to .mp3 if needed
        print("Audio download completed!")
    else:
        print("No suitable audio stream found for this video.")

    return f"Video path: {save_path}/video.mp4"


@tool
def crawl_video_metadata(url: str):
    """
    Crawl metadata from a url.
    """
    loader = YoutubeLoader.from_youtube_url(
        url,
        add_video_info=True,
        language=["en", "id"],
        translation="en",
    )

    transcript = loader.load()

    metadata = {}

    metadata["source_information"] = transcript[0].metadata

    metadata["transription"] = transcript[0].page_content 

    return metadata

@tool
def process_video(video_path, seconds_per_frame=2):
    """
    Process a video into frames.

    Args:
    video_path (str): Path to the video file.
    seconds_per_frame (int): Number of seconds per frame.
    """
    import cv2  # Lazy import to avoid requiring system libraries when not needed
    
    base64Frames = []

    video = cv2.VideoCapture(video_path)
    total_frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = video.get(cv2.CAP_PROP_FPS)
    frames_to_skip = int(fps * seconds_per_frame)
    curr_frame=0

    # Loop through the video and extract frames at specified sampling rate
    while curr_frame < total_frames - 1:
        video.set(cv2.CAP_PROP_POS_FRAMES, curr_frame)
        success, frame = video.read()
        if not success:
            break
        _, buffer = cv2.imencode(".jpg", frame)
        base64Frames.append(base64.b64encode(buffer).decode("utf-8"))
        curr_frame += frames_to_skip
    video.release()
    
    return base64Frames[0]



@tool
def get_summary(video_path: str) -> str:
    """
    Get a summary of the video and images. Use this tool when asked to summarize the video or images.
    """

    uploaded = client.files.upload(
        file=video_path
    )

    def wait_for_active(file_name, timeout=600):
        start = time.time()
        while True:
            file = client.files.get(name=file_name)

            if file.state.name == "ACTIVE":
                return file

            if file.state.name in ("FAILED", "EXPIRED"):
                raise RuntimeError(f"File unusable: {file.state.name}")

            if time.time() - start > timeout:
                raise TimeoutError("File did not become ACTIVE")

            time.sleep(2)

    video_file = wait_for_active(uploaded.name)

    prompt = """
    Provide a long description of the events happening in the video. 

    Explain the following details:
    1. A detailed summary or explanation of the storyline, message, or key elements of the advertisement.
    2. Information about the people or characters involved (names, roles, demographics, etc.).
    3. Descriptions of the locations or environments shown (urban, rural, indoors, outdoors, etc.).
    4. Key actions or events happening in the ad (e.g., people interacting with a product).
    5. The emotional tone conveyed by the ad (e.g., humorous, serious, emotional).
    6. Important phrases, slogans, or brand messages from the ad.
    7. The name of the brand being advertised.
    8. Specific products or services highlighted in the ad.
    9. Any mention of colors in the surroundings, products, or characters.
    10. Descriptions of items, props, or other significant objects in the ad.
    """

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[prompt, video_file],
        )
        return response.text

    finally:
        # ✅ delete ONLY after model finishes
        client.files.delete(name=video_file.name)


@tool
def download_video(vid_url: str):
    """ 
    Downloads a video from Youtube based on the URL given by the user and returns the filename.

    Args:
    vid_url (str): URL of the video to be downloaded.

    Returns:
    filename (str): Name of the downloaded video file.
    """

    save_path = "static/"
    downloaded_filename = None

    def my_hook(d):
        nonlocal downloaded_filename
        if d['status'] == 'finished':
            downloaded_filename = d['filename']
            print(f"Downloaded file: {downloaded_filename}")

    ydl_opts = {
        'format': 'best',
        'outtmpl': os.path.join(save_path, '%(title)s.%(ext)s'),
        'verbose': True,
        'progress_hooks': [my_hook],  # Hook to capture filename
    }

    try:
        print(f"Downloading video from URL: {vid_url}")
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([vid_url])
        print("Download completed!")
        return downloaded_filename

    except Exception as e:
        print(f"Error downloading video from URL: {e}")
        return f"Error downloading video from URL: {e}"


@tool
def download_using_search(search_term: str):

    """
    Searches for the most recent YouTube video using Bing Search and downloads it.
    
    Args:
    search_term (str): The search term to use for the Bing Search.

    Returns:
    filename (str): Name of the downloaded video file.
    """
    
    save_path = "static/"
    subscription_key = os.getenv("BING_SEARCH_API_KEY")  # Replace with your actual Bing API key
    url = "https://api.bing.microsoft.com/v7.0/videos/search"
    headers = {"Ocp-Apim-Subscription-Key": subscription_key}
    params = {
        "q": search_term + " site:youtube.com",  # Ensure we're only searching YouTube videos
        "video": True,
    }
    
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()

        print(response.json())

        # Get the first YouTube result
        results = response.json().get('value', [])
        youtube_results = [result for result in results if 'youtube.com' in result['contentUrl']]
        latest_video = max(youtube_results, key=lambda x: datetime.strptime(x['datePublished'].split('T')[0], "%Y-%m-%d"))
        video_url = latest_video['contentUrl']

        downloaded_filename = None

        def my_hook(d):
            nonlocal downloaded_filename
            if d['status'] == 'finished':
                downloaded_filename = d['filename']
                print(f"Downloaded file: {downloaded_filename}")

        ydl_opts = {
            'format': 'best',
            'outtmpl': os.path.join(save_path, '%(title)s.%(ext)s'),  # Set the output path
            'progress_hooks': [my_hook]  # Hook to capture filename
        }

        print(f"Downloading video from URL: {video_url}")
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([video_url])

        return downloaded_filename

    except Exception as e:
        print(f"Error: {e}")
        return None
