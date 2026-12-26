
import os
import json
import requests

from dotenv import load_dotenv
from datetime import datetime, timezone
from config import load_config

# Load API credentials
load_dotenv()

API_KEY = os.getenv("YOUTUBE_API_KEY")
BASE_URL = "https://www.googleapis.com/youtube/v3"

if not API_KEY:
    raise RuntimeError("YOUTUBE_API_KEY is missing")


# Execute authenticated API requests
def api_request(endpoint, params):
    params = {**params, "key": API_KEY}

    try:
        response = requests.get(
            f"{BASE_URL}/{endpoint}",
            params=params,
            timeout=30
        )
        data = response.json()

    except (requests.RequestException, ValueError):
        raise SystemExit("YouTube API request failed")

    if response.status_code != 200:
        print("HTTP status:", response.status_code)
        print("Error:", data.get("error", {}).get("message"))
        raise SystemExit(1)

    return data


# Select channels with qualifying discovery videos
def load_channel_ids():
    settings = load_config()["filters"]
    min_views = settings.get("min_views", 0) or 0

    with open("search_results.json", encoding="utf-8") as file:
        data = json.load(file)

    videos = data["videos"]

    # Display discovery results for threshold adjustment
    ranked = sorted(
        [
            video for video in videos
            if video.get("views") is not None
        ],
        key=lambda video: video["views"],
        reverse=True
    )

    print("\n--- TOP DISCOVERY VIDEOS ---")
    for video in ranked[:10]:
        print(
            f"{video['views']:>12,} | "
            f"{video['channel']} | "
            f"{video['title']}"
        )
    print()

    # Filter videos by original YouTube view count
    qualified = [
        video for video in videos
        if video.get("views") is not None
        and video["views"] >= min_views
    ]

    channel_ids = list(dict.fromkeys(
        video["channel_id"]
        for video in qualified
    ))

    print(f"Discovery videos: {len(videos)}")
    print(f"Minimum views: {min_views:,}")
    print(f"Qualified videos: {len(qualified)}")

    return channel_ids


# Retrieve channel metadata in batches
def get_channel_details(channel_ids):
    results = []
    now = datetime.now(timezone.utc)

    for start in range(0, len(channel_ids), 50):
        batch = channel_ids[start:start + 50]

        data = api_request("channels", {
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(batch)
        })

        for item in data.get("items", []):
            snippet = item["snippet"]
            stats = item.get("statistics", {})
            details = item["contentDetails"]

            published = datetime.fromisoformat(
                snippet["publishedAt"].replace("Z", "+00:00")
            )

            hidden = stats.get("hiddenSubscriberCount", False)

            subscribers = (
                int(stats["subscriberCount"])
                if not hidden and "subscriberCount" in stats
                else None
            )

            results.append({
                "channel_id": item["id"],
                "title": snippet["title"],
                "description": snippet.get("description"),
                "created_at": snippet["publishedAt"],
                "age_days": (now - published).days,
                "country": snippet.get("country"),
                "subscribers": subscribers,
                "subscribers_hidden": hidden,
                "total_views": int(stats["viewCount"])
                    if "viewCount" in stats else None,
                "video_count": int(stats["videoCount"])
                    if "videoCount" in stats else None,
                "uploads_playlist_id": details.get(
                    "relatedPlaylists", {}
                ).get("uploads"),
                "url": (
                    f"https://www.youtube.com/channel/{item['id']}"
                )
            })

    return results


# Filter channels using configurable competitive criteria
def filter_channels(channels, settings):
    results = []

    for channel in channels:
        subscribers = channel.get("subscribers")
        channel_age = channel.get("age_days")

        min_subscribers = settings.get("min_subscribers")
        max_subscribers = settings.get("max_subscribers")
        max_age = settings.get("max_channel_age_days")

        # Handle unavailable subscriber counts
        if subscribers is None:
            if not settings.get(
                "include_unknown_subscribers", False
            ):
                continue
        else:
            if (
                min_subscribers is not None
                and subscribers < min_subscribers
            ):
                continue

            if (
                max_subscribers is not None
                and subscribers > max_subscribers
            ):
                continue

        # Apply channel age constraint
        if max_age is not None:
            if channel_age is None or channel_age > max_age:
                continue

        results.append(channel)

    return results


# Execute channel research pipeline
def main():
    channel_ids = load_channel_ids()

    print(f"Unique channels found: {len(channel_ids)}")

    channels = get_channel_details(channel_ids)

    # Apply competitive channel filters
    settings = load_config()["filters"]
    original_count = len(channels)
    channels = filter_channels(channels, settings)
    print(f"Channels before filtering: {original_count}")
    print(f"Channels after filtering: {len(channels)}")
    print(f"Excluded channels: {original_count - len(channels)}")

    channels.sort(
        key=lambda channel: channel["subscribers"]
        if channel["subscribers"] is not None else -1,
        reverse=True
    )

    report = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "total_channels": len(channels),
        "channels": channels
    }

    print(json.dumps(
        report,
        indent=4,
        ensure_ascii=False
    ))

    with open(
        "channel_results.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nResults saved to channel_results.json")


if __name__ == "__main__":
    main()
