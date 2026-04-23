"""
Transcript Harvester - Extract pure conversations from Claude Code sessions.
Strip the tool noise, keep the human<->AI dialogue.
"""

import json
import re
from pathlib import Path
from datetime import datetime
from typing import Generator

CLAUDE_DIR = Path.home() / ".claude"
PROJECTS_DIR = CLAUDE_DIR / "projects"


def extract_text_content(obj) -> str:
    """Recursively extract text from complex message structures."""
    if obj is None:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        # Skip tool_use and tool_result blocks entirely
        msg_type = obj.get("type", "")
        if msg_type in ("tool_use", "tool_result"):
            return ""
        if msg_type == "text":
            return obj.get("text", "")
        # Try common content keys
        for key in ["text", "content", "value"]:
            if key in obj:
                return extract_text_content(obj[key])
        return ""
    if isinstance(obj, list):
        parts = [extract_text_content(item) for item in obj]
        return " ".join(p for p in parts if p)
    return ""


def clean_content(content: str) -> str:
    """Remove internal markers and clean up text."""
    if not content:
        return ""

    # Remove <synthetic> tags and content
    content = re.sub(r'<synthetic>.*?</synthetic>', '', content, flags=re.DOTALL)

    # Remove <system-reminder> tags and content
    content = re.sub(r'<system-reminder>.*?</system-reminder>', '', content, flags=re.DOTALL)

    # Remove <*> tags and content (tool invocations in assistant messages)
    content = re.sub(r'<[^>]+>.*?</[^>]+>', '', content, flags=re.DOTALL)

    # Remove other XML-style internal tags
    content = re.sub(r'<[a-z_-]+>.*?</[a-z_-]+>', '', content, flags=re.DOTALL)

    # Clean up excessive whitespace
    content = re.sub(r'\n{3,}', '\n\n', content)
    content = re.sub(r' {2,}', ' ', content)

    return content.strip()


def is_subagent_session(filepath: Path, message_count: int, first_msg: str) -> bool:
    """
    Detect if a session is a subagent/daemon rather than a real user conversation.
    Uses the same logic as claude-bookmarks.
    """
    session_id = filepath.stem
    project_name = filepath.parent.name
    first_lower = (first_msg or "").lower().strip()

    # ESCAPE HATCH: 50+ messages = real conversation, even with weird first message
    is_long_conversation = message_count >= 50

    # 0. Session ID starts with "agent-" = definitely a subagent
    if session_id.startswith("agent-"):
        return True

    # 1. Zero user messages = not a real conversation
    if message_count == 0:
        return True

    # 2. Warmup sessions (Claude Code internal)
    if first_lower == "warmup":
        return True

    # 3. Workshop/daemon directory patterns (always subagent, regardless of length)
    if "workshop" in project_name.lower() or "daemon" in project_name.lower():
        return True

    # Skip remaining checks if it's a long conversation
    if is_long_conversation:
        return False

    # 4. Explore agent pattern - starts with "explore" + path
    if first_lower.startswith("explore ") and (":\\" in first_msg or ":/" in first_msg or "c:\\" in first_lower):
        return True

    # 5. Task agent prompt patterns
    if first_lower.startswith("i need to understand") and len(first_msg) > 100:
        return True

    # 6. Daemon wake-up pattern
    if "you are waking up" in first_lower:
        return True

    # 7. Witness/observer prompts (short sessions only)
    if first_lower.startswith("witness prompt:") or first_lower.startswith("you are being asked to witness"):
        return True

    # 8. Very long first message with MULTIPLE agent-like patterns
    agent_keywords = ["thoroughly", "comprehensive", "i need to understand", "explore the", "investigate the", "analyze the"]
    if len(first_msg) > 500 and sum(1 for kw in agent_keywords if kw in first_lower) >= 2:
        return True

    return False


