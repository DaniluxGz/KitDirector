
import json

from datetime import datetime, timezone
from channels import api_request
from search import get_video_details
from config import load_config


# Load previously collected channel metadata
def load_channels():
    with open("channel_results.json", encoding="utf-8") as file:
        return json.load(file)["channels"]


# Display available channels for selection
def select_channel(channels):
    for index, channel in enumerate(channels, start=1):
        print(
            f"{index}. {channel['title']} "
            f"({channel['subscribers']} subscribers)"
        )

    try:
        index = int(input("\nSelecciona un canal: ")) - 1
    except ValueError:
        raise SystemExit("Invalid channel selection")

    if not 0 <= index < len(channels):
        raise SystemExit("Invalid channel selection")

    return channels[index]


# Retrieve video IDs from the uploads playlist
def get_upload_ids(playlist_id, limit=50):
    video_ids = []
    next_page = None

    while len(video_ids) < limit:
        params = {
            "part": "contentDetails",
            "playlistId": playlist_id,
            "maxResults": min(50, limit - len(video_ids))
        }

        if next_page:
            params["pageToken"] = next_page

        data = api_request("playlistItems", params)

        for item in data.get("items", []):
            video_id = item["contentDetails"]["videoId"]
            video_ids.append(video_id)

        next_page = data.get("nextPageToken")

        if not next_page:
            break

    return list(dict.fromkeys(video_ids))


# Execute the channel history pipeline
def main():
    channels = load_channels()
    channel = select_channel(channels)

    playlist_id = channel["uploads_playlist_id"]

    if not playlist_id:
        raise SystemExit("Uploads playlist not available")

    print(f"\nAnalyzing: {channel['title']}")

    # Apply configured extraction limit
    limit = load_config()["research"]["max_videos_per_channel"]
    video_ids = get_upload_ids(playlist_id, limit)

    videos = get_video_details(video_ids)

    videos.sort(
        key=lambda video: video["published_at"],
        reverse=True
    )

    report = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "channel": channel,
        "requested_video_count": len(video_ids),
        "total_videos": len(videos),
        "videos": videos
    }

    filename = "upload_results.json"

    with open(filename, "w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    # Display a compact summary
    for video in videos:
        views = video["views"]
        formatted_views = f"{views:,}" if views is not None else "N/A"

        print(f"{formatted_views:>12} | {video['title']}")

    print(f"\nVideos retrieved: {len(videos)}")
    print(f"Results saved to {filename}")


if __name__ == "__main__":
    main()
