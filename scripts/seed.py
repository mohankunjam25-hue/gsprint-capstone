from datetime import datetime, timedelta

from app.database import SessionLocal
from app.models.checkin import Checkin


def seed_checkins():
    db = SessionLocal()

    try:
        sample_checkins = [
            {
                "user_id": 1,
                "started_at": datetime.now() - timedelta(hours=3),
                "ended_at": datetime.now() - timedelta(hours=2),
                "duration_minutes": 60,
                "topic_note": "Sample seed data for Python practice",
            },
            {
                "user_id": 1,
                "started_at": datetime.now() - timedelta(days=1, hours=3),
                "ended_at": datetime.now() - timedelta(days=1, hours=2),
                "duration_minutes": 60,
                "topic_note": "Sample seed data for API development",
            },
            {
                "user_id": 1,
                "started_at": datetime.now() - timedelta(days=2, hours=3),
                "ended_at": datetime.now() - timedelta(days=2, hours=2),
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
    
    