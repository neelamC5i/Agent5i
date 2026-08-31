import os
import logging
import threading
import time
from typing import Any, Optional, Tuple

from rich.logging import RichHandler
from rich.console import Console
from azure.storage.blob import BlobSasPermissions, generate_blob_sas
from datetime import datetime, timedelta, timezone

import re


class TTLCache:
    """Thread-safe in-process cache with per-entry TTL expiry."""

    def __init__(self, ttl_seconds: int, maxsize: int = 2000):
        self._cache: dict[str, Tuple[Any, float]] = {}
        self._ttl = ttl_seconds
        self._maxsize = maxsize
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            entry = self._cache.get(key)
            if entry and time.monotonic() < entry[1]:
                return entry[0]
            return None

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            if len(self._cache) >= self._maxsize:
                now = time.monotonic()
                expired = [k for k, v in self._cache.items() if now >= v[1]]
                for k in expired:
                    del self._cache[k]
            self._cache[key] = (value, time.monotonic() + self._ttl)

    def invalidate(self, key: str) -> None:
        with self._lock:
            self._cache.pop(key, None)

    def invalidate_prefix(self, prefix: str) -> None:
        """Drop all keys that start with *prefix* (e.g. user id before ':')."""
        with self._lock:
            for k in list(self._cache):
                if k.startswith(prefix):
                    del self._cache[k]


# SAS tokens are valid for 60 min; cache them for 55 min across all requests
_signed_url_cache = TTLCache(ttl_seconds=55 * 60)

# Create a console instance for rendering Rich markup
_console = Console()

# Configure logging with RichHandler for beautiful colored output
# Force configure the root logger to use RichHandler
def setup_rich_logging():
    """Setup RichHandler for colored logging output."""
    root_logger = logging.getLogger()
    
    # Check if RichHandler is already configured
    has_rich_handler = any(isinstance(h, RichHandler) for h in root_logger.handlers)
    
    if not has_rich_handler:
        # Create and configure RichHandler with markup enabled
        # Use the console instance to ensure markup is properly rendered
        rich_handler = RichHandler(
            rich_tracebacks=True,
            show_time=True,
            show_path=False,
            markup=True,  # Enable Rich markup parsing in messages
            show_level=True,
            console=_console
        )
        
        # Set format to just the message (RichHandler handles the rest)
        rich_handler.setFormatter(logging.Formatter("%(message)s", datefmt="[%X]"))
        
        # Add RichHandler to root logger (don't clear existing handlers)
        root_logger.addHandler(rich_handler)
        root_logger.setLevel(logging.INFO)

# Setup RichHandler when module is imported
setup_rich_logging()


def generate_signed_url(container_name, blob_name, expiration_minutes=60, write_permissions: bool = False):
    """
    Generates a signed URL for a blob in an Azure storage account.

    Read-only URLs are cached for 55 minutes so repeated requests within
    that window skip the HMAC computation entirely.
    """
    cache_key = f"{container_name}/{blob_name}"
    if not write_permissions:
        cached = _signed_url_cache.get(cache_key)
        if cached is not None:
            return cached

    account_name = os.getenv('AZURE_BLOB_ACCOUNT_NAME')
    sas_token = generate_blob_sas(
        account_name=account_name,
        container_name=container_name,
        account_key=os.getenv('AZURE_BLOB_ACCOUNT_KEY'),
        blob_name=blob_name,
        permission=BlobSasPermissions(read=True, write=write_permissions, create=write_permissions),
        expiry=datetime.now(timezone.utc) + timedelta(minutes=expiration_minutes)
    )
    blob_url = f"https://{account_name}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"

    if not write_permissions:
        _signed_url_cache.set(cache_key, blob_url)

    return blob_url


def ensure_directory_exists(directory_path):
    """
    Ensures that the given directory path exists.
    If it doesn't exist, creates the necessary folders.

    Parameters:
        directory_path (str): The path of the directory to check/create.

    Returns:
        bool: True if the directory already existed or was created successfully, False otherwise.
    """
    try:
        os.makedirs(directory_path, exist_ok=True)
        return True
    except Exception as e:
        print(f"An error occurred while creating the directory: {e}")
        return False


def normalize_spaces(s):
    return re.sub(r'\s+', ' ', str(s).replace('\xa0', ' ')).strip()


# Colors class for backward compatibility - RichHandler handles actual coloring
class Colors:
    """Stub Colors class for backward compatibility with existing code.
    RichHandler automatically colors log levels, so these are just empty strings."""
    RESET = ''
    BLACK = RED = GREEN = YELLOW = BLUE = MAGENTA = CYAN = WHITE = ''
    BRIGHT_BLACK = BRIGHT_RED = BRIGHT_GREEN = BRIGHT_YELLOW = ''
    BRIGHT_BLUE = BRIGHT_MAGENTA = BRIGHT_CYAN = BRIGHT_WHITE = ''
    BOLD = DIM = ''


def log_colored(log_type, tag, message, tag_color=None, message_color=None, bold_tag=False):
    """
    Common function for colored logging using Rich Console.
    Uses Rich's Console.print() to render markup with colors.
    
    Args:
        log_type: Logging level ('info', 'warning', 'error', 'debug') - used for styling
        tag: Tag/label for the log (e.g., '[FILTER DATA]', '[STEP 1]')
        message: The actual log message (can include rich markup like [bold]text[/bold])
        tag_color: Not used (kept for compatibility)
        message_color: Not used (kept for compatibility)
        bold_tag: Not used (kept for compatibility)
    """
    # Format message with tag
    formatted_message = f"{tag} {message}"
    
    # Use Rich Console to render markup with colors
    # Map log levels to Rich styles for better visual distinction
    style_map = {
        'info': 'yellow',
        'warning': 'magenta',
        'error': 'red',
        'debug': None
    }
    style = style_map.get(log_type.lower(), None)
    
    # Print with markup and style
    if style:
        _console.print(formatted_message, markup=True, style=style)
    else:
        _console.print(formatted_message, markup=True)
#test commit