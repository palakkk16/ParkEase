from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.auth.jwt_handler import create_access_token
from app.auth.security import hash_password, verify_password
from app.config import settings
from app.models.user import User, UserRole
from app.schemas.user_schema import UserRegister, UserUpdate


def register_user(user: UserRegister, db: Session) -> User:
    existing_user = db.query(User).filter(User.email == user.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    new_user = User(
        name=user.name,
        email=user.email,
        hashed_password=hash_password(user.password),
        role=UserRole.USER,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


def authenticate_user(email: str, password: str, db: Session) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def create_user_token(user: User) -> dict:
    token = create_access_token(
        data={"sub": str(user.id), "role": user.role.value}
    )
    return {"access_token": token, "token_type": "bearer"}


def update_current_user(user: User, payload: UserUpdate, db: Session) -> User:
    user.name = payload.name
    db.commit()
    db.refresh(user)
    return user


def list_users(db: Session) -> list[User]:
    return db.query(User).order_by(User.id).all()


def get_user_by_id(user_id: int, db: Session) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


def seed_admin_if_missing(db: Session) -> None:
    admin = (
        db.query(User)
        .filter(User.role == UserRole.ADMIN)
        .first()
    )
    if admin:
        return

    existing = (
        db.query(User)
        .filter(User.email == settings.ADMIN_EMAIL)
        .first()
    )
    if existing:
        existing.role = UserRole.ADMIN
        db.commit()
        return

    admin_user = User(
        name=settings.ADMIN_NAME,
        email=settings.ADMIN_EMAIL,
        hashed_password=hash_password(settings.ADMIN_PASSWORD),
        role=UserRole.ADMIN,
    )
    db.add(admin_user)
    db.commit()
