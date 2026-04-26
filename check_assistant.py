import os
import requests
from dotenv import load_dotenv

load_dotenv()

VAPI_API_KEY = os.getenv("VAPI_API_KEY")
ASSISTANT_ID = "443f6389-fe0b-49e3-a1c7-9b4db57e3d28"

response = requests.get(
    f"https://api.vapi.ai/assistant/{ASSISTANT_ID}",
    headers={"Authorization": f"Bearer {VAPI_API_KEY}"},
)

data = response.json()
print("Server URL:", data.get("serverUrl", "NOT SET"))
print("Name:", data.get("name"))
