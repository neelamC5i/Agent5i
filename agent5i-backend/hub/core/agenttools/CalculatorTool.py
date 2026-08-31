"""
Calculator Tool for performing basic mathematical calculations with colored logging.
"""

import re
from typing import Optional, Dict, Any
from langchain_core.tools import BaseTool
from colorama import Fore, Style

class CalculatorTool(BaseTool):
    """Tool that performs basic mathematical calculations."""

    name: str = "calculator"
    description: str = (
        "A calculator tool for performing basic mathematical operations."
        "Useful for when you need to perform calculations."
        "Input should be a mathematical expression as a string."
        "Supports basic operations (+, -, *, /, %)."
        "Example inputs: '2 + 2', '5 * (3 + 2)', '10 / 2', '7 % 3'"
    )
    
    def _is_safe_expression(self, expr: str) -> bool:
        """Check if the expression is safe to evaluate."""
        # Only allow basic operations and numbers
        return bool(re.match(r'^[\d\s\+\-\*\/\(\)\.\%\s]+$', expr))
    
    def _safe_eval(self, expr: str) -> float:
        """Safely evaluate a basic mathematical expression."""
        # Empty environment to ensure only basic operations are used
        safe_env = {}
        
        try:
            return eval(expr, {"__builtins__": {}}, safe_env)
        except Exception as e:
            return f"Error: {str(e)}"
    
    def _run(
        self,
        expression: str,
    ) -> str:
        """Use the tool to calculate the result of a mathematical expression."""
        if not expression:
            return "Error: Empty expression"
        
        if not self._is_safe_expression(expression):
            return "Error: Invalid or potentially unsafe expression"
        
        result = self._safe_eval(expression)
        
        print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 50}")
        print(Fore.MAGENTA + f"{expression} = {result}")
        print(Style.BRIGHT + Fore.CYAN + f"{'=' * 50}\n")

        return str(result)

    async def _arun(self, expression: str):
        """Use the tool asynchronously."""
        # For fast synchronous operations, we can just call _run directly
        # If needed in the future, we can use asyncio.to_thread for true async execution
        return self._run(expression)
