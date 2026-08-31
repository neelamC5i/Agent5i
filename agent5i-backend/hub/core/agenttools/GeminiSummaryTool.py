import os
import time
import google.genai as genai
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

client = genai.Client(
    api_key=api_key,
    http_options={"timeout": 600_000}
    
)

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