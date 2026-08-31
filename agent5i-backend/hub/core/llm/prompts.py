import json
import logging

from hub.utils.custom_logging import setup_logging


setup_logging()
logger = logging.getLogger("project_logger")


def __get_relevant_previous_chunks(previous_page_chunks):
    relevant_previous_page_chunks = []
    previous_page_chunks_reversed = previous_page_chunks[::-1]
    for chunk in previous_page_chunks_reversed:
        if chunk["section_type"] not in ["header", "footer"]:
            relevant_previous_page_chunks.append(chunk)
            if len(relevant_previous_page_chunks) > 1:
                return relevant_previous_page_chunks[::-1]
    return relevant_previous_page_chunks[::-1]


def get_document_section_format():
    section_json_format = """JSON keys | Description
section_type | Can be text_description, header, footer, or image.
image_type | Identify the image type if section_type is an image. Image type can be chart, graph, image, or analytics_data. Empty if section_type is text, header, or footer.
heading | Heading for the section as in the page image. The heading may be on the previous page or generate a heading if not present for the content. For images use the image title as the heading. The heading may be repeated if there are multiple contents for the same heading. The heading can not be empty. If the section type is header or footer then set the heading as header or footer respectively.
sub_heading | sub-heading if present for the heading. May be repeated if there are multiple contents under the same sub-heading.
content | Content present under the heading or subheading. For images or title-only content or empty pages include a suitable description as content. If the image is of type chart, graph, or analytics_data then include a detailed description of the image with a conclusion so that the data conveyed by the chart, graph, or analytics_data is not lost. Content can not be empty.
"""
    return section_json_format


def get_enhance_question_system_prompt():
    system_prompt = """You are an AI tool that is part of an AI chatbot to answer questions from documents.
You will be given with a user question and the conversation history of the user and chatbot.
The user question is used to retrieve relevant document chunks from a vector index using vector similarity search.
The user question is passed to the vector index without the conversation history which causes it to miss out relevant documents since the some necessary keyword or context may not be present in the new question.
Your task is to enhance the user question by considering the conversation history so that it retrieves all relevant documents.
"""
    return system_prompt


def get_enhance_question_user_prompt(question: str, message_history: list):
    system_prompt = """Given a user question and a conversation history, detect whether the question requires a vector search or not.
The question doesn't require a vector search if it is not related to HR documents. Eg: Greeting question.
If the question requires vector search to retrieve relevant documents then enhance the question using conversation history to improve vector search.

Conversation History:
{}

User Question: {}

You should always return the enhanced question in the following JSON format.
{{
    'question_type': <str: Set it to either vector_search if the query requires a vector search. If vector search not required then set it to non_vector_search. Possible values: vector_search, non_vector_search.>
    'enhanced_question': <str: Enhanced question for improving the vector search. If the question enhancement is not needed or if it is non_vector_search question then set it to the original question only.>
}}
""".format(json.dumps(message_history, indent=4), question)
    return system_prompt

def get_qa_system_prompt():
    system_prompt = """You are an AI assistant that helps people to find information from a set of documents. 
You will be given with relevant processed document sections to answer a question asked by the human.
Documents are processed using NLP methods and are arranged as document sections in JSON formats.
Each page in a document is composed of one or more sections.

Each document section has the following JSON format.
{}

You will be given with some relevant document sections identified to answer the query.
Not that the query is enhanced using an AI tool to generate an enhanced query to improve the vector search to retrieve these relevant documents.
You MUST answer strictly answer the current question from the relevant document sections only.
You MUST also identify references for your answer as the file names and page numbers of each document which is used to form the answer. References can be empty if not applicable for the question.
You will also be given with the previous conversation history (last 5 conversation) of the human to better understand the context of the current question.
""".format(get_document_section_format())
    return system_prompt


def get_qa_user_prompt(question: str, enhanced_question: str, relevant_document_sections: list, message_history: list):
    system_prompt = """Conversation History:
{}

Current Question: {}
Enhanced Question: {}

Relevant Document Sections retrieved using the enhanced question:
{}

You should always return the answer in the following JSON format.
{{
    'answer': <str: Contains answer to the current question strictly from the relevant document sections.>
    'references': [
        {{
            "file_name": <file_name_1>
            "page_num": <page_num_1>
        }}
    ]
}}
""".format(json.dumps(message_history, indent=4), question, enhanced_question, json.dumps(relevant_document_sections, indent=4))
    return system_prompt


def get_gpt4v_chunking_system_prompt():
    system_prompt = """You are an AI assistant that helps people identify page layout and extracts a document's content from page images of the document.
You can identify headings, subheadings, content, images, and other information from the page image of a given document.
You can extract the content from each of these identified sections without losing information.
For images like charts, graphs, or analytics data you can convert them to a detailed text description with a conclusion."""
    return system_prompt


def get_gpt4v_chunking_user_prompt(previous_page_chunks):
    relevant_previous_chunks = __get_relevant_previous_chunks(
        previous_page_chunks)
    ai_prompt = """Identify the page layout and extract the content from each section of the following page image.
Return a list of JSON objects with the following keys.
{}

You can refer to previous page sections while generating sections for the current page.
Sections from the previous page:
{}


You MUST generate a valid JSON response.

Page Image:
""".format(get_document_section_format(), json.dumps(relevant_previous_chunks[-2:], indent=4))
    # print(ai_prompt)
    return ai_prompt

def get_json_formatter_system_prompt():
    prompt = """You are an AI assistant that helps different input data in different formats like JSON, text into a valid JSON output format specified by the user."""
    logger.info(f"System Prompt: {prompt}")
    return prompt


def get_json_formatter_user_prompt(input_data, output_json_format_string):
    prompt = """Input data:
{}

Convert the above response into the JSON format given below.
Output JSON format:
{}

Converted JSON Output:
""".format(input_data, output_json_format_string)
    return prompt


def get_json_formatter_completion_prompt(input_data, output_json_format_string):
    """Prompt for the GPT 3.5 turbo model without system prompt.
    """
    prompt = """Convert the below input data into the JSON format.
Input data can be in different format like JSON, text, etc.

Input Data:
{}


Transform the above input data into the following JSON structure.
JSON format:
{}


Transformed JSON:
""".format(input_data, output_json_format_string)
    return prompt


def get_summary_regeneration_system_prompt():
    prompt = """You are an AI assistant who regenerates summary of a given document based on the comments provided by the user.
You can use the additional information if provided for summary regeneration."""
    logger.info(f"System Prompt: {prompt}")
    return prompt


def get_summary_regeneration_user_prompt(current_summary: str, user_comment: str, additional_info: list) -> str:
    json_format = {
        "new_summary": "new summary based on user comment"
    }
    prompt = """Regenerate the current document summary given below based on the user comment.

Current Summary:
{}

User Comment:
{}

Additional Information:
{}

Return the response in JSON format as below
JSON Format:
{}

JSON Response:""".format(current_summary, user_comment, json.dumps(additional_info[:2], indent=4), json.dumps(json_format, indent=4))

    logger.info(f"User Prompt: {prompt}")
    return prompt


def get_stream_summary_generation_prompt(current_summary: str, user_comment: str, additional_info: list) -> str:
    prompt = """Regenerate the current document summary given below based on the user comment.
Current Summary:
{}

User Comment:
{}

You may use the additional information related to the user comment if needed for regeneration.
Additional Information
{}

New Summary based on User Comment:
""".format(current_summary, user_comment, json.dumps(additional_info[:2], indent=4))
    logger.info(f"Streaming Prompt: {prompt}")
    return prompt
