
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.campus import Campus
from app.models.user import User

from app.schemas.auth import (
    UserRegister,
    UserLogin,
    TokenResponse,
)

from app.schemas.user import (
    UserProfile,
    UserProfileUpdate,
)

from app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
)

from app.dependencies.auth import get_current_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# 1. User Registration
@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    normalized_email = user_data.email.strip().lower()
    existing_user = db.query(User).filter(
        User.email == normalized_email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )

    if user_data.campus_id is not None:
        campus = db.get(Campus, user_data.campus_id)
        if campus is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Campus not found"
            )

    new_user = User(
        name=user_data.name,
        email=normalized_email,
        password_hash=hash_password(user_data.password),
        role="student",
        campus_id=user_data.campus_id,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "User registered successfully",
        "user": {
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email,
            "role": new_user.role,
            "campus_id": new_user.campus_id,
        }
    }


# 2. User Login
@router.post("/login", response_model=TokenResponse)
def login_user(
    user_data: UserLogin,
    db: Session = Depends(get_db)
):
    normalized_email = user_data.email.strip().lower()
    user = db.query(User).filter(
        User.email == normalized_email
    ).first()

    if not user or not verify_password(
        user_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = create_access_token(
        user.id,
        role=user.role,
        campus_id=user.campus_id,
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# 3. Get Logged-in User Profile
@router.get("/me", response_model=UserProfile)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user


# 4. Update Logged-in User Profile
@router.put("/me", response_model=UserProfile)
def update_my_profile(
    profile_data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if profile_data.name is not None:
        current_user.name = profile_data.name

    db.commit()
    db.refresh(current_user)

    return current_user
