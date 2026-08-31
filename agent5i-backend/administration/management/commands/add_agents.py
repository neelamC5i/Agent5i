import os
from django.core.management.base import BaseCommand
from agents.models import Agent, Category
import ast
import requests
import openai
from hub.core.toolkit.tools.UploadToAzureBlobTool import UploadToAzureBlobTool

class Command(BaseCommand):
    help = 'Scan the agents folder for new Python files, extract metadata keys, and add them as agents.'

    def generate_image(self, agent_name):
        try:

            AZURE_OPENAI_ENDPOINT="https://ailabs-learning.openai.azure.com"
            AZURE_OPENAI_API_KEY="c1f4d2ddb59f4edf99abe5dfcb75fef9"
            AZURE_OPENAI_API_VERSION="2024-02-01"
 
            client = openai.AzureOpenAI(
                api_key=AZURE_OPENAI_API_KEY,
                api_version=AZURE_OPENAI_API_VERSION,
                base_url=f'{AZURE_OPENAI_ENDPOINT}/openai/deployments/Dalle3'
            )

            prompt=f"Generate a sleek and modern icon for the agent '{agent_name}'. The icon should visually represent an AI-powered assistant or worker and must be Black and white . The style should be minimalistic, clean, and suitable for UI display ."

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
            file_path = os.path.join(dir_path, f"{agent_name}.{file_extension}")

            # Save the image locally
            with open(file_path, 'wb') as file:
                file.write(image_response.content)

            return file_path,f"{agent_name}.{file_extension}"
        
        except Exception as error:
            print("Error details:", {"name": type(error).__name__, "message": str(error)})

    def handle(self, *args, **kwargs):
            
           

        AGENTS_FOLDER = os.path.abspath(os.path.join(
            os.path.dirname(__file__), "../../..", "hub/core/agents"))

        DEFAULT_CATEGORY_NAME = "General Purpose"
        category, _ = Category.objects.get_or_create(
            name=DEFAULT_CATEGORY_NAME)

        python_files = [f for f in os.listdir(
            AGENTS_FOLDER) if f.endswith(".py")]

        AZURE_BLOB_ACCOUNT_NAME=os.getenv("AZURE_BLOB_ACCOUNT_NAME")
        AZURE_BLOB_ACCOUNT_KEY=os.getenv("AZURE_BLOB_ACCOUNT_KEY")

        existing_agents = Agent.objects.values_list("name", flat=True)

        new_files = [f for f in python_files if os.path.splitext(
            f)[0] not in existing_agents and os.path.splitext(f)[0] != "__init__"]

        if not new_files:
            self.stdout.write(self.style.WARNING('No new agents found.'))
            return

        for file in new_files:

            agent_name = os.path.splitext(file)[0]
            file_path = os.path.join(AGENTS_FOLDER, file)

            if agent_name in ["SkeletonAgent", "SampleAgent"]:
                continue

            print(f'File : {agent_name} and path {file_path}')

            try:

                input_params = self.extract_metadata_keys(file_path)

                new_agent = Agent.objects.create(
                    name=agent_name,
                    description="",
                    category=category,
                    input_params=input_params,
                    output_params=[]
                )

                self.stdout.write(self.style.SUCCESS(
                    f"Added new agent: {agent_name} with inputs: {input_params}"))
                
                #Generate Image
                generated_image,filename=self.generate_image(agent_name=agent_name)
                UploadToAzureBlobTool()._run(
                    account_name=AZURE_BLOB_ACCOUNT_NAME,
                    blob_name=filename,
                    container_name="static",
                    local_path=generated_image,
                    account_key=AZURE_BLOB_ACCOUNT_KEY,
                )

            except Exception as e:
                self.stdout.write(self.style.ERROR(
                    f"Failed to process file {file}: {e}"))

        self.stdout.write(self.style.SUCCESS(
            'Completed scanning for new agents.'))

    def extract_metadata_keys(self, file_path):
        """
        Parses a Python file to extract keys used with metadata["key"] or metadata.get("key").
        """
        with open(file_path, "r") as file:
            tree = ast.parse(file.read())

        metadata_keys = set()

        def visit_node(node):
            if isinstance(node, ast.Subscript):
                if isinstance(node.value, ast.Name) and node.value.id == "metadata":
                    if isinstance(node.slice, ast.Constant):
                        if node.slice.value != "chat_history":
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
                # Placeholder based on the key
                "placeholder": f"Please enter {key}"
            }
            input_params.append(input_param)

        return input_params
