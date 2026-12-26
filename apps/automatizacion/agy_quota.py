import subprocess
import re
import json


def get_agy_quota():
    """Retrieve the current Antigravity quota."""

    try:
        # Execute the CLI and capture its output
        result = subprocess.run(
            ["agy", "usage"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30
        )

        # Handle command execution errors
        if result.returncode != 0:
            return {
                "status": "error",
                "message": result.stderr.strip()
            }

        # Extract quota and support different date formats
        match = re.search(
            r"Weekly Limit Remaining\s+(\d+)%\s+([^\r\n]+)",
            result.stdout
        )

        # Handle unexpected output formats
        if not match:
            return {
                "status": "unknown",
                "message": "Could not parse quota",
                "raw": result.stdout
            }

        remaining = int(match.group(1))
        reset_date = match.group(2).strip()

        # Return structured quota information
        return {
            "status": "available" if remaining > 0 else "exhausted",
            "remaining_percent": remaining,
            "reset_date": reset_date
        }

    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "message": "Antigravity did not respond in time"
        }

    except OSError as error:
        return {
            "status": "error",
            "message": str(error)
        }


if __name__ == "__main__":
    print(json.dumps(get_agy_quota(), indent=4))