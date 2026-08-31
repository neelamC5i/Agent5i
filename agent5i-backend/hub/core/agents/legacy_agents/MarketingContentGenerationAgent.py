"""
Module Name: MarketingContentGenerationAgent.py
Description: MarketingContentGenerationAgent refactored to use a single LangChain create_agent.
"""

from langchain_core.messages import HumanMessage
from langchain_community.callbacks import get_openai_callback
import os
import docx
import PyPDF2
import pptx
from langchain.agents import create_agent

from hub.config import LLM_METHOD, LLM_CONFIG
from hub.core.prompt_hub.MarketingContentGenerationAgent import SYSTEM_PROMPT
from hub.core.agenttools.search_tools import crawl_urls
from hub.core.agenttools.email_tool import email_tool
from hub.core.llm.base import get_llm_instance


class MarketingContentGenerationAgent:
    """
    Class for the Marketing agent using single LangGraph create_react_agent.
    """
    
    def __init__(self, metadata={}):
        # ----- Configuration -----
        self.model_name = metadata.get("model", "gpt-4o-mini")
        self.user_id = metadata.get("user_id", "")
        self.post_type = metadata.get("post_type", "announcements")
        self.target_audience = metadata.get("target_audience", "general public")
        self.tone = metadata.get("tone", "professional")
        self.content_length = metadata.get("content_length", "medium")
        self.urls = metadata.get("urls")
        self.platform = metadata.get("platform")
        self.temperature = metadata.get("temperature", 0)

        # Configure LLM settings
        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature

        # Initialize LLM
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

        # ✅ LangGraph: Single agent for all marketing content generation tasks
        self.tools = [crawl_urls, email_tool]
        self.marketing_graph = create_agent(
            model=self.llm,
            tools=self.tools,
        )

        # Build system prompt with configuration
        self.SYSTEM_PROMPT = SYSTEM_PROMPT.format(
            platform=self.platform,
            post_type=self.post_type,
            target_audience=self.target_audience,
            tone=self.tone,
            content_length=self.content_length,
            urls=self.urls,
        )

    # ---------- File Processing Methods ----------

    def extract_text_from_docx(self, file_path):
        doc = docx.Document(file_path)
        return '\n'.join(para.text for para in doc.paragraphs)

    def extract_text_from_pdf(self, file_path):
        with open(file_path, "rb") as file:
            x = PyPDF2.PdfReader(file)
            text = ""
            for page in x.pages:
                text = text + page.extract_text()
        return text

    def extract_text_from_pptx(self, file_path):
        x = pptx.Presentation(file_path)
        text = ""
        for slide in x.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text = text + shape.text + "\n"
        return text

    def extract_text_from_file(self, file_path):
        """Get the file type and extract text accordingly."""
        x = os.path.splitext(file_path)[1].lower()
        if x == '.docx':
            return self.extract_text_from_docx(file_path)
        elif x == '.pdf':
            return self.extract_text_from_pdf(file_path)
        elif x == '.pptx':
            return self.extract_text_from_pptx(file_path)
        else:
            raise ValueError(f"Unsupported file type: {x}")

    def _generate_marketing_content_with_graph(self, content: str, urls: str, history: list) -> str:
        """
        Generic marketing content generation helper using single LangGraph agent:
        1. Send system prompt + content + urls to agent
        2. Return generated marketing content
        """
        # Build comprehensive input for the agent
        user_input = f"System Instructions: {self.SYSTEM_PROMPT}\n\nContent Request: {content}"
        
        if urls:
            user_input += f"\n\nURLs to research: {urls}"

        # Call LangGraph agent
        result = self.marketing_graph.invoke({
            "messages": history + [HumanMessage(content=user_input)]
        })

        # Extract generated content
        generated_content = result["messages"][-1].content
        return generated_content

    def execute(self, input, metadata={}):
        """
        Main execution method for marketing content generation.
        """
        # ----- File Processing -----
        file_path = None
        text_from_file = None

        if "file_path" in metadata and metadata["file_path"]:
            file_path = metadata["file_path"]
            try:
                text_from_file = self.extract_text_from_file(file_path)
            except Exception as e:
                return {"success": False, "message": f"Error extracting text from file: {str(e)}"}

        # Combine file info with user input
        if text_from_file:
            input = input + f"\n\nExtracted Content:\n{text_from_file}"
        
        # ----- Get URLs and History -----
        urls = metadata.get("urls")
        history = metadata.get("chat_history", [])
        
        # ----- Generate Marketing Content -----
        with get_openai_callback() as cb:
            response = self._generate_marketing_content_with_graph(input, urls, history)

        meta_info = {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": cb.total_cost,
        }

        result = {
            "success": True,
            "message": response,
            "metainfo": meta_info
        }

        return result
