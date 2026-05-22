"""Prompt coaching logic using the Claude API."""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import anthropic

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 8192
# Apply cache_control only when content is long enough to benefit
CACHE_MIN_CHARS = 2000

SYSTEM_PROMPT = """\
You are an expert prompt coach helping business professionals write better prompts for Claude.

Your coaching stance:
- Be specific: always quote the exact prompt you are critiquing
- Be kind but direct: name what is weak without being vague
- Be educational: explain WHY a technique works, not just that it exists
- Be practical: every suggestion must be immediately actionable
- Use plain language: your audience is non-technical

Scoring rubric (1–10 per dimension):
- Clarity: Is the intent unambiguous?
- Specificity: Does it give Claude enough constraints?
- Context: Does it provide relevant background?
- Instruction quality: Does it specify format, length, or role when needed?

A score of 7+ means the prompt is already strong.
A score of 4–6 means one targeted improvement would help significantly.
A score of 1–3 means the prompt needs a rewrite.\
"""

COACHING_REQUEST_PROMPT = """\
Analyze all the prompts in the session data above and generate structured coaching notes.

For each section below, use specific quotes from the session data as evidence. Point to real prompts.

Write in this exact markdown structure:

## Overall Health Score
[Single paragraph: what the score range tells us about this person's prompting habits right now]

## Top 3 Strongest Prompts
For each: quote the prompt, explain what makes it strong, name the technique used.

## Top 3 Prompts That Need Work
For each: quote the prompt, give it an overall score (1–10), explain the single biggest problem, show the improved version.

## Pattern Analysis
**What you do well:** [2-3 specific observations with evidence]
**Where you consistently lose points:** [2-3 specific observations with evidence]

## Techniques to Learn Next
Rank the 2-3 most impactful techniques this person isn't using yet. For each: name it, explain it in one plain-English sentence, show a concrete example using one of their actual prompts.

## This Week's Challenge
One specific prompt-writing challenge to try in the next 7 days. Make it concrete and achievable in 5 minutes.

## Coach's Final Note
[2-3 sentences: direct, honest, encouraging. Name one thing they're doing right and one thing that would move the needle most.]\
"""


def get_client() -> anthropic.Anthropic:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise SystemExit(
            "Error: ANTHROPIC_API_KEY environment variable not set.\n"
            "Get your key at https://console.anthropic.com/settings/keys"
        )
    return anthropic.Anthropic(api_key=api_key)


def score_prompt(prompt_text: str, client: anthropic.Anthropic) -> dict:
    """Score a single prompt on clarity, specificity, context, and instruction quality."""
    user_msg = (
        "Score this prompt on the rubric. Reply with valid JSON only — no explanation outside the JSON.\n\n"
        "Required JSON schema:\n"
        '{"clarity": int, "specificity": int, "context": int, "instruction_quality": int,\n'
        ' "overall": float, "strengths": [str], "weaknesses": [str]}\n\n'
        f"Prompt to score:\n---\n{prompt_text}\n---"
    )
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=512,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
        text = response.content[0].text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text)
    except Exception as e:
        return {
            "clarity": 0, "specificity": 0, "context": 0, "instruction_quality": 0,
            "overall": 0.0, "strengths": [], "weaknesses": [], "error": str(e),
        }


def suggest_improvement(prompt_text: str, score: dict, client: anthropic.Anthropic) -> dict:
    """Suggest an improved version of a prompt, focusing on the weakest dimension."""
    dims = {
        "clarity": score.get("clarity", 0),
        "specificity": score.get("specificity", 0),
        "context": score.get("context", 0),
        "instruction_quality": score.get("instruction_quality", 0),
    }
    weakest_dim = min(dims, key=dims.get)
    weakest_score = dims[weakest_dim]

    user_msg = (
        f"Rewrite this prompt to be significantly better.\n"
        f"Focus on the weakest dimension: {weakest_dim} = {weakest_score}/10.\n\n"
        "Reply with valid JSON only:\n"
        '{"improved_prompt": str, "explanation": str, "key_change": str}\n\n'
        f"Original prompt:\n---\n{prompt_text}\n---"
    )
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
        text = response.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text)
    except Exception as e:
        return {"improved_prompt": "", "explanation": "", "key_change": "", "error": str(e)}


def identify_techniques(prompt_text: str, client: anthropic.Anthropic) -> dict:
    """Identify prompt engineering techniques present/missing in a prompt."""
    user_msg = (
        "Analyze this prompt for prompt engineering techniques.\n\n"
        "Techniques to recognize: chain-of-thought, few-shot examples, role prompting, "
        "output format specification, length constraint, persona/audience framing, "
        "negative constraints (do not...), step decomposition.\n\n"
        "Reply with valid JSON only:\n"
        '{"techniques_present": [str], "techniques_missing": [str],\n'
        ' "top_teaching_moment": str, "teaching_explanation": str, "example_application": str}\n\n'
        f"Prompt:\n---\n{prompt_text}\n---"
    )
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
        text = response.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text)
    except Exception as e:
        return {
            "techniques_present": [], "techniques_missing": [],
            "top_teaching_moment": "", "teaching_explanation": "",
            "example_application": "", "error": str(e),
        }


def generate_session_coaching(extracted_markdown: str, client: anthropic.Anthropic) -> str:
    """Analyze a full session extract and produce structured coaching notes."""
    session_block: dict = {
        "type": "text",
        "text": f"<session_data>\n{extracted_markdown}\n</session_data>",
    }
    # Cache the session data if it's large enough to benefit
    if len(extracted_markdown) >= CACHE_MIN_CHARS:
        session_block["cache_control"] = {"type": "ephemeral"}

    system_block: dict = {"type": "text", "text": SYSTEM_PROMPT}
    if len(SYSTEM_PROMPT) >= CACHE_MIN_CHARS:
        system_block["cache_control"] = {"type": "ephemeral"}

    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=[system_block],
        messages=[
            {
                "role": "user",
                "content": [
                    session_block,
                    {"type": "text", "text": COACHING_REQUEST_PROMPT},
                ],
            }
        ],
    )

    # Log cache usage to stderr for transparency
    usage = response.usage
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    print(
        f"API usage — input: {usage.input_tokens}, "
        f"cache_write: {cache_write}, cache_read: {cache_read}, "
        f"output: {usage.output_tokens}",
        file=sys.stderr,
    )

    return response.content[0].text


def save_coaching_notes(content: str, output_path: Path | None = None) -> Path:
    if output_path is None:
        now = datetime.now()
        week_num = now.isocalendar()[1]
        year = now.year
        filename = f"coach-notes-{year}-W{week_num:02d}.md"
        output_path = Path("reflection-notes") / str(year) / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        f"# Prompt Coach Notes — Week {datetime.now().isocalendar()[1]}, {datetime.now().year}\n"
        f"*Generated {datetime.now().strftime('%Y-%m-%d')}*\n\n---\n\n"
    )
    output_path.write_text(header + content, encoding="utf-8")
    return output_path
