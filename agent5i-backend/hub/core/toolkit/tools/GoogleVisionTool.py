from PIL import Image
import numpy as np
from google.cloud import vision
from datetime import date


# Utility to convert PIL image to byte array
class Util:
    @staticmethod
    def pil_img_to_byte_array(image):
        import io
        img_byte_arr = io.BytesIO()
        image.save(img_byte_arr, format='PNG')
        return img_byte_arr.getvalue()


def GoogleVisionTool(metadata={}):
    """
    Use Google Vision API to find bounding boxes for logos in a single image.

    Args:
        metadata (dict): Dictionary containing:
            - image_path (str): Local path to image file
            - image_url (str): URL to image (optional)
            - project_code (str): Project code for tracking
    """
    project_code = metadata.get("project_code", "")
    if not project_code:
        raise ValueError("project_code is required in metadata")

    image_path = metadata.get("image_path")
    image_url = metadata.get("image_url")
    if image_path:
        image = Image.open(image_path)
    elif image_url:
        import requests
        from io import BytesIO
        resp = requests.get(image_url)
        image = Image.open(BytesIO(resp.content))
    else:
        raise ValueError("No image provided.")

    if isinstance(image, np.ndarray):
        image = Image.fromarray(image)
    image_bytes = Util.pil_img_to_byte_array(image)
    gcv_image = vision.Image(content=image_bytes)

    # Always use LOGO_DETECTION
    response = vision.ImageAnnotatorClient().logo_detection(image=gcv_image)
    logo_annotations = response.logo_annotations

    # Extract bounding boxes
    bounding_boxes = []
    for logo in logo_annotations:
        if hasattr(logo, 'bounding_poly') and logo.bounding_poly:
            box = [(vertex.x, vertex.y) for vertex in logo.bounding_poly.vertices]
            bounding_boxes.append({
                'description': getattr(logo, 'description', None),
                'bounding_box': box
            })

    image_info = image.size if image else None
    extract_date = date.today().strftime('%Y-%m-%d')
    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }
    return {
        "success": True,
        "message": str(bounding_boxes),
        "image_info": image_info,
        "metainfo": meta_info
    }


if __name__ == "__main__":
    # Example usage
    metadata = {
        "image_path": "static/ad.png",
        "project_code": "extended-argon-353406"
    }
    result = GoogleVisionTool(metadata)
    print(result)
