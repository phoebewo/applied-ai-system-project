from datetime import date, timedelta

import pytest

from pawpal_system import Owner, Pet, Scheduler, Task


def test_mark_complete_changes_status():
    task = Task(description="Morning walk", duration_minutes=30, frequency="daily", priority="high")
    assert task.completed is False
    task.mark_complete()
    assert task.completed is True


def test_add_task_increases_pet_task_count():
    pet = Pet(name="Mochi", species="dog")
    assert len(pet.tasks) == 0
    pet.add_task(Task(description="Feeding", duration_minutes=10, frequency="daily", priority="high"))
    assert len(pet.tasks) == 1


def test_scheduler_respects_time_budget():
    owner = Owner(name="Test")
    pet = Pet(name="A", species="dog")
    pet.add_task(Task(description="Walk", duration_minutes=40, frequency="daily", priority="high"))
    pet.add_task(Task(description="Play", duration_minutes=40, frequency="daily", priority="medium"))
    owner.add_pet(pet)
    scheduler = Scheduler(owner=owner, available_minutes=60)
    scheduler.generate()
    assert sum(t.duration_minutes for t in scheduler.scheduled) <= 60


def test_scheduler_prioritises_high_over_low():
    owner = Owner(name="Test")
    pet = Pet(name="B", species="cat")
    pet.add_task(Task(description="Low task", duration_minutes=10, frequency="daily", priority="low"))
    pet.add_task(Task(description="High task", duration_minutes=10, frequency="daily", priority="high"))
    owner.add_pet(pet)
    scheduler = Scheduler(owner=owner, available_minutes=20)
    scheduler.generate()
    assert scheduler.scheduled[0].priority == "high"


def test_detect_conflicts_finds_same_time_slot():
    owner = Owner(name="Test")
    pet = Pet(name="C", species="dog")
    pet.add_task(Task(description="Walk", duration_minutes=30, frequency="daily", priority="high", time="08:00"))
    pet.add_task(Task(description="Feed", duration_minutes=10, frequency="daily", priority="high", time="08:00"))
    owner.add_pet(pet)
    scheduler = Scheduler(owner=owner, available_minutes=120)
    conflicts = scheduler.detect_conflicts(owner.get_all_tasks())
    assert len(conflicts) == 1
    assert "08:00" in conflicts[0]


def test_filter_tasks_by_pet_name():
    owner = Owner(name="Test")
    mochi = Pet(name="Mochi", species="dog")
    luna = Pet(name="Luna", species="cat")
    mochi.add_task(Task(description="Walk", duration_minutes=30, frequency="daily", priority="high"))
    luna.add_task(Task(description="Feed", duration_minutes=10, frequency="daily", priority="high"))
    owner.add_pet(mochi)
    owner.add_pet(luna)
    scheduler = Scheduler(owner=owner, available_minutes=120)
    mochi_tasks = scheduler.filter_tasks(owner.get_all_tasks(), pet_name="Mochi")
    assert len(mochi_tasks) == 1
    assert mochi_tasks[0].pet_name == "Mochi"


def test_next_occurrence_sets_correct_due_date():
    task = Task(description="Walk", duration_minutes=30, frequency="daily", priority="high")
    next_task = task.next_occurrence()
    assert next_task is not None
    assert next_task.due_date == date.today() + timedelta(days=1)


def test_as_needed_task_has_no_recurrence():
    task = Task(description="Grooming", duration_minutes=20, frequency="as-needed", priority="low")
    assert task.next_occurrence() is None
