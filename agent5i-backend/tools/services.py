import requests
import logging
from django.conf import settings
from django.utils import timezone
from .models import OutlookCredential

logger = logging.getLogger(__name__)

def get_valid_access_token(credential: OutlookCredential) -> str:
    """
    Checks if the Outlook access token is valid. If expired, refreshes it securely
    and updates the database before returning the valid token.
    """
    # 1. Check if the current token is still good (using the model method we defined earlier)
    if credential.is_token_valid():
        return credential.access_token

    # 2. Token is expired or about to expire. Time to refresh.
    logger.info(f"Refreshing Outlook token for user {credential.user.id}")
    
    tenant_id = settings.OUTLOOK_TENANT_ID
    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    token_data = {
        'client_id': settings.OUTLOOK_CLIENT_ID,
        'client_secret': settings.OUTLOOK_CLIENT_SECRET,
        'refresh_token': credential.refresh_token,
        'grant_type': 'refresh_token',
    }

    # Make the server-to-server request
    try:
        response = requests.post(token_url, data=token_data, timeout=15)
    except requests.RequestException as exc:
        logger.exception("Outlook token refresh request failed for user %s", credential.user.id)
        raise Exception("Outlook token refresh request failed. Please try again.") from exc

    if not response.ok:
        logger.error(f"Failed to refresh Outlook token for user {credential.user.id}: {response.text}")
        # In a robust orchestrator, you would mark this credential's status as "disconnected"
        # in the database here so your frontend can prompt the user to re-authenticate.
        raise Exception("Outlook connection expired or revoked. Please reconnect your account.")

    # 3. Parse the new tokens
    tokens = response.json()
    new_access_token = tokens.get('access_token')
    if not new_access_token:
        logger.error("Token refresh response missing access_token for user %s", credential.user.id)
        raise Exception("Received an invalid token response from Outlook. Please reconnect your account.")
    
    # Microsoft uses "rolling refresh tokens". They usually give you a new refresh token 
    # when you use the old one. If they do, you MUST save the new one.
    new_refresh_token = tokens.get('refresh_token', credential.refresh_token)
    
    expires_in = tokens.get('expires_in', 3599)
    new_expires_at = timezone.now() + timezone.timedelta(seconds=expires_in)

    # 4. Update the database
    credential.access_token = new_access_token
    credential.refresh_token = new_refresh_token
    credential.expires_at = new_expires_at
    credential.save()

    logger.info(f"Successfully refreshed Outlook token for user {credential.user.id}")
    
    return new_access_token