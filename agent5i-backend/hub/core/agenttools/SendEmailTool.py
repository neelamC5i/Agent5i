"""
Holds all the tools that can crawl or call APIs for data.
"""

from langchain_core.tools import tool, StructuredTool, BaseTool
import os
import mimetypes
from django.core.mail import EmailMessage

ADMIN_EMAIL = 'ailabs.admin@course5i.com'

from dotenv import load_dotenv

load_dotenv()

EMAIL_BACKEND = os.getenv('EMAIL_BACKEND')
EMAIL_HOST = os.getenv('EMAIL_HOST')
EMAIL_PORT = os.getenv('EMAIL_PORT')
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS')

class SendEmailTool(BaseTool):
    name: str = "SendEmail"
    description: str = "Send an email to a recipient with optional attachment in specified format (plain, html, rtf)"
    def _run(self, subject: str, body: str, to_email: list, file_path: str = None, format_type: str = "plain"):
        try:
            if type(to_email) is str:
                emails = to_email.replace(" ", "")
                emails = emails.split(",")
                to_email = emails
                
            
            # Create the email object
            email = EmailMessage(
                subject,
                body,
                ADMIN_EMAIL,
                to_email
            )
            
            # Set the content type based on format_type
            if format_type.lower() == "html":
                email.content_subtype = "html"
            elif format_type.lower() == "rtf":
                # For RTF, we need to handle it as an attachment
                # Save the original body
                original_body = body
                # Set a plain text body as a fallback
                email.body = "This email contains RTF content. Please see the attachment."
                # Attach the RTF content
                email.attach("message.rtf", original_body, "application/rtf")
            elif format_type.lower() == "plain":
                # Explicitly set content_subtype to plain
                email.content_subtype = "plain"

            # Add attachment if file_path is provided
            if file_path:
                file_paths = file_path.replace(" ", "").split(",")
                
                for path in file_paths:
                    filename = os.path.basename(path)
                    mime_type, _ = mimetypes.guess_type(path)
                    try:
                        with open(path, 'rb') as file:
                            email.attach(filename, file.read(),
                                        mime_type or 'application/octet-stream')
                    except FileNotFoundError:
                        return f"Error: File not found - {path}"

            # Send the email
            email.send()
        except Exception as e:
            return f"Error sending email: {e}"
        return "Email sent successfully"
    
    async def _arun(self, subject: str, body: str, to_email: list, file_path: str = None, format_type: str = "plain"):
        """Use the tool asynchronously."""
        return self._run(subject, body, to_email, file_path, format_type)
