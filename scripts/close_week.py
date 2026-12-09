import argparse
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import Base, SessionLocal, engine, ensure_schema_columns  # noqa: E402
from app.models.campus import Campus  # noqa: F401, E402
from app.models.checkin import Checkin  # noqa: F401, E402
from app.models.pledge import WeeklyPledge  # noqa: E402
from app.models.pod import Pod  # noqa: E402
from app.models.pod_member import PodMember  # noqa: E402
from app.models.rescue import Rescue  # noqa: F401, E402
from app.models.rescue_credit import RescueCredit  # noqa: F401, E402
from app.models.streak import PodStreak, PodStreakEvaluation  # noqa: E402
from app.models.subject import Subject  # noqa: F401, E402
from app.models.user import User  # noqa: F401, E402
from app.services.pledge_service import get_member_weekly_progress  # noqa: E402
from app.services.streak_service import StreakService  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")


def parse_week_start(week_str: str | None = None) -> date:
    """Return Monday date for a given ISO week (e.g. '2026W50' or '2026-W50') or last finished week."""
    if not week_str:
        current_monday = StreakService.get_week_start(datetime.now(IST))
        return current_monday - timedelta(days=7)

    normalized = week_str.strip().upper().replace("-", "")
    if "W" not in normalized:
        raise ValueError("Week must be in ISO format like 2026W50 or 2026-W50.")
    return datetime.strptime(f"{normalized}-1", "%GW%V-%u").date()


def evaluate_week(db: Session, week_start: date | None = None) -> list[dict]:
    """Evaluate all active pods for an IST week idempotently (BR-12)."""
    if week_start is None:
        week_start = parse_week_start()

    week_start_utc, week_end_utc = StreakService.get_week_bounds_utc(week_start)
    week_key = week_start.strftime("%GW%V")

    active_pods = db.query(Pod).filter(Pod.status == "active").all()
    results = []

    for pod in active_pods:
        existing_eval = (
            db.query(PodStreakEvaluation)
            .filter(
                PodStreakEvaluation.pod_id == pod.id,
                PodStreakEvaluation.week_start == week_start,
            )
            .first()
        )
        if existing_eval is not None:
            results.append(
                {
                    "pod_id": pod.id,
                    "pod_name": pod.name,
                    "week_key": week_key,
                    "week_start": week_start.isoformat(),
                    "active_member_count": existing_eval.active_member_count,
                    "met_pledge_count": existing_eval.pledged_member_count,
                    "successful": existing_eval.successful,
                    "streak_after": existing_eval.streak_after_evaluation,
                    "already_evaluated": True,
                }
            )
            continue

        active_members = (
            db.query(PodMember)
            .filter(
                PodMember.pod_id == pod.id,
                PodMember.left_at.is_(None),
            )
            .all()
        )
        active_count = len(active_members)
        met_count = 0

        for member in active_members:
            pledge = (
                db.query(WeeklyPledge)
                .filter(
                    WeeklyPledge.pod_id == pod.id,
                    WeeklyPledge.user_id == member.user_id,
                    WeeklyPledge.week_key == week_key,
                )
                .first()
            )
            req_sessions = pledge.effective_target_sessions if pledge else 5
            req_minutes = pledge.effective_target_minutes if pledge else 300

            logged_sessions, logged_minutes = get_member_weekly_progress(
                db,
                member.user_id,
                week_start_utc,
                week_end_utc,
            )
            if logged_sessions >= req_sessions and logged_minutes >= req_minutes:
                met_count += 1

        streak_record = (
            db.query(PodStreak)
            .filter(PodStreak.pod_id == pod.id)
            .first()
        )
        prev_current = streak_record.current_streak if streak_record else pod.current_streak
        prev_best = streak_record.best_streak if streak_record else pod.best_streak

        outcome = StreakService.calculate_streak(
            active_member_count=active_count,
            met_pledge_member_count=met_count,
            current_streak=prev_current,
            best_streak=prev_best,
        )

        if streak_record is None:
            streak_record = PodStreak(
                pod_id=pod.id,
                current_streak=outcome["current_streak"],
                best_streak=outcome["best_streak"],
                last_evaluated_week=week_start,
            )
            db.add(streak_record)
        else:
            streak_record.current_streak = outcome["current_streak"]
            streak_record.best_streak = outcome["best_streak"]
            streak_record.last_evaluated_week = week_start

        pod.current_streak = outcome["current_streak"]
        pod.best_streak = outcome["best_streak"]

        evaluation = PodStreakEvaluation(
            pod_id=pod.id,
            week_start=week_start,
            active_member_count=active_count,
            pledged_member_count=met_count,
            successful=outcome["successful"],
            streak_after_evaluation=outcome["current_streak"],
        )
        db.add(evaluation)
        db.flush()

        results.append(
            {
                "pod_id": pod.id,
                "pod_name": pod.name,
                "week_key": week_key,
                "week_start": week_start.isoformat(),
                "active_member_count": active_count,
                "met_pledge_count": met_count,
                "successful": outcome["successful"],
                "streak_after": outcome["current_streak"],
                "already_evaluated": False,
            }
        )

    db.commit()
    return results


def main():
    parser = argparse.ArgumentParser(description="Evaluate weekly pod streaks (BR-12).")
    parser.add_argument("--week", default=None, help="ISO week key like 2026W50 or 2026-W50")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    ensure_schema_columns(engine)
    week_start = parse_week_start(args.week)

    db = SessionLocal()
    try:
        summary = evaluate_week(db, week_start)
        print(f"Evaluated {len(summary)} active pod(s) for week starting {week_start.isoformat()}.")
        for item in summary:
            print(item)
    finally:
        db.close()


if __name__ == "__main__":
    main()
