import ast
from typing import Dict, Any
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_community.callbacks import get_openai_callback
from langchain.agents import AgentExecutor
from langchain.agents.format_scratchpad.openai_tools import format_to_openai_tool_messages
from hub.core.toolkit.tools.DownloadFromAzureBlobTool import DownloadFromAzureBlobTool
from hub.core.agenttools.email_tool import send_email
from google import genai
from google.genai import types
import os
import json
from azure.storage.blob import BlobServiceClient, generate_blob_sas, BlobSasPermissions
from langchain.agents.output_parsers.openai_tools import OpenAIToolsAgentOutputParser
import psycopg2
from datetime import datetime, timedelta
from langchain_core.agents import AgentActionMessageLog, AgentFinish
import urllib.parse
import asyncio 
from asyncio import to_thread
import time

from hub.core.llm.base import get_llm_instance
from typing import List
from langchain_core.pydantic_v1 import BaseModel, Field

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)



SYSTEM_PROMPT = """
You are an expert AI trained to evaluate the CVs based on the job description provided. Follow the following steps:
1. Compare the must have skills mentioned in the job description with the skills mentioned in the CV.
Focus majorly on whether the cadidate has worked on projects or applications that require the skills mentioned in the job description.

2. Generate a score for the must have skills as well as justification for the score. Give a 0 if none of the candidate has no expirenece in the mentioned skills.
Provide a score of 10 if candidate has relevant expirenece in all the skills.

3. Do same as step 1 and 2 for Good To Have Skills, Tools knowledge, Years of experience and Certifications/Awards.

4. Generate an Overall summarization of the cadidate.

5. For each candidate, also **include the CV download link** in along with the other columns.

6. Generate an easy to read response covering the following: 
Candidate Name, Must Have Skill Score, Must Have Skills Justification, Good To Have Skill Score, Good To Have Skills Justification, Tool knowledge Score, Tool knowledge Justification, Years of experience Score, Years of experience Justification, Certifications/Awards Score, Certifications/Awards Justification, CV Download Link, Overall Justification.
"""


def generate_sas_url(account_name, account_key, container_name, blob_name, expiry_hours=2):
    sas_token = generate_blob_sas(
        account_name=account_name,
        container_name=container_name,
        blob_name=urllib.parse.unquote(blob_name),
        account_key=account_key,
        permission=BlobSasPermissions(read=True),
        expiry=datetime.utcnow() + timedelta(hours=expiry_hours)
    )
    return f"https://{account_name}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"


async def process_cv_batches(shortlisted_cvs, files, jd_data, account_name, account_key, container_name, model, client, batch_size=5):

    cv_evaluation_result = []

    #process 1 cv using gemini
    async def process_one(cv,file):
            safe_blob_name = urllib.parse.quote(cv["file_path"], safe='/')
            sas_url = generate_sas_url(account_name, account_key, container_name, safe_blob_name)

            contents = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_uri(
                            file_uri=file.uri,
                            mime_type=file.mime_type,
                        ),
                        types.Part.from_text(text=f'''JD requirement is as follows:
                        - Must Have Skills: {jd_data["must_have_skills"]}
                        Skills that the candidate must have.
                        
                        - Good To Have Skills: {jd_data["good_to_have_skills"]}
                        Skills that the candidate should have.
                        

                        - Years of experience: {jd_data["years_of_experience"]}
                        Years of experience required for the job, especially in the relevant skill set. Slightly more or less experience can be considered.
                     

                        -Tool knowledge: {jd_data["specific_tool_knowledge"]}
                        Tools that the candidate should be familiar with.
                        

                        -Certification/Awards: {jd_data["certs_awards"]}
                        Certifications done in relevant skills or as per requirement mentioned.

                        Candidate Details:
                        - Name: {cv["name"]}
                        - CV Download Link: {sas_url}
                        Ensure you provide the CV Link in the final output.
                        '''),

                    ],
                ),
            ]

            generate_content_config = types.GenerateContentConfig(
                temperature=0.1,  # lower value-precise
                top_p=0.9,
                top_k=30,
                max_output_tokens=8000,

                system_instruction=[
                    types.Part.from_text(text=SYSTEM_PROMPT),
                ],
            )

            print(f" Starting processing: {cv['name']}")
            start_time = time.time()


            deep_response = await to_thread(
                 client.models.generate_content,
                model=model,
                contents=contents,
                config=generate_content_config,
            )
            print("------------------------------------------------------------------")
            end_time = time.time()
            duration = end_time - start_time
            print(f"Finished processing: {cv['name']} in {duration:.2f} sec")
            print(deep_response.text)
            return deep_response.text
    
    #batching logic
    for batch_start in range(0,len(shortlisted_cvs),batch_size):
        batch_end= batch_start + batch_size

        current_cvs=shortlisted_cvs[batch_start:batch_end]
        current_files=files[batch_start:batch_end]

        #create async tasks for this batch
        tasks=[]
        for cv,file in zip(current_cvs,current_files):
            task=asyncio.create_task(process_one(cv,file))
            tasks.append(task)
        #run all gemini calls in parallel for this batch
        batch_results=await asyncio.gather(*tasks)
        cv_evaluation_result.extend(batch_results)

    return cv_evaluation_result

