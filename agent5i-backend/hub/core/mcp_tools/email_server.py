# email_server.py
from typing import Dict, Any, Optional
import os
import sys
import mimetypes
import django
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

# Setup Django
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.core.mail import EmailMessage
from config.settings import ADMIN_EMAIL

load_dotenv()

mcp = FastMCP("Email")

# Static root for resolving file paths (consistent with file_ops_server)
STATIC_ROOT = BASE_DIR / "static"


def _resolve_file_path(fp: str) -> str:
    """Sanitize and resolve a file path for attachments/inline images.
    
    Strips common LLM-generated prefixes like 'sandbox:' and resolves
    relative paths against the static directory.
    """
    # Strip known LLM-generated prefixes
    for prefix in ("sandbox:", "file://"):
        if fp.startswith(prefix):
            fp = fp[len(prefix):]
    
    fp = fp.strip()
    path = Path(fp)
    
    # If the path is already absolute and exists, use it directly
    if path.is_absolute() and path.exists():
        return str(path)
    
    # Try resolving relative to static root
    static_path = STATIC_ROOT / (path.name if path.is_absolute() else path)
    if static_path.exists():
        return str(static_path)
    
    # Fallback to original (will fail with FileNotFoundError downstream)
    return fp


@mcp.tool()
async def send_email(
    subject: str,
    body: str,
    to_email: str,
    format_type: str = "plain",
    file_path: Optional[str] = None,
    inline_images: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send emails with optional attachments and inline images.
    Uses Django's EmailMessage with the same credentials as SendEmailTool.

    Args:
        subject (str): The subject of the email
        body (str): The body of the email
        to_email (str): Comma-separated list of recipient emails
        format_type (str): Email format type - "plain" (default), "html", or "rtf"
        file_path (str, optional): Comma-separated list of file paths to attach
        inline_images (str, optional): Path to an image file to include inline (for HTML emails)

    Returns:
        dict: Result of the email operation
    """
    try:
        # Parse recipient emails (same as SendEmailTool)
        if isinstance(to_email, str):
            emails = to_email.replace(" ", "").split(",")
        else:
            emails = to_email if isinstance(to_email, list) else [to_email]
        
        # Create the email object using Django's EmailMessage (same as SendEmailTool)
        email = EmailMessage(
            subject,
            body,
            ADMIN_EMAIL,  # From address from Django settings
            emails  # To addresses
        )
        
        # Set the content type based on format_type (same as SendEmailTool)
        if format_type.lower() == "html":
            email.content_subtype = "html"
        elif format_type.lower() == "rtf":
            # For RTF, handle it as an attachment (same as SendEmailTool)
            original_body = body
            email.body = "This email contains RTF content. Please see the attachment."
            email.attach("message.rtf", original_body, "application/rtf")
        elif format_type.lower() == "plain":
            email.content_subtype = "plain"
        else:
            email.content_subtype = "plain"
        
        # Add inline image if provided (for HTML emails) - same as SendEmailTool
        if inline_images and format_type.lower() == "html":
            image_path = _resolve_file_path(inline_images)
            content_id = "image1"
            
            try:
                with open(image_path, 'rb') as img:
                    image_data = img.read()
                    filename = os.path.basename(image_path)
                    mime_type = mimetypes.guess_type(image_path)[0] or 'image/jpeg'
                    
                    from email.mime.image import MIMEImage
                    mime_image = MIMEImage(image_data, _subtype=mime_type.split('/')[1])
                    mime_image.add_header('Content-ID', f'<{content_id}>')
                    mime_image.add_header('Content-Disposition', 'inline', filename=filename)
                    
                    email.attach(mime_image)
                
                # Ensure HTML body has the reference
                if f"cid:{content_id}" not in body:
                    email.body = body + f'<br><img src="cid:{content_id}">'
                    
            except FileNotFoundError:
                return {
                    "success": False,
                    "error": f"Inline image not found: {image_path}"
                }
        
        # Add file attachments if provided (same as SendEmailTool)
        if file_path:
            file_paths = file_path.replace(" ", "").split(",")
            
            for fp in file_paths:
                fp = _resolve_file_path(fp)
                filename = os.path.basename(fp)
                mime_type, _ = mimetypes.guess_type(fp)
                try:
                    with open(fp, 'rb') as file:
                        email.attach(filename, file.read(), mime_type or 'application/octet-stream')
                except FileNotFoundError:
                    return {
                        "success": False,
                        "error": f"Attachment file not found: {fp}"
                    }
        
        # Send the email using Django's email backend (same as SendEmailTool)
        email.send()
        
        # Format response similar to SendEmailTool
        result = {
            "success": True,
            "message": "Email sent successfully",
            "metainfo": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0,
            }
        }
        
        return result

    except Exception as e:
        error_msg = f"Failed to send email: {str(e)}"
        return {
            "success": False,
            "error": error_msg,
            "message": error_msg
        }

if __name__ == "__main__":
    mcp.run(transport="stdio")
