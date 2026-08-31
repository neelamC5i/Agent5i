"""
Investigation Protocol Tool for handling various shipment operations.
Intelligently identifies the type of issue and calls the appropriate writebacktool.
"""

import os
import random
import logging
from datetime import datetime
from typing import Dict, Any
from langchain_core.tools import BaseTool
from sqlalchemy import create_engine, text
from langchain_openai import AzureChatOpenAI

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from dotenv import load_dotenv

load_dotenv()


class CancelShipmentTool(BaseTool):
    """Tool to cancel a shipment."""

    name = "cancel_shipment_tool"
    description = (
        "REQUIRED tool for shipment cancellations. "
        "Cancels a shipment by updating the current_status in SAP table to 'CANCELLED'. "
        "MUST be called for every shipment cancellation request. "
        "Input: shipment_id (string) and cancellation_reason (string). "
        "Output: Confirmation message with cancellation details."
    )
    
    def _run(
        self,
        shipment_id: str,
        cancellation_reason: str = "Customer request"
    ) -> str:
        """Cancel a shipment."""

        db_user = os.getenv("DB_USER")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST")
        db_name = os.getenv("DB_STAGING_NAME")
        db_port = os.getenv("DB_PORT")

        database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        engine = create_engine(database_url)

        sql = text("""
            UPDATE sap
            SET current_status = 'CANCELLED',
                resolution_required = :cancellation_reason,
                updated_at = CURRENT_TIMESTAMP
            WHERE shipment_id = :shipment_id
        """)

        try:
            with engine.begin() as connection:
                connection.execute(sql, {
                    "cancellation_reason": cancellation_reason,
                    "shipment_id": shipment_id
                })

                return f"Successfully cancelled shipment ID {shipment_id} with reason: {cancellation_reason}."
        except Exception as e:
            logger.error(f"Error cancelling shipment: {e}")
            return f"Failed to cancel shipment ID {shipment_id}."
        
    async def _arun(
        self,
        shipment_id: str,
        cancellation_reason: str = "Customer request"
    ) -> str:
        """Use the tool asynchronously."""
        return self._run(shipment_id, cancellation_reason)


class ChangeRouteTool(BaseTool):
    """Tool to change shipment route."""

    name = "change_route_tool"
    description = (
        "REQUIRED tool for changing shipment routes. "
        "Updates the route_id in the deltax table. "
        "MUST be called for every route change request. "
        "Input: shipment_id (string) and new_route (string). "
        "Output: Confirmation message with new route details."
    )
    
    def _run(
        self,
        shipment_id: str,
        new_route: str
    ) -> str:
        """Change shipment route."""

        db_user = os.getenv("DB_USER")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST")
        db_name = os.getenv("DB_STAGING_NAME")
        db_port = os.getenv("DB_PORT")

        database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        engine = create_engine(database_url)

        sql = text("""
            UPDATE deltax
            SET route_id = :new_route
            WHERE shipment_id = :shipment_id
        """)

        try:
            with engine.begin() as connection:
                connection.execute(sql, {
                    "new_route": new_route,
                    "shipment_id": shipment_id
                })

                return f"Successfully updated route_id for shipment ID {shipment_id} to: {new_route}."
        except Exception as e:
            logger.error(f"Error updating route_id: {e}")
            return f"Failed to update route_id for shipment ID {shipment_id}."
        
    async def _arun(
        self,
        shipment_id: str,
        new_route: str
    ) -> str:
        """Use the tool asynchronously."""
        return self._run(shipment_id, new_route)


class ChangePlateTool(BaseTool):
    """Tool to change vehicle plate number."""

    name = "change_plate_tool"
    description = (
        "REQUIRED tool for changing vehicle plate numbers. "
        "Updates the plate_number in the deltax table for a shipment. "
        "MUST be called for every plate change request. "
        "Input: shipment_id (string) and new_plate_number (string). "
        "Output: Confirmation message with new plate number."
    )
    
    def _run(
        self,
        shipment_id: str,
        new_plate_number: str
    ) -> str:
        """Change vehicle plate number."""

        db_user = os.getenv("DB_USER")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST")
        db_name = os.getenv("DB_STAGING_NAME")
        db_port = os.getenv("DB_PORT")

        database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        engine = create_engine(database_url)

        sql = text("""
            UPDATE deltax
            SET plate_number = :new_plate_number
            WHERE shipment_id = :shipment_id
        """)

        try:
            with engine.begin() as connection:
                connection.execute(sql, {
                    "new_plate_number": new_plate_number,
                    "shipment_id": shipment_id
                })

                return f"Successfully updated plate_number for shipment ID {shipment_id} to: {new_plate_number}."
        except Exception as e:
            logger.error(f"Error updating plate_number: {e}")
            return f"Failed to update plate_number for shipment ID {shipment_id}."
        
    async def _arun(
        self,
        shipment_id: str,
        new_plate_number: str
    ) -> str:
        """Use the tool asynchronously."""
        return self._run(shipment_id, new_plate_number)


