"""
Pydantic models for Agent input.
"""

from typing import Optional, List, Literal
from pydantic import BaseModel

class BaseInput(BaseModel):
    """Base class for all input models."""
    sender: Optional[str] = None  # Make sender optional
    type: str
    name: str
    user_input: str
    metadata: Optional[dict] = {}

    class Config():
        from_attributes = True
        json_schema_extra = {
            "example": {
                "sender": "1f23a2b7-97e3-4cfe-b6e0-1f0af3ca2d51",
                "name": "CrawlerAgent",
                "user_input": "What is the weather like today?",
                "metadata": {
                    "mode": "single",
                    "file_path": "",
                    "urls": ""
                }
            }
        }