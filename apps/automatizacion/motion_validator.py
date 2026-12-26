import json
import re
from agy_executor import MOTION_DIR


def validate_motion(scene_id):
    """Verify the generated Motion composition files."""

    # Validate the scene identifier
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", scene_id):
        return {
            "status": "error",
            "message": "Invalid scene ID"
        }

    scene_dir = MOTION_DIR / "componentes" / scene_id

    # Check the composition directory
    if not scene_dir.is_dir():
        return {
            "status": "missing",
            "scene": scene_id
        }

    # Expected files for the current Dark Glass template
    required_files = [
        "index.html",
        "scene.js",
        "core.js",
        "glass.css",
        "assets/fonts/inter-latin.woff2",
        "assets/vendor/gsap.min.js"
    ]

    missing = []
    empty = []
    valid = []

    # Verify file existence and size
    for filename in required_files:
        file_path = scene_dir / filename

        if not file_path.is_file():
            missing.append(filename)
        elif file_path.stat().st_size == 0:
            empty.append(filename)
        else:
            valid.append(filename)

    return {
        "status": "valid" if not missing and not empty else "incomplete",
        "scene": scene_id,
        "directory": str(scene_dir),
        "valid_files": len(valid),
        "missing_files": missing,
        "empty_files": empty
    }


if __name__ == "__main__":
    result = validate_motion("s05-ketchup")
    print(json.dumps(result, indent=4))