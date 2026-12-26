
import json
import re

from statistics import median
from datetime import datetime, timezone

MIN_AGE = 7
MIN_DURATION = 240
MAX_DURATION = 1200
MIN_COMPARABLES = 5


# Convert ISO 8601 duration into seconds
def duration_to_seconds(duration):
    match = re.fullmatch(
        r"P(?:(\d+)D)?T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",
        duration
    )

    if not match:
        return None

    days, hours, minutes, seconds = [
        int(value or 0) for value in match.groups()
    ]

    return (
        days * 86400
        + hours * 3600
        + minutes * 60
        + seconds
    )


# Filter eligible long-form videos
def is_eligible(video):
    duration = duration_to_seconds(video["duration"])

    return (
        duration is not None
        and MIN_DURATION <= duration <= MAX_DURATION
        and video["age_days"] >= MIN_AGE
        and video["views"] is not None
    )


# Select comparable videos from the same channel
def get_comparables(target, videos):
    age = target["age_days"]

    return [
        video for video in videos
        if video["video_id"] != target["video_id"]
        and video["channel_id"] == target["channel_id"]
        and age * 0.5 <= video["age_days"] <= age * 2
        and is_eligible(video)
    ]


# Calculate relative video performance
def calculate_outlier(video, videos):
    comparables = get_comparables(video, videos)

    result = {
        **video,
        "comparable_count": len(comparables),
        "comparable_ids": [
            item["video_id"] for item in comparables
        ],
        "median_views": None,
        "outlier_ratio": None,
        "status": "insufficient_data"
    }

    if len(comparables) < MIN_COMPARABLES:
        return result

    baseline = median(
        item["views"] for item in comparables
    )

    result["median_views"] = baseline

    if baseline <= 0:
        result["status"] = "zero_baseline"
        return result

    result["outlier_ratio"] = round(
        video["views"] / baseline, 2
    )

    result["status"] = "calculated"

    return result


# Execute the offline analysis
def main():
    with open("upload_results.json", encoding="utf-8") as file:
        source = json.load(file)

    videos = source["videos"]
    eligible = [
        video for video in videos
        if is_eligible(video)
    ]

    results = [
        calculate_outlier(video, eligible)
        for video in eligible
    ]

    results.sort(
        key=lambda item: (
            item["outlier_ratio"]
            if item["outlier_ratio"] is not None
            else -1
        ),
        reverse=True
    )

    report = {
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "source_collected_at": source["collected_at"],
        "channel": source["channel"],
        "total_videos": len(videos),
        "eligible_videos": len(eligible),
        "excluded_videos": len(videos) - len(eligible),
        "calculated_videos": sum(
            item["outlier_ratio"] is not None
            for item in results
        ),
        "criteria": {
            "min_age_days": MIN_AGE,
            "min_duration_seconds": MIN_DURATION,
            "max_duration_seconds": MAX_DURATION,
            "min_comparables": MIN_COMPARABLES,
            "age_range_factor": [0.5, 2]
        },
        "videos": results
    }

    with open(
        "outlier_results.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    # Display relative performance ranking
    for item in results:
        ratio = item["outlier_ratio"]

        label = (
            f"{ratio:,.2f}x"
            if ratio is not None
            else "N/A"
        )

        print(f"{label:>12} | {item['title']}")

    print("\nResults saved to outlier_results.json")


if __name__ == "__main__":
    main()
