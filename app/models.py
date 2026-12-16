from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, CheckConstraint, Index, func, text
from sqlalchemy.orm import relationship

from app.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    email = Column(String(225), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
    
    role = Column(String(20), nullable=False, default="user", server_default="user")
    
    token_version = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0"
    )
    
    urls = relationship(
        "URL",
        back_populates="user"
    )
    
    __table_args__ = (
        Index(
            "uq_users_email_lower",
            func.lower(email),
            unique=True
        ),
    )


class URL(Base):
    __tablename__ = "urls"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    original_url = Column(String, nullable=False)
    short_code = Column(
        String(20),
        unique=True,
        nullable=False,
        index=True
    )
    custom_alias_key = Column(String(100), nullable=True)
    
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    clicks = Column(Integer, default=0, server_default=text("0"), nullable=False)
    
    is_custom = Column(Boolean, default=False, server_default=text("0"), nullable=False)

    expires_at = Column(DateTime(timezone=True), nullable=True)
        
    user = relationship(
        "User",
        back_populates="urls"
    )
    
    __table_args__ = (
        CheckConstraint(
            "clicks >= 0",
            name = "ck_urls_clicks_nonnegative"
        ),
        Index("uq_urls_custom_aliaskey_lower", func.lower(custom_alias_key), unique=True),
    )

class CodeCounter(Base):
    __tablename__ = "code_counters"
    
    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )
    
class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    token_hash = Column(
        String(64),
        unique=True,
        nullable=False,
        index=True
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    revoked_at = Column(
        DateTime(timezone=True),
        nullable=True
    )
    
    token_version = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0"
    )

    user = relationship("User")
    