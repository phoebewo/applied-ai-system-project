"""
AI Reliability Evaluation Script
---------------------------------
Validates that the care plan generator produces structurally correct,
in-range output across several species. Run manually (requires API key):

    python tests/test_ai_reliability.py

Exit code 0 = all cases passed. Exit code 1 = one or more failures.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from ai_advisor import generate_care_plan

VALID_FREQUENCIES = {"daily", "weekly", "as-needed"}
VALID_PRIORITIES = {"low", "medium", "high"}
REQUIRED_KEYS = {"description", "duration_minutes", "frequency", "priority"}

# (pet_name, species) pairs to test
TEST_CASES = [
    ("Mochi", "dog"),
    ("Luna", "cat"),
    ("Pip", "rabbit"),
    ("Kiwi", "bird"),
]


def validate_task(task: dict) -> list[str]:
    """Return a list of validation error strings, empty if the task is valid."""
    errors = []
    missing = REQUIRED_KEYS - task.keys()
    if missing:
        errors.append(f"missing keys: {missing}")
    if "duration_minutes" in task:
        d = task["duration_minutes"]
        if not isinstance(d, int) or not (5 <= d <= 120):
            errors.append(f"duration_minutes out of range: {d!r}")
    if "frequency" in task and task["frequency"] not in VALID_FREQUENCIES:
        errors.append(f"invalid frequency: {task['frequency']!r}")
    if "priority" in task and task["priority"] not in VALID_PRIORITIES:
        errors.append(f"invalid priority: {task['priority']!r}")
    if "description" in task and not isinstance(task["description"], str):
        errors.append("description is not a string")
    return errors


def run() -> bool:
    passed = 0
    failed = 0
    total_tasks = 0
    valid_tasks = 0

    for pet_name, species in TEST_CASES:
        print(f"  Testing: {pet_name} ({species})")
        try:
            tasks = generate_care_plan(pet_name, species)

            if not tasks:
                print(f"    FAIL — empty response")
                failed += 1
                continue

            case_errors = []
            for i, task in enumerate(tasks):
                total_tasks += 1
                errs = validate_task(task)
                if errs:
                    case_errors.extend([f"task {i + 1}: {e}" for e in errs])
                else:
                    valid_tasks += 1

            if case_errors:
                print(f"    FAIL — {len(case_errors)} validation error(s):")
                for e in case_errors:
                    print(f"      {e}")
                failed += 1
            else:
                print(f"    PASS — {len(tasks)} tasks, all fields valid")
                passed += 1

        except Exception as exc:
            print(f"    FAIL — exception: {exc}")
            failed += 1

    total = passed + failed
    print()
    print("=" * 45)
    print(f"Test cases : {passed}/{total} passed")
    print(f"Task fields: {valid_tasks}/{total_tasks} passed schema validation")
    print("=" * 45)

    return failed == 0


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY is not set.")
        sys.exit(1)

    print("PawPal+ AI Reliability Evaluation")
    print("=" * 45)
    success = run()
    sys.exit(0 if success else 1)
