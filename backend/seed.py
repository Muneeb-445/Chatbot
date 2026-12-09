"""Seed script that creates a demo user with sample notes, tasks, and memories.

Run from backend/:
    python seed.py
"""

from datetime import date, timedelta

from app.database import SessionLocal, init_db
from app.models import Memory, Note, Task, User
from app.security import hash_password
from app.services.embeddings import upsert_note_vector

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "DemoUser123"


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == DEMO_EMAIL).first()
        if user is None:
            user = User(email=DEMO_EMAIL, hashed_password=hash_password(DEMO_PASSWORD))
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"Created demo user: {DEMO_EMAIL} / {DEMO_PASSWORD}")
        else:
            print(f"Demo user already exists: {DEMO_EMAIL}")

        if db.query(Note).filter(Note.user_id == user.id).count() == 0:
            sample_notes = [
                (
                    "Q3 Cloud Budget Review",
                    "We had a budget overspend on GPU instances and storage in Q3. Need to set billing alerts.",
                    "finance, cloud",
                ),
                (
                    "Weekly Team Sync",
                    "Discussed API latency improvements and onboarding checklist for new engineers.",
                    "work, meetings",
                ),
                (
                    "Reading List",
                    "Designing Data-Intensive Applications, Clean Architecture, and Building LLM Apps.",
                    "books, learning",
                ),
            ]
            for title, body, tags in sample_notes:
                note = Note(user_id=user.id, title=title, body=body, tags=tags)
                db.add(note)
                db.commit()
                db.refresh(note)
                upsert_note_vector(user.id, note.id, note.title, note.body, note.tags)
            print("Seeded 3 sample notes.")

        if db.query(Task).filter(Task.user_id == user.id).count() == 0:
            today = date.today()
            sample_tasks = [
                ("Review Q3 cloud spending", "Check AWS and Groq usage.", today, "open"),
                ("Prepare weekly status report", "Summarize milestones for Friday.", today + timedelta(days=1), "open"),
                ("Set up .env configuration", "Verified local mock mode.", today - timedelta(days=1), "done"),
            ]
            for title, desc, due, st in sample_tasks:
                db.add(
                    Task(
                        user_id=user.id,
                        title=title,
                        description=desc,
                        due_date=due,
                        status=st,
                        source="manual",
                    )
                )
            db.commit()
            print("Seeded 3 sample tasks.")

        if db.query(Memory).filter(Memory.user_id == user.id).count() == 0:
            db.add(Memory(user_id=user.id, content="Prefers concise bullet-point answers."))
            db.commit()
            print("Seeded 1 sample memory.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
