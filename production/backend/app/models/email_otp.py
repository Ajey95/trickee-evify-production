from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EmailOtpChallenge(Base):
    __tablename__ = 'auth_email_otp_challenges'

    user_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id'), primary_key=True)
    challenge_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class EmailOtpRateLimit(Base):
    __tablename__ = 'auth_email_otp_limits'

    key: Mapped[str] = mapped_column(String(96), primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, nullable=False)
    resets_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
