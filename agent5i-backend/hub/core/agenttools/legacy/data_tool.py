
from langchain_core.tools import Tool
from langchain_experimental.utilities.python import PythonREPL

class data_tool:
    name:str = "data_tool"
    description:str = "Use this tool after you have generate python code and want to run it."
    
def python_tool():
    """
    Create and return a Python REPL tool for executing Python code.
    
    This tool allows the agent to run Python code snippets and get their output.
    Use this tool after you have generated Python code and want to run it.
    
    Returns:
        Tool: A LangChain Tool instance for Python code execution.
    """
    python_repl = PythonREPL()
    repl_tool = Tool(
        name="python_repl",
        description="Use this tool after you have generate python code and want to run it.",
        func=python_repl.run,
    )
    return repl_tool