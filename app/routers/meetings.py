from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.general_message import GeneralMessage
from app.models.meeting_invite import MeetingInvite
from app.models.meeting_message import MeetingMessage
from app.models.pod import Pod
from app.models.pod_meeting import PodMeeting
from app.models.pod_member import PodMember
from app.models.pod_message import PodMessage
from app.models.user import User
from app.schemas.meeting import (
    GeneralMessageResponse,
    GmailInviteResult,
    MeetingCreate,
    MeetingInviteCreate,
    MeetingInviteResponse,
    MeetingInviteStatusUpdate,
    MeetingMessageCreate,
    MeetingMessageResponse,
    MeetingResponse,
    PodMessageResponse,
    UserSearchResult,
)
from app.services.email_service import (
    build_gmail_compose_url,
    try_send_smtp_email,
)

router = APIRouter(tags=["Google Meet Rooms"])


def _require_active_member(db: Session, pod_id: int, user_id: int) -> PodMember:
    pod = db.get(Pod, pod_id)
    if not pod or pod.status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active pod not found.",
        )

    membership = (
        db.query(PodMember)
        .filter(
            PodMember.pod_id == pod_id,
            PodMember.user_id == user_id,
            PodMember.left_at.is_(None),
        )
        .first()
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be an active member of this pod.",
        )
    return membership


def _require_can_manage_meeting_invites(
    db: Session, meeting: PodMeeting, user_id: int
) -> None:
    if meeting.pod_id is None:
        if meeting.created_by != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the meeting host can manage invites for this room.",
            )
        return
    _require_active_member(db, meeting.pod_id, user_id)


def _require_meeting_participant(db: Session, meeting_id: int, user_id: int) -> PodMeeting:
    meeting = db.get(PodMeeting, meeting_id)
    if not meeting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting not found.",
        )

    if meeting.created_by == user_id:
        return meeting

    if meeting.pod_id is not None:
        membership = (
            db.query(PodMember)
            .filter(
                PodMember.pod_id == meeting.pod_id,
                PodMember.user_id == user_id,
                PodMember.left_at.is_(None),
            )
            .first()
        )
        if membership:
            return meeting

    invite = (
        db.query(MeetingInvite)
        .filter(
            MeetingInvite.meeting_id == meeting_id,
            MeetingInvite.invitee_id == user_id,
        )
        .first()
    )
    if invite:
        return meeting

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You must be the host, a pod member, or invited to this meeting.",
    )


def _serialize_meetings(db: Session, meetings: list[PodMeeting]) -> list[dict]:
    if not meetings:
        return []
    creator_ids = {m.created_by for m in meetings}
    user_map = {
        u.id: u.name
        for u in db.query(User).filter(User.id.in_(creator_ids)).all()
    }
    return [
        {
            "id": m.id,
            "pod_id": m.pod_id,
            "created_by": m.created_by,
            "creator_name": user_map.get(m.created_by, f"User #{m.created_by}"),
            "title": m.title,
            "meet_link": m.meet_link,
            "is_active": m.is_active,
            "created_at": m.created_at,
        }
        for m in meetings
    ]


def _serialize_invites(db: Session, invites: list[MeetingInvite]) -> list[dict]:
    if not invites:
        return []

    meeting_ids = {inv.meeting_id for inv in invites}
    user_ids = {inv.sender_id for inv in invites} | {inv.invitee_id for inv in invites}

    meetings = {
        m.id: m for m in db.query(PodMeeting).filter(PodMeeting.id.in_(meeting_ids)).all()
    }
    pod_ids = {m.pod_id for m in meetings.values() if m.pod_id is not None}
    pods = {p.id: p for p in db.query(Pod).filter(Pod.id.in_(pod_ids)).all()} if pod_ids else {}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(user_ids)).all()}

    out = []
    for inv in invites:
        m = meetings.get(inv.meeting_id)
        pod = pods.get(m.pod_id) if (m and m.pod_id is not None) else None
        sender = users.get(inv.sender_id)
        invitee = users.get(inv.invitee_id)
        gmail_url = build_gmail_compose_url(
            to_email=invitee.email if invitee else "",
            sender_name=sender.name if sender else f"User #{inv.sender_id}",
            meeting_title=m.title if m else f"Meeting #{inv.meeting_id}",
            meet_link=m.meet_link if m else "",
            purpose=inv.purpose,
        )
        out.append(
            {
                "id": inv.id,
                "meeting_id": inv.meeting_id,
                "meeting_title": m.title if m else f"Meeting #{inv.meeting_id}",
                "meet_link": m.meet_link if m else "",
                "meeting_is_active": m.is_active if m else False,
                "pod_id": m.pod_id if m else None,
                "pod_name": pod.name if pod else "Direct Study Meet",
                "sender_id": inv.sender_id,
                "sender_name": sender.name if sender else f"User #{inv.sender_id}",
                "sender_email": sender.email if sender else "",
                "invitee_id": inv.invitee_id,
                "invitee_name": invitee.name if invitee else f"User #{inv.invitee_id}",
                "invitee_email": invitee.email if invitee else "",
                "purpose": inv.purpose,
                "status": inv.status,
                "gmail_compose_url": gmail_url,
                "email_sent": False,
                "created_at": inv.created_at,
            }
        )
    return out


