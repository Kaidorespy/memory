# Memory

![Status](https://img.shields.io/badge/status-90%25-brightgreen)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Mac%20%7C%20Linux-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Extract structured memories from Claude Code conversation transcripts. Feed your sessions to Haiku, get back facts, patterns, threads, and texture.

## What It Does

Claude Code stores conversation transcripts as `.jsonl` files in `~/.claude/projects/`. This tool:

1. **Harvests** transcripts, stripping tool noise to extract pure human<->AI dialogue
2. **Filters** out subagent/daemon sessions (warmup, explore agents, background tasks)
3. **Extracts** structured memories using Claude Haiku
4. **Consolidates** into Presence-compatible JSON format

### Memory Types Extracted

| Type | What It Captures |
|------|------------------|
| **Facts** | Concrete info: names, preferences, decisions, confirmed statements |
| **Patterns** | Recurring themes, emotional tones, communication styles |
| **Threads** | Unfinished ideas, unexplored questions, open tensions |
| **Memory** | The texture - short-term vivid details + long-term anchors |

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     THE PIG CHURNER                         │
│                       (feed.py)                             │
└─────────────────────────────────────────────────────────────┘
                            │
          ┌─────────────────┼─────────────────┐
          ▼                 ▼                 ▼
    ┌──────────┐     ┌───────────┐     ┌──────────────┐
    │ harvester│     │  runner   │     │ consolidator │
    │   .py    │────▶│   .py     │────▶│    .py       │
    └──────────┘     └───────────┘     └──────────────┘
          │                │                  │
          ▼                ▼                  ▼
    ~/.claude/       ┌───────────┐      presence_*.json
    projects/        │ extractor │
    *.jsonl          │   .py     │
                     └───────────┘
                          │
                          ▼
                    Claude Haiku API
```

### Components

| File | Purpose |
|------|---------|
| `feed.py` | CLI orchestrator - "The Pig Churner" |
| `harvester.py` | Finds and parses transcript files, filters subagents |
| `extractor.py` | Sends conversations to Haiku, parses structured responses |
| `runner.py` | Batch processing with progress tracking and rate limiting |
| `consolidator.py` | Merges extractions into Presence JSON format |

## Installation

```bash
pip install anthropic python-dotenv
```

Set your API key:
```bash
export ANTHROPIC_API_KEY=sk-ant-...
# or create a .env file with ANTHROPIC_API_KEY=sk-ant-...
```

## Usage

```bash
python feed.py              # Show help
python feed.py stats        # See transcript counts and progress
python feed.py extract 5    # Extract from 5 transcripts (test run)
python feed.py preview      # Inspect what would be consolidated
python feed.py commit       # Write to Presence files
python feed.py full 50      # Full pipeline: extract 50, then commit
python feed.py reset        # Start over (clears progress and extractions)
```

### Typical Workflow

```bash
# 1. See what you're working with
python feed.py stats

# 2. Test with a small batch
python feed.py extract 5

# 3. Check the results
python feed.py preview

# 4. If it looks good, commit to Presence files
python feed.py commit

# 5. Process more
python feed.py extract 50
python feed.py commit
```

## Output Files

After running, you'll have:

| File | Contents |
|------|----------|
| `extracted/*.json` | Raw extractions per session (for inspection) |
| `presence_facts.json` | Consolidated facts with timestamps |
| `presence_patterns.json` | Pattern observations over time |
| `presence_threads.json` | Open threads with "warmth" decay |
| `presence_shortterm.json` | Vivid texture memories |
| `presence_longterm.json` | Anchor memories for long-term retention |

## Subagent Detection

Not all sessions are real conversations. The harvester detects and skips:

- Sessions starting with `agent-` prefix
- Warmup sessions
- Workshop/daemon directories
- Explore agent patterns (`explore C:\...`)
- Task agent prompts (`I need to understand...`)
- Witness/observer prompts
- Long first messages with multiple agent keywords

Sessions with 50+ messages are always treated as real conversations (escape hatch).

## API Costs

Uses Claude Haiku (cheapest model). Each transcript costs ~0.001-0.002 cents depending on length. Messages are capped at 20 per session and truncated at 2000 chars to keep costs minimal.

Rate limiting built in (0.3-0.5s delay between calls).

## Requirements

- Python 3.8+
- `anthropic` - Anthropic API client
- `python-dotenv` - Environment variable loading
- Claude Code installed (for transcripts to harvest)

## Related

This is designed to feed into [Presence](https://github.com/user/presence) - a persistent memory layer for AI assistants. The output JSON files follow Presence's expected schema.

## License

MIT
