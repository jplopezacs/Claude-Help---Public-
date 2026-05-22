"""Extract user prompts from Claude Code session files (~/.claude/projects/)."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path


def get_projects_root() -> Path:
    root = Path.home() / ".claude" / "projects"
    if not root.exists():
        print(
            f"Error: {root} does not exist.\n"
            "Make sure you have used Claude Code at least once.",
            file=sys.stderr,
        )
        sys.exit(1)
    return root


def decode_project_name(dir_name: str, cwd: str | None) -> str:
    if cwd:
        name = Path(cwd).name
    else:
        name = dir_name
    # Convert URL-encoded or path-encoded names to readable form
    name = name.replace("---", " - ").replace("-", " ").strip()
    return name if name else dir_name


def is_direct_prompt(record: dict) -> bool:
    if record.get("type") != "user":
        return False
    msg = record.get("message", {})
    if msg.get("role") != "user":
        return False
    content = msg.get("content", "")
    if isinstance(content, str):
        return bool(content.strip())
    if isinstance(content, list):
        return any(
            block.get("type") == "text" and block.get("text", "").strip()
            for block in content
        )
    return False


def extract_prompt_text(record: dict) -> str:
    content = record["message"]["content"]
    if isinstance(content, str):
        return content.strip()
    parts = [
        block["text"].strip()
        for block in content
        if block.get("type") == "text" and block.get("text", "").strip()
    ]
    return "\n".join(parts)


def walk_sessions(projects_root: Path, since: datetime) -> list[dict]:
    prompts = []
    for project_dir in projects_root.iterdir():
        if not project_dir.is_dir():
            continue
        for jsonl_file in project_dir.glob("*.jsonl"):
            session_id = jsonl_file.stem
            try:
                lines = jsonl_file.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not is_direct_prompt(record):
                    continue
                ts_raw = record.get("timestamp")
                if not ts_raw:
                    continue
                try:
                    ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if ts < since:
                    continue
                cwd = record.get("cwd")
                prompts.append(
                    {
                        "timestamp": ts,
                        "project": decode_project_name(project_dir.name, cwd),
                        "text": extract_prompt_text(record),
                        "session_id": session_id,
                    }
                )
    prompts.sort(key=lambda p: p["timestamp"])
    return prompts


def render_markdown(prompts: list[dict], days: int) -> str:
    if not prompts:
        return f"# Session Extract — Last {days} days\n\nNo prompts found.\n"

    by_date: dict[str, list[dict]] = {}
    for p in prompts:
        date_key = p["timestamp"].astimezone().strftime("%Y-%m-%d")
        by_date.setdefault(date_key, []).append(p)

    lines = [
        f"# Session Extract — Last {days} days",
        f"Total prompts: {len(prompts)}",
        f"Days active: {len(by_date)}",
        "",
    ]
    for date_key in sorted(by_date):
        lines.append(f"## {date_key}")
        for p in by_date[date_key]:
            time_str = p["timestamp"].astimezone().strftime("%H:%M")
            lines.append(f"**{time_str}** ({p['project']})")
            lines.append(f"> {p['text']}")
            lines.append("")
    return "\n".join(lines)


def render_json(prompts: list[dict]) -> str:
    serializable = [
        {
            "timestamp": p["timestamp"].isoformat(),
            "project": p["project"],
            "text": p["text"],
            "session_id": p["session_id"],
        }
        for p in prompts
    ]
    return json.dumps(serializable, indent=2, ensure_ascii=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Claude Code session prompts")
    parser.add_argument("--days", type=int, default=14, help="Days to look back (default: 14)")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--output", default="-", help="Output file path, or - for stdout")
    args = parser.parse_args()

    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    projects_root = get_projects_root()
    prompts = walk_sessions(projects_root, since)

    print(
        f"Extracted {len(prompts)} prompts from last {args.days} days",
        file=sys.stderr,
    )

    output = render_markdown(prompts, args.days) if args.format == "markdown" else render_json(prompts)

    if args.output == "-":
        print(output)
    else:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Saved to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