@router.get(
    "/meetings/users/search",
    response_model=list[UserSearchResult],
)
def search_users_for_invite(
    q: str = Query(default="", max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    clean_q = q.strip()
    query = db.query(User).filter(User.id != current_user.id)
    if clean_q:
        term = f"%{clean_q}%"
        query = query.filter(or_(User.email.ilike(term), User.name.ilike(term)))

    users = query.order_by(User.email.asc()).limit(10).all()
    return [{"id": u.id, "name": u.name, "email": u.email} for u in users]


@router.get(
    "/meetings/my",
    response_model=list[MeetingResponse],
)
def list_my_meetings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    my_pod_ids = [
        row[0]
        for row in db.query(PodMember.pod_id)
        .filter(PodMember.user_id == current_user.id, PodMember.left_at.is_(None))
        .all()
    ]
    invited_meeting_ids = [
        row[0]
        for row in db.query(MeetingInvite.meeting_id)
        .filter(MeetingInvite.invitee_id == current_user.id)
        .all()
    ]

    conditions = [PodMeeting.created_by == current_user.id]
    if my_pod_ids:
        conditions.append(PodMeeting.pod_id.in_(my_pod_ids))
    if invited_meeting_ids:
        conditions.append(PodMeeting.id.in_(invited_meeting_ids))

    meetings = (
        db.query(PodMeeting)
        .filter(or_(*conditions))
        .order_by(PodMeeting.is_active.desc(), PodMeeting.created_at.desc())
        .limit(40)
        .all()
    )
    return _serialize_meetings(db, meetings)


@router.post(
    "/meetings/",
    response_model=MeetingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_standalone_or_pod_meeting(
    meeting_data: MeetingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if meeting_data.pod_id is not None:
        _require_active_member(db, meeting_data.pod_id, current_user.id)

    new_meeting = PodMeeting(
        pod_id=meeting_data.pod_id,
        created_by=current_user.id,
        title=meeting_data.title,
        meet_link=meeting_data.meet_link,
        is_active=True,
    )
    db.add(new_meeting)
    db.commit()
    db.refresh(new_meeting)
    return _serialize_meetings(db, [new_meeting])[0]


@router.get(
    "/meetings/invites/incoming",
    response_model=list[MeetingInviteResponse],
)
def get_incoming_meeting_invites(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invites = (
        db.query(MeetingInvite)
        .filter(MeetingInvite.invitee_id == current_user.id)
        .order_by(MeetingInvite.created_at.desc())
        .limit(50)
        .all()
    )
    return _serialize_invites(db, invites)


@router.get(
    "/pods/{pod_id}/meetings",
    response_model=list[MeetingResponse],
)
def list_pod_meetings(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_active_member(db, pod_id, current_user.id)

    meetings = (
        db.query(PodMeeting)
        .filter(PodMeeting.pod_id == pod_id)
        .order_by(PodMeeting.is_active.desc(), PodMeeting.created_at.desc())
        .limit(30)
        .all()
    )
    return _serialize_meetings(db, meetings)


@router.post(
    "/pods/{pod_id}/meetings",
    response_model=MeetingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_pod_meeting(
    pod_id: int,
    meeting_data: MeetingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_active_member(db, pod_id, current_user.id)

    new_meeting = PodMeeting(
        pod_id=pod_id,
        created_by=current_user.id,
        title=meeting_data.title,
        meet_link=meeting_data.meet_link,
        is_active=True,
    )
    db.add(new_meeting)
    db.commit()
    db.refresh(new_meeting)
    return _serialize_meetings(db, [new_meeting])[0]


@router.patch(
    "/meetings/{meeting_id}/end",
    response_model=MeetingResponse,
)
def end_pod_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    meeting = db.get(PodMeeting, meeting_id)
    if not meeting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting not found.",
        )

    if meeting.pod_id is None:
        if meeting.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the meeting host can end this meeting.",
            )
    else:
        membership = _require_active_member(db, meeting.pod_id, current_user.id)
        if meeting.created_by != current_user.id and membership.role != "owner":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the meeting creator or pod owner can end this meeting.",
            )

    meeting.is_active = False
    db.commit()
    db.refresh(meeting)
    return _serialize_meetings(db, [meeting])[0]


@router.get(
    "/meetings/{meeting_id}/invites",
    response_model=list[MeetingInviteResponse],
)
def list_meeting_invites(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_meeting_participant(db, meeting_id, current_user.id)
    invites = (
        db.query(MeetingInvite)
        .filter(MeetingInvite.meeting_id == meeting_id)
        .order_by(MeetingInvite.created_at.desc())
        .all()
    )
    return _serialize_invites(db, invites)


@router.post(
    "/meetings/{meeting_id}/invites",
    response_model=MeetingInviteResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_user_to_meeting(
    meeting_id: int,
    payload: MeetingInviteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    meeting = db.get(PodMeeting, meeting_id)
    if not meeting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting not found.",
        )
    if not meeting.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send invites to an ended meeting.",
        )

    _require_can_manage_meeting_invites(db, meeting, current_user.id)

    invitee = (
        db.query(User)
        .filter(User.email.ilike(payload.invitee_email))
        .first()
    )
    if not invitee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No user found with email '{payload.invitee_email}'.",
        )
    if invitee.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot invite yourself.",
        )

    existing = (
        db.query(MeetingInvite)
        .filter(
            MeetingInvite.meeting_id == meeting_id,
            MeetingInvite.invitee_id == invitee.id,
        )
        .first()
    )
    if existing:
        existing.purpose = payload.purpose
        existing.status = "pending"
        existing.sender_id = current_user.id
        db.commit()
        db.refresh(existing)
        serialized = _serialize_invites(db, [existing])[0]
        serialized["email_sent"] = try_send_smtp_email(
            to_email=invitee.email,
            sender_name=current_user.name,
            meeting_title=meeting.title,
            meet_link=meeting.meet_link,
            purpose=payload.purpose,
        )
        return serialized

    invite = MeetingInvite(
        meeting_id=meeting_id,
        sender_id=current_user.id,
        invitee_id=invitee.id,
        purpose=payload.purpose,
        status="pending",
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    serialized = _serialize_invites(db, [invite])[0]
    serialized["email_sent"] = try_send_smtp_email(
        to_email=invitee.email,
        sender_name=current_user.name,
        meeting_title=meeting.title,
        meet_link=meeting.meet_link,
        purpose=payload.purpose,
    )
    return serialized


@router.post(
    "/meetings/{meeting_id}/gmail-invite",
    response_model=GmailInviteResult,
)
def prepare_or_send_gmail_invite(
    meeting_id: int,
    payload: MeetingInviteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Prepare a Gmail invite (and save an in-app invite if the email belongs to a registered user)."""
    meeting = db.get(PodMeeting, meeting_id)
    if not meeting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting not found.",
        )
    if not meeting.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot send invites to an ended meeting.",
        )

    _require_can_manage_meeting_invites(db, meeting, current_user.id)

    invitee = (
        db.query(User)
        .filter(User.email.ilike(payload.invitee_email))
        .first()
    )
    registered_in_app = False

    if invitee and invitee.id != current_user.id:
        registered_in_app = True
        existing = (
            db.query(MeetingInvite)
            .filter(
                MeetingInvite.meeting_id == meeting_id,
                MeetingInvite.invitee_id == invitee.id,
            )
            .first()
        )
        if existing:
            existing.purpose = payload.purpose
            existing.status = "pending"
            existing.sender_id = current_user.id
        else:
            db.add(
                MeetingInvite(
                    meeting_id=meeting_id,
                    sender_id=current_user.id,
                    invitee_id=invitee.id,
                    purpose=payload.purpose,
                    status="pending",
                )
            )
        db.commit()

    gmail_url = build_gmail_compose_url(
        to_email=payload.invitee_email,
        sender_name=current_user.name,
        meeting_title=meeting.title,
        meet_link=meeting.meet_link,
        purpose=payload.purpose,
    )
    email_sent = try_send_smtp_email(
        to_email=payload.invitee_email,
        sender_name=current_user.name,
        meeting_title=meeting.title,
        meet_link=meeting.meet_link,
        purpose=payload.purpose,
    )

    return {
        "invitee_email": payload.invitee_email,
        "purpose": payload.purpose,
        "gmail_compose_url": gmail_url,
        "email_sent": email_sent,
        "registered_in_app": registered_in_app,
    }


@router.patch(
    "/meetings/invites/{invite_id}",
    response_model=MeetingInviteResponse,
)
def respond_to_meeting_invite(
    invite_id: int,
    payload: MeetingInviteStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invite = db.get(MeetingInvite, invite_id)
    if not invite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found.",
        )
    if invite.invitee_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only respond to your own invitations.",
        )

    invite.status = payload.status
    db.commit()
    db.refresh(invite)
    return _serialize_invites(db, [invite])[0]


@router.get(
    "/meetings/{meeting_id}/messages",
    response_model=list[MeetingMessageResponse],
)
def list_meeting_messages(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_meeting_participant(db, meeting_id, current_user.id)

    messages = (
        db.query(MeetingMessage)
        .filter(MeetingMessage.meeting_id == meeting_id)
        .order_by(MeetingMessage.created_at.asc())
        .limit(200)
        .all()
    )
    if not messages:
        return []

    sender_ids = {m.sender_id for m in messages}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(sender_ids)).all()}

    return [
        {
            "id": m.id,
            "meeting_id": m.meeting_id,
            "sender_id": m.sender_id,
            "sender_name": users[m.sender_id].name if m.sender_id in users else f"User #{m.sender_id}",
            "sender_email": users[m.sender_id].email if m.sender_id in users else "",
            "content": m.content,
            "created_at": m.created_at,
        }
        for m in messages
    ]


@router.post(
    "/meetings/{meeting_id}/messages",
    response_model=MeetingMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_meeting_message(
    meeting_id: int,
    payload: MeetingMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_meeting_participant(db, meeting_id, current_user.id)

    msg = MeetingMessage(
        meeting_id=meeting_id,
        sender_id=current_user.id,
        content=payload.content,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    return {
        "id": msg.id,
        "meeting_id": msg.meeting_id,
        "sender_id": msg.sender_id,
        "sender_name": current_user.name,
        "sender_email": current_user.email,
        "content": msg.content,
        "created_at": msg.created_at,
    }


@router.get(
    "/pods/{pod_id}/messages",
    response_model=list[PodMessageResponse],
)
def list_pod_messages(
    pod_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_active_member(db, pod_id, current_user.id)

    messages = (
        db.query(PodMessage)
        .filter(PodMessage.pod_id == pod_id)
        .order_by(PodMessage.created_at.asc())
        .limit(200)
        .all()
    )
    if not messages:
        return []

    sender_ids = {m.sender_id for m in messages}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(sender_ids)).all()}

    return [
        {
            "id": m.id,
            "pod_id": m.pod_id,
            "sender_id": m.sender_id,
            "sender_name": users[m.sender_id].name if m.sender_id in users else f"User #{m.sender_id}",
            "sender_email": users[m.sender_id].email if m.sender_id in users else "",
            "content": m.content,
            "created_at": m.created_at,
        }
        for m in messages
    ]


@router.post(
    "/pods/{pod_id}/messages",
    response_model=PodMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_pod_message(
    pod_id: int,
    payload: MeetingMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_active_member(db, pod_id, current_user.id)

    msg = PodMessage(
        pod_id=pod_id,
        sender_id=current_user.id,
        content=payload.content,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    return {
        "id": msg.id,
        "pod_id": msg.pod_id,
        "sender_id": msg.sender_id,
        "sender_name": current_user.name,
        "sender_email": current_user.email,
        "content": msg.content,
        "created_at": msg.created_at,
    }


@router.get(
    "/chat/general",
    response_model=list[GeneralMessageResponse],
)
def list_general_messages(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    messages = (
        db.query(GeneralMessage)
        .order_by(GeneralMessage.created_at.asc())
        .limit(200)
        .all()
    )
    if not messages:
        return []

    sender_ids = {m.sender_id for m in messages}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(sender_ids)).all()}

    return [
        {
            "id": m.id,
            "sender_id": m.sender_id,
            "sender_name": users[m.sender_id].name if m.sender_id in users else f"User #{m.sender_id}",
            "sender_email": users[m.sender_id].email if m.sender_id in users else "",
            "content": m.content,
            "created_at": m.created_at,
        }
        for m in messages
    ]


@router.post(
    "/chat/general",
    response_model=GeneralMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_general_message(
    payload: MeetingMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    msg = GeneralMessage(
        sender_id=current_user.id,
        content=payload.content,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    return {
        "id": msg.id,
        "sender_id": msg.sender_id,
        "sender_name": current_user.name,
        "sender_email": current_user.email,
        "content": msg.content,
        "created_at": msg.created_at,
    }
