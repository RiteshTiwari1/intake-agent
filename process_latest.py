import os
import requests
from dotenv import load_dotenv

load_dotenv()

VAPI_API_KEY = os.getenv("VAPI_API_KEY")

# Get the most recent call
r = requests.get(
    "https://api.vapi.ai/call?limit=1",
    headers={"Authorization": f"Bearer {VAPI_API_KEY}"},
)

calls = r.json()
if not calls:
    print("No calls found.")
    exit(1)

latest_call = calls[0]
call_id = latest_call.get("id")
status = latest_call.get("status")
started_at = latest_call.get("startedAt", "unknown time")

print(f"Latest call: {call_id}")
print(f"Status: {status}")
print(f"Started: {started_at}")

if status != "ended":
    print("Call has not ended yet. Please end the call first.")
    exit(1)

# Process it
print("\nProcessing call...")
resp = requests.post(f"http://localhost:8000/process/{call_id}")
result = resp.json()
print(f"Result: {result}")
