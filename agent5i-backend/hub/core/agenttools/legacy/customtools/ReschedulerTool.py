"""
Rescheduler to reschedule a shipment.
"""

import os
import logging
from datetime import datetime
from langchain_core.tools import BaseTool
from sqlalchemy import create_engine, text
from langchain_openai import AzureChatOpenAI

from langchain.agents import AgentExecutor
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.agents.format_scratchpad.openai_functions import format_to_openai_function_messages
from langchain.agents.output_parsers.openai_functions import OpenAIFunctionsAgentOutputParser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from dotenv import load_dotenv

load_dotenv()

class WriteBackTool(BaseTool):
    """Write back tool to write data back to the database."""

    name = "write_back_tool"
    description = (
        "REQUIRED tool for all shipment rescheduling. "
        "Writes shipment rescheduling data back to the database. "
        "MUST be called for every rescheduling request. "
        "Input: new_appointmen_date (string) and shipment_id (string). "
        "Output: Confirmation message with new appointment date."
    )
    
    def _run(
        self,
        new_appointmen_date: str,
        shipment_id: str,
    ) -> str:
        """Use the tool."""

        db_user = os.getenv("DB_USER")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST")
        db_name = os.getenv("DB_STAGING_NAME")
        db_port = os.getenv("DB_PORT")

        database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

        engine = create_engine(database_url)

        sql = text("""
            UPDATE deltax
            SET appointment_date = :new_appointmen_date
            WHERE shipment_id = :shipment_id
        """)

        try:
            with engine.begin() as connection:
                connection.execute(sql, {
                    "new_appointmen_date": new_appointmen_date,
                    "shipment_id": shipment_id
                })

                return "Successfully rescheduled shipment ID " + shipment_id + " to new appointment date " + new_appointmen_date + "."
        except Exception as e:
            logger.error(f"Error writing back to database: {e}")
            return f"Failed to reschedule shipment ID {shipment_id}."
        
    def _arun(
        self,
        new_appointmen_date: str,
        shipment_id: str,
    ) -> str:
        raise NotImplementedError("Asynchronous write back is not implemented yet.")

class ReschedulerTool(BaseTool):
    """Rescheduler tool to reschedule a shipment."""

    name = "rescheduler_tool"
    description = "Reschedules a shipment based on the provided shipment ID."

    def _run(self, shipment_id: str, current_appointment_date: str) -> str:
        """
        Use the tool to reschedule a shipment.
        """

        current_date = datetime.now().date()

        # Configure LLM
        llm = AzureChatOpenAI(
            deployment_name=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            api_version="2024-02-15-preview",
            temperature=0,
        )

        tools = [WriteBackTool()]

        system_prompt = f"""You are an intelligent agent that helps reschedule shipments.
        
        CRITICAL INSTRUCTIONS:
        1. You MUST call the write_back_tool to update the database with the new appointment date
        2. You are REQUIRED to use the write_back_tool for every shipment rescheduling request
        3. Do NOT provide any response until you have successfully called the write_back_tool
        4. After calling write_back_tool, provide the confirmation message from the tool's response
        
        Process:
        - Calculate the new appointment date as the existing appointment date plus 2 days
        - Always call write_back_tool with the new_appointmen_date and shipment_id parameters
        - Wait for the tool's response confirming the database update
        - Return the confirmation message from the tool
        
        Remember: You cannot complete a rescheduling without calling write_back_tool first.
        The current date is {current_date}.
        """

        # Create prompt template with proper agent_scratchpad handling
        messages = [
            ("system", system_prompt),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]

        prompt = ChatPromptTemplate.from_messages(messages)

        # Bind tools to LLM
        llm_with_tools = llm.bind_functions(tools)

        # Create the agent with proper scratchpad formatting
        agent = (
            {
                "input": lambda x: x["input"],
                "agent_scratchpad": lambda x: format_to_openai_function_messages(
                    x["intermediate_steps"]
                ),
            }
            | prompt
            | llm_with_tools
            | OpenAIFunctionsAgentOutputParser()
        )

        agent_executor = AgentExecutor(
            agent=agent,
            tools=tools,
            max_iterations=5,
            verbose=True,
            return_intermediate_steps=True,
            handle_parsing_errors=True,
            early_stopping_method="generate"
        )

        input = f"MANDATORY: You must reschedule shipment ID {shipment_id} from current appointment date {current_appointment_date} to a new date (add 2 days). Use write_back_tool to complete this rescheduling. Do not respond until you have called write_back_tool and received confirmation."

        result = agent_executor.invoke({
            "input": input
        })

        return result['output']
    
    async def _arun(self, shipment_id: str, new_date: str) -> str:
        raise NotImplementedError("Asynchronous rescheduling is not implemented yet.")