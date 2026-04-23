"""
Runner - Process transcripts through the extractor, track progress.
Can be stopped and resumed.
"""

import json
import time
import sys
from pathlib import Path
from datetime import datetime

from harvester import iter_all_transcripts, parse_transcript
from extractor import Extractor, save_extraction, OUTPUT_DIR

# Progress tracking
PROGRESS_FILE = Path(__file__).parent / "progress.json"


def load_progress() -> dict:
    """Load processing progress."""
    if PROGRESS_FILE.exists():
        return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
    return {
        "processed": [],
        "failed": [],
        "started_at": None,
        "last_updated": None
    }


def save_progress(progress: dict):
    """Save processing progress."""
    progress["last_updated"] = datetime.now().isoformat()
    PROGRESS_FILE.write_text(json.dumps(progress, indent=2), encoding="utf-8")


def get_pending_transcripts(progress: dict) -> list[Path]:
    """Get list of transcripts not yet processed."""
    already_done = set(progress["processed"] + progress["failed"])
    pending = []

    for filepath in iter_all_transcripts():
        if filepath.stem not in already_done:
            pending.append(filepath)

    return pending


def process_one(extractor: Extractor, filepath: Path, verbose: bool = True) -> dict:
    """Process a single transcript, return result."""
    session_id = filepath.stem

    # Parse the transcript
    parsed = parse_transcript(filepath)

    if parsed.get("error"):
        return {"success": False, "error": parsed["error"], "session_id": session_id}

    if parsed.get("is_subagent"):
        return {"success": False, "error": "Subagent/daemon session", "session_id": session_id}

    if parsed.get("message_count", 0) < 2:
        return {"success": False, "error": "Too few messages", "session_id": session_id}

    messages = parsed["messages"]

    # Cap at 20 messages to keep costs reasonable
    if len(messages) > 20:
        messages = messages[:20]

    if verbose:
        print(f"  Extracting from {len(messages)} messages...")

    try:
        # Extract all memory types
        extractions = extractor.extract_all(messages)

        # Add metadata
        result = {
            "session_id": session_id,
            "project": parsed.get("project"),
            "model": parsed.get("model"),
            "message_count": len(messages),
            "first_timestamp": parsed.get("first_timestamp"),
            **extractions
        }

        # Save to inspection dir
        save_extraction(session_id, result)

        return {"success": True, "session_id": session_id, "extractions": extractions}

    except Exception as e:
        return {"success": False, "error": str(e), "session_id": session_id}


def run(limit: int = None, delay: float = 0.5, verbose: bool = True):
    """
    Run extraction on pending transcripts.

    Args:
        limit: Max number to process (None = all)
        delay: Seconds between API calls (rate limiting)
        verbose: Print progress
    """
    progress = load_progress()

    if not progress["started_at"]:
        progress["started_at"] = datetime.now().isoformat()

    pending = get_pending_transcripts(progress)

    if not pending:
        print("No pending transcripts to process!")
        return

    if limit:
        pending = pending[:limit]

    print(f"Processing {len(pending)} transcripts...")
    print(f"Already done: {len(progress['processed'])}")
    print(f"Failed: {len(progress['failed'])}")
    print(f"Output: {OUTPUT_DIR}")
    print()

    extractor = Extractor()

    for i, filepath in enumerate(pending, 1):
        session_id = filepath.stem

        if verbose:
            print(f"[{i}/{len(pending)}] {session_id[:20]}...")

        result = process_one(extractor, filepath, verbose=verbose)

        if result["success"]:
            progress["processed"].append(session_id)
            if verbose:
                facts = result["extractions"].get("facts", {}).get("facts", [])
                print(f"  -> {len(facts)} facts extracted")
        else:
            progress["failed"].append(session_id)
            if verbose:
                print(f"  -> FAILED: {result.get('error', 'unknown')}")

        save_progress(progress)

        # Rate limiting
        if delay > 0 and i < len(pending):
            time.sleep(delay)

    print()
    print(f"Done! Processed: {len(progress['processed'])}, Failed: {len(progress['failed'])}")


def status():
    """Print current progress status."""
    progress = load_progress()
    pending = get_pending_transcripts(progress)

    print("=== Extraction Progress ===")
    print(f"Processed: {len(progress['processed'])}")
    print(f"Failed: {len(progress['failed'])}")
    print(f"Pending: {len(pending)}")

    if progress.get("started_at"):
        print(f"Started: {progress['started_at']}")
    if progress.get("last_updated"):
        print(f"Last update: {progress['last_updated']}")


def reset():
    """Reset progress (start over)."""
    if PROGRESS_FILE.exists():
        PROGRESS_FILE.unlink()
    print("Progress reset.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Process transcripts through memory extractor")
    parser.add_argument("command", choices=["run", "status", "reset"], default="status", nargs="?")
    parser.add_argument("-n", "--limit", type=int, help="Max transcripts to process")
    parser.add_argument("-d", "--delay", type=float, default=0.5, help="Delay between API calls")
    parser.add_argument("-q", "--quiet", action="store_true", help="Less output")

    args = parser.parse_args()

    if args.command == "run":
        run(limit=args.limit, delay=args.delay, verbose=not args.quiet)
    elif args.command == "reset":
        reset()
    else:
        status()
