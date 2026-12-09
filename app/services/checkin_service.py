from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.checkin import Checkin
from app.models.subject import Subject
from app.schemas.checkin import CheckinCreate
from app.services.anomaly_service import detect_checkin_anomalies

IST = ZoneInfo("Asia/Kolkata")


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class CheckinService:

    @staticmethod
    def create_checkin(
        db: Session,
        user_id: int,
        checkin_data: CheckinCreate,
    ) -> Checkin:
        started_at = _to_utc(checkin_data.started_at)
        ended_at = _to_utc(checkin_data.ended_at)
        topic_note = checkin_data.topic_note

        now = datetime.now(timezone.utc)

        # BR-4: Validate subject_id if provided
        if checkin_data.subject_id is not None:
            subject = db.get(Subject, checkin_data.subject_id)
            if subject is None or not getattr(subject, "is_active", True):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Subject not found or inactive.",
                )

        # BR-4 & BR-5: Validate session times and duration bounds (422)
        if ended_at <= started_at:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="End time must be after start time.",
            )

        if started_at > now or ended_at > now:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Future check-ins are not allowed.",
            )

        if started_at < now - timedelta(hours=24):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Check-in cannot be older than 24 hours.",
            )

        duration_minutes = int((ended_at - started_at).total_seconds() / 60)

        if not 15 <= duration_minutes <= 240:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Session duration must be between 15 and 240 minutes.",
            )

        # Fetch active check-ins for the user for overlap (BR-6) and IST daily cap (BR-7)
        active_checkins = (
            db.query(Checkin)
            .filter(
                Checkin.user_id == user_id,
                Checkin.voided_at.is_(None),
            )
            .all()
        )

        # BR-6: Check overlapping sessions -> 409
        for existing in active_checkins:
            existing_start = _to_utc(existing.started_at)
            existing_end = _to_utc(existing.ended_at)
            if existing_start < ended_at and existing_end > started_at:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This session overlaps with another check-in.",
                )

        # BR-7: Daily limit 600 minutes per IST calendar day -> 429
        started_ist = started_at.astimezone(IST)
        day_start_ist = datetime.combine(started_ist.date(), time.min, tzinfo=IST)
        day_end_ist = day_start_ist + timedelta(days=1)
        day_start_utc = day_start_ist.astimezone(timezone.utc)
        day_end_utc = day_end_ist.astimezone(timezone.utc)

        daily_minutes = sum(
            existing.duration_minutes
            for existing in active_checkins
            if day_start_utc <= _to_utc(existing.started_at) < day_end_utc
        )

        if daily_minutes + duration_minutes > 600:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Daily check-in limit is 600 minutes.",
            )

        checkin = Checkin(
            user_id=user_id,
            pod_id=checkin_data.pod_id,
            subject_id=checkin_data.subject_id,
            started_at=started_at,
            ended_at=ended_at,
            duration_minutes=duration_minutes,
            topic_note=topic_note,
        )

        db.add(checkin)
        db.flush()

        # BR-13: Detect anomalies
        detect_checkin_anomalies(db, checkin)

        db.commit()
        db.refresh(checkin)

        return checkin

    @staticmethod
    def void_checkin(
        db: Session,
        user_id: int,
        checkin_id: int,
    ) -> Checkin:
        checkin = db.get(Checkin, checkin_id)

        if not checkin:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Check-in not found.",
            )

        # BR-8: Only the author can void -> 403
        if checkin.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only void your own check-ins.",
            )

        if checkin.voided_at is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Check-in is already voided.",
            )

        now = datetime.now(timezone.utc)
        created_at = _to_utc(checkin.created_at)

        # BR-8: Void allowed only within 30 minutes -> 409
        if now - created_at > timedelta(minutes=30):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Check-in can only be voided within 30 minutes.",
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
                "pod_id": c.pod_id,
                "subject_id": c.subject_id,
                "rescue_id": c.rescue_id,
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
