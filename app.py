import logging
import os

import streamlit as st

from ai_advisor import generate_care_plan, health_advisor_reply
from pawpal_system import Owner, Pet, Scheduler, Task

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pawpal.log"),
    ],
)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="centered")
st.title("🐾 PawPal+")

_api_key_set = bool(os.environ.get("ANTHROPIC_API_KEY"))

# --- Session state initialization ---
if "owner" not in st.session_state:
    st.session_state.owner = Owner(name="")
if "pet" not in st.session_state:
    st.session_state.pet = None
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []  # [{"role": ..., "content": ...}, ...]

# --- Owner setup ---
st.subheader("Owner")
owner_name = st.text_input("Owner name", value=st.session_state.owner.name)
if owner_name:
    st.session_state.owner.name = owner_name

# --- Add a pet ---
st.subheader("Add a Pet")
col1, col2 = st.columns(2)
with col1:
    pet_name = st.text_input("Pet name", value="Mochi")
with col2:
    species = st.selectbox("Species", ["dog", "cat", "rabbit", "bird", "other"])

if st.button("Add pet"):
    new_pet = Pet(name=pet_name, species=species)
    st.session_state.owner.add_pet(new_pet)
    st.session_state.pet = new_pet
    logger.info("Pet added: name=%s species=%s", pet_name, species)
    st.success(f"Added {pet_name} the {species}!")

if st.session_state.owner.pets:
    st.caption("Registered pets: " + ", ".join(p.name for p in st.session_state.owner.pets))

st.divider()

# --- AI Care Plan Generator ---
st.subheader("AI Care Plan Generator")
st.caption("Let Claude suggest a starter task list tailored to your pet's species.")

if not _api_key_set:
    st.warning("Set the ANTHROPIC_API_KEY environment variable to enable AI features.")
elif not st.session_state.owner.pets:
    st.info("Add a pet first to generate an AI care plan.")
else:
    plan_pet_names = [p.name for p in st.session_state.owner.pets]
    plan_pet_name = st.selectbox("Generate plan for", plan_pet_names, key="plan_pet")
    plan_pet = next(p for p in st.session_state.owner.pets if p.name == plan_pet_name)

    if st.button("Generate AI Care Plan"):
        with st.spinner(f"Generating care plan for {plan_pet_name}…"):
            try:
                task_dicts = generate_care_plan(plan_pet_name, plan_pet.species)
                if task_dicts:
                    for td in task_dicts:
                        task = Task(
                            description=td["description"],
                            duration_minutes=int(td["duration_minutes"]),
                            frequency=td["frequency"],
                            priority=td["priority"],
                        )
                        plan_pet.add_task(task)
                    logger.info(
                        "AI care plan applied: %d tasks added to %s",
                        len(task_dicts), plan_pet_name,
                    )
                    st.success(f"Added {len(task_dicts)} tasks to {plan_pet_name}'s care plan!")
                else:
                    st.warning("Claude returned an empty plan. Try again.")
            except Exception as exc:
                logger.error("Care plan generation failed: %s", exc)
                st.error(f"Could not generate care plan: {exc}")

st.divider()

# --- Add a task ---
st.subheader("Add a Task")

if not st.session_state.owner.pets:
    st.info("Add a pet first before adding tasks.")
else:
    pet_names = [p.name for p in st.session_state.owner.pets]
    selected_pet_name = st.selectbox("Assign task to", pet_names)
    selected_pet = next(p for p in st.session_state.owner.pets if p.name == selected_pet_name)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        task_desc = st.text_input("Task", value="Morning walk")
    with col2:
        duration = st.number_input("Minutes", min_value=1, max_value=240, value=20)
    with col3:
        frequency = st.selectbox("Frequency", ["daily", "weekly", "as-needed"])
    with col4:
        priority = st.selectbox("Priority", ["low", "medium", "high"], index=2)

    if st.button("Add task"):
        task = Task(
            description=task_desc,
            duration_minutes=int(duration),
            frequency=frequency,
            priority=priority,
        )
        selected_pet.add_task(task)
        logger.info(
            "Task added manually: pet=%s task=%s duration=%d priority=%s",
            selected_pet_name, task_desc, duration, priority,
        )
        st.success(f"Added '{task_desc}' to {selected_pet.name}.")

    pending = selected_pet.get_pending_tasks()
    if pending:
        st.write(f"Tasks for {selected_pet.name}:")
        st.table([
            {"task": t.description, "minutes": t.duration_minutes,
             "frequency": t.frequency, "priority": t.priority}
            for t in pending
        ])
    else:
        st.info(f"No tasks yet for {selected_pet.name}.")

st.divider()

# --- Generate schedule ---
st.subheader("Generate Schedule")
available = st.number_input("Available time (minutes)", min_value=10, max_value=480, value=60)
min_priority = st.selectbox("Minimum priority to include", ["low", "medium", "high"])

if st.button("Generate schedule"):
    if not st.session_state.owner.pets:
        st.warning("Add a pet and some tasks first.")
    else:
        scheduler = Scheduler(
            owner=st.session_state.owner,
            available_minutes=int(available),
            min_priority=min_priority,
        )
        scheduler.generate()
        logger.info(
            "Schedule generated: owner=%s scheduled=%d skipped=%d",
            st.session_state.owner.name, len(scheduler.scheduled), len(scheduler.skipped),
        )
        st.success(f"Scheduled {len(scheduler.scheduled)} tasks.")
        st.text(scheduler.summary())

st.divider()

# --- Health Advisor ---
st.subheader("PawPal+ Health Advisor")
st.caption(
    "Ask about your pet's health, care routines, or schedule. "
    "For emergencies or diagnoses, always consult your veterinarian."
)

if not _api_key_set:
    st.warning("Set the ANTHROPIC_API_KEY environment variable to enable the health advisor.")
else:
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    if user_input := st.chat_input("Ask about your pet's health or care…"):
        st.session_state.chat_messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.write(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Thinking…"):
                try:
                    reply = health_advisor_reply(
                        st.session_state.chat_messages,
                        st.session_state.owner,
                    )
                except Exception as exc:
                    logger.error("Health advisor failed: %s", exc)
                    reply = (
                        "Sorry, I couldn't reach the advisor right now. "
                        f"Please check your ANTHROPIC_API_KEY. ({exc})"
                    )
            st.write(reply)

        st.session_state.chat_messages.append({"role": "assistant", "content": reply})