def parse_transcript(filepath: Path) -> dict:
    """
    Parse a single .jsonl transcript file.
    Returns structured conversation data.
    """
    messages = []
    model = None
    first_timestamp = None
    last_timestamp = None
    first_user_msg = None

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                entry_type = entry.get("type")
                timestamp = entry.get("timestamp")

                if timestamp:
                    if first_timestamp is None:
                        first_timestamp = timestamp
                    last_timestamp = timestamp

                if entry_type == "user":
                    raw_content = entry.get("message", {}).get("content", "")
                    text = extract_text_content(raw_content)
                    text = clean_content(text)
                    if text:
                        # Capture first user message for subagent detection
                        if first_user_msg is None:
                            first_user_msg = text
                        messages.append({
                            "role": "user",
                            "content": text,
                            "timestamp": timestamp
                        })

                elif entry_type == "assistant":
                    msg = entry.get("message", {})
                    if msg.get("model"):
                        model = msg.get("model")

                    raw_content = msg.get("content", "")
                    text = extract_text_content(raw_content)
                    text = clean_content(text)
                    if text:
                        messages.append({
                            "role": "assistant",
                            "content": text,
                            "timestamp": timestamp
                        })

    except Exception as e:
        return {"error": str(e), "filepath": str(filepath)}

    # Check if this is a subagent session
    user_msg_count = len([m for m in messages if m["role"] == "user"])
    is_subagent = is_subagent_session(filepath, user_msg_count, first_user_msg or "")

    return {
        "filepath": str(filepath),
        "session_id": filepath.stem,
        "project": filepath.parent.name,
        "model": model,
        "first_timestamp": first_timestamp,
        "last_timestamp": last_timestamp,
        "message_count": len(messages),
        "messages": messages,
        "is_subagent": is_subagent
    }


def iter_all_transcripts() -> Generator[Path, None, None]:
    """Yield all .jsonl transcript files."""
    if not PROJECTS_DIR.exists():
        return

    for project_dir in PROJECTS_DIR.iterdir():
        if not project_dir.is_dir():
            continue
        for jsonl_file in project_dir.glob("*.jsonl"):
            # Skip very small files (< 100 bytes, basically empty)
            if jsonl_file.stat().st_size < 100:
                continue
            yield jsonl_file


def harvest_all() -> list[dict]:
    """Harvest all transcripts and return parsed data."""
    results = []
    for filepath in iter_all_transcripts():
        parsed = parse_transcript(filepath)
        if parsed.get("message_count", 0) > 0:
            results.append(parsed)

    # Sort by first timestamp (oldest first)
    results.sort(key=lambda x: x.get("first_timestamp") or "")
    return results


def harvest_stats() -> dict:
    """Get statistics about available transcripts."""
    total_files = 0
    total_size = 0
    projects = set()

    for filepath in iter_all_transcripts():
        total_files += 1
        total_size += filepath.stat().st_size
        projects.add(filepath.parent.name)

    return {
        "total_transcripts": total_files,
        "total_size_mb": round(total_size / (1024 * 1024), 2),
        "projects": len(projects)
    }


# Quick test
if __name__ == "__main__":
    stats = harvest_stats()
    print(f"Found {stats['total_transcripts']} transcripts")
    print(f"Total size: {stats['total_size_mb']} MB")
    print(f"Across {stats['projects']} projects")

    # Parse one as a sample
    print("\n--- Sample transcript ---")
    for filepath in iter_all_transcripts():
        parsed = parse_transcript(filepath)
        if parsed.get("message_count", 0) >= 3:
            print(f"File: {parsed['session_id']}")
            print(f"Messages: {parsed['message_count']}")
            print(f"Model: {parsed['model']}")
            print("\nFirst exchange:")
            for msg in parsed["messages"][:2]:
                role = msg["role"].upper()
                content = msg["content"][:200] + "..." if len(msg["content"]) > 200 else msg["content"]
                print(f"  {role}: {content}")
            break
