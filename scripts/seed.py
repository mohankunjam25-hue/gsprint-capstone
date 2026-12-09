import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import Base, SessionLocal, engine, ensure_schema_columns  # noqa: E402
from app.models.anomaly_flag import AnomalyFlag  # noqa: F401, E402
from app.models.campus import Campus  # noqa: E402
from app.models.checkin import Checkin  # noqa: E402
from app.models.checkin_reaction import CheckinReaction  # noqa: E402
from app.models.digest import WeeklyDigest  # noqa: F401, E402
from app.models.general_message import GeneralMessage  # noqa: F401, E402
from app.models.meeting_invite import MeetingInvite  # noqa: F401, E402
from app.models.meeting_message import MeetingMessage  # noqa: F401, E402
from app.models.pledge import WeeklyPledge  # noqa: E402
from app.models.pod import Pod  # noqa: E402
from app.models.pod_meeting import PodMeeting  # noqa: F401, E402
from app.models.pod_member import PodMember  # noqa: E401, E402
from app.models.pod_message import PodMessage  # noqa: F401, E402
from app.models.rescue import Rescue  # noqa: E402
from app.models.rescue_credit import RescueCredit  # noqa: E402
from app.models.streak import PodStreak, PodStreakEvaluation  # noqa: F401, E402
from app.models.subject import Subject  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth_service import hash_password  # noqa: E402
from app.services.digest_service import generate_weekly_digest  # noqa: E402
from app.services.streak_service import StreakService  # noqa: E402
from scripts.close_week import evaluate_week  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")

CAMPUS_SPECS = [
    ("Pune", "Pune, Maharashtra"),
    ("Bengaluru", "Bengaluru, Karnataka"),
    ("Dantewada", "Dantewada, Chhattisgarh"),
    ("Dharamshala", "Dharamshala, Himachal Pradesh"),
]

SUBJECT_SPECS = [
    ("python", "Python", "Core Python programming, functions, and OOP"),
    ("sql", "SQL", "PostgreSQL queries, joins, indexing, and aggregations"),
    ("dsa", "Data Structures", "Arrays, trees, graphs, recursion, and DP"),
    ("math", "Mathematics", "Discrete math, probability, and linear algebra"),
    ("english", "English", "Technical communication and comprehension"),
    ("management", "Management", "Agile teamwork, planning, and retrospectives"),
    ("fastapi", "FastAPI", "REST APIs, Pydantic schemas, and SQLAlchemy"),
]

POD_NAMES = [
    "Night Owls",
    "Code Sprinters",
    "Query Builders",
    "Binary Builders",
    "API Architects",
    "Logic Legends",
    "Debug Dynamos",
    "Campus Catalysts",
    "Stack Strikers",
    "Schema Shapers",
    "Async Aces",
    "Sprint Samurai",
]

FIRST_NAMES = [
    "Asha", "Ravi", "Meena", "Kabir", "Priya", "Vikram", "Ananya", "Rohan",
    "Sneha", "Arjun", "Kavya", "Nikhil", "Pooja", "Siddharth", "Neha", "Aditya",
    "Divya", "Karan", "Ishita", "Manish", "Ritu", "Suresh", "Tanvi", "Deepak",
    "Shreya", "Gaurav", "Komal", "Harsh", "Simran", "Varun", "Nandini", "Vivek",
    "Swati", "Abhishek", "Payal", "Pranav", "Megha", "Sahil", "Kritika", "Tarun",
    "Bhavna", "Akash", "Pallavi", "Yash", "Sonal", "Mayank", "Garima", "Nitin",
    "Shruti", "Mohan", "Pankaj", "Kiran", "Geeta", "Sandeep", "Rekha",
]


