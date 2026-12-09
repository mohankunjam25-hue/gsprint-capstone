from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.models.user import User
from app.models.checkin import Checkin
from app.models.rescue_credit import RescueCredit
from app.services.rescue_service import check_linear_pace


def test_rescue_minutes_count_in_weekly_progress(client):
    TestingSessionLocal = client.app.state.testing_session_local
    db = TestingSessionLocal()

    try:
        now = datetime.now(ZoneInfo("Asia/Kolkata"))

        week_start = (
            now.replace(hour=0, minute=0, second=0, microsecond=0)
            - timedelta(days=now.weekday())
        )

        requester = User(
            name="Requester",
            email="requester@test.com",
            password_hash="test-hash",
            role="student",
        )

        helper = User(
            name="Helper",
            email="helper@test.com",
            password_hash="test-hash",
            role="student",
        )

        db.add_all([requester, helper])
        db.commit()

        db.add_all([
            Checkin(
                user_id=requester.id,
                started_at=week_start + timedelta(hours=1),
                ended_at=week_start + timedelta(hours=6),
                duration_minutes=300,
                topic_note="Requester study",
            ),
            Checkin(
                user_id=helper.id,
                started_at=week_start + timedelta(hours=2),
                ended_at=week_start + timedelta(hours=8),
                duration_minutes=400,
                topic_note="Helper study",
            ),
            RescueCredit(
                rescue_id=1,
                user_id=requester.id,
                credit_minutes=60,
                assist_points=0,
                created_at=now,
            ),
            RescueCredit(
                rescue_id=1,
                user_id=helper.id,
                credit_minutes=60,
                assist_points=1,
                created_at=now,
            ),
            RescueCredit(
                rescue_id=2,
                user_id=requester.id,
                credit_minutes=90,
                assist_points=0,
                created_at=week_start - timedelta(days=1),
            ),
        ])

        db.commit()

        requester_pace = check_linear_pace(
            db, requester.id, now
        )

        helper_pace = check_linear_pace(
            db, helper.id, now
        )

        assert requester_pace["actual_minutes"] == 360
        assert helper_pace["actual_minutes"] == 460

    finally:
        db.close()
