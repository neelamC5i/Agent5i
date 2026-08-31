import json
import os
from pathlib import Path
import requests
import base64
import logging

from hub.utils.custom_logging import setup_logging
from hub.config import AZURE_OPENAI_CONFIG

setup_logging()
logger = logging.getLogger("project_logger")


class GPT4VDescriptor:
    def __init__(self, system_prompt) -> None:
        self.headers = {
            "Content-Type": "application/json",
            "api-key": AZURE_OPENAI_CONFIG["gpt4v_key"],
        }
        self.payload = {
            "messages": [
                {
                    "role": "system",
                    "content": [
                        {
                            "type": "text",
                            "text": system_prompt
                        }
                    ]
                }
            ],
            "temperature": 0.7,
            "top_p": 0.95,
            "max_tokens": 4096
        }

    def get_description(self, image_path: Path | None, ai_prompt):
        # IMAGE_PATH = "YOUR_IMAGE_PATH"

        if image_path:
            encoded_image = base64.b64encode(
                open(str(image_path), 'rb').read()).decode('ascii')
            user_message = {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{encoded_image}"
                        }
                    },
                    {
                        "type": "text",
                        "text": ai_prompt
                    }
                ]
            }
        else:
            user_message = {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": ai_prompt
                    }
                ]
            }
        self.payload["messages"].append(user_message)

        # Send request
        try:

            logger.info(f"Request URL: {AZURE_OPENAI_CONFIG['gpt4v_endpoint']}")
            # logger.info(f"Request Headers: {self.headers}")
            # logger.info(f"Request Payload: {json.dumps(self.payload)}")


            response = requests.post(
                AZURE_OPENAI_CONFIG["gpt4v_endpoint"], headers=self.headers, json=self.payload)
            # Will raise an HTTPError if the HTTP request returned an unsuccessful status code
            logging.info(response.json())
            response.raise_for_status()
            logging.info(response)
            gpt4v_description = response.json(
            )['choices'][0]['message']['content']
            logging.info(gpt4v_description)
            if "```json" in gpt4v_description:
                return json.loads(gpt4v_description.split("```json")[1].split("```")[0])
            else:
                return json.loads(gpt4v_description)
            
        # except requests.exceptions.HTTPError as error:
        #     logger.error(f"HTTP Error: {error}")
        #     raise IOError(f"Exception in calling GPT: {error}")
        except Exception as error:
            logger.error("GPT Error", exc_info=error)
            print("Exception calling GPT", error)
            # raise SystemExit(f"Failed to make the request. Error: {error}")
            # return {"text_description": "GPT Error", "image_type": "others"}
            raise IOError(f"Exception in calling GPT: {error}")
        
