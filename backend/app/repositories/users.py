"""Queries for users and revoked tokens."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.db.models import TokenBlacklist, User


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id).first()


def get_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def add(db: Session, email: str, hashed_password: str) -> User:
    user = User(email=email, hashed_password=hashed_password)
    db.add(user)
    return user


def delete(db: Session, user: User) -> None:
    db.delete(user)


def is_token_revoked(db: Session, jti: str) -> bool:
    return db.query(TokenBlacklist).filter(TokenBlacklist.jti == jti).first() is not None


def revoke_token(db: Session, jti: str, expires_at: datetime) -> None:
    db.add(TokenBlacklist(jti=jti, expires_at=expires_at))
