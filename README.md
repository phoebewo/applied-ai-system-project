# PawPal+

PawPal+ is a pet care scheduling assistant that combines a rule-based scheduler with two AI-powered features: a care plan generator that suggests species-appropriate tasks when a pet is added, and a health advisor chatbox that answers questions using the owner's live schedule as context.

## Demo

[![Watch the demo](https://cdn.loom.com/sessions/thumbnails/a370a573f26e4cf29efa6381a1aaaba5-with-play.gif)](https://www.loom.com/share/a370a573f26e4cf29efa6381a1aaaba5)

---

## Original Project (Modules 1–3)

PawPal+ was originally developed as a rule-based scheduling system across Modules 1–3. The core goal was to help pet owners manage care tasks by registering pets, logging tasks with priorities and durations, and generating a daily plan within a given time budget. Beyond the base scheduler, four algorithmic features were implemented: chronological sorting, multi-field filtering by pet and completion status, recurring task logic using `timedelta`, and time-slot conflict detection.

---

## Title and Summary

Staying consistent with pet care is a genuine organisational challenge, particularly for owners with multiple animals. PawPal+ addresses two friction points: getting started with a care routine, and knowing what to do when something seems off with a pet. The AI care plan generator removes the blank-slate problem by producing a sensible task list from just a species name. The health advisor answers open-ended questions grounded in the owner's actual schedule, rather than returning generic advice.

---

## Architecture Overview

> Full reflection on AI collaboration, biases, and testing: [model_card.md](model_card.md)

```mermaid
flowchart TD

    User(["👤 Owner (Human)"])

    subgraph INPUT ["INPUT"]
        PetData["Pet name & species"]
        TaskData["Task details"]
        HealthQ["Health question"]
    end

    subgraph ADVISOR ["AI ADVISOR  —  ai_advisor.py"]
        Retriever["📥 RAG Retriever\nbuild_pet_context()\nlive pet & task data"]
        Agent["🤖 Care Plan Agent\ngenerate_care_plan()\nagentic task generation"]
        HealthAdvisor["💬 Health Advisor\nhealth_advisor_reply()\nRAG-grounded chat"]
    end

    Claude[("☁️ Claude Haiku\nAnthropic API")]

    subgraph CORE ["CORE SYSTEM  —  pawpal_system.py"]
        Store["Owner / Pet / Task Store"]
        Scheduler["Scheduler\nfilter → sort by priority → fit to time budget"]
    end

    subgraph OUTPUT ["OUTPUT"]
        Schedule["📋 Daily Schedule\n+ conflict warnings"]
        AITasks["✅ AI-suggested Tasks\n(added to pet)"]
        Advice["🩺 Health Advice\n+ vet disclaimer guardrail"]
    end

    subgraph RELIABILITY ["RELIABILITY"]
        Logger["📝 pawpal.log\nAPI calls, errors, events"]
        Tests["🧪 pytest\nUnit Tests\ntests/test_pawpal.py"]
    end

    User -->|enters| PetData & TaskData & HealthQ
    PetData & TaskData -->|stored| Store
    Store --> Scheduler --> Schedule
    PetData -->|species| Agent
    Store -->|retrieved context| Retriever
    HealthQ --> Retriever
    Retriever -->|enriched prompt| HealthAdvisor --> Claude
    Agent --> Claude
    Claude -->|JSON task list| AITasks -->|injected into| Store
    Claude -->|advice text| Advice
    Schedule --> User
    AITasks --> User
    Advice --> User
    User -. "reviews &\naccepts AI tasks" .-> AITasks
    User -. "consults vet\nfor serious issues" .-> Advice
    ADVISOR -->|logs all calls & errors| Logger
    CORE -->|logs schedule events| Logger
    Tests -. "validates core\nbusiness logic" .-> CORE
```

The system is organised into three layers:

**Core** (`pawpal_system.py`) — the data model and scheduling engine. This layer is fully deterministic and handles all filtering, sorting, priority ranking, conflict detection, and recurrence logic. The AI components do not interact with this layer directly.

**AI Advisor** (`ai_advisor.py`) — two integrations with Claude Haiku:
- *Care Plan Agent*: given a pet name and species, Claude returns a structured JSON task list. Those tasks are parsed and written directly into the pet's task store, so they immediately appear in the scheduler.
- *Health Advisor*: before each reply, `build_pet_context()` retrieves the owner's current pets and tasks and passes them to Claude as part of the system prompt. This is the RAG component — answers are always grounded in the owner's real data.

**UI** (`app.py`) — a Streamlit frontend that connects the two layers, logs all events and errors to `pawpal.log`, and appends a veterinary disclaimer to all health responses.

Prompt caching (`cache_control: ephemeral`) is applied to the health advisor's system prompt, reducing redundant tokenisation across multiple questions in the same session.

---

## Setup Instructions

**Requirements:** Python 3.11 or higher, an [Anthropic API key](https://console.anthropic.com/)

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd applied-ai-system-final

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set your Anthropic API key
export ANTHROPIC_API_KEY=your_key_here   # Windows: set ANTHROPIC_API_KEY=your_key_here

# 5. Run the app
streamlit run app.py
```

The app will open at `http://localhost:8501`.

**Optional — run the demo script without the UI:**
```bash
python main.py
```

**Optional — run the test suite:**
```bash
pytest tests/
```

---

## Sample Interactions

### 1. AI Care Plan — dog

An owner adds a pet named Mochi (species: dog) and clicks "Generate AI Care Plan." Claude returns a task list, which is automatically added to Mochi's schedule:

| Task | Duration | Frequency | Priority |
|---|---|---|---|
| Morning walk | 30 min | daily | high |
| Feeding | 10 min | daily | high |
| Fresh water | 5 min | daily | high |
| Brushing | 20 min | weekly | medium |
| Enrichment play | 15 min | daily | medium |
| Vet checkup | 60 min | as-needed | low |

These tasks are written into the data store and immediately available to the scheduler.

---

### 2. Health Advisor — symptom question

**Input:** `Mochi has been scratching a lot lately. Is this normal?`

**Response:**
> Frequent scratching in dogs is often caused by environmental or food allergies, dry skin, or fleas. Since Mochi has a weekly brushing session scheduled, that would be a good opportunity to check the coat for redness, flaking, or signs of fleas. If the scratching continues beyond a week or you notice hair loss, a vet visit is advisable to rule out a dermatological condition.

---

### 3. Health Advisor — schedule question with context

**Input:** `Is 30 minutes of walking enough for Mochi each day?`

**Response:**
> For most dogs, 30 minutes of daily walking provides a reasonable baseline of exercise. Based on Mochi's current plan, the morning walk covers that minimum — though higher-energy breeds may benefit from a second shorter session in the evening. A vet or certified trainer can give more specific guidance based on Mochi's breed and age.

The advisor references Mochi's existing morning walk because the full task list is passed as retrieved context before each response.

---

### 4. Conflict detection + schedule output

Mochi has "Grooming" and "Feeding" both assigned to `08:00`.

```
WARNING: Conflict at 08:00 — 2 tasks overlap: Mochi: Grooming, Mochi: Feeding
```

Schedule generated (60 minutes available, minimum priority: low):
```
Daily plan for Jordan:
  1. Morning walk — 30 min [high, daily]
  2. Feeding — 10 min [high, daily]
  3. Enrichment play — 15 min [medium, daily]

Total: 55 / 60 min

Skipped (over budget):
  • Grooming (20 min)
```

---

## Design Decisions

**Claude Haiku over Sonnet** — Both AI features involve relatively constrained tasks: structured JSON generation and short conversational replies. Haiku handles these reliably and is significantly cheaper for a project that may be run and demoed many times. A production version of the health advisor would likely benefit from Sonnet's stronger reasoning.

**RAG over fine-tuning** — Pet and task data changes every session. Fine-tuning encodes knowledge into model weights at training time, which cannot reflect a user's current state. Retrieving live context via `build_pet_context()` before each call is simpler to maintain and more accurate for this use case.

**Tasks injected directly into the data store** — Rather than displaying Claude's suggestions alongside the scheduler, the generated tasks are written into the `Pet` object. This means they are processed by the scheduler, conflict detector, and filters in exactly the same way as manually entered tasks. The AI output becomes part of the system rather than an annotation on top of it.

**Defensive JSON parsing** — The care plan prompt requests raw JSON, but Claude occasionally returns output wrapped in markdown code fences. The parser strips these before calling `json.loads()`. A more robust solution would use Claude's tool-use API to enforce a schema at the model level, which is a natural next step.

**Exact time-slot conflict detection** — `detect_conflicts()` flags tasks only when they share the exact same `"HH:MM"` value. It will not catch a 30-minute task at 07:00 overlapping a task at 07:15. Duration-aware overlap detection would require comparing every task's start and end time against every other, which is an O(n²) operation. For a small personal scheduler, the simpler approach catches the most common mistakes without unnecessary complexity.

---

## Testing Summary

**Unit tests — 8/8 passed** (`pytest tests/test_pawpal.py`)

The test suite covers the full scheduling pipeline:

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

**AI reliability evaluation** (`python tests/test_ai_reliability.py`)

A separate script tests `generate_care_plan()` across four species (dog, cat, rabbit, bird). Each response is validated against a schema: required keys present, `duration_minutes` between 5 and 120, `frequency` and `priority` from the allowed value sets. On a sample run, 4/4 test cases passed with all task fields valid.

**Logging** — all API calls, generated task counts, scheduling events, and errors are written to `pawpal.log`. This provides a persistent record of what the AI produced and whether anything failed at runtime.

One notable issue during development: Claude occasionally returned JSON wrapped in markdown code fences despite explicit instructions not to. The parser now strips those defensively before calling `json.loads()`. This reinforced that LLM output needs structural validation even when the prompt is precise.

---

## Responsible AI

**Limitations and biases**

The care plan generator receives only a species name, so it cannot account for breed, age, or pre-existing health conditions. A senior Labrador and a young Border Collie receive the same "dog" plan despite having meaningfully different needs. The underlying advice also reflects whatever patterns exist in Claude's training data, which likely skews toward common Western pet care practices. Less common animals or culturally specific care routines may be handled less accurately.

The health advisor has no memory between sessions. Every conversation starts from scratch, so it cannot notice patterns over time — for example, that a pet has been lethargic for a week — unless the owner explicitly describes them. It also cannot verify whether the task data it receives is accurate; if the owner's schedule is incomplete, the grounded advice will be grounded in an incomplete picture.

**Potential misuse**

The most foreseeable risk is an owner treating the health advisor as a diagnostic tool for a genuinely sick animal, delaying a vet visit as a result. The system addresses this with a standing disclaimer on every health response, but a disclaimer alone does not prevent someone from ignoring it. A stronger safeguard would be keyword detection on the input — if a message contains terms suggesting urgency (e.g., "not breathing", "seizure", "blood"), the system could skip the advisory response entirely and display emergency contact information instead. That is not currently implemented and would be a clear priority for a production version.

The care plan is framed as a starter suggestion, but if an owner takes it as authoritative without adjustment, tasks may not suit their specific animal. Labelling generated tasks visually as "AI-suggested" in the UI — rather than making them indistinguishable from manually entered tasks — would help set the right expectations.

**What surprised me during reliability testing**

The schema validation passed consistently across all four species, which was reassuring. What was less expected was the variability in task granularity: the dog and cat plans were detailed and species-specific, while the rabbit and bird plans occasionally returned broader, less precise tasks (e.g., "provide food" rather than "morning feeding"). The structure was always valid, but the quality of the content was uneven. This suggests that reliability evaluation should measure content usefulness, not just structural correctness — something a schema check alone cannot capture.

The other surprise was how sensitive the output was to minor prompt wording changes. Asking for "5–6 tasks" versus "around 5 tasks" produced noticeably different response lengths. That kind of sensitivity is worth documenting because it means the system's behaviour is partly a function of the exact prompt, not just the model.

**AI collaboration**

Throughout this project, GitHub Copilot was used for code suggestions during implementation, and Claude Code was used for broader design and structural decisions.

One genuinely helpful suggestion came during the implementation of `detect_conflicts()`. Copilot suggested using `defaultdict(list)` to group tasks by time slot before checking for duplicates, which was cleaner than the manual dictionary approach I had started. It reduced the method to a straightforward two-pass loop and made the intent clearer.

One suggestion that was not accepted came from the same method: after the working implementation was in place, Copilot proposed refactoring the loop into a nested list comprehension. It was syntactically valid, but compressing two distinct logical steps — grouping and formatting — into a single expression made the code harder to read and debug. The readability cost was not worth the brevity, so the explicit loop was kept. That moment was a useful reminder that an AI suggestion being correct does not make it the right choice.

---

## Reflection

The most important thing this project clarified for me is that AI is most valuable at the boundaries of a system, not at its centre. The scheduling logic — priority ranking, time budgeting, recurrence, conflict detection — is deterministic and benefits from being implemented in code. Claude belongs where the problem is inherently open-ended: generating a plausible care routine from a species name, or interpreting a vague health concern in the context of a specific pet's schedule.

The RAG pattern made this concrete. Without passing the owner's live data into the prompt, the health advisor would produce advice no different from a general web search. The specificity that makes the responses useful comes entirely from the retrieved context — which means the retrieval step is as important as the model itself.

The most difficult judgment call was resisting the urge to let Claude do more. Early experiments with Claude-generated schedules produced outputs that ignored the time budget and hallucinated tasks. Reverting to the deterministic scheduler and reserving Claude for language-oriented tasks made the system more reliable and considerably easier to debug. That is probably the most transferable lesson from this project: knowing where not to apply AI is just as important as knowing where to apply it.
