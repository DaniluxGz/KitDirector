import json

from datetime import datetime, timezone
from config import load_config
from uploads import load_channels, get_upload_ids
from search import get_video_details


# Retrieve the catalog of a selected channel
def analyze_channel(channel, limit):
    playlist_id = channel.get("uploads_playlist_id")

    if not playlist_id:
        return []

    video_ids = get_upload_ids(playlist_id, limit)
    videos = get_video_details(video_ids)

    videos.sort(
        key=lambda video: (
            video["views"]
            if video["views"] is not None
            else -1
        ),
        reverse=True
    )

    return videos


# Execute automatic catalog research
def main():
    config = load_config()
    channels = load_channels()

    limit = config["research"]["max_videos_per_channel"]

    catalogs = []
    failed = []

    for index, channel in enumerate(channels, start=1):
        print(
            f"\n[{index}/{len(channels)}] "
            f"{channel['title']}"
        )

        try:
            videos = analyze_channel(channel, limit)

            catalogs.append({
                "channel": channel,
                "total_videos": len(videos),
                "videos": videos
            })

            print(f"Videos retrieved: {len(videos)}")

        except SystemExit:
            failed.append(channel["channel_id"])
            print("Channel extraction failed")
            break

    # Save collected catalog data
    report = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "total_channels": len(channels),
        "completed_channels": len(catalogs),
        "failed_channel_ids": failed,
        "total_videos": sum(
            catalog["total_videos"]
            for catalog in catalogs
        ),
        "catalogs": catalogs
    }

    with open(
        "research_results.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n--- CATALOG RESEARCH SUMMARY ---")
    print(f"Selected channels: {len(channels)}")
    print(f"Completed channels: {len(catalogs)}")
    print(f"Failed channels: {len(failed)}")
    print(f"Total videos: {report['total_videos']}")
    print("Results saved to research_results.json")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
