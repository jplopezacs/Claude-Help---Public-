# Prompt Coach & Tutor

A prompt coaching system that reads your actual Claude Code sessions and teaches you to write better prompts, using Claude to analyze Claude.

It extracts the prompts you've already written, scores them, identifies patterns, and gives you specific, actionable coaching — with before/after examples drawn from your real work.

## Prerequisites

- Python 3.9+
- An [Anthropic API key](https://console.anthropic.com/settings/keys)
- Claude Code installed with at least a few sessions in `~/.claude/projects/`

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."
```

## Usage

**Via Claude Code** (recommended — type this in any Claude Code session):
```
/prompt-coach
```

**Standalone CLI:**
```bash
python3 run_coach.py --days 14
```

**Extract only** (no API call, free to run):
```bash
python3 scripts/extract_sessions.py --days 7
```

## How it works

1. **Extract** — `extract_sessions.py` walks `~/.claude/projects/`, reads every `.jsonl` session file, and pulls out your prompts from the last N days. Outputs markdown grouped by date.

2. **Analyze** — `coach_engine.py` sends that markdown to the Claude API using prompt caching (so large session histories don't cost extra on repeat runs). Claude analyzes all your prompts together and produces structured coaching notes.

3. **Save** — Notes are written to `reflection-notes/YYYY/coach-notes-YYYY-WNN.md`.

## Output

Each coaching session produces a markdown report with:

- **Overall health score** — where your prompting stands right now
- **Top 3 strongest prompts** — what you're doing well and why
- **Top 3 prompts that need work** — with scores, critique, and improved versions
- **Pattern analysis** — consistent strengths and weaknesses across all your prompts
- **Techniques to learn next** — ranked by impact, with examples from your actual prompts
- **This week's challenge** — one concrete thing to practice in 5 minutes
- **Coach's final note** — direct, honest, encouraging

## Tips

- Run it after a productive week when you have 20+ prompts to analyze
- Re-run weekly to track improvement over time — accumulated notes in `reflection-notes/` let you see patterns across months
- If a coaching suggestion resonates, try the `/prompt-coach` deep-dive on that specific prompt
