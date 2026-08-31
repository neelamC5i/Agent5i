import os
import google.genai as genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

def VideoSummarizerTool(metadata={}):
    """
    Get a summary of the video.

    Args:
    video_path (str): Path to the video file.

    Returns:
    str: A string containing the summary.
    """
    video_path = metadata["file_path"]

    genai.configure(api_key=api_key)

    video_file = genai.upload_file(path=video_path)

    video_file = genai.get_file(video_file.name)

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

    model = genai.GenerativeModel(model_name="models/gemini-1.5-flash")

    response = model.generate_content([prompt, video_file],
                                        request_options={"timeout": 600})

    genai.delete_file(video_file.name)

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
            "success": True,
            "message": response.text,
            "metainfo": meta_info
        }