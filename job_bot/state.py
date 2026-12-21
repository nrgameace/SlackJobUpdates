"""Read and write seen_ids.json, the list of listing ids the bot has already handled."""

import json
from pathlib import Path


def load_seen_ids(path: Path) -> set[str] | None:
    """The saved ids, or None if the bot has never run (no state file yet)."""
    if not path.exists():
        return None
    return set(json.loads(path.read_text()))


def save_seen_ids(path: Path, seen_ids: set[str]) -> None:
    """Write the ids sorted, one per line, so git diffs stay small and readable."""
    temp_path = path.with_name(path.name + ".tmp")
    temp_path.write_text(json.dumps(sorted(seen_ids), indent=1) + "\n")
    temp_path.replace(path)
