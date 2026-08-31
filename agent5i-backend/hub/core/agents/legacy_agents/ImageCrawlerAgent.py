"""
Module Name: ImageCrawlerAgent.py
Description: This module contains the ImageCrawlerAgent class, which can crawl images from the web
"""

from langchain.agents import AgentExecutor
from langchain.agents.format_scratchpad.openai_tools import format_to_openai_tool_messages
from langchain.agents.output_parsers.openai_tools import OpenAIToolsAgentOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_community.callbacks import get_openai_callback

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.ImageCrawlerAgent import (
    SYSTEM_PROMPT
)

# Load tools
from hub.core.agenttools.search_tools import (
    SearchTool
)

from hub.core.agenttools.email_tool import (
    send_email
)

from hub.core.agenttools.data_tool import (
    python_tool
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance

class ImageCrawlerAgent:
    """
    Class for the ImageCrawlerAgent agent.
    """

    def __init__(self, metadata={}):

        self.model_name = metadata.get("model", "gpt-4o-mini")

        self.temperature = metadata.get("temperature", 0)
        self.user_id = metadata.get("user_id","")


        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature
        
        self.tools = [SearchTool()]
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])
        
        self.MEMORY_KEY = "chat_history"
        
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad")
            ]
        )

        self.llm_with_tools = self.llm.bind_tools(tools=self.tools)
        
        self.agent = (
            {
                "input": lambda x: x["input"],
                "agent_scratchpad": lambda x: format_to_openai_tool_messages(
                    x["intermediate_steps"]
                ),
                "chat_history": lambda x: x["chat_history"],
            }
            | self.prompt
            | self.llm_with_tools
            | OpenAIToolsAgentOutputParser()
        )
        
        self.agent_executor = AgentExecutor(
            agent=self.agent,
            tools=self.tools,
            verbose=True,
            max_iterations=5,
            stream_runnable=False
        )

    def execute(self, input, metadata={}):
    
        history = metadata["chat_history"]
        with get_openai_callback() as cb:
            response = self.agent_executor.invoke({"input": input, "chat_history": history})
        
        prompt_tokens = cb.prompt_tokens
        completion_tokens = cb.completion_tokens
        total_tokens = cb.total_tokens
        total_cost = cb.total_cost

        meta_info = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "total_cost": total_cost,
        }

        result = {
            "success": True,
            "message": response["output"],
            "metainfo": meta_info
        }

        return result
    