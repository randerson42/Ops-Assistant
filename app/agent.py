import os
import json
from anthropic import AsyncAnthropic

client = AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))

MODEL = "claude-sonnet-4-6"


async def parse_email_content(
    from_address: str, subject: str, body: str, commitments: list[dict]
) -> dict:
    if not client.api_key:
        return _mock_email_parse(subject, body, commitments)

    prompt = f"""You are an operations assistant. An email has arrived and you need to match it to an existing commitment and extract the status update.

Here are the current commitments:
{json.dumps(commitments, indent=2)}

Email from: {from_address}
Subject: {subject}
Body:
{body}

Respond with JSON only:
{{
  "commitment_id": <id of the matched commitment or null if no match>,
  "parsed_update": "<concise summary of the status update from the email>",
  "reason": "<if no match, explain why>"
}}"""

    response = await client.messages.create(
        model=MODEL,
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.content[0].text
    # Extract JSON from response
    try:
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text.strip())
    except json.JSONDecodeError:
        return {"commitment_id": None, "reason": "Failed to parse AI response", "parsed_update": body}


async def generate_weekly_summary(team_data: list[dict]) -> str:
    if not client.api_key:
        return _mock_summary(team_data)

    prompt = f"""You are an operations assistant for LightWork AI, a startup with ~20-30 people. Generate a concise weekly operations summary for the Founder's Associate.

Current data across all teams:
{json.dumps(team_data, indent=2)}

Write a professional weekly summary that:
1. Opens with a one-line overall health assessment
2. Lists each team with their key highlights (completed items, risks, misses)
3. Ends with a "Needs Attention" section for anything at risk or missed

Use clear, direct language. Keep it scannable. Use markdown formatting."""

    response = await client.messages.create(
        model=MODEL,
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


async def generate_alerts(commitments_data: list[dict]) -> str:
    if not client.api_key:
        return "Configure ANTHROPIC_API_KEY for AI-powered alerts."

    prompt = f"""You are an operations assistant. Based on the following commitment data, generate proactive alerts for items that need attention.

{json.dumps(commitments_data, indent=2)}

For each item needing attention, provide:
- What the risk is
- Suggested action

Be concise and actionable."""

    response = await client.messages.create(
        model=MODEL,
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def _mock_email_parse(subject: str, body: str, commitments: list[dict]) -> dict:
    """Fallback when no API key is set — simple keyword matching."""
    subject_lower = subject.lower()
    body_lower = body.lower()
    for c in commitments:
        title_words = c["title"].lower().split()
        if any(w in subject_lower or w in body_lower for w in title_words if len(w) > 3):
            return {
                "commitment_id": c["id"],
                "parsed_update": body[:500],
                "reason": None,
            }
    return {
        "commitment_id": None,
        "parsed_update": body[:500],
        "reason": "No matching commitment found (AI matching unavailable — set ANTHROPIC_API_KEY)",
    }


def _mock_summary(team_data: list[dict]) -> str:
    """Fallback when no API key is set."""
    lines = ["# Weekly Operations Summary\n"]
    lines.append("*AI-powered summaries require ANTHROPIC_API_KEY to be configured.*\n")
    for team in team_data:
        lines.append(f"## {team['team']}")
        if not team["commitments"]:
            lines.append("No commitments tracked.\n")
            continue
        for c in team["commitments"]:
            status_icon = {"on_track": "🟢", "at_risk": "🟡", "missed": "🔴", "completed": "✅"}.get(c["status"], "⚪")
            lines.append(f"- {status_icon} **{c['title']}** — {c['status'].replace('_', ' ')} (deadline: {c['deadline']})")
        lines.append("")
    return "\n".join(lines)
