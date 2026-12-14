from sqlalchemy import Column, Integer, String, DateTime, Boolean
from sqlalchemy.sql import func

from app.database import Base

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
    custom_alias_key = Column(String(100), unique=True, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    clicks = Column(Integer, default=0, nullable=False)
    
    is_custom = Column(Boolean, default=False, nullable=False)
    

class CodeCounter(Base):
    __tablename__ = "code_counters"
    
    id = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )