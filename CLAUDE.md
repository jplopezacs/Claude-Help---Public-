# Prompt Coach & Tutor

A prompt coaching system that reads your real Claude Code sessions and teaches you to write better prompts, using Claude to analyze Claude.

## Architecture

Three-file pipeline:

1. **`scripts/extract_sessions.py`** — walks `~/.claude/projects/*.jsonl`, extracts user prompts from the last N days, outputs markdown grouped by date
2. **`coach_engine.py`** — Claude API coaching logic: `score_prompt()`, `suggest_improvement()`, `identify_techniques()`, `generate_session_coaching()`. Uses prompt caching on large session data.
3. **`run_coach.py`** — CLI entry point that wires extract → analyze → save

## Usage

```bash
# Via Claude Code slash command (recommended)
/prompt-coach

# Standalone
python3 run_coach.py --days 14

# Extract only (no API call)
python3 scripts/extract_sessions.py --days 7
```

## Requirements

- `ANTHROPIC_API_KEY` must be set in the environment
- Output is saved to `reflection-notes/YYYY/coach-notes-YYYY-WNN.md`
- Slash command: `.claude/commands/prompt-coach.md`
