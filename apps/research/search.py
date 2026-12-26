
import os
import sys
import json
import requests
import html

from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone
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


# Retrieve and filter multiple pages of search results
def search_videos(query):
    settings = load_config()["search"]
    target = settings["max_results"]
    page_size = settings["page_size"]
    max_pages = settings["max_pages"]

    results = []
    seen_ids = set()
    next_page = None

    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "order": settings["order"],
        "maxResults": page_size,
        "videoDuration": settings["duration"]
    }

    # Apply publication period
    days = settings["published_within_days"]
    if days is not None:
        params["publishedAfter"] = (
            datetime.now(timezone.utc)
            - timedelta(days=days)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Apply language preference
    if settings["language"]:
        params["relevanceLanguage"] = settings["language"]

    # Retrieve pages within the configured request budget
    for page in range(1, max_pages + 1):
        if next_page:
            params["pageToken"] = next_page

        data = api_request("search", params)

        page_ids = []
        for item in data.get("items", []):
            video_id = item.get("id", {}).get("videoId")
            if video_id and video_id not in seen_ids:
                seen_ids.add(video_id)
                page_ids.append(video_id)

        if not page_ids:
            print(f"[Page {page}/{max_pages}] No new videos returned")
            break

        details = get_video_details(page_ids)
        filtered = filter_by_language(details, settings)
        results.extend(filtered)

        print(
            f"[Page {page}/{max_pages}] Found: {len(page_ids)} | "
            f"Kept after language filter: {len(filtered)} | "
            f"Total: {len(results)}/{target}"
        )

        if len(results) >= target:
            break

        next_page = data.get("nextPageToken")
        if not next_page:
            break

    return results[:target]


# Retrieve statistics for multiple videos
def get_video_details(video_ids):
    if not video_ids:
        return []

    data = api_request("videos", {
        "part": "snippet,statistics,contentDetails",
        "id": ",".join(video_ids)
    })

    results = []
    now = datetime.now(timezone.utc)

    for item in data.get("items", []):
        snippet = item["snippet"]
        stats = item.get("statistics", {})
        # Validate video content metadata
        details = item.get("contentDetails") or {}
        duration = details.get("duration")

        if not duration:
            print(
                f"[WARNING] Skipping video {item['id']}: "
                "duration unavailable"
            )
            continue

        published = datetime.fromisoformat(
            snippet["publishedAt"].replace("Z", "+00:00")
        )

        age_days = max(
            (now - published).total_seconds() / 86400,
            1
        )

        views = int(stats["viewCount"]) if "viewCount" in stats else None
        likes = int(stats["likeCount"]) if "likeCount" in stats else None
        comments = int(stats["commentCount"]) if "commentCount" in stats else None

        results.append({
            "video_id": item["id"],
            "title": html.unescape(snippet["title"]),
            "channel": snippet["channelTitle"],
            "channel_id": snippet["channelId"],
            "published_at": snippet["publishedAt"],
            "age_days": round(age_days, 2),
            "duration": duration,
            "language": snippet.get("defaultLanguage"),
            "audio_language": snippet.get("defaultAudioLanguage"),
            "views": views,
            "likes": likes,
            "comments": comments,
            "thumbnail": snippet["thumbnails"].get("high", {}).get("url"),
            "url": f"https://www.youtube.com/watch?v={item['id']}"
        })

    return results


# Filter videos using declared language metadata
def filter_by_language(videos, settings):
    target = settings.get("language")

    if not target or not settings.get("strict_language"):
        return videos

    target = target.lower().split("-")[0]
    filtered = []

    for video in videos:
        language = (
            video.get("audio_language")
            or video.get("language")
        )

        # Handle missing language metadata
        if not language:
            if settings.get("include_unknown_language", True):
                filtered.append(video)
            continue

        # Normalize regional language variants
        language = language.lower().split("-")[0]

        if language == target:
            filtered.append(video)

    return filtered


# Execute multiple queries and merge unique video records
def search_multiple_queries(queries):
    videos_by_id = {}

    for index, query in enumerate(queries, start=1):
        print(
            f"\n[Query {index}/{len(queries)}] {query}"
        )

        videos = search_videos(query)

        for video in videos:
            video_id = video["video_id"]

            # Register new discoveries
            if video_id not in videos_by_id:
                videos_by_id[video_id] = {
                    **video,
                    "matched_queries": []
                }

            # Preserve discovery provenance
            matched = videos_by_id[video_id]["matched_queries"]
            if query not in matched:
                matched.append(query)

        print(f"Unique videos: {len(videos_by_id)}")

    return list(videos_by_id.values())


# Execute configurable search pipeline
def main():
    settings = load_config()["search"]
    # Use configured query directly in non-interactive GUI/automation runs
    if os.getenv("KITDIRECTOR_NON_INTERACTIVE") == "1" or "--non-interactive" in sys.argv:
        query = settings["query"].strip()
        if not query:
            raise SystemExit("Search query cannot be empty")
        print(f"Tema de investigación: {query}")
    else:
        query = input(
            f"Tema de investigación [{settings['query']}]: "
        ).strip() or settings["query"]

    # Combine the primary query with related search queries
    queries = list(dict.fromkeys(
        [query] + [
            item.strip()
            for item in settings.get("queries", [])
            if isinstance(item, str) and item.strip()
        ]
    ))

    results = search_multiple_queries(queries)

    # Sort by original YouTube view count
    results.sort(
        key=lambda video: (
            video["views"]
            if video["views"] is not None
            else -1
        ),
        reverse=True
    )

    report = {
        "query": query,
        "queries": queries,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "search_settings": {
            **settings,
            "query": query
        },
        "target_videos_per_query": settings["max_results"],
        "total_videos": len(results),
        "videos": results
    }

    # Save search results
    with open(
        "search_results.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    print(f"\nUnique videos collected: {len(results)} ({len(queries)} queries)")
    print("Results saved to search_results.json")


if __name__ == "__main__":
    main()