def seed_database(db=None) -> dict:
    """Populate realistic GroupSprint demo data across 4 campuses, 7 subjects, 60 users, 12 pods, and 3 weeks."""
    owns_session = db is None
    if owns_session:
        Base.metadata.create_all(bind=engine)
        ensure_schema_columns(engine)
        db = SessionLocal()

    try:
        # 1. Seed 4 Campuses
        campuses = []
        for name, location in CAMPUS_SPECS:
            campus = db.query(Campus).filter(Campus.name == name).first()
            if not campus:
                campus = Campus(name=name, location=location)
                db.add(campus)
                db.flush()
            campuses.append(campus)

        # 2. Seed 7 Subjects
        subjects = []
        for slug, name, description in SUBJECT_SPECS:
            subject = db.query(Subject).filter(Subject.name == name).first()
            if not subject:
                subject = Subject(
                    slug=slug,
                    name=name,
                    description=description,
                    is_active=True,
                )
                db.add(subject)
                db.flush()
            elif not subject.slug:
                subject.slug = slug
                subject.is_active = True
            subjects.append(subject)

        # Avoid duplicate seed runs if seeded marker user already exists
        marker = db.query(User).filter(User.email == "orgadmin@groupsprint.dev").first()
        if marker:
            db.commit()
            return {
                "already_seeded": True,
                "campuses": db.query(Campus).count(),
                "subjects": db.query(Subject).count(),
                "users": db.query(User).count(),
                "pods": db.query(Pod).count(),
                "checkins": db.query(Checkin).count(),
            }

        demo_password_hash = hash_password("password123")

        # 3. Seed 60 Users (1 org_admin + 4 campus_admins + 55 students)
        org_admin = User(
            name="Org Coordinator",
            email="orgadmin@groupsprint.dev",
            password_hash=demo_password_hash,
            role="org_admin",
            campus_id=campuses[0].id,
        )
        db.add(org_admin)

        campus_admins = []
        for idx, campus in enumerate(campuses):
            c_admin = User(
                name=f"{campus.name} Mentor",
                email=f"mentor.{campus.name.lower()}@groupsprint.dev",
                password_hash=demo_password_hash,
                role="campus_admin",
                campus_id=campus.id,
            )
            db.add(c_admin)
            campus_admins.append(c_admin)

        students = []
        for idx in range(55):
            campus = campuses[idx % len(campuses)]
            first_name = FIRST_NAMES[idx % len(FIRST_NAMES)]
            student = User(
                name=f"{first_name} Learner {idx + 1}",
                email=f"learner{idx + 1:02d}@groupsprint.dev",
                password_hash=demo_password_hash,
                role="student",
                campus_id=campus.id,
            )
            db.add(student)
            students.append(student)

        db.flush()

        # 4. Compute 3 IST Weeks (2 finished weeks + current week)
        now_ist = datetime.now(IST)
        current_monday = StreakService.get_week_start(now_ist)
        week_starts = [
            current_monday - timedelta(days=14),
            current_monday - timedelta(days=7),
            current_monday,
        ]
        week_keys = [ws.strftime("%GW%V") for ws in week_starts]

        # 5. Seed 12 Active Pods (5 members per pod, cross-campus, max 2 pods/user)
        pods = []
        pod_members_map: dict[int, list[User]] = {}
        for pod_idx, pod_name in enumerate(POD_NAMES):
            # Assign 5 distinct students cleanly (60 total seats across 55 students -> max 2 pods each)
            members = [students[(pod_idx * 5 + offset) % len(students)] for offset in range(5)]
            owner = members[0]
            pod = Pod(
                name=pod_name,
                description=f"Cross-campus study sprint circle #{pod_idx + 1}",
                invite_code=f"POD{pod_idx + 1:02d}GS",
                created_by=owner.id,
                campus_id=owner.campus_id,
                status="active",
            )
            db.add(pod)
            db.flush()
            pods.append(pod)
            pod_members_map[pod.id] = members

            for m_idx, member in enumerate(members):
                db.add(
                    PodMember(
                        pod_id=pod.id,
                        user_id=member.id,
                        role="owner" if m_idx == 0 else "member",
                    )
                )

                # Weekly pledges for all 3 weeks
                for wk in week_keys:
                    db.add(
                        WeeklyPledge(
                            pod_id=pod.id,
                            user_id=member.id,
                            week_key=wk,
                            target_sessions=4,
                            effective_target_sessions=4,
                            target_minutes=240,
                            effective_target_minutes=240,
                            is_prorated=False,
                        )
                    )

        db.flush()

        # 6. Seed ~400 Non-Overlapping Study Check-ins across 3 weeks
        inserted_checkins = []
        user_day_slot: dict[tuple[int, str], int] = {}

        for w_idx, ws in enumerate(week_starts):
            is_current_week = w_idx == 2
            max_days = max(1, (now_ist.date() - ws).days + 1) if is_current_week else 7

            for p_idx, pod in enumerate(pods):
                members = pod_members_map[pod.id]
                # Make first 9 pods meet 80%+ pledge in finished weeks, last 3 miss in week 2 for realism
                target_sessions_for_pod = 4 if (p_idx < 9 or w_idx == 0) else 2
                if is_current_week:
                    target_sessions_for_pod = min(2, max_days)

                for m_idx, member in enumerate(members):
                    sessions_to_create = target_sessions_for_pod
                    # First member in pod 11 lags behind in current week so an open rescue makes sense
                    if is_current_week and p_idx == 10 and m_idx == 0:
                        sessions_to_create = 0

                    for s_idx in range(sessions_to_create):
                        day_offset = s_idx % min(max_days, 6)
                        study_day = ws + timedelta(days=day_offset)
                        day_key = study_day.isoformat()
                        slot_num = user_day_slot.get((member.id, day_key), 0)
                        user_day_slot[(member.id, day_key)] = slot_num + 1

                        # Non-overlapping 75-minute study blocks (9 AM + 2h * slot_num IST)
                        start_hour = 9 + (slot_num * 2)
                        if start_hour > 20:
                            continue
                        start_ist = datetime(
                            study_day.year,
                            study_day.month,
                            study_day.day,
                            start_hour,
                            0,
                            tzinfo=IST,
                        )
                        if is_current_week and start_ist >= now_ist:
                            start_ist = now_ist - timedelta(hours=3 + slot_num * 2)

                        duration = 60 if s_idx % 2 == 0 else 75
                        subject = subjects[(p_idx + m_idx + s_idx) % len(subjects)]
                        start_utc = start_ist.astimezone(timezone.utc)
                        end_utc = (start_ist + timedelta(minutes=duration)).astimezone(timezone.utc)

                        checkin = Checkin(
                            user_id=member.id,
                            pod_id=pod.id,
                            subject_id=subject.id,
                            started_at=start_utc,
                            ended_at=end_utc,
                            duration_minutes=duration,
                            topic_note=(
                                f"Studied {subject.name} fundamentals & practice exercises "
                                f"(Week {w_idx + 1} Session {s_idx + 1} for {pod.name})"
                            ),
                            created_at=end_utc,
                        )
                        db.add(checkin)
                        inserted_checkins.append(checkin)

        # Add extra valid check-ins in finished weeks to hit ~400+ total check-ins
        extra_needed = max(0, 405 - len(inserted_checkins))
        extra_idx = 0
        while extra_idx < extra_needed:
            pod = pods[extra_idx % len(pods)]
            member = pod_members_map[pod.id][extra_idx % 5]
            ws = week_starts[extra_idx % 2]
            day_offset = 6
            study_day = ws + timedelta(days=day_offset)
            day_key = study_day.isoformat()
            slot_num = user_day_slot.get((member.id, day_key), 0)
            if slot_num >= 5:
                extra_idx += 1
                continue
            user_day_slot[(member.id, day_key)] = slot_num + 1

            start_ist = datetime(
                study_day.year,
                study_day.month,
                study_day.day,
                9 + slot_num * 2,
                0,
                tzinfo=IST,
            )
            subject = subjects[extra_idx % len(subjects)]
            start_utc = start_ist.astimezone(timezone.utc)
            end_utc = (start_ist + timedelta(minutes=60)).astimezone(timezone.utc)

            checkin = Checkin(
                user_id=member.id,
                pod_id=pod.id,
                subject_id=subject.id,
                started_at=start_utc,
                ended_at=end_utc,
                duration_minutes=60,
                topic_note=f"Weekend deep-dive revision on {subject.name} problem set #{extra_idx + 1}",
                created_at=end_utc,
            )
            db.add(checkin)
            inserted_checkins.append(checkin)
            extra_idx += 1

        db.flush()

        # 7. Seed Reactions on first 30 check-ins
        reaction_kinds = ["clap", "fire", "muscle", "star"]
        for r_idx, chk in enumerate(inserted_checkins[:30]):
            pod_peers = [u for u in pod_members_map.get(chk.pod_id, []) if u.id != chk.user_id]
            if pod_peers:
                db.add(
                    CheckinReaction(
                        checkin_id=chk.id,
                        user_id=pod_peers[0].id,
                        reaction=reaction_kinds[r_idx % len(reaction_kinds)],
                    )
                )

        # 8. Seed Completed & Open Pair-Up Rescues
        for idx in range(6):
            pod = pods[idx]
            requester, helper = pod_members_map[pod.id][0], pod_members_map[pod.id][1]
            subject = subjects[idx % len(subjects)]
            wk_idx = idx % 2
            completed_time = datetime.combine(
                week_starts[wk_idx] + timedelta(days=4),
                datetime.min.time(),
                tzinfo=IST,
            ).astimezone(timezone.utc) + timedelta(hours=15)

            rescue = Rescue(
                pod_id=pod.id,
                requester_id=requester.id,
                helper_id=helper.id,
                subject_id=subject.id,
                topic_note=f"Joint catch-up session on {subject.name} core concepts",
                week_key=week_keys[wk_idx],
                status="completed",
                completed_at=completed_time,
                duration_minutes=60,
                created_at=completed_time - timedelta(hours=2),
            )
            db.add(rescue)
            db.flush()

            db.add(
                RescueCredit(
                    rescue_id=rescue.id,
                    user_id=requester.id,
                    credit_minutes=60,
                    assist_points=0,
                )
            )
            db.add(
                RescueCredit(
                    rescue_id=rescue.id,
                    user_id=helper.id,
                    credit_minutes=60,
                    assist_points=1,
                )
            )

        # Open rescue in pod 11 for current week demo
        demo_pod = pods[10]
        demo_requester = pod_members_map[demo_pod.id][0]
        db.add(
            Rescue(
                pod_id=demo_pod.id,
                requester_id=demo_requester.id,
                subject_id=subjects[1].id,
                topic_note="Need help catching up on SQL joins and window functions",
                week_key=week_keys[2],
                status="open",
            )
        )

        # Seed 2 open anomaly flags for Campus Admin moderation demo
        if inserted_checkins:
            for a_idx in range(2):
                flagged_chk = inserted_checkins[a_idx]
                db.add(
                    AnomalyFlag(
                        checkin_id=flagged_chk.id,
                        user_id=flagged_chk.user_id,
                        reason="duplicate_topic_note" if a_idx == 0 else "3_consecutive_240m",
                        status="open",
                    )
                )

        db.commit()

        # 9. Evaluate the 2 finished weeks idempotently & generate digests
        evaluate_week(db, week_starts[0])
        evaluate_week(db, week_starts[1])
        generate_weekly_digest(db, week_key=week_keys[1], campus_id=None)
        for campus in campuses:
            generate_weekly_digest(db, week_key=week_keys[1], campus_id=campus.id)

        return {
            "already_seeded": False,
            "campuses": db.query(Campus).count(),
            "subjects": db.query(Subject).count(),
            "users": db.query(User).count(),
            "pods": db.query(Pod).count(),
            "checkins": db.query(Checkin).count(),
            "rescues": db.query(Rescue).count(),
            "digests": db.query(WeeklyDigest).count(),
        }

    except Exception:
        db.rollback()
        raise
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    summary = seed_database()
    print(f"Seed summary: {summary}")
