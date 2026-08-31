import os
import ast
import re
from pathlib import Path
from django.core.management.base import BaseCommand
from tools.models import MCPTool
import openai
import requests
from hub.core.toolkit.tools.UploadToAzureBlobTool import UploadToAzureBlobTool


class Command(BaseCommand):
    help = 'Discover and register MCP tools from server files'
    
    def generate_image(self, tool_name):
        try:
            AZURE_OPENAI_ENDPOINT="https://ailabs-learning.openai.azure.com"
            AZURE_OPENAI_API_KEY="c1f4d2ddb59f4edf99abe5dfcb75fef9"
            AZURE_OPENAI_API_KEY=os.environ.get("AZURE_OPENAI_API_KEY")
            AZURE_OPENAI_API_VERSION="2024-02-01"
 
            client = openai.AzureOpenAI(
                api_key=AZURE_OPENAI_API_KEY,
                api_version=AZURE_OPENAI_API_VERSION,
                base_url=f'{AZURE_OPENAI_ENDPOINT}/openai/deployments/Dalle3'
            )

            prompt=f"Generate a sleek and modern icon for the MCP tool '{tool_name}'. The icon should visually represent an AI-powered MCP server and must be Black and white. The style should be minimalistic, clean, and suitable for UI display."

            size = "1024x1024"

            results = client.images.generate(
                prompt=prompt, size=size, n=1, quality="standard", style="vivid")
            
            image_url = results.data[0].url

            # Download the image
            image_response = requests.get(image_url)
            image_response.raise_for_status()  # Check if the download was successful

            # Define the file path
            file_extension = image_url.split('.')[-1].split("?")[0]  # Extract file extension
            print(file_extension)
            dir_path = os.path.join(os.getcwd(), 'static')
            if not os.path.exists(dir_path):
                os.mkdir(dir_path)
            file_path = os.path.join(dir_path, f"{tool_name}.{file_extension}")

            # Save the image locally
            with open(file_path, 'wb') as file:
                file.write(image_response.content)

            return file_path, f"{tool_name}.{file_extension}"
        
        except Exception as error:
            print("Error details:", {"name": type(error).__name__, "message": str(error)})
            return None, None
    
    def handle(self, *args, **kwargs):
        mcp_tools_dir = Path("hub/core/mcp_tools")
        AZURE_BLOB_ACCOUNT_NAME = os.environ.get("AZURE_BLOB_ACCOUNT_NAME")
        AZURE_BLOB_ACCOUNT_KEY = os.environ.get("AZURE_BLOB_ACCOUNT_KEY")
        
        if not mcp_tools_dir.exists():
            self.stdout.write(self.style.ERROR('MCP tools directory not found'))
            return
        
        discovered_count = 0
        updated_count = 0
        
        # Process all MCP server files (removed restriction to only email and weather)
        # Get existing MCP tools in the database
        existing_mcp_tools = MCPTool.objects.values_list("name", flat=True)
        
        # Scan MCP server files
        for server_file in mcp_tools_dir.glob("*_server.py"):
            if server_file.name.startswith("__"):
                continue
                
            server_name = server_file.stem.replace("_server", "")
            tools_info = self._extract_tools_from_server(server_file)
            
            for tool_info in tools_info:
                print(f'MCP Tool: {tool_info["name"]} from server {server_name}')
                
                try:
                    mcp_tool, created = MCPTool.objects.get_or_create(
                        name=tool_info["name"],
                        defaults={
                            "description": tool_info.get("description", ""),
                            "created_by": [0],  # visible to all users by default
                        }
                    )
                    
                    if created:
                        discovered_count += 1
                        self.stdout.write(
                            self.style.SUCCESS(f"Added MCP tool: {tool_info['name']}")
                        )
                        
                        # Generate Image for new MCP tool
                        generated_image, filename = self.generate_image(tool_name=tool_info["name"])
                        if generated_image and filename:
                            UploadToAzureBlobTool()._run(
                                account_name=AZURE_BLOB_ACCOUNT_NAME,
                                blob_name=filename,
                                container_name="static",
                                local_path=generated_image,
                                account_key=AZURE_BLOB_ACCOUNT_KEY,
                            )
                    else:
                        # Update existing tool
                        mcp_tool.description = tool_info.get("description", mcp_tool.description)
                        mcp_tool.save()
                        updated_count += 1
                        
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f"Failed to process MCP tool {tool_info['name']}: {e}")
                    )
        
        self.stdout.write(
            self.style.SUCCESS(
                f"MCP tool discovery completed. Added: {discovered_count}, Updated: {updated_count}"
            )
        )
    
    def _extract_tools_from_server(self, server_file):
        """Extract tool information from MCP server file"""
        tools = []
        print(f"DEBUG: Processing file: {server_file}")
        
        try:
            with open(server_file, 'r') as f:
                content = f.read()
            
            tree = ast.parse(content)
            print(f"DEBUG: Parsed AST successfully")
            
            function_count = 0
            for node in ast.walk(tree):
                # Check for BOTH sync and async functions
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):  # ← ADD ast.AsyncFunctionDef
                    function_count += 1
                    print(f"DEBUG: Found function: {node.name} (async: {isinstance(node, ast.AsyncFunctionDef)})")
                    
                    decorator_count = 0
                    for decorator in node.decorator_list:
                        decorator_count += 1
                        print(f"DEBUG: Function {node.name} has decorator #{decorator_count}")
                        
                        # Handle both @mcp.tool and @mcp.tool()
                        is_mcp_tool = False
                        
                        if isinstance(decorator, ast.Call):
                            print(f"DEBUG: Decorator is Call (like @mcp.tool())")
                            if (isinstance(decorator.func, ast.Attribute) and
                                decorator.func.attr == 'tool' and
                                isinstance(decorator.func.value, ast.Name) and
                                decorator.func.value.id == 'mcp'):
                                print(f"DEBUG: Found @mcp.tool() pattern")
                                is_mcp_tool = True
                        elif isinstance(decorator, ast.Attribute):
                            print(f"DEBUG: Decorator is Attribute (like @mcp.tool)")
                            print(f"DEBUG: Attribute name: {decorator.attr}")
                            if (decorator.attr == 'tool' and
                                isinstance(decorator.value, ast.Name) and
                                decorator.value.id == 'mcp'):
                                print(f"DEBUG: Found @mcp.tool pattern")
                                is_mcp_tool = True
                        else:
                            print(f"DEBUG: Decorator type: {type(decorator)}")
                        
                        if is_mcp_tool:
                            func_name = node.name
                            docstring = ast.get_docstring(node) or f"MCP tool: {func_name}"
                            print(f"DEBUG: Adding MCP tool: {func_name}")
                            
                            tools.append({
                                "name": func_name,
                                "description": docstring.split('\n')[0][:200]
                            })
                            break
            
            print(f"DEBUG: Total functions found: {function_count}")
            print(f"DEBUG: Total MCP tools found: {len(tools)}")
            
        except Exception as e:
            print(f"DEBUG: Error parsing file: {e}")
            self.stdout.write(
                self.style.ERROR(f"Error parsing {server_file}: {e}")
            )
        
        return tools