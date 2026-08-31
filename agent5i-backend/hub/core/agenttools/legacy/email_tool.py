from langchain_core.tools import tool, BaseTool
from typing import Type
from pydantic import BaseModel, Field
from django.core.mail import send_mail
from django.conf import settings


class EmailToolInput(BaseModel):
    subject: str = Field(description="Email subject line")
    message: str = Field(description="Email message content")
    to_email: list = Field(description="List of recipient email addresses")

class EmailTool(BaseTool):
    name: str = "email_tool"
    description: str = "A tool for sending emails using Django's email functionality."
    args_schema: Type[BaseModel] = EmailToolInput
    
    def _run(self, subject: str, message: str, to_email: list) -> str:
        """Execute the email sending operation."""
        try:
            send_mail(
                subject=subject,
                message=message,
                from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@example.com'),
                recipient_list=to_email,
                fail_silently=False,
            )
            return f"Email sent successfully to {', '.join(to_email)}"
        except Exception as e:
            return f"Failed to send email: {str(e)}"
