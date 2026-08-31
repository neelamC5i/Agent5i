"""
Tool for generating speech from text using Azure OpenAI API.
"""

from langchain_core.tools import BaseTool
import os
import subprocess
import json
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

AZURE_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")

class SpeechGenerationTool(BaseTool):
    """Generate speech from text using Azure OpenAI API."""

    name: str = "generate_speech"
    description: str = (
        "Generate speech from text using Azure OpenAI API. "
        "This tool converts text to speech and returns the path to the audio file. "
        "Input: Text to convert to speech and optional voice parameter. "
        "Output: Path to the generated audio file."
    )
    
    def _run(
        self,
        text: str,
        voice: str = "alloy", # available voices ['Alloy', 'Ash', 'Ballad', 'Coral', 'Echo', 'Fable', 'Onyx', 'Nova', 'Sage', 'Shimmer', 'Verse']
    ) -> str:
        """Use the tool to generate speech from text."""
        try:
            # Ensure static directory exists
            static_dir = Path("static")
            static_dir.mkdir(exist_ok=True)
            
            output_path = f'static/audio_{voice}.mp3'
            
            # API endpoint
            url = "https://agenthubv1devoai.openai.azure.com/openai/deployments/gpt-4o-mini-tts/audio/speech?api-version=2025-03-01-preview"
            
            # Headers
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {AZURE_API_KEY}"
            }
            
            # Payload
            payload = {
                "model": "gpt-4o-mini-tts",
                "input": text,
                "voice": voice
            }
            
            # Make the request directly using requests library instead of curl
            response = requests.post(url, headers=headers, json=payload)
            
            # Check if the request was successful
            if response.status_code == 200:
                # Save the audio content to a file
                with open(output_path, 'wb') as f:
                    f.write(response.content)
                
                # Verify file was created and has content
                file_size = os.path.getsize(output_path)
                if file_size > 0:
                    return f"Speech generated successfully. Audio file saved at: {output_path} (Size: {file_size} bytes)"
                else:
                    return f"Warning: Audio file was created but has zero size. API may have returned empty content."
            else:
                # Return error details
                return f"Error generating speech: HTTP Status {response.status_code}, Response: {response.text}"
            
        except Exception as e:
            return f"Error generating speech: {str(e)}"

    async def _arun(self, text: str, voice: str = "alloy"):
        """Use the tool asynchronously."""
        return self._run(text, voice)
