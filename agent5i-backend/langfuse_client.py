import time
import threading
from langfuse import Langfuse
from dotenv import load_dotenv

load_dotenv()

langfuse = Langfuse()

def auth_check_with_retry(retries=3, delay=25):
    for attempt in range(1, retries + 1):
        try:
            if langfuse.auth_check():
                print("Langfuse client is authenticated and ready!")
                return True
            else:
                print(f"Auth failed (attempt {attempt})")

        except Exception as e:
            print(f"Error (attempt {attempt}): {e}")

        if attempt < retries:
            print(f"Retrying in {delay} seconds...")
            time.sleep(delay)

    print("Authentication failed after retries.")
    return False

# Run auth check in background so Gunicorn workers aren't blocked at import time.
threading.Thread(target=auth_check_with_retry, daemon=True).start()