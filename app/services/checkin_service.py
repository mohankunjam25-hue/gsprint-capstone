
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.schemas.checkin import CheckinCreate
from app.services.anomaly_service import detect_checkin_anomalies


class CheckinService:

    @staticmethod
    def create_checkin(
        db: Session,
        user_id: int,
        checkin_data: CheckinCreate,
    ) -> Checkin:

        started_at = checkin_data.started_at
        ended_at = checkin_data.ended_at
        topic_note = checkin_data.topic_note

        now = datetime.now(timezone.utc)

        # Validate session time
        if ended_at <= started_at:
            raise ValueError("End time must be after start time.")

        if started_at > now or ended_at > now:
            raise ValueError("Future check-ins are not allowed.")

        # Maximum backdate: 24 hours
        if started_at < now - timedelta(hours=24):
            raise ValueError("Check-in cannot be older than 24 hours.")

        # Duration must be between 15 and 240 minutes
        duration_minutes = int(
            (ended_at - started_at).total_seconds() / 60
        )

        if not 15 <= duration_minutes <= 240:
            raise ValueError(
                "Session duration must be between 15 and 240 minutes."
            )

        # Check overlapping sessions for the same user
        overlapping_checkin = db.scalar(
            select(Checkin).where(
                Checkin.user_id == user_id,
                Checkin.voided_at.is_(None),
                Checkin.started_at < ended_at,
                Checkin.ended_at > started_at,
            )
        )

        if overlapping_checkin:
            raise ValueError("This session overlaps with another check-in.")

        # Daily limit: 600 minutes
        day_start = started_at.replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        day_end = day_start + timedelta(days=1)

        daily_minutes = db.scalar(
            select(func.coalesce(func.sum(Checkin.duration_minutes), 0))
            .where(
                Checkin.user_id == user_id,
                Checkin.voided_at.is_(None),
                Checkin.started_at >= day_start,
                Checkin.started_at < day_end,
            )
        )

        if daily_minutes + duration_minutes > 600:
            raise ValueError("Daily check-in limit is 600 minutes.")

        # Create database record
        checkin = Checkin(
            user_id=user_id,
            started_at=started_at,
            ended_at=ended_at,
            duration_minutes=duration_minutes,
            topic_note=topic_note,
        )

        # Save check-in before anomaly detection
        db.add(checkin)
        db.flush()

        # Detect anomalies for this check-in
        detect_checkin_anomalies(db, checkin)

        # Save check-in and anomaly flags together
        db.commit()
        db.refresh(checkin)

        return checkin

    @staticmethod
    def void_checkin(
        db: Session,
        user_id: int,
        checkin_id: int,
    ) -> Checkin:

        checkin = db.scalar(
            select(Checkin).where(
                Checkin.id == checkin_id,
                Checkin.user_id == user_id,
                Checkin.voided_at.is_(None),
            )
        )

        if not checkin:
            raise ValueError("Check-in not found.")

        now = datetime.now(timezone.utc)
        created_at = checkin.created_at

        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)

        # Check-in can be voided within 30 minutes
        if now - created_at > timedelta(minutes=30):
            raise ValueError(
                "Check-in can only be voided within 30 minutes."
            )

        checkin.voided_at = now

        db.commit()
        db.refresh(checkin)

        return checkin

    @staticmethod
    def list_checkins(
        db: Session,
        user_id: int,
        scope: str = "all",
    ) -> list[dict]:
        from app.models.checkin_reaction import CheckinReaction
        from app.models.pod import Pod
        from app.models.pod_member import PodMember
        from app.models.user import User

        target_user_ids = {user_id}

        if scope in ("all", "podmates"):
            my_pod_ids = [
                row[0]
                for row in db.query(PodMember.pod_id)
                .join(Pod, PodMember.pod_id == Pod.id)
                .filter(
                    PodMember.user_id == user_id,
                    PodMember.left_at.is_(None),
                    Pod.status == "active",
                )
                .all()
            ]
            if my_pod_ids:
                podmate_ids = [
                    row[0]
                    for row in db.query(PodMember.user_id)
                    .filter(
                        PodMember.pod_id.in_(my_pod_ids),
                        PodMember.left_at.is_(None),
                    )
                    .all()
                ]
                if scope == "podmates":
                    target_user_ids = set(podmate_ids) - {user_id}
                else:
                    target_user_ids.update(podmate_ids)
            elif scope == "podmates":
                target_user_ids = set()

        if not target_user_ids:
            return []

        checkins = (
            db.query(Checkin)
            .filter(Checkin.user_id.in_(target_user_ids))
            .order_by(Checkin.started_at.desc())
            .limit(100)
            .all()
        )

        if not checkins:
            return []

        checkin_ids = [c.id for c in checkins]
        user_ids = list({c.user_id for c in checkins})

        users = db.query(User).filter(User.id.in_(user_ids)).all()
        user_map = {u.id: u.name for u in users}

        reactions = (
            db.query(CheckinReaction)
            .filter(CheckinReaction.checkin_id.in_(checkin_ids))
            .all()
        )

        reaction_counts: dict[int, dict[str, int]] = {
            cid: {"clap": 0, "fire": 0, "muscle": 0, "star": 0}
            for cid in checkin_ids
        }
        my_reactions: dict[int, str] = {}

        for r in reactions:
            if r.reaction in reaction_counts[r.checkin_id]:
                reaction_counts[r.checkin_id][r.reaction] += 1
            if r.user_id == user_id:
                my_reactions[r.checkin_id] = r.reaction

        return [
            {
                "id": c.id,
                "user_id": c.user_id,
                "user_name": user_map.get(c.user_id, f"User #{c.user_id}"),
                "started_at": c.started_at,
                "ended_at": c.ended_at,
                "duration_minutes": c.duration_minutes,
                "topic_note": c.topic_note,
                "created_at": c.created_at,
                "voided_at": c.voided_at,
                "reactions": reaction_counts[c.id],
                "my_reaction": my_reactions.get(c.id),
            }
            for c in checkins
        ]
