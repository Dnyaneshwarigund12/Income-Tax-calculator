import os

# Unit tests stay offline even when D:\FireAI\.env contains a Gemini key.
os.environ["FIREAI_SKIP_DOTENV"] = "1"
