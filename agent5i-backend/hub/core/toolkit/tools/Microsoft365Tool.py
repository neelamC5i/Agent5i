"""
Microsoft 365 Integration Tool
"""

from langchain_core.tools import BaseTool
import os
import uuid
import json
import time
import requests
import webbrowser
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional, List, Dict, Any, Union
from dotenv import load_dotenv
from msal import ConfidentialClientApplication

load_dotenv()


class M365Auth:
    """Authentication handler for Microsoft 365 API"""
    
    def __init__(self, client_id, client_secret, tenant_id):
        """Initialize the authentication handler

        Args:
            client_id: Azure AD application client ID
            client_secret: Azure AD application client secret
            tenant_id: Azure AD tenant ID
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.tenant_id = tenant_id
        self.authority = f"https://login.microsoftonline.com/{self.tenant_id}"
        self.scopes = ["https://graph.microsoft.com/.default"]
        self.token_cache_file = os.path.expanduser("~/.m365_token_cache.json")
        
        self.app = ConfidentialClientApplication(
            self.client_id,
            authority=self.authority,
            client_credential=self.client_secret
        )
        
        self._access_token = None
    
    def get_token(self):
        """Get Microsoft Graph API access token
        
        Returns:
            str: Access token for Microsoft Graph API
        """
        # If already have a token, return it
        if self._access_token:
            return self._access_token
            
        # Check if we have a cached token
        if os.path.exists(self.token_cache_file):
            try:
                with open(self.token_cache_file, 'r') as f:
                    cached_token = json.load(f)
                    # Check if token is expired
                    if cached_token.get('expires_at', 0) > time.time():
                        self._access_token = cached_token['access_token']
                        return self._access_token
            except Exception as e:
                print(f"Error reading token cache: {e}")
        
        # No valid token, start authentication flow
        return self._start_auth_flow()
    
    def _start_auth_flow(self):
        """Start interactive authentication flow with local server
        
        Returns:
            str: Access token if authentication successful, None otherwise
        """
        local_port = 3001
        redirect_uri = f"http://localhost:{local_port}"
        
        # Store the auth code when received
        auth_code = [None]
        auth_event = threading.Event()
        
        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                import urllib.parse
                query = urllib.parse.urlparse(self.path).query
                params = dict(urllib.parse.parse_qsl(query))
                
                if 'code' in params:
                    auth_code[0] = params['code']
                    auth_event.set()
                    
                    self.send_response(200)
                    self.send_header('Content-type', 'text/html')
                    self.end_headers()
                    self.wfile.write(b"<html><body><h1>Authentication successful!</h1><p>You can close this window now.</p></body></html>")
                else:
                    self.send_response(400)
                    self.send_header('Content-type', 'text/html')
                    self.end_headers()
                    self.wfile.write(b"<html><body><h1>Authentication failed!</h1><p>No authorization code received.</p></body></html>")
            
            def log_message(self, format, *args):
                return
        
        server = HTTPServer(('localhost', local_port), CallbackHandler)
        server_thread = threading.Thread(target=server.serve_forever)
        server_thread.daemon = True
        server_thread.start()
        
        try:
            state = str(uuid.uuid4())
            auth_url = self.app.get_authorization_request_url(
                scopes=self.scopes,
                redirect_uri=redirect_uri,
                state=state
            )
            
            print("Opening browser for authentication. Please sign in...")
            webbrowser.open(auth_url)
            
            if not auth_event.wait(timeout=300):
                print("Authentication timed out after 5 minutes")
                return None
            
            # Exchange code for token
            token_response = self.app.acquire_token_by_authorization_code(
                code=auth_code[0],
                scopes=self.scopes,
                redirect_uri=redirect_uri
            )
            
            if "access_token" in token_response:
                self._access_token = token_response["access_token"]
                
                # Save token to cache
                try:
                    with open(self.token_cache_file, 'w') as f:
                        json.dump({
                            'access_token': self._access_token,
                            'expires_at': time.time() + token_response.get('expires_in', 3600)
                        }, f)
                except Exception as e:
                    print(f"Error saving token cache: {e}")
                
                return self._access_token
            else:
                error = token_response.get("error", "unknown")
                desc = token_response.get("error_description", "No description")
                raise Exception(f"Failed to acquire token: {error}, {desc}")
        
        finally:
            # Shutdown the server
            server.shutdown()
            server.server_close()


class M365Agent:
    """Microsoft 365 API integration agent"""
    
    def __init__(self):
        """Initialize the Microsoft 365 agent with credentials from environment variables"""
        self.client_id = os.getenv('M365_CLIENT_ID')
        self.client_secret = os.getenv('M365_CLIENT_SECRET')
        self.tenant_id = os.getenv('M365_TENANT_ID')
        
        self.auth = M365Auth(
            client_id=self.client_id,
            client_secret=self.client_secret,
            tenant_id=self.tenant_id
        )
    
    def _get_token(self):
        """Get access token through the auth handler
        
        Returns:
            str: Access token for Microsoft Graph API
        """
        return self.auth.get_token()

    def list_chats(self):
        """List Teams chats available to the user
        
        Returns:
            list: List of chat objects
        """
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        url = "https://graph.microsoft.com/v1.0/me/chats"
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.json().get("value", [])

    def list_chat_members(self, chat_id):
        """List members of a specific Teams chat
        
        Args:
            chat_id (str): ID of the chat
            
        Returns:
            list: List of member objects
        """
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        url = f"https://graph.microsoft.com/v1.0/chats/{chat_id}/members"
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.json().get("value", [])
    
    def send_chat_message(self, chat_id, content):
        """Send a message to a Teams chat
        
        Args:
            chat_id (str): ID of the chat
            content (str): Message content
            
        Returns:
            dict: Message object
        """
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        url = f"https://graph.microsoft.com/v1.0/chats/{chat_id}/messages"
        message_data = {
            "body": {
                "content": content
            }
        }
        
        response = requests.post(url, headers=headers, json=message_data)
        response.raise_for_status()
        return response.json()
    
    def get_chat_messages(self, chat_id, top=25):
        """Get recent messages from a Teams chat
        
        Args:
            chat_id (str): ID of the chat
            top (int): Maximum number of messages to retrieve
            
        Returns:
            list: List of formatted message objects
        """
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        url = f"https://graph.microsoft.com/v1.0/chats/{chat_id}/messages?$top={top}"
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        messages = response.json().get("value", [])
        
        # Format messages for easier consumption
        formatted_messages = []
        for msg in messages:
            from_name = msg.get("from", {}).get("user", {}).get("displayName", "Unknown")
            content = msg.get("body", {}).get("content", "")
            created_time = msg.get("createdDateTime", "")
            formatted_messages.append({
                "id": msg.get("id"),
                "from": from_name,
                "content": content,
                "created": created_time
            })
        
        return formatted_messages
    
    def view_chat_messages(self, chat):
        """Display recent messages in a chat
        
        Args:
            chat (dict): Chat object containing ID and topic
        """
        print(f"\nLoading messages for chat: {chat.get('topic', 'Unnamed chat')}...")
        messages = self.get_chat_messages(chat['id'])
        
        if not messages:
            print("No messages found in this chat.")
            return
        
        print("\n---- CHAT MESSAGES ----")
        for msg in messages:
            timestamp = msg["created"].split("T")[0]  # Just get the date part
            print(f"[{timestamp}] {msg['from']}: {msg['content']}")
        print("---------------------\n")
    
    def send_rich_message(self, chat_id, html_content):
        """Send a message with rich HTML content including images
        
        Args:
            chat_id (str): ID of the chat
            html_content (str): HTML content to send
            
        Returns:
            dict: Message object
        """
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        url = f"https://graph.microsoft.com/v1.0/chats/{chat_id}/messages"
        message_data = {
            "body": {
                "contentType": "html",
                "content": html_content
            }
        }
        
        response = requests.post(url, headers=headers, json=message_data)
        response.raise_for_status()
        return response.json()
    
    def create_chat(self, emails):
        """Create a new chat with specified participants.
        
        Args:
            emails (list): List of email addresses of participants
            
        Returns:
            dict: Chat object
        """
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # First get current user's ID
        user_url = "https://graph.microsoft.com/v1.0/me"
        user_response = requests.get(user_url, headers=headers)
        user_response.raise_for_status()
        user_id = user_response.json().get("id")
        
        # Now create the chat
        url = "https://graph.microsoft.com/v1.0/chats"
        
        # Format the chat members
        members = [{
            "@odata.type": "#microsoft.graph.aadUserConversationMember",
            "roles": ["owner"],
            "user@odata.bind": f"https://graph.microsoft.com/v1.0/users/{user_id}"
        }]
        
        # Add other participants
        for email in emails:
            members.append({
                "@odata.type": "#microsoft.graph.aadUserConversationMember",
                "roles": ["owner"],
                "user@odata.bind": f"https://graph.microsoft.com/v1.0/users/{email}"
            })
        
        chat_data = {
            "chatType": "oneOnOne" if len(emails) == 1 else "group",
            "members": members
        }
        
        response = requests.post(url, headers=headers, json=chat_data)
        response.raise_for_status()
        return response.json()

    def send_message_by_email(self, recipient_email, content):
        """Finds or creates a chat with the recipient and sends a message
        
        Args:
            recipient_email (str): Email address of the recipient
            content (str): Message content to send
            
        """
        # Step 1: Get all chats
        chats = self.list_chats()

        # Step 2: Try to find a chat with this recipient
        for chat in chats:
            try:
                members = self.list_chat_members(chat["id"])
                emails = []
                for m in members:
                    email = m.get("email")
                    if not email and "user" in m:
                        email = m.get("user", {}).get("userPrincipalName")
                    if email:
                        emails.append(email)
                        
                if recipient_email.lower() in [e.lower() for e in emails if e]:
                    # Chat found
                    return self.send_chat_message(chat["id"], content)
            except Exception as e:
                # Skip chats we can't access 
                print(f"Warning: Could not process chat {chat.get('id')}: {str(e)}")
                continue

        # Step 3: If not found, create chat and send
        try:
            created_chat = self.create_chat([recipient_email])
            chat_id = created_chat.get("id")
            if not chat_id:
                return f"Error: Failed to create chat with {recipient_email}"
            return self.send_chat_message(chat_id, content)
        except Exception as e:
            return f"Error creating chat with {recipient_email}: {str(e)}"


m365_agent = M365Agent()


class Microsoft365Tool(BaseTool):
    """Tool for Microsoft 365 integrations including OneDrive, Outlook, and Teams functionality"""
    
    name: str = "Microsoft365"
    description: str = "Tool for Microsoft 365 integrations including OneDrive, Outlook, and Teams functionality"
    
    def _run(self, action: str, **kwargs) -> Any:
        """Execute Microsoft 365 actions
        
        Args:
            action: The action to perform (list_drive, download_drive, upload_drive, list_mail, 
                   send_mail, send_teams, list_chats, get_chat_messages, create_chat)
            
        Returns:Result of the action
        """
        try:
            if action == "list_drive":
                return self._list_drive_items(
                    drive_id=kwargs.get("drive_id", "me"),
                    item_id=kwargs.get("item_id", "root")
                )
            elif action == "download_drive":
                return self._download_drive_item(
                    drive_id=kwargs.get("drive_id", "me"),
                    item_id=kwargs.get("item_id")
                )
            elif action == "upload_drive":
                return self._upload_file(
                    drive_id=kwargs.get("drive_id", "me"),
                    parent_id=kwargs.get("parent_id"),
                    filename=kwargs.get("filename"),
                    file_path=kwargs.get("file_path")
                )
            elif action == "list_mail":
                return self._list_messages(
                    folder=kwargs.get("folder", "Inbox"),
                    top=kwargs.get("top", 10)
                )
            elif action == "send_mail":
                return self._send_mail(
                    subject=kwargs.get("subject"),
                    body=kwargs.get("body"),
                    to_recipients=kwargs.get("to_recipients")
                )
            elif action == "send_teams":
                return self._send_teams_message(
                    content=kwargs.get("content"),
                    chat_id=kwargs.get("chat_id"),
                    team_id=kwargs.get("team_id"),
                    channel_id=kwargs.get("channel_id")
                )
            elif action == "list_chats":
                return self._list_chats()
            elif action == "get_chat_messages":
                return self._get_chat_messages(
                    chat_id=kwargs.get("chat_id"),
                    top=kwargs.get("top", 25)
                )
            elif action == "create_chat":
                return self._create_chat(
                    emails=kwargs.get("emails", [])
                )
            elif action == "send_message_by_email":
                return self._send_message_by_email(
                    recipient=kwargs.get("recipient"),
                    content=kwargs.get("content")
                )
            else:
                available_actions = "list_drive, download_drive, upload_drive, list_mail, send_mail, " \
                                   "send_teams, list_chats, get_chat_messages, create_chat, send_rich_message, send_message_by_email"
                return f"Unknown action: {action}. Available actions: {available_actions}"
        except Exception as e:
            return f"Error executing Microsoft 365 action: {str(e)}"
    
    def _arun(self, action: str, **kwargs) -> Any:
        """Async version of run method"""
        raise NotImplementedError("This tool does not support async")
    
    def _list_chats(self):
        """List Teams chats available to the user"""
        return m365_agent.list_chats()
    
    def _get_chat_messages(self, chat_id, top=25):
        """Get messages from a Teams chat"""
        return m365_agent.get_chat_messages(chat_id=chat_id, top=top)
        
    def _send_chat_message(self, chat_id, content):
        """Send a message to a Teams chat"""
        return m365_agent.send_chat_message(chat_id=chat_id, content=content)
    
    def _create_chat(self, emails):
        """Create a new chat with specified participants"""
        return m365_agent.create_chat(emails)
    
       
    
    
    def _send_teams_message(self, content: str, chat_id: Optional[str] = None, 
                           team_id: Optional[str] = None, channel_id: Optional[str] = None):
        """Send a message to a Teams chat or channel
        
        Args:
            content: Message content
            chat_id: ID of chat to send to (for 1:1 or group chats)
            team_id: ID of team (for channel messages)
            channel_id: ID of channel (for channel messages)
            
        Returns:
            Message object or error message
        """
        if chat_id:
            return m365_agent.send_chat_message(chat_id=chat_id, content=content)
        elif team_id and channel_id:
            return "Send channel message operation not implemented yet"
        else:
            raise ValueError("Either chat_id or both team_id and channel_id must be provided")
    
    def _send_message_by_email(self, recipient, content):
        """Find or create a chat with the recipient by email and send a message
        
        Args:
            recipient (str): Email address of the recipient
            content (str): Message content
            
        Returns:
            dict: Message object or error message
        """
        return m365_agent.send_message_by_email(recipient, content)