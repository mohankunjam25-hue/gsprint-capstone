import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import Base, SessionLocal, engine
from app.models.campus import Campus  # noqa: F401
from app.models.checkin import Checkin
from app.models.user import User
from app.services.auth_service import hash_password


def seed_checkins():
    # Ensure tables for the existing models exist if running on a fresh database
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        user = db.query(User).first()
        if not user:
            user = User(
                name="Seed User",
                email="seed@example.com",
                password_hash=hash_password("password123"),
                role="student",
            )
            db.add(user)
            db.flush()

        now = datetime.now(timezone.utc)
        sample_checkins = [
            {
                "user_id": user.id,
                "started_at": now - timedelta(hours=3),
                "ended_at": now - timedelta(hours=2),
                "duration_minutes": 60,
                "topic_note": "Sample seed data for Python practice",
            },
            {
                "user_id": user.id,
                "started_at": now - timedelta(days=1, hours=3),
                "ended_at": now - timedelta(days=1, hours=2),
                "duration_minutes": 60,
                "topic_note": "Sample seed data for API development",
            },
            {
                "user_id": user.id,
                "started_at": now - timedelta(days=2, hours=3),
                "ended_at": now - timedelta(days=2, hours=2),
                "duration_minutes": 60,
                "topic_note": "Sample seed data for database testing",
            },
        ]

        inserted_count = 0

        for data in sample_checkins:
            existing = (
                db.query(Checkin)
                .filter(Checkin.topic_note == data["topic_note"])
                .first()
            )

            if existing:
                continue

            checkin = Checkin(**data)
            db.add(checkin)
            inserted_count += 1

        db.commit()

        print(f"Seed completed. {inserted_count} records inserted.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_checkins()
