"""
Waste Classifier Tool - classifies waste data as physical or system.
"""

import random
from langchain_core.tools import BaseTool

# dummy tool, will use call to a ML model in future.

class WasteClassifierTool(BaseTool):
    """Tool that classifies waste data as either physical or system waste."""

    name: str = "waste_classifier"
    description: str = (
        "Classifies waste data as either 'physical' or 'system' waste. "
        "Input should be a JSON string or dict containing waste data. "
        "The name of the input variable should be 'waste_data'."
    )

    def _run(self, waste_data: dict) -> str:
        """Use the tool."""
        classification = random.choice(["physical", "system"])
        return classification

    async def _arun(self, waste_data: dict) -> str:
        """Use the tool asynchronously."""
        return self._run(waste_data)
