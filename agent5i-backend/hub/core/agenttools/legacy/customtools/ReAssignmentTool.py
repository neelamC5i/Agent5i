"""
Reassigner to reassign a shipment to a different carrier.
"""

import os
import random, logging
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
        "REQUIRED tool for all shipment reassignments. "
        "Writes shipment reassignment data back to the database. "
        "MUST be called for every reassignment request. "
        "Input: shipment_id (string) and old_carrier (string). "
        "Output: Confirmation message with new carrier assignment."
    )
    
    def _run(
        self,
        shipment_id: str,
        old_carrier: str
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
            SET carrier_name = :new_carrier
            WHERE shipment_id = :shipment_id
        """)

        carrier_list = ['Delhivery', 'DHL', 'BlueDart', 'FedEx', 'GATI']

        new_carrier = random.choice([carrier for carrier in carrier_list if carrier != old_carrier])    
    
        try:
            with engine.begin() as connection:
                connection.execute(sql, {
                    "new_carrier": new_carrier,
                    "shipment_id": shipment_id
                })

                return "Successfully reassigned shipment ID " + shipment_id + " to carrier " + new_carrier + "."
        except Exception as e:
            logger.error(f"Error writing back to database: {e}")
            return f"Failed to reassign shipment ID {shipment_id} due to an error."
        
    def _arun(
        self,
        shipment_id: str,
        old_carrier: str,
    ) -> str:
        raise NotImplementedError("Asynchronous write back is not implemented yet.")

class ReAssignmentTool(BaseTool):
    """Reassign tool to reschedule a shipment."""

    name = "reassign_tool"
    description = "Reassigns a shipment based on the provided shipment ID."

    def _run(self, shipment_id: str, old_carrier: str) -> str:
        """
        Use the tool to reschedule a shipment.
        """

        # Configure LLM
        llm = AzureChatOpenAI(
            deployment_name=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            api_version="2024-02-15-preview",
            temperature=0,
        )

        tools = [WriteBackTool()]

        system_prompt = f"""You are an intelligent agent that helps reassign shipments.
        
        CRITICAL INSTRUCTIONS:
        1. You MUST call the write_back_tool to update the database with a new carrier assignment
        2. You are REQUIRED to use the write_back_tool for every shipment reassignment request
        3. Do NOT provide any response until you have successfully called the write_back_tool
        4. After calling write_back_tool, provide the confirmation message from the tool's response
        
        Process:
        - Always call write_back_tool with the shipment_id and old_carrier parameters
        - Wait for the tool's response confirming the database update
        - Return the confirmation message from the tool
        
        Remember: You cannot complete a reassignment without calling write_back_tool first.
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

        input = f"MANDATORY: You must reassign shipment ID {shipment_id} from current carrier {old_carrier} to a new carrier. Use write_back_tool to complete this reassignment. Do not respond until you have called write_back_tool and received confirmation."

        result = agent_executor.invoke({
            "input": input
        })

        return result['output']
    
    async def _arun(self, shipment_id: str, old_carrier: str) -> str:
        raise NotImplementedError("Asynchronous reassignment is not implemented yet.")