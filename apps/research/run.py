import json
import subprocess
import sys
from pathlib import Path
from config import load_config

BASE_DIR = Path(__file__).resolve().parent


# Execute an existing research component
def run_step(filename, description):
    print(f"\n{'=' * 60}")
    print(description)
    print("=" * 60)

    subprocess.run(
        [sys.executable, str(BASE_DIR / filename)],
        cwd=BASE_DIR,
        check=True
    )


# Execute the integrated research pipeline
def main():
    load_config()

    print("\nKITDIRECTOR RESEARCH ENGINE")
    print("Market discovery pipeline")

    try:
        run_step(
            "search.py",
            "[1/4] Video discovery"
        )
        run_step(
            "channels.py",
            "[2/4] Competitive channel selection"
        )
        run_step(
            "research.py",
            "[3/4] Channel catalog extraction"
        )
        run_step(
            "report.py",
            "[4/4] Market report generation"
        )
    except subprocess.CalledProcessError as error:
        raise SystemExit(
            f"\nPipeline stopped due to step failure (exit code {error.returncode})"
        )
    except KeyboardInterrupt:
        raise SystemExit("\nPipeline interrupted by user")

    # Display compact summary from the final channel selection output
    results_path = BASE_DIR / "channel_results.json"
    if results_path.exists():
        with results_path.open(encoding="utf-8") as file:
            channel_report = json.load(file)

        channels = channel_report.get("channels", [])
        print(f"\n{'=' * 60}")
        print(f"PIPELINE COMPLETE | Selected channels: {len(channels)}")
        print("=" * 60)

        for channel in channels:
            subs = channel.get("subscribers")
            subs_text = f"{subs:,}" if subs is not None else "N/A"
            print(
                f"- {channel['title']} "
                f"({subs_text} subscribers) | {channel['url']}"
            )


if __name__ == "__main__":
    main()
