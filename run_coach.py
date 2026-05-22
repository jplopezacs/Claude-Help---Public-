"""Standalone CLI entry point — runs the full prompt coaching pipeline."""

import argparse
import subprocess
import sys
from pathlib import Path

from coach_engine import get_client, generate_session_coaching, save_coaching_notes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the prompt coaching pipeline")
    parser.add_argument("--days", type=int, default=14, help="Days to look back (default: 14)")
    parser.add_argument("--output", type=Path, default=None, help="Output file path")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Extract only — do not call the Claude API",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # Step 1: Extract session data
    print(f"Extracting prompts from last {args.days} days...", file=sys.stderr)
    result = subprocess.run(
        [
            sys.executable,
            "scripts/extract_sessions.py",
            "--days", str(args.days),
            "--format", "markdown",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        sys.exit(result.returncode)

    # Forward extraction stderr (summary line)
    if result.stderr:
        print(result.stderr.strip(), file=sys.stderr)

    extracted = result.stdout

    if args.dry_run:
        print(extracted)
        return

    if "No prompts found" in extracted:
        print("No prompts found in the given time range. Nothing to coach.", file=sys.stderr)
        sys.exit(0)

    # Step 2: Analyze with Claude
    print("Analyzing with Claude...", file=sys.stderr)
    client = get_client()
    notes = generate_session_coaching(extracted, client)

    # Step 3: Save and report
    output_path = save_coaching_notes(notes, args.output)
    print(f"Coach notes saved to: {output_path}", file=sys.stderr)
    print(notes)


if __name__ == "__main__":
    main()
