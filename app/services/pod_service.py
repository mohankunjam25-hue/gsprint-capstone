from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.campus import Campus
from app.models.pod import Pod, generate_invite_code
from app.models.pod_member import PodMember
from app.models.user import User
from app.schemas.pod import PodCreate, PodJoin


def create_pod(db: Session, creator: User, pod_data: PodCreate) -> Pod:
    """Create a study pod and add its creator as the owner."""

    campus = db.get(Campus, pod_data.campus_id)

    if campus is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campus not found.",
        )

    active_pod_count = (
        db.query(PodMember)
        .join(Pod, PodMember.pod_id == Pod.id)
        .filter(
            PodMember.user_id == creator.id,
            PodMember.left_at.is_(None),
            Pod.status == "active",
        )
        .count()
    )

    if active_pod_count >= 2:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You can be a member of at most 2 active pods.",
        )

    try:
        invite_code = None

        for _ in range(10):
            candidate = generate_invite_code()

            existing_pod = (
                db.query(Pod)
                .filter(Pod.invite_code == candidate)
                .first()
            )

            if existing_pod is None:
                invite_code = candidate
                break

        if invite_code is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Could not generate a unique invite code.",
            )

        new_pod = Pod(
            name=pod_data.name,
            description=pod_data.description,
            campus_id=pod_data.campus_id,
            created_by=creator.id,
            invite_code=invite_code,
            status="active",
        )

        db.add(new_pod)
        db.flush()

        owner_membership = PodMember(
            pod_id=new_pod.id,
            user_id=creator.id,
            role="owner",
        )

        db.add(owner_membership)
        db.commit()
        db.refresh(new_pod)

        return new_pod

    except Exception:
        db.rollback()
        raise


def join_pod(db: Session, user: User, join_data: PodJoin) -> Pod:
    """Join an active study pod using its invite code."""

    invite_code = join_data.invite_code.strip().upper()

    pod = (
        db.query(Pod)
        .filter(
            Pod.invite_code == invite_code,
            Pod.status == "active",
        )
        .first()
    )

    if pod is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active pod not found. Check the invite code.",
        )

    membership = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod.id,
            PodMember.user_id == user.id,
        )
        .first()
    )

    if membership is not None and membership.left_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You are already a member of this pod.",
        )

    active_member_count = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod.id,
            PodMember.left_at.is_(None),
        )
        .count()
    )

    if active_member_count >= 6:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This pod already has 6 active members.",
        )

    active_pod_count = (
        db.query(PodMember)
        .join(Pod, PodMember.pod_id == Pod.id)
        .filter(
            PodMember.user_id == user.id,
            PodMember.left_at.is_(None),
            Pod.status == "active",
        )
        .count()
    )

    if active_pod_count >= 2:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You can be a member of at most 2 active pods.",
        )

    try:
        if membership is not None:
            membership.left_at = None
            membership.joined_at = datetime.now(timezone.utc)
        else:
            membership = PodMember(
                pod_id=pod.id,
                user_id=user.id,
                role="member",
            )
            db.add(membership)

        db.commit()
        db.refresh(pod)

        return pod

    except Exception:
        db.rollback()
        raise


def leave_pod(db: Session, user: User, pod_id: int) -> dict:
    """Allow an active member to leave a study pod."""

    pod = db.get(Pod, pod_id)

    if pod is None or pod.status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active pod not found.",
        )

    membership = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod_id,
            PodMember.user_id == user.id,
            PodMember.left_at.is_(None),
        )
        .first()
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You are not an active member of this pod.",
        )

    if membership.role == "owner":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pod owner cannot leave before transferring ownership.",
        )

    try:
        membership.left_at = datetime.now(timezone.utc)

        db.commit()

        return {
            "message": "You have successfully left the pod.",
            "pod_id": pod_id,
        }

    except Exception:
        db.rollback()
        raise


def list_user_pods(db: Session, user: User) -> list[dict]:
    """Return active study pods the user currently belongs to, including member details."""
    memberships = (
        db.query(PodMember)
        .join(Pod, PodMember.pod_id == Pod.id)
        .filter(
            PodMember.user_id == user.id,
            PodMember.left_at.is_(None),
            Pod.status == "active",
        )
        .all()
    )

    pods_out = []
    for my_membership in memberships:
        pod = my_membership.pod
        active_members = (
            db.query(PodMember)
            .filter(
                PodMember.pod_id == pod.id,
                PodMember.left_at.is_(None),
            )
            .all()
        )
        campus = db.get(Campus, pod.campus_id)
        pods_out.append(
            {
                "id": pod.id,
                "name": pod.name,
                "description": pod.description,
                "invite_code": pod.invite_code,
                "created_by": pod.created_by,
                "campus_id": pod.campus_id,
                "campus_name": campus.name if campus else None,
                "status": pod.status,
                "current_streak": getattr(pod, "current_streak", 0),
                "best_streak": getattr(pod, "best_streak", 0),
                "created_at": pod.created_at,
                "my_role": my_membership.role,
                "member_count": len(active_members),
                "members": [
                    {
                        "user_id": m.user_id,
                        "name": m.user.name if m.user else f"User #{m.user_id}",
                        "role": m.role,
                        "joined_at": m.joined_at,
                    }
                    for m in active_members
                ],
            }
        )

    return pods_out


def get_pod_detail(db: Session, user: User, pod_id: int) -> dict:
    """Return pod details, active members, and 3-6 member capacity status."""
    pod = db.get(Pod, pod_id)
    if pod is None or pod.status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active pod not found.",
        )

    is_member = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod_id,
            PodMember.user_id == user.id,
            PodMember.left_at.is_(None),
        )
        .first()
    )
    if is_member is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not an active member of this pod.",
        )

    active_members = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod_id,
            PodMember.left_at.is_(None),
        )
        .all()
    )
    count = len(active_members)
    return {
        "id": pod.id,
        "name": pod.name,
        "description": pod.description,
        "invite_code": pod.invite_code,
        "created_by": pod.created_by,
        "campus_id": pod.campus_id,
        "status": pod.status,
        "current_streak": getattr(pod, "current_streak", 0),
        "best_streak": getattr(pod, "best_streak", 0),
        "created_at": pod.created_at,
        "active_member_count": count,
        "is_capacity_valid": 3 <= count <= 6,
        "members": active_members,
    }


def transfer_ownership(
    db: Session,
    current_owner: User,
    pod_id: int,
    new_owner_id: int,
) -> dict:
    """Transfer pod ownership from the current owner to another active member."""
    pod = db.get(Pod, pod_id)
    if pod is None or pod.status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active pod not found.",
        )

    owner_membership = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod_id,
            PodMember.user_id == current_owner.id,
            PodMember.left_at.is_(None),
        )
        .first()
    )
    if owner_membership is None or owner_membership.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the pod owner can transfer ownership.",
        )

    if new_owner_id == current_owner.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are already the pod owner.",
        )

    target_membership = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod_id,
            PodMember.user_id == new_owner_id,
            PodMember.left_at.is_(None),
        )
        .first()
    )
    if target_membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user is not an active member of this pod.",
        )

    try:
        owner_membership.role = "member"
        target_membership.role = "owner"
        db.commit()
        return {
            "message": "Pod ownership transferred successfully.",
            "pod_id": pod_id,
            "new_owner_id": new_owner_id,
        }
    except Exception:
        db.rollback()
        raise
