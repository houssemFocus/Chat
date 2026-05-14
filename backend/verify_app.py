
import sys
import os

# Set dummy env vars to avoid errors during import if any
os.environ["OLLAMA_API_HOST"] = "localhost"

try:
    from app import generate_and_save_title
    print("Successfully imported generate_and_save_title from app.py")
except ImportError as e:
    print(f"ImportError: {e}")
except Exception as e:
    print(f"Error: {e}")