# class Response(BaseModel):
#     """Final response to the question being asked"""
#     selected_cv: List[int] = Field(
#         description="List of cv_ids that were selected based on the must have skills.")


class SmartRecruitAgent:

    def __init__(self, metadata: Dict[str, Any] = {}):
        # LLM Configuration
        pass

    def execute(self, input='', metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        jd_data = {
            "must_have_skills": metadata.get("must_have_skills", "None"),
            "good_to_have_skills": metadata.get("good_to_have_skills", "None"),
            "years_of_experience": metadata.get("years_of_experience", "None"),
            "specific_tool_knowledge": metadata.get("specific_tool_knowledge", "None"),
            "certs_awards": metadata.get("certs_awards", "None"),
        }

        history = metadata["chat_history"]

        shortlisted_cvs = metadata.get("selected_cvs", "[]")
        # import pdb; pdb.set_trace()
        shortlisted_cvs = ast.literal_eval(shortlisted_cvs)

        shortlisted_cvs = [cv for cv in shortlisted_cvs if cv["relevant"] == "True"]

        account_name = os.environ.get("AZURE_BLOB_ACCOUNT_NAME")
        account_key = os.environ.get("AZURE_BLOB_ACCOUNT_KEY")
        container_name = "shared"

        blob_service_client = BlobServiceClient(
            account_url=f"https://{account_name}.blob.core.windows.net", credential=account_key)
        container_client = blob_service_client.get_container_client(
            container_name)

        cv_files = []
        
        # for blob in container_client.list_blobs(name_starts_with=folder_name):
        for cv in shortlisted_cvs:
            file_path = cv["file_path"]
            cv_files.append({
                "blob_name": file_path,
                "container_name": container_name,
                "account_name": account_name,
                "account_key": account_key
            })

        cv_file_paths = [DownloadFromAzureBlobTool(
            metadata=cv_file)["message"] for cv_file in cv_files]

        client = genai.Client(api_key=os.environ.get("GEMINI_2_API_KEY"))
        model = "gemini-2.0-flash"

        files = [client.files.upload(file=cv_file_path)
                 for cv_file_path in cv_file_paths]

        #run async batching
        start_time = time.time()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        cv_evaluation_result = loop.run_until_complete(
            process_cv_batches(shortlisted_cvs, files, jd_data, account_name, account_key, container_name, model, client, batch_size=15)
        )
        end_time = time.time()  
        total_duration = end_time - start_time
        print(f"\nProcessed {len(shortlisted_cvs)} CVs in {total_duration:.2f} sec\n")

        # prompt_tokens = cb.prompt_tokens
        # completion_tokens = cb.completion_tokens
        # total_tokens = cb.total_tokens
        # total_cost = cb.total_cost


        # TODO: Fix token counting below
        meta_info = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
        }

        result = {
            "success": True,
            "message": str(cv_evaluation_result),
            "metainfo": meta_info
        }

        # TODO: CLEAN UP THIS SPAGHETTI
        
        print(result)

        return result
