import os
import sys

import requests

api_key = os.environ.get("RAILRADAR_API_KEY")
if not api_key:
    sys.exit("Set RAILRADAR_API_KEY env var (get a free key at railradar.in)")

res = requests.get(
    "https://api.railradar.in/v1/trains/22308/live",
    headers={"Authorization": f"Bearer {api_key}"},
)
body = res.json()
print(body["data"] if body["success"] else body["error"])