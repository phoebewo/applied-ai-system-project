# Model Card — PawPal+ AI Advisor

## Model Details

- **Model used:** Claude Haiku via Anthropic API
- **Features:** Care Plan Agent (structured JSON generation) and Health Advisor (RAG-grounded chat)
- **Prompt caching:** `cache_control: ephemeral` applied to the health advisor system prompt to reduce redundant tokenisation across questions in the same session

---

## Intended Use

PawPal+ is a personal pet care assistant for individual pet owners. The AI features are intended to:

1. **Care Plan Agent** — generate a starter task list from a species name, removing the blank-slate problem when a new pet is added
2. **Health Advisor** — answer open-ended health and care questions grounded in the owner's live schedule (RAG pattern)

The system is not intended for veterinary diagnosis, emergency response, or multi-user clinical environments.

---

## AI Collaboration

GitHub Copilot was used for code suggestions during implementation, and Claude Code was used for broader design and structural decisions.

**Accepted suggestion:** During implementation of `detect_conflicts()`, Copilot suggested using `defaultdict(list)` to group tasks by time slot before checking for duplicates. This was cleaner than a manual dictionary approach and reduced the method to a clear two-pass loop.

**Rejected suggestion:** After the working implementation was complete, Copilot proposed refactoring the same loop into a nested list comprehension. It was syntactically valid but compressed two distinct logical steps — grouping and formatting — into a single expression that was harder to read and debug. The explicit loop was kept. A correct AI suggestion is not always the right choice.

**Key design decision shaped by experimentation:** Early versions used Claude to generate full schedules. These outputs ignored the time budget and hallucinated tasks. Reverting to a deterministic scheduler and reserving Claude for language-oriented tasks (plan generation, health Q&A) made the system significantly more reliable and easier to debug. Knowing where *not* to apply AI turned out to be as important as knowing where to apply it.

---

## Biases and Limitations

**Care plan generator:**
- Receives only a species name — cannot account for breed, age, weight, or pre-existing conditions. A senior Labrador and a young Border Collie receive the same "dog" plan.
- Advice reflects patterns in Claude's training data, which likely skews toward common Western pet care practices. Less common animals or culturally specific routines may be handled less accurately.
- Task granularity was uneven in testing: dog and cat plans were specific and detailed; rabbit and bird plans occasionally returned broader tasks (e.g., "provide food" rather than "morning feeding").

**Health advisor:**
- No memory between sessions — cannot notice patterns over time unless the owner explicitly describes them.
- Cannot verify whether the owner's task data is accurate or complete. Grounded advice is only as good as the context provided.
- Not a diagnostic tool. A veterinary disclaimer is appended to every response, but this does not prevent an owner from ignoring it.

**Prompt sensitivity:**
- Minor wording changes ("5–6 tasks" vs "around 5 tasks") produced noticeably different output lengths. System behaviour is partly a function of exact prompt wording, not just the model.

---

## Testing Results

**Unit tests — 8/8 passed** (`pytest tests/test_pawpal.py`)

| Test | What it verifies |
|---|---|
| `test_mark_complete_changes_status` | `mark_complete()` sets `completed = True` |
| `test_add_task_increases_pet_task_count` | `add_task()` appends to the task list |
| `test_scheduler_respects_time_budget` | scheduled tasks never exceed available minutes |
| `test_scheduler_prioritises_high_over_low` | high-priority tasks are scheduled before low-priority ones |
| `test_detect_conflicts_finds_same_time_slot` | overlapping time slots produce a warning string |
| `test_filter_tasks_by_pet_name` | filtering by name returns only that pet's tasks |
| `test_next_occurrence_sets_correct_due_date` | daily recurrence sets due date to tomorrow |
| `test_as_needed_task_has_no_recurrence` | `as-needed` tasks return `None` from `next_occurrence()` |

**AI reliability evaluation — 4/4 passed** (`python tests/test_ai_reliability.py`)

Each species (dog, cat, rabbit, bird) was tested against a schema: required keys present, `duration_minutes` between 5 and 120, `frequency` and `priority` from the allowed value sets. All cases passed structural validation.

What was unexpected: content quality was uneven. Dog and cat plans were detailed and species-specific; rabbit and bird plans occasionally returned broader, less precise tasks. The structure was always valid, but this highlighted that schema validation alone does not capture content usefulness — a complete evaluation should assess specificity and accuracy, not just format.

**One issue encountered:** Claude occasionally returned JSON wrapped in markdown code fences despite explicit instructions not to. The parser now strips these defensively before calling `json.loads()`. This reinforced that LLM output requires structural validation even when the prompt is precise.

---

## Responsible AI Considerations

**Potential misuse:** The most foreseeable risk is an owner treating the health advisor as a diagnostic tool for a genuinely sick animal, delaying a vet visit. A stronger safeguard would be keyword detection — if a message contains terms suggesting urgency ("not breathing", "seizure", "blood"), the system could skip the advisory response and display emergency contact information instead. This is not currently implemented and would be a clear priority for a production version.

**Transparency:** Generated care plan tasks are added directly to the pet's data store and appear identical to manually entered tasks. Labelling them visually as "AI-suggested" would better set owner expectations.

**Guardrails in place:**
- Veterinary disclaimer appended to every health advisor response
- Logging of all AI calls and outputs to `pawpal.log`
- Defensive JSON parsing to catch malformed model output
