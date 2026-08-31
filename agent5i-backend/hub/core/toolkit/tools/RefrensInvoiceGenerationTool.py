import ast
import json
import logging
from typing import Any, Dict, Type

import requests
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field


logger = logging.getLogger(__name__)


class RefrensInvoiceGenerationInput(BaseModel):
    """Input schema for Refrens invoice generation tool"""

    app_id: str = Field(description="Refrens appId for authentication")
    app_secret: str = Field(description="Refrens appSecret for authentication")
    url_key: str = Field(description="Refrens business urlKey")
    invoice_details: str = Field(
        description=(
            "Invoice payload as JSON string or Python dict-string as documented in "
            "Refrens create invoice API"
        )
    )
    api_base_url: str = Field(
        default="https://api.refrens.com",
        description="Refrens API base URL. Override only if your account uses a custom host.",
    )
    timeout_seconds: int = Field(
        default=60,
        description="HTTP timeout in seconds for auth and invoice API calls",
    )


class RefrensInvoiceGenerationTool(BaseTool):
    """A tool for generating invoices in Refrens using app credentials"""

    name: str = "RefrensInvoiceGenerationTool"
    description: str = (
        "Authenticate with Refrens using app_id and app_secret, then create an invoice "
        "for the provided business url_key using invoice_details payload."
    )
    args_schema: Type[BaseModel] = RefrensInvoiceGenerationInput

    @staticmethod
    def _parse_invoice_details(invoice_details: str) -> Dict[str, Any]:
        """Parse invoice details from JSON/string into a dictionary."""
        if isinstance(invoice_details, dict):
            return invoice_details

        if not isinstance(invoice_details, str) or not invoice_details.strip():
            raise ValueError("'invoice_details' must be a non-empty JSON string or dict")

        try:
            parsed = json.loads(invoice_details)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        try:
            parsed = ast.literal_eval(invoice_details)
            if isinstance(parsed, dict):
                return parsed
        except (ValueError, SyntaxError):
            pass

        raise ValueError("Unable to parse 'invoice_details' as a JSON object")

    def _run(
        self,
        app_id: str,
        app_secret: str,
        url_key: str,
        invoice_details: str,
        **kwargs,
    ) -> dict:
        """
        Authenticate to Refrens and generate an invoice.

        Returns:
            dict: Dictionary containing success status, message, and metainfo.
        """
        api_base_url: str = "https://api.refrens.com"
        timeout_seconds: int = 60
        metainfo = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
        }

        try:
            if not app_id or not app_secret:
                raise ValueError("Both 'app_id' and 'app_secret' are required")

            if not url_key:
                raise ValueError("'url_key' is required")
            invoice_payload = self._parse_invoice_details(invoice_details)

            base_url = api_base_url.rstrip("/")
            auth_url = f"{base_url}/authentication"
            create_invoice_url = f"{base_url}/businesses/{url_key}/invoices"

            headers = {"Content-Type": "application/json"}
            auth_payload = {
                "strategy": "app-secret",
                "appId": app_id,
                "appSecret": app_secret,
            }

            auth_response = requests.post(
                auth_url,
                json=auth_payload,
                headers=headers,
                timeout=timeout_seconds,
            )

            if auth_response.status_code >= 400:
                logger.error(
                    "Refrens authentication failed [%s]: %s",
                    auth_response.status_code,
                    auth_response.text,
                )
                return {
                    "success": False,
                    "message": f"Refrens authentication failed [{auth_response.status_code}]: {auth_response.text}",
                    "metainfo": {
                        **metainfo,
                        "status_code": auth_response.status_code,
                        "response_text": auth_response.text,
                    },
                }

            auth_data = auth_response.json()
            token = auth_data.get("accessToken") or auth_data.get("token")
            if not token:
                raise ValueError(
                    "Authentication succeeded but token was not found in response"
                )

            invoice_headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            }

            invoice_response = requests.post(
                create_invoice_url,
                json=invoice_payload,
                headers=invoice_headers,
                timeout=timeout_seconds,
            )

            response_payload: Any
            try:
                response_payload = invoice_response.json()
            except ValueError:
                response_payload = invoice_response.text

            if invoice_response.status_code >= 400:
                logger.error(
                    "Refrens invoice creation failed [%s]: %s",
                    invoice_response.status_code,
                    response_payload,
                )
                return {
                    "success": False,
                    "message": f"Refrens invoice creation failed [{invoice_response.status_code}]: {response_payload}",
                    "metainfo": {
                        **metainfo,
                        "status_code": invoice_response.status_code,
                        "response": response_payload,
                    },
                }

            return {
                "success": True,
                "message": json.dumps(response_payload),
                "metainfo": {
                    **metainfo,
                    "status_code": invoice_response.status_code,
                    "url_key": url_key,
                },
            }

        except requests.RequestException as e:
            logger.exception("RefrensInvoiceGenerationTool request failed")
            return {
                "success": False,
                "message": f"Request failed: {str(e)}",
                "metainfo": {**metainfo, "error": str(e)},
            }
        except Exception as e:
            logger.exception("RefrensInvoiceGenerationTool failed")
            return {
                "success": False,
                "message": f"Error while generating Refrens invoice: {str(e)}",
                "metainfo": {**metainfo, "error": str(e)},
            }

    async def _arun(
        self,
        app_id: str,
        app_secret: str,
        url_key: str,
        invoice_details: str,
        api_base_url: str = "https://api.refrens.com",
        timeout_seconds: int = 60,
        **kwargs,
    ) -> dict:
        """Async wrapper."""
        return self._run(
            app_id=app_id,
            app_secret=app_secret,
            url_key=url_key,
            invoice_details=invoice_details,
            api_base_url=api_base_url,
            timeout_seconds=timeout_seconds,
            **kwargs,
        )