class ChangeStatusTool(BaseTool):
    """Tool to change shipment status."""

    name = "change_status_tool"
    description = (
        "REQUIRED tool for changing shipment status. "
        "Updates the current_status in the SAP table (e.g., IN_TRANSIT, DELIVERED, PENDING, etc.). "
        "MUST be called for every status change request. "
        "Input: shipment_id (string) and new_status (string). "
        "Output: Confirmation message with new status."
    )
    
    def _run(
        self,
        shipment_id: str,
        new_status: str
    ) -> str:
        """Change shipment status."""

        db_user = os.getenv("DB_USER")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST")
        db_name = os.getenv("DB_STAGING_NAME")
        db_port = os.getenv("DB_PORT")

        database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        engine = create_engine(database_url)

        # Validate status
        valid_statuses = ['PENDING', 'IN_TRANSIT', 'DELIVERED', 'CANCELLED', 'DELAYED', 'RETURNED']
        if new_status.upper() not in valid_statuses:
            new_status = 'PENDING'  # Default to PENDING if invalid status

        sql = text("""
            UPDATE sap
            SET current_status = :new_status,
                updated_at = CURRENT_TIMESTAMP
            WHERE shipment_id = :shipment_id
        """)

        try:
            with engine.begin() as connection:
                connection.execute(sql, {
                    "new_status": new_status.upper(),
                    "shipment_id": shipment_id
                })

                return f"Successfully updated current_status for shipment ID {shipment_id} to: {new_status.upper()}."
        except Exception as e:
            logger.error(f"Error updating current_status: {e}")
            return f"Failed to update current_status for shipment ID {shipment_id}."
        
    async def _arun(
        self,
        shipment_id: str,
        new_status: str
    ) -> str:
        """Use the tool asynchronously."""
        return self._run(shipment_id, new_status)


class UpdateTrackingTool(BaseTool):
    """Tool to update tracking information."""

    name = "update_tracking_tool"
    description = (
        "REQUIRED tool for updating tracking/resolution information. "
        "Updates the resolution_required field in the SAP table. "
        "MUST be called for every tracking/resolution update request. "
        "Input: shipment_id (string) and tracking_info (string). "
        "Output: Confirmation message with updated tracking/resolution info."
    )
    
    def _run(
        self,
        shipment_id: str,
        tracking_info: str
    ) -> str:
        """Update tracking/resolution information."""

        db_user = os.getenv("DB_USER")
        db_password = os.getenv("DB_PASSWORD")
        db_host = os.getenv("DB_HOST")
        db_name = os.getenv("DB_STAGING_NAME")
        db_port = os.getenv("DB_PORT")

        database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        engine = create_engine(database_url)

        sql = text("""
            UPDATE sap
            SET resolution_required = :tracking_info,
                updated_at = CURRENT_TIMESTAMP
            WHERE shipment_id = :shipment_id
        """)

        try:
            with engine.begin() as connection:
                connection.execute(sql, {
                    "tracking_info": tracking_info,
                    "shipment_id": shipment_id
                })

                return f"Successfully updated resolution_required for shipment ID {shipment_id} to: {tracking_info}."
        except Exception as e:
            logger.error(f"Error updating resolution_required: {e}")
            return f"Failed to update resolution_required for shipment ID {shipment_id}."
        
    async def _arun(
        self,
        shipment_id: str,
        tracking_info: str
    ) -> str:
        """Use the tool asynchronously."""
        return self._run(shipment_id, tracking_info)


