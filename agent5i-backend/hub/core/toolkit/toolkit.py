"""
Module Name: toolkit.py
Description: This module contains the ToolKit class, which holds all the functions/tools. 
"""

# toolkit.py
import os
import inspect
import importlib.util
from typing import Dict, Any, Callable, List

import json
class ToolKitException(Exception):
    """Base exception class for ToolKit errors"""
    pass

class DirectoryNotFoundError(ToolKitException):
    """Raised when the tools directory is not found"""
    def __init__(self, directory: str):
        self.directory = directory
        self.message = f"Tools directory not found at: {directory}"
        super().__init__(self.message)

class ToolLoadError(ToolKitException):
    """Raised when there's an error loading a specific tool"""
    def __init__(self, tool_name: str, reason: str):
        self.tool_name = tool_name
        self.reason = reason
        self.message = f"Failed to load tool '{tool_name}': {reason}"
        super().__init__(self.message)

class ToolExecutionError(ToolKitException):
    """Raised when there's an error executing a tool"""
    def __init__(self, tool_name: str, error: str):
        self.tool_name = tool_name
        self.error = error
        self.message = f"Error executing tool '{tool_name}': {error}"
        super().__init__(self.message)

class ToolKit:
    def __init__(self):
        self.tools: Dict[str, Callable] = {}
        self.tools_dir = os.path.join(os.path.dirname(__file__), 'tools')
        
        # Ensure the tools directory exists
        if not os.path.exists(self.tools_dir):
            raise DirectoryNotFoundError(self.tools_dir)

    def _load_tool(self, tool_name: str) -> bool:
        """
        Dynamically loads a specific tool function from the tools directory
        
        Args:
            tool_name (str): Name of the tool to load
            
        Returns:
            bool: True if tool was loaded successfully
            
        Raises:
            ToolLoadError: If there's an error loading the tool
        """
        # Check if tool is already loaded
        if tool_name in self.tools:
            return True
            
        # Construct the file path
        file_path = os.path.join(self.tools_dir, f"{tool_name}.py")
        
        # Check if the tool file exists
        if not os.path.exists(file_path):
            raise ToolLoadError(tool_name, f"Tool file not found at {file_path}")
            
        try:
            # Load the module
            spec = importlib.util.spec_from_file_location(tool_name, file_path)
            if not spec or not spec.loader:
                raise ToolLoadError(tool_name, "Invalid module specification")
                
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # Get the function with the same name as the file
            if not hasattr(module, tool_name):
                raise ToolLoadError(tool_name, f"Module does not contain function '{tool_name}'")
                
            self.tools[tool_name] = getattr(module, tool_name)
            return True
            
        except Exception as e:
            raise ToolLoadError(tool_name, str(e))

    def execute_tool(self, name: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Loads (if necessary) and executes the specified tool with given metadata
        
        Args:
            name (str): Name of the tool to execute
            metadata (Dict[str, Any]): Metadata to pass to the tool
            
        Returns:
            Dict[str, Any]: Tool execution results
            
        Raises:
            ToolLoadError: If the tool cannot be loaded
            ToolExecutionError: If there's an error during tool execution
        """
        try:
            # Try to load the tool if it's not already loaded
            if name not in self.tools:
                self._load_tool(name)

            tool_entry = self.tools[name]

            # Legacy tools are simple callables that expect the metadata dict directly.
            if not inspect.isclass(tool_entry):
                return tool_entry(metadata)

            # Modern tools are classes exposing a _run method.
            tool_instance = tool_entry()
            if not hasattr(tool_instance, '_run'):
                raise ToolExecutionError(name, "Tool class does not define a '_run' method")

            if "user_id" in metadata and hasattr(tool_instance, "user_id"):
                tool_instance.user_id = metadata.get("user_id")

            run_signature = inspect.signature(tool_instance._run)
            tool_params = set(run_signature.parameters.keys())

            agent_specific_fields = {'mode', 'chat_history', 'rules', 'outputType', 'tools',
                                   'system_prompt', 'input_variables', 'input_item', 'supervisor',
                                   'workers', 'max_iterations', 'logging_config'}
            filtered_metadata = {
                k: v for k, v in metadata.items()
                if k in tool_params and k not in agent_specific_fields
            }

            return tool_instance._run(**filtered_metadata)

            # result=tool_instance._run(**metadata)

            # if isinstance(result, str):
            #     result=json.loads(result)
            # return result

        except ToolLoadError as e:
            return {
                "success": False,
                "message": str(e),
                "metainfo": {}
            }
        except Exception as e:
            print(f"Error: {e}")
            raise

def _tool_args_schema(tool_obj: Any):
    """
    Read args_schema from a toolkit tool without executing legacy function tools.

    Most modern tools are BaseTool subclasses with args_schema on the class.
    Legacy tools are plain functions (``def FooTool(metadata={})``) — calling
    them to probe schema would run real tool logic (LLM calls, HTTP, etc.).
    """
    schema_class = getattr(tool_obj, "args_schema", None)
    if schema_class is not None:
        return schema_class
    if not inspect.isclass(tool_obj):
        return None
    try:
        init_sig = inspect.signature(tool_obj.__init__)
    except (TypeError, ValueError):
        return None
    for param in init_sig.parameters.values():
        if param.name == "self":
            continue
        if param.default is inspect.Parameter.empty and param.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        ):
            return None
    try:
        return getattr(tool_obj(), "args_schema", None)
    except TypeError:
        return None


def get_tool_input_params_from_hub(tool_name: str) -> List[Dict[str, Any]]:
    """
    Load a toolkit tool by name and return input parameter definitions from its
    args_schema (Pydantic model). Used so the workflow-chat API and workflow
    nodes show the actual tool parameters (e.g. Blob Name, Container Name for
    DownloadFromAzureBlobTool) instead of a generic "Input" field.

    Returns:
        List of dicts with keys: name, title, description, field_type, placeholder, required.
        Returns [] if the tool cannot be loaded or has no args_schema.
    """
    tools_dir = os.path.join(os.path.dirname(__file__), "tools")
    file_path = os.path.join(tools_dir, f"{tool_name}.py")
    if not os.path.exists(file_path):
        return []

    try:
        spec = importlib.util.spec_from_file_location(tool_name, file_path)
        if not spec or not spec.loader:
            return []
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not hasattr(module, tool_name):
            return []

        tool_class = getattr(module, tool_name)
        schema_class = _tool_args_schema(tool_class)
        if schema_class is None:
            return []

        # Pydantic v2: model_fields; v1: __fields__
        fields = getattr(schema_class, "model_fields", None) or getattr(
            schema_class, "__fields__", None
        )
        if not fields:
            return []

        FILE_FIELD_NAMES = {"file_path", "file", "upload", "upload_file"}

        result = []
        for field_name, field_info in fields.items():
            desc = getattr(field_info, "description", None) or ""
            if desc:
                desc = str(desc)
            # Pydantic v2: .required; v1: .required or default is PydanticUndefined
            required = getattr(field_info, "required", True)
            if hasattr(field_info, "is_required") and callable(field_info.is_required):
                required = field_info.is_required()
            title = field_name.replace("_", " ").title()
            placeholder = desc[:80] if desc else f"Please enter {title.lower()}"

            field_type = "file" if field_name in FILE_FIELD_NAMES else "text"

            result.append({
                "name": field_name,
                "title": title,
                "description": desc,
                "field_type": field_type,
                "placeholder": placeholder,
                "required": required,
                "input": "",
            })
        return result
    except Exception as e:
        import logging
        logging.getLogger(__name__).debug("get_tool_input_params_from_hub(%s) failed: %s", tool_name, e)
        return []
