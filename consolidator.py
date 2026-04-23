"""
Consolidator - Merge extracted memories into Presence JSON format.
Takes the inspection files and builds the final memory structures.
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Optional

# Paths
EXTRACTED_DIR = Path(__file__).parent / "extracted"
OUTPUT_DIR = Path(__file__).parent  # Same as Presence files

# Target files (Presence format)
FACTS_FILE = OUTPUT_DIR / "presence_facts.json"
PATTERNS_FILE = OUTPUT_DIR / "presence_patterns.json"
THREADS_FILE = OUTPUT_DIR / "presence_threads.json"
SHORTTERM_FILE = OUTPUT_DIR / "presence_shortterm.json"
LONGTERM_FILE = OUTPUT_DIR / "presence_longterm.json"


def load_extractions() -> list[dict]:
    """Load all extraction files."""
    extractions = []
    for filepath in EXTRACTED_DIR.glob("*.json"):
        try:
            data = json.loads(filepath.read_text(encoding="utf-8"))
            extractions.append(data)
        except Exception as e:
            print(f"Error loading {filepath}: {e}")
    return extractions


def consolidate_facts(extractions: list[dict]) -> dict:
    """Consolidate facts from all extractions."""
    all_facts = []
    seen = set()  # Dedupe

    for ex in extractions:
        timestamp = ex.get("first_timestamp") or ex.get("extracted_at")
        facts_data = ex.get("facts", {})

        if isinstance(facts_data, dict):
            facts_list = facts_data.get("facts", [])
        else:
            continue

        for fact in facts_list:
            if isinstance(fact, str) and fact not in seen:
                seen.add(fact)
                all_facts.append({
                    "text": fact,
                    "timestamp": timestamp,
                    "source_session": ex.get("session_id")
                })

    return {"facts": all_facts}


def consolidate_patterns(extractions: list[dict]) -> dict:
    """Consolidate patterns from all extractions."""
    observations = []

    for ex in extractions:
        timestamp = ex.get("first_timestamp") or ex.get("extracted_at")
        patterns = ex.get("patterns", {})

        if isinstance(patterns, dict) and not patterns.get("error"):
            obs = {
                "timestamp": timestamp,
                "themes": patterns.get("themes", []),
                "emotional_tone": patterns.get("emotional_tone", ""),
                "notable": patterns.get("notable", ""),
                "connects_to": patterns.get("connects_to", ""),
                "source_session": ex.get("session_id")
            }
            # Only add if there's actual content
            if obs["themes"] or obs["notable"]:
                observations.append(obs)

    return {"observations": observations}


def consolidate_threads(extractions: list[dict]) -> dict:
    """Consolidate threads from all extractions."""
    all_threads = []
    seen = set()

    for ex in extractions:
        timestamp = ex.get("first_timestamp") or ex.get("extracted_at")
        threads_data = ex.get("threads", {})

        if isinstance(threads_data, dict):
            threads_list = threads_data.get("threads", [])
        else:
            continue

        for thread in threads_list:
            if isinstance(thread, str) and thread not in seen:
                seen.add(thread)
                all_threads.append({
                    "thought": thread,
                    "context": ex.get("session_id", ""),
                    "timestamp": timestamp,
                    "warmth": 0.5  # Default warmth, can decay over time
                })

    return {"threads": all_threads}


def consolidate_memories(extractions: list[dict]) -> tuple[dict, dict]:
    """Consolidate memories into short-term and long-term."""
    shortterm = []
    longterm = []

    for ex in extractions:
        timestamp = ex.get("first_timestamp") or ex.get("extracted_at")
        memory_data = ex.get("memory", {})

        if isinstance(memory_data, dict) and not memory_data.get("error"):
            # Short-term memory (texture)
            if memory_data.get("shortterm"):
                shortterm.append({
                    "content": memory_data["shortterm"],
                    "type": "texture",
                    "salience": 0.5,  # Default, will decay
                    "created": timestamp,
                    "last_accessed": timestamp,
                    "source_session": ex.get("session_id")
                })

            # Long-term memory (anchors)
            if memory_data.get("longterm"):
                longterm.append({
                    "content": memory_data["longterm"],
                    "type": "anchor",
                    "salience": 0.8,  # Higher for long-term
                    "created": timestamp,
                    "source_session": ex.get("session_id")
                })

    return (
        {"memories": shortterm},
        {"memories": longterm, "archived": []}
    )


def consolidate_all(dry_run: bool = True) -> dict:
    """
    Run full consolidation.

    Args:
        dry_run: If True, don't write files, just return stats
    """
    extractions = load_extractions()

    if not extractions:
        return {"error": "No extractions found"}

    print(f"Consolidating {len(extractions)} extractions...")

    # Build consolidated structures
    facts = consolidate_facts(extractions)
    patterns = consolidate_patterns(extractions)
    threads = consolidate_threads(extractions)
    shortterm, longterm = consolidate_memories(extractions)

    stats = {
        "extractions": len(extractions),
        "facts": len(facts["facts"]),
        "patterns": len(patterns["observations"]),
        "threads": len(threads["threads"]),
        "shortterm_memories": len(shortterm["memories"]),
        "longterm_memories": len(longterm["memories"])
    }

    print(f"Facts: {stats['facts']}")
    print(f"Patterns: {stats['patterns']}")
    print(f"Threads: {stats['threads']}")
    print(f"Short-term memories: {stats['shortterm_memories']}")
    print(f"Long-term memories: {stats['longterm_memories']}")

    if dry_run:
        print("\n[DRY RUN - no files written]")
        return stats

    # Write to Presence files
    print("\nWriting to Presence files...")

    FACTS_FILE.write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(f"  -> {FACTS_FILE}")

    PATTERNS_FILE.write_text(json.dumps(patterns, indent=2), encoding="utf-8")
    print(f"  -> {PATTERNS_FILE}")

    THREADS_FILE.write_text(json.dumps(threads, indent=2), encoding="utf-8")
    print(f"  -> {THREADS_FILE}")

    SHORTTERM_FILE.write_text(json.dumps(shortterm, indent=2), encoding="utf-8")
    print(f"  -> {SHORTTERM_FILE}")

    LONGTERM_FILE.write_text(json.dumps(longterm, indent=2), encoding="utf-8")
    print(f"  -> {LONGTERM_FILE}")

    print("\nDone!")
    return stats


def preview(n: int = 3):
    """Preview what would be consolidated (first N of each type)."""
    extractions = load_extractions()

    if not extractions:
        print("No extractions found")
        return

    facts = consolidate_facts(extractions)
    patterns = consolidate_patterns(extractions)
    threads = consolidate_threads(extractions)
    shortterm, longterm = consolidate_memories(extractions)

    print(f"=== Preview ({len(extractions)} extractions) ===\n")

    print(f"--- Facts (showing {n} of {len(facts['facts'])}) ---")
    for f in facts["facts"][:n]:
        print(f"  - {f['text']}")

    print(f"\n--- Patterns (showing {n} of {len(patterns['observations'])}) ---")
    for p in patterns["observations"][:n]:
        print(f"  Themes: {', '.join(p['themes'][:3])}")
        print(f"  Tone: {p['emotional_tone']}")
        print(f"  Notable: {p['notable'][:100]}...")
        print()

    print(f"--- Threads (showing {n} of {len(threads['threads'])}) ---")
    for t in threads["threads"][:n]:
        print(f"  - {t['thought'][:100]}...")

    print(f"\n--- Memories (short: {len(shortterm['memories'])}, long: {len(longterm['memories'])}) ---")
    if shortterm["memories"]:
        print(f"  Short: {shortterm['memories'][0]['content'][:150]}...")
    if longterm["memories"]:
        print(f"  Long: {longterm['memories'][0]['content'][:150]}...")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Consolidate extractions into Presence format")
    parser.add_argument("command", choices=["preview", "dry-run", "commit"], default="preview", nargs="?")
    parser.add_argument("-n", type=int, default=3, help="Number of items to preview")

    args = parser.parse_args()

    if args.command == "preview":
        preview(args.n)
    elif args.command == "dry-run":
        consolidate_all(dry_run=True)
    elif args.command == "commit":
        consolidate_all(dry_run=False)