class InvestigationProtocolTool(BaseTool):
    """Investigation protocol tool to handle various shipment operations."""

    name = "investigation_protocol_tool"
    description = "Handles various shipment operations like cancellations, route changes, plate changes, status updates, and tracking updates based on the issue type."

    def _run(self, shipment_id: str, issue_type: str, additional_info: str = "") -> str:
        """
        Use the tool to handle various shipment operations.
        
        Args:
            shipment_id: The ID of the shipment to operate on
            issue_type: The type of issue/operation (cancel, route, plate, status, tracking)
            additional_info: Additional information needed for the operation
        """

        current_date = datetime.now().date()

        # Configure LLM
        llm = AzureChatOpenAI(
            deployment_name=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            api_version="2024-02-15-preview",
            temperature=0,
        )

        # Initialize all available tools
        tools = [
            CancelShipmentTool(),
            ChangeRouteTool(),
            ChangePlateTool(),
            ChangeStatusTool(),
            UpdateTrackingTool()
        ]

        system_prompt = f"""You are an intelligent investigation protocol agent that handles various shipment operations.
        
        CRITICAL INSTRUCTIONS:
        1. Analyze the issue_type and additional_info to determine the appropriate action
        2. You MUST call the appropriate tool to update the database
        3. You are REQUIRED to use one of the available tools for every request
        4. Do NOT provide any response until you have successfully called the appropriate tool
        5. After calling the tool, provide the confirmation message from the tool's response
        
        Available Operations and Tools:
        - For cancellations: Use cancel_shipment_tool with shipment_id and cancellation_reason
        - For route changes: Use change_route_tool with shipment_id and new_route
        - For plate changes: Use change_plate_tool with shipment_id and new_plate_number
        - For status updates: Use change_status_tool with shipment_id and new_status
        - For tracking updates: Use update_tracking_tool with shipment_id and tracking_info
        
        Process:
        1. Analyze the issue_type: "{issue_type}" and additional_info: "{additional_info}"
        2. Determine which tool is most appropriate
        3. Extract the necessary parameters from the provided information
        4. Call the appropriate tool with the correct parameters
        5. Wait for the tool's response confirming the database update
        6. Return the confirmation message from the tool
        
        Issue Type Analysis:
        - "cancel" or "cancellation" → use cancel_shipment_tool
        - "route" or "destination" → use change_route_tool
        - "plate" or "vehicle" → use change_plate_tool
        - "status" or "state" → use change_status_tool
        - "tracking" or "track" → use update_tracking_tool
        
        Remember: You cannot complete any operation without calling the appropriate tool first.
        The current date is {current_date}.
        """

        # Create agent using create_agent (LangChain 1.0 pattern)
        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt=system_prompt
        )

        input_text = f"""MANDATORY: You must handle the shipment operation for shipment ID {shipment_id}.
        Issue Type: {issue_type}
        Additional Information: {additional_info}
        
        Analyze the issue type and additional information to determine the appropriate action, then use the correct tool to complete the operation. Do not respond until you have called the appropriate tool and received confirmation."""

        # Invoke the agent with messages
        result = agent.invoke({
            "messages": [HumanMessage(content=input_text)]
        })

        # Extract the final response from the messages
        # The last message should be the agent's final response
        messages = result.get("messages", [])
        if messages:
            final_message = messages[-1]
            # Extract content from AIMessage
            if hasattr(final_message, 'content'):
                return final_message.content
            else:
                return str(final_message)
        
        return "No response generated."
    
    async def _arun(self, shipment_id: str, issue_type: str, additional_info: str = "") -> str:
        """Use the tool asynchronously."""
        current_date = datetime.now().date()

        # Configure LLM
        llm = AzureChatOpenAI(
            deployment_name=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME"),
            api_version="2024-02-15-preview",
            temperature=0,
        )

        # Initialize all available tools
        tools = [
            CancelShipmentTool(),
            ChangeRouteTool(),
            ChangePlateTool(),
            ChangeStatusTool(),
            UpdateTrackingTool()
        ]

        system_prompt = f"""You are an intelligent investigation protocol agent that handles various shipment operations.
        
        CRITICAL INSTRUCTIONS:
        1. Analyze the issue_type and additional_info to determine the appropriate action
        2. You MUST call the appropriate tool to update the database
        3. You are REQUIRED to use one of the available tools for every request
        4. Do NOT provide any response until you have successfully called the appropriate tool
        5. After calling the tool, provide the confirmation message from the tool's response
        
        Available Operations and Tools:
        - For cancellations: Use cancel_shipment_tool with shipment_id and cancellation_reason
        - For route changes: Use change_route_tool with shipment_id and new_route
        - For plate changes: Use change_plate_tool with shipment_id and new_plate_number
        - For status updates: Use change_status_tool with shipment_id and new_status
        - For tracking updates: Use update_tracking_tool with shipment_id and tracking_info
        
        Process:
        1. Analyze the issue_type: "{issue_type}" and additional_info: "{additional_info}"
        2. Determine which tool is most appropriate
        3. Extract the necessary parameters from the provided information
        4. Call the appropriate tool with the correct parameters
        5. Wait for the tool's response confirming the database update
        6. Return the confirmation message from the tool
        
        Issue Type Analysis:
        - "cancel" or "cancellation" → use cancel_shipment_tool
        - "route" or "destination" → use change_route_tool
        - "plate" or "vehicle" → use change_plate_tool
        - "status" or "state" → use change_status_tool
        - "tracking" or "track" → use update_tracking_tool
        
        Remember: You cannot complete any operation without calling the appropriate tool first.
        The current date is {current_date}.
        """

        # Create agent using create_agent (LangChain 1.0 pattern)
        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt=system_prompt
        )

        input_text = f"""MANDATORY: You must handle the shipment operation for shipment ID {shipment_id}.
        Issue Type: {issue_type}
        Additional Information: {additional_info}
        
        Analyze the issue type and additional information to determine the appropriate action, then use the correct tool to complete the operation. Do not respond until you have called the appropriate tool and received confirmation."""

        # Invoke the agent asynchronously with messages
        result = await agent.ainvoke({
            "messages": [HumanMessage(content=input_text)]
        })

        # Extract the final response from the messages
        # The last message should be the agent's final response
        messages = result.get("messages", [])
        if messages:
            final_message = messages[-1]
            # Extract content from AIMessage
            if hasattr(final_message, 'content'):
                return final_message.content
            else:
                return str(final_message)
        
        return "No response generated."