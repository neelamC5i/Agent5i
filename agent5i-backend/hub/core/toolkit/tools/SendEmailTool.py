import logging
import os
import mimetypes
import ast
from django.core.mail import send_mail
from django.core.mail import EmailMessage
from config.settings import ADMIN_EMAIL
from langchain_core.tools import BaseTool
from hub.utils.path_utils import resolve_data_path
import json

logger = logging.getLogger(__name__)

class SendEmailTool(BaseTool):
    """A tool for sending mails or emails"""
    
    name: str = "SendEmailTool"
    description: str = "Send emails with subject, body, recipients, and file attachments."
    
    def _run(
        self,
        subject: str,
        body: str, 
        to_email: str,
        file_path: str = "",
        format_type: str = "plain",
        inline_images: str = ""
    ) -> str:
        """
        Sending mails or emails

        Args:
        subject (str): The subject of the email
        body (str): The body of the email
        to_email (list): The recipient's email
        file_path (str): File attachment for the email
        format_type (str): Email format type - "plain" (default), "html", or "rtf"
        inline_images (str): Single image path for inline image in HTML emails
        """
        try:
            if type(to_email) is str:
                emails = to_email.replace(" ", "").split(",")
            else:
                emails = to_email
            
            # Create the email object
            email = EmailMessage(
                subject,
                body,
                ADMIN_EMAIL,
                emails
            )
            
            # Set the content type based on format_type
            if format_type.lower() == "html":
                email.content_subtype = "html"
            elif format_type.lower() == "rtf":
                # For RTF, handle it as an attachment
                original_body = body
                email.body = "This email contains RTF content. Please see the attachment."
                email.attach("message.rtf", original_body, "application/rtf")
            elif format_type.lower() == "plain":
                email.content_subtype = "plain"
            else:
                email.content_subtype = "plain"
            
            # Add inline image if provided (for HTML emails) - only 1 image supported
            if inline_images and format_type.lower() == "html":
                image_path = inline_images
                content_id = "image1"
                
                try:
                    resolved_image = resolve_data_path(image_path, ensure_exists=True)
                    with open(resolved_image, 'rb') as img:
                        image_data = img.read()
                        filename = os.path.basename(str(resolved_image))
                        mime_type = mimetypes.guess_type(str(resolved_image))[0] or 'image/jpeg'
                        
                        from email.mime.image import MIMEImage
                        mime_image = MIMEImage(image_data, _subtype=mime_type.split('/')[1])
                        mime_image.add_header('Content-ID', f'<{content_id}>')
                        mime_image.add_header('Content-Disposition', 'inline', filename=filename)
                        
                        email.attach(mime_image)
                    
                    # Ensure HTML body has the reference
                    if f"cid:{content_id}" not in body:
                        email.body = body + f'<br><img src="cid:{content_id}">'
                        
                except (FileNotFoundError, ValueError) as e:
                    logger.error("SendEmailTool: inline image not found: input=%s error=%s", image_path, e)
            
            # Add file attachments if provided
            if file_path:
                file_paths = file_path.replace(" ", "").split(",")
                
                for fp in file_paths:
                    fp = fp.strip()
                    if not fp:
                        continue
                    try:
                        resolved_fp = resolve_data_path(fp, ensure_exists=True)
                        filename = os.path.basename(str(resolved_fp))
                        mime_type, _ = mimetypes.guess_type(str(resolved_fp))
                        with open(resolved_fp, 'rb') as file:
                            email.attach(filename, file.read(), mime_type or 'application/octet-stream')
                        logger.info("SendEmailTool: attached file: input=%s resolved=%s", fp, resolved_fp)
                    except (FileNotFoundError, ValueError) as e:
                        logger.error("SendEmailTool: attachment not found: input=%s error=%s", fp, e)
            
            # Send the email
            email.send()
            
            result = {
                "success": True,
                "message": "success",
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                }
            }
            
            return result
        
        except Exception as e:
            error_result = {
                "success": False,
                "message": f"Failed to send email: {str(e)}",
                "metainfo": {"error": str(e)}
            }
            return error_result
    
    async def _arun(
        self,
        subject: str,
        body: str,
        to_email: str,
        file_path: str = "",
        format_type: str = "plain", 
        inline_images: str = ""
    ) -> str:
        """Async version of the tool"""
        return self._run(subject, body, to_email, file_path, format_type, inline_images)