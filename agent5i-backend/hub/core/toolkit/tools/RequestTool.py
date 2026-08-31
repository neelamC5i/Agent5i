import requests
from requests.exceptions import RequestException
import ast
import os
import mimetypes
import uuid


def extract_values(data, key):
    result = []
    for item in data:
        result.append(item[key])
    return result


def download_media(media_url, folder,isVideo=False):
    """
    Download media (video/image) and return the path of the downloaded file.
    """
    try:

        media_name = media_url.split("/")[-1].split("?")[0] 
        if isVideo:
            media_name+=".mp4"
        media_path = os.path.join(folder, media_name)

        response = requests.get(media_url, stream=True)
        response.raise_for_status()

        with open(media_path, "wb") as file:
            for chunk in response.iter_content(chunk_size=8192):
                file.write(chunk)

        return media_path
    except RequestException as e:
        print(f"Failed to download {media_url}: {str(e)}")
        return None


def RequestTool(metadata={}):
    """
    Make an HTTP request to a specified endpoint and return the result.
    """

    url = metadata.get("Url")
    raw_payload_keys = metadata.get("payload_keys", "")
    raw_payload_values = metadata.get("payload_values", "")

    headers = metadata.get("headers", {})
    method = metadata.get("method", "POST").upper()

    try:
        if not url:
            raise ValueError("The 'url' parameter is required in metadata.")

        if isinstance(raw_payload_keys, str):
            payload_keys = [key.strip() for key in raw_payload_keys.split(",")]
        elif isinstance(raw_payload_keys, list):
            payload_keys = raw_payload_keys
        else:
            raise ValueError(
                "Invalid type for 'payload_keys'. Expected str or list.")

         # Convert Values into list, Handles (str, list, and mixed)

        if isinstance(raw_payload_values, str):

            try:
                parsed_value = ast.literal_eval(raw_payload_values)
                if isinstance(parsed_value, list):
                    raw_payload_values = parsed_value
            except (ValueError, SyntaxError):
                pass
        else:
            raise ValueError(
                "Invalid type for 'payload_values'. Expected str or list.")

        payload = {
            "params": [
                {
                    "keyword": item[payload_keys[0]],
                    "page_id": item[payload_keys[1]]
                }
                for item in raw_payload_values
            ]
        }

        response = None

        if method == "GET":
            response = requests.get(url, params=payload, headers=headers)
        elif method == "POST":
            response = requests.post(url, json=payload, headers=headers)
        elif method == "PUT":
            response = requests.put(url, json=payload, headers=headers)
        elif method == "DELETE":
            response = requests.delete(url, json=payload, headers=headers)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        response.raise_for_status()  # Raise an HTTPError for bad responses (4xx and 5xx)

        data = response.json()

        response_data = ast.literal_eval(data['data'])

        print(response_data)

        path = []

        # Iterate through the response data and download videos/images
        media_list = []
    
        for keyword, content in response_data.items():
            brand = os.path.basename(content['keyword'])
            
            for media_id, media_info in content['data'].items():
                media_folder = os.path.join('static/', brand)
                video_folder = os.path.join(media_folder, "videos")
                image_folder = os.path.join(media_folder, "images")
                os.makedirs(video_folder, exist_ok=True)
                os.makedirs(image_folder, exist_ok=True)

                # Check for video
                if 'video' in media_info:
                    video_path = download_media(media_info['video'], video_folder,True)
                    if video_path:
                        media_list.append({"brand": brand, "type": "video","file name":video_path.split("/")[-1],"path": video_path})

                # Check for image
                elif 'image' in media_info:
                    image_path = download_media(media_info['image'], image_folder)
                    if image_path:
                        media_list.append({"brand": brand, "type": "image", "file name":image_path.split("/")[-1],"path": image_path})
        print(media_list)

        # Return the paths of all downloaded media
        meta_info = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
        }

        return {
            "success": True,
            "message": str(media_list),
            "metainfo": meta_info
        }

    except RequestException as e:
        raise RequestException(
            f"error - An error occurred during the HTTP request: {str(e)}")

    except Exception as e:
        raise ValueError(f"error - An unexpected error occurred: {str(e)}")