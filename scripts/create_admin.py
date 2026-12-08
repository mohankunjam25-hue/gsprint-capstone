import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import Base, SessionLocal, engine
from app.models.campus import Campus  # noqa: F401
from app.models.pod import Pod  # noqa: F401
from app.models.pod_member import PodMember  # noqa: F401
from app.models.user import User
from app.services.auth_service import hash_password

ADMIN_EMAIL = "admin@groupsprint.com"
ADMIN_PASSWORD = "Admin@1234"
ADMIN_NAME = "GroupSprint Admin"


def ensure_admin():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == ADMIN_EMAIL).first()
        if user:
            user.role = "admin"
            user.password_hash = hash_password(ADMIN_PASSWORD)
            db.commit()
            print(f"Updated existing admin user: {ADMIN_EMAIL}")
        else:
            user = User(
                name=ADMIN_NAME,
                email=ADMIN_EMAIL,
                password_hash=hash_password(ADMIN_PASSWORD),
                role="admin",
            )
            db.add(user)
            db.commit()
            print(f"Created admin user: {ADMIN_EMAIL}")
    finally:
        db.close()


if __name__ == "__main__":
    ensure_admin()
