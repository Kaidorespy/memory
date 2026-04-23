"""
Memory Extractor - Feed conversations to Haiku, extract structured memories.
Facts, patterns, threads, textures.
"""

import json
import os
from pathlib import Path
from datetime import datetime
from typing import Optional
from anthropic import Anthropic

# Load API key from environment or .env
from dotenv import load_dotenv
load_dotenv()

# Output directory for inspection before committing
OUTPUT_DIR = Path(__file__).parent / "extracted"
OUTPUT_DIR.mkdir(exist_ok=True)

# Extraction prompts - what we're looking for
FACT_PROMPT = """You are extracting FACTS from a conversation. Facts are:
- Concrete information about the user (name, preferences, history, relationships)
- Decisions made, choices expressed
- Statements about the world that were confirmed or agreed upon

Return a JSON array of facts. Each fact should be a short, declarative statement.
If correcting a previous misunderstanding, prefix with "CORRECTION:"

Format:
{"facts": ["fact 1", "fact 2", ...]}

If no clear facts, return: {"facts": []}

Conversation:
"""

PATTERN_PROMPT = """You are observing PATTERNS in a conversation. Patterns are:
- Recurring themes or topics
- Emotional tones and shifts
- Communication styles
- Relationship dynamics
- Notable moments worth remembering

Return a JSON object with your observations.

Format:
{
  "themes": ["theme1", "theme2"],
  "emotional_tone": "single word or short phrase",
  "notable": "one sentence about what stood out",
  "connects_to": "what broader pattern this might connect to (optional)"
}

If nothing notable, return: {"themes": [], "emotional_tone": "neutral", "notable": "", "connects_to": ""}

Conversation:
"""

THREAD_PROMPT = """You are identifying THREADS - background thoughts worth holding.
Threads are:
- Unfinished ideas that could be returned to
- Questions that weren't fully explored
- Tensions that weren't resolved
- Curiosities that emerged

Return a JSON array of threads. Each thread is a thought worth keeping warm.

Format:
{"threads": ["thread 1", "thread 2", ...]}

If no threads worth holding, return: {"threads": []}

Conversation:
"""

MEMORY_PROMPT = """You are distilling MEMORY from a conversation.
Memory is the texture - the feeling, the essence, what it was like.

Return a JSON object with a short-term memory (vivid, specific) and optionally
a long-term seed (if this feels significant enough to last).

Format:
{
  "shortterm": "A paragraph capturing the texture of this exchange",
  "longterm": "A sentence that could anchor this memory for months (or null)"
}

Conversation:
"""


class Extractor:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("No API key found. Set ANTHROPIC_API_KEY or pass api_key.")
        self.client = Anthropic(api_key=self.api_key)
        self.model = "claude-haiku-4-5-20251001"

    def _call_haiku(self, prompt: str, conversation_text: str) -> dict:
        """Call Haiku with prompt + conversation, parse JSON response."""
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1000,
                messages=[{
                    "role": "user",
                    "content": prompt + conversation_text
                }]
            )
            text = response.content[0].text

            # Try to extract JSON from response
            # Sometimes models wrap in ```json blocks
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]

            # Find the actual JSON object/array boundaries
            # Haiku sometimes adds commentary after the JSON
            text = text.strip()

            # Find first { or [
            start = -1
            for i, c in enumerate(text):
                if c in '{[':
                    start = i
                    break

            if start >= 0:
                # Find matching closing bracket
                opener = text[start]
                closer = '}' if opener == '{' else ']'
                depth = 0
                end = start

                for i in range(start, len(text)):
                    if text[i] == opener:
                        depth += 1
                    elif text[i] == closer:
                        depth -= 1
                        if depth == 0:
                            end = i + 1
                            break

                text = text[start:end]

            return json.loads(text.strip())

        except json.JSONDecodeError as e:
            return {"error": f"JSON parse error: {e}", "raw": text}
        except Exception as e:
            return {"error": str(e)}

    def format_conversation(self, messages: list[dict]) -> str:
        """Format messages into readable conversation text."""
        lines = []
        for msg in messages:
            role = "User" if msg["role"] == "user" else "Assistant"
            content = msg["content"]
            # Truncate very long messages
            if len(content) > 2000:
                content = content[:2000] + "... [truncated]"
            lines.append(f"{role}: {content}")
        return "\n\n".join(lines)

    def extract_facts(self, messages: list[dict]) -> dict:
        """Extract facts from conversation."""
        convo = self.format_conversation(messages)
        return self._call_haiku(FACT_PROMPT, convo)

    def extract_patterns(self, messages: list[dict]) -> dict:
        """Extract patterns from conversation."""
        convo = self.format_conversation(messages)
        return self._call_haiku(PATTERN_PROMPT, convo)

    def extract_threads(self, messages: list[dict]) -> dict:
        """Extract threads from conversation."""
        convo = self.format_conversation(messages)
        return self._call_haiku(THREAD_PROMPT, convo)

    def extract_memory(self, messages: list[dict]) -> dict:
        """Extract memory/texture from conversation."""
        convo = self.format_conversation(messages)
        return self._call_haiku(MEMORY_PROMPT, convo)

    def extract_all(self, messages: list[dict]) -> dict:
        """Run all extractions on a conversation."""
        return {
            "facts": self.extract_facts(messages),
            "patterns": self.extract_patterns(messages),
            "threads": self.extract_threads(messages),
            "memory": self.extract_memory(messages)
        }


def save_extraction(session_id: str, extraction: dict):
    """Save extraction result for inspection."""
    output_file = OUTPUT_DIR / f"{session_id}.json"
    extraction["extracted_at"] = datetime.now().isoformat()
    output_file.write_text(json.dumps(extraction, indent=2), encoding="utf-8")
    return output_file


# Test with a single conversation
if __name__ == "__main__":
    from harvester import iter_all_transcripts, parse_transcript

    print("Testing extractor with one conversation...")

    # Find a conversation with decent content
    for filepath in iter_all_transcripts():
        parsed = parse_transcript(filepath)
        if parsed.get("message_count", 0) >= 4:
            messages = parsed["messages"][:10]  # Cap at 10 for test

            print(f"\nProcessing: {parsed['session_id']}")
            print(f"Messages: {len(messages)}")

            extractor = Extractor()

            print("\n--- Extracting facts ---")
            facts = extractor.extract_facts(messages)
            print(json.dumps(facts, indent=2))

            print("\n--- Extracting patterns ---")
            patterns = extractor.extract_patterns(messages)
            print(json.dumps(patterns, indent=2))

            print("\n--- Extracting threads ---")
            threads = extractor.extract_threads(messages)
            print(json.dumps(threads, indent=2))

            print("\n--- Extracting memory ---")
            memory = extractor.extract_memory(messages)
            print(json.dumps(memory, indent=2))

            # Save for inspection
            all_extractions = {
                "session_id": parsed["session_id"],
                "message_count": len(messages),
                "facts": facts,
                "patterns": patterns,
                "threads": threads,
                "memory": memory
            }
            output_path = save_extraction(parsed["session_id"], all_extractions)
            print(f"\nSaved to: {output_path}")

            break
