import json

from pathlib import Path
from datetime import datetime, timezone
from config import load_config

BASE_DIR = Path(__file__).resolve().parent


# Load research data
def load_json(filename):
    with (BASE_DIR / filename).open(
        encoding="utf-8"
    ) as file:
        return json.load(file)


# Format numerical values
def format_number(value):
    return f"{value:,}" if value is not None else "N/A"


# Escape Markdown table characters
def clean_text(value):
    return (
        str(value or "")
        .replace("|", r"\|")
        .replace("\n", " ")
        .replace("\r", " ")
    )


# Generate a compact video table
def video_table(videos):
    lines = [
        "| Video | Canal | Vistas | Publicación | Duración |",
        "|---|---|---:|---|---|"
    ]

    for video in videos:
        title = clean_text(video["title"])
        channel = clean_text(video["channel"])
        views = format_number(video.get("views"))
        published = video["published_at"][:10]
        duration = video["duration"]
        url = video["url"]

        lines.append(
            f"| [{title}]({url}) | {channel} | "
            f"{views} | {published} | {duration} |"
        )

    return lines


# Rank videos using original view counts
def rank_videos(videos, descending=True):
    return sorted(
        [
            video for video in videos
            if video.get("views") is not None
        ],
        key=lambda video: video["views"],
        reverse=descending
    )


# Validate research files before generating a report
def validate_sources(search, channels, research):
    now = datetime.now(timezone.utc)

    timestamps = [
        datetime.fromisoformat(data["collected_at"])
        for data in (search, channels, research)
    ]

    # Reject expired research data
    for timestamp in timestamps:
        if (now - timestamp).total_seconds() >= 30 * 86400:
            raise SystemExit(
                "Expired research data. Run a new investigation."
            )

    # Validate collection order
    if timestamps != sorted(timestamps):
        raise SystemExit(
            "Inconsistent research collection order."
        )

    # Validate selected and retrieved channel identities
    selected_ids = {
        channel["channel_id"]
        for channel in channels["channels"]
    }

    catalog_ids = {
        catalog["channel"]["channel_id"]
        for catalog in research["catalogs"]
    }

    if selected_ids != catalog_ids:
        raise SystemExit(
            "Channel catalogs do not match selected channels."
        )


# Build the market research report
def main():
    search = load_json("search_results.json")
    channels = load_json("channel_results.json")
    research = load_json("research_results.json")

    validate_sources(search, channels, research)
    filters = load_config()["filters"]

    settings = search["search_settings"]

    lines = [
        "# KitDirector — Market Research",
        "",
        "## 1. Research scope",
        "",
        f"- Topic: {search['query']}",
        f"- Generated: {datetime.now(timezone.utc).isoformat()}",
        f"- Discovery date: {search['collected_at']}",
        f"- Catalog date: {research['collected_at']}",
        f"- Publication window: {settings['published_within_days']} days",
        f"- Language preference: {settings['language']}",
        f"- Discovered videos: {search['total_videos']}",
        f"- Selected channels: {channels['total_channels']}",
        f"- Retrieved catalog videos: {research['total_videos']}",
        f"- Minimum discovery views: {filters['min_views']}",
        f"- Maximum subscribers: {filters['max_subscribers']}",
        f"- Minimum counterexample age: {filters['min_age_days']} days",
        "",
        "### Search queries",
        ""
    ]

    for query in search.get("queries", [search["query"]]):
        lines.append(f"- {query}")

    # Add discovery evidence
    lines.extend([
        "",
        "## 2. Top discovery videos",
        ""
    ])

    lines.extend(
        video_table(rank_videos(search["videos"])[:20])
    )

    # Add selected competitors
    lines.extend([
        "",
        "## 3. Selected channels",
        ""
    ])

    for channel in channels["channels"]:
        lines.extend([
            f"### {channel['title']}",
            "",
            f"- Subscribers: {format_number(channel['subscribers'])}",
            f"- Total views: {format_number(channel['total_views'])}",
            f"- Published videos: {channel['video_count']}",
            f"- Created: {channel['created_at'][:10]}",
            f"- URL: {channel['url']}",
            ""
        ])

    # Add catalog evidence and counterexamples
    lines.extend([
        "",
        "## 4. Channel catalogs",
        ""
    ])

    for catalog in research["catalogs"]:
        channel = catalog["channel"]
        videos = rank_videos(catalog["videos"])

        # Preserve the original channel discovery evidence
        discovery_evidence = [
            video for video in search["videos"]
            if video["channel_id"] == channel["channel_id"]
        ]

        lines.extend([
            f"### {channel['title']}",
            "",
            f"Retrieved videos: {len(catalog['videos'])}",
            "",
        ])

        lines.extend([
            "#### Original discovery evidence",
            ""
        ])
        lines.extend(
            video_table(rank_videos(discovery_evidence)[:5])
        )
        lines.extend([
            "",
            "#### Most viewed recent uploads",
            ""
        ])

        top = videos[:10]
        top_ids = {video["video_id"] for video in top}

        lines.extend(video_table(top))

        # Exclude recent uploads from counterexample selection
        remaining = [
            video for video in videos
            if video["video_id"] not in top_ids
            and video["age_days"] >= filters["min_age_days"]
        ]

        lines.extend([
            "",
            "#### Least viewed — counterexamples",
            ""
        ])

        lines.extend(
            video_table(
                rank_videos(remaining, descending=False)[:5]
            )
        )

        lines.append("")

    # Document interpretation limitations
    lines.extend([
        "",
        "## 5. Limitations",
        "",
        "- Public YouTube statistics only.",
        "- Search results are not exhaustive.",
        "- Catalog videos may cover unrelated topics.",
        "- Publication dates differ between videos.",
        "- View counts do not establish causal success factors.",
        "- CTR, retention and impressions are unavailable.",
        "- Results require qualitative evaluation."
    ])

    output = BASE_DIR / "market_report.md"

    output.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    print("\n--- MARKET REPORT ---")
    print(f"Discovery videos: {search['total_videos']}")
    print(f"Selected channels: {channels['total_channels']}")
    print(f"Catalog videos: {research['total_videos']}")
    print(f"Report lines: {len(lines)}")
    print(f"Report size: {output.stat().st_size:,} bytes")
    print(f"Saved to: {output.name}")


if __name__ == "__main__":
    main()
