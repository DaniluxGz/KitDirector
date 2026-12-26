import json
import os
import requests
from dotenv import load_dotenv

# Load and validate API credentials from .env
load_dotenv()
api_key = os.getenv("YOUTUBE_API_KEY")

if not api_key or api_key == "TU_CLAVE_API":
    raise RuntimeError("YOUTUBE_API_KEY is missing or still set to the placeholder value in .env")

# Configure the YouTube Data API v3 request for a single public video
url = "https://www.googleapis.com/youtube/v3/videos"
params = {
    "part": "snippet,statistics,contentDetails",
    "id": "jNQXAC9IVRw",
    "key": api_key,
}

# Retrieve public video information without exposing request URLs on error
try:
    response = requests.get(url, params=params, timeout=20)
except requests.RequestException:
    raise SystemExit("Connection to YouTube API failed")

# Parse JSON response safely
try:
    data = response.json()
except ValueError:
    raise SystemExit(f"Invalid JSON response from YouTube API (HTTP {response.status_code})")

# Handle API errors without exposing credentials
if response.status_code != 200 or "error" in data:
    error_info = data.get("error", {})
    message = error_info.get("message", "Unknown API error")
    raise SystemExit(f"YouTube API error (HTTP {response.status_code}): {message}")

# Output the retrieved video metadata and statistics
print(json.dumps(data, indent=2, ensure_ascii=False))
