import json
import logging
import os
from typing import Optional

import anthropic

from pawpal_system import Owner

logger = logging.getLogger(__name__)

_client: Optional[anthropic.Anthropic] = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is not set")
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def build_pet_context(owner: Owner) -> str:
    """Build a text summary of all pets and their tasks for RAG context."""
    if not owner.pets:
        return "No pets registered yet."
    lines = [f"Owner: {owner.name or 'Unknown'}", ""]
    for pet in owner.pets:
        lines.append(f"Pet: {pet.name} ({pet.species})")
        if pet.tasks:
            for t in pet.tasks:
                status = "completed" if t.completed else "pending"
                lines.append(
                    f"  - {t.description}: {t.duration_minutes} min, "
                    f"{t.frequency}, {t.priority} priority [{status}]"
                )
        else:
            lines.append("  (no tasks yet)")
        lines.append("")
    return "\n".join(lines)


def generate_care_plan(pet_name: str, species: str) -> list[dict]:
    """Ask Claude to generate a species-appropriate starter task list.

    Returns a list of task dicts with keys:
      description, duration_minutes, frequency, priority
    """
    client = _get_client()
    logger.info("Generating care plan: pet=%s species=%s", pet_name, species)

    prompt = (
        f"You are a veterinary care expert. Generate a starter care plan for {pet_name}, a {species}.\n\n"
        "Return ONLY a valid JSON array. Each element must have exactly these keys:\n"
        '- "description": string (short task name)\n'
        '- "duration_minutes": integer between 5 and 120\n'
        '- "frequency": one of "daily", "weekly", "as-needed"\n'
        '- "priority": one of "low", "medium", "high"\n\n'
        f"Generate 5-6 realistic, practical tasks appropriate for a {species}. "
        "No markdown, no extra text — just the JSON array."
    )

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        # Strip markdown code fences if the model adds them
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        tasks = json.loads(raw)
        logger.info("Care plan generated: %d tasks for %s", len(tasks), pet_name)
        return tasks
    except json.JSONDecodeError as exc:
        logger.error("JSON parse error in care plan for %s: %s", pet_name, exc)
        return []
    except anthropic.APIError as exc:
        logger.error("API error generating care plan: %s", exc)
        raise


def health_advisor_reply(messages: list[dict], owner: Owner) -> str:
    """Return Claude's next reply in the health advisor conversation.

    Uses prompt caching on the system prompt, which includes live pet/task
    context retrieved before each call (RAG pattern).

    Args:
        messages: Full conversation history as
                  [{"role": "user"/"assistant", "content": str}, ...]
                  The final entry must be the user's latest message.
        owner:    The Owner whose pet data provides the retrieved context.
    """
    client = _get_client()
    pet_context = build_pet_context(owner)
    logger.info(
        "Health advisor query: owner=%s pets=%d history_len=%d",
        owner.name, len(owner.pets), len(messages),
    )

    system_text = (
        f"You are PawPal+, a warm and knowledgeable pet health advisor.\n\n"
        f"Current care data for {owner.name or 'the owner'}:\n"
        f"{pet_context}\n"
        "Guidelines:\n"
        "- Reference the owner's specific pets and existing tasks when relevant.\n"
        "- Give practical, actionable advice grounded in the care data above.\n"
        "- Always recommend consulting a licensed veterinarian for diagnoses or emergencies.\n"
        "- Keep responses concise (2-4 sentences) unless more detail is clearly needed."
    )

    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            system=[
                {
                    "type": "text",
                    "text": system_text,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=messages,
        )
        reply = response.content[0].text.strip()
        logger.info("Health advisor reply generated successfully")
        return reply
    except anthropic.APIError as exc:
        logger.error("API error in health advisor: %s", exc)
        raise
