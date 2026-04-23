"""
Feed - The Pig Churner

One script to harvest transcripts, extract memories, and consolidate.
Run the whole pipeline or step through it.
"""

import sys
from pathlib import Path

def main():
    print("""
    ========================================
           THE PIG CHURNER
      Feed transcripts -> Extract memories
    ========================================
    """)

    if len(sys.argv) < 2:
        print("Commands:")
        print("  stats     - Show transcript and extraction stats")
        print("  extract N - Extract memories from N transcripts (default: 10)")
        print("  preview   - Preview what would be consolidated")
        print("  commit    - Write consolidated memories to Presence files")
        print("  reset     - Reset extraction progress (start over)")
        print("  full N    - Full pipeline: extract N, then commit")
        print()
        print("Example workflow:")
        print("  python feed.py stats        # see what we're working with")
        print("  python feed.py extract 5    # test with 5 transcripts")
        print("  python feed.py preview      # inspect the results")
        print("  python feed.py commit       # write to Presence")
        print("  python feed.py extract 50   # do more")
        print("  python feed.py commit       # update Presence")
        return

    cmd = sys.argv[1].lower()

    if cmd == "stats":
        from harvester import harvest_stats
        from runner import load_progress, get_pending_transcripts

        h_stats = harvest_stats()
        progress = load_progress()
        pending = get_pending_transcripts(progress)

        print(f"Transcripts available: {h_stats['total_transcripts']}")
        print(f"Total size: {h_stats['total_size_mb']} MB")
        print(f"Projects: {h_stats['projects']}")
        print()
        print(f"Already extracted: {len(progress['processed'])}")
        print(f"Failed: {len(progress['failed'])}")
        print(f"Pending: {len(pending)}")

        # Check extracted folder
        extracted_dir = Path(__file__).parent / "extracted"
        if extracted_dir.exists():
            count = len(list(extracted_dir.glob("*.json")))
            print(f"\nExtraction files: {count}")

    elif cmd == "extract":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        from runner import run
        run(limit=n, delay=0.3)

    elif cmd == "preview":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
        from consolidator import preview
        preview(n)

    elif cmd == "commit":
        from consolidator import consolidate_all
        consolidate_all(dry_run=False)

    elif cmd == "reset":
        from runner import reset
        # Also clear extracted folder?
        confirm = input("Reset progress and clear extractions? [y/N]: ")
        if confirm.lower() == 'y':
            reset()
            extracted_dir = Path(__file__).parent / "extracted"
            if extracted_dir.exists():
                for f in extracted_dir.glob("*.json"):
                    f.unlink()
                print(f"Cleared {extracted_dir}")
        else:
            print("Cancelled")

    elif cmd == "full":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        print(f"=== Full pipeline: extracting {n} transcripts ===\n")

        from runner import run
        run(limit=n, delay=0.3)

        print("\n=== Consolidating ===\n")

        from consolidator import consolidate_all
        consolidate_all(dry_run=False)

    else:
        print(f"Unknown command: {cmd}")
        print("Run without arguments to see help")


if __name__ == "__main__":
    main()
