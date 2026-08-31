import os
from django.core.management.base import BaseCommand
from agents.models import Tool, Category
import ast
import openai
import requests
from hub.core.toolkit.tools.UploadToAzureBlobTool import UploadToAzureBlobTool

class Command(BaseCommand):
    help = 'Scan the Tools folder for new Python files, extract metadata keys, and add them as Tools.'

    def generate_image(self, tool_name):
        try:

            AZURE_OPENAI_ENDPOINT="https://ailabs-learning.openai.azure.com"
            AZURE_OPENAI_API_KEY="c1f4d2ddb59f4edf99abe5dfcb75fef9"
            AZURE_OPENAI_API_VERSION="2024-02-01"
 
            client = openai.AzureOpenAI(
                api_key=AZURE_OPENAI_API_KEY,
                api_version=AZURE_OPENAI_API_VERSION,
                base_url=f'{AZURE_OPENAI_ENDPOINT}/openai/deployments/Dalle3'
            )

            prompt=f"Generate a sleek and modern icon for the tool '{tool_name}'. The icon should visually represent an AI-powered assistant or worker and must be Black and white . The style should be minimalistic, clean, and suitable for UI display ."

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

            return file_path,f"{tool_name}.{file_extension}"
        
        except Exception as error:
            print("Error details:", {"name": type(error).__name__, "message": str(error)})

    def handle(self, *args, **kwargs):
        # Directory containing agent files
        TOOLS_FOLDER = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..", "hub/core/toolkit/tools"))
        AZURE_BLOB_ACCOUNT_NAME=os.environ.get("AZURE_BLOB_ACCOUNT_NAME")
        AZURE_BLOB_ACCOUNT_KEY=os.environ.get("AZURE_BLOB_ACCOUNT_KEY")

        
        # Get all Python files in the agents folder
        python_files = [f for f in os.listdir(TOOLS_FOLDER) if f.endswith(".py")]

        # Existing agents in the database
        existing_agents = Tool.objects.values_list("name", flat=True)

        # Find new files that are not in the database
        new_files = [f for f in python_files if os.path.splitext(f)[0] not in existing_agents and os.path.splitext(f)[0]!="__init__"]

        if not new_files:
            self.stdout.write(self.style.WARNING('No new tool found.'))
            return

        # Process new files
        for file in new_files:
            tool_name = os.path.splitext(file)[0]
            file_path = os.path.join(TOOLS_FOLDER, file)

    
            print(f'File : {tool_name} and path {file_path}')

            try:
                # Parse the Python file to extract metadata keys
                input_params = self.extract_metadata_keys(file_path)

                # Create a new tool
                new_tool = Tool.objects.create(
                    name=tool_name,
                    description=f"",
                    input_params=input_params,  # Assign extracted keys as input_params
                    output_params=[]  # Default empty list for output_params
                )

                self.stdout.write(self.style.SUCCESS(f"Added new tool: {tool_name} with inputs: {input_params}"))

                #Generate Image
                generated_image,filename=self.generate_image(tool_name="Search Tool")
                UploadToAzureBlobTool()._run(
                    account_name=AZURE_BLOB_ACCOUNT_NAME,
                    blob_name=filename,
                    container_name="static",
                    local_path=generated_image,
                    account_key=AZURE_BLOB_ACCOUNT_KEY,
                )
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Failed to process file {file}: {e}"))

        self.stdout.write(self.style.SUCCESS('Completed scanning for new tools.'))

    def extract_metadata_keys(self,file_path):
        """
        Parses a Python file to extract keys used with metadata["key"] or metadata.get("key").
        """
        with open(file_path, "r") as file:
            tree = ast.parse(file.read())


        metadata_keys = set()

        # For Metadata["Key"]

        def visit_node(node):
                if isinstance(node, ast.Subscript):
                    # We are interested in 'Constant' type slices within 'Subscript'
                    if isinstance(node.value, ast.Name) and node.value.id == "metadata":
                        if isinstance(node.slice, ast.Constant):
                            metadata_keys.add(node.slice.value)

                # Recursively visit child nodes
                for child in ast.iter_child_nodes(node):
                    visit_node(child)
        
        visit_node(tree)

            

        input_params = []
        for key in metadata_keys:
            input_param = {
                "name": key,  # The key will be the "name"
                "title": key.capitalize(),  # Capitalize the key for the "title"
                "field_type": "text",  # Default to "text" for now
                "placeholder": f"Please enter {key}"  # Placeholder based on the key
            }
            input_params.append(input_param)

        return input_params
