from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.permissions import require_role
from app.models.campus import Campus
from app.models.checkin import Checkin
from app.models.pod import Pod
from app.models.pod_meeting import PodMeeting
from app.models.pod_member import PodMember
from app.models.rescue import Rescue
from app.models.subject import Subject
from app.models.user import User

router = APIRouter(
    prefix="/admin",
    tags=["Admin Panel"],
)


class UserRoleUpdate(BaseModel):
    role: str = Field(pattern="^(student|member|campus_admin|org_admin|admin)$")


class PodStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|archived)$")


@router.get("/overview")
def get_admin_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "org_admin")),
):
    total_study_minutes = (
        db.query(func.coalesce(func.sum(Checkin.duration_minutes), 0))
        .filter(Checkin.voided_at.is_(None))
        .scalar()
    )
    return {
        "total_users": db.query(User).count(),
        "total_admins": db.query(User)
        .filter(User.role.in_(["admin", "org_admin", "campus_admin"]))
        .count(),
        "total_campuses": db.query(Campus).count(),
        "total_subjects": db.query(Subject).count(),
        "total_pods": db.query(Pod).count(),
        "active_pods": db.query(Pod).filter(Pod.status == "active").count(),
        "active_checkins": db.query(Checkin)
        .filter(Checkin.voided_at.is_(None))
        .count(),
        "total_study_minutes": int(total_study_minutes or 0),
        "open_rescues": db.query(Rescue).filter(Rescue.status == "open").count(),
        "completed_rescues": db.query(Rescue)
        .filter(Rescue.status == "completed")
        .count(),
        "active_meetings": db.query(PodMeeting)
        .filter(PodMeeting.is_active.is_(True))
        .count(),
    }


@router.get("/users")
def list_all_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "org_admin")),
):
    users = db.query(User).order_by(User.id.asc()).all()
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "campus_id": u.campus_id,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "org_admin")),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if user.id == current_user.id and payload.role not in ("admin", "org_admin"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own admin role.",
        )

    user.role = payload.role
    db.commit()
    db.refresh(user)

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "campus_id": user.campus_id,
        "created_at": user.created_at,
    }


@router.get("/pods")
def list_all_pods(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "org_admin")),
):
    pods = db.query(Pod).order_by(Pod.created_at.desc()).all()
    campuses = {c.id: c.name for c in db.query(Campus).all()}
    users = {u.id: u.name for u in db.query(User).all()}

    result = []
    for p in pods:
        member_count = (
            db.query(PodMember)
            .filter(PodMember.pod_id == p.id, PodMember.left_at.is_(None))
            .count()
        )
        result.append(
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "invite_code": p.invite_code,
                "campus_id": p.campus_id,
                "campus_name": campuses.get(p.campus_id, f"Campus #{p.campus_id}"),
                "created_by": p.created_by,
                "creator_name": users.get(p.created_by, f"User #{p.created_by}"),
                "status": p.status,
                "member_count": member_count,
                "created_at": p.created_at,
            }
        )
    return result


@router.patch("/pods/{pod_id}/status")
def update_pod_status(
    pod_id: int,
    payload: PodStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "org_admin")),
):
    pod = db.get(Pod, pod_id)
    if not pod:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pod not found.",
        )

    pod.status = payload.status
    db.commit()
    db.refresh(pod)
    return {"id": pod.id, "name": pod.name, "status": pod.status}


@router.get("/rescues")
def list_all_rescues(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "org_admin")),
):
    rescues = db.query(Rescue).order_by(Rescue.created_at.desc()).limit(100).all()
    users = {u.id: u.name for u in db.query(User).all()}
    subjects = {s.id: s.name for s in db.query(Subject).all()}
    pods = {p.id: p.name for p in db.query(Pod).all()}

    return [
        {
            "id": r.id,
            "pod_id": r.pod_id,
            "pod_name": pods.get(r.pod_id, f"Pod #{r.pod_id}"),
            "requester_id": r.requester_id,
            "requester_name": users.get(r.requester_id, f"User #{r.requester_id}"),
            "helper_id": r.helper_id,
            "helper_name": users.get(r.helper_id) if r.helper_id else None,
            "subject_id": r.subject_id,
            "subject_name": subjects.get(r.subject_id, f"Subject #{r.subject_id}"),
            "topic_note": r.topic_note,
            "week_key": r.week_key,
            "status": r.status,
            "created_at": r.created_at,
            "completed_at": r.completed_at,
        }
        for r in rescues
    ]
