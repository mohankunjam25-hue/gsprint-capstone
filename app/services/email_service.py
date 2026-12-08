import os
import smtplib
from email.message import EmailMessage
from urllib.parse import urlencode


def build_gmail_compose_url(
    to_email: str,
    sender_name: str,
    meeting_title: str,
    meet_link: str,
    purpose: str,
) -> str:
    subject = f"GroupSprint Google Meet Invite: {meeting_title}"
    body = (
        f"Hi,\n\n"
        f"{sender_name} invited you to join a GroupSprint study session on Google Meet.\n\n"
        f"Session: {meeting_title}\n"
        f"Purpose: {purpose}\n"
        f"Google Meet Link: {meet_link}\n\n"
        f"See you in the study room!\n"
        f"- GroupSprint"
    )
    query = urlencode(
        {
            "view": "cm",
            "fs": "1",
            "to": to_email,
            "su": subject,
            "body": body,
        }
    )
    return f"https://mail.google.com/mail/?{query}"


def try_send_smtp_email(
    to_email: str,
    sender_name: str,
    meeting_title: str,
    meet_link: str,
    purpose: str,
) -> bool:
    """Send an actual email via SMTP if SMTP credentials are configured in environment."""
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    from_email = os.getenv("SMTP_FROM", smtp_user or "")

    if not (smtp_host and smtp_user and smtp_password and from_email):
        return False

    msg = EmailMessage()
    msg["Subject"] = f"GroupSprint Google Meet Invite: {meeting_title}"
    msg["From"] = from_email
    msg["To"] = to_email
    msg.set_content(
        f"Hi,\n\n"
        f"{sender_name} invited you to join a GroupSprint Google Meet study session.\n\n"
        f"Session: {meeting_title}\n"
        f"Purpose: {purpose}\n"
        f"Google Meet Link: {meet_link}\n\n"
        f"- GroupSprint"
    )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
        return True
    except Exception:
        return False
